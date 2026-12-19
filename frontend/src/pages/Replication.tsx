import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call } from '../core/api';
import { demWhen } from '../core/dates';
import { Base } from '../core/page';
import { nOf, toast, uniq } from '../core/state';
import type { ReplicationS3 } from '../core/answers';
import type { ReplicationS3ListObject } from '../core/answers';

export interface ReplicationF {
  on: boolean;
  endpoint: string;
  bucket: string;
  prefix: string;
  region: string;
  access: string;
  secret: string;
  password: string;
  every: string;
  at: string;
  keep: string;
}
export interface ReplicationState {
  v: null | Replication;
  f: null | ReplicationF;
  busy: boolean;
  objs: null | ReplicationS3ListObject[];
  err: string;
}

export interface RunBody {
  every: number;
  keep: number;
  on: boolean;
  endpoint: string;
  bucket: string;
  prefix: string;
  region: string;
  access: string;
  secret: string;
  password: string;
  at: string;
}

// ---------- replication and copies (2.0): see itfactory/replication.py
export const bytesText = (n: any) => (n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? (n / 1e6).toFixed(1) + ' MB' : n >= 1e3 ? Math.round(n / 1e3) + ' KB' : n + ' bytes');

export const isoWhen = (iso: string) => (iso ? demWhen(Date.parse(iso)) : '');

export class Replication extends Base<ReplicationState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: ReplicationState = { v: null, f: null, busy: false, objs: null, err: '' };
  componentDidMount() {
    this.load();
  }
  async load() {
    try {
      const v = await call('GET', '/api/replication');
      this.setState({ v: v as any, f: this.state.f || this.form(v.s3), err: '' });
    } catch (e) {
      this.setState({ err: errorText(e) });
    }
  }
  form(x: ReplicationS3) {
    return {
      on: x.on,
      endpoint: x.endpoint,
      bucket: x.bucket,
      prefix: x.prefix,
      region: x.region,
      access: x.access,
      secret: '',
      password: '',
      every: String(x.every),
      at: x.at,
      keep: String(x.keep),
    };
  }
  renderVals() {
    const s = this.state,
      v: any = s.v,
      f = s.f || {
        on: false,
        endpoint: '',
        bucket: '',
        prefix: 'itfactory/',
        region: 'us-east-1',
        access: '',
        secret: '',
        password: '',
        every: '24',
        at: '02',
        keep: '14',
      };
    const up = (k: string) => (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement> | React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) =>
      this.setState({ f: { ...this.state.f, [k]: e.target.value } as any });
    const run = async (method: string, path: string, body: RunBody | undefined, ok: string | null, after?: () => void) => {
      this.setState({ busy: true });
      const r = await act(method as any, path, body, ok as any);
      this.setState({ busy: false });
      if (r && r.repl) this.setState({ v: r.repl });
      if (r && after) (after as any)(r);
      return r;
    };
    const out = {
      err: s.err,
      f,
      busy: s.busy,
      on: Object.fromEntries(['endpoint', 'bucket', 'prefix', 'region', 'access', 'secret', 'password', 'every', 'at', 'keep'].map((k) => [k, up(k)])),
      toggleOn: () => this.setState({ f: { ...f, on: !f.on } }),
      everyOpts: [1, 2, 3, 4, 6, 8, 12, 24, 48, 168].map((h) => ({
        v: String(h),
        t: h === 1 ? 'hour' : h === 24 ? 'day' : h === 48 ? '2 days' : h === 168 ? 'week' : h + ' hours',
      })),
      atOpts: Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0')).map((h) => ({ v: h, t: h + ':00' })),
      save: () => run('PUT', '/api/replication/s3', { ...f, every: +f.every || 24, keep: +f.keep || 14 }, 'Saved', () => this.setState({ f: { ...this.state.f, secret: '', password: '' } as any })),
      test: () => run('POST', '/api/replication/s3/test', undefined, 'The bucket works: a test file was written, listed and deleted'),
      exportNow: () =>
        run('POST', '/api/replication/s3/export', undefined, null, ((r: any) => toast('Sent: ' + r.key + ', ' + bytesText(r.size) + (r.deleted ? '; ' + r.deleted + ' older deleted' : ''))) as any),
      exportLabel: s.busy ? 'Working…' : 'Export now',
      list: async () => {
        try {
          const r = await call('POST', '/api/replication/s3/list');
          this.setState({ objs: r.objects });
        } catch (e) {
          toast(errorText(e));
        }
      },
      hasObjs: !!(s.objs && s.objs.length),
      noObjs: !!(s.objs && !s.objs.length),
      objs: (s.objs || []).map((o) => ({ key: o.key, size: bytesText(o.size), at: isoWhen(o.at) })),
    };
    if (!v) return { ...out, copies: [], mixed: '', stText: 'Reading…', stFg: '#6b5552', reps: [], sbText: '', s3Text: '', noTest: true, skPh: '', pwPh: '' };
    const vers = uniq(v.copies.filter((x: any) => x.alive && !x.waits).map((x: any) => x.v));
    const st = v.streaming;
    const sb = v.standby || {},
      x3 = v.s3;
    return {
      ...out,
      copies: v.copies.map((x: any) => ({
        name: x.name + (x.me ? ' (this one)' : ''),
        v: x.v,
        st: x.waits ? 'Waits for a failover' : x.alive ? 'Running' : 'Stopped', // 2.5e: with two servers, the one that follows
        fg: x.waits ? '#4f6563' : x.alive ? '#0b6b4a' : '#8a4b00',
        seen: isoWhen(x.seen),
      })),
      mixed: vers.length > 1 ? 'Copies of different versions run on the same database (' + vers.join(', ') + '): update the others now, with their Updates page or git pull.' : '',
      stText:
        st.role === 'primary'
          ? 'This database sends its changes to ' + nOf(st.replicas.length, 'replica', 'replicas') + '.'
          : st.role === 'replica'
            ? 'This database is a read-only replica.'
            : st.role === 'alone'
              ? 'No replica receives the changes of this database.'
              : 'The replication status is not known.',
      stFg: st.role === 'primary' ? '#0b6b4a' : '#6b5552',
      hasReps: st.replicas.length > 0,
      reps: st.replicas.map((r: any) => ({
        who: (r.name || 'replica') + (r.addr ? ', ' + r.addr : ''),
        state: (r.state || 'unknown') + (r.sync ? ', ' + r.sync : ''),
        lag: r.lagBytes == null ? '' : bytesText(r.lagBytes) + (r.lagSeconds != null ? ', ' + r.lagSeconds.toFixed(1) + ' s' : ''),
      })),
      stErr: st.error,
      sbText: !sb.at
        ? 'No copy sent to a standby server yet.'
        : (sb.ok ? 'Last copy ' + (sb.mode === 'keep' ? 'kept' : 'restored') + ' on ' : 'Last copy failed, to ') + sb.to + ', ' + isoWhen(sb.at) + '.',
      sbFg: !sb.at ? '#6b5552' : sb.ok ? '#0b6b4a' : '#9b1219',
      sbDetail: sb.detail || '',
      s3Text: !x3.on
        ? 'Off.' + (x3.lastOk ? ' Last export ' + isoWhen(x3.lastOk) + '.' : '')
        : (x3.lastOk ? 'Last export ' + isoWhen(x3.lastOk) + ', ' + bytesText(x3.lastSize) + '. ' : 'No export sent yet. ') + (x3.next ? 'Next: ' + isoWhen(x3.next) + '.' : ''),
      s3Fg: x3.on && x3.lastOk && !x3.lastErr ? '#0b6b4a' : '#6b5552',
      s3Err: x3.lastErr ? 'Last try ' + isoWhen(x3.lastTry) + ': ' + x3.lastErr : '',
      noTest: s.busy || !x3.endpoint || !x3.hasSecret,
      skPh: x3.hasSecret ? 'Kept: type a new one to change it' : '',
      pwPh: x3.hasPassword ? 'Kept: type a new one to change it' : '',
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Replication['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Replication" banner v={v as any}>
      <div className="body">
        <h1 className="h1">Replication</h1>
        <p className="muted" style={{ margin: '-16px 0 0' }}>
          What keeps IT Factory when its server is lost. The designs can be combined: a streaming replica, a standby from backups, two app servers on one highly available PostgreSQL, and encrypted
          exports to S3. DEPLOYMENT.md, Part 5, sets each one up on the servers.
        </p>
        {v.err ? (
          <p role="alert" className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fde8e6', color: '#7a1712' }}>
            {v.err}
          </p>
        ) : null}
        <section aria-labelledby="rp-c" className="col gap-12" style={{ padding: '20px', borderRadius: '16px', border: '1px solid #ecd9d7' }}>
          <h2 id="rp-c" className="m-0 w-650" style={{ fontSize: '19px' }}>
            Copies of IT Factory on this database
          </h2>
          {v.mixed ? (
            <p role="alert" className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
              {v.mixed}
            </p>
          ) : null}
          <div className="scroll-x">
            <table aria-label="Copies of IT Factory" style={{ width: '100%', minWidth: '560px', borderCollapse: 'collapse' }}>
              <thead>
                <tr>
                  <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                    Copy
                  </th>
                  <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                    Version
                  </th>
                  <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                    State
                  </th>
                  <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                    Last seen
                  </th>
                </tr>
              </thead>
              <tbody>
                {v.copies?.map((x: any, i: number) => (
                  <tr key={i}>
                    <th scope="row" className="left w-600" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      {x?.name}
                    </th>
                    <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>{x?.v}</td>
                    <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7', color: x?.fg, fontWeight: '600' }}>{x?.st}</td>
                    <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>{x?.seen}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="m-0 muted fs-15">
            Two app servers on one PostgreSQL with Patroni (design 4): each copy shows here, with its version. Give each its own name with ITFACTORY_COPY_NAME in its .env. Scans, Prism readings and S3
            exports run on one copy only.
          </p>
        </section>
        <section aria-labelledby="rp-s" className="col gap-12" style={{ padding: '20px', borderRadius: '16px', border: '1px solid #ecd9d7' }}>
          <h2 id="rp-s" className="m-0 w-650" style={{ fontSize: '19px' }}>
            Streaming replica
          </h2>
          <p role="status" style={{ margin: '0', fontWeight: '600', color: v.stFg }}>
            {v.stText}
          </p>
          {v.hasReps ? (
            <div className="scroll-x">
              <table aria-label="Replicas" style={{ width: '100%', minWidth: '560px', borderCollapse: 'collapse' }}>
                <thead>
                  <tr>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Replica
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      State
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Behind by
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.reps?.map((r: any, i: number) => (
                    <tr key={i}>
                      <th scope="row" className="left w-600" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.who}
                      </th>
                      <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>{r?.state}</td>
                      <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>{r?.lag}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {v.stErr ? (
            <p role="alert" className="m-0" style={{ padding: '10px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
              {v.stErr}
            </p>
          ) : null}
          <p className="m-0 muted fs-15">
            {'Server B receives every change within a second, over TLS, and stays read-only with IT Factory stopped until a failover. On server A: '}
            <code style={{ userSelect: 'all' }}>sudo bash scripts/replica.sh primary</code>
            {', then on server B: '}
            <code style={{ userSelect: 'all' }}>sudo bash scripts/replica.sh standby</code>.
          </p>
        </section>
        <section aria-labelledby="rp-b" className="col gap-12" style={{ padding: '20px', borderRadius: '16px', border: '1px solid #ecd9d7' }}>
          <h2 id="rp-b" className="m-0 w-650" style={{ fontSize: '19px' }}>
            Standby from backups
          </h2>
          <p role="status" style={{ margin: '0', fontWeight: '600', color: v.sbFg }}>
            {v.sbText}
          </p>
          {v.sbDetail ? <p className="m-0 fs-15 break">{v.sbDetail}</p> : null}
          <p className="m-0 muted fs-15">
            {'Server A sends each backup to server B over SSH; server B checks it and restores it, or keeps it when it is already a streaming replica. On server B: '}
            <code style={{ userSelect: 'all' }}>sudo bash scripts/standby.sh receiver</code>
            {', then on server A: '}
            <code style={{ userSelect: 'all' }}>sudo bash scripts/standby.sh sender</code>
            {'. When server A is lost, on server B: '}
            <code style={{ userSelect: 'all' }}>sudo bash scripts/standby.sh failover</code>.
          </p>
        </section>
        <section aria-labelledby="rp-3" className="col gap-12" style={{ padding: '20px', borderRadius: '16px', border: '1px solid #ecd9d7' }}>
          <h2 id="rp-3" className="m-0 w-650" style={{ fontSize: '19px' }}>
            Encrypted export to S3
          </h2>
          <p role="status" style={{ margin: '0', fontWeight: '600', color: v.s3Fg }}>
            {v.s3Text}
          </p>
          {v.s3Err ? (
            <p role="alert" className="m-0" style={{ padding: '10px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a1712' }}>
              {v.s3Err}
            </p>
          ) : null}
          <p className="m-0 muted fs-15">
            The backup file of the Database page, locked with the export password, with every secret still encrypted with the master key, sent to a bucket of Nutanix Objects (or MinIO, or AWS) on a
            schedule; the oldest are deleted. Keep the export password apart from the master key: both are needed to restore.
          </p>
          <label htmlFor="s3-on" className="row middle gap-10 w-600">
            <input id="s3-on" type="checkbox" checked={v.f?.on} onChange={v.toggleOn} className="check dark" />
            Send an export on a schedule
          </label>
          <div className="row wrap gap-10">
            <label htmlFor="s3-ep" className="col gap-4 w-500 min-0" style={{ flex: '2 1 320px' }}>
              S3 endpoint (https)
              <input
                id="s3-ep"
                type="text"
                value={v.f?.endpoint}
                onChange={v.on?.endpoint}
                placeholder="https://objects.emeagso2026.local"
                autoComplete="off"
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              />
            </label>
            <label htmlFor="s3-bk" className="col gap-4 w-500 min-0" style={{ flex: '1 1 200px' }}>
              Bucket
              <input
                id="s3-bk"
                type="text"
                value={v.f?.bucket}
                onChange={v.on?.bucket}
                placeholder="it-factory-exports"
                autoComplete="off"
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              />
            </label>
          </div>
          <div className="row wrap gap-10">
            <label htmlFor="s3-px" className="col gap-4 w-500 min-0" style={{ flex: '1 1 200px' }}>
              Folder in the bucket
              <input
                id="s3-px"
                type="text"
                value={v.f?.prefix}
                onChange={v.on?.prefix}
                placeholder="it-factory/"
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              />
            </label>
            <label htmlFor="s3-rg" className="col gap-4 w-500 min-0" style={{ flex: '1 1 160px' }}>
              Region
              <input
                id="s3-rg"
                type="text"
                value={v.f?.region}
                onChange={v.on?.region}
                placeholder="us-east-1"
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              />
            </label>
          </div>
          <div className="row wrap gap-10">
            <label htmlFor="s3-ak" className="col gap-4 w-500 min-0" style={{ flex: '1 1 240px' }}>
              Access key
              <input
                id="s3-ak"
                type="text"
                value={v.f?.access}
                onChange={v.on?.access}
                autoComplete="off"
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              />
            </label>
            <label htmlFor="s3-sk" className="col gap-4 w-500 min-0" style={{ flex: '1 1 240px' }}>
              Secret key
              <input
                id="s3-sk"
                type="password"
                value={v.f?.secret}
                onChange={v.on?.secret}
                placeholder={v.skPh}
                autoComplete="new-password"
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              />
            </label>
            <label htmlFor="s3-pw" className="col gap-4 w-500 min-0" style={{ flex: '1 1 240px' }}>
              Export password (12 characters at least)
              <input
                id="s3-pw"
                type="password"
                value={v.f?.password}
                onChange={v.on?.password}
                placeholder={v.pwPh}
                autoComplete="new-password"
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              />
            </label>
          </div>
          <div className="row wrap gap-10">
            <label htmlFor="s3-ev" className="col gap-4 w-500 min-0" style={{ flex: '1 1 200px' }}>
              Every
              <select
                id="s3-ev"
                value={v.f?.every}
                onChange={v.on?.every}
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              >
                {v.everyOpts?.map((o, i) => (
                  <option key={i} value={o?.v}>
                    {o?.t}
                  </option>
                ))}
              </select>
            </label>
            <label htmlFor="s3-at" className="col gap-4 w-500 min-0" style={{ flex: '1 1 160px' }}>
              From
              <select
                id="s3-at"
                value={v.f?.at}
                onChange={v.on?.at}
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              >
                {v.atOpts?.map((o, i) => (
                  <option key={i} value={o?.v}>
                    {o?.t}
                  </option>
                ))}
              </select>
            </label>
            <label htmlFor="s3-kp" className="col gap-4 w-500 min-0" style={{ flex: '1 1 160px' }}>
              Keep the last
              <input
                id="s3-kp"
                type="text"
                inputMode="numeric"
                value={v.f?.keep}
                onChange={v.on?.keep}
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
              />
            </label>
          </div>
          <div className="row wrap gap-8">
            <button
              type="button"
              onClick={v.save}
              disabled={v.busy}
              className="inline-row middle centered gap-6 w-600 border-box"
              style={{ minHeight: '44px', padding: '0 16px', borderRadius: '12px', border: '0', background: '#2a1210', color: '#ffffff' }}
            >
              Save
            </button>
            <button
              type="button"
              onClick={v.test}
              disabled={v.noTest}
              className="inline-row middle centered gap-6 w-600 border-box ink"
              style={{ minHeight: '44px', padding: '0 16px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
            >
              Test the bucket
            </button>
            <button
              type="button"
              onClick={v.exportNow}
              disabled={v.noTest}
              className="inline-row middle centered gap-6 w-600 border-box ink"
              style={{ minHeight: '44px', padding: '0 16px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
            >
              {v.exportLabel}
            </button>
            <button
              type="button"
              onClick={v.list}
              disabled={v.noTest}
              className="inline-row middle centered gap-6 w-600 border-box ink"
              style={{ minHeight: '44px', padding: '0 16px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
            >
              List the exports
            </button>
          </div>
          {v.hasObjs ? (
            <>
              <div className="scroll-x">
                <table aria-label="Exports in the bucket" style={{ width: '100%', minWidth: '560px', borderCollapse: 'collapse' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                        Export
                      </th>
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                        Size
                      </th>
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                        Sent
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.objs?.map((o, i) => (
                      <tr key={i}>
                        <th scope="row" className="left w-500 mono fs-14 break" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7', userSelect: 'all' }}>
                          {o?.key}
                        </th>
                        <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>{o?.size}</td>
                        <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>{o?.at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="m-0 muted fs-15">
                {'To restore one on any server with the same master key: '}
                <code style={{ userSelect: 'all' }}>sudo docker compose exec app python -m itfactory s3-get NAME /tmp/export.it-factory</code>
                {', then '}
                <code style={{ userSelect: 'all' }}>sudo docker compose exec app python -m itfactory restore /tmp/export.it-factory --replace</code>, with the export password.
              </p>
            </>
          ) : null}
          {v.noObjs ? <p className="m-0">No export in this folder of the bucket yet.</p> : null}
        </section>
      </div>
    </Shell>
  );
}
