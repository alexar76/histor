# Who checks against HISTOR

[English](who-checks.md) · [Русский](who-checks.ru.md) · [Español](who-checks.es.md) · [Français](who-checks.fr.md) · [中文](who-checks.zh.md)

A record is worth what the people who check it can find. This page lists the outside parties that compare their own
data with HISTOR, cosign its log, implement its digest or name it in their work. Each row links to their own
publication, so the claim can be read where they made it. Being listed here says nothing about what they think of
HISTOR. Updated 2026-12-09.

## Observers that compare their reads with HISTOR's every day

Each reads the servers of the MCP Registry on its own. HISTOR compares the two records daily and publishes every
comparison, disagreements included, at https://histor.modelmarket.dev/datasets/peers/ ([method](cross-check.md)).

| Observer | What it publishes | Compared since |
|---|---|---|
| [CrawlCheck](https://crawlcheck.io/spec/mcp-lockfile) | tool-set digests (its `jcs_v1` is HISTOR's MTL/1 digest) | 2026-11-07 |
| [ScraperWatch](https://scraperwatch.com/mcp-changes/) | field-level changes of tool definitions | 2026-11-01 |
| [MCP Transparency Log](https://github.com/yassinht/mcp-transparency-log) | tool-set digests of the registry's remote servers | 2026-11-27 |
| [heldfast](https://github.com/rufat325/heldfast-feed) | per-tool fingerprints | 2026-11-27 |
| [mcpwatch](https://www.mcpwatch.io) | tool-set digests, computed with the reference implementation ([asked to join](https://github.com/alexar76/histor/issues/15)) | 2026-12-09 |

Where HISTOR cannot read a server because its robots.txt does not allow it, the other observers' reads are the only
ones there are. The server's page shows them as theirs, not HISTOR's, and `/api/v1/stats/robots` counts those servers.

## Witnesses that cosign HISTOR's log

HISTOR pushes each new checkpoint of its log to outside witnesses (C2SP tlog-witness). A witness cosigns only a
checkpoint that extends the one it already holds, so a log that rewrote its history is refused. On 8 December 2026
that happened, and they refused it (record: `artifacts/histor-host-move-2026-12-08` in the aicom repository).
The latest cosigned checkpoint: https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned

| Witness | |
|---|---|
| witness.stagemole.eu | cosigns |
| markovianprotocol.com/witness | cosigns |
| staging.witness.transparency.goog/ring-any-bells (Google, staging) | cosigns, two keys |
| crawlcheck.io/witness | cosigns |
| witness.navigli.sunlight.geomys.org | cosigns |
| krabbel.ct.ipng.ch | cosigns |
| witness.gdbsecurity.com | withholds since 2026-12-08: it holds a checkpoint of the history HISTOR abandoned that day |

HISTOR in turn checks another log every day: Canari's (https://histor.modelmarket.dev/peer-logs/canari/).

## Implementations of the digest

The tool-set digest ([mcp-tool-set-digest/1](https://github.com/alexar76/mcp-tool-set-digest), MTL/1 in HISTOR's labels)
is the value all of the above compare.

- An independent Node implementation by bcrypto0 matches every test vector ([implementation report](https://github.com/alexar76/mcp-tool-set-digest/issues/1)).
- mcpwatch runs the reference implementation and all 93 vectors in its CI ([histor#15](https://github.com/alexar76/histor/issues/15)).
- CrawlCheck's lockfile stores the same value as `jcs_v1.tools_sha256`; checked on 2026-11-07 against its test vectors
  and six tool sets ([cross-check.md](cross-check.md)).
- WARDEN's lock file stores it as `mtlDigest`; on 2 and 9 December 2026 it equalled CrawlCheck's lock for every server
  both had read.

## Specifications and proposals that name HISTOR or its digest

- **AMEP**, MCP binding, section 4.1: the definition an interpretation relied on is named by its mcp-tool-set-digest/1
  per-tool digests, and HISTOR's labels are referenced by ID ([stafordtituss/amep#109](https://github.com/stafordtituss/amep/pull/109), merged 2026-12-07).
  AMEP's evidence page lists HISTOR and WARDEN ([amep#131](https://github.com/stafordtituss/amep/pull/131)).
- **AAIF Security and Privacy WG**, best practices guide, a worked example of a `readOnlyHint` that changed while the
  tool still writes, from HISTOR's records ([aaif/wg-security-and-privacy#58](https://github.com/aaif/wg-security-and-privacy/pull/58), open).
- **A2A**, extension proposal "Delegated Authority Evidence": lists WARDEN's call records among implementations that
  already emit the evidence it reads ([a2aproject/A2A#2585](https://github.com/a2aproject/A2A/issues/2585), open).
- **OWASP Agentic-Evidence**: ADR-0016 gives a descriptor digest a named profile (merged 2026-12-06 as Proposed); the
  discussion names MTL/1 among the external profiles ([OWASP/Agentic-Evidence#4](https://github.com/OWASP/Agentic-Evidence/issues/4)).

## Tools that ask HISTOR

- minia2a.uk's "MCP tool check" sends a tool list to HISTOR's `/api/v1/check` and shows the answer.
- A server's README can carry HISTOR's badge; Homo Universalis's `viveka-oracle` does, and directories that show the
  README carry it with them.

## Being added

An observer that publishes MTL/1 digests needs one entry in HISTOR's list ([cross-check.md](cross-check.md), "Adding an
observer"); open an issue on https://github.com/alexar76/histor . A witness operator who wants HISTOR's checkpoints, or a
project that names HISTOR and is missing here, the same.
