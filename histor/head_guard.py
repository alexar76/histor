"""Reserve each new tree head in a witness outside the log's backup and restore domain."""

from __future__ import annotations

from urllib.parse import urlsplit

import httpx
from awr import SigningKey

from histor import merkle
from histor.checkpoint import (
    COSIGNATURE_V1_TYPE,
    LOG_KEY_TYPE,
    NoteError,
    VerifierKey,
    b64,
    checkpoint_text,
    origin_hash,
    parse_checkpoint_text,
    parse_note,
    parse_signature_line,
    sign_checkpoint,
    verify_cosignature,
    verify_log_signature,
    vkey,
)


class HeadGuardError(RuntimeError):
    """The off-host witness could not confirm continuity. Do not sign the head."""


class HeadGuard:
    def __init__(self, url: str, witness_vkey: str, origin: str, proposal_key: SigningKey) -> None:
        authority = urlsplit(url)
        if (authority.scheme != "https" or not authority.hostname or authority.username is not None
                or authority.query or authority.fragment):
            raise HeadGuardError("the head witness needs an HTTPS base URL without credentials, query or fragment")
        self.url = url.rstrip("/")
        # The private reservation protocol uses a different origin and key from public checkpoints.
        self.origin = f"{origin}/head-guard"
        self.proposal_key = proposal_key
        self.proposal_verifier = VerifierKey.parse(vkey(self.origin, LOG_KEY_TYPE, proposal_key.public_key_bytes))
        self.witness = VerifierKey.parse(witness_vkey)
        if self.witness.type_byte != COSIGNATURE_V1_TYPE:
            raise HeadGuardError("the head witness needs an Ed25519 cosignature verifier key")

    def reserve(self, size: int, root: bytes, read: merkle.NodeReader, *, published_size: int) -> None:
        """Check the authenticated floor and make the witness persist this root before signing."""
        try:
            with httpx.Client(timeout=6, trust_env=False, headers={"Cache-Control": "no-store"}) as client:
                note = parse_note(self._request(client, "GET", f"/logs/{origin_hash(self.origin)}/checkpoint"))
                floor = parse_checkpoint_text(note.text)
                if (floor.origin != self.origin or not verify_log_signature(note, self.proposal_verifier)
                        or not any(verify_cosignature(note.text, line, self.witness) is not None
                                   for line in note.signatures)):
                    raise HeadGuardError("the stored head witness checkpoint could not be authenticated")
                if floor.tree_size > size:
                    raise HeadGuardError(f"this tree has {size} leaves, behind the independent head at {floor.tree_size}")
                if floor.tree_size < published_size:
                    raise HeadGuardError("the independent head witness is behind the last published head")

                proof = []
                if floor.tree_size:
                    proof = merkle.consistency_proof(floor.tree_size, size, read)
                    if not merkle.verify_consistency(floor.tree_size, size, proof, floor.root, root):
                        raise HeadGuardError(f"this tree does not extend the independent head at {floor.tree_size}")
                elif floor.root != merkle.EMPTY_ROOT:
                    raise HeadGuardError("the independent empty checkpoint has the wrong root")

                proposal = sign_checkpoint(self.proposal_key, self.origin, size, root)
                prefix = "\n".join([f"old {floor.tree_size}", *(b64(item) for item in proof)])
                reply = self._request(client, "POST", "/add-checkpoint", content=f"{prefix}\n\n{proposal}".encode())
                line = parse_signature_line(reply.removesuffix("\n"))
                if verify_cosignature(checkpoint_text(self.origin, size, root), line, self.witness) is None:
                    raise HeadGuardError("the head witness did not sign the proposed checkpoint")
        except (httpx.HTTPError, UnicodeError, NoteError) as exc:
            raise HeadGuardError("the independent head witness is unavailable or returned an invalid checkpoint") from exc

    def _request(self, client: httpx.Client, method: str, path: str, **kwargs) -> str:
        with client.stream(method, self.url + path, **kwargs) as response:
            if response.status_code != 200:
                raise HeadGuardError(f"the independent head witness refused {method} ({response.status_code})")
            body = bytearray()
            for chunk in response.iter_bytes(chunk_size=4096):
                if len(body) + len(chunk) > 16384:
                    raise HeadGuardError("the independent head witness response is too large")
                body.extend(chunk)
            return body.decode()
