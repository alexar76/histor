# Cross-checks with other observers

[English](cross-check.md) · [Русский](cross-check.ru.md) · [Español](cross-check.es.md) · [Français](cross-check.fr.md) · [中文](cross-check.zh.md)

Who checks against HISTOR, witnesses and implementations included: [who-checks.md](who-checks.md).

HISTOR is not the only service that reads the tool lists of the servers in the MCP Registry. Observers that read the
same servers independently check each other: when they disagree, a server answered them differently (by client,
region or time), or one of them has a bug. HISTOR compares its records with such observers on a schedule and
publishes every comparison, disagreements included, under https://histor.modelmarket.dev/datasets/peers/.

## The observers

| Observer | Method | Schedule | Published at | Since |
|---|---|---|---|---|
| CrawlCheck (crawlcheck.io) | tool-set digests | daily, 12:00 UTC | `/datasets/peers/crawlcheck/` | 2026-11-07 |
| ScraperWatch (scraperwatch.com) | field-level changes | daily, 12:00 UTC | `/datasets/peers/scraperwatch/` | 2026-11-01 |
| MCP Transparency Log (yassinht/mcp-transparency-log) | tool-set digests, 1,000 servers a day | daily, 12:00 UTC | `/datasets/peers/mcp-transparency-log/` | 2026-11-27 |
| heldfast (rufat325/heldfast-feed) | per-tool fingerprints, 1,000 servers a day | daily, 12:00 UTC | `/datasets/peers/heldfast/` | 2026-11-27 |
| mcpwatch (mcpwatch.io) | tool-set digests, 1,000 servers a day | daily, 12:00 UTC | `/datasets/peers/mcpwatch/` | 2026-12-09 |

The list is one configuration file, `/etc/histor/peers.json` on the host (`deploy/peers.json` in this repository).
Its public form is https://histor.modelmarket.dev/datasets/peers/index.json: every observer, its method, sources
and schedule, and the newest day compared. Each day is a folder, `/datasets/peers/<observer>/<YYYY-MM-DD>/`, with
`latest/` pointing to the newest one. `/datasets/xcheck-crawlcheck/`, the address used before the list existed,
leads to the same place.

## Adding an observer

An observer that publishes MTL/1 tool-set digests (below) needs one entry in the list and nothing else:

```json
{
  "slug": "example",
  "name": "Example Observer",
  "contact": "ops@example.org",
  "method": "digest",
  "window_hours": 24,
  "sources": [{"name": "list", "url": "https://example.org/histor-list.jsonl"}]
}
```

A source is any file the observer publishes over https with one row per server read: `name` (the registry name),
`endpoint`, `digest` (SRI or hex) and `read_at` (RFC 3339), in JSON, JSON Lines or CSV. CrawlCheck's change feed is
read as it is published. A row with `digest` null and an `outcome` says the observer could not read that server.
`histor-peers.timer` runs every entry each day (`deploy/peers_check.sh`, `histor/peers.py`); see
[operations.md](operations.md). An observer with a field-level change log in ScraperWatch's format is added with method `field-diff` and the settings its entry in `deploy/peers.json` shows.

A source that lists the whole registry rather than its changes is compared in daily shares. With `"max_rows": 1000`
in its entry, a file of N rows is split into ceil(1.1 × N / 1000) parts by the SHA-256 of `name`, a newline and `endpoint`
(first eight bytes, big-endian, modulo the number of parts), and each day compares the part numbered by the day's
ordinal modulo the number of parts. Every server comes round once in that many days, the report says which part was
compared, and anyone can recompute which rows it held. Each compared row is one request to HISTOR's API, which is why
the share is bounded.

## Method: tool-set digests

The digest is the MTL/1 tool-set digest ([labels.md](labels.md)). For every tool: `name`, `description` (`""` when
absent), `inputSchema` (`{}` when absent) and `outputSchema` only when the server sent an object; tools sorted by
name in UTF-16 code units; RFC 8785 canonical JSON; SHA-256, written as an SRI string. CrawlCheck calls it
`jcs_v1.tools_sha256` in its lockfile specification (https://crawlcheck.io/spec/mcp-lockfile). Checked on 2026-11-07:
both of CrawlCheck's test vectors, six tool sets from HISTOR's records hashed by CrawlCheck's service, and CrawlCheck's
own server give equal digests on both sides.

Both services put `annotations`, `title` and `icons` in a separate extras digest. On 2026-11-07,
[CrawlCheck reported](https://github.com/modelcontextprotocol/registry/issues/82) 30 matching extras results,
including `sha256-G44DGgW7…` for crawlcheck.io/mcp. That sample establishes agreement for those reads.
Extras comparisons also depend on encoding and storage limits. The daily run compares only the tool-set
digest because neither source carries an extras digest.

Each row the observer published is compared with HISTOR's timeline for that server (`/api/v1/servers/<id>`):

| Verdict | Meaning |
|---|---|
| `agree` | HISTOR's digest at the time of the other read is the same (between two of HISTOR's reads, either one counts) |
| `agree_nearby` | not the digest HISTOR had at that time, but HISTOR saw it within the window: the server changed between the reads |
| `agree_other_revision` | not a digest of HISTOR's log within the window, but exactly the set HISTOR read from the server after `initialize` (`otherRevision` in the server record): the server lists other definitions to a client that opens with a handshake than to one that sends 2026-07-28, and the two observers asked differently. HISTOR keeps the latest such reading, not one made at the time of the other read |
| `differ_numbers_only` | different, but every change HISTOR saw on this server within the window only replaced numbers inside tool descriptions: a live counter such as a gateway's catalogue size, and the two reads fell between two ticks. Judged from HISTOR's change records; when a change in the window is missing or replaced anything else, the row stays `disagree` |
| `differ_other_revision` | different, and the row names the protocol revision it was read in (`protocol_version`), which is not the one of HISTOR's read at that time; HISTOR holds no reading in the row's revision to set against it. The server may list other definitions per revision, and nothing here can tell that from a real difference, so the row is not counted as a disagreement |
| `disagree` | HISTOR had comparable digests within the window and none matched. If the peer names an MCP revision and HISTOR has a read in that revision within the window, the comparison uses those reads, including a reading after `initialize` when available |
| `histor_no_digest` | HISTOR has no digest for the server within the window (not read, or a list MTL/1 cannot digest), or its attempt at the time of the other read gave none (robots.txt disallows the endpoint, an error) and it has no later digest within the window: the digest it holds is from before |
| `histor_robots` | as `histor_no_digest`, and the reason is the server's robots.txt: it disallows the endpoint to HISTOR, or does not answer (RFC 9309 then says to assume it disallows). HISTOR leaves such a server alone, so the other observer's read is the only one there is; the row keeps the rule HISTOR recorded (`robots`). Since 2026-12-09; before, these rows were counted as `histor_no_digest` |
| `histor_out_of_reach` | the read is older than the history that HISTOR returns for the server, so it was not compared (only a HISTOR without the `?at=` form below) |
| `not_listed` | HISTOR does not list this name and endpoint |
| `theirs_no_digest` | the other observer could not read the list (`digest` null, with an `outcome` saying why) |
| `bad_row` | a field is missing or unreadable |

Two additions of 1 December 2026, from the exchange in [histor#13](https://github.com/alexar76/histor/issues/13). A source may give each row `protocol_version`, the MCP revision the server chose for that read (MCP Transparency Log does from 2 December); the report then carries `protocol` with both revisions. And the report counts `disagree` rows by endpoint host (`disagree_by_host`, hosts with two or more), so a gateway that serves many listings from one host and changes them all at once is one line, not dozens of unrelated servers.

Every `disagree` row also shows the versions available for that comparison. In `protocol`, `theirs` is the MCP revision the server selected for the peer, `histor` is the revision from HISTOR's comparison, and `theirs_requested` is the revision the peer requested when it publishes one. For example, mcpwatch's input field `protocol` records the request in `initialize`. Only the negotiated peer version can affect how the digests are compared. JSON uses `null` for unknown negotiated versions, and the Markdown table shows `unknown`.

The server page (`/api/v1/servers/<id>`) carries the newest 400 reads, which for a server read every half hour is about
eight days. CrawlCheck's feed also gives the list before each change, read up to weeks earlier. A row whose window
starts before the oldest read on a full page is judged against `/api/v1/servers/<id>?at=<read_at>`, which returns the
timeline around that moment (up to 200 reads on each side), and as `labelsAt` the labels that speak for it
([labels.md](labels.md)). Until 2026-11-28 such rows were judged against the newest
reads alone: over 7 to 28 November that published 11 `disagree` and 172 `histor_no_digest` rows for reads HISTOR had
agreed with, and hid 3 real `disagree` rows. A request that fails on the connection or with 502, 503 or 504 is tried
again after 2, 10, 30 and 60 seconds, so a restart of the service during a run does not cost the run.

A change event of CrawlCheck's feed names one address, the one the listing has at the time of the event, and also
carries the digest before the change with the time of that earlier read. When the registry listing moved to another
address between the two reads, that earlier read was made at the old one. Such a row is left out when the feed holds
the same read as the "after" of its own event; otherwise, if it does not agree at the address the event names, it is
judged at the listing's other addresses too, and a match is reported as `agree` with `endpoint_then` naming the
address. Until 2026-11-28 the earlier read was always set beside the new address: two of the disagreements published
from 7 to 28 November were such reads (com.evidentagents/reviews and com.odilelabs/gate).

The window, 24 hours by default, is needed because some servers change their list on every read: on 2026-11-07,
four of seven servers tried got a new digest about every 30 minutes. Two observers then agree only "nearby".

For CrawlCheck the run reads two sources: its public change feed (https://crawlcheck.io/api/v1/mcp/changes, the
newest 500 events, about two and a half days, which is why the run is daily) and its weekly shared list of 30
servers, re-read every Monday before 11:30 UTC (https://crawlcheck.io/data/xcheck/histor/latest.jsonl, dated editions
with a signed statement beside each). Each day's folder holds, per source, the file as read (`<source>.input.*`),
the comparison (`<source>.report.json`, `<source>.report.md`) and `SHA256SUMS`.

To run the comparison yourself, with Python 3.11 or later and nothing installed:

```bash
python3 scripts/xcheck_digests.py https://crawlcheck.io/data/xcheck/histor/latest.jsonl --out report.json --md report.md
```

Exit status 0 means no `disagree`, 1 means at least one, 2 that the input could not be read.

First results, 2026-11-07: the shared list's first edition (sha256 `9271b8ac…`), 30 servers, 30 `agree`; the change
feed, 16 rows with the digest, 15 `agree`, 1 `histor_no_digest`, 0 `disagree`.

## Method: per-tool fingerprints

heldfast (https://github.com/rufat325/heldfast) pins every tool on its own rather than the whole list. Its tool digest
([LOCK.md](https://github.com/rufat325/heldfast/blob/main/docs/LOCK.md)) is the SHA-256 of RFC 8785 over `name`,
`title`, `description`, `input_schema`, `annotations`, `output_schema` (left out when empty) and `icons` (left out when
empty). Its public feed, https://github.com/rufat325/heldfast-feed, holds one file per server. For a hosted server it is
`state/remote__<registry name>.json`, with the endpoint (`url`), the time of the read that produced the list
(`published`), every tool's fingerprint (`tools`) and, when a later read failed, `attempted`. HISTOR computes the same
fingerprints from what it stored, titles and annotations included (`/api/v1/servers/<id>/fingerprints?format=heldfast`),
so the two are compared tool by tool, with no conversion on either side (`histor/fingerprint_xcheck.py`).

Each run lists the folder at the commit `main` names at that moment and keeps that commit in the report. There are
about 44,000 such files, so with `"max_rows": 1000` each day compares one share, chosen by the SHA-256 of the file name
by the rule above: every server comes round in about 49 days. Each day's folder holds the files as read
(`state.input.jsonl`), the comparison (`state.report.json`, `state.report.md`) and `SHA256SUMS`.

The route gives HISTOR's current tool set: unchanged since `unchangedSince`, last read at `lastObserved`. Titles and
annotations can change while the tool set stays, so a server whose fingerprints differ is looked up once more
(`/api/v1/servers/<id>`) for its newest title or annotation change.

| Verdict | Meaning |
|---|---|
| `agree` | every tool both sides fingerprint is the same, and both list the same tools |
| `disagree` | different, although HISTOR read this tool set, titles and annotations included, both before and after heldfast's read |
| `changed_after` | different, and HISTOR's current tool set or its titles and annotations date from after heldfast's read: the server changed in between |
| `read_after` | different, and heldfast read after HISTOR's last successful read: the server may have changed since HISTOR read it |
| `histor_no_extras` | HISTOR read this tool set before it kept titles and annotations, so it cannot compute the fingerprint |
| `histor_no_toolset` | HISTOR lists the server but has no tool set for it |
| `not_listed` | HISTOR does not list this name and endpoint |
| `theirs_no_tools` | heldfast's file lists no tools; its `attempted.why` (for example HTTP 401) is kept |
| `bad_row` | a field is missing, or the file could not be read |

Tools whose titles or annotations HISTOR could not keep (over its size caps) are left out on both sides and listed.

First published results, 2026-11-27 (feed at commit `0b36265b`, part 48 of 49, 897 servers): 427 `agree` (5,678 tools), 0 `disagree`, 57 `changed_after`, 37 `read_after`, 8 `histor_no_extras`, 21 `histor_no_toolset`, 10 `not_listed`, 337 `theirs_no_tools` (262 of them HTTP 401). In 33 of the 37 `read_after` rows the server's robots.txt disallows the endpoint, so HISTOR has not read it since it began to honour robots.txt (RFC 9309) on 2026-11-02, while heldfast still does.

## Method: field-level changes

ScraperWatch publishes a daily log of tool changes on a fixed panel of remote endpoints, as JSON paths with old and
new values. Every day HISTOR checks the newest day of that log in both directions: every change in their log
against HISTOR's records path by path, and every HISTOR change on their panel that their log does not list, each
with a reason (`histor/peer_xcheck.py`, [operations.md](operations.md)). It reads HISTOR's database, so it runs in a container of its own with the database settings. Its parameters (log and
panel addresses, the robots.txt agent, run time and first run) are in its entry in the list. Until 2026-11-07 it ran
weekly, after the dataset export.

## Witnesses

Seven witnesses co-sign HISTOR's checkpoints (c2sp.org/tlog-witness, cosignature/v1). HISTOR pushes its checkpoint
to each of them every 15 minutes, 96 requests a day, below the 144 a day (`qpd`) the log was listed with; a
witness that answers 429 is left alone for the time its `Retry-After` names, or six hours. The log is on the witness network's staging list `log-list-10qps-4klogs.1`
(witness-network.org has no production list yet); six of the witnesses pick it up from that list, and CrawlCheck
configured it directly. Mullvad, Markovian and TrustFabric have co-signed since 2026-11-04, CrawlCheck since
2026-11-07, GDB Security, Geomys and IPng since 2026-11-19.

| Witness | Operator | vkey |
|---|---|---|
| `witness.stagemole.eu` | Mullvad VPN AB | `witness.stagemole.eu+67f7aea0+BEqSG3yu9YrmcM3BHvQYTxwFj3uSWakQepafafpUqklv` |
| `markovianprotocol.com/witness` | Markovian Protocol | `markovianprotocol.com/witness+41b8827f+BJKLl8rBYM0oUxSaWh9rjTldTprEpYj/SWVIGgacA9XC` |
| `staging.witness.transparency.goog/ring-any-bells` | TrustFabric | `staging.witness.transparency.goog/ring-any-bells+2e1a8dc9+BG5JTpLc3FJtwzgh1Uv+Qelz9qeOH2bfWjS1s0s+y4rL` |
| `crawlcheck.io/witness` | CrawlCheck | `crawlcheck.io/witness+f6b056e2+BCYE6WcaJVekqxEETT9IF/pKvxP7yZM6dLW65YDWpQpE` |
| `witness.gdbsecurity.com` | GDB Security | `witness.gdbsecurity.com+a1398f73+BAbIijGonVIk3ikDac+KKlSm1ELHOzcddhjjB6zB4BNf` |
| `witness.navigli.sunlight.geomys.org` | Geomys | `witness.navigli.sunlight.geomys.org+a3e00fe2+BNy/co4C1Hn1p+INwJrfUlgz7W55dSZReusH/GhUhJ/G` |
| `krabbel.ct.ipng.ch` | IPng Networks GmbH | `krabbel.ct.ipng.ch+4b10dbd8+BO4sLOtnhktlqMCejDx9C5LDd+/xZxbmBb6BP9ZD2Def` |

The newest checkpoint, https://histor.modelmarket.dev/log/checkpoint, carries only the log's signature, because the
witnesses have not seen that size yet. A checkpoint the witnesses co-signed is served with their lines at
`/api/v1/log/checkpoint/<size>`, for example https://histor.modelmarket.dev/api/v1/log/checkpoint/2836615 (log signature and seven cosignatures). The newest such checkpoint is always at https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned (its size in the `Histor-Tree-Size` header): prove an entry against that size. The HESTIA agent `histor.witnessed@v1` does exactly that for a tool set. Each line verifies under
the witness's vkey above. TrustFabric, Geomys and IPng also have ML-DSA keys; HISTOR keeps only the Ed25519 cosignatures.
