// The demo: the real interface on sample data. It runs before app.js and answers every call the interface makes,
// here in the browser. A reading gets the answer recorded from a sample lab; a change is shown as done but is not
// sent and not saved. Only /api/demo (the recordings this person may see) goes to the server.
const real = window.fetch.bind(window);
const here = new URLSearchParams(location.search);
window.IT_FACTORY_DEMO_MODE = true;

const DATA = window.IT_FACTORY_DEMO ? Promise.resolve(window.IT_FACTORY_DEMO) : real('/api/demo', { credentials: 'same-origin' }).then((r) => (r.ok ? r.json() : Promise.reject(r.status)));
const VIEWS = { user: 'user view', admin: 'admin view', maint: 'maintenance admin view' }; // 2.3: the Maintenance view
const ROLE = DATA.then((d) => (d[here.get('as')] ? here.get('as') : d.admin ? 'admin' : 'user'));
// The recordings were made on one day; every date in them moves forward by the time since, so a booking "in three
// days" stays in three days and a sign-in "2 minutes ago" stays recent.
const ISO = /^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$/;
function moved(x, ms, days) {
  if (typeof x === 'string' && ISO.test(x)) {
    if (x.length === 10) return new Date(Date.parse(x + 'T12:00:00Z') + days * 864e5).toISOString().slice(0, 10);
    const t = Date.parse(x);
    return isNaN(t) ? x : new Date(t + ms).toISOString().replace('.000Z', x.endsWith('Z') ? 'Z' : '+00:00');
  }
  if (Array.isArray(x)) return x.map((y) => moved(y, ms, days));
  if (x && typeof x === 'object') return Object.fromEntries(Object.entries(x).map(([k, y]) => [k, moved(y, ms, days)]));
  return x;
}
const REC = Promise.all([DATA, ROLE]).then(([d, role]) => {
  const rec = d[role],
    at = Date.parse(rec._recorded || ''),
    ms = isNaN(at) ? 0 : Date.now() - at;
  return ms > 6e4 ? moved(rec, ms, Math.round(ms / 864e5)) : rec;
});

const answer = (status, body, type = 'application/json') => new Response(type === 'application/json' ? JSON.stringify(body) : body, { status, headers: { 'content-type': type } });

// A reading: the same address, else the same page with other filters, else nothing recorded.
function read(rec, path, query) {
  const every = rec['GET /api/vms/find?q=10.68'];
  if (path === '/api/vms/find' && every) {
    // Open a VM: any name or address typed, found among every VM of the recording
    const q = (new URLSearchParams(query).get('q') || '').trim().toLowerCase(),
      vms = q ? every.body.vms.filter((v) => v.n.toLowerCase().includes(q) || (v.ips || []).some((a) => a.startsWith(q))) : [];
    return answer(200, { vms, more: 0 });
  }
  const hit = rec['GET ' + path + query] || rec[Object.keys(rec).find((k) => k.split('?')[0] === 'GET ' + path)];
  if (hit) return answer(hit.status, hit.body, hit.type || 'application/json');
  return answer(404, { error: 'Not in the demo: this page reads live data from your lab.' });
}

let shown = 0;
function note(text) {
  const n = document.getElementById('demo-note');
  if (!n) return;
  n.textContent = text;
  n.style.opacity = 1;
  clearTimeout(shown);
  shown = setTimeout(() => (n.style.opacity = 0), 3500);
}

// samples/it-factory-demo.html opens from a folder (file://), with no server. Every file address there has the same
// opaque origin, and on Windows an address such as /api/state keeps the drive: file:///C:/api/state.
const FILE = location.protocol === 'file:';
function pathOf(url) {
  return FILE ? url.pathname.replace(/^\/[A-Za-z]:(?=\/)/, '') : url.pathname;
}

window.fetch = async (input, o = {}) => {
  const url = new URL(typeof input === 'string' ? input : input.url, location.href),
    path = pathOf(url),
    method = (o.method || (typeof input === 'string' ? 'GET' : input.method) || 'GET').toUpperCase();
  if ((FILE ? url.protocol !== 'file:' : url.origin !== location.origin) || path.startsWith('/static/')) return real(input, o);
  let rec;
  try {
    rec = await REC;
  } catch (e) {
    return answer(401, { error: 'Sign in to IT Factory first, then open the demo again from its menu.' });
  }
  if (method === 'GET' || method === 'HEAD') return read(rec, path, url.search);
  if (/\/(login|logout)$/.test(path)) return answer(200, { ok: true });
  if (/\/(reveal|read-link)$/.test(path)) {
    note('Demo: a sample value, not a real password.');
    return answer(200, { value: 'demo-only-not-a-real-password' });
  }
  if (path === '/api/lint') {
    // 2.3c: the checks of what people paste run on a server
    note('Demo: the checks run on a real IT Factory. Nothing is checked here.');
    return answer(200, { kind: 'auto', ok: true, problems: [], more: 0, fixed: '', data: null });
  }
  if (/\/kubeconfig\/get$/.test(path)) {
    // 2.4c: a kubeconfig of the sample, as recorded with its keys hidden: Show the key shows no key here either
    const hit = rec['POST ' + path];
    note('Demo: a sample kubeconfig, its keys hidden.');
    return answer(200, hit ? hit.body : { text: '# Demo: no kubeconfig here', name: 'demo-kubeconfig.yaml' });
  }
  note('Demo: this change is not saved. Nothing leaves this window.');
  if (/\/(key|csr|backup|break-glass)$/.test(path)) return answer(200, 'Demo: no file here, nothing was made.', 'text/plain');
  return answer(200, { ok: true, id: 'demo' + Date.now().toString(36), jobs: [], steps: [], groups: [] });
};

// The bar at the bottom, in the middle (2.3: Running tasks is at the bottom right, Sign out at the bottom left): what this window is, which view, and the switch between the views.
function bar(d, role) {
  const b = document.createElement('div');
  b.id = 'demo-bar';
  b.setAttribute('role', 'region');
  b.setAttribute('aria-label', 'Demo');
  const t = document.createElement('span');
  t.textContent = 'Demo, ' + VIEWS[role] + '. Sample data, nothing is saved.';
  b.appendChild(t);
  const as = { user: 'See it as a user', admin: 'See it as an admin', maint: 'See it as a maintenance admin' };
  Object.keys(VIEWS)
    .filter((v) => v !== role && d[v])
    .forEach((v) => {
      const a = document.createElement('a');
      a.href = '?as=' + v + (v === 'maint' ? '#MaintAdmins' : '#Main');
      a.textContent = as[v];
      b.appendChild(a);
    });
  if (typeof window.IT_FACTORY_DEMO_HUB === 'function') {
    // opened from it-factory-full-demo.html: the way back to its other demos
    const a = document.createElement('a');
    a.href = '#';
    a.textContent = 'All demos';
    a.addEventListener('click', (e) => {
      e.preventDefault();
      window.IT_FACTORY_DEMO_HUB();
    });
    b.appendChild(a);
  }
  const n = document.createElement('div');
  n.id = 'demo-note';
  n.setAttribute('role', 'status');
  const box = { position: 'fixed', zIndex: 2000, borderRadius: '14px', font: '500 15px/1.4 Onest, "Segoe UI", sans-serif', boxShadow: '0 6px 24px rgba(0,0,0,.25)' };
  Object.assign(b.style, box, {
    left: '50%',
    transform: 'translateX(-50%)',
    maxWidth: 'calc(100vw - 24px)',
    bottom: '12px',
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'center',
    gap: '14px',
    padding: '10px 16px',
    background: '#14213d',
    color: '#ffffff',
  });
  [...b.querySelectorAll('a')].forEach((a) => Object.assign(a.style, { color: '#ffd166', fontWeight: 700 }));
  Object.assign(n.style, box, {
    left: '50%',
    transform: 'translateX(-50%)',
    bottom: '64px',
    padding: '10px 16px',
    background: '#ffd166',
    color: '#14213d',
    opacity: 0,
    transition: 'opacity .3s',
    pointerEvents: 'none',
  });
  document.body.append(b, n);
}
function stopped() {
  document.body.textContent = '';
  const p = document.createElement('p');
  p.id = 'demo-stop';
  p.textContent = 'Sign in to IT Factory first, then open the demo again from its menu.';
  Object.assign(p.style, { margin: '15vh auto', maxWidth: '520px', font: '18px/1.5 Onest, "Segoe UI", sans-serif', textAlign: 'center' });
  document.body.appendChild(p);
}
const ready = () => Promise.all([DATA, ROLE]).then(([d, role]) => bar(d, role), stopped);
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready);
else ready();
