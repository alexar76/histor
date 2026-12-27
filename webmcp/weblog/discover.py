"""Find more sites that offer tools: walk the CrUX list of most visited origins in a fixed random order.

The list is Google's Chrome UX Report as cached by github.com/zakird/crux-top-lists (CC BY-SA 4.0): origins with a
rank bucket. ``--top`` limits the walk to the buckets up to that rank; the order is a hash of the origin, so every
stretch of the walk is a random sample of the list and the share of sites with tools can be read from it.
Each origin gets one page load. A site is added to ``found.txt`` when it offers tools, unless ``--per-platform``
sites already on record offer the same tool names (thousands of stores share one platform's set); those are counted.
Sites for adults and for gambling are left out: by name before a visit, gambling also by what the page says of itself.
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import hashlib
import json
import re
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from histor.robots import Fetcher, Policy
from weblog import USER_AGENT
from weblog.read import Reader, load_sites, now, write
from weblog.toolset import dumps

# Public pages name every site found, so origins that name adult content are not walked; the count is kept.
ADULT = re.compile(r"porn|xxx|xvid|hentai|sex|nude|erotic|camgirl|escort|xnxx|hamster|milf|fuck|rule34|nsfw", re.I)
# Gambling too (owner, 25 December 2026): most are short-lived doorway names that would drown the changes of other sites.
GAMBLING = re.compile(
    r"togel|toto(?!wa|ro)|casino|kasino|slot|poker|gacor|judi(?!c)|bandar(?!lampung)|(?<!ita)lotre|lotto|loteri|jackpot|maxwin|"
    r"winbet|betwin|roulette|baccarat|gambl|sportsbook|apuesta|(?<!l)aposta(?![lg])|(?<!do)stavka|1x-?bet|1xlite|betting|\dbet|bet\d|"
    r"(?<![a-z])bet(?!a|t?er|tw|ween|h)|(?<!alpha)(?<!ti)bets?(?![a-z])", re.I)
GAMBLING_TEXT = re.compile(
    r"\btogel|\btoto\b|casino|kasino|\bslots?\b|\bpoker\b|gacor|\bjudi\b|\btaruhan|\blotter(?:y|ies)|\blotto\b|\bloter[ií]|jackpot|"
    r"maxwin|baccarat|gambling|sportsbook|\bbetting\b|\bapuestas|\bapostas|\bbookmaker|"
    r"\bgame online\b|\bsitus (?:game|slot|resmi)|\bplatform hiburan\b|\blink (?:login|alternatif)", re.I)
ABOUT = """() => [document.title, ...[...document.querySelectorAll('meta[name=description],meta[property="og:title"]')]
  .map(m => m.content || '')].map(s => String(s).slice(0, 400))"""


def gambling(name: str, about: list[str], tools: list[dict]) -> bool:
    """By the name, by one word in the page's title, or by two in its description and its tools. A numbered name whose
    only tools are those of a hired chat window is one too: "suster123smoke", "wis77agent" say little about themselves."""
    title, rest = (about or [""])[0], " ".join((about or [])[1:])
    rest += " " + " ".join(f"{t['name']} {t.get('description', '')}".replace("_", " ") for t in tools)
    if tools and all(t["name"].startswith("text_") for t in tools) and re.search(r"\d\d", name):
        return True
    return bool(GAMBLING.search(name) or GAMBLING_TEXT.search(title)) or len(GAMBLING_TEXT.findall(rest)) >= 2


def walk(packed: bytes, top: int) -> tuple[list[str], dict[str, int]]:
    lines = gzip.decompress(packed).decode().splitlines()[1:]
    origins, left = [], {"adult": 0, "gambling": 0}
    for line in lines:
        origin, _, rank = line.rpartition(",")
        if not rank.isdigit() or int(rank) > top or not origin.startswith("https://"):
            continue
        if ADULT.search(origin):
            left["adult"] += 1
        elif GAMBLING.search(urlsplit(origin).netloc):
            left["gambling"] += 1
        else:
            origins.append(origin)
    return sorted(origins, key=lambda o: hashlib.sha256(o.encode()).digest()), left


def names_of(tools) -> str:
    return "\n".join(sorted({t["name"] for t in tools}))


async def run(args) -> dict:
    from playwright.async_api import async_playwright

    order, left = walk(args.list.read_bytes(), args.top)
    state = json.loads(args.state.read_text()) if args.state.exists() else {"done": {}, "totals": {}}
    listed = load_sites(args.sites, args.found)
    have = {urlsplit(s["url"]).netloc.removeprefix("www.") for s in listed} | {s["site"] for s in listed}
    platforms: Counter = Counter()
    latest = args.readings / "latest.txt"
    if latest.exists():
        doc = json.loads(gzip.decompress((args.readings / latest.read_text().strip()).read_bytes()))
        platforms.update(names_of(r["tools"]) for r in doc["sites"] if r["status"] == "tools")
    done = set(state["done"].get("order", []))
    todo = [{"site": urlsplit(o).netloc.removeprefix("www."), "url": o + "/"} for o in order
            if hashlib.sha256(o.encode()).hexdigest()[:12] not in done]
    totals, new = Counter(state["totals"]), []
    gamblers = set(state.get("gamblingFound", []))  # kept by name, so that a wrong guess can be found and put right

    def each(site, got):
        done.add(hashlib.sha256(site["url"][:-1].encode()).hexdigest()[:12])
        totals["walked"] += 1
        totals[got["status"]] += 1
        if got["status"] == "tools":
            names = names_of(got["tools"])
            if site["site"] in have:
                totals["alreadyListed"] += 1
            elif gambling(site["site"], got.get("about", []), got["tools"]):
                totals["gamblingLeftOut"] += 1
                gamblers.add(site["site"])
            elif platforms[names] >= args.per_platform:
                totals["samePlatformSkipped"] += 1
            else:
                platforms[names] += 1
                new.append(site)
        if totals["walked"] % 50 == 0:
            keep()

    def keep():
        if new:
            old = args.found.read_text() if args.found.exists() else "# name url — added by weblog.discover\n"
            write(args.found, (old + "".join(f"{s['site']} {s['url']}\n" for s in new)).encode())
            have.update(s["site"] for s in new)
            new.clear()
        write(args.state, dumps({"done": {"order": sorted(done)}, "totals": dict(totals), "listSize": len(order),
                                 "namesLeftOut": left, "gamblingFound": sorted(gamblers), "top": args.top, "updatedAt": now()}).encode())

    async with async_playwright() as p:
        reader = Reader(p.chromium, Policy(Fetcher(user_agent=USER_AGENT)), args.workers, time.monotonic() + args.minutes * 60,
                        empty_looks=4, about=ABOUT)  # on 338 sites with tools, 98 % had registered the first one within 5 s
        await reader.many(todo[: args.limit or None], each)
        await reader.close()
    keep()
    return {"listSize": len(order), **totals}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m weblog.discover")
    ap.add_argument("--list", type=Path, default=Path("/state/crux.csv.gz"))
    ap.add_argument("--top", type=int, default=100_000)
    ap.add_argument("--sites", type=Path, default=Path(__file__).parent.parent / "sites.txt")
    ap.add_argument("--found", type=Path, default=Path("/state/found.txt"))
    ap.add_argument("--state", type=Path, default=Path("/state/walk.json"))
    ap.add_argument("--readings", type=Path, default=Path("/out"))
    ap.add_argument("--per-platform", type=int, default=50)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--limit", type=int, default=0)
    print(json.dumps(asyncio.run(run(ap.parse_args(argv)))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
