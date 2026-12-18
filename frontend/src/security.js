// 2.4a: Security (Jerem, 17 December 13:40: "a security menu focus map based on protection"; 14:06: "limited to nutanix flow
// security"). Map, Protections, Sources and changes, as in the sample approved at 16:12 (Design canvas, screens 1 to 3). Every
// answer comes from /api/security, already cut by the server for the person (itfactory/security.py): admins and the Security right
// see everything; a user sees the rules that touch their own VMs, the far end outside their team as a locked box.
// The map looks like the map of the whole company (.wm in app.css, tools/worldvars.json), Dark or Day, the same choice for both.
import React from 'react';
import { NotUsed, useUnused } from './kit.js';
import { Wires, mapIcon, theme0 } from './world.js';

const h = React.createElement;
const MONO = "'JetBrains Mono', Consolas, monospace";
const C = {
  navy: '#101a3a',
  blue: '#2346e8',
  line: '#dce1ee',
  soft: '#eef1f8',
  grey: '#55607f',
  red: '#8c0f16',
  redBg: '#fde0dd',
  redLine: '#e6a8a2',
  amber: '#5c3b00',
  amberBg: '#fff1d6',
  amberLine: '#e8b44a',
  green: '#14532d',
  greenBg: '#dff3e4',
};
const nf = (n) => Number(n || 0).toLocaleString('en-US');
const plural = (n, one, many) => nf(n) + ' ' + (n === 1 ? one : many || one + 's');
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function when(iso) {
  const t = new Date(iso || '');
  if (!iso || isNaN(t)) return '';
  const now = new Date(),
    hm = String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0'),
    day = (d) => d.getFullYear() * 400 + d.getMonth() * 32 + d.getDate(),
    y = new Date(now.getTime() - 86400000);
  if (day(t) === day(now)) return 'Today ' + hm;
  if (day(t) === day(y)) return 'Yesterday ' + hm;
  return t.getDate() + ' ' + MONTHS[t.getMonth()] + ' ' + hm;
}
const MODE = { enforced: 'Enforced', monitor: 'Monitor', saved: 'Saved, not applied' };
const KIND = { application: 'Application', isolation: 'Isolation', quarantine: 'Quarantine' };
const keep = (k, v) => {
  try {
    if (v === undefined) return JSON.parse(sessionStorage.getItem('itfactory.security.' + k) || 'null');
    sessionStorage.setItem('itfactory.security.' + k, JSON.stringify(v));
  } catch (e) {
    return null;
  }
  return null;
};

// ---------- lines

// how a line is drawn: [its word, its colour, its dash]
const STATE = {
  allowed: ['allowed', 'var(--m-ok)', undefined],
  open: ['open to anything', 'var(--m-warn)', undefined],
  monitor: ['written, not enforced', 'var(--m-warn)', '7 5'],
  blocked: ['blocked by the rule', 'var(--m-muted)', '2 6'],
  'blocked-default': ['blocked', 'var(--m-muted)', '2 6'],
  'seen-blocked': ['seen and blocked', 'var(--m-bad)', '6 6'],
  'seen-open': ['seen, no rule names it', 'var(--m-warn)', undefined],
};
function look(x, days) {
  const [word, color, dash] = STATE[x.state] || STATE.allowed;
  if ((x.state === 'blocked' || x.state === 'blocked-default') && x.blocked) return { word: 'seen and blocked', color: 'var(--m-bad)', dash: '6 6' };
  if (x.unused) return { word: word + ', not used for ' + (days || 14) + ' days', color, dash: '1 6' };
  return { word, color, dash };
}
const needsMe = (x) => ['open', 'monitor', 'seen-blocked', 'seen-open'].includes(x.state) || x.unused || x.blocked > 0;
const boxName = (b) => (b.locked ? b.kind + (b.count > 1 ? ' × ' + b.count : '') : b.name || b.kind || '');
function boxSub(b, x) {
  if (x.else) return x.note || '';
  if (x.within) return 'Its own VMs, one to another';
  if (b.locked) return 'Team: ' + (b.team || 'another team');
  if (b.kind === 'VM') return ['VM', b.via || (b.app ? 'AppType: ' + b.app : ''), b.on ? 'on ' + b.on : ''].filter(Boolean).join(' · ');
  if (b.kind === 'Category') return 'Category · ' + plural(b.count, 'VM');
  if (b.kind === 'Address group') return ['Address group', (b.who && b.who.length ? b.who : b.items || []).slice(0, 3).join(', ')].filter(Boolean).join(' · ');
  if (b.kind === 'Address') return b.note || 'Not in IT Factory';
  if (b.kind === 'Anything') return 'Any address';
  if (b.kind === 'Every namespace') return 'namespaceSelector: {}';
  if (b.k8s) return [b.kind === 'Pod' ? 'Pod' : 'Pods', b.ns, b.cluster && 'on ' + b.cluster].filter(Boolean).join(' · '); // 2.4c
  return b.kind || '';
}
const iconOf = (b) =>
  b.locked
    ? 'lock'
    : b.kind === 'VM' || b.k8s
      ? 'vm'
      : b.any || b.kind === 'Anything' || b.kind === 'Address'
        ? 'globe'
        : b.kind === 'Category' || b.kind === 'Application' || b.kind === 'Every namespace'
          ? 'group'
          : 'net';

function LineCard({ x, wire, sel, pick, seen, days }) {
  const b = x.box || {},
    lk = look(x, days);
  const traffic = !seen || (x.else && !x.seen) ? '' : x.seen ? (x.blocked ? nf(x.blocked) + ' blocked in 24 h' : nf(x.seen) + ' in 24 h') : x.unused ? 'nothing for ' + (days || 14) + ' days' : '';
  return h(
    'button',
    {
      type: 'button',
      'data-wire': wire,
      className: 'wm-box' + (b.locked ? ' locked' : '') + (sel ? ' sel' : ''),
      'aria-pressed': sel,
      onClick: pick,
      style: Object.assign({ cursor: 'pointer' }, x.else ? { borderStyle: 'dashed' } : {}),
    },
    h('span', { style: { color: b.locked ? 'var(--m-muted)' : lk.color, display: 'flex' } }, mapIcon(x.else ? 'group' : iconOf(b), 20)),
    h(
      'span',
      { style: { minWidth: 0, flex: 1 } },
      h('span', { className: 'wm-bn' }, x.else ? 'Anything else' : boxName(b)),
      h('span', { className: 'wm-bs' }, boxSub(b, x)),
      x.else
        ? null
        : h(
            'span',
            { className: 'wm-bs' },
            h('span', { style: { fontFamily: MONO } }, (x.ports || []).join(', ') || 'any'),
            ' · ',
            h('span', { style: { color: lk.color, fontWeight: 650 } }, lk.word),
          ),
      traffic ? h('span', { className: 'wm-bs', style: x.blocked ? { color: 'var(--m-bad)' } : undefined }, traffic) : null,
    ),
  );
}

function Side({ title, lines, prefix, sel, setSel, seen, more, days }) {
  return h(
    'section',
    { 'aria-label': title, style: { display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0 } },
    h('h3', { className: 'wm-h' }, title + ' (' + lines.length + ')'),
    lines.map((x, i) => h(LineCard, { key: prefix + i, x, wire: prefix + i, sel: sel === prefix + i, pick: () => setSel(sel === prefix + i ? '' : prefix + i), seen, days })),
    more ? h('p', { className: 'wm-muted', style: { margin: 0 } }, '+' + more + ' more lines: see Protections.') : null,
    !lines.length ? h('p', { className: 'wm-muted', style: { margin: 0 } }, 'Nothing.') : null,
  );
}

function centerSub(c) {
  if (c.k8s && c.kind !== 'Namespace' && c.kind !== 'Label') return [c.kind + ' · ' + plural(c.pods, 'pod'), c.ns, c.cluster && 'on ' + c.cluster].filter(Boolean).join(' · ');
  if (c.k8s) return [c.kind, plural(c.count, 'workload'), c.source].filter(Boolean).join(' · ');
  if (c.kind === 'VM') return ['VM', c.cluster && 'on ' + c.cluster, c.source].filter(Boolean).join(' · ');
  if (c.kind === 'Subnet') return ['Subnet', c.label, c.vlan && 'VLAN ' + c.vlan].filter(Boolean).join(' · ');
  return [c.kind, plural(c.count, 'VM'), c.source].filter(Boolean).join(' · ');
}

function Center({ c }) {
  const labels = (c.labels || []).filter((l) => !(c.k8s && (l.startsWith('namespace: ') || l.startsWith('ns ')))).slice(0, 8);
  return h(
    'div',
    { 'data-wire': 'center', className: 'wm-card', style: { borderColor: 'var(--m-sel)', boxShadow: '0 0 0 4px var(--m-glow)', display: 'flex', flexDirection: 'column', gap: 8 } },
    h(
      'div',
      { className: 'wm-row', style: { gap: 10, flexWrap: 'nowrap' } },
      h('span', { style: { color: 'var(--m-sel)', display: 'flex' } }, mapIcon(c.kind === 'VM' ? 'vm' : c.kind === 'Subnet' ? 'net' : 'group', 26)),
      h('span', { style: { minWidth: 0 } }, h('span', { className: 'wm-bn', style: { fontSize: 18 } }, c.name), h('span', { className: 'wm-bs' }, centerSub(c))),
    ),
    labels.length
      ? h(
          'div',
          { className: 'wm-row', style: { gap: 6 } },
          labels.map((l) => h('span', { key: l, className: 'wm-chip' }, l)),
        )
      : null,
    (c.addrs || []).length ? h('span', { className: 'wm-bs', style: { fontFamily: MONO } }, c.addrs.join(', ')) : null,
    (c.vms || []).length && c.kind !== 'VM' ? h('span', { className: 'wm-bs' }, c.vms.join(', ') + (c.count > c.vms.length ? ' and more' : '')) : null,
    (c.policies || []).map((p) =>
      h(
        'span',
        { key: p.id, className: 'wm-bs' },
        'Policy ',
        h('b', { style: { color: 'var(--m-ink)' } }, p.name),
        ' · ' + (MODE[p.mode] || p.mode) + ' · ' + plural(p.rules, 'rule') + ', ' + p.touch + (c.kind === 'VM' ? ' touch it' : ' touch them'),
      ),
    ),
    h(
      'div',
      { className: 'wm-row', style: { gap: 6 } },
      c.noPolicy && c.kind !== 'Subnet' ? h('span', { className: 'wm-chip wm-warn' }, 'In no policy') : null,
      c.inAll ? h('span', { className: 'wm-chip wm-warn' }, 'Inbound: Allow all') : null,
      c.outAll ? h('span', { className: 'wm-chip wm-warn' }, 'Outbound: Allow all') : null,
    ),
  );
}

function Inspector({ x, c, go, openPolicy, days }) {
  const k8s = !!(c && c.k8s); // 2.4c: a cluster's rules change with kubectl, and Flow logs see no pod
  const note = h(
    'p',
    { className: 'wm-muted', style: { margin: 0, fontSize: 13 } },
    k8s ? 'Reading only: rules change in the cluster (kubectl apply), then show here at the next reading.' : 'Reading only: rules change in Prism Central, then show here at the next reading.',
  );
  if (!x)
    return h(
      'aside',
      { className: 'wm-side', 'aria-label': 'Selected line' },
      h('h3', { className: 'wm-h' }, 'Selected line'),
      h(
        'p',
        { className: 'wm-muted', style: { margin: 0 } },
        k8s ? 'Choose a line to see its NetworkPolicy and its ports. Pods have no traffic seen: Flow logs see VMs only.' : 'Choose a line to see its rule, its ports and what Flow logs saw on it.',
      ),
      note,
    );
  const b = x.box || {},
    lk = look(x, days),
    far = x.else ? 'Anything else' : boxName(b);
  const row = (k, v) =>
    v
      ? h(
          'div',
          { key: k, style: { display: 'flex', justifyContent: 'space-between', gap: 10, padding: '7px 0', borderTop: '1px solid var(--m-line)', fontSize: 13.5, lineHeight: 1.4 } },
          h('span', { style: { color: 'var(--m-muted)' } }, k),
          h('span', { style: { textAlign: 'right', fontWeight: 500, overflowWrap: 'anywhere' } }, v),
        )
      : null;
  return h(
    'aside',
    { className: 'wm-side', 'aria-label': 'Selected line' },
    h('h3', { className: 'wm-h' }, 'Selected line'),
    h('h2', { style: { margin: 0, fontSize: 19, lineHeight: 1.3 } }, x.dir === 'in' ? far + ' to ' + c.name : c.name + ' to ' + far),
    h(
      'div',
      null,
      row('Policy', x.policy ? x.policy + (x.mode ? ' · ' + (MODE[x.mode] || x.mode) : '') : x.else ? '' : 'None: no rule names it'),
      row('Rule', x.rule ? [x.kind, x.rule].filter(Boolean).join(', ') : ''),
      row('Also', (x.also || []).map((y) => y.policy + ' (' + (MODE[y.mode] || y.mode) + '), ' + [y.kind, y.rule].filter(Boolean).join(' ')).join('; ')),
      row('What happens', x.else ? x.note : lk.word),
      row('From', x.else ? '' : x.from || (x.dir === 'in' ? far : c.name)),
      row('To', x.else ? '' : x.to || (x.dir === 'in' ? c.name : far)),
      row('Service', (x.ports || []).join(', ') || 'any'),
      row('Addresses', (b.items || b.addrs || []).slice(0, 6).join(', ')),
      row('Seen', x.seen ? nf(x.seen) + ' flows in 24 h' + (x.blocked ? ', ' + nf(x.blocked) + ' blocked' : '') : x.unused ? 'Nothing for ' + (days || 14) + ' days' : 'Nothing in 24 h'),
      row('Read', [c.source, when(c.read)].filter(Boolean).join(', ')),
    ),
    x.pid ? h('button', { type: 'button', className: 'wm-btn', style: { justifyContent: 'center', minHeight: 44 }, onClick: () => openPolicy(x.pid) }, 'See the rules of ' + x.policy) : null,
    b.ref && !b.locked ? h('button', { type: 'button', className: 'wm-btn', style: { justifyContent: 'center', minHeight: 44 }, onClick: () => go(b.ref) }, 'Put ' + far + ' in the middle') : null,
    note,
  );
}

function GoTo({ call, close, pick }) {
  const [q, setQ] = React.useState('');
  const [hits, setHits] = React.useState(null);
  const [at, setAt] = React.useState(0);
  const timer = React.useRef(0),
    input = React.useRef(null);
  React.useEffect(() => {
    if (input.current) input.current.focus();
    const esc = (e) => e.key === 'Escape' && close();
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, []);
  const ask = (v) => {
    setQ(v);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      if (!v.trim()) return setHits(null);
      call('GET', '/api/security/find?q=' + encodeURIComponent(v)).then(
        (r) => {
          setHits(r);
          setAt(0);
        },
        () => setHits({ items: [], more: 0 }),
      );
    }, 180);
  };
  const list = hits ? hits.items : [];
  return h(
    'div',
    { className: 'wm-goto', onClick: (e) => e.target === e.currentTarget && close() },
    h(
      'div',
      { role: 'dialog', 'aria-modal': true, 'aria-label': 'Go to' },
      h('input', {
        ref: input,
        type: 'search',
        role: 'combobox',
        'aria-expanded': list.length > 0,
        'aria-controls': 'sec-hits',
        'aria-activedescendant': list.length ? 'sec-hit-' + at : undefined,
        placeholder: 'VM name or address, application, category, subnet, namespace, workload',
        value: q,
        onChange: (e) => ask(e.target.value),
        onKeyDown: (e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            setAt(Math.min(list.length - 1, at + 1));
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setAt(Math.max(0, at - 1));
          } else if (e.key === 'Enter' && list[at]) pick(list[at].ref);
        },
      }),
      h(
        'div',
        { id: 'sec-hits', role: 'listbox', style: { maxHeight: '55vh', overflow: 'auto', padding: '6px 0' } },
        hits && !list.length ? h('p', { className: 'wm-muted', style: { margin: '10px 16px' } }, 'Nothing found that you may open.') : null,
        list.map((x, i) =>
          h(
            'button',
            { key: x.ref, id: 'sec-hit-' + i, role: 'option', type: 'button', className: 'wm-hit', 'aria-selected': i === at, onClick: () => pick(x.ref), onMouseEnter: () => setAt(i) },
            h('span', { style: { color: 'var(--m-sel)', display: 'flex' } }, mapIcon(x.kind === 'VM' ? 'vm' : x.kind === 'Subnet' ? 'net' : 'group')),
            h('span', { style: { flex: 1, minWidth: 0 } }, h('span', { className: 'wm-bn' }, x.name), h('span', { className: 'wm-bs' }, [x.kind, x.detail].filter(Boolean).join(' · '))),
          ),
        ),
        hits && hits.more ? h('p', { className: 'wm-muted', style: { margin: '6px 16px' } }, hits.more + ' more: type more of the name.') : null,
      ),
    ),
  );
}

function Start({ d, go }) {
  if (!d.read)
    return h(
      'div',
      { className: 'wm-card', style: { maxWidth: 640 } },
      h('h3', { className: 'wm-h', style: { marginBottom: 6 } }, 'Nothing read yet'),
      h(
        'p',
        { style: { margin: 0 } },
        d.full
          ? 'Security shows the Flow rules of each Prism Central IT Factory reads. In Administration, Components, open a Prism Central and choose how to read it; its rules come with its next reading.'
          : 'Security shows the Flow rules that protect your VMs once an admin has IT Factory read their Prism Central.',
      ),
    );
  const item = (ref, name, sub, warn) =>
    h(
      'button',
      { key: ref, type: 'button', className: 'wm-box', onClick: () => go(ref), style: { cursor: 'pointer' } },
      h('span', { style: { color: warn ? 'var(--m-warn)' : 'var(--m-sel)', display: 'flex' } }, mapIcon(ref.startsWith('wl:') ? 'vm' : 'group', 20)),
      h('span', { style: { minWidth: 0, flex: 1 } }, h('span', { className: 'wm-bn' }, name), h('span', { className: 'wm-bs', style: warn ? { color: 'var(--m-warn)' } : undefined }, sub)),
    );
  return h(
    'div',
    { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 18, alignItems: 'start' } },
    h(
      'section',
      { 'aria-label': 'VMs', style: { display: 'flex', flexDirection: 'column', gap: 8 } },
      h('h3', { className: 'wm-h' }, d.full ? 'VMs, those in no policy first' : 'Your VMs'),
      d.vms.length ? d.vms.map((v) => item(v.ref, v.name, v.noPolicy ? 'In no policy · ' + v.source : v.source, v.noPolicy)) : h('p', { className: 'wm-muted', style: { margin: 0 } }, 'None.'),
    ),
    h(
      'section',
      { 'aria-label': 'Applications', style: { display: 'flex', flexDirection: 'column', gap: 8 } },
      h('h3', { className: 'wm-h' }, 'Applications'),
      d.apps.length ? d.apps.map((a) => item(a.ref, a.name, plural(a.count, 'VM'))) : h('p', { className: 'wm-muted', style: { margin: 0 } }, 'None: no VM has an AppType yet.'),
    ),
    (d.k8s || []).length
      ? h(
          'section',
          { 'aria-label': 'Kubernetes', style: { display: 'flex', flexDirection: 'column', gap: 8 } },
          h('h3', { className: 'wm-h' }, 'Kubernetes, workloads in no policy first'),
          d.k8s.map((v) => item(v.ref, v.name, [v.kind, v.ns, v.noPolicy ? 'in no policy' : '', v.source].filter(Boolean).join(' · '), v.noPolicy)),
        )
      : null,
    h(
      'p',
      { className: 'wm-muted', style: { margin: 0, gridColumn: '1 / -1' } },
      (d.noPolicy ? plural(d.noPolicy, 'VM') + ' in no policy. ' : '') +
        (d.k8sNoPolicy ? plural(d.k8sNoPolicy, 'Kubernetes workload') + ' in no policy. ' : '') +
        'Go to (Ctrl K) finds any VM, application, category, subnet, Kubernetes namespace or workload you may open.',
    ),
  );
}

function MapTab({ call, ref0, go, back, fwd, canBack, canFwd, openPolicy, theme, setTheme, rev }) {
  const [d, setD] = React.useState(null);
  const [sel, setSel] = React.useState('');
  const [seen, setSeen] = React.useState(true);
  const [only, setOnly] = React.useState(false);
  const [goto, setGoto] = React.useState(false);
  const root = React.useRef(null);
  React.useEffect(() => {
    let on = true;
    setD(null);
    setSel('');
    call('GET', '/api/security/map?ref=' + encodeURIComponent(ref0 || '')).then(
      (r) => on && setD(r),
      (e) => on && setD({ err: e.message }),
    );
    return () => {
      on = false;
    };
  }, [ref0, rev]);
  React.useEffect(() => {
    const k = (e) => {
      if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
        e.preventDefault();
        setGoto(true);
      }
    };
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  }, []);
  const c = d && d.center;
  let ins = (d && d.in) || [],
    outs = (d && d.out) || [];
  if (!seen) {
    ins = ins.filter((x) => !String(x.state).startsWith('seen-'));
    outs = outs.filter((x) => !String(x.state).startsWith('seen-'));
  }
  if (only) {
    ins = ins.filter(needsMe);
    outs = outs.filter(needsMe);
  }
  const days = d && d.unusedDays;
  const edge = (x, a, b, id) => {
    const lk = look(x, days);
    return { a, b, mode: 'h', color: lk.color, dash: lk.dash, still: !seen || !(x.seen > (x.blocked || 0)), width: sel === id ? 3.2 : 1.8 };
  };
  const edges = ins.map((x, i) => edge(x, 'in' + i, 'center', 'in' + i)).concat(outs.map((x, i) => edge(x, 'center', 'out' + i, 'out' + i)));
  const line = sel.startsWith('in') ? ins[+sel.slice(2)] : sel.startsWith('out') ? outs[+sel.slice(3)] : null;
  const crumbs = [['Security', '']];
  if (c && c.kind === 'VM' && c.app && c.sid) crumbs.push([c.app, 'cat:' + c.sid + ':' + c.app]);
  if (c) crumbs.push([c.name, null]);
  const pressed = (on, t, f) => h('button', { type: 'button', 'aria-pressed': on, onClick: f }, t);
  return h(
    'div',
    { className: 'wm', 'data-map': theme },
    h(
      'div',
      { className: 'wm-top' },
      h(
        'div',
        { className: 'wm-row' },
        h('button', { type: 'button', className: 'wm-btn', 'aria-label': 'Back', disabled: !canBack, onClick: back }, mapIcon('back', 18)),
        h('button', { type: 'button', className: 'wm-btn', 'aria-label': 'Forward', disabled: !canFwd, onClick: fwd }, mapIcon('fwd', 18)),
        h(
          'nav',
          { 'aria-label': 'Where you are', className: 'wm-row', style: { flex: '1 1 300px', gap: 2 } },
          crumbs.map(([t, r], i) => [
            i ? h('span', { key: 's' + i, 'aria-hidden': true, className: 'wm-muted' }, '›') : null,
            h('button', { key: 'c' + i, type: 'button', className: 'wm-crumb', 'aria-current': r === null ? 'page' : undefined, onClick: r === null ? undefined : () => go(r) }, t),
          ]),
        ),
        h(
          'button',
          { type: 'button', className: 'wm-btn', onClick: () => setGoto(true) },
          mapIcon('search', 16),
          'Go to',
          h('span', { style: { fontFamily: MONO, fontSize: 12, border: '1px solid var(--m-line)', borderRadius: 6, padding: '0 6px' } }, 'Ctrl K'),
        ),
        h(
          'div',
          { className: 'wm-seg', role: 'group', 'aria-label': 'Map colours' },
          pressed(theme === 'dark', 'Dark', () => setTheme('dark')),
          pressed(theme === 'day', 'Day', () => setTheme('day')),
        ),
      ),
      c
        ? h(
            'div',
            { className: 'wm-row' },
            h(
              'div',
              { className: 'wm-seg', role: 'group', 'aria-label': 'What to show' },
              pressed(seen, 'Seen traffic', () => setSeen(!seen)),
              pressed(only, 'Only what needs me', () => setOnly(!only)),
            ),
          )
        : null,
    ),
    !d
      ? h('p', { role: 'status', className: 'wm-muted', style: { margin: 18 } }, 'Reading the rules…')
      : d.err
        ? h('p', { role: 'alert', style: { margin: 18 } }, d.err)
        : d.missing
          ? h(
              'div',
              { style: { margin: 18, display: 'flex', flexDirection: 'column', gap: 10, alignItems: 'flex-start' } },
              h('p', { style: { margin: 0 } }, 'This is not there any more, or it is not yours to see.'),
              h('button', { type: 'button', className: 'wm-btn', onClick: () => go('') }, 'Start again'),
            )
          : d.start
            ? h('div', { className: 'wm-canvas' }, h(Start, { d, go }))
            : h(
                'div',
                { className: 'wm-body' },
                h(
                  'div',
                  { className: 'wm-canvas' },
                  h(
                    'div',
                    { ref: root, style: { position: 'relative' } },
                    h(Wires, { root, edges, dep: JSON.stringify([ref0, ins.length, outs.length, seen, only, sel, theme]), moving: true }),
                    h(
                      'div',
                      {
                        className: 'wm-layer',
                        style: { display: 'grid', gridTemplateColumns: 'minmax(190px, 1fr) minmax(220px, 290px) minmax(190px, 1fr)', gap: 56, alignItems: 'center' },
                      },
                      h(Side, { title: 'Comes in', lines: ins, prefix: 'in', sel, setSel, seen, more: d.moreIn, days }),
                      h(Center, { c }),
                      h(Side, { title: 'Goes out', lines: outs, prefix: 'out', sel, setSel, seen, more: d.moreOut, days }),
                    ),
                  ),
                ),
                h(Inspector, { x: line, c, go, openPolicy, days }),
              ),
    goto ? h(GoTo, { call, close: () => setGoto(false), pick: (r) => (setGoto(false), go(r)) }) : null,
  );
}

function Legend() {
  const line = (color, dash) =>
    h(
      'svg',
      { 'aria-hidden': true, width: 48, height: 20, viewBox: '0 0 48 20', style: { flex: 'none' } },
      h('path', { d: 'M 2 10 L 46 10', stroke: color, strokeWidth: 2.5, strokeLinecap: 'round', strokeDasharray: dash, fill: 'none' }),
    );
  const items = [
    [line('#1f9d68'), 'Allowed'],
    [line('#d64545', '6 6'), 'Blocked, and traffic seen'],
    [line('#4d5d5b', '2 6'), 'Blocked, nothing seen'],
    [line('#b7791f'), 'Open to anything'],
    [line('#b7791f', '7 5'), 'Written, not enforced (Monitor)'],
    [line('#1f9d68', '1 6'), 'Allowed, not used for 14 days'],
  ];
  return h(
    'div',
    { role: 'list', 'aria-label': 'Legend', style: { display: 'flex', flexWrap: 'wrap', gap: '10px 22px', fontSize: 14, color: C.navy } },
    items.map(([svg, t]) => h('span', { key: t, role: 'listitem', style: { display: 'inline-flex', alignItems: 'center', gap: 8 } }, svg, t)),
  );
}

// ---------- Protections

const chip = (lv, t) => {
  const [fg, bg] = lv === 'bad' ? [C.red, C.redBg] : lv === 'warn' ? [C.amber, C.amberBg] : lv === 'ok' ? [C.green, C.greenBg] : [C.navy, C.soft];
  return h(
    'span',
    { style: { display: 'inline-flex', alignItems: 'center', minHeight: 26, padding: '0 10px', borderRadius: 999, fontSize: 13, fontWeight: 650, color: fg, background: bg, whiteSpace: 'nowrap' } },
    t,
  );
};
const h2 = (t) => h('h2', { style: { margin: 0, fontSize: 20, fontWeight: 650 } }, t);
const muted = (t) => h('p', { style: { margin: 0, color: C.grey, maxWidth: '80ch' } }, t);
const card = (label, ...kids) =>
  h('section', { 'aria-label': label, style: { border: '1px solid ' + C.line, borderRadius: 16, padding: 18, display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 } }, ...kids);
const linkBtn = (t, f) =>
  h('button', { type: 'button', onClick: f, style: { border: 0, background: 'transparent', padding: 0, font: 'inherit', fontWeight: 650, color: C.blue, cursor: 'pointer', textAlign: 'left' } }, t);
const btn = (t, f, busy) =>
  h(
    'button',
    {
      type: 'button',
      onClick: f,
      disabled: busy,
      style: {
        minHeight: 40,
        padding: '0 16px',
        borderRadius: 12,
        border: 0,
        background: C.blue,
        color: '#ffffff',
        font: 'inherit',
        fontWeight: 650,
        cursor: busy ? 'default' : 'pointer',
        opacity: busy ? 0.6 : 1,
      },
    },
    t,
  );

function Table({ cols, rows, min, keyOf }) {
  return h(
    'div',
    { style: { overflowX: 'auto' } },
    h(
      'table',
      { style: { width: '100%', minWidth: min || 720, borderCollapse: 'collapse' } },
      h(
        'thead',
        null,
        h(
          'tr',
          null,
          cols.map(([t, w], i) =>
            h('th', { key: i, scope: 'col', style: { width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line } }, t),
          ),
        ),
      ),
      h(
        'tbody',
        null,
        rows.map((r, k) =>
          h(
            'tr',
            { key: keyOf ? keyOf(r) : k },
            cols.map(([, , cell], i) =>
              h(
                i ? 'td' : 'th',
                { key: i, scope: i ? undefined : 'row', style: { padding: 10, borderBottom: '1px solid ' + C.line, verticalAlign: 'top', textAlign: 'left', fontWeight: i ? 400 : 600 } },
                cell(r),
              ),
            ),
          ),
        ),
      ),
    ),
  );
}

function Needs({ needs, openRef, openPolicy }) {
  if (!needs.length) return muted('Nothing needs you: every VM you see is in a policy, and no rule is open to any address.');
  return h(
    'div',
    { role: 'list', 'aria-label': 'What needs you', style: { display: 'flex', flexWrap: 'wrap', gap: 12 } },
    needs.map((n) => {
      const [fg, bg, ln] = n.level === 'bad' ? [C.red, C.redBg, C.redLine] : n.level === 'warn' ? [C.amber, C.amberBg, C.amberLine] : [C.navy, C.soft, C.line];
      return h(
        'div',
        { key: n.key, role: 'listitem', style: { flex: '1 1 240px', boxSizing: 'border-box', padding: '14px 16px', borderRadius: 14, background: bg, border: '1px solid ' + ln, color: fg } },
        h('div', { style: { fontWeight: 700 } }, n.pid ? linkBtn(n.title, () => openPolicy(n.pid)) : n.title),
        h('div', { style: { fontSize: 14, lineHeight: 1.45 } }, n.text),
        (n.refs || []).length
          ? h(
              'div',
              { style: { display: 'flex', flexWrap: 'wrap', gap: '4px 12px', marginTop: 6, fontSize: 14 } },
              n.refs.slice(0, 8).map((r) =>
                h(
                  'span',
                  { key: r.ref },
                  linkBtn(r.name, () => openRef(r.ref)),
                ),
              ),
              n.refs.length > 8 ? h('span', null, 'and ' + (n.refs.length - 8) + ' more') : null,
            )
          : null,
      );
    }),
  );
}

function ends(list, openRef) {
  return list.map((e, i) =>
    h(
      'div',
      { key: i },
      e.locked
        ? h('span', { style: { color: C.grey } }, 'Another team’s VMs')
        : e.ref
          ? linkBtn(e.text, () => openRef(e.ref))
          : h('span', { style: { fontWeight: e.k === 'any' ? 650 : 500 } }, e.k === 'addr' ? 'Address group: ' + e.text : e.text),
      (e.items || []).length ? h('div', { style: { color: C.grey, fontSize: 13, fontFamily: MONO } }, e.items.join(', ')) : null,
    ),
  );
}

function PolicyRules({ one, openRef }) {
  if (one === '…') return h('p', { role: 'status', style: { color: C.grey } }, 'Reading its rules…');
  if (one.err) return h('p', { role: 'alert' }, one.err);
  const tiers = (one.rules || [])
    .filter((r) => r.kind !== 'Isolation')
    .flatMap((r) => (r.dir === 'in' ? r.to : r.from).map((x) => x.text))
    .filter((v, i, a) => a.indexOf(v) === i);
  return card(
    'The rules of ' + one.name,
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
      h2(one.name + ': its rules'),
      chip(one.mode === 'enforced' ? 'ok' : 'warn', MODE[one.mode] || one.mode),
      h(
        'span',
        { style: { color: C.grey, fontSize: 15 } },
        [one.secures.length ? 'secures ' + one.secures.join(', ') : '', tiers.length > 1 ? 'tiers ' + tiers.join(', ') : '', one.source + ', read ' + when(one.read).toLowerCase()]
          .filter(Boolean)
          .join(' · '),
      ),
    ),
    one.own ? null : muted('This policy belongs to another team: only its rules that name your VMs are shown (' + one.rules.length + ' of ' + one.all + ').'),
    h(Table, {
      min: 860,
      rows: one.rules,
      keyOf: (r) => r.id,
      cols: [
        ['Direction', '12%', (r) => r.kind],
        ['From', '23%', (r) => ends(r.from, openRef)],
        ['To', '23%', (r) => ends(r.to, openRef)],
        [
          'Service',
          '14%',
          (r) => [
            h('span', { key: 'p', style: { fontFamily: MONO } }, (r.ports || []).join(', ')),
            (r.svc || []).length ? h('div', { key: 's', style: { color: C.grey, fontSize: 13 } }, r.svc.join(', ')) : null,
          ],
        ],
        [
          'Action',
          '12%',
          (r) =>
            r.action === 'deny' ? chip('bad', r.dir === 'isolation' ? 'Isolate' : 'Block') : r.level === 'bad' ? chip('bad', 'Allow from Any') : chip(r.level === 'warn' ? 'warn' : 'ok', 'Allow'),
        ],
        ['Seen in 24 h', '16%', (r) => (r.seen === null || r.seen === undefined ? '–' : nf(r.seen))],
      ],
    }),
    muted('Seen in 24 h comes from Flow logs, for the VMs ' + (one.own ? 'it secures' : 'of yours') + '. A rule open to any address on SSH, RDP, WinRM or Prism is marked in red.'),
  );
}

function ProtTab({ call, openRef, pick, setPick, rev, admin }) {
  const [d, setD] = React.useState(null);
  const idle = useUnused(call, admin);
  const [q, setQ] = React.useState('');
  const [only, setOnly] = React.useState(false);
  const [src, setSrc] = React.useState('');
  const [one, setOne] = React.useState(null);
  React.useEffect(() => {
    call('GET', '/api/security/protections').then(setD, (e) => setD({ err: e.message }));
  }, [rev]);
  React.useEffect(() => {
    if (!pick) return setOne(null);
    setOne('…');
    call('GET', '/api/security/policies/' + pick).then(setOne, (e) => setOne({ err: e.message }));
    return undefined;
  }, [pick, rev]);
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading the policies…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  const flagged = new Set(d.needs.map((n) => n.pid).filter(Boolean));
  const ql = q.trim().toLowerCase();
  const rows = d.policies.filter((p) => (!src || p.sid === src) && (!only || flagged.has(p.id)) && (!ql || (p.name + ' ' + p.secures.join(' ') + ' ' + p.source).toLowerCase().includes(ql)));
  const seg = (on, t, f) =>
    h(
      'button',
      {
        type: 'button',
        'aria-pressed': on,
        onClick: f,
        style: {
          minHeight: 40,
          padding: '0 14px',
          borderRadius: 10,
          border: 0,
          font: 'inherit',
          fontWeight: on ? 650 : 500,
          background: on ? C.blue : 'transparent',
          color: on ? '#ffffff' : C.navy,
          cursor: 'pointer',
        },
      },
      t,
    );
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 18 } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } },
      h('input', {
        type: 'search',
        value: q,
        onChange: (e) => setQ(e.target.value),
        'aria-label': 'Find a policy, a category or a Prism Central',
        placeholder: 'Policy, category or Prism Central',
        style: { flex: '1 1 320px', height: 46, boxSizing: 'border-box', padding: '0 14px', font: 'inherit', color: C.navy, background: C.soft, border: '1px solid transparent', borderRadius: 12 },
      }),
      h(
        'div',
        { role: 'group', 'aria-label': 'Which policies', style: { display: 'inline-flex', gap: 2, padding: 3, borderRadius: 12, background: C.soft } },
        seg(!only, 'All (' + d.policies.length + ')', () => setOnly(false)),
        seg(only, 'Only what needs me (' + d.needs.length + ')', () => setOnly(true)),
      ),
      d.sources.length > 1
        ? h(
            'label',
            { style: { display: 'inline-flex', alignItems: 'center', gap: 8 } },
            'Prism Central ',
            h(
              'select',
              {
                value: src,
                onChange: (e) => setSrc(e.target.value),
                style: { font: 'inherit', minHeight: 44, padding: '0 10px', borderRadius: 12, border: '1px solid ' + C.line, background: '#ffffff', color: C.navy },
              },
              h('option', { value: '' }, 'All'),
              d.sources.map((s) => h('option', { key: s.id, value: s.id }, s.name)),
            ),
          )
        : null,
    ),
    h(Needs, { needs: d.needs, openRef, openPolicy: setPick }),
    card(
      'Policies',
      h2(d.full ? 'Flow policies' + (d.sources.length > 1 ? ', every Prism Central' : '') : 'The Flow policies that touch your VMs'),
      rows.length
        ? h(Table, {
            min: 900,
            rows,
            keyOf: (p) => p.id,
            cols: [
              [
                'Policy',
                '17%',
                (p) =>
                  h(
                    React.Fragment,
                    null,
                    linkBtn(p.name, () => setPick(p.id)),
                    h(NotUsed, { rows: idle, what: 'policy', is: (x) => x.ref === p.id }),
                  ),
              ],
              ['Type', '10%', (p) => KIND[p.kind] || p.kind],
              [
                'Mode',
                '15%',
                (p) =>
                  chip(
                    p.mode === 'enforced' ? 'ok' : p.catchAll || p.mode !== 'monitor' ? '' : 'warn',
                    (MODE[p.mode] || p.mode) + (p.mode === 'monitor' && p.days && !p.catchAll ? ', ' + plural(p.days, 'day') : ''),
                  ),
              ],
              ['Secures', '20%', (p) => p.secures.join(', ') || '–'],
              ['Rules', '7%', (p) => nf(p.rules)],
              ['VMs', '7%', (p) => nf(p.vms)],
              ['Prism Central', '12%', (p) => p.source],
              ['Changed', '12%', (p) => when(p.changed)],
            ],
          })
        : muted(d.policies.length ? 'No policy matches.' : 'No policy read yet.'),
    ),
    pick && one ? h(PolicyRules, { one, openRef }) : null,
  );
}

// ---------- Sources and changes

function SourcesTab({ call, toast, rev, bump }) {
  const [d, setD] = React.useState(null);
  const [busy, setBusy] = React.useState('');
  React.useEffect(() => {
    call('GET', '/api/security/sources').then(setD, (e) => setD({ err: e.message }));
  }, [rev]);
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading the sources…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  const read = (x) => {
    setBusy(x.id);
    call('POST', '/api/security/sources/' + x.id + '/read').then(
      (r) => {
        setBusy('');
        toast(r.ok ? x.name + ' read' + ((r.lines || []).length ? ': ' + r.lines.join('; ') : '.') : r.error);
        bump();
      },
      (e) => {
        setBusy('');
        toast(e.message);
      },
    );
  };
  const later = (name, how, ver, what) => ({ later: true, name, how, ver, what });
  const rows = d.sources.concat([later('NSX, AWS, Azure, Google Cloud', 'Their own read-only accounts', 'In 2.6', 'The same model, more sources')]);
  const remove = (x) =>
    call('DELETE', '/api/security/k8s/' + x.id).then(
      () => {
        toast(x.name + ' is not read any more. Its vault account stays: an admin removes it in the vault.');
        bump();
      },
      (e) => toast(e.message),
    );
  const kfound = (f) => {
    const ex = f.extras || {};
    const more = [
      ex.calico ? plural(ex.calico, 'Calico policy', 'Calico policies') : '',
      ex.cilium ? plural(ex.cilium, 'Cilium policy', 'Cilium policies') : '',
      ex.anp ? plural(ex.anp, 'AdminNetworkPolicy', 'AdminNetworkPolicies') : '',
    ]
      .filter(Boolean)
      .join(', ');
    return [
      [plural(f.namespaces, 'namespace'), plural(f.pods, 'pod'), plural(f.policies, 'NetworkPolicy', 'NetworkPolicies')].join(', ') + (more ? '; ' + more + ' (counted, drawn later)' : ''),
      (f.bare || []).length ? h('div', { key: 'b', style: { color: C.amber, fontSize: 13 } }, plural(f.bare.length, 'namespace') + ' with no policy') : null,
    ];
  };
  const found = (f) =>
    [
      plural(f.policies, 'policy', 'policies'),
      plural(f.rules, 'rule'),
      f.agroups ? plural(f.agroups, 'address group') : '',
      f.sgroups ? plural(f.sgroups, 'service group') : '',
      plural(f.workloads, 'VM'),
    ]
      .filter(Boolean)
      .join(', ');
  const sub = (t) => h('div', { style: { color: C.grey, fontSize: 13, fontWeight: 400 } }, t);
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 18 } },
    card(
      'Where IT Factory reads',
      h2('Where IT Factory reads'),
      h(Table, {
        min: 900,
        rows,
        keyOf: (x) => x.id || x.name,
        cols: [
          [
            'Source',
            '26%',
            (x) =>
              x.later
                ? h('span', { style: { color: C.grey } }, x.name)
                : x.kind === 'k8s'
                  ? [x.name, sub('Kubernetes · ' + x.url.replace(/^https:\/\//, ''))]
                  : [x.url ? x.url.replace(/^https:\/\//, '').replace(/[:/].*$/, '') : x.name, sub(['Prism Central', x.version, 'Flow'].filter(Boolean).join(' · '))],
          ],
          ['Read with', '16%', (x) => (x.later ? h('span', { style: { color: C.grey } }, x.how) : [x.account || '–', sub(x.kind === 'k8s' ? 'vault, read-only ServiceAccount' : 'vault, read-only')])],
          [
            'Last reading',
            '16%',
            (x) =>
              x.later
                ? chip('', x.ver)
                : [
                    when(x.at) || 'Not yet',
                    sub([x.took !== null && x.took !== undefined ? x.took + ' s' : '', x.calls ? plural(x.calls, 'call') : ''].filter(Boolean).join(', ')),
                    x.error ? h('div', { key: 'e', style: { color: C.red, fontSize: 13 } }, x.error) : null,
                  ],
          ],
          ['What it found', '28%', (x) => (x.later ? h('span', { style: { color: C.grey } }, x.what) : x.kind === 'k8s' ? kfound(x.found || {}) : found(x.found || {}))],
          [
            'Read',
            '14%',
            (x) =>
              x.later
                ? null
                : h(
                    'div',
                    { style: { display: 'flex', flexWrap: 'wrap', gap: 6 } },
                    btn(busy === x.id ? 'Reading…' : 'Read now', () => read(x), !!busy),
                    x.kind === 'k8s' ? btn('Remove', () => remove(x), !!busy) : null,
                  ),
          ],
        ],
      }),
      muted(
        "At each automatic scan slot (every 15 minutes) or with Read now. GET only, over HTTPS checked with the published CAs or the cluster's own CA. A source that fails never stops the others.",
      ),
    ),
    h(K8sAdd, { call, toast, d, bump }),
    card(
      'Changes between readings',
      h2('Changes between readings'),
      d.changes.length
        ? h(Table, {
            min: 720,
            rows: d.changes,
            cols: [
              ['When', '16%', (x) => when(x.at)],
              ['Source', '16%', (x) => x.source],
              [
                'What changed',
                '68%',
                (x) => [
                  h('span', { key: 't' }, x.policy + ': ' + x.what + ' '),
                  x.level === 'bad' ? chip('bad', 'Open to any address on an admin port') : x.level === 'warn' ? chip('warn', 'Look at it') : null,
                ],
              ],
            ],
          })
        : muted('Nothing changed since the first reading.'),
      muted('Each change is also in Activity: Security rules changed, with the policy and the rule.'),
    ),
  );
}

// ---------- 2.4c: Add a Kubernetes cluster (admins and the Security right), as screen 13 of the sample

function K8sAdd({ call, toast, d, bump }) {
  const [f, setF] = React.useState({ name: '', url: '', caMode: 'own', ca: '', token: '' });
  const [t, setT] = React.useState(null);
  const [err, setErr] = React.useState('');
  const [busy, setBusy] = React.useState('');
  const [open, setOpen] = React.useState(false);
  const up = (o) => {
    setF({ ...f, ...o });
    setT(null);
    setErr('');
  };
  const body = () => ({ name: f.name.trim(), url: f.url.trim(), ca: f.caMode === 'own' ? f.ca : '', token: f.token.trim() });
  const test = async () => {
    setBusy('test');
    setErr('');
    try {
      setT(await call('POST', '/api/security/k8s/test', body()));
    } catch (e) {
      setErr(e.message);
    }
    setBusy('');
  };
  const add = async () => {
    setBusy('add');
    setErr('');
    try {
      const r = await call('POST', '/api/security/k8s', body());
      toast(f.name + ' is read' + ((r.lines || []).length ? ': ' + r.lines.join('; ') : '.'));
      setF({ name: '', url: '', caMode: 'own', ca: '', token: '' });
      setT(null);
      setOpen(false);
      bump();
    } catch (e) {
      setErr(e.message);
    }
    setBusy('');
  };
  const copy = (text) =>
    navigator.clipboard.writeText(text).then(
      () => toast('Copied.'),
      () => toast('The browser did not let IT Factory copy: select it and copy.'),
    );
  const dark = { background: '#0f1720', color: '#dbe7f3', fontFamily: MONO, fontSize: 13, lineHeight: '19px', borderRadius: 12 };
  const input = { minHeight: 46, padding: '0 14px', borderRadius: 12, border: '1px solid #8a94b3', font: 'inherit', boxSizing: 'border-box', width: '100%' };
  const label = (text, el, hint) =>
    h(
      'label',
      { style: { display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 300px', fontWeight: 600 } },
      text,
      el,
      hint ? h('span', { style: { fontSize: 14, color: C.grey, fontWeight: 400 } }, hint) : null,
    );
  const step = (n, title, kid) =>
    h(
      'div',
      { style: { display: 'flex', gap: 14 } },
      h(
        'span',
        { style: { flex: 'none', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: 30, height: 30, borderRadius: 999, background: '#eef2f8', fontWeight: 700 } },
        n,
      ),
      h('div', { style: { flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 8 } }, h('div', { style: { fontWeight: 600, lineHeight: '30px' } }, title), kid),
    );
  const k = d.k8s || { yaml: '', cmd: '' };
  if (!open)
    return card(
      'Add a Kubernetes cluster',
      h('div', { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } }, h2('Kubernetes clusters'), chip('', 'Admins and the Security right')),
      muted('Security reads a cluster with its own read-only ServiceAccount: namespaces, pods, services and NetworkPolicies, GET only. Calico, Cilium and AdminNetworkPolicies are counted.'),
      h(
        'div',
        null,
        btn('Add a Kubernetes cluster', () => setOpen(true)),
      ),
    );
  const res = (text, ok) =>
    h(
      'div',
      { key: text, style: { display: 'flex', gap: 10, fontSize: 15, lineHeight: 1.45 } },
      h('span', { 'aria-hidden': true, style: { color: ok ? '#07452f' : '#9b1219', fontWeight: 700 } }, ok ? '✓' : '✗'),
      h('span', { style: { minWidth: 0, overflowWrap: 'anywhere' } }, text),
    );
  const found = t && t.found ? ['calico', 'cilium', 'anp'].filter((x) => t.found[x]).map((x) => ({ calico: 'Calico', cilium: 'Cilium', anp: 'AdminNetworkPolicy' })[x]) : [];
  return card(
    'Add a Kubernetes cluster',
    h('div', { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } }, h2('Add a Kubernetes cluster'), chip('', 'Admins and the Security right')),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 24 } },
      h(
        'div',
        { style: { flex: '1 1 560px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 18 } },
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
          label('Name', h('input', { type: 'text', value: f.name, placeholder: 'cka-lab', onChange: (e) => up({ name: e.target.value.toLowerCase().slice(0, 42) }), style: input })),
          label(
            'API address',
            h('input', { type: 'text', value: f.url, placeholder: 'https://cka-lab-api.emeagso2026.local:6443', onChange: (e) => up({ url: e.target.value }), style: { ...input, fontFamily: MONO } }),
            'Reached from every IT Factory server',
          ),
        ),
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
          label(
            'Its CA',
            h(
              'select',
              { value: f.caMode, onChange: (e) => up({ caMode: e.target.value }), style: input },
              h('option', { value: 'own' }, 'Its own CA, pasted'),
              h('option', { value: 'published' }, 'A published CA'),
            ),
            f.caMode === 'own' ? 'From its kubeconfig: certificate-authority-data, as received' : 'One of Certificates, published',
          ),
          label(
            'Token',
            h('input', { type: 'password', autoComplete: 'off', value: f.token, onChange: (e) => up({ token: e.target.value }), style: input }),
            'Kept as the vault account k8s-' + (f.name || 'name') + '-read, sealed',
          ),
        ),
        f.caMode === 'own'
          ? label('The CA, pasted', h('textarea', { rows: 3, value: f.ca, onChange: (e) => up({ ca: e.target.value }), style: { ...input, padding: 12, fontFamily: MONO, fontSize: 13 } }))
          : null,
        step(
          1,
          'Apply this YAML on ' + (f.name || 'the cluster') + ', once',
          h(
            'div',
            { style: { display: 'flex', flexDirection: 'column', gap: 8 } },
            h('pre', { tabIndex: 0, 'aria-label': 'The YAML to apply', style: { margin: 0, maxHeight: 320, overflow: 'auto', padding: '14px 16px', ...dark } }, k.yaml),
            h(
              'div',
              { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } },
              btn('Copy the YAML', () => copy(k.yaml)),
              muted('get, list and watch only. No Secrets, ConfigMaps or exec. Nodes, volumes, storage classes and metrics are for the Dependency map.'),
            ),
          ),
        ),
        step(
          2,
          'Copy the token it makes',
          h(
            'div',
            { style: { display: 'flex', alignItems: 'center', gap: 10 } },
            h('code', { style: { flex: 1, minWidth: 0, overflowX: 'auto', whiteSpace: 'nowrap', padding: '10px 14px', ...dark } }, k.cmd),
            btn('Copy', () => copy(k.cmd)),
          ),
        ),
        step(3, 'Paste it in Token, then Test it', null),
      ),
      h(
        'section',
        {
          'aria-label': 'Test it',
          style: {
            flex: '1 1 320px',
            alignSelf: 'flex-start',
            boxSizing: 'border-box',
            display: 'flex',
            flexDirection: 'column',
            gap: 12,
            padding: 18,
            borderRadius: 14,
            background: t && t.ok ? '#effaf4' : '#f6f8fb',
            border: '1px solid ' + (t && t.ok ? '#bfe6d1' : '#d9e0ea'),
          },
        },
        h('div', { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } }, h2('Test it', 19), t ? (t.ok ? chip('ok', 'Read-only: good') : chip('bad', 'Refused')) : null),
        t
          ? [
              res(t.user ? 'Signed in as ' + t.user : 'Signed in', true),
              res('Lists namespaces, pods, services and NetworkPolicies', Object.values(t.lists || {}).every(Boolean)),
              ...(t.problems || []).map((x) => res(x, false)),
              t.ok ? res('Cannot read Secrets or ConfigMaps', true) : null,
              t.ok ? res('Cannot create, change or delete anything', true) : null,
              h('div', { key: 'f', style: { fontSize: 15 } }, found.length ? 'Found ' + found.join(', ') + ': counted, drawn later.' : 'No Calico, Cilium or AdminNetworkPolicy found.'),
              // 2.4d: what the Dependency map shows inside the cluster; it does without any of them
              t.more
                ? h(
                    'div',
                    { key: 'm', style: { fontSize: 15 } },
                    'For the Dependency map: ' +
                      [
                        ['nodes', 'nodes'],
                        ['pvs', 'volumes'],
                        ['classes', 'storage classes'],
                        ['node_metrics', 'CPU and memory (metrics-server)'],
                      ]
                        .map(([k_, n]) => n + (t.more[k_] ? ' read' : ' not read'))
                        .join(', ') +
                      '.',
                  )
                : null,
            ]
          : muted('Asked of the cluster itself (SelfSubjectRulesReview). An account that can do more than read is refused.'),
        err ? h('p', { role: 'alert', style: { margin: 0, color: C.red, fontWeight: 600 } }, err) : null,
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 10 } },
          btn(busy === 'test' ? 'Testing…' : 'Test it', test, !!busy || !f.url || !f.token),
          btn(busy === 'add' ? 'Adding…' : 'Add it', add, !!busy || !(t && t.ok) || !f.name),
          btn('Cancel', () => setOpen(false)),
        ),
      ),
    ),
  );
}

// ---------- the page

export function SecurityView({ call, toast, admin }) {
  const k0 = keep('nav') || {};
  const [tab, setTab] = React.useState(k0.tab || 'map');
  const [hist, setHist] = React.useState({ list: [k0.ref || ''], at: 0 });
  const [pick, setPick] = React.useState(k0.pick || '');
  const [head, setHead] = React.useState(null);
  const [theme, setTheme0] = React.useState(theme0());
  const [rev, setRev] = React.useState(0);
  const [busy, setBusy] = React.useState(false);
  const ref0 = hist.list[hist.at];
  React.useEffect(() => {
    call('GET', '/api/security/protections').then(setHead, () => setHead({ sources: [], full: false }));
  }, [rev]);
  React.useEffect(() => {
    keep('nav', { tab, ref: ref0, pick });
  }, [tab, ref0, pick]);
  const go = (r) => {
    setHist({ list: hist.list.slice(0, hist.at + 1).concat(r), at: hist.at + 1 });
    setTab('map');
  };
  const setTheme = (t) => {
    setTheme0(t);
    try {
      localStorage.setItem('itf-map-theme', t);
    } catch (e) {
      // the choice lasts for this page only
    }
  };
  const openPolicy = (pid) => {
    setPick(pid);
    setTab('prot');
  };
  const readAll = async () => {
    setBusy(true);
    const said = [];
    for (const s of head.sources) {
      try {
        const r = await call('POST', '/api/security/sources/' + s.id + '/read');
        said.push(s.name + (r.ok ? ' read' : ': ' + r.error));
      } catch (e) {
        said.push(s.name + ': ' + e.message);
      }
    }
    setBusy(false);
    toast(said.join('; ') + '.');
    setRev(rev + 1);
  };
  const tabs = [
    ['map', 'Map'],
    ['prot', 'Protections'],
  ].concat(head && head.full ? [['src', 'Sources and changes']] : []);
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 18 } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 12 } },
      h(
        'div',
        { role: 'tablist', 'aria-label': 'Security', style: { display: 'inline-flex', flexWrap: 'wrap', gap: 2, padding: 3, borderRadius: 12, background: C.soft } },
        tabs.map(([k, t]) =>
          h(
            'button',
            {
              key: k,
              type: 'button',
              role: 'tab',
              'aria-selected': tab === k,
              onClick: () => setTab(k),
              style: {
                minHeight: 40,
                padding: '0 16px',
                borderRadius: 10,
                border: 0,
                font: 'inherit',
                fontWeight: tab === k ? 650 : 500,
                background: tab === k ? '#ffffff' : 'transparent',
                color: C.navy,
                boxShadow: tab === k ? '0 1px 3px rgba(16,26,58,0.15)' : 'none',
                cursor: 'pointer',
              },
            },
            t,
          ),
        ),
      ),
      head && head.sources.length
        ? h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } },
            h('span', { style: { fontSize: 14, color: C.grey } }, head.sources.map((s) => s.name + (s.at ? ' read ' + when(s.at).replace(/^Today /, '') : ' not read yet')).join(' · ')),
            head.full ? btn(busy ? 'Reading…' : 'Read now', readAll, busy) : null,
          )
        : null,
    ),
    tab === 'map'
      ? [
          h(MapTab, {
            key: 'map',
            call,
            ref0,
            go,
            back: () => setHist({ ...hist, at: Math.max(0, hist.at - 1) }),
            fwd: () => setHist({ ...hist, at: Math.min(hist.list.length - 1, hist.at + 1) }),
            canBack: hist.at > 0,
            canFwd: hist.at < hist.list.length - 1,
            openPolicy,
            theme,
            setTheme,
            rev,
          }),
          h(Legend, { key: 'legend' }),
          h(
            'p',
            { key: 'note', style: { margin: 0, color: C.grey, maxWidth: '90ch' } },
            'Traffic comes from Flow logs, the last 24 hours, when Prism Central sends its hit logs to IT Factory. Locked boxes belong to other teams: what they are and their team, never their name or address.',
          ),
        ]
      : tab === 'prot'
        ? h(ProtTab, { call, openRef: go, pick, setPick, rev, admin })
        : h(SourcesTab, { call, toast, rev, bump: () => setRev(rev + 1) }),
  );
}
