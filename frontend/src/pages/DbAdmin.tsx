import { Shell, type ShellVals } from '../app/Shell';
import { act, call } from '../core/api';
import { Base } from '../core/page';

// 2.6e: Administration, Infrastructure, Databases (sample 7 of 2.6e, "Ok" at 18:32; full 2.6e at 23:24): the rules of every NDB.
interface Rules {
  share: Record<string, [string, string]>;
  kept: Record<string, number>;
  longest: Record<string, number>;
  engines: Record<string, boolean>;
  maxSize: Record<string, number>;
  maxAdd: number;
  snapshot: string;
}
interface Server {
  id: string;
  name: string;
  env: string;
  url: boolean;
  account: string;
  version: string;
}
interface Engine {
  id: string;
  name: string;
  ready: boolean;
  port: number;
  ha: string;
}
interface View {
  servers: Server[];
  rules: Rules;
  tags: string[];
  levels: string[];
  engines: Engine[];
  counts: Record<string, number>;
}
type St = { v: View | null; r: Rules | null; tab: number; err: string; busy: boolean };

const TABS = ['Entries of the forms', 'NDB servers, sharing, backups', 'Sizes and limits'];
const LOOK: Record<string, { background: string; color: string }> = {
  VIEW: { background: '#e3ebff', color: '#1d3aa8' },
  MANAGE: { background: '#fff1d6', color: '#7a4b00' },
  FULL: { background: '#dcf3e3', color: '#14532d' },
};
const TH = { textAlign: 'left', padding: '8px 10px', fontSize: 13, fontWeight: 500 } as const;
const TD = { padding: '10px', borderTop: '1px solid var(--line)', verticalAlign: 'middle' } as const;
const WHY = (e: unknown) => (e instanceof Error ? e.message : String(e));
const num = (x: string) => Math.max(0, Math.floor(Number(x) || 0));

export class DbAdmin extends Base<St> {
  state: St = { v: null, r: null, tab: 1, err: '', busy: false };
  renderVals() {
    return {};
  }
  async componentDidMount() {
    try {
      const v = (await call('GET', '/api/admin/databases')) as View;
      this.setState({ v, r: structuredClone(v.rules) });
    } catch (e) {
      this.setState({ err: WHY(e) });
    }
  }
  put(x: Partial<Rules>) {
    if (this.state.r) this.setState({ r: { ...this.state.r, ...x } });
  }
  async save() {
    this.setState({ busy: true, err: '' });
    const got = (await act('PUT', '/api/admin/databases', this.state.r as Rules, 'Databases saved')) as { rules: Rules } | null;
    if (got && this.state.v) this.setState({ v: { ...this.state.v, rules: got.rules }, r: structuredClone(got.rules) });
    this.setState({ busy: false });
  }
  render() {
    const v = this.common() as unknown as ShellVals,
      { v: view, r, tab, err, busy } = this.state;
    const changed = !!view && !!r && JSON.stringify(view.rules) !== JSON.stringify(r);
    const tags = view?.tags || ['Lab', 'Staging', 'Production'];
    const level = (tag: string, i: 0 | 1) =>
      r ? (
        <select
          aria-label={`${tag}: ${i ? 'the AD group' : 'the owner'}`}
          value={r.share[tag]?.[i] || 'VIEW'}
          className="field w-600"
          style={{ ...LOOK[r.share[tag]?.[i] || 'VIEW'], minHeight: 38, width: 'auto', paddingRight: 34 }}
          onChange={(e) => {
            const lv: [string, string] = [...(r.share[tag] || ['VIEW', 'VIEW'])] as [string, string];
            lv[i] = e.target.value;
            this.put({ share: { ...r.share, [tag]: lv } });
          }}
        >
          {(view?.levels || ['VIEW', 'MANAGE', 'FULL']).map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
      ) : null;
    const days = (id: string, value: number, on: (n: number) => void, label: string) => (
      <span className="row middle gap-8">
        <input id={id} aria-label={label} type="number" min={0} max={365} value={value} onChange={(e) => on(num(e.target.value))} className="field" style={{ width: 96 }} />
        <span className="muted fs-14">days</span>
      </span>
    );
    return (
      <Shell area="admin" page="DbAdmin" banner v={v}>
        <div className="grow border-box col gap-20" style={{ padding: '36px' }}>
          <div className="col gap-8">
            <h1 className="h1">Databases</h1>
            <p className="m-0 muted" style={{ maxWidth: '860px' }}>
              How IT Factory makes, shares and deletes databases with NDB, for every NDB. Made: {view?.counts.made ?? '…'} · deleted with their backups kept: {view?.counts['backups kept'] ?? '…'}.
            </p>
          </div>
          {err ? (
            <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: 12, background: '#fde8e6', color: '#7a0f15' }}>
              {err}
            </p>
          ) : null}
          <div
            role="tablist"
            aria-label="Databases"
            style={{ display: 'inline-flex', alignSelf: 'flex-start', flexWrap: 'wrap', gap: 2, padding: 3, borderRadius: 12, background: 'var(--soft)', border: '1px solid var(--line)' }}
          >
            {TABS.map((t, i) => (
              <button
                key={t}
                type="button"
                role="tab"
                aria-selected={tab === i}
                onClick={() => this.setState({ tab: i })}
                style={{ minHeight: 40, padding: '0 14px', border: 0, borderRadius: 9, background: tab === i ? '#ffffff' : 'transparent', fontWeight: tab === i ? 650 : 500, color: 'var(--ink)' }}
              >
                {t}
              </button>
            ))}
          </div>
          {view && r && tab === 0 ? (
            <section className="card col gap-14">
              <h2 className="h2">Engines of New database</h2>
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 640 }}>
                  <thead>
                    <tr className="muted">
                      <th scope="col" style={TH}>
                        Engine
                      </th>
                      <th scope="col" style={TH}>
                        High availability
                      </th>
                      <th scope="col" style={TH}>
                        Port
                      </th>
                      <th scope="col" style={TH}>
                        Offered
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {view.engines.map((e) => (
                      <tr key={e.id}>
                        <td style={TD}>
                          <b>{e.name}</b>
                          <small className="block muted">{e.ready ? 'ready' : 'waiting for the requests of its NDB forms'}</small>
                        </td>
                        <td className="fs-14" style={TD}>
                          {e.ha || '—'}
                        </td>
                        <td className="mono fs-14" style={TD}>
                          {e.port}
                        </td>
                        <td style={TD}>
                          <label className="row middle gap-8" style={{ minHeight: 40 }}>
                            <input
                              type="checkbox"
                              className="check"
                              disabled={!e.ready}
                              checked={!!r.engines[e.id] && e.ready}
                              onChange={(x) => this.put({ engines: { ...r.engines, [e.id]: x.target.checked } })}
                            />
                            {e.ready ? (r.engines[e.id] ? 'Yes' : 'No') : 'Later'}
                          </label>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="col gap-6" style={{ maxWidth: 220 }}>
                <label htmlFor="dbs" className="w-500">
                  Daily snapshot, proposed at
                </label>
                <input id="dbs" type="time" value={r.snapshot} onChange={(e) => this.put({ snapshot: e.target.value })} className="field" />
              </div>
            </section>
          ) : null}
          {view && r && tab === 1 ? (
            <>
              <section className="card col gap-12">
                <h2 className="h2">NDB servers</h2>
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 640 }}>
                    <thead>
                      <tr className="muted">
                        <th scope="col" style={TH}>
                          NDB
                        </th>
                        <th scope="col" style={TH}>
                          Reads with
                        </th>
                        <th scope="col" style={TH}>
                          Runs the operations
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {view.servers.map((x) => (
                        <tr key={x.id}>
                          <td style={TD}>
                            <b>{x.name}</b>
                            <small className="block muted">{[x.version ? `NDB ${x.version}` : '', x.env].filter(Boolean).join(' · ') || '—'}</small>
                          </td>
                          <td style={TD}>
                            {x.account ? (
                              <>
                                {x.account}{' '}
                                <span className="w-600" style={{ fontSize: 12, padding: '2px 8px', borderRadius: 999, background: '#fff1d6', color: '#7a4b00' }}>
                                  Super Admin
                                </span>
                                <small className="block muted">GET to read; in the vault, admins only</small>
                              </>
                            ) : (
                              <span style={{ color: '#9b1219' }}>No account: give it in Components</span>
                            )}
                          </td>
                          <td className="fs-14" style={TD}>
                            With the person's own NDB login; for someone else, with {x.account || 'its account'}, then shared with them
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!view.servers.length ? <p className="muted">No NDB yet: add one in Components, with its address and its account.</p> : null}
                </div>
              </section>
              <div className="row wrap gap-18" style={{ alignItems: 'stretch' }}>
                <section className="card col gap-12 min-0" style={{ flex: '1 1 420px' }}>
                  <h2 className="h2">What is shared, by tag</h2>
                  <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr className="muted">
                        <th scope="col" style={TH}>
                          Tag
                        </th>
                        <th scope="col" style={TH}>
                          The owner
                        </th>
                        <th scope="col" style={TH}>
                          The AD group
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {tags.map((tag) => (
                        <tr key={tag}>
                          <td style={TD}>{tag}</td>
                          <td style={TD}>{level(tag, 0)}</td>
                          <td style={TD}>{level(tag, 1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="muted m-0" style={{ fontSize: 13 }}>
                    VIEW reads, MANAGE runs its operations, FULL also deletes it. A Super Admin of NDB sees everything already.
                  </p>
                </section>
                <section className="card col gap-12 min-0" style={{ flex: '1 1 420px' }}>
                  <h2 className="h2">Backups of a deleted database</h2>
                  <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr className="muted">
                        <th scope="col" style={TH}>
                          Tag
                        </th>
                        <th scope="col" style={TH}>
                          Kept
                        </th>
                        <th scope="col" style={TH}>
                          Longer, at most
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {tags.map((tag) => (
                        <tr key={tag}>
                          <td style={TD}>{tag}</td>
                          <td style={TD}>{days(`dk-${tag}`, r.kept[tag] ?? 0, (n) => this.put({ kept: { ...r.kept, [tag]: n } }), `${tag}: days kept`)}</td>
                          <td style={TD}>{days(`dl-${tag}`, r.longest[tag] ?? 0, (n) => this.put({ longest: { ...r.longest, [tag]: n } }), `${tag}: longer, at most`)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="muted m-0" style={{ fontSize: 13 }}>
                    0 days: deleted with the database. Told 3 days before, in red the day before; then IT Factory deletes them in NDB.
                  </p>
                </section>
              </div>
            </>
          ) : null}
          {view && r && tab === 2 ? (
            <section className="card col gap-14">
              <h2 className="h2">Sizes and limits</h2>
              <table style={{ width: '100%', borderCollapse: 'collapse', maxWidth: 560 }}>
                <thead>
                  <tr className="muted">
                    <th scope="col" style={TH}>
                      Tag
                    </th>
                    <th scope="col" style={TH}>
                      Largest database
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {tags.map((tag) => (
                    <tr key={tag}>
                      <td style={TD}>{tag}</td>
                      <td style={TD}>
                        <span className="row middle gap-8">
                          <input
                            aria-label={`${tag}: largest database, GB`}
                            type="number"
                            min={0}
                            max={65536}
                            value={r.maxSize[tag] ?? 0}
                            className="field"
                            style={{ width: 120 }}
                            onChange={(e) => this.put({ maxSize: { ...r.maxSize, [tag]: num(e.target.value) } })}
                          />
                          <span className="muted fs-14">GB{(r.maxSize[tag] ?? 0) === 0 ? ' · no limit' : ''}</span>
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="col gap-6">
                <label htmlFor="dba" className="w-500">
                  Added at once, with Add storage
                </label>
                <span className="row middle gap-8">
                  <input id="dba" type="number" min={0} max={16384} value={r.maxAdd} onChange={(e) => this.put({ maxAdd: num(e.target.value) })} className="field" style={{ width: 120 }} />
                  <span className="muted fs-14">GB{r.maxAdd === 0 ? ' · no limit' : ''}</span>
                </span>
              </div>
              <p className="muted m-0" style={{ fontSize: 13 }}>
                Another vCPU and memory size is a compute profile of NDB: add it in NDB, and it is offered in New database.
              </p>
            </section>
          ) : null}
          <div className="row wrap middle gap-12" style={{ padding: '16px 20px', border: '1px solid var(--line)', borderRadius: '16px', background: 'var(--soft)' }}>
            <p className="m-0 grow" style={{ flex: '1 1 380px' }}>
              Saved for every NDB. Activity: <i>Databases changed</i>.
            </p>
            <button type="button" className="btn" disabled={!changed || busy} onClick={() => view && this.setState({ r: structuredClone(view.rules) })}>
              Undo
            </button>
            <button type="button" className="btn dark" disabled={!changed || busy} onClick={() => void this.save()}>
              Save
            </button>
          </div>
        </div>
      </Shell>
    );
  }
}
