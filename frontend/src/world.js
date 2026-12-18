// 2.3c, the map of the whole company (Jerem, 16 December 18:45 to 19:58; built in 2.3c, 17 December 08:12): World › Region › Site
// › Rack › Focus, Who can talk, Go to (Ctrl K), Group by, Only what needs me, depth 1 or 2, Dark / Day. Every answer comes from
// /api/map, already cut by the server for the person: a box of another team arrives locked (what it is, its port, its team).
// The look follows the samples of 16 December (handover folder demo-map): colour only for health and alerts, line styles for
// the kinds of lines, two lines for a redundant pair and an amber mark on a single path.
import React from 'react';
import { CloudsOnSite } from './clouds.js';
import { K8sLevel, K8sOnSite } from './k8smap.js';
import { dbFacts, dbNames } from './ndb.js';
import { AppFocus, AppsLevel, Built, ManagedBy } from './worldapps.js';

const h = React.createElement;
const MONO = "'JetBrains Mono', Consolas, monospace";
// The colours, dark and day: tools/worldvars.json (checked for 4.5:1 text and 3:1 marks on their own surfaces, as in the samples).
// The look is in app.css (.wm, from tools/worldcss.mjs): the pages allow no inline style element (style-src 'self').
const ICON = {
  alien:
    '<path d="M12 3c5 0 8 3.2 8 7.4 0 5-4.8 10.6-8 10.6S4 15.4 4 10.4C4 6.2 7 3 12 3z"/><path d="M7.2 10.5c2 .1 3.3 1.2 3.6 3.2-2-.1-3.3-1.2-3.6-3.2zM16.8 10.5c-2 .1-3.3 1.2-3.6 3.2 2-.1 3.3-1.2 3.6-3.2z"/><path d="M11 17.5h2"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  dc: '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 11h8M8 15h8"/>',
  cloud: '<path d="M7 18h10a4 4 0 0 0 .6-7.96A6 6 0 0 0 6.2 9.2 4.5 4.5 0 0 0 7 18z"/>',
  edge: '<path d="M4 20V10l8-6 8 6v10z"/><path d="M10 20v-5h4v5"/>',
  rack: '<rect x="6" y="2" width="12" height="20" rx="1.5"/><path d="M9 6h6M9 10h6M9 14h6"/>',
  switch: '<rect x="2" y="7" width="20" height="10" rx="2"/><path d="M6 12h.01M9 12h.01M12 12h.01M15 12h.01"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="1.5"/><rect x="3" y="13" width="18" height="7" rx="1.5"/><path d="M7 7.5h.01M7 16.5h.01"/>',
  fw: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
  lb: '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="19" r="2.5"/><circle cx="19" cy="19" r="2.5"/><path d="M12 7.5v4M12 11.5l-6 5M12 11.5l6 5"/>',
  vm: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  disk: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/>',
  group:
    '<rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="8" rx="1.5"/><rect x="3" y="13" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  app: '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M3 9h18M9 21V9"/>',
  net: '<circle cx="12" cy="12" r="3"/><circle cx="4" cy="5" r="2"/><circle cx="20" cy="5" r="2"/><circle cx="4" cy="19" r="2"/><circle cx="20" cy="19" r="2"/><path d="M6 6.5l4 3.5M18 6.5l-4 3.5M6 17.5l4-3.5M18 17.5l-4-3.5"/>',
  back: '<path d="M15 6l-6 6 6 6"/>',
  fwd: '<path d="M9 6l6 6-6 6"/>',
  warn: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/>',
  addr: '<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>',
  // 2.5e: a database, NDB that deploys them, and the wheel of Kubernetes
  db: '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  ndb: '<ellipse cx="11" cy="6" rx="7" ry="2.8"/><path d="M4 6v9c0 1.5 3 2.8 7 2.8M18 6v4"/><circle cx="17.5" cy="16.5" r="3.6"/><path d="M17.5 14.8v1.9l1.3.8"/>',
  wheel: '<path d="M12 2.8l7.8 3.8 1.9 8.4-5.4 6.2H7.7L2.3 15l1.9-8.4z"/><circle cx="12" cy="12.4" r="2.4"/><path d="M12 6.6V10M12 14.8v3.4M6.6 10.6l3.2 1.1M17.4 10.6l-3.2 1.1"/>',
  mgmt: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
};
const icon = (n, size = 18) =>
  h('svg', {
    'aria-hidden': true,
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    style: { flex: 'none', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' },
    dangerouslySetInnerHTML: { __html: ICON[n] || ICON.app },
  });
export const iconOf = (b) => {
  if (b.group) return 'group';
  if (b.alien) return 'alien';
  const k = (b.kind || '').toLowerCase();
  if (b.kind === 'VM') return 'vm';
  if (b.kind === 'Address') return 'addr';
  if (/firewall|gateway|router/.test(k)) return 'fw';
  if (/load balancer/.test(k)) return 'lb';
  if (/switch|network/.test(k)) return 'switch';
  if (k === 'database service') return 'ndb';
  if (/oracle|sql|postgres|mariadb|mongo|^database$|^clone$/.test(k)) return 'db';
  if (/kubernetes|^namespace$/.test(k)) return 'wheel';
  if (/storage|backup|array|nas|object/.test(k)) return 'disk';
  if (/prism central|nutanix central|vcenter/.test(k)) return 'mgmt';
  if (/cluster|node|host|server|cvm/.test(k)) return 'server';
  if (k === 'region') return 'globe';
  if (k === 'site') return b.type === 'Cloud' ? 'cloud' : b.type === 'Edge' || b.type === 'Office' ? 'edge' : 'dc';
  if (k === 'rack') return 'rack';
  return 'app';
};
const HEALTH = { ok: 'var(--m-ok)', warn: 'var(--m-warn)', bad: 'var(--m-bad)' };
const nOf = (n, one, many) => (n || 0) + ' ' + (n === 1 ? one : many);
const size = (b) => {
  if (b === null || b === undefined) return '–';
  const t = b / 1099511627776;
  return t >= 1 ? (Math.round(t * 10) / 10).toLocaleString('en-US') + ' TiB' : Math.round(b / 1073741824).toLocaleString('en-US') + ' GiB';
};
const bw = (m) => (!m ? '' : m >= 1000 ? (m / 1000).toLocaleString('en-US') + ' Gbit/s' : m + ' Mbit/s');
const ago = (iso) => {
  const t = Date.parse(iso || '');
  if (isNaN(t)) return '';
  const m = Math.round((Date.now() - t) / 60000);
  return m < 60 ? m + ' min ago' : m < 2880 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' days ago';
};
const bar = (p) =>
  p === null || p === undefined
    ? null
    : h(
        'span',
        { className: 'wm-bar', role: 'img', 'aria-label': p + '% used' },
        h('span', { style: { width: Math.min(100, p) + '%', background: p >= 95 ? HEALTH.bad : p >= 85 ? HEALTH.warn : HEALTH.ok } }),
      );
const dot = (hl) => (hl && hl !== 'ok' ? h('span', { className: 'wm-dotk', style: { background: HEALTH[hl] }, 'aria-label': hl === 'bad' ? 'Problem' : 'Needs a look' }) : null);
const theme0 = () => {
  try {
    return localStorage.getItem('itf-map-theme') === 'day' ? 'day' : 'dark';
  } catch (e) {
    return 'dark';
  }
};

// what a box says under its name
function sub(b) {
  if (b.locked) return [b.team === 'shared service' ? 'Shared service' : 'Team: ' + b.team, (b.ports || [b.port]).filter(Boolean).join(', ')].filter(Boolean).join(' · ');
  if (b.group) return (b.members.every((x) => x.kind === 'VM') ? nOf(b.members.length, 'VM', 'VMs') : nOf(b.members.length, 'item', 'items')) + (b.worst !== 'ok' ? ' · needs a look' : '');
  if (b.kind === 'VM')
    // 2.5d: on the right of its cluster, its system in place of the name of the cluster; a VM that is off says it
    return ['VM', b.app && 'AppType ' + b.app, b.on ? 'on ' + b.on : (b.os || []).slice(-1)[0], b.power === 'OFF' && 'off', (b.ports || []).join(', ')].filter(Boolean).join(' · ');
  if (b.kind === 'Address') return ['Not known to IT Factory', (b.ports || []).join(', ')].filter(Boolean).join(' · ');
  const bits = [b.kind];
  if (b.clusters !== undefined && b.kind !== 'site') bits.push(b.clusters ? nOf(b.clusters, 'cluster', 'clusters') : 'no cluster here'); // 2.5d: what it manages
  if (b.at) bits.push('in ' + b.at);
  if (b.vms !== undefined) bits.push(nOf(b.vms, 'VM', 'VMs'));
  if (b.parts) bits.push(nOf(b.parts, 'part', 'parts'));
  if (b.ports && b.ports.length) bits.push(b.ports.join(', '));
  else if (b.port) bits.push(b.port);
  return bits.join(' · ');
}

// say: the words under its name, in place of the usual ones
export function Box({ b, open, sel, dim, wire, wireColor, wireDash, say }) {
  const can = !b.locked && (b.ref || b.group);
  return h(
    'button',
    {
      type: 'button',
      'data-wire': wire,
      'data-wire-color': wireColor,
      'data-wire-dash': wireDash,
      className: 'wm-box' + (b.locked ? ' locked' : '') + (b.group ? ' group' : '') + (sel ? ' sel' : '') + (dim ? ' dim' : ''),
      onClick: can ? open : undefined,
      'aria-disabled': can ? undefined : true,
      'aria-label': b.locked ? b.kind + ' of ' + (b.team === 'shared service' ? 'a shared service' : 'team ' + b.team) + ', locked' : undefined,
    },
    h('span', { style: { color: b.locked ? 'var(--m-muted)' : 'var(--m-sel)', display: 'flex' } }, icon(b.locked ? 'lock' : iconOf(b), 20)),
    h(
      'span',
      { style: { minWidth: 0, flex: 1 } },
      h('span', { className: 'wm-bn' }, b.locked ? b.kind + (b.count > 1 ? ' × ' + b.count : '') : b.group ? b.name : b.name),
      h('span', { className: 'wm-bs' }, say || sub(b)),
      // 2.5d: a dot always says why (for a VM, the page of the VM says it)
      b.kind !== 'VM' && b.health && b.health !== 'ok' && (b.notes || []).length ? h('span', { className: 'wm-bs', style: { color: HEALTH[b.health] } }, b.notes.join(', ')) : null,
      b.blocked ? h('span', { className: 'wm-bs', style: { color: HEALTH.bad } }, b.blocked.toLocaleString('en-US') + ' blocked') : null,
    ),
    dot(b.group ? b.worst : b.health),
  );
}

// Lines drawn under the boxes, between elements marked data-wire, measured after layout and again when the size changes.
function Wires({ root, edges, dep, moving }) {
  const [ps, setPs] = React.useState([]);
  // a passive effect: the parent's ref (root) is set only after the layout effects of its children
  React.useEffect(() => {
    const el = root.current;
    if (!el) return undefined;
    const measure = () => {
      const R = el.getBoundingClientRect(),
        at = (id) => {
          const n = el.querySelector('[data-wire="' + String(id).replace(/["\\]/g, '\\$&') + '"]');
          if (!n) return null;
          const r = n.getBoundingClientRect();
          return { id, l: r.left - R.left + el.scrollLeft, t: r.top - R.top + el.scrollTop, w: r.width, h: r.height, color: n.dataset.wireColor, dash: n.dataset.wireDash };
        };
      const boxes = [...el.querySelectorAll('[data-wire]')].map((n) => at(n.getAttribute('data-wire'))).filter(Boolean);
      setPs(
        edges
          .map((e) => {
            const a = boxes.find((r) => r.id === e.a),
              b = boxes.find((r) => r.id === e.b);
            if (!a || !b) return null;
            let x1,
              y1,
              x2,
              y2,
              sx = null,
              lift = 0;
            const ax = a.l + a.w / 2,
              bx = b.l + b.w / 2;
            if (e.mode === 'side') {
              // 2.4d: two boxes of one column, not next to each other: out of the same edge, along the column, and in again
              const right = e.side === 'r';
              x1 = right ? a.l + a.w : a.l;
              x2 = right ? b.l + b.w : b.l;
              y1 = a.t + Math.min(a.h / 2, 30);
              y2 = b.t + Math.min(b.h / 2, 30);
              sx = right ? Math.max(x1, x2) + (e.off || 18) : Math.min(x1, x2) - (e.off || 18);
            } else if (e.mode === 'h') {
              x1 = a.l + a.w;
              y1 = a.t + a.h / 2;
              x2 = b.l;
              y2 = b.t + b.h / 2;
            } else if (Math.abs(bx - ax) > (a.w + b.w) / 2) {
              // side by side: from the facing edges; over the top when other boxes may stand between them
              const right = bx > ax;
              x1 = right ? a.l + a.w : a.l;
              x2 = right ? b.l : b.l + b.w;
              y1 = a.t + Math.min(a.h / 2, 40);
              y2 = b.t + Math.min(b.h / 2, 40);
              // another box standing between the two ends: go over it
              const lo = Math.min(x1, x2),
                hi = Math.max(x1, x2),
                top = Math.min(y1, y2) - 12,
                bottom = Math.max(y1, y2) + 12,
                between = boxes.some((r) => r !== a && r !== b && r.l < hi - 4 && r.l + r.w > lo + 4 && r.t < bottom && r.t + r.h > top);
              lift = between ? Math.min(y1, y2) - Math.max(0, Math.min(a.t, b.t) - 14) + 30 : 0;
            } else {
              const down = b.t > a.t;
              x1 = ax;
              x2 = bx;
              y1 = down ? a.t + a.h : a.t;
              y2 = down ? b.t : b.t + b.h;
            }
            if (e.arc) lift = Math.max(lift, e.arc); // copies: an arc of their own, beside the lines
            return {
              ...e,
              color: e.color || a.color || b.color,
              dash: e.dash || a.dash || b.dash,
              x1,
              y1,
              x2,
              y2,
              sx,
              lift,
              curve: e.mode === 'h' || lift > 0 || Math.abs(bx - ax) > (a.w + b.w) / 2,
            };
          })
          .filter(Boolean),
      );
    };
    measure();
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null;
    if (ro) ro.observe(el);
    return () => ro && ro.disconnect();
  }, [dep]);
  const out = [];
  ps.forEach((p, i) => {
    const dx = p.x2 - p.x1,
      dy = p.y2 - p.y1,
      len = Math.hypot(dx, dy) || 1,
      nx = -dy / len,
      ny = dx / len,
      // a curve from edge to edge (lifted over boxes in between), or a straight line from bottom to top
      c1 = [p.x1 + dx / 2, p.y1 - (p.lift || 0)],
      c2 = [p.x2 - dx / 2, p.y2 - (p.lift || 0)],
      side = (o) => {
        // along the column, with rounded corners
        const v = Math.sign(p.y2 - p.y1) || 1,
          h1 = Math.sign(p.sx - p.x1) || 1,
          h2 = Math.sign(p.x2 - p.sx) || -1,
          r = Math.min(8, Math.abs(p.y2 - p.y1) / 2, Math.abs(p.sx - p.x1), Math.abs(p.x2 - p.sx)),
          x = p.sx + o;
        return (
          'M' +
          p.x1 +
          ',' +
          p.y1 +
          ' H' +
          (x - h1 * r) +
          ' Q' +
          x +
          ',' +
          p.y1 +
          ' ' +
          x +
          ',' +
          (p.y1 + v * r) +
          ' V' +
          (p.y2 - v * r) +
          ' Q' +
          x +
          ',' +
          p.y2 +
          ' ' +
          (x + h2 * r) +
          ',' +
          p.y2 +
          ' H' +
          p.x2
        );
      },
      d = (o) =>
        p.sx !== null && p.sx !== undefined
          ? side(o)
          : p.curve
            ? 'M' + p.x1 + ',' + (p.y1 + o) + ' C' + c1[0] + ',' + (c1[1] + o) + ' ' + c2[0] + ',' + (c2[1] + o) + ' ' + p.x2 + ',' + (p.y2 + o)
            : 'M' + (p.x1 + nx * o) + ',' + (p.y1 + ny * o) + ' L' + (p.x2 + nx * o) + ',' + (p.y2 + ny * o),
      mid =
        p.sx !== null && p.sx !== undefined
          ? [p.sx, (p.y1 + p.y2) / 2]
          : p.curve
            ? [(p.x1 + 3 * c1[0] + 3 * c2[0] + p.x2) / 8, (p.y1 + 3 * c1[1] + 3 * c2[1] + p.y2) / 8]
            : [(p.x1 + p.x2) / 2, (p.y1 + p.y2) / 2],
      stroke = p.color || 'var(--m-wire)',
      width = p.width || 1.6,
      dash = p.dash || (p.kind === 'vpn' ? '6 5' : p.kind === 'satellite' ? '2 5' : p.kind === 'sdwan' ? '10 4 2 4' : p.kind === 'mpls' ? '12 4' : undefined);
    (p.double ? [-(width / 2 + 2), width / 2 + 2] : [0]).forEach((o, k) =>
      out.push(h('path', { key: i + ':' + k, d: d(o), stroke, strokeWidth: width, strokeDasharray: dash, fill: 'none', opacity: p.faint ? 0.45 : 1 })),
    );
    if (p.single) out.push(h('path', { key: i + ':m', d: 'M' + mid[0] + ',' + (mid[1] - 6) + ' l6,6 l-6,6 l-6,-6 z', fill: 'var(--m-warn)', stroke: 'var(--m-bg)', strokeWidth: 1.5 }));
    if (p.label && (p.lift || Math.abs(p.x2 - p.x1) > 7 * p.label.length || Math.abs(p.y2 - p.y1) > 60))
      out.push(
        h(
          'text',
          {
            key: i + ':t',
            x: mid[0],
            y: mid[1] - 10,
            fill: 'var(--m-muted)',
            fontSize: 12,
            textAnchor: 'middle',
            stroke: 'var(--m-bg)',
            strokeWidth: 4,
            paintOrder: 'stroke',
            strokeLinejoin: 'round',
          },
          p.label,
        ),
      );
    if (moving && !p.faint && !p.still)
      out.push(h('circle', { key: i + ':d', className: 'wm-dot', r: 3, fill: 'var(--m-sel)' }, h('animateMotion', { dur: 2.4 + (i % 3) * 0.4 + 's', repeatCount: 'indefinite', path: d(0) })));
  });
  const el = root.current;
  return h('svg', { className: 'wm-wires', width: el ? el.scrollWidth : '100%', height: el ? el.scrollHeight : '100%', 'aria-hidden': true }, out);
}

const lineWidth = (row) => Math.min(4, 1.2 + Math.log10(Math.max(10, row.bw || 100)) / 2.2);
const lineEdge = (x, a, b) => ({
  a,
  b,
  kind: x.lines[0].kind,
  double: x.redundant,
  single: !x.redundant,
  width: lineWidth(x),
  label:
    x.lines
      .map((l) => l.label)
      .filter((v, i, all) => all.indexOf(v) === i)
      .join(' + ') + (x.bw ? ' · ' + bw(x.bw) : ''),
});
const lineText = (x) =>
  x.lines
    .map((l) =>
      [
        l.label,
        l.provider,
        bw(l.bw),
        l.lat !== null && l.lat !== undefined ? l.lat + ' ms' : '',
        l.use !== null && l.use !== undefined ? l.use + '% used' : '',
        l.aDev && l.bDev ? l.aDev + ' ↔ ' + l.bDev : '',
      ]
        .filter(Boolean)
        .join(', '),
    )
    .join('; ');

// ---------- levels

// 2.5c (Jerem, 18 December 18:04): what has no place yet lives in "Alien world", the last region of the map, until it has one.
function AlienWorld({ r, go, admin, onlyMe }) {
  const site = r.sites[0],
    open = () => go({ lv: 'site', id: site.id, view: 'logical' }),
    more = r.clusters + r.others - r.some.length;
  return h(
    'section',
    { 'data-wire': 'p:' + r.id, className: 'wm-band wm-alien', 'aria-label': 'Region ' + r.name },
    h(
      'button',
      { type: 'button', className: 'wm-box', style: { border: 0, background: 'transparent', minHeight: 44, padding: 0 }, onClick: open },
      h('span', { style: { color: 'var(--m-sel)', display: 'flex' } }, icon('alien', 26)),
      h(
        'span',
        { style: { flex: 1, minWidth: 0 } },
        h('span', { className: 'wm-bn', style: { fontSize: 18 } }, r.name),
        h(
          'span',
          { className: 'wm-bs' },
          [
            r.clusters ? nOf(r.clusters, 'cluster', 'clusters') : '',
            r.others ? nOf(r.others, r.clusters ? 'other component' : 'component', r.clusters ? 'other components' : 'components') : '',
            r.vms ? nOf(r.vms, 'VM', 'VMs') : '',
          ]
            .filter(Boolean)
            .join(' · ') + ' with no place yet',
        ),
      ),
      dot(r.health),
    ),
    h(
      'div',
      { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 8, marginTop: 10, alignItems: 'center' } },
      r.some.map((b) => h(Box, { key: b.ref, b, dim: onlyMe && b.health === 'ok', open: () => go({ lv: 'focus', ref: b.ref }) })),
      more > 0 ? h('button', { type: 'button', className: 'wm-crumb', style: { justifySelf: 'start', minHeight: 32 }, onClick: open }, 'And ' + more + ' more') : null,
    ),
    admin
      ? h(
          'p',
          { className: 'wm-muted', style: { margin: '10px 0 0' } },
          'They leave when you give them a place: ',
          h('a', { href: '#Places', style: { color: 'var(--m-sel)', fontWeight: 600 } }, 'Places and links'),
          '.',
        )
      : null,
  );
}

function WorldLevel({ d, go, onlyMe }) {
  const root = React.useRef(null);
  if (!d.regions.length) return h('p', { className: 'wm-muted', style: { maxWidth: '70ch' } }, d.empty || 'Nothing on the map yet.');
  const edges = d.lines.map((x) => lineEdge(x, 'p:' + x.a, 'p:' + x.b));
  return h(
    'div',
    { ref: root, style: { position: 'relative' } },
    h(Wires, { root, edges, dep: JSON.stringify(edges) }),
    h(
      'div',
      { className: 'wm-layer', style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '48px 96px', alignItems: 'start', paddingTop: 24 } },
      d.regions.map((r) =>
        r.alien
          ? h(AlienWorld, { key: r.id, r, go, admin: d.admin, onlyMe })
          : h(
              'section',
              { key: r.id, 'data-wire': 'p:' + r.id, className: 'wm-band', 'aria-label': 'Region ' + r.name },
              h(
                'button',
                { type: 'button', className: 'wm-box', style: { border: 0, background: 'transparent', minHeight: 44, padding: 0 }, onClick: () => go({ lv: 'region', id: r.id }) },
                h('span', { style: { color: 'var(--m-sel)', display: 'flex' } }, icon('globe', 22)),
                h(
                  'span',
                  { style: { flex: 1, minWidth: 0 } },
                  h('span', { className: 'wm-bn', style: { fontSize: 18 } }, r.name),
                  h('span', { className: 'wm-bs' }, [nOf(r.sites.length, 'site', 'sites'), nOf(r.vms, 'VM', 'VMs'), (r.countries || []).join(', '), r.owners].filter(Boolean).join(' · ')),
                ),
                dot(r.health),
              ),
              h(
                'div',
                { style: { display: 'flex', flexDirection: 'column', gap: 8, marginTop: 10 } },
                r.sites.map((s) =>
                  h(Box, {
                    key: s.id,
                    b: { ...s, kind: 'site', name: s.name, health: s.health },
                    dim: onlyMe && s.health === 'ok',
                    open: () => go({ lv: 'site', id: s.id, view: 'logical' }),
                  }),
                ),
              ),
            ),
      ),
    ),
    d.lines.length
      ? h(
          'section',
          { className: 'wm-layer', style: { marginTop: 22 } },
          h('h3', { className: 'wm-h' }, 'Lines between regions'),
          h(
            'ul',
            { style: { margin: '8px 0 0', paddingLeft: 18 } },
            d.lines.map((x, i) =>
              h(
                'li',
                { key: i },
                h('strong', null, nameOf(d, x.a) + ' ↔ ' + nameOf(d, x.b)),
                ': ',
                lineText(x),
                x.redundant ? '' : h('span', { className: 'wm-chip wm-warn', style: { marginLeft: 8 } }, 'Single path'),
              ),
            ),
          ),
        )
      : null,
  );
}
const few = (xs) => xs.slice(0, 3).join(', ') + (xs.length > 3 ? ' and ' + (xs.length - 3) + ' more' : '');
const nameOf = (d, id) => ((d.regions || []).find((r) => r.id === id) || (d.sites || []).find((s) => s.id === id) || { name: id }).name;

// 2.5d (Jerem, 18 December 19:26): Prism Central, then vCenter, then the clusters they manage. draw(box, needs a look): one of them
const needs = (x) => (x.box.health || 'ok') !== 'ok' || x.kids.some(needs);
function Managed({ rows, draw, wide }) {
  return h(
    'ul',
    { className: 'wm-tree' + (wide ? ' wide' : '') },
    rows.map((x) => h('li', { key: x.box.ref || x.box.name }, draw(x.box, needs(x)), x.kids.length ? h(Managed, { rows: x.kids, draw }) : null)),
  );
}

function SiteCard({ s, go, onlyMe, admin, wide }) {
  return h(
    'div',
    { 'data-wire': 'p:' + s.id, className: 'wm-card', style: { display: 'flex', flexDirection: 'column', gap: 8, opacity: onlyMe && s.health === 'ok' ? 0.4 : 1 } },
    h(
      'button',
      { type: 'button', className: 'wm-box', style: { border: 0, background: 'transparent', padding: 0, minHeight: 40 }, onClick: () => go({ lv: 'site', id: s.id, view: 'logical' }) },
      h('span', { style: { color: 'var(--m-sel)', display: 'flex' } }, icon(iconOf({ kind: 'site', type: s.type, alien: s.alien }), 22)),
      h('span', { style: { flex: 1 } }, h('span', { className: 'wm-bn' }, s.name), h('span', { className: 'wm-bs' }, [s.type, s.city, s.provider].filter(Boolean).join(' · '))),
      dot(s.health),
    ),
    h(
      'div',
      { className: 'wm-row', style: { gap: 6 } },
      h('span', { className: 'wm-chip' }, nOf(s.clusters.length !== undefined ? s.clusters.length : s.clusters, 'cluster', 'clusters')),
      h('span', { className: 'wm-chip' }, nOf(s.vms, 'VM', 'VMs')),
      admin && s.racks !== undefined && !s.alien ? h('span', { className: 'wm-chip' }, nOf(s.racks, 'rack', 'racks')) : null,
      s.notProtected ? h('span', { className: 'wm-chip wm-warn' }, s.notProtected + ' not protected') : null,
    ),
    admin && s.sto ? h('div', { className: 'wm-bs' }, 'Storage ' + size(s.stoUsed) + ' of ' + size(s.sto), bar(Math.round((100 * (s.stoUsed || 0)) / s.sto))) : null,
    (s.tree || []).length ? h(Managed, { rows: s.tree, wide, draw: (b, look) => h(Box, { b, dim: onlyMe && !look, open: () => go({ lv: 'focus', ref: b.ref }) }) }) : null,
  );
}

function RegionLevel({ d, go, onlyMe }) {
  const root = React.useRef(null);
  const inMetro = new Set(d.metros.flatMap((m) => m.sites)),
    byId = new Map(d.sites.map((s) => [s.id, s]));
  const edges = d.lines
    .map((x) => lineEdge(x, 'p:' + x.a, 'p:' + x.b))
    .concat(
      d.copies
        .filter((c) => c.b && c.b !== c.a && byId.has(c.b)) // 2.5d: no line from a site to itself
        .map((c) => ({
          a: 'p:' + c.a,
          b: 'p:' + c.b,
          color: c.state === 'missed' ? 'var(--m-bad)' : 'var(--m-copy)',
          dash: '4 4',
          width: 2,
          arc: 46,
          label: 'Copies: ' + few(c.policies.map((p) => p.name)),
        })),
    );
  const alone = d.sites.length === 1 && !d.metros.length; // one site: its Prism Centrals side by side, over the whole width
  const card = (s) => h(SiteCard, { key: s.id, s, go, onlyMe, admin: d.admin, wide: alone });
  return h(
    'div',
    { ref: root, style: { position: 'relative' } },
    h(Wires, { root, edges, dep: JSON.stringify(edges) }),
    h(
      'div',
      { className: 'wm-layer', style: { display: 'flex', flexWrap: 'wrap', gap: 48, alignItems: 'flex-start' } },
      d.metros.map((m) =>
        h(
          'section',
          { key: m.name, className: 'wm-band', 'aria-label': 'Metro group ' + m.name, style: { display: 'flex', flexDirection: 'column', gap: 10, minWidth: 300 } },
          h('h3', { className: 'wm-h' }, m.name + ' · metro'),
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 40 } },
            m.sites
              .map((id) => byId.get(id))
              .filter(Boolean)
              .map(card),
          ),
        ),
      ),
      d.sites.filter((s) => !inMetro.has(s.id)).map((s) => h('div', { key: s.id, style: alone ? { flex: 1, minWidth: 0 } : { minWidth: 280, maxWidth: 360 } }, card(s))),
    ),
    d.lines.length || d.out.length || d.copies.length || d.idle
      ? h(
          'section',
          { className: 'wm-layer', style: { marginTop: 22, display: 'flex', flexDirection: 'column', gap: 6 } },
          h('h3', { className: 'wm-h' }, 'Lines and copies'),
          d.lines.map((x, i) =>
            h(
              'div',
              { key: 'l' + i },
              h('strong', null, nameOf(d, x.a) + ' ↔ ' + nameOf(d, x.b)),
              ': ',
              lineText(x),
              x.redundant ? '' : h('span', { className: 'wm-chip wm-warn', style: { marginLeft: 8 } }, 'Single path'),
            ),
          ),
          d.out.map((x, i) => h('div', { key: 'o' + i }, h('strong', null, nameOf(d, x.site) + ' → ' + x.to), ': ', lineText(x))),
          d.copies.map((c, i) =>
            h(
              'div',
              { key: 'c' + i },
              h('strong', null, (c.from || nameOf(d, c.a)) + ' ⇢ ' + (c.into || c.toName || c.bName)),
              ': ',
              c.policies.map((p) => p.name + (p.rpo ? ' (' + p.rpo + ')' : '') + ', ' + nOf(p.vms, 'VM', 'VMs')).join('; '),
              ' ',
              h('span', { className: 'wm-chip' + (c.state === 'missed' ? ' wm-warn' : '') }, c.state === 'met' ? 'RPO met' : c.state === 'missed' ? c.missed + ' RPO missed' : 'last copy not read'),
            ),
          ),
          d.idle
            ? h(
                'div',
                { className: 'wm-muted' },
                nOf(d.idle, 'policy or domain covers', 'policies or domains cover') + ' no VM here: ',
                h('a', { href: '#Backups', style: { color: 'var(--m-sel)', fontWeight: 600 } }, 'Backup and replication'),
                '.',
              )
            : null,
        )
      : null,
  );
}

function TalkLevel({ d }) {
  if (!d.cells.length)
    return h(
      'p',
      { className: 'wm-muted', style: { maxWidth: '70ch' } },
      'No flow in the last ' + d.hours + ' hours. Flow logs come from the hit logs that each Prism Central sends (Administration, Add-ons).',
    );
  const cell = (a, b) => d.cells.find((c) => c.a === a && c.b === b);
  return h(
    'div',
    { style: { overflowX: 'auto' } },
    h(
      'table',
      { style: { minWidth: 120 + 150 * d.zones.length } },
      h(
        'caption',
        { className: 'wm-muted', style: { textAlign: 'left', paddingBottom: 8 } },
        'From the row to the column, the last ' + d.hours + ' hours: connections allowed and blocked, and the busiest ports.',
      ),
      h(
        'thead',
        null,
        h(
          'tr',
          null,
          h('th', { scope: 'col' }, 'From \\ to'),
          d.zones.map((z) => h('th', { key: z.id, scope: 'col' }, z.name)),
        ),
      ),
      h(
        'tbody',
        null,
        d.zones.map((a) =>
          h(
            'tr',
            { key: a.id },
            h('th', { scope: 'row' }, a.name),
            d.zones.map((b) => {
              const c = cell(a.id, b.id),
                dec = (d.declared || []).find((x) => x.a === a.id && x.b === b.id);
              return h(
                'td',
                { key: b.id },
                c
                  ? h(
                      'div',
                      { style: { display: 'flex', flexDirection: 'column', gap: 3 } },
                      c.allowed ? h('span', { style: { color: HEALTH.ok, fontWeight: 650 } }, c.allowed.toLocaleString('en-US') + ' allowed') : null,
                      c.blocked ? h('span', { style: { color: HEALTH.bad, fontWeight: 650 } }, c.blocked.toLocaleString('en-US') + ' blocked') : null,
                      h('span', { className: 'wm-bs', style: { fontFamily: MONO } }, c.ports.join(', ')),
                    )
                  : h('span', { className: 'wm-bs' }, '–'),
                dec ? h('span', { className: 'wm-bs' }, nOf(dec.n, 'dependency declared', 'dependencies declared')) : null,
              );
            }),
          ),
        ),
      ),
    ),
  );
}

function SiteLevel({ d, go, onlyMe }) {
  const root = React.useRef(null);
  if (d.refused) return h('p', { className: 'wm-muted' }, d.refused);
  if (d.view === 'physical')
    return h(
      'div',
      { style: { display: 'flex', flexDirection: 'column', gap: 16 } },
      d.rooms.length
        ? null
        : h(
            'p',
            { className: 'wm-muted' },
            (d.site && d.site.alien ? 'No rack in Alien world: give these a place in ' : 'No room, row or rack typed for this site yet (') +
              'Administration, Places and links' +
              (d.site && d.site.alien ? '.' : ').'),
          ),
      d.rooms.map((room, i) =>
        h(
          'section',
          { key: i, className: 'wm-band', 'aria-label': room.name },
          h('h3', { className: 'wm-h' }, room.name),
          room.rows.map((row, j) =>
            h(
              'div',
              { key: j, style: { marginTop: 10 } },
              h('div', { className: 'wm-bs', style: { marginBottom: 6 } }, row.name),
              h(
                'div',
                { style: { display: 'flex', flexWrap: 'wrap', gap: 10 } },
                row.racks.map((r) =>
                  h(
                    'button',
                    { key: r.id, type: 'button', className: 'wm-box', style: { width: 150, flexDirection: 'column', alignItems: 'stretch' }, onClick: () => go({ lv: 'rack', id: r.id }) },
                    h('span', { className: 'wm-row', style: { gap: 6 } }, icon('rack'), h('span', { className: 'wm-bn' }, r.name)),
                    h('span', { className: 'wm-bs' }, r.used + ' of ' + r.u + ' U · ' + nOf(r.devices, 'device', 'devices')),
                    bar(r.pct),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
      d.notInRackN ? h('p', { className: 'wm-muted' }, 'On this site, not in a rack: ' + d.notInRack.join(', ') + (d.notInRackN > d.notInRack.length ? ' and more' : '') + '.') : null,
    );
  // 2.5d: what manages the clusters and the clusters are one tree, in place of two rows with lines between them
  const tree = (d.tree || []).some((x) => x.kids.length) ? d.tree : [],
    drawn = new Set(),
    tied = new Set();
  const walk = (x, over) => {
    drawn.add(x.box.ref);
    over.forEach((o) => tied.add(o + ' ' + x.box.ref).add(x.box.ref + ' ' + o));
    x.kids.forEach((k) => walk(k, over.concat(x.box.ref)));
  };
  tree.forEach((x) => walk(x, []));
  const rows = d.tiers.flatMap((t) =>
    t.id === 'mgmt' && tree.length
      ? [{ ...t, name: 'Management and clusters', boxes: t.boxes.filter((b) => !drawn.has(b.ref)), tree }]
      : t.id === 'compute' && tree.length
        ? [{ ...t, name: 'Servers', boxes: t.boxes.filter((b) => !drawn.has(b.ref)) }].filter((x) => x.boxes.length)
        : [t],
  );
  if (tree.length && !d.tiers.some((t) => t.id === 'mgmt')) {
    const i = rows.findIndex((t) => ['compute', 'storage', 'services'].includes(t.id));
    rows.splice(i < 0 ? rows.length : i, 0, { id: 'mgmt', name: 'Management and clusters', boxes: [], tree });
  }
  const box = (b, look) =>
    h(
      'div',
      { key: b.ref, style: { display: 'flex', flexDirection: 'column', gap: 6 } },
      h(Box, { b, wire: b.ref, dim: onlyMe && !look, open: () => go({ lv: 'focus', ref: b.ref }) }),
      b.containers
        ? h(
            'div',
            { style: { display: 'flex', flexDirection: 'column', gap: 4, padding: '0 6px' } },
            b.containers.map((x) =>
              h('div', { key: x.name, className: 'wm-bs' }, x.name + ' · ' + nOf(x.vms, 'VM', 'VMs') + (x.pct !== undefined && x.pct !== null ? ' · ' + x.pct + '% full' : ''), bar(x.pct)),
            ),
          )
        : null,
    );
  const edges = d.links
    .filter((l) => !tied.has(l.a + ' ' + l.b))
    .map((l) => ({
      a: l.a,
      b: l.b,
      color: l.k === 'net' || l.k === 'stop' ? 'var(--m-wire)' : 'var(--m-line)',
      dash: l.k === 'limit' ? '5 4' : undefined,
      faint: l.k === 'net',
    }))
    // 2.4d: a Kubernetes cluster and the AHV clusters its nodes run on
    .concat((d.k8s || []).flatMap((k) => (k.refs || []).map((r, i) => ({ a: r, b: 'k8s:' + k.id, color: 'var(--m-wire)', dash: '4 4', mode: 'side', side: 'l', off: 10 + 6 * i }))));
  return h(
    'div',
    { ref: root, style: { position: 'relative' } },
    h(Wires, { root, edges, dep: JSON.stringify(edges) }),
    h(
      'div',
      { className: 'wm-layer', style: { display: 'flex', flexDirection: 'column', gap: 26 } },
      d.tiers.length || (d.clouds || []).length || (d.k8s || []).length ? null : h('p', { className: 'wm-muted' }, 'Nothing on this site that you may see.'),
      rows.map((t) =>
        h(
          'section',
          { key: t.id, 'aria-label': t.name },
          h('h3', { className: 'wm-h', style: { marginBottom: 8 } }, t.name),
          t.tree ? h(Managed, { rows: t.tree, draw: box, wide: true }) : null,
          t.boxes.length
            ? h(
                'div',
                { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 12, marginTop: t.tree ? 12 : 0 } },
                t.boxes.map((b) => box(b, (b.health || 'ok') !== 'ok')),
              )
            : null,
        ),
      ),
      h(K8sOnSite, { list: d.k8s, go, onlyMe }), // 2.4d: the Kubernetes clusters whose nodes run here; open one to go inside
      h(CloudsOnSite, { list: d.clouds }), // 2.4c: the company cloud accounts on this site, with their subnets
    ),
  );
}

function RackLevel({ d, go }) {
  const size = d.rack.u,
    rows = [];
  const at = new Map();
  d.units.forEach((x) => at.set(x.u + x.h - 1, x));
  for (let u = size; u >= 1; u--) {
    const x = at.get(u);
    if (x) {
      rows.push(
        h(
          'div',
          { key: u, className: 'wm-u', style: { height: 22 * x.h } },
          h('span', { style: { width: 30, textAlign: 'right' } }, 'U' + x.u),
          h(
            'button',
            {
              type: 'button',
              className: 'wm-box',
              style: { minHeight: 0, height: 22 * x.h - 2, padding: '0 8px', fontSize: 12, fontFamily: "'Onest', sans-serif" },
              onClick: () => go({ lv: 'focus', ref: x.ref }),
            },
            h('span', { className: 'wm-bn', style: { fontSize: 12.5 } }, x.name),
            h('span', { className: 'wm-bs', style: { fontSize: 11.5 } }, x.kind),
            dot(x.health),
          ),
        ),
      );
      u -= x.h - 1;
    } else
      rows.push(
        h(
          'div',
          { key: u, className: 'wm-u', style: { height: 22 } },
          h('span', { style: { width: 30, textAlign: 'right' } }, 'U' + u),
          h('span', { style: { flex: 1, borderTop: '1px dashed var(--m-line)' } }),
        ),
      );
  }
  return h(
    'div',
    { style: { display: 'flex', flexWrap: 'wrap', gap: 24, alignItems: 'flex-start' } },
    h('div', { className: 'wm-rack', role: 'list', 'aria-label': 'Rack ' + d.rack.name + ', ' + size + ' units' }, rows),
    h(
      'div',
      { style: { display: 'flex', flexDirection: 'column', gap: 8, maxWidth: 360 } },
      h('p', { style: { margin: 0 } }, d.free + ' of ' + size + ' units free.'),
      d.loose.length ? h('p', { className: 'wm-muted', style: { margin: 0 } }, 'In this rack, no unit given: ' + d.loose.map((x) => x.name).join(', ') + '.') : null,
    ),
  );
}

// More than 8 of a kind fold into one group, named by its keyword (Jerem, 16 December 18:45 and 14:37)
const GROUPS = [
  ['auto', 'Type or AppType'],
  ['kind', 'Type'],
  ['app', 'AppType'],
  ['team', 'Team'],
  ['owner', 'Owner'],
  ['project', 'Project'],
  ['env', 'Environment'],
  ['os', 'System'],
  ['on', 'Cluster'], // 2.5e
];
export const keyOf = (b, by) =>
  b.locked
    ? 'Locked: ' + b.kind
    : by === 'auto'
      ? b.kind === 'VM'
        ? 'AppType: ' + (b.app || 'none')
        : b.kind
      : by === 'kind'
        ? b.kind
        : by === 'app'
          ? 'AppType: ' + (b.app || 'none')
          : by === 'team'
            ? 'Team: ' + (b.team || 'none')
            : by === 'owner'
              ? 'Owner: ' + (b.owner || 'none')
              : by === 'project'
                ? 'Project: ' + (b.project || 'none')
                : by === 'os'
                  ? 'System: ' + ((b.os || []).slice(-1)[0] || 'not read')
                  : by === 'on'
                    ? 'On ' + (b.on || 'no cluster')
                    : 'Environment: ' + (b.env || 'none');
// vms: the VMs of a cluster (2.5d): one group alone is not folded, the largest come first, those with no keyword last
function fold(boxes, by, open, vms) {
  if (boxes.length <= 8) return boxes;
  const groups = new Map();
  boxes.forEach((b) => groups.set(keyOf(b, by), (groups.get(keyOf(b, by)) || []).concat(b)));
  const out = [];
  groups.forEach((m, k) => {
    if (m.length < 2 || open.includes(k)) out.push(...m);
    else out.push({ group: true, name: k, key: k, members: m, worst: m.some((x) => x.health === 'bad') ? 'bad' : m.some((x) => x.health === 'warn') ? 'warn' : 'ok', ref: 'grp:' + k });
  });
  if (!vms) return out;
  if (groups.size === 1) return boxes;
  const rank = (b) => (!b.group ? 1 : /: (none|not read)$/.test(b.name) ? 2 : 0);
  return out.sort((a, b) => rank(a) - rank(b) || (b.members || []).length - (a.members || []).length);
}

// wireOf: the name a line knows a box by, in place of its place in the list; none: what an empty list says; say: the words under a box
export function Side({ title, boxes, by, go, onlyMe, sel, setSel, prefix, vms, foot, wireOf, none, say }) {
  const [open, setOpen] = React.useState([]);
  const [all, setAll] = React.useState(false);
  const [q, setQ] = React.useState('');
  const shown = fold(
    boxes.filter((b) => !onlyMe || (b.health && b.health !== 'ok') || b.blocked),
    by,
    open,
    vms,
  );
  const first = all ? shown : shown.slice(0, 8),
    rest = shown.length - first.length;
  const list = first.filter((b) => !q || (b.name || b.kind || '').toLowerCase().includes(q.toLowerCase()));
  return h(
    'section',
    { 'aria-label': title, style: { display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0 } },
    h('h3', { className: 'wm-h' }, title + ' (' + (vms ? boxes.reduce((a, b) => a + (b.count || 1), 0) : boxes.length) + ')'),
    all
      ? h('input', { type: 'search', 'aria-label': 'Find in ' + title, value: q, onChange: (e) => setQ(e.target.value), placeholder: 'Find…', className: 'wm-btn', style: { fontWeight: 400 } })
      : null,
    list.map((b, i) =>
      h(
        'div',
        { key: (b.ref || b.kind + b.team) + ':' + i },
        h(Box, {
          b,
          wire: wireOf ? wireOf(b, i) : prefix + i,
          wireColor: b.blocked && b.blocked >= (b.n || 0) ? 'var(--m-bad)' : undefined,
          wireDash: !vms && (b.flow || b.group) ? undefined : '5 4',
          sel: sel && sel === b.ref,
          say: say && !b.locked && !b.group ? say(b) : undefined,
          open: () => (b.group ? setOpen(open.concat(b.key)) : b.ref && (b.ref.startsWith('c:') || b.ref.startsWith('v:')) ? (setSel(b.ref), go({ lv: 'focus', ref: b.ref })) : null),
        }),
        b.more && b.more.length ? h('div', { className: 'wm-bs', style: { padding: '4px 0 0 34px' } }, 'Then: ' + b.more.map((m) => (m.locked ? m.kind + ' (locked)' : m.name)).join(', ')) : null,
      ),
    ),
    rest > 0 ? h('button', { type: 'button', className: 'wm-btn', onClick: () => setAll(true) }, '+' + rest + ' more') : null,
    open.length ? h('button', { type: 'button', className: 'wm-btn', onClick: () => setOpen([]) }, 'Fold the groups again') : null,
    !boxes.length ? h('p', { className: 'wm-muted', style: { margin: 0 } }, none || (vms ? 'No VM in its last reading.' : 'Nothing.')) : null,
    foot || null,
  );
}

function FocusLevel({ d, go, by, onlyMe, openCl }) {
  const root = React.useRef(null);
  const [sel, setSel] = React.useState('');
  const c = d.center;
  const ins = d.in || [],
    outs = d.out || [],
    on = d.on; // 2.5d: the VMs of a cluster or of a node; undefined for anything else
  // one line to each box shown on a side; its colour and dash come from the box (Side): red when all its traffic is blocked,
  // dashed for a dependency declared in IT Factory
  const edges = [...Array(40).keys()].flatMap((i) => [
    { a: 'in' + i, b: 'center', mode: 'h' },
    { a: 'center', b: 'out' + i, mode: 'h' },
    { a: 'center', b: 'on' + i, mode: 'h' },
  ]);
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 16 } },
    h(
      'div',
      { ref: root, style: { position: 'relative' } },
      h(Wires, { root, edges, dep: JSON.stringify([c.ref, ins.length, outs.length, (on || []).length, by, onlyMe]), moving: true }),
      h(
        'div',
        { className: 'wm-layer', style: { display: 'grid', gridTemplateColumns: 'minmax(200px, 1fr) minmax(220px, 300px) minmax(200px, 1fr)', gap: 64, alignItems: 'center' } },
        h(Side, { title: 'Comes in', boxes: ins, by, go, onlyMe, sel, setSel, prefix: 'in' }),
        h(
          'div',
          { 'data-wire': 'center', className: 'wm-card', style: { borderColor: 'var(--m-sel)', boxShadow: '0 0 0 4px var(--m-glow)', display: 'flex', flexDirection: 'column', gap: 8 } },
          h(
            'div',
            { className: 'wm-row', style: { gap: 10 } },
            h('span', { style: { color: 'var(--m-sel)', display: 'flex' } }, icon(iconOf(c), 26)),
            h('span', { style: { flex: 1 } }, h('span', { className: 'wm-bn', style: { fontSize: 18 } }, c.name), h('span', { className: 'wm-bs' }, sub(c))),
            dot(c.health),
          ),
          c.details && c.kind === 'VM'
            ? h(
                'div',
                { style: { display: 'flex', flexDirection: 'column', gap: 6 } },
                // 2.5d (Jerem, 18 December 19:41): its network and its categories, without opening its page
                (c.details.net || []).map((n, i) =>
                  h(
                    'div',
                    { key: 'n' + i, className: 'wm-row', style: { gap: 8, flexWrap: 'nowrap', alignItems: 'flex-start' } },
                    h('span', { style: { color: 'var(--m-sel)', display: 'flex', paddingTop: 2 } }, icon('net', 16)),
                    h(
                      'span',
                      { style: { minWidth: 0, overflowWrap: 'anywhere', fontSize: 14, lineHeight: 1.35 } },
                      h('b', { style: { fontWeight: 600 } }, n.name || 'No subnet read'),
                      h('span', { className: 'wm-muted' }, [n.vlan && ' · VLAN ' + n.vlan, n.vpc && ' · VPC ' + n.vpc].filter(Boolean).join('')),
                      h('span', { style: { display: 'block', fontFamily: MONO, fontSize: 13 } }, n.ips.join(', ') || 'no address read'),
                    ),
                  ),
                ),
                (c.details.databases || []).length // 2.5d: what NDB runs on it
                  ? h(
                      'div',
                      { className: 'wm-row', style: { gap: 8, flexWrap: 'nowrap', alignItems: 'flex-start' } },
                      h('span', { style: { color: 'var(--m-sel)', display: 'flex', paddingTop: 2 } }, icon('disk', 16)),
                      h(
                        'span',
                        { style: { minWidth: 0, overflowWrap: 'anywhere', fontSize: 14, lineHeight: 1.35 } },
                        c.details.databases
                          .slice(0, 3)
                          .map((x, i) => h('span', { key: i, style: { display: 'block' } }, h('b', { style: { fontWeight: 600 } }, x.name), h('span', { className: 'wm-muted' }, ' · ' + x.engine))),
                        c.details.databases.length > 3 ? h('span', { className: 'wm-bs' }, '+' + (c.details.databases.length - 3) + ' more') : null,
                      ),
                    )
                  : null,
                (c.details.cats || []).length || (c.details.ost || []).length
                  ? h(
                      'div',
                      { className: 'wm-row', style: { gap: 5 } },
                      (c.details.ost || []).map((k) => h('span', { key: 'os' + k, className: 'wm-chip', title: c.details.os + ' (' + c.details.osby + ')' }, k)),
                      c.details.cats.slice(0, 6).map((k) => h('span', { key: k.cat, className: 'wm-chip', style: { whiteSpace: 'normal' } }, k.cat)),
                      c.details.cats.length > 6 ? h('span', { className: 'wm-bs' }, '+' + (c.details.cats.length - 6)) : null,
                    )
                  : h('span', { className: 'wm-bs' }, 'No category'),
                h(
                  'span',
                  { className: 'wm-bs' },
                  (c.details.cpu || '–') +
                    ' vCPU · ' +
                    size(c.details.mem) +
                    ' memory · ' +
                    nOf((c.details.disks || []).length, 'disk', 'disks') +
                    ' ' +
                    size((c.details.disks || []).reduce((a, x) => a + (x[1] || x.size || 0), 0)),
                ),
                h(
                  'div',
                  { className: 'wm-row', style: { gap: 6 } },
                  h(
                    'span',
                    { className: 'wm-chip' + (c.details.security.length ? '' : ' wm-warn') },
                    c.details.security.length ? 'Policy ' + c.details.security[0].name : c.details.secRead ? 'No security policy' : 'Policies not read',
                  ),
                  h(
                    'span',
                    { className: 'wm-chip' + (c.details.protection.length ? (c.details.rpoMet === false ? ' wm-warn' : '') : ' wm-warn') },
                    c.details.protection.length ? (c.details.rpoMet === false ? 'RPO missed' : 'Protected') : 'Not protected',
                  ),
                  h('span', { className: 'wm-chip' + (c.details.dr.length ? '' : ' wm-warn') }, c.details.dr.length ? 'Plan ' + c.details.dr[0].name : 'No recovery plan'),
                ),
              )
            : null,
          (c.notes || []).length && c.kind !== 'VM' ? h('span', { className: 'wm-bs', style: { color: HEALTH[c.health] } }, c.notes.join(', ')) : null,
        ),
        h(
          'div',
          { style: { display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 } },
          outs.length || !on ? h(Side, { title: 'Goes out', boxes: outs, by, go, onlyMe, sel, setSel, prefix: 'out' }) : null,
          on
            ? h(Side, {
                title: 'Runs on it',
                boxes: on,
                by,
                go,
                onlyMe,
                sel,
                setSel,
                prefix: 'on',
                vms: true,
                foot: openCl && on.length && /cluster/i.test(c.kind) ? h('button', { type: 'button', className: 'wm-btn', onClick: () => openCl(c.ref.slice(2)) }, 'Its VMs in a table') : null,
              })
            : null,
        ),
      ),
    ),
    d.built ? h(Built, { d, go }) : null, // 2.5e: the VMs of an NDB
    h(ManagedBy, { d, go }), // 2.5e: apart from what it needs
    d.below && d.below.length
      ? h(
          'section',
          { 'aria-label': 'Ports and links' },
          h('h3', { className: 'wm-h', style: { marginBottom: 6 } }, 'Ports and links'),
          h(
            'table',
            null,
            h(
              'thead',
              null,
              h(
                'tr',
                null,
                ['Card or port', 'Group', 'Goes to', 'Its port'].map((t, i) => h('th', { key: i, scope: 'col', style: { width: '25%' } }, t)),
              ),
            ),
            h(
              'tbody',
              null,
              d.below.map((x, i) =>
                h(
                  'tr',
                  { key: i },
                  h('th', { scope: 'row', style: { fontFamily: MONO, fontWeight: 400 } }, x.nic),
                  h('td', null, [x.group, x.mode].filter(Boolean).join(' · ')),
                  h('td', null, x.toRef ? h('button', { type: 'button', className: 'wm-crumb', onClick: () => go({ lv: 'focus', ref: x.toRef }) }, x.to) : x.to),
                  h('td', { style: { fontFamily: MONO } }, x.port),
                ),
              ),
            ),
          ),
        )
      : null,
    h(
      'p',
      { className: 'wm-muted', style: { margin: 0 } },
      'Solid lines: traffic of the last ' + (d.hours || 24) + ' hours (Flow logs). Dashed: dependencies' + (on ? ', and the VMs that run on it' : '') + '. Locked boxes belong to other teams.',
    ),
  );
}

function GroupLevel({ d, go }) {
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 10 } },
    h('p', { style: { margin: 0 } }, d.key + ' ' + d.value + ': ' + nOf(d.boxes.length + d.more, 'VM', 'VMs') + (d.more ? ', the first ' + d.boxes.length + ' shown' : '') + '.'),
    h(
      'div',
      { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 10 } },
      d.boxes.map((b) => h(Box, { key: b.ref, b, open: () => go({ lv: 'focus', ref: b.ref }) })),
    ),
  );
}

// ---------- the panel of a VM (19:35): one row open at a time

function Acc({ id, open, setOpen, title, tag, warn, children }) {
  const on = open === id;
  return h(
    'div',
    { className: 'wm-acc' },
    h(
      'button',
      { type: 'button', 'aria-expanded': on, onClick: () => setOpen(on ? '' : id) },
      h('span', { style: { flex: 1 } }, title),
      tag ? h('span', { className: 'wm-chip' + (warn ? ' wm-warn' : '') }, tag) : null,
      h('span', { 'aria-hidden': true }, on ? '▾' : '▸'),
    ),
    on ? h('div', null, children) : null,
  );
}

function VmPanel({ c, openVm, go }) {
  const [open, setOpen] = React.useState('net');
  const x = c.details,
    net = x.net || [],
    disks = x.disks || [],
    total = disks.reduce((a, d) => a + (d.size || 0), 0);
  const row = (k, v) => h('div', { style: { display: 'flex', gap: 8 } }, h('span', { className: 'wm-muted', style: { minWidth: 110 } }, k), h('span', { style: { overflowWrap: 'anywhere' } }, v));
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 8 } },
    h('h3', { className: 'wm-h' }, c.name),
    h(
      Acc,
      { id: 'net', open, setOpen, title: 'Network', tag: net.length === 1 ? net[0].name : nOf(net.length, 'card', 'cards') },
      net.length
        ? net.map((n, i) =>
            h(
              'div',
              { key: i, style: { display: 'flex', flexDirection: 'column', gap: 3, marginBottom: i < net.length - 1 ? 14 : 0 } },
              net.length > 1 ? h('strong', null, 'Card ' + (i + 1)) : null,
              row('Subnet', [n.name, n.net && 'in Network: ' + n.net].filter(Boolean).join(', ') || '–'),
              n.vpc ? row('VPC', n.vpc) : row('VLAN', n.vlan || 'none'),
              row('Range', h('span', { style: { fontFamily: MONO, fontSize: 13 } }, n.cidr || 'not read')),
              row('Gateway', h('span', null, h('span', { style: { fontFamily: MONO, fontSize: 13 } }, n.gw || 'not read'), n.gwOn ? ' on ' + n.gwOn : '')),
              row('Address', h('span', { style: { fontFamily: MONO, fontSize: 13 } }, n.ips.join(', ') || 'not read')),
              n.fips.length ? row('Floating IP', h('span', { style: { fontFamily: MONO, fontSize: 13 } }, n.fips.join(', '))) : null,
              n.out && (n.out.sw || n.out.node)
                ? row('Goes out by', [n.out.sw, n.out.node && 'on ' + n.out.node].filter(Boolean).join(' ') + (n.out.mode ? ' (' + n.out.mode.toLowerCase() + ')' : ''))
                : null,
              n.out
                ? n.out.links.length
                  ? n.out.links.map((l, k) =>
                      h(
                        'div',
                        { key: 'l' + k, style: { paddingLeft: 118 } },
                        h('span', { style: { fontFamily: MONO, fontSize: 13 } }, l.nic),
                        ' → ',
                        h('button', { type: 'button', className: 'wm-crumb', style: { padding: 0 }, onClick: () => go({ lv: 'focus', ref: l.ref }) }, l.to),
                        l.port ? h('span', { style: { fontFamily: MONO, fontSize: 13 } }, ' ' + l.port) : null,
                      ),
                    )
                  : h('div', { className: 'wm-bs', style: { paddingLeft: 118 } }, 'Its switch ports are not read: Network of the nodes, on the page of the cluster.')
                : null,
            ),
          )
        : h('p', { className: 'wm-muted', style: { margin: 0 } }, 'No network card read.'),
    ),
    h(
      Acc,
      { id: 'cpu', open, setOpen, title: 'CPU', tag: (x.cpu || '–') + ' vCPU' },
      row('vCPU', x.cpu || '–'),
      row('Power', x.power || '–'),
      row('System', x.os ? x.os.replace(/^(windows|linux):\d*:/i, '') + (x.osby === 'declared' ? ' (declared)' : '') : 'not read'),
      row('Runs on', [x.cluster, x.host].filter(Boolean).join(', ')),
      h('p', { className: 'wm-muted', style: { margin: '6px 0 0' } }, 'Use and 7-day peak: not read from Prism yet.'),
    ),
    h(Acc, { id: 'mem', open, setOpen, title: 'Memory', tag: size(x.mem) }, row('Memory', size(x.mem))),
    h(
      Acc,
      { id: 'disk', open, setOpen, title: 'Storage', tag: nOf(disks.length, 'disk', 'disks') + ' · ' + size(total) },
      disks.length
        ? h(
            'table',
            null,
            h(
              'thead',
              null,
              h(
                'tr',
                null,
                ['Disk', 'Size', 'Container or group'].map((t, i) => h('th', { key: i, scope: 'col' }, t)),
              ),
            ),
            h(
              'tbody',
              null,
              disks.map((d, i) =>
                h(
                  'tr',
                  { key: i },
                  h('th', { scope: 'row', style: { fontWeight: 400, fontFamily: MONO } }, d.name),
                  h('td', null, size(d.size)),
                  h('td', null, d.vg ? 'Volume group ' + d.vg : d.container || '–'),
                ),
              ),
            ),
          )
        : h('p', { className: 'wm-muted', style: { margin: 0 } }, 'No disk read.'),
    ),
    h(
      Acc,
      { id: 'cat', open, setOpen, title: 'Categories', tag: String((x.cats || []).length) },
      (x.cats || []).length
        ? (x.cats || []).map((k) =>
            h(
              'div',
              { key: k.cat, style: { marginBottom: 6 } },
              h('strong', null, k.cat),
              h('div', { className: 'wm-bs' }, k.uses.length ? 'Used by ' + k.uses.join(', ') : 'Used by no policy or plan'),
            ),
          )
        : h('p', { className: 'wm-muted', style: { margin: 0 } }, 'No category.'),
    ),
    h(
      Acc,
      { id: 'tag', open, setOpen, title: 'Tags', tag: x.tags ? 'IT Factory' : 'none' },
      x.tags
        ? [row('Environment', x.tags.env || '–'), row('Description', x.tags.desc || '–')]
        : h('p', { className: 'wm-muted', style: { margin: 0 } }, 'Not a component of IT Factory: no tag of its own.'),
    ),
    h(
      Acc,
      { id: 'sec', open, setOpen, title: 'Security', tag: x.security.length ? x.security.map((p) => p.name).join(', ') : x.secRead ? 'No policy' : 'Not read', warn: !x.security.length },
      x.security.length
        ? x.security.map((p) =>
            h(
              'div',
              { key: p.name, style: { marginBottom: 8 } },
              h('strong', null, p.name),
              ' ',
              h('span', { className: 'wm-chip' }, (p.state || '').toLowerCase() === 'enforce' ? 'Enforced' : (p.state || '').toLowerCase() === 'monitor' ? 'Monitor' : p.state || p.type),
              h(
                'table',
                null,
                h(
                  'tbody',
                  null,
                  p.rules.map((r, i) =>
                    h(
                      'tr',
                      { key: i },
                      h('th', { scope: 'row', style: { fontWeight: 400 } }, r.dir === 'in' ? 'From' : 'To'),
                      h('td', null, r.other || '–'),
                      h('td', { style: { fontFamily: MONO } }, r.ports),
                    ),
                  ),
                ),
              ),
            ),
          )
        : h(
            'p',
            { className: 'wm-muted', style: { margin: 0 } },
            x.secRead ? 'No Flow security policy secures one of its categories: it shows under Only what needs me.' : 'The security policies of its Prism Central are read at its next reading.',
          ),
    ),
    h(
      Acc,
      {
        id: 'prot',
        open,
        setOpen,
        title: 'Protection',
        tag: x.protection.length ? (x.rpoMet === false ? 'RPO missed' : x.rpoMet ? 'RPO met' : 'Protected') : 'Not protected',
        warn: !x.protection.length || x.rpoMet === false,
      },
      x.protection.length
        ? [
            ...x.protection.map((p) =>
              h(
                'div',
                { key: p.name, style: { marginBottom: 6 } },
                h('strong', null, p.name),
                h('div', { className: 'wm-bs' }, [p.kind, p.rpo && 'every ' + p.rpo, p.to.length && 'to ' + p.to.join(', ')].filter(Boolean).join(' · ')),
              ),
            ),
            row('Last copy', x.last ? ago(x.last.at) + ' (' + nOf(x.last.n, 'recovery point', 'recovery points') + ' read)' : 'not read'),
          ]
        : h('p', { className: 'wm-muted', style: { margin: 0 } }, 'No protection policy or domain covers it.'),
    ),
    (x.databases || []).length
      ? h(
          Acc,
          { id: 'db', open, setOpen, title: 'Databases (NDB)', tag: String(x.databases.length) },
          x.databases.map((d) =>
            h(
              'div',
              { key: d.ndb + d.server + d.name, style: { marginBottom: 6 } },
              h('strong', null, d.name),
              dbNames(d) ? h('div', { className: 'wm-bs' }, dbNames(d)) : null, // 2.5d: every name
              h('div', { className: 'wm-bs' }, dbFacts(d)),
              h('div', { className: 'wm-bs' }, 'DB server ' + d.server + ' in ' + d.ndb),
            ),
          ),
        )
      : null,
    h(
      Acc,
      { id: 'dr', open, setOpen, title: 'DR', tag: x.dr.length ? x.dr[0].name : x.drRead ? 'No plan' : 'Not read', warn: !x.dr.length },
      x.dr.length
        ? x.dr.map((p) =>
            h(
              'div',
              { key: p.name, style: { marginBottom: 6 } },
              h('strong', null, p.name),
              h('div', { className: 'wm-bs' }, 'Stage ' + p.stage + ' of ' + p.stages + ' · started by ' + p.by + ' · ' + nOf(p.maps, 'network mapping', 'network mappings')),
            ),
          )
        : h(
            'p',
            { className: 'wm-muted', style: { margin: 0 } },
            x.drRead ? 'No recovery plan starts it. Ask for one in Disaster recovery.' : 'The recovery plans of its Prism Central are read at its next reading.',
          ),
    ),
    openVm ? h('button', { type: 'button', className: 'wm-btn', onClick: openVm }, 'Open the page of this VM') : null,
  );
}

// ---------- Go to (Ctrl K)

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
      call('GET', '/api/map/find?q=' + encodeURIComponent(v)).then(
        (r) => {
          setHits(r);
          setAt(0);
        },
        () => setHits({ hits: [], more: 0 }),
      );
    }, 180);
  };
  const list = hits ? hits.hits : [];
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
        'aria-controls': 'wm-hits',
        'aria-activedescendant': list.length ? 'wm-hit-' + at : undefined,
        placeholder: 'Name, address, VLAN 120, AppType, owner or project',
        value: q,
        onChange: (e) => ask(e.target.value),
        onKeyDown: (e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            setAt(Math.min(list.length - 1, at + 1));
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setAt(Math.max(0, at - 1));
          } else if (e.key === 'Enter' && list[at]) pick(list[at]);
        },
      }),
      h(
        'div',
        { id: 'wm-hits', role: 'listbox', style: { maxHeight: '55vh', overflow: 'auto', padding: '6px 0' } },
        hits && !list.length ? h('p', { className: 'wm-muted', style: { margin: '10px 16px' } }, 'Nothing found that you may open.') : null,
        list.map((x, i) =>
          h(
            'button',
            { key: x.ref, id: 'wm-hit-' + i, role: 'option', type: 'button', className: 'wm-hit', 'aria-selected': i === at, onClick: () => pick(x), onMouseEnter: () => setAt(i) },
            h(
              'span',
              { style: { color: 'var(--m-sel)', display: 'flex' } },
              icon(x.level === 'group' || x.kind === 'Namespace' ? 'group' : iconOf({ kind: x.kind === 'Region' || x.kind === 'Site' || x.kind === 'Rack' ? x.kind.toLowerCase() : x.kind })),
            ),
            h('span', { style: { flex: 1, minWidth: 0 } }, h('span', { className: 'wm-bn' }, x.name), h('span', { className: 'wm-bs' }, [x.kind, x.where].filter(Boolean).join(' · '))),
          ),
        ),
        hits && hits.more ? h('p', { className: 'wm-muted', style: { margin: '6px 16px' } }, hits.more + ' more: type more of the name.') : null,
      ),
    ),
  );
}

// ---------- the map

const LEVELS = [
  ['world', 'World'],
  ['region', 'Region'],
  ['talk', 'Who can talk'],
  ['site', 'Site'],
  ['rack', 'Rack'],
  ['focus', 'Focus'],
  ['k8s', 'Cluster'], // 2.4d: inside a Kubernetes cluster
];

export function WorldMap({ call, admin, nav, setNav, openVm, openCl, openComp }) {
  const n = nav && nav.at ? nav : { at: { lv: 'world' }, back: [], fwd: [], ctx: {} };
  const at = n.at;
  const [got, setGot] = React.useState({ key: '', d: null, err: '' });
  const [theme, setTheme] = React.useState(theme0);
  const [goto, setGoto] = React.useState(false);
  const [by, setBy] = React.useState('auto');
  const [onlyMe, setOnlyMe] = React.useState(false);
  const [depth, setDepth] = React.useState(1);
  const [rev, setRev] = React.useState(0); // read again after a change (2.4d: a namespace given to a team)
  const key = JSON.stringify([at, depth, rev]);
  const data = got.key === key ? got.d : null,
    err = got.key === key ? got.err : '';
  React.useEffect(() => {
    let live = true;
    const url =
      at.lv === 'world'
        ? '/api/map/world'
        : at.lv === 'apps'
          ? '/api/map/apps'
          : at.lv === 'region'
            ? '/api/map/region?id=' + encodeURIComponent(at.id)
            : at.lv === 'talk'
              ? '/api/map/talk?id=' + encodeURIComponent(at.id) + '&by=' + (at.by || 'site')
              : at.lv === 'site'
                ? '/api/map/site?id=' + encodeURIComponent(at.id) + '&view=' + (at.view || 'logical')
                : at.lv === 'rack'
                  ? '/api/map/rack?id=' + encodeURIComponent(at.id)
                  : at.lv === 'group'
                    ? '/api/map/group?key=' + encodeURIComponent(at.key) + '&value=' + encodeURIComponent(at.value)
                    : at.lv === 'k8s'
                      ? '/api/map/k8s?id=' + encodeURIComponent(at.id) + '&view=' + (at.ns ? 'ns' : at.view || 'ns') + (at.ns ? '&ns=' + encodeURIComponent(at.ns) : '')
                      : '/api/map/focus?ref=' + encodeURIComponent(at.ref) + '&depth=' + depth;
    call('GET', url).then(
      (d) => live && setGot({ key, d, err: '' }),
      (e) => live && setGot({ key, d: null, err: e.message || 'This could not be read.' }),
    );
    return () => {
      live = false;
    };
  }, [key]);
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
  // the context: the region, site and rack last seen, so that each level button goes back to them
  const ctx = { ...(n.ctx || {}) };
  if (data && !data.missing) {
    const path = (data.region && data.region.path) || (data.site && data.site.path) || (data.rack && data.rack.path) || (data.center && data.above) || [];
    path.forEach((p) => {
      if (p.kind === 'region' || p.kind === 'site' || p.kind === 'rack') ctx[p.kind] = { id: p.id, name: p.name };
      if (p.id === 'alien-site') ctx.region = { id: 'alien', name: p.name }; // 2.5d: its region has the same name, so the path says it once
    });
    if (data.center) ctx.focus = { ref: data.center.ref, name: data.center.name };
    if (data.cluster) ctx.k8s = { id: data.cluster.id, name: data.cluster.name, full: data.cluster.full };
  }
  // 2.5e: the view of what is shown. A VM is in none: it keeps the one it was opened from
  const side =
    at.lv === 'apps' || (at.lv === 'k8s' && at.ns)
      ? 'application'
      : at.lv === 'focus'
        ? (data && data.center && data.center.view) || (n.ctx || {}).side || 'management'
        : at.lv === 'group'
          ? (n.ctx || {}).side || 'management'
          : 'management';
  ctx.side = side;
  ctx[side] = at; // where to come back to from the other view
  const go = (to) => setNav({ at: to, back: n.back.concat([at]).slice(-40), fwd: [], ctx });
  const back = () => n.back.length && setNav({ at: n.back[n.back.length - 1], back: n.back.slice(0, -1), fwd: [at].concat(n.fwd), ctx });
  const fwd = () => n.fwd.length && setNav({ at: n.fwd[0], back: n.back.concat([at]), fwd: n.fwd.slice(1), ctx });
  const setT = (t) => {
    setTheme(t);
    try {
      localStorage.setItem('itf-map-theme', t);
    } catch (e) {
      /* a browser that keeps nothing: the choice lasts the page */
    }
  };
  const pick = (x) => {
    setGoto(false);
    if (x.level === 'group') {
      const [, k, ...v] = x.ref.split(':');
      go({ lv: 'group', key: k, value: v.join(':') });
    } else if (x.level === 'focus') go({ lv: 'focus', ref: x.ref });
    else if (x.level === 'region') go({ lv: 'region', id: x.ref.slice(2) });
    else if (x.level === 'site') go({ lv: 'site', id: x.ref.slice(2), view: 'logical' });
    else if (x.level === 'rack') go({ lv: 'rack', id: x.ref.slice(2) });
    else if (x.level === 'k8s') go(x.ns ? { lv: 'k8s', id: x.id, view: 'ns', ns: x.ns } : { lv: 'k8s', id: x.id, view: x.view });
  };
  // the breadcrumb: World › the path of what is shown
  const inApp = at.lv === 'apps' || (data && data.center && data.center.view === 'application');
  const crumbs = [inApp ? { name: 'Application', to: { lv: 'apps' } } : { name: 'World', to: { lv: 'world' } }];
  const path = data && !data.missing && !inApp ? (data.region && data.region.path) || (data.site && data.site.path) || (data.rack && data.rack.path) || (data.center && data.above) || [] : [];
  path.forEach((p) => {
    const to =
      p.kind === 'region'
        ? { lv: 'region', id: p.id }
        : p.kind === 'site'
          ? { lv: 'site', id: p.id, view: 'logical' }
          : p.kind === 'rack'
            ? { lv: 'rack', id: p.id }
            : p.ref
              ? { lv: 'focus', ref: p.ref }
              : null;
    crumbs.push({ name: p.name, to });
  });
  if (data && data.center) crumbs.push({ name: data.center.name, to: null });
  if (at.lv === 'talk') crumbs.push({ name: 'Who can talk', to: null });
  if (at.lv === 'group') crumbs.push({ name: at.key + ' ' + at.value, to: null });
  if (at.lv === 'k8s' && data && data.cluster) {
    crumbs.push({ name: data.cluster.name, to: at.ns ? { lv: 'k8s', id: at.id, view: 'ns' } : null });
    if (at.ns) crumbs.push({ name: at.ns, to: null });
  }
  const lvTo = (lv) =>
    lv === 'world'
      ? { lv }
      : lv === 'region' && ctx.region
        ? { lv, id: ctx.region.id }
        : lv === 'talk' && ctx.region
          ? { lv, id: ctx.region.id, by: 'site' }
          : lv === 'site' && ctx.site
            ? { lv, id: ctx.site.id, view: 'logical' }
            : lv === 'rack' && ctx.rack && admin
              ? { lv, id: ctx.rack.id }
              : lv === 'focus' && ctx.focus
                ? { lv, ref: ctx.focus.ref }
                : lv === 'k8s' && ctx.k8s
                  ? { lv, id: ctx.k8s.id, view: ctx.k8s.full ? 'nodes' : 'ns' }
                  : null;
  const seg = (items, cur, setter, label) =>
    h(
      'div',
      { className: 'wm-seg', role: 'group', 'aria-label': label },
      items.map(([v, t]) => h('button', { key: v, type: 'button', 'aria-pressed': cur === v, onClick: () => setter(v) }, t)),
    );
  let body;
  if (err) body = h('p', { role: 'alert', style: { margin: 0 } }, err);
  else if (!data) body = h('p', { className: 'wm-muted', role: 'status' }, 'Reading the map…');
  else if (at.lv === 'world') body = h(WorldLevel, { d: data, go, onlyMe });
  else if (at.lv === 'region') body = h(RegionLevel, { d: data, go, onlyMe });
  else if (at.lv === 'talk') body = h(TalkLevel, { d: data });
  else if (at.lv === 'site') body = h(SiteLevel, { d: data, go, onlyMe });
  else if (at.lv === 'rack') body = h(RackLevel, { d: data, go });
  else if (at.lv === 'group') body = h(GroupLevel, { d: data, go });
  else if (at.lv === 'apps') body = h(AppsLevel, { d: data, go });
  else if (at.lv === 'k8s')
    body = null; // 2.4d: K8sLevel draws its canvas and its panel (below)
  else if (data.missing) body = h('p', { className: 'wm-muted', style: { margin: 0 } }, 'This is not here any more, or it is not for you.');
  else body = h(data.app ? AppFocus : FocusLevel, { key: data.center.ref, d: data, go, by, onlyMe, openCl, openComp });
  const c = data && data.center;
  // 2.5e: in the Application view the thing in the middle says it all, and the four columns take the whole width
  const panel =
    data && data.app
      ? null
      : c && c.kind === 'VM' && c.details
        ? h(VmPanel, { key: c.ref, c, go, openVm: openVm ? () => openVm(c.ref) : null })
        : c && c.details
          ? h(
              'div',
              { style: { display: 'flex', flexDirection: 'column', gap: 8 } },
              h('h3', { className: 'wm-h' }, c.name),
              h('p', { style: { margin: 0 } }, [c.details.kind, c.details.env, c.details.team && 'team ' + c.details.team].filter(Boolean).join(' · ')),
              c.details.desc ? h('p', { className: 'wm-muted', style: { margin: 0 } }, c.details.desc) : null,
              (c.details.ips || []).length ? h('p', { style: { margin: 0, fontFamily: MONO, fontSize: 13 } }, c.details.fqdns.concat(c.details.ips).join('\n')) : null,
              c.details.cap
                ? h(
                    'div',
                    { style: { display: 'flex', flexDirection: 'column', gap: 4 } },
                    h('span', { className: 'wm-bs' }, 'CPU ' + (c.details.cap.cpuPct !== null && c.details.cap.cpuPct !== undefined ? c.details.cap.cpuPct + '%' : '–')),
                    bar(c.details.cap.cpuPct),
                    h('span', { className: 'wm-bs' }, 'Memory ' + size(c.details.cap.memUsed) + ' of ' + size(c.details.cap.mem)),
                    bar(c.details.cap.mem ? Math.round((100 * (c.details.cap.memUsed || 0)) / c.details.cap.mem) : null),
                    h('span', { className: 'wm-bs' }, 'Storage ' + size(c.details.cap.stoUsed) + ' of ' + size(c.details.cap.sto)),
                    bar(c.details.cap.sto ? Math.round((100 * (c.details.cap.stoUsed || 0)) / c.details.cap.sto) : null),
                  )
                : null,
              c.details.vms !== undefined ? h('p', { style: { margin: 0 } }, nOf(c.details.vms, 'VM', 'VMs') + (admin ? '' : ' of yours')) : null,
              (c.details.ndb || []).length // 2.5d: the databases of an NDB server, with every name and their VM
                ? h(
                    'div',
                    { role: 'list', 'aria-label': 'Databases', style: { display: 'flex', flexDirection: 'column', gap: 8 } },
                    h('strong', null, nOf(c.details.ndb.length, 'database', 'databases')),
                    c.details.ndb.length > 40 ? h('p', { className: 'wm-muted', style: { margin: 0 } }, 'The first 40 here. Its page lists them all.') : null,
                    c.details.ndb
                      .slice(0, 40)
                      .map((x) =>
                        h(
                          'div',
                          { key: x.name + x.on.join(), role: 'listitem' },
                          h('strong', { style: { fontWeight: 600 } }, x.name),
                          dbNames(x) ? h('div', { className: 'wm-bs' }, dbNames(x)) : null,
                          h('div', { className: 'wm-bs' }, [x.engine, x.status, 'on ' + x.on.join(', ')].filter(Boolean).join(' · ')),
                        ),
                      ),
                  )
                : null,
            )
          : null;
  return h(
    'section',
    { className: 'wm', 'data-map': theme, 'aria-label': 'The map of the whole company' },
    h(
      'div',
      { className: 'wm-top' },
      h(
        'div',
        { className: 'wm-row' },
        h('button', { type: 'button', className: 'wm-btn', onClick: back, disabled: !n.back.length, 'aria-label': 'Back' }, icon('back')),
        h('button', { type: 'button', className: 'wm-btn', onClick: fwd, disabled: !n.fwd.length, 'aria-label': 'Forward' }, icon('fwd')),
        h(
          'nav',
          { 'aria-label': 'Where you are', style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 2, flex: 1, minWidth: 200 } },
          crumbs.map((x, i) =>
            h(
              React.Fragment,
              { key: i },
              i ? h('span', { 'aria-hidden': true, style: { color: 'var(--m-muted)' } }, '›') : null,
              h(
                'button',
                { type: 'button', className: 'wm-crumb', 'aria-current': i === crumbs.length - 1 ? 'page' : undefined, onClick: x.to && i < crumbs.length - 1 ? () => go(x.to) : undefined },
                x.name,
              ),
            ),
          ),
        ),
        h(
          'button',
          { type: 'button', className: 'wm-btn', onClick: () => setGoto(true), 'aria-keyshortcuts': 'Control+K' },
          icon('search'),
          'Go to',
          h('span', { className: 'wm-chip', style: { fontFamily: MONO } }, 'Ctrl K'),
        ),
        seg(
          [
            ['dark', 'Dark'],
            ['day', 'Day'],
          ],
          theme,
          setT,
          'Look of the map',
        ),
      ),
      h(
        'div',
        { className: 'wm-row' },
        seg(
          [
            ['management', 'Management'],
            ['application', 'Application'],
          ],
          side,
          // a click on the view that shows goes to its start
          (v) => go(v === side ? { lv: v === 'application' ? 'apps' : 'world' } : (n.ctx || {})[v] || { lv: v === 'application' ? 'apps' : 'world' }),
          'View',
        ),
        h(
          'div',
          { className: 'wm-seg', role: 'group', 'aria-label': 'Level' },
          LEVELS.filter(([lv]) => lv !== 'rack' || admin).map(([lv, t]) => {
            const to = lvTo(lv);
            return h('button', { key: lv, type: 'button', 'aria-pressed': at.lv === lv, disabled: !to, onClick: () => to && go(to) }, t);
          }),
        ),
        at.lv === 'site' && admin
          ? seg(
              [
                ['logical', 'Logical'],
                ['physical', 'Physical'],
              ],
              at.view || 'logical',
              (v) => go({ ...at, view: v }),
              'View of the site',
            )
          : null,
        at.lv === 'k8s' && data && data.cluster
          ? seg((data.cluster.full ? [['nodes', 'Nodes']] : []).concat([['ns', 'Namespaces']]), at.ns ? 'ns' : at.view || 'ns', (v) => go({ lv: 'k8s', id: at.id, view: v }), 'View of the cluster')
          : null,
        at.lv === 'talk'
          ? seg(
              [
                ['site', 'Between sites'],
                ['env', 'Between environments'],
              ],
              at.by || 'site',
              (v) => go({ ...at, by: v }),
              'Who can talk',
            )
          : null,
        at.lv === 'focus'
          ? seg(
              [
                [1, '1 step'],
                [2, '2 steps'],
              ],
              depth,
              setDepth,
              'Depth',
            )
          : null,
        at.lv === 'focus'
          ? h(
              'label',
              { className: 'wm-btn', style: { fontWeight: 500 } },
              'Group by',
              h(
                'select',
                { value: by, onChange: (e) => setBy(e.target.value), style: { font: 'inherit', background: 'transparent', color: 'inherit', border: 0 } },
                GROUPS.map(([v, t]) => h('option', { key: v, value: v }, t)),
              ),
            )
          : null,
        ['world', 'region', 'site', 'focus'].includes(at.lv) || (at.lv === 'k8s' && !at.ns)
          ? h(
              'button',
              { type: 'button', className: 'wm-btn', 'aria-pressed': onlyMe, onClick: () => setOnlyMe(!onlyMe), style: onlyMe ? { background: 'var(--m-sel)', color: 'var(--m-bg)' } : null },
              'Only what needs me',
            )
          : null,
      ),
    ),
    h(
      'div',
      { className: 'wm-body' },
      at.lv === 'k8s' && data && !err
        ? h(K8sLevel, { key, d: data, at, go, onlyMe, call, openVm, reload: () => setRev(rev + 1) })
        : [h('div', { className: 'wm-canvas', key: key }, body), panel ? h('aside', { key: 'side', className: 'wm-side', 'aria-label': 'Details' }, panel) : null],
    ),
    goto ? h(GoTo, { call, close: () => setGoto(false), pick }) : null,
  );
}
// 2.4a: the Security map draws its lines the same way, with the same colours (src/security.js)
export { Wires, icon as mapIcon, theme0, bar as mapBar, size };
