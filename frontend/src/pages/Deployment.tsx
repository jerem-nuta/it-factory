import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { toast } from '../core/state';
import { DrillCard } from '../drill';
import { ReadonlyAsks, ReadonlyServers } from '../keys';
import type { Ha, HaJobs } from '../core/answers';

export interface DeploymentState {
  v: null | Ha;
  dlg: null | string;
  name: string;
  add: { ip: string; name: string; site: string; pw: string } | { pw: string; ip: string; name: string; site: string };
  hk: any;
  fp: string;
  trusted: boolean;
  readNote: string;
  addNote: string;
  rm: string;
  job: null | string;
  st: null | HaJobs;
  shown: string;
  keyNote: string;
  checkJob: any;
  two: { ip: string; name: string; site: string; hk: null; fp: string; trusted: boolean; readNote: string }[];
  twoPw: string;
  twoPw2: string;
  twoSame: boolean;
}

// 2.3b: Deployment and recovery (Maintenance): the servers, the moving address, the servers' key; each action is a request for the updater.
export const HA_ROLE = {
  primary: ['Primary: takes changes', '#e6f6ee', '#07452f'],
  replica: ['Streaming replica', '#e8f0fb', '#123a6b'],
  joining: ['Joining', '#f1ecea', '#4a3633'],
  sync: ['Patroni replica, synchronous', '#e8f0fb', '#123a6b'],
  down: ['Not seen now', '#fde8e6', '#7a0f15'],
  app: ['IT Factory, on your PostgreSQL', '#e6f6ee', '#07452f'],
};

export const HA_BACK = {
  aside: ['Stepped aside: it waits to come back', '#fff1d6', '#5c3b00'],
  running: ['Back: it steps aside within seconds', '#fff1d6', '#5c3b00'],
  stopped: ['Its IT Factory is stopped', '#fff1d6', '#5c3b00'],
};

export const HA_TWO = () => [
  { ip: '', name: 'itf-2', site: '', hk: null, fp: '', trusted: false, readNote: '' },
  { ip: '', name: 'itf-3', site: '', hk: null, fp: '', trusted: false, readNote: '' },
];

export class Deployment extends Base<DeploymentState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: DeploymentState = {
    v: null,
    dlg: null,
    name: '',
    add: { ip: '', name: 'itf-2', site: '', pw: '' },
    hk: null,
    fp: '',
    trusted: false,
    readNote: '',
    addNote: '',
    rm: '',
    job: null,
    st: null,
    shown: '',
    keyNote: '',
    checkJob: null,
    two: HA_TWO(),
    twoPw: '',
    twoPw2: '',
    twoSame: true,
  };
  componentDidMount() {
    this.load();
    (this as any).timer = setInterval(() => this.tick(), 2000);
  }
  setTwo(i: number, o: { hk: null; readNote: string } | { ip: string; fp: string; trusted: boolean } | { name: string } | { site: string } | { trusted: boolean }) {
    this.setState({ two: this.state.two.map((h, j) => (j === i ? { ...h, ...o } : h)) });
  }
  componentWillUnmount() {
    (this as any).gone = true;
    clearInterval((this as any).timer);
  }
  async load() {
    try {
      const v = await call('GET', '/api/ha', undefined, true);
      if ((this as any).gone) return;
      const job = v.running ? v.running.id : this.state.job;
      this.setState({ v, job });
      if (job) this.follow(job);
    } catch (e) {
      if (!this.state.v || !this.state.v.running) toast(errorText(e)); // 2.5f: a server stops for the drill, the other one answers soon
    }
  }
  async follow(job: string) {
    try {
      const st = await call('GET', `/api/ha/jobs/${job}`, undefined, true);
      if (!(this as any).gone) this.setState({ st });
    } catch (e) {
      /* gone: the page says it at the next read */
    }
  }
  async tick() {
    const s = this.state;
    if (s.hk) {
      try {
        const st = await call('GET', `/api/ha/jobs/${s.hk}`, undefined, true);
        if (st.state === 'done') this.setState({ hk: null, fp: st.fingerprint || '', trusted: false, readNote: st.fingerprint ? '' : 'No host key was read.' });
        else if (st.state === 'failed') this.setState({ hk: null, readNote: st.error || 'It did not answer.' });
      } catch (e) {
        this.setState({ hk: null, readNote: errorText(e) });
      }
    }
    for (const [i, h] of s.two.entries()) {
      if (!h.hk) continue;
      try {
        const st: any = await call('GET', `/api/ha/jobs/${h.hk}` as any, undefined, true);
        if (st.state === 'done') this.setTwo(i, { hk: null, fp: st.fingerprint || '', trusted: false, readNote: st.fingerprint ? '' : 'No host key was read.' });
        else if (st.state === 'failed') this.setTwo(i, { hk: null, readNote: st.error || 'It did not answer.' });
      } catch (e) {
        this.setTwo(i, { hk: null, readNote: errorText(e) });
      }
    }
    if (s.checkJob) {
      try {
        const st = await call('GET', `/api/ha/jobs/${s.checkJob}`, undefined, true);
        if (st.state === 'done' || st.state === 'failed') this.setState({ checkJob: null, keyNote: (st.lines || []).join(' · ') || st.error || 'Checked.' });
      } catch (e) {
        this.setState({ checkJob: null });
      }
    }
    if ((s.v && s.v.running) || (s.st && ['running', 'waiting', 'queued'].includes(s.st.state))) this.load();
  }
  // 2.4b: the host key of a new read-only server, read by the updater, for the person to compare with its console
  async readKey(ip: string) {
    try {
      const r = await call('POST', '/api/ha/hostkey', { ip });
      for (let i = 0; i < 40; i++) {
        await new Promise((ok) => setTimeout(ok, 1500));
        const st = await call('GET', `/api/ha/jobs/${r.id}`, undefined, true);
        if (st.state === 'done') return { fp: st.fingerprint || '', note: st.fingerprint ? '' : 'No host key was read.' };
        if (st.state === 'failed') return { fp: '', note: (st as any).error || 'It did not answer.' };
      }
      return { fp: '', note: 'It did not answer within a minute.' };
    } catch (e) {
      return { fp: '', note: errorText(e) };
    }
  }
  async ask(
    method: string,
    path: string,
    body:
      | { ip: string }
      | { servers: { ip: string; name: string; site: string; fp: string }[]; password: string; password2: string }
      | { ip: string; name: string; site: string; fp: string; password: string }
      | undefined
      | { confirm: string },
    after: any,
  ) {
    try {
      const r = await call(method as any, path, body);
      after && after(r);
      return r;
    } catch (e) {
      toast(errorText(e));
      return null;
    }
  }
  renderVals() {
    const s = this.state,
      v: any = s.v || { servers: [], scenario: 1, key: null, vip: {}, ready: true, why: '', user: 'sysadmin', running: null };
    const pri = v.servers.find((x: any) => x.role === 'primary') || { name: v.here || 'this server', ip: '' };
    const sc = v.scenario,
      busy = !!v.running || !v.ready;
    const st: any = s.st;
    const live = st && ['running', 'waiting', 'queued'].includes(st.state);
    const a = s.add,
      up = (o: { ip?: string; name?: string; site?: string; pw?: string }) => this.setState({ add: { ...this.state.add, ...o }, addNote: '' });
    const scen =
      sc === 1
        ? ['One server: recovery from the last export', '#fff1d6', '#5c3b00']
        : sc === 2
          ? v.servers.some((x: any) => x.away)
            ? ['Two servers, and only one has the data now', '#fff1d6', '#5c3b00'] // 2.5f
            : ['Two servers: a quick restart on the other', '#e6f6ee', '#07452f']
          : sc === 3
            ? ['Three servers: a site can be lost', '#e6f6ee', '#07452f']
            : [v.servers.length + ' servers on your own PostgreSQL', '#e6f6ee', '#07452f'];
    const lagText = (x: any) => (x.lag ? (x.lag.bytes ? Math.round(x.lag.bytes / 1024) + ' KB behind' : 'Not behind') : x.role === 'replica' ? 'Not seen now' : '');
    // 2.5f: with two servers, the old primary after a failover: what it says now, then Bring it back
    const old = v.servers.find((x: any) => x.role === 'down'); // with two servers: nobody follows until it is back
    const roleOf = (x: any) =>
      x.back && (x.role === 'down' || x.back === 'aside')
        ? (HA_BACK as any)[x.back]
        : sc === 3 && x.role === 'replica'
          ? ['Patroni replica', '#e8f0fb', '#123a6b']
          : (HA_ROLE as any)[x.role] || [x.role, '#f1ecea', '#4a3633'];
    return {
      title: 'Deployment and recovery',
      subtitle: 'The servers of IT Factory, the address everyone uses, and what happens if one is lost. Maintenance admins only.',
      notReady: !!v.why,
      why: v.why,
      scenText: scen[0],
      scenBg: scen[1],
      scenFg: scen[2],
      vipAddress: (v.vip && (v.vip as any).address) || 'no moving address yet: sudo bash scripts/ha.sh vip ADDRESS',
      nodes: v.servers.map((x: any) => ({
        name: x.name,
        ip: x.ip || 'this server',
        site: x.site || '',
        role: roleOf(x)[0],
        border: x.role === 'primary' ? '#0f5c56' : x.role !== 'down' ? '#9cc9c3' : x.back === 'aside' ? '#b7791f' : '#9b1219',
        holds: v.holder ? x.name === v.holder : sc === 3 ? x.name === v.here && !!(v.vip && (v.vip as any).here) : x.role === 'primary' && !!(v.vip && (v.vip as any).address), // 2.5f: the one that answers there
      })),
      hasRun: !!st,
      runTitle: v.running
        ? v.running.title
        : st
          ? (
              {
                add: 'Add a server',
                'add-two': 'Add two servers',
                remove: 'Remove a server',
                primary: 'Make it the primary',
                rejoin: 'Bring a server back',
                drill: 'Failover drill',
                'key-install': "Install the servers' key",
                'check-key': "Check the servers' key",
                'to-external': 'Every server on your PostgreSQL',
              } as any
            )[st.op] || 'The last change'
          : '',
      runState: !st ? '' : live ? 'Running' : st.state === 'done' ? 'Done' : 'Failed',
      runBg: !st ? '' : live ? '#e8f0fb' : st.state === 'done' ? '#e6f6ee' : '#fde8e6',
      runFg: !st ? '' : live ? '#123a6b' : st.state === 'done' ? '#07452f' : '#7a0f15',
      runSteps: ((st && st.steps) || []).map((r: any, i: any) => ({
        label: r.label,
        mark: r.state === 'done' ? '✓' : r.state === 'failed' ? '✗' : String(i + 1),
        bg: r.state === 'done' ? '#1f7a4d' : r.state === 'failed' ? '#9b1219' : r.state === 'run' ? '#0f5c56' : '#e3eeec',
        fg: r.state ? '#ffffff' : '#10201f',
        said: r.state === 'done' ? ', done' : r.state === 'run' ? ', running' : r.state === 'failed' ? ', failed' : '',
      })),
      hasLines: !!(st && st.lines && st.lines.length),
      runLines: st && st.lines ? st.lines.slice(-6).join('\n') : '',
      runError: st && st.state === 'failed' ? st.error || 'It stopped.' : '',
      ways: [
        {
          title: '1. A new VM from the last export',
          now: sc === 1,
          border: sc === 1 ? '#0f5c56' : '#d5e4e2',
          text: 'One server. If it is lost: a new VM with this version or a newer one, then rebuild.sh restores the last export from Nutanix Objects.',
          cost: 'Data lost: back to the last export. Back in: about 30 minutes.',
          hasButton: false,
        },
        {
          title: '2. Two servers',
          now: sc === 2,
          border: sc === 2 ? '#0f5c56' : '#d5e4e2',
          text: 'A streaming replica on another site, its add-ons ready, in the moving address as backup. Failover: Make it the primary here, or one command on it.',
          cost: 'Data lost: seconds at most. Back in: about 2 minutes.',
          hasButton: sc === 1,
          button: 'Add one server',
          cant: busy || !v.key || !(v.vip && v.vip.address),
          go: () => this.setState({ dlg: 'add', add: { ip: '', name: 'itf-2', site: '', pw: '' }, fp: '', trusted: false, hk: null, readNote: '', addNote: '' }),
          note: sc === 1 && !v.key ? "Make the servers' key first, below." : '',
        },
        {
          title: '3. Three servers',
          now: sc === 3,
          border: sc === 3 ? '#0f5c56' : '#d5e4e2',
          text: 'Three full Docker VMs, PostgreSQL 18 with Patroni and etcd on each, synchronous. A site can be lost: the others go on, the tasks are taken over.',
          cost: 'Data lost: none. Back in: about 30 seconds, by itself.',
          hasButton: sc === 1,
          button: 'Add two servers',
          cant: busy || !v.key || !(v.vip && v.vip.address),
          go: () => this.setState({ dlg: 'two', two: HA_TWO(), twoPw: '', twoPw2: '', twoSame: true }),
          note:
            sc === 1 && !v.key
              ? "Make the servers' key first, below."
              : sc === 2
                ? 'From two servers: remove the replica first (Servers, Remove), then Add two servers. Its VM can be one of the two.'
                : '',
        },
      ],
      dlgAdd: s.dlg === 'add',
      dlgTwo: s.dlg === 'two',
      twoHosts: s.two.map((h, i) => ({
        title: (i === 0 ? 'The second server' : 'The third server') + (h.name ? ': ' + h.name : ''),
        idIp: 'ha2-ip-' + i,
        idName: 'ha2-name-' + i,
        idSite: 'ha2-site-' + i,
        ip: h.ip,
        name: h.name,
        site: h.site,
        onIp: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setTwo(i, { ip: e.target.value.trim().slice(0, 15), fp: '', trusted: false }),
        onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setTwo(i, { name: e.target.value.trim().toLowerCase().slice(0, 32) }),
        onSite: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setTwo(i, { site: e.target.value.slice(0, 60) }),
        read: () => this.ask('POST', '/api/ha/hostkey', { ip: h.ip }, (r: any) => this.setTwo(i, { hk: r.id, fp: '', trusted: false, readNote: 'Connecting to ' + h.ip + '…' })),
        cantRead: !h.ip || !!h.hk || !v.ready,
        readNote: h.readNote,
        hasFp: !!h.fp,
        fp: h.fp,
        fpBg: h.trusted ? '#e6f6ee' : '#fff1d6',
        notTrusted: !h.trusted,
        trusted: h.trusted,
        trust: () => this.setTwo(i, { trusted: true }),
      })),
      twoPw: s.twoPw,
      onTwoPw: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ twoPw: e.target.value.slice(0, 1000) }),
      twoSame: s.twoSame,
      onTwoSame: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ twoSame: e.target.checked, twoPw2: '' }),
      twoOther: !s.twoSame,
      twoPw2: s.twoPw2,
      onTwoPw2: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ twoPw2: e.target.value.slice(0, 1000) }),
      twoName1: s.two[0].name || 'the second server',
      twoName2: s.two[1].name || 'the third server',
      addTwo: () =>
        this.ask(
          'POST',
          '/api/ha/servers/two',
          { servers: s.two.map((h) => ({ ip: h.ip, name: h.name, site: h.site, fp: h.fp })), password: s.twoPw, password2: s.twoSame ? '' : s.twoPw2 },
          (r: any) => {
            this.setState({ dlg: null, job: r.id, st: null, twoPw: '', twoPw2: '', v: r });
            toast('Asked: the updater of this server adds ' + s.two[0].name + ' and ' + s.two[1].name + '. Follow it here or in Running tasks.');
          },
        ),
      cantTwo: !s.two.every((h) => h.trusted && h.name) || !s.twoPw || (!s.twoSame && !s.twoPw2) || busy,
      // 2.4b: the asks of the read-only servers, on top; the read-only servers, below the servers
      roAsks: <ReadonlyAsks key="ro-asks" ro={v.readonly} call={call} toast={toast} reload={() => this.load()} />,
      roServers: <ReadonlyServers key="ro-servers" ro={v.readonly} ha={v} call={call} toast={toast} reload={() => this.load()} readKey={(ip: string) => this.readKey(ip)} job={!!s.hk} />,
      dlgPrimary: s.dlg === 'primary',
      dlgRemove: s.dlg === 'remove',
      dlgName: s.name,
      closeDlg: () => this.setState({ dlg: null, add: { ...this.state.add, pw: '' }, twoPw: '', twoPw2: '' }),
      user: v.user,
      addIp: a.ip,
      onIp: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        up({ ip: e.target.value.trim().slice(0, 15) });
        this.setState({ fp: '', trusted: false });
      },
      addName: a.name,
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ name: e.target.value.trim().toLowerCase().slice(0, 32) }),
      addSite: a.site,
      onSite: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ site: e.target.value.slice(0, 60) }),
      addPw: a.pw,
      onPw: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ pw: e.target.value.slice(0, 1000) }),
      readKey: () => this.ask('POST', '/api/ha/hostkey', { ip: a.ip }, (r: any) => this.setState({ hk: r.id, fp: '', trusted: false, readNote: 'Connecting to ' + a.ip + '…' })),
      cantRead: !a.ip || !!s.hk || !v.ready,
      readNote: s.readNote,
      hasFp: !!s.fp,
      fp: s.fp,
      fpBg: s.trusted ? '#e6f6ee' : '#fff1d6',
      fpNotTrusted: !s.trusted,
      fpTrusted: s.trusted,
      trust: () => this.setState({ trusted: true }),
      addIt: () =>
        this.ask('POST', '/api/ha/servers', { ip: a.ip, name: a.name, site: a.site, fp: s.fp, password: a.pw }, (r: any) => {
          this.setState({ dlg: null, job: r.id, st: null, add: { ...this.state.add, pw: '' }, v: r });
          toast('Asked: the updater of this server adds ' + a.name + '. Follow it here or in Running tasks.');
        }),
      cantAdd: !s.trusted || !a.pw || !a.name || busy,
      addNote: s.addNote,
      dlgBack: s.dlg === 'back',
      cantBack: busy,
      doBack: () => this.ask('POST', `/api/ha/servers/${s.name}/rejoin`, undefined, (r: any) => this.setState({ dlg: null, job: r.id, st: null, v: r })),
      doPrimary: () => this.ask('POST', `/api/ha/servers/${s.name}/primary`, undefined, (r: any) => this.setState({ dlg: null, job: r.id, st: null, v: r })),
      rmTyped: s.rm,
      onRm: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ rm: e.target.value }),
      cantRemove: s.rm.trim() !== s.name || busy,
      doRemove: () => this.ask('POST', `/api/ha/servers/${s.name}/remove`, { confirm: s.rm.trim() }, (r: any) => this.setState({ dlg: null, job: r.id, st: null, v: r, rm: '' })),
      rows: v.servers.map((x: any) => {
        const r = roleOf(x);
        return {
          name: x.name,
          ip: x.ip || '',
          site: x.site || '',
          role: r[0],
          bg: r[1],
          fg: r[2],
          lag: lagText(x),
          busy,
          canPrimary: sc === 3 ? x.role === 'sync' : x.role === 'replica',
          primaryLabel: 'Make ' + x.name + ' the primary',
          primary: () => this.setState({ dlg: 'primary', name: x.name }),
          canBack: sc === 2 && !!x.away,
          backLabel: 'Bring ' + x.name + ' back',
          back: () => this.setState({ dlg: 'back', name: x.name }),
          canRemove: !x.alone && x.role !== 'primary' && !(sc === 4 && x.name === v.here), // 2.5e: also one that did not finish joining
          removeLabel: 'Remove ' + x.name,
          remove: () => this.setState({ dlg: 'remove', name: x.name, rm: '' }),
        };
      }),
      hasKey: !!v.key,
      keyState: v.newKey ? 'A new key is being installed' : v.key ? 'Made' : 'Not made yet',
      keyBg: v.key && !v.newKey ? '#e6f6ee' : '#fff1d6',
      keyFg: v.key && !v.newKey ? '#07452f' : '#5c3b00',
      keyFp: v.key ? v.key.fp : '',
      keyMade: v.key
        ? (v.key.at ? new Date(v.key.at).toLocaleString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '') + (v.key.by ? ', by ' + v.key.by : '')
        : '',
      keyPub: v.key ? v.key.pub : '',
      makeKeyText: v.key ? 'Make a new key' : "Make the servers' key",
      cantKey: busy || v.newKey,
      makeKey: () =>
        this.ask('POST', '/api/ha/key', undefined, (r: any) =>
          this.setState({
            job: r.id,
            st: null,
            v: r,
            keyNote: v.key ? 'A new key is made: it goes on every server, is checked there, then the old one is removed.' : 'Made: the updater puts it on this server, root only.',
          }),
        ),
      cantCheck: !!s.checkJob || !v.ready,
      checkKey: () => this.ask('POST', '/api/ha/check-key', undefined, (r: any) => this.setState({ checkJob: r.id, keyNote: 'Checking each server…' })),
      showText: s.shown ? 'Hide the private key' : 'Show the private key',
      showKey: () => (s.shown ? this.setState({ shown: '' }) : this.ask('POST', '/api/ha/key/show', undefined, (r: any) => this.setState({ shown: r.private }))),
      shown: s.shown,
      keyNote: s.keyNote,
      lostTitle: 'If ' + pri.name + ' is lost today',
      lostText:
        sc === 1
          ? 'Make a VM like it (Rocky Linux 10, 4 vCPU, 16 GB, a second disk for /data) with the same address' + (pri.ip ? ' ' + pri.ip : '') + ', then on it:'
          : sc === 2 && old
            ? 'No other server follows now: bring ' +
              old.name +
              ' back first. If ' +
              pri.name +
              ' is lost before that, give the work back to ' +
              old.name +
              ', with its own data, the one of before the failover. On it:'
            : sc === 2
              ? 'Make the other server the primary: here (Make it the primary), or on it:'
              : sc === 3
                ? 'Nothing to do: Patroni promotes the next one within 30 seconds, Keepalived moves the address, and the tasks of the lost server are taken over. Then remove it here, and add one on another site.'
                : 'Nothing to do here: IT Factory goes on on the other servers, Keepalived moves the address, and the tasks of the lost server are taken over. Your PostgreSQL has its own protection (its replicas, its backups). Then remove the lost server here.',
      lostCmd:
        sc === 1
          ? 'sudo dnf -y install git\nsudo git clone ' + (v.origin || 'git@gitlab.myhomelab.local:jerem/it-factory.git') + ' /opt/it-factory\ncd /opt/it-factory\nsudo bash scripts/rebuild.sh'
          : sc === 2 && old
            ? 'cd /opt/it-factory\nsudo docker compose exec app python -m itfactory take-work'
            : sc === 2
              ? 'cd /opt/it-factory\nsudo bash scripts/standby.sh failover'
              : '',
      lostAfter:
        sc === 1
          ? 'rebuild.sh installs Docker on the second disk if it is not there, asks for the master key, the bucket in Objects and the export password, restores the last export and takes the moving address. Then turn the add-ons back on in Maintenance, Add-ons.'
          : sc === 2 && old
            ? 'Only when ' + pri.name + ' is lost for good: what was changed there since the failover is not on ' + old.name + '.'
            : sc === 2
              ? 'It checks first that its IT Factory can open the database (the same version), then promotes it; the moving address follows.'
              : '',
      drillView: (
        <DrillCard
          key="drill"
          v={v}
          busy={busy}
          start={(confirm: any, after: any) =>
            this.ask('POST', '/api/ha/drill', { confirm }, (r: any) => {
              this.setState({ v: r, job: r.id, st: null });
              after();
            })
          }
        />
      ),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Deployment['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Deployment" banner v={v as any}>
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
          <div className="min-0">{v.roAsks}</div>
          <section aria-label="Today" className="col gap-12" style={{ padding: '22px', border: '1px solid #d5e4e2', borderRadius: '16px', background: '#ffffff' }}>
            <div className="row wrap middle between gap-10">
              <h2 className="m-0" style={{ fontSize: '22px' }}>
                Today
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
                  background: v.scenBg,
                  color: v.scenFg,
                }}
              >
                {v.scenText}
              </span>
            </div>
            <div className="col middle gap-8" style={{ textAlign: 'center' }}>
              <div style={{ padding: '12px 18px', borderRadius: '14px', background: '#e3f1ef', border: '1px solid #9cc9c3' }}>
                <b className="mono">{v.vipAddress}</b>
                <div className="fs-14" style={{ color: '#4f6563' }}>
                  the moving address, for people and for the syslog of every Prism Central
                </div>
              </div>
              <span aria-hidden="true" className="fs-14" style={{ color: '#4f6563' }}>
                ↓ held by one server at a time
              </span>
              <div className="row wrap centered gap-12">
                {v.nodes?.map((n: any, i: any) => (
                  <div
                    key={i}
                    style={{
                      minWidth: '180px',
                      padding: '12px 16px',
                      borderRadius: '14px',
                      border: `2px solid ${n?.border ?? ''}`,
                      background: '#ffffff',
                      textAlign: 'left',
                    }}
                  >
                    <b>{n?.name}</b>
                    {n?.holds ? (
                      <>
                        {' '}
                        <span className="inline-row middle fs-14 w-600" style={{ minHeight: '26px', padding: '0 10px', borderRadius: '999px', background: '#e3f1ef', color: '#0f3d3b' }}>
                          holds the address
                        </span>
                      </>
                    ) : null}
                    <div className="fs-14 mono">{n?.ip}</div>
                    <div className="fs-14" style={{ color: '#4f6563' }}>
                      {n?.site}
                    </div>
                    <div className="fs-14">{n?.role}</div>
                  </div>
                ))}
              </div>
            </div>
          </section>
          {v.hasRun ? (
            <section aria-label="Running now" className="col gap-12" style={{ padding: '22px', border: '1px solid #d5e4e2', borderRadius: '16px', background: '#ffffff', borderColor: '#9cc9c3' }}>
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
                {v.runSteps?.map((r: any, i: any) => (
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
              {v.runError ? (
                <p role="alert" className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                  {v.runError}
                </p>
              ) : null}
              {v.runError ? (
                <p className="m-0 fs-14">
                  <a href="#Logs" className="w-600" style={{ color: '#0f5c56' }}>
                    Make a zip of the logs
                  </a>
                  {' to see what happened, or to give to whoever helps you.'}
                </p>
              ) : null}
            </section>
          ) : null}
          <h2 style={{ margin: '6px 0 0', fontSize: '22px' }}>The three ways</h2>
          <div className="row wrap gap-14">
            {v.ways?.map((w, i) => (
              <section
                key={i}
                aria-label={w?.title}
                style={{
                  flex: '1 1 260px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '12px',
                  padding: '22px',
                  borderRadius: '16px',
                  background: '#ffffff',
                  border: `2px solid ${w?.border ?? ''}`,
                }}
              >
                <div className="row wrap middle gap-8">
                  <h3 className="m-0" style={{ fontSize: '18px' }}>
                    {w?.title}
                  </h3>
                  {w?.now ? (
                    <span className="inline-row middle fs-14 w-600" style={{ minHeight: '26px', padding: '0 10px', borderRadius: '999px', background: '#e3f1ef', color: '#0f3d3b' }}>
                      Today
                    </span>
                  ) : null}
                </div>
                <p className="m-0">{w?.text}</p>
                <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
                  {w?.cost}
                </p>
                {w?.hasButton ? (
                  <div>
                    <button
                      type="button"
                      onClick={w?.go}
                      disabled={w?.cant}
                      className="w-600"
                      style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#0f5c56', color: '#ffffff' }}
                    >
                      {w?.button}
                    </button>
                  </div>
                ) : null}
                {w?.note ? (
                  <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
                    {w?.note}
                  </p>
                ) : null}
              </section>
            ))}
          </div>
          {v.dlgAdd ? (
            <section aria-label="Add one server" className="col gap-12" style={{ padding: '22px', borderRadius: '16px', background: '#ffffff', border: '2px solid #0f5c56' }}>
              <div className="row middle between gap-10">
                <h2 className="m-0" style={{ fontSize: '22px' }}>
                  Add one server
                </h2>
                <button
                  type="button"
                  onClick={v.closeDlg}
                  aria-label="Close"
                  className="w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #cfe0de', background: '#ffffff', color: '#10201f' }}
                >
                  ×
                </button>
              </div>
              <p className="m-0">
                {
                  'A streaming replica of the database, its add-ons ready, and the moving address as backup. IT Factory keeps running. The new server: Rocky Linux 10, 4 vCPU, 16 GB, a second disk for /data, in the subnet of the moving address, with the account '
                }
                <b>{v.user}</b>
                {' (sudo, password sign-in on).'}
              </p>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="ha-ip" className="w-500">
                    Address
                  </label>
                  <input
                    id="ha-ip"
                    type="text"
                    autoComplete="off"
                    value={v.addIp}
                    onChange={v.onIp}
                    className="border-box same-font"
                    style={{
                      width: '100%',
                      minHeight: '46px',
                      padding: '0 14px',
                      color: '#10201f',
                      background: '#ffffff',
                      border: '1px solid #7c9a97',
                      borderRadius: '12px',
                    }}
                  />
                  <span className="fs-14" style={{ color: '#4f6563' }}>
                    Its IPv4 address.
                  </span>
                </div>
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="ha-name" className="w-500">
                    Name
                  </label>
                  <input
                    id="ha-name"
                    type="text"
                    autoComplete="off"
                    value={v.addName}
                    onChange={v.onName}
                    className="border-box same-font"
                    style={{
                      width: '100%',
                      minHeight: '46px',
                      padding: '0 14px',
                      color: '#10201f',
                      background: '#ffffff',
                      border: '1px solid #7c9a97',
                      borderRadius: '12px',
                    }}
                  />
                  <span className="fs-14" style={{ color: '#4f6563' }}>
                    Small letters, digits and dashes.
                  </span>
                </div>
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="ha-site" className="w-500">
                    Site
                  </label>
                  <input
                    id="ha-site"
                    type="text"
                    autoComplete="off"
                    value={v.addSite}
                    onChange={v.onSite}
                    className="border-box same-font"
                    style={{
                      width: '100%',
                      minHeight: '46px',
                      padding: '0 14px',
                      color: '#10201f',
                      background: '#ffffff',
                      border: '1px solid #7c9a97',
                      borderRadius: '12px',
                    }}
                  />
                  <span className="fs-14" style={{ color: '#4f6563' }}>
                    Such as Lyon DC2.
                  </span>
                </div>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="ha-pw" className="w-500">
                    {'Password of the account '}
                    {v.user}
                  </label>
                  <input
                    id="ha-pw"
                    type="password"
                    autoComplete="off"
                    value={v.addPw}
                    onChange={v.onPw}
                    className="border-box same-font"
                    style={{
                      width: '100%',
                      minHeight: '46px',
                      padding: '0 14px',
                      color: '#10201f',
                      background: '#ffffff',
                      border: '1px solid #7c9a97',
                      borderRadius: '12px',
                    }}
                  />
                  <span className="fs-14" style={{ color: '#4f6563' }}>
                    Typed once, never kept: it adds the servers' key, then password sign-in is turned off.
                  </span>
                </div>
              </div>
              <div className="row wrap middle gap-10">
                <button
                  type="button"
                  onClick={v.readKey}
                  disabled={v.cantRead}
                  className="w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #cfe0de', background: '#ffffff', color: '#10201f' }}
                >
                  Connect and read its host key
                </button>
                <span role="status" className="fs-14" style={{ color: '#4f6563' }}>
                  {v.readNote}
                </span>
              </div>
              {v.hasFp ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', padding: '14px 16px', borderRadius: '12px', background: v.fpBg }}>
                  <span>
                    {'Host key of '}
                    <b className="mono">{v.addIp}</b>
                    {': '}
                    <b className="mono break">{v.fp}</b>
                  </span>
                  <span className="fs-14">
                    {'Compare it on the console of the VM: '}
                    <span className="mono">ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub</span>
                  </span>
                  {v.fpNotTrusted ? (
                    <div>
                      <button
                        type="button"
                        onClick={v.trust}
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
                        It is the same: trust it
                      </button>
                    </div>
                  ) : null}
                  {v.fpTrusted ? (
                    <span className="w-600" style={{ color: '#07452f' }}>
                      Trusted.
                    </span>
                  ) : null}
                </div>
              ) : null}
              <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
                {"What happens to the password: the updater of this server uses it once to add the servers' key and a sudo rule for IT Factory's own script, then checks the key. Only then "}
                <span className="mono">PasswordAuthentication no</span>
                {' goes in /etc/ssh/sshd_config.d/00-it-factory.conf, after '}
                <span className="mono">sshd -t</span>. If the key fails, nothing is turned off. The console of the VM still takes the password.
              </p>
              <div className="row wrap middle gap-12">
                <button
                  type="button"
                  onClick={v.addIt}
                  disabled={v.cantAdd}
                  className="w-600"
                  style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#0f5c56', color: '#ffffff' }}
                >
                  Add the server
                </button>
                <span role="status" className="fs-14" style={{ color: '#4f6563' }}>
                  {v.addNote}
                </span>
              </div>
            </section>
          ) : null}
          {v.dlgTwo ? (
            <section aria-label="Add two servers" className="col gap-12" style={{ padding: '22px', borderRadius: '16px', background: '#ffffff', border: '2px solid #0f5c56' }}>
              <div className="row middle between gap-10">
                <h2 className="m-0" style={{ fontSize: '22px' }}>
                  Add two servers
                </h2>
                <button
                  type="button"
                  onClick={v.closeDlg}
                  aria-label="Close"
                  className="w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #cfe0de', background: '#ffffff', color: '#10201f' }}
                >
                  ×
                </button>
              </div>
              <p className="m-0">
                {
                  'Three full Docker VMs, each with IT Factory, PostgreSQL 18 under Patroni and a member of etcd, the changes copied synchronously. The database moves into Patroni during a short stop (a few minutes; everyone signs in again). Each new server: Rocky Linux 10, 4 vCPU, 16 GB, a second disk for /data, in the subnet of the moving address, with the account '
                }
                <b>{v.user}</b>
                {' (sudo, password sign-in on).'}
              </p>
              {v.twoHosts?.map((h, i) => (
                <div key={i} className="col gap-10" style={{ padding: '16px', border: '1px solid #d5e4e2', borderRadius: '14px' }}>
                  <h3 className="m-0" style={{ fontSize: '18px' }}>
                    {h?.title}
                  </h3>
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                      <label htmlFor={h?.idIp} className="w-500">
                        Address
                      </label>
                      <input
                        id={h?.idIp}
                        type="text"
                        autoComplete="off"
                        value={h?.ip}
                        onChange={h?.onIp}
                        className="border-box same-font"
                        style={{
                          width: '100%',
                          minHeight: '46px',
                          padding: '0 14px',
                          color: '#10201f',
                          background: '#ffffff',
                          border: '1px solid #7c9a97',
                          borderRadius: '12px',
                        }}
                      />
                      <span className="fs-14" style={{ color: '#4f6563' }}>
                        Its IPv4 address.
                      </span>
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                      <label htmlFor={h?.idName} className="w-500">
                        Name
                      </label>
                      <input
                        id={h?.idName}
                        type="text"
                        autoComplete="off"
                        value={h?.name}
                        onChange={h?.onName}
                        className="border-box same-font"
                        style={{
                          width: '100%',
                          minHeight: '46px',
                          padding: '0 14px',
                          color: '#10201f',
                          background: '#ffffff',
                          border: '1px solid #7c9a97',
                          borderRadius: '12px',
                        }}
                      />
                      <span className="fs-14" style={{ color: '#4f6563' }}>
                        Small letters, digits and dashes.
                      </span>
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                      <label htmlFor={h?.idSite} className="w-500">
                        Site
                      </label>
                      <input
                        id={h?.idSite}
                        type="text"
                        autoComplete="off"
                        value={h?.site}
                        onChange={h?.onSite}
                        className="border-box same-font"
                        style={{
                          width: '100%',
                          minHeight: '46px',
                          padding: '0 14px',
                          color: '#10201f',
                          background: '#ffffff',
                          border: '1px solid #7c9a97',
                          borderRadius: '12px',
                        }}
                      />
                      <span className="fs-14" style={{ color: '#4f6563' }}>
                        Another site than the others, if you have one.
                      </span>
                    </div>
                  </div>
                  <div className="row wrap middle gap-10">
                    <button
                      type="button"
                      onClick={h?.read}
                      disabled={h?.cantRead}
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
                      Connect and read its host key
                    </button>
                    <span role="status" className="fs-14" style={{ color: '#4f6563' }}>
                      {h?.readNote}
                    </span>
                  </div>
                  {h?.hasFp ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', padding: '14px 16px', borderRadius: '12px', background: h?.fpBg }}>
                      <span>
                        {'Host key of '}
                        <b className="mono">{h?.ip}</b>
                        {': '}
                        <b className="mono break">{h?.fp}</b>
                      </span>
                      <span className="fs-14">
                        {'Compare it on the console of the VM: '}
                        <span className="mono">ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub</span>
                      </span>
                      {h?.notTrusted ? (
                        <div>
                          <button
                            type="button"
                            onClick={h?.trust}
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
                            It is the same: trust it
                          </button>
                        </div>
                      ) : null}
                      {h?.trusted ? (
                        <span className="w-600" style={{ color: '#07452f' }}>
                          Trusted.
                        </span>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              ))}
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="ha2-pw" className="w-500">
                    {'Password of the account '}
                    {v.user}
                  </label>
                  <input
                    id="ha2-pw"
                    type="password"
                    autoComplete="off"
                    value={v.twoPw}
                    onChange={v.onTwoPw}
                    className="border-box same-font"
                    style={{
                      width: '100%',
                      minHeight: '46px',
                      padding: '0 14px',
                      color: '#10201f',
                      background: '#ffffff',
                      border: '1px solid #7c9a97',
                      borderRadius: '12px',
                    }}
                  />
                </div>
                {v.twoOther ? (
                  <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                    <label htmlFor="ha2-pw2" className="w-500">
                      {'Password of '}
                      {v.user}
                      {' on '}
                      {v.twoName2}
                    </label>
                    <input
                      id="ha2-pw2"
                      type="password"
                      autoComplete="off"
                      value={v.twoPw2}
                      onChange={v.onTwoPw2}
                      className="border-box same-font"
                      style={{
                        width: '100%',
                        minHeight: '46px',
                        padding: '0 14px',
                        color: '#10201f',
                        background: '#ffffff',
                        border: '1px solid #7c9a97',
                        borderRadius: '12px',
                      }}
                    />
                  </div>
                ) : null}
              </div>
              <label className="row middle gap-10">
                <input type="checkbox" checked={v.twoSame} onChange={v.onTwoSame} className="m-0" style={{ width: '20px', height: '20px', accentColor: '#0f5c56' }} />
                The same password on both servers
              </label>
              <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
                {'Failover order: '}
                {v.twoName1}
                {' takes over before '}
                {v.twoName2}
                {
                  ". The servers reach each other on 2379, 2380 (etcd), 5432 (PostgreSQL) and 8008 (Patroni), opened in firewalld for the three only, over TLS with IT Factory's own certificates. What happens to the passwords: the updater of this server uses each once to add the servers' key and a sudo rule for IT Factory's own script, then checks the key. Only then "
                }
                <span className="mono">PasswordAuthentication no</span>
                {' goes in /etc/ssh/sshd_config.d/00-it-factory.conf, after '}
                <span className="mono">sshd -t</span>. If something fails before the move, IT Factory goes on here as before.
              </p>
              <div className="row wrap middle gap-12">
                <button
                  type="button"
                  onClick={v.addTwo}
                  disabled={v.cantTwo}
                  className="w-600"
                  style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#0f5c56', color: '#ffffff' }}
                >
                  Add the two servers
                </button>
                <button
                  type="button"
                  onClick={v.closeDlg}
                  className="w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #cfe0de', background: '#ffffff', color: '#10201f' }}
                >
                  Cancel
                </button>
              </div>
            </section>
          ) : null}
          {v.dlgPrimary ? (
            <section aria-label="Make it the primary" className="col gap-12" style={{ padding: '22px', borderRadius: '16px', background: '#ffffff', border: '2px solid #0f5c56' }}>
              <h2 className="m-0" style={{ fontSize: '22px' }}>
                {'Make '}
                {v.dlgName}
                {' the primary'}
              </h2>
              <p className="m-0">
                {'A planned switchover: IT Factory stops taking changes here, '}
                {v.dlgName}
                {' gets every change and is promoted, the moving address follows, then this server follows it as its replica. IT Factory does not answer for about 15 seconds; people stay signed in.'}
              </p>
              <ol className="m-0" style={{ paddingLeft: '22px' }}>
                <li>
                  {'Checks that '}
                  {v.dlgName}
                  {' runs the same version and is not behind'}
                </li>
                <li>Stops IT Factory here, waits for the last change</li>
                <li>
                  {'Promotes '}
                  {v.dlgName}; the moving address follows
                </li>
                <li>Copies the database back here, as its replica</li>
              </ol>
              <div className="row wrap gap-12">
                <button
                  type="button"
                  onClick={v.doPrimary}
                  className="w-600"
                  style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#0f5c56', color: '#ffffff' }}
                >
                  Make it the primary
                </button>
                <button
                  type="button"
                  onClick={v.closeDlg}
                  className="w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #cfe0de', background: '#ffffff', color: '#10201f' }}
                >
                  Cancel
                </button>
              </div>
            </section>
          ) : null}
          {v.dlgBack ? (
            <section aria-label="Bring it back" className="col gap-12" style={{ padding: '22px', borderRadius: '16px', background: '#ffffff', border: '2px solid #0f5c56' }}>
              <h2 className="m-0" style={{ fontSize: '22px' }}>
                {'Bring '}
                {v.dlgName}
                {' back'}
              </h2>
              <p className="m-0">
                {v.dlgName}
                {' follows this server from now on, as its replica. What was changed on '}
                {v.dlgName}
                {
                  ' and never reached this server does not come back by itself: its database of before is kept in a file there. IT Factory here starts again once: it does not answer for about half a minute.'
                }
              </p>
              <ol className="m-0" style={{ paddingLeft: '22px' }}>
                <li>
                  {'Checks that '}
                  {v.dlgName}
                  {' answers, and gives it this version'}
                </li>
                <li>
                  {'Stops IT Factory on '}
                  {v.dlgName}, and keeps its database in /opt/it-factory/backups
                </li>
                <li>Copies the database of this server to it</li>
                <li>
                  {v.dlgName}
                  {' waits behind this server for the moving address'}
                </li>
              </ol>
              <div className="row wrap gap-12">
                <button
                  type="button"
                  onClick={v.doBack}
                  disabled={v.cantBack}
                  className="w-600"
                  style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#0f5c56', color: '#ffffff' }}
                >
                  Bring it back
                </button>
                <button
                  type="button"
                  onClick={v.closeDlg}
                  className="w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #cfe0de', background: '#ffffff', color: '#10201f' }}
                >
                  Cancel
                </button>
              </div>
            </section>
          ) : null}
          {v.dlgRemove ? (
            <section aria-label="Remove a server" className="col gap-12" style={{ padding: '22px', borderRadius: '16px', background: '#ffffff', border: '2px solid #9b1219' }}>
              <h2 className="m-0" style={{ fontSize: '22px' }}>
                {'Remove '}
                {v.dlgName}
              </h2>
              <p className="m-0">It leaves the replication and the moving address; its containers stop and its files are kept. The servers' key is taken off it last. The VM itself is not deleted.</p>
              <div style={{ maxWidth: '360px' }}>
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="ha-confirm" className="w-500">
                    {'Type '}
                    {v.dlgName}
                    {' to confirm'}
                  </label>
                  <input
                    id="ha-confirm"
                    type="text"
                    autoComplete="off"
                    value={v.rmTyped}
                    onChange={v.onRm}
                    className="border-box same-font"
                    style={{
                      width: '100%',
                      minHeight: '46px',
                      padding: '0 14px',
                      color: '#10201f',
                      background: '#ffffff',
                      border: '1px solid #7c9a97',
                      borderRadius: '12px',
                    }}
                  />
                </div>
              </div>
              <div className="row wrap gap-12">
                <button
                  type="button"
                  onClick={v.doRemove}
                  disabled={v.cantRemove}
                  className="w-600"
                  style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#9b1219', color: '#ffffff' }}
                >
                  Remove it
                </button>
                <button
                  type="button"
                  onClick={v.closeDlg}
                  className="w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #cfe0de', background: '#ffffff', color: '#10201f' }}
                >
                  Cancel
                </button>
              </div>
            </section>
          ) : null}
          <h2 style={{ margin: '6px 0 0', fontSize: '22px' }}>Servers</h2>
          <div className="scroll-x" style={{ position: 'relative', border: '1px solid #d5e4e2', borderRadius: '16px' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '720px' }}>
              <thead>
                <tr className="left" style={{ background: '#f1f7f6' }}>
                  <th style={{ padding: '12px 14px' }}>Server</th>
                  <th style={{ padding: '12px 14px' }}>Address</th>
                  <th style={{ padding: '12px 14px' }}>Site</th>
                  <th style={{ padding: '12px 14px' }}>Role</th>
                  <th style={{ padding: '12px 14px' }}>Behind</th>
                  <th style={{ padding: '12px 14px' }}>
                    <span className="sr">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {v.rows?.map((x: any, i: any) => (
                  <tr key={i} style={{ borderTop: '1px solid #e3eeec' }}>
                    <td style={{ padding: '12px 14px' }}>
                      <b>{x?.name}</b>
                    </td>
                    <td className="mono" style={{ padding: '12px 14px' }}>
                      {x?.ip}
                    </td>
                    <td style={{ padding: '12px 14px' }}>{x?.site}</td>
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
                        {x?.role}
                      </span>
                    </td>
                    <td style={{ padding: '12px 14px' }}>{x?.lag}</td>
                    <td style={{ padding: '12px 14px' }}>
                      <div className="row wrap gap-8" style={{ justifyContent: 'flex-end' }}>
                        {x?.canBack ? (
                          <button
                            type="button"
                            onClick={x?.back}
                            disabled={x?.busy}
                            aria-label={x?.backLabel}
                            className="w-600"
                            style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '0', background: '#0f5c56', color: '#ffffff' }}
                          >
                            Bring it back
                          </button>
                        ) : null}
                        {x?.canPrimary ? (
                          <button
                            type="button"
                            onClick={x?.primary}
                            disabled={x?.busy}
                            aria-label={x?.primaryLabel}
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
                            Make it the primary
                          </button>
                        ) : null}
                        {x?.canRemove ? (
                          <button
                            type="button"
                            onClick={x?.remove}
                            disabled={x?.busy}
                            aria-label={x?.removeLabel}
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
                            Remove
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="min-0">{v.roServers}</div>
          <div className="row wrap gap-14 top">
            <section aria-label="The servers' SSH key" className="col gap-12" style={{ flex: '1 1 420px', padding: '22px', border: '1px solid #d5e4e2', borderRadius: '16px', background: '#ffffff' }}>
              <div className="row wrap middle between gap-10">
                <h2 className="m-0" style={{ fontSize: '20px' }}>
                  The servers' SSH key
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
                    background: v.keyBg,
                    color: v.keyFg,
                  }}
                >
                  {v.keyState}
                </span>
              </div>
              <p className="m-0">
                IT Factory reaches its own servers with this key: through sudo, for its own script only. The private key is sealed in the database (maintenance admins may show it) and root-only on
                each server.
              </p>
              {v.hasKey ? (
                <>
                  <dl className="m-0" style={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '6px 14px' }}>
                    <dt style={{ color: '#4f6563' }}>Name</dt>
                    <dd className="m-0 mono">it-factory-servers (ed25519)</dd>
                    <dt style={{ color: '#4f6563' }}>Fingerprint</dt>
                    <dd className="m-0 mono break">{v.keyFp}</dd>
                    <dt style={{ color: '#4f6563' }}>Made</dt>
                    <dd className="m-0">{v.keyMade}</dd>
                  </dl>
                  <pre className="m-0 mono fs-14 break" style={{ padding: '12px 14px', borderRadius: '12px', background: '#0f1f1e', color: '#e6f2f1', whiteSpace: 'pre-wrap' }}>
                    {v.keyPub}
                  </pre>
                </>
              ) : null}
              <div className="row wrap gap-10">
                <button
                  type="button"
                  onClick={v.makeKey}
                  disabled={v.cantKey}
                  className="w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #cfe0de', background: '#ffffff', color: '#10201f' }}
                >
                  {v.makeKeyText}
                </button>
                {v.hasKey ? (
                  <>
                    <button
                      type="button"
                      onClick={v.checkKey}
                      disabled={v.cantCheck}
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
                      Check every server
                    </button>
                    <button
                      type="button"
                      onClick={v.showKey}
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
                      {v.showText}
                    </button>
                  </>
                ) : null}
              </div>
              {v.shown ? (
                <>
                  <pre
                    aria-label="The private servers' key"
                    className="m-0 mono fs-14 break"
                    style={{ padding: '12px 14px', borderRadius: '12px', background: '#0f1f1e', color: '#e6f2f1', whiteSpace: 'pre-wrap' }}
                  >
                    {v.shown}
                  </pre>
                  <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
                    Written in Activity. Keep it where the master key is kept.
                  </p>
                </>
              ) : null}
              {v.keyNote ? (
                <p role="status" className="m-0 fs-14">
                  {v.keyNote}
                </p>
              ) : null}
            </section>
            <section
              aria-label="If the primary is lost today"
              className="col gap-12"
              style={{ flex: '1 1 420px', padding: '22px', border: '1px solid #d5e4e2', borderRadius: '16px', background: '#ffffff' }}
            >
              <h2 className="m-0" style={{ fontSize: '20px' }}>
                {v.lostTitle}
              </h2>
              <p className="m-0">{v.lostText}</p>
              {v.lostCmd ? (
                <pre className="m-0 mono fs-14 break" style={{ padding: '12px 14px', borderRadius: '12px', background: '#0f1f1e', color: '#e6f2f1', whiteSpace: 'pre-wrap' }}>
                  {v.lostCmd}
                </pre>
              ) : null}
              {v.lostAfter ? (
                <p className="m-0 fs-14" style={{ color: '#4f6563' }}>
                  {v.lostAfter}
                </p>
              ) : null}
            </section>{' '}
            {v.drillView}{' '}
          </div>
        </div>
      </div>
    </Shell>
  );
}
