# What changed on an MCP server since a date?

Available in the 0.14.40 source tree. Run these examples against an instance with the new routes and a populated log. A fresh local log will return `unknown`.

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

Use one selector per request. Supply a public HTTP(S) `endpoint` without credentials, query or fragment, a registry `name`, a `package` with the `npm:` or `pypi:` prefix, or a 16-character lowercase hexadecimal `targetId`. For an ambiguous lookup use a returned candidate's ID. Use the ID for a server known only to the predecessor log.

## Reading the evidence

- `since` is required. The baseline is the last attempt at or before 00:00 UTC. Events follow that instant. `until` includes the whole UTC date up to now and defaults to today. Dates use YYYY-MM-DD. Invalid dates, reversed intervals and future dates return HTTP 400.
- `before` and `after` report the actual attempts, including failures. Check `observedAt` and `status`. A missing later read can leave both pointing at the baseline. `sameAtBounds` is null if the two attempts cannot be compared. A true value can coexist with `verdict: changed` after a reversion.
- `toolCounts` lists the first observation of each consecutive count. A change to a description or schema can leave the count unchanged. `changes` lists additions, removals, modified fields and links to the original records. An observed time can be later than the publisher's edit.
- `changed` reports evidence within the period, even when the last attempt failed. `unchanged` requires consistent observations with no coverage warnings. `unknown` means the observations do not support either conclusion. An access change or a protocol change can make reads incomparable.
- Inspect `coverage` (`complete`, `partial`, `none`), `reasons` and `gaps`. Even complete coverage is periodic sampling. Gaps over 48 hours, failed attempts, missing diffs and ambiguous timestamps are flagged. The previous log groups repeated observations into runs. `runUntil` gives the end of such a run, which can extend beyond a boundary. Links under `/log/` identify predecessor evidence.
- The response bounds the search to 2,048 in-window attempts plus a final attempt when needed, 40 events, 41 count entries, ten failed attempts and ten candidates. Each event lists at most 20 names per kind and 12 modified fields per tool. Detailed events share a 48,000-byte budget. If `truncated` is true, narrow the period and follow the evidence links. The frozen log may only expose its most recent 20 events.

## Проверка с указанной даты

В форме `/tools/histor-check` укажите адрес и дату начала. Оставьте дату окончания пустой для проверки до текущего момента. Без обеих дат форма показывает текущую запись. Для MCP используйте `histor_changes_by_date`, для маркета — бесплатную `histor.changes_by_date@v1`. Примеры выше работают на экземпляре с новой версией. Для сравнения с ранее одобренным набором остаётся `histor.changed_since@v1`.

Начало периода — 00:00 UTC. Последний день включён. `before` и `after` показывают реальные попытки чтения. `sameAtBounds` относится только к границам, а `verdict` учитывает весь период. Например, у Dietitians с 1 по 22 декабря 2026 года видно 8 → 11 → 7 инструментов. Три инструмента появились [2 декабря](https://histor.modelmarket.dev/log/api/v1/changes/246582) и исчезли [19 декабря](https://histor.modelmarket.dev/log/api/v1/changes/422441). По двум крайним снимкам этого не видно.

При `coverage: partial` смотрите `reasons` и статус последней попытки. Правка описания до потери доступа подтверждает изменение внутри периода. Число инструментов на конец периода при этом может быть неизвестно. `unknown` означает, что для вывода недостаточно сопоставимых данных. Даже при `complete` изменения между двумя наблюдениями могли остаться незамеченными.
