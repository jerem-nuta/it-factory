import React from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { call } from '../core/api';
import { AppIcon } from '../core/appicon';
import { engineIcon } from '../core/devops';
import { Base } from '../core/page';

// 2.6e (Jerem, 21 December 2026, samples 1 to 3, "Ok" at 18:32): a PostgreSQL database made by NDB 2.12, single VM or high availability.
// The choices are read from NDB when an NDB is picked; the passwords are made and saved by IT Factory; your NDB password is typed at Create, never kept.
interface Ndb {
  id: string;
  name: string;
  env: string;
  version: string;
}
interface Ver {
  id: string;
  name: string;
  published: boolean;
  deprecated: boolean;
}
interface Prof {
  id: string;
  name: string;
  topology: string;
  status: string;
  versions?: Ver[];
  vcpu?: string;
  cores?: string;
  mem?: string;
}
interface Named {
  id: string;
  name: string;
}
interface Choices {
  software: Prof[];
  compute: Prof[];
  network: Prof[];
  params: Prof[];
  slas: Named[];
  clusters: Named[];
}
interface Info {
  ndbs: Ndb[];
  tags: string[];
  share: Record<string, [string, string]>;
  keys: { id: string; name: string; type: string }[];
  boss: boolean;
  me: string;
  engines: { id: string; name: string; ready: boolean; on: boolean }[];
  snapshot: string;
}
interface Node {
  vm: string;
  cluster: string;
  role: string;
}
interface More {
  port: string;
  user: string;
  collate: string;
  ctype: string;
  writePort: string;
  readPort: string;
  sync: boolean;
  patroni: string;
  walDays: string;
}
interface Form {
  tag: string;
  ndb: string;
  engine: string;
  ha: boolean;
  name: string;
  db: string;
  vm: string;
  cluster: string;
  size: string;
  desc: string;
  software: string;
  version: string;
  compute: string;
  network: string;
  params: string;
  sla: string;
  snapshot: string;
  sshKey: string;
  for: string;
  own: boolean;
  group: string;
  proxyCluster: string;
  nodes: Node[];
  more: More;
}
interface Plan {
  steps: { what: string; how: string }[];
  problems: string[];
  own: boolean;
  owner: string;
}
type Ad = { n: string; ou: string };
type St = { f: Form; info: Info | null; ch: Choices | null; err: string; plan: Plan | null; login: string; pw: string; busy: boolean; open: boolean; gq: string; gl: Ad[] | null; gwhy: string };

const MORE: More = { port: '5432', user: 'postgres', collate: '', ctype: '', writePort: '5000', readPort: '5001', sync: true, patroni: 'patroni', walDays: '2' };
const FORM: Form = {
  tag: 'Staging',
  ndb: '',
  engine: 'postgres_database',
  ha: false,
  name: '',
  db: '',
  vm: '',
  cluster: '',
  size: '100',
  desc: '',
  software: '',
  version: '',
  compute: '',
  network: '',
  params: '',
  sla: '',
  snapshot: '17:00',
  sshKey: '',
  for: '',
  own: true,
  group: '',
  proxyCluster: '',
  nodes: [
    { vm: '', cluster: '', role: 'Primary' },
    { vm: '', cluster: '', role: 'Secondary' },
    { vm: '', cluster: '', role: 'Secondary' },
  ],
  more: MORE,
};
const WHY = (e: unknown) => (e instanceof Error ? e.message : String(e));
const fits = (p: Prof, ha: boolean) => ['all', '', ha ? 'cluster' : 'single'].includes(p.topology);
const newest = (p?: Prof) => (p?.versions || []).filter((v) => v.published && !v.deprecated).sort((a, b) => b.name.localeCompare(a.name, undefined, { numeric: true }))[0];
const SEG = { display: 'inline-flex', gap: 2, padding: 3, borderRadius: 12, background: 'var(--soft)', border: '1px solid var(--line)' },
  SEGB = (on: boolean) => ({ minHeight: 40, padding: '0 14px', border: 0, borderRadius: 9, background: on ? '#ffffff' : 'transparent', fontWeight: on ? 650 : 500, color: 'var(--ink)' }),
  NOTE = { fontSize: 13, margin: '4px 0 0' },
  ALERT = { padding: '12px 14px', borderRadius: 12, background: '#fde8e6', color: '#7a0f15' };

export class NewDatabase extends Base<St> {
  state: St = { f: FORM, info: null, ch: null, err: '', plan: null, login: '', pw: '', busy: false, open: false, gq: '', gl: null, gwhy: '' };
  private gt = 0;
  /** The AD groups while the name is typed: any group of AD for who manages Databases, else the person's own. */
  find(q: string) {
    this.setState({ gq: q });
    window.clearTimeout(this.gt);
    this.gt = window.setTimeout(async () => {
      try {
        const r = (await call('GET', `/api/databases/groups?q=${encodeURIComponent(q)}`)) as { groups: Ad[]; why?: string };
        if (this.state.gq === q) this.setState({ gl: r.groups, gwhy: r.why || '' });
      } catch (e) {
        this.setState({ gl: [], gwhy: WHY(e) });
      }
    }, 250);
  }
  componentWillUnmount() {
    window.clearTimeout(this.gt);
  }
  renderVals() {
    return {};
  }
  async componentDidMount() {
    try {
      const info = (await call('GET', '/api/databases/ndbs')) as Info;
      const ndb = info.ndbs[0]?.id || '';
      const engine = info.engines.find((e) => e.on)?.id || '';
      this.setState({ info, login: info.me.split('@')[0], f: { ...this.state.f, ndb, engine, for: info.me, snapshot: info.snapshot || this.state.f.snapshot } });
      if (ndb && engine) await this.read(ndb, engine);
    } catch (e) {
      this.setState({ err: WHY(e) });
    }
  }
  async read(ndb: string, engine = this.state.f.engine) {
    this.setState({ ch: null, err: '' });
    try {
      const ch = (await call('GET', `/api/databases/choices?ndb=${encodeURIComponent(ndb)}&engine=${encodeURIComponent(engine)}`)) as Choices;
      this.setState({ ch }, () => this.pick());
    } catch (e) {
      this.setState({ err: WHY(e) });
    }
  }
  /** The usual choices, once NDB has answered or the architecture changed. */
  pick() {
    const { ch, f } = this.state;
    if (!ch) return;
    const ok = (l: Prof[], now: string) => (l.some((p) => p.id === now && fits(p, f.ha)) ? now : l.find((p) => fits(p, f.ha))?.id || '');
    const software = ok(ch.software, f.software),
      sw = ch.software.find((p) => p.id === software),
      cl = f.cluster || ch.clusters[0]?.id || '';
    this.set({
      software,
      version: sw?.versions?.some((v) => v.id === f.version) ? f.version : newest(sw)?.id || '',
      compute: ok(ch.compute, f.compute),
      network: ok(ch.network, f.network),
      params: ok(ch.params, f.params),
      sla: f.sla || ch.slas[0]?.id || '',
      cluster: cl,
      proxyCluster: f.proxyCluster || cl,
      nodes: f.nodes.map((n) => ({ ...n, cluster: n.cluster || cl })),
    });
  }
  set(x: Partial<Form>) {
    this.setState({ f: { ...this.state.f, ...x }, plan: null, open: false });
  }
  more(x: Partial<More>) {
    this.set({ more: { ...this.state.f.more, ...x } });
  }
  /** What is sent: the names that follow from the name, and the size as a number. */
  sent() {
    const f = this.state.f,
      name = f.name.trim();
    return {
      ...f,
      name,
      db: f.db.trim() || name,
      vm: f.vm.trim() || `${name}-db`,
      size: Number(f.size) || 0,
      nodes: f.nodes.map((n, i) => ({ ...n, vm: n.vm.trim() || `${name}-${i + 1}` })),
      more: { ...f.more, port: Number(f.more.port) || 5432, writePort: Number(f.more.writePort) || 5000, readPort: Number(f.more.readPort) || 5001, walDays: Number(f.more.walDays) || 2 },
    };
  }
  async check() {
    this.setState({ busy: true, err: '' });
    try {
      const plan = (await call('POST', '/api/databases/check', { form: this.sent() })) as Plan;
      this.setState({ plan, busy: false });
      return plan;
    } catch (e) {
      this.setState({ err: WHY(e), busy: false });
      return null;
    }
  }
  async create() {
    const plan = this.state.plan || (await this.check());
    if (!plan || plan.problems.length) return;
    if (plan.own && !this.state.open) return this.setState({ open: true });
    this.setState({ busy: true, err: '' });
    try {
      await call('POST', '/api/databases', { form: this.sent(), login: this.state.login, password: this.state.pw });
      this.setState({ pw: '', busy: false });
      location.hash = '#Databases';
    } catch (e) {
      this.setState({ err: WHY(e), busy: false, pw: '' });
    }
  }
  render() {
    const v = this.common() as unknown as ShellVals,
      { f, info, ch, err, plan, busy, open } = this.state;
    const boss = !!info?.boss,
      lv = info?.share[f.tag] || ['VIEW', 'VIEW'],
      ndb = info?.ndbs.find((x) => x.id === f.ndb),
      sw = ch?.software.find((p) => p.id === f.software),
      name = f.name.trim() || 'orders';
    const field = (id: string, label: string, el: React.ReactNode, note?: React.ReactNode, wide = '1 1 220px') => (
      <div className="col gap-6 min-0" style={{ flex: wide }}>
        <label htmlFor={id} className="w-500">
          {label}
        </label>
        {el}
        {note ? (
          <p className="muted" style={NOTE}>
            {note}
          </p>
        ) : null}
      </div>
    );
    const text = (id: string, value: string, on: (x: string) => void, ph = '') => (
      <input id={id} type="text" autoComplete="off" value={value} placeholder={ph} onChange={(e) => on(e.target.value)} className="field" />
    );
    const pick = (id: string, value: string, on: (x: string) => void, rows: { id: string; name: string }[], empty = 'None in NDB') => (
      <select id={id} value={value} onChange={(e) => on(e.target.value)} className="field">
        {rows.length ? (
          rows.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))
        ) : (
          <option value="">{empty}</option>
        )}
      </select>
    );
    const profs = (l: Prof[] | undefined) =>
      (l || []).filter((p) => fits(p, f.ha)).map((p) => ({ id: p.id, name: p.vcpu ? `${p.name} · ${p.vcpu} vCPU × ${p.cores || 1} core, ${p.mem} GB` : p.name }));
    const comp = ch?.compute.find((p) => p.id === f.compute),
      size = comp?.vcpu ? `${comp.name} · ${comp.vcpu} × ${comp.cores || 1}, ${comp.mem} GB` : comp?.name || '—';
    return (
      <Shell area="user" page="NewDatabase" v={v}>
        <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
          <div>
            <p className="m-0 fs-14">
              <a href="#Databases">Databases</a> › New database
            </p>
            <h1 className="h1" style={{ marginTop: 10 }}>
              New database
            </h1>
            <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
              The form shows only what fits this NDB, this engine and this architecture; the rest is under More settings, with the values of NDB.
            </p>
          </div>
          {err ? (
            <p role="alert" className="m-0" style={ALERT}>
              {err}
            </p>
          ) : null}
          {info && !info.ndbs.length ? <p className="muted">No NDB is set in Components yet: an admin gives its address and its account in Components, NDB.</p> : null}
          <div className="row wrap gap-14" style={{ alignItems: 'flex-end' }}>
            <div className="col gap-6">
              <span className="w-500">Tag</span>
              <div role="group" aria-label="Tag" style={SEG}>
                {(info?.tags || ['Lab', 'Staging', 'Production']).map((t) => (
                  <button
                    key={t}
                    type="button"
                    aria-pressed={f.tag === t}
                    disabled={t === 'Production' && !boss}
                    title={t === 'Production' && !boss ? 'In Production, who manages Databases makes it: ask it in IT demands' : undefined}
                    onClick={() => this.set({ tag: t })}
                    style={SEGB(f.tag === t)}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
            {field(
              'dn',
              'NDB',
              pick(
                'dn',
                f.ndb,
                (x) => (this.set({ ndb: x }), void this.read(x)),
                (info?.ndbs || []).map((x) => ({ id: x.id, name: x.version ? `${x.name} · NDB ${x.version}` : x.name })),
                'No NDB',
              ),
            )}
            {field(
              'de',
              'Engine',
              <span className="row middle gap-10">
                <AppIcon of={engineIcon(f.engine)} name={info?.engines.find((e) => e.id === f.engine)?.name || 'Engine'} size={36} />
                <select id="de" className="field grow" value={f.engine} onChange={(e) => (this.set({ engine: e.target.value }), void this.read(f.ndb, e.target.value))}>
                  {(info?.engines || []).map((e) => (
                    <option key={e.id} value={e.id} disabled={!e.on}>
                      {e.name}
                      {e.on ? '' : e.ready ? ' · not offered' : ' · later'}
                    </option>
                  ))}
                </select>
              </span>,
            )}
            <div className="col gap-6">
              <span className="w-500">Architecture</span>
              <div role="group" aria-label="Architecture" style={SEG}>
                {[
                  ['Single VM', false],
                  ['High availability', true],
                ].map(([l, ha]) => (
                  <button key={String(l)} type="button" aria-pressed={f.ha === ha} onClick={() => this.setState({ f: { ...f, ha: !!ha }, plan: null }, () => this.pick())} style={SEGB(f.ha === ha)}>
                    {l}
                  </button>
                ))}
              </div>
            </div>
          </div>
          <div className="row wrap gap-18" style={{ alignItems: 'flex-start' }}>
            <div className="col gap-16 min-0" style={{ flex: '1 1 620px' }}>
              <section className="card">
                <h2 className="h2">{f.ha ? 'The cluster' : 'The database'}</h2>
                <div className="row wrap gap-14">
                  {field(
                    'nn',
                    f.ha ? 'Cluster name' : 'Name in NDB',
                    text('nn', f.name, (x) => this.set({ name: x }), 'orders'),
                    f.ha ? 'The names of the VMs follow from it' : undefined,
                  )}
                  {field(
                    'nd',
                    'Database',
                    text('nd', f.db, (x) => this.set({ db: x }), name),
                    'One or more, with commas',
                  )}
                  {f.ha
                    ? field(
                        'ns',
                        'Size, GB',
                        text('ns', f.size, (x) => this.set({ size: x })),
                        undefined,
                        '0 1 140px',
                      )
                    : null}
                </div>
                {!f.ha ? (
                  <div className="row wrap gap-14">
                    {field(
                      'nv',
                      'VM',
                      text('nv', f.vm, (x) => this.set({ vm: x }), `${name}-db`),
                    )}
                    {field(
                      'nc',
                      'Nutanix cluster',
                      pick('nc', f.cluster, (x) => this.set({ cluster: x }), ch?.clusters || []),
                    )}
                    {field(
                      'ns',
                      'Size, GB',
                      text('ns', f.size, (x) => this.set({ size: x })),
                      undefined,
                      '0 1 140px',
                    )}
                  </div>
                ) : (
                  <div style={{ overflowX: 'auto', border: '1px solid var(--line)', borderRadius: 14 }}>
                    <table aria-label="The VMs" style={{ width: '100%', borderCollapse: 'collapse', minWidth: 760 }}>
                      <thead>
                        <tr>
                          {['Database VM', 'Nutanix cluster', 'Starts as', 'Size'].map((h) => (
                            <th key={h} scope="col" className="muted w-500" style={{ textAlign: 'left', padding: '10px 12px', fontSize: 13 }}>
                              {h}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {f.nodes.map((n, i) => (
                          <tr key={i} style={{ borderTop: '1px solid var(--line)' }}>
                            <td style={{ padding: '8px 12px' }}>
                              <input
                                aria-label={`Database VM ${i + 1}`}
                                type="text"
                                className="field"
                                value={n.vm}
                                placeholder={`${name}-${i + 1}`}
                                onChange={(e) => this.set({ nodes: f.nodes.map((m, j) => (j === i ? { ...m, vm: e.target.value } : m)) })}
                              />
                            </td>
                            <td style={{ padding: '8px 12px' }}>
                              <select
                                aria-label={`Nutanix cluster of VM ${i + 1}`}
                                className="field"
                                style={{ minWidth: 150 }}
                                value={n.cluster}
                                onChange={(e) => this.set({ nodes: f.nodes.map((m, j) => (j === i ? { ...m, cluster: e.target.value } : m)) })}
                              >
                                {(ch?.clusters || []).map((c) => (
                                  <option key={c.id} value={c.id}>
                                    {c.name}
                                  </option>
                                ))}
                              </select>
                            </td>
                            <td style={{ padding: '8px 12px' }}>
                              <select
                                aria-label={`VM ${i + 1} starts as`}
                                className="field"
                                style={{ minWidth: 150 }}
                                value={n.role}
                                onChange={(e) =>
                                  this.set({ nodes: f.nodes.map((m, j) => (j === i ? { ...m, role: e.target.value } : e.target.value === 'Primary' ? { ...m, role: 'Secondary' } : m)) })
                                }
                              >
                                <option>Primary</option>
                                <option>Secondary</option>
                              </select>
                            </td>
                            <td className="fs-14" style={{ padding: '8px 12px' }}>
                              {size}
                            </td>
                          </tr>
                        ))}
                        {[1, 2].map((i) => (
                          <tr key={'p' + i} style={{ borderTop: '1px solid var(--line)' }}>
                            <td style={{ padding: '10px 12px' }}>
                              <b>{`${name}_haproxy${i}`}</b>
                              <small className="block muted">HAProxy</small>
                            </td>
                            <td style={{ padding: '8px 12px' }}>
                              {i === 1 ? (
                                <select
                                  aria-label="Nutanix cluster of HAProxy"
                                  className="field"
                                  style={{ minWidth: 150 }}
                                  value={f.proxyCluster}
                                  onChange={(e) => this.set({ proxyCluster: e.target.value })}
                                >
                                  {(ch?.clusters || []).map((c) => (
                                    <option key={c.id} value={c.id}>
                                      {c.name}
                                    </option>
                                  ))}
                                </select>
                              ) : (
                                <span className="muted fs-14">the same</span>
                              )}
                            </td>
                            <td style={{ padding: '10px 12px' }}>—</td>
                            <td className="muted" style={{ padding: '10px 12px', fontSize: 13 }}>
                              The same size as the database VMs
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                {f.ha ? (
                  <p className="muted m-0" style={{ fontSize: 13 }}>
                    A virtual IP in front, given by the network profile. On two Nutanix clusters, the backups cover both.
                  </p>
                ) : (
                  field(
                    'nx',
                    'Description',
                    text('nx', f.desc, (x) => this.set({ desc: x })),
                    undefined,
                    '1 1 100%',
                  )
                )}
              </section>
              <section className="card">
                <h2 className="h2">Profiles of {ndb?.name || 'NDB'}</h2>
                {!ch && f.ndb ? <p className="muted m-0">Reading NDB…</p> : null}
                <div className="row wrap gap-14">
                  {field(
                    'ps',
                    'Software',
                    pick('ps', f.software, (x) => this.set({ software: x, version: newest(ch?.software.find((p) => p.id === x))?.id || '' }), profs(ch?.software)),
                  )}
                  {field(
                    'pv',
                    'Its version',
                    pick(
                      'pv',
                      f.version,
                      (x) => this.set({ version: x }),
                      (sw?.versions || []).map((x) => ({ id: x.id, name: `${x.name}${x.deprecated ? ' · deprecated' : x.published ? ' · published' : ''}` })),
                    ),
                    'The newest published one is proposed',
                  )}
                </div>
                <div className="row wrap gap-14">
                  {field(
                    'pc',
                    'Compute',
                    pick('pc', f.compute, (x) => this.set({ compute: x }), profs(ch?.compute)),
                    'Another size: a compute profile added in NDB',
                  )}
                  {field(
                    'pn',
                    'Network',
                    pick('pn', f.network, (x) => this.set({ network: x }), profs(ch?.network)),
                    'It gives the addresses',
                  )}
                  {field(
                    'pp',
                    'Database parameters',
                    pick('pp', f.params, (x) => this.set({ params: x }), profs(ch?.params)),
                  )}
                </div>
              </section>
              <section className="card">
                <h2 className="h2">Backups</h2>
                <div className="row wrap gap-14">
                  {field(
                    'bs',
                    'Service level',
                    pick('bs', f.sla, (x) => this.set({ sla: x }), ch?.slas || []),
                  )}
                  {field('bt', 'Snapshot at', <input id="bt" type="time" value={f.snapshot} onChange={(e) => this.set({ snapshot: e.target.value })} className="field" />)}
                  {field(
                    'bm',
                    'Time machine',
                    <input id="bm" type="text" value={`${name}_TM`} readOnly className="field" style={{ background: 'var(--soft)', borderStyle: 'dashed' }} />,
                    'Named by NDB',
                  )}
                </div>
              </section>
              <section className="card">
                <h2 className="h2">Access</h2>
                <p className="m-0">
                  <b>Passwords:</b> made by IT Factory, saved before they are sent, in the My secrets of the owner and in the vault for admins.
                </p>
                <div className="row wrap gap-14">
                  {field(
                    'ak',
                    'SSH key',
                    pick('ak', f.sshKey, (x) => this.set({ sshKey: x }), [
                      { id: '', name: 'Make a new one (kept in My secrets)' },
                      ...(info?.keys || []).map((k) => ({ id: k.id, name: `${k.name} · from My secrets` })),
                    ]),
                  )}
                  {boss
                    ? field(
                        'af',
                        'For',
                        text('af', f.for, (x) => this.set({ for: x, own: x.trim() === info?.me && f.own })),
                        'Another person: NDB shares it with them',
                      )
                    : null}
                  {field(
                    'ag',
                    'Shared with an AD group',
                    f.group ? (
                      <div className="row middle gap-8" style={{ minHeight: 44, padding: '0 6px 0 14px', border: '1px solid var(--line)', borderRadius: 12 }}>
                        <b className="grow">{f.group}</b>
                        <span className="muted fs-14">{lv[1]}</span>
                        <button
                          type="button"
                          className="btn"
                          aria-label={`Not shared with ${f.group}`}
                          style={{ minHeight: 36, padding: '0 10px' }}
                          onClick={() => (this.set({ group: '' }), this.setState({ gq: '', gl: null }))}
                        >
                          ×
                        </button>
                      </div>
                    ) : (
                      <div className="col gap-6">
                        <input
                          id="ag"
                          type="text"
                          autoComplete="off"
                          value={this.state.gq}
                          placeholder={boss ? 'Type a part of its name' : 'One of your groups'}
                          className="field"
                          onFocus={() => this.state.gl === null && this.find(this.state.gq)}
                          onChange={(e) => this.find(e.target.value)}
                          onKeyDown={(e) => e.key === 'Escape' && this.setState({ gl: null })}
                        />
                        {this.state.gl ? (
                          <div role="listbox" aria-label="AD groups" className="col" style={{ border: '1px solid var(--line)', borderRadius: 12, overflow: 'hidden' }}>
                            {this.state.gl.slice(0, 8).map((g) => (
                              <button
                                key={g.n}
                                type="button"
                                role="option"
                                aria-selected={false}
                                onClick={() => (this.set({ group: g.n }), this.setState({ gq: g.n, gl: null }))}
                                style={{ textAlign: 'left', minHeight: 44, padding: '6px 14px', border: 0, borderTop: '1px solid var(--line)', background: '#ffffff', color: 'var(--ink)' }}
                              >
                                {g.n}
                                {g.ou ? (
                                  <small className="muted" style={{ marginLeft: 8 }}>
                                    {g.ou}
                                  </small>
                                ) : null}
                              </button>
                            ))}
                            {!this.state.gl.length ? (
                              <p className="muted m-0" style={{ padding: '10px 14px', fontSize: 13 }}>
                                {this.state.gwhy || (boss ? 'No group of AD holds these letters' : 'None of your AD groups holds these letters')}
                              </p>
                            ) : null}
                          </div>
                        ) : null}
                      </div>
                    ),
                    boss ? 'Any group of Active Directory, found in NDB by its name' : 'One of the AD groups you are in, found in NDB by its name',
                  )}
                </div>
                {boss && f.for.trim() === info?.me ? (
                  <label htmlFor="ao" className="row middle gap-12" style={{ minHeight: 44 }}>
                    <input id="ao" type="checkbox" className="check" checked={f.own} onChange={(e) => this.set({ own: e.target.checked })} />
                    With my own NDB login (else the NDB account of IT Factory)
                  </label>
                ) : null}
              </section>
              <details className="card" style={{ background: 'var(--soft)', gap: 12 }}>
                <summary className="w-600">More settings</summary>
                <div className="row wrap gap-14">
                  {field(
                    'mp',
                    'Port',
                    text('mp', f.more.port, (x) => this.more({ port: x })),
                    undefined,
                    '0 1 120px',
                  )}
                  {field(
                    'mu',
                    'Database user',
                    text('mu', f.more.user, (x) => this.more({ user: x })),
                    undefined,
                    '0 1 180px',
                  )}
                  {field(
                    'ml',
                    'Locale (collate)',
                    text('ml', f.more.collate, (x) => this.more({ collate: x }), 'NDB default'),
                    undefined,
                    '0 1 180px',
                  )}
                  {field(
                    'mt',
                    'Locale (ctype)',
                    text('mt', f.more.ctype, (x) => this.more({ ctype: x }), 'the same'),
                    undefined,
                    '0 1 180px',
                  )}
                </div>
                {f.ha ? (
                  <div className="row wrap gap-14">
                    {field(
                      'mw',
                      'HAProxy write port',
                      text('mw', f.more.writePort, (x) => this.more({ writePort: x })),
                      undefined,
                      '0 1 150px',
                    )}
                    {field(
                      'mr',
                      'HAProxy read port',
                      text('mr', f.more.readPort, (x) => this.more({ readPort: x })),
                      undefined,
                      '0 1 150px',
                    )}
                    {field(
                      'ma',
                      'Patroni',
                      text('ma', f.more.patroni, (x) => this.more({ patroni: x })),
                      undefined,
                      '0 1 150px',
                    )}
                    {field(
                      'mk',
                      'Logs (WAL) kept',
                      text('mk', f.more.walDays, (x) => this.more({ walDays: x })),
                      'days',
                      '0 1 120px',
                    )}
                    <label htmlFor="my" className="row middle gap-12" style={{ minHeight: 44, alignSelf: 'flex-end' }}>
                      <input id="my" type="checkbox" className="check" checked={f.more.sync} onChange={(e) => this.more({ sync: e.target.checked })} />
                      Synchronous
                    </label>
                  </div>
                ) : null}
                <p className="muted mono m-0" style={{ fontSize: 13 }}>
                  logs every 30 min, weekly, monthly and quarterly snapshots · TDE, huge pages, peer auth{f.ha ? ', failover automatic, backups from the primary only' : ', VMs spread over hosts'}: as
                  NDB proposes
                </p>
              </details>
            </div>
            <aside className="card col gap-12" style={{ flex: '1 1 300px', maxWidth: 420, background: 'var(--soft)', border: 0 }}>
              <h2 className="h2">{plan ? 'Check before running' : 'What happens'}</h2>
              {plan ? (
                <ol className="m-0 col gap-6" style={{ paddingLeft: 20 }}>
                  {plan.steps.map((s) => (
                    <li key={s.what}>
                      <b>{s.what}</b>
                      <small className="block muted">{s.how}</small>
                    </li>
                  ))}
                </ol>
              ) : (
                <ol className="m-0 col gap-6" style={{ paddingLeft: 20 }}>
                  <li>The passwords are saved first</li>
                  <li>NDB creates it{f.for.trim() === info?.me && f.own ? ' with your own NDB login: you are its owner there' : ', then shares it with its owner'}</li>
                  <li>
                    Tags <b>Owner</b> and <b>Environment: {f.tag}</b>
                  </li>
                  {f.group ? (
                    <li>
                      Shared with the AD group {f.group}: {lv[1]}
                    </li>
                  ) : null}
                  <li>Its progress in Running tasks</li>
                </ol>
              )}
              {f.ha ? (
                <p className="muted m-0" style={{ fontSize: 13 }}>
                  5 VMs: 3 for the database, 2 for HAProxy.
                </p>
              ) : null}
              {plan?.problems.length ? (
                <div role="alert" style={ALERT}>
                  {plan.problems.map((p) => (
                    <p key={p} className="m-0">
                      {p}
                    </p>
                  ))}
                </div>
              ) : null}
              {open ? (
                <div className="col gap-12" style={{ padding: 14, borderRadius: 12, background: '#ffffff', border: '1px solid var(--line)' }}>
                  <p className="m-0 fs-14">Your NDB login: NDB records you as the owner. It is used for this database only and never kept.</p>
                  <label htmlFor="ln" className="w-500">
                    NDB user name
                  </label>
                  <input id="ln" type="text" autoComplete="username" value={this.state.login} onChange={(e) => this.setState({ login: e.target.value })} className="field" />
                  <label htmlFor="lp" className="w-500">
                    NDB password
                  </label>
                  <input id="lp" type="password" autoComplete="current-password" value={this.state.pw} onChange={(e) => this.setState({ pw: e.target.value })} className="field" />
                </div>
              ) : null}
              <div className="row wrap gap-8">
                <button type="button" className="btn" disabled={busy || !f.ndb} onClick={() => void this.check()}>
                  Check before running
                </button>
                <button type="button" className="btn main" disabled={busy || !f.ndb || (open && !this.state.pw)} onClick={() => void this.create()}>
                  {open ? 'Create it now' : 'Create it'}
                </button>
              </div>
            </aside>
          </div>
        </div>
      </Shell>
    );
  }
}
