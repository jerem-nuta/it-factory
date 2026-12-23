import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call } from '../core/api';
import { form } from '../core/browser';
import { Base } from '../core/page';
import { S, nOf, short } from '../core/state';
import { Choice, Waiting, type Busy } from '../updatewait';

export interface UpdatesState {
  info: null | Updates;
  job: any;
  st: null | { state: string };
  file: string;
  warn: string;
  away: boolean;
  busy: boolean;
  upErr: string;
  since: number; // 2.6g: when the updater was asked, to say so when it does not answer
  err?: string;
  choice?: Busy[] | null; // 2.7b: what runs now, before an install
}

export class Updates extends Base<UpdatesState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: UpdatesState = { info: null, job: null, st: null, file: '', warn: '', away: false, busy: false, upErr: '', since: 0 };
  componentDidMount() {
    this.load();
  }
  componentWillUnmount() {
    clearTimeout((this as any).timer);
    (this as any).gone = true;
  }
  async load() {
    try {
      const info = await call('GET', '/api/updates');
      if (!(this as any).gone) this.setState({ info: info as any });
      if (info.waits && !this.state.job) {
        this.setState({ st: info.waits });
        this.watch(info.waits.id, 'install');
      } else if (info.last && info.last.state === 'running' && !this.state.job) {
        this.setState({ st: info.last });
        this.watch(info.last.id, info.last.action);
      }
    } catch (e) {
      if (!(this as any).gone) this.setState({ err: errorText(e) });
    }
  }
  watch(job: string, want?: string) {
    clearTimeout((this as any).timer);
    this.setState({ job });
    const tick = async () => {
      if ((this as any).gone) return;
      try {
        const st = await call('GET', `/api/updates/${job}`);
        // until the updater picks up an install or a going back, the file still holds the answer of the check
        if (want && (st as any).action !== want) {
          this.setState({ away: false });
          (this as any).timer = setTimeout(tick, 1500);
          return;
        }
        this.setState({ st, away: false });
        if (['waiting', 'running', 'queued'].includes(st.state)) (this as any).timer = setTimeout(tick, 1500);
        else this.load();
      } catch (e) {
        this.setState({ away: true });
        (this as any).timer = setTimeout(tick, 3000);
      } // IT Factory is restarting
    };
    tick();
  }
  renderVals() {
    const s = this.state,
      info: any = s.info || { version: '', history: [], gone: [], signers: [] },
      st: any = s.st,
      v = info.version,
      hist = info.history || [],
      cur = hist[0] && hist[0].ver === v ? hist[0] : null;
    const OK = { icon: h_('M5 12l5 5 9-10'), color: '#1f7a3a' },
      NO = { icon: h_('M6 6l12 12M18 6L6 18'), color: '#9b1219' },
      SKIP = {
        icon: (
          <span aria-hidden style={{ width: 20, textAlign: 'center' }}>
            –
          </span>
        ),
        color: '#6b5552',
      };
    function h_(d: string) {
      return (
        <svg aria-hidden width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
          <path d={d} />
        </svg>
      );
    }
    const action = st && st.action,
      running = !!st && (action === 'install' || action === 'back'),
      checking = !!st && !running;
    const onFile = async (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
      const f = e.target.files && e.target.files[0];
      e.target.value = '';
      if (!f) return;
      if (f.size > 200 * 1048576) return this.setState({ upErr: f.name + ' is larger than 200 MB.' });
      this.setState({ busy: true, file: f.name, st: { state: 'waiting' }, warn: '', upErr: '', since: Date.now() });
      // A refusal stays on the page, with the file's name, instead of a toast that goes away
      try {
        const r = await call('POST', `/api/updates?size=${f.size}`, form({ file: f }));
        this.setState({ busy: false });
        this.watch(r.id);
      } catch (e) {
        if (!(this as any).gone) this.setState({ busy: false, st: null, upErr: f.name + ' was not sent: ' + errorText(e) });
      }
    };
    const install = async (when: string) => {
      const r = await act('POST', `/api/updates/${s.job}/install${when && '?when=' + when}`, {});
      if (r && r.busy) return this.setState({ choice: r.busy });
      if (r) {
        this.setState({ choice: null, st: { ...st, action: 'install', state: r.queued ? 'queued' : 'waiting', busy: s.choice || [], steps: [] }, since: Date.now() });
        this.watch(r.id, 'install');
      }
    };
    // an install that waits is taken back: the file stays checked, ready to install
    const unwait = async () => {
      if (await act('POST', `/api/updates/${s.job}/cancel`, {}, 'The update does not wait any more')) this.setState({ st: null, job: null, choice: null, file: '' });
    };
    const goBack = async () => {
      if (!s.warn)
        return this.setState({
          warn:
            'Going back restores the backup made just before ' +
            cur.ver +
            ' was installed, on ' +
            cur.when +
            '. Everything changed in IT Factory since then is lost. Click again to go back to ' +
            cur.from +
            '.',
        });
      this.setState({ warn: '' });
      const r = await act('POST', '/api/updates/back', {});
      if (r) {
        this.setState({ st: { action: 'back', state: 'waiting', steps: [] } as any, since: Date.now() });
        this.watch(r.id, 'back');
      }
    };
    // 2.6j: an install that ended badly says why, also when the page is opened later, until that version or a newer one is in use
    const newer = (a: string) => a.localeCompare(v, 'en', { numeric: true }) > 0;
    const last = info.last,
      bad = !st && last && !['done', 'running', 'waiting'].includes(last.state) && (!last.version || newer(last.version)) ? last : null;
    const fin = st && ['done', 'rolledback', 'broken', 'failed', 'refused'].includes(st.state);
    const titleOf = () =>
      !st
        ? ''
        : s.away
          ? 'IT Factory is restarting… This page goes on by itself.'
          : st.state === 'queued'
            ? st.version + ' waits for the end of what runs now'
            : st.state === 'waiting'
              ? action
                ? 'Waiting for the updater…'
                : 'Checking ' + s.file + '…'
              : st.state === 'running'
                ? action === 'back'
                  ? 'Going back to ' + st.version + '… Do not close this page.'
                  : 'Installing ' + st.version + '… Do not close this page.'
                : st.state === 'done'
                  ? (action === 'back' ? 'Back on ' + st.version + '. ' + st.from + ' is no longer in use.' : 'IT Factory ' + st.version + ' is installed.') +
                    (st.kept || []).map((k: any) => ' ' + k.name + ' kept its version: ' + k.why).join('')
                  : st.state === 'rolledback'
                    ? st.error + ' ' + (st.from || '') + ' is in use again, with the data of just before.'
                    : st.error || 'It did not work.';
    const alive = (S.copies || []).filter((x) => x.alive && !x.waits);
    return {
      copiesWarn: info.others
        ? 'This server takes the new version first (a backup, the new tables, its checks), then ' +
          (info.others === 1 ? 'the other server' : 'each of the ' + info.others + ' other servers') +
          ' of Deployment and recovery' +
          (info.others === 1 ? '' : ', one at a time') +
          '. A server that fails keeps its version, and says why here.'
        : alive.length > 1
          ? nOf(alive.length, 'copy', 'copies') +
            ' of IT Factory use this database (' +
            alive.map((x) => x.name + ' ' + x.v).join(', ') +
            '). This page updates this one only: update the others right after, with their own Updates page or git pull.'
          : '',
      title: 'Updates',
      badTitle: bad ? 'The last install, ' + (bad.version || 'an update') + ', did not go through' : '',
      badText: bad ? bad.error || 'It did not work.' : '',
      subtitle: 'Install a new version of IT Factory from its signed update file, and go back if needed.',
      ver: v,
      since: cur ? cur.when + ', by ' + short(cur.by) : 'With git pull, before this page',
      upText: info.ready ? 'Installed and ready' : 'Not installed',
      upColor: info.ready ? '#1f7a3a' : '#9b1219',
      noUpdater: !!s.info && !info.ready,
      signers: (info.signers || []).join(', ') || 'None',
      idle: !st,
      checking: checking && !!st,
      running: running,
      done: running && fin,
      onFile,
      fileName: s.file || 'Update file',
      upErr: s.upErr,
      checks: ((st && st.checks) || []).map((c: any) => ({ ...(c.ok ? OK : c.ok === false ? NO : SKIP), label: c.label, detail: c.detail || '' })),
      // 2.6g (Jerem, 22 December 2026, 16:01, "can't update"): the page gave the name of the file and nothing else, whether the updater was slow, did not start or stopped
      asking: checking && !!st && st.state === 'waiting' ? titleOf() : '',
      stopped: checking && st.state === 'failed' ? st.error || 'The updater stopped without saying why.' : '',
      silent: !!st && st.state === 'waiting' && !s.busy && !!s.since && Date.now() - s.since > 25000,
      good: checking && st.state === 'checked',
      newVer: (st && st.version) || '',
      news: (st && st.news) || [],
      installLabel: 'Install ' + ((st && st.version) || ''),
      install,
      cancel: () => {
        clearTimeout((this as any).timer);
        this.setState({ st: null, job: null, file: '', choice: null });
      },
      choice: s.choice || null,
      unchoose: () => this.setState({ choice: null }),
      queued: running && st.state === 'queued',
      busy: ((st && st.busy) || []) as Busy[],
      askedBy: (st && st.by) || '',
      unwait,
      cancelLabel: checking && st.state === 'checked' ? 'Cancel' : 'Choose another file',
      runTitle: titleOf(),
      steps: ((st && st.steps) || []).map((x: any) => ({
        label: x.label,
        mark: x.state === 'done' ? '✓' : x.state === 'run' ? '…' : x.state === 'failed' ? '✗' : '',
        color: x.state === 'failed' ? '#9b1219' : x.state ? '#2a1210' : '#6b5552',
        weight: x.state === 'run' ? 700 : 400,
      })),
      finish: () => location.reload(),
      finishLabel: st && st.state === 'done' ? 'Open the new version' : 'Reload the page',
      history: hist
        .map((x: any, i: any) => ({
          ver: x.ver,
          now: x.ver === v && i === 0,
          back: '',
          when: x.when,
          by: short(x.by),
          backup: x.backup,
          can: i === 0 && x.ver === v && !!x.from && !(running && !fin) && info.ready,
          label: s.warn ? 'Click again to go back' : 'Go back to ' + x.from,
          al: s.warn ? 'Click again to go back to ' + x.from : 'Go back to ' + x.from,
          go: goBack,
        }))
        .concat(cur || !v ? [] : [{ ver: v, now: true, back: '', when: 'With git pull', by: '', backup: '', can: false }])
        .concat((info.gone || []).map((g: any) => ({ ver: g.ver, now: false, back: 'Gone back from it on ' + g.when, when: '', by: short(g.by), backup: '', can: false }))),
      backWarn: s.warn,
    };
  }
}

// ---------- what the page shows
const LOOK = `sudo systemctl start it-factory-updater.service
sudo systemctl restart it-factory-updater.path
sudo journalctl -u it-factory-updater.service -u it-factory-updater.path -n 30 --no-pager`;
function Silent({ stopped }: { stopped: boolean }) {
  return (
    <div role="alert" className="col gap-8 fs-15" style={{ padding: '14px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
      <p className="m-0">
        {stopped
          ? 'What the updater says on the server:'
          : 'The updater of this server has not answered yet. It is a small service beside IT Factory: these lines start it, and say what stops it. This page goes on by itself as soon as it answers.'}
      </p>
      <code className="block ink fs-14 break" style={{ padding: '10px 12px', borderRadius: '8px', background: '#ffffff', whiteSpace: 'pre-wrap' }}>
        {stopped ? LOOK.split('\n')[2] : LOOK}
      </code>
    </div>
  );
}
type Vals = Shown<ReturnType<Updates['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Updates" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
          {v.copiesWarn ? (
            <p role="alert" className="m-0" style={{ flex: '1 1 100%', padding: '12px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
              {v.copiesWarn}
            </p>
          ) : null}
        </div>
        <div className="col gap-24" style={{ maxWidth: '860px' }}>
          <section aria-labelledby="up-now" className="card">
            <h2 id="up-now" className="m-0 w-700" style={{ fontSize: '20px' }}>
              This server
            </h2>
            <dl className="m-0 fs-15" style={{ display: 'grid', gridTemplateColumns: 'minmax(140px, max-content) 1fr', gap: '10px 24px' }}>
              <dt className="muted">Version</dt>
              <dd className="m-0 w-600">{v.ver}</dd>
              <dt className="muted">Installed</dt>
              <dd className="m-0">{v.since}</dd>
              <dt className="muted">Updater</dt>
              <dd className="m-0">
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', color: v.upColor, fontWeight: '600' }}>{v.upText}</span>
              </dd>
              <dt className="muted">Allowed signers</dt>
              <dd className="m-0 break">{v.signers}</dd>
            </dl>
            {v.noUpdater ? (
              <div className="fs-15 col gap-8" style={{ padding: '14px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                <p className="m-0">
                  The updater is not installed on this server. IT Factory itself cannot change its own files: a small service on the server does it. Install it once, as root, in /opt/it-factory:
                </p>
                <code className="block ink fs-14 break" style={{ padding: '10px 12px', borderRadius: '8px', background: '#ffffff' }}>
                  sudo bash scripts/install-updater.sh
                </code>
              </div>
            ) : null}
          </section>
          <section aria-labelledby="up-new" className="card">
            <h2 id="up-new" className="m-0 w-700" style={{ fontSize: '20px' }}>
              Install an update
            </h2>
            {v.idle ? (
              <>
                {v.badTitle ? (
                  <div className="col gap-4" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                    <b>{v.badTitle}</b>
                    <span className="break">{v.badText}</span>
                  </div>
                ) : null}
                <p className="m-0 muted">
                  Choose the file it-factory-X-signed.bundle. The .update file you received is not signed yet: on your PC, bash scripts/sign-update.sh and the file make the signed one. IT Factory
                  checks it before anything changes: it must be signed by an allowed key, and continue from the version you have, or from an older one.
                </p>
                <div className="col gap-6">
                  <label htmlFor="up-file" className="w-500">
                    Update file
                  </label>
                  <input id="up-file" type="file" accept=".bundle,.update" onChange={v.onFile} disabled={v.noUpdater} className="same-font ink" />
                </div>
                {v.upErr ? (
                  <p role="alert" className="m-0 bad w-500" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6' }}>
                    {v.upErr}
                  </p>
                ) : null}
              </>
            ) : null}
            {v.checking ? (
              <>
                <p role="status" className="m-0 w-600">
                  {v.fileName}
                </p>
                {v.asking ? <p className="m-0 muted">{v.asking}</p> : null}
                {v.stopped ? (
                  <p role="alert" className="m-0 bad w-500" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6' }}>
                    {v.stopped} Nothing was changed.
                  </p>
                ) : null}
                {v.silent || v.stopped ? <Silent stopped={!!v.stopped} /> : null}
                <ul aria-label="Checks" className="m-0 col gap-8" style={{ padding: '0', listStyle: 'none' }}>
                  {v.checks?.map((c: any, i: any) => (
                    <li key={i} className="row top gap-10 fs-15">
                      <span style={{ display: 'flex', color: c?.color, paddingTop: '1px' }}>{c?.icon}</span>
                      <span>
                        <span className="block w-600">{c?.label}</span>
                        <span className="block muted">{c?.detail}</span>
                      </span>
                    </li>
                  ))}
                </ul>
                {v.good ? (
                  <>
                    <div className="col gap-6">
                      <span className="w-600">
                        {'What is new in '}
                        {v.newVer}
                      </span>
                      <ul className="m-0 col gap-4 fs-15" style={{ paddingLeft: '20px' }}>
                        {v.news?.map((n: any, i: any) => (
                          <li key={i}>{n}</li>
                        ))}
                      </ul>
                    </div>
                    <p className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                      {'A backup is made first. IT Factory then stops for about two minutes. If its checks fail after the update, it goes back to '}
                      {v.ver}
                      {' by itself, with the data of just before.'}
                    </p>
                  </>
                ) : null}
                {v.good && v.choice ? <Choice ver={v.newVer} busy={v.choice} go={v.install} cancel={v.unchoose} /> : null}
                <div className="row wrap gap-8" style={{ display: v.choice ? 'none' : 'flex' }}>
                  {v.good ? (
                    <button type="button" onClick={() => void v.install('')} className="btn dark" style={{ textDecoration: 'none' }}>
                      {v.installLabel}
                    </button>
                  ) : null}
                  <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
                    {v.cancelLabel}
                  </button>
                </div>
              </>
            ) : null}
            {v.running ? (
              <>
                <p role="status" aria-live="polite" className="m-0 w-600">
                  {v.runTitle}
                </p>
                {v.queued ? <Waiting busy={v.busy} by={v.askedBy} go={v.install} cancel={v.unwait} /> : null}
                {v.silent ? <Silent stopped={false} /> : null}
                <ol aria-label="Progress" className="m-0 col gap-8" style={{ padding: '0', listStyle: 'none' }}>
                  {v.steps?.map((st: any, i: any) => (
                    <li key={i} style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '15px', color: st?.color }}>
                      <span className="inline-row centered w-700" style={{ width: '20px' }}>
                        {st?.mark}
                      </span>
                      <span style={{ fontWeight: st?.weight }}>{st?.label}</span>
                    </li>
                  ))}
                </ol>
                {v.done ? (
                  <div className="row wrap gap-8">
                    <button type="button" onClick={v.finish} className="btn dark" style={{ textDecoration: 'none' }}>
                      {v.finishLabel}
                    </button>
                  </div>
                ) : null}
              </>
            ) : null}
          </section>
          <section aria-labelledby="up-old" className="card">
            <h2 id="up-old" className="m-0 w-700" style={{ fontSize: '20px' }}>
              Installed versions
            </h2>
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '640px' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th">
                      Version
                    </th>
                    <th scope="col" className="th">
                      Installed
                    </th>
                    <th scope="col" className="th">
                      By
                    </th>
                    <th scope="col" className="th">
                      Backup made before
                    </th>
                    <th scope="col" className="th">
                      <br />
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.history?.map((hv: any, i: any) => (
                    <tr key={i}>
                      <th scope="row" className="td w-600">
                        {hv?.ver}
                        {hv?.now ? (
                          <span className="block fs-14 w-400" style={{ color: '#1f7a3a' }}>
                            In use
                          </span>
                        ) : null}
                        {hv?.back ? <span className="block fs-14 w-400 bad">{hv?.back}</span> : null}
                      </th>
                      <td className="td">{hv?.when}</td>
                      <td className="td">{hv?.by}</td>
                      <td className="td break">{hv?.backup}</td>
                      <td className="td">
                        {hv?.can ? (
                          <button type="button" onClick={hv?.go} aria-label={hv?.al} className="btn danger" style={{ textDecoration: 'none' }}>
                            {hv?.label}
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {v.backWarn ? (
              <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                {v.backWarn}
              </p>
            ) : null}
          </section>
        </div>
      </div>
    </Shell>
  );
}
