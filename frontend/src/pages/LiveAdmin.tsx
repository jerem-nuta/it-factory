import { useState } from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { call } from '../core/api';
import { isoText } from '../core/dates';
import { ALERT, AMBER, BLUE, GOOD, GREEN, LOOK, RED, TABLE, TD, TH, why } from '../core/library';
import { FROM, type LiveAdminRow, type LiveSettings, type Rules, room } from '../core/live';
import { Base } from '../core/page';
import { S, toast } from '../core/state';
import { F } from './Library';

// 2.7c, Administration, Live monitoring (sample monitoring-5): what is read and how often, what is worth an alert, HYCU, how long the numbers are kept.
type St = { v: LiveSettings | null; rules: Rules; days: { m: number; h: number }; backup: Record<string, number>; err: string; said: string; busy: string; form: Form | null };
type Form = { id: string; name: string; url: string; acc: string; way: string; ends: string };
const NEW: Form = { id: '', name: 'hycu-01', url: '', acc: '', way: 'key', ends: '' };
const READS: Record<string, string> = {
  Prism: 'Its open alerts, who changed what, its events, its clusters and nodes; every VM each 5 minutes, in lists of 100',
  vCenter: 'Its hosts, datastores, alarms and events; every VM each 5 minutes, in one question',
  HYCU: 'Its jobs; its VMs, policies and targets each 15 minutes',
};
const LIMITS: [string, string, string, string][] = [
  ['hostCpu', 'CPU of a host', '%', ''],
  ['hostMem', 'Memory of a host', '%', ''],
  ['store', 'Datastore, disks of a cluster, backup target', '%', ''],
  ['vmLat', 'The disks of a VM answer in', 'ms', 'Only when it asks at least 20 reads and writes a second'],
  ['vmReady', 'A VM waits for a processor', '%', ''],
  ['vmCpu', 'CPU of a VM', '%', '0 as critical: never critical'],
  ['vmMem', 'Memory of a VM', '%', 'On AHV as its guest tools say it, on ESXi the memory it works with'],
  ['vmBack', 'Memory a host takes back from a VM', 'MB', ''],
  ['vmDrop', 'Packets a VM loses', 'a minute', ''],
  ['end', 'End of the API key and of the licence of HYCU', 'days before', ''],
];

export class LiveAdmin extends Base<St> {
  state: St = { v: null, rules: {}, days: { m: 7, h: 90 }, backup: {}, err: '', said: '', busy: '', form: null };
  timer = 0;
  renderVals() {
    return {};
  }
  componentDidMount() {
    void this.run('', () => call('GET', '/api/admin/live'), true);
    this.timer = window.setInterval(() => {
      if (document.visibilityState === 'visible' && this.state.v?.on && !this.state.busy)
        void call('GET', '/api/admin/live', undefined, true).then(
          (v) => this.setState({ v }),
          () => undefined,
        );
    }, 30000);
  }
  componentWillUnmount() {
    clearInterval(this.timer);
  }
  /** One call that gives the settings again. fresh: the numbers typed here are taken from it. */
  async run(busy: string, ask: () => Promise<LiveSettings>, fresh = false, ok = ''): Promise<boolean> {
    this.setState({ busy: busy || 'read', err: '', said: '' });
    try {
      const v = await ask();
      this.setState({ v, said: (v.lines || []).join(', ') });
      if (fresh) this.setState({ rules: structuredClone(v.rules), days: { ...v.days }, backup: { ...v.backup } });
      if (ok) toast(ok);
      return true;
    } catch (e) {
      this.setState({ err: why(e) });
      return false;
    } finally {
      this.setState({ busy: '' });
    }
  }
  put = (body: Record<string, unknown>, ok: string) => this.run('save', () => call('PUT', '/api/admin/live', body), true, ok);
  hycu = async (f: Form) => {
    const a = S.accounts.find((x) => x.id === f.acc),
      env = !a || a.pwMode === 'one' ? '' : (a.has || [])[0] || '';
    if (await this.run('hycu', () => call('POST', '/api/admin/live/hycu', { ...f, env }), false, 'HYCU is read')) this.setState({ form: null });
  };
  render() {
    const { v, rules, days, backup, err, said, busy, form } = this.state,
      shell = this.common() as unknown as ShellVals,
      changed = !!v && JSON.stringify([rules, days, backup]) !== JSON.stringify([v.rules, v.days, v.backup]),
      envs = [...new Set([...(S.envNames || []), ...Object.keys(backup)])];
    return (
      <Shell area="admin" page="LiveAdmin" banner v={shell}>
        <div className="grow border-box col gap-20 min-0" style={{ padding: '36px' }}>
          <div className="col gap-8">
            <h1 className="h1">Live monitoring</h1>
            <p className="m-0 muted" style={{ maxWidth: '80ch' }}>
              What is read, how often, and what is worth an alert. Each source is read with the account of the vault its component has already. Nothing is ever written there. The menu itself is given
              in <a href="#Menus">Menus and groups</a>.
            </p>
          </div>
          {err ? (
            <p role="alert" style={ALERT}>
              {err}
            </p>
          ) : null}
          {said ? (
            <p role="status" style={GOOD}>
              {said}
            </p>
          ) : null}
          {!v ? (
            err ? null : (
              <p className="muted">Reading…</p>
            )
          ) : (
            <>
              <div className="row wrap middle gap-12">
                <span style={{ ...(v.on ? GREEN : BLUE), alignSelf: 'center' }}>{v.on ? 'It runs' : 'It is stopped'}</span>
                <button
                  type="button"
                  className={v.on ? 'btn' : 'btn main'}
                  disabled={!!busy}
                  onClick={() => void this.put({ on: !v.on }, v.on ? 'Live monitoring is stopped' : 'Live monitoring is started')}
                >
                  {v.on ? 'Stop' : 'Start live monitoring'}
                </button>
                {v.on ? (
                  <button type="button" className="btn" disabled={!!busy} onClick={() => void this.run('look', () => call('POST', '/api/admin/live/read'), false, 'Read now')}>
                    {busy === 'look' ? 'Reading…' : 'Look now'}
                  </button>
                ) : null}
                <span className="muted fs-14">
                  {v.on ? 'The page is ' : 'Once it is started, the first look comes within a minute.'}
                  {v.on ? <a href="#Live">Live monitoring</a> : null}
                </span>
              </div>
              <Sources
                v={v}
                busy={!!busy}
                turn={(x) => void this.put({ off: v.rows.filter((r) => (r.id === x.id ? r.on : !r.on)).map((r) => r.id) }, x.name + (x.on ? ' is not read live any more' : ' is read live'))}
                change={(f) => this.setState({ form: f })}
                remove={(x) =>
                  window.confirm(`Stop reading ${x.name}? The component stays.`) && void this.run('hycu', () => call('DELETE', `/api/admin/live/hycu/${x.id}`), false, x.name + ' is not read any more')
                }
              />
              {form ? (
                <HycuForm f={form} busy={busy === 'hycu'} put={(x) => this.setState({ form: { ...form, ...x } })} send={() => void this.hycu(form)} leave={() => this.setState({ form: null })} />
              ) : (
                <div className="row wrap middle gap-12">
                  <button type="button" className="btn" onClick={() => this.setState({ form: NEW })}>
                    Add HYCU
                  </button>
                  <span className="muted fs-14">The Prism Centrals and the vCenters are those of Components: nothing to add.</span>
                </div>
              )}
              <section className="card" aria-label="When it is worth an alert">
                <h2 className="h2">When it is worth an alert</h2>
                <div style={{ overflowX: 'auto' }}>
                  <table aria-label="Limits" style={{ ...TABLE, minWidth: 720 }}>
                    <thead>
                      <tr>
                        {['', 'A warning from', 'Critical from', 'For, in minutes'].map((h, i) => (
                          <th key={i} scope="col" className="muted w-500" style={TH}>
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {LIMITS.map(([k, label, unit, note]) => (
                        <tr key={k} style={{ borderTop: '1px solid var(--line)' }}>
                          <th scope="row" className="w-500" style={{ ...TD, textAlign: 'left', width: '42%' }}>
                            {label}
                            {note ? <small className="block muted">{note}</small> : null}
                          </th>
                          {[0, 1, 2].map((i) => (
                            <td key={i} style={TD}>
                              {i === 2 && k === 'end' ? (
                                '–'
                              ) : (
                                <span className="row middle gap-8">
                                  <input
                                    type="number"
                                    className="field"
                                    style={{ width: 92 }}
                                    min={0}
                                    aria-label={`${label}, ${['a warning from', 'critical from', 'for how many minutes'][i]}`}
                                    value={(rules[k] || [0, 0, 0])[i]}
                                    onChange={(e) => this.setState({ rules: { ...rules, [k]: (rules[k] || [0, 0, 0]).map((x, j) => (j === i ? Math.round(Number(e.target.value)) || 0 : x)) } })}
                                  />
                                  <span className="muted fs-14">{i < 2 ? unit : ''}</span>
                                </span>
                              )}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="muted m-0 fs-14">
                  An alert ends by itself, 3 points under its limit.{' '}
                  {v.own.length ? `With their own limits: ${v.own.join(', ')}.` : 'A cluster can have its own limits: on its page in Live monitoring.'}
                </p>
              </section>
              <section className="card" aria-label="Backups, by environment">
                <h2 className="h2">Backups, by environment</h2>
                <p className="muted m-0 fs-14">A VM of HYCU with no good backup in this time is said. 0: nothing is asked.</p>
                <div className="row wrap gap-14">
                  {envs.map((e) => (
                    <F key={e} label={`${e}, hours`}>
                      <input
                        type="number"
                        className="field"
                        min={0}
                        max={2160}
                        value={backup[e] || 0}
                        onChange={(x) => {
                          const n = Math.max(0, Math.round(Number(x.target.value)) || 0),
                            next = { ...backup, [e]: n };
                          if (!n) delete next[e];
                          this.setState({ backup: next });
                        }}
                      />
                    </F>
                  ))}
                </div>
              </section>
              <section className="card" aria-label="How long the numbers are kept">
                <h2 className="h2">How long the numbers are kept</h2>
                <div className="row wrap gap-14">
                  <F label="By the minute, days" note="From 1 to 31. The VMs every 5 minutes">
                    <input type="number" className="field" min={1} max={31} value={days.m} onChange={(e) => this.setState({ days: { ...days, m: Number(e.target.value) || 1 } })} />
                  </F>
                  <F label="By the hour, days" note="From 7 to 730: the average and the highest. The history of alerts and events too">
                    <input type="number" className="field" min={7} max={730} value={days.h} onChange={(e) => this.setState({ days: { ...days, h: Number(e.target.value) || 7 } })} />
                  </F>
                </div>
                <p className="muted m-0 fs-14">They take {room(v.room)} of the database now. They are not in the backup of IT Factory: after a restore, they start again.</p>
              </section>
              <section className="card" aria-label="Where the alerts go">
                <h2 className="h2">Where the alerts go</h2>
                <ul className="m-0" style={{ paddingLeft: 20, display: 'grid', gap: 6 }}>
                  <li>On the page Live monitoring, for the people who see it.</li>
                  <li>
                    To syslog, once when it begins and once when it is over, and to Prometheus and Grafana: <a href="#Monitoring">Logs and monitoring</a>.
                  </li>
                  <li>By e-mail: not in this version.</li>
                </ul>
              </section>
              <div className="row wrap middle gap-12">
                <button type="button" className="btn main" disabled={!changed || !!busy} onClick={() => void this.put({ rules, days, backup }, 'Live monitoring saved')}>
                  {busy === 'save' ? 'Saving…' : 'Save'}
                </button>
                {changed ? (
                  <button type="button" className="btn" onClick={() => this.setState({ rules: structuredClone(v.rules), days: { ...v.days }, backup: { ...v.backup } })}>
                    Undo
                  </button>
                ) : null}
              </div>
            </>
          )}
        </div>
      </Shell>
    );
  }
}

function Sources({ v, busy, turn, change, remove }: { v: LiveSettings; busy: boolean; turn: (x: LiveAdminRow) => void; change: (f: Form) => void; remove: (x: LiveAdminRow) => void }) {
  if (!v.rows.length)
    return (
      <p style={LOOK}>
        Nothing to read yet: add a Prism Central or a vCenter in <a href="#CompAdmin">Components</a>, with the account of the vault that reads it.
      </p>
    );
  return (
    <div style={{ overflowX: 'auto', border: '1px solid var(--line)', borderRadius: 16 }}>
      <table aria-label="Sources" style={{ ...TABLE, minWidth: 860 }}>
        <thead>
          <tr>
            {['Source', 'What is read', 'Calls a minute', 'Last look', ''].map((h, i) => (
              <th key={i} scope="col" className="muted w-500" style={TH}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {v.rows.map((x) => (
            <tr key={x.id} style={{ borderTop: '1px solid var(--line)' }}>
              <td style={{ ...TD, width: '22%' }} className="break">
                <span style={{ ...FROM[x.by], marginRight: 8 }}>{x.by}</span>
                <b>{x.name}</b>
                {x.hycu?.ends ? <small className="block muted">Its API key ends on {isoText(x.hycu.ends)}</small> : null}
              </td>
              <td style={{ ...TD, width: '36%' }}>
                {READS[x.by]}
                {Object.entries(x.no).map(([k, w]) => (
                  <small key={k} className="block" style={{ color: '#8a4b00' }}>
                    Not given, {k}: {w}
                  </small>
                ))}
              </td>
              <td style={TD}>{x.on && x.calls !== null && x.calls !== undefined ? x.calls : '–'}</td>
              <td style={TD}>
                {!x.on ? (
                  <span style={BLUE}>Not read live</span>
                ) : x.err ? (
                  <>
                    <span style={RED}>No answer</span>
                    <small className="block break">{x.err}</small>
                  </>
                ) : x.at ? (
                  <>
                    <span style={Object.keys(x.no).length ? AMBER : GREEN}>{new Date(x.at).toLocaleTimeString('en-GB')}</span>
                    {x.took ? <small className="block muted">in {x.took} s</small> : null}
                  </>
                ) : (
                  '–'
                )}
              </td>
              <td style={TD}>
                <span className="row wrap gap-8">
                  {x.hycu ? (
                    <>
                      <button type="button" className="btn" disabled={busy} aria-label={`Change ${x.name}`} onClick={() => change({ ...NEW, ...x.hycu, id: x.id, name: x.name })}>
                        Change
                      </button>
                      <button type="button" className="btn" disabled={busy} aria-label={`Remove ${x.name}`} onClick={() => remove(x)}>
                        Remove
                      </button>
                    </>
                  ) : null}
                  <button type="button" className="btn" disabled={busy} aria-label={(x.on ? 'Leave out ' : 'Read ') + x.name} onClick={() => turn(x)}>
                    {x.on ? 'Leave out' : 'Read it'}
                  </button>
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function HycuForm({ f, busy, put, send, leave }: { f: Form; busy: boolean; put: (x: Partial<Form>) => void; send: () => void; leave: () => void }) {
  const [more, setMore] = useState(false),
    accs = [...S.accounts].filter((a) => !a.approval && (a.has || []).length).sort((a, b) => a.name.localeCompare(b.name));
  return (
    <section className="card" aria-label="HYCU">
      <h2 className="h2">{f.id ? f.name : 'Add HYCU'}</h2>
      <p className="muted m-0">
        In HYCU, sign in with a user that only reads, open the menu at the upper right, <b>API Keys, New</b>. Then put the key in the vault: a new account named after that user, with the key as its
        password. The key never goes on this page.
      </p>
      <div className="row wrap gap-14">
        {f.id ? null : (
          <F label="Name" note="Its component is made with this name">
            <input className="field" value={f.name} onChange={(e) => put({ name: e.target.value })} data-lpignore="true" />
          </F>
        )}
        <F label="Address" note="Its CA must be in Certificates">
          <input className="field" placeholder="https://hycu-01.lab.example:8443" value={f.url} onChange={(e) => put({ url: e.target.value })} data-lpignore="true" />
        </F>
      </div>
      <div className="row wrap gap-14">
        <F label="How IT Factory signs in" note={f.way === 'key' ? 'Needed when HYCU asks for two factors' : 'Refused by HYCU when it asks for two factors'}>
          <select className="field" value={f.way} onChange={(e) => put({ way: e.target.value })}>
            <option value="key">With an API key</option>
            <option value="password">With a user name and its password</option>
          </select>
        </F>
        <F label={f.way === 'key' ? 'The account that holds the key' : 'The account'} note={accs.length ? 'Those without approval' : 'No account without approval in the vault'}>
          <select className="field" value={f.acc} onChange={(e) => put({ acc: e.target.value })}>
            <option value="">Choose an account of the vault</option>
            {accs.map((a) => (
              <option key={a.id} value={a.id}>
                {a.use ? `${a.name}, ${a.use}` : a.name}
              </option>
            ))}
          </select>
        </F>
        {f.way === 'key' ? (
          <F label="The day the key ends" note="Empty when it never ends. Said 30 days before">
            <input type="date" className="field" value={f.ends} onChange={(e) => put({ ends: e.target.value })} />
          </F>
        ) : null}
      </div>
      <p className="muted m-0 fs-14">
        HYCU changes the names of its fields from a version to another. What it does not give shows as not known.{' '}
        <button
          type="button"
          onClick={() => setMore(!more)}
          aria-expanded={more}
          style={{ border: 0, background: 'transparent', padding: 0, font: 'inherit', color: 'var(--accent)', textDecoration: 'underline', cursor: 'pointer' }}
        >
          What to do then
        </button>
      </p>
      {more ? (
        <p style={LOOK}>
          Your HYCU describes itself in one file, with the names of its fields and no value of your lab: open{' '}
          <b className="break">{(f.url || 'https://hycu-01.lab.example:8443').replace(/\/+$/, '')}/rest/v1.0/api-docs</b> in your browser, save it, and give it with the version of HYCU: the reader is
          then made to fit it.
        </p>
      ) : null}
      <div className="row wrap gap-10">
        <button type="button" className="btn main" disabled={busy || !/^https:\/\//.test(f.url.trim()) || !f.acc || (!f.id && !f.name.trim())} onClick={send}>
          {busy ? 'Asking HYCU…' : 'Ask it, then save'}
        </button>
        <button type="button" className="btn" onClick={leave}>
          Cancel
        </button>
      </div>
    </section>
  );
}
