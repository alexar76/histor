"""Read the tools of every site on the list, once a day, the way a browser agent would see them.

One page load a day and site, robots.txt first (product token ``histor``), images and media not fetched, no click, no
form sent, no tool run. A site whose tools differ from the last reading is opened a second time at the end of
the run; only a difference seen both times becomes a change (weblog.book).
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from histor.robots import Fetcher, Policy
from weblog import USER_AGENT, VERSION
from weblog.toolset import BadToolSet, canonical, digest, dumps

HERE = Path(__file__).parent
RECORDER = (HERE / "recorder.js").read_text()
COLLECT = (HERE / "collect.js").read_text()
SKIP = {"image", "media", "font"}
MAX_FRAMES = 12
REFUSED = (None, 401, 403, 407, 429, 451)


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def same_site(a: str, b: str) -> bool:
    """One of the hosts is the other or below it, or both share their last two labels."""
    a, b = a.lower().removeprefix("www."), b.lower().removeprefix("www.")
    return a == b or a.endswith("." + b) or b.endswith("." + a) or a.split(".")[-2:] == b.split(".")[-2:]


async def _frames(page) -> tuple[list[dict[str, Any]], bool]:
    out: list[dict[str, Any]] = []
    waiting = False
    for frame in page.frames[:MAX_FRAMES]:
        try:
            snapshot = await asyncio.wait_for(frame.evaluate(COLLECT), 4)
        except Exception:
            continue  # a frame that left or hangs has nothing to offer an agent
        tools = snapshot["tools"]
        waiting = waiting or snapshot["waiting"]
        if frame != page.main_frame:
            host = urlsplit(frame.url).netloc
            tools = [{**t, "frame": host} for t in tools]
        out += tools
    return out, waiting


async def open_site(browser, url: str, empty_looks: int = 7, about: str = "") -> dict[str, Any]:
    got: dict[str, Any] = {"at": now()}
    context = None
    try:
        context = await browser.new_context(user_agent=USER_AGENT, locale="en-US", timezone_id="UTC",
                                            viewport={"width": 1280, "height": 900}, accept_downloads=False,
                                            service_workers="block")
        await context.add_init_script(RECORDER)
        page = await context.new_page()
        page.on("dialog", lambda d: asyncio.ensure_future(d.dismiss()))

        async def gate(route):
            await (route.abort() if route.request.resource_type in SKIP else route.continue_())
        await page.route("**/*", gate)
        response = await page.goto(url, wait_until="domcontentloaded", timeout=25_000)
        got["http"] = response.status if response else None
        try:
            await page.wait_for_load_state("load", timeout=10_000)
        except Exception:
            pass
        tools, last, same = [], -1, 0
        for _ in range(12):  # once registration is ready, require a stable count
            await page.wait_for_timeout(1200)
            tools, waiting = await _frames(page)
            same = same + 1 if not waiting and len(tools) == last else 0
            last = len(tools)
            if same >= (3 if last else empty_looks):
                break
        got["final"] = page.url[:300].split("?")[0].split("#")[0]
        if got["http"] in REFUSED or (got["http"] or 0) >= 500:
            got["status"] = "refused"
        elif tools:  # also under a 404: single-page apps on static hosts answer so on every address
            got.update(status="tools", tools=canonical(tools), toolSet=digest(tools),
                       scripts=sorted({t["script"] for t in tools if t.get("script")}))
            if about:  # only weblog.discover asks; a daily reading does not carry it
                got["about"] = await page.evaluate(about)
        elif got["http"] in (404, 410):
            got["status"] = "missing"
        elif got["http"] != 200:
            got["status"] = "refused"
        elif not same_site(urlsplit(url).netloc, urlsplit(got["final"]).netloc):
            got["status"] = "elsewhere"  # a consent wall or a new owner: says nothing about this site's tools
        else:
            got["status"] = "no-tools"
    except BadToolSet as exc:
        got.update(status="unreadable", note=str(exc)[:200])
    except Exception as exc:
        got.update(status="error", note=str(exc).split("\n")[0][:160])
    finally:
        if context is not None:
            try:
                await asyncio.wait_for(context.close(), 5)
            except Exception:
                pass
    return got


class Reader:
    def __init__(self, browser_type, policy: Policy, workers: int, deadline: float,
                 empty_looks: int = 7, about: str = "") -> None:
        self.empty_looks, self.about = empty_looks, about
        self.type, self.policy, self.workers, self.deadline = browser_type, policy, workers, deadline
        self.browser, self.opened, self.lock = None, 0, asyncio.Lock()

    async def _browser(self):
        async with self.lock:
            if self.browser is None or not self.browser.is_connected():
                self.browser = await self.type.launch(args=["--disable-dev-shm-usage"], chromium_sandbox=False)
            return self.browser

    async def one(self, url: str) -> dict[str, Any]:
        try:
            allowed = await asyncio.to_thread(self.policy.decide, url)
        except Exception as exc:
            return {"at": now(), "status": "error", "note": f"robots.txt: {type(exc).__name__}"}
        if not allowed.allowed:
            return {"at": now(), "status": allowed.status}
        try:
            return await asyncio.wait_for(open_site(await self._browser(), url, self.empty_looks, self.about), 75)
        except TimeoutError:
            return {"at": now(), "status": "error", "note": "no end within 75 s"}

    async def many(self, sites: list[dict[str, str]], each) -> None:
        queue = iter(sites)

        async def worker():
            for site in queue:
                if time.monotonic() > self.deadline:
                    return
                each(site, await self.one(site["url"]))
        await asyncio.gather(*(worker() for _ in range(self.workers)))

    async def close(self) -> None:
        if self.browser is not None:
            await self.browser.close()


def load_sites(*paths: Path) -> list[dict[str, str]]:
    """Lines ``<name> <url>``; ``#`` starts a comment; the first line of a name counts."""
    out: dict[str, dict[str, str]] = {}
    for path in paths:
        for line in path.read_text().splitlines() if path.exists() else []:
            parts = line.split("#", 1)[0].split()
            if len(parts) == 2 and parts[1].startswith("https://"):
                out.setdefault(parts[0].lower(), {"site": parts[0].lower(), "url": parts[1]})
    return list(out.values())


async def run(args) -> dict[str, Any]:
    from playwright.async_api import async_playwright

    sites = load_sites(args.sites, args.found)[: args.limit or None]
    known: dict[str, str] = json.loads(args.last.read_text()) if args.last.exists() else {}
    rows: dict[str, dict[str, Any]] = {}
    started = now()
    async with async_playwright() as p:
        reader = Reader(p.chromium, Policy(Fetcher(user_agent=USER_AGENT)), args.workers, time.monotonic() + args.minutes * 60)
        await reader.many(sites, lambda s, got: rows.__setitem__(s["site"], {**s, **got}))
        again = [s for s in sites if (r := rows.get(s["site"])) and r["status"] == "tools"
                 and known.get(s["site"]) != r["toolSet"]]

        def second(site, got):
            rows[site["site"]]["again"] = {k: got[k] for k in ("at", "status", "http", "toolSet", "note") if k in got}
        await reader.many(again, second)
        version = reader.browser.version if reader.browser else ""
        await reader.close()
    for r in rows.values():
        if r["status"] == "tools" and r.get("again", {}).get("toolSet") == r["toolSet"]:
            known[r["site"]] = r["toolSet"]
    doc = {"type": "histor-web-readings/1", "date": started[:10], "startedAt": started, "endedAt": now(),
           "reader": f"histor-web/{VERSION}", "browser": f"Chromium {version}", "listed": len(sites),
           "sites": [rows[k] for k in sorted(rows)], **walked(args.walk)}
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{doc['date']}.json.gz"
    write(target, gzip.compress(dumps(doc).encode(), mtime=0))
    write(args.out / "latest.txt", (target.name + "\n").encode())
    write(args.last, dumps(known).encode())
    return doc


def walked(path: Path) -> dict:
    """What the search for new sites has counted so far, for the share of popular sites with tools (statistics/)."""
    try:
        state = json.loads(path.read_text())
        return {"walk": {"totals": state["totals"], "listSize": state["listSize"], "top": state["top"], "updatedAt": state["updatedAt"]}}
    except (OSError, ValueError, KeyError):
        return {}


def write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m weblog.read", description="one daily reading of every listed site")
    ap.add_argument("--sites", type=Path, default=HERE.parent / "sites.txt")
    ap.add_argument("--found", type=Path, default=Path("/state/found.txt"), help="sites added by weblog.discover")
    ap.add_argument("--walk", type=Path, default=Path("/state/walk.json"), help="the counts of weblog.discover")
    ap.add_argument("--last", type=Path, default=Path("/state/last.json"))
    ap.add_argument("--out", type=Path, default=Path("/out"))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--minutes", type=float, default=240)
    ap.add_argument("--limit", type=int, default=0)
    doc = asyncio.run(run(ap.parse_args(argv)))
    count: dict[str, int] = {}
    for r in doc["sites"]:
        count[r["status"]] = count.get(r["status"], 0) + 1
    print(json.dumps({"date": doc["date"], "listed": doc["listed"], "read": len(doc["sites"]), **count,
                      "startedAt": doc["startedAt"], "endedAt": doc["endedAt"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
