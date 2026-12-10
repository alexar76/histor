"""HTTP routes for a C2SP witness. Run the independent head witness with uvicorn --factory."""

from __future__ import annotations

import os
from pathlib import Path

from awr import SigningKey
from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from histor.db import SQLiteBackend
from histor.keys import load_or_create_seed
from histor.migrations import apply_migrations
from histor.store import Store
from histor.witness import Witness, load_known_logs


async def read_bounded_body(request: Request, limit: int) -> bytes:
    """Stop reading an untrusted stream as soon as it exceeds its budget."""
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(status_code=413, detail=f"body larger than {limit} bytes")
        body.extend(chunk)
    return bytes(body)


def witness_router(witness: Witness) -> APIRouter:
    router = APIRouter(prefix="/witness/v1")

    @router.post("/add-checkpoint")
    async def witness_add_checkpoint(request: Request) -> Response:
        raw = await read_bounded_body(request, 16384)
        try:
            body = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="body is UTF-8 text") from exc
        reply = await run_in_threadpool(witness.add_checkpoint, body)
        return Response(reply.body, status_code=reply.status, media_type=reply.media_type)

    @router.get("/logs/{origin_hex}/checkpoint")
    def witness_checkpoint(origin_hex: str) -> Response:
        checkpoint = witness.checkpoint_for(origin_hex.lower())
        if checkpoint is None:
            raise HTTPException(status_code=404, detail="this witness has not co-signed that log")
        return Response(checkpoint, media_type="text/plain; charset=utf-8", headers={"Cache-Control": "no-store"})

    return router


def create_witness_app() -> FastAPI:
    data = Path(os.environ["HISTOR_DATA_DIR"])
    known = load_known_logs(data / "known-logs.json")
    if not known:
        raise RuntimeError("known-logs.json must name the log and its proposal verifier")
    key = SigningKey.from_seed(load_or_create_seed(data / "witness.key", create=False))
    backend = SQLiteBackend(data / "witness.sqlite3", synchronous_full=True)
    apply_migrations(backend)
    witness = Witness(Store(backend), key, os.environ["HISTOR_WITNESS_NAME"], known)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(witness_router(witness))
    return app
