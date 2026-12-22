// 2.3c: NDB read into the map and the subnets. The form of an NDB server in the component's page (Edit): its address, a vault
// account that may read it (read only, no approval), read again at each automatic scan or not; Save and read now, Read now.
import { accName } from './core/accounts';
import React from 'react';
import { USER, kit, n_of, when } from './kit';
import type { Account } from './core/answers';
import type { ApiAnswer, ApiBody, Method } from './core/api';

const C = { navy: '#101a3a', blue: '#2346e8', grey: '#55607f', red: '#9b1219', soft: '#eef1f8', line: '#dce1ee' };
const input = (o: { width?: number; minWidth?: number }) => ({
  minHeight: 44,
  padding: '0 12px',
  borderRadius: 10,
  border: '1px solid #8a94b3',
  font: 'inherit',
  background: '#fff',
  color: C.navy,
  ...o,
});
const btn = (label: string, onClick: () => Promise<void>, o: { primary?: boolean; disabled?: boolean } = {}) => (
  <button
    type="button"
    onClick={onClick}
    disabled={o.disabled}
    style={{
      minHeight: 44,
      padding: '0 18px',
      borderRadius: 12,
      border: o.primary ? 0 : '1px solid ' + C.blue,
      background: o.primary ? C.blue : '#fff',
      color: o.primary ? '#fff' : C.blue,
      fontWeight: 600,
      font: 'inherit',
      cursor: 'pointer',
      opacity: o.disabled ? 0.5 : 1,
    }}
  >
    {label}
  </button>
);

// What the form says for each source. 2.5e: NSX has the same form.
const WORDS = {
  ndb: {
    name: 'NDB',
    title: 'NDB (Nutanix Database Service)',
    what: 'IT Factory reads its databases, DB servers, time machines and networks with a read-only account (GET only). They show on the map, on the pages of the DB server VMs and of the subnets, and its IP pools count as used. Each DB server is tied to its VM by its UUID, its address or its name.',
    at: 'Address of NDB',
    ph: 'https://ndb.emeagso2026.local',
    // 2.5e (Jerem, 18 December 21:52: "IT Factory, at each reading of NDB")
    add: 'Add its databases to Components',
    adds: 'Each database and each clone it deployed becomes a component of the Application view, with its DB servers and the clusters it runs on. What you delete there is not added again. A team sees those on the VMs of its project; the admins see them all.',
  },
  // 2.5e (Jerem, 18 December 15:26, on the Tier-1 gateways and the segments: "Why not import ?")
  nsx: {
    name: 'NSX',
    title: 'NSX Manager',
    what: 'IT Factory reads its Tier-0 and Tier-1 gateways, its segments, its uplinks and its BGP neighbours with a read-only account (GET only). Give a user of NSX with the role Auditor. A user of a directory is written user@domain, as in NSX.',
    at: 'Address of NSX Manager',
    ph: 'https://nsx.emeagso2026.local',
    add: 'Add what the readings find',
    adds: 'Each Tier-1 gateway with its segments goes to VPCs and overlay, the network of a Tier-0 to the outside to its external networks, and each segment on a VLAN gives its name to that VLAN in Network. Nothing is changed in NSX, nothing is removed here, and what you delete here is not added again.',
  },
};

// source: ndb or nsx; draft: a component that is not saved yet (2.5a, New component)
export function NdbSetup({
  comp,
  accounts,
  act,
  draft,
  source = 'ndb',
}: {
  comp: any;
  accounts: Account[];
  act: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, ok?: string) => Promise<ApiAnswer<M, P> | null>;
  draft?: any;
  source?: any;
}) {
  const w = (WORDS as any)[source],
    cfg = comp.meta?.[source] || {},
    path = `/api/components/${comp.id}/${source}`;
  const [f, setF] = React.useState({ url: cfg.url || '', acc: cfg.acc || '', on: cfg.on !== false, add: cfg.add !== false });
  const [busy, setBusy] = React.useState(false);
  const [res, setRes] = React.useState<any>(null);
  const accs = accounts.filter((a: any) => !a.approval && (a.has || []).length);
  const at = (comp.fqdns || [])[0] || (comp.ips || [])[0],
    url = f.url || (draft && at ? 'https://' + at : '');
  React.useEffect(() => {
    if (draft) draft({ url: url.trim(), acc: f.acc, on: f.on, add: f.add });
  }, [url, f.acc, f.on, f.add]);
  const run = async (method: string, path: string, body?: any) => {
    setBusy(true);
    const r = await act(method as any, path, body);
    setBusy(false);
    setRes(r);
  };
  return (
    <section aria-labelledby="ndb-t" style={{ display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 }}>
      <h2 id="ndb-t" style={{ margin: 0, fontSize: 19, fontWeight: 650 }}>
        {w.title}
      </h2>
      <p style={{ margin: 0, color: C.grey, maxWidth: '80ch' }}>{w.what}</p>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' }}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, color: C.grey, fontSize: 14 }}>
          {w.at}
          <input value={url} placeholder={w.ph} onChange={(e) => setF({ ...f, url: e.target.value })} style={input({ width: 320 })} />
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, color: C.grey, fontSize: 14 }}>
          Read-only account
          <select value={f.acc} onChange={(e) => setF({ ...f, acc: e.target.value })} style={input({ minWidth: 240 })}>
            {[
              <option key="" value="">
                {accs.length ? 'Choose an account' : 'No account without approval'}
              </option>,
            ].concat(
              accs.map((a: any) => (
                <option key={a.id} value={a.id}>
                  {accName(a)}
                </option>
              )),
            )}
          </select>
        </label>
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, minHeight: 44 }}>
          <input type="checkbox" checked={f.on} onChange={(e) => setF({ ...f, on: e.target.checked })} />
          Read at each automatic scan
        </label>
      </div>
      <label style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
        <input type="checkbox" checked={f.add} onChange={(e) => setF({ ...f, add: e.target.checked })} style={{ marginTop: 5 }} />
        <span>
          <span style={{ fontWeight: 600 }}>{w.add}</span>
          <span style={{ display: 'block', fontSize: 14, color: C.grey, maxWidth: '80ch' }}>{w.adds}</span>
        </span>
      </label>
      {draft ? (
        <p style={{ margin: 0, fontWeight: 600 }}>
          {f.acc ? 'It is read when you press Save component.' : 'Choose an account, and it is read when you press Save component. Or leave it, and come back here later.'}
        </p>
      ) : (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
          {btn('Save and read now', () => run('PUT', path, { url: f.url.trim(), acc: f.acc, on: f.on, add: f.add }), {
            primary: true,
            disabled: busy || !/^https:\/\//.test(f.url.trim()) || !f.acc,
          })}
          {cfg.url ? btn('Read now', () => run('POST', path + '/read'), { disabled: busy }) : null}
          {cfg.url ? btn('Stop reading ' + w.name, () => run('DELETE', path), { disabled: busy }) : null}
        </div>
      )}
      {busy ? (
        <p role="status" style={{ margin: 0, color: C.grey }}>
          {'Reading ' + w.name + '…'}
        </p>
      ) : null}
      {res && res.error ? (
        <p role="alert" style={{ margin: 0, color: C.red }}>
          {res.error}
        </p>
      ) : null}
      {cfg.at ? <p style={{ margin: 0, color: cfg.err ? C.red : C.grey }}>{cfg.err ? 'Last try: ' + cfg.err : 'Last read: ' + (cfg.seen || 'nothing')}</p> : null}
    </section>
  );
}

// ---------- 2.5d: every name (Jerem, 18 December 20:35: "vmname can be see on ndb as well as database name, database name in ndb and so on")
// the other names of a database: its own, when NDB calls it another way, those inside, and what it was cloned from
export const dbNames = (d: any) =>
  [
    d.db && 'database ' + d.db,
    d.inside.length && 'inside: ' + d.inside.slice(0, 8).join(', ') + (d.inside.length > 8 ? ' and ' + (d.inside.length - 8) + ' more' : ''),
    d.clone && 'clone of ' + d.clone,
  ]
    .filter(Boolean)
    .join(' · ');
export const dbFacts = (d: any) => [d.engine, d.status, d.role, d.tm && 'time machine ' + d.tm, d.sla && 'SLA ' + d.sla].filter(Boolean).join(' · ');

const U = kit(USER);
// The page of an NDB server: each DB server with the VM it is, or none found, and its databases
// data: the answer of GET /api/components/{id}/ndb, that the page of the NDB has (2.5e)
export function NdbServers({ comp, openVm, data: d }: { comp: any; openVm: any; data: any }) {
  const [q, setQ] = React.useState('');
  const word = q.trim().toLowerCase(),
    all = (r: any) =>
      [r.name, r.vmName, r.cluster, r.engine, ...r.ips, r.vm && r.vm.n, r.vm && r.vm.clName, ...r.dbs.flatMap((x: any) => [x.name, x.db, x.clone, ...x.inside])]
        .filter(Boolean)
        .join(' ')
        .toLowerCase(),
    rows = d.servers.filter((r: any) => !word || all(r).includes(word));
  return (
    <section aria-label="DB servers and databases" style={{ display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 }}>
      {U.row(
        12,
        U.h2('DB servers and databases'),
        d.noVm ? U.chip(n_of(d.noVm, 'DB server') + ' with no VM found', 'warn') : d.servers.length ? U.chip('Every DB server has its VM', 'ok') : null,
        d.at ? U.muted('Read ' + when(d.at, true), 14) : null,
      )}
      {d.servers.length > 5 ? <div style={{ maxWidth: 380 }}>{U.text(q, setQ, { aria: 'Find a DB server or a database', ph: 'A name of a database, a VM, an address' })}</div> : null}
      {d.servers.length
        ? U.table(
            'DB servers of ' + comp.name,
            [
              ['In NDB', 24],
              ['Its VM', 28],
              ['Databases', 36],
              ['State', 12],
            ],
            rows.map((r: any) => ({
              key: r.id,
              cells: [
                <>
                  {r.name}
                  {U.sub([r.engine, r.ips.join(', ')].filter(Boolean).join(' · '))}
                </>,
                r.vm ? (
                  <>
                    <button type="button" onClick={() => openVm(r.vm.cl, r.vm.id)} style={{ all: 'unset', cursor: 'pointer', color: USER.link, textDecoration: 'underline', fontWeight: 600 }}>
                      {r.vm.n}
                    </button>
                    {U.sub(r.vm.clName + ' · found by ' + r.vm.how)}
                  </>
                ) : (
                  <>
                    {U.chip('No VM found', 'warn')}
                    {U.sub('VM ' + (r.vmName || r.name) + (r.cluster ? ' on ' + r.cluster : '') + ': its cluster was not read yet, or the VM is gone')}
                  </>
                ),
                r.dbs.length ? (
                  r.dbs.map((x: any) => (
                    <span key={x.id + x.name} style={{ display: 'block', marginBottom: 6 }}>
                      <b style={{ fontWeight: 600 }}>{x.name}</b>
                      {x.role ? ' (' + x.role + ')' : ''}
                      {U.sub(dbNames(x) || x.engine)}
                    </span>
                  ))
                ) : (
                  <span style={{ color: USER.muted }}>none</span>
                ),
                r.status || '–',
              ],
            })),
            760,
          )
        : U.muted('NDB gave no DB server.')}
      {d.loose.length ? U.muted('On no DB server: ' + d.loose.map((x: any) => x.name + ' (' + x.engine + ')').join(', ') + '.', 14) : null}
    </section>
  );
}
