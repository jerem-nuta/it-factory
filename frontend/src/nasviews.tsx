import { Fragment, useEffect, useState } from 'react';
import { call } from './core/api';
import { ALERT, AMBER, BLUE, GREEN, LOOK, day, size, why } from './core/library';

// 2.7e (Jerem, 23 December 2026, 21:26: "grab informations on files and objects (folders, rights, stores and so on through a read only account)"):
// the file servers with their shares and the object stores with their buckets, as each Prism Central gave them. Reading only.
interface Ace {
  who: string;
  allow: boolean;
  can: string;
}
interface Share {
  id: string;
  name: string;
  path: string;
  proto: string;
  proto2: string;
  type: string;
  max: number;
  can: string;
  wide: string;
  nested: boolean;
  worm: boolean;
  enc: boolean;
  abe: boolean;
  squash: string;
  nfsCan: string;
  acl?: Ace[];
  nfs?: { can: string; squash: string; auth: string; clients: { clients: string[]; can: string; squash: string }[] } | null;
  quotas?: { who: string; kind: string; bytes: number; how: string }[] | null;
  noext?: string[];
  desc?: string;
}
interface Server {
  id: string;
  name: string;
  pc: string;
  on: string;
  domain: string;
  version: string;
  at: string;
  unread: boolean;
  shares: Share[];
  vms: { name: string; on: boolean; host: string; cards: { role: string; subnet: string; vlan: string; ips: string[] }[] }[];
}
export interface FilesView {
  servers: Server[];
  n: number;
  wide: number;
  all: boolean;
  who: string[];
  read: boolean;
}
interface Bucket {
  name: string;
  owner: string;
  versions: string;
  lock: boolean;
  lockSecs: number;
  objects: number | null;
  used: number | null;
  web: boolean;
  nfs: boolean;
  out: string;
  in: string;
  can: string;
  wide: string;
  policy?: { who: string[]; allow: boolean; reads: boolean; writes: boolean; on: string }[] | null;
  policyWhy?: string;
  read?: boolean;
}
interface KeysView {
  stores: { id: string; name: string; pc: string; guess: string; acc: string; url: string; at: string; why: string }[];
  accounts: { id: string; name: string }[];
}
interface Store {
  id: string;
  name: string;
  pc: string;
  on: string;
  domain: string;
  region: string;
  version: string;
  at: string;
  unread: boolean;
  buckets: Bucket[];
  cap?: number | null;
  used?: number | null;
  objects?: number | null;
  nodes?: number;
  ips?: string[];
  state?: string;
}
export interface ObjectsView {
  stores: Store[];
  n: number;
  all: boolean;
  read: boolean;
}

const TH = { textAlign: 'left' as const, padding: '10px 14px', fontSize: 13 },
  TD = { padding: '10px 14px', verticalAlign: 'top' as const },
  BOX = { overflowX: 'auto' as const, border: '1px solid var(--line)', borderRadius: 16 };
const NFS: Record<string, string> = { READ_WRITE: 'Reads and writes', READ_ONLY: 'Reads', NO_ACCESS: 'Nothing' },
  SQUASH: Record<string, string> = { ROOT_SQUASH: 'root becomes nobody', ALL_SQUASH: 'everyone becomes nobody', NONE: 'root stays root' };
const many = (n: number, one: string, more: string) => `${n} ${n === 1 ? one : more}`;

function Nothing({ read, what }: { read: boolean; what: string }) {
  return (
    <p className="m-0" style={LOOK}>
      {read
        ? `No Prism Central gave ${what} at its last reading. After the update, read each Prism Central once: Administration, Components, its page, Read now.`
        : `No Prism Central is read yet: Administration, Components, add one with the account that reads.`}
    </p>
  );
}

function One({ x }: { x: Share }) {
  return (
    <div className="col gap-10" style={{ padding: '4px 0 8px' }}>
      {x.desc ? <span className="muted">{x.desc}</span> : null}
      {x.acl?.length ? (
        <div>
          <b className="fs-14">Who may open it (the rights of the share)</b>
          <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
            {x.acl.map((a) => (
              <li key={a.who + a.can + String(a.allow)}>
                <span className="break">{a.who}</span>: {a.allow ? a.can : <span style={AMBER}>Refused</span>}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {x.nfs ? (
        <div>
          <b className="fs-14">NFS</b>
          <div>
            Every machine: {NFS[x.nfs.can] || x.nfs.can || 'not said'}
            {x.nfs.squash ? `, ${SQUASH[x.nfs.squash] || x.nfs.squash}` : ''}
            {x.nfs.auth ? `, sign-in ${x.nfs.auth}` : ''}
          </div>
          {x.nfs.clients.map((c, i) => (
            <div key={i} className="break">
              {c.clients.join(', ')}: {NFS[c.can] || c.can}
              {c.squash ? `, ${SQUASH[c.squash] || c.squash}` : ''}
            </div>
          ))}
        </div>
      ) : null}
      {x.quotas?.length ? (
        <div>
          <b className="fs-14">Quotas</b>
          {x.quotas.map((q) => (
            <div key={q.who + q.kind}>
              {q.who || 'Everyone'}: {size(q.bytes)} {q.how === 'HARD' ? '(no more can be written)' : q.how ? '(a warning only)' : ''}
            </div>
          ))}
        </div>
      ) : x.quotas === null ? (
        <span className="muted fs-14">Its quotas were not read.</span>
      ) : null}
      {x.noext?.length ? <span>Refused file types: {x.noext.join(', ')}</span> : null}
      <span className="muted fs-14">The rights of the folders inside the share are not read: Prism Central does not give them.</span>
    </div>
  );
}

export function Shares() {
  const [v, setV] = useState<FilesView | null>(null),
    [err, setErr] = useState(''),
    [who, setWho] = useState(''),
    [open, setOpen] = useState('');
  const load = (w: string) =>
    (call('GET', `/api/apps/files/shares?who=${encodeURIComponent(w)}`) as Promise<FilesView>).then(
      (r) => {
        setV(r);
        setErr('');
      },
      (e) => setErr(why(e)),
    );
  useEffect(() => {
    void load('');
  }, []);
  if (err)
    return (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    );
  if (!v) return <p className="muted">Reading…</p>;
  if (!v.servers.length && !v.who.length) return v.all ? <Nothing read={v.read} what="a file server" /> : <p className="muted">No share names you or one of your groups.</p>;
  return (
    <section aria-label="Shares" className="col gap-14">
      <div className="row wrap gap-10 middle">
        <b>
          {v.who.length ? `What ${v.who.join(', ')} may open: ` : ''}
          {many(v.n, 'share', 'shares')}
          {v.all && !v.who.length ? ` on ${many(v.servers.length, 'file server', 'file servers')}` : ''}
        </b>
        {v.wide ? <span style={AMBER}>{v.wide} open to everybody</span> : null}
        {!v.all ? <span className="muted fs-14">Those that name you or one of your groups.</span> : null}
      </div>
      {v.all ? (
        <form
          className="row wrap gap-10 middle"
          onSubmit={(e) => {
            e.preventDefault();
            void load(who.trim());
          }}
        >
          <input
            className="field"
            style={{ flex: '1 1 260px', maxWidth: 420 }}
            aria-label="What can this person or group open?"
            placeholder="What can this person or group open? A login or a group"
            value={who}
            onChange={(e) => setWho(e.target.value)}
            data-lpignore="true"
          />
          <button type="submit" className="btn" disabled={!who.trim()}>
            Look
          </button>
          {v.who.length ? (
            <button
              type="button"
              className="btn"
              onClick={() => {
                setWho('');
                void load('');
              }}
            >
              Every share
            </button>
          ) : null}
          <span className="muted fs-14">By the rights of the shares. Groups inside groups are not followed.</span>
        </form>
      ) : null}
      {v.who.length && !v.n ? <p className="muted m-0">No share names it, and none is open to everybody.</p> : null}
      {v.servers.map((f) => (
        <div key={f.id} className="col gap-8">
          <div className="row wrap gap-10 middle">
            <b style={{ fontSize: 17 }}>{f.name}</b>
            <span className="muted fs-14">{[f.on && `on ${f.on}`, f.pc, f.version && `Files ${f.version}`, f.domain, `read ${day(f.at)}`].filter(Boolean).join(' · ')}</span>
          </div>
          {f.vms?.length ? (
            <details>
              <summary className="w-600" style={{ minHeight: 40, cursor: 'pointer' }}>
                Its {many(f.vms.length, 'VM', 'VMs')} (FSVM), with their storage and client addresses
              </summary>
              <div style={BOX}>
                <table aria-label={`VMs of ${f.name}`} style={{ width: '100%', borderCollapse: 'collapse', minWidth: 560 }}>
                  <thead>
                    <tr>
                      {['VM', 'Host', 'Card', 'Subnet', 'Addresses'].map((h) => (
                        <th key={h} scope="col" className="muted w-500" style={TH}>
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {f.vms.flatMap((m) =>
                      (m.cards.length ? m.cards : [{ role: '—', subnet: '', vlan: '', ips: [] }]).map((k, i) => (
                        <tr key={m.name + i} style={{ borderTop: '1px solid var(--line)' }}>
                          <td style={TD}>
                            {i === 0 ? (
                              <>
                                <b className="break">{m.name}</b> {m.on ? null : <span style={AMBER}>Off</span>}
                              </>
                            ) : null}
                          </td>
                          <td style={TD}>{i === 0 ? m.host || '—' : ''}</td>
                          <td style={TD}>{k.role}</td>
                          <td style={TD}>
                            {k.subnet || '—'}
                            {k.vlan ? ` (VLAN ${k.vlan})` : ''}
                          </td>
                          <td style={TD} className="break">
                            {k.ips.join(', ') || '—'}
                          </td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </div>
              <small className="block muted" style={{ marginTop: 6 }}>
                Storage: the card on the network of the CVMs. Client: the other one, where people reach the shares. Network: no CVM of Components is on these subnets, so IT Factory cannot tell them
                apart.
              </small>
            </details>
          ) : null}
          {f.unread ? (
            <p className="m-0" style={LOOK}>
              Prism Central did not give the shares of this server: the account that reads may not see them.
            </p>
          ) : f.shares.length ? (
            <div style={BOX}>
              <table aria-label={`Shares of ${f.name}`} style={{ width: '100%', borderCollapse: 'collapse', minWidth: 640 }}>
                <thead>
                  <tr>
                    {['Share', 'Kind', v.all && !v.who.length ? 'Who may open it' : 'May', 'Size limit', ''].map((h) => (
                      <th key={h} scope="col" className="muted w-500" style={TH}>
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {f.shares.map((x) => {
                    const acl = x.acl || [];
                    return (
                      <Fragment key={x.id}>
                        <tr style={{ borderTop: '1px solid var(--line)' }}>
                          <td style={TD}>
                            <b className="break">{x.name}</b>
                            <small className="block muted break">{x.path}</small>
                          </td>
                          <td style={TD}>
                            {x.proto || '—'}
                            {x.proto2 && x.proto2 !== 'NONE' ? ` and ${x.proto2}` : ''}
                            {x.nfsCan ? (
                              <small className="block muted">
                                {NFS[x.nfsCan] || x.nfsCan}
                                {x.squash ? `, ${SQUASH[x.squash] || x.squash}` : ''}
                              </small>
                            ) : null}
                            {x.nested ? <small className="block muted">inside another share</small> : null}
                          </td>
                          <td style={TD}>
                            {v.all && !v.who.length ? (
                              <span className="break">
                                {acl
                                  .slice(0, 3)
                                  .map((a) => `${a.who} (${a.allow ? a.can.toLowerCase() : 'refused'})`)
                                  .join(', ') || (x.nfs ? 'Machines, by NFS' : '—')}
                                {acl.length > 3 ? `, +${acl.length - 3}` : ''}
                              </span>
                            ) : (
                              x.can || '—'
                            )}
                            <span className="row wrap gap-6" style={{ marginTop: 4 }}>
                              {x.wide ? <span style={AMBER}>{x.wide}</span> : null}
                              {x.worm ? <span style={BLUE}>Cannot be changed (WORM)</span> : null}
                              {x.enc ? <span style={GREEN}>Encrypted on the wire</span> : null}
                              {x.abe ? <span style={BLUE}>Access-based enumeration</span> : null}
                            </span>
                          </td>
                          <td style={TD}>{x.max ? `${x.max} GB` : '—'}</td>
                          <td style={TD}>
                            {v.all ? (
                              <button type="button" className="btn" aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? '' : x.id)}>
                                {open === x.id ? 'Close' : 'Open'}
                              </button>
                            ) : null}
                          </td>
                        </tr>
                        {open === x.id ? (
                          <tr>
                            <td colSpan={5} style={{ padding: '0 14px 10px' }}>
                              <One x={x} />
                            </td>
                          </tr>
                        ) : null}
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <span className="muted">No share.</span>
          )}
        </div>
      ))}
    </section>
  );
}

const does = (x: { reads: boolean; writes: boolean }) => (x.reads && x.writes ? 'reads and writes' : x.writes ? 'writes' : 'reads');

function Policy({ b }: { b: Bucket }) {
  if (!b.read) return <span className="muted">Not read</span>;
  if (b.policyWhy) return <span className="muted break">Not read: {b.policyWhy}</span>;
  if (!b.policy?.length) return <span>Its owner only</span>;
  return (
    <span className="col" style={{ gap: 2 }}>
      {b.policy.map((x, i) => (
        <span key={i} className="break">
          {x.who.join(', ')}: {x.allow ? does(x) : <span style={AMBER}>refused</span>}
          {x.on && x.on !== '*, the bucket itself' && x.on !== '*' ? <small className="muted"> in {x.on}</small> : null}
        </span>
      ))}
    </span>
  );
}

function StoreKey({ id, onDone }: { id: string; onDone: () => void }) {
  const [k, setK] = useState<KeysView | null>(null),
    [acc, setAcc] = useState(''),
    [url, setUrl] = useState(''),
    [say, setSay] = useState(''),
    [busy, setBusy] = useState(false);
  const load = () =>
    (call('GET', '/api/apps/objects/keys') as Promise<KeysView>).then((r) => {
      const s = r.stores.find((x) => x.id === id);
      setK(r);
      setAcc(s?.acc || '');
      setUrl(s?.url || s?.guess || '');
    });
  const save = async (account: string) => {
    setBusy(true);
    setSay('');
    try {
      const r = (await call('PUT', '/api/apps/objects/keys', { store: id, acc: account, url })) as { read: number };
      setSay(account ? `Saved. ${many(r.read, 'bucket', 'buckets')} asked.` : 'Taken away.');
      await load();
      onDone();
    } catch (e) {
      setSay(why(e));
    }
    setBusy(false);
  };
  const s = k?.stores.find((x) => x.id === id);
  return (
    <details onToggle={(e) => (e.target as HTMLDetailsElement).open && !k && void load()}>
      <summary className="w-600" style={{ minHeight: 40, cursor: 'pointer' }}>
        Who may read and write its buckets: the access key that reads the policies
      </summary>
      {k ? (
        <div className="col gap-10" style={{ maxWidth: 760 }}>
          <span className="muted fs-14">
            A vault account that opens without approval: its user name is the access key, its password the secret key. IT Factory only asks the policy of each bucket (S3 GetBucketPolicy), at each
            reading of Prism Central. Give it a key that may read the policies and nothing more.
          </span>
          <div className="row wrap gap-10">
            <select className="field" aria-label="Vault account" value={acc} onChange={(e) => setAcc(e.target.value)} style={{ flex: '1 1 220px' }}>
              <option value="">Choose a vault account</option>
              {k.accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
            <input
              className="field"
              aria-label="S3 endpoint"
              placeholder="https://objects.lab.example"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              style={{ flex: '2 1 280px' }}
              data-lpignore="true"
            />
          </div>
          <div className="row wrap gap-10 middle">
            <button type="button" className="btn main" disabled={busy || !acc || !url.trim()} onClick={() => void save(acc)}>
              {busy ? 'Reading…' : s?.acc ? 'Save and read again' : 'Save and read'}
            </button>
            {s?.acc ? (
              <button type="button" className="btn" disabled={busy} onClick={() => void save('')}>
                Take the key away
              </button>
            ) : null}
            {say ? <span role="status">{say}</span> : null}
          </div>
          {s?.why ? (
            <p className="m-0" style={LOOK}>
              Last reading{s.at ? `, ${day(s.at)}` : ''}: {s.why}
            </p>
          ) : s?.at ? (
            <span className="muted fs-14">Policies read {day(s.at)}.</span>
          ) : null}
        </div>
      ) : (
        <span className="muted">Reading…</span>
      )}
    </details>
  );
}

const days = (secs: number) => (secs >= 86400 ? many(Math.round(secs / 86400), 'day', 'days') : secs ? many(Math.round(secs / 3600), 'hour', 'hours') : '');

export function Buckets() {
  const [v, setV] = useState<ObjectsView | null>(null),
    [err, setErr] = useState('');
  const load = () => call('GET', '/api/apps/objects/buckets').then(setV, (e) => setErr(why(e)));
  useEffect(() => {
    void load();
  }, []);
  if (err)
    return (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    );
  if (!v) return <p className="muted">Reading…</p>;
  if (!v.stores.length) return v.all ? <Nothing read={v.read} what="an object store" /> : <p className="muted">No bucket is yours.</p>;
  return (
    <section aria-label="Buckets" className="col gap-14">
      <div className="row wrap gap-10 middle">
        <b>
          {many(v.n, 'bucket', 'buckets')}
          {v.all ? ` in ${many(v.stores.length, 'object store', 'object stores')}` : ''}
        </b>
        {!v.all ? <span className="muted fs-14">Those you own, and those whose policy names you or one of your groups.</span> : null}
      </div>
      {v.stores.map((o) => (
        <div key={o.id} className="col gap-8">
          <div className="row wrap gap-10 middle">
            <b style={{ fontSize: 17 }}>{o.name}</b>
            {o.state && o.state !== 'OBJECT_STORE_AVAILABLE' ? <span style={AMBER}>{o.state.replace(/_/g, ' ').toLowerCase()}</span> : null}
            <span className="muted fs-14">
              {[
                o.on && `on ${o.on}`,
                o.pc,
                o.domain,
                o.version && `Objects ${o.version}`,
                o.nodes ? many(o.nodes, 'node', 'nodes') : '',
                o.used != null ? `${size(o.used)} used${o.cap ? ` of ${o.cap} GiB` : ''}` : '',
                o.ips?.length ? o.ips.join(', ') : '',
                `read ${day(o.at)}`,
              ]
                .filter(Boolean)
                .join(' · ')}
            </span>
          </div>
          {o.unread ? (
            <p className="m-0" style={LOOK}>
              Prism Central did not give the buckets of this store: it needs the Objects API 4.1, or the account that reads may not see them.
            </p>
          ) : o.buckets.length ? (
            <div style={BOX}>
              <table aria-label={`Buckets of ${o.name}`} style={{ width: '100%', borderCollapse: 'collapse', minWidth: 640 }}>
                <thead>
                  <tr>
                    {['Bucket', 'Owner', v.all ? 'Who may read and write' : 'You', 'Objects', 'Size', 'Protection'].map((h) => (
                      <th key={h} scope="col" className="muted w-500" style={TH}>
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {o.buckets.map((b) => (
                    <tr key={b.name} style={{ borderTop: '1px solid var(--line)' }}>
                      <td style={TD}>
                        <b className="break">{b.name}</b>
                      </td>
                      <td style={TD}>{b.owner || '—'}</td>
                      <td style={TD}>
                        {v.all ? <Policy b={b} /> : b.can || '—'}
                        {b.wide ? (
                          <span className="block" style={{ marginTop: 4 }}>
                            <span style={AMBER}>{b.wide}</span>
                          </span>
                        ) : null}
                      </td>
                      <td style={TD}>{b.objects ?? '—'}</td>
                      <td style={TD}>{b.used != null ? size(b.used) : '—'}</td>
                      <td style={TD}>
                        <span className="row wrap gap-6">
                          {b.lock ? <span style={GREEN}>Locked{days(b.lockSecs) ? ` ${days(b.lockSecs)}` : ''}</span> : null}
                          {b.versions === 'ENABLED' ? <span style={GREEN}>Versions kept</span> : b.versions === 'SUSPENDED' ? <span style={AMBER}>Versions stopped</span> : null}
                          {b.out ? <span style={BLUE}>Copied to another store</span> : null}
                          {b.web ? <span style={AMBER}>Website</span> : null}
                          {b.nfs ? <span style={BLUE}>Also by NFS</span> : null}
                          {!b.lock && b.versions !== 'ENABLED' && !b.out ? <span className="muted">None</span> : null}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <span className="muted">No bucket.</span>
          )}
          {v.all ? <StoreKey id={o.id} onDone={() => void load()} /> : null}
        </div>
      ))}
    </section>
  );
}
