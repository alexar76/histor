"""Run inside the reader image: ``python /tests/browser_check.py``. Real Chromium against pages served here."""

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from playwright.async_api import async_playwright
from weblog import read


def registration_page(draft, delay=False):
    family = "window.toolManager" if draft else "document.modelContext"
    annotations = {"effectHint": "none"} if draft else {"readOnlyHint": True}
    fields = json.dumps({
        "title": "Look up a test value",
        "description": "Return one recorded value",
        "inputSchema": {"type": "object", "properties": {"key": {"type": "string"}}},
        "outputSchema": {"type": "object", "properties": {"value": {"type": "string"}}},
        "annotations": annotations,
    })
    registration = "{name, naturalLanguageProperties: fields, execute}" if draft else "{name, ...fields, execute}"
    hidden = """
      api.registerTool({name: 'internal', execute});
      const controller = new AbortController();
      register('temporary', {signal: controller.signal});
      controller.abort();
    """ if draft else ""
    delayed = """
      const later = new Promise(resolve => setTimeout(() => {
        register('late_lookup');
        resolve();
      }, 6200));
      const rejected = Promise.reject(new Error('fixture route cancelled'));
      if (api.waitForToolsUntil) {
        api.waitForToolsUntil(later);
        api.waitForToolsUntil(rejected);
      } else {
        rejected.catch(() => {});
      }
    """ if delay else ""
    return f"""<script>
      const api = {family};
      const fields = {fields};
      const execute = () => fetch('/RAN');
      const register = (name, options) => api.registerTool({registration}, options);
      if (api) {{
        register('lookup');
        {hidden}
        {delayed}
      }}
    </script>"""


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
    "/chrome-now": registration_page(draft=False),
    "/draft-now": registration_page(draft=True),
    "/chrome-delayed": registration_page(draft=False, delay=True),
    "/draft-delayed": registration_page(draft=True, delay=True),
    "/readiness-clock": "<title>WebMCP readiness fixture</title>",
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


async def check_readiness(browser, base):
    async with await browser.new_context(user_agent=read.USER_AGENT) as context:
        await context.add_init_script(read.RECORDER)
        page = await context.new_page()
        await page.clock.install()
        await page.goto(base + "/readiness-clock")
        await page.evaluate("""() => {
          document.modelContext.waitForToolsUntil(new Promise(resolve => { window.fixtureResolve = resolve; }));
          window.toolManager.waitForToolsUntil(new Promise((_, reject) => { window.fixtureReject = reject; }));
        }""")
        assert (await page.evaluate(read.COLLECT))["waiting"]
        await page.evaluate("fixtureResolve()")
        assert (await page.evaluate(read.COLLECT))["waiting"]
        await page.evaluate("fixtureReject(new Error('fixture cancelled'))")
        assert not (await page.evaluate(read.COLLECT))["waiting"]
        await page.evaluate("window.toolManager.waitForToolsUntil(new Promise(() => {}))")
        await page.clock.run_for(9_000)
        assert (await page.evaluate(read.COLLECT))["waiting"]
        await page.clock.run_for(1_100)
        assert not (await page.evaluate(read.COLLECT))["waiting"]


async def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    async with async_playwright() as p:
        browser = await p.chromium.launch(chromium_sandbox=False, args=["--disable-background-networking"])
        both, none, bad, refused, app, missing = await asyncio.gather(*(read.open_site(browser, base + u) for u in ("/both", "/none", "/bad", "/closed", "/app404", "/404")))
        registration_paths = ("/chrome-now", "/draft-now", "/chrome-delayed", "/draft-delayed")
        again, *registrations = await asyncio.gather(
            read.open_site(browser, base + "/both"),
            *(read.open_site(browser, base + path) for path in registration_paths),
        )
        await check_readiness(browser, base)
    tools = {t["name"]: t for t in both["tools"]}
    assert set(tools) == {"search", "late", "book", "inframe"}, json.dumps(both, indent=1)
    assert tools["search"]["description"] == "Find" and tools["search"]["annotations"] == {"readOnlyHint": True}
    assert tools["book"] == {"name": "book", "description": "Book a table", "form": {"autosubmit": True}, "inputSchema": {
        "type": "object", "properties": {"day": {"type": "date", "description": "The day"}}, "required": ["day"]}}
    assert tools["inframe"]["frame"].startswith("127.0.0.1")
    assert both["toolSet"] == again["toolSet"] and both["status"] == "tools"
    assert (none["status"], bad["status"], refused["status"]) == ("no-tools", "unreadable", "refused"), (none, bad, refused)
    assert (app["status"], len(app["tools"]), missing["status"]) == ("tools", 1, "missing"), (app, missing)
    observed = {
        path: {tool["name"]: tool for tool in result.get("tools", [])}
        for path, result in zip(registration_paths, registrations, strict=True)
    }
    print("registration fixtures:", json.dumps({path: sorted(names) for path, names in observed.items()}))
    for path, tools in observed.items():
        expected = {"lookup", "late_lookup"} if path.endswith("delayed") else {"lookup"}
        assert set(tools) == expected, (path, sorted(tools))
        for tool in tools.values():
            assert tool["title"] == "Look up a test value"
            assert tool["description"] == "Return one recorded value"
            assert tool["inputSchema"]["properties"] == {"key": {"type": "string"}}
            assert tool["outputSchema"]["properties"] == {"value": {"type": "string"}}
            assert tool["annotations"] == ({"effectHint": "none"} if "draft" in path else {"readOnlyHint": True})
    paths = [a[0] for a in asked]
    assert "/RAN" not in paths and "/PICTURE" not in paths, paths
    assert all("histor-web/" in (ua or "") for _, ua in asked), asked
    print("browser check passed", browser.version)


asyncio.run(main())
