# HISTOR Monthly

One short dated report a month, made to be cited: https://histor.modelmarket.dev/datasets/monthly/. Three numbers: how many
remote MCP servers changed their tool list in 30 days, how many of them without a new server version, how many ended on the list
they started with. No verdict about a server and no pattern counts: HISTOR gives no rating, and the pattern set changes, so such a
number would move because of us.

| File | What |
|---|---|
| `export.sql`, `count.py` | the count; the rules are in `count.py` and on the series page, the same for every issue |
| `histor-monthly.sh`, `.service`, `.timer` | on the log's host (histor-new): the 20th at 18:00 UTC counts the month into `/var/lib/histor-monthly/<issue>/` and says so on Telegram. Publishes nothing |
| `issues.json`, `notes/<issue>.html` | what a person writes: number, date, title, DOI, and the month's own observation |
| `page.py`, `pdf.sh`, `publish.sh` | pages, BibTeX and feed; the PDF (the page printed by Chrome); build and upload from a Mac |

## An issue

1. After the Telegram line read `/var/lib/histor-monthly/<issue>/summary.json`. `sameServers` has to be there: compare months on that,
   not on the headline share. A jump on the same servers means "look at the log first" (a move, a crawl gap), not news.
2. Look for keys in the addresses: `grep -iE '[?&](token|key|api_?key|secret|auth)[^=]*=' first-changes.csv` has to find nothing.
3. Add the issue to `issues.json` (next number, `"doi": null`) and, if the month has something to show, `notes/<issue>.html`.
4. `OUT=/some/folder histor/monthly/publish.sh --dry`, read the PDF and both pages on a desktop and a phone width.
5. `histor/monthly/publish.sh`. Published PDFs are fetched and kept, never printed again.
6. `python3 histor/monthly/page.py --zenodo <issue> <data folder>` prints the fields for Zenodo (a new version of the series' record).
   When the DOI is known, put it into `issues.json` and publish again: the page and BibTeX get it. The series' own DOI goes into
   `SERIES_DOI` in `page.py`.
7. Update the sentence about the latest issue in `deploy/nginx/llms.txt`.

## What was checked on 1 January 2027

- December counted again from the first log by this program: 16,265 servers, 5,740 changed, 4,343 without a new version, 27 went back;
  the daily curve and every row of the CSV equal to those published on 23 December.
- The successor log, 21 December to 1 January: on the 16,050 servers both windows have, 21.9% changed in 11 days, against 21.2% in
  the first 11 days of December's window (16,280 servers). The log switch did not move the number. Servers new to the count change
  more often: 31.3% of 12,095.
- The host job ran end to end against the first log in a separate folder (29 s). January itself has not run yet: first time on
  20 January, 18:00 UTC.
- The old address `/datasets/pins-2026-12/` is a link to `monthly/2026-12`; the files as first published are in
  `/var/lib/histor-monthly/pins-2026-12-as-first-published/`.

After a log switch or a host move: `HISTOR_DB_CONTAINER` for the job, and the first issue on a new log needs every server read by it
before the window opens.
