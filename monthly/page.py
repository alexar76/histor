"""HISTOR Monthly, the pages: every issue, the series page, BibTeX and the feed, from issues.json and each summary.json.

    python3 -I page.py DATA OUT      DATA/<issue>/{summary.json,first-changes.csv}; writes OUT/index.html, feed.xml, OUT/<issue>/…
    page.py --zenodo ISSUE OUT       what to type into Zenodo's form for that issue

The PDF is the issue's page printed (`pdf.sh`): one source, so the two cannot differ. A title, a date or a DOI is
edited in issues.json, a month's own observation in notes/<issue>.html. No verdict about a server appears here.
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import date, datetime
from html import escape as esc
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = "https://histor.modelmarket.dev"
BASE = f"{SITE}/datasets/monthly"
SERIES = "HISTOR Monthly"
SERIES_DOI = None  # Zenodo's DOI for all versions, once No. 1 is there: every later PDF and the series page name it
WHAT = "How many remote MCP servers changed their tool list in 30 days, how many did it without a new version, and how many went back."
CSS = """*{box-sizing:border-box}body{margin:0;background:#101817;color:#eef5ef;font:1.05rem/1.6 system-ui,sans-serif}main{max-width:49rem;margin:auto;padding:2rem 1.1rem 4rem}
nav,footer{font-size:.94rem}a{color:#9ce3c0;text-underline-offset:.16em}h1{font:600 clamp(2rem,6vw,3.2rem)/1.1 Georgia,serif;letter-spacing:-.02em;margin:.5rem 0 1rem}
h2{font:600 1.5rem/1.2 Georgia,serif;margin:2.2rem 0 .6rem}p,ul{max-width:43rem}ul{padding-left:1.2rem}.issue{margin:2.2rem 0 0;color:#a9bdb4}
.numbers{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;margin:1.6rem 0}.numbers div{border-top:3px solid #8fe0b8;padding-top:.6rem}.numbers b{display:block;font:600 2.3rem/1.1 Georgia,serif}.numbers span{color:#c3d3ca;font-size:.95rem;display:block;line-height:1.4;margin-top:.3rem}
figure{margin:1.6rem 0;max-width:43rem}svg{width:100%;height:auto;font:14px system-ui,sans-serif}svg text{fill:#a9bdb4}svg text.v{fill:#eef5f1;font-weight:600}.grid{stroke:#2c3d36}.line{fill:none;stroke:#8fe0b8;stroke-width:2}.dot{fill:#8fe0b8;stroke:#101817;stroke-width:2}figcaption{color:#a9bdb4;font-size:.92rem;margin-top:.4rem}
.tw{overflow-x:auto}table{width:100%;border-collapse:collapse;margin:1rem 0}td,th{border-bottom:1px solid #42554d;text-align:left;padding:.5rem .4rem;vertical-align:top}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
code,pre{font-size:.9em}code{overflow-wrap:anywhere}pre{background:#0a1110;border:1px solid #2c3d36;border-radius:.4rem;padding:.9rem 1rem;overflow-x:auto;line-height:1.5}.cite{border-left:3px solid #8fe0b8;padding:.2rem 0 .2rem 1rem;overflow-wrap:anywhere}
.download{display:inline-block;padding:.6rem 1.1rem;background:#aeedca;color:#10231b;font-weight:700;border-radius:.35rem;text-decoration:none;margin:0 .5rem .5rem 0}footer{margin-top:2rem}.paper{display:none}
@media(max-width:560px){svg{font-size:19px}.numbers{grid-template-columns:1fr}main{padding:1.25rem .9rem 2rem}}
@page{size:A4;margin:15mm 17mm}
@media print{body{background:#fff;color:#111;font-size:10pt;line-height:1.42}main{max-width:none;padding:0}.screen{display:none!important}.paper{display:block}a{color:#0b5a3c}h1{font-size:21pt;margin:.2rem 0 .5rem}h2{font-size:13pt;margin:1rem 0 .3rem;break-after:avoid}p,ul,figure{max-width:none;margin:.45rem 0}
.issue,.numbers span,figcaption,svg text{color:#444;fill:#444}svg text.v{fill:#111}.numbers{grid-template-columns:repeat(3,1fr);margin:.8rem 0}.numbers div{border-color:#1a7a54}.numbers b{font-size:21pt}.grid{stroke:#ccc}.line{stroke:#1a7a54}.dot{fill:#1a7a54;stroke:#fff}td,th{border-color:#bbb;padding:.22rem .3rem}figure,table,.cite{break-inside:avoid}figure svg{max-height:62mm}.cite{border-color:#1a7a54}footer{margin-top:.8rem;font-size:9pt}figcaption{font-size:9pt}.numbers span{font-size:9.5pt}}"""


def day(d: str | date) -> str:
    d = date.fromisoformat(d[:10]) if isinstance(d, str) else d
    return f"{d.day} {d:%B %Y}"


def short(d: str) -> str:
    d = date.fromisoformat(d[:10])
    return f"{d.day} {d:%b}"


def month(issue: str) -> str:
    return f"{datetime.strptime(issue, '%Y-%m'):%B %Y}"


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%"


def url(i: dict) -> str:
    return f"{BASE}/{i['issue']}/"


def citation(i: dict) -> str:
    where = f"https://doi.org/{i['doi']}" if i.get("doi") else url(i)
    return f"Artamokhov, A. ({i['published'][:4]}). {i['title']} ({SERIES}, No. {i['number']}, {month(i['issue'])}). HISTOR, modelmarket.dev. {where}"


def bibtex(i: dict) -> str:
    d = date.fromisoformat(i["published"])
    rows = ["author = {Artamokhov, Aleksandr}", f"title = {{{{{i['title']}}}}}", f"type = {{{{{SERIES}}}}}", f"number = {{{i['number']}}}",
            "institution = {{HISTOR, modelmarket.dev}}", f"year = {{{d.year}}}", f"month = {d:%b}".lower(), f"url = {{{url(i)}}}"]
    if i.get("doi"):
        rows.append(f"doi = {{{i['doi']}}}")
    return f"@techreport{{histormonthly{i['issue'].replace('-', '')},\n  " + ",\n  ".join(rows) + "\n}\n"


def figure(r: dict) -> str:
    curve, last = r["stillMatchingByDay"], len(r["stillMatchingByDay"]) - 1
    floor = min(60, int(min(curve) // 10 * 10))
    X, Y = (lambda d: 52 + d * 600 / last), (lambda v: 20 + (100 - v) * 200 / (100 - floor))
    grid = "".join(f'<line class="grid" x1="52" x2="652" y1="{Y(v):.0f}" y2="{Y(v):.0f}"/><text x="44" y="{Y(v) + 5:.0f}" text-anchor="end">{v}%</text>' for v in range(floor, 101, 10))
    ticks = "".join(f'<text x="{X(d):.0f}" y="250" text-anchor="{"end" if d == last else "middle"}">{short(r["from"]) if d == 0 else short(r["until"]) if d == last else f"day {d}"}</text>' for d in (0, 10, 20, last))
    line = " ".join(f"{X(d):.1f},{Y(v):.1f}" for d, v in enumerate(curve))
    hover = "".join(f'<circle cx="{X(d):.1f}" cy="{Y(v):.1f}" r="9" fill="transparent"><title>day {d}: {v}% still match</title></circle>' for d, v in enumerate(curve))
    marks = "".join(f'<circle class="dot" cx="{X(d):.1f}" cy="{Y(curve[d]):.1f}" r="4.5"/><text class="v" x="{X(d) + dx:.0f}" y="{Y(curve[d]) - 12:.1f}" text-anchor="{a}">{curve[d]:.0f}%</text>' for d, dx, a in ((7, 4, "start"), (last, 0, "end")))
    label = f"Share of {r['servers']:,} remote MCP servers whose tool list still equals the one of {short(r['from'])}: {curve[7]:.0f}% after a week, {curve[last]:.0f}% after {last} days"
    return (f'<figure><svg viewBox="0 0 672 262" role="img" aria-label="{label}">{grid}{ticks}<polyline class="line" points="{line}"/>{marks}{hover}</svg>'
            f'<figcaption>Share of servers that had not yet changed the list they served on {day(r["from"])}. The scale starts at {floor}%, not at zero.</figcaption></figure>')


def numbers(r: dict) -> str:
    c = r["changed"]
    return (f'<div class="numbers"><div><b>{r["changedShare"]}%</b><span>served another tool list at least once: {c:,} of {r["servers"]:,} servers</span></div>'
            f'<div><b>{pct(r["serverVersionDidNotMove"], c)}</b><span>of those did it without a new server version: {r["serverVersionDidNotMove"]:,}</span></div>'
            f'<div><b>{r["backToThePinnedSet"]:,}</b><span>of those ended the month on the list they started with</span></div></div>')


def head(title: str, desc: str, link: str, extra: str = "") -> str:
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{link}"><link rel="alternate" type="application/atom+xml" title="{SERIES}" href="{BASE}/feed.xml">
<meta property="og:type" content="article"><meta property="og:url" content="{link}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{SITE}/assets/og.png"><meta name="twitter:card" content="summary_large_image">
{extra}<style>{CSS}</style></head><body><main>'''


def rules(r: dict, of_issue: bool = True) -> str:
    """The same rules on every page; an issue adds its own counts to them."""
    return f'''<ul>
<li>The window is the 30 days that end on the 20th of the month at 16:30 UTC.</li>
<li>Remote servers in the official MCP Registry that HISTOR had read before the window and still read in its last three days, without an account. Servers that want a sign-in are not here, and they may behave differently.</li>
<li>A change is a different <a href="https://github.com/alexar76/mcp-tool-set-digest">tool-set digest</a>: name, description, input schema and output schema of every tool. The order of tools and the annotations do not count.</li>
<li>“Without a new server version” means the version a server reports about itself was the same before and after{f"; {r['ofThemReportNoVersion']:,} of these servers report none" if of_issue and r.get("ofThemReportNoVersion") else ""}.</li>
<li>Hosts with more than 1,000 endpoints are left out: {", ".join(f"<code>{esc(h)}</code>" for h in r["hostsLeftOut"])}{f". With every remaining host counted once, the share is {r['meanShareWithEachHostOnce']}%" if of_issue else " in the latest issue"}.</li>
<li>HISTOR reads a server from once a day to every half hour. A change that came and went between two readings is not counted. npm and PyPI packages are not in this report.</li>
</ul>'''


def issue_page(i: dict, r: dict) -> str:
    n, c, curve, link = r["servers"], r["changed"], r["stillMatchingByDay"], url(i)
    half = next(d for d, v in enumerate(curve) if v <= 100 - r["changedShare"] / 2)
    desc = f"{n:,} remote MCP servers, {day(r['from'])} to {day(r['until'])}: {r['changedShare']}% served another tool list, {pct(r['serverVersionDidNotMove'], c)} of those without a new server version."
    who = f"{SERIES}, No. {i['number']}, {month(i['issue'])}"
    meta = {"citation_title": i["title"], "citation_author": "Artamokhov, Aleksandr", "citation_publication_date": i["published"].replace("-", "/"),
            "citation_technical_report_institution": "HISTOR, modelmarket.dev", "citation_technical_report_number": f"{SERIES} {i['number']}", "citation_pdf_url": link + pdf_name(i), **({"citation_doi": i["doi"]} if i.get("doi") else {})}
    ld = {"@context": "https://schema.org", "@type": "Report", "name": i["title"], "reportNumber": str(i["number"]), "url": link, "datePublished": i["published"], "inLanguage": "en", "license": "https://creativecommons.org/licenses/by/4.0/",
          "author": {"@type": "Person", "name": "Aleksandr Artamokhov"}, "publisher": {"@type": "Organization", "name": "modelmarket.dev", "url": "https://modelmarket.dev/"}, "isPartOf": {"@type": "Periodical", "name": SERIES, "url": BASE + "/"},
          **({"identifier": "https://doi.org/" + i["doi"]} if i.get("doi") else {})}
    ld_json = json.dumps(ld, ensure_ascii=False).replace("</", "<\\u002f")
    extra = "".join(f'<meta name="{k}" content="{esc(v)}">\n' for k, v in meta.items()) + f'<script type="application/ld+json">{ld_json}</script>\n'
    table = "".join(f'<tr><td>{k[0].upper() + k[1:]}</td><td class="n">{v:,}</td><td class="n">{pct(v, c)}</td></tr>' for k, v in sorted(r["firstChange"].items(), key=lambda kv: -kv[1]))
    s = r.get("sameServers")
    same = f'<p>The registry grows, and newer servers change more often. On the {s["servers"]:,} servers that this issue and the previous one both counted, {s["changedShare"]}% changed this time and {s["changedShareThen"]}% then.</p>' if s else ""
    notes = HERE / "notes" / f"{i['issue']}.html"
    doi = f' · <a href="https://doi.org/{i["doi"]}">doi:{i["doi"]}</a>' if i.get("doi") else ""
    return head(f"{i['title']} | {who}", desc, link, extra) + f'''<nav class="screen"><a href="/">HISTOR</a> / <a href="/datasets/">Open data</a> / <a href="/datasets/monthly/">{SERIES}</a></nav>
<p class="issue">{who}{doi}</p>
<h1>{esc(i["title"])}</h1>
<p class="paper">Aleksandr Artamokhov, HISTOR (modelmarket.dev). Published {day(i["published"])}. <a href="{link}">{link}</a></p>
<p>Suppose a gateway had pinned the tool list of every remote server in the official MCP Registry on {day(r["from"])}. By {day(r["until"])}, {c:,} of {n:,} servers ({r["changedShare"]}%) had served a different list at least once. Half of those pins had tripped by day {half}.</p>
{numbers(r)}
{figure(r)}
{same}
<h2>What a pin trips on first</h2>
<div class="tw"><table><thead><tr><th>First change on the server</th><th class="n">Servers</th><th class="n">Share</th></tr></thead><tbody>{table}</tbody></table></div>
<p>When several things changed at once, the server is counted in the first group that fits: removed, added, input schema, output schema, description. A change is a date and a difference, not an accusation: most are ordinary releases.</p>
{notes.read_text() if notes.exists() else ""}
<div class="screen"><h2>What to do with an alert</h2>
<p>An alert says that the list changed. It does not say whether it changed for everyone or only for you. The <a href="/datasets/baseline/">signed daily baseline</a> answers that on your own machine:</p>
<pre><code>python3 histor_baseline.py check https://mcp.context7.com/mcp</code></pre>
<p><code>same</code> means the publisher changed it for every client without an account: read the change and pin again. <code>different</code> means HISTOR was given another list: look before you approve.</p></div>
<h2>How it was counted</h2>
{rules(r)}
<h2 id="cite">Cite this issue</h2>
<p class="cite">{esc(citation(i))}</p>
{f'<p>All issues of the series: <a href="https://doi.org/{SERIES_DOI}">https://doi.org/{SERIES_DOI}</a>.</p>' if SERIES_DOI else ""}
<p class="screen"><a class="download" href="{pdf_name(i)}">PDF</a><a class="download" href="cite.bib">BibTeX</a><a class="download" href="first-changes.csv">First change of each server (CSV)</a></p>
<p>The numbers behind the figure and the table: <a href="{link}summary.json">summary.json</a>; every changed server: <a href="{link}first-changes.csv">first-changes.csv</a>. CC BY 4.0. The log behind them: <a href="{SITE}/">{SITE}</a>.</p>
<footer>Published {day(i["published"])}{f'. Revised {day(i["revised"])}: {esc(i.get("revision", "series number, citation and PDF added, the numbers are the same"))}' if i.get("revised") else ""}. Corrections: <a href="mailto:qwezzy721@gmail.com">qwezzy721@gmail.com</a>.</footer></main></body></html>
'''


def pdf_name(i: dict) -> str:
    return f"histor-monthly-{i['issue']}.pdf"


def following(issue: str) -> date:
    y, m = map(int, issue.split("-"))
    return date(y + m // 12, m % 12 + 1, 20)


def series_page(issues: list[dict], data: dict[str, dict]) -> str:
    last = issues[-1]
    r = data[last["issue"]]
    rows = ""
    for i in reversed(issues):
        d = data[i["issue"]]
        doi = f'<a href="https://doi.org/{i["doi"]}">{i["doi"]}</a>' if i.get("doi") else ""
        rows += (f'<tr><td>{i["number"]}</td><td><a href="{i["issue"]}/">{month(i["issue"])}</a></td><td class="n">{d["servers"]:,}</td><td class="n">{d["changedShare"]}%</td>'
                 f'<td class="n">{pct(d["serverVersionDidNotMove"], d["changed"])}</td><td class="n">{d["backToThePinnedSet"]:,}</td><td><a href="{i["issue"]}/{pdf_name(i)}">PDF</a>{" · " + doi if doi else ""}</td></tr>')
    return head(f"{SERIES}: MCP tool lists that changed, month by month", WHAT, BASE + "/") + f'''<nav><a href="/">HISTOR</a> / <a href="/datasets/">Open data</a> / {SERIES}</nav>
<h1>{SERIES}</h1>
<p>{WHAT} One short dated report a month, counted from the public log by the same rules, each with a permanent address to cite.</p>
<h2>Latest: <a href="{last["issue"]}/">No. {last["number"]}, {month(last["issue"])}</a></h2>
{numbers(r)}
<h2>All issues</h2>
<div class="tw"><table><thead><tr><th>No.</th><th>Month</th><th class="n">Servers</th><th class="n">Changed</th><th class="n">Same version</th><th class="n">Went back</th><th>Files</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>“Same version” and “went back” are counted among the servers that changed. The next issue covers the 30 days to {day(following(last["issue"]))} and comes out in the days after it. <a href="feed.xml">Atom feed</a>.</p>
<h2>Comparing months</h2>
<p>The registry grows, and newer servers change more often, so a higher share does not mean that the same servers became less stable. From No. 2 on every issue also gives the share for the servers it has in common with the issue before it.</p>
<p>No. 1 was counted in HISTOR’s first log, which was closed on 20 December 2026; from No. 2 on the count comes from its <a href="{SITE}/datasets/log-fork-2026-12-08/">successor</a>.</p>
<h2>The rules</h2>
{rules(r, of_issue=False)}
<p>A rule that changes gets a date here, and the earlier issues keep their numbers. HISTOR gives no safety rating, so this report names no good or bad servers.</p>
<h2>Cite</h2>
<p>Cite the issue you used: its page has the reference, the BibTeX entry and the PDF. For your own counts use the data, by <a href="/datasets/cite/">snapshot date</a>.{f' The series as a whole: <a href="https://doi.org/{SERIES_DOI}">doi:{SERIES_DOI}</a>.' if SERIES_DOI else ""}</p>
<footer>CC BY 4.0. Corrections: <a href="mailto:qwezzy721@gmail.com">qwezzy721@gmail.com</a>.</footer></main></body></html>
'''


def feed(issues: list[dict], data: dict[str, dict]) -> str:
    entries = "".join(f'''<entry><title>{SERIES} No. {i["number"]}, {month(i["issue"])}: {esc(i["title"])}</title><id>{url(i)}</id><link href="{url(i)}"/><published>{i["published"]}T12:00:00Z</published><updated>{i.get("revised") or i["published"]}T12:00:00Z</updated>
<summary>{data[i["issue"]]["changedShare"]}% of {data[i["issue"]]["servers"]:,} remote MCP servers changed their tool list in 30 days, {pct(data[i["issue"]]["serverVersionDidNotMove"], data[i["issue"]]["changed"])} of those without a new server version.</summary></entry>
''' for i in reversed(issues))
    newest = max(i.get("revised") or i["published"] for i in issues)
    return f'''<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>{SERIES}</title><id>{BASE}/</id><link href="{BASE}/"/><link rel="self" href="{BASE}/feed.xml"/><updated>{newest}T12:00:00Z</updated><author><name>HISTOR, modelmarket.dev</name></author>
{entries}</feed>
'''


def zenodo(i: dict, r: dict) -> str:
    return f'''Resource type: Publication / Report
Title: {i["title"]} ({SERIES}, No. {i["number"]}, {month(i["issue"])})
Publication date: {i["published"]}
Creator: Artamokhov, Aleksandr
Version: {i["issue"]}
Language: English
License: Creative Commons Attribution 4.0 International
Publisher: HISTOR, modelmarket.dev
Description: {r["servers"]:,} remote MCP servers from the official MCP Registry, {day(r["from"])} to {day(r["until"])}. {r["changedShare"]}% served another tool list at least once, {pct(r["serverVersionDidNotMove"], r["changed"])} of those without a new server version, {r["backToThePinnedSet"]} ended the month on the list they started with. Counted from HISTOR, the public transparency log of MCP tool definitions. Files: the report (PDF), the first change of each server (CSV), the numbers (JSON).
Related work: is identical to {url(i)} ; is derived from 10.5281/zenodo.23512759
Files: {pdf_name(i)}, first-changes.csv, summary.json
'''


def main(data_dir: str, out_dir: str) -> None:
    issues, out = json.loads((HERE / "issues.json").read_text()), Path(out_dir)
    data = {i["issue"]: json.loads((Path(data_dir) / i["issue"] / "summary.json").read_text()) for i in issues}
    if [i["number"] for i in issues] != list(range(1, len(issues) + 1)) or any(data[k]["issue"] != k for k in data):
        raise SystemExit("issues.json and the counts do not belong together")
    for i in issues:
        o = out / i["issue"]
        o.mkdir(parents=True, exist_ok=True)
        (o / "index.html").write_text(issue_page(i, data[i["issue"]]), encoding="utf8")
        (o / "cite.bib").write_text(bibtex(i), encoding="utf8")
        for f in ("summary.json", "first-changes.csv"):
            shutil.copyfile(Path(data_dir) / i["issue"] / f, o / f)
    (out / "index.html").write_text(series_page(issues, data), encoding="utf8")
    (out / "feed.xml").write_text(feed(issues, data), encoding="utf8")
    print("issues:", ", ".join(i["issue"] for i in issues))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--zenodo":
        one = next(i for i in json.loads((HERE / "issues.json").read_text()) if i["issue"] == sys.argv[2])
        print(zenodo(one, json.loads((Path(sys.argv[3]) / sys.argv[2] / "summary.json").read_text())))
    elif len(sys.argv) == 3:
        main(*sys.argv[1:])
    else:
        raise SystemExit(__doc__)
