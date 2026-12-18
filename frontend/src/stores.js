// 2.3c: the Storage page and the Backup and replication page (Jerem, 17 December 08:12). Both read one answer from the server,
// already cut for the person (itfactory/stores.py): admins see every container and policy with their capacity; anyone else
// the containers, policies and copies of their own VMs.
import React from 'react';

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

export function StorageView({ call }) {
  const d = useRead(call, '/api/storage');
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading the storage…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  const full = d.containers.filter((x) => x.level === 'warn' || x.level === 'bad');
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 22 } },
    full.length
      ? h(
          'p',
          { role: 'alert', style: { margin: 0, padding: 12, borderRadius: 12, background: C.amberBg, color: C.amber } },
          full.map((x) => x.name + ' on ' + x.cluster + ' is ' + x.pct + '% full').join('; ') + '.',
        )
      : null,
    d.admin
      ? h(
          'section',
          { 'aria-label': 'Clusters', style: { display: 'flex', flexDirection: 'column', gap: 10 } },
          h2('Clusters'),
          h(Sorted, {
            rows: d.clusters,
            keyOf: (r) => r.name,
            initial: { i: 4, dir: -1 },
            cols: [
              ['Cluster', '20%', (r) => r.name, (r) => [r.name, h('div', { key: 'k', style: { color: C.grey, fontSize: 13, fontWeight: 400 } }, [r.kind, r.site].filter(Boolean).join(' · '))]],
              ['Prism Central', '16%', (r) => r.pc, (r) => r.pc],
              ['Used', '16%', (r) => r.used || 0, (r) => size(r.used)],
              ['Capacity', '14%', (r) => r.sto || 0, (r) => size(r.sto)],
              ['Full', '18%', (r) => r.pct || 0, (r) => [r.pct === null ? '–' : pill(r.level, r.pct + '%'), bar(r.pct)]],
              ['Volume groups', '16%', (r) => r.vgn || 0, (r) => String(r.vgn || 0)],
            ],
          }),
        )
      : muted('The containers where your VMs keep their disks. Their capacity is seen by admins.'),
    h(
      'section',
      { 'aria-label': 'Containers', style: { display: 'flex', flexDirection: 'column', gap: 10 } },
      h2('Containers'),
      d.containers.length
        ? h(Sorted, {
            rows: d.containers,
            keyOf: (r) => r.cluster + '/' + r.name,
            cols: d.admin
              ? [
                  ['Container', '20%', (r) => r.name, (r) => r.name],
                  ['Cluster', '16%', (r) => r.cluster, (r) => r.cluster + (r.site ? ' · ' + r.site : '')],
                  ['VMs', '8%', (r) => r.vms, (r) => String(r.vms)],
                  ['Used', '12%', (r) => r.used || 0, (r) => size(r.used)],
                  ['Size', '12%', (r) => r.max || 0, (r) => size(r.max)],
                  ['Full', '16%', (r) => r.pct || 0, (r) => [r.pct === null || r.pct === undefined ? '–' : pill(r.level, r.pct + '%'), bar(r.pct)]],
                  [
                    'How',
                    '16%',
                    (r) => r.rf || 0,
                    (r) =>
                      ['RF ' + (r.rf || '–'), r.comp ? 'compression' : '', r.dedup && r.dedup !== 'NONE' ? 'dedup' : '', r.ec && r.ec !== 'OFF' && r.ec !== 'NONE' ? 'EC-X' : '']
                        .filter(Boolean)
                        .join(', '),
                  ],
                ]
              : [
                  ['Container', '24%', (r) => r.name, (r) => r.name],
                  ['Cluster', '20%', (r) => r.cluster, (r) => r.cluster],
                  ['Your disks there', '40%', (r) => r.mine, (r) => r.disks.map((x) => x.vm + ' ' + x.disk + ' (' + size(x.size) + ')').join(', ')],
                  ['In all', '16%', (r) => r.mine, (r) => size(r.mine)],
                ],
          })
        : muted('No container read yet: they come with each reading of a Prism Central.'),
    ),
    d.admin
      ? h(
          'section',
          { 'aria-label': 'Storage components', style: { display: 'flex', flexDirection: 'column', gap: 10 } },
          h2('Storage arrays, object storage and backup'),
          d.arrays.length
            ? h(Sorted, {
                rows: d.arrays,
                keyOf: (r) => r.ref,
                cols: [
                  ['Name', '26%', (r) => r.name, (r) => r.name],
                  ['Type', '22%', (r) => r.kind, (r) => r.kind],
                  ['Site', '18%', (r) => r.site, (r) => r.site || '–'],
                  ['Addresses', '22%', (r) => r.ips.join(' '), (r) => h('span', { style: { fontFamily: MONO, fontSize: 13 } }, r.ips.join(', ') || '–')],
                  ['Team', '12%', (r) => r.team, (r) => r.team || '–'],
                ],
              })
            : muted('No storage component in Components yet (types Storage, Object storage, Backup).'),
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
