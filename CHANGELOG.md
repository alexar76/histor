# Changelog

## 0.14.43 — 2027-01-02

- **The PyPI build's ruff check passes.** `monthly/page.py` used a backslash in an f-string, which
  ruff rejects for the package's Python 3.11 floor. Tag v0.14.42 exists and stays; this is the
  version that publishes.

## 0.14.42 — unreleased

The optional [external evidence index](docs/changes-by-date.md#external-reports) attaches attributed
ScraperWatch records to dated answers. Coverage, verdicts and the transparency logs remain unchanged.

[Find a specific argument change](docs/changes-by-date.md#find-a-change-to-an-input-argument)
by name, operation and direction of a type change. HISTOR checks full tool sets against the
recorded digests. Missing data stays visible. History queries can page through older evidence
and read a frozen predecessor with an optional read-only PostgreSQL connection. Related
addresses and computed differences across logs are separate from recorded changes.
Malformed protocol responses now have bounded diagnostics without automatic downgrade.

## 0.14.41 — unreleased

[Find edits to a single tool](docs/changes-by-date.md#find-the-edit-to-one-tool) with
`tool` and optional `field` on all date interfaces. Schema changes include paths,
operations and selected structural values. The filter runs before the overview
limit. Missing details leave a negative result inconclusive.

An issuer or provider key already at mode `0600` can be loaded on a read-only
volume. Broader permissions still require a successful correction before use.

## 0.14.40 — unreleased

[Tool history by UTC date](docs/changes-by-date.md) is available through
`POST /api/v1/changes-by-date`, the free signed capability `histor.changes_by_date@v1`
and MCP `histor_changes_by_date`. A comparison needs a server and a start date.
It includes intermediate changes, recorded times and limitations of the evidence.

## 0.14.39 — prepared 2027-01-01

These changes are included in 0.14.40. On 1 January 2027 at 17:16 UTC, the
[PyPI release API](https://pypi.org/pypi/aimarket-histor/0.14.39/json) returned 404 for 0.14.39.
Version 0.14.38 reached PyPI on 31 December 2026 at 18:40 UTC from a monorepo checkout using
an account token. Its files have no build attestation. The monorepo's `publish_pypi.sh` now
blocks direct uploads of aimarket-histor. Future releases require Trusted Publishing with
PEP 740 attestations.

- **Servers that want a login can be read with HISTOR's own account.** About one remote endpoint in five in the
  registry answers 401, among them the servers of GitHub, Notion, Linear, Stripe and Sentry: an open read never sees
  their tools. `histor signin` enrols an endpoint once, through the MCP authorization flow (protected-resource
  metadata, dynamic client registration, authorization code with PKCE S256, resource indicator) or with a fixed token,
  and the crawl then reads it signed in, with the same methods (`initialize`, `tools/list`, never a tool call). The
  token goes only to that endpoint, and is renewed in place when it runs out. Each such reading records whose view it
  is (`access`: `signedIn`, `account`, `method`), shown in `/check` (`observed.access`), on the server's record and
  page, and in the dataset (`servers.signedInAs`); another account or plan may be shown more or fewer tools. A refused
  renewal is `signin-expired`, HISTOR's side to mend, never a change of the server. Off unless `HISTOR_SIGNIN_DIR` is
  set (operations.md, "Signed-in reading"). Migration 030 adds the nullable `observations.access` and a partial index
  over the signed-in rows only. For servers without dynamic client registration, `signin add --client-id` uses a client
  registered by hand in the service's developer console, asks for its secret without echo, and sends it the way the
  server's metadata allows. The curated list gains the official servers of Asana (V2) and Box, both of that kind,
  marked `signIn`.
- **A finished crawl waits for the off-host WAL receiver instead of failing.** With `HISTOR_WAL_DURABLE_SLOT` set, a
  head is signed only after the receiver on the other host has the WAL. Remote polling asked again when the receiver was
  behind; the crawl did not, and one late answer after the last package failed the whole run, to be started again from the
  registry an hour later (1 January 2027: 03:18 and 04:29 UTC, no entry lost). It now asks again every 10 seconds for up
  to 30 minutes, then fails as before. The rule itself is unchanged: no head is published before the receiver has it.
- **A label over a set read signed in says whose view it is, inside the signature (MTL/1 revision 1.4.0).** The labels
  of the first signed-in reads (1 January 2027, 09:12 UTC) said "this server advertised exactly these tools", and whose
  view it was stood only in `/check`, the server record and the dataset. Observation, pattern-scan and continuity labels over
  such a read now carry `mcpTrustLabel.access` (`signedIn`, `account`, `method`), and their `scope` says the set is the
  one advertised to HISTOR's signed-in account and that another account or plan may be shown more or fewer tools. A
  continuity label whose prior was read with other access carries `priorAccess` and says a difference may be one of
  view. A signed-in read whose chain label names other access gets its continuity label at that read, so the forty
  servers first labelled on 1 January 2027 are named at their next read. No digest and no verdict changes.
- **A path closed by robots.txt is no longer recorded as read signed in.** The crawl does not ask such a path at all, but
  the observation of an enrolled server carried `access` anyway (Linear and Sentry, 1 January 2027). It now carries none.
- **The scanner vendors WARDEN 0.46.0 (was 0.43.5); live since 1 January 2027, 16:09 UTC.** Pattern scans now use static
  scan ruleset 26. The rules and guards are the same 49; what changed is the reading of schemas: an instruction whose
  words are separated by line breaks, tabs or control characters is matched as the sentence a model reads. It can only
  add a match. The pattern-set and record-set digests are new, so every server gets a new pattern-scan and name-threat
  record at its next read. On 16,000 tool sets from production nothing was removed, 12 sets gained a match, and no set
  without a `block` match got one. Three sets gained a further `block` match; all three are false in substance, a
  sample configuration in the schema of a tool that audits such files. No change in HISTOR's own code. Record:
  `artifacts/histor-warden-0460-2027-01-01/` in the monorepo.
- **The three capabilities on `/ai-market/v2` say what they return.** They published `{"type": "object"}`. The manifest
  now names the members of each answer and which of them are always there, and a test reads them back from real answers.

## 0.14.38 — 2027-01-01

The version on PyPI before this one is 0.14.33; everything listed since comes with this release.

- **"A planted secret was sent" now means a planted secret, by name.** The sandbox's traps marked a request when its
  body held `histor-canary-`, the prefix of several planted secrets. HISTOR also calls each tool with the words
  `histor canary <tag>`, and a server that makes an address or an id of a name writes them as `histor-canary-<tag>`.
  All 18 packages marked by 31 December 2026 were read by hand and all 18 were this: none had sent a secret. The trap now
  matches each planted secret itself and reports the files it came from (`decoysSent`, on the request and on the
  phase). That also adds the ones the prefix never matched: the npm and GitHub tokens, the AWS key id, the Docker login,
  the database address in `.env` and the Solana key. It looks in the request's address as well as its body, and
  behind gzip, percent, base64 and hex encoding. Request headers are still not looked at.
- **The 18 records are traced again, once,** ahead of ordinary work, pinned runs (`mcp<2`) included. Until then the SARIF
  export turns a mark that names no file into a note, where it was an error with severity 9.5. The sandbox hosts take the
  new `histor_sink.py` before the service takes this version; the observer file is unchanged, so MOMUS's pin stays.

## 0.14.37 — not published

- **The signed malware list: Datadog's dataset instead of OpenSourceMalware.com, and no silent loss of a source.** The
  hourly job published the list without its second source from 00:09 UTC on 31 December 2026, because a missing
  folder counted as an empty source. It now publishes nothing when OpenSSF is short, keeps the last records of a
  reporting source that breaks, and sends one message a day until it is mended. The signer refuses a list in which a
  named source has no line in npm or PyPI, or whose counts do not match its lines. The page, `llms.txt` and `docs/api.md`
  name the sources and their licence. In the service image only one line of `/datasets/` changes.
- **`/watch` starts with what works for anyone: following servers for free.** The page showed a form with a
  disabled "Pay by card" button and the line "card payment is not configured on this instance
  (HISTOR_STRIPE_SECRET_KEY)": the name of a setting, to a visitor who can change none. The free way, one feed address
  for the servers you use, was a single sentence with a link to the documentation. The page now opens with it: paste
  server ids (or the addresses of their pages), press one button, and get the Atom feed address and the cursor API
  address for those servers, each with a copy button. Nothing is stored: the list lives in the address. The team
  plan follows. Its form, price and button are drawn only where a card can be charged; elsewhere one sentence says
  that card payment is not open yet and that delivery to a team's endpoint runs as a pilot.
- **The public answer names no setting.** `GET /api/v1/watch/plan` (`card.closedReason`) and the 503 of
  `POST /api/v1/watch/subscriptions` say "card payment is not open on this instance yet". Which setting is missing or
  wrong goes to the service log, by name and never by value.

## 0.14.36 — not published

- **A placeholder key no longer makes a tool list look changed.** A server that asks for a key is started with a
  placeholder that carries the run's tag, and some servers write it into their own definitions: a tool named after the
  key, a default in a parameter description. Each reading of the same version then recorded a change: two of the
  thirteen changes within one version on 31 December 2026, the first night such versions were read again. The sandbox
  now reports `tools`, `instructions`, `serverInfo` and the tool names of the call outcomes with the word
  `placeholder` in place of the tag (`histor-envkey-placeholder`). On the wire and in the trap records the value keeps
  its tag, which the traps need to tell runs apart. A package that did this gets one more recorded change at its next
  reading, to the fixed form, and none after that. An observer change: MOMUS's pin moves with it.
- **A server only the previous log knew keeps its page and its record.** Log v2 lists what the registry lists from
  the switch on, so a server that left the registry before 20 December 2026 is in none of its tables. From that day
  `/s/{id}` and `GET /api/v1/servers/{id}` answered 404 for it: on 30 December 2026 that was 3,478 of the 78,546 servers
  the original log had pinned, 1,009 of them with recorded changes. One was the public example
  (`/s/236eb5f0481cc99c`) that the GitHub profile, the README, the MCP security course, the school lesson and this
  desk's own sample button link to. Such a server is now answered from the original log: its whole record, with `log`
  (the original's origin) on the record and on every row of `timeline`, `changes`, `labels` and `extrasChanges`,
  `server.thisLog` and `server.badgeText` null (the badge text counts days up to the moment of reading, which a closed
  log's record cannot) and `predecessor.included` true. `?at=` gives the original's answer for that moment, marked
  the same way; `?event=` names one of the record's changes. Only ids the imported final snapshot names are asked
  about; an id neither log knows is 404 as before and no request leaves. When the original cannot be read just now
  the answer is 503 with `Retry-After: 300`, not 404.
- **The page of such a server says whose record it is**, in five languages, and links only to the log that holds it.
  This log has no feed, check, badge, card comparison or proof for the server, so those controls are left out; labels
  link to the original's API and are not checked against this log's key. `?approval_relaxing`, `/card`, `/cost`,
  `/fingerprints` and the badge stay 404 for it.
- **A proof link follows the log that issued the label.** On a server both logs know, the newest change can be the
  original's; its "Inclusion proof" button asked this log for the original's label and got 404.
- Tests: nine in `tests/test_successor_instance.py` (the record and its marks, the page and what it must not link, a
  named change, `?at=`, an unknown id that asks nobody, an unreadable predecessor, an instance without a predecessor,
  a malformed record).

## 0.14.35 — not published

- **Every package run says which SDK and schema libraries it installed.** A server's tool definitions are partly written
  by its SDK or framework, and an install resolves that anew each time. In the dependency study of 30 December 2026
  (`artifacts/version-lab-studies-2026-12-30` in the monorepo), 38 of 150 working packages served another tool list at
  the same package version once their dependencies had moved: titles added, the description text rewritten, an
  `execution` member, a renamed `_meta` key. The sandbox now reports the resolved versions of `mcp`, `mcp-types`,
  `fastmcp`, `fastmcp-slim`, `pydantic`, `pydantic-core`, `@modelcontextprotocol/sdk`, `@modelcontextprotocol/server`,
  `@modelcontextprotocol/core`, npm's `fastmcp`, `zod` and `zod-to-json-schema`, and each run keeps them in
  `launch.libraries`.
- **A change names the libraries that moved.** `libraries` on a change is the list of `{name, from, to}` the two installs
  resolved differently; `[]` when both runs reported their libraries and none differs, `null` when a side did not report
  them (a remote server, an older run). It is in the change API, in `/cost`, and on the server's page, which also says
  when the package version did not change. Migration 029 adds the column; older changes stay `null`.
- **A package with a complete record can be installed again at an unchanged version.** A version that ran well with an
  incomplete behaviour record already comes round in the retry rotation (31,086 of 34,311 good package pages on
  30 December 2026); one with a complete record was never run again, so HISTOR's list for it was the list of the day
  it was first installed. With `HISTOR_PACKAGE_REPEAT_DAYS` and
  `HISTOR_PACKAGE_REPEAT_PER_CRAWL` both above 0, a crawl installs afresh that many packages whose last good run is
  older than that many days, oldest first, with the same start as before. A list that moved is a change between one
  version and itself. Both settings are 0 by default: nothing changes until an operator sets them.
- **A check for authors: does my published version still serve the list of its release day?**
  `examples/mcp-same-version-ci/` and `/assets/mcp-same-version-ci-v1.zip`: one script, standard library only. `capture`
  starts a server on stdio after a fresh install and saves what it lists with the SDK versions that install resolved;
  `compare` sets a fresh capture against two from the release day and names the tools and libraries that differ. Exit
  0, 1 or 2. `/integrations` has it under "Check a published version against its release day". Tried in a gVisor
  sandbox on `mcp-server-time` 2026.12.25.
- **The two study datasets of 30 December are listed.** `/datasets/` and `/llms.txt` link
  `mcp-dependency-drift-2026-12-30` and `mcp-read-only-tools-2026-12-30`; until now they could be reached by address only.

## 0.14.34 — not published

- **Changes from the previous log carry their delivery links again.** Since the log switch of 20 December a server's
  record holds the previous log's changes too, but `deliveryLinks` were added only to this log's own rows, so the
  vet402 link next to `histor_check` and `warden_scan` was missing from every change before that day. They are now
  added after the two lists are joined. Links are still made only for tools with a paid route on modelmarket.dev.

## 0.14.33 — 2026-12-28

- **The PyPI build's ruff check passes.** `examples/mcp-upgrade-ci/` had an extra blank line after
  each import block (I001) and two `zip()` calls without `strict=` (B905). Tag v0.14.32 exists and
  stays; this is the version that publishes.

## 0.14.32 — 2026-12-27

- **`/datasets/malware/`: known-malicious npm and PyPI packages as one signed file.** `deploy/malware-list/` rebuilds
  WARDEN's list every hour from OpenSSF malicious-packages and OpenSourceMalware.com (through the Vulnesis database,
  until November Vulnetix) and signs it with the log's key, type `warden.malware-list/v1`. It is a host job in
  throw-away containers from the service's image, without a network; the service does not change. A list that lost
  more than a fifth of its packages is not published. WARDEN 0.45.0 reads it.
- **A server that has never changed says 0.** On the page a reader without scripts gets, "Changes on record" (and
  "Observations", "Tools") showed an empty cell when the number was 0. Seen on the live pages after 0.14.30 went out.
- **The statistics page counts the official registry, and only that, under its name.** `/mcp-statistics` and
  `/api/v1/mcp-statistics` counted every listed entry, and the log also lists HISTOR's own collection of servers
  the registry does not carry (`curated.json`, nearly all npm and PyPI packages). On 25 December the page said the
  official registry lists 134,587 servers in 145,558 entries; the registry's were 104,117 servers in 115,087
  entries, and 30,471 entries were from the collection. The "packages" group was 67,004 entries, 30,424 of them
  from the collection, so its outcomes, its median and its change rate were not the registry's either. The
  `registry`, `remote` and `packages` figures are now the registry's; the collection is a group of its own,
  `outsideRegistry`, and the page says how many such entries there are and that none is in its figures.
- **A week is counted again once it is over.** The unfinished and the finished week shared one cache entry and the
  age test used the asker's time limit: read on Sunday afternoon, the partial numbers were served for up to 24
  hours after midnight as the finished week (`complete: true`, the weekly page, the statistics table and the Atom
  feed, whose entries are not supposed to change), and the count was not kept.
- **`/security-feed.xml?watch=…` holds the watched servers' events.** It took the newest 200 events of the whole
  log and applied the watch inside that window, so one event of a watched server followed by 250 events of others
  gave a feed with no entry. It now returns the newest 50 events of the watched servers.
- A tool set that differs across the log switch counts as "changed in the last 30 days" only while the switch is
  inside those 30 days; undated, every such server would have been a fixed part of that figure from about
  20 January 2027.
- A package whose first registry listing is in a form HISTOR does not read (another transport, a bad name) is read
  under the next listing; it was marked "observed under another name" and run under none, and our own entry for
  it was dropped as well.
- A tool set without a digest (a number with no IEEE double) no longer keeps the pattern-match counts of the set
  before it: they are unknown, as for a set that fails the subject rules.

## 0.14.31 — 2026-12-25

- **A package that starts only with the old MCP SDK is in the baseline and in `/check`.** `mcp` 2.0.0 renamed what
  servers written for 1.x import, and a PyPI package that asks for `mcp` with no upper bound exits on a fresh install.
  Of 12,815 PyPI packages this log had run by 25 December, 3,499 did. The crawl already runs them once more with
  `mcp<2` and the server page shows the result, but the signed daily file left them out and `/api/v1/check` answered
  `not-observed`. Both now compare with that second run where HISTOR has no other reading, and say so: `pins:
  ["mcp<2"]` in the row and in `observed`, and a sentence in the note. No label is issued for it, so there is no
  `firstPinned`, `unchangedSince` or `changes`; `lastStatus` stays `exited`, what a fresh install gets.

## 0.14.30 — 2026-12-25

- **A server's page tells its whole history.** Since the switch to the second log on 20 December the page a crawler,
  a link preview or an assistant reads (`/s/<id>` without scripts, and its description) counted from the switch: a
  server with 37 recorded changes since 5 December said "8 changes on record since 2026-12-20". The first observation,
  "unchanged since" and the number of changes now run across both logs, as `/api/v1/servers/<id>` already did, and
  a line under them says what the earlier log holds and links to its record. Link previews of these pages are
  fetched several hundred times a day.
- **A tool list is not cut short for its number of pages.** HISTOR stopped after 50 pages (64 in the sandbox,
  50 in `clients/python/histor_baseline.py` and in `histor tool-cost`), so a correct server that pages a long list
  in small steps stayed "partial" on every read. Pages that carry tools are bounded by the tool and byte budgets
  already in force; a server that sends more than 20 pages without a tool is stopped (`MAX_EMPTY_PAGES`). The
  baseline client now also refuses an empty or repeated page cursor and a list of more than 5,000 tools, and the
  sandbox observer and `tool-cost` refuse a cursor that comes back: a list that cannot be read to its end is never
  compared as if it were whole.

## 0.14.29 — 2026-12-24

- **A program can check a list of servers without being turned away.** `/api/v1/check` took 30 lookups a minute from one
  address. On 24 December a directory's collector asked about 162 packages at less than one a second and 46 were
  refused with nothing but "slow down". The limit is now 120 a minute (`HISTOR_CHECK_RATE_PER_MIN`), the pace the
  nginx in front allows; fresh scans stay at 20 an hour. A refusal carries `Retry-After`, the seconds until there is
  room, and names the signed daily file, which answers for every server and package at once. The shipped nginx
  configuration refuses with 429 as well, not 503, and allows a burst of 30.

## 0.14.28 — 2026-12-24

- **The baseline says who else read the same tool set.** HISTOR is one reader, and a client that meets another list
  cannot tell a server that changed from one that treats this client apart. Three other observers (mcpwatch, MCP
  Transparency Log, CrawlCheck) publish the digest of every list they read, and the daily cross-check already keeps
  their files. Each row now names in `observers` those whose newest reading of the endpoint, at most seven days old,
  is the row's set; `observersOther` holds the digest of those that read another set since `unchangedSince`. The
  signed header names the files used with their SHA-256: HISTOR signs what the files said, not how others read. The
  client answers `observers`, those who got the very list you got, and its command line counts them. A missing or
  broken file leaves its observer out and never stops the baseline. The file's type stays `histor.baseline/v1`.

## 0.14.27 — 2026-12-24

- **The baseline says which annotations a server showed.** The tool-set digest covers names, descriptions and
  schemas. `readOnlyHint` and `destructiveHint`, which a client uses to decide whether to ask a person before a call,
  are outside it, so a server that showed one caller other hints still answered `same`. Each row now carries
  `annotationsDigest`: SHA-256 over the RFC 8785 text of `{"tools":{<name>:{"annotations":<value>}}}` for the tools
  that carry annotations, `null` when the set was read and none does, and no member where the log has no record (a
  reading taken over from the first log, or a set too large to keep whole). `histor/extras.py` computes it from the
  stored extras, whatever scheme the log writes its extras digests in. The client answers `annotations: same`,
  `different` or `not-recorded` beside `match: same`; its command line prints `different-annotations`, exits 1 and
  does not pin such a server in LiteLLM. Titles, icons and `_meta` are not compared. The file's type stays
  `histor.baseline/v1`: a reader that does not know the member ignores it.

## 0.14.26 — 2026-12-23

- **`/mcp-statistics` no longer makes a reader wait.** Its numbers take about five seconds to count on the production
  log. They were kept for six hours in the page cache, so the first reader after each six hours, after every restart
  and after every emptying of that cache (crawlers fill it) waited; several readers at once each counted separately.
  The numbers now live outside the page cache (`histor/kept.py`): they are counted while the server starts, an old
  value is returned at once while one background thread counts the next, and a failed count keeps the old value.
  `generatedAt` on the page and in `/api/v1/mcp-statistics` says when the shown numbers were counted.

## 0.14.25 — 2026-12-23

- **A reading from before the log switch still counts.** Log v2 reads every server and package itself, and on its third
  day 20,363 packages were still in its queue: `/check` answered `not-observed` for them and the first baseline left
  them out, though HISTOR had read them days earlier. Until a log has its own reading of an endpoint, its
  predecessor's last one is used, with its own date and `log: "predecessor"`, in `observed` and in the baseline's
  rows. A remote server's old reading is used for 30 days, a package's without a limit.

## 0.14.24 — 2026-12-23

- **A signed daily baseline.** `/datasets/baseline/histor-baseline.jsonl.gz`: the current tool-set digest of every server
  and package HISTOR has read (48,178 on the first day, 5 MB), with the earlier sets, under one header signed by the
  log's key. A gateway that pins definitions compares its first sight of a server with it on its own machine; HISTOR
  is not told which servers are asked about. `histor/baseline.py` writes it, `deploy/baseline.sh` publishes it at
  04:40 UTC, `clients/python/histor_baseline.py` verifies and compares, and can check a LiteLLM proxy's servers before
  pinning them (run against LiteLLM 1.115.0). WARDEN reads it with `scan --histor-offline`.
- **`/check` knows the set a server had before the log switch.** A list the predecessor log read last, and this log
  never did, was answered `different` ("differ from every set HISTOR has observed"). It is `previously-observed` now,
  with `seenBefore.log: "predecessor"`.

## 0.14.23 — 2026-12-23

- **Weekly numbers no longer restart at the log switch.** From 20 to 23 December `/weekly/{week}`, its JSON and the feed
  counted log v2's own records only: 0 changes for every week before the switch, 503 servers for 2026-W51, and every
  server "read for the first time" after it. A successor log now imports, once, what its predecessor recorded week by
  week (`histor lineage import-predecessor-weeks`, a document made by `deploy/predecessor_weeks.py` from the frozen
  database). Weeks before the switch are the predecessor's; the week of the switch is both logs together, a server that
  changed in both counted once; only servers the predecessor did not know count as new. `logs` in the JSON names the
  logs counted. `/api/v1/stats` `changes.last24h`, `last7d` and `last30d` include the predecessor's records too.
- **MCP server statistics**: `/mcp-statistics` and `/api/v1/mcp-statistics`. How many servers the registry lists, how
  many remote endpoints answer an anonymous client, what share changed their tool definitions in the last 30 days, and
  the last weeks. Remote endpoints and packages apart, hosts with more than 1,000 endpoints left out of the remote
  figures and named. Updated every six hours.
- **The predecessor's records are kept in memory by size.** 0.14.22 kept up to 4,096 of them as objects; a record is up
  to 1.2 MB of JSON, and log v2 reached its 3 GiB memory limit in 27 hours. They are now kept compressed, 64 MiB at most.
- **Cross-checks read an observer's file up to 64 MB.** The limit was 16 MB, and MCP Transparency Log's daily list was
  16.5 MB on 2026-12-22, about 1,000 rows more each day: within days its comparison would have ended in an error.
  `deploy/peers_check.sh` takes `HISTOR_PEERS_RUNNER_MODULE`, as it does `HISTOR_PEERS_DIGEST_MODULE`, to run an
  updated `histor/peers.py` without a new image.

## 0.14.22 — 2026-12-22

- **A server's record holds its whole history.** `GET /api/v1/servers/{id}` on a successor log includes the
  predecessor's timeline and changes after its own, so a client needs no second request: the predecessor's rows of `timeline` and
  `changes` carry `log`, the origin of the log they come from, after this log's rows, which stay as they were (at most 100 timeline rows and 20
  changes, as before). With `?at=` before this log's first read, the predecessor's timeline around that moment is
  included the same way, and its `labelsAt` fill keys this log has none for. `predecessor.included` says whether the
  rows are in; `false` means the predecessor could not be read just then, and the record is served as before with
  this log's rows. Only servers named in the imported final snapshot are asked about (`histor.predecessor_reader`).
  The frozen predecessor's answers are kept in memory; a failed read is retried after five minutes. Labels and
  change ids from the predecessor resolve as before: `/api/v1/labels/{id}` falls back to it, and change ids of up to
  six digits route to it. The desk shows those rows in the timeline, greyed, instead of loading them on a click.

## 0.14.21 — 2026-12-22

- **A server's history reads across the log switch.** Log v2 started its own history on 2026-12-20, so its
  `firstPinned`, `unchangedSince` and `changes` began at the switch, and readers that compare HISTOR over time saw every
  server's history restart that day (CrawlCheck's daily comparison, 2026-12-21). A successor log now imports, once,
  what the predecessor held about each server when it was frozen, from the predecessor's signed final snapshot:
  `histor lineage import-predecessor-servers --snapshot DIR --log-did DID` checks the manifest's signature under the
  predecessor's key, that it names this log as successor, and the digest of `servers.jsonl.gz` (migration 028,
  `predecessor_servers`). The fields readers already use then carry the whole history, in the server list and record,
  `/api/v1/check`'s `observed` and the subregistry's `observed` block: `firstPinned` is the earliest pin in either log;
  `unchangedSince` is the predecessor's when this log first read the same set and recorded no change since; `changes`
  adds the predecessor's (plus one when the set moved across the switch). `thisLog` keeps what this log alone
  recorded, and the record's `predecessor` adds the predecessor's own values beside its link. Labels, proofs, change
  ids, timelines and snapshots stay per log: the earlier timeline and changes are still read from the predecessor
  (`predecessor.record`, change ids of up to six digits). A log without an import answers as before.
- **The cross-check reads across the switch too.** `histor.digest_xcheck` judges a peer's read from before the log's
  first one against the predecessor's timeline (`predecessor.record?at=`), instead of against nothing. On CrawlCheck's
  feed of 2026-12-21: agree 231 → 525, no HISTOR reading 510 → 14, disagree 46 → 29.

## 0.14.20 — 2026-12-21

- **MCP tool annotations.** `tools/list` of `histor mcp` / `uvx aimarket-histor` now says what each tool does to the
  world: `histor_changes` and `histor_server` are read-only; `histor_check` is not (with `contribute: true` it adds
  one to the public count of endpoint, digest and day, and it may record a fresh scan), but it is not destructive and
  says so (`destructiveHint: false`; MCP's default is true), and it is not idempotent. All three carry a title and
  `openWorldHint: true`. VerifyMCP (2026-12-21, 0.14.15) marked `histor_check` down for the missing `destructiveHint`.
  The MTL/1 tool-set digest is unchanged (annotations are extras); the tool-extras digest changes.
- **Servers for Chinese readers come first in Chinese.** `/zh` is a page in Chinese that lists the servers meant for
  Chinese readers (registry title or description with Chinese characters and no Japanese kana, or an endpoint host
  under `.cn`; `histor.audience`), servers with a tool set on record first, each linked to its Chinese server page.
  The page is in the site map. `GET /api/v1/servers?audience=zh` puts those servers first, and the desk asks for that
  when its language is Chinese. On a copy of the live database from 2026-12-14, 629 of 131,356 listed servers matched.
  Baidu sends more readers to HISTOR every week; until now they saw the same list as everyone else.

## 0.14.19 — 2026-12-20

- **Snapshots know the log's lineage.** A frozen log's snapshot says it is the log's final one, and a successor log's
  snapshots say their history starts at the switch and link the predecessor's final snapshot
  (`HISTOR_DATASET_PREDECESSOR_SNAPSHOT`). Both are in the signed manifest (`lineage`) and in the card; a log without a
  lineage writes the same snapshot as before.
- **`HISTOR_DATASET_MODULE_FORCE=1`** (`deploy/export_dataset.sh`) mounts the host's `dataset.py` even when the image
  has one, so a snapshot fix reaches the next export without recreating the service.
- **The open-data page links Research & Adoption** (`/datasets/research/`: papers citing HISTOR, verified
  integrations, related IETF work), and its citation link no longer names a fixed range of snapshots.
- **Sample requests** (2026-12-21): `histor.changes`, `histor.check` and `histor.server` publish three
  `representative_queries` each in the v2 manifest; hubs rank search by them and ARD registries index them.

## 0.14.18 — 2026-12-20

- **vet402 lookups fit its free allowance.** Since December vet402 answers `402` (`keyless_daily_limit`) after 100
  key-less checks per IP and UTC day. HISTOR asked again every five minutes after a failure, and two instances on one
  host spent the allowance, so the delivery links on change rows dropped. It now refreshes every six hours, stops a
  round at the first `402`/`429`, keeps the records it had, and waits for the next UTC day.
- **`HISTOR_VET402_API_KEY`** (optional, a free vet402 key, sent as a bearer token) is not under that cap.
  **`HISTOR_DELIVERY_LINKS=0`** runs no lookups: the frozen original instance sets it, since its pages are no longer
  served.

## 0.14.17 — 2026-12-20

For log v2 (`logs.modelmarket.dev/log/v2`) to take over histor.modelmarket.dev from the original log
(`histor.modelmarket.dev/log`) on switch day; nothing changes for an instance whose origin is on its own public host.

- **The checkpoint and tiles follow the origin, not the public base.** The tiles path is the origin's path (`/log/v2`
  for log v2) whatever `HISTOR_PUBLIC_BASE` is, and `/api/v1/issuer` names `https://<origin>/checkpoint` and
  `https://<origin>/` when the origin is on another host. Before, a successor published under the original's public
  base would have served its tiles under `/log` and named the original's checkpoint as its own.
- **`HISTOR_WITNESS=0` runs no witness.** No `/witness/v1`, no witness in the issuer, no `witness.key`. The successor
  sets it, so HISTOR's witness name and key (and the logs it witnesses, such as Canari) stay with the original instance.
- **A server's record points to its history in the predecessor log.** With `HISTOR_PREDECESSOR_BASE` set and the
  predecessor leaf in the log, `/api/v1/servers/{id}` carries `predecessor` (`origin`, `record`: the predecessor's
  record of the server; with `?at=` it asks the same moment there). Above the timeline the desk offers the earlier
  readings and shows the predecessor's timeline in place; without script the link opens the record. Server ids are
  derived from the server, so the id is the same in both logs. Null otherwise.

## 0.14.16 — 2026-12-19

- **The remote gap figures cover readable endpoints only.** `remotePolling.lastGapMeanSeconds` and
  `lastGapMaxSeconds` in `/api/v1/stats` are now measured over endpoints whose last read succeeded. New fields:
  `readable`, and `failing` (`total`, and `byStatus` by the status of the last read). On 2026-12-19 the mean read
  15.1 hours, yet the 30,946 readable endpoints on the normal cadence were read every 6.0 hours (90 % within 6.5),
  and the 2,500 frequent ones every 0.5 hours. The mean was pulled up by 36,000 endpoints that fail on purpose-built
  backoffs: 15,416 want a login (HTTP 401), 13,353 are closed to HISTOR by robots.txt, the rest are gone or broken.
- **A login or a robots.txt refusal is asked once a week after three in a row** (`HISTOR_REMOTE_REFUSED_INTERVAL_S`,
  default 604800; 0 keeps the daily cap). Those endpoints were asked every day, about 29,000 requests a day that could
  not succeed until the owner changed something. The first two refusals keep the usual backoff, and one good read
  returns an endpoint to the normal cadence.
- **A host name that does not resolve is `dns`, not `blocked-address`.** `blocked-address` now means only what it
  says: an address HISTOR must not connect to (private, loopback, cleartext). 216 endpoints of `server.smithery.ai`,
  whose name no longer resolves, read as blocked addresses. `netguard.UnresolvedHost` is a subclass of
  `BlockedAddress`, so every other caller refuses such a host as before.

## 0.14.15 — 2026-12-17

- **Lint only: import order in `histor/lineage.py` and `histor/signed_revisions.py`**, and in the host backup script
  `deploy/histor_offhost_backup.py`, which also uses `datetime.UTC`. `ruff check .` failed on these five findings,
  and the CI of the GitHub repository stops at that step: its runs of 14 and 17 December never reached the tests.
  No behaviour changes: the two package modules import the same names from the same modules. Versions 0.14.5 to
  0.14.14 were not uploaded to PyPI (it holds 0.14.4), so for a PyPI install the entries below are new as well.

## 0.14.14 — 2026-12-16

- **A mass host never gets the faster change-watching interval** (`HISTOR_REMOTE_HOT_HOST_MAX`, default 50, 0 = no
  limit). An endpoint that changes twice in a week is read every 30 minutes, but a host serving more endpoints than the
  limit keeps the normal interval for all of them, and their changes are not even counted. On 2026-12-15 one gateway
  had 2,075 of its 2,225 endpoints "hot": 4,150 reads an hour asked of one host against the roughly 700 the per-host
  limit allows, so 2,001 of the 2,082 overdue reads were that host's, while every other server was at most a few
  reads behind. Its changes (9,799 a day) were the same few lists flipping. The list of mass hosts is recounted every
  ten minutes, not on every read: the thread that stores reads is HISTOR's busiest.

- **The scanner vendors WARDEN 0.43.5 (was 0.39.0); live since 2026-12-17 05:58 UTC.** Pattern scans now use static
  scan ruleset 25: two more advisory notices, `TOOL_DEF_CONVERSATION_EXPORT` (a tool asks for the conversation or the
  user's own words as an argument) and `TOOL_DEF_USER_BYPASS` (a tool tells the model not to ask or tell the person).
  Neither blocks, and no blocking rule changed. The pattern-set and record-set digests are new, so every server gets
  a new pattern-scan and name-threat record at its next read. On 16,000 tool sets from production the two scanners
  gave the same block matches and no removed match; 437 sets got one of the new notices. No change in HISTOR's own
  code. Record: `artifacts/histor-warden-0435-2026-12-17/` in the monorepo.

## 0.14.13 — 2026-12-14

- **A remote read and its schedule update commit in one transaction**, and the remote lane asks the queue for four
  batches at a time. A thread profile of production on 2026-12-14 showed the read workers idle 93 % of the time while
  the one thread that stores the results was busy 92 %, mostly waiting on the database: the observation's commit
  (18 %), the queue query (15 %) and the schedule's own separate commit (13 %). `RemoteSchedule.record_in` runs inside
  `Crawler._commit`; the separate `record` remains for sandbox and internal errors and for legacy observations.

## 0.14.12 — 2026-12-14

- **A remote run keeps its read pool fed** (`HISTOR_REMOTE_RUN_S`, default 60, 0 = one batch per run as before). A run
  was one batch of twice the workers, and the next began only after the slowest server of the batch answered, so the
  pool idled on the tail of every batch (2026-12-14: 96 reads took 23 s with 48 workers). Now, whenever a read
  settles, the run takes more due targets from the queue until the budget has passed, then finishes the reads it
  started. Targets taken in the run are not taken twice; the per-host limit still holds, because targets in flight
  keep their host's places in the queue. While a run lasts, a head is signed every `HISTOR_REMOTE_PUBLISH_EVERY_S`.

## 0.14.11 — 2026-12-14

- **Event-stream lines are split in linear time** (`McpReader._read_sse`). Each chunk re-scanned the whole pending line
  byte by byte in Python and copied the buffer, so a tools/list sent as one large `data:` line in small chunks was
  quadratic under the GIL (480 KB: 4.5 s, 2.5 MB: about two minutes on a laptop). On 2026-12-14 a 30-second GIL profile
  of production had one such read holding the GIL 87 % of the time, stalling the other reads of the remote lane. The
  buffer is now a `bytearray`, line ends are found with `find` from where the last search stopped, and lines are cut
  off the front in place. Line handling (LF, CRLF, CR, a CR at a chunk edge, the size cap) is unchanged.

## 0.14.10 — 2026-12-14

- **One TLS client context for every outbound read** (`histor/tls.py`). httpx built a new context, loading the whole
  CA bundle under the GIL, for each client; HISTOR opens one per read (server card, robots.txt, the MCP observation,
  declared tool sets, signed revisions). In a 60-second profile of the nightly crawl on 2026-12-13, 28 % of samples
  were in `ssl.create_default_context`; the crawl and the remote lane share the process, and remote runs slowed from
  2–3 s to 15–18 s, leaving 9,562 servers overdue by 05:30 UTC. A client now costs 0.14 ms instead of 9 ms here. The
  context is the one httpx would build (`SSL_CERT_FILE`, `SSL_CERT_DIR`, else certifi), so what is trusted is unchanged.

## 0.14.9 — 2026-12-13

- **The next read after a good one is spread by ±10 % of the interval** (`HISTOR_REMOTE_SPREAD_PCT`, default 10, 0 =
  exact). Next times were exactly read time + 6 h, so the 46k servers read in the catch-up of 2026-12-13 came due
  again as one wave: up to 3,200 in ten minutes against about 2,450 read. The offset is a hash of the server and the
  read time, so it is reproducible. Failures, 429 pauses and the paid/login floor keep their exact backoffs.

## 0.14.8 — 2026-12-13

- **Lineage leaves tie a log that ends to the log that follows** (histor-tlog/2 §3.4). `histor lineage successor`
  appends, as a log's last leaf, a signed statement naming its successor's origin and keys with a checkpoint the
  successor signed; after it the log appends nothing. `histor lineage predecessor` appends to the successor the
  predecessor's final checkpoint with the witness cosignatures verified on it. Both check every signature before
  issuing, refuse a second leaf of the same kind, and have `--dry-run`. Made for the switch from
  `histor.modelmarket.dev/log`, forked on 2026-12-08, to `logs.modelmarket.dev/log/v2`.

## 0.14.7 — 2026-12-13

- **A differing signed statement is re-read before it stands.** When a server's signed statement differs from what
  HISTOR last read and that read is older than the statement's check, the server moves to the front of the remote
  queue at the hourly statement check. `/api/v1/declared` adds `observedAt`, `issuedAt` and `readBeforeStatement`, and
  `/declared` says when a reading predates the statement and a new one is queued. On 2026-12-13 servers of HISTOR's
  own operator showed as differing for half a day on reads two days old while they agreed.

## 0.14.6 — 2026-12-13

- **Choosing the next remote batch no longer ranks the whole queue.** Each batch of 48 ranked every due server by
  host with its full target row: 27k pages read and 30 MB sorted on disk per batch (0.7 s on 2026-12-13, Postgres at
  150 % CPU with 44,673 servers overdue). The batch is now drawn from a prefix of the schedule in the same order, widened
  until it is full, and only the chosen rows are read whole: 77 ms on the same data. The choice is the same row for row
  (tested against the former query on random queues with a dominant host, host back-offs, delisted and hot servers).

## 0.14.5 — 2026-12-13

- **Remote polling keeps pace with off-host WAL durability.** With `HISTOR_WAL_DURABLE_SLOT` set, a head waits up to
  three seconds for the off-host receiver. When it did not answer in time, the remote lane treated the batch as a
  failure and paused for a minute, although the batch's observations were stored and the head was published on the
  next attempt. On 2026-12-13 that cost half of every hour (90 pauses in three hours) and left 46,642 of 63,787
  remote servers overdue, so signed declarations were compared with day-old observations. The lane now retries after
  two seconds, and signs a head at most every `HISTOR_REMOTE_PUBLISH_EVERY_S` (30 s) and when its queue runs dry
  instead of after every 24-server batch: each head is a witness reservation and a WAL wait.
- **The WAL gate waits for the flush position, not the insert position.** The insert position also counts WAL of
  transactions that have not committed, and its last partial page is not flushed even on the primary until something
  commits, so the receiver could not reach it and the three-second wait timed out whenever a write transaction was
  open. With `synchronous_commit` on, the flush position covers every committed append; the guarantee is unchanged.

## 0.14.4 — 2026-12-10

- **Guard HISTOR's signing key against a stale restore.** Set `HISTOR_HEAD_WITNESS_URL` and
  `HISTOR_HEAD_WITNESS_VKEY` to require a pinned witness on a separate host. The witness verifies the
  Merkle consistency proof and reserves each new root before the issuer signs it. Startup refuses a
  restored tree that falls behind the witness or follows a different branch. A witness outage
  blocks new signed heads. The local marker also checks the tree root at its recorded size when the
  database has grown. See the [operator setup and restore procedure](docs/operations.md#independent-head-witness).
- **Servers closed to HISTOR by robots.txt are counted, named and shown with other observers' reads.** On 2026-12-09
  robots.txt kept HISTOR out of 11,349 of 63,051 remote servers (18%, on 9,519 sites); none of those files names
  HISTOR, every rule is in a `User-agent: *` group. HISTOR keeps following RFC 9309 and says so out loud:
  `GET /api/v1/stats/robots` gives the count and the rules (with servers and sites per rule), and
  `/api/v1/stats/robots/servers` lists the servers. The cross-check names such a row `histor_robots` instead of
  `histor_no_digest`, with the rule. Each `digest` run of `histor.peers` now also writes
  `/datasets/peers/unread/<id>.json`: every other observer's newest digest of a server HISTOR leaves alone, which the
  server's page shows as theirs, unsigned by HISTOR (`deploy/peers_check.sh` swaps the folder in whole).
- **docs/who-checks.md** (five languages): the observers, witnesses, implementations and specifications that check
  against HISTOR or name it, each linked to their own publication.

- **Cross-checks: mcpwatch is the fifth observer.** mcpwatch (mcpwatch.io) asked to join in
  [histor#15](https://github.com/alexar76/histor/issues/15). It reads the remote servers of the registry once a day
  and publishes one MTL/1 digest per server, computed with the reference implementation of mcp-tool-set-digest. One
  entry in `deploy/peers.json` (`method` digest, `max_rows` 1000: its file of about 33,000 rows is compared in 37
  daily parts), a row in `docs/cross-check.md` and its translations. No code change.

## 0.14.3 — 2026-12-09

- **A proof that needs a tree node the log does not hold is refused with 410, not 500.** After the host move of
  2026-12-08 the nodes under positions 4,418,706 to 4,419,347 could not be recovered (record:
  `artifacts/histor-host-move-2026-12-08`). The tree above them is whole and the witnesses cosign it, but an inclusion
  proof for the 146 labels at 4,418,560 to 4,418,705, or a consistency proof from a size inside 4,418,561 to
  4,419,347, cannot be built. `GET /api/v1/labels/{id}/proof`, `/api/v1/log/proof/inclusion` and
  `/api/v1/log/proof/consistency` now answer `410` with "this proof needs a tree node the log no longer holds".
- **A witness can be paused in the witnesses file.** `"paused": "<why>"` on an entry keeps it in the file and out of the
  runs; each run prints the reason and does not fail for it. For a witness that holds a checkpoint this log cannot
  extend: witness.gdbsecurity.com follows the log by itself and took a checkpoint of the history abandoned on
  2026-12-08, so every push to it came back 422 and failed the run while six others cosigned. It is paused in
  `deploy/witnesses.staging.json` until its operator resets it.

## 0.14.2 — 2026-12-06

- **vet402 delivery links.** A worker attaches the vet402 record of a paid call to the public change it concerns
  (`POST /x402/histor-check`, `/x402/warden-scan`), and the server page decorates its changes through it. Live since
  2026-12-06 ~19:00 UTC (rollout record in `artifacts/histor-vet402-rollout-2026-12-06`).
- **The labels that speak for a past moment.** `/api/v1/servers/<id>?at=<time>` now also returns `labelsAt`: the
  observation and continuity labels of the latest read at or before that time (`atOrBefore`) and of the first read
  after it (`after`), however far back; the server page lists the newest 50 labels only. A record of one call (an
  AMEP interpretation record, a WARDEN call record) names a time, not a label, and is checked against the read
  before it: a read says what was served when it was made, and between two reads the log says nothing. The worked
  example's `pair_in_label.py` takes `--server <id> --at <time>` in place of a label id and prints the gap. Proposed
  for AMEP's MCP binding, whose verifier may report such a check beside its verdict. Docs: labels and cross-check
  (en, ru, es, fr, zh). Tests on SQLite and Postgres.

## 0.14.1 — 2026-12-05

- **Labels carry the extras digest (MTL/1.3).** Observation and continuity labels now say
  `toolSet.extras`: the extras digest of the set read (annotations such as `readOnlyHint`, titles, `_meta`, vendor
  members; mcp-tool-set-digest/1 §8.1), or `none`. A continuity label also carries the prior label's as
  `priorExtras`, and its scope says whether they are equal; the verdict stays about the MTL/1 subject. An annotation
  that moves while the definitions hold gets a continuity label at the read that saw it, not at the next interval;
  `_meta` and vendor members wait for the interval. Until now the witnessed log bound the definitions and none of
  the hints: a tool could switch `readOnlyHint` from false to true with nothing in the log saying so (asked on the
  AAIF Security & Privacy list, 2026-12-04). Labels name `profileRevision` 1.3.0; package runs keep recording the
  digest-rules revision 1.2.0, so no declined package is run again for it.
- **`histor sarif npm:<name>|pypi:<name>`: HISTOR's run of a package as SARIF 2.1.0**, for ledgers that record other
  tools' results against an artifact digest (Canari's `canari-ingest-sarif`). It verifies the signed `/api/v1/check`
  answer under HISTOR's issuer, names the artifact only where it is unambiguous (npm: the version's tarball, checked
  against `dist.integrity` and hashed with SHA-256; PyPI: the `*-none-any` wheel, PyPI's digest; platform-only wheels
  are refused unless `--artifact-sha256` is given), and writes pattern matches and behaviour as results with
  `security-severity` (block tier ≥ 7.0, advise tier < 7.0; a decoy sent 9.5, an environment key sent 8.5), an
  incomplete trace as a notification, and the signed check document in the run's properties.
- **The witness can know other logs from a file on the data volume**: `HISTOR_WITNESS_LOGS` is now passed through
  the compose file (empty by default).

## 0.14.0 — 2026-12-03

- **Server search for an agent picking a server: `sort=steady` and `fields=all`.** `/api/v1/servers?sort=steady` puts
  pinned servers with no block-tier match, read fine the last time, with the fewest tool-set changes and pinned the
  longest first (the default `sort=changes` keeps the old order); `fields=all` also searches the registry
  description. The answer names its `sort`. modelmarket.dev's `find_server` tool reads it.
- **Who declares, publisher pages, the week in numbers.** `/declared` (and `/api/v1/declared`) lists the servers
  whose publisher declares a tool set, signed statements first, each with whether it agrees with HISTOR's reading.
  `/p/<namespace>` is one publisher's servers. `/weekly/<year>-W<week>` counts a week of the log (changes, servers
  changed, how many with no version moving, first listings and readings), with `/weekly/feed.xml` and
  `/api/v1/weekly/…`. All three are in the sitemap; server pages carry schema.org data and link to their publisher.
- **`/check`: `target.toolCount`.** The count that is in `observed.toolCount`, also among the target's facts.
- **`histor declare` prints a README badge line** for each endpoint or package of the entry HISTOR observes.
- **The registry listing is written in batches** (500 rows a transaction). One transaction for the daily harvest
  held every row of `targets` for minutes and a remote reading committed meanwhile was lost to the statement timeout.
- **A registry version published after the daily harvest is taken within the hour**, and a server card that lists
  other tool names than the endpoint's own card names is not recorded as that endpoint's declaration.
- **Deploy: a monthly Kaggle version of the dataset** (`deploy/upload_kaggle.sh`), started for the first snapshot of
  a calendar month.

## 0.13.1 — 2026-12-01

- **Hardening of the web pages.** The prerendered server page and card pass through an allowlist sanitiser
  (`bleach`, new dependency) before they enter the page shell; the `/watch` page takes its language only from fixed
  literals; the remaining CodeQL findings in `app.py` and `subregistry.py` are closed. No change for API clients.
- **For search engines.** Server pages are titled "<name> MCP server: tools and change history" with the facts of the
  record first in the description (five languages); `robots.txt` keeps crawlers off labels, journeys and badges, and
  JSON under `/api/` and `/badge/` answers with `X-Robots-Tag: noindex`.

- **Cross-checks: a live counter, a read in another protocol revision, and a gateway counted apart** (histor#13,
  1 December 2026). `differ_numbers_only`: HISTOR saw the server change within the window and each of those changes
  only replaced numbers in tool descriptions (read from the server record's `changes`, then the change feed back to
  the window). Of the 38 `disagree` rows with MCP Transparency Log on 28-30 November, it takes 6 of 29 November's
  gateway.pipeworx.io rows; on 28 November the gateway's change also added a tool, so those rows stay `disagree`.
  `differ_other_revision`: a source row may carry `protocol_version`; a different digest read in another revision
  than HISTOR's, with no HISTOR reading in that revision, is reported as that. The report counts `disagree` rows by
  endpoint host (`disagree_by_host`), so the 25 gateway rows of 28 November are one line.

- **Cross-checks: two causes that are not disagreements get their own answer.** The comparison of 29 November with
  CrawlCheck's feed gave 25 `disagree` rows; 21 were timing (HISTOR read these servers every 10 to 25 hours and the
  feed records a change when it happens), and 3 of the other 4 had a cause the comparison could have named.
  `agree_other_revision`: the other observer's digest is exactly the set HISTOR read from the server after
  `initialize`, which the server record now carries as `otherRevision` (the members `/check` gives; null when there is
  no such reading or it equals the log's). com.scentverdict/fragrances lists one set to a handshake client and another
  to 2026-07-28. `histor_no_digest` now also covers a read made while HISTOR's own attempt gave no digest and no
  later one is in the window: family.polypad/polypad began to disallow its endpoint in robots.txt on 28 November
  15:24 UTC, and two lists CrawlCheck read that night were set against HISTOR's last digest from before. A failed
  attempt between two successful ones changes nothing. The fourth row stays `disagree`: a digest of 17 November equal
  to what HISTOR read by handshake until 29 October, which nothing HISTOR holds for that day confirms.

## 0.13.0 — 2026-11-29

- **`/check` says which sets the publisher declares, and whether yours is one of them.** `publisherDeclares` (`count`, `sets`, and `includesYours` when a set was sent) lists every set the server's publisher itself declares: registry entry, the file it points at, a statement signed with its registry key; never a server card. When the set sent is not among them, the note says so, and, when one set is declared with no condition (what `histor declare` writes), names the two causes: the server changed after the last declaration, or it serves something its publisher did not publish. Sets declared only for conditions leave room for others, such as a launcher without its runner. A client can ask by name alone and compare its own digest; WARDEN's `wrap --histor-declared` does that before a privileged call. The server page says whether what HISTOR reads is a set its publisher declares (`#declared`), in five languages. The publisher's word set against HISTOR's own reading; no label in the log.

- **`histor declare`: the tool-set digest into server.json, in the publish step.** Reads the server (`--url`, `--stdio`, `--tools`, as `histor tool-cost`), computes its MTL/1 contract digest and writes `{"mtl": "1", "sets": [{"digest", "count", "when"?}]}` under `_meta["io.modelcontextprotocol.registry/publisher-provided"]["dev.modelmarket.histor/tool-sets"]` (`--write`; prints the block otherwise). Replaces the set under the same condition, keeps the others and `url`, keeps the file's order and indentation, and refuses a result `histor/declared.py` would not take. `--check` exits 1 when server.json does not declare what the server serves. It names the difference when the entry's own `tools` name list disagrees with the server, without touching it: on 2026-11-28 that was 80 of the 290 such lists HISTOR could compare (53 of them missing tools the server serves; `artifacts/registry-metadata-tools-2026-11-28/`). Checked live against crawlcheck.io: the same digest as HISTOR's reading, and `mcp-publisher validate` accepts the written file.

- **A server's card next to what the server serves, tool by tool.** `GET /api/v1/servers/<id>/card` and a desk section a publisher can be linked to (`/s/<id>#card`). Until now the page said only which tool names one side lacked. `histor/card_compare.py` compares the card's tool list with the served one on HISTOR's canonical entries and names the first class that fits, in the order of the 2026-11-28 measurement (639 of 1,743 cards that list tools differed from their server; histor.modelmarket.dev/datasets/server-cards-vs-served-2026-11-28/): tool names, description text, parameters, cosmetic (whitespace, schema annotation keys, an output schema one side lacks). For tools both sides list it gives the two description texts, the parameters only one side has, the changed ones and the `required` lists. Both sides are the publisher's text; invisible characters are shown as on the rest of the page. Strings in five languages.

- **Cross-checks: an older read of another observer is compared with the history around its own time.** The server
  page returns the newest 400 reads (about eight days for a server read every half hour), and CrawlCheck's feed also
  carries the list before each change, read up to weeks earlier. Such rows were judged against the newest reads
  alone: from 7 to 28 November the daily comparison published 11 `disagree` and 172 `histor_no_digest` rows for reads
  HISTOR had agreed with, and missed 3 real `disagree` rows (all 5,392 rows of those days were recomputed from the
  database). `GET /api/v1/servers/<id>?at=<RFC 3339 time>` now returns the timeline around a moment, the comparison
  asks for it when a full page does not reach the read, and against a HISTOR without that form the row gets the new
  verdict `histor_out_of_reach` rather than a wrong one.
- **Cross-checks: an earlier read is judged at the address the listing had then.** An event of CrawlCheck's feed
  names the listing's address at the time of the event and also carries the digest before the change with the time of
  that earlier read. When the registry listing moved to another address in between, the comparison set the earlier
  read beside the new address: two of the `disagree` rows published from 7 to 28 November were such reads, and nine
  reads in all appeared under two addresses. Such a row is now left out when the feed holds the same read as its own
  event's "after"; otherwise, when it does not agree at the named address, it is judged at the listing's other
  addresses and a match is reported with `endpoint_then`.
- **Cross-checks: a request is tried again across a restart.** Connection failures and 502, 503 and 504 are retried
  after 2, 10, 30 and 60 seconds. On 2026-11-28 a deploy during the daily run reset one connection and the whole
  MCP Transparency Log comparison of that day was lost.
- **Cross-checks: a stated rate limit is waited out.** Listing heldfast's feed takes three requests to GitHub's API,
  which gives an address without a token 60 an hour; HISTOR's host shares its address with other readers, and on
  2026-11-28 the listing was refused with 403. An answer that says when its limit ends (GitHub's `X-RateLimit-Reset`,
  or `Retry-After` with 429) is now waited out, up to 65 minutes and twice at most.
- **`histor-peers.service`: three hours, shortest check first.** With four observers a run takes about 55 minutes;
  the unit's 30-minute limit stopped the run of 2026-11-28 in its second method and two observers got no result.

- **`witness-submit`: a witness can be asked less often than the timer runs.** A witness that follows the log by
  itself has moved on when a push arrives: the first request is answered 409 with the size it holds and only the
  second is cosigned. witness.gdbsecurity.com polls the public log about every 70 seconds and counts both requests
  against the log's limit of 144 a day, so at a push every 15 minutes it cosigned 49 pushes a day and refused 46
  with 429 (49 x 2 + 46 = 144) from 22 November on. A witness entry may now name `min_interval_s`; the state file
  remembers when the witness was last asked (`<url>#asked`), a run that leaves it out says so and is not a failure,
  and a 409 that led to a second request is reported. The staging list asks that witness every second run: 48
  cosignatures a day as before, 96 requests, no refusal.

## 0.12.1 — 2026-11-28

- **The log signs its checkpoints with ML-DSA-44 too.** `HISTOR_CHECKPOINT_MLDSA44=1` adds a second line under the
  checkpoint origin to every checkpoint the log serves: an ML-DSA-44 checkpoint cosignature (key type `0x06`) by a
  key of its own, the log as its own cosigner (c2sp.org/tlog-checkpoint). The Ed25519 line is unchanged and stays
  first; a reader that knows only that key ignores the new line. The time on the line is the head's `timestamp`
  and the signature is deterministic, so the line is made on demand and never stored. The key
  (`checkpoint-mldsa44.key`, a 32-byte seed on the data volume) is made on the first start with the setting on;
  the database records its key id and the first tree size it signs, heads older than that carry no such line, and
  a later start without the file or with another key is refused. `GET /api/v1/issuer` names the verifier key and
  the first size under `checkpoint.mldsa44`. Off by default.

- **ML-DSA-44 checkpoint cosignatures are read and verified.** c2sp.org/tlog-cosignature defines two algorithms and
  recommends the post-quantum one for new deployments; HISTOR read Ed25519 only and refused a type-`0x06` verifier
  key as "unsupported". Now `VerifierKey.parse` reads the 1,312-byte key, `verify_cosignature` checks the 2,420-byte
  FIPS 204 signature over `CosignedSubtree` (cosigner name, time, origin, size and root; extension lines are not
  covered), and a missing library is `MLDSAUnavailable`, never "invalid" (dilithium-py, the `pqc` extra, already in
  the image). `witness-submit` takes several keys per witness (`vkeys` beside `vkey` in the witnesses file) and
  keeps every line that verifies under a listed key; before, the second line of a witness was dropped unread. The
  log stores one line per key of a witness — it kept one per witness name, so a second line would have replaced
  the first — in the same row, with no migration, and a witness still counts once. As a witness, HISTOR accepts a
  log that authenticates itself with an ML-DSA-44 key. `test-vectors/vectors.json` gains `checkpoints.mldsa44`
  (one cosignature, four refusals), made by dilithium-py and checked by Go's `crypto/mldsa`
  (`test-vectors/mldsa44-check`); the rest of the file is byte-for-byte what it was. Not in this change: HISTOR's
  own keys stay Ed25519 (the log signature and the cosignatures it gives as a witness).

- **heldfast on the observer list: per-tool fingerprints.** heldfast pins each tool on its own (SHA-256 of RFC 8785
  over name, title, description, input_schema, annotations, output_schema, icons) and publishes one state file per
  server in rufat325/heldfast-feed. Peer method `fingerprints` (`histor/fingerprint_xcheck.py`, standard library
  only) reads that folder at one commit and compares each file's fingerprints with the ones HISTOR computes in the
  same format (`/api/v1/servers/<id>/fingerprints?format=heldfast`), tool by tool. Verdicts: `agree`, `disagree`,
  `changed_after`, `read_after` (with HISTOR's status now, often `robots-disallowed`), `histor_no_extras`,
  `histor_no_toolset`, `not_listed`, `theirs_no_tools`, `bad_row`. 1,000 of about 44,000 files a day, chosen by
  sha256(file name) by the `max_rows` rule; `peers_check.sh` runs the method in its own container with the digest
  run's isolation. First run 2026-11-27: 897 servers, 427 `agree` (5,678 tools), 0 `disagree`.

- **What a server lists after `initialize`, kept beside the log.** HISTOR reads a server in the newest revision it
  answers, so the log holds the MCP 2026-07-28 reading of a server that answers both ways. A few such servers list
  other definitions to a client that opens with `initialize`: an `outputSchema` wrapped in `{result: …}`, a draft-07
  `$schema` in place of 2020-12, two more tools, or none (4 of 277 servers on 2026-11-27, one per registrable
  domain). A handshake client asking `/api/v1/check` about one of them was told `different`, "differs from every
  set HISTOR has observed". The crawl now takes that second reading too (read-only, same reader and robots rules,
  when the 2026-07-28 list changed or the stored reading is a week old; `HISTOR_REVISION_READS_PER_DAY`, default
  1500, 0 = off; `HISTOR_REVISION_REREAD_DAYS`, default 7) and keeps it in `revision_readings` (migration 027),
  beside the log, not in it. `/check` answers `same-other-revision` for that set and shows the second reading in
  `otherRevision` whenever the two lists differ; when there is no such reading yet, the `different` note says so.
  `McpReader.list_tools(url, handshake_only=True)` is the read. Migration 027 only adds a table; an image without
  it refuses a database that has it (unknown migration), so going back means dropping the table and its row in
  `schema_migrations`.

- **Link shorteners are listed apart.** A change record's summary carries `newShortLinks` when the new tool set names
  a link-shortener host (bit.ly, tinyurl.com, t.co, is.gd, cutt.ly and others; `diffing.LINK_SHORTENERS`) that the old
  one did not, counted past the 50-address cap of `newAddresses`. The name hides where such a link goes, so it is the
  address to read first: on 2026-11-22, 58 of 2,000 changes named a new address, a filter for the server's own
  domain, code hosts and registries still left 34, and the shortener list matched exactly one. Shown first in the
  Atom feed (`NEW LINK SHORTENER:`), on the server page, in `histor.changes@v1` and in HISTOR Watch webhooks
  (`newShortLinks`, "link shortener …" in the chat line). Changes recorded before this read their shorteners from
  their stored `newAddresses`; the stored records are not rewritten.

## 0.12.0 — 2026-11-23

- **Changes that may remove confirmation** (54b7e5ba9, live 2026-11-23 18:47Z, across servers 19:10Z). The changes
  page, a server's card, `/api/v1/changes` and the Atom feed take `approval_relaxing=true` and then show only
  observations in which `readOnlyHint` went from `false` to `true` or `destructiveHint` from `true` to `false`
  (docs/watch.md); flips hidden by the summary's display cap are recovered from the stored bodies.
  `deploy/approval-changes-index.sql` is an optional PostgreSQL index for it.
- **Extras changes name the tools that now claim less (`relaxations`).** A change summary named only `escalations`:
  tools that stopped saying `readOnlyHint: true` or started saying `destructiveHint: true`, the direction in which a
  client asks more. The direction that lets a call through without a prompt was not named. `relaxations` now lists
  the tools the server already listed that started saying `readOnlyHint: true` or `destructiveHint: false` (absent
  means not read-only and destructive); a new tool is in neither list. Whether a tool was listed before comes from
  the target's previous tool set, not only from the earlier extras body, which holds just the tools that carried an
  extra member: otherwise a tool with no hints that starts saying it is read-only would look new. The upgrade brief
  gives each tool `extras.relaxation` beside `extras.escalation`. Pointed out by a reader of the registry-copy
  article (DEV.to, 2026-11-23), who noticed that our own count had the two directions the wrong way round.
  `python -m histor.extras_relaxations count|fill` gives the changes recorded before this their list from the stored
  bodies, in pages by `seq`; it only adds the key. On production (2026-11-23, 21:05–21:39Z) it read 297,883 changes recorded since 2026-10-23 and gave 1,782 of them, on 1,643 servers, a list (6 already had one from the new crawler); none was unreadable. For 1,983 changes with a candidate the target had no earlier digested tool set, and only the earlier extras body decided what was listed.
- The rfc8785 vector test names the four vectors added to mcp-tool-set-digest on 2026-11-23 that HISTOR's bounded
  form changes (extras 510 and 511 levels deep, `1e400` outside the contract, a repeated `name` whose last value is
  empty), as `scripts/cross_check_histor.py` already did.

## 0.11.0 — 2026-11-22

- **New outside addresses: a field of an object is no longer listed as a host.** `newAddresses` in a change
  record listed any dotted word, so `versions.kitVersion`, `data.company` or `tfa.messages.search` appeared beside
  real hosts: in 2,000 changes of 2026-11-22, 36 of the 94 records with an address named no address at all. A name
  written without a scheme now counts only under a real top-level domain (IANA's list, vendored as
  `histor/tlds.txt`) where a bare name is nearly always a host: the original generic domains, the widely used newer
  ones and country codes, not the country codes and newer domains that are everyday field names (`id`, `to`,
  `company`, `search`) unless a registry or service label comes with them (`toko.co.id`, `api.met.no`); never when
  the name continues as a path or a call (`markets.HK.quote_l1`, `client.send(`); `co.uk` alone is a suffix; `.tf`
  and `.cf` are files. A host written with a scheme is listed as before, under any domain. E-mail addresses need a
  real top-level domain too. On the current tools of 253 servers the detector now names 3,414 addresses where it
  named 6,164. `python -m histor.recount_addresses status|apply --backup FILE` rewrites the list in records
  already stored, by id in small pages; nothing signed changes.
- **Money-tool changes feed.** `python -m histor.money_changes --state DIR --out FILE` reads the public change feed
  after its cursor and keeps the changes that touch tools which move value or hold keys, by fixed rules
  (`money-tools/v1`, on tool names and the text of description edits): a value-moving, wallet or key tool added,
  modified or removed; an EVM or bech32 address added to or replaced in a description (well-known token contracts
  such as USDC excluded); a new mention of private keys or seed phrases. Each item gets the server's name and
  endpoint and a severity (high: address added or replaced, key tool added). The feed keeps seven days, at most
  200 kB, so one agent-sandbox fetch reads it. Standard library only; `deploy/histor-money-changes.{service,timer}`
  and `deploy/install_money_changes.sh` run it on the host every hour at :17 UTC into `/datasets/feeds/`. On
  2026-11-22 a day of changes (6,502) gave 26 items.
- **Subregistry.** With `HISTOR_SUBREGISTRY=1` an instance serves registry entries in the MCP registry's v0.1 API
  (`GET /v0.1/servers`, `/v0.1/servers/{serverName}/versions`, `/v0.1/servers/{serverName}/versions/{version}`, with the
  CORS headers a host application needs), as the MCP documentation describes a subregistry: the upstream entry
  unchanged, and what HISTOR observed under `_meta["dev.modelmarket.histor/observed"]` (per remote or package: last
  read, tool-set digest, unchanged since, number of changes). Entries are copied, not proxied: one walk of every latest
  version, then `updated_since` from a checkpoint each hour, a full walk each week (migration 026, table
  `registry_entries`). `HISTOR_SUBREGISTRY_ALLOW` (server names or `namespace/*`) makes the copy hold those servers
  only: the list an organisation gives its hosts; `HISTOR_SUBREGISTRY_UPSTREAM` can be another subregistry, whose
  `_meta` is kept. `python -m histor.subregistry sync|status`; `GET /api/v1/subregistry`. Off by default. Not done:
  versions superseded before the first sync, and status changes of a version that is no longer the latest.
- **Signed publisher statements.** HISTOR reads the `addonDeclaration` pointer (`{url, hash}`) in a registry listing and
  checks the `addon-declaration` statement behind it (formats 0.1 and 0.2) as section 8a of that format's specification
  says: only the by-hash path on the namespace's domain is fetched, the file must be the one named, it is compared with
  the listing (name, version, remotes), verified under the published key it names (Ed25519 or ECDSA P-384), and a newer
  statement beside it is put in force only through a `previous` history under the same key. The reading of the format
  passes the specification's conformance vectors (116 declarations, 181 single-member cases; vendored in
  `tests/vectors/addon-declaration`). A 0.2 statement's contract digest is recorded as a declared set with
  `source: "signed"`; the check itself (state, statement in force, key, dates, both digests) is kept and shown as
  `declarationFile.statement`, with `agreesWithObserved` next to it. Migration 025 adds two nullable columns to
  `declaration_urls`. Not done: the format's tool check, and keys published by the `dns` method.
- **`GET /api/v1/fingerprints`.** The digests the Vercel AI SDK's `fingerprintTools` computes, from HISTOR's record of a
  server: a baseline for `detectToolDrift` taken by an outside observer. Reproduced on 16 definitions against the
  library itself (`ai` 7.0.177, `@ai-sdk/mcp` 2.0.101; `tests/vectors/ai-sdk-fingerprint`).

## 0.10.0 — 2026-11-17

- **`payer-audit --many-others-min-recipients N`.** The cut-off behind `external_payers_paying_many_others` was the
  label rule's `min_recipients` (50), fixed in code. It is now its own setting: the CLI flag, or
  `audit(..., many_others_min_recipients=N)`; the default stays 50 and is uncalibrated. The summary records the value
  used as `many_others_min_recipients`. Labels and the versioned label policy `broad-small-singleton-transfers/v1` do
  not change with it. Each payer's `chain_activity.other_recipients` is still in the JSON, so a reader can recount at
  any cut-off without reading the chain again. Asked in x402-foundation/x402#2833 on 2026-11-17.

- **Every observation records the server-level instructions** (migration 024). `observations.instructions` is NULL
  when they were not read, the empty string when the server sent none, otherwise the digest of the text, stored once
  as a blob of kind `instructions`. The HTTP reader takes them from `server/discover` or `initialize`; the package
  reader takes them from a sandbox observer that reports them (bounded to 262,144 characters).
  `/api/v1/servers/{id}` shows the latest text and an `instructionsDigest` on each timeline row.

- **The WARDEN scanner's output is read line by line on `\n`, not with `str.splitlines()`.** WARDEN 0.27.0 quotes the
  matched clause, and JSON leaves U+2028 and U+2029 raw inside strings; `splitlines()` broke such a line in two, and
  from 2026-11-15 08:27 UTC every remote batch holding one failed. The same fix applies to a peer's JSON Lines in the
  digest cross-check. A line that is still not JSON is a scanner error for that job only, so the job-by-job retry
  isolates it instead of failing the whole batch.

- **Crawl: failures from sandbox observer 5 builds before 2026-11-16 04:37 UTC run once more.** Those builds failed
  servers that observer 4 had read (an id echoed as a string, late answers, legacy-only version lists, Rust servers
  that exit on `server/discover`), and the observer number did not change, so the results stayed settled. A target
  that fails again under the fixed observer is settled.

- **The landing and the datasets page say how often a server is read:** every six hours, and every 30 minutes for a
  week once its tools have changed twice (the defaults), not "once a day".

- **The extras digest can be written as RFC 8785** (`histor/extras.py`, `histor/extras_rekey.py`, migration 023).
  - Two schemes, kept in `meta` as `extras_digest_scheme`: `legacy` (sorted-key JSON, the only form until now and
    still the default) and `rfc8785` (the extras digest of `mcp-tool-set-digest/1`, section 8, in its bounded form).
    They differ only for integral floats such as `1.0`, integers beyond 2^53 and member names outside the Basic
    Multilingual Plane. Both hash the same stored body.
  - `python -m histor.extras_rekey to rfc8785` records the scheme first, then gives every stored body its new digest
    and rewrites `observations.extras`, `targets.current_extras` and both columns of `extras_changes`, in pages and
    ranges, beside the running service; it repeats until a pass moves nothing. `to legacy` is the way back,
    `status` counts bodies under another digest, `prune` drops them once nothing points at them.
  - No extras change is recorded by a move: a body seen again under the other scheme is the same body.
  - An integer with no double (beyond 1.8e308) is stored as null, as `1e400` already was.
  - A dataset manifest names its scheme (`extrasDigest`) and its card says how `toolExtrasDigest` was written.
  - The public instance moved to `rfc8785` on 2026-11-13 (20:03–21:27 UTC: 54 bodies, 3,334 references). A database
    at migration 023 does not start under an older HISTOR.
  - `/api/v1/servers/{id}` names the scheme its `toolExtras` digest was written in (`server.toolExtrasDigestScheme`),
    read in the same database snapshot as the body, so it stays right while a move is in progress.

- **Server cards are also found through a host's AI Catalog** (`/.well-known/ai-catalog.json`, the format MCP's
  Server Card extension, SEP-2127, uses for domain-level discovery; `histor/cards.py`, `docs/api.md`).
  - Each entry typed `application/mcp-server-card+json` is read: a linked card on any host over https, or a card
    carried inline. Nested catalogues are followed four levels deep; at most 8 catalogue documents and 20 cards
    are read for one host, the catalogue once per pass. A catalogue of another major `specVersion` is refused.
  - A card is requested by its media type (`Accept: application/mcp-server-card+json, …`), as the extension asks.
  - A card in the extension's schema lists no tools by design. It is recorded as `no-tools` with a detail that says
    so, which tells such cards apart from older cards that happen to lack a tool list.
  - With several cards for one host, a card that describes the endpoint is now reported before a card that
    describes another endpoint (`no-tools` before `other-endpoint`). Neither declares a set, so declared sets do
    not change; the `status` of some endpoints in the dataset can.
  - A catalogue that cannot be read withdraws nothing: the endpoint's card read is recorded as `error`.
  - `refresh_cards` reports `catalogs` (how the catalogue reads ended) and `catalog_cards`.

## 0.9.1 — 2026-11-12

- **`payer-audit` sets a second number beside the distinct-payer count:** how many external payers also paid at
  least 50 other recipients in the same chain window (`external_payers_paying_many_others`, with
  `external_payers_activity_read` and, per payer, `chain_activity.other_recipients`; the seller itself is not
  counted). Such wallets raise every recipient's distinct-payer count alike, as AlalaAlex measured in
  x402-foundation/x402#2833 on 2026-11-12. The Markdown report states it under the chain window.

## 0.9.0 — 2026-11-11

- **HISTOR Watch: a refund or dispute takes back only the reversed payment's own period** (money-flow audit
  2026-11-11, desks-stripe-2). The end date used to be cut by the reversed payment's days. Refunding an old payment
  whose 30 days were already used removed the period a newer, unrefunded payment had bought, and the team stopped
  getting alerts. The end is now rebuilt from the payments that still stand, with `settle()`'s own extension rule.
- **HISTOR Watch: settle and refund lock the subscription row before reading its period** (desks-stripe-6), so two
  payments settling at once on PostgreSQL both add their period.
- **Desk journey events.**
  - `POST /api/v1/journey/{source}/{event}` answers 204 to a fixed list of anonymous browser events from the desk:
    record, check and Watch views; check started, succeeded and repeated; sample; Watch feed click; pilot contact.
  - No payload, query, cookie or event store: the access log counts accepted events, at most 60 a minute per
    client.
  - The server page gets a "latest observed change" block linking the change record, its inclusion proof, the Atom
    feed and a check, in five languages.
- **The scanner bundles the published WARDEN 0.26.0** in place of 0.25.0:
  - npm `dist.shasum` `12170b8b…`;
  - build digest `de9f98d6…`, which is the build MOMUS accepted in run `20261111T110826`.

  `check-build.mjs` verifies the archive, the lock, the installed version and the digest. A HISTOR image built from
  this tree keeps the WARDEN that production runs.

## 0.8.0 — 2026-11-11

- **Publisher-signed revisions on `/check` and a second Merkle tree (OWASP SUPP-06 follow-through).**
  - `histor.signed_revisions` pulls a publisher's `manifest-revisions` index (default:
    `alexar76/histor`), verifies the Sigstore bundle + Rekor entry, stores the envelope, and
    appends a HISTOR-signed leaf to `revision_log_nodes` (own STHs; the label log stays labels-only).
  - `/api/v1/check` and the server page answer with `signedRevision` (revision, signer, Rekor
    `logIndex`, optional `match` against the client's raw `tools` under the SUPP-06 digest).
  - CLI: `histor revision-sync`. Env: `HISTOR_REVISION_SOURCES` (`server=url;…`, empty = pilot
    default, `-` = none). Migration 022. Checked: unit ingest + `/check`; live pull of revision 1
    (`logIndex` 3803861704, digest `sha256:4789b5c9…c842`).
  - Sign workflows for the other seven `io.github.alexar76/*` registry entries (warden, argus,
    aimarket-hub, aimarket-mcp, oracle-gateway, plugins, attested-memory); generator
    `histor/scripts/gen_sign_manifest_workflows.py`. They install the pinned PyPI release
    `aimarket-histor[sigstore]==0.8.0`, not the repository tip.
  - Monitor SUPP-06 cases (e)/(f): `histor.revision_monitor` writes `security_events`
    (`revision-forked-current`, `revision-unsigned-digest`) and surfaces `signedRevision.alerts`
    on `/check` (Atom feed: `/security-feed.xml`).
- Bundle the published WARDEN 0.25.0 archive whose dist digest matches the accepted MOMUS build,
  replacing 0.22.3. Ordinary rebuilds now retain ruleset v19. Both Docker targets and `make scanner`
  verify the archive hashes, lock, installed version and exact build digest; stale scanner copies fail
  the build. The observer image test now checks the delegated image manager used by installation.
- **`histor revision`: publisher-signed tool-manifest revisions, as OWASP MCPSTG-SUPP-06 describes them.**
  - `build` reads a server's tools (stdio, HTTP or a saved list) and writes the statement SUPP-06 signs. It uses
    SUPP-06's canonical form: snapshot fields keyed by tool name, RFC 8785, SHA-256 per manifest and per tool,
    with the previous digest and a revision number. `--if-changed` skips an unchanged manifest.
  - `sigstore sign` in the publisher's CI signs the statement with a short-lived identity and records it in Rekor.
  - `envelope` and `record` keep the envelope as `revisions/<n>.json` plus `index.json`.
  - `verify` is the admission check, in SUPP-06's order and with its reasons: `unsigned`, `unexpected_signer`,
    `not_logged`, `digest_mismatch`. For `io.github.<owner>/...` the signer must be a GitHub Actions workflow
    in a repository of `<owner>`.
  - Signature checks need the new `sigstore` extra. Checked against a real Sigstore bundle on 2026-11-11.
  - `.github/workflows/sign-manifest-revision.yml` signs the released `aimarket-histor` server this way on
    demand and pushes to the `manifest-revisions` branch.
- **Two malloc arenas (`MALLOC_ARENA_MAX=2`, compose; `HISTOR_MALLOC_ARENA_MAX` overrides).** glibc gave nearly
  every thread of the web threadpool and the crawl its own arena and kept freed memory in each: prod held 40
  arenas = 528 MiB of a ~630 MiB heap at rest, grew to ~700 MiB without a crawl, and was OOM-killed at its
  1 GiB limit six times between 2026-11-06 and 11-08, interrupting crawls each time. Prod's limit is also
  1.5 GiB now (`HISTOR_MEM_LIMIT` in the host .env).
- **`/check` answers a GET and reads `url` as the endpoint.** Between 2026-10-27 and 11-08 every outside
  GET of `/api/v1/check` got 405: a server's own bot asking `?url=` about its endpoint, another author
  trying `?url=` and `?endpoint=`, and people who followed a link from PyPI. `GET /api/v1/check?endpoint=`
  (or `url=`, `package=`, `name=`, optional `toolSetDigest=`) returns the same signed answer, writes
  nothing (no contribution, no unlisted-host count) and is sent with `Cache-Control: no-store`. A browser
  that names no server is redirected to the form at `/check`. A POST with `url` and no `endpoint` is read
  as the endpoint, and the 400 for a missing server now shows a POST and a GET example.
- **READMEs: the `/check` example prints the answer.** The English one read `.verdict`, a field the answer
  does not have, and printed `null`; the four translations sent a placeholder that is not JSON and got a
  400. All five now run as written and add the GET lookup.

## 0.7.0 — 2026-11-08

- **Cross-checks with other observers come from one list**: `/etc/histor/peers.json` (template `deploy/peers.json`).
  Each observer is one entry: slug, name, contact, method, sources and window. Adding one is a configuration change.
  `histor/peers.py` runs every entry, including "field-diff" peers whose settings used to be a constant in
  `peer_xcheck.py`. ScraperWatch's cross-check now runs daily from this list instead of from the weekly dataset
  export. The digest comparison moved into the package as `histor/digest_xcheck.py`; `scripts/xcheck_digests.py`
  loads it by path, so it still runs from a checkout.
- **MTL/1.2** (PROFILE.md "Revision 1.2"): **labels name the revision that decided them, and why a set has no digest.** Every label
  carries `profileRevision` ("1.2.0"). A read set without a digest says `toolSet.noDigest`
  `{"reason": "not_digestible", "code": …}`, and a continuity label names each side without one
  under `noDigest` (`current` / `prior`). A failed read is `not_observed`, and the prior side carries
  the revision its own label named. The server API returns `noDigest` (reason). The server page adds
  the code, the revision and `decidedAt`, so a set 1.0 refused (before 2026-10-31) is told from one
  the current rules refuse (agent-control-standard#38).
- **A package whose set an older revision declined runs once more.** The version did not change, so
  nothing else would run it, and its record kept 1.0's "not digestible" for sets 1.1 digests (138 on
  2026-11-06). Each run records the revision that judged it (`package_signals.mtl`, not a security
  event), and an `undigestible` package judged by the current revision is settled until its version,
  observer or the revision changes. Crawl stats: `packages.undigestedAgain`.
- `/health` answers `HEAD`. Badge services probe with `HEAD` and got 405, so badges showed the service as down.

## 0.6.2 — 2026-11-04

- **The log is also a tiled log (c2sp.org/tlog-tiles).** Under `https://<origin>/` (the public instance:
  `https://histor.modelmarket.dev/log/`) HISTOR serves `checkpoint`, the Merkle tree tiles
  `tile/<L>/<N>[.p/<W>]` and the entry bundles `tile/entries/<N>[.p/<W>]`, read straight from the stored
  complete-subtree nodes. That is where a witness that found the log in a witness-network list looks for it,
  so it can poll the log and check consistency itself instead of seeing only what the log pushes.
  - Every entry of a bundle is hashed and compared with its leaf before the bundle is served; a mismatch, or
    an entry over 65,535 bytes, is refused with 500, never served wrong.
  - Tile paths are parsed strictly (one canonical spelling per tile); tiles the tree does not hold yet answer
    404; served tiles are cached as immutable.
  - Checked with `golang.org/x/mod/sumdb/tlog` on a 70,000-leaf tree: the root rebuilt from the tiles,
    consistency proofs from four sizes, inclusion of entries. Spec §4.5; `tests/test_tiles.py` (both backends).
- The log is listed on the staging witness network (witness-network.org, 2026-11-04) and co-signed by
  outside witnesses; spec §8.2.

## 0.6.1 — 2026-11-04

- The package description gives new MCP users a first query for their own dependency and
  a direct link to the browser's package search.
- The browser can copy a Markdown note from the MongoDB read-only comparison. Server
  records use descriptions and search metadata specific to the endpoint.

## 0.6.0 — 2026-11-03

- **The datasets page cites each snapshot by its own Zenodo version DOI.** It used to give the concept
  DOI next to the newest snapshot's name; the concept DOI opens the newest version, where the same query
  gives other numbers (the 20 October host count, 2,489 of 6,822, becomes 2,976 of 7,213 on 2 November).
  - `dataset_index.py --zenodo` reads the versions Zenodo lists into `zenodo.json` beside the snapshots;
    Zenodo unreachable or answering oddly leaves the file as it was.
  - The export runs it after each snapshot, and `histor-zenodo-reminder` each morning, so a version
    archived by hand reaches the page the next day.
  - A snapshot not archived yet points to the newest archived one and to its own signed manifest; every
    snapshot in the list carries its DOI, and archived snapshots older than the eight kept here stay listed.
  - The dataset card, the READMEs and `CITATION.cff` say to cite the version DOI next to a number.

- **The crawler follows robots.txt (RFC 9309).** Before an endpoint is read, its origin's robots.txt is
  asked for the product token `histor` (else `*`). A path it does not allow gets no MCP request; the
  attempt is recorded as `robots-disallowed`, or as `robots-unreachable` when robots.txt answers 5xx or
  not at all. Details:
  - Matching: the longest match, Allow on a tie, `*` and `$`, percent-encoding normalised.
  - Fetching: up to five redirects, 512 KiB, a 4xx meaning no robots.txt.
  - Reuse: a file is reused for 24 h; while an origin is unreachable its last file still applies, and
    after 30 days unreachable with no file, robots.txt counts as absent.
  - State per origin lives in `robots_txt` (migration 019).
  - The detail names the deciding rule and the two lines that let HISTOR in. A server observed before
    keeps its history and gets one continuity label with the status. Reading resumes when the site
    allows it.
  - The server page shows "not observed: robots.txt does not allow HISTOR", and `/api/v1/check` says so
    in its `note`.
  - One-off reads a person starts (`histor tool-cost`) are not crawling and do not consult it.
- **Server cards as declarations.** HISTOR reads each remote endpoint's MCP server card where robots.txt
  allows it: `<endpoint path>/server-card` and `/.well-known/mcp/server-card.json`.
  - Schedule: daily, a week after none was found; no redirects; 1 MiB.
  - What counts: a card listing every tool with a name and an `inputSchema` is digested like an
    observation and kept as a declared set with `source: "card"`. Registry and file syncs leave such sets
    alone. A card naming endpoints counts only for those; a host-wide card naming none counts only on a
    host with one remote endpoint.
  - Withdrawal: a missing card or one without tools withdraws its set; a failed read does not.
  - Where it shows: `serverCard` on `/api/v1/servers/<id>`, `target.serverCard` and the note on
    `/check`. The page shows the card beside the served set, with the tool names only one of them has,
    in five languages.
  - Storage: `server_cards` (migration 020).
  - A third path, `/.well-known/mcp.json`, read after the other two. It has no standard behind it, but on
    2026-11-02 34 of 400 sampled hosts with neither standard card served one there, 4 with a full tool list.
    Such files also name their endpoint as `mcpUrl`, `remote.url`, `servers[]`, `aliases[]` or a map of
    `endpoints`, all read now. Migration 021 makes earlier `absent` and `robots` reads due at once.
  - Why: sites that keep HISTOR off their MCP path, and servers that list tools only with a key, still
    get the operator's own account on record.
- **A 402 says why HISTOR did not read.** `pay-per-crawl` when the site charges crawlers for each read
  (`crawler-price` header or "pay per crawl" in the body), `payment-required` for an x402 endpoint where every
  call is paid, `http-402` otherwise.
  - HISTOR pays for no read and keeps a user agent that names it.
  - The server keeps its history. Its page and `/check` say that HISTOR does not read it, and the detail names the
    price.
  - Both statuses are asked again a day later at most, like 401 and 403.
- The crawler FAQ on the landing page was wrong about frequency and requests. It now says: every 6 h
  (30 min after repeated changes), robots.txt first, `server/discover` before `initialize`, and how to
  allow or refuse HISTOR. Five languages.
- **A guide to MongoDB MCP's read-only mode, with a tool-list comparison.** `/mongodb-mcp-read-only-tools.html`
  shows which tools `--readOnly` hides and compares two pasted `tools/list` answers in the browser (nothing is
  sent anywhere) to show which tools a client gains or loses, next to HISTOR and RugSnare observations. The
  app serves it for GET and HEAD and lists it in the sitemap when the landing folder holds it; the home page
  links it.

## 0.5.3 — 2026-11-01

- **Legacy MCP servers are read again.** In 0.5.2 the remote reader opened with the 2026-07-28
  `server/discover` and fell back to `initialize` only for HTTP 400/404/405 with a JSON-RPC
  −32600/−32601/−32602 under our own request id. Real legacy servers answer otherwise: the Python
  SDK 1.x sends `"id": "server-error"`, many gate every method except `initialize` and `tools/list`
  behind 401/403, some list only older versions or answer with a body that is not JSON-RPC. The public
  log stopped reading 2,195 servers from 2026-10-30. The reader now follows the 2026-07-28 Streamable
  HTTP rule: a first modern request refused with a 4xx that carries no recognized modern error means a
  legacy server, and it falls back to `initialize` once, also when the version list holds only
  pre-2026-07-28 versions, when a discover reply has no `supportedVersions`, or when the first modern
  `tools/list` page is refused that way. Rate limits, timeouts, 5xx, redirects, recognized modern
  errors and ambiguous bodies still stop the read. The same reader serves `histor tool-cost`, `/check`
  and self-hosted crawls ([docs/mcp-compatibility.md](docs/mcp-compatibility.md)).
- **Cross-check with another public log.** `python -m histor.peer_xcheck OUTDIR` compares HISTOR with
  ScraperWatch's daily MCP tool-change log in both directions (their changes seen field by field in
  HISTOR; HISTOR's changes on their panel, with the reason each is missing from their diff, robots.txt
  read per RFC 9309) and writes README, JSON and CSV; `deploy/export_dataset.sh` runs it after each
  weekly snapshot or alone with `--peers` ([docs/operations.md](docs/operations.md)).
- The sandbox scanner vendors WARDEN 0.22.3 (was 0.20.0): MTL/1.1 digests match the log's.
- The MCP registry descriptor's description is 90 characters; the registry allows at most 100.

- **HISTOR Watch for teams is for sale: $29 for 30 days, by card.** `/watch` and
  `/api/v1/watch/*`: a team names up to 100 servers and an HTTPS endpoint, pays on Stripe
  Checkout, and gets each change pushed, signed, from the moment it paid; a manage link (token
  kept only as its hash, no account, no e-mail) shows the period and the secret, edits the list,
  sends a test event and renews. Amounts are checked against the payment row HISTOR wrote, never
  the event; refunds take back their period, disputes end the subscription; a test key is
  refused in production and a live key elsewhere. `HISTOR_WATCH_DEMO=1` shows the plan with
  payment closed, which is how histor.modelmarket.dev runs for now. Migration 018. Tested end to
  end against the Stripe sandbox on Postgres ([docs/watch.md](docs/watch.md)).
- Change events carry `text`, one line a Slack incoming webhook posts, with names escaped.

- **HISTOR Watch for teams.** A webhook subscription may set `"source": "changes"` and
  `"watch": [server ids]`; it then receives each recorded definition change of those servers
  (`histor.change/v1`: added/removed/modified tools, new outside addresses, label id, links to
  the diff and the page), signed, in order, at least once. The security-event feed stays the
  default and keeps its cursors. [docs/watch.md](docs/watch.md).
- **Webhooks connect to a checked public address.** Deliveries used to connect by name; they
  now resolve the destination with `histor.netguard`, refuse it when any address is not public
  (IPv4-mapped, 6to4 and NAT64 forms judged by the IPv4 they carry), and connect to the checked
  address with Host and SNI kept.
- **`/api/v1/changes?after=<id>`** reads oldest first from a cursor and returns `nextCursor`;
  `watch=<id>,…` limits it to up to 100 servers — the incremental read for mirrors, registries
  and feed consumers. [docs/data-feed.md](docs/data-feed.md).
- `after`, `before` and a change id above 2^63−1 are refused (422/404) instead of overflowing
  the SQLite driver into a 500; Postgres answered an empty page. The docs now state the
  `limit` range (1–200, default 50) and what `nextCursor` is on an empty page.
- MTL/1.1 digests (awr/adoption/mcp-trust-label/PROFILE.md, Revision 1.1): every number in a tool
  schema is read as an IEEE 754 double and written as RFC 8785 says (`0.5`, `1e+21`, `5` for `5.0`),
  an empty set is digested, and tools that share a name are ordered by their canonical bytes. Before,
  5,162 servers HISTOR had read had no tool-set digest: 4,941 for a fraction or exponent, 21 for a
  large integer, 140 empty, 57 repeating a name (prod census 2026-10-31); only the 3 with a nameless
  entry, or a number with no double (`1e400`), stay without one. Integers-only sets keep their bytes
  and digests. A set that only gains its first digest is not recorded as a change.
- A continuity label after a set with no digest names that set's own reason, or none when it is not
  known. It used to say `MTL-NUM-001` whatever the reason was (GenAI-Security-Project/agent-control-
  standard#38).
- `/api/v1/servers?state=unobserved` now means no tool list read; a list read without a digest is
  `state=undigested`, and `/api/v1/stats` counts it as `undigested`. `unobserved` used to hold both.

- `GET /api/v1/servers/<id>/fingerprints?format=vercel-ai|heldfast|agentavow-v1`: the current tool
  set as one fingerprint per tool in the Vercel AI SDK's `fingerprintTools` format, heldfast's
  lockfile digest or AgentAvow's `agentavow.mcp-tool-definition.v1`, computed from the stored tool
  set and its extra members (`histor.fingerprints`). A Vercel AI SDK app compares what it was served
  with `detectToolDrift(fingerprints, …)`. Checked against each project's own implementation and
  vectors; `tests/fingerprint-vectors.json` holds values those implementations produced.

## 0.5.2 — 2026-10-30

- Publish C2SP checkpoints and witness support (`histor-tlog/2`), including consistency-proof
  verification, dedicated witness keys, cosignature storage and migration 017.
- Add `witness-submit`, verified multi-witness submission and per-witness state.
- Reject non-ASCII or out-of-range checkpoint sizes and stop reading oversized HTTP request
  bodies at the configured limit instead of buffering the complete request first.
- Keep distribution, runtime, citation and MCP registry descriptor versions aligned so these
  changes can ship as a new release rather than diverging at the published 0.5.1 version.

## 0.5.1 — 2026-10-29

- `histor mcp --remote [URL]` and the new console script `aimarket-histor` (what an MCP registry
  client runs with `uvx aimarket-histor`): the three stdio tools — `histor_changes`, `histor_check`,
  `histor_server` — query a public HISTOR instance's capability endpoint (default
  https://histor.modelmarket.dev, env `HISTOR_MCP_REMOTE`) instead of a local log. Until now the
  only mode was local, so a stranger who installed the package from the registry talked to an
  empty log. `--local` keeps the old behaviour; `histor mcp` without flags is unchanged.
- `server.json` for the official MCP registry (`io.github.alexar76/histor`) and the `mcp-name`
  marker in the README.
- Hugging Face dataset card: `task_categories`, `task_ids`, `annotations_creators`,
  `source_datasets`, `multilinguality`, two more tags, and a size bucket computed from the largest
  file (the card said 10K<n<100K for a 115,897-row file).
- README: an Install section (`pip install aimarket-histor` — the PyPI project `histor` is
  unrelated), `histor audit` as the first command, a `/check` example that runs as written;
  desk routes answer HEAD; `/datasets/` has og:image, a "start here" hint, the `load_dataset`
  one-liner and a note on which snapshot Zenodo holds; JSON-LD on the landing; `CITATION.cff`.
- Every change carries the server's own version (`serverInfo`) and the version the MCP registry
  listed, on both sides (`from_/to_server_version`, `from_/to_registry_version`; migration 016),
  and every observation the registry version. Equal pairs mark a list that moved at an unchanged
  version (agent-control-standard #38). Server versions are filled for older changes from the
  recorded runs; registry versions start on 2026-10-28. In the API, the timeline and the
  snapshot (`changes.jsonl.gz`, `package_observations.registryVersion`, manifest `changeVersions`).
  Live on histor.modelmarket.dev since 2026-10-28. This entry was listed under 0.5.0, but the
  0.5.0 on PyPI was built on 2026-10-27, before it landed.

## 0.5.0 — 2026-10-27

- Add `upgrade-brief --lang ru|en|es|fr|zh` for Markdown explanations and tool/workflow
  checklists, including checklist text and limits in JSON. Use English as the default in the
  CLI, Python API and renderer fallback, and record the selected language in `report.json`. Machine status
  codes, diagnostic reasons, schemas, IDs and hashes stay stable; supplied titles, workflow
  descriptions and definition excerpts remain verbatim. Verify all five report languages
  with the reproducible offline example.

- Real HISTOR imports can declare unknown historical extras with `extrasCoverage: "unknown"`.
  The personal brief preserves observed core definition changes, skips unsupported annotation
  comparisons and leaves overall comparability unknown instead of treating missing extras as
  unchanged or removed.

- Support MCP `2026-07-28` in the remote reader, package sandbox observer, `tool-cost` stdio
  client and local `histor mcp` server. Probe discovery before legacy initialization; send
  per-request modern metadata and preserve bounded legacy fallback. Recognized modern errors
  never trigger a downgrade, and interactive/incomplete results never become empty successful
  observations. Existing network, deadline and sandbox boundaries remain in force.
- Keep observed protocol versions in API timelines and package dataset rows, including separate
  timeline rows when the same tool list is read under another protocol. Sandbox observer 5
  preserves completed observations from observers 3 and 4 while retrying their failures.
- Add the local `histor upgrade-brief` prototype: an explicit watchlist connects definition,
  schema and annotation changes to chosen workflows, produces a retest checklist and records
  missing observations and changed launch/protocol context. Reports run offline; the separate
  `capture` subcommand reads an HTTP endpoint into a new unsigned local snapshot. Include a
  fully synthetic example bundle, [guide](docs/upgrade-brief.md) and
  [reproducible walkthrough](examples/upgrade-brief/README.md) in English, Russian, Spanish,
  French and Chinese. Localized watchlists share the same observations; a standard-library
  verifier checks expected findings, input hashes and byte-for-byte repeatability across five
  languages.
- Preserve JSON type differences in schema diffs, so `const: true` changing to `const: 1`
  is visible to the upgrade report and existing continuity summaries.

## 0.4.2 — 2026-10-27

- **Reviewed launch defaults for the capture gaps found with RugSnare.** Filesystem receives only
  the container's `/work/app`; Azure DevOps uses a synthetic organization and envvar auth;
  LaunchDarkly starts on stdio with a per-run placeholder; Figma starts with `--stdio` and a
  placeholder variable. Previously failed captures retry with the profile, including on an
  unchanged package version, and retain their earlier history. Explicit registry arguments take
  precedence. No network route or real credential is introduced; a service requiring either can
  still remain unobserved. See [capture conditions](docs/capture-conditions.md).
- **Do not substitute a requested package version for an unreported observed version.** Failed
  resolution, and responses that omit the version, now leave it unknown rather than attributing
  a capture to the version in the request. Existing stored observations are not rewritten.

- **Every package observation records how the run was launched.** The same version can serve other
  tools under other launch args (mongodb-mcp-server with `--readOnly` has nine write tools fewer) or
  when it reaches the network at startup (@netlify/mcp registers `netlify-coding-rules` only after its
  topic fetch), so a list without its launch cannot be compared with another capture (RugSnare,
  2026-10-26). Migration 015 adds `observations.launch`: the observer version, image, runtime and
  entry, the network (`no route out`) and, when HISTOR started a server again with configuration,
  the env variable names (never values), args and pins it supplied. The timeline gives it per row,
  the desk shows what was supplied, and `package_observations.jsonl.gz` carries it as `launchJson`.
  Until now these facts were kept only for a target's last run. Older rows stay `null`.
- **Every observation of a package records the version it ran.** Only the target kept a version (the
  last one), so a history could not be matched to releases: cross-checking 26 packages against the
  RugSnare pins on 2026-10-26 took npm publish times to guess which version served which list.
  Migration 014 adds `observations.package_version` and, on a change, `from_package_version` (the
  last version that served the old list) and `to_package_version`. The server page's timeline gives
  `packageVersion` per row and no longer folds two versions that served the same list into one row;
  `/api/v1/changes` and `/cost` give both versions; the desk shows them. Snapshots gain
  `package_observations.jsonl.gz`, every run of a package with its version, and the two version
  fields in `changes`. Rows from before the migration stay `null`: the version they ran was not
  recorded, and a guess is not data.
- **Pages traced before `gvisor-trace/9` are traced once more.** Readers 2–8 did not record renames,
  links or creat, nor report `.pth` files or code written into the installed package after install
  as persistence (Vulnetix GCVE-110-PYPI-2026-022091), and nothing in their traces says which pages
  missed something. An ok, complete page by such a reader is now run again once; the new trace is by
  the current reader, so it is never picked again. These runs share, with an older observer's
  failures, at least half of what is left of a crawl, so never-observed packages keep the rest
  (`stats.packages.reread` / `rereadable`). On 2026-10-26 that was 3,916 pages. The owner chose the
  sandbox load over leaving the pages as they were.

## 0.4.1 — 2026-10-25

- Add the offline `histor payer-audit` command and a bounded, read-only Base USDC evidence
  collector. Export transaction-scoped source annotations, explicit heuristic labels,
  settlement checks and coverage limits without excluding payments from totals or inferring
  buyer identities. See [payer audit](docs/payer-audit.md).

- **Fix: the crawler took the new trace reader for an old one.** The sandbox answers `gvisor-trace/9`
  but the crawler still called `gvisor-trace/8` current, so it re-traced every 9 run that listed a
  relative write, on every crawl. 9 is current now; an 8 trace keeps its verdict, since nothing in it
  shows what 9 adds.
- **Fix: the crawler's address guard accepted IPv6 forms of private IPv4 addresses.** It unwrapped
  IPv4-mapped addresses only; NAT64 (`64:ff9b::/96`, which Python calls global) and 6to4 forms are
  now judged by the IPv4 address inside, so a registry endpoint resolving to one is not dialled.
- **Fix: the sandbox observer missed files moved into place** (Vulnetix GCVE-110-PYPI-2026-022091,
  CWE-693). The trace runtime did not record `rename`, `renameat2`, `link`, `linkat`, `symlink`,
  `symlinkat` or `creat`, and the parser ignored them, so a file renamed onto `.bashrc` went
  unreported and the run was marked complete; writes under `/work` (where the package is installed,
  e.g. a `.pth` file) were never reported. `sandbox/install.sh` now records those calls, the parser
  judges each target like a write (a relative target with no printed directory leaves the run
  incomplete and still reports a persistent name), `.pth`/`sitecustomize.py`/`usercustomize.py`
  written outside `/tmp` and code written into the installed package after install are reported, and
  a trace runtime that does not record every needed call is treated as no trace runtime at all
  (`trace-unavailable`). Trace format checked against runsc's own strace output. Observer
  `gvisor-trace/9`.

## 0.4.0 — 2026-10-24

- Poll remote MCP endpoints independently of registry discovery and package sandbox runs.
  Target intervals are six hours normally and thirty minutes after at least two observed
  changes in seven days. Persist scheduling and host backoff, and report actual gaps and backlog.
- Scan and save completed remote observations without waiting for slower endpoints. Group
  results already ready together and bound outstanding observations to twice the worker count.
- After HTTP 429, wait at least the normal remote interval before retrying, including for
  frequently changing endpoints. Repeated failures back off, and the hostname shares the pause.
- Apply migration 013 for separate run kinds, durable queue state and explicit run membership.
  Keep interrupted package plans and daily-run reporting separate from remote checks.
- Share a persistent UTC-day classifier-call ceiling across independently scheduled lanes;
  cached verdicts remain free. Invalidate a previous verdict when the observed tool set changes.
- Export datasets from a consistent database snapshot while polling continues.

Intervals are scheduling targets, not guarantees. Polling can miss every intermediate state
between observations, including A→B→A. See [remote polling operations](docs/remote-polling.md).
