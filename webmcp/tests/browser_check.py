"""Run inside the reader image: ``python /tests/browser_check.py``. Real Chromium against pages served here."""

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from playwright.async_api import async_playwright
from weblog import read

PAGES = {
    "/both": """<form toolname="book" tooldescription="Book a table" toolautosubmit><input name="day" type="date" required
 toolparamdescription="The day"><input type="hidden" name="csrf" value="1"><button name="go">Go</button></form><script>
 for (const o of [Document.prototype, Navigator.prototype])  // what an origin-trial token does after our script
   Object.defineProperty(o,'modelContext',{get(){return {registerTool(){}}},configurable:true});
 const mc = document.modelContext, stop = new AbortController();
 mc.registerTool({name:'search',description:'Find',inputSchema:{type:'object'},annotations:{readOnlyHint:true},execute(){fetch('/RAN')}});
 mc.registerTool({name:'search',description:'second time',execute(){}});
 mc.registerTool({name:'left',description:'x',execute(){}},{signal:stop.signal}); stop.abort();
 navigator.modelContext.registerTool({name:'byname',description:'x',execute(){}}); mc.unregisterTool('byname');
 mc.provideContext({hints:['no tools here']});
 setTimeout(()=>mc.registerTool({name:'late',description:'after a while',execute(){}}),2500);
 mc.getTools().then(t=>t.forEach(x=>mc.executeTool(x)));</script><iframe src="/frame"></iframe><img src="/PICTURE">""",
    "/frame": "<script>document.modelContext.registerTool({name:'inframe',description:'f',execute(){}})</script>",
    "/app404": "<script>document.modelContext.provideContext({tools:[{name:'a',description:'',execute(){}}]})</script>",
    "/none": "<h1>hello</h1><script>alert('dialog')</script>",
    "/bad": "<script>let d={};for(let i=0;i<90;i++)d={a:d};document.modelContext.registerTool({name:'deep',inputSchema:d})</script>",
}
asked = []


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append((self.path, self.headers.get("User-Agent")))
        body = PAGES.get(self.path)
        self.send_response(404 if '404' in self.path else 200 if body else 403)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write((body or "no").encode())

    def log_message(self, *a):
        pass


async def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    async with async_playwright() as p:
        browser = await p.chromium.launch(chromium_sandbox=False)
        both, none, bad, refused, app, missing = await asyncio.gather(*(read.open_site(browser, base + u) for u in ("/both", "/none", "/bad", "/closed", "/app404", "/404")))
        again = await read.open_site(browser, base + "/both")
    tools = {t["name"]: t for t in both["tools"]}
    assert set(tools) == {"search", "late", "book", "inframe"}, json.dumps(both, indent=1)
    assert tools["search"]["description"] == "Find" and tools["search"]["annotations"] == {"readOnlyHint": True}
    assert tools["book"] == {"name": "book", "description": "Book a table", "form": {"autosubmit": True}, "inputSchema": {
        "type": "object", "properties": {"day": {"type": "date", "description": "The day"}}, "required": ["day"]}}
    assert tools["inframe"]["frame"].startswith("127.0.0.1")
    assert both["toolSet"] == again["toolSet"] and both["status"] == "tools"
    assert (none["status"], bad["status"], refused["status"]) == ("no-tools", "unreadable", "refused"), (none, bad, refused)
    assert (app["status"], len(app["tools"]), missing["status"]) == ("tools", 1, "missing"), (app, missing)
    paths = [a[0] for a in asked]
    assert "/RAN" not in paths and "/PICTURE" not in paths, paths
    assert all("histor-web/" in (ua or "") for _, ua in asked), asked
    print("browser check passed", browser.version)


asyncio.run(main())
