// What the frame offers now: registered tools, then forms that declare one. Hidden inputs are left out: their
// names carry session values, and no agent fills them.
() => {
  const out = (window.__historTools || []).filter(s => !s.gone).map(s => s.row);
  for (const form of document.querySelectorAll('form[toolname]')) {
    const properties = {}, required = [];
    for (const e of form.elements) {
      if (!e.name || e.type === 'hidden' || e.type === 'submit' || e.type === 'button') continue;
      const p = properties[e.name] = {type: String(e.type || 'text')};
      const about = e.getAttribute('toolparamdescription');
      if (about) p.description = about;
      if (e.required && !required.includes(e.name)) required.push(e.name);
    }
    out.push({name: form.getAttribute('toolname') || '', description: form.getAttribute('tooldescription') || '',
      inputSchema: {type: 'object', properties, ...(required.length ? {required} : {})},
      form: {autosubmit: form.hasAttribute('toolautosubmit')}});
  }
  return {tools: out, waiting: window.__historWaitingForTools === true};
}
