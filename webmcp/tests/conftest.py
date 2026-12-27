import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from weblog.toolset import canonical, digest  # noqa: E402


def tool(name="search", description="Search the shop.", **more):
    return {"name": name, "description": description, **more}


def row(site, tools=None, *, date="2026-12-25", status=None, again=True, **more):
    out = {"site": site, "url": f"https://{site}/", "at": f"{date}T03:00:00Z", "status": status or ("tools" if tools else "no-tools"), **more}
    if tools:
        out.update(tools=canonical(tools), toolSet=digest(tools))
        if again:
            out["again"] = {"at": f"{date}T05:00:00Z", "status": "tools", "toolSet": digest(tools) if again is True else again}
    return out


def pack(date, *rows, **more):
    doc = {"type": "histor-web-readings/1", "date": date, "startedAt": f"{date}T02:00:00Z", "endedAt": f"{date}T06:00:00Z",
           "reader": "histor-web/test", "browser": "Chromium 1", "listed": len(rows), "sites": list(rows), **more}
    return gzip.compress(json.dumps(doc).encode(), mtime=0)


@pytest.fixture
def kit():
    class Kit:
        pass
    Kit.tool, Kit.row, Kit.pack = staticmethod(tool), staticmethod(row), staticmethod(pack)
    return Kit
