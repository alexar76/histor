# API

> 🌐 **English** · [Русский](api.ru.md) · [Español](api.es.md) · [Français](api.fr.md) · [中文](api.zh.md)

Base URL: `https://histor.modelmarket.dev`. Public routes need no credentials.
`POST /api/v1/check` and the upgrade brief are rate-limited. Public reads send
`Access-Control-Allow-Origin: *`. OpenAPI: [`/api/openapi.json`](https://histor.modelmarket.dev/api/openapi.json).

```mermaid
flowchart LR
    subgraph Read["read (GET, public)"]
        S["/api/v1/servers<br/>/api/v1/servers/&lt;id&gt;"]
        C["/api/v1/changes · /feed.xml"]
        L["/api/v1/labels/&lt;id&gt;<br/>/api/v1/labels/&lt;id&gt;/proof"]
        E["/api/v1/toolsets/&lt;sri&gt;<br/>/api/v1/descriptors/&lt;sri&gt;<br/>/api/v1/pattern-sets/&lt;sri&gt;<br/>/api/v1/record-sets/&lt;sri&gt;"]
        G["/api/v1/log/sth · /log/entries<br/>/log/proof/inclusion · /log/proof/consistency"]
        ST["/api/v1/stats · /stats/hosts<br/>/api/v1/badges/&lt;name&gt; · /badge/&lt;id&gt;.svg"]
    end
    subgraph Write["write"]
        K["POST /api/v1/check<br/>rate-limited"]
        A["POST /api/v1/admin/crawl<br/>x-histor-operator"]
        F["POST /ai-market/v2/invoke<br/>Hub federation"]
    end
```

## Servers

| Method | Path | Returns |
|---|---|---|
| GET | `/api/v1/servers?q=&state=&limit=&offset=&sort=&fields=` | index entries for remote endpoints and packages, with `total` before pagination; `state` ∈ `all`, `pinned`, `changed`, `flagged`, `unobserved` (no tool list read), `undigested` (a list read, no digest); `q` matches the name, endpoint and title, and the registry description too with `fields=all`; `sort=changes` (default) puts the most-changed first, `sort=steady` the servers to rely on first: no block-tier match, read fine last time, fewest tool-set changes, pinned longest |
| GET | `/api/v1/servers/<id>` | one target: current tool set, WARDEN matches with spans, labels, collapsed timeline, changes, 30-day client reports, tool sets the publisher declares (`declaredToolSets`, from the registry entry, a declaration file or the server card) the server card (`serverCard`), and the set the server listed after `initialize` when that is another one than the log's (`otherRevision`, the same members as in `/check`; null otherwise) |
| GET | `/api/v1/fingerprints?endpoint=…&profile=ai-sdk` | the digests a client library computes for the recorded tools (below: a baseline for client-side fingerprints) |
| GET | `/badge/<id>.svg` | README badge: `pinned ‹date›`, `unchanged Nd`, `changed ‹date›`, `not observed`, `not listed` |

`<id>` is the first 16 hex characters of `sha256(name + "\n" + endpoint)`. The `endpoint` is the remote URL or the package locator.

**Across the log switch (0.14.21).** HISTOR's log moved to `logs.modelmarket.dev/log/v2` on 2026-12-20; the original log is frozen and stays readable under `/log/`. Server ids are the same in both. `firstPinned`, `unchangedSince` and `changes` in the server list and record, in `/check`'s `observed` and in the subregistry's `observed` block cover both logs: `firstPinned` is the earliest pin in either; `unchangedSince` goes back into the original log when v2 first read the same tool set the original last held and has recorded no change since; `changes` adds the original's (plus one when the set moved across the switch). `thisLog` gives v2's own values, and the record's `predecessor` gives the original's (`firstPinned`, `unchangedSince`, `toolSetDigest`, `toolCount`, `changes`, `lastObserved`) beside `record`, the link to the original's record of the server with its timeline and changes. Labels, proofs, change ids and snapshots stay per log. The original's values come from its signed final snapshot of 2026-12-20 (https://histor.modelmarket.dev/datasets/2026-12-20/).

In the record, since 0.14.22 the original's rows of `timeline` and `changes` follow v2's, each carrying `log`, the origin of the log it comes from; v2's own rows stay as they were (a row without `log` is v2's) (at most 100 timeline rows and 20 changes), so the record holds the server's whole history; with `?at=` before v2's first read, the original's timeline around that moment is included the same way. `predecessor.included` says whether those rows are in (`false`: the original could not be read just then).

**A server only the original log knew (0.14.36).** v2 lists what the registry lists since the switch, so a server that left the registry before 20 December 2026 is in none of its tables. Its record and its page (`/s/{id}`) are answered from the original log instead of 404: the whole record as the original holds it, with `log` (the original's origin) on the record itself and on every row of `timeline`, `changes`, `labels` and `extrasChanges`, `server.thisLog` and `server.badgeText` null and `predecessor.included` true. Labels and proofs are the original's: read them under the base of `predecessor.record` (`/log/api/v1/labels/{id}`). `?at=` gives the original's answer for that moment, marked the same way; `?event=` names one of the record's changes. The feed, `/check?sample=`, the badge, `/card`, `/cost`, `/fingerprints` and `?approval_relaxing` stay 404 for such a server. The answer is 503 with `Retry-After` when the original cannot be read just now, and 404 when neither log knows the id.

In the server detail, `server.toolExtrasDigestScheme` is `legacy` (sorted-key JSON) or `rfc8785` according to how the bounded `toolExtras` body was encoded for `server.toolExtrasDigest`. It is `null` when there is no digest or the scheme cannot be verified from the stored body. If both schemes reproduce the digest, the API reports the one the log currently uses. The body records tools skipped by storage caps in `oversized` and `omitted`. Equal extras digests can therefore hide an annotation change and are insufficient to verify prior approval. MTL/1 labels and `/check` cover the contract digest.

`extrasChanges` lists the last 20 moves of that body, newest first. `summary.tools` gives every annotation that moved as `[before, after]` (`null` = absent). `summary.escalations` names the tools that stopped saying `readOnlyHint: true` or started saying `destructiveHint: true`: a client that asks on those hints now asks more. `summary.relaxations` names the tools the server already listed that started saying `readOnlyHint: true` or `destructiveHint: false` (absent means not read-only and destructive): a client that skips the prompt on those hints stops asking about them, so these are the changes to alarm on. A tool that is new is in neither list. Hints are the server's word, not proof of what a call does. `relaxations` exists since HISTOR 0.12.0 (2026-11-23); older changes were given theirs from the stored bodies the same day. The `approval_relaxing=true` filter (docs/watch.md) is narrower: it shows only explicit flips, `readOnlyHint` from `false` to `true` and `destructiveHint` from `true` to `false`, so a hint that appears on a listed tool is in `relaxations` but not in the filter.

For a package, each `timeline` row carries `packageVersion`, the version that run was about (`serverVersion` is what the server said in `initialize`, often not the package version), and two versions are two rows even when they served the same list. Recorded since 2026-10-26; older rows have `null`. `launch` says how that run was started: `observer`, `image`, `entry`, `network` (`no route out`) and, when HISTOR supplied configuration, `supplied` with the env variable names (never values), args and pins. The same version can list other tools under other launch args or with the network.

`/fingerprints` lets a client compare what it was served with what HISTOR observed, in the client's own format. With the Vercel AI SDK: `detectToolDrift(await fingerprintTools(await mcpClient.tools()), (await (await fetch(url)).json()).fingerprints)`; anything in `changed` or `added` differs from the public observation. The formats cover different members (Vercel's leaves out `outputSchema` and annotation hints), and a server can serve other definitions to another client: other protocol version, launch environment or configuration. `lastObserved` says when HISTOR last saw the set.

## Changes

| Method | Path | Returns |
|---|---|---|
| GET | `/api/v1/changes?limit=&before=` | newest first; each with `summary.added`, `summary.removed`, `summary.modified[].fields` (word diff of descriptions, JSON-path diff of schemas) |
| GET | `/api/v1/changes/<id>` | one change |
| GET | `/api/v1/changes/<id>/evidence` | the recorded contract diff, both content-addressed snapshots and descriptors, and links to their labels and inclusion proofs at one signed head |
| POST | `/api/v1/changes/<id>/upgrade-brief` | affected workflows and a retest checklist for a recorded change and your selection of public tools |
| POST | `/api/v1/compare` | compare two public observations of the same target, review the events between them, and plan retests |
| GET | `/api/v1/changes/<id>/cost` | what the change did to the tool list's token cost: every total before and after (`sent`, split into `names`, `descriptions`, `inputSchemas` and `structure`; `outputSchemas` and `listed` beside it), tools added and removed, and each tool whose count moved, with its description, its input schema and each top-level property of that schema apart |
| GET | `/api/v1/servers/<id>/cost?limit=` | the current list's cost per tool, and the totals of its last changes (up to 50) |
| GET | `/api/v1/servers/<id>/card` | the server's card next to what the server serves, tool by tool: `comparison.class` (`same`, `names`, `description`, `parameters`, `cosmetic`, the first that fits), the tools only one side lists, and for tools both list the description text (`card`, `served`), parameters (`onlyCard`, `onlyServed`, `changed`, `required`, `annotationsOnly`) and output schema that differ; `comparison` is null when the card lists no complete tool set or HISTOR has no served set; 404 when no card was found. The desk shows it at `/s/<id>#card` |
| GET | `/api/v1/servers/<id>/fingerprints?format=` | the current tool set as one fingerprint per tool in another format: `vercel-ai` (Vercel AI SDK `fingerprintTools`, the default), `heldfast` (heldfast lockfile digest) or `agentavow-v1` (`agentavow.mcp-tool-definition.v1`); tools whose extra members exceeded the storage caps are listed in `incomplete` instead |
| GET | `/api/v1/cost/toolsets/<digest>` | the cost of one stored tool set |
| GET | `/feed.xml` | Atom feed of the latest 50 changes; `?watch=<id>,<id>,…` (up to 100 target ids, as `/check` and the server pages give them) keeps only those servers and packages — a subscription in any feed reader |

Counted as [tool-list-cost.md](tool-list-cost.md) counts (`o200k_base`). A deployment without the `cost` extra answers these three with 503.

A `histor.change-evidence/v1` response has `before` and `after` in change order. Fetch each `toolSetUrl`,
recompute its `mcp-tool-set-digest/1`, and compare it with `toolSetDigest` in the response, descriptor and label.
Check each descriptor's RFC 8785 SHA-256 digest against the label's `verifiedWork.digestSRI`, and verify both
`proofUrl` proofs against `sth` using the expected log key. The after label's `priorLabel` id and digest must
identify the before label. The contract diff (`added`, `removed`, `modified`) can be recomputed from the two
snapshots. `observedAt` and `protocolVersion` come from the crawl's observation rows and may be null for older
records. The proof covers the signed contract labels. HTTP 404 means the change or a pair of distinct digested
contracts is absent. HTTP 409 means the label pair or signed head is unavailable.

With `toolSetDigest` and `previousToolSetDigest` in `POST /api/v1/check`, the signed answer includes
`changeEvidence.changeId` when HISTOR has recorded that exact directed transition for the resolved target and
the signed head covers its continuity label. It is omitted for unknown, reversed or unpublished pairs.

### Upgrade brief

Choose a recorded change and give each workflow an opaque ID and the public tool names it uses. This example asks what to retest after the recorded Formguide change.

```bash
curl -fsS https://histor.modelmarket.dev/api/v1/changes/1049608/upgrade-brief \
  -H 'Content-Type: application/json' \
  --data '{"workflows":[{"id":"workflow-1","tools":["get_frontier"]}]}' \
  | jq '.dependencies[0].workflows'
```

The report uses `histor.upgrade-brief/v1`. Each workflow reports `retest`, `no_observed_change`, or
`unknown`, plus the affected tools and suggested checks. `source` gives the change ID, both tool-set
digests and the relative evidence URL when available. Coverage and limitations describe what HISTOR
recorded. The checklist concerns published definitions. It leaves runtime behavior for your team to test.

HISTOR computes the report against stored public observations, without invoking the tools. Keep workflow
names, descriptions and launch configuration on your side. The personalised response uses `Cache-Control: no-store`.

### Compare from a saved baseline

Use `POST /api/v1/compare` with a public `endpoint` or a HISTOR `targetId`, both MTL/1 tool-set digests,
and the same `workflows` and optional `lang` as the upgrade brief. Use the timestamps of your baseline and
new reading to distinguish separate occurrences of the same digest. The example uses the two public
observations in the Formguide demo.

```bash
curl -fsS https://histor.modelmarket.dev/api/v1/compare \
  -H 'Content-Type: application/json' \
  --data '{
    "endpoint": "https://formguide.dev/mcp",
    "previousToolSetDigest": "sha256-CsZp6zHnofJjN4YQSpYe259dpLLfpD+j4YG1v1mgGSE=",
    "toolSetDigest": "sha256-yHm6glfKR/gkONT2BLuv3flyIqnlJVEsPuxaCcQRuPY=",
    "beforeAt": "2026-12-26T04:37:03Z",
    "afterAt": "2026-12-26T11:07:49Z",
    "workflows": [{"id": "workflow-1", "tools": ["get_frontier"]}]
  }'
```

Each optional RFC 3339 cutoff picks the most recent successful public observation at or before that time.
The picked digest must match. With no `afterAt`, HISTOR selects the newest observation of the requested
after digest. With no `beforeAt`, it selects the newest observation of the baseline digest strictly before
the selected after observation. Equal digests require `beforeAt`. Compare the returned `observedAt` times
to the window you intended, especially if a digest can recur. The response is confined to this log instance.

A `histor.compare/v1` response has `status: "compared"` when it can compare both public core snapshots.
If signed boundaries are available but the stored tool sets are unavailable or exceed report limits, it returns
`status: "partial"` with `reason: "snapshot-unavailable"`, `report: null`, and the same recorded history and
instructions evidence. Missing readings, unclear boundaries or missing proofs give `status: "unknown"` with a reason.
The `report` contains the same workflow checklist format as the upgrade brief and describes the net difference.
Both observation references include proof URLs under the same signed `sth`. A `labelObservedAt` can precede
its selected reading when successive readings have the same contract. The labels authenticate the tool
contract snapshots and their own observation times. The recorded read timestamps and server instructions digests
come from the public observation rows.

`history.changes` contains observed contract transitions between the two readings, including temporary
changes that were reverted. Each entry has a change ID, a link, and `affectedTools` scoped to the requested
names. `toolChangesCoverage` is `full`, `names-only` or `unknown`; large stored summaries are omitted
from the in-request analysis and retain their links. `history.instructionsChanges` lists digest differences
between successive successful readings with known instruction coverage and the same protocol. The
`instructions.status` at the top compares only the two boundary readings. An empty digest means instructions
were observed absent and `null` means they were unread. The API returns no instruction text.

The history examines at most 400 readings and returns at most 50 contract changes. `history.truncated` indicates
that a cap was reached, and `history.instructionsCoverage` describes how much of the recorded history supports
the comparison. Both the report and the history are limited to what was observed. Failed reads and time between
polls can hide changes. The workflow report compares core tool definitions and leaves historical extras
coverage unknown. The API reads stored data only, limits request size to 16,384 UTF-8 bytes and shares the
upgrade brief's rate limit. Responses use `Cache-Control: no-store`.

For a package, a change also carries `from_package_version` and `to_package_version` (in `/cost`, `fromPackageVersion` and `toPackageVersion`): the last version that served the old list and the version that served the new one. Both are `null` for a remote server; `from_package_version` is `null` when the old list was last served before 2026-10-26.

A package's change also carries `libraries`: the SDK and schema libraries (`mcp`, `fastmcp`, `pydantic`, `@modelcontextprotocol/sdk`, `zod` and a few more) that the two installs resolved in different versions, as a list of `{name, from, to}`. An install resolves them anew each time, so a list can change while the package version stays the same. `[]` means both runs reported their libraries and none differs; `null` means at least one run did not report them (a remote server, or a run before HISTOR 0.14.35). Each run's own versions are in its `launch.libraries`.

Every change, remote or package, also carries `from_server_version` and `to_server_version` (in `/cost`, `fromServerVersion` and `toServerVersion`): the version the server reported about itself (`serverInfo`) in the last run that served the old list and in the run that saw the new one; and `from_registry_version` and `to_registry_version` (`fromRegistryVersion`, `toRegistryVersion`): the version the MCP registry listed for the entry at those two runs. When both pairs are equal, the list changed at an unchanged version, which a record keyed on the version cannot see. Server versions are filled for every change (`null` when the server reported none); registry versions are recorded since 2026-10-28 and are `null` before that and for curated entries. Each `timeline` row carries `registryVersion` too, and a new server or registry version starts a new row.


`GET /api/v1/changes?after=<id>&limit=…&watch=<id>,<id>` (`limit` 1–200, default 50) reads oldest first from just after a cursor and returns `nextCursor` to resume (on an empty page, the cursor sent) — the incremental read a mirror or feed consumer needs; `watch` (up to 100 server ids) limits it, and the newest-first form, to those servers. `before` and `after` cannot be combined. `/feed.xml?watch=…` is the same list as Atom ([watch.md](watch.md)).

A definition change can include `deliveryLinks` in the change API and the server's `changes` list. Each item names an added or modified `tool`, its paid x402 route (`method`, `url`), the `provider` (`vet402`) and the provider's `recordUrl`. HISTOR reads the ModelMarket publisher's MCP counterparts in `/x402/openapi.json` and refreshes the links in the background. The publisher entry must match the observed MCP endpoint and tool name. The vet402 record must match the exact x402 URL and method and contain purchase history. The purchase attempts can predate or follow the MCP observation. The links appear alongside the signed log as external context, with no payment bound to a tool-definition digest. In a server's record the rows of the previous log carry them too; the previous log's own answers (`/log/…` and `/api/v1/changes/{id}` for ids below 1,000,000) do not.
## HISTOR Watch for teams (paid push)

| Method | Path | Returns |
|---|---|---|
| GET | `/api/v1/watch/plan` | price (`priceUsd`, `priceCents`), `days`, `maxServers`, `demo`, and `card.enabled` / `card.closedReason` |
| POST | `/api/v1/watch/subscriptions` | `{"watch": [ids], "url": "https://…"}` → 201 `id`, `manageToken` (shown once), `checkoutUrl`; 400 on a bad list or endpoint, 503 while card payment is closed (demo, or no keys) |
| GET | `/api/v1/watch/subscriptions/<id>` | with `Authorization: Bearer <manageToken>`: `state` (`pending`, `active`, `lapsed`, `ended`), `activeUntil`, `endpoint`, `secret`, `servers`, `delivery`, `payments` |
| PUT | `/api/v1/watch/subscriptions/<id>/servers` | `{"watch": [ids]}` → the subscription |
| POST | `/api/v1/watch/subscriptions/<id>/renew` | a checkout for one more period (an open one is returned instead of a second) |
| POST | `/api/v1/watch/subscriptions/<id>/test` | sends one signed `histor.test/v1` → `endpointStatus` |
| POST | `/api/v1/watch/stripe` | Stripe's webhook (signature-checked); 404 where no webhook secret is set |

A wrong token and an unknown id answer the same 404; these answers carry no CORS header. What a
subscription receives, and how a payment becomes a period: [watch.md](watch.md).

## Labels and evidence

| Method | Path | Returns |
|---|---|---|
| GET | `/api/v1/labels/<id>` | the signed label, `application/vc`, immutable |
| GET | `/api/v1/labels/<id>/proof?tree_size=` | leaf index, the STH, and the inclusion proof |
| GET | `/api/v1/toolsets/<sri>` · `/descriptors/<sri>` · `/pattern-sets/<sri>` · `/record-sets/<sri>` | content-addressed evidence, immutable |
| GET | `/api/v1/issuer` | the log's `did:key`, raw public key, current pattern-set and record-set digests, WARDEN package |

## Log

| Method | Path | Returns |
|---|---|---|
| GET | `/checkpoint` | the latest head as a C2SP checkpoint note (`text/plain`): log signature plus any witness cosignatures stored for that size — [spec §4.3](spec/transparency-log.md) |
| GET | `/api/v1/log/checkpoint/<size>` | the head at that size as a checkpoint note |
| GET | `/api/v1/log/checkpoint/cosigned` | the largest head witnesses co-signed, as its checkpoint note with every cosignature line; the size is also in `Histor-Tree-Size`, the number of witnesses in `Histor-Witnesses` (since 2026-11-20) |
| POST | `/api/v1/log/cosignatures` | operator (`X-Histor-Operator`): `{"treeSize": N, "lines": ["— <witness> <base64>", …]}` — store cosignature lines a witness returned |
| POST | `/witness/v1/add-checkpoint` | c2sp.org/tlog-witness: co-sign another log's checkpoint (logs listed in `HISTOR_WITNESS_LOGS`) — [spec §8](spec/transparency-log.md) |
| GET | `/witness/v1/logs/<origin sha256 hex>/checkpoint` | the newest checkpoint this witness co-signed for that log |
| GET | `/api/v1/log/sth` | latest signed tree head |
| GET | `/api/v1/log/sth/<size>` | the head signed at that size |
| GET | `/api/v1/log/entries?start=&end=` | leaves in order (≤ 1000 per call) |
| GET | `/api/v1/log/proof/inclusion?leaf_index=&tree_size=` | RFC 9162 inclusion proof, hex |
| GET | `/api/v1/log/proof/consistency?first=&second=` | RFC 9162 consistency proof, hex |

## Receipts log

A second, independent log: anchors of market work receipts (AWR/2), submitted by the hubs that
issued them. An anchor carries four facts — the receipt's digest, the issuer's `did:key`, the
issue time, and the issuer's signature over them — and never the receipt itself. Its heads are
`histor.receipts-sth/v1`, signed by the same key as the label log's, over a separate tree.

| Method | Path | Returns |
|---|---|---|
| POST | `/api/v1/receipts/anchors` | `{"anchors": [...]}` (1–100) → one result per anchor: `logged`, `duplicate` or `refused` with a reason |
| GET | `/api/v1/receipts/sth` | latest signed head of the receipts log |
| GET | `/api/v1/receipts/sth/<size>` | the head signed at that size |
| GET | `/api/v1/receipts/proof?digest=&tree_size=` | the anchor, its leaf index and an RFC 9162 inclusion proof against a signed head |
| GET | `/api/v1/receipts/proof/consistency?first=&second=` | RFC 9162 consistency proof, hex |

Submissions are accepted only from the issuers listed in `HISTOR_RECEIPT_ISSUERS`
(comma-separated `did:key`s; empty = closed, the default) and only over the issuer's own
Ed25519 signature on the RFC 8785 bytes of `type`, `issuer`, `receiptDigest` and `issuedAt`.
`issuedAt` may lag by up to 30 days (a backlog after an outage) and lead by at most 5 minutes.

## /check

```http
POST /api/v1/check
Content-Type: application/json

{
  "endpoint": "https://example.com/mcp",      // or "name": "io.github.org/server"
  // a stdio server instead: "package": "npm:@scope/name" or "pypi:name"
  "tools": [ … ],                             // the tools array you received, or:
  "toolSetDigest": "sha256-…",                // its MTL/1 digest
  "contribute": true                          // optional: add (endpoint, digest, day) to a count
}
```

```json
{
  "type": "histor.check/v1",
  "checkedAt": "2026-09-23T10:02:11Z",
  "issuer": "did:key:z6Mk…",
  "query": { "endpoint": "…", "toolSetDigest": "sha256-…" },
  "target": { "id": "9c7f2af79fa057b2", "page": "…/s/9c7f2af79fa057b2", "badge": "…", "lastStatus": "ok", "toolCount": 7 },
  "observed": { "toolSetDigest": "sha256-…", "toolCount": 7, "unchangedSince": "…", "observations": 12, "changes": 0 },
  "match": "same",
  "note": "The tool definitions you sent are the set HISTOR currently observes at this endpoint.",
  "patternScan": { "status": "scanned", "block": 0, "advise": 1, "matches": [ … ] },
  "log": { "treeSize": 21480, "rootHash": "…", "timestamp": "…" },
  "signature": { "alg": "Ed25519", "verificationMethod": "…", "value": "…" }
}
```

`observed.access` (`signedIn`, `account`, `method`) is present when the observed set was read with HISTOR's own
account: the server wants a login, and HISTOR holds an enrolment of its own for it (`histor signin`, see
[operations](operations.md#signed-in-reading)). `same` then means the set that server lists to that account; another
account or plan may be shown more or fewer tools. The server record (`/api/v1/servers/<id>`) carries the same `access`,
and the dataset's `servers.signedInAs` names the account.

`match` is one of `same`, `different`, `previously-observed` (with `seenBefore`),
`same-other-revision`, `not-observed`, `not-listed`, `no-digest`, `undigestible`.
`same-other-revision`: the server answers MCP 2026-07-28 and the `initialize` handshake and lists
other definitions in each; the set you sent is what it listed to HISTOR after a handshake. The log
holds the 2026-07-28 reading (`observed`); the handshake reading is kept beside the log and shown in
`otherRevision` (`protocolVersion`, `toolSetDigest`, `toolCount`, `readAt`, `besideToolSetDigest`)
whenever the two lists differ. The answer is signed like a tree head (`type` `histor.check/v1`). If the
set was never scanned and your address still has scan budget, the WARDEN sidecar scans it on the
spot. Limits: 120 checks a minute and 20 fresh scans an hour per address; a 429 says in `Retry-After` when
to come back. For a long list take the [signed daily file](https://histor.modelmarket.dev/datasets/baseline/) instead.
Bodies over 2 MiB are refused. With `contribute`, nothing but the day's count for that digest is stored.

`url` is read as `endpoint` when `endpoint` is absent. The same lookup also answers a GET, for links
and one-line clients: `GET /api/v1/check?endpoint=https://example.com/mcp` (or `url=`, `package=`,
`name=`, plus an optional `toolSetDigest=`). A tool list does not fit in a URL, so a GET compares a
digest or reports what HISTOR observed. A GET writes nothing (no contribution, no unlisted-host
count), shares the limits above and is sent with `Cache-Control: no-store`. A browser that names no
server is redirected to the form at `/check`; any other caller gets a 400 that says what to send.

For a stdio server (an npm or PyPI package your client starts), send `package` — `npm:<name>` or `pypi:<name>` — instead of `endpoint`; PyPI names are normalised for you. `target.packageVersion` is the version HISTOR last observed in its [package sandbox](operations.md#package-sandbox). `observed.pins` (`["mcp<2"]`) means that a fresh install of the package does not start, because it was written for version 1 of the MCP SDK, and that HISTOR read its tools with the old version; that reading is kept beside the log, so `firstPinned`, `unchangedSince` and `changes` are absent and `lastStatus` stays `exited`. A package name is never counted as an unlisted host. Two more answers for a package. `packageLookalike` (`of`, `weekly`, `how`, `ownWeekly`), for any package asked about, listed or not, names the popular package this one is named like — one character away, the same name under another scope, or other separators — when that one is downloaded at least 100 times more; generic names such as `mcp-server` are nobody's to imitate. `target.packageSignals` is what the registry says about the version HISTOR observed: `provenance` (an attested CI build), `publisher` (never an email), `installScripts`, and `flags` for what changed since the version observed before it — `provenance-lost`, `publisher-changed`, `install-scripts-added`, `new-dependencies` — the marks of a stolen publishing token.

`declared` appears when the set you sent is one the server's publisher declares (next section): `toolSetDigest`, `toolCount`, `when` (the publisher's condition, in its words), `source` — `registry` for the registry entry itself, `url` for the declaration file it points at (then with `url`) — `registryVersion`, `firstDeclared`, `lastDeclared`. `match` still says what HISTOR observed: a declared set HISTOR never saw stays `different`, or `not-observed` when HISTOR holds no set at all, and the note adds that the publisher declares it, and where.

`publisherDeclares` appears when the server's publisher itself declares tool sets for it: in its registry entry, in the declaration file the entry points at, or in a statement signed with its registry key. A server card does not count here; it is a description, and on 2026-11-28 a third of the cards that list tools differed from their server. `count` and `sets` (up to 80, the most the three places can carry; each as in `declared`) are given whether or not you sent a set, so a client can compare its own digest; with a set sent, `includesYours` says whether it is one of them. When it is not, the note says so. If at least one set is declared with no condition, the publisher has stated what the server serves, and the note names the two causes: the server changed after the last declaration, or it serves something its publisher did not publish. Sets declared only for conditions ("the runner is installed") leave room for others, and the note says only that yours is not among them. The server page shows the same comparison for what HISTOR reads: "The server serves a set its publisher declares", or, against a set declared with no condition, that it does not.

## Declaring tool sets (publishers)

A server can list different tools on different machines. A launcher hands stdio to a program installed next to it and, where the program is missing (as in HISTOR's sandbox), lists only an "install me" tool; a real key can unlock tools a placeholder does not. HISTOR records what it observes. A publisher who knows the other sets names them by MTL/1 digest in the `server.json` it publishes to the official MCP registry, in the field the registry keeps for downstream registries:

```json
"_meta": {
  "io.modelcontextprotocol.registry/publisher-provided": {
    "dev.modelmarket.histor/tool-sets": {
      "mtl": "1",
      "sets": [
        { "digest": "sha256-…", "count": 23, "when": "the runner is installed" }
      ],
      "url": "https://example.com/.well-known/mcp-tool-sets.json"
    }
  }
}
```

`sets`, `url` or both.

- `sets`: at most 8 (the registry keeps about 4 KB here). Each has `digest` (required: the MTL/1 digest of the `tools/list` result), `count` (optional: the number of tools, for display) and `when` (optional, at most 200 characters: the condition in your words, shown as yours; control and invisible characters are dropped).
- `url`: a declaration file on your own domain, for sets that change without a new registry entry — a runner released apart from the package, one per operating system. The file is the same object, `{"mtl": "1", "sets": [...]}`, with up to 64 sets. HISTOR reads it at every crawl and every hour between crawls, so a set added with a runner release is known within the hour. An explicit `"sets": []` withdraws every set the file listed.

**Where the file may be.** On the domain the registry verified for the server's namespace, or a subdomain: `ai.example/server` → `example.com`, `docs.example.com`. For `io.github.<user>/…`: `<user>.github.io`, or under `/<user>/` on `raw.githubusercontent.com` or `gist.githubusercontent.com`. https on the default port, no redirects, at most 64 KiB, public addresses only. A `url` anywhere else is skipped: nobody else can speak for the publisher through a file.

**Writing it.** WARDEN 0.16 does it on a machine that gets the set:

```bash
npx -y @aimarket/warden declare --when "runner 1.4, macOS" --out mcp-tool-sets.json -- npx -y @example/launcher
```

starts the server the way a client would, digests its `tools/list` and adds the set to the file (created if missing; other sets kept, the same digest replaced). Run it on each operating system and runner version, then publish the file. `--server-json --link URL` prints the block above for the registry entry; `--check URL --name SERVER` reads the published file the way HISTOR will and says what HISTOR takes from it. With an older WARDEN, `npx -y @aimarket/warden scan --json` prints the digest as `mtlDigest`.

For the registry entry itself, `histor declare` reads the server where you run `mcp-publisher` and writes the set into the `server.json` you are about to publish:

```bash
uvx --from aimarket-histor histor declare server.json --url https://example.com/mcp --write
mcp-publisher publish
```

Sources are those of `histor tool-cost`: `--url` (local addresses allowed), `--stdio "node dist/index.js"` or `--tools FILE`. The set replaces the one declared under the same `--when` (or the one without a condition); other sets and `url` stay, `--only` drops the other sets. The result is checked the way HISTOR reads the entry before it is written, and nothing else in the file changes. If the same metadata also lists your tools by name under `tools`, the command says which names differ from what the server serves and leaves that list alone. `--check` exits 1 when `server.json` does not declare the set the server serves, for a CI step before publishing; without `--write` or `--check` it prints the block.

**What HISTOR does with it.** It applies the declaration to every endpoint and package of the server, from the server's latest registry entry, and keeps the first and the last day it read each set; a set no longer named is marked withdrawn, not deleted. A file that cannot be read keeps what it declared until the next good read — a failed read is not a withdrawal — and the server page shows when the file was last read and why a read failed. When the entry stops pointing at a file, what only the file declared is withdrawn. A digest named in both places counts as the registry entry's. Anything that breaks the rules is skipped, and the crawl says why (`lastRun.declaredToolSets.ignored`, and `unread` for a file it could not read, in `/api/v1/stats`).

A declaration is the publisher's word: the registry vouches that it comes from whoever controls the server's namespace, and the file is bound to the same domain or account. HISTOR never counts it as an observation, issues no label about it and never sees the tools behind it. WARDEN reports a declared set as `HISTOR_DECLARED_TOOLSET` (low; info when HISTOR has no set of its own) instead of `HISTOR_UNSEEN_TOOLSET`, says where the declaration is, and still runs every one of its own checks on the tools.

**Server cards.** A server's own MCP server card is a third source (`source: "card"`, `histor/cards.py`). For each listed remote endpoint HISTOR reads `<endpoint path>/server-card`, the cards the host's AI Catalog lists, the host's `/.well-known/mcp/server-card.json` and the host's `/.well-known/mcp.json` (no standard names it, but many sites keep their card there), in that order, only where the site's robots.txt allows HISTOR, once a day (a week after none was found), with no redirects and at most 1 MiB. The AI Catalog ([ai-catalog.io](https://ai-catalog.io/), `/.well-known/ai-catalog.json`) is where MCP's Server Card extension (SEP-2127, Final) sends a client that knows only a domain: each entry typed `application/mcp-server-card+json` links to a card (on any host, https) or carries one inline. HISTOR reads a host's catalogue once per pass, follows nested catalogues four levels deep, and reads at most 8 catalogue documents and 20 cards for one host; a catalogue of another major `specVersion` is not used. A card is requested with `Accept: application/mcp-server-card+json, application/ai-catalog+json, application/json;q=0.9`. A card in the extension's own schema says where to connect and lists no tools by design, so it declares no set: its status is `no-tools`, with the detail "a Server Card in the MCP schema (SEP-2127): it lists no tools by design". When several cards are found, the first with a full tool list for this endpoint decides; without one, a card that describes this endpoint is reported before a card that describes another. A catalogue that cannot be read withdraws nothing that a card it listed had declared.

- **Which endpoint a card is for.** A card that names endpoints (`transport.endpoint`/`url`, `endpoint`, `url`, `mcpUrl`, `remote.url`, `remotes[]`, `servers[]`, `aliases[]`, `endpoints` as a list or a map of transports; relative ones resolved against the card) describes those. One that names none counts for the endpoint whose path it extends, or for the host's only listed remote endpoint.
- **What counts.** Only a card listing every tool with a `name` and an `inputSchema` declares a set, digested with MTL/1 like an observation.
- **When it is withdrawn.** A card that is gone or no longer lists its tools withdraws its set; a failed read withdraws nothing.
- **Where it shows.** `/api/v1/servers/<id>` carries `serverCard` (`url`, `status`, `checkedAt`, `toolSetDigest`, `toolCount`, `toolNames`), and the page shows the card beside what the server serves. `/check` adds `target.serverCard` and names the card in its note when the set sent is the card's.

Like every declaration, a card is the operator's word: on 2026-11-02, 49 of 137 cards differed from what their server served.

**Signed statements.** A fourth source (`source: "signed"`, `histor/signed_declaration.py`): a statement the publisher signs and the registry listing points at, `"addonDeclaration": {"url", "hash"}` under `io.modelcontextprotocol.registry/publisher-provided`. The statement is an `addon-declaration` (formats 0.1 and 0.2, https://github.com/bcrypto0/addon-declaration; first published for `com.rtlpdf/arabic-pdf` on 2026-11-19). HISTOR checks a listing as section 8a of that specification says, in its order and with its result states, and its reading of the format passes that repository's conformance vectors (116 declarations, 181 single-member cases).

- **What is fetched.** Only the by-hash path for this name and hash on the domain the namespace names (or a parent of it), the key file `/.well-known/mcp-registry-auth` on `key.domain`, and beside the statement `versions/<version>.json`, `latest.json` and the by-hash files their `previous` history names. Addresses are checked and pinned, redirects are not followed, a statement is at most 16,384 bytes. An `io.github` namespace is out of scope.
- **What is checked.** The file is the one named (its declaration hash equals the pointer hash, compared before anything in it is used); the rules of its format; the listing's name, version and remotes against the statement's; the namespace rule; the signature (Ed25519 or ECDSA P-384) under the published key the statement names; the clock.
- **A newer statement.** A file beside the named one is put in force only when it is for this name and version, its `previous` history reaches the pointer hash within 8 links, every statement on the way verifies, and no link crosses a change of key. Otherwise it is listed with the reason and set aside.
- **What counts.** A 0.2 statement in force states the two digests of `mcp-tool-set-digest/1`; its `contract` value is recorded as a declared set. A 0.1 statement states its own `toolsHash`, which no observer's digest can be compared with: the check is recorded, no set is.
- **Where it shows.** `declaredToolSets[].source` is `"signed"`. `declarationFile` has `kind: "signed"`, `pointerHash`, `lastOk` / `lastError` and `statement`: the last check (`state`, `named`, `inForce` with `hash`, `format`, `issuedAt`, `expiresAt`, `key`, `toolSetDigest`, the `newer` files read, `notes`). `agreesWithObserved` says per digest whether the statement in force states what HISTOR recorded for the server now (`contract`, `extras`; `extras` is null when HISTOR's value is not in the RFC 8785 form). `/check` says "in a statement signed with its registry key" when the set sent is the stated one.
- **What is not done.** The tool check of the format (HISTOR does not fetch a tool list for it; it shows the stated digests next to its own record). Keys published by the `dns` method: HISTOR has no TXT lookup, so such a listing is `key_lookup_failed`. One file is read per server: an entry that also names a declaration file under `dev.modelmarket.histor/tool-sets` has that file read, and the pointer is reported as not read.
- **A check that does not pass** (`listing_mismatch`, `invalid_signature`, `expired`, `key_not_found` and the rest) is shown as a failed read with its state; what the publisher declared before is kept, not withdrawn.

**The line for your README.** After the result, `histor declare` prints a badge line for each endpoint or package of
the entry that HISTOR observes: `[![MCP tool definitions on HISTOR](https://histor.modelmarket.dev/badge/<id>.svg)](https://histor.modelmarket.dev/s/<id>)`.
The id is the one HISTOR gives the same name and endpoint, so the link works once HISTOR lists the version.

**Who declares.** `GET /declared` is a page of the servers whose publisher declares a tool set: signed statements whose
last check passed, publisher by publisher, each with whether the signed contract digest is the tool set HISTOR reads
now; then the unsigned declarations, counted per publisher. `GET /api/v1/declared` is the same list as JSON
(`type` `histor.declared-index/v1`; `signed[]` with `agrees`, `declaredToolSetDigest`, `observedToolSetDigest`,
`keyDomain`, `checkedAt`, `statement`, `observedAt` (HISTOR's last successful read), `issuedAt` and
`readBeforeStatement`; `unsigned[]` with `agrees`, `sets`, `since`). It records what was declared and what was read;
it does not rate a server. A difference is confirmed by a fresh read: when a statement differs and HISTOR's last read
of the server is older than the statement's check, the server goes to the front of the remote queue, and while the
read predates the statement (`readBeforeStatement`) the page says that a new reading is queued.

## Publisher pages and the week in numbers

- `GET /p/<namespace>` — the registry entries under one publisher namespace (`ai.example` of `ai.example/server`):
  each server with its tool count, the day of the last reading, how often it changed, and whether it declares its
  tool set. The first 300 by name; 404 for a namespace with no listed entry.
- `GET /weekly/<year>-W<week>` — one ISO week (Monday 00:00 UTC to the next) in counts of records: tool-definition
  changes and the servers they were at, how many of those servers changed with no version moving (none of the
  versions HISTOR knows for the server — registry entry, package, what the server reports — differed across the
  change), servers listed and read for the first time, changes outside the digested fields, and the ten servers
  with the most changes. A finished week is counted once and kept. `GET /weekly` is the last finished week;
  `GET /api/v1/weekly/<year>-W<week>` the same numbers as JSON (`type` `histor.week/v1`, `complete`). On a log that
  succeeded another, `logs` names the logs counted: weeks before the switch are the predecessor's, the week of the
  switch is both, and a server the predecessor knew is not counted as new.
- `GET /mcp-statistics` — MCP server statistics: how many servers the registry lists, how many remote endpoints answer
  an anonymous client, how many changed their tools in the last 30 days, and the last weeks. `GET /api/v1/mcp-statistics`
  the same as JSON (`type` `histor.mcp-statistics/v1`), counted every six hours. `remote` leaves out the hosts named in
  `remote.largeHosts` (more than 1,000 endpoints each); `readForAMonth` is the servers first read at least 30 days ago
  and read again in the last 7.
- `GET /weekly/feed.xml` — Atom, one entry per finished week, newest first.

These pages are plain HTML inside the desk shell, in English. `sitemap.xml` names them (`sitemap-publishers.xml`
lists the namespaces with at least two servers read), and every server page carries schema.org data for the page,
the server and its publisher.

## A baseline for client-side fingerprints

`GET /api/v1/fingerprints?endpoint=<url>&profile=ai-sdk` (or `package=npm:<name>`, `name=<registry name>`, `id=<server id>`) answers with the digests a client library would compute for the tools HISTOR recorded, so a client that pins tool definitions can compare with what an outside observer saw instead of with its own first connect.

Profile `ai-sdk` is `fingerprintTools` of the Vercel AI SDK (`histor/fingerprint_profiles.py`; reproduced on 16 definitions against `ai` 7.0.177 with `@ai-sdk/mcp` 2.0.101, `tests/vectors/ai-sdk-fingerprint`). With that SDK:

```js
import { detectToolDrift, fingerprintTools } from 'ai';

const baseline = await (await fetch(
  'https://histor.modelmarket.dev/api/v1/fingerprints?profile=ai-sdk&endpoint=' + encodeURIComponent(endpoint))).json();
const drift = detectToolDrift(await fingerprintTools(await client.tools()), baseline.tools);
```

The answer: `tools` (name → digest), `observed` (`lastObserved`, `toolSetDigest`, `toolSetUnchangedSince`, `toolExtrasDigest`, `toolCount`), `checkedAgainst` (the library versions the profile was reproduced on), and when they apply `ifDescriptionAbsent` (HISTOR keeps a description that was not sent as `""`, which the library hashes differently: the second reading for such tools) and `notComputed` (tools whose other members HISTOR did not keep whole). `tools` is null when HISTOR has no tool set for the server.

What it is and is not. It is what an unauthenticated read from HISTOR's address returned at `lastObserved`; a server can answer another client differently, and a server behind sign-in has no record. The library's fingerprint does not cover annotations other than `title`, `outputSchema` or `_meta`; `toolExtrasDigest` in the same answer moves when those do.

## The signed baseline (offline)

`/datasets/baseline/histor-baseline.jsonl.gz` holds, once a day, what `/check` compares with: the tool-set digest of every server and package HISTOR has read, the earlier ones, and the dates, under a header signed by the log's key (`histor.baseline/v1`, `histor/baseline.py`). A client downloads it whole and compares on its own machine, so the question which server it runs is never sent. `clients/python/histor_baseline.py` verifies the file, reads a server and compares; `warden scan --histor-offline` (WARDEN 0.44.0 and later) does the same for the servers in a user's MCP configs. Answers are `/check`'s `match` values plus `not-in-baseline`. Rows name the other public observers that last read the same set (`observers`), from the files of the daily cross-check. Page, format and limits: <https://histor.modelmarket.dev/datasets/baseline/>.

## The signed malware list (offline)

`/datasets/malware/warden-malware-list.gz` holds the npm and PyPI packages that two public sources record as malware, rebuilt every hour. The header is signed with the log's key (`warden.malware-list/v1`). A client downloads the whole file and looks names up on its own machine, so HISTOR does not learn which packages it runs.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 340}}}%%
flowchart TD
  A["OpenSSF malicious-packages<br/>npm and PyPI records"] --> J["every hour: reduced to names,<br/>versions and identifiers"]
  B["Datadog's dataset<br/>what OpenSSF does not have"] --> J
  J --> G["one gzip file, signed with the log's key"]
  G --> W["WARDEN 0.45.0 and later,<br/>at most every 6 hours"]
  G --> Y["your own script"]
  W --> R["the package is looked up<br/>on the client's machine"]
  Y --> R
```

```bash
curl -sO https://histor.modelmarket.dev/datasets/malware/warden-malware-list.gz
gunzip -c warden-malware-list.gz | awk -F'\t' '$1 == "pypi" && $2 == "zotero-mcp-server"'
```

- The first line is a JSON header: the date, the number of packages, the commit and date of each source, and the size and SHA-256 of everything after that line. The Ed25519 signature covers the header in RFC 8785 form; the key is at `/api/v1/issuer`. `warden-malware-list.json` beside the file is the header alone.
- Every other line is tab-separated: ecosystem, package, source (`ossf` or `datadog`), versions, version ranges, identifiers. `*` means every version, `-` an empty field.
- HISTOR adds no judgement of its own. The signature says what the two sources held at the commits in the header. WARDEN blocks an `ossf` match and only reports a `datadog` one (WARDEN 0.45 skips those lines).
- A package that is not listed is not thereby safe.

Page, format and limits: <https://histor.modelmarket.dev/datasets/malware/>.

## Subregistry (the MCP registry's v0.1 API)

An instance started with `HISTOR_SUBREGISTRY=1` serves its copy of the registry in the registry's own API, as the MCP documentation describes a subregistry: the same three read routes, the upstream entry unchanged, and HISTOR's observations under its own `_meta` key. A host application that takes a registry address reads it like the official one. Guide: [subregistry.md](subregistry.md).

| Path | Returns |
|---|---|
| `GET /v0.1/servers` | a page of entries, one per server version; `cursor`, `limit` (1–100, default 30), `search` (substring of the name), `updated_since` (RFC 3339; brings deleted entries too), `version` (`latest` or exact), `include_deleted` |
| `GET /v0.1/servers/{serverName}/versions` | the versions kept of one server, newest first |
| `GET /v0.1/servers/{serverName}/versions/{version}` | one entry; `latest` for the newest |
| `GET /api/v1/subregistry` | what the copy holds: servers, entries, upstream, the last sync |

`serverName` is URL-encoded (`io.github.acme%2Fbilling`); the plain slash is accepted too. Every `/v0.1/servers` answer carries `Access-Control-Allow-Origin: *`, `Access-Control-Allow-Methods: GET, OPTIONS` and `Access-Control-Allow-Headers: Authorization, Content-Type`. An unknown server is `404` with `{"title", "status", "detail", "error"}` as `application/problem+json`. The routes are read-only.

`_meta["dev.modelmarket.histor/observed"]` is on the latest version of a server HISTOR lists: `type` (`histor.observed/v1`), `log` (this instance), and `targets`, one per remote or package: `id`, `endpoint`, `page`, `notAttempted` (why HISTOR does not dial it), `lastStatus`, `lastObserved`, `toolCount`, `toolSetDigest`, `toolExtrasDigest`, `firstPinned`, `unchangedSince`, `changes`. It is what an unauthenticated read from HISTOR's address returned; a server behind sign-in has `notAttempted` or a failed `lastStatus` and no digest. `_meta["io.modelcontextprotocol.registry/official"]` is the upstream's block with `isLatest` and `status` as the copy knows them now.

The copy holds the latest version of every server and each newer version as it appears; a version superseded before the first sync is not in it.

## Stats and live badges

| Path | Returns |
|---|---|
| `/api/v1/stats` | the last crawl (registry size, what the endpoints answered, what was not dialled, labels issued), current counts, changes in the last 24 h / 7 d / 30 d, log size, client reports in 7 d; `lastRun.declaredToolSets`: servers that declare tool sets, and entries skipped with the reason |
| `/api/v1/stats/hosts?limit=` | endpoints per host among dialled ones |
| `/api/v1/stats/robots` | remote servers HISTOR does not read because their robots.txt disallows it (or does not answer), and the rules that do it, with the number of servers and sites each |
| `/api/v1/stats/robots/servers?offset=&limit=` | those servers: id, name, endpoint, status, the rule and its group, HISTOR's note; the other observers' reads of each are in `/datasets/peers/unread/<id>.json` |
| `/api/v1/badges/log` · `pinned` · `changes` · `sth` | [shields.io endpoint](https://shields.io/badges/endpoint-badge) JSON for README badges |
| `/health` | liveness, store backend, tree size, whether a crawl is running, last crawl error |

- `lastRun.registryServers` counts distinct server names in the official registry at the last completed crawl.
- `lastRun.registryEndpoints` counts its remote endpoint entries at that crawl.
- `targets.listed` counts all current index entries across sources, including remote endpoints and packages. It matches the unfiltered `/api/v1/servers` total at the same point in time.
- `targets.pinned` counts current index entries that have a pinned tool set.

## Federation (AIMarket Hub)

HISTOR is an AIMarket peer: `/.well-known/ai-market.json` (signed whole), `/ai-market/v2/manifest`
(signed with the Hub's manifest canonical), and `POST /ai-market/v2/invoke` with four free
capabilities:

| Capability | Input | Result |
|---|---|---|
| `histor.check@v1` | the `/check` body | the signed `/check` answer |
| `histor.server@v1` | `{"endpoint": …}` or `{"name": …}` | up to 10 matching endpoints |
| `histor.changes_by_date@v1` | `{"endpoint":"https://dietitians.fyi/mcp","since":"2026-12-01","until":"2026-12-22"}` | [Changes, reversions and coverage gaps](changes-by-date.md) · `POST /api/v1/changes-by-date` |
| `histor.changes_by_date@v1` · 0.14.42 | `{"endpoint":"https://api.xdata.kr/mcp","since":"2026-12-05","until":"2026-12-09","tool":"naver_searchad__adgroups__update","argument":"fields","operation":"type-changed","fromType":"string","toType":"array"}` | [Find a specific argument change by operation and direction of a type change.](changes-by-date.md#find-a-change-to-an-input-argument) |
| `histor.changes@v1` | `{"limit": 1–100}` | the newest changes |

Every reply carries an interop receipt a Hub verifies against the key in `.well-known`, hybrid
Ed25519 + ML-DSA-65 when `HISTOR_PQC=1`.

## Operator

`POST /api/v1/admin/crawl` with `x-histor-operator: $HISTOR_OPERATOR_TOKEN` starts a crawl now
(202), or answers 409 if one is running. Without a configured token the route answers 503.

`GET /api/v1/admin/unlisted?days=7&limit=100` (same header) lists the hosts `/check` was asked about that HISTOR does not list, most asked first: `host`, `queries`, `days`, `first_day`, `last_day`. Only the host name of an https endpoint with a public DNS name is counted — never the path or query, the caller's address or any tool — once per address, host and day; days older than 90 are pruned. This is how the curated list (`histor/curated.json`) grows from the servers people actually use.
