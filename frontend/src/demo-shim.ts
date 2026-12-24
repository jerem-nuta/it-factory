// The demo: the real interface on sample data. It runs before app.js and answers every call the interface makes,
// here in the browser. A reading gets the answer recorded from a sample lab; a change is shown as done but is not
// sent and not saved. Only /api/demo (the recordings this person may see) goes to the server.
const real = window.fetch.bind(window);
const here = new URLSearchParams(location.search);
(window as any).IT_FACTORY_DEMO_MODE = true;

const DATA = (window as any).IT_FACTORY_DEMO
  ? Promise.resolve((window as any).IT_FACTORY_DEMO)
  : real('/api/demo', { credentials: 'same-origin' }).then((r) => (r.ok ? r.json() : Promise.reject(r.status)));
const VIEWS = { user: 'user view', admin: 'admin view', maint: 'maintenance admin view' }; // 2.3: the Maintenance view
const ROLE = DATA.then((d: any) => (d[here.get('as') as any] ? here.get('as') : d.admin ? 'admin' : 'user'));
// The recordings were made on one day; every date in them moves forward by the time since, so a booking "in three
// days" stays in three days and a sign-in "2 minutes ago" stays recent.
const ISO = /^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$/;
function moved(x: any, ms: number, days: number): any {
  if (typeof x === 'string' && ISO.test(x)) {
    if (x.length === 10) return new Date(Date.parse(x + 'T12:00:00Z') + days * 864e5).toISOString().slice(0, 10);
    const t = Date.parse(x);
    return isNaN(t) ? x : new Date(t + ms).toISOString().replace('.000Z', x.endsWith('Z') ? 'Z' : '+00:00');
  }
  if (Array.isArray(x)) return x.map((y: any): any => moved(y, ms, days));
  if (x && Array.isArray(x.f) && Array.isArray(x.p)) return { f: x.f, p: x.p.map(([t, ...v]: number[]) => [t + ms, ...v]) }; // 2.7c: the points of a chart
  if (x && typeof x === 'object')
    return Object.fromEntries(Object.entries(x).map(([k, y]): any => [k, typeof y === 'number' && y > 1.6e12 && (k === 'at' || k === 'closed') ? y + ms : moved(y, ms, days)]));
  return x;
}
const REC = Promise.all([DATA, ROLE]).then(([d, role]: any) => {
  const rec = d[role],
    at = Date.parse(rec._recorded || ''),
    ms = isNaN(at) ? 0 : Date.now() - at;
  return ms > 6e4 ? moved(rec, ms, Math.round(ms / 864e5)) : rec;
});

const answer = (status: number, body: object | string, type = 'application/json') =>
  new Response((type === 'application/json' ? JSON.stringify(body) : body) as any, { status, headers: { 'content-type': type } });

interface DemoVm {
  g: string;
  cl: string;
  id: string;
  n: string;
  p: string;
  os: string;
  ips: string[];
  subs: string[];
  o: string;
  pj: string;
}

// A reading: the same address, else the same page with other filters, else nothing recorded.
function read(rec: any, path: string, query: string) {
  const every = rec['GET /api/vms/find?q=10.68'];
  if (path === '/api/vms/find' && every) {
    // Open a VM: any name or address typed, found among every VM of the recording
    const q = (new URLSearchParams(query).get('q') || '').trim().toLowerCase(),
      vms = q ? every.body.vms.filter((v: any) => v.n.toLowerCase().includes(q) || (v.ips || []).some((a: any) => a.startsWith(q))) : [];
    return answer(200, { vms, more: 0 } as any);
  }
  if (path === '/api/access' && rec.ACCESS) {
    // 2.7a: the card Access of each thing, recorded when it has a line
    const of = new URLSearchParams(query).get('of') || '';
    return answer(200, rec.ACCESS.body[of] || { of, n: 0, groups: [] });
  }
  if (path === '/api/vms') {
    // 2.6a: the VMs of every cluster, searched and grouped as the server does; the sample lab has less than a page of them
    const p = new URLSearchParams(query),
      of = rec['GET /api/vms?q=&by=' + (p.get('by') || '') + '&page=1'],
      q = (p.get('q') || '').trim().toLowerCase();
    if (of && q) {
      const d: { vms: DemoVm[]; groups: { name: string; n: number; on: number }[] } = of.body,
        vms = d.vms.filter((v) => [v.n, ...v.ips, v.o, v.pj, v.os, ...v.subs].join('\n').toLowerCase().includes(q)),
        on = (rows: DemoVm[]) => rows.filter((v) => v.p === 'ON').length,
        groups = d.groups.map((g) => ({ ...g, n: vms.filter((v) => v.g === g.name).length, on: on(vms.filter((v) => v.g === g.name)) })).filter((g) => g.n),
        once = [...new Map(vms.map((v) => [v.cl + v.id, v])).values()];
      return answer(200, { ...d, found: once.length, on: on(once), rows: vms.length, page: 1, pages: 1, groups, vms });
    }
    if (of) return answer(200, of.body);
  }
  const live = rec['GET /api/live/vms?view=all&q=&sort=&up=false&page=0'];
  if (path === '/api/live/vms' && live) {
    // 2.7c: the VMs of live monitoring, chosen and ordered here as the server does
    const p = new URLSearchParams(query),
      d: import('./core/live').LiveVms = live.body,
      view = p.get('view') || 'look',
      q = (p.get('q') || '').trim().toLowerCase(),
      sort = p.get('sort') || '',
      way = p.get('up') === 'true' ? 1 : -1,
      by = (x: (typeof d.rows)[number]): string | number => (sort === 'name' ? x.n : sort === 'cluster' ? x.cluster : (x.v?.[['cpu', 'mem', 'lat', 'iops', 'bw', 'net'].indexOf(sort)] ?? -1)),
      rows = d.rows.filter(
        (x) =>
          (view === 'look' ? x.alert : view === 'prod' ? x.env === 'Production' : view === 'big' ? x.big !== null : true) &&
          [x.n, x.team, x.cluster, x.env, x.host].join('\n').toLowerCase().includes(q),
      );
    if (sort) rows.sort((a, b) => (by(a) < by(b) ? -way : by(a) > by(b) ? way : 0));
    return answer(200, { ...d, rows, total: rows.length, page: 0 });
  }
  const dns = rec['GET /api/addns'];
  if (path === '/api/addns' && dns) {
    // 2.6k: the DNS records, searched here as the server does
    const p = new URLSearchParams(query),
      q = (p.get('q') || '').trim().toLowerCase(),
      show = p.get('show') || 'all',
      d: import('./core/addns').AdDnsAnswer = dns.body,
      rows = d.rows.filter((r) => (show === 'look' ? r.look : show === 'net' ? r.net.st !== 'same' : true) && [`${r.n}.${r.z}`, r.ip, r.net.say.toLowerCase()].some((x) => x.includes(q)));
    return answer(200, { ...d, rows, found: rows.length });
  }
  const vms = rec['GET /api/itops/vms?q='];
  if (path === '/api/itops/vms' && vms) {
    // 2.5a: the VMs of the forms of IT operations, filtered here as the server does
    const p = new URLSearchParams(query),
      words = (p.get('q') || '').trim().toLowerCase().split(/\s+/).filter(Boolean),
      rows = vms.body.rows.filter((v: any) => {
        const text = [v.n, v.ip, v.cl, v.app, v.tier, ...[...v.sec, ...v.pp, ...v.plan].map((x: any) => x.name)].join(' ').toLowerCase();
        return (
          (!p.get('pc') || v.pc === p.get('pc')) &&
          (!p.get('cl') || v.clId === p.get('cl')) &&
          (p.get('none') !== 'true' || !v.sec.length) &&
          (p.get('some') !== 'true' || v.sec.length + v.pp.length + v.plan.length > 0) &&
          words.every((w) => text.includes(w))
        );
      });
    return answer(200, { rows: rows.slice(0, +p.get('limit')! || 100), n: rows.length } as any);
  }
  const dir = rec[Object.keys(rec).find((k) => /^GET \/api\/dirs\/[^/]+\/groups\?q=$/.test(k)) as any];
  if (path === '/api/maint-admins/groups' && dir) {
    // 2.5c: the groups of the sample directory, found by a part of their name as the server does
    const q = (new URLSearchParams(query).get('q') || '').trim().toLowerCase(),
      at = (g: any) => g.n.toLowerCase().indexOf(q);
    const found = dir.body.groups.filter((g: any) => at(g) >= 0).sort((a: any, b: any) => ((at(a) > 0) as any) - ((at(b) > 0) as any) || a.n.localeCompare(b.n));
    return answer(200, { groups: found.slice(0, 20).map((g: any) => ({ n: g.n, ou: g.ou })) } as any);
  }
  const asked = new URLSearchParams(query),
    of = (q: URLSearchParams) => q.get('id') || q.get('ref'),
    same = /^\/api\/(map\/(region|site|rack|focus)|live\/(vm|cluster))$/.test(path); // 2.5c: a place or a component of the map opens on its own data, never on that of another one
  const hit =
    rec['GET ' + path + query] ||
    rec[
      Object.keys(rec).find((k) => {
        const [at, q] = k.split('?');
        return at === 'GET ' + path && (!same || of(new URLSearchParams(q || '')) === of(asked));
      }) as any
    ];
  if (hit) return answer(hit.status, hit.body, hit.type || 'application/json');
  return answer(404, { error: 'Not in the demo: this page reads live data from your lab.' });
}

// 2.5a, IT operations: what an operation would write was recorded for the choices the sample lab offers (tests/make_demo.py, _looks). Any
// other choice shows the example, with the names typed here.
const sorted = (xs: any[]) => xs.slice().sort().join(',');
const lookKey = (b: any) =>
  (
    ({
      subnet: () => (b.ext ? 'ext' : b.ipam ? '' : 'plain'), // 2.5d: for VPCs, without IPAM, with IPAM
      names: () => sorted(b.pick.map((x: any) => x.id)),
      ctrmove: () => [!!b.only, !!b.leave, !!b.del].join(','),
      policy: () => (b.peek ? 'peek' : ''),
      protect: () => [!!b.plan.on, !!b.plan.tests].join(','),
      enforce: () => sorted(b.answers.map((a: any) => a.key + '=' + a.do)),
      out: () =>
        b.out
          .map((x: any) => x.ref + ':' + sorted([...x.sec, ...x.pp, ...x.plan]))
          .sort()
          .join(' '),
      delete: () => b.what + ' ' + sorted(b.items.map((x: any) => x.id)),
    }) as any
  )[b.op] || (() => '');
const EXAMPLE = {
  subnet: { name: 'shop', vlan: '146', cidr: '10.68.46.0/24', gw: '10.68.46.1' },
  container: { name: 'shop-data' },
  policy: { name: 'app-payroll', value: 'Payroll' },
  protect: { name: 'pp-payroll' },
};
// 2.5d, Clean up and the Delete of Subnets and VLANs: each thing was recorded alone; several are put together here
function cleaned(rec: any, b: any) {
  const boxes = rec.LOOK?.body?.clean || {},
    nets = rec.LOOKNET?.body || {},
    parts = [...(b.items || []).map((x: any) => boxes[x.id]), ...(b.net || []).map((i: any) => nets[i + (b.anyway ? '!' : '')] || nets[i])];
  if (!parts.length || parts.some((x: any) => !x)) return answer(409, { error: 'Not in the demo: choose another one.' });
  const one = parts[0],
    n = parts.length,
    all = (k: string) => [...new Set(parts.flatMap((x: any) => x[k] || []))];
  if (n === 1) return answer(200, { ...one, at: new Date().toISOString() });
  // several, as itopsclean.clean says them: one line for all that is fine, and each warning with the name of what it is about
  const said = parts.flatMap((x: any) => (x.checks || []).filter((c: any) => c[0] !== 'ok').map((c: any) => [c[0], x.info.typed + ' on ' + x.place + ': ' + c[1]])),
    data = parts.filter((x: any) => x.info.kept.startsWith('Its data')).length,
    again = 'heir settings stay in the change: Create it again makes them again.';
  return answer(200, {
    ...one,
    title: 'Delete ' + n + ' things',
    typed: 'delete ' + n,
    steps: parts.flatMap((x: any) => x.steps || []),
    checks: [['ok', 'All of them are still there, and nothing uses them'], ...said],
    errors: all('errors'),
    envs: all('envs'),
    gateIn: all('gateIn'),
    gate: parts.some((x: any) => x.gate),
    info: {
      typed: 'delete ' + n,
      many: true,
      kept:
        data === n
          ? 'Their data goes with them, and nothing can create them again.'
          : data
            ? 'The data of a volume group goes with it, and nothing can create it again. For the others, t' + again
            : 'T' + again,
    },
    at: new Date().toISOString(),
  });
}
function look(rec: any, b: any) {
  if (b.op === 'clean') return cleaned(rec, b);
  const all = rec.LOOK?.body?.[b.op];
  if (!all) return answer(409, { error: 'Not in the demo: this operation reads live data from your lab.' });
  const hit = all[lookKey(b)()];
  if (!hit) {
    if (b.op === 'delete') return answer(409, { error: 'Not in the demo: choose another one.' });
    note('Demo: an example recorded from the sample lab.');
  }
  let text = JSON.stringify(hit || Object.values(all)[0]);
  for (const [k, was] of Object.entries((EXAMPLE as any)[b.op] || {}))
    if (!b.peek && typeof b[k] === 'string' && b[k] && b[k] !== was) text = text.split(was as any).join(JSON.stringify(b[k]).slice(1, -1));
  return answer(200, { ...JSON.parse(text), at: new Date().toISOString() });
}

// 2.5f: several pages draw what their change answers, which is their own view. Here it is the view as it was recorded: before, such a page had nothing
// to draw and the window went blank (Restore to any minute, Clouds, My clouds, Deployment and recovery).
function viewOf(rec: any, path: string) {
  for (let p = path; p.split('/').length > 2; p = p.slice(0, p.lastIndexOf('/'))) {
    const hit = rec['GET ' + p];
    if (hit && hit.status === 200 && hit.body && typeof hit.body === 'object' && !Array.isArray(hit.body)) return hit.body;
  }
  return {};
}

let shown = 0;
function note(text: string) {
  const n = document.getElementById('demo-note');
  if (!n) return;
  n.textContent = text;
  n.style.opacity = 1 as any;
  clearTimeout(shown);
  shown = setTimeout(() => (n.style.opacity = 0 as any), 3500);
}

// samples/it-factory-demo.html opens from a folder (file://), with no server. Every file address there has the same
// opaque origin, and on Windows an address such as /api/state keeps the drive: file:///C:/api/state.
const FILE = location.protocol === 'file:';
function pathOf(url: URL) {
  return FILE ? url.pathname.replace(/^\/[A-Za-z]:(?=\/)/, '') : url.pathname;
}

window.fetch = async (input: any, o = {}) => {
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
    return answer(200, { kind: 'auto', ok: true, problems: [], more: 0, fixed: '', data: null } as any);
  }
  if (/\/kubeconfig\/get$/.test(path)) {
    // 2.4c: a kubeconfig of the sample, as recorded with its keys hidden: Show the key shows no key here either
    const hit = rec['POST ' + path];
    note('Demo: a sample kubeconfig, its keys hidden.');
    return answer(200, hit ? hit.body : { text: '# Demo: no kubeconfig here', name: 'demo-kubeconfig.yaml' });
  }
  if (path === '/api/addns/look' && rec.ADDNS) {
    note('Demo: an example recorded from the sample lab.');
    return answer(200, rec.ADDNS.body[JSON.parse((o.body || '{}') as string).form?.kind]);
  }
  if (path === '/api/addns/changes' && rec.ADDNS) {
    note('Demo: another change, already written in the sample lab. Nothing leaves this window.');
    return answer(200, rec.ADDNS.body.written);
  }
  if (/^\/api\/addns\/[^/]+\/check$/.test(path) && rec.ADDNS) return answer(200, rec.ADDNS.body.check);
  if (/^\/api\/addns\/[^/]+\/(read|network)$/.test(path) && rec.ADDNS) {
    note('Demo: nothing is read and nothing is saved.');
    return answer(200, { ...rec['GET /api/addns'].body, nets: 0, ips: 0 });
  }
  if (path === '/api/itops/look') return look(rec, JSON.parse((o.body || '{}') as any));
  if (path === '/api/itops/settings/test' && rec.TESTED) return answer(200, (JSON.parse((o.body || '{}') as any).vc && rec.TRIED ? rec.TRIED : rec.TESTED).body);
  if (path === '/api/itops/names/lock' && rec['GET /api/itops/names']) {
    note('Demo: this change is not saved. Nothing leaves this window.'); // 2.5d: the page shows the names again, as they were
    return answer(200, rec['GET /api/itops/names'].body);
  }
  if (path === '/api/live/vm/now') return answer(200, { v: null, disks: [], err: '', at: '' }); // 2.7c: the numbers of the last look stay
  if (/^\/api\/admin\/live(\/.*)?$/.test(path) && rec['GET /api/admin/live']) {
    note('Demo: nothing is read and nothing is saved.');
    return answer(200, rec['GET /api/admin/live'].body);
  }
  if (path === '/api/ops-ask/policy/seen' && rec.SEEN) {
    const on = new Set((JSON.parse((o.body || '{}') as any).vms || []).map((v: any) => v.tier));
    return answer(200, { rules: rec.SEEN.body.rules.filter((x: any) => [x.from, x.to].some((e: any) => on.has(e.t))) } as any);
  }
  if (path === '/api/scans' || path === '/api/dns/test') return answer(409, { error: 'Not in the demo: it asks the servers of your lab.' });
  // 2.7d: the machines for nkp, the check of a change of Kubernetes, the images sent to Prism Central and the link of Nutanix all ask a machine of the lab
  // 2.7e: the inbox is a folder of the server, an AD reset asks the directory, and a key for the policies asks the object store
  if (/^\/api\/(library\/inbox|adpw\/accounts|adpw-requests)(\/|$)/.test(path) || (path === '/api/apps/objects/keys' && method !== 'GET'))
    return answer(409, { error: 'Not in the demo: it asks a server or the directory of your lab.' });
  if (path === '/api/kubernetes/look') return answer(409, { error: 'Not in the demo: the check asks Prism Central and the management cluster of your lab.' });
  if (/^\/api\/admin\/nkp-machines(\/|$)/.test(path)) return answer(409, { error: 'Not in the demo: it signs in to a machine of your lab.' });
  if (/^\/api\/library\/(prism|nutanix)(\/|$)/.test(path)) return answer(409, { error: 'Not in the demo: it asks a Prism Central of your lab, or the site of Nutanix.' });
  note('Demo: this change is not saved. Nothing leaves this window.');
  if (path === '/api/dns' && method === 'PUT' && rec['GET /api/dns']) return answer(200, { ...rec['GET /api/dns'].body, ...JSON.parse((o.body || '{}') as any), added: [] });
  if (path === '/api/dr/requests') return answer(200, { ok: true, num: 'DR-0001', st: 'wait', steps: [], envs: [], on: [], others: [], now: false } as any);
  if (path === '/api/itops/changes' && rec.CHANGE) {
    const c = rec.CHANGE.body; // a change of the same kind, as it was recorded
    return answer(200, { ok: true, change: c[JSON.parse((o.body || '{}') as any).op] || c[''] } as any);
  }
  if (/\/(key|csr|backup|break-glass)$/.test(path) && !/^\/api\/(pitr|ha)\//.test(path)) return answer(200, 'Demo: no file here, nothing was made.', 'text/plain');
  return answer(200, { ok: true, id: 'demo' + Date.now().toString(36), jobs: [], steps: [], groups: [], ...viewOf(rec, path) });
};

// The bar at the bottom, in the middle (2.3: Running tasks is at the bottom right, Sign out at the bottom left): what this window is, which view, and the switch between the views.
function bar(d: any, role: null | string) {
  const b = document.createElement('div');
  b.id = 'demo-bar';
  b.setAttribute('role', 'region');
  b.setAttribute('aria-label', 'Demo');
  const t = document.createElement('span');
  t.textContent = 'Demo, ' + (VIEWS as any)[role as any] + '. Sample data, nothing is saved.';
  b.appendChild(t);
  const as = { user: 'See it as a user', admin: 'See it as an admin', maint: 'See it as a maintenance admin' };
  Object.keys(VIEWS)
    .filter((v) => v !== role && d[v])
    .forEach((v) => {
      const a = document.createElement('a');
      a.href = '?as=' + v + (v === 'maint' ? '#MaintAdmins' : '#Main');
      a.textContent = (as as any)[v];
      b.appendChild(a);
    });
  if (typeof (window as any).IT_FACTORY_DEMO_HUB === 'function') {
    // opened from it-factory-full-demo.html: the way back to its other demos
    const a = document.createElement('a');
    a.href = '#';
    a.textContent = 'All demos';
    a.addEventListener('click', (e) => {
      e.preventDefault();
      (window as any).IT_FACTORY_DEMO_HUB();
    });
    b.appendChild(a);
  }
  const n = document.createElement('div');
  n.id = 'demo-note';
  n.setAttribute('role', 'status');
  const box = {
    position: 'fixed',
    zIndex: 2000,
    borderRadius: '14px',
    font: '500 15px/1.4 Onest, "Segoe UI", sans-serif',
    boxShadow: '0 6px 24px rgba(0,0,0,.25)',
  };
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
const ready = () => Promise.all([DATA, ROLE]).then(([d, role]: any) => bar(d, role), stopped);
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready);
else ready();
