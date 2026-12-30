"""The statistics page: how many websites use WebMCP. Our own counts are computed from the day's reading; counts made
by others are quoted with their source, scope and the day they were read, because each of them counts something else."""

from __future__ import annotations

from collections import Counter
from math import sqrt
from statistics import median
from typing import Any

from weblog import BASE

#: The walk's counts before the daily file carried them (weblog.read), read on 26 December 2026.
FIRST_WALK = {"totals": {"walked": 12750, "tools": 504, "no-tools": 8048, "samePlatformSkipped": 339},
              "listSize": 94208, "top": 100000, "updatedAt": "2026-12-26T10:36:18Z"}

OTHERS_READ = "2026-12-26"
#: Chrome's counter ModelContextRegisterTool, share of page loads on some days; the last is the newest when it was read.
CHROME = [("2026-07-05", "0.001 %"), ("2026-07-07", "0.64 %"), ("2026-07-20", "0.01 %"), ("2026-08-01", "0.85 %"), ("2026-09-01", "0.67 %"), ("2026-10-01", "0.77 %"),
          ("2026-11-01", "0.98 %"), ("2026-12-01", "0.96 %"), ("2026-12-24", "0.96 %")]


def interval(part: int, whole: int) -> tuple[float, float]:
    """95 % Wilson interval of a share, in per cent."""
    z, p = 1.96, part / whole
    mid, half = p + z * z / (2 * whole), z * sqrt(p * (1 - p) / whole + z * z / (4 * whole * whole))
    return tuple(100 * (mid + s * half) / (1 + z * z / whole) for s in (-1, 1))


def hint(tool: dict[str, Any], name: str) -> Any:
    marks = tool.get("annotations")
    return marks.get(name) if isinstance(marks, dict) else None


def count(doc: dict[str, Any]) -> dict[str, Any]:
    """Everything on the page that is ours, from one day's readings file."""
    offered = [r["tools"] for r in doc["sites"] if r["status"] == "tools"]
    tools = [t for one in offered for t in one]
    sets = Counter(frozenset(t["name"] for t in one) for one in offered)
    out = {"date": doc["date"], "sitesRead": len(doc["sites"]), "sitesWithTools": len(offered), "tools": len(tools),
           "medianToolsPerSite": median(map(len, offered)) if offered else 0, "mostToolsOnOneSite": max(map(len, offered), default=0),
           "toolSetsSeenOnOneSiteOnly": sum(v == 1 for v in sets.values()),
           "saysItOnlyReads": sum(hint(t, "readOnlyHint") is True for t in tools),
           "saysItCanAct": sum(hint(t, "readOnlyHint") is False for t in tools),
           "saysItCanDestroyData": sum(hint(t, "destructiveHint") is True for t in tools)}
    out["saysNeither"] = out["tools"] - out["saysItOnlyReads"] - out["saysItCanAct"]
    walk = doc.get("walk") or FIRST_WALK
    totals = walk["totals"]
    opened = totals.get("tools", 0) + totals.get("no-tools", 0)
    if opened:
        low, high = interval(totals.get("tools", 0), opened)
        out["popularSites"] = {"listSize": walk["listSize"], "top": walk["top"], "visited": totals.get("walked", 0), "opened": opened,
                               "withTools": totals.get("tools", 0), "percent": round(100 * totals.get("tools", 0) / opened, 1),
                               "percentLow": round(low, 1), "percentHigh": round(high, 1),
                               "withAPlatformsSet": totals.get("samePlatformSkipped", 0), "updatedAt": walk["updatedAt"]}
    return out


def body(ours: dict[str, Any], days: list[dict[str, Any]], *, day, n) -> str:
    share = ours.get("popularSites")
    of_tools = lambda key: f"{100 * ours[key] / max(1, ours['tools']):.0f} %"  # noqa: E731
    lead = tile = popular = ""
    if share:
        lead = f"About {share['percent']} % of the most visited websites that opened for our reader offer tools to a browser agent."
        tile = (f'<div class="metric"><div class="v">{share["percent"]} %</div><div class="k">of popular websites that opened, '
                f'by {day(share["updatedAt"])}</div></div>')
        popular = f"""<section><h2>How many popular websites have tools</h2>
<p>We walk the {share['top']:,} most visited origins of the Chrome UX Report in a random order, one page load each. By {day(share['updatedAt'])}
we had visited {share['visited']:,} of them. {share['opened']:,} opened, and {share['withTools']:,} of those offered tools:
<strong>{share['percent']} %</strong> (95 % interval {share['percentLow']} to {share['percentHigh']}). The others refused our reader, closed the page to robots,
led elsewhere or did not load; what they offer is unknown.</p>
<p>At least {n(share['withAPlatformsSet'], 'site')} of the {share['withTools']:,} have a ready-made set that a platform gives to all its customers, above all
Shopify's: it <a href="https://shopify.dev/changelog/webmcp-liquid-hydrogen">announced</a> on 5 August 2026 that its online stores now have these tools, and
they are <a href="https://shopify.dev/docs/api/web-mcp">on every store with a Liquid theme</a>. Names that point to adult or gambling content are left out of the walk.</p></section>"""
    rows = "".join(f"<tr><td>{day(d['date'])}</td><td>{d['read']:,}</td><td>{d['withTools']:,}</td><td>{d['changed']:,}</td></tr>" for d in reversed(days[-14:]))
    chrome = "".join(f"<tr><td>{day(d)}</td><td>{v}</td></tr>" for d, v in CHROME)
    return f"""<header class="web-head"><p class="kicker">Counted daily</p><h1>How many websites use WebMCP?</h1>
<p class="lead">{lead} The number depends on what is counted, so here is ours, with the method, next to the counts made by others.</p>
<p class="quiet">Our figures: {day(ours['date'])}, renewed every day.
<a href="/web/compare/">Compare readings by site</a> · <a href="/web/statistics.json">The same as JSON</a></p></header>
<div class="web-metrics">{tile}
<div class="metric"><div class="v">{ours['sitesWithTools']:,}</div><div class="k">websites with tools read on {day(ours['date'])}</div></div>
<div class="metric"><div class="v">{ours['tools']:,}</div><div class="k">tools on them</div></div>
<div class="metric"><div class="v">{ours['medianToolsPerSite']:g}</div><div class="k">tools on the median site, {ours['mostToolsOnOneSite']:,} at most</div></div></div>
{popular}
<section><h2>What the tools say about themselves</h2>
<table class="plain"><tbody><tr><td>says it only reads</td><td>{ours['saysItOnlyReads']:,}</td><td>{of_tools('saysItOnlyReads')}</td></tr>
<tr><td>says it can act</td><td>{ours['saysItCanAct']:,}</td><td>{of_tools('saysItCanAct')}</td></tr>
<tr><td>says neither</td><td>{ours['saysNeither']:,}</td><td>{of_tools('saysNeither')}</td></tr></tbody></table>
<p>{n(ours['saysItCanDestroyData'], 'tool')} {'says it' if ours['saysItCanDestroyData'] == 1 else 'say they'} can destroy data. These marks are the site's own words; nobody checks them.
{n(ours['toolSetsSeenOnOneSiteOnly'], 'website')} have a set of tool names that no other site on our list has.</p></section>
<section><h2>Offered is not the same as used</h2>
<p>Chrome counts how often a page registers a tool, and how often a tool is run, among users who share usage statistics.
On 24 December 2026 a tool was registered on 0.96 % of page loads. One was run on about 0.000006 %, roughly one page load in 17 million.</p>
<table class="plain"><thead><tr><th>Day</th><th>Page loads that register a tool</th></tr></thead><tbody>{chrome}</tbody></table>
<p>The rise came in July, on, off and on again within three weeks, as if a large platform had switched its tools with a flag. Chrome does not say
whose pages they were. The second counter sees only tools run through Chrome itself. An agent with
a browser of its own is not in it, and until Chrome 162, planned for 2 February 2027, the feature is a trial.
Source: Chrome Platform Status, counters <a href="https://chromestatus.com/metrics/feature/timeline/popularity/5791">ModelContextRegisterTool</a> and
<a href="https://chromestatus.com/metrics/feature/timeline/popularity/5799">ModelContextExecuteImperativeTool</a>, read on {day(OTHERS_READ)}.</p></section>
<section><h2>Another count: the Browser Use directory</h2>
<p>Browser Use loaded 322,714 pages and listed <a href="https://browser-use.com/webmcp">13,352 websites with 45,763 distinct tools</a>; its scan finished on
19 October 2026. Of the Tranco top 100,000 sites, 1.7 % of those that loaded had tools (1,270 of 72,893).</p>
<p>Our share is higher, but the two must not be read as growth. The lists differ: Tranco combines several rankings of domains, the Chrome UX Report ranks
addresses by the page loads of Chrome users. The scanners differ, and two months lie between them. Their directory is far larger than our list; ours is read
again every day, and every version of every tool is kept.</p></section>
<section><h2>Our list, day by day</h2>
<table class="plain"><thead><tr><th>Day</th><th>Read</th><th>With tools</th><th>Changed</th></tr></thead><tbody>{rows}</tbody></table>
<p>The list grows as the walk finds sites; once 50 sites on it share a platform's set, the walk adds no more of them. It is a list under watch, not an estimate of the web.
<a href="/web/changes/">What changed</a> · <a href="/web/about/">Method and limits</a> · <a href="/web/readings/{ours['date']}.json.gz">The day's reading, complete</a></p></section>
<section><h2>Use these numbers</h2><p>Please name the day and link to <code>{BASE}/statistics/</code>, since the figures move.
Each daily reading is in a signed log, so a figure can be computed again from the day it names.</p></section>"""


__all__ = ["body", "count", "interval"]
