import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call, load, signedOut } from '../core/api';
import { form, saveFrom } from '../core/browser';
import { look } from '../core/kept';
import { Base, stepList } from '../core/page';
import { go } from '../core/router';
import { S, set, toast } from '../core/state';
import type { DbCheckStep } from '../core/answers';
import type { StateDb } from '../core/answers';

export interface DatabaseState {
  host: string;
  port: string;
  name: string;
  user: string;
  pass: string;
  enc: string;
  stage: string;
  steps: { t: string; s: string; ok: null }[] | DbCheckStep[];
  back: boolean;
  drop: boolean;
  bpass: string;
  rfile: null | File;
  rpass: string;
  rsure: boolean;
  busy: boolean;
  others?: boolean;
}

export class Database extends Base<DatabaseState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: DatabaseState = {
    host: '',
    port: '5432',
    name: 'itfactory',
    user: 'itfactory',
    pass: '',
    enc: 'full',
    stage: 'form',
    steps: [],
    back: false,
    drop: false,
    bpass: '',
    rfile: null,
    rpass: '',
    rsure: false,
    busy: false,
  };
  componentDidMount() {
    call('GET', '/api/ha', undefined, true).then(
      (v) => this.setState({ others: v.servers.filter((x) => !x.alone).length > 1 && v.scenario !== 4 }),
      () => {},
    );
    call('GET', '/api/db/job').then(
      (j) => {
        if (j.state === 'running') {
          this.setState({ stage: 'moving', steps: j.steps });
          this.follow();
        }
      },
      () => {},
    );
  }
  componentWillUnmount() {
    (this as any).gone = true;
  }
  target() {
    const s = this.state;
    return { host: s.host.trim(), port: Number(s.port), name: s.name.trim(), user: s.user.trim(), password: s.pass, enc: s.enc };
  }
  async check() {
    this.setState({
      stage: 'checking',
      steps: ['Reach the server', 'Check its certificate', 'Sign in to the database', 'Check the PostgreSQL version', 'Check the database is empty'].map((t) => ({ t, s: 'Testing', ok: null })),
    });
    try {
      const r = await call('POST', '/api/db/check', this.target());
      this.setState({ steps: r.steps, stage: r.steps.every((x) => x.ok) ? 'ready' : 'form' });
    } catch (e) {
      toast(errorText(e));
      this.setState({ stage: 'form', steps: [] });
    }
  }
  async move() {
    if (this.state.others) {
      try {
        await call('POST', '/api/ha/external', this.target());
        this.setState({ stage: 'handed' });
      } catch (e) {
        toast(errorText(e));
        this.setState({ stage: 'form' });
      }
      return;
    }
    try {
      await call('POST', '/api/db/move', this.target());
      this.setState({ stage: 'moving' });
      this.follow();
    } catch (e) {
      toast(errorText(e));
      this.setState({ stage: 'form' });
    }
  }
  async follow() {
    while (!(this as any).gone) {
      await new Promise((r) => setTimeout(r, 700));
      let j;
      try {
        j = await call('GET', '/api/db/job');
      } catch (e) {
        if (!S.ready) {
          S.loginMsg = 'Everything has moved to the new server. Sign in again.';
          set({});
          return;
        }
        j = null;
      } // sessions stay in the old database, so being signed out means that it moved
      if (!j) continue;
      this.setState({ steps: j.steps });
      if (j.state === 'done') {
        this.setState({ stage: 'done', pass: '' });
        await new Promise((r) => setTimeout(r, 2500));
        S.loginMsg = 'Everything has moved to the new server. Sign in again.';
        const m = S.loginMsg;
        await look();
        signedOut();
        S.loginMsg = m;
        set({});
        return;
      }
      if (j.state === 'failed') {
        this.setState({ stage: 'form' });
        load();
        return;
      }
    }
  }
  async again(path: string, message: string, body?: FormData) {
    this.setState({ busy: true });
    try {
      await call('POST', path, body);
      await look();
      signedOut();
      S.loginMsg = message;
      go('Login');
      this.setState({});
      set({});
    } catch (e) {
      toast(errorText(e));
      this.setState({ busy: false, back: false, rsure: false });
    }
  }
  renderVals() {
    const s = this.state,
      up = (o: { port?: string }) => this.setState({ stage: 'form', steps: [], ...o } as any),
      f = (k: string) => (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement> | React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ [k]: e.target.value }),
      addr = (d: undefined | StateDb) => d!.host + ':' + d!.port + '/' + d!.name,
      pl = (n: number, w: string) => n + ' ' + w + (n === 1 ? '' : 's'),
      busy = s.stage === 'checking' || s.stage === 'moving' || s.stage === 'done';
    const nIp = S.subnets.reduce((t, x) => t + x.ips.length, 0),
      portBad = !s.port || +s.port < 1 || +s.port > 65535;
    return {
      cur: { kind: S.db!.kind, addr: addr(S.db) },
      counts:
        [
          pl(S.accounts.length, 'account'),
          pl(S.servers.length, 'server'),
          pl(S.certs.length, 'certificate'),
          pl(S.reqs.length, 'certificate request'),
          pl(S.elements.length, 'component'),
          pl(S.subnets.length, 'subnet'),
          nIp + (nIp === 1 ? ' IP address' : ' IP addresses'),
        ].join(', ') +
        ' and ' +
        pl(S.totals!['personal secret'] || 0, 'personal secret'),
      prev: S.prevDb,
      prevAddr: S.prevDb ? addr(S.prevDb) : '',
      backLabel: s.back ? 'Click again to go back' : 'Go back',
      dropLabel: s.drop ? 'Click again to forget it' : 'Forget it',
      goBack: () => {
        if (!s.back) return this.setState({ back: true, drop: false });
        this.again('/api/db/back', 'Back on the previous database. Sign in again.');
      },
      drop: async () => {
        if (!s.drop) return this.setState({ drop: true, back: false });
        if (await act('POST', '/api/db/forget', undefined, 'Previous database forgotten. It still exists on its server.')) this.setState({ drop: false });
      },
      host: s.host,
      port: s.port,
      name: s.name,
      user: s.user,
      pass: s.pass,
      enc: s.enc,
      onEnc: f('enc'),
      encWarn:
        s.enc === 'none'
          ? 'Everything crosses the network unencrypted. Passwords stay encrypted with the master key, but names and addresses do not.'
          : s.enc === 'any'
            ? 'Nothing proves that it is the right server.'
            : '',
      onHost: f('host'),
      onPort: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ port: e.target.value.replace(/\D/g, '').slice(0, 5) }),
      onName: f('name'),
      onUser: f('user'),
      onPass: f('pass'),
      showSteps: s.steps.length > 0,
      stepsTitle:
        s.stage === 'moving' ? 'Moving, please wait' : s.stage === 'done' ? 'Moved' : s.stage === 'ready' ? 'This server is ready' : s.stage === 'checking' ? 'Checking' : 'This server is not ready',
      steps: stepList(s.steps),
      canCheck: !busy && s.stage !== 'ready',
      ready: s.stage === 'ready',
      cantCheck: !s.host.trim() || portBad || !s.name.trim() || !s.user.trim() || !s.pass,
      check: () => this.check(),
      cancel: () => up({}),
      move: () => this.move(),
      othersNote:
        s.others && s.stage !== 'handed'
          ? 'There are several servers: Move everything goes through the updater of this server. Every server must reach the new database (its pg_hba.conf and firewall let each one in): that is checked first. Then IT Factory stops on every server (a minute or two, everyone signs in again), everything is copied and compared, every server uses the new database, and the databases that came with them stop.'
          : '',
      handed: s.stage === 'handed' ? 'Asked. This page stops for a minute or two while every server moves; then sign in again and follow the end in' : '',
      keyCmd: S.web!.platform === 'kubernetes' ? 'kubectl -n itfactory get secret it-factory-master-key' : 'sudo cat /etc/it-factory/master.key',
      bpass: s.bpass,
      onBpass: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ bpass: e.target.value }),
      noBpass: s.bpass.length < 12 || s.busy,
      backup: async () => {
        this.setState({ busy: true });
        if (await saveFrom('POST', '/api/db/backup', { password: s.bpass })) this.setState({ bpass: '' });
        this.setState({ busy: false });
      },
      onRestore: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ rfile: e.target.files![0] || null, rsure: false, rpass: '' }),
      hasRestore: !!s.rfile,
      rpass: s.rpass,
      onRpass: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ rpass: e.target.value, rsure: false }),
      restoreLabel: s.busy ? 'Restoring' : s.rsure ? 'Click again to replace everything' : 'Restore this file',
      restore: () => {
        if (!s.rpass) return toast('Enter the password of this file');
        if (!s.rsure) return this.setState({ rsure: true });
        this.again('/api/db/restore', 'The backup is restored. Sign in again.', form({ file: s.rfile, password: s.rpass }));
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Database['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Database" banner v={v as any}>
      <div className="body">
        <h1 className="h1">Database</h1>
        <section aria-label="Current database" className="col gap-16" style={{ padding: '20px', borderRadius: '16px', background: '#f8f0ef' }}>
          <div className="row wrap middle gap-16">
            <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#ffffff' }}>
              <Icon name="storage" />
            </span>
            <div className="min-0" style={{ flex: '1 1 260px' }}>
              <h2 className="h2">{v.cur?.kind}</h2>
              <div className="mono fs-14 break">{v.cur?.addr}</div>
            </div>
            <span className="w-600" style={{ background: '#d8f3e6', color: '#07452f', padding: '4px 12px', borderRadius: '10px' }}>
              Connected
            </span>
          </div>
          <p className="m-0 muted">
            {'It holds '}
            {v.counts}.
          </p>
        </section>
        {v.prev ? (
          <section aria-label="Previous database" className="row gap-10 wrap middle" style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>
            <div style={{ flex: '1 1 340px' }}>
              <strong className="w-600">
                {'The previous database is kept: '}
                {v.prevAddr}
              </strong>
              <br />
              Going back loses every change made since the move, and everyone signs in again.
            </div>
            <button type="button" onClick={v.goBack} className="btn" style={{ textDecoration: 'none' }}>
              {v.backLabel}
            </button>
            <button type="button" onClick={v.drop} className="btn danger" style={{ textDecoration: 'none' }}>
              {v.dropLabel}
            </button>
          </section>
        ) : null}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          <div className="col gap-16 min-0">
            <h2 className="h2">Move everything to another server</h2>
            <p className="m-0 muted">Another PostgreSQL server, on Kubernetes or anywhere else. Create an empty database there first.</p>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '3 1 220px' }}>
                <label htmlFor="dbh" className="w-500">
                  Server
                </label>
                <input id="dbh" type="text" value={v.host} onChange={v.onHost} className="field fs-14 mono" />
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 90px' }}>
                <label htmlFor="dbp" className="w-500">
                  Port
                </label>
                <input id="dbp" type="text" value={v.port} onChange={v.onPort} inputMode="numeric" className="field fs-14 mono" />
              </div>
            </div>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                <label htmlFor="dbn" className="w-500">
                  Database
                </label>
                <input id="dbn" type="text" value={v.name} onChange={v.onName} className="field fs-14 mono" />
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                <label htmlFor="dbu" className="w-500">
                  User
                </label>
                <input id="dbu" type="text" value={v.user} onChange={v.onUser} className="field fs-14 mono" />
              </div>
            </div>
            <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
              <label htmlFor="dbw" className="w-500">
                Password
              </label>
              <input id="dbw" type="password" value={v.pass} onChange={v.onPass} autoComplete="off" className="field" />
            </div>
            <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
              <label htmlFor="dbe" className="w-500">
                Encryption
              </label>
              <select id="dbe" value={v.enc} onChange={v.onEnc} className="field">
                <option value="full">Encrypted, and its certificate is checked</option>
                <option value="any">Encrypted, without checking its certificate</option>
                <option value="none">Not encrypted</option>
              </select>
            </div>
            {v.encWarn ? <div style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>{v.encWarn}</div> : null}
            {v.showSteps ? (
              <div className="col gap-12" style={{ padding: '18px 20px', borderRadius: '16px', background: '#f8f0ef' }}>
                <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                  {v.stepsTitle}
                </h3>
                <ul aria-live="polite" className="m-0 col gap-8" style={{ listStyle: 'none', padding: '0' }}>
                  {v.steps?.map((p, i) => (
                    <li key={i} className="row wrap between gap-16">
                      <span>{p?.t}</span>
                      <span style={{ flex: 'none', fontWeight: '600', color: p?.k }}>{p?.s}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {v.ready ? (
              <div className="row gap-10" style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>
                <Icon name="warning" />
                <span>People can look but not change anything during the move. The current database is kept, so you can go back.</span>
              </div>
            ) : null}
            <div className="row wrap middle gap-8">
              {v.canCheck ? (
                <button type="button" onClick={v.check} disabled={v.cantCheck} className="btn dark" style={{ textDecoration: 'none' }}>
                  Check this server
                </button>
              ) : null}
              {v.ready ? (
                <>
                  <button type="button" onClick={v.move} className="btn dark" style={{ textDecoration: 'none' }}>
                    Move everything
                  </button>
                  {v.othersNote ? (
                    <p role="note" className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fff1d6', color: '#5c3b00' }}>
                      {v.othersNote}
                    </p>
                  ) : null}
                  {v.handed ? (
                    <p role="status" className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#e6f6ee', color: '#07452f' }}>
                      {v.handed}{' '}
                      <a href="#Deployment" className="w-600" style={{ color: '#0f5c56' }}>
                        Deployment and recovery
                      </a>
                    </p>
                  ) : null}
                  <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
                    Cancel
                  </button>
                </>
              ) : null}
            </div>
          </div>
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">Encryption key</h2>
              <div className="row gap-10" style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>
                <Icon name="key" />
                <span>The key is not in the database and does not move with it. The new installation needs the same key, or nothing can be read.</span>
              </div>
              <p className="m-0 muted fs-15">For security, it can only be read on the server, with this command.</p>
              <div className="mono break" style={{ fontSize: '13px', background: '#2a1210', color: '#ffe2a3', borderRadius: '12px', padding: '12px 14px' }}>
                {v.keyCmd}
              </div>
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Backup file</h2>
              <p className="m-0 muted fs-15">Use this when the new server cannot be reached from here. It also works as a full copy to keep somewhere safe.</p>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="bpw" className="w-500">
                  Protect the file with a password
                </label>
                <input id="bpw" type="password" value={v.bpass} onChange={v.onBpass} autoComplete="new-password" className="field" />
                <span className="fs-14 muted">At least 12 characters. You need it to restore the file.</span>
              </div>
              <div className="row wrap middle gap-8">
                <button type="button" onClick={v.backup} disabled={v.noBpass} className="btn dark" style={{ textDecoration: 'none' }}>
                  Download backup
                </button>
              </div>
              <div className="col gap-6">
                <label htmlFor="rf" className="w-500">
                  Restore from a backup file
                </label>
                <input
                  id="rf"
                  type="file"
                  accept=".it-factory"
                  onChange={v.onRestore}
                  className="border-box same-font ink"
                  style={{ width: '100%', minHeight: '46px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', padding: '9px 14px' }}
                />
              </div>
              {v.hasRestore ? (
                <>
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="rpw" className="w-500">
                      Password of this file
                    </label>
                    <input id="rpw" type="password" value={v.rpass} onChange={v.onRpass} autoComplete="off" className="field" />
                  </div>
                  <div className="row gap-10" style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>
                    <span>
                      {'Restoring replaces everything currently in '}
                      {v.app}.
                    </span>
                  </div>
                  <div className="row wrap middle gap-8">
                    <button type="button" onClick={v.restore} className="btn danger" style={{ textDecoration: 'none' }}>
                      {v.restoreLabel}
                    </button>
                  </div>
                </>
              ) : null}
            </section>
          </div>
        </div>
      </div>
    </Shell>
  );
}
