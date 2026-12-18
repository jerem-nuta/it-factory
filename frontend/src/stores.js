// 2.3c: the Storage page and the Backup and replication page (Jerem, 17 December 08:12). Both read one answer from the server,
// already cut for the person (itfactory/stores.py): admins see every container and policy with their capacity; anyone else
// the containers, policies and copies of their own VMs.
import React from 'react';
import { NotUsed, useUnused } from './kit.js';

const h = React.createElement;
const C = {
  navy: '#101a3a',
  blue: '#2346e8',
  line: '#dce1ee',
  soft: '#eef1f8',
  pale: '#f6f8fd',
  grey: '#55607f',
  red: '#9b1219',
  redBg: '#fde8e6',
  amber: '#7a4d00',
  amberBg: '#fff4d6',
  green: '#14532d',
  greenBg: '#dff3e4',
};
const MONO = "'JetBrains Mono', Consolas, monospace";
const LEVEL = { ok: [C.green, C.greenBg], warn: [C.amber, C.amberBg], bad: [C.red, C.redBg], '': [C.navy, C.soft] };
const pill = (lv, t) =>
  h(
    'span',
    {
      style: {
        display: 'inline-flex',
        minHeight: 26,
        alignItems: 'center',
        padding: '0 10px',
        borderRadius: 999,
        fontSize: 13,
        fontWeight: 650,
        color: LEVEL[lv][0],
        background: LEVEL[lv][1],
        whiteSpace: 'nowrap',
      },
    },
    t,
  );
const size = (b) => {
  if (b === null || b === undefined) return '–';
  const t = b / 1099511627776;
  return t >= 1 ? (Math.round(t * 10) / 10).toLocaleString('en-US') + ' TiB' : Math.round(b / 1073741824).toLocaleString('en-US') + ' GiB';
};
const bar = (p) =>
  p === null || p === undefined
    ? null
    : h(
        'span',
        { role: 'img', 'aria-label': p + '% used', style: { display: 'block', height: 6, borderRadius: 3, background: C.soft, overflow: 'hidden', marginTop: 4 } },
        h('span', { style: { display: 'block', height: '100%', width: Math.min(100, p) + '%', background: p >= 95 ? '#d64545' : p >= 85 ? '#b7791f' : '#1f9d68' } }),
      );
const ago = (iso) => {
  const t = Date.parse(iso || '');
  if (isNaN(t)) return '';
  const m = Math.round((Date.now() - t) / 60000);
  return m < 60 ? m + ' min ago' : m < 2880 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' days ago';
};
const muted = (t) => h('p', { style: { margin: 0, color: C.grey, maxWidth: '80ch' } }, t);
const h2 = (t) => h('h2', { style: { margin: 0, fontSize: 20, fontWeight: 650 } }, t);

// a table whose columns sort on a click of their title: cols [[title, width, value(row) for sorting, cell(row)]]; more(row): what opens under a line
function Sorted({ rows, cols, min, keyOf, initial, more }) {
  const [by, setBy] = React.useState(initial || null);
  const list = by
    ? rows.slice().sort((a, b) => {
        const x = cols[by.i][2](a),
          y = cols[by.i][2](b);
        return (x < y ? -1 : x > y ? 1 : 0) * by.dir;
      })
    : rows;
  return h(
    'div',
    { style: { overflowX: 'auto' } },
    h(
      'table',
      { style: { width: '100%', minWidth: min || 760, borderCollapse: 'collapse' } },
      h(
        'thead',
        null,
        h(
          'tr',
          null,
          cols.map(([t, w], i) =>
            h(
              'th',
              {
                key: i,
                scope: 'col',
                'aria-sort': by && by.i === i ? (by.dir > 0 ? 'ascending' : 'descending') : undefined,
                style: { width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line },
              },
              h(
                'button',
                {
                  type: 'button',
                  onClick: () => setBy({ i, dir: by && by.i === i ? -by.dir : 1 }),
                  style: { border: 0, background: 'transparent', padding: 0, font: 'inherit', color: 'inherit', cursor: 'pointer' },
                },
                t + (by && by.i === i ? (by.dir > 0 ? ' ▲' : ' ▼') : ''),
              ),
            ),
          ),
        ),
      ),
      h(
        'tbody',
        null,
        list.map((r, k) => {
          const under = more ? more(r) : null;
          return h(
            React.Fragment,
            { key: keyOf ? keyOf(r) : k },
            h(
              'tr',
              null,
              cols.map(([, , , cell], i) =>
                h(
                  i ? 'td' : 'th',
                  {
                    key: i,
                    scope: i ? undefined : 'row',
                    style: { padding: 10, borderBottom: under ? 0 : '1px solid ' + C.line, verticalAlign: 'top', textAlign: 'left', fontWeight: i ? 400 : 600 },
                  },
                  cell(r),
                ),
              ),
            ),
            under ? h('tr', null, h('td', { colSpan: cols.length, style: { padding: '0 10px 16px', borderBottom: '1px solid ' + C.line } }, under)) : null,
          );
        }),
      ),
    ),
  );
}

function useRead(call, path, rev) {
  const [d, setD] = React.useState(null);
  React.useEffect(() => {
    call('GET', path).then(setD, (e) => setD({ err: e.message }));
  }, [rev]);
  return d;
}

// 2.5d (Jerem, 18 December 19:36): "a default classification by prism central 1 / cluster1 / storage ... and you can order by name cluster , storage
// name and so on". Grouped: what manages the clusters, its clusters, their containers or datastores. A column orders the clusters inside their
// manager and the containers inside their cluster. And 19:37: "click on the storage then it brings the list of the vms".
const VALUE = {
  name: (r) => (r.name || '').toLowerCase(),
  vms: (r) => r.vms || 0,
  used: (r) => (r.used === undefined ? r.mine || 0 : r.used || 0),
  size: (r) => (r.sto === undefined ? r.max || 0 : r.sto || 0),
  full: (r) => r.pct || 0,
};
const order = (rows, by) =>
  rows.slice().sort((a, b) => {
    const x = VALUE[by.k](a),
      y = VALUE[by.k](b),
      n = (a.name || '').toLowerCase() < (b.name || '').toLowerCase() ? -1 : 1;
    return x < y ? -by.dir : x > y ? by.dir : n;
  });
const how = (r) =>
  r.type
    ? [r.type, r.shared === false ? 'local to a host' : r.type === 'vSAN' ? '' : 'shared', r.nas && 'from ' + r.nas].filter(Boolean).join(', ')
    : ['RF ' + (r.rf || '–'), r.comp ? 'compression' : '', r.dedup && r.dedup !== 'NONE' && r.dedup !== 'OFF' ? 'dedup' : '', r.ec && r.ec !== 'OFF' && r.ec !== 'NONE' ? 'EC-X' : '']
        .filter(Boolean)
        .join(', ');
const full = (r) => [r.pct === null || r.pct === undefined ? '–' : pill(r.level, r.pct + '%'), bar(r.pct)];
const nOf = (n, one, many) => n.toLocaleString('en-US') + ' ' + (n === 1 ? one : many);
const boxKey = (r) => r.cl + '/' + r.name;

// the VMs that have a disk in one container or datastore, under its line
function Stored({ call, r, openVm, admin }) {
  const [d, setD] = React.useState(null);
  React.useEffect(() => {
    call('GET', '/api/storage/vms?cl=' + encodeURIComponent(r.cl) + '&name=' + encodeURIComponent(r.name)).then(setD, (e) => setD({ err: e.message }));
  }, [r.cl, r.name]);
  const wrap = (...kids) => h('div', { style: { display: 'flex', flexDirection: 'column', gap: 10, padding: 16, borderRadius: 14, background: C.pale } }, ...kids);
  if (!d) return wrap(h('p', { role: 'status', style: { margin: 0, color: C.grey } }, 'Reading its VMs…'));
  if (d.err) return wrap(h('p', { role: 'alert', style: { margin: 0 } }, d.err));
  if (!d.vms.length)
    return wrap(muted('No VM has a disk in ' + r.name + ' on ' + r.cluster + '.' + (r.used > 1073741824 ? ' It holds ' + size(r.used) + ': images, volume groups or recovery points.' : '')));
  return wrap(
    h('div', { style: { fontWeight: 600 } }, nOf(d.vms.length, 'VM', 'VMs') + (admin ? '' : ' of yours') + ' in ' + r.name + ' on ' + r.cluster),
    h(
      'div',
      { style: { maxHeight: 420, overflow: 'auto', background: '#fff', borderRadius: 10 } },
      h(Sorted, {
        rows: d.vms,
        min: 520,
        keyOf: (v) => v.ref,
        initial: { i: 0, dir: 1 },
        cols: [
          ['VM', '30%', (v) => v.n.toLowerCase(), (v) => (openVm ? link(v.n, () => openVm(v.ref)) : v.n)],
          ['Power', '10%', (v) => v.p, (v) => (v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p || '–')],
          ['System', '18%', (v) => v.os || '~', (v) => v.os || '–'],
          ['Disks here', '26%', (v) => v.disks.length, (v) => h('span', { style: { fontSize: 14 } }, v.disks.map((x) => x.disk + ' (' + size(x.size) + ')').join(', '))],
          ['In all', '16%', (v) => v.size, (v) => size(v.size)],
        ],
      }),
    ),
  );
}

function StorageTree({ d, by, setBy, shown, setShown, call, openVm, mark }) {
  const cols = d.admin
    ? [
        ['name', 'Name', '32%'],
        ['vms', 'VMs', '8%'],
        ['used', 'Used', '13%'],
        ['size', 'Size', '13%'],
        ['full', 'Full', '14%'],
        ['', 'How', '20%'],
      ]
    : [
        ['name', 'Name', '50%'],
        ['vms', 'Your VMs', '20%'],
        ['used', 'Your disks there', '30%'],
      ];
  const td = (kids, o = {}) =>
    h(
      o.th ? 'th' : 'td',
      { key: o.k, scope: o.th ? 'row' : undefined, style: { padding: '9px 10px', borderBottom: '1px solid ' + C.line, verticalAlign: 'top', textAlign: 'left', fontWeight: 400, ...o.s } },
      kids,
    );
  // the clusters of each manager; a user who may not see it has the clusters alone
  const clusters = d.admin ? d.clusters : [...new Map(d.containers.map((r) => [r.cl, { id: r.cl, name: r.cluster, pc: r.pc, site: r.site, over: [] }])).values()];
  const tops = new Map();
  clusters.forEach((c) => {
    const o = (c.over || [])[0] || { name: c.pc || '', kind: '' };
    const g = tops.get(o.name) || { name: o.name, kind: o.kind, clusters: [] };
    g.clusters.push(c);
    tops.set(o.name, g);
  });
  const groups = [...tops.values()].sort((a, b) => (!a.name ? 1 : !b.name ? -1 : a.name.toLowerCase() < b.name.toLowerCase() ? -1 : 1));
  const alone = groups.length === 1 && !groups[0].name;
  const sum = (xs, k) => (xs.some((x) => x[k] !== null && x[k] !== undefined) ? xs.reduce((n, x) => n + (x[k] || 0), 0) : null);
  const cell = (r, k) => (k === 'vms' ? String(r.vms || 0) : k === 'used' ? size(d.admin ? r.used : r.mine) : k === 'size' ? size(r.sto === undefined ? r.max : r.sto) : k === 'full' ? full(r) : '');
  const lines = [];
  groups.forEach((g) => {
    if (!alone) {
      const sto = sum(g.clusters, 'sto'),
        used = sum(g.clusters, 'used'),
        p = sto ? Math.round((100 * used) / sto) : null,
        t = { vms: sum(g.clusters, 'vms'), used, sto, pct: p, level: p === null ? '' : p >= 95 ? 'bad' : p >= 85 ? 'warn' : 'ok' };
      lines.push(
        h(
          'tr',
          { key: 'g' + g.name, style: { background: C.soft } },
          td(
            [
              h('span', { key: 1, style: { fontWeight: 700, fontSize: 17 } }, g.name || 'No Prism Central'),
              h('div', { key: 2, style: { color: C.grey, fontSize: 13 } }, [g.kind, nOf(g.clusters.length, 'cluster', 'clusters')].filter(Boolean).join(' · ')),
            ],
            { th: 1, k: 'n' },
          ),
          cols.slice(1).map(([k], i) => td(d.admin ? cell(t, k) : '', { k: i })),
        ),
      );
    }
    order(g.clusters, d.admin ? by : { k: 'name', dir: by.k === 'name' ? by.dir : 1 }).forEach((c) => {
      const boxes = order(
        d.containers.filter((r) => r.cl === c.id),
        by,
      );
      lines.push(
        h(
          'tr',
          { key: 'c' + c.id },
          td(
            [
              h('span', { key: 1, style: { fontWeight: 650 } }, c.name),
              h(
                'div',
                { key: 2, style: { color: C.grey, fontSize: 13 } },
                [c.kind, (c.over || [])[1] && 'under ' + c.over[1].name, c.site, c.vgn ? nOf(c.vgn, 'volume group', 'volume groups') : ''].filter(Boolean).join(' · '),
              ),
            ],
            { th: 1, k: 'n', s: { paddingLeft: alone ? 10 : 30 } },
          ),
          cols.slice(1).map(([k], i) => td(d.admin ? cell(c, k) : '', { k: i, s: { fontWeight: 600 } })),
        ),
      );
      if (!boxes.length && d.admin)
        lines.push(
          h(
            'tr',
            { key: 'e' + c.id },
            td(h('span', { style: { color: C.grey, fontSize: 14 } }, 'No container or datastore read yet.'), { k: 1, s: { paddingLeft: alone ? 34 : 54 } }),
            td('', { k: 2, s: {} }),
            cols.length > 2 ? h('td', { colSpan: cols.length - 2, style: { borderBottom: '1px solid ' + C.line } }) : null,
          ),
        );
      boxes.forEach((r) => {
        const on = shown === boxKey(r);
        lines.push(
          h(
            'tr',
            { key: 'b' + boxKey(r) },
            td(
              h(
                React.Fragment,
                null,
                link(r.name, () => setShown(on ? '' : boxKey(r)), { open: on, aria: 'The VMs in ' + r.name + ' on ' + r.cluster }),
                mark(r),
              ),
              { th: 1, k: 'n', s: { paddingLeft: alone ? 34 : 54, ...(on ? { borderBottom: 0 } : {}) } },
            ),
            cols.slice(1).map(([k], i) => td(k ? cell(r, k) : h('span', { style: { fontSize: 14 } }, how(r)), { k: i, s: on ? { borderBottom: 0 } : {} })),
          ),
        );
        if (on)
          lines.push(
            h(
              'tr',
              { key: 'v' + boxKey(r) },
              h('td', { colSpan: cols.length, style: { padding: '4px 10px 16px ' + (alone ? 34 : 54) + 'px', borderBottom: '1px solid ' + C.line } }, h(Stored, { call, r, openVm, admin: d.admin })),
            ),
          );
      });
    });
  });
  return h(
    'div',
    { style: { overflowX: 'auto' } },
    h(
      'table',
      { style: { width: '100%', minWidth: d.admin ? 820 : 520, borderCollapse: 'collapse' } },
      h(
        'thead',
        null,
        h(
          'tr',
          null,
          cols.map(([k, t, w], i) =>
            h(
              'th',
              {
                key: i,
                scope: 'col',
                'aria-sort': k && by.k === k ? (by.dir > 0 ? 'ascending' : 'descending') : undefined,
                style: { width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line },
              },
              k
                ? h(
                    'button',
                    {
                      type: 'button',
                      onClick: () => setBy({ k, dir: by.k === k ? -by.dir : k === 'name' ? 1 : -1 }),
                      style: { border: 0, background: 'transparent', padding: 0, font: 'inherit', color: 'inherit', cursor: 'pointer' },
                    },
                    t + (by.k === k ? (by.dir > 0 ? ' ▲' : ' ▼') : ''),
                  )
                : t,
            ),
          ),
        ),
      ),
      h('tbody', null, lines),
    ),
  );
}

export function StorageView({ call, openVm }) {
  const d = useRead(call, '/api/storage');
  const idle = useUnused(call, !!d && !!d.admin),
    mark = (r) => h(NotUsed, { rows: idle, what: 'container', is: (x) => x.cl === r.cl && x.name === r.name });
  const [view, setView] = React.useState('tree'),
    [by, setBy] = React.useState({ k: 'name', dir: 1 }),
    [shown, setShown] = React.useState(''),
    [q, setQ] = React.useState('');
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading the storage…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  const alert = d.containers.filter((x) => x.level === 'warn' || x.level === 'bad').concat(d.clusters.filter((x) => x.level === 'warn' || x.level === 'bad').map((x) => ({ ...x, cluster: '' })));
  const w = q.trim().toLowerCase();
  const containers = d.containers.filter((r) => !w || [r.name, r.cluster, r.pc, r.site, r.type].join(' ').toLowerCase().includes(w));
  const seen = w ? { ...d, containers, clusters: d.clusters.filter((c) => containers.some((r) => r.cl === c.id) || [c.name, c.pc, c.site, c.kind].join(' ').toLowerCase().includes(w)) } : d;
  const any = seen.clusters.length || seen.containers.length;
  const tab = (v, t) =>
    h(
      'button',
      {
        type: 'button',
        'aria-pressed': view === v,
        onClick: () => setView(v),
        style: { minHeight: 40, padding: '0 16px', border: 0, borderRadius: 10, font: 'inherit', fontWeight: 600, cursor: 'pointer', background: view === v ? '#fff' : 'transparent', color: C.navy },
      },
      t,
    );
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 22 } },
    alert.length
      ? h(
          'p',
          { role: 'alert', style: { margin: 0, padding: 12, borderRadius: 12, background: C.amberBg, color: C.amber } },
          alert.map((x) => x.name + (x.cluster ? ' on ' + x.cluster : '') + ' is ' + x.pct + '% full').join('; ') + '.',
        )
      : null,
    d.admin ? null : muted('Where your VMs keep their disks. The capacity is seen by admins.'),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', justifyContent: 'space-between' } },
      h('input', {
        type: 'search',
        'aria-label': 'Find a storage, a cluster or a Prism Central',
        placeholder: 'Find a storage, a cluster or a Prism Central',
        value: q,
        onChange: (e) => setQ(e.target.value),
        style: { flex: '0 1 380px', minHeight: 46, padding: '0 14px', border: '1px solid ' + C.line, borderRadius: 12, font: 'inherit', background: '#fff' },
      }),
      d.admin
        ? h(
            'div',
            { role: 'group', 'aria-label': 'How it is shown', style: { display: 'flex', gap: 4, padding: 4, borderRadius: 12, background: C.soft } },
            tab('tree', 'By Prism Central'),
            tab('list', 'List'),
          )
        : null,
    ),
    !any
      ? muted(w ? 'Nothing found.' : 'No container read yet: they come with each reading of a Prism Central or a vCenter.')
      : view === 'tree' || !d.admin
        ? h(StorageTree, { d: seen, by, setBy, shown, setShown, call, openVm, mark })
        : h(Sorted, {
            rows: seen.containers,
            min: 900,
            keyOf: boxKey,
            more: (r) => (shown === boxKey(r) ? h(Stored, { call, r, openVm, admin: d.admin }) : null),
            cols: [
              ['Prism Central', '15%', (r) => r.pc.toLowerCase(), (r) => h('span', { style: { fontWeight: 400 } }, r.pc || '–')],
              ['Cluster', '15%', (r) => r.cluster.toLowerCase(), (r) => r.cluster + (r.site ? ' · ' + r.site : '')],
              [
                'Storage',
                '20%',
                (r) => r.name.toLowerCase(),
                (r) =>
                  h(
                    React.Fragment,
                    null,
                    link(r.name, () => setShown(shown === boxKey(r) ? '' : boxKey(r)), { open: shown === boxKey(r), aria: 'The VMs in ' + r.name + ' on ' + r.cluster }),
                    mark(r),
                  ),
              ],
              ['VMs', '7%', (r) => r.vms, (r) => String(r.vms)],
              ['Used', '10%', (r) => r.used || 0, (r) => size(r.used)],
              ['Size', '10%', (r) => r.max || 0, (r) => size(r.max)],
              ['Full', '11%', (r) => r.pct || 0, full],
              ['How', '12%', how, (r) => h('span', { style: { fontSize: 14 } }, how(r))],
            ],
          }),
    d.admin && d.arrays.length
      ? h(
          'section',
          { 'aria-label': 'Storage components', style: { display: 'flex', flexDirection: 'column', gap: 10 } },
          h2('Storage arrays, object storage and backup'),
          h(Sorted, {
            rows: d.arrays,
            keyOf: (r) => r.ref,
            cols: [
              ['Name', '26%', (r) => r.name, (r) => r.name],
              ['Type', '22%', (r) => r.kind, (r) => r.kind],
              ['Site', '18%', (r) => r.site, (r) => r.site || '–'],
              ['Addresses', '22%', (r) => r.ips.join(' '), (r) => h('span', { style: { fontFamily: MONO, fontSize: 13 } }, r.ips.join(', ') || '–')],
              ['Team', '12%', (r) => r.team, (r) => r.team || '–'],
            ],
          }),
        )
      : null,
  );
}

const DUR = [
  [86400, 'day'],
  [3600, 'hour'],
  [60, 'minute'],
];
// 5400 is 1 hour 30 minutes; the two biggest parts are enough
const long = (sec) => {
  let left = Math.max(0, Math.round(sec));
  const out = [];
  for (const [n, w] of DUR) {
    const k = Math.floor(left / n);
    left -= k * n;
    if (k) out.push(k + ' ' + w + (k > 1 ? 's' : ''));
  }
  return out.slice(0, 2).join(' ') || 'less than a minute';
};
const day = (iso) => {
  const t = Date.parse(iso || '');
  return isNaN(t) ? '' : new Date(t).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
};
const link = (t, onClick, o = {}) =>
  h(
    'button',
    {
      type: 'button',
      onClick,
      disabled: o.off,
      'aria-expanded': o.open,
      'aria-label': o.aria,
      style: {
        border: 0,
        background: 'transparent',
        padding: 0,
        font: 'inherit',
        fontWeight: 'inherit',
        color: o.plain ? 'inherit' : C.blue,
        textDecoration: 'underline',
        textUnderlineOffset: 3,
        textAlign: 'left',
        cursor: 'pointer',
      },
    },
    t,
  );

// 2.5a (Jerem, 18 December 14:57: "When this occurs can we open a link to have a details ?"): the VMs of one protection policy, each with its
// newest copy, how old it was when its Prism Central was read, and how late that is
function PolicyDetails({ p, vms, admin, openVm, onMap, again, busy }) {
  const most = (p.rpoSec || 0) * 1.5;
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 12, padding: 16, borderRadius: 14, background: C.pale } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: '6px 14px', alignItems: 'center' } },
      h('span', null, p.read.length ? p.read.map((r) => r.pc + ' was read on ' + day(r.at)).join(', ') + '.' : 'Its Prism Central was not read yet.'),
      admin && p.read.length ? link(busy ? 'Reading…' : 'Read it again', () => again(p.read.map((r) => r.id)), { off: busy }) : null,
    ),
    vms.length
      ? h(Sorted, {
          rows: vms,
          keyOf: (r) => r.ref,
          min: 820,
          cols: [
            [
              'VM',
              '20%',
              (r) => r.n,
              (r) => [
                h(
                  React.Fragment,
                  { key: 'v' },
                  link(r.n, () => openVm(r.ref)),
                ),
                h(
                  'div',
                  { key: 'm', style: { fontSize: 13, fontWeight: 400 } },
                  link('On the map', () => onMap(r.ref), { aria: r.n + ' on the map' }),
                ),
              ],
            ],
            ['Runs on', '14%', (r) => r.on, (r) => r.on],
            ['Newest copy', '20%', (r) => r.last, (r) => day(r.last) || 'none seen'],
            ['How old it was then', '17%', (r) => r.age ?? -1, (r) => (r.age === null ? '–' : long(r.age))],
            ['Copies kept', '10%', (r) => r.points, (r) => String(r.points || '–')],
            ['Kept on', '9%', (r) => r.where.join(), (r) => r.where.join(', ') || '–'],
            [
              'RPO',
              '10%',
              (r) => (r.met === false ? 0 : r.met ? 2 : 1),
              (r) =>
                r.met === false
                  ? h(
                      'div',
                      { style: { display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'flex-start' } },
                      pill('bad', 'missed'),
                      h('span', { style: { fontSize: 13, color: C.red } }, long(r.age - p.rpoSec) + ' late'),
                    )
                  : r.met
                    ? pill('ok', 'met')
                    : pill('', r.last ? 'no RPO' : 'no copy seen'),
            ],
          ],
        })
      : muted(p.cats.length ? 'No VM has ' + p.cats.join(' or ') + ': this policy copies nothing.' : 'This policy has no category: it copies nothing.'),
    p.missed
      ? muted(
          'Missed: the newest copy was more than ' +
            long(most) +
            ' old when Prism Central was read (the RPO, ' +
            p.rpo +
            ', and half of it again). Look at the replication tasks of this VM in Prism Central, and at the link between the two clusters.',
        )
      : null,
  );
}

export function BackupsView({ call, openVm, onMap }) {
  const [rev, setRev] = React.useState(0),
    [open, setOpen] = React.useState(''),
    [busy, setBusy] = React.useState(false),
    [bad, setBad] = React.useState('');
  const d = useRead(call, '/api/backups', rev);
  const idle = useUnused(call, !!d && !!d.admin);
  const again = async (ids) => {
    setBusy(true);
    setBad('');
    for (const id of ids) {
      const r = await call('POST', '/api/components/' + id + '/prism/read').catch((e) => ({ ok: false, error: e.message }));
      if (!r.ok) setBad(r.error || 'The reading failed.');
    }
    setRev((n) => n + 1);
    setBusy(false);
  };
  const turn = (r) => () => setOpen(open === r.name ? '' : r.name);
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading the copies…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  const met = (r) => (r.met === true ? pill('ok', 'RPO met') : r.met === false ? pill('bad', 'RPO missed') : pill('', !r.read ? 'not read' : r.last ? 'no RPO' : 'no copy seen'));
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 22 } },
    d.read ? null : muted('The recovery points of each VM come with the next reading of each Prism Central: until then the last copy is not known.'),
    bad ? h('p', { role: 'alert', style: { margin: 0, padding: 12, borderRadius: 12, background: C.redBg, color: C.red } }, bad) : null,
    h(
      'section',
      { 'aria-label': 'Protection policies', style: { display: 'flex', flexDirection: 'column', gap: 10 } },
      h2('Protection policies'),
      d.policies.length
        ? h(Sorted, {
            rows: d.policies,
            keyOf: (r) => r.name,
            more: (r) => (open === r.name ? h(PolicyDetails, { p: r, vms: d.vms.concat(d.bare).filter((v) => v.policies.includes(r.name)), admin: d.admin, openVm, onMap, again, busy }) : null),
            cols: [
              [
                'Policy',
                '18%',
                (r) => r.name,
                (r) => [
                  h(React.Fragment, { key: 'n' }, link(r.name, turn(r), { plain: true, open: open === r.name })),
                  h('div', { key: 'c', style: { color: C.grey, fontSize: 13, fontWeight: 400 } }, r.cats.join(', ')),
                  h(NotUsed, { key: 'u', rows: idle, what: 'protect', is: (x) => x.name === r.name }),
                ],
              ],
              ['Every', '10%', (r) => r.rpoSec || 0, (r) => r.rpo || '–'],
              ['From', '14%', (r) => r.from.join(), (r) => r.from.join(', ')],
              ['To', '18%', (r) => r.to.join(), (r) => r.to.join(', ') + (r.toSites.length ? ' (' + r.toSites.join(', ') + ')' : '')],
              ['VMs', '8%', (r) => r.vms, (r) => String(r.vms)],
              ['Newest copy', '14%', (r) => r.last, (r) => ago(r.last) || '–'],
              [
                'RPO',
                '18%',
                (r) => r.missed * 1000 + r.unknown,
                (r) =>
                  h(
                    'button',
                    {
                      type: 'button',
                      onClick: turn(r),
                      'aria-expanded': open === r.name,
                      'aria-label': 'Details of ' + r.name,
                      style: { border: 0, background: 'transparent', padding: 0, font: 'inherit', color: C.blue, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 8 },
                    },
                    r.state === 'missed' ? pill('bad', r.missed + ' missed') : r.state === 'met' ? pill('ok', r.met + ' met') : r.state === 'none' ? pill('', 'no VM') : pill('', 'no copy seen'),
                    h('span', { style: { textDecoration: 'underline', textUnderlineOffset: 3, fontSize: 14 } }, open === r.name ? 'Close' : 'Details'),
                  ),
              ],
            ],
          })
        : muted('No protection policy covers ' + (d.admin ? 'a VM' : 'one of your VMs') + '.'),
    ),
    h(
      'section',
      { 'aria-label': 'Protection domains', style: { display: 'flex', flexDirection: 'column', gap: 10 } },
      h2('Protection domains'),
      d.domains.length
        ? h(Sorted, {
            rows: d.domains,
            keyOf: (r) => r.cluster + '/' + r.name,
            cols: [
              ['Domain', '24%', (r) => r.name, (r) => r.name],
              ['Cluster', '18%', (r) => r.cluster, (r) => r.cluster],
              ['Every', '20%', (r) => r.every, (r) => r.every || '–'],
              ['To', '22%', (r) => r.to.join(), (r) => r.to.join(', ') || 'local only'],
              ['VMs', '8%', (r) => r.vms, (r) => String(r.vms)],
              ['', '8%', (r) => (r.on ? 1 : 0), (r) => (r.on ? pill('ok', 'Active') : pill('', 'Inactive'))],
            ],
          })
        : muted('No protection domain.'),
      d.domains.some((r) => !r.on) ? muted('An inactive domain is normal on the cluster that receives the copies. IT Factory never proposes to delete it: its copies would go with it.') : null,
    ),
    h(
      'section',
      { 'aria-label': 'VMs and their copies', style: { display: 'flex', flexDirection: 'column', gap: 10 } },
      h2('VMs and their copies'),
      d.vms.length
        ? h(Sorted, {
            rows: d.vms,
            keyOf: (r) => r.ref,
            cols: [
              ['VM', '18%', (r) => r.n, (r) => r.n],
              ['Runs on', '14%', (r) => r.on, (r) => r.on],
              ['Protected by', '22%', (r) => r.policies.concat(r.domains).join(), (r) => r.policies.concat(r.domains).join(', ')],
              ['Newest copy', '16%', (r) => r.last, (r) => (r.last ? ago(r.last) + (r.points ? ' · ' + r.points + ' kept' : '') : '–')],
              ['Kept on', '14%', (r) => r.where.join(), (r) => r.where.join(', ') || '–'],
              ['RPO', '16%', (r) => (r.met === false ? 0 : r.met ? 2 : 1), (r) => met(r)],
            ],
          })
        : muted('No VM protected.'),
    ),
    h(
      'section',
      { 'aria-label': 'Not protected', style: { display: 'flex', flexDirection: 'column', gap: 10 } },
      h2('Not protected (' + d.bare.length + ')'),
      d.bare.length
        ? h(Sorted, {
            rows: d.bare,
            keyOf: (r) => r.ref,
            cols: [
              ['VM', '30%', (r) => r.n, (r) => r.n],
              ['Runs on', '30%', (r) => r.on, (r) => r.on],
              ['Newest recovery point', '40%', (r) => r.last, (r) => (r.last ? ago(r.last) + ' (taken by hand, or by a policy no longer on it)' : 'none')],
            ],
            min: 560,
          })
        : muted('Every VM is protected.'),
    ),
  );
}
