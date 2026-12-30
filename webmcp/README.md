# HISTOR for the web

A signed daily record of the tools websites give browser agents (WebMCP), at <https://histor.modelmarket.dev/web/>.
Decided on 25 December 2026 after a test: 74 of 290 sites with tools of their own had changed them since October
(`artifacts/webmcp-change-2026-12-25/`).

| Part | Where it runs | What it may touch |
|---|---|---|
| `weblog.read` | reading host, 01:00 UTC | the public internet, one page load a site; holds no key |
| `weblog.discover` | reading host, 10:00 UTC | the same; walks the CrUX list for sites that are not on the list yet |
| `weblog take`, `weblog build` | HISTOR's host, hourly check at :20 | the key and the log; no network at all |

The only thing that passes between them is one file a day, `<date>.json.gz`, fetched over HTTPS and checked as untrusted
data: shape, sizes, and every digest recomputed (`weblog.book.parse_readings`).

## Rules
- robots.txt first (`User-agent: histor`), one visit a day and a second one only for a site whose tools differ, a named user agent,
  no way around a refusal. No tool is run, no form is sent.
- A change needs the same new tool set in two page loads of one day. "No tools" needs three reading days in a row.
- `entries.jsonl` is the log; all state is a replay of it. The key's marker (`key/head.json`) refuses a shortened or rewritten log.
- One day is taken once, in order. A missed day stays missed.
- A platform (same tool names on 50 sites) gets no more sites from discovery. Adult sites are not walked. Gambling sites are left
  out by name before a visit, and by the page's title, description and tools after it; `walk.json` keeps their names
  (`gamblingFound`), so a wrong guess can be put right.

## Numbers page
`/web/statistics/` (`weblog/figures.py`) counts the day's reading and the walk's totals, which `weblog.read` copies from `walk.json` into the daily
file (`walk`). Counts by others (Chrome's counters, the Browser Use directory) are fixed text with the day they were read: renew them by hand,
`OTHERS_READ` with them.

## Files on the hosts
Reading host: `/usr/local/sbin/histor-web-{run,firewall}`, image `histor-web-reader`, state in `/var/lib/histor-web-reader/state`;
the daily files in `/var/www/histor-web-readings`, served read-only at the address in `HISTOR_WEB_SOURCE`
(nginx snippet `histor-web-readings.conf`). The container runs under gVisor in its own network; the firewall drops
private ranges and this host.
HISTOR's host: `/usr/local/sbin/histor-web-publish`, `/etc/histor-web.env` (`HISTOR_WEB_SOURCE`), code in `/opt/histor-web/weblog`, image tag
`histor-web-signer` (a HISTOR image kept under its own name), log in `/var/lib/histor-web/book` (in the off-host backup), pages in
`/var/www/histor-web`, nginx snippets `histor-web.conf` and `histor-web-headers.conf`.

## Commands
```bash
cd histor && .venv/bin/python -m pytest -q webmcp/tests
```
`tests/browser_check.py` runs inside the reader image: real Chromium against pages it serves itself.
It covers the Chrome trial's flat `modelContext` definitions, the Community Group draft's
`toolManager` definitions with `naturalLanguageProperties`, and HTML form tools. The delayed
fixtures register an additional tool after 6.2 seconds through each JavaScript surface. A clock
test checks overlapping readiness signals, rejection, and the 10-second ceiling for an unsettled
promise. [Chrome trial API updates](https://developer.chrome.com/docs/ai/webmcp/updates#chrome-160) ·
[Community Group draft](https://webmachinelearning.github.io/webmcp/#toolmanager)

`histor-web-publish --rebuild` writes the pages again from the log, for a change of the templates.
Replay the log and all tool sets against the signed head: `python -m weblog --book <dir> check`.
