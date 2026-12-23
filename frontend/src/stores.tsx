import { Fragment } from 'react';
// 2.3c: the Storage page and the Backup and replication page (Jerem, 17 December 08:12). Both read one answer from the server,
// already cut for the person (itfactory/stores.py): admins see every container and policy with their capacity; anyone else
// the containers, policies and copies of their own VMs.
import React from 'react';
import { NotUsed, useUnused } from './kit';
import type { ApiAnswer, ApiBody, Method } from './core/api';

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
const LEVEL: any = { ok: [C.green, C.greenBg], warn: [C.amber, C.amberBg], bad: [C.red, C.redBg], '': [C.navy, C.soft] };
const pill = (lv: string, t: string) => (
  <span
    style={{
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
    }}
  >
    {t}
  </span>
);
const size = (b: any) => {
  if (b === null || b === undefined) return '–';
  const t = b / 1099511627776;
  return t >= 1 ? (Math.round(t * 10) / 10).toLocaleString('en-US') + ' TiB' : Math.round(b / 1073741824).toLocaleString('en-US') + ' GiB';
};
const bar = (p: any) =>
  p === null || p === undefined ? null : (
    <span role="img" aria-label={p + '% used'} style={{ display: 'block', height: 6, borderRadius: 3, background: C.soft, overflow: 'hidden', marginTop: 4 }}>
      <span style={{ display: 'block', height: '100%', width: Math.min(100, p) + '%', background: p >= 95 ? '#d64545' : p >= 85 ? '#b7791f' : '#1f9d68' }} />
    </span>
  );
const ago = (iso: string) => {
  const t = Date.parse(iso || '');
  if (isNaN(t)) return '';
  const m = Math.round((Date.now() - t) / 60000);
  return m < 60 ? m + ' min ago' : m < 2880 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' days ago';
};
const muted = (t: string) => <p style={{ margin: 0, color: C.grey, maxWidth: '80ch' }}>{t}</p>;
const h2 = (t: string) => <h2 style={{ margin: 0, fontSize: 20, fontWeight: 650 }}>{t}</h2>;

// a table whose columns sort on a click of their title: cols [[title, width, value(row) for sorting, cell(row)]]; more(row): what opens under a line
function Sorted({ rows, cols, min, keyOf, initial, more }: { rows: any; cols: any[]; min?: number; keyOf: any; initial?: { i: number; dir: number }; more?: any }) {
  const [by, setBy] = React.useState(initial || null);
  const list = by
    ? rows.slice().sort((a: any, b: any) => {
        const x = cols[by.i][2](a),
          y = cols[by.i][2](b);
        return (x < y ? -1 : x > y ? 1 : 0) * by.dir;
      })
    : rows;
  return (
    <div style={{ overflowX: 'auto' }}>
      <table style={{ width: '100%', minWidth: min || 760, borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            {cols.map(([t, w]: any, i: number) => (
              <th
                key={i}
                scope="col"
                aria-sort={by && by.i === i ? (by.dir > 0 ? 'ascending' : 'descending') : undefined}
                style={{ width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line }}
              >
                <button
                  type="button"
                  onClick={() => setBy({ i, dir: by && by.i === i ? -by.dir : 1 })}
                  style={{ border: 0, background: 'transparent', padding: 0, font: 'inherit', color: 'inherit', cursor: 'pointer' }}
                >
                  {t + (by && by.i === i ? (by.dir > 0 ? ' ▲' : ' ▼') : '')}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {list.map((r: any, k: number) => {
            const under = more ? more(r) : null;
            return (
              <Fragment key={keyOf ? keyOf(r) : k}>
                <tr>
                  {cols.map(([, , , cell]: any, i: number) =>
                    h(
                      i ? 'td' : 'th',
                      {
                        key: i,
                        scope: i ? undefined : 'row',
                        style: {
                          padding: 10,
                          borderBottom: under ? 0 : '1px solid ' + C.line,
                          verticalAlign: 'top',
                          textAlign: 'left',
                          fontWeight: i ? 400 : 600,
                        },
                      },
                      cell(r),
                    ),
                  )}
                </tr>
                {under ? (
                  <tr>
                    <td colSpan={cols.length} style={{ padding: '0 10px 16px', borderBottom: '1px solid ' + C.line }}>
                      {under}
                    </td>
                  </tr>
                ) : null}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function useRead(call: (a: string, b: string) => any, path: string, rev?: number) {
  const [d, setD] = React.useState<any>(null);
  React.useEffect(() => {
    call('GET', path).then(setD, (e: any) => setD({ err: e.message }));
  }, [rev]);
  return d;
}

// 2.5d (Jerem, 18 December 19:36): "a default classification by prism central 1 / cluster1 / storage ... and you can order by name cluster , storage
// name and so on". Grouped: what manages the clusters, its clusters, their containers or datastores. A column orders the clusters inside their
// manager and the containers inside their cluster. And 19:37: "click on the storage then it brings the list of the vms".
const VALUE: any = {
  name: (r: any) => (r.name || '').toLowerCase(),
  vms: (r: any) => r.vms || 0,
  used: (r: any) => (r.used === undefined ? r.mine || 0 : r.used || 0),
  size: (r: any) => (r.sto === undefined ? r.max || 0 : r.sto || 0),
  full: (r: any) => r.pct || 0,
};
const order = (rows: any, by: any) =>
  rows.slice().sort((a: any, b: any) => {
    const x = VALUE[by.k](a),
      y = VALUE[by.k](b),
      n = (a.name || '').toLowerCase() < (b.name || '').toLowerCase() ? -1 : 1;
    return x < y ? -by.dir : x > y ? by.dir : n;
  });
const copies = (r: any) =>
  ['RF ' + (r.rf || '–'), r.comp ? 'compression' : '', r.dedup && r.dedup !== 'NONE' && r.dedup !== 'OFF' ? 'dedup' : '', r.ec && r.ec !== 'OFF' && r.ec !== 'NONE' ? 'EC-X' : '']
    .filter(Boolean)
    .join(', ');
// 2.7c (Jerem, 23 December 2026, 22:14): on ESXi the sizes are those of vCenter; a container of Nutanix says its copies beside, from Prism
const how = (r: any) =>
  !r.type
    ? copies(r)
    : [
        r.disk !== null && r.disk !== undefined ? 'Nutanix container, ' + copies(r) : r.type,
        r.shared === false ? 'local to a host' : r.type === 'vSAN' || r.rf ? '' : 'shared',
        r.nas && !r.rf && 'from ' + r.nas,
        r.also && r.also.length ? 'also on ' + r.also.join(', ') : '',
      ]
        .filter(Boolean)
        .join(', ');
const lostWords = (n: number) => (n === 1 ? '1 datastore that vCenter does not show to this account' : n + ' datastores that vCenter does not show to this account');
const full = (r: any) => (r.ok === false ? pill('bad', 'Not reachable') : [r.pct === null || r.pct === undefined ? '–' : pill(r.level, r.pct + '%'), bar(r.pct)]);
const nOf = (n: any, one: string, many: string) => n.toLocaleString('en-US') + ' ' + (n === 1 ? one : many);
const boxKey = (r: any) => r.cl + '/' + r.name;

// the VMs that have a disk in one container or datastore, under its line
function Stored({ call, r, openVm, admin }: { call: any; r: any; openVm: any; admin: any }) {
  const [d, setD] = React.useState<any>(null);
  React.useEffect(() => {
    call('GET', `/api/storage/vms?cl=${encodeURIComponent(r.cl)}&name=${encodeURIComponent(r.name)}`).then(setD, (e: any) => setD({ err: e.message }));
  }, [r.cl, r.name]);
  const wrap = (...kids: any) => <div style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: 16, borderRadius: 14, background: C.pale }}>{kids}</div>;
  if (!d)
    return wrap(
      <p role="status" style={{ margin: 0, color: C.grey }}>
        Reading its VMs…
      </p>,
    );
  if (d.err)
    return wrap(
      <p role="alert" style={{ margin: 0 }}>
        {d.err}
      </p>,
    );
  if (!d.vms.length)
    return wrap(muted('No VM has a disk in ' + r.name + ' on ' + r.cluster + '.' + (r.used > 1073741824 ? ' It holds ' + size(r.used) + ': images, volume groups or recovery points.' : '')));
  return wrap(
    <div style={{ fontWeight: 600 }}>{nOf(d.vms.length, 'VM', 'VMs') + (admin ? '' : ' of yours') + ' in ' + r.name + ' on ' + r.cluster}</div>,
    <div style={{ maxHeight: 420, overflow: 'auto', background: '#fff', borderRadius: 10 }}>
      <Sorted
        rows={d.vms}
        min={520}
        keyOf={(v: any) => v.ref}
        initial={{ i: 0, dir: 1 }}
        cols={[
          ['VM', '30%', (v: any) => v.n.toLowerCase(), (v: any) => (openVm ? link(v.n, () => openVm(v.ref)) : v.n)],
          ['Power', '10%', (v: any) => v.p, (v: any) => (v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p || '–')],
          ['System', '18%', (v: any) => v.os || '~', (v: any) => v.os || '–'],
          ['Disks here', '26%', (v: any) => v.disks.length, (v: any) => <span style={{ fontSize: 14 }}>{v.disks.map((x: any) => x.disk + ' (' + size(x.size) + ')').join(', ')}</span>],
          ['In all', '16%', (v: any) => v.size, (v: any) => size(v.size)],
        ]}
      />
    </div>,
  );
}

function StorageTree({
  d,
  by,
  setBy,
  shown,
  setShown,
  call,
  openVm,
  mark,
}: {
  d: any;
  by: { k: string; dir: number };
  setBy: React.Dispatch<React.SetStateAction<{ k: string; dir: number }>>;
  shown: string;
  setShown: React.Dispatch<React.SetStateAction<string>>;
  call: any;
  openVm: any;
  mark: any;
}) {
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
  const td = (
    kids: React.JSX.Element[] | string | (string | React.JSX.Element | null)[] | React.JSX.Element,
    o: {
      th?: number;
      k?: string | number;
      s?:
        { paddingLeft: number } | { fontWeight: number } | Record<string, never> | { borderBottom?: number | undefined; paddingLeft: number } | { borderBottom: number } | { borderBottom?: undefined };
    } = {},
  ) =>
    h(
      o.th ? 'th' : 'td',
      {
        key: o.k,
        scope: o.th ? 'row' : undefined,
        style: { padding: '9px 10px', borderBottom: '1px solid ' + C.line, verticalAlign: 'top', textAlign: 'left', fontWeight: 400, ...o.s },
      },
      kids,
    );
  // the clusters of each manager; a user who may not see it has the clusters alone
  const clusters = d.admin ? d.clusters : [...new Map(d.containers.map((r: any) => [r.cl, { id: r.cl, name: r.cluster, pc: r.pc, site: r.site, over: [] }])).values()];
  const tops = new Map();
  clusters.forEach((c: any) => {
    const o = (c.over || [])[0] || { name: c.pc || '', kind: '' };
    const g = tops.get(o.name) || { name: o.name, kind: o.kind, clusters: [] };
    g.clusters.push(c);
    tops.set(o.name, g);
  });
  const groups = [...tops.values()].sort((a: any, b: any) => (!a.name ? 1 : !b.name ? -1 : a.name.toLowerCase() < b.name.toLowerCase() ? -1 : 1));
  const alone = groups.length === 1 && !groups[0].name;
  const sum = (xs: any, k: string) => (xs.some((x: any) => x[k] !== null && x[k] !== undefined) ? xs.reduce((n: any, x: any) => n + (x[k] || 0), 0) : null);
  const cell = (r: any, k: string) =>
    k === 'vms' ? String(r.vms || 0) : k === 'used' ? size(d.admin ? r.used : r.mine) : k === 'size' ? size(r.sto === undefined ? r.max : r.sto) : k === 'full' ? full(r) : '';
  const lines: React.JSX.Element[] = [];
  groups.forEach((g: any) => {
    if (!alone) {
      // counted by the server: a datastore that two clusters see is there once. Not while something is searched: a part of the clusters has no total
      const all = (!d.part && d.tops && d.tops[g.name]) || {},
        p = all.pct === undefined ? null : all.pct,
        t = { vms: sum(g.clusters, 'vms'), used: all.used || null, sto: all.sto || null, pct: p, level: p === null ? '' : p >= 95 ? 'bad' : p >= 85 ? 'warn' : 'ok' };
      lines.push(
        <tr key={'g' + g.name} style={{ background: C.soft }}>
          {td(
            [
              <span key={1} style={{ fontWeight: 700, fontSize: 17 }}>
                {g.name || 'No Prism Central'}
              </span>,
              <div key={2} style={{ color: C.grey, fontSize: 13 }}>
                {[g.kind, nOf(g.clusters.length, 'cluster', 'clusters')].filter(Boolean).join(' · ')}
              </div>,
            ],
            { th: 1, k: 'n' },
          )}
          {cols.slice(1).map(([k], i) => td(d.admin ? cell(t, k) : '', { k: i }))}
        </tr>,
      );
    }
    order(g.clusters, d.admin ? by : { k: 'name', dir: by.k === 'name' ? by.dir : 1 }).forEach((c: any) => {
      const boxes = order(
        d.containers.filter((r: any) => r.cl === c.id),
        by,
      );
      lines.push(
        <tr key={'c' + c.id}>
          {td(
            [
              <span key={1} style={{ fontWeight: 650 }}>
                {c.name}
              </span>,
              <div key={2} style={{ color: C.grey, fontSize: 13 }}>
                {[c.kind, (c.over || [])[1] && 'under ' + c.over[1].name, c.site, c.vgn ? nOf(c.vgn, 'volume group', 'volume groups') : '', c.lost ? lostWords(c.lost) : '']
                  .filter(Boolean)
                  .join(' · ')}
              </div>,
              c.phys ? (
                <div key={3} style={{ color: C.grey, fontSize: 13 }}>
                  {'On the Nutanix disks, with the copies: ' + size(c.phys.used) + ' of ' + size(c.phys.sto) + (c.phys.pct === null ? '' : ', ' + c.phys.pct + '%')}
                </div>
              ) : null,
            ],
            { th: 1, k: 'n', s: { paddingLeft: alone ? 10 : 30 } },
          )}
          {cols.slice(1).map(([k], i) => td(d.admin ? cell(c, k) : '', { k: i, s: { fontWeight: 600 } }))}
        </tr>,
      );
      if (!boxes.length && d.admin)
        lines.push(
          <tr key={'e' + c.id}>
            {td(<span style={{ color: C.grey, fontSize: 14 }}>No container or datastore read yet.</span>, { k: 1, s: { paddingLeft: alone ? 34 : 54 } })}
            {td('', { k: 2, s: {} })}
            {cols.length > 2 ? <td colSpan={cols.length - 2} style={{ borderBottom: '1px solid ' + C.line }} /> : null}
          </tr>,
        );
      boxes.forEach((r: any) => {
        const on = shown === boxKey(r);
        lines.push(
          <tr key={'b' + boxKey(r)}>
            {td(
              <>
                {r.alone ? r.name : link(r.name, () => setShown(on ? '' : boxKey(r)), { open: on, aria: 'The VMs in ' + r.name + ' on ' + r.cluster })}
                {mark(r)}
              </>,
              { th: 1, k: 'n', s: { paddingLeft: alone ? 34 : 54, ...(on ? { borderBottom: 0 } : {}) } },
            )}
            {cols.slice(1).map(([k], i) => td(k ? cell(r, k) : <span style={{ fontSize: 14 }}>{how(r)}</span>, { k: i, s: on ? { borderBottom: 0 } : {} }))}
          </tr>,
        );
        if (on)
          lines.push(
            <tr key={'v' + boxKey(r)}>
              <td colSpan={cols.length} style={{ padding: '4px 10px 16px ' + (alone ? 34 : 54) + 'px', borderBottom: '1px solid ' + C.line }}>
                <Stored call={call} r={r} openVm={openVm} admin={d.admin} />
              </td>
            </tr>,
          );
      });
    });
  });
  const fromVc = d.admin && d.clusters.some((c: any) => c.from === 'vCenter');
  return (
    <div style={{ overflowX: 'auto' }}>
      {fromVc ? muted('On ESXi, the sizes are the ones vCenter shows. Prism adds the copies and the compression.') : null}
      <table style={{ width: '100%', minWidth: d.admin ? 820 : 520, borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            {cols.map(([k, t, w], i) => (
              <th
                key={i}
                scope="col"
                aria-sort={k && by.k === k ? (by.dir > 0 ? 'ascending' : 'descending') : undefined}
                style={{ width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line }}
              >
                {k ? (
                  <button
                    type="button"
                    onClick={() => setBy({ k, dir: by.k === k ? -by.dir : k === 'name' ? 1 : -1 })}
                    style={{ border: 0, background: 'transparent', padding: 0, font: 'inherit', color: 'inherit', cursor: 'pointer' }}
                  >
                    {t + (by.k === k ? (by.dir > 0 ? ' ▲' : ' ▼') : '')}
                  </button>
                ) : (
                  t
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{lines}</tbody>
      </table>
    </div>
  );
}

export function StorageView({
  call,
  openVm,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  openVm: any;
}) {
  const d = useRead(call as any, '/api/storage');
  const idle = useUnused(call, !!d && !!d.admin),
    mark = (r: any) => <NotUsed rows={idle} what="container" is={(x: any) => x.cl === r.cl && x.name === r.name} />;
  const [view, setView] = React.useState('tree'),
    [by, setBy] = React.useState({ k: 'name', dir: 1 }),
    [shown, setShown] = React.useState(''),
    [q, setQ] = React.useState('');
  if (!d)
    return (
      <p role="status" style={{ color: C.grey }}>
        Reading the storage…
      </p>
    );
  if (d.err) return <p role="alert">{d.err}</p>;
  const hot = (x: any) => x.level === 'warn' || x.level === 'bad';
  // a datastore that several clusters see is said once
  const once = new Set<string>();
  const alert = [
    ...d.containers
      .filter((x: any) => hot(x) || x.ok === false)
      .map((x: any) => {
        const on = [x.cluster, ...(x.also || [])].sort().join(', ');
        return x.name + ' on ' + on + (x.ok === false ? ' is not reachable, vCenter says' : ' is ' + x.pct + '% full');
      }),
    ...d.clusters.filter(hot).map((x: any) => (x.phys && (x.phys.pct || 0) > (x.pct || 0) ? 'the Nutanix disks of ' + x.name + ' are ' + x.phys.pct + '% full' : x.name + ' is ' + x.pct + '% full')),
  ].filter((x) => !once.has(x) && once.add(x));
  const w = q.trim().toLowerCase();
  const containers = d.containers.filter((r: any) => !w || [r.name, r.cluster, r.pc, r.site, r.type].join(' ').toLowerCase().includes(w));
  const seen = w
    ? {
        ...d,
        part: true,
        containers,
        clusters: d.clusters.filter((c: any) => containers.some((r: any) => r.cl === c.id) || [c.name, c.pc, c.site, c.kind].join(' ').toLowerCase().includes(w)),
      }
    : d;
  const any = seen.clusters.length || seen.containers.length;
  const tab = (v: string, t: string) => (
    <button
      type="button"
      aria-pressed={view === v}
      onClick={() => setView(v)}
      style={{
        minHeight: 40,
        padding: '0 16px',
        border: 0,
        borderRadius: 10,
        font: 'inherit',
        fontWeight: 600,
        cursor: 'pointer',
        background: view === v ? '#fff' : 'transparent',
        color: C.navy,
      }}
    >
      {t}
    </button>
  );
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
      {alert.length ? (
        <p role="alert" style={{ margin: 0, padding: 12, borderRadius: 12, background: C.amberBg, color: C.amber }}>
          {alert.join('; ').replace(/^./, (x) => x.toUpperCase()) + '.'}
        </p>
      ) : null}
      {d.admin ? null : muted('Where your VMs keep their disks. The capacity is seen by admins.')}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', justifyContent: 'space-between' }}>
        <input
          type="search"
          aria-label="Find a storage, a cluster or a Prism Central"
          placeholder="Find a storage, a cluster or a Prism Central"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          style={{ flex: '0 1 380px', minHeight: 46, padding: '0 14px', border: '1px solid ' + C.line, borderRadius: 12, font: 'inherit', background: '#fff' }}
        />
        {d.admin ? (
          <div role="group" aria-label="How it is shown" style={{ display: 'flex', gap: 4, padding: 4, borderRadius: 12, background: C.soft }}>
            {tab('tree', 'By Prism Central')}
            {tab('list', 'List')}
          </div>
        ) : null}
      </div>
      {!any ? (
        muted(w ? 'Nothing found.' : 'No container read yet: they come with each reading of a Prism Central or a vCenter.')
      ) : view === 'tree' || !d.admin ? (
        <StorageTree d={seen} by={by} setBy={setBy} shown={shown} setShown={setShown} call={call} openVm={openVm} mark={mark} />
      ) : (
        <Sorted
          rows={seen.containers}
          min={900}
          keyOf={boxKey}
          more={(r: any) => (shown === boxKey(r) ? <Stored call={call} r={r} openVm={openVm} admin={d.admin} /> : null)}
          cols={[
            ['Prism Central', '15%', (r: any) => r.pc.toLowerCase(), (r: any) => <span style={{ fontWeight: 400 }}>{r.pc || '–'}</span>],
            ['Cluster', '15%', (r: any) => r.cluster.toLowerCase(), (r: any) => r.cluster + (r.site ? ' · ' + r.site : '')],
            [
              'Storage',
              '20%',
              (r: any) => r.name.toLowerCase(),
              (r: any) => (
                <>
                  {r.alone
                    ? r.name
                    : link(r.name, () => setShown(shown === boxKey(r) ? '' : boxKey(r)), {
                        open: shown === boxKey(r),
                        aria: 'The VMs in ' + r.name + ' on ' + r.cluster,
                      })}
                  {mark(r)}
                </>
              ),
            ],
            ['VMs', '7%', (r: any) => r.vms, (r: any) => String(r.vms)],
            ['Used', '10%', (r: any) => r.used || 0, (r: any) => size(r.used)],
            ['Size', '10%', (r: any) => r.max || 0, (r: any) => size(r.max)],
            ['Full', '11%', (r: any) => r.pct || 0, full],
            ['How', '12%', how, (r: any) => <span style={{ fontSize: 14 }}>{how(r)}</span>],
          ]}
        />
      )}
      {d.admin && d.arrays.length ? (
        <section aria-label="Storage components" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {h2('Storage arrays, object storage and backup')}
          <Sorted
            rows={d.arrays}
            keyOf={(r: any) => r.ref}
            cols={[
              ['Name', '26%', (r: any) => r.name, (r: any) => r.name],
              ['Type', '22%', (r: any) => r.kind, (r: any) => r.kind],
              ['Site', '18%', (r: any) => r.site, (r: any) => r.site || '–'],
              ['Addresses', '22%', (r: any) => r.ips.join(' '), (r: any) => <span style={{ fontFamily: MONO, fontSize: 13 }}>{r.ips.join(', ') || '–'}</span>],
              ['Team', '12%', (r: any) => r.team, (r: any) => r.team || '–'],
            ]}
          />
        </section>
      ) : null}
    </div>
  );
}

const DUR = [
  [86400, 'day'],
  [3600, 'hour'],
  [60, 'minute'],
];
// 5400 is 1 hour 30 minutes; the two biggest parts are enough
const long = (sec: number) => {
  let left = Math.max(0, Math.round(sec));
  const out = [];
  for (const [n, w] of DUR) {
    const k = Math.floor(left / (n as any));
    left -= k * (n as any);
    if (k) out.push(k + ' ' + w + (k > 1 ? 's' : ''));
  }
  return out.slice(0, 2).join(' ') || 'less than a minute';
};
const day = (iso: string) => {
  const t = Date.parse(iso || '');
  return isNaN(t) ? '' : new Date(t).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
};
const link = ((t: string, onClick: () => void, o: any = {}) => (
  <button
    type="button"
    onClick={onClick}
    disabled={o.off}
    aria-expanded={o.open}
    aria-label={o.aria}
    style={{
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
    }}
  >
    {t}
  </button>
)) as any;

// 2.5a (Jerem, 18 December 14:57: "When this occurs can we open a link to have a details ?"): the VMs of one protection policy, each with its
// newest copy, how old it was when its Prism Central was read, and how late that is
function PolicyDetails({ p, vms, admin, openVm, onMap, again, busy }: { p: any; vms: any; admin: any; openVm: any; onMap: any; again: any; busy: boolean }) {
  const most = (p.rpoSec || 0) * 1.5;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: 16, borderRadius: 14, background: C.pale }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px 14px', alignItems: 'center' }}>
        <span>{p.read.length ? p.read.map((r: any) => r.pc + ' was read on ' + day(r.at)).join(', ') + '.' : 'Its Prism Central was not read yet.'}</span>
        {admin && p.read.length ? link(busy ? 'Reading…' : 'Read it again', () => again(p.read.map((r: any) => r.id)), { off: busy } as any) : null}
      </div>
      {vms.length ? (
        <Sorted
          rows={vms}
          keyOf={(r: any) => r.ref}
          min={820}
          cols={[
            [
              'VM',
              '20%',
              (r: any) => r.n,
              (r: any) => [
                <Fragment key="v">{link(r.n, () => openVm(r.ref))}</Fragment>,
                <div key="m" style={{ fontSize: 13, fontWeight: 400 }}>
                  {link('On the map', () => onMap(r.ref), { aria: r.n + ' on the map' })}
                </div>,
              ],
            ],
            ['Runs on', '14%', (r: any) => r.on, (r: any) => r.on],
            ['Newest copy', '20%', (r: any) => r.last, (r: any) => day(r.last) || 'none seen'],
            ['How old it was then', '17%', (r: any) => r.age ?? -1, (r: any) => (r.age === null ? '–' : long(r.age))],
            ['Copies kept', '10%', (r: any) => r.points, (r: any) => String(r.points || '–')],
            ['Kept on', '9%', (r: any) => r.where.join(), (r: any) => r.where.join(', ') || '–'],
            [
              'RPO',
              '10%',
              (r: any) => (r.met === false ? 0 : r.met ? 2 : 1),
              (r: any) =>
                r.met === false ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'flex-start' }}>
                    {pill('bad', 'missed')}
                    <span style={{ fontSize: 13, color: C.red }}>{long(r.age - p.rpoSec) + ' late'}</span>
                  </div>
                ) : r.met ? (
                  pill('ok', 'met')
                ) : (
                  pill('', r.last ? 'no RPO' : 'no copy seen')
                ),
            ],
          ]}
        />
      ) : (
        muted(p.cats.length ? 'No VM has ' + p.cats.join(' or ') + ': this policy copies nothing.' : 'This policy has no category: it copies nothing.')
      )}
      {p.missed
        ? muted(
            'Missed: the newest copy was more than ' +
              long(most) +
              ' old when Prism Central was read (the RPO, ' +
              p.rpo +
              ', and half of it again). Look at the replication tasks of this VM in Prism Central, and at the link between the two clusters.',
          )
        : null}
    </div>
  );
}

export function BackupsView({
  call,
  openVm,
  onMap,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  openVm: any;
  onMap: any;
}) {
  const [rev, setRev] = React.useState(0),
    [open, setOpen] = React.useState(''),
    [busy, setBusy] = React.useState(false),
    [bad, setBad] = React.useState('');
  const d = useRead(call as any, '/api/backups', rev);
  const idle = useUnused(call, !!d && !!d.admin);
  const again = async (ids: string[]) => {
    setBusy(true);
    setBad('');
    for (const id of ids) {
      const r = await call('POST', `/api/components/${id}/prism/read`).catch((e: any) => ({ ok: false, error: e.message }));
      if (!r.ok) setBad(r.error || 'The reading failed.');
    }
    setRev((n) => n + 1);
    setBusy(false);
  };
  const turn = (r: any) => () => setOpen(open === r.name ? '' : r.name);
  if (!d)
    return (
      <p role="status" style={{ color: C.grey }}>
        Reading the copies…
      </p>
    );
  if (d.err) return <p role="alert">{d.err}</p>;
  const met = (r: any) => (r.met === true ? pill('ok', 'RPO met') : r.met === false ? pill('bad', 'RPO missed') : pill('', !r.read ? 'not read' : r.last ? 'no RPO' : 'no copy seen'));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
      {d.read ? null : muted('The recovery points of each VM come with the next reading of each Prism Central: until then the last copy is not known.')}
      {bad ? (
        <p role="alert" style={{ margin: 0, padding: 12, borderRadius: 12, background: C.redBg, color: C.red }}>
          {bad}
        </p>
      ) : null}
      <section aria-label="Protection policies" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {h2('Protection policies')}
        {d.policies.length ? (
          <Sorted
            rows={d.policies}
            keyOf={(r: any) => r.name}
            more={(r: any) =>
              open === r.name ? (
                <PolicyDetails p={r} vms={d.vms.concat(d.bare).filter((v: any) => v.policies.includes(r.name))} admin={d.admin} openVm={openVm} onMap={onMap} again={again} busy={busy} />
              ) : null
            }
            cols={[
              [
                'Policy',
                '18%',
                (r: any) => r.name,
                (r: any) => [
                  <Fragment key="n">{link(r.name, turn(r), { plain: true, open: open === r.name })}</Fragment>,
                  <div key="c" style={{ color: C.grey, fontSize: 13, fontWeight: 400 }}>
                    {r.cats.join(', ')}
                  </div>,
                  <NotUsed key="u" rows={idle} what="protect" is={(x: any) => x.name === r.name} />,
                ],
              ],
              ['Every', '10%', (r: any) => r.rpoSec || 0, (r: any) => r.rpo || '–'],
              ['From', '14%', (r: any) => r.from.join(), (r: any) => r.from.join(', ')],
              ['To', '18%', (r: any) => r.to.join(), (r: any) => r.to.join(', ') + (r.toSites.length ? ' (' + r.toSites.join(', ') + ')' : '')],
              ['VMs', '8%', (r: any) => r.vms, (r: any) => String(r.vms)],
              ['Newest copy', '14%', (r: any) => r.last, (r: any) => ago(r.last) || '–'],
              [
                'RPO',
                '18%',
                (r: any) => r.missed * 1000 + r.unknown,
                (r: any) => (
                  <button
                    type="button"
                    onClick={turn(r)}
                    aria-expanded={open === r.name}
                    aria-label={'Details of ' + r.name}
                    style={{
                      border: 0,
                      background: 'transparent',
                      padding: 0,
                      font: 'inherit',
                      color: C.blue,
                      cursor: 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 8,
                    }}
                  >
                    {r.state === 'missed' ? pill('bad', r.missed + ' missed') : r.state === 'met' ? pill('ok', r.met + ' met') : r.state === 'none' ? pill('', 'no VM') : pill('', 'no copy seen')}
                    <span style={{ textDecoration: 'underline', textUnderlineOffset: 3, fontSize: 14 }}>{open === r.name ? 'Close' : 'Details'}</span>
                  </button>
                ),
              ],
            ]}
          />
        ) : (
          muted('No protection policy covers ' + (d.admin ? 'a VM' : 'one of your VMs') + '.')
        )}
      </section>
      <section aria-label="Protection domains" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {h2('Protection domains')}
        {d.domains.length ? (
          <Sorted
            rows={d.domains}
            keyOf={(r: any) => r.cluster + '/' + r.name}
            cols={[
              ['Domain', '24%', (r: any) => r.name, (r: any) => r.name],
              ['Cluster', '18%', (r: any) => r.cluster, (r: any) => r.cluster],
              ['Every', '20%', (r: any) => r.every, (r: any) => r.every || '–'],
              ['To', '22%', (r: any) => r.to.join(), (r: any) => r.to.join(', ') || 'local only'],
              ['VMs', '8%', (r: any) => r.vms, (r: any) => String(r.vms)],
              ['', '8%', (r: any) => (r.on ? 1 : 0), (r: any) => (r.on ? pill('ok', 'Active') : pill('', 'Inactive'))],
            ]}
          />
        ) : (
          muted('No protection domain.')
        )}
        {d.domains.some((r: any) => !r.on) ? muted('An inactive domain is normal on the cluster that receives the copies. IT Factory never proposes to delete it: its copies would go with it.') : null}
      </section>
      <section aria-label="VMs and their copies" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {h2('VMs and their copies')}
        {d.vms.length ? (
          <Sorted
            rows={d.vms}
            keyOf={(r: any) => r.ref}
            cols={[
              ['VM', '18%', (r: any) => r.n, (r: any) => r.n],
              ['Runs on', '14%', (r: any) => r.on, (r: any) => r.on],
              ['Protected by', '22%', (r: any) => r.policies.concat(r.domains).join(), (r: any) => r.policies.concat(r.domains).join(', ')],
              ['Newest copy', '16%', (r: any) => r.last, (r: any) => (r.last ? ago(r.last) + (r.points ? ' · ' + r.points + ' kept' : '') : '–')],
              ['Kept on', '14%', (r: any) => r.where.join(), (r: any) => r.where.join(', ') || '–'],
              ['RPO', '16%', (r: any) => (r.met === false ? 0 : r.met ? 2 : 1), (r: any) => met(r)],
            ]}
          />
        ) : (
          muted('No VM protected.')
        )}
      </section>
      <section aria-label="Not protected" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {h2('Not protected (' + d.bare.length + ')')}
        {d.bare.length ? (
          <Sorted
            rows={d.bare}
            keyOf={(r: any) => r.ref}
            cols={[
              ['VM', '30%', (r: any) => r.n, (r: any) => r.n],
              ['Runs on', '30%', (r: any) => r.on, (r: any) => r.on],
              ['Newest recovery point', '40%', (r: any) => r.last, (r: any) => (r.last ? ago(r.last) + ' (taken by hand, or by a policy no longer on it)' : 'none')],
            ]}
            min={560}
          />
        ) : (
          muted('Every VM is protected.')
        )}
      </section>
    </div>
  );
}
