"""The public files: one page a site, the change list, the method, JSON, a feed and the tiles.

Everything a site wrote is somebody else's text. It is escaped here, once, and never becomes markup, a link or a
script; the pages' Content-Security-Policy allows no inline script either.
"""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from typing import Any

from histor.diffing import schema_diff, tool_set_diff
from weblog import BASE, ORIGIN, figures
from weblog.book import NONE, TOOLS, Book, save
from weblog.toolset import dumps, hex_name

HERE = Path(__file__).parent
CONTACT = "qwezzy721@gmail.com"
LATEST = 200
SHOWN_CHANGES = 60
RECENT_COMPARISONS = 14
# Keep the dated comparison cited by the WebMCP crawl article.
PINNED_COMPARISONS = (("2026-12-28", "2026-12-29"),)
OPENED = {"tools", "no-tools"}
STATUS = {
    "tools": "tools read", "no-tools": "the page opened and offered no tools", "refused": "the site refused our reader",
    "missing": "the address answered “not found”",
    "elsewhere": "the address led to another site (often a consent page)", "error": "the page did not load",
    "unreadable": "the tools had no readable form", "robots-disallowed": "robots.txt does not allow the page",
    "robots-unreachable": "robots.txt did not answer, so the page was not read",
}


def e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def day(value: str) -> str:
    d = datetime.strptime(value[:10], "%Y-%m-%d")
    return f"{d.day} {d.strftime('%B %Y')}"


def n(count: int, one: str, many: str = "") -> str:
    return f"{count:,} {one if count == 1 else many or one + 's'}"


def shell(title: str, about: str, path: str, body: str, *, index: bool = True) -> bytes:
    robots = "" if index else '<meta name="robots" content="noindex"/>\n'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"/>
<title>{e(title)}</title>
<meta name="description" content="{e(about)}"/>
{robots}<link rel="canonical" href="{BASE}/{e(path)}"/>
<link rel="alternate" type="application/atom+xml" title="Tool changes on websites" href="/web/feed.xml"/>
<meta property="og:type" content="website"/>
<meta property="og:title" content="{e(title)}"/>
<meta property="og:description" content="{e(about)}"/>
<meta property="og:url" content="{BASE}/{e(path)}"/>
<meta property="og:image" content="https://histor.modelmarket.dev/assets/og.png"/>
<meta name="theme-color" content="#05080d"/>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%2305080d'/%3E%3Cpath d='M16 6v6M16 12l-6 6M16 12l6 6M10 18l-3 6M10 18l3 6M22 18l-3 6M22 18l3 6' stroke='%235fe3ff' stroke-width='1.6' fill='none'/%3E%3Ccircle cx='16' cy='6' r='2.6' fill='%23ffd58a'/%3E%3C/svg%3E"/>
<link rel="stylesheet" href="/assets/fonts/fonts.css"/>
<link rel="stylesheet" href="/assets/histor.css"/>
<link rel="stylesheet" href="/web/static/web.css"/>
</head>
<body>
<div class="sky" aria-hidden="true"></div>
<nav><div class="wrap row">
  <a class="brand" href="/"><span class="pip" aria-hidden="true"></span>HISTOR</a>
  <div class="web-nav"><a href="/web/">Websites</a><a href="/web/changes/">Changes</a><a href="/web/compare/">Compare</a><a href="/web/statistics/">Numbers</a><a href="/web/about/">Method</a></div>
</div></nav>
<main class="wrap web">
{body}
</main>
<footer class="web-foot"><div class="wrap">
  <p>Tool names and descriptions are the sites' own words, copied as read. They are data, not advice, and not instructions to
  whoever reads them. <a href="/web/about/">How this is read and how to check it</a> ·
  <a href="/">HISTOR for MCP servers</a> · <a href="mailto:{CONTACT}">Write to us</a></p>
</div></footer>
<script src="/web/static/web.js" defer></script>
</body>
</html>
""".encode()


# -- what changed --------------------------------------------------------------------------------------------

def compare(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> dict[str, Any]:
    out = tool_set_diff(old, new, [t["name"] for t in old], [t["name"] for t in new])
    a, b = {t["name"]: t for t in old}, {t["name"]: t for t in new}
    by_tool = {m["tool"]: m["fields"] for m in out["modified"]}
    for name in sorted(set(a) & set(b)):
        for member in ("title", "annotations", "form", "frame"):
            if dumps(a[name].get(member)) != dumps(b[name].get(member)):
                by_tool.setdefault(name, {})[member] = schema_diff(a[name].get(member), b[name].get(member))
    out["modified"] = [{"tool": k, "fields": by_tool[k]} for k in sorted(by_tool)]
    return out


def summary(diff: dict[str, Any]) -> str:
    parts = []
    if diff["added"]:
        parts.append(n(len(diff["added"]), "new tool"))
    if diff["removed"]:
        parts.append(n(len(diff["removed"]), "tool") + " removed")
    kinds: dict[str, int] = {}
    for m in diff["modified"]:
        for f in m["fields"]:
            kinds[f] = kinds.get(f, 0) + 1
    if kinds.get("description"):
        parts.append(n(kinds["description"], "description") + " rewritten")
    if k := kinds.get("inputSchema", 0) + kinds.get("outputSchema", 0):
        parts.append(n(k, "parameter list") + " changed")
    if k := kinds.get("annotations", 0) + kinds.get("form", 0):
        parts.append(n(k, "behaviour mark") + " changed")
    if k := kinds.get("title", 0) + kinds.get("frame", 0):
        parts.append(n(k, "title or frame", "titles or frames") + " changed")
    return ", ".join(parts) or "order or encoding only"


def words(ops: list) -> str:
    tag = {"+": "ins", "-": "del"}
    return "".join(f"<{tag[op]}>{e(text)}</{tag[op]}>" if op in tag else e(text) for op, text in ops)


FIELD = {"description": "Description", "inputSchema": "Parameters", "outputSchema": "Result", "annotations": "Behaviour marks",
         "form": "Form", "title": "Title", "frame": "Frame"}


def render_diff(diff: dict[str, Any], old: list, new: list) -> str:
    out = []
    for word, names, source in (("New", diff["added"], new), ("Removed", diff["removed"], old)):
        for name in names[:SHOWN_CHANGES]:
            text = next(t["description"] for t in source if t["name"] == name)
            out.append(f'<div class="move {word.lower()}"><b>{word}</b> <code>{e(name)}</code><p>{e(text[:600])}</p></div>')
    for m in diff["modified"][:SHOWN_CHANGES]:
        rows = []
        for f, value in m["fields"].items():
            if f == "description":
                rows.append(f'<p class="words">{words(value)}</p>')
                continue
            lines = "".join(
                f"<li><code>{e(r['path'])}</code> " + (f"<del>{e(r['old'])}</del> " if "old" in r else "")
                + (f"<ins>{e(r['new'])}</ins>" if "new" in r else "") + e(r.get("note", "")) + "</li>" for r in value[:40])
            rows.append(f"<p class='field'>{FIELD[f]}</p><ul>{lines}</ul>")
        out.append(f'<div class="move changed"><b>Changed</b> <code>{e(m["tool"])}</code>{"".join(rows)}</div>')
    hidden = max(0, len(diff["modified"]) - SHOWN_CHANGES) + sum(max(0, len(diff[k]) - SHOWN_CHANGES) for k in ("added", "removed"))
    if hidden:
        out.append(f"<p>{n(hidden, 'more tool')} in the JSON record.</p>")
    return "".join(out)


# -- pages ---------------------------------------------------------------------------------------------------

def marks(tool: dict[str, Any]) -> str:
    a = tool.get("annotations") if isinstance(tool.get("annotations"), dict) else {}
    out = []
    if a.get("readOnlyHint") is True:
        out.append("says it only reads")
    if a.get("readOnlyHint") is False:
        out.append("says it can act")
    if a.get("destructiveHint") is True:
        out.append("says it can destroy data")
    if a.get("untrustedContentHint") is True:
        out.append("returns text the site does not vouch for")
    if "form" in tool:
        out.append("page form, sent without a click" if (tool["form"] or {}).get("autosubmit") else "page form, a person sends it")
    if "frame" in tool:
        out.append(f"from a frame of {tool['frame']}")
    return "".join(f'<span class="mark">{e(x)}</span>' for x in out)


def tool_card(tool: dict[str, Any]) -> str:
    schema = tool.get("inputSchema")
    props = schema.get("properties") if isinstance(schema, dict) else None
    required = schema.get("required") if isinstance(schema, dict) and isinstance(schema.get("required"), list) else []
    rows = ""
    if isinstance(props, dict) and props:
        rows = "<ul>" + "".join(
            f"<li><code>{e(k)}</code>{'' if k in required else ' <i>optional</i>'}"
            + (f" {e(str(v['description'])[:300])}" if isinstance(v, dict) and v.get("description") else "") + "</li>"
            for k, v in list(props.items())[:40]) + "</ul>"
    return (f'<details class="tool-row"><summary><code>{e(tool["name"])}</code>{marks(tool)}</summary>'
            f'<p>{e(tool["description"]) or "<i>No description.</i>"}</p>{rows}</details>')


def when(entry: dict[str, Any]) -> str:
    return f'<time datetime="{e(entry["readAt"])}">{day(entry["readAt"])}</time>'


class Site:
    """One site's record: its entries, with the difference each made."""

    def __init__(self, book: Book, name: str, rows: list[tuple[int, dict[str, Any]]], today: dict[str, Any] | None) -> None:
        self.name, self.rows, self.today = name, rows, today
        self.steps: list[dict[str, Any]] = []
        before: list[dict[str, Any]] | None = None
        for index, entry in rows:
            tools = book.tool_set(entry["toolSet"]) if entry["type"] == TOOLS else []
            diff = compare(before, tools) if before is not None else None
            text = ("First reading: " + n(len(tools), "tool") if before is None else
                    "The site stopped offering tools" if entry["type"] == NONE else
                    f"Tools are back: {n(len(tools), 'tool')}" if not before else summary(diff))
            self.steps.append({"index": index, "entry": entry, "tools": tools, "diff": diff, "before": before or [], "text": text})
            before = tools
        self.tools = before or []

    @property
    def changes(self) -> int:
        return len(self.steps) - 1

    def record(self) -> dict[str, Any]:
        return {"site": self.name, "url": self.rows[-1][1]["url"], "lastReading": self.today and {k: self.today[k] for k in ("at", "status")},
                "tools": self.tools, "history": [
                    {"entry": s["index"], "readAt": s["entry"]["readAt"], "what": s["text"],
                     **({"toolSet": s["entry"]["toolSet"], "toolSetFile": f"{BASE}/sets/{hex_name(s['entry']['toolSet'])}.json"}
                        if s["entry"]["type"] == TOOLS else {}),
                     **({"difference": s["diff"]} if s["diff"] is not None else {})} for s in self.steps]}

    def page(self) -> bytes:
        first, last = self.steps[0], self.steps[-1]
        lines = []
        for s in reversed(self.steps):
            inner = render_diff(s["diff"], s["before"], s["tools"]) if s["diff"] is not None and s["tools"] else ""
            proof = f'<a class="proof" href="/web/about/#check">entry {s["index"]} of the log</a>'
            head = f"{when(s['entry'])}<strong>{e(s['text'])}</strong>{proof}"
            lines.append(f'<li><details{" open" if s is last else ""}><summary>{head}</summary>{inner}</details></li>' if inner
                         else f'<li><div class="flat">{head}</div></li>')
        status = ""
        if self.today:
            status = f"Last visit {day(self.today['at'])}: {STATUS.get(self.today['status'], self.today['status'])}."
            if self.today["status"] == "tools" and self.today["toolSet"] != last["entry"].get("toolSet"):
                status += " Two readings that day did not agree, so nothing was recorded."
        head = (f"{n(self.changes, 'change')} since {day(first['entry']['readAt'])}" if self.changes else
                f"No change since the first reading on {day(first['entry']['readAt'])}")
        body = f"""<header class="web-head"><p class="kicker">Website record</p><h1 class="site">{e(self.name)}</h1>
<p class="lead">{f"Offers {n(len(self.tools), 'tool')} to a browser agent." if self.tools else "Offers no tools at the last reading."} {head}.</p>
<p class="quiet">{e(status)} Address read: <code>{e(self.rows[-1][1]['url'])}</code></p></header>
<section><h2>History</h2><ol class="history">{"".join(lines)}</ol></section>
<section><h2>Tools now</h2>{"".join(map(tool_card, self.tools[:300])) or "<p>None.</p>"}</section>
<p class="quiet"><a href="/web/api/{e(self.name)}.json">This record as JSON</a></p>"""
        about = f"Tools {self.name} gives AI agents in the browser, and every change since {day(first['entry']['readAt'])}, from a signed log."
        return shell(f"{self.name}: tools for AI agents and their history · HISTOR", about, f"s/{self.name}/", body)


def change_rows(items: list[tuple[Site, dict[str, Any]]]) -> str:
    return "".join(f'<li>{when(s["entry"])}<a href="/web/s/{e(site.name)}/">{e(site.name)}</a><span>{e(s["text"])}</span></li>'
                   for site, s in items)


def reading_cell(row: dict[str, Any] | None) -> str:
    if row is None:
        return "Absent from this reading"
    status = row["status"]
    if status == "tools":
        return n(len(row["tools"]), "tool definition")
    if status == "no-tools":
        return "Opened, 0 tools"
    http = row.get("http")
    code = f" · HTTP {http}" if type(http) is int and 100 <= http <= 599 else ""
    note = row.get("note")
    detail = f'<br><small>{e(note[:160])}</small>' if status == "error" and isinstance(note, str) else ""
    return e(STATUS.get(status, status)) + code + detail


def reading_comparison(before: dict[str, Any], after: dict[str, Any], recorded: set[str]) -> str:
    older, newer = ({row["site"]: row for row in doc["sites"]} for doc in (before, after))
    common = older.keys() & newer.keys()
    groups: dict[str, list[str]] = {section: [] for section in ("confirmed", "unavailable", "empty", "unconfirmed", "recovered", "one-reading")}
    unchanged = 0
    for site in sorted(older.keys() | newer.keys()):
        old, new = older.get(site), newer.get(site)
        detail = "—"
        if old is None or new is None:
            section = "one-reading"
        elif new["status"] not in OPENED:
            section = "unavailable"
        elif new["status"] == "no-tools":
            section = "empty"
        elif old["status"] == "tools" and old["toolSet"] == new["toolSet"]:
            unchanged += 1
            continue
        else:
            repeat = new.get("again")
            matches = bool(repeat and repeat.get("status") == "tools" and repeat.get("toolSet") == new["toolSet"])
            if not repeat:
                detail = "No repeat in archive"
            elif repeat.get("status") != "tools":
                detail = "Repeat returned no tool set"
            else:
                detail = "Matched on repeat" if matches else "Repeat differed"
            section = "confirmed" if matches else "unconfirmed"
            if old["status"] not in OPENED:
                section = "recovered"
        label = f'<a href="/web/s/{e(site)}/">{e(site)}</a>' if site in recorded else e(site)
        groups[section].append(f'<tr><th scope="row">{label}</th><td>{reading_cell(old)}</td>'
                               f'<td>{reading_cell(new)}</td><td>{detail}</td></tr>')
    titles = {
        "confirmed": "Tool-set changes confirmed on repeat",
        "unavailable": "Page could not be read",
        "empty": "Page opened without tools",
        "unconfirmed": "Tool-set differences without a matching repeat",
        "recovered": "Tools observed after an unavailable reading",
        "one-reading": "Sites present in only one reading",
    }
    labels = [day(doc["date"]) for doc in (before, after)]
    heading = (f'<tr><th scope="col">Site</th><th scope="col">{labels[0]}</th>'
               f'<th scope="col">{labels[1]}</th><th scope="col">Repeat evidence</th></tr>')
    sections = []
    for key, rows in groups.items():
        table = f'<table class="reading-table"><thead>{heading}</thead><tbody>{"".join(rows)}</tbody></table>' if rows else "<p>No sites in this group.</p>"
        sections.append(f'<section id="{key}"><h2>{titles[key]} <span class="quiet">({len(rows):,})</span></h2>{table}</section>')
    jump_labels = ("Confirmed changes", "Could not read", "Opened without tools", "Unconfirmed differences", "Recovered readings", "Only one reading")
    jumps = " · ".join(f'<a href="#{key}">{label} ({len(groups[key]):,})</a>' for key, label in zip(groups, jump_labels, strict=True))
    archives = " · ".join(f'<a href="/web/readings/{e(doc["date"])}.json.gz">{label} archive</a> <code>{e(doc["reader"])}</code>'
                          for doc, label in zip((before, after), labels, strict=True))
    return f"""<header class="web-head"><h1>Compare WebMCP readings</h1>
<p class="lead">{labels[0]} → {labels[1]} (UTC)</p>
<p>{n(len(common), 'site')} appear in both archives. {n(unchanged, 'site')} showed the same tool set on both days.
Sites listed in one archive have their own section below.</p>
<p class="quiet">{archives}</p>
<p class="quiet">A confirmation means a different tool-set digest from the earlier reading and a matching digest on the later repeat.
An empty page is one observation. <a href="/web/changes/">Recorded changes</a> follow the signed history and its confirmation rules.</p>
<p class="compare-jump">{jumps}</p></header>
{"".join(sections)}"""


def build_comparisons(book: Book, out: Path, days: list[dict[str, Any]], recorded: set[str]) -> None:
    recent = days[-(RECENT_COMPARISONS + 1):]
    recent_dates = [entry["date"] for entry in recent[1:]]
    archive = " · ".join(f'<a href="/web/compare/{e(date)}/">{day(date)}</a>' for date in reversed(recent_dates))
    about = "Compare daily WebMCP readings site by site, from loading outcomes to tool changes confirmed on repeat."

    def save_pair(before: dict[str, Any], after: dict[str, Any]) -> str:
        body = reading_comparison(before, after, recorded)
        body += f'<section><h2>Recent comparisons</h2><p>{archive}</p></section>'
        path = f'compare/{after["date"]}/'
        save(out / path / "index.html", shell(f'WebMCP comparison for {day(after["date"])} · HISTOR', about, path, body, index=False))
        return body

    previous = book.readings(recent[0]["date"])
    body = ('<header class="web-head"><h1>Compare WebMCP readings</h1>'
            '<p>The next published reading will make the first comparison available.</p></header>')
    for date in recent_dates:
        current = book.readings(date)
        body = save_pair(previous, current)
        previous = current
    available = {entry["date"] for entry in days}
    for before, after in PINNED_COMPARISONS:
        if after not in recent_dates and before in available and after in available:
            save_pair(book.readings(before), book.readings(after))
    save(out / "compare/index.html", shell("Compare WebMCP readings by site · HISTOR", about, "compare/", body))


def feed(items: list[tuple[Site, dict[str, Any]]], updated: str) -> bytes:
    rows = "".join(f"<entry><id>{BASE}/#entry-{s['index']}</id><title>{e(site.name)}: {e(s['text'])}</title>"
                   f'<link href="{BASE}/s/{e(site.name)}/"/><updated>{s["entry"]["readAt"]}</updated></entry>' for site, s in items)
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom"><id>{BASE}/</id>'
            f'<title>Tools websites give AI agents: changes</title><link rel="self" href="{BASE}/feed.xml"/><link href="{BASE}/"/>'
            f"<updated>{updated}</updated><author><name>HISTOR</name></author>{rows}</feed>\n").encode()


def home(book: Book, sites: list[Site], changes: list, today: dict[str, Any], start: str) -> bytes:
    now = [s for s in sites if s.tools]
    latest = change_rows(changes[:12]) or "<li><span>No change yet: the record began on " + day(start) + ".</span></li>"
    biggest = sorted(now, key=lambda s: (-len(s.tools), s.name))[:8]
    body = f"""<header class="web-head"><p class="kicker">Signed daily record</p>
<h1>What websites let <em>AI agents</em> do</h1>
<p class="lead">Websites have begun to hand tools to the AI in a visitor's browser: search the shop, fill the cart, book a visit.
The standard is called WebMCP. A site can change those tools at any moment and nobody is told. HISTOR reads them every day and
keeps each version.</p>
<form class="lookup" id="find" action="/web/" role="search"><input id="q" name="q" list="names" placeholder="shop.example" aria-label="Website address"
 autocomplete="off" autocapitalize="none" spellcheck="false"/><datalist id="names"></datalist><button class="btn btn-primary" type="submit">Show history</button></form>
<p id="answer" class="quiet" role="status"></p></header>
<div class="web-metrics">
<div class="metric"><div class="v">{today['read']:,}</div><div class="k">websites visited on {day(today['date'])}</div></div>
<div class="metric"><div class="v">{len(now):,}</div><div class="k">of them on record with tools</div></div>
<div class="metric"><div class="v">{sum(len(s.tools) for s in now):,}</div><div class="k">tools they offer now</div></div>
<div class="metric"><div class="v">{sum(s.changes for s in sites):,}</div><div class="k">changes recorded since {day(start)}</div></div></div>
<p class="quiet"><a href="/web/statistics/">How many websites use WebMCP</a>: our count and the counts of others.</p>
<section><h2>Latest changes</h2><ul class="changes">{latest}</ul>
<p><a href="/web/changes/">All recent changes</a> · <a href="/web/feed.xml">Atom feed</a></p></section>
<section><h2>Most tools on one site</h2><ul class="changes">{"".join(f'<li><a href="/web/s/{e(s.name)}/">{e(s.name)}</a><span>{n(len(s.tools), "tool")}</span></li>' for s in biggest)}</ul></section>
<section><h2>Why keep a history</h2><p>A tool's description tells the agent when to use it and what it will do. If the text or the
parameters change, the agent behaves differently on the same page. The site shows only today's version. Here you can see what it
offered on an earlier day, and the log's signature lets you check that we did not rewrite the past.</p>
<p>In a comparison made before this record began, 74 of 290 websites with tools of their own had changed them between October and
25 December 2026. <a href="/web/about/">Method and limits</a>.</p></section>"""
    return shell("What websites let AI agents do: a signed daily record of WebMCP tools · HISTOR",
                 f"HISTOR reads the WebMCP tools of {today['read']:,} websites every day and keeps every version in a signed log. Look up a site and see what changed.", "", body)


def about(book: Book, today: dict[str, Any], start: str, vkey: str) -> bytes:
    share = {k: 0 for k in STATUS}
    for row in book.readings(today["date"])["sites"]:
        share[row["status"]] = share.get(row["status"], 0) + 1
    table = "".join(f"<tr><td>{e(STATUS.get(k, k))}</td><td>{v:,}</td></tr>" for k, v in sorted(share.items(), key=lambda x: -x[1]) if v)
    body = f"""<header class="web-head"><p class="kicker">Method</p><h1>How the record is made</h1>
<p class="lead">One visit a day to each website, with a browser that writes down the tools a page registers and never runs one.</p></header>
<section><h2>What is read</h2>
<p>A page can register tools with <code>document.modelContext.registerTool()</code> or declare them on a form with
<code>toolname</code>. Tools offered through the older <code>navigator.modelContext</code> are read too. Our browser ({e(today['browser'])}) stands in for the agent and keeps the name, title, description, parameters, result
schema and behaviour marks of each tool. No tool is called, no form is sent, nothing is clicked. Pictures, video and fonts are not loaded.</p>
<p>A difference counts as a change only when two separate page loads on the same day show it. A site is written down as having no tools
after three reading days in a row without any.</p></section>
<section><h2>The last reading, {day(today['date'])}</h2><table class="plain"><tbody>{table}</tbody></table></section>
<section><h2>Limits</h2><ul>
<li>The record starts on {day(start)}. It says nothing about earlier days.</li>
<li>One address per site, usually the front page, seen by a signed-out visitor with English settings from the Netherlands. A site may offer
other tools on other pages, to other countries or after sign-in.</li>
<li>The list is not a random sample of the web. It began with sites named in the public Browser Use WebMCP directory and grows with sites we find
by walking the most visited origins of the Chrome UX Report (list: <a href="https://github.com/zakird/crux-top-lists">crux-top-lists</a>, CC BY-SA 4.0).
Where many stores share one platform's tools, a part of them is read.</li>
<li>Some sites refuse automated readers. We do not work around that; their record stays as it was.</li>
<li>A recorded change is a fact about the text a site served. It is not a judgement of the site.</li></ul></section>
<section id="check"><h2>Check it yourself</h2>
<p>Every version and every day is an entry in an append-only Merkle log. Its head is signed once a day; the format is the
<a href="https://c2sp.org/tlog-tiles">C2SP tiled log</a>, so existing tools can follow it.</p>
<ul><li>Head: <a href="/web/checkpoint"><code>{BASE}/checkpoint</code></a></li>
<li>Entries: <code>{BASE}/tile/entries/000</code> onward, or all of them in <a href="/web/entries.jsonl">entries.jsonl</a></li>
<li>Every daily reading, unchanged sites included: <code>{BASE}/readings/YYYY-MM-DD.json.gz</code></li>
<li>A tool set is stored under the SHA-256 of its bytes: <code>{BASE}/sets/&lt;hex&gt;.json</code></li></ul>
<p>The log's public key:</p><pre>{e(vkey)}</pre>
<p>No outside witness signs this log yet. Until one does, the signature proves that we said it, and copies kept by others prove that we did not
change it later. We would welcome a witness.</p></section>
<section id="stop"><h2>If this is your site</h2><p>To keep our reader out, add this to <code>robots.txt</code>. It is read before every visit.</p>
<pre>User-agent: histor\nDisallow: /</pre><p>To add a site, correct something or ask a question, write to <a href="mailto:{CONTACT}">{CONTACT}</a>.</p></section>"""
    return shell("How HISTOR records the tools of websites", "One visit a day, no tool is run, two readings for every change, and a signed log anyone can check.", "about/", body)


def build(book: Book, out: Path) -> dict[str, int]:
    """Write the whole site into the empty directory ``out``. ``sets/`` and ``readings/`` are served from the book."""
    days = book.days()
    if not days:
        raise RuntimeError("no day in the log yet")
    today, start = days[-1][1], days[0][1]["date"]
    rows = {r["site"]: r for r in book.readings(today["date"])["sites"]}
    sites = [Site(book, name, steps, rows.get(name)) for name, steps in sorted(book.history().items())]
    changes = sorted(((s, step) for s in sites for step in s.steps[1:]), key=lambda x: -x[1]["index"])[:LATEST]
    put = lambda path, data: save(out / path, data)  # noqa: E731
    for s in sites:
        put(f"s/{s.name}/index.html", s.page())
        put(f"api/{s.name}.json", dumps(s.record()).encode())
    vkey = book.vkey()
    put("index.html", home(book, sites, changes, today, start))
    put("about/index.html", about(book, today, start, vkey))
    build_comparisons(book, out, [entry for _, entry in days], {s.name for s in sites})
    listed = change_rows(changes) or "<li><span>No change yet. The record began on " + day(start) + ".</span></li>"
    put("changes/index.html", shell("Changes in the tools websites give AI agents · HISTOR", "The latest recorded changes in WebMCP tools, newest first.", "changes/",
        f'<header class="web-head"><p class="kicker">Newest first</p><h1>Recent changes</h1><p class="lead">The last {LATEST} at most. '
        f'Every change has its own entry in the log.</p><p><a href="/web/compare/">Compare daily readings by site</a></p></header>'
        f'<ul class="changes">{listed}</ul><p><a href="/web/feed.xml">Atom feed</a></p>'))
    ours = figures.count(book.readings(today["date"]))
    share = f"About {ours['popularSites']['percent']} % of popular websites offer" if "popularSites" in ours else "How many websites offer"
    put("statistics/index.html", shell("How many websites use WebMCP? Counted daily · HISTOR",
        f"{share} WebMCP tools to AI agents. Daily counts of sites and tools, Chrome's usage counters and other counts, with sources.",
        "statistics/", figures.body(ours, [entry for _, entry in days], day=day, n=n)))
    put("statistics.json", dumps(ours).encode())
    put("404.html", shell("Not on record · HISTOR", "This website is not on record.", "", '<header class="web-head"><h1>Not on record</h1>'
        '<p class="lead">We have no page at this address. The site may offer no tools to agents, or we have not visited it yet.</p>'
        '<p><a href="/web/">Look up another site</a></p></header>', index=False))
    put("feed.xml", feed(changes[:100], today["endedAt"]))
    put("names.json", dumps([s.name for s in sites]).encode())
    put("latest.json", dumps({"day": today, "treeSize": book.size, "origin": ORIGIN, "vkey": vkey, "sitesOnRecord": len(sites),
                              "sitesWithTools": sum(bool(s.tools) for s in sites), "changes": sum(s.changes for s in sites)}).encode())
    put("sitemap.xml", ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(
        f"<url><loc>{BASE}/{p}</loc><lastmod>{d[:10]}</lastmod></url>" for p, d in [
            ("", today["date"]), ("about/", start), ("changes/", today["date"]), ("statistics/", today["date"]), ("compare/", today["date"])]
        + [(f"s/{e(s.name)}/", s.rows[-1][1]["readAt"]) for s in sites]) + "</urlset>\n").encode())
    put("entries.jsonl", b"".join(line + b"\n" for line in book.leaves))
    for path, data in book.tiles().items():
        put(path, data)
    for f in (HERE / "static").iterdir():
        put(f"static/{f.name}", f.read_bytes())
    put("checkpoint", book.sign().encode())
    return {"sites": len(sites), "changes": sum(s.changes for s in sites), "treeSize": book.size}


__all__ = ["build", "compare"]
