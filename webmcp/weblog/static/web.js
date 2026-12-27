// The search box: a name on record opens its page; anything else gets a plain answer.
(() => {
  const form = document.getElementById('find');
  if (!form) return;
  const box = document.getElementById('q'), list = document.getElementById('names'), answer = document.getElementById('answer');
  let names = [];
  const clean = v => {
    v = v.trim().toLowerCase();
    try { v = new URL(v.includes('://') ? v : 'https://' + v).hostname; } catch { return ''; }
    return v.replace(/^www\./, '');
  };
  const show = value => {
    const host = clean(value);
    if (!host) { answer.textContent = 'Type a website address, for example ' + (names[0] || 'shop.example') + '.'; return; }
    const parts = host.split('.');
    for (let i = 0; i < parts.length - 1; i++) {
      const name = parts.slice(i).join('.');
      if (names.includes(name)) { location.href = '/web/s/' + encodeURIComponent(name) + '/'; return; }
    }
    const below = names.filter(n => n.endsWith('.' + host));
    answer.textContent = below.length ? 'On record under this name: ' + below.slice(0, 5).join(', ') + '.'
      : host + ' is not on record. It may offer no tools, or we have not visited it yet.';
  };
  const ready = fetch('/web/names.json').then(r => r.json()).then(n => { names = n; });
  box.addEventListener('input', () => {
    const v = box.value.trim().toLowerCase();
    list.replaceChildren(...(v.length < 2 ? [] : names.filter(n => n.includes(v)).slice(0, 12)).map(n => {
      const o = document.createElement('option'); o.value = n; return o;
    }));
  });
  form.addEventListener('submit', ev => { ev.preventDefault(); ready.then(() => show(box.value), () => { answer.textContent = 'The list did not load. Try again.'; }); });
  const asked = new URLSearchParams(location.search).get('q');
  if (asked) { box.value = asked; ready.then(() => show(asked)); }
})();
