import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { saveFrom } from '../core/browser';
import { moment_ } from '../core/dates';
import { Base } from '../core/page';
import { toast } from '../core/state';
import type { LogsDone } from '../core/answers';

export interface LogsState {
  v: null | Logs | LogsDone;
  since: string;
  which: string;
  note: string;
  asking: boolean;
}

// 2.3b: Maintenance, Logs: one zip of the logs of IT Factory and of its servers, made by the logs service of this server
// (scripts/logs.py: secrets masked), downloaded here. The same from the shell when the page does not answer.
export const LOG_SINCE: any = { '1h': 'Last hour', '24h': 'Last 24 hours', '7d': 'Last 7 days' };

export class Logs extends Base<LogsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: LogsState = { v: null, since: '24h', which: 'this', note: '', asking: false };
  componentDidMount() {
    this.load();
    (this as any).timer = setInterval(() => this.tick(), 2000);
  }
  componentWillUnmount() {
    (this as any).gone = true;
    clearInterval((this as any).timer);
  }
  async load() {
    try {
      const v = await call('GET', '/api/logs', undefined, true);
      if ((this as any).gone) return;
      const was = this.state.v && (this.state.v as any).jobs.find((j: any) => j.state === 'running' || j.state === 'queued');
      const now = was && v.jobs.find((j) => j.id === was.id);
      const note = now && now.state === 'done' ? 'The zip is ready: download it below.' : now && now.state === 'failed' ? '' : this.state.note;
      this.setState({ v: v as any, note });
    } catch (e) {
      toast(errorText(e));
    }
  }
  tick() {
    const v = this.state.v;
    if (v && (v as any).jobs.some((j: any) => j.state === 'running' || j.state === 'queued')) this.load();
  }
  async make() {
    const s = this.state;
    this.setState({ asking: true, note: '' });
    try {
      const v = await call('POST', '/api/logs', { since: s.since, which: s.which });
      if (!(this as any).gone) this.setState({ v, asking: false, note: 'Asked: about a minute for this server, a few for every server.' });
    } catch (e) {
      if (!(this as any).gone) this.setState({ asking: false, note: errorText(e) });
    }
  }
  renderVals() {
    const s = this.state,
      v: any = s.v || { ready: true, why: '', here: '', servers: [], jobs: [], app: '/opt/it-factory', keepHours: 24 };
    const many = v.servers.length > 1;
    const live = v.jobs.find((j: any) => j.state === 'running' || j.state === 'queued');
    const last = live || (v.jobs[0] && v.jobs[0].state === 'failed' ? v.jobs[0] : null);
    const size = (n: any) => (n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB');
    const which = (j: any) => (j.which === 'all' ? 'Every server' : j.server === v.here ? 'This server' : j.server);
    const app = v.app || '/opt/it-factory';
    return {
      title: 'Logs',
      subtitle: 'One zip with the logs of IT Factory and of its servers, for troubleshooting. Maintenance admins only.',
      notReady: !!v.why,
      why: v.why,
      periods: Object.keys(LOG_SINCE).map((k) => ({
        id: 'lg-' + k,
        label: LOG_SINCE[k],
        on: s.since === k,
        pick: () => this.setState({ since: k, note: '' }),
      })),
      many,
      whiches: [
        {
          id: 'lg-this',
          label: 'This server' + (v.here ? ' (' + v.here + ')' : ''),
          on: s.which === 'this',
          pick: () => this.setState({ which: 'this', note: '' }),
        },
        { id: 'lg-all', label: 'Every server (' + v.servers.length + ')', on: s.which === 'all', pick: () => this.setState({ which: 'all', note: '' }) },
      ],
      make: () => this.make(),
      cantMake: !v.ready || !!live || s.asking,
      note: s.note,
      keepHours: v.keepHours,
      hasRun: !!last,
      runTitle: last ? 'Logs of ' + (last.which === 'all' ? 'every server' : 'this server') + ', ' + (LOG_SINCE[last.since] || '').toLowerCase() : '',
      runState: !last ? '' : live ? 'Being made' : 'Failed',
      runBg: live ? '#e8f0fb' : '#fde8e6',
      runFg: live ? '#123a6b' : '#7a0f15',
      runSteps: ((last && last.steps) || []).map((r: any, i: number) => ({
        label: r.label,
        mark: r.state === 'done' ? '✓' : r.state === 'failed' ? '✗' : String(i + 1),
        bg: r.state === 'done' ? '#1f7a4d' : r.state === 'failed' ? '#9b1219' : r.state === 'run' ? '#0f5c56' : '#e3eeec',
        fg: r.state ? '#ffffff' : '#10201f',
        said: r.state === 'done' ? ', done' : r.state === 'run' ? ', running' : r.state === 'failed' ? ', failed' : '',
      })),
      hasLines: !!(last && (last.lines.length || last.error)),
      runLines: last
        ? last.lines
            .concat(last.error && !last.lines.includes(last.error) ? [last.error] : [])
            .slice(-8)
            .join('\n')
        : '',
      noJobs: !v.jobs.length,
      hasJobs: !!v.jobs.length,
      rows: v.jobs.map((j: any) => {
        const st = j.ready
          ? [size(j.size), '#e6f6ee', '#07452f']
          : j.state === 'running' || j.state === 'queued'
            ? ['Being made', '#e8f0fb', '#123a6b']
            : j.state === 'failed'
              ? ['Failed', '#fde8e6', '#7a0f15']
              : j.elsewhere
                ? ['On ' + j.server, '#f1f7f6', '#10201f']
                : ['Removed', '#f1f7f6', '#4f6563'];
        return {
          when: j.started ? moment_(j.started) : '',
          period: LOG_SINCE[j.since] || j.since,
          servers: which(j),
          by: j.by,
          state: st[0],
          bg: st[1],
          fg: st[2],
          detail:
            j.state === 'failed'
              ? j.error
              : j.ready && j.missed.length
                ? 'Missing: ' + j.missed.join('; ')
                : j.state === 'done' && !j.ready && !j.elsewhere
                  ? 'Zips are kept ' + v.keepHours + ' hours.'
                  : '',
          ready: j.ready,
          take: () => saveFrom('GET', `/api/logs/${j.id}/zip`),
          takeLabel: 'Download the logs of ' + (j.started ? moment_(j.started) : ''),
        };
      }),
      cmds: 'cd ' + app + '\nsudo bash scripts/logs.sh',
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Logs['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Logs" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0" style={{ color: '#4f6664', marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="col" style={{ gap: '22px', maxWidth: '1000px' }}>
          {v.notReady ? (
            <p role="alert" className="m-0" style={{ padding: '14px 18px', borderRadius: '14px', background: '#fff1d6', color: '#5c3b00' }}>
              {v.why}
            </p>
          ) : null}
          <section aria-label="Make a zip of logs" className="col gap-16" style={{ padding: '22px', border: '1px solid #d5e4e2', borderRadius: '16px', background: '#ffffff' }}>
            <h2 className="m-0" style={{ fontSize: '22px' }}>
              Make a zip of logs
            </h2>
            <fieldset className="group min-0">
              <legend className="w-600" style={{ padding: '0', marginBottom: '8px' }}>
                Period
              </legend>
              <div className="row wrap gap-8">
                {v.periods?.map((p, i) => (
                  <label key={i} htmlFor={p?.id} className="row middle gap-12" style={{ minHeight: '46px', padding: '0 14px', borderRadius: '12px', background: '#eef5f4' }}>
                    <input id={p?.id} type="radio" name="lg-since" checked={p?.on} onChange={p?.pick} className="m-0 fixed-size" style={{ width: '20px', height: '20px', accentColor: '#0f5c56' }} />
                    {p?.label}
                  </label>
                ))}
              </div>
            </fieldset>
            {v.many ? (
              <fieldset className="group min-0">
                <legend className="w-600" style={{ padding: '0', marginBottom: '8px' }}>
                  Servers
                </legend>
                <div className="row wrap gap-8">
                  {v.whiches?.map((w, i) => (
                    <label key={i} htmlFor={w?.id} className="row middle gap-12" style={{ minHeight: '46px', padding: '0 14px', borderRadius: '12px', background: '#eef5f4' }}>
                      <input id={w?.id} type="radio" name="lg-which" checked={w?.on} onChange={w?.pick} className="m-0 fixed-size" style={{ width: '20px', height: '20px', accentColor: '#0f5c56' }} />
                      {w?.label}
                    </label>
                  ))}
                </div>
              </fieldset>
            ) : null}
            <div className="row wrap middle gap-12">
              <button
                type="button"
                onClick={v.make}
                disabled={v.cantMake}
                className="w-600"
                style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#0f5c56', color: '#ffffff' }}
              >
                Make the zip
              </button>
              <span role="status" className="fs-14" style={{ color: '#4f6563' }}>
                {v.note}
              </span>
            </div>
            <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
              {'Passwords, keys and tokens are masked before anything goes in the zip. It stays on this server '}
              {v.keepHours}
              {' hours, readable by IT Factory only, and goes nowhere but your browser. Each download is written in Activity.'}
            </p>
          </section>
          {v.hasRun ? (
            <section aria-label="Being made" className="col gap-12" style={{ padding: '22px', border: '1px solid #d5e4e2', borderRadius: '16px', background: '#ffffff', borderColor: '#9cc9c3' }}>
              <div className="row wrap middle between gap-10">
                <h2 className="m-0" style={{ fontSize: '20px' }}>
                  {v.runTitle}
                </h2>
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    minHeight: '26px',
                    padding: '0 10px',
                    borderRadius: '999px',
                    fontSize: '14px',
                    fontWeight: '600',
                    background: v.runBg,
                    color: v.runFg,
                  }}
                >
                  {v.runState}
                </span>
              </div>
              <ol className="m-0 col gap-6" style={{ padding: '0', listStyle: 'none' }}>
                {v.runSteps?.map((r: any, i: number) => (
                  <li key={i} className="row gap-10 middle">
                    <span
                      aria-hidden="true"
                      style={{
                        flex: 'none',
                        width: '26px',
                        height: '26px',
                        borderRadius: '50%',
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontSize: '13px',
                        fontWeight: '700',
                        background: r?.bg,
                        color: r?.fg,
                      }}
                    >
                      {r?.mark}
                    </span>
                    <span>{r?.label}</span>
                    <span className="sr">{r?.said}</span>
                  </li>
                ))}
              </ol>
              {v.hasLines ? (
                <pre className="m-0 mono fs-14 break" style={{ padding: '12px 14px', borderRadius: '12px', background: '#0f1f1e', color: '#e6f2f1', whiteSpace: 'pre-wrap' }}>
                  {v.runLines}
                </pre>
              ) : null}
            </section>
          ) : null}
          <h2 style={{ margin: '6px 0 0', fontSize: '22px' }}>Zips of logs</h2>
          {v.noJobs ? (
            <p className="m-0" style={{ color: '#4f6563' }}>
              None yet. Make one when something goes wrong, or before you ask for help.
            </p>
          ) : null}
          {v.hasJobs ? (
            <div className="scroll-x" style={{ position: 'relative', border: '1px solid #d5e4e2', borderRadius: '16px' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '720px' }}>
                <thead>
                  <tr className="left" style={{ background: '#f1f7f6' }}>
                    <th style={{ padding: '12px 14px' }}>Made</th>
                    <th style={{ padding: '12px 14px' }}>Period</th>
                    <th style={{ padding: '12px 14px' }}>Servers</th>
                    <th style={{ padding: '12px 14px' }}>Asked by</th>
                    <th style={{ padding: '12px 14px' }}>Zip</th>
                    <th style={{ padding: '12px 14px' }}>
                      <span className="sr">Actions</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.rows?.map((x: any, i: number) => (
                    <tr key={i} className="v-top" style={{ borderTop: '1px solid #e3eeec' }}>
                      <td className="nowrap" style={{ padding: '12px 14px' }}>
                        {x?.when}
                      </td>
                      <td style={{ padding: '12px 14px' }}>{x?.period}</td>
                      <td style={{ padding: '12px 14px' }}>{x?.servers}</td>
                      <td style={{ padding: '12px 14px' }}>{x?.by}</td>
                      <td style={{ padding: '12px 14px' }}>
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            minHeight: '26px',
                            padding: '0 10px',
                            borderRadius: '999px',
                            fontSize: '14px',
                            fontWeight: '600',
                            background: x?.bg,
                            color: x?.fg,
                          }}
                        >
                          {x?.state}
                        </span>
                        {x?.detail ? (
                          <div className="fs-14 break" style={{ marginTop: '6px', color: '#4f6563' }}>
                            {x?.detail}
                          </div>
                        ) : null}
                      </td>
                      <td style={{ padding: '12px 14px' }}>
                        <div className="row" style={{ justifyContent: 'flex-end' }}>
                          {x?.ready ? (
                            <button
                              type="button"
                              onClick={x?.take}
                              aria-label={x?.takeLabel}
                              className="w-600"
                              style={{
                                minHeight: '44px',
                                padding: '0 18px',
                                borderRadius: '12px',
                                border: '1px solid #cfe0de',
                                background: '#ffffff',
                                color: '#10201f',
                              }}
                            >
                              Download
                            </button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          <div className="row wrap gap-14 top">
            <section
              aria-label="When the page does not answer"
              className="col gap-12 min-0"
              style={{ padding: '22px', border: '1px solid #d5e4e2', borderRadius: '16px', background: '#ffffff', flex: '1 1 420px' }}
            >
              <h2 className="m-0" style={{ fontSize: '20px' }}>
                When the page does not answer
              </h2>
              <p className="m-0">The same zip from the shell of the server, as root. It goes in your home folder there, and the script prints the command to copy it to your PC.</p>
              <pre
                tabIndex={'0' as any}
                aria-label="Commands"
                className="m-0 mono fs-14 scroll-x"
                style={{ padding: '12px 14px', borderRadius: '12px', background: '#0f1f1e', color: '#e6f2f1', whiteSpace: 'pre' }}
              >
                {v.cmds}
              </pre>
              <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
                {'It takes the last 24 hours of this server. Add '}
                <span className="mono">--all</span>
                {" for every server (through the servers' key), or "}
                <span className="mono">--since 1h</span>
                {' or '}
                <span className="mono">--since 7d</span>
                {' for another period.'}
              </p>
            </section>
            <section aria-label="In the zip" className="col gap-12 min-0" style={{ padding: '22px', border: '1px solid #d5e4e2', borderRadius: '16px', background: '#ffffff', flex: '1 1 420px' }}>
              <h2 className="m-0" style={{ fontSize: '20px' }}>
                In the zip
              </h2>
              <p className="m-0">One folder per server, and a README that says when, what period and who asked:</p>
              <ul className="m-0 col gap-4" style={{ paddingLeft: '22px' }}>
                <li>The version, what check.sh says, disks, memory, time sync, the certificate of the page</li>
                <li>The state and the log of each container</li>
                <li>The updater, Docker, Keepalived, errors of the system, SELinux denials, network and firewall</li>
                <li>The settings without their secrets, the servers, the updates, the backups</li>
                <li>Replication, connections and the version of the tables</li>
              </ul>
              <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
                Never in it: the master key, private keys, the database itself.
              </p>
            </section>
          </div>
        </div>
      </div>
    </Shell>
  );
}
