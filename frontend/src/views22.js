// 2.2, the Dependency map in three views: Where it runs (Prism Centrals, their clusters, the switch fabrics), What it needs (one
// service in the middle, what it needs on the left, what uses it on the right) and VM traffic (the same, from Flow logs, with the
// ports on the arrows). A cluster and a VM each have a page that opens on top of any page: ClusterPage and VmPage, in Over.
import React from 'react';
import { model } from './levels.js';
import { linksOf, impact } from './map.js';
import { dbFacts, dbNames } from './ndb.js';

const h = React.createElement;
const C = {
  navy: '#101a3a',
  blue: '#2346e8',
  line: '#dce1ee',
  pale: '#f3f5fb',
  soft: '#eef1f8',
  grey: '#55607f',
  red: '#9b1219',
  redBg: '#fde8e6',
  amber: '#fff4d6',
  green: '#14532d',
  greenBg: '#dff3e4',
};
const MONO = "'JetBrains Mono', Consolas, monospace";
export const NX = ['AHV cluster', 'Nutanix ESXi cluster', 'Nutanix Hyper-V cluster'];
// what runs things, not a service: a tag on the services, never a box in What it needs
const PHYS = new Set(['Nutanix Central', 'Prism Central', 'vCenter', 'Switch fabric', 'Switch', 'Node', 'CVM', ...NX]);
const nOf = (n, one, many) => n + ' ' + (n === 1 ? one : many);
const nat = (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true });
const size = (b) => {
  if (b === null || b === undefined) return '–';
  const t = b / 1099511627776;
  return t >= 1 ? (Math.round(t * 10) / 10).toLocaleString('en-US') + ' TiB' : Math.round(b / 1073741824).toLocaleString('en-US') + ' GiB';
};
const pct = (u, t) => (u !== null && u !== undefined && t ? Math.round((100 * u) / t) : null);
const num = (n) => Number(n || 0).toLocaleString('en-US');
const when = (iso) => {
  const d = new Date(iso || '');
  return isNaN(d) ? '' : d.toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
};
const appOf = (v) => ((v.cats || []).find((x) => x.startsWith('AppType: ')) || '').slice(9);

// ---------- small parts
const btn = (label, onClick, o = {}) =>
  h(
    'button',
    {
      key: o.key,
      type: 'button',
      onClick,
      'aria-label': o.aria,
      'aria-pressed': o.pressed,
      disabled: o.disabled,
      style: {
        minHeight: o.small ? 38 : 44,
        padding: o.small ? '0 12px' : '0 16px',
        borderRadius: 12,
        border: o.primary ? 0 : '1px solid ' + C.blue,
        background: o.primary ? C.blue : o.pressed ? C.navy : '#ffffff',
        color: o.primary || o.pressed ? '#ffffff' : C.blue,
        fontWeight: 600,
        font: 'inherit',
        cursor: 'pointer',
        ...(o.style || {}),
      },
    },
    label,
  );
const chip = (t, warn, key) =>
  h(
    'span',
    {
      key,
      style: {
        display: 'inline-flex',
        alignItems: 'center',
        minHeight: 26,
        padding: '0 10px',
        borderRadius: 999,
        fontSize: 13,
        fontWeight: 600,
        background: warn ? C.redBg : C.soft,
        color: warn ? C.red : C.navy,
        whiteSpace: 'nowrap',
      },
    },
    t,
  );
const hint = (t, key) => h('span', { key, style: { fontSize: 14, color: C.grey } }, t);
const bar = (p) =>
  h(
    'span',
    { 'aria-hidden': true, style: { display: 'block', height: 6, borderRadius: 3, background: C.soft, overflow: 'hidden' } },
    h('span', { style: { display: 'block', height: '100%', width: Math.min(100, p || 0) + '%', background: p >= 85 ? '#b3161f' : p >= 70 ? '#d97706' : C.blue } }),
  );
const th = (t, key) => h('th', { key, scope: 'col', style: { padding: '8px 10px', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line, textAlign: 'left' } }, t);
const td = (t, key, o = {}) =>
  h('td', { key, style: { padding: '8px 10px', borderBottom: '1px solid ' + C.line, verticalAlign: 'top', fontFamily: o.mono ? MONO : undefined, fontSize: o.mono ? 14 : undefined } }, t);
const table = (label, heads, rows, min = 560) =>
  h(
    'div',
    { style: { overflowX: 'auto' } },
    h(
      'table',
      { 'aria-label': label, style: { width: '100%', minWidth: min, borderCollapse: 'collapse' } },
      h('thead', null, h('tr', null, heads.map(th))),
      h(
        'tbody',
        null,
        rows.map((r, i) =>
          h(
            'tr',
            { key: i },
            r.map((x, k) =>
              k === 0
                ? h('th', { key: k, scope: 'row', style: { padding: '8px 10px', borderBottom: '1px solid ' + C.line, textAlign: 'left', verticalAlign: 'top', fontWeight: 600 } }, x)
                : td(x, k, { mono: false }),
            ),
          ),
        ),
      ),
    ),
  );

// CPU, memory and storage used, from the last reading of its Prism Central
export function capLines(c) {
  const k = (c.meta || {}).cap || {};
  const out = [];
  if (k.cpuPct !== null && k.cpuPct !== undefined) out.push({ k: 'CPU', t: k.cpuPct + ' %', p: k.cpuPct });
  if (k.mem) out.push({ k: 'Memory', t: size(k.memUsed) + ' of ' + size(k.mem), p: pct(k.memUsed, k.mem) });
  if (k.sto) out.push({ k: 'Storage', t: size(k.stoUsed) + ' of ' + size(k.sto), p: pct(k.stoUsed, k.sto) });
  return out;
}
function Cap({ c }) {
  const ls = capLines(c);
  if (!ls.length) return hint('Capacity: not read yet');
  return h(
    'span',
    { style: { display: 'flex', flexDirection: 'column', gap: 6, width: '100%' } },
    ls.map((l) =>
      h(
        'span',
        { key: l.k, style: { display: 'flex', flexDirection: 'column', gap: 2 } },
        h('span', { style: { display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 13 } }, h('span', { style: { color: C.grey } }, l.k), h('span', null, l.t)),
        bar(l.p),
      ),
    ),
  );
}
const versText = (c) =>
  ((c.meta || {}).vers || [])
    .filter((x) => ['AOS', 'AHV', 'ESXi', 'Hyper-V', 'Prism Central'].includes(x.product))
    .map((x) => x.product + ' ' + x.version)
    .join(' · ');
const protOf = (c) => {
  const p = (c.meta || {}).prot || {};
  const read = !!(p.pdsAt || p.ppsAt),
    n = (p.pds || []).length + (p.pps || []).filter((x) => x.vms > 0).length;
  return { read, n, pds: p.pds || [], pps: p.pps || [], at: p.ppsAt || p.pdsAt || '' };
};
const subnetsOn = (subnets, id) => subnets.filter((s) => (s.els || []).includes(id) || (s.ranges || []).some((r) => r.el === id));

// ---------- Where it runs
export function RunView({ list, subnets, openCl, findVm, openVm }) {
  const [fab, setFab] = React.useState('');
  const [q, setQ] = React.useState('');
  const [hits, setHits] = React.useState(null);
  const timer = React.useRef(0);
  const M = model(list),
    cls = M.cls,
    groups = M.pcs
      .map((pc) => ({ pc, cls: cls.filter((c) => M.pcOf(c) === pc) }))
      .concat([{ pc: null, cls: cls.filter((c) => !M.pcOf(c)) }])
      .filter((g) => g.pc || g.cls.length),
    fabs = M.fabrics,
    lit = fab ? new Set(cls.filter((c) => M.fabricsOf(c).some((f) => f.id === fab)).map((c) => c.id)) : null;
  const onQ = (e) => {
    const v = e.target.value;
    setQ(v);
    clearTimeout(timer.current);
    if (!v.trim()) return setHits(null);
    timer.current = setTimeout(async () => setHits(await findVm(v.trim())), 250);
  };
  const card = (c) => {
    const sto = (c.meta || {}).sto || {},
      cap = (c.meta || {}).cap || {},
      pr = protOf(c),
      nets = subnetsOn(subnets, c.id).length,
      fb = M.fabricsOf(c),
      on = lit && lit.has(c.id);
    const chips = [
      cap.vms !== undefined ? chip(nOf(cap.vms, 'VM', 'VMs'), false, 'v') : null,
      sto.containers ? chip(nOf(sto.containers.filter((x) => !x.internal).length, 'container', 'containers'), false, 'c') : null,
      sto.vgn !== undefined ? chip(nOf(sto.vgn, 'volume group', 'volume groups'), false, 'g') : null,
      chip(nOf(nets, 'subnet', 'subnets'), false, 's'),
      pr.read ? (pr.n ? chip(pr.n + ' protection', false, 'p') : chip('Not protected', true, 'p')) : null,
    ].filter(Boolean);
    return h(
      'button',
      {
        key: c.id,
        type: 'button',
        onClick: () => openCl(c.id),
        'aria-haspopup': 'dialog',
        style: {
          all: 'unset',
          boxSizing: 'border-box',
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
          padding: '12px 14px',
          border: on ? '2px solid ' + C.blue : '1px solid #c9d1ea',
          borderRadius: 12,
          background: on ? '#eef3ff' : '#ffffff',
          cursor: 'pointer',
          minWidth: 0,
        },
      },
      h('b', { style: { fontSize: 16 } }, c.name),
      h(
        'span',
        { style: { fontSize: 14, color: C.grey } },
        [cap.nodes ? nOf(cap.nodes, 'node', 'nodes') : M.nodesOf(c).length ? nOf(M.nodesOf(c).length, 'node', 'nodes') : '', versText(c)].filter(Boolean).join(' · ') || c.kind,
      ),
      h(Cap, { c }),
      h('span', { style: { display: 'flex', flexWrap: 'wrap', gap: 6 } }, chips),
      hint(fb.length ? 'Cabled to ' + fb.map((f) => f.name).join(', ') : 'Not cabled to a known switch'),
    );
  };
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 14 } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
      h('label', { htmlFor: 'vm-find', style: { fontWeight: 500 } }, 'Open a VM'),
      h('input', {
        id: 'vm-find',
        type: 'search',
        value: q,
        onChange: onQ,
        placeholder: 'Its name or address',
        autoComplete: 'off',
        style: { flex: '0 1 320px', minHeight: 44, boxSizing: 'border-box', padding: '0 12px', font: 'inherit', border: '1px solid #8a94b3', borderRadius: 12 },
      }),
      hits &&
        h(
          'div',
          { role: 'status', style: { display: 'flex', flexWrap: 'wrap', gap: 6, flexBasis: '100%' } },
          hits.vms.length
            ? hits.vms.map((v) => btn(v.n + ' · ' + (v.ips[0] || v.clName), () => openVm(v.cl, v.id), { small: true, key: v.cl + v.id }))
            : hint('No VM matches, in the clusters read from Prism Central.'),
          hits.more ? hint('and ' + hits.more + ' more: type more of the name') : null,
        ),
    ),
    !cls.length && h('p', { style: { margin: 0 } }, 'No Nutanix cluster yet. Add a Prism Central in Components, then read it: its clusters come with it.'),
    groups.map((g) =>
      h(
        'section',
        {
          key: g.pc ? g.pc.id : '-',
          'aria-label': g.pc ? g.pc.name : 'Without a Prism Central',
          style: { border: '1px solid ' + C.line, borderRadius: 16, padding: 14, display: 'flex', flexDirection: 'column', gap: 12, background: C.pale },
        },
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '4px 12px' } },
          h('b', { style: { fontSize: 17 } }, g.pc ? g.pc.name : 'Without a Prism Central'),
          hint(g.pc ? [(g.pc.meta || {}).region || '', versText(g.pc), (g.pc.ips || [])[0] || (g.pc.fqdns || [])[0] || ''].filter(Boolean).join(' · ') : 'Prism Element alone'),
        ),
        h('div', { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 12 } }, g.cls.length ? g.cls.sort(nat).map(card) : hint('No cluster yet')),
      ),
    ),
    fabs.length > 0 &&
      h(
        'section',
        { 'aria-label': 'Switch fabrics', style: { border: '1px solid ' + C.line, borderRadius: 16, padding: 14, display: 'flex', flexDirection: 'column', gap: 12 } },
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '4px 12px' } },
          h('b', { style: { fontSize: 17 } }, 'Switch fabrics'),
          hint('Click one: the clusters cabled to it light up'),
        ),
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 8 } },
          fabs.map((f) =>
            btn(f.name + ' · ' + nOf(cls.filter((c) => M.fabricsOf(c).some((x) => x.id === f.id)).length, 'cluster', 'clusters'), () => setFab(fab === f.id ? '' : f.id), {
              pressed: fab === f.id,
              key: f.id,
              small: true,
            }),
          ),
        ),
      ),
  );
}

// ---------- the boxes of What it needs and VM traffic: a centre, one or two columns each side, arrows with labels
function Columns({ cols, center, heads, edges, onPick, extra, under }) {
  const CW = 196,
    BH = 86,
    GY = 14,
    used = cols.map((c, i) => [c, i]).filter(([c]) => c.length),
    GX = edges.some((e) => e.label) ? 128 : 76;
  // 2.3a: under the middle box, its network cards or subnets (a dashed box), as drawn in the 2.2 demo
  const UH = under && under.length ? 18 + under.length * 22 : 0;
  const H = Math.max(Math.max(...used.map(([c]) => c.length)) * (BH + GY) - GY + 48, 40 + BH + (UH ? UH + 26 : 0));
  const pos = new Map();
  used.forEach(([c, i], k) => {
    const hh = c.length * (BH + GY) - GY,
      y0 = 40 + (H - 40 - hh) / 2;
    c.forEach((b, j) => pos.set(b.id + '@' + i, { x: 12 + k * (CW + GX), y: y0 + j * (BH + GY), col: i, b }));
  });
  const W = 24 + used.length * CW + (used.length - 1) * GX;
  const at = (id, col) => pos.get(id + '@' + col);
  const lines = [],
    labels = [];
  edges.forEach((e, n) => {
    const a = at(e.a, e.ca),
      b = at(e.b, e.cb);
    if (!a || !b) return;
    const x1 = a.x + CW,
      y1 = a.y + BH / 2,
      x2 = b.x,
      y2 = b.y + BH / 2,
      mx = (x1 + x2) / 2;
    lines.push(
      h('path', {
        key: n,
        d: `M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2 - 6} ${y2}`,
        fill: 'none',
        stroke: '#8a94b3',
        strokeWidth: 1.6,
        strokeDasharray: e.dash ? '6 5' : undefined,
        markerEnd: 'url(#v22arr)',
      }),
    );
    if (e.label)
      labels.push(
        h(
          'span',
          {
            key: n,
            style: {
              position: 'absolute',
              left: mx,
              top: (y1 + y2) / 2,
              transform: 'translate(-50%, -50%)',
              maxWidth: GX - 10,
              padding: '1px 6px',
              borderRadius: 8,
              background: '#ffffff',
              border: '1px solid ' + C.line,
              fontSize: 12,
              lineHeight: '15px',
              textAlign: 'center',
              fontFamily: MONO,
            },
          },
          e.label,
        ),
      );
  });
  const box = ([k, p]) => {
    const b = p.b,
      mid = b.id === center && p.col === 2;
    return h(
      'div',
      {
        key: k,
        style: {
          position: 'absolute',
          left: p.x,
          top: p.y,
          width: CW,
          height: BH,
          boxSizing: 'border-box',
          border: mid ? '2px solid ' + C.blue : '1px solid #c9d1ea',
          borderRadius: 12,
          background: mid ? '#eef3ff' : '#ffffff',
          display: 'flex',
          flexDirection: 'column',
        },
      },
      h(
        'button',
        {
          type: 'button',
          disabled: !b.onClick && (mid || !onPick || b.fixed),
          onClick: () => (b.onClick ? b.onClick() : onPick(b.id)),
          'aria-label': b.aria || b.name + (mid ? '' : ': put it in the middle'),
          'aria-expanded': b.onClick && b.open !== undefined ? b.open : undefined,
          style: { all: 'unset', flex: 1, padding: '8px 10px', display: 'flex', flexDirection: 'column', gap: 2, cursor: b.onClick || !(mid || b.fixed) ? 'pointer' : 'default', minWidth: 0 },
        },
        h('b', { title: b.name, style: { fontSize: 15, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, b.name),
        h('span', { style: { fontSize: 13, color: C.grey, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, b.sub || ''),
        b.tag ? h('span', { style: { fontSize: 12, color: C.blue, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, b.tag) : null,
      ),
      b.more
        ? h(
            'div',
            { style: { position: 'absolute', right: 6, bottom: -14 } },
            btn(b.more.label, b.more.go, { small: true, aria: b.more.aria, style: { minHeight: 28, padding: '0 8px', fontSize: 13 } }),
          )
        : null,
    );
  };
  return h(
    'div',
    { style: { overflowX: 'auto', border: '1px solid ' + C.line, borderRadius: 16, background: C.pale } },
    h(
      'div',
      { style: { position: 'relative', width: W, height: H + 16, margin: '0 auto' } },
      h(
        'svg',
        { width: W, height: H + 16, 'aria-hidden': true, style: { position: 'absolute', left: 0, top: 0 } },
        h(
          'defs',
          null,
          h('marker', { id: 'v22arr', viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: 'auto-start-reverse' }, h('path', { d: 'M0 0L10 5L0 10z', fill: '#8a94b3' })),
        ),
        lines,
      ),
      used.map(([, i], k) =>
        heads[i] ? h('span', { key: 'h' + i, style: { position: 'absolute', left: 12 + k * (CW + GX), top: 10, fontSize: 13, fontWeight: 600, color: C.grey } }, heads[i]) : null,
      ),
      labels,
      [...pos].map(box),
      UH && at(center, 2)
        ? h(
            'div',
            {
              key: 'under',
              style: {
                position: 'absolute',
                left: at(center, 2).x - 34,
                top: at(center, 2).y + BH + 18,
                width: CW + 68,
                boxSizing: 'border-box',
                padding: '6px 10px',
                border: '1px dashed #8a94b3',
                borderRadius: 10,
                background: '#ffffff',
                fontSize: 13,
                lineHeight: '22px',
              },
            },
            under.map((l, k) => h('div', { key: k, style: { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }, title: l.text }, l.node || l.text)),
          )
        : null,
      UH && at(center, 2)
        ? h('span', {
            key: 'tick',
            'aria-hidden': true,
            style: { position: 'absolute', left: at(center, 2).x + CW / 2, top: at(center, 2).y + BH + 2, height: 16, borderLeft: '2px dotted ' + C.blue },
          })
        : null,
      extra,
    ),
  );
}

// ---------- What it needs: the services, not what they run on
export function NeedView({ list, center, setCenter, back, canBack, openCl }) {
  const [open, setOpen] = React.useState({});
  const links = React.useMemo(() => linksOf(list), [list]);
  const by = new Map(list.map((c) => [c.id, c])),
    M = model(list),
    svc = list.filter((c) => !PHYS.has(c.kind) && !(c.part && by.has(c.part))).sort(nat);
  if (!svc.length) return h('p', { style: { margin: 0 } }, 'No service yet: add the applications and services in Components, with what each one needs.');
  const isSvc = (id) => by.has(id) && !PHYS.has(by.get(id).kind) && !(by.get(id).part && by.has(by.get(id).part));
  const cen = center && isSvc(center) ? center : svc.slice().sort((a, b) => links.filter((l) => l.a === b.id || l.b === b.id).length - links.filter((l) => l.a === a.id || l.b === a.id).length)[0].id;
  const needs = (id) => [...new Set(links.filter((l) => l.a === id && !l.all && isSvc(l.b)).map((l) => l.b))],
    users = (id) => [...new Set(links.filter((l) => l.b === id && !l.all && isSvc(l.a)).map((l) => l.a))];
  // where it runs: a tag, never a line
  const onTag = (id) => {
    const runs = links
      .filter((l) => l.a === id && by.has(l.b) && NX.includes(by.get(l.b).kind))
      .map((l) => by.get(l.b))
      .map((cl) => cl.name + (M.pcOf(cl) ? ' · ' + M.pcOf(cl).name : ''));
    return runs.length ? 'on ' + [...new Set(runs)].join(', ') : '';
  };
  const boxOf = (id, side) => {
    const c = by.get(id),
      more = side ? (side === 'l' ? needs(id) : users(id)).filter((x) => x !== cen) : [];
    return {
      id,
      name: c.name,
      sub: c.kind + (c.env ? ' · ' + c.env : ''),
      tag: onTag(id),
      more:
        side && (open[id] || more.length)
          ? open[id]
            ? { label: 'Fold', aria: 'Fold ' + c.name, go: () => setOpen({ ...open, [id]: false }) }
            : { label: '+' + more.length + ' more', aria: c.name + ': ' + more.length + ' more, show them', go: () => setOpen({ ...open, [id]: true }) }
          : null,
    };
  };
  const cols = [[], [], [], [], []],
    edges = [];
  const L = needs(cen),
    R = users(cen);
  cols[1] = L.map((x) => boxOf(x, 'l'));
  cols[3] = R.map((x) => boxOf(x, 'r'));
  cols[2] = [{ ...boxOf(cen), fixed: true }];
  L.forEach((x) => {
    edges.push({ a: x, ca: 1, b: cen, cb: 2 });
    if (open[x])
      needs(x)
        .filter((y) => y !== cen && !L.includes(y))
        .forEach((y) => {
          if (!cols[0].some((b) => b.id === y)) cols[0].push(boxOf(y));
          edges.push({ a: y, ca: 0, b: x, cb: 1 });
        });
  });
  R.forEach((x) => {
    edges.push({ a: cen, ca: 2, b: x, cb: 3 });
    if (open[x])
      users(x)
        .filter((y) => y !== cen && !R.includes(y))
        .forEach((y) => {
          if (!cols[4].some((b) => b.id === y)) cols[4].push(boxOf(y));
          edges.push({ a: x, ca: 3, b: y, cb: 4 });
        });
  });
  // each arrow goes from what is needed to what needs it: dashed when it works with limits without it
  edges.forEach((e) => {
    const l = links.find((k) => k.a === e.b && k.b === e.a);
    e.dash = !!l && l.k === 'limit';
  });
  const imp = impact(links, cen),
    stops = [...imp.stop].filter(isSvc).map((x) => by.get(x).name),
    limits = [...imp.limit].filter(isSvc).map((x) => by.get(x).name),
    shared = list.filter((c) => c.all && c.id !== cen).map((c) => c.name),
    runs = links.filter((l) => l.a === cen && by.has(l.b) && NX.includes(by.get(l.b).kind)).map((l) => by.get(l.b));
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 12 } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
      h('label', { htmlFor: 'need-pick', style: { fontWeight: 500 } }, 'In the middle'),
      h(
        'select',
        {
          id: 'need-pick',
          value: cen,
          onChange: (e) => {
            setOpen({});
            setCenter(e.target.value, cen);
          },
          style: { minHeight: 44, padding: '0 10px', borderRadius: 12, border: '1px solid #8a94b3', font: 'inherit', maxWidth: '100%' },
        },
        svc.map((c) => h('option', { key: c.id, value: c.id }, c.name)),
      ),
      canBack && btn('Back', back, { small: true }),
      hint('A box: put it in the middle. Dashed: works with limits without it.'),
    ),
    h(Columns, {
      cols,
      center: cen,
      heads: { 0: 'They need', 1: 'It needs', 3: 'Used by', 4: 'Those use it' },
      edges,
      onPick: (id) => {
        setOpen({});
        setCenter(id, cen);
      },
    }),
    h(
      'div',
      { role: 'status', style: { display: 'flex', flexDirection: 'column', gap: 6, padding: '12px 14px', borderRadius: 12, background: stops.length ? C.redBg : C.soft } },
      h('b', null, 'If ' + by.get(cen).name + ' stops'),
      h('span', null, stops.length ? 'Stops with it: ' + stops.join(', ') + '.' : 'No other service stops with it.'),
      limits.length ? h('span', null, 'Works with limits: ' + limits.join(', ') + '.') : null,
      runs.length
        ? h(
            'span',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' } },
            hint('It runs on'),
            runs.map((cl) => btn(cl.name, () => openCl(cl.id), { small: true, key: cl.id, aria: 'Open the page of ' + cl.name })),
            hint(': if that stops, it stops too.'),
          )
        : null,
      shared.length ? hint('Like everything, it also uses ' + shared.join(', ') + '.') : null,
    ),
  );
}

// ---------- VM traffic: the groups of Flow logs (an AppType, a component, an address)
export function TalkView({ load, center, setCenter, back, canBack, openVm, openComp }) {
  const [data, setData] = React.useState(null);
  const [open, setOpen] = React.useState(true);
  React.useEffect(() => {
    load().then(setData, (e) => setData({ err: e.message }));
  }, []);
  if (!data) return hint('Reading the traffic of the last 24 hours…');
  if (data.err) return h('p', { role: 'alert', style: { margin: 0 } }, data.err);
  if (!data.flows.length)
    return h(
      'p',
      { style: { margin: 0 } },
      data.on
        ? 'No traffic received in the last 24 hours: check, in each Prism Central, its syslog server and the policy hit logs (Administration, Add-ons, Flow logs).'
        : 'Flow logs are not on yet: an admin turns them on in Administration, Add-ons. VM traffic comes from the hit logs of Flow Network Security that each Prism Central sends.',
    );
  const by = new Map(data.groups.map((g) => [g.id, g])),
    weight = (id) => data.flows.filter((f) => f.f === id || f.t === id).reduce((a, f) => a + f.n, 0),
    cen = center && by.has(center) ? center : data.groups.slice().sort((a, b) => weight(b.id) - weight(a.id))[0].id;
  // 2.3a: as drawn in the 2.2 demo: what each box is, how many VMs, where it runs
  const sub = (g) =>
    g.kind === 'app'
      ? 'AppType: ' + g.name + ' · ' + nOf((g.vms || []).length || g.n, 'VM', 'VMs')
      : g.kind === 'component'
        ? g.what || 'Component'
        : g.kind === 'vm'
          ? 'VM'
          : 'Not a VM or a component known';
  const where = (g) => ((g.cls || []).length ? 'on ' + g.cls.join(', ') + ((g.pcs || []).length ? ' · ' + g.pcs.join(', ') : '') : '');
  const box = (id) => ({ id, name: by.get(id).name, sub: sub(by.get(id)), tag: where(by.get(id)) });
  const ins = data.flows.filter((f) => f.t === cen && f.f !== cen),
    outs = data.flows.filter((f) => f.f === cen && f.t !== cen),
    self = data.flows.find((f) => f.f === cen && f.t === cen),
    ports = (f) => f.p.slice(0, 3).join(', ') + (f.p.length > 3 ? ' +' + (f.p.length - 3) : '');
  const c0 = by.get(cen),
    vms = c0.vms || [],
    mid =
      c0.kind === 'app' && vms.length
        ? {
            ...box(cen),
            tag: open ? 'Click: hide the details' : 'Click: disks, protection',
            onClick: () => setOpen(!open),
            open,
            aria: c0.name + ': ' + (open ? 'hide its VMs' : 'show its VMs, disks and protection'),
          }
        : { ...box(cen), fixed: true };
  const cols = [[], ins.map((f) => box(f.f)), [mid], outs.map((f) => box(f.t)), []];
  // its subnets, under it: each subnet of its VMs with how many VMs have a card there
  const nets = new Map();
  vms.forEach((v) =>
    v.nics.forEach((n) => {
      const k = n.sub + '|' + n.vlan,
        o = nets.get(k) || { sub: n.sub, vlan: n.vlan, vms: new Set() };
      o.vms.add(v.n);
      nets.set(k, o);
    }),
  );
  const under = [...nets.values()].slice(0, 6).map((o) => ({
    text: o.sub + ' · VLAN ' + (o.vlan || '–') + ' · ' + nOf(o.vms.size, 'VM', 'VMs'),
    node: h(React.Fragment, null, h('b', null, o.sub || 'no subnet'), ' · VLAN ' + (o.vlan || '–') + ' · ' + nOf(o.vms.size, 'VM', 'VMs')),
  }));
  const prot = vms.filter((v) => v.prot).length,
    totalDisks = vms.reduce((a, v) => a + v.disks, 0),
    totalCap = vms.reduce((a, v) => a + v.cap, 0);
  const details =
    c0.kind === 'app' && vms.length
      ? card(
          h('b', { style: { fontSize: 16 } }, c0.name),
          h(
            'span',
            { style: { fontSize: 15, color: C.grey } },
            nOf(vms.length, 'VM', 'VMs') + (where(c0) ? ' · ' + where(c0) : '') + ' · ',
            h('b', { style: { color: prot < vms.length ? C.red : C.green } }, prot + ' of ' + vms.length + ' protected'),
          ),
          h(
            'div',
            { style: { overflowX: 'auto' } },
            mini(
              'VMs of ' + c0.name,
              ['VM', { t: 'Disks', r: true }, { t: 'Capacity', r: true }, 'Interface, subnet', 'Protected'],
              vms.map((v) => [
                h('button', { type: 'button', onClick: () => openVm(v.cl, v.id), style: { all: 'unset', cursor: 'pointer', color: C.blue, fontWeight: 600 } }, v.n),
                String(v.disks),
                size(v.cap),
                h(
                  'span',
                  null,
                  v.nics.map((n, k) => h('span', { key: k, style: { display: 'block' } }, n.nic + ' ' + (n.sub || '–'))),
                ),
                v.prot ? 'Yes' : h('b', { style: { color: C.red } }, 'No'),
              ]),
              ['Total', String(totalDisks), size(totalCap), '', ''],
            ),
          ),
          vms.length >= 200 ? hint('The first 200 VMs.') : null,
        )
      : null;
  const edges = ins
    .map((f) => ({ a: f.f, ca: 1, b: cen, cb: 2, label: ports(f), dash: !f.act.includes('ALLOW') && !f.act.includes('ALLOWED') }))
    .concat(outs.map((f) => ({ a: cen, ca: 2, b: f.t, cb: 3, label: ports(f) })));
  const c = c0;
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 12 } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
      h('label', { htmlFor: 'talk-pick', style: { fontWeight: 500 } }, 'In the middle'),
      h(
        'select',
        {
          id: 'talk-pick',
          value: cen,
          onChange: (e) => setCenter(e.target.value, cen),
          style: { minHeight: 44, padding: '0 10px', borderRadius: 12, border: '1px solid #8a94b3', font: 'inherit', maxWidth: '100%' },
        },
        data.groups.map((g) => h('option', { key: g.id, value: g.id }, g.name + (g.kind === 'app' ? ' (AppType)' : ''))),
      ),
      canBack && btn('Back', back, { small: true }),
      c.kind === 'vm' && btn('Open the page of ' + c.name, () => openVm(c.el, c.vm), { small: true }),
      c.kind === 'component' && btn('Open the page of ' + c.name, () => openComp(c.el), { small: true }),
      hint('The last ' + data.hours + ' hours. Ports on the arrows; dashed: dropped.'),
    ),
    h(Columns, { cols, center: cen, heads: { 1: 'Talks to it', 3: 'It talks to' }, edges, onPick: (id) => setCenter(id, cen), under }),
    open ? details : null,
    self ? hint('Between its own VMs: ' + self.p.join(', ') + ', ' + num(self.n) + ' connections.') : null,
    table(
      'Every flow of the last ' + data.hours + ' hours',
      ['From', 'To', 'Ports', 'Connections', 'Action', 'Policies'],
      data.flows
        .filter((f) => f.f === cen || f.t === cen)
        .concat(data.flows.filter((f) => f.f !== cen && f.t !== cen))
        .slice(0, 300)
        .map((f) => [by.get(f.f).name, by.get(f.t).name, h('span', { style: { fontFamily: MONO, fontSize: 14 } }, f.p.join(', ')), num(f.n), f.act.join(', '), f.pol.join(', ') || '–']),
      760,
    ),
    data.flows.length > 300 ? hint('The 300 largest of ' + data.flows.length + ' flows, those of the middle first.') : null,
  );
}

// ---------- the page of a cluster, on top
const TABS = [
  ['ov', 'Overview'],
  ['sto', 'Storage'],
  ['vg', 'Volume groups'],
  ['net', 'Networks'],
  ['pro', 'Protection'],
  ['vm', 'VMs'],
];
function Dialog({ title, sub, onClose, children, label }) {
  const ref = React.useRef(null),
    closeRef = React.useRef(onClose);
  closeRef.current = onClose;
  React.useEffect(() => {
    const prev = document.activeElement;
    if (ref.current) ref.current.focus();
    // Escape closes it wherever the focus is, also when the button pressed last became disabled
    const key = (e) => e.key === 'Escape' && closeRef.current();
    document.addEventListener('keydown', key);
    return () => {
      document.removeEventListener('keydown', key);
      if (prev && prev.focus) prev.focus();
    };
  }, []);
  return h(
    'div',
    {
      onClick: (e) => e.target === e.currentTarget && onClose(),
      style: {
        position: 'fixed',
        inset: 0,
        zIndex: 60,
        display: 'flex',
        alignItems: 'flex-start',
        justifyContent: 'center',
        padding: '3vh 12px',
        overflowY: 'auto',
        background: 'rgba(16,22,46,0.55)',
        fontFamily: "'Onest', 'Segoe UI', sans-serif",
        fontSize: 16,
        lineHeight: 1.45,
      },
    },
    h(
      'div',
      {
        role: 'dialog',
        'aria-modal': true,
        'aria-label': label,
        tabIndex: -1,
        ref,
        style: {
          width: 'min(980px, 100%)',
          boxSizing: 'border-box',
          padding: '22px 24px',
          borderRadius: 20,
          background: '#ffffff',
          color: C.navy,
          display: 'flex',
          flexDirection: 'column',
          gap: 14,
          outline: 'none',
        },
      },
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px 14px' } },
        h('h2', { style: { margin: 0, fontSize: 24, flex: '1 1 260px' } }, title),
        sub ? hint(sub) : null,
        btn('Close', onClose, { small: true }),
      ),
      children,
    ),
  );
}

export function ClusterPage({ c, list, subnets, tab: asked, setTab, close, openVm, loadVms, go, admin, makeComps }) {
  const tab = TABS.some(([k]) => k === asked) ? asked : 'ov'; // 2.5d: Overview, unless a tab was asked; never an empty page
  const [vms, setVms] = React.useState(null);
  const [tick, setTick] = React.useState([]);
  const [busy, setBusy] = React.useState(false);
  const [cat, setCat] = React.useState('');
  const [q, setQ] = React.useState('');
  const [more, setMore] = React.useState(200);
  React.useEffect(() => {
    if (tab === 'vm' && !vms) loadVms(c.id).then(setVms, (e) => setVms({ vms: [], err: e.message }));
  }, [tab]);
  const M = model(list),
    pc = M.pcOf(c),
    meta = c.meta || {},
    sto = meta.sto || {},
    pr = protOf(c),
    links = linksOf(list),
    by = M.by;
  let body = null;
  if (tab === 'ov') {
    const imp = impact(links, c.id),
      mine = new Set(list.filter((x) => x.part === c.id).map((x) => x.id)),
      stops = [...imp.stop].filter((x) => !mine.has(x)).map((x) => by.get(x).name),
      limits = [...imp.limit].filter((x) => !mine.has(x)).map((x) => by.get(x).name);
    const role = (x, re) => Object.entries(x.roles || {}).find(([, r]) => re.test(typeof r === 'string' ? r : (r && r.role) || ''));
    body = h(
      React.Fragment,
      null,
      h(
        'span',
        null,
        [
          pc ? 'Managed by ' + pc.name : 'No Prism Central',
          versText(c),
          M.fabricsOf(c).length
            ? 'cabled to ' +
              M.fabricsOf(c)
                .map((f) => f.name)
                .join(', ')
            : '',
        ]
          .filter(Boolean)
          .join(' · '),
      ),
      h('div', { style: { maxWidth: 420 } }, h(Cap, { c })),
      table(
        'Nodes of ' + c.name,
        ['Node', 'Host', 'CVM', 'IPMI'],
        M.nodesOf(c).map((n) => {
          const cvm = M.cvmsOf(c).find((x) => M.nodeOf(x) === n),
            host = role(n, /host/i),
            ipmi = role(n, /ipmi/i);
          return [
            n.name,
            h('span', { style: { fontFamily: MONO, fontSize: 14 } }, host ? host[0] : (n.ips || [])[0] || '–'),
            cvm ? cvm.name + ' · ' + ((cvm.ips || [])[0] || '') : '–',
            h('span', { style: { fontFamily: MONO, fontSize: 14 } }, ipmi ? ipmi[0] : '–'),
          ];
        }),
      ),
      h(
        'div',
        { role: 'status', style: { display: 'flex', flexDirection: 'column', gap: 4, padding: '12px 14px', borderRadius: 12, background: stops.length ? C.redBg : C.soft } },
        h('b', null, 'If ' + c.name + ' stops'),
        h('span', null, stops.length ? 'Stops: ' + stops.join(', ') + '.' : 'Nothing on the map stops with it.'),
        limits.length ? h('span', null, 'Works with limits (also elsewhere): ' + limits.join(', ') + '.') : null,
      ),
    );
  }
  if (tab === 'sto') {
    const cs = (sto.containers || []).filter((x) => !x.internal);
    body = cs.length
      ? h(
          React.Fragment,
          null,
          table(
            'Storage containers of ' + c.name,
            ['Storage container', 'RF', 'Used', 'Compression', 'Deduplication', 'Erasure coding'],
            cs.map((x) => [
              x.name,
              x.rf || '–',
              h(
                'span',
                { style: { display: 'flex', flexDirection: 'column', gap: 4, minWidth: 160 } },
                x.max ? size(x.used) + ' of ' + size(x.max) : size(x.used),
                x.max ? bar(pct(x.used, x.max)) : null,
              ),
              x.comp ? 'On' : 'Off',
              x.dedup && x.dedup !== 'NONE' ? x.dedup : 'Off',
              x.ec && x.ec !== 'OFF' ? x.ec : 'Off',
            ]),
          ),
          hint('Read from ' + (pc ? pc.name : 'its Prism') + (sto.at ? ' on ' + when(sto.at) : '') + '. Its internal containers are not listed.'),
        )
      : hint(sto.at ? 'No storage container besides its internal ones.' : 'Not read yet: read its Prism Central (Components, its page).');
  }
  if (tab === 'vg') {
    const gs = sto.vgs || [];
    body = gs.length
      ? h(
          React.Fragment,
          null,
          table(
            'Volume groups of ' + c.name,
            ['Volume group', 'Size', 'Disks', 'Shared'],
            gs.map((x) => [x.name, size(x.size), x.disks === null || x.disks === undefined ? '–' : x.disks, x.share === 'SHARED' ? 'Yes' : 'No']),
          ),
          sto.vgn > gs.length ? hint(gs.length + ' of ' + sto.vgn + ' volume groups listed.') : null,
        )
      : hint(sto.at ? 'No volume group on this cluster.' : 'Not read yet: read its Prism Central (Components, its page).');
  }
  if (tab === 'net') {
    const ns = subnetsOn(subnets, c.id);
    body = ns.length
      ? table(
          'Subnets of ' + c.name,
          ['Subnet', 'VLAN', 'Network', 'AHV IPAM pool'],
          ns.map((s) => {
            const alias = (s.aliases || []).find((a) => a.el === c.id || a.cl === c.id),
              pools = (s.ranges || []).filter((r) => r.type === 'ipam' && r.el === c.id);
            return [
              h(
                'span',
                null,
                h('button', { type: 'button', onClick: () => go.subnet(s.id), style: { all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline', fontWeight: 600 } }, s.name),
                alias ? hint(' · on ' + c.name + ': ' + alias.name) : null,
              ),
              s.vlan || '–',
              h('span', { style: { fontFamily: MONO, fontSize: 14 } }, s.cidr),
              pools.length ? pools.map((r) => r.from + ' – ' + r.to).join(', ') : 'None: static addresses',
            ];
          }),
        )
      : hint('No subnet of Network is on this cluster yet.');
  }
  if (tab === 'pro') {
    body = !pr.read
      ? hint('Not read yet: read its Prism Central (Components, its page). Its protection domains are read through Prism Central.')
      : !pr.pds.length && !pr.pps.length
        ? h(
            'p',
            { role: 'status', style: { margin: 0, padding: '12px 14px', borderRadius: 12, background: C.redBg, color: C.red, fontWeight: 600 } },
            'Nothing on ' + c.name + ' is protected: no protection domain, no protection policy.',
          )
        : h(
            React.Fragment,
            null,
            pr.pds.length
              ? h(
                  React.Fragment,
                  null,
                  h('h3', { style: { margin: 0, fontSize: 16 } }, 'Protection domains, of Prism Element'),
                  table(
                    'Protection domains',
                    ['Name', 'VMs', 'Schedule', 'Replicated to', 'State'],
                    pr.pds.map((d) => [
                      d.name,
                      d.vms.length ? nOf(d.vms.length, 'VM', 'VMs') : 'None',
                      d.every || 'No schedule',
                      d.to.join(', ') || 'Nowhere: local snapshots only',
                      d.on ? 'Active' : 'Inactive',
                    ]),
                  ),
                )
              : null,
            pr.pps.length
              ? h(
                  React.Fragment,
                  null,
                  h('h3', { style: { margin: 0, fontSize: 16 } }, 'Protection policies, of Prism Central, by category'),
                  table(
                    'Protection policies',
                    ['Name', 'Categories', 'RPO', 'Its VMs here', 'Replicated to'],
                    pr.pps.map((p) => [
                      p.name,
                      p.cats.join(', ') || '–',
                      p.rpo === null || p.rpo === undefined ? '–' : p.rpo === 0 ? 'Synchronous' : p.rpo >= 3600 ? p.rpo / 3600 + ' h' : Math.round(p.rpo / 60) + ' min',
                      String(p.vms),
                      p.to.join(', ') || '–',
                    ]),
                  ),
                )
              : null,
            hint('Read ' + when(pr.at) + '.'),
          );
  }
  if (tab === 'vm') {
    if (!vms) body = hint('Reading…');
    else if (vms.err) body = h('p', { role: 'alert', style: { margin: 0 } }, vms.err);
    else if (!vms.vms.length) body = hint(vms.at ? 'No VM on this cluster.' : 'Not read yet: read its Prism Central (Components, its page).');
    else {
      const groups = new Map();
      vms.vms.forEach((v) => {
        const k = appOf(v) || 'No AppType';
        groups.set(k, (groups.get(k) || []).concat(v));
      });
      const want = q.trim().toLowerCase(),
        shown = vms.vms.filter((v) => (!cat || (appOf(v) || 'No AppType') === cat) && (!want || [v.n, ...(v.ips || []), v.o || ''].join(' ').toLowerCase().includes(want)));
      body = h(
        React.Fragment,
        null,
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 6 } },
          btn('All · ' + vms.vms.length, () => setCat(''), { small: true, pressed: !cat }),
          [...groups.entries()].sort((a, b) => b[1].length - a[1].length).map(([k, xs]) => btn(k + ' · ' + xs.length, () => setCat(cat === k ? '' : k), { small: true, pressed: cat === k, key: k })),
        ),
        hint('By AppType, a category of Prism Central.'),
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
          h('label', { htmlFor: 'cl-vq', style: { fontWeight: 500 } }, 'Find a VM'),
          h('input', {
            id: 'cl-vq',
            type: 'search',
            value: q,
            onChange: (e) => setQ(e.target.value),
            placeholder: 'A name, an address or an owner',
            style: { flex: '0 1 320px', minHeight: 44, boxSizing: 'border-box', padding: '0 12px', font: 'inherit', border: '1px solid #8a94b3', borderRadius: 12 },
          }),
          h('span', { role: 'status', style: { fontSize: 14, color: C.grey } }, nOf(shown.length, 'VM', 'VMs')),
        ),
        // 2.2: an admin makes the VMs ticked components; one already a component opens its page
        admin &&
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
            btn(
              tick.length ? 'Make the ' + nOf(tick.length, 'VM', 'VMs') + ' ticked components' : 'Tick VMs to make them components',
              async () => {
                setBusy(true);
                const ok = await makeComps(c.id, tick);
                setBusy(false);
                if (ok) setTick([]);
              },
              { small: true, primary: tick.length > 0, disabled: !tick.length || busy },
            ),
            hint('A component of type VM, needing ' + c.name + ', on the map and in What it needs. Its addresses follow the VM.'),
          ),
        table(
          'VMs of ' + c.name,
          (admin ? ['Component'] : []).concat(['VM', 'Address', 'Power', 'vCPU', 'Memory', 'Owner']),
          shown.slice(0, more).map((v) => {
            const id = v.id || v.n,
              made = list.find((x) => x.kind === 'VM' && ((x.meta || {}).vm || {}).id === id);
            const pick = made
              ? h(
                  'button',
                  {
                    type: 'button',
                    onClick: () => go.page(made.id),
                    'aria-label': 'Open the component ' + made.name,
                    style: { all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline', fontSize: 14 },
                  },
                  'Its page',
                )
              : h('input', {
                  type: 'checkbox',
                  'aria-label': 'Make ' + v.n + ' a component',
                  checked: tick.includes(id),
                  onChange: (e) => setTick(e.target.checked ? tick.concat(id) : tick.filter((x) => x !== id)),
                  style: { width: 20, height: 20, accentColor: C.blue },
                });
            return (admin ? [pick] : []).concat([
              h('button', { type: 'button', onClick: () => openVm(c.id, id), style: { all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline', fontWeight: 600 } }, v.n),
              h('span', { style: { fontFamily: MONO, fontSize: 14 } }, (v.ips || []).slice(0, 2).join(', ') || '–'),
              v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p || '–',
              String(v.cpu || '–'),
              size(v.mem),
              v.o || '–',
            ]);
          }),
          720,
        ),
        shown.length > more ? btn('Show 200 more', () => setMore(more + 200), { small: true }) : null,
        hint('Read from ' + (vms.pc || 'its Prism Central') + (vms.at ? ' on ' + when(vms.at) : '') + '.'),
      );
    }
  }
  return h(
    Dialog,
    { title: c.name, sub: [c.kind, ((meta.cap || {}).nodes || M.nodesOf(c).length) + ' nodes'].join(' · '), onClose: close, label: 'Cluster ' + c.name },
    h(
      'div',
      { role: 'tablist', 'aria-label': 'About ' + c.name, style: { display: 'inline-flex', flexWrap: 'wrap', gap: 4, padding: 4, borderRadius: 12, background: C.soft, alignSelf: 'flex-start' } },
      TABS.map(([k, t]) =>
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
              padding: '0 14px',
              border: 0,
              borderRadius: 9,
              background: tab === k ? '#ffffff' : 'transparent',
              fontWeight: tab === k ? 650 : 500,
              font: 'inherit',
              cursor: 'pointer',
              color: C.navy,
            },
          },
          t,
        ),
      ),
    ),
    h('div', { role: 'tabpanel', style: { display: 'flex', flexDirection: 'column', gap: 10, minHeight: 200 } }, body),
    h('div', { style: { display: 'flex', flexWrap: 'wrap', gap: 10 } }, go.page ? btn('Open its component page', () => go.page(c.id), { small: true }) : null),
  );
}

// ---------- the page of a VM, on top
// 2.3a: the small tables of the card under a VM or a service, as drawn in the 2.2 demo
const mini = (label, heads, rows, foot) =>
  h(
    'table',
    { 'aria-label': label, style: { borderCollapse: 'collapse', fontSize: 14, minWidth: 0 } },
    h(
      'thead',
      null,
      h(
        'tr',
        null,
        heads.map((x, k) =>
          h('th', { key: k, scope: 'col', style: { padding: '4px 10px 4px 0', fontWeight: 500, color: C.grey, textAlign: x.r ? 'right' : 'left', borderBottom: '1px solid ' + C.line } }, x.t || x),
        ),
      ),
    ),
    h(
      'tbody',
      null,
      rows.concat(foot ? [foot] : []).map((r, i) =>
        h(
          'tr',
          { key: i },
          r.map((x, k) =>
            h(
              k ? 'td' : 'th',
              {
                key: k,
                scope: k ? undefined : 'row',
                style: {
                  padding: '6px 10px 6px 0',
                  textAlign: heads[k].r ? 'right' : 'left',
                  fontWeight: k && !(foot && i === rows.length) ? 400 : 600,
                  borderBottom: '1px solid ' + C.line,
                  verticalAlign: 'top',
                  fontFamily: heads[k].mono ? MONO : undefined,
                },
              },
              x,
            ),
          ),
        ),
      ),
    ),
  );
const card = (...kids) =>
  h(
    'div',
    {
      style: {
        border: '1px solid ' + C.line,
        borderRadius: 16,
        boxShadow: '0 6px 24px rgba(16,26,58,.12)',
        padding: '14px 16px',
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
        background: '#ffffff',
        maxWidth: 760,
      },
    },
    ...kids,
  );
const perDay = (n, hours) => num(Math.round((n * 24) / (hours || 24))) + ' a day';
// the peers of a VM, one box per application: "web-01, web-02, web-03 and 4 more"
function peers(fs, hours) {
  const m = new Map();
  fs.forEach((f) => {
    const k = f.kind === 'vm' && f.app ? 'app:' + f.app : f.name || f.ip,
      o = m.get(k) || { id: k, names: [], sub: f.kind === 'vm' ? f.app || 'VM' : f.kind === 'component' ? f.app || 'Component' : 'An address', ports: [], n: 0, drop: true, f };
    const nm = f.name || f.ip;
    if (!o.names.includes(nm)) o.names.push(nm);
    if (!o.ports.includes(f.p)) o.ports.push(f.p);
    o.n += f.n;
    o.drop = o.drop && !/ALLOW/.test(f.act);
    m.set(k, o);
  });
  return [...m.values()].map((o) => ({ ...o, name: o.names.slice(0, 3).join(', ') + (o.names.length > 3 ? ' and ' + (o.names.length - 3) + ' more' : ''), tag: perDay(o.n, hours) }));
}

export function VmPage({ cl, id, close, back, backLabel, load, go }) {
  const [d, setD] = React.useState(null);
  const [open, setOpen] = React.useState(true);
  React.useEffect(() => {
    load(cl, id).then(setD, (e) => setD({ err: e.message }));
  }, [cl, id]);
  if (!d) return h(Dialog, { title: 'VM', onClose: close, label: 'VM' }, hint('Reading…'));
  if (d.err) return h(Dialog, { title: 'VM', onClose: close, label: 'VM' }, h('p', { role: 'alert', style: { margin: 0 } }, d.err), back ? btn(backLabel, back, { small: true }) : null);
  const v = d.vm,
    L = peers(
      d.flows.filter((f) => f.dir === 'in'),
      d.hours,
    ),
    R = peers(
      d.flows.filter((f) => f.dir === 'out'),
      d.hours,
    );
  const me = {
    id: '__vm',
    name: v.n,
    sub: appOf(v) ? 'AppType: ' + appOf(v) : 'No AppType',
    tag: open ? 'Click: hide the details' : 'Click: disks, protection',
    onClick: () => setOpen(!open),
    open,
    aria: v.n + ': ' + (open ? 'hide its disks and protection' : 'show its disks and protection'),
  };
  const edges = L.map((x) => ({ a: x.id, ca: 1, b: '__vm', cb: 2, label: x.ports.slice(0, 3).join(', '), dash: x.drop })).concat(
    R.map((x) => ({ a: '__vm', ca: 2, b: x.id, cb: 3, label: x.ports.slice(0, 3).join(', '), dash: x.drop })),
  );
  const disks = (v.d || []).filter((x) => !x[3]),
    ctrs = [...new Set(disks.map((x) => x[2]).filter(Boolean))],
    total = disks.reduce((a, x) => a + (+x[1] || 0), 0);
  const nicLine = (s) => ({
    text: [s.nic, s.as || (s.subnet && s.subnet.name) || '', s.vlan ? 'VLAN ' + s.vlan : '', s.ip || ''].filter(Boolean).join(' · '),
    node: h(React.Fragment, null, s.nic + ' · ', h('b', null, s.as || (s.subnet && s.subnet.name) || 'no subnet'), (s.vlan ? ' · VLAN ' + s.vlan : '') + (s.ip ? ' · ' + s.ip : '')),
  });
  const subLink = (s) =>
    s.subnet
      ? h('button', { type: 'button', onClick: () => go.subnet(s.subnet.id), style: { all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline' } }, s.as || s.subnet.name)
      : s.as || '–';
  const prot = !d.protRead
    ? hint('Not read yet: read its Prism Central.')
    : d.prot.length
      ? h('span', null, d.prot.map((p) => p.kind + ' ' + p.name + (p.how ? ': ' + p.how : '')).join('; '))
      : h('span', { style: { color: C.red, fontWeight: 600 } }, 'Not protected: no protection domain or policy covers it.');
  const details = card(
    h('b', { style: { fontSize: 16 } }, v.n),
    hint([v.cpu ? v.cpu + ' vCPU' : '', v.mem ? size(v.mem) + ' memory' : '', v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p, v.host ? 'on ' + v.host : ''].filter(Boolean).join(' · ')),
    v.os ? hint('System: ' + v.os.replace(/^(windows|linux):\d*:/i, '') + ' (' + (v.osby === 'declared' ? 'declared in vCenter, VMware Tools do not say' : v.osby) + ')') : null,
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: '10px 24px', alignItems: 'flex-start' } },
      disks.length
        ? mini(
            'Disks of ' + v.n,
            ['Disk', { t: 'Capacity', r: true }],
            disks.map((x) => [x[0], size(x[1])]),
            disks.length > 0 ? ['Total', size(total)] : null,
          )
        : hint('No disk read.'),
      d.subnets.length
        ? mini(
            'Network cards of ' + v.n,
            ['Interface', 'Subnet', 'VLAN', { t: 'Address', mono: true }],
            d.subnets.map((s) => [s.nic, subLink(s), s.vlan || '–', s.ip || 'none seen']),
          )
        : hint('No network card read.'),
    ),
    ctrs.length ? h('span', { style: { fontSize: 15 } }, 'Disks in ' + ctrs.join(', ')) : null,
    (d.dbservers || []).length // 2.5d: what NDB runs on it, with every name
      ? h(
          'div',
          { role: 'group', 'aria-label': 'Databases of ' + v.n, style: { display: 'flex', flexDirection: 'column', gap: 6, fontSize: 15 } },
          d.dbservers.map((x) =>
            h(
              'span',
              { key: x.ndbId + x.name },
              h('span', { style: { color: C.grey } }, 'NDB '),
              h('b', { style: { fontWeight: 600 } }, x.ndb),
              ': DB server ' + x.name + (x.status ? ', ' + x.status : ''),
              h('span', { style: { color: C.grey } }, ' (found by ' + x.how + ')'),
            ),
          ),
          d.databases.length
            ? mini(
                'Databases of ' + v.n,
                ['Database', 'Other names', 'State'],
                d.databases.map((x) => [h('b', { style: { fontWeight: 600 } }, x.name), dbNames(x) || '–', dbFacts(x)]),
              )
            : hint('No database on it yet.'),
        )
      : null,
    (d.vgs || []).length
      ? h(
          'span',
          { style: { fontSize: 15 } },
          h('span', { style: { color: C.grey } }, 'Volume groups '),
          d.vgs.map((g) => g.name + (g.size ? ' (' + size(g.size) + ', ' + nOf(g.disks, 'disk', 'disks') + ')' : '')).join('; '),
        )
      : null,
    h('div', { style: { display: 'flex', gap: 12, fontSize: 15 } }, h('span', { style: { color: C.grey, flex: 'none' } }, 'Protection'), prot),
  );
  return h(
    Dialog,
    {
      title: v.n,
      sub: [v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p, v.o ? 'owner ' + v.o : '', v.pj && v.pj !== '_internal' ? 'project ' + v.pj : ''].filter(Boolean).join(' · '),
      onClose: close,
      label: 'VM ' + v.n,
    },
    (v.cats || []).length || (v.ost || []).length
      ? h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 6 } },
          (v.ost || []).map((x) => chip(x, false, 'System, as ' + (v.osby === 'declared' ? 'declared in vCenter' : v.osby + ' says') + ': ' + v.os)), // 2.5d: given by the reading
          (v.cats || []).map((x) => chip(x, false, x)),
        )
      : hint('No category.'),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 } },
      chip(d.pc ? 'Prism Central ' + d.pc.name : 'No Prism Central'),
      h('span', { 'aria-hidden': true }, '›'),
      btn('Cluster ' + d.cluster.name, () => go.cluster(d.cluster.id), { small: true, aria: 'Open the page of the cluster ' + d.cluster.name }),
      h('span', { 'aria-hidden': true }, '›'),
      chip(v.host ? 'Host ' + v.host : 'Host not read'),
      ctrs.length ? h('span', { 'aria-hidden': true }, '›') : null,
      ctrs.length ? chip('Storage ' + ctrs.join(', ')) : null,
    ),
    h(
      'section',
      { style: { display: 'flex', flexDirection: 'column', gap: 10 } },
      h('h3', { style: { margin: 0, fontSize: 17 } }, 'Its traffic, the last ' + d.hours + ' hours'),
      h(Columns, { cols: [[], L, [me], R, []], center: '__vm', heads: { 1: 'Sends to it', 3: 'It sends to' }, edges, onPick: null, under: d.subnets.map(nicLine) }),
      open ? details : null,
      d.flows.length ? null : hint(d.flowsOn ? 'No traffic seen in the last ' + d.hours + ' hours.' : 'Flow logs are not on: a maintenance admin turns them on in Maintenance, Add-ons.'),
      d.flows.length
        ? table(
            'Traffic of ' + v.n,
            ['With', 'Way', 'Port', 'Connections', 'Action', 'Policy'],
            d.flows.map((f) => [
              f.vm
                ? h('button', { type: 'button', onClick: () => go.vm(f.cl, f.vm), style: { all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline', fontWeight: 600 } }, f.name)
                : f.name || f.ip,
              f.dir === 'in' ? 'To it' : 'From it',
              h('span', { style: { fontFamily: MONO, fontSize: 14 } }, f.p),
              num(f.n),
              f.act,
              f.pol || '–',
            ]),
            700,
          )
        : null,
    ),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 10 } },
      back ? btn(backLabel, back, { small: true }) : null,
      d.pc && go.prism(d.pc.id) ? btn('Open in Prism Central', () => window.open(go.prism(d.pc.id), '_blank', 'noopener'), { small: true }) : null,
      hint('Read from ' + (d.pc ? d.pc.name : 'its Prism') + (d.at ? ' on ' + when(d.at) : '') + '.'),
    ),
  );
}
