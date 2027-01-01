# Operations

> 🌐 **English** · [Русский](operations.ru.md) · [Español](operations.es.md) · [Français](operations.fr.md) · [中文](operations.zh.md)

## Topology

```mermaid
flowchart LR
    NET(("internet")) --> NGINX["nginx :443<br/>histor.modelmarket.dev<br/>TLS · security headers"]
    NGINX --> APP["histor container<br/>127.0.0.1:9490<br/>read-only rootfs · cap-drop ALL"]
    APP --> PG[("histor-postgres<br/>compose network only")]
    APP --> VOL[["histor-data volume<br/>issuer.key · provider.key"]]
    APP -- "server/discover + tools/list<br/>≤ 12 workers, ≤ 2 per host" --> MCP["public MCP endpoints"]
    MON["Alien Monitor · SKOPOS"] -- "GET /health, /api/v1/stats" --> NGINX
```

## Deploy

From the monorepo root, on a laptop:

```bash
./scripts/deploy_histor.sh --remote root@histor.example.net   # syncs histor/ to /opt/histor, then deploys there
```

`.env` is never copied from a laptop: the host keeps its own. The first run creates it (random operator
token and Postgres password, mode 0600, printed by name only); later runs never rewrite it. The script
tags the running image as `histor-histor:prev`, builds and starts the new one, and puts the previous image
back if `/health` does not answer. It installs the nginx vhost from `deploy/nginx/histor.modelmarket.dev.conf`
(inside the satellite), issues the certificate with certbot if none exists, installs the nightly backup
timer (see Backups), and — if a crawl was running when it started — restarts that crawl, which with batching
loses at most one batch.

## A restart mid-crawl

A restart (a deploy, a crash, an out-of-memory kill) does not cost the crawl. Every target's result is
committed when it is in, and the next start continues the interrupted cycle:

- **What was read stays read.** The new run dials only what the cycle has not attempted yet. The cycle is
  continued however long it has been running, as long as it was making progress: only a process that was down
  for a whole `HISTOR_CRAWL_INTERVAL_S` starts a fresh cycle. (Until 2026-10-23 a cycle was dropped once its
  start was a day old: on 22 October one 42 hours and six restarts in was dialled again from the first server.)
- **Packages keep their plan and budget.** A cycle plans its packages once (asking npm and PyPI for every
  known version took 59 minutes) and keeps the plan in `crawl_plans`; a continued run takes what is left of
  it, and `HISTOR_SANDBOX_MAX_PER_CRAWL` and the classifier's budget are the cycle's, not each run's.
- **The numbers stay.** A run saves its counts every 30 seconds, so an interrupted run says what it did.
  `/api/v1/stats` reports the cycle: `lastRun` gives what every run of it committed (with `cycle.startedAt`
  and `cycle.runs`), and `crawl.progress` counts the cycle, with `thisRun` beside it.

What a restart loses is the work in flight: the batch of endpoints being read and the packages running in a
sandbox at that moment. They are read again.

`tests/integration/test_restart.py` checks this on a real process: it kills HISTOR with SIGKILL in the
middle of a cycle (endpoints and packages committed, more in flight), starts it again and finds nothing
committed read twice, no version lookups, the cycle's package budget kept and the cycle reported whole; on
SQLite and PostgreSQL. On the code before this change it fails.

## Configuration

| Variable | Default | Notes |
|---|---|---|
| `HISTOR_PROFILE` | `dev` | `prod` fails closed without the next three |
| `HISTOR_LOG_ORIGIN` | checkpoint origin (histor-tlog/2 §4.3); default = public host + `/log`. Set it once and never change it |
| `HISTOR_WITNESS_NAME` | this instance's cosigner name; default = public host + `/witness` |
| `HISTOR_WITNESS_LOGS` | JSON file `[{"origin": …, "vkey": …}]` of logs this instance witnesses; unset = witness answers 404 to every origin |
| `/etc/histor/witnesses.json` (host file, not an env var) | the witnesses `histor-witness-push` pushes the checkpoint to; absent = the push does nothing. Template: `deploy/witnesses.staging.json`. An entry is `{name, vkey, url}`; a witness that signs with a second key (Ed25519 and ML-DSA-44) lists it under `vkeys`, and both of its lines are then verified and kept. Install: `deploy/witness_push.sh` → `/usr/local/sbin/histor-witness-push`, `histor/cosign_cli.py` → `/usr/local/lib/histor-witness/cosign_cli.py` (mounted into images that predate `--witnesses-file`), the two units → `/etc/systemd/system/`, then `systemctl enable --now histor-witness-push.timer`. State: `/var/lib/histor-witness/` |
| `/etc/histor/peers.json` (host file, not an env var) | the observers HISTOR cross-checks with ([cross-check.md](cross-check.md)); absent = `histor-peers` does nothing. Copy: `deploy/peers.json`. Install: `deploy/peers_check.sh` → `/usr/local/sbin/histor-peers`, `histor/peers.py` and `histor/digest_xcheck.py` → `/usr/local/lib/histor-peers/` (mounted while the running image predates them), `deploy/histor-peers.{service,timer}` |
| `HISTOR_DATABASE_URL` | empty (SQLite) | prod: `postgresql://…` — required |
| `HISTOR_OPERATOR_TOKEN` | empty | prod: ≥ 24 characters; guards `/api/v1/admin/*` |
| `HISTOR_PUBLIC_BASE` | `http://127.0.0.1:9490` | prod: `https://…`; used in badges, feed, federation |
| `HISTOR_CRAWL_INTERVAL_S` | `86400` | registry discovery and packages; `0` = only on operator request |
| `HISTOR_REMOTE_INTERVAL_S` | `21600` | independent remote queue, six-hour target; `0` puts remotes back in the daily crawl |
| `HISTOR_REMOTE_CHANGED_INTERVAL_S` / `_CHANGE_WINDOW_S` | `1800` / `604800` | 30-minute target after at least two observed changes in seven days; [details and measured gaps](remote-polling.md) |
| `HISTOR_CRAWL_MIN_GAP_S` | `1800` | the least time after a finished cycle before the next one starts; the weekly snapshot (`deploy/export_dataset.sh`) is taken in that gap |
| `HISTOR_DECLARATION_REFRESH_S` | `3600` | how often publishers' declaration files are read between crawls ([api](api.md#declaring-tool-sets-publishers)); `0` = only at the crawl |
| `HISTOR_CRAWL_ON_START` | `1` | `0`: a fresh instance waits one interval before its first crawl |
| `HISTOR_CRAWL_WORKERS` / `_PER_HOST` / `_TIMEOUT_S` | `12` / `2` / `20` | politeness: a host with 2 000 endpoints is never hit more than twice at once |
| `HISTOR_CRAWL_LIMIT` | `0` | dev: observe only the first N endpoints |
| `HISTOR_CRAWL_BATCH` | `400` | endpoints observed, scanned and saved together; a restart loses at most one batch, and the desk shows progress as batches land |
| `HISTOR_OPT_OUT` | empty | hosts or URL prefixes left out on request, plus `opt-out.txt` on the data volume |
| `HISTOR_SIGNIN_DIR` | empty | HISTOR's own enrolments for servers that want a login ([signed-in reading](#signed-in-reading)); empty = every read is open |
| `HISTOR_CHECK_RATE_PER_MIN` / `_SCAN_RATE_PER_HOUR` | `120` / `20` | per client address |
| `HISTOR_TRUSTED_PROXIES` | `127.0.0.1,::1` | the compose file adds `172.16.0.0/12`: Docker's proxy dials from the bridge gateway |
| `HISTOR_PQC` | `0` | `1`: hybrid Ed25519 + ML-DSA-65 federation signatures |
| `HISTOR_CHECKPOINT_MLDSA44` | `0` | `1`: the log adds an ML-DSA-44 line of its own (key type `0x06`, under the checkpoint origin) to every checkpoint, beside the Ed25519 signature. The key, `checkpoint-mldsa44.key` on the data volume, is made on the first start with this on; from then on a start without that file is refused. Heads older than the key carry no such line. Needs the `pqc` extra |
| `HISTOR_RECEIPT_ISSUERS` | empty (closed) | comma-separated `did:key`s whose work-receipt anchors the receipts log accepts (`/api/v1/receipts/*`). Take a hub's DID from the `issuer` of one of its live receipts. An issuer not listed yet gets a retryable refusal, so its hub keeps the anchor queued until you add it. `docker-compose.yml` must forward it, like every variable it names |
| `HISTOR_ALLOW_PRIVATE_TARGETS` | `0` | tests only; refused under `prod` |
| `HISTOR_CLASSIFIER_MODEL` | empty | OpenRouter model id (e.g. `deepseek/deepseek-chat`, `minimax/minimax-m1`). Off unless this, a key and a budget are all set |
| `HISTOR_OPENROUTER_API_KEY` | empty | OpenRouter key (or `OPENROUTER_API_KEY`); stays in the host `.env`, never in the image |
| `HISTOR_CLASSIFIER_MAX_PER_CRAWL` | `0` | paid-call ceiling per crawl; with independent remote polling, also a shared durable ceiling per UTC day. `0` disables the classifier; cached verdicts are free |
| `HISTOR_CLASSIFIER_MODEL` / `_BASE_URL` / `_TIMEOUT_S` / `_MAX_TOOLS` | — / `https://openrouter.ai/api/v1` / `30` / `60` | the meaning-based, language-independent classifier; its verdict is advisory and never enters the signed log |

## Open-data snapshots

Once an ISO week, `histor-export-dataset` (`deploy/export_dataset.sh`, timer every 10 minutes) copies a finished crawl cycle into `/var/lib/histor-datasets/<date>/`, serves it at `/datasets/` and, with `/etc/histor-hf/` set up, uploads it to Hugging Face (tag `snapshot-<date>`). The eight newest stay on the host (`HISTOR_DATASET_KEEP`); `HISTOR_DATASET_PERIOD=month` brings back one per month. The first snapshot of each month is archived on Zenodo by hand, as a new version of the concept record: when it is written, `histor-notify` sends a Telegram message, and `histor-zenodo-reminder` (daily at 09:00 UTC) repeats it until Zenodo has that snapshot. Both read the bot token and chat from `/etc/histor-notify.env` (0600: `AICOM_ALERT_TELEGRAM_TOKEN`, `AICOM_ALERT_TELEGRAM_CHAT`); without that file nothing is sent. `histor-export-dataset --due` and `histor-zenodo-reminder --dry` say what they would do.

The cross-check with ScraperWatch's MCP tool-change log (`histor/peer_xcheck.py`) ran from this script after each snapshot until 2026-11-07. It now runs every day from the peer list, with the other observers (`histor-peers`, below), and still publishes at `/datasets/peers/scraperwatch/<date>/`. Each run compares the newest day of their log (`days` in its entry).

It checks both directions:
- **Their changes against HISTOR.** Each change in their log, path by path.
- **HISTOR's changes on their panel that they do not list.** Each one is classified, and likely misses on their side are named in the README.

`histor-export-dataset --peers` now only says where the cross-checks went.

Every day at 12:00 UTC `histor-peers` (`deploy/peers_check.sh`, `histor-peers.timer`) runs every cross-check listed in `/etc/histor/peers.json`, in throw-away containers from the service's image. The digest and fingerprint checks use the loopback API and peer files with no database access. The field-diff check uses the compose network and mounts the data volume read-only. Their settings are in their entries. `/usr/local/lib/histor-peers/peer_xcheck.py`, when installed, is mounted over the image's copy for the field-diff run. To update the digest comparison from deployed source, set `HISTOR_PEERS_DIGEST_MODULE=/opt/histor/histor/digest_xcheck.py` in the peer unit's environment. The runner mounts that file read-only. Each run is written under `.staging`, then moved to `peers/<slug>/<date>/` with `peers/<slug>/latest`; `peers/index.json` lists every observer in the file, and each entry's `aliases` become links such as `xcheck-crawlcheck → peers/crawlcheck`. Adding an observer is one entry in the file: [cross-check.md](cross-check.md). `histor-peers --peer <slug>` runs one. A source that cannot be fetched fails the unit, and what could be read is still published.

Remote polling observes samples, not every transition: A→B→A between checks is invisible. The independent remote queue does not turn package planning into 30-minute reinstallations. Backlog, host limits and failure backoff affect achieved gaps; use `remotePolling` in `/api/v1/stats`. [Interpretation limits](measurement-limits.md) distinguish configured cadence from measured coverage.

## Migrations

```mermaid
flowchart LR
    START["histor serve"] --> BOOK["CREATE TABLE IF NOT EXISTS<br/>schema_migrations"]
    BOOK --> LOOP{"revision applied?"}
    LOOP -- "no" --> TX["one transaction:<br/>statements for this backend<br/>+ bookkeeping row"]
    TX --> LOOP
    LOOP -- "all yes" --> FUT{"unknown revisions<br/>in the database?"}
    FUT -- "yes" --> STOP["refuse to start"]
    FUT -- "no" --> CONTRACT{"targets columns ==<br/>TARGET_COLUMNS?"}
    CONTRACT -- "no" --> STOP
    CONTRACT -- "yes" --> SERVE["listen"]
```

```bash
docker compose exec histor python -m histor migrate status   # backend=postgresql applied=[1, 2, 3] pending=[]
docker compose exec histor python -m histor migrate up
```

Add a revision by appending to `MIGRATIONS` in `histor/migrations.py` — never edit a shipped one —
and update `TARGET_COLUMNS` in the same change if it touches `targets`. The test suite applies the
whole list to SQLite, and to Postgres when `HISTOR_TEST_DATABASE_URL` is set.

## Backups

The log is the product, and the issuer key is its identity: a new key is a new log, and every
consistency check against the old `did:key` fails by design.

```mermaid
flowchart LR
    T["histor-backup.timer<br/>daily 14:00 UTC"] --> S["/usr/local/sbin/histor-backup"]
    S --> D["pg_dump -Fc<br/>checked with pg_restore --list"]
    S --> K["tar of the histor-data volume<br/>issuer.key · provider keys · sth-marker.json"]
    D --> B[("/var/backups/histor<br/>0700 · 2 days")]
    K --> B
    B -. "your off-host copy" .-> O[("another machine")]
```

`deploy_histor.sh` installs the timer at **14:00 UTC** (plus up to 15 minutes jitter) so `pg_dump` runs after
the daily crawl window (~19:00–07:00 UTC) and after `histor-offhost-backup` (~02:00 UTC), not during peak
crawl on the 4-core host. Run `sudo histor-backup` by hand any time. The local copies survive a
dropped volume or a botched restore, not the loss of the host — copy `/var/backups/histor` somewhere else too.

Restore the database and keys into isolated storage with the application stopped. Keep the current volumes
and checkpoint intact until the candidate is verified. For a host move, stop and disable the source
signer before enabling the destination. Remove access used by one-off copy jobs so a repeat run cannot
replace a live database or start the source service.

The matching key and database backup can both be stale. Use the independent head witness before bringing
up a restored signer. If the restored tree fails the witness check, recover the missing committed tree
data or prepare a separate origin with a new key. Keep the witness's checkpoint and the existing volumes
while investigating. The witness database and its key have their own storage and recovery procedures.

## The key and the log belong together

At every start HISTOR checks that the key on the data volume is the one the database's log was signed with,
and that the database is not older than the newest tree head that key has signed (`sth-marker.json`, next to
the key). It refuses to start, with the reason, when:

- `issuer.key` is missing but the log already holds labels — a new key would start a second log over the old tree;
- the key is not the log's key (`meta.issuer_did`);
- the database's newest head is smaller than the marker, or the tree at the marker's size has a different root;
- `HISTOR_CHECKPOINT_MLDSA44=1` and `checkpoint-mldsa44.key` is missing, or is not the key the database recorded
  (`meta.checkpoint_mldsa44_key_id`, with the first tree size it signed in `meta.checkpoint_mldsa44_from_size`) — a
  fresh key under the same origin would be a second verifier key for one log. The file sits on the data volume
  beside `issuer.key` and is in the same nightly backup.

### Independent head witness

Set `HISTOR_HEAD_WITNESS_URL` to the HTTPS base URL for the witness routes and
`HISTOR_HEAD_WITNESS_VKEY` to its pinned Ed25519 cosignature verifier. The witness app serves the routes
under `/witness/v1`. Its reverse proxy can map a different prefix to that path. Keep both settings in
the deployment config outside the log backup. Run the witness on a separate host with a persistent
data directory and no access to the log's issuer key. The reservation origin appends `/head-guard`
to the public origin. Its proposal key is `head-proposal.key` on the log's data volume.

Initialize the witness with the proposal verifier in its `known-logs.json`. Use a separate witness seed
in `witness.key` and set `HISTOR_WITNESS_NAME` to the name used in its verifier. Serve it with
`uvicorn histor.witness_api:create_witness_app --factory` behind a TLS proxy that allows the signer
to reach the two witness routes. Its SQLite commits use synchronous FULL.

For an existing log, authenticate its latest issued checkpoint and verify it extends the retained
witnessed history before seeding the reservation witness. The first request consists of `old 0`, a blank
line and a checkpoint with the same size and root signed by the proposal key under the reservation origin.
Read back and verify the resulting cosignature before enabling the guarded signer. A brand new origin
starts from the authenticated empty checkpoint. Keep the initial checkpoint in the operator record.

At startup and before signing a new head, HISTOR checks that the current tree extends the remote
checkpoint and that the witness has reached the last published head. The witness atomically reserves
the proposed root and returns its cosignature before the public issuer signs. An unavailable witness
blocks new heads. If the witness has accepted a head and its response or the local commit is lost,
the same committed tree can retry. Keep the retired signer
disabled and the witness state outside log restores. Restoring the witness to an earlier checkpoint or
running an older signer that bypasses it defeats the protection.

### Off-host WAL before signing

With an independent head witness already configured, set `HISTOR_WAL_DURABLE_SLOT` to the physical replication
slot of a PostgreSQL receiver on another host. Seed the receiver from a physical base backup, authenticate the
replication connection as the dedicated `histor_wal_receiver` role over a private or encrypted link, and verify
that WAL can be replayed before enrolling the signer. Give the primary a bounded WAL retention budget with
`max_slot_wal_keep_size` and monitor the slot's lag and disk space on both hosts.

For a seed over an intermittent link, keep the completed physical archive unchanged on the source
and transfer it with `rsync --partial --append-verify`. A retry reads the saved prefix to verify
the transfer checksum, so the file size can stay flat while the receiver reads from disk. Transfer
the `READY` marker last. The [import helper](../deploy/wal-replica/histor-wal-import) verifies the
archive checksums, extracts a physical backup and runs `pg_verifybackup` before installing the
standby data directory.

Once running, PostgreSQL resumes streaming from its retained WAL position on reconnect. If the
primary has recycled the segments the standby still needs, reseed the standby from a new physical
backup. Keep the publication gate enabled throughout recovery.

The signer samples the local WAL flush position under the log append lock (with `synchronous_commit` on it covers
every committed append; the insert position would also count uncommitted writes the receiver cannot have yet) and
requires the connected receiver for that slot to report a flush through that position before reserving the root with the witness and signing. It commits
the exact signed head as `meta.pending_durable_sth`, then confirms that the receiver has flushed the WAL through
that commit before promoting it into the public `sths` table. Each WAL check waits up to three seconds. If the
receiver goes offline, the running service can continue to serve its last published head. Remote polling asks again after two
seconds; a finished crawl asks every ten seconds for up to 30 minutes and only then fails. On retry it reuses
the staged signature and original timestamp. The deployment records the selected slot on enrollment.

During recovery, keep the signer stopped and verify that the replayed tree extends the retained public checkpoint
and the independent witness reservation. After losing the primary, the exact most recent durable head can be in
`sths` or still in `meta.pending_durable_sth`. A staged head remains private until the guarded publisher verifies
the root, witness and WAL again. Keep the nightly logical backups for recovery from logical errors and for the
issuer key and local marker.

## Monitoring

- `/health` — `crawl_running`, `last_crawl_error` (read from the runs table, so a failed or interrupted crawl
  survives a restart), `tree_size`.
- `/api/v1/stats` → `crawl.progress` while a crawl runs; `lastRun.error` after one fails.
- `/api/v1/badges/sth` turns amber when the newest head is older than two crawl intervals: the crawler stopped.
- Alien Monitor draws HISTOR as a node in the security group, fed by `/api/v1/stats`; a failed or interrupted
  last run turns it red.
- For the duration of the latest completed crawl, compare `lastRun.startedAt` and
  `lastRun.finishedAt` in the [stats API](https://histor.modelmarket.dev/api/v1/stats).
  For a resumed cycle, use `lastRun.cycle.startedAt` to include the time before the restart.

## Being a good crawler

HISTOR identifies itself (`User-Agent: histor/<version> (+https://histor.modelmarket.dev/#crawler; read-only: discover + tools/list)`),
reads the site's robots.txt first (below), then sends `server/discover`, legacy initialization when needed, and `tools/list` per observation (plus pagination), never calls a tool, follows no redirects on the MCP path and keeps at most
two connections per host. One observation has one deadline across every request and page, and the tool set is
capped at 3 MiB and 5 000 tools.

Remote targets have an independent schedule: six hours normally, 30 minutes after repeated recent changes.
These are target intervals, subject to backlog, failure backoff and host limits. `/api/v1/stats` exposes
`remotePolling` with overdue work and actual observation gaps; intermediate states can still be missed.

### robots.txt (RFC 9309)

Before an endpoint is read, its origin's `/robots.txt` is asked whether the endpoint's path is open to the
product token `histor` (`histor/robots.py`, wired into the crawler's reader). The rules are RFC 9309's:

- **Group.** The group naming `histor` (case-insensitive; several are combined), else the `*` groups, else
  no rules.
- **Match.** The path with its query, percent-encoding normalised; `*` and a final `$` as wildcards. The
  longest match decides and Allow wins a tie.
- **Fetch.** Up to five redirects followed, each through the same address checks; the first 512 KiB parsed.
  - A 4xx means no robots.txt: everything allowed.
  - A 5xx or no answer means everything disallowed.
- **Reuse.** A file is reused for 24 hours. While an origin is unreachable, the last file read from it keeps
  applying; an origin with no file that stays unreachable for 30 days is then treated as having none
  (2.3.1.4).

State per origin is kept in the `robots_txt` table (migration 019), so a redeploy changes none of this.

A disallowed endpoint gets no MCP request at all. The attempt is recorded with status `robots-disallowed`
(or `robots-unreachable`); its detail names the deciding rule and how to let HISTOR in. A server observed
before gets one signed continuity label carrying that status, and its history stays. Its page,
`/api/v1/servers/<id>` and the `note` of `/api/v1/check` say that HISTOR does not read it. Reading resumes
by itself once the site allows it, at the latest a day later:

```
User-agent: histor
Allow: /mcp
```

On 2026-11-02 this applied to about 14% of the remote endpoints listed then: 4,708 of 33,520, of which
1,489 disallow the MCP path itself and the rest an API prefix or the whole site; 1,277 more answered with
a 5xx or not at all (survey: `artifacts/histor-robots-survey-2026-11-02` in the aicom repository). Reads a person
starts for their own server (`histor tool-cost`, `upgrade_capture`) do not consult robots.txt: they are not
crawling.

A site that disallows the MCP path can still publish a server card at a path it allows; HISTOR reads it as the
operator's declaration, never as an observation (`histor/cards.py`, `docs/api.md`, "Server cards"). On 2026-11-02, 280 of the
4,359 disallowing hosts served a card listing every tool with its schema.

### Sites that ask to be paid (HTTP 402)

HISTOR pays for no read and never changes its user agent to get one: it says `histor/<version>` and `crawler`
in every request, so an operator can always tell it apart. A 402 is recorded with the reason it gives:

- **`pay-per-crawl`.** The site charges crawlers for each read: a `crawler-price` header (Cloudflare pay per crawl),
  or a body that says "pay per crawl". The detail names the price when the answer gives one.
  - The server's history stays, as for robots.txt, and its page and `/check` say that HISTOR does not read it.
  - It is asked again a day later at most; once the site lets HISTOR in, reading resumes.
  - On 2026-11-02 one such site, api.groundtruths.xyz, answered HISTOR with "Pay per crawl. $0.01 a page" (keyed on
    `crawler` in the user agent) and served two other public logs without charge
    (`artifacts/peer-xcheck-legion-atpp-2026-11-02` in the aicom repository).
- **`payment-required`.** An endpoint where every call is paid (x402: an `x402Version`/`accepts` body or a
  `payment-required` header). Also asked again a day later at most.
- **`http-402`.** Any other 402, with the server's own message when it gives one. On 2026-11-02 most of these
  were the hosting account's billing ("Payment required", "Functions are blocked - app owner lacks backend
  functions capability") or a free tier's daily cap, not a charge for reading.

An operator who wants their endpoint left out can also say so in an issue. Add the host (which covers its subdomains) or
a URL prefix to `HISTOR_OPT_OUT` (comma-separated) or to `opt-out.txt` on the data volume (one per line, `#`
comments), which is re-read at every crawl. The endpoint stays listed as not attempted with the reason
`operator-opt-out`, rather than silently dropped; labels already in the log stay, because the log only grows.

### Signed-in reading

About one remote endpoint in five answers 401: it wants a login. For a few of them HISTOR holds an account of its own,
made for this purpose and holding no data, and reads them signed in (`histor/signin.py`). The methods are the same
(`initialize`, `tools/list`, never a tool call), robots.txt still decides, and the token goes only to the endpoint it
was made for, at its one checked address, with no redirect followed. Each such observation records `access`
(`{"signedIn": true, "account": "…", "method": "oauth" | "token"}`); `/check` (`observed.access`), the server record
and page, and the dataset (`servers.signedInAs`) say whose view the tool set is. Another account or plan may be shown
more or fewer tools.

- **Where.** `HISTOR_SIGNIN_DIR`: one JSON file per endpoint, named by the SHA-256 of the endpoint, mode 0600, in a
  directory mode 0700 that the service can write (it renews tokens in place, under a lock) and nobody else can read.
  Unset, every read is open, as before. Keep it out of backups that leave the host, or encrypt them.
- **Enrolling** is done by the owner of the accounts, on a machine with a browser, never by the service:
  `python -m histor signin --dir DIR add <endpoint> --account "<public description>"` runs the MCP authorization flow
  (RFC 9728 metadata from the 401, RFC 8414 server metadata, RFC 7591 dynamic registration as a public client,
  authorization code with PKCE S256 and the RFC 8707 resource indicator) with a redirect to `127.0.0.1:8765`, saves the
  tokens and reads the endpoint once to show its tool names. A server without dynamic registration (Asana, Box) takes
  a client registered by hand in its developer console, with the redirect URI `http://127.0.0.1:8765/callback`:
  `signin add <endpoint> --client-id <id> --account …` asks for the client secret without echo (empty for a public
  client), skips registration and authenticates at the token endpoint the way the server's metadata allows
  (`client_secret_post`, else `client_secret_basic`); the secret is kept in the enrolment file for renewals. A server
  that takes a fixed token instead is enrolled with `signin token <endpoint> --account …`, which reads it without echo. `signin list` shows the enrolments without
  secrets; `signin check <endpoint>` reads one; `signin remove <endpoint>` deletes one. Copy the directory to the host,
  owned by the service's user, then `histor reobserve <endpoint>` for a first reading now.
- **The account description** is public: it is shown with every reading. Name the service, the plan and that the
  account holds no data ("HISTOR's free Notion workspace, no pages"). Never enrol a person's own account.
- **Renewal.** An access token due within two minutes, or refused with a 401, is renewed once with the refresh token
  (rotated tokens are saved at once). A refused renewal, or a fixed token the server refuses, is `signin-expired`: the
  enrolment has to be made again; the server keeps its last list and its history, as for any failed read, and the read
  is retried at most a day later.

## Package sandbox

Most MCP servers people run are npm or PyPI packages that their client starts on their own machine (`npx -y …`, `uvx …`): there is no endpoint to dial. HISTOR observes them on a separate host that installs the package and starts it under [gVisor](https://gvisor.dev) — a kernel written in user space, so the package talks to gVisor rather than to the host's kernel. gVisor is open source by Google under the [Apache License 2.0](https://github.com/google/gvisor/blob/master/LICENSE); HISTOR runs it, it does not ship it.

**What one observation does** (`histor/sandbox/histor_observe.py`, stdlib only):

1. Install under gVisor with `npm --ignore-scripts` or `pip --only-binary=:all:`. A PyPI package that only ships an sdist is reported as `no-wheel`. The `histor-fetch` bridge can reach public IPv4 HTTP/HTTPS and the two configured DNS resolvers. Its firewall blocks connections to the host, private and special-use ranges, other interfaces, forwarded published ports, and IPv6. The observer requires a fresh root-owned firewall verification for the exact Docker network ID before starting an install.
2. Run, under gVisor's tracing runtime (`runsc-trace`): an internal network with no route out whose only resolver is the observer's DNS logger, read-only root, the package's own writable copy, `/tmp` a 64 MB tmpfs, an unprivileged uid, no capabilities, no new privileges, 512 MB memory with swap off, one CPU, 256 processes, no environment beyond `PATH`/`HOME`. HOME holds decoy credentials (SSH keys, cloud, registry and Git tokens, a wallet, shell history) and the working directory a decoy `.env`. The observer speaks MCP over stdin/stdout: `server/discover`, `tools/list` (legacy: `initialize`), then each of up to 15 tools once with canary arguments built from its schema (an address on `histor-trap.invalid`, a path to a decoy note) — inside the sandbox, against nothing real — then kills the container. npm install scripts, skipped at install, run on their own in a traced stage first.
3. Answer: the version, its integrity hash, the image digest, a status (`ok`, `exited` — most often a server that needs a key or a path to start —, `install-failed`, `no-entry-point`, `no-wheel`, `timeout`, `protocol`) and the tools.

It refuses to run if `runsc` is not a Docker runtime rather than fall back to plain `runc`.

**Behaviour (observer 3).** gVisor writes syscall traces outside the sandbox. DNS records queried names and redirects A answers to the private trap gateway. HTTP, HTTPS and SMTP traps record recipients and synthetic secret payloads without forwarding traffic. The trap CA is mounted as a public certificate only. Protocols or schemas the observer cannot inspect leave explicit incomplete coverage.

The internal network is `histor-observe` (10.231.0.0/24). The root-owned firewall redirects gateway ports 25/80/443/587 to listeners 18025/18080/18443/18587 **only from `br-histor-obs`**, before Docker's published-port rules. Existing nginx and mail services retain their ports. The bridge can reach only DNS and these traps; forwarding, host SSH and the observer API are blocked. A root-owned health record is refreshed only after checking the exact rules and network configuration. Without a fresh verified record, the observer refuses traced execution.

All process file/network activity remains evidence, including PID 1. npm uses `/dev/null` as its own user configuration and disables its update notifier; the planted `.npmrc` remains available for package code. Socket creation distinguishes local netlink from outbound `sendto` activity. Missing paths, destinations or truncated evidence are incomplete. Container address discovery retries transient Docker timeouts within a 30-second bound.

**Whose evidence a trap record is.** A record counts for a run only if its connection opened while that run's
container held the address (from its `State.StartedAt`) and it does not carry another run's tag. Every placeholder
HISTOR plants or passes carries the run's 12-hex tag (`canary-<tag>@histor-trap.invalid`, `histor-canary-ssh-<tag>`,
`histor-envkey-<tag>` …). Docker gives a freed address to the next container, and a connection the previous holder
queued can be accepted after the next one started: such a record is shown as another run's traffic and leaves the
run incomplete (`foreign-run-traffic`), never as this run's recipient, decoy or key destination. Incomplete reasons
add up (`dns-unrecorded` and `foreign-run-traffic` together); a run with none is clean, so "the observer could not
fully account for this run" never reads as "clean". Suggested by a reader of the 12,915-server survey; observer
`gvisor-trace/8`.

**A placeholder in a tool definition.** A server may write the placeholder it was given into its own definitions: a
tool named after the key, a default in a parameter description. The value carries the run's tag, so the same version
would show another tool list at every reading (two of the thirteen changes within one version on 31 December 2026).
In the report the definitions (`tools`, `instructions`, `serverInfo`, and the tool names in the call outcomes) show
the word `placeholder` in place of the tag (`histor-envkey-placeholder`); on the wire and in the trap records the
value keeps its tag.

**Which versions.** A version with successful, complete observer-3 evidence is cached. New versions, incomplete observations and older observers are retried, ordered by oldest attempt so popular failures cannot starve unobserved packages. `HISTOR_SANDBOX_MAX_PER_CRAWL` caps work per crawl. Sandbox infrastructure errors are not clean package results. Details and acceptance evidence: [observer 3](behaviour-v3.md).

**The same version again.** What a version installs can change: every install resolves its SDK and schema libraries anew, and in the dependency study of 30 December 2026 the same version served another tool list in 38 of 150 packages once they had moved. With `HISTOR_PACKAGE_REPEAT_DAYS` and `HISTOR_PACKAGE_REPEAT_PER_CRAWL` both above 0, a crawl installs afresh up to that many packages whose last good run is older than that many days, oldest first, after everything else that is due and ahead of never-observed packages. Both are 0 by default. A list that moved is recorded as a change between one version and itself, with the libraries that moved. A package that no longer starts with today's libraries turns into a failure, as it would for anyone who installs it today.

**Set up the sandbox host** (Ubuntu 24.04, Docker, `nftables`):

```bash
# gVisor from Google's signed apt repository, pinned to one release
curl -fsSL https://gvisor.dev/archive.key | gpg --dearmor -o /usr/share/keyrings/gvisor-archive-keyring.gpg
#   fingerprint 6F1D F85E 3A71 C249 18E7  27D5 6FC6 D554 E32B D943 (The gVisor Authors)
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases 20261005 main" \
  > /etc/apt/sources.list.d/gvisor.list
apt-get update && apt-get install -y runsc nftables
runsc install && systemctl reload docker      # a reload, not a restart: running containers stay up

# the observer: user, network, images, TLS, token, systemd unit, firewall rule for HISTOR's host only
HISTOR_CALLER_IP=<HISTOR host IP> ./histor/sandbox/install.sh
```

`install.sh` prints the certificate's SHA-256 and ends with a self-test that must say `"gvisor":true` (the kernel inside reads `4.19.0-gvisor`). The token is generated once in `/etc/histor-sandbox.env` and never printed; copy it to HISTOR's host `.env` without displaying it. On HISTOR's host:

```bash
HISTOR_SANDBOX_URL=https://<sandbox host>:9443
HISTOR_SANDBOX_TOKEN=<from /etc/histor-sandbox.env>
HISTOR_SANDBOX_CERT_SHA256=<printed by install.sh>
```

HISTOR pins the certificate: it checks the fingerprint before it sends a byte, token included. Two traps found while setting it up: on a user-defined Docker network gVisor cannot reach Docker's embedded DNS (`127.0.0.11`), so the install stage gets its own `resolv.conf`; and Docker's default `--memory-swap` doubles the memory limit — a 900 MB allocation passed a 512 MB container until swap was set equal to memory. Logs: `journalctl -u histor-sandbox`.

**Throughput.** `HISTOR_SANDBOX_SLOTS` in `/etc/histor-sandbox.env` (default 2) is how many packages the sandbox host runs at once — each takes up to 1 GB while installing and 512 MB while running; set HISTOR's `HISTOR_SANDBOX_CONCURRENCY` to the same number. `HISTOR_SANDBOX_MAX_PER_CRAWL` caps the versions one crawl runs. One observation takes 13–60 s end to end, so three slots run about 500 packages an hour.

### Several sandbox hosts

One HISTOR spreads packages over up to **8** sandbox hosts. The first is `HISTOR_SANDBOX_URL` / `_TOKEN` / `_CERT_SHA256` with `HISTOR_SANDBOX_CONCURRENCY`; the others are `HISTOR_SANDBOX_2_URL` / `_TOKEN` / `_CERT_SHA256` / `_CONCURRENCY` … up to `HISTOR_SANDBOX_8_*`. A package goes to whichever host has a free slot, round-robin, so a faster host simply takes more. When a host fails as infrastructure — unreachable, wrong certificate, `busy`, gVisor missing — the package is tried once on another host and the failing host rests for 60 s: it is used again sooner only when no other host has a free slot. A package's own result (`exited`, `install-failed`, `timeout`, …) is never retried elsewhere: every host runs the same observer, so another host would say the same. Only when both attempts fail is the failure recorded as HISTOR's own (`sandbox-error`), never as a label about the package. Registry questions (latest version, provenance, publisher) are asked by HISTOR itself, not by a sandbox.

**The limits, and why.**

| Limit | Value | Why |
|---|---|---|
| Hosts | 8: `HISTOR_SANDBOX_URL`, then `_2_` … `_8_` | Every host runs strangers' code and keeps its own verified firewall, token and certificate on the same gVisor release and observer; past eight that upkeep costs more than the throughput gives. `HISTOR_SANDBOX_9_URL` stops the start. |
| Slots per host | 1–8: `HISTOR_SANDBOX_N_CONCURRENCY`, equal to that host's `HISTOR_SANDBOX_SLOTS` | One slot takes up to 1 GB while installing, then 512 MB and one CPU while running: eight slots already need a 16-core, 16 GB machine. A higher number is cut to 8. |
| In flight, all hosts together | 12 by default: `HISTOR_SANDBOX_MAX_SLOTS`, at most 32 | Each observation holds one of HISTOR's crawl workers (`HISTOR_CRAWL_WORKERS`, 12) for up to `HISTOR_SANDBOX_TIMEOUT_S` and may buffer a 32 MiB answer in HISTOR's 768 MB container. Twelve continuously occupied slots at 13–60 s per package imply about 700–3,300 observations per hour before scheduling and retry overhead. Going past 12 means raising `HISTOR_CRAWL_WORKERS` and `HISTOR_MEM_LIMIT` as well. |

HISTOR also refuses to start with a half-configured host (a URL without its token or pin), with extra hosts but no first one, or with one URL listed twice: a silently dropped host would look like a slow crawl, not like a typo.

**Adding a sandbox host, in order.**

1. **Check the machine.** Ubuntu 24.04 with Docker on x86-64; per slot about 1.5 GB of free memory and one core. The observer needs the subnet `10.231.0.0/24` and the ports 9443, 18025, 18080, 18443 and 18587 for itself — both commands must print nothing:
   ```bash
   ip route | grep '10\.231\.'
   ss -ltn | grep -E ':(9443|18025|18080|18443|18587)\b'
   ```
2. **Install gVisor** from Google's repository, pinned to the same release as the other hosts (see "Set up the sandbox host" above), then `runsc install && systemctl reload docker`.
3. **Copy the observer from the same commit as the other hosts.** Every host must run the observer version HISTOR expects (`HISTOR_SANDBOX_OBSERVER`): a host on another version would make its packages' evidence differ.
   A check that pins the observer by its SHA-256 needs the new hash in the same step. Ours is MOMUS's daily quality run (`observerSha256` in `/etc/momus-quality/config.json` on its host): with the old pin every behaviour case ends incomplete and the run fails. `install.sh` prints both hashes when the observer changed.
   ```bash
   rsync -a histor/sandbox/ <sandbox host>:/opt/histor-sandbox/
   ```
4. **Install as root**, opening 9443 to HISTOR's host only:
   ```bash
   sudo HISTOR_CALLER_IP=<HISTOR host IP> /opt/histor-sandbox/install.sh
   ```
   It prints the certificate's SHA-256 and ends with a self-test that must say `"gvisor":true`. Without ufw, open 9443 to HISTOR's IP alone in the host's or the provider's firewall.
5. **Size it.** Set `HISTOR_SANDBOX_SLOTS` in `/etc/histor-sandbox.env` for the machine, then `systemctl restart histor-sandbox`.
6. **Give the host to HISTOR**, in its `.env`, under the next free number. Each host has its own token; move it without displaying it:
   ```bash
   ssh <sandbox host> "sudo sed -n 's/^HISTOR_SANDBOX_TOKEN=/HISTOR_SANDBOX_2_TOKEN=/p' /etc/histor-sandbox.env" \
     | ssh <HISTOR host> 'cat >> /opt/histor/.env'
   ```
   and add the rest by hand:
   ```bash
   HISTOR_SANDBOX_2_URL=https://<sandbox host IP>:9443
   HISTOR_SANDBOX_2_CERT_SHA256=<printed by install.sh>
   HISTOR_SANDBOX_2_CONCURRENCY=<that host's HISTOR_SANDBOX_SLOTS>
   ```
   With more slots, raise `HISTOR_SANDBOX_MAX_PER_CRAWL` too — otherwise a crawl observes the same number of packages, only sooner.
7. **Restart HISTOR with the new `.env`:** `./scripts/deploy_histor.sh --remote <HISTOR host>`. It recreates the container (the `.env` on the host is kept) and starts again a crawl the restart interrupted; what that crawl already committed stays, and the versions not yet observed are next.
8. **Check every host from HISTOR**, over the same pinned channel the crawl uses:
   ```bash
   docker compose -p histor exec -T histor python -m histor sandboxes
   ```
   One line per host: number, address, slots, observer, `gvisor`, `trace`, `observeNetwork`, `ok`. It exits non-zero when any host is not ready — unreachable, wrong pin or token, or another observer version. Tokens are never printed.
9. **Watch the first crawl.** `/api/v1/stats` shows `crawl.sandboxHosts` (hosts configured) and, once the crawl ends, `lastRun.sandboxHosts`: by host number, how many packages each observed and how many times it failed. On a sandbox host: `journalctl -u histor-sandbox`.

**Observe one target again, now:** `docker compose -p histor exec -T histor python -m histor reobserve pypi:ipinfo-mcp-server` (one or more endpoints or target ids). It takes the path a crawl takes — sandbox or MCP client, WARDEN, the commit, the label chain, a security event — and attaches the observation to the crawl in progress, or else to the last one, so no one-target run becomes the public last run. A package gets what its record says it asked for (placeholders, start argument, runtime). Use it to replace a record that is wrong now instead of waiting for a crawl to reach it; the old observation stays in the history.

**The images stay on the host.** The images packages run in (`histor-node:22`, `:24`, `histor-python:3.12`, `3.13`, `3.14`) are used only while a run lasts, so to a cleanup they look unused: on 2 November a disk cleanup removed them, and on 7 November they went again on one host after a test run there, and every npm and PyPI observation on that host failed with `Unable to find image`. `install.sh` therefore installs `histor-sandbox-images` (`sandbox/sandbox_images.sh`). It holds each image with a small container (`histor-sandbox-hold-…`: `sleep`, no network, no capabilities, 16 MB), so `docker image prune -a`, `docker system prune -a` and `docker rmi` without `-f` refuse to remove it, and `histor-sandbox-images.timer` runs it every 2 minutes to rebuild an image that is missing anyway and move its holder to it. `histor-sandbox-images check` prints each image and whether it is held, and exits non-zero when one is not; each repair is in `journalctl -t histor-sandbox-images`. Do not remove the holders: they cost nothing, and without them the next prune takes the images.

**A container Docker cannot remove is removed by root.** Each stage of an observation removes its container within minutes. Under gVisor a killed sandbox can leave its containerd shim waiting for an exit that never comes: Docker then shows the container as running, `docker rm -f` hangs, and the `docker run` client waits for ever. On 12 November one package did this on both sandbox hosts; the two containers stayed 30 hours and made the nightly backup hang. The observer runs unprivileged and cannot end a shim, so `install.sh` installs `histor-sandbox-reap` (`sandbox/sandbox_reap.sh`), run as root by `histor-sandbox-reap.timer` every 5 minutes: a `histor-<id>-<stage>` container created more than 15 minutes ago is removed with `docker rm -f`, and if Docker cannot, its shim is killed and it is removed again. `histor-sandbox-reap --dry-run` lists such containers; each removal is in `journalctl -u histor-sandbox-reap`, and the unit fails when one stays. The same timer deletes the folder of a run whose observer was killed half-way, once it is a day old and no container, mount or process belongs to it.

**A new observer version:** update every host first (`install.sh` again from the new commit — it is idempotent), check with `histor sandboxes`, and only then raise `HISTOR_SANDBOX_OBSERVER` on HISTOR. `HISTOR_SANDBOX_OBSERVERS_VALID` lists older observers whose ok, complete observations still count (default `3,4`: observer 5 adds modern MCP discovery; earlier complete successful observations remain valid); their failures run again ahead of never-observed packages, with at least half of a crawl. An ok, complete page traced by a reader before `gvisor-trace/9` (which could not see renames and links) is traced once more, sharing that half with the failures. **Removing a host:** delete its four lines and restart HISTOR; the numbers do not have to be contiguous.

### Host clock

The public instance's host gets no NTP answer from `ntp.ubuntu.com`, Ubuntu's default, nor from 20 other public
servers tried on 2026-11-28 (UDP 123 times out; the host has no IPv6 route); `time.cloudflare.com` answers. With the
default alone systemd-timesyncd ran for 11 days without one reply and the clock fell 15.9 s behind, which is the
time the log writes into tree heads and labels. `deploy/timesyncd-aicom-ntp.conf` →
`/etc/systemd/timesyncd.conf.d/10-aicom-ntp.conf`, then `systemctl restart systemd-timesyncd`. Check:
`timedatectl show -p NTPSynchronized --value` says `yes` and `timedatectl timesync-status` shows a packet count
above zero.
