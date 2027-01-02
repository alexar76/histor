# What changed on an MCP server since a date?

Date ranges are available from the 0.14.40 source tree. Exact tool and field filters require 0.14.41. Run these examples against an instance with the new routes and a populated log. A fresh local log will return `unknown`.

## Choose the question

| Question | Interface |
|---|---|
| What changed for one server over a period? | `histor.changes_by_date@v1` or MCP `histor_changes_by_date` |
| Does the server match the tool list or MTL/1 digest I approved? | `histor.check@v1` or the existing HESTIA `histor.changed_since@v1` |
| What changed recently across the entire log? | `histor.changes@v1` |

The web form at `/tools/histor-check` accepts a server and two optional dates. Leave both blank for the current record. The date example reads the log only after a click. HISTOR never calls the supplied server for this query.

## HTTP and MCP

With the service running locally on the default port, set the base and run the request.

```sh
BASE=http://127.0.0.1:9490
curl -fsS "$BASE/api/v1/changes-by-date" -H 'Content-Type: application/json' \
  -d '{"endpoint":"https://dietitians.fyi/mcp","since":"2026-12-01","until":"2026-12-22"}'
```

For a signed receipt use the federation endpoint. The signed result is under `result`, the provider receipt under `receipt`.

```sh
curl -fsS "$BASE/ai-market/v2/invoke" -H 'Content-Type: application/json' \
  -d '{"product_id":"histor","capability_id":"histor.changes_by_date@v1","input":{"endpoint":"https://dietitians.fyi/mcp","since":"2026-12-01","until":"2026-12-22"}}'
```

An MCP client can send the following request after initialization. The remote stdio client needs a public instance with the same capability. Use `aimarket-histor --local` for a local log.

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"histor_changes_by_date","arguments":{"package":"npm:@playwright/mcp","since":"2026-12-01"}}}
```

Use one selector per request. Supply a public HTTP(S) `endpoint` without credentials, query or fragment, a registry `name`, a `package` with the `npm:` or `pypi:` prefix, or a 16-character lowercase hexadecimal `targetId`. For an ambiguous lookup use a returned candidate's ID. Without an indexed archive use the ID for a server known only to the predecessor log.

## Find the edit to one tool

Source 0.14.41 adds optional filters to the same free capability. The [web form](https://modelmarket.dev/tools/histor-check) and [MCP Security connection guide](https://modelmarket.dev/tools/mcp#security) use the remote log. In a client connected to `https://modelmarket.dev/tools/mcp/security`, call the following tool.

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"histor_changes_by_date","arguments":{"endpoint":"https://modelmarket.dev/tools/mcp/emporion","since":"2026-12-03","until":"2026-12-03","tool":"company_lookup","field":"inputSchema"}}}
```

For the same observation over HTTP, run

```sh
curl -fsS https://histor.modelmarket.dev/api/v1/changes-by-date \
  -H 'Content-Type: application/json' \
  -d '{"endpoint":"https://modelmarket.dev/tools/mcp/emporion","since":"2026-12-03","until":"2026-12-03","tool":"company_lookup","field":"inputSchema"}'
```

[Record 266807](https://histor.modelmarket.dev/log/api/v1/changes/266807) was observed on 3 December 2026 at 22:20:39 UTC. In `changes[].modified[].schemaChanges.inputSchema` one element reads

```json
{"op":"changed","path":"$.\"anyOf\"[0].\"required\"[0]","old":"number","new":"company_number"}
```

This shows which argument the advertised schema required. A server may still accept the old name. No tool call or compatibility test is implied.

* `tool` matches one exact, case-sensitive name (1–256 characters). Omit `field` to see additions, removals and modifications. With `field`, only edits of that member on a surviving tool count. Allowed values are `inputSchema`, `outputSchema` and `description`. An edit to a description **inside** a schema belongs to that schema.
* Schema paths carry `added`, `removed` or `changed`. Only short identifiers in `required` and `type` may carry values. Omitted values, including examples, descriptions and defaults, can be inspected through the event link. Treat names and paths as untrusted data.
* `filter` scopes `changes` and `verdict`. Counts, digests and `sameAtBounds` describe the whole server. `unchanged` does not prove a tool exists. When a diff is missing or only names are available, a lack of matches gives `unknown`.
* Filtering happens before the 20-name preview. A focused query scans up to 128 current events and returns up to 40 matches. For large summaries it can read up to 3 Mi characters per event and 12 Mi characters extra per query. Stored schema diffs cover up to 200 paths per member. The preview reserves the event links first, then shares path space among events and schema members in turn. Narrow the interval for more detail. Check `truncated`, `detail-limit`, `archive-limit` and `missing-diff` before drawing conclusions.

## Reading the evidence

- `since` is required. The baseline is the last attempt at or before 00:00 UTC. Events follow that instant. `until` includes the whole UTC date up to now and defaults to today. Dates use YYYY-MM-DD. Invalid dates, reversed intervals and future dates return HTTP 400.
- `before` and `after` report the actual attempts, including failures. Check `observedAt` and `status`. A missing later read can leave both pointing at the baseline. `sameAtBounds` is null if the two attempts cannot be compared. A true value can coexist with `verdict: changed` after a reversion.
- `toolCounts` lists the first observation of each consecutive count. A change to a description or schema can leave the count unchanged. `changes` lists additions, removals, modified fields and links to the original records. An observed time can be later than the publisher's edit.
- `changed` reports evidence within the period, even when the last attempt failed. `unchanged` requires consistent observations with no coverage warnings. `unknown` means the observations do not support either conclusion. An access change or a protocol change can make reads incomparable.
- Inspect `coverage` (`complete`, `partial`, `none`), `reasons` and `gaps`. Even complete coverage is periodic sampling. Gaps over 48 hours, failed attempts, missing diffs and ambiguous timestamps are flagged. The previous log groups repeated observations into runs. `runUntil` gives the end of such a run, which can extend beyond a boundary. Links under `/log/` identify predecessor evidence.
- The response bounds the search to 2,048 in-window attempts plus a final attempt when needed, 40 events, 41 count entries, ten failed attempts and ten candidates. Each event lists at most 20 names per kind and 12 modified fields per tool. Detailed events share a 48,000-byte budget. If `truncated` is true, narrow the period and follow the evidence links. HTTP archive paging and indexed reads have separate limits as described below.

## Find a change to an input argument

Source version 0.14.42 adds four optional inputs to the same capability. Use a matching client and server. In a log that covers the example dates, this request asks when the `fields` argument changed from a string to an array.

```sh
curl -fsS "$BASE/api/v1/changes-by-date" -H 'Content-Type: application/json' \
  -d '{"endpoint":"https://api.xdata.kr/mcp","since":"2026-12-05","until":"2026-12-09","tool":"naver_searchad__adgroups__update","argument":"fields","operation":"type-changed","fromType":"string","toType":"array"}'
```

[Event 291241](https://histor.modelmarket.dev/log/api/v1/changes/291241) shows this transition. Another edit on the same UTC day touched other properties. A later edit removed the argument. Neither answers this question. The `matchingEvents` count covers recorded matches in the scanned range before the display limit. If several events meet a predicate, inspect every returned link. The first or nearest one may describe a different occurrence.

| Input | Meaning |
|---|---|
| `argument` | Exact case-sensitive top-level input property, 1–256 characters. Requires `tool`, implies `field: inputSchema`. Dots and brackets are literal. |
| `operation` | Requires `argument`. Omit to see any change to the property or its membership in `required`. |
| `fromType`, `toType` | Use with `type-changed`. A lost or gained declared type. Either or both can be supplied. Types must differ. Use the string `"null"` for the JSON null type. |

* `added` and `removed` compare property presence when the tool exists on both sides. A removal also drops any prior requirement. `required` covers an added requirement, including a new mandatory property. `optional` requires a property that remains present. Reordering `required` alone does not count.
* `type-changed` compares the declared type sets, including type arrays and explicit types under `anyOf` and `oneOf`. `enum-added` and `enum-removed` compare declared choices on the property and its items. `item-required` and `item-optional` compare membership in the direct item schema's `required` list.
* `constraint-changed` covers direct bounds, length, pattern, multiplicity, uniqueness, property counts, format, constant and additional-property rules. `description-changed` selects edits to the property's description. `schema-changed` includes all changes inside a retained property. Operations can overlap. HISTOR does not resolve remote references, evaluate arbitrary JSON Schema logic or execute a client call.
* Read `changes[].modified[].argumentChange` for operations, old and new type sets and mandatory flags. The paths in this mode identify the property and required list. Full before/after tool sets are checked against both MTL/1 digests, including when a display diff stops at 200 paths. Enum values, descriptions and defaults stay out of this projection. No exact answer is inferred from a missing, invalid or over-budget snapshot. Look for `snapshot-missing`, `snapshot-invalid` and `snapshot-limit`.

## External reports

The hosted service can show an independent report even when its own observation is missing.
For example, query the date API or `histor_changes_by_date` with this input.

```json
{"endpoint":"https://mcp.astroway.info/mcp/human-design","tool":"astroway_hd_circuitry","argument":"ayanamsaId","operation":"type-changed","since":"2026-12-10","until":"2026-12-10"}
```

[ScraperWatch](https://scraperwatch.com/mcp-changes/2026-12/) reports a narrowing of this argument
in row 31 of its [December F7 CSV](https://scraperwatch.com/mcp-changes/2026-12/f7-verdicts.csv).
The source day is the day of the report's observation. The exact edit time and full tool sets are
unknown. HISTOR can return `verdict: unknown` alongside this record.

* `externalEvidence` is optional. Its provider, report and source links, SHA-256 of the original CSV
  and one-based row numbers after the header let you trace a claim to its source. `assessment` is
  ScraperWatch's judgement of compatibility. A removed argument can remain accepted in an open schema.
* Each record contains a source day, tool, field and selected argument changes. These search predicates
  describe a subset of the reported edits. Both the original target ID and the exact endpoint must match.
  A report never follows a redirect, a related target, or a name match. The source day must fall inside
  the query window. At most 32 matching records are returned. Narrow the date range or select a tool when
  `externalEvidence.truncated` is true. Absence of a record does not establish that no change occurred.
* The source is joined after computing the native result. It cannot change `changes`, `comparisons`,
  `verdict`, `coverage`, bounds or gaps. A receipt authenticates the returned attribution. No historical
  reading, log entry, signature on a past event or MTL/1 digest is created from a third-party statement.

### Operator import

The feature is off by default. From the monorepo root, use Python 3.11+ with a local copy of the
December F7 file in `$PANEL`. The two reviewed mapping tables supply search predicates and the
original IDs. They do not supply verdicts to the index. The compiler checks all three input hashes
before accepting records. It performs no network or database operations.

```sh
histor/.venv/bin/python histor/deploy/import_scraperwatch.py "$PANEL" \
  artifacts/histor-argument-replay-2027-01-01/replay.csv \
  artifacts/histor-prod-01442-2027-01-01/http.csv evidence.json
```

The reproducible artifact SHA-256 is `562ec36c03e4c4b334de2ba5187cda661d3bfefb23aa9d17da360edd89436212`.
The compiler accepts identical existing output and refuses to replace different content. Mount the
file read-only and set `HISTOR_EXTERNAL_EVIDENCE_FILE` on the query process. The application loads
only the reviewed digest at startup. Verify a candidate instance before routing traffic. Unset the
variable and restart the query process to disable the index. A new source release requires a review
of its inputs, mappings and compiled digest.

## Read across addresses and logs

**Different addresses.** `relatedTargets` lists up to ten other HTTP addresses registered under the same name. An endpoint can have moved or there can be parallel transports. Check the listing dates, then send a separate request with the chosen `targetId` in place of the old selector. In the web form use the separate check button. A delisted address retains its own `lastObserved` and `lastListed`, when available. Listing metadata is current, independent of the requested window. No requests are sent to those addresses.

**Between logs.** On the same target, consecutive successful reads from different logs can have different digests without a corresponding event. `comparisons` carries a computed difference when the protocols and recorded access agree and the data is available. It includes `source: computed-across-logs`, `fromObservedAt`, `toObservedAt` and both digests. A legacy log without an access column is marked `accessEvidence: legacy-unrecorded` and is never paired with a signed-in read. No event ID, event URL or exact edit time is invented. Coverage remains partial with `missing-diff`. A signed answer authenticates the result of the query. It does not append an event.

**Protocol gaps.** `gaps[].diagnostic` can include the negotiation stage, HTTP status, a coarse media type and a fixed category for malformed JSON-RPC errors. Earlier failures may have only the category. A malformed response still blocks automatic downgrade. Diagnostics contain no raw response body, headers or access tokens.

### Operator configuration for a frozen archive

Keep `HISTOR_DATABASE_URL` pointed at the current database. For deep history, set `HISTOR_PREDECESSOR_BASE` to the public predecessor base and supply `HISTOR_ARCHIVE_DATABASE_URL` separately through the operator's secret environment. Use a PostgreSQL role with SELECT on the frozen log's `meta`, `targets`, `observations`, `changes` and `blobs`. Confirm the predecessor leaf, its final server import and the matching successor origin first. The archive uses a separate pool, read-only transactions and a five-second statement timeout. It runs no migrations, crawler or signer on the archive. Keep the two databases separate.

Indexed reads seek directly to the requested dates and include the actual preceding attempt. Each log has a limit of 2,048 attempts plus the end sample, and 128 events for a focused query. Narrow the window on `archive-limit`, `event-limit` or `read-limit`. A focused request reads up to 64 distinct tool sets, 4 MiB each and 32 MiB combined. A server-wide computed comparison has a 6 MiB combined budget.

Without archive database access, the predecessor HTTP reader can follow up to four additional 20-event pages using the last cursor. It checks the target ID and a strictly decreasing cursor and stops on a failed or oversized page. A compressed timeline may still lack a baseline. Resolving archive-only URLs and computing comparisons across logs require the indexed connection. In HTTP-only mode an argument check also needs both tool sets in the current store.

## Проверка с указанной даты

В исходниках 0.14.42 добавлены фильтры `argument` и `operation`. Укажите точное имя входного аргумента вместе с `tool`. Например, `required` находит момент, когда аргумент стал обязательным, а `removed` — когда его убрали. Для `type-changed` можно задать исчезнувший тип в `fromType` и новый в `toType`. Пример с `fields` выше находит именно переход со строки на массив. Проверяются обе полные схемы и их хеши. Одна лишь перестановка списка обязательных полей не считается изменением обязательности.

`changes` содержит записи журнала. `comparisons` показывает отдельно вычисленные различия между снимками на границе журналов. Пара снимков не устанавливает точное время правки. Адреса из `relatedTargets` проверяются отдельным запросом с `targetId`. Общее имя в реестре ещё не доказывает, что история адресов совпадает. Для снятого с реестра адреса смотрите `lastObserved`, а при ошибке протокола — `gaps[].diagnostic`. Если сопоставимых данных нет, ответ остаётся `unknown`.

С версии исходников 0.14.41 можно указать точное имя инструмента в `tool`. Регистр имеет значение. Без `field` видны добавления, удаления и правки. С `field` видны только изменения выбранного поля у существующего инструмента. Для `inputSchema` и `outputSchema` в `schemaChanges` есть пути полей и тип операции. Для `description` фиксируется сам факт правки описания инструмента.

В примере выше `company_lookup` изменил обязательный аргумент с `number` на `company_number`. Это наблюдение о схеме на 3 декабря. По нему нельзя установить, перестал ли работать старый вызов. Итог относится к фильтру, а счётчики и хеши — ко всему серверу. Если нет полных данных и совпадений, ответом будет `unknown`. Открыть форму можно [здесь](https://modelmarket.dev/tools/ru/histor-check).

В форме `/tools/histor-check` укажите адрес и дату начала. Оставьте дату окончания пустой для проверки до текущего момента. Без обеих дат форма показывает текущую запись. Для MCP используйте `histor_changes_by_date`, для маркета — бесплатную `histor.changes_by_date@v1`. Примеры выше работают на экземпляре с новой версией. Для сравнения с ранее одобренным набором остаётся `histor.changed_since@v1`.

Начало периода — 00:00 UTC. Последний день включён. `before` и `after` показывают реальные попытки чтения. `sameAtBounds` относится только к границам, а `verdict` учитывает весь период. Например, у Dietitians с 1 по 22 декабря 2026 года видно 8 → 11 → 7 инструментов. Три инструмента появились [2 декабря](https://histor.modelmarket.dev/log/api/v1/changes/246582) и исчезли [19 декабря](https://histor.modelmarket.dev/log/api/v1/changes/422441). По двум крайним снимкам этого не видно.

При `coverage: partial` смотрите `reasons` и статус последней попытки. Правка описания до потери доступа подтверждает изменение внутри периода. Число инструментов на конец периода при этом может быть неизвестно. `unknown` означает, что для вывода недостаточно сопоставимых данных. Даже при `complete` изменения между двумя наблюдениями могли остаться незамеченными.
