<!-- SPDX-License-Identifier: Apache-2.0 -->
# Point-in-time vectors from a real log fork (8 December 2026)

Five cases from HISTOR, a public transparency log of MCP tool definitions. During a host move its key signed two
histories. The cases ask the question of ietf-wg-scitt/examples#9, what a relying party can establish about one entry at a time T, with
the evidence that was left. They follow the layout of the synthetic set `test-vectors/point-in-time` (ietf-wg-scitt/examples#10).
Nothing here is synthetic: the keys, heads, cosignatures and entries are those of the live log.

## What happened (UTC)

| time | event |
|---|---|
| 08:15:20 to 08:15:25 | six witnesses cosign size 4,419,348 of the first history |
| 08:18:27 | the log signs size 4,419,696 of the first history (`head-first.json`); no witness has it |
| 09:00:34 | the log signs size 4,419,696 of a second history with another root (`head-second.json`); the six witnesses refuse that history |
| 15:14:03 to 15:14:12 | the log is rebuilt on the witnessed checkpoint, the entries of the second history are appended again, and the six cosign size 4,458,657 (`current.txt`) |

A seventh witness followed the second history. Its cosignatures are not in this set; a verifier that trusts it could
get a time for the second history. The full report is at https://histor.modelmarket.dev/datasets/log-fork-2026-12-08/.
This set is at https://histor.modelmarket.dev/datasets/log-fork-2026-12-08/vectors/.

## The cases

| id | entry | T | not after | held at T | log view |
|---|---|---|---|---|---|
| `witnessed-entry-T0820` | 4419340, under the witnessed checkpoint | 08:20 | 08:15:20 | true | consistent |
| `first-branch-entry-T0830` | 4419498 of the first history | 08:30 | none | false | inconsistent: `head-first.json` |
| `second-branch-entry-T1000` | 4419498 of the second history | 10:00 | none | false | inconsistent: `head-second.json` |
| `second-branch-entry-moved-T1000` | the same document, now at 4420140 | 10:00 | 15:14:03 | false | consistent |
| `second-branch-entry-moved-T1600` | the same document, now at 4420140 | 16:00 | 15:14:03 | true | consistent |

"False" means "not established by T", never "not held at T": there is no independent not-before evidence.
The not-after column is for a quorum of one; `expected.json` has it for one to six witnesses.

What the cases show:

- **A log signature is not an anchor.** Both entries at index 4419498 have a valid log signature and a valid inclusion
  proof at the same tree size. Neither has a witness time.
- **"Inconsistent" depends on what the verifier saved.** The holder of the witnessed checkpoint can prove consistency
  to the restored log. The holder of either later head cannot. Only the second head also fails to extend the witnessed
  checkpoint. The two heads together, same size and different roots, prove the fork by themselves.
- **A repair moves the anchor.** The document of the second history was signed under a head at 09:00:34. Its only
  witness time is 15:14:03, at another index. Its original proof stays tied to the abandoned head.

## Fields

`evidence.json`:

| field | meaning |
|---|---|
| `entry_index`, `entry_leaf_hash` | the entry; leaf hash is `SHA-256(0x00 \|\| entry)` |
| `entry_file` | the entry bytes (RFC 8785 JSON), or `null` where only the leaf hash survived |
| `T`, `T_utc` | the asked time, Unix seconds and text |
| `tolerance`, `tolerance_basis` | 60 seconds for every witness, the verifier's convention; no witness states one. The answers are the same for any tolerance up to 275 seconds |
| `service_registration_time` | the time the entry states for itself, or `null` |
| `saved` | the checkpoints and heads this verifier kept |
| `inclusion_proofs`, `consistency_proofs` | by file. Each view gives its proofs from the leaves it holds, so a proof from the other history does not verify |

`expected.json`:

| field | meaning |
|---|---|
| `views[]` | per file: size, root, `log_signature`, `witness_times` of the cosignatures that verify, `inclusion_verified`, `consistent_with_current`, and for a head `extends_witnessed_checkpoint` |
| `not_after.by_quorum` | for k witnesses, the k-th earliest cosignature on a view that includes the entry. It is a bound if fewer than k of them are wrong, before tolerance |
| `not_before` | `service_registration_time`, basis "service claim" |
| `held_at_T` | per k, whether that time plus the tolerance is at or before T |
| `view_consistent` | `current.txt` verifies and every saved view is consistent with it |

## Limits of the evidence

- `checkpoint-4419348.txt` has no log signature line: it was not kept. It is accepted on its witness cosignatures,
  and `log_signature` says "not in the file". Whoever requires the log's signature on every checkpoint gets no time in
  `witnessed-entry-T0820` at that size, only the one at 4,458,657.
- The log signature line in `current.txt` was made when the file was fetched. HISTOR signs checkpoint notes on request;
  the signature is deterministic Ed25519 over the same text. The cosignatures carry the times.
- The two entries of the first history are leaf hashes only. Their documents were lost, and the hashes were recovered
  from the database's freed disk blocks. The trees built from them give the roots that were signed.
- `head-*.json` is HISTOR's own tree head format (`histor.sth/v1`): Ed25519 by the log's key over the RFC 8785 form
  without `signature`. The key is the one in `log.vkey`.
- One witness also signs with ML-DSA-44. That line is in the notes and is ignored here, as signed-note asks for keys
  that are not given.

## Verify

In this folder:

```
shasum -a 256 -c SHA256SUMS
pip install cryptography
python3 check.py
```

`check.py` is written from RFC 9162 and the C2SP texts. `check_proofbundle.py` compares the same facts through
proofbundle 7.0.0 (`pip install proofbundle==7.0.0`), except the inclusion of the two entries kept only as leaf hashes.
Neither opens a network connection. On 26 December 2026 both agreed with every `expected.json`.
