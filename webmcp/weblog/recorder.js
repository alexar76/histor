// Stands where the browser's modelContext would be. It keeps what the page registers and never runs a tool.
(() => {
  const kept = [];
  Object.defineProperty(window, '__historTools', {value: kept});
  const copy = v => v === undefined ? undefined : JSON.parse(JSON.stringify(v));
  const context = {
    registerTool(tool, options) {
      try {
        const script = ((new Error().stack || '').match(/https?:\/\/[^\s)]+/g) || [])[0] || '';
        const row = {name: String(tool.name), description: String(tool.description ?? '')};
        for (const k of ['title', 'inputSchema', 'outputSchema', 'annotations'])
          if (tool[k] !== undefined && tool[k] !== null) row[k] = copy(tool[k]);
        try { row.script = new URL(script).host; } catch {}
        const slot = {row, gone: false};
        kept.push(slot);
        const signal = (options && options.signal) || tool.signal;
        if (signal && signal.aborted) slot.gone = true;
        else if (signal && signal.addEventListener) signal.addEventListener('abort', () => { slot.gone = true; });
      } catch {}
      return Promise.resolve({unregister() {}});
    },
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
})();
