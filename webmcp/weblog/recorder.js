// Records the tool definitions a page registers through the Chrome trial or the ToolManager draft.
(() => {
  const kept = [];
  const pending = new Set();
  Object.defineProperty(window, '__historTools', {value: kept});
  Object.defineProperty(window, '__historWaitingForTools', {get: () => pending.size > 0});
  const copy = v => v === undefined ? undefined : JSON.parse(JSON.stringify(v));

  function record(tool, fields, signal) {
    try {
      const script = ((new Error().stack || '').match(/https?:\/\/[^\s)]+/g) || [])[0] || '';
      const row = {name: String(tool.name), description: String(fields.description ?? '')};
      for (const k of ['title', 'inputSchema', 'outputSchema', 'annotations'])
        if (fields[k] !== undefined && fields[k] !== null) row[k] = copy(fields[k]);
      try { row.script = new URL(script).host; } catch {}
      const slot = {row, gone: false};
      kept.push(slot);
      if (signal && signal.aborted) slot.gone = true;
      else if (signal && signal.addEventListener) signal.addEventListener('abort', () => { slot.gone = true; });
    } catch {}
  }

  function waitForToolsUntil(promise) {
    const hold = {};
    pending.add(hold);
    // Match Chrome's current per-call ceiling even when a page's promise never settles.
    const timer = setTimeout(() => pending.delete(hold), 10_000);
    const release = () => {
      clearTimeout(timer);
      pending.delete(hold);
    };
    Promise.resolve(promise).then(release, release);
  }

  const context = {
    registerTool(tool, options) {
      try { record(tool, tool, options?.signal || tool?.signal); } catch {}
      return Promise.resolve({unregister() {}});
    },
    waitForToolsUntil,
    unregisterTool(name) { for (const s of kept) if (s.row.name === name) s.gone = true; },
    // The two older calls are no longer in Chrome; pages still use them. A provideContext without tools changes nothing.
    provideContext(c) { if (c && Array.isArray(c.tools)) { context.clearContext(); for (const t of c.tools) context.registerTool(t); } },
    clearContext() { for (const s of kept) s.gone = true; },
    addEventListener() {}, removeEventListener() {},
    getTools() { return Promise.resolve([]); },
    executeTool() { return Promise.reject(new Error('recorder: tools are read, never run')); },
  };
  // On the objects themselves, not their prototypes: a page with a Chrome origin-trial token gets the browser's own
  // modelContext put on Document.prototype after this script has run (every Shopify store, December 2026).
  for (const holder of [document, navigator])
    try { Object.defineProperty(holder, 'modelContext', {value: context, enumerable: true}); } catch {}

  if (window.isSecureContext) {
    const manager = {
      registerTool(tool, options) {
        const fields = tool.naturalLanguageProperties;
        // The draft's programmatic-only tools have no natural-language description to show an agent.
        if (fields?.description && fields.inputSchema && fields.outputSchema)
          record(tool, fields, options?.signal);
        return Promise.resolve();
      },
      waitForToolsUntil,
    };
    try { Object.defineProperty(window, 'toolManager', {value: manager, enumerable: true}); } catch {}
  }
})();
