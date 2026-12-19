import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call } from '../core/api';
import { copyText, download, saveFrom } from '../core/browser';
import { agoText } from '../core/dates';
import { Base } from '../core/page';
import { S, toast } from '../core/state';
import type { Monitor, MonitorServers, MonitorSyslog } from '../core/answers';

export interface MonitoringState {
  d: null | Monitor;
  period: string;
  sy: any;
  test: null | { t: string; bg: string; fg: string };
  note: string;
  show: string;
  sure: string;
  busy: boolean;
  sv: null | MonitorServers;
}

// ---------- logs and monitoring
export const FACS = ['local0', 'local1', 'local2', 'local3', 'local4', 'local5', 'local6', 'local7', 'auth', 'authpriv', 'daemon', 'user'];

export const FAC_N = {
  user: 1,
  daemon: 3,
  auth: 4,
  authpriv: 10,
  local0: 16,
  local1: 17,
  local2: 18,
  local3: 19,
  local4: 20,
  local5: 21,
  local6: 22,
  local7: 23,
};

export const PROTOS = [
  ['tls', 'TLS (encrypted)', '6514'],
  ['tcp', 'TCP', '514'],
  ['udp', 'UDP', '514'],
];

export const PROTO_HELP = {
  tls: 'Encrypted. The server certificate is checked against the public CAs and the CAs that ' + 'IT Factory trusts (Certificates).',
  tcp: 'Not encrypted. No line is lost when the server is slow.',
  udp: 'Not encrypted, and lines can be lost. Only for an old server that knows nothing else.',
};

export const inside = (x: any) => /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|127\.|localhost$)/i.test(x) || /\.(local|lan|internal|home\.arpa)$/i.test(x);

export const okHost = (x: any) => /^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$/i.test(x) || /^\d{1,3}(\.\d{1,3}){3}$/.test(x);

export const isoLocal = (d: Date) => {
  const o = -d.getTimezoneOffset(),
    p = (n: number, w = 2) => String(Math.abs(n)).padStart(w, '0');
  return (
    d.getFullYear() +
    '-' +
    p(d.getMonth() + 1) +
    '-' +
    p(d.getDate()) +
    'T' +
    p(d.getHours()) +
    ':' +
    p(d.getMinutes()) +
    ':' +
    p(d.getSeconds()) +
    '.' +
    p(d.getMilliseconds(), 3) +
    (o >= 0 ? '+' : '-') +
    p(Math.floor(Math.abs(o) / 60)) +
    ':' +
    p(Math.abs(o) % 60)
  );
};

export const syForm = (y: MonitorSyslog) => ({
  on: !!y.on,
  host: y.host || '',
  port: String(y.port || 6514),
  proto: y.proto || 'tls',
  fac: y.fac || 'local0',
  what: y.what || 'all',
  cc: !!y.cc,
  cert: y.cert || '',
  key: '',
  keyName: y.cc && y.hasKey ? 'kept' : '',
  certName: y.cert ? 'kept' : '',
});

// 2.3: the numbers of Logs and monitoring, Servers and Jobs
export const gb = (n: any) => (n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : Math.round((n || 0) / 1e6) + ' MB');

export const num1 = (n: number) => (n == null ? '–' : n >= 100 ? String(Math.round(n)) : String(Math.round(n * 10) / 10));

export function spark(vals: any) {
  const v = vals.length ? vals : [0],
    top = Math.max(1e-9, ...v);
  return v.map((x: any, i: number) => (v.length > 1 ? (i / (v.length - 1)) * 120 : 60).toFixed(1) + ',' + (31 - (x / top) * 29).toFixed(1)).join(' ');
}

export function serverView(v: any) {
  const h = v.hour || [],
    m = v.mem || {},
    disks = Object.entries(v.disks || {}),
    iops = disks.reduce((a, [, d]) => a + (d as any).rio + (d as any).wio, 0),
    mbs = disks.reduce((a, [, d]) => a + (d as any).rmb + (d as any).wmb, 0);
  const chart = (label: string, now: string, vals: any, sub: string, unit?: any) => ({ label, now, pts: spark(vals), sub, aria: label + ', last hour, now ' + now + (unit ? ' ' + unit : '') });
  return {
    name: v.name,
    state: v.fresh ? 'Reporting, ' + agoText(v.at) : 'Not reporting since ' + agoText(v.at),
    bg: v.fresh ? '#e6f6ee' : '#fde8e6',
    fg: v.fresh ? '#07452f' : '#7a0f15',
    charts: [
      chart(
        'CPU of the host',
        v.cpu == null ? '–' : num1(v.cpu) + ' %',
        h.map((x: any) => x.cpu),
        v.cpus + ' CPUs, the last hour',
      ),
      chart(
        'Memory used',
        gb(m.used),
        h.map((x: any) => x.mem),
        gb(m.available) + ' available of ' + gb(m.total),
      ),
      chart(
        'Disk reads and writes',
        num1(iops) + ' a second',
        h.map((x: any) => x.iops),
        num1(mbs) + ' MB/s, all disks',
      ),
      chart(
        'Database reads and writes',
        num1(v.db && v.db.reads != null ? v.db.reads + v.db.writes : null) + ' a second',
        h.map((x: any) => x.db),
        'From pg_stat_io',
      ),
    ],
    hasRows: disks.length + (v.containers || []).length > 0,
    rows: [
      ...disks.map(([n, d]) => ({ name: n, kind: 'disk', cpu: '', mem: '', rio: num1((d as any).rio), wio: num1((d as any).wio), mb: num1((d as any).rmb) + ', ' + num1((d as any).wmb) })),
      ...(v.containers || []).map((c: any) => ({
        name: c.name,
        kind: 'container',
        cpu: num1(c.cpu) + ' %',
        mem: gb(c.mem),
        rio: num1(c.rio),
        wio: num1(c.wio),
        mb: num1(c.rmb) + ', ' + num1(c.wmb),
      })),
    ],
  };
}

export function jobsView(j: any) {
  const kinds: Record<string, any> = {};
  const row = (k: any, what: string) => (kinds[k] = kinds[k] || { what, queued: 0, running: 0, done: 0, failed: 0, last: '' });
  (j.live || []).forEach((x: any) => (row(x.kind, x.what)[x.state] = x.n));
  (j.done || []).forEach((x: any) => (row(x.kind, x.what).done = x.n));
  (j.failed || []).forEach((x: any) => {
    const r = row(x.kind, x.what);
    r.failed = x.n;
    r.last = x.last ? agoText(x.last.at) + ': ' + x.last.title + (x.last.detail ? '. ' + x.last.detail : '') + (x.last.state === 'lost' ? ' (lost)' : '') : '';
  });
  const rows = Object.values(kinds).map((r) => ({ ...r, badFg: r.failed ? '#7a0f15' : 'inherit', badFw: r.failed ? 700 : 400 }));
  const sum = (k: string) => rows.reduce((a: any, r: any) => a + r[k], 0),
    lost = (j.failed || []).reduce((a: any, x: any) => a + x.lost, 0);
  const tile = (label: string, n: number, warn?: boolean) => ({ label, n, bg: warn && n ? '#fde8e6' : '#f8f0ef', fg: warn && n ? '#7a0f15' : '#2a1210' });
  return {
    jobTiles: [
      tile('Running', sum('running')),
      tile('Queued', sum('queued')),
      tile('Done, 24 hours', sum('done')),
      tile('Failed, 24 hours', sum('failed') - lost, true),
      tile('Lost, 24 hours', lost, true),
    ],
    jobRows: rows,
    hasJobRows: rows.length > 0,
    noJobs: rows.length === 0,
  };
}

export class Monitoring extends Base<MonitoringState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: MonitoringState = { d: null, period: 'day', sy: null, test: null, note: '', show: '', sure: '', busy: false, sv: null };
  componentDidMount() {
    this.read();
    this.readServers();
    (this as any).timer = setInterval(() => this.readServers(), 30000);
  }
  async readServers() {
    try {
      const sv = await call('GET', '/api/monitor/servers', undefined, true);
      if (!(this as any).gone) this.setState({ sv });
    } catch {
      /* the next look tries again */
    }
  }
  async read(period = this.state.period) {
    try {
      const d = await call('GET', `/api/monitor?period=${period}`);
      if (!(this as any).gone) this.setState((z: any) => ({ d, period, sy: z.sy && z.note === 'Changes not saved yet' ? z.sy : syForm(d.syslog) }));
    } catch (e) {
      toast(errorText(e));
    }
  }
  componentWillUnmount() {
    (this as any).gone = true;
    clearInterval((this as any).timer);
  }
  body() {
    const y = this.state.sy;
    return {
      on: y.on,
      host: y.host.trim().toLowerCase(),
      port: +y.port || 0,
      proto: y.proto,
      fac: y.fac,
      what: y.what,
      cc: y.cc && y.proto === 'tls',
      cert: y.cc ? y.cert : '',
      key: y.key,
    };
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      y = s.sy || syForm({} as any),
      host = S.web!.host || location.hostname,
      up = (o: any) => this.setState({ sy: { ...y, ...o }, test: null, note: 'Changes not saved yet' });
    const proto = PROTOS.find((p) => p[0] === y.proto),
      port = +y.port,
      hn = y.host.trim().toLowerCase(),
      day = s.period === 'day';
    const syErr = !y.on
      ? ''
      : hn && !okHost(hn)
        ? 'Enter a server name or address, such as siem.example.com.'
        : !/^\d+$/.test(y.port) || port < 1 || port > 65535
          ? 'Use a port from 1 to 65535.'
          : y.proto === 'tls' && y.cc && (!y.cert || (!y.key && y.keyName !== 'kept'))
            ? 'Add the client certificate and its key.'
            : '';
    const si = d ? d.signins : { bars: [], people: [], paused: [], ok: 0, refused: 0, now: 0, emergency: 0 },
      top = Math.max(1, ...si.bars.map((b: any) => b.ok + b.no));
    const when = (b: any) => {
      const t = new Date(b.at);
      return day ? String(t.getHours()).padStart(2, '0') + ':00' : t.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
    };
    const label = (b: any) => when(b) + ': ' + b.ok + ' signed in, ' + b.no + ' refused';
    const st = d && d.syslog.status,
      saved = d && JSON.stringify(syForm(d.syslog)) === JSON.stringify({ ...y, key: '' }) && !y.key;
    const tile = (label: string, n: any, bg: string, fg: string) => ({ label, n, bg, fg });
    return {
      ...(() => {
        const sv = s.sv || { servers: [], db: {}, jobs: {} },
          db: any = sv.db || {};
        return {
          svNote: s.sv ? 'Read again every 30 seconds' : 'Reading…',
          svNone: !!s.sv && !sv.servers.length,
          servers: sv.servers.map(serverView),
          hasDb: db.conns != null,
          dbIo: db.reads != null ? num1(db.reads) + ' reads and ' + num1(db.writes) + ' writes a second' : '',
          dbConns: db.conns + ' connections',
          dbSize: gb(db.size) + ' on disk',
          ...jobsView(sv.jobs || {}),
        };
      })(),
      title: 'Logs and monitoring',
      subtitle: 'Who signs in, and the activity sent to your syslog server or SIEM and to Prometheus and Grafana.',
      periods: [
        ['day', 'Last 24 hours'],
        ['week', 'Last 7 days'],
      ].map(([k, name]) => ({
        name,
        on: s.period === k,
        bg: s.period === k ? '#ffffff' : 'transparent',
        fw: s.period === k ? 700 : 500,
        pick: () => this.read(k),
      })),
      tiles: [
        tile('Signed in', si.ok, '#e8edff', '#10237a'),
        tile('Refused', si.refused, si.refused ? '#fde8e6' : '#e6f6ee', si.refused ? '#7a0f15' : '#07452f'),
        tile('Signed in now', si.now, '#e8edff', '#10237a'),
        tile('Paused names', si.paused.length, si.paused.length ? '#fff4d6' : '#e6f6ee', si.paused.length ? '#4a2f00' : '#07452f'),
        tile('Emergency sign-ins', si.emergency, si.emergency ? '#fde8e6' : '#e6f6ee', si.emergency ? '#7a0f15' : '#07452f'),
      ],
      bars: si.bars.map((b: any) => ({ ok: (b.ok / top) * 100, bad: (b.no / top) * 100, r: b.no ? '0' : '3px 3px 0 0', tip: label(b) })),
      barsLabel: 'Sign-ins ' + (day ? 'per hour, last 24 hours' : 'per day, last 7 days') + '. ' + si.bars.map(label).join('. '),
      axisFrom: si.bars.length ? when(si.bars[0]) : '',
      axisTo: day ? 'Now' : 'Today',
      locked: si.paused.map((p: any) => p.name + ' must wait ' + p.minutes + ' more minute' + (p.minutes > 1 ? 's' : '') + ', after too many wrong passwords or codes.').join(' '),
      who: si.people.map((x: any) => ({
        name: x.name,
        login: x.id,
        when: agoText(x.last),
        ip: x.ip || '',
        how: x.way,
        code: x.code === 'provider' ? 'At the provider' : x.code === 'on' ? 'On' : 'Off',
        bad: x.refused,
        now: x.sessions ? 'Signed in' + (x.sessions > 1 ? ' (' + x.sessions + ')' : '') : 'No',
        nowBg: x.sessions ? '#d8f3e6' : '#f3f4f7',
        nowFg: x.sessions ? '#07452f' : '#55607f',
        canReset: x.code === 'on',
        resetText: s.sure === x.id ? 'Click again' : 'Reset',
        resetLabel: (s.sure === x.id ? 'Click again to reset the phone code of ' : 'Reset the phone code of ') + x.name,
        reset: async () => {
          if (s.sure !== x.id) return this.setState({ sure: x.id });
          this.setState({ sure: '' });
          if (await act('POST', '/api/code/reset', { person: x.id }, 'Phone code of ' + x.name + ' reset. A new one is set up at the next sign-in, when one is required.')) this.read();
        },
      })),
      // syslog
      syOn: y.on,
      onSyOn: () => up({ on: !y.on }),
      syHost: y.host,
      onSyHost: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ host: e.target.value.replace(/\s/g, '').slice(0, 253) }),
      syPort: y.port,
      onSyPort: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ port: e.target.value.replace(/\D/g, '').slice(0, 5) }),
      protos: PROTOS.map(([k, name, def]) => ({
        id: 'sy-' + k,
        name,
        on: y.proto === k,
        pick: () => up({ proto: k, port: y.port === proto![2] || !y.port ? def : y.port }),
      })),
      protoHelp: (PROTO_HELP as any)[y.proto],
      isTls: y.proto === 'tls',
      plainOut:
        y.proto !== 'tls' && hn && okHost(hn) && !inside(hn)
          ? hn + ' looks outside your network. With ' + y.proto.toUpperCase() + ', the activity would cross it in clear text, names and addresses included: choose TLS.'
          : '',
      syCc: y.cc,
      onSyCc: () => up({ cc: !y.cc }),
      onSyCert: async (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        const f = e.target.files![0];
        up({ cert: f ? (await f.text()).slice(0, 20000) : '', certName: f ? f.name : '' });
      },
      onSyKey: async (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        const f = e.target.files![0];
        up({ key: f ? (await f.text()).slice(0, 20000) : '', keyName: f ? f.name : '' });
      },
      facs: FACS,
      syFac: y.fac,
      onSyFac: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ fac: e.target.value }),
      syWhat: y.what,
      onSyWhat: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ what: e.target.value }),
      syExample:
        '<' +
        ((FAC_N as any)[y.fac] * 8 + 5) +
        '>1 ' +
        isoLocal(new Date()) +
        ' ' +
        host +
        ' itfactory - signin [itfactory@32473 who="' +
        (S.me.id || 'someone') +
        '" ip="10.0.10.25" action="Signed in" target="' +
        (S.dirs[0]?.name || 'myhomelab.local') +
        '" detail="' +
        S.role +
        '"] Signed in: ' +
        (S.dirs[0]?.name || 'myhomelab.local') +
        ' by ' +
        (S.me.id || 'someone') +
        ' from 10.0.10.25',
      syErr,
      syBad: !!syErr || !hn || s.busy,
      syCant: !!syErr || (y.on && !hn) || saved || s.busy,
      syNote: s.note,
      syOffSave: !y.on && d && d.syslog.on,
      sySave: async () => {
        this.setState({ busy: true });
        const r = await act('PUT', '/api/syslog', this.body(), y.on ? 'Syslog on: ' + hn + ':' + y.port : 'Syslog off');
        this.setState({ busy: false, note: r ? 'Saved' : s.note });
        if (r) {
          this.setState({ sy: null, note: 'Saved' });
          this.read();
        }
      },
      syTry: async () => {
        this.setState({ busy: true, test: null });
        try {
          const r = await call('POST', '/api/syslog/test', this.body());
          this.setState({ busy: false, test: { t: r.message, bg: r.ok ? '#d8f3e6' : '#fde8e6', fg: r.ok ? '#07452f' : '#7a0f15' } });
        } catch (e) {
          this.setState({ busy: false, test: { t: errorText(e), bg: '#fde8e6', fg: '#7a0f15' } });
        }
      },
      syTest: s.test && s.test.t,
      syTestBg: s.test && s.test.bg,
      syTestFg: s.test && s.test.fg,
      syStatus:
        d && d.syslog.on && saved && st
          ? 'Sent since ' +
            S.app +
            ' started: ' +
            st.sent.toLocaleString('en-GB') +
            ' line' +
            (st.sent === 1 ? '' : 's') +
            '. Waiting: ' +
            st.waiting +
            '. Dropped: ' +
            st.dropped +
            '.' +
            (st.up === false ? ' Last problem: ' + st.problem : st.up ? ' The server answers.' : '')
          : '',
      // prometheus and grafana
      moOn: !!(d && d.monitor.on),
      onMoOn: async () => {
        if (!d) return;
        const on = !d.monitor.on;
        this.setState({ d: { ...d, monitor: { ...d.monitor, on } } });
        await act('PUT', '/api/monitor', { on }, on ? 'Numbers published at /metrics' : 'Numbers no longer published');
        this.read();
      },
      moUrl: d ? d.monitor.url : '',
      moTokenState:
        d && d.monitor.made
          ? 'Made on ' + new Date(d.monitor.made + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }) + '. Only Prometheus should have it.'
          : 'None yet: Prometheus cannot read the numbers until you make one.',
      moShow: !!s.show,
      moToken: s.show,
      moHide: () => this.setState({ show: '' }),
      moCopy: () => copyText(s.show, 'Token'),
      moNewLabel: d && d.monitor.made ? 'Replace the token' : 'Make a token',
      moNew: async () => {
        const r = await act('POST', '/api/monitor/token', undefined, d!.monitor.made ? 'New token made. The old one no longer works.' : '');
        if (r) {
          this.setState({ show: r.token });
          this.read();
        }
      },
      dlDash: async () => {
        try {
          const j = await call('GET', '/api/monitor/dashboard.json');
          download('it-factory-grafana-dashboard.json', new Blob([JSON.stringify(j, null, 2)], { type: 'application/json' }));
        } catch (e) {
          toast(errorText(e));
        }
      },
      dlProm: () => saveFrom('GET', '/api/monitor/prometheus.yml'),
      moWhat: [
        'Sign-ins: worked, refused (wrong password, wrong code, paused, no right), per hour',
        'Who is signed in now, and how many sessions',
        'The last sign-in of each person: when, from which address, and how',
        'Paused names, and every use of the emergency account',
        'Phone codes: the rule, and how many people have one',
        'Syslog: reached or not, lines sent, waiting and dropped',
        'What people do, per hour, and the version of ' + S.app,
      ],
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Monitoring['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Monitoring" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="col gap-24" style={{ maxWidth: '960px' }}>
          <section aria-labelledby="mo-in" className="card">
            <div className="row wrap middle between gap-12">
              <h2 id="mo-in" className="m-0 w-700" style={{ fontSize: '20px' }}>
                Sign-ins
              </h2>
              <div role="group" aria-label="Period" className="row gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#f8f0ef' }}>
                {v.periods?.map((pd, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={pd?.pick}
                    aria-pressed={pd?.on}
                    style={{
                      minHeight: '40px',
                      padding: '0 14px',
                      border: '0',
                      borderRadius: '10px',
                      color: '#2a1210',
                      background: pd?.bg,
                      fontWeight: pd?.fw,
                    }}
                  >
                    {pd?.name}
                  </button>
                ))}
              </div>
            </div>
            <p className="m-0 muted">The same numbers as in Grafana, straight from IT Factory.</p>
            <div className="gap-12" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))' }}>
              {v.tiles?.map((ti, i) => (
                <div key={i} style={{ padding: '14px 16px', borderRadius: '14px', background: ti?.bg, color: ti?.fg }}>
                  <div className="fs-14">{ti?.label}</div>
                  <div className="w-700" style={{ fontSize: '30px', lineHeight: '1.2' }}>
                    {ti?.n}
                  </div>
                </div>
              ))}
            </div>
            <div className="col gap-6">
              <div role="img" aria-label={v.barsLabel} className="row bottom" style={{ gap: '3px', height: '140px', borderBottom: '1px solid #ecd9d7' }}>
                {v.bars?.map((b: any, i: number) => (
                  <div key={i} title={b?.tip} className="grow min-0 col" style={{ height: '100%', justifyContent: 'flex-end' }}>
                    <div style={{ height: `${b?.bad ?? ''}%`, background: '#c4372c', borderRadius: '3px 3px 0 0' }} />
                    <div style={{ height: `${b?.ok ?? ''}%`, background: '#2346e8', borderRadius: b?.r }} />
                  </div>
                ))}
              </div>
              <div className="row between fs-14 muted">
                <span>{v.axisFrom}</span>
                <span>{v.axisTo}</span>
              </div>
              <div className="row wrap gap-16 fs-14 muted">
                <span className="inline-row middle gap-6">
                  <span aria-hidden="true" style={{ width: '12px', height: '12px', borderRadius: '3px', background: '#2346e8' }} />
                  Signed in
                </span>
                <span className="inline-row middle gap-6">
                  <span aria-hidden="true" style={{ width: '12px', height: '12px', borderRadius: '3px', background: '#c4372c' }} />
                  Refused
                </span>
              </div>
            </div>
            {v.locked ? (
              <p role="status" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                {v.locked}
              </p>
            ) : null}
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '860px' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th">
                      Person
                    </th>
                    <th scope="col" className="th">
                      Last sign-in
                    </th>
                    <th scope="col" className="th">
                      From
                    </th>
                    <th scope="col" className="th">
                      How
                    </th>
                    <th scope="col" className="th">
                      Phone code
                    </th>
                    <th scope="col" className="th">
                      Refused
                    </th>
                    <th scope="col" className="th">
                      Now
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.who?.map((u: any, i: number) => (
                    <tr key={i}>
                      <th scope="row" className="td w-600">
                        {u?.name}
                        <div className="w-400 muted" style={{ fontSize: '13px' }}>
                          {u?.login}
                        </div>
                      </th>
                      <td className="td">{u?.when}</td>
                      <td className="mono fs-14 nowrap" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                        {u?.ip}
                      </td>
                      <td className="td">{u?.how}</td>
                      <td className="td">
                        <div className="row wrap middle gap-8">
                          {u?.code}
                          {u?.canReset ? (
                            <button
                              type="button"
                              onClick={u?.reset}
                              aria-label={u?.resetLabel}
                              className="ink fs-14 w-600"
                              style={{ minHeight: '36px', padding: '0 10px', border: '1px solid #ecd9d7', borderRadius: '10px', background: '#ffffff' }}
                            >
                              {u?.resetText}
                            </button>
                          ) : null}
                        </div>
                      </td>
                      <td className="td">{u?.bad}</td>
                      <td className="td">
                        <span style={{ whiteSpace: 'nowrap', padding: '1px 10px', borderRadius: '8px', fontWeight: '600', background: u?.nowBg, color: u?.nowFg }}>{u?.now}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section aria-labelledby="mo-sv" className="card">
            <div className="row wrap middle between gap-12">
              <h2 id="mo-sv" className="m-0 w-700" style={{ fontSize: '20px' }}>
                Servers
              </h2>
              <span className="fs-14 muted">{v.svNote}</span>
            </div>
            <p className="m-0 fs-15 muted">
              Read every 10 seconds by each IT Factory server, from inside its container: the whole host, each container that reports, and the database. The last hour here; longer in Prometheus.
            </p>
            {v.svNone ? (
              <p className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#f8f0ef' }}>
                No server has reported yet: each one writes its numbers once a minute.
              </p>
            ) : null}
            {v.servers?.map((v_, i) =>
              ((v) => (
                <div key={i} className="col gap-14" style={{ padding: '16px', border: '1px solid #ecd9d7', borderRadius: '14px' }}>
                  <div className="row wrap middle between gap-8">
                    <span className="w-650" style={{ fontSize: '17px' }}>
                      {v?.name}
                    </span>
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        minHeight: '26px',
                        padding: '0 10px',
                        borderRadius: '999px',
                        fontSize: '13px',
                        fontWeight: '600',
                        background: v?.bg,
                        color: v?.fg,
                      }}
                    >
                      {v?.state}
                    </span>
                  </div>
                  <div className="gap-12" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(190px, 100%), 1fr))' }}>
                    {v?.charts?.map((ch, i) => (
                      <div key={i} className="col gap-2" style={{ padding: '12px', borderRadius: '12px', background: '#fcf7f6' }}>
                        <span className="fs-14 muted">{ch?.label}</span>
                        <span className="w-700" style={{ fontSize: '22px', lineHeight: '1.3' }}>
                          {ch?.now}
                        </span>
                        <svg viewBox="0 0 120 32" preserveAspectRatio="none" role="img" aria-label={ch?.aria} className="block" style={{ width: '100%', height: '40px' }}>
                          <polyline points={ch?.pts} fill="none" stroke="#b3161f" strokeWidth="1.5" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
                        </svg>
                        <span className="muted" style={{ fontSize: '13px' }}>
                          {ch?.sub}
                        </span>
                      </div>
                    ))}
                  </div>
                  {v?.hasRows ? (
                    <div className="scroll-x" style={{ border: '1px solid #ecd9d7', borderRadius: '14px' }}>
                      <table className="fs-15" style={{ width: '100%', borderCollapse: 'separate', borderSpacing: '0' }}>
                        <thead>
                          <tr>
                            <th className="left w-500 fs-14 muted" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                              Disk or container
                            </th>
                            <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                              CPU
                            </th>
                            <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                              Memory
                            </th>
                            <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                              Reads a second
                            </th>
                            <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                              Writes a second
                            </th>
                            <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                              MB/s read, written
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {v?.rows?.map((r: any, i) => (
                            <tr key={i}>
                              <td style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                                <span className="w-600">{r?.name}</span>{' '}
                                <span className="muted" style={{ fontSize: '13px' }}>
                                  {r?.kind}
                                </span>
                              </td>
                              <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', fontVariantNumeric: 'tabular-nums' }}>
                                {r?.cpu}
                              </td>
                              <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', fontVariantNumeric: 'tabular-nums' }}>
                                {r?.mem}
                              </td>
                              <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', fontVariantNumeric: 'tabular-nums' }}>
                                {r?.rio}
                              </td>
                              <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', fontVariantNumeric: 'tabular-nums' }}>
                                {r?.wio}
                              </td>
                              <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', fontVariantNumeric: 'tabular-nums' }}>
                                {r?.mb}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : null}
                </div>
              ))({ ...v, ...v_ }),
            )}
            {v.hasDb ? (
              <div className="row wrap fs-15" style={{ gap: '8px 24px', padding: '12px 16px', borderRadius: '12px', background: '#f8f0ef' }}>
                <span>
                  <span className="w-600">Database</span>
                </span>
                <span>{v.dbIo}</span>
                <span>{v.dbConns}</span>
                <span>{v.dbSize}</span>
              </div>
            ) : null}
          </section>
          <section aria-labelledby="mo-jb" className="card">
            <h2 id="mo-jb" className="m-0 w-700" style={{ fontSize: '20px' }}>
              Jobs
            </h2>
            <p className="m-0 fs-15 muted">Scans, Prism readings, automation runs and tests, deployments, Create in Prism, exports to S3, updates and add-ons, on every server.</p>
            <div className="gap-12" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(170px, 100%), 1fr))' }}>
              {v.jobTiles?.map((tl, i) => (
                <div key={i} style={{ display: 'flex', flexDirection: 'column', gap: '2px', padding: '14px', borderRadius: '12px', background: tl?.bg, color: tl?.fg }}>
                  <span className="fs-14">{tl?.label}</span>
                  <span className="w-700" style={{ fontSize: '26px' }}>
                    {tl?.n}
                  </span>
                </div>
              ))}
            </div>
            {v.hasJobRows ? (
              <div className="scroll-x" style={{ border: '1px solid #ecd9d7', borderRadius: '14px' }}>
                <table className="fs-15" style={{ width: '100%', borderCollapse: 'separate', borderSpacing: '0' }}>
                  <thead>
                    <tr>
                      <th className="left w-500 fs-14 muted" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                        Kind
                      </th>
                      <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                        Queued
                      </th>
                      <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                        Running
                      </th>
                      <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                        Done, 24 hours
                      </th>
                      <th className="w-500 fs-14 muted right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                        Failed or lost, 24 hours
                      </th>
                      <th className="left w-500 fs-14 muted" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', background: '#fcf7f6' }}>
                        Last failure
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.jobRows?.map((j: any, i) => (
                      <tr key={i}>
                        <td className="w-600" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                          {j?.what}
                        </td>
                        <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', fontVariantNumeric: 'tabular-nums' }}>
                          {j?.queued}
                        </td>
                        <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', fontVariantNumeric: 'tabular-nums' }}>
                          {j?.running}
                        </td>
                        <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7', fontVariantNumeric: 'tabular-nums' }}>
                          {j?.done}
                        </td>
                        <td
                          style={{
                            padding: '8px 12px',
                            borderBottom: '1px solid #ecd9d7',
                            textAlign: 'right',
                            fontVariantNumeric: 'tabular-nums',
                            color: j?.badFg,
                            fontWeight: j?.badFw,
                          }}
                        >
                          {j?.failed}
                        </td>
                        <td className="fs-14" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                          {j?.last}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            {v.noJobs ? <p className="m-0">No job in the last 24 hours.</p> : null}
          </section>
          <section aria-labelledby="mo-sys" className="card">
            <h2 id="mo-sys" className="m-0 w-700" style={{ fontSize: '20px' }}>
              Syslog
            </h2>
            <p className="m-0 muted">Each line of Activity is also sent to your syslog server or SIEM as it happens, in the RFC 5424 format.</p>
            <label htmlFor="sy-on" className="option">
              <input id="sy-on" type="checkbox" checked={v.syOn} onChange={v.onSyOn} className="check" />
              Send the activity to a syslog server
            </label>
            {v.syOn ? (
              <>
                <div className="row wrap gap-12">
                  <div className="min-0 col gap-6" style={{ flex: '3 1 260px' }}>
                    <label htmlFor="sy-host" className="w-500">
                      Server
                    </label>
                    <input id="sy-host" type="text" value={v.syHost} onChange={v.onSyHost} placeholder="siem.example.com" autoComplete="off" spellCheck="false" className="field mono fs-14 break" />
                  </div>
                  <div className="min-0 col gap-6" style={{ flex: '1 1 110px' }}>
                    <label htmlFor="sy-port" className="w-500">
                      Port
                    </label>
                    <input id="sy-port" type="text" inputMode="numeric" value={v.syPort} onChange={v.onSyPort} className="field" />
                  </div>
                </div>
                <fieldset className="group col gap-6">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                    How
                  </legend>
                  <div className="row wrap gap-8">
                    {v.protos?.map((p, i) => (
                      <label key={i} htmlFor={p?.id} className="option">
                        <input id={p?.id} type="radio" name="sy-proto" checked={p?.on} onChange={p?.pick} className="check" />
                        {p?.name}
                      </label>
                    ))}
                  </div>
                  <span className="fs-14 muted">{v.protoHelp}</span>
                </fieldset>
                {v.plainOut ? (
                  <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                    {v.plainOut}
                  </p>
                ) : null}
                {v.isTls ? (
                  <>
                    <label htmlFor="sy-cc" className="option">
                      <input id="sy-cc" type="checkbox" checked={v.syCc} onChange={v.onSyCc} className="check" />
                      The server asks for a client certificate
                    </label>
                    {v.syCc ? (
                      <div className="row wrap gap-12">
                        <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                          <label htmlFor="sy-cert" className="w-500">
                            Client certificate
                          </label>
                          <input id="sy-cert" type="file" accept=".pem,.crt,.cer" onChange={v.onSyCert} className="same-font ink" />
                        </div>
                        <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                          <label htmlFor="sy-key" className="w-500">
                            Its private key
                          </label>
                          <input id="sy-key" type="file" accept=".pem,.key" onChange={v.onSyKey} className="same-font ink" />
                          <span className="fs-14 muted">Encrypted before it is stored, and never shown again.</span>
                        </div>
                      </div>
                    ) : null}
                  </>
                ) : null}
                <div className="row wrap gap-12">
                  <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                    <label htmlFor="sy-fac" className="w-500">
                      Facility
                    </label>
                    <select id="sy-fac" value={v.syFac} onChange={v.onSyFac} className="field">
                      {v.facs?.map((f, i) => (
                        <option key={i} value={f}>
                          {f}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                    <label htmlFor="sy-what" className="w-500">
                      What to send
                    </label>
                    <select id="sy-what" value={v.syWhat} onChange={v.onSyWhat} className="field">
                      <option value="all">Everything in Activity</option>
                      <option value="signin">Sign-ins only</option>
                    </select>
                  </div>
                </div>
                <div className="col gap-6">
                  <span className="w-500">A line looks like this</span>
                  <pre
                    className="m-0 mono break"
                    style={{
                      fontSize: '13px',
                      lineHeight: '1.55',
                      whiteSpace: 'pre-wrap',
                      background: '#11161c',
                      color: '#e9edf2',
                      borderRadius: '14px',
                      padding: '14px 16px',
                    }}
                  >
                    {v.syExample}
                  </pre>
                </div>
                {v.syErr ? (
                  <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                    {v.syErr}
                  </p>
                ) : null}
                {v.syTest ? (
                  <p role="status" style={{ margin: '0', padding: '12px 14px', borderRadius: '12px', fontSize: '15px', background: v.syTestBg as any, color: v.syTestFg as any }}>
                    {v.syTest}
                  </p>
                ) : null}
                <div className="row wrap gap-8">
                  <button type="button" onClick={v.sySave} disabled={v.syCant} className="btn dark" style={{ textDecoration: 'none' }}>
                    Save
                  </button>
                  <button type="button" onClick={v.syTry} disabled={v.syBad} className="btn" style={{ textDecoration: 'none' }}>
                    Send a test message
                  </button>
                  <span aria-live="polite" className="fs-14 muted" style={{ alignSelf: 'center' }}>
                    {v.syNote}
                  </span>
                </div>
                <p className="fs-14 muted m-0">If the server cannot be reached, lines wait (up to 10,000) and leave when it is back. The oldest are dropped first.</p>
                {v.syStatus ? <p className="m-0 fs-15">{v.syStatus}</p> : null}
              </>
            ) : null}
            {v.syOffSave ? (
              <div className="row wrap gap-8">
                <button type="button" onClick={v.sySave} className="btn dark" style={{ textDecoration: 'none' }}>
                  Save
                </button>
                <span aria-live="polite" className="fs-14 muted" style={{ alignSelf: 'center' }}>
                  {v.syNote}
                </span>
              </div>
            ) : null}
          </section>
          <section aria-labelledby="mo-mon" className="card">
            <h2 id="mo-mon" className="m-0 w-700" style={{ fontSize: '20px' }}>
              Prometheus and Grafana
            </h2>
            <p className="m-0 muted">Prometheus reads the numbers of IT Factory every 30 seconds, and Grafana shows them, with the sign-ins of each person.</p>
            <label htmlFor="mo-on" className="option">
              <input id="mo-on" type="checkbox" checked={v.moOn} onChange={v.onMoOn} className="check" />
              Publish the numbers for Prometheus
            </label>
            {v.moOn ? (
              <>
                <dl className="m-0 fs-15" style={{ display: 'grid', gridTemplateColumns: 'minmax(120px, max-content) 1fr', gap: '10px 24px' }}>
                  <dt className="muted">Address</dt>
                  <dd className="m-0 mono fs-14 break">{v.moUrl}</dd>
                  <dt className="muted">Token</dt>
                  <dd className="m-0">{v.moTokenState}</dd>
                </dl>
                {v.moShow ? (
                  <div className="m-0 fs-15 col gap-10" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                    <p className="m-0">Copy this token now: it is shown only once. Prometheus sends it with each read.</p>
                    <code className="mono fs-14 break">{v.moToken}</code>
                    <div className="row wrap gap-8">
                      <button type="button" onClick={v.moCopy} className="btn" style={{ textDecoration: 'none' }}>
                        Copy
                      </button>
                      <button type="button" onClick={v.moHide} className="btn dark" style={{ textDecoration: 'none' }}>
                        I copied it
                      </button>
                    </div>
                  </div>
                ) : null}
                <div className="row wrap gap-8">
                  <button type="button" onClick={v.moNew} className="btn dark" style={{ textDecoration: 'none' }}>
                    {v.moNewLabel}
                  </button>
                  <button type="button" onClick={v.dlDash} className="btn" style={{ textDecoration: 'none' }}>
                    Grafana dashboard
                  </button>
                  <button type="button" onClick={v.dlProm} className="btn" style={{ textDecoration: 'none' }}>
                    Prometheus settings
                  </button>
                </div>
                <div className="col gap-6">
                  <span className="w-500">What Grafana shows</span>
                  <ul className="m-0 col gap-4 fs-15" style={{ paddingLeft: '20px' }}>
                    {v.moWhat?.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                </div>
              </>
            ) : null}
          </section>
        </div>
      </div>
    </Shell>
  );
}
