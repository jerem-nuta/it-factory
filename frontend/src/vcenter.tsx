import { accName } from './core/accounts';
import { errorText } from './core/words';
// 2.4a: reading a vCenter (itfactory/vcenter.py), as a Prism Central is read. In the component's form (Edit), for a vCenter: its
// address, a vault account that opens without approval (the vCenter role Read-only), read at each automatic scan or not; Save and
// read now, Read now, Stop reading; then Look for clusters, and Add the ticked clusters with their ESXi hosts. In Network, Port groups:
// every port group of every vCenter read, matched to Network by its VLAN. Admins only. Nothing is ever written to vCenter.
import React from 'react';
import { certLink } from './kit';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { Account } from './core/answers';

const C = {
  navy: '#101a3a',
  blue: '#2346e8',
  grey: '#55607f',
  red: '#9b1219',
  redBg: '#fde8e6',
  soft: '#eef1f8',
  line: '#dce1ee',
  amber: '#5c3b00',
  amberBg: '#fff1d6',
};
const MONO = "'JetBrains Mono', Consolas, monospace";
const input = (o: { width?: string; minWidth?: number; boxSizing?: string; fontFamily?: string; maxWidth?: number; background?: string; border?: string }) => ({
  minHeight: 44,
  padding: '0 12px',
  borderRadius: 10,
  border: '1px solid #8a94b3',
  font: 'inherit',
  background: '#fff',
  color: C.navy,
  ...o,
});
const btn = (label: string, onClick: () => Promise<void>, o: { disabled?: boolean; primary?: boolean } = {}) => (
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
const chip = (t: string, warn?: boolean) => (
  <span
    style={{
      display: 'inline-flex',
      alignItems: 'center',
      minHeight: 24,
      padding: '0 9px',
      borderRadius: 999,
      fontSize: 13,
      fontWeight: 650,
      background: warn ? C.amberBg : C.soft,
      color: warn ? C.amber : C.navy,
      whiteSpace: 'nowrap',
    }}
  >
    {t}
  </span>
);
const speed = (mb: any) => (!mb ? '' : mb >= 1000 ? mb / 1000 + ' Gbit/s' : mb + ' Mbit/s');

function Clusters({ comp, call, act }: { comp: any; call: any; act: any }) {
  const [res, setRes] = React.useState<any>(null);
  const [pick, setPick] = React.useState<any[]>([]);
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState('');
  const look = async () => {
    setBusy(true);
    setErr('');
    try {
      const d = await call('POST', `/api/components/${comp.id}/vcenter/clusters`);
      setRes(d.clusters);
      setPick(d.clusters.filter((x: any) => ['new', 'changes'].includes(x.state) && !x.problem).map((x: any) => x.key));
    } catch (e) {
      setErr(errorText(e));
    }
    setBusy(false);
  };
  const add = async () => {
    setBusy(true);
    const r = await act('POST', `/api/components/${comp.id}/vcenter/clusters/add`, { keys: pick });
    setBusy(false);
    if (r) {
      setRes(r.clusters);
      setPick([]);
    }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
        {btn(busy ? 'Looking…' : 'Look for clusters', look, { disabled: busy })}
        {res && pick.length ? btn('Add the ' + pick.length + ' ticked cluster' + (pick.length > 1 ? 's' : ''), add, { primary: true, disabled: busy }) : null}
      </div>
      {err ? (
        <p role="alert" style={{ margin: 0, color: C.red }}>
          {err}
        </p>
      ) : null}
      {res ? (
        res.map((r: any) => (
          <section key={r.key} aria-label={r.name} style={{ border: '1px solid ' + C.line, borderRadius: 14, padding: 14, display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
              {['new', 'changes'].includes(r.state) && !r.problem && !r.done ? (
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 650, fontSize: 17 }}>
                  <input
                    type="checkbox"
                    checked={pick.includes(r.key)}
                    onChange={() => setPick(pick.includes(r.key) ? pick.filter((k) => k !== r.key) : pick.concat(r.key))}
                    style={{ width: 20, height: 20 }}
                  />
                  {r.name}
                </label>
              ) : (
                <span style={{ fontWeight: 650, fontSize: 17 }}>{r.name}</span>
              )}
              {r.done
                ? chip(r.state === 'changes' ? 'Changed' : 'Added as ' + r.as)
                : r.state === 'changes'
                  ? chip('In Components: ' + r.as + ', hosts to add', true)
                  : r.state === 'there'
                    ? chip('In Components: ' + r.as)
                    : r.state === 'nutanix'
                      ? chip('Nutanix: from Prism Central')
                      : chip('New')}
              {r.storage ? chip('Storage: ' + r.storage) : chip('Storage not read', true)}
              {chip((r.ha ? 'HA' : 'No HA') + ' · ' + (r.drs ? 'DRS' : 'no DRS'))}
              {chip(r.vms + ' VM' + (r.vms === 1 ? '' : 's'))}
            </div>
            {r.problem ? (
              <p role="alert" style={{ margin: 0, padding: '8px 10px', borderRadius: 10, background: C.redBg, color: C.red }}>
                {r.problem}
              </p>
            ) : null}
            {(r.changes || []).map((n: any, i: number) => (
              <p key={'c' + i} style={{ margin: 0, fontWeight: 600 }}>
                {n}
              </p>
            ))}
            {(r.notes || []).map((n: any, i: number) => (
              <p key={i} style={{ margin: 0, color: C.amber }}>
                {n}
              </p>
            ))}
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', minWidth: 720, borderCollapse: 'collapse', fontSize: 14 }}>
                <thead>
                  <tr>
                    {['ESXi host', 'Version', 'Model', 'Management', 'Uplinks (CDP or LLDP)'].map((t) => (
                      <th key={t} scope="col" style={{ textAlign: 'left', padding: '6px 8px', color: C.grey, fontWeight: 500, borderBottom: '1px solid ' + C.line }}>
                        {t}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {r.hosts.map((x: any) => (
                    <tr key={x.name}>
                      <th scope="row" style={{ textAlign: 'left', padding: 8, borderBottom: '1px solid ' + C.line }}>
                        {x.name}
                        {x.maint ? <div>{chip('Maintenance mode', true)}</div> : null}
                      </th>
                      <td style={{ padding: 8, borderBottom: '1px solid ' + C.line }}>{x.version || '–'}</td>
                      <td style={{ padding: 8, borderBottom: '1px solid ' + C.line }}>{x.model || '–'}</td>
                      <td style={{ padding: 8, borderBottom: '1px solid ' + C.line, fontFamily: MONO }}>{x.mgmt || '–'}</td>
                      <td style={{ padding: 8, borderBottom: '1px solid ' + C.line }}>
                        {x.uplinks.map((u: any) => (
                          <div key={u.dev}>
                            <span style={{ fontFamily: MONO }}>{u.dev}</span>
                            {' ' + [speed(u.speed), u.sw ? u.sw + ' ' + u.port + ' (' + u.via + ')' : 'no neighbour'].filter(Boolean).join(' · ')}
                          </div>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))
      ) : (
        <p style={{ margin: 0, color: C.grey }}>
          Look for clusters lists what the last reading found, new or already in Components; the ones ticked are added with their ESXi hosts, or get the hosts they miss. Nothing is removed.
        </p>
      )}
    </div>
  );
}

const byName = (comp: any) => 'https://' + ((comp.fqdns || [])[0] || (comp.ips || [])[0] || 'vcenter');
// draft: a vCenter that is not saved yet (2.5a, New component): the form only, sent by the page once the component exists
export function VcenterSetup({
  comp,
  accounts,
  act,
  call,
  draft,
}: {
  comp: any;
  accounts: Account[];
  act: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, ok?: string) => Promise<ApiAnswer<M, P> | null>;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  draft?: any;
}) {
  const cfg = comp.meta?.vc || {};
  const [f, setF] = React.useState({
    url: cfg.url || (draft ? '' : byName(comp)),
    acc: cfg.acc || '',
    env: cfg.env || '',
    on: cfg.on !== false,
    add: cfg.url ? !!cfg.add : true,
  });
  const [busy, setBusy] = React.useState(false);
  const [res, setRes] = React.useState<any>(null);
  const accs = accounts.filter((a: any) => !a.approval && (a.has || []).length),
    a = accs.find((x: any) => x.id === f.acc);
  const url = f.url || (draft ? byName(comp) : '');
  React.useEffect(() => {
    if (draft) draft({ url: url.trim(), acc: f.acc, env: f.env, on: f.on, add: f.add });
  }, [url, f.acc, f.env, f.on, f.add]);
  const run = async (method: string, path: string, body?: any) => {
    setBusy(true);
    const r = await act(method as any, path, body);
    setBusy(false);
    setRes(r);
  };
  return (
    <section aria-labelledby="vc-t" style={{ display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0, padding: 16, borderRadius: 14, background: '#f8f0ef' }}>
      <h2 id="vc-t" style={{ margin: 0, fontSize: 19, fontWeight: 650 }}>
        Read this vCenter
      </h2>
      <p style={{ margin: 0, color: C.grey, maxWidth: '80ch' }}>
        Its clusters and their storage (Nutanix, vSAN, external or local), its ESXi hosts with their cards and the switch port each one reaches, its switches and port groups with their VLANs, and its
        VMs. Only reading: give the account the vCenter role Read-only, at the top of the inventory, propagated.
      </p>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' }}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, fontWeight: 500, flex: '1 1 240px', minWidth: 0, maxWidth: 360 }}>
          Address of vCenter
          <input
            value={url}
            placeholder="https://vcenter.emeagso2026.local"
            onChange={(e) => setF({ ...f, url: e.target.value })}
            style={input({ width: '100%', minWidth: 0, boxSizing: 'border-box', fontFamily: MONO }) as any}
          />
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, fontWeight: 500, flex: '1 1 240px', minWidth: 0, maxWidth: 480 }}>
          Account of the vault
          <select
            value={f.acc}
            onChange={(e) => {
              const x = accs.find((y: any) => y.id === e.target.value);
              setF({ ...f, acc: e.target.value, env: x ? x.has[0] : '' });
            }}
            style={input({ width: '100%', minWidth: 0, boxSizing: 'border-box' }) as any}
          >
            {[
              <option key="" value="">
                {accs.length ? 'Choose an account' : 'No account without approval has a password'}
              </option>,
            ].concat(
              accs.map((x: any) => (
                <option key={x.id} value={x.id}>
                  {accName(x) + (x.desc ? ', ' + x.desc : '')}
                </option>
              )),
            )}
          </select>
        </label>
        {a && a.has.length > 1 ? (
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, fontWeight: 500 }}>
            Its password for
            <select value={f.env} onChange={(e) => setF({ ...f, env: e.target.value })} style={input({ minWidth: 180 }) as any}>
              {a.has.map((e: any) => (
                <option key={e} value={e}>
                  {e || 'The same in every environment'}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, minHeight: 44 }}>
          <input type="checkbox" checked={f.on} onChange={(e) => setF({ ...f, on: e.target.checked })} style={{ width: 20, height: 20 }} />
          Read again at each automatic scan
        </label>
      </div>
      <label style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
        <input type="checkbox" checked={f.add} onChange={(e) => setF({ ...f, add: e.target.checked })} style={{ width: 20, height: 20, margin: '2px 0 0', flex: 'none' }} />
        <span>
          <span style={{ fontWeight: 600 }}>Add what the readings find</span>
          <span style={{ display: 'block', fontSize: 14, color: C.grey, maxWidth: '80ch' }}>
            At each reading: its new clusters with their ESXi hosts, the switches they are plugged into, and the subnets whose range it knows (every user sees them in Network); the other port groups
            keep the name of their VLAN. Nothing is changed or removed, and what you delete here is not added again.
          </span>
        </span>
      </label>
      {draft ? (
        <p style={{ margin: 0, fontWeight: 600 }}>
          {f.acc ? 'It is read when you press Save component.' : 'Choose an account, and it is read when you press Save component. Or leave it, and come back here later.'}
        </p>
      ) : (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
          {btn('Save and read now', () => run('PUT', `/api/components/${comp.id}/vcenter`, { url: f.url.trim(), acc: f.acc, env: f.env, on: f.on, add: f.add }), {
            primary: true,
            disabled: busy || !/^https:\/\//.test(f.url.trim()) || !f.acc,
          })}
          {cfg.url ? btn('Read now', () => run('POST', `/api/components/${comp.id}/vcenter/read`), { disabled: busy }) : null}
          {cfg.url ? btn('Stop reading', () => run('DELETE', `/api/components/${comp.id}/vcenter`), { disabled: busy }) : null}
        </div>
      )}
      {busy ? (
        <p role="status" style={{ margin: 0, color: C.grey }}>
          Reading vCenter…
        </p>
      ) : null}
      {res && res.ok === false ? (
        <p role="alert" style={{ margin: 0, padding: '10px 12px', borderRadius: 10, background: C.redBg, color: C.red }}>
          {res.error}
          {certLink(res.error, f.url)}
        </p>
      ) : null}
      {res && res.ok ? (
        <ul aria-label="What it found" style={{ margin: 0, paddingLeft: 20 }}>
          {res.lines.map((l: any, i: number) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      ) : null}
      {!res && cfg.at ? (
        <p role="status" style={{ margin: 0 }}>
          {'Last read ' + cfg.at.replace('T', ' ') + ': ' + (cfg.seen || '') + (cfg.took ? ' (' + cfg.took + ' s, ' + cfg.calls + ' calls)' : '') + '.'}
        </p>
      ) : null}
      {!res && cfg.err ? (
        <p role="alert" style={{ margin: 0, color: C.red }}>
          {'Last try: ' + cfg.err}
          {certLink(cfg.err, cfg.url)}
        </p>
      ) : null}
      {cfg.url ? <Clusters comp={comp} call={call} act={act} /> : null}
    </section>
  );
}

export function PortGroupsView({ call }: { call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>> }) {
  const [d, setD] = React.useState<any>(null);
  const [q, setQ] = React.useState('');
  React.useEffect(() => {
    call('GET', '/api/vcenter/portgroups').then(setD, (e: any) => setD({ err: e.message }));
  }, []);
  if (!d)
    return (
      <p role="status" style={{ color: C.grey }}>
        Reading the port groups…
      </p>
    );
  if (d.err) return <p role="alert">{d.err}</p>;
  if (!d.vcenters.length) return <p style={{ margin: 0, color: C.grey }}>No vCenter read yet. In Administration, Components, open a vCenter, Edit, Read this vCenter.</p>;
  const ql = q.trim().toLowerCase();
  const rows = d.rows.filter((r: any) => !ql || (r.name + ' ' + r.sw + ' ' + r.how + ' ' + r.subnets.map((x: any) => x.cidr).join(' ')).toLowerCase().includes(ql));
  const missing = d.rows.filter((r: any) => r.missing).length;
  const cell = { padding: 10, borderBottom: '1px solid ' + C.line, verticalAlign: 'top', textAlign: 'left' };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <p style={{ margin: 0, color: C.grey, maxWidth: '80ch' }}>
        {'Every port group of ' +
          d.vcenters.map((v: any) => v.name).join(', ') +
          ', matched to Network by its VLAN. ' +
          (missing ? missing + ' port group' + (missing > 1 ? 's carry VLANs' : ' carries a VLAN') + ' that Network does not have.' : 'Every VLAN is in Network.')}
      </p>
      {d.vcenters
        .filter((v: any) => v.wsErr)
        .map((v: any) => (
          <p key={v.id} role="alert" style={{ margin: 0, color: C.amber }}>
            {v.name + ': ' + v.wsErr}
          </p>
        ))}
      <input
        type="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        aria-label="Find a port group, a switch, a VLAN or a subnet"
        placeholder="Port group, switch, VLAN or subnet"
        style={input({ maxWidth: 420, background: C.soft, border: '1px solid transparent' }) as any}
      />
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', minWidth: 860, borderCollapse: 'collapse' }}>
          <thead>
            <tr>
              {[
                ['Port group', '22%'],
                ['Switch', '20%'],
                ['VLAN', '16%'],
                ['Subnet in Network', '24%'],
                ['Hosts', '8%'],
                ['vCenter', '10%'],
              ].map(([t, w]) => (
                <th
                  key={t}
                  scope="col"
                  style={{
                    width: w,
                    padding: '8px 10px',
                    textAlign: 'left',
                    fontWeight: 500,
                    fontSize: 14,
                    color: C.grey,
                    borderBottom: '1px solid ' + C.line,
                  }}
                >
                  {t}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r: any, i: number) => (
              <tr key={i}>
                <th scope="row" style={{ ...cell, fontWeight: 600 } as any}>
                  {r.name}
                </th>
                <td style={cell as any}>
                  {r.sw}
                  <div style={{ color: C.grey, fontSize: 13 }}>{r.kind === 'distributed' ? 'Distributed switch' : 'Standard switch'}</div>
                </td>
                <td style={{ ...cell, fontFamily: MONO } as any}>{r.how}</td>
                <td style={cell as any}>
                  {r.subnets.length
                    ? r.subnets.map((x: any) => (
                        <div key={x.id}>
                          {x.name + ' · '}
                          <span style={{ fontFamily: MONO }}>{x.cidr}</span>
                        </div>
                      ))
                    : r.missing
                      ? chip('Not in Network', true)
                      : '–'}
                </td>
                <td style={cell as any}>{String(r.hosts)}</td>
                <td style={cell as any}>{r.vc}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
