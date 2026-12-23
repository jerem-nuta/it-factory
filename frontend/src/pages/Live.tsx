import { type CSSProperties, type ReactNode, useState } from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { act, call } from '../core/api';
import { ALERT, AMBER, BLUE, GREEN, LOOK, RED, SEG, SEGB, TABLE, TD, TH, why } from '../core/library';
import {
  FROM,
  type LiveAlert,
  type LiveBackups,
  type LiveClusters,
  type LiveEvent,
  type LiveHead,
  type LiveNow,
  type LiveOne,
  type LivePast,
  type LiveVm,
  type LiveVmNow,
  type LiveVmOne,
  type LiveVms,
  SEV,
  at,
  full,
  many,
  pct,
  rate,
  room,
  sevWord,
  show,
  since,
  val,
} from '../core/live';
import { Base } from '../core/page';
import { set } from '../core/state';
import { Chart, Numbers } from '../livechart';

// 2.7c (Jerem, 23 December 2026, 22:15 and 22:46): live monitoring. Samples monitoring-1 to 9.
// #Live: what to look at now. #Live/clusters, vms, backups, history. #Live/cluster/<id> and #Live/vm/<reference>: one of them.
type Tab = 'now' | 'clusters' | 'vms' | 'backups' | 'history' | 'cluster' | 'vm';
interface Ask {
  view: string;
  q: string;
  sort: string;
  up: boolean;
  page: number;
  hours: number;
  days: number;
  what: string;
}
type St = { tab: Tab; id: string; d: LiveHead | null; err: string; ask: Ask; one: LiveVmNow | null };
const TABS: [Tab, string][] = [
  ['now', 'Now'],
  ['clusters', 'Clusters'],
  ['vms', 'VMs'],
  ['backups', 'Backups'],
  ['history', 'History'],
];
const here = (): { tab: Tab; id: string } => {
  const [, tab, ...id] = location.hash.slice(1).split('/').map(decodeURIComponent);
  return { tab: (['clusters', 'vms', 'backups', 'history', 'cluster', 'vm'].includes(tab) ? tab : 'now') as Tab, id: id.join('/') };
};
const vmHref = (ref: string) => `#Live/vm/${encodeURIComponent(ref)}`;
const clHref = (id: string) => `#Live/cluster/${encodeURIComponent(id)}`;
const openVm = (ref: string) => {
  const [, cl, ...id] = ref.split(':');
  set({ over: { k: 'vm', cl, id: id.join(':') } });
};
const START: Ask = { view: '', q: '', sort: '', up: false, page: 0, hours: 6, days: 1, what: 'all' };

export class Live extends Base<St> {
  state: St = { ...here(), d: null, err: '', ask: START, one: null };
  timer = 0;
  slow = 0;
  type = 0;
  renderVals() {
    return {};
  }
  moved = () => {
    if (!location.hash.startsWith('#Live')) return;
    this.setState({ ...here(), d: null, one: null, err: '', ask: { ...START, hours: this.state.ask.hours } }, () => void this.load().then(this.vmNow));
  };
  componentDidMount() {
    window.addEventListener('hashchange', this.moved);
    void this.load().then(this.vmNow);
    const seen = () => document.visibilityState === 'visible';
    this.timer = window.setInterval(() => seen() && void this.load(true), 15000);
    this.slow = window.setInterval(() => seen() && void this.vmNow(), 20000);
  }
  componentWillUnmount() {
    window.removeEventListener('hashchange', this.moved);
    [this.timer, this.slow].forEach((x) => clearInterval(x));
    clearTimeout(this.type);
  }
  path(): string {
    const { tab, id, ask } = this.state,
      q = encodeURIComponent(ask.q);
    if (tab === 'cluster') return `/api/live/cluster?id=${encodeURIComponent(id)}&hours=${ask.hours}`;
    if (tab === 'vm') return `/api/live/vm?ref=${encodeURIComponent(id)}&hours=${ask.hours}`;
    if (tab === 'vms') return `/api/live/vms?view=${ask.view || 'look'}&q=${q}&sort=${ask.sort}&up=${ask.up}&page=${ask.page}`;
    if (tab === 'history') return `/api/live/history?days=${ask.days}&what=${ask.what}&q=${q}`;
    return tab === 'now' ? '/api/live' : `/api/live/${tab}`;
  }
  load = async (quiet = false) => {
    const path = this.path();
    try {
      const d = (await call('GET', path, undefined, quiet)) as LiveHead;
      if (path === this.path()) this.setState({ d, err: '' });
    } catch (e) {
      if (!quiet && path === this.path()) this.setState({ err: why(e) });
    }
  };
  vmNow = async () => {
    const { tab, id, d } = this.state;
    if (tab !== 'vm' || (d && (!d.on || !(d as LiveVmOne).on))) return;
    try {
      const one = await call('POST', '/api/live/vm/now', { ref: id }, true);
      if (this.state.tab === 'vm' && this.state.id === id) this.setState({ one });
    } catch {
      // the numbers of the last look stay
    }
  };
  put = (x: Partial<Ask>, wait = false) => {
    this.setState({ ask: { ...this.state.ask, ...('page' in x ? {} : { page: 0 }), ...x } }, () => {
      clearTimeout(this.type);
      this.type = window.setTimeout(() => void this.load(), wait ? 300 : 0);
    });
  };
  onIt = async (a: LiveAlert) => {
    if (await act('POST', `/api/live/alerts/${a.id}/seen`, { on: !a.seen })) await this.load(true);
  };
  render() {
    const { tab, d, err, ask, one } = this.state,
      v = this.common() as unknown as ShellVals,
      up = tab === 'cluster' ? ['clusters', 'Clusters'] : tab === 'vm' ? ['vms', 'VMs'] : null;
    return (
      <Shell area="user" page="Live" v={v}>
        <div className="grow border-box col gap-18 min-0" style={{ padding: '28px' }}>
          <div>
            {up ? (
              <a href={'#Live/' + up[0]} className="fs-14">
                Live monitoring, {up[1]}
              </a>
            ) : null}
            <h1 className="h1 break">{up ? ((d as LiveOne | LiveVmOne | null) ? ((d as LiveOne).name ?? (d as LiveVmOne).n) : up[1]) : 'Live monitoring'}</h1>
          </div>
          {up ? null : (
            <div className="row wrap middle gap-12">
              <nav aria-label="Live monitoring" style={SEG}>
                {TABS.filter(([t]) => t !== 'clusters' || !d || d.admin).map(([t, l]) => (
                  <a
                    key={t}
                    href={t === 'now' ? '#Live' : '#Live/' + t}
                    aria-current={tab === t ? 'page' : undefined}
                    className="row middle ink"
                    style={{ ...SEGB(tab === t), textDecoration: 'none' }}
                  >
                    {l}
                  </a>
                ))}
              </nav>
              {d ? <State d={d} /> : null}
            </div>
          )}
          {err ? (
            <p role="alert" style={ALERT}>
              {err}
            </p>
          ) : null}
          {d && !d.on ? <Off admin={d.admin} /> : null}
          {!d ? (
            err ? null : (
              <p className="muted">Reading…</p>
            )
          ) : tab === 'now' ? (
            <Now d={d as LiveNow} onIt={this.onIt} />
          ) : tab === 'clusters' ? (
            <Clusters d={d as LiveClusters} />
          ) : tab === 'vms' ? (
            <Vms d={d as LiveVms} ask={ask} put={this.put} />
          ) : tab === 'backups' ? (
            <Backups d={d as LiveBackups} />
          ) : tab === 'history' ? (
            <History d={d as LivePast} ask={ask} put={this.put} />
          ) : tab === 'cluster' ? (
            <OneCluster d={d as LiveOne} ask={ask} put={this.put} onIt={this.onIt} again={() => void this.load(true)} />
          ) : (
            <OneVm d={d as LiveVmOne} now={one} ask={ask} put={this.put} onIt={this.onIt} />
          )}
        </div>
      </Shell>
    );
  }
}

// ---------- what the pages share

const AS_LINK = { border: 0, background: 'transparent', padding: 0, font: 'inherit', color: 'var(--accent)', textDecoration: 'underline', textUnderlineOffset: 3, cursor: 'pointer' },
  GRID = { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 14 },
  WRAP = { overflowX: 'auto' as const, border: '1px solid var(--line)', borderRadius: 16 },
  LINE = { borderTop: '1px solid var(--line)' },
  LIST = { listStyle: 'none', padding: 0, border: '1px solid var(--line)', borderRadius: 16 },
  HALF = { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 380px), 1fr))', gap: 18 };

function State({ d }: { d: LiveHead }) {
  const bad = d.sources.filter((x) => x.err),
    old = d.at ? Date.now() - new Date(d.at).getTime() > 3 * 6e4 : true;
  if (!d.on) return null;
  return (
    <>
      <span style={{ ...(!d.started ? BLUE : old || bad.length ? AMBER : GREEN), alignSelf: 'center' }}>{!d.started ? 'Starting' : old ? 'Late' : 'Live'}</span>
      <span className="muted fs-14" role="status">
        {!d.started
          ? 'The first look comes within a minute.'
          : `Read every minute, the VMs every 5. Last look at ${new Date(d.at).toLocaleTimeString('en-GB')}.` + (bad.length ? ` No answer from ${bad.map((x) => x.name).join(', ')}.` : '')}
      </span>
    </>
  );
}

function Off({ admin }: { admin: boolean }) {
  return (
    <p style={LOOK}>
      Live monitoring is not started.{' '}
      {admin ? (
        <>
          Start it in <a href="#LiveAdmin">Administration, Live monitoring</a>: nothing is written anywhere, it only reads.
        </>
      ) : (
        'An admin starts it.'
      )}
    </p>
  );
}

const Box = ({ k, v, more, to }: { k: string; v: string; more?: ReactNode; to?: string }) => (
  <div className="card col" style={{ padding: '14px 18px', gap: 4, minWidth: 0 }}>
    <span className="muted fs-14">{k}</span>
    <b className="break" style={{ fontSize: 19 }}>
      {to ? (
        <a href={to} className="ink" style={{ textUnderlineOffset: 3 }}>
          {v}
        </a>
      ) : (
        v
      )}
    </b>
    {more ? <span className="muted fs-14 break">{more}</span> : null}
  </div>
);

const From = ({ by }: { by: string }) => (
  <span className="row wrap gap-4">
    {by.split(' ').map((b) => (
      <span key={b} style={FROM[b] || BLUE}>
        {b}
      </span>
    ))}
  </span>
);

/** A share of something: the number, what it is a part of, and a bar. */
function Part({ v, more, warn = 800, crit = 950 }: { v: number | null; more?: string; warn?: number; crit?: number }) {
  if (v === null || v === undefined || v < 0) return <>–</>;
  const ink = v >= crit ? '#a3141b' : v >= warn ? '#a85f00' : '#2346e8';
  return (
    <span className="col gap-4" style={{ minWidth: 96 }}>
      <span className="row wrap between gap-8" style={{ rowGap: 0, whiteSpace: 'nowrap' }}>
        <b>{pct(v)}</b>
        {more ? <span className="muted fs-14">{more}</span> : null}
      </span>
      <span aria-hidden style={{ height: 6, borderRadius: 3, background: '#eaedf6' }}>
        <span style={{ display: 'block', height: 6, borderRadius: 3, width: Math.min(100, Math.max(1, v / 10)) + '%', background: ink }} />
      </span>
    </span>
  );
}

const Tabs = ({ rows, on, put, label }: { rows: [string, string][]; on: string; put: (k: string) => void; label: string }) => (
  <div role="group" aria-label={label} style={SEG}>
    {rows.map(([k, l]) => (
      <button key={k} type="button" aria-pressed={on === k} onClick={() => put(k)} style={{ ...SEGB(on === k), cursor: 'pointer', font: 'inherit' }}>
        {l}
      </button>
    ))}
  </div>
);

const Find = ({ q, put, words }: { q: string; put: (q: string) => void; words: string }) => (
  <input type="search" aria-label={words} placeholder={words} value={q} onChange={(e) => put(e.target.value)} className="field" style={{ flex: '1 1 260px', width: 'auto' }} data-lpignore="true" />
);

function Table({ label, cols, min = 760, children }: { label: string; cols: (string | [string, string, Ask, (x: Partial<Ask>) => void])[]; min?: number; children: ReactNode }) {
  return (
    <div style={WRAP} className="min-0">
      <table aria-label={label} style={{ ...TABLE, minWidth: min }}>
        <thead>
          <tr>
            {cols.map((h, i) => {
              if (typeof h === 'string')
                return (
                  <th key={i} scope="col" className="muted w-500" style={TH}>
                    {h}
                  </th>
                );
              const [t, k, ask, put] = h,
                on = ask.sort === k;
              return (
                <th key={i} scope="col" className="muted w-500" style={TH} aria-sort={on ? (ask.up ? 'ascending' : 'descending') : undefined}>
                  <button
                    type="button"
                    onClick={() => put({ sort: k, up: on ? !ask.up : k === 'name' || k === 'cluster' })}
                    style={{ border: 0, background: 'transparent', padding: 0, font: 'inherit', color: 'inherit', cursor: 'pointer', textAlign: 'left' }}
                  >
                    {t + (on ? (ask.up ? ' ▲' : ' ▼') : '')}
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

function Events({ rows, title, note }: { rows: LiveEvent[]; title: string; note?: string }) {
  return (
    <section aria-label={title} className="col gap-10 min-0">
      <div className="row wrap gap-12" style={{ alignItems: 'baseline' }}>
        <h2 className="h2 m-0">{title}</h2>
        {note ? <span className="muted fs-14">{note}</span> : null}
      </div>
      {rows.length ? (
        <ul aria-label={title} className="m-0" style={LIST}>
          {rows.map((x, i) => (
            <li key={i} className="row wrap gap-12" style={{ padding: '10px 16px', rowGap: 2, ...(i ? LINE : {}) }}>
              <span style={{ flex: '0 0 62px' }}>{at(x.at)}</span>
              <span className="break" style={{ flex: '0 1 150px', minWidth: 90 }}>
                {x.who || '–'}
              </span>
              <span className="break min-0" style={{ flex: '1 1 300px', order: 1 }}>
                {x.sev ? <span style={{ ...SEV[x.sev], marginRight: 8 }}>{sevWord[x.sev]}</span> : null}
                {x.obj ? (
                  <a href={vmHref(x.obj)} className="ink" style={{ textUnderlineOffset: 3 }}>
                    {x.what}
                  </a>
                ) : (
                  x.what
                )}
                {x.more ? <small className="block muted">{x.more}</small> : null}
              </span>
              <span style={{ order: 0 }}>
                <From by={x.by} />
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted m-0">Nothing in the last day.</p>
      )}
    </section>
  );
}

// ---------- Now

function Alerts({ rows, onIt }: { rows: LiveAlert[]; onIt: (a: LiveAlert) => void }) {
  return (
    <ul aria-label="What to look at" className="m-0" style={LIST}>
      {rows.map((a, i) => {
        const to = a.id === 'vms' ? '#Live/vms' : a.obj.startsWith('v:') ? vmHref(a.obj) : a.kind === 'backup' || a.kind === 'target' ? '#Live/backups' : a.cl ? clHref(a.cl) : '';
        return (
          <li key={a.id} className="row wrap gap-12" style={{ padding: '14px 16px', alignItems: 'flex-start', ...(i ? LINE : {}) }}>
            <span style={{ width: 78, flex: 'none' }}>
              <span style={SEV[a.sev]}>{sevWord[a.sev]}</span>
            </span>
            <div className="min-0" style={{ flex: '4 1 280px' }}>
              <b className="break">{a.title}</b>
              {a.more ? <small className="block muted break">{a.more}</small> : null}
              {a.seen ? (
                <small className="block" style={{ color: '#14532d' }}>
                  {a.seen.by} is on it since {at(a.seen.at)}
                </small>
              ) : a.ack ? (
                <small className="block muted">Acknowledged in the source</small>
              ) : null}
            </div>
            <div className="min-0" style={{ flex: '2 1 140px' }}>
              <span className="break">{a.cluster || a.name || '–'}</span>
              <small className="block muted">{a.env}</small>
            </div>
            <div style={{ flex: '0 0 74px' }}>
              {at(a.first)}
              <small className="block muted">{since(a.first)}</small>
            </div>
            <span style={{ flex: '0 0 76px' }}>
              <From by={a.by} />
            </span>
            <div className="row gap-8" style={{ flex: '0 0 212px', justifyContent: 'flex-end', marginLeft: 'auto' }}>
              {a.id === 'vms' ? null : (
                <button type="button" className="btn" onClick={() => onIt(a)} aria-label={(a.seen ? 'Leave: ' : 'I am on it: ') + a.title}>
                  {a.seen ? 'Leave it' : 'I am on it'}
                </button>
              )}
              {to ? (
                <a href={to} className="btn" aria-label={'Open: ' + a.title}>
                  Open
                </a>
              ) : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

function Now({ d, onIt }: { d: LiveNow; onIt: (a: LiveAlert) => void }) {
  const [view, setView] = useState('all'),
    [q, setQ] = useState(''),
    [old, setOld] = useState(false);
  const prod = (a: LiveAlert) => a.prod || a.env === 'Production',
    word = q.trim().toLowerCase(),
    list = d.alerts.filter((a) => (view === 'all' || (view === 'prod' ? prod(a) : a.mine)) && [a.title, a.more, a.cluster, a.name, a.env, a.words || ''].join(' ').toLowerCase().includes(word)),
    nProd = d.alerts.filter(prod).length,
    mine = d.alerts.filter((a) => a.mine).length,
    err = d.sources.filter((x) => x.err),
    kinds = ['Prism', 'vCenter', 'HYCU'].map((k): [string, number] => [k, d.sources.filter((x) => x.by === k).length]).filter((x) => x[1]),
    refused = d.sources.filter((x) => !x.err && Object.keys(x.no).length);
  if (!d.started) return null;
  return (
    <>
      <div style={GRID}>
        <Box k={d.admin ? 'To look at now' : 'To look at now, on your VMs'} v={String(d.alerts.length)} more={d.alerts.length ? `${nProd} of them in Production` : 'Nothing: all is well'} />
        {d.clusters ? (
          <Box
            k="Clusters"
            v={d.clusters.bad.length ? `${d.clusters.n - d.clusters.bad.length} of ${d.clusters.n} fine` : `All ${d.clusters.n} fine`}
            more={d.clusters.bad.length ? 'To look at: ' + d.clusters.bad.slice(0, 4).join(', ') : ''}
            to="#Live/clusters"
          />
        ) : null}
        {d.backups ? (
          <Box k="Backups, the last 24 hours" v={d.backups.failed ? `${d.backups.failed} failed` : 'None failed'} more={`of ${d.backups.n}, ${d.backups.runs} running now`} to="#Live/backups" />
        ) : null}
        {d.admin ? (
          <Box
            k="Sources"
            v={`${d.sources.length - err.length} of ${d.sources.length} answer`}
            more={err.length ? 'No answer: ' + err.map((x) => x.name).join(', ') : kinds.map(([k, n]) => `${n} ${k}`).join(', ')}
          />
        ) : null}
      </div>
      {refused.length ? (
        <p style={LOOK}>
          {refused.map((x) => `${x.name} did not give: ${Object.keys(x.no).join(', ')} (${Object.values(x.no)[0]})`).join(' ')} The account that reads it may need the role Prism Viewer.
        </p>
      ) : null}
      <div className="row wrap middle gap-12">
        <Tabs
          label="Which ones"
          on={view}
          put={setView}
          rows={[['all', `All, ${d.alerts.length}`], ['prod', `Production, ${nProd}`], ...(d.admin ? ([['mine', `Mine, ${mine}`]] as [string, string][]) : [])]}
        />
        <Find q={q} put={setQ} words="Search a cluster, a VM or a word" />
      </div>
      {list.length ? <Alerts rows={list} onIt={onIt} /> : <p className="muted m-0">{d.alerts.length ? 'Nothing here with these words.' : 'Nothing to look at.'}</p>}
      {d.old.length ? (
        <section aria-label="Old alerts" className="col gap-10">
          <p className="muted m-0 fs-14">
            {many(d.old.length, 'alert')} of the source {d.old.length === 1 ? 'is' : 'are'} open for more than a week.{' '}
            <button type="button" style={AS_LINK} aria-expanded={old} onClick={() => setOld(!old)}>
              {old ? 'Hide' : 'Show them'}
            </button>
          </p>
          {old ? <Alerts rows={d.old} onIt={onIt} /> : null}
        </section>
      ) : null}
      <Events rows={d.events} title="What just happened" note="Who changed what: the audit of Prism Central, the events of vCenter, the jobs of HYCU" />
    </>
  );
}

// ---------- the clusters

const LEVEL: Record<string, [string, CSSProperties]> = { bad: ['To look at', RED], warn: ['To look at', AMBER], ok: ['Fine', GREEN], '': ['Not read live', BLUE] };

function Clusters({ d }: { d: LiveClusters }) {
  const [q, setQ] = useState('');
  const rows = d.rows.filter((r) => [r.name, r.env, r.kind].join(' ').toLowerCase().includes(q.trim().toLowerCase()));
  return (
    <>
      <div className="row wrap middle gap-12">
        <p className="muted m-0" style={{ flex: '2 1 320px' }}>
          On ESXi the numbers come from vCenter, on AHV from Prism. What needs a look comes first.
        </p>
        <Find q={q} put={setQ} words="Search a cluster" />
      </div>
      {rows.length ? (
        <Table label="Clusters" cols={['Cluster', 'State', 'CPU', 'Memory', 'Storage', 'Its disks answer in', 'VMs', 'Numbers from']} min={960}>
          {rows.map((r) => (
            <tr key={r.id} style={LINE}>
              <td style={{ ...TD, width: '20%' }}>
                {r.alone ? (
                  <b className="break">{r.name}</b>
                ) : (
                  <a href={clHref(r.id)} className="ink w-600 break" style={{ textUnderlineOffset: 3 }}>
                    {r.name}
                  </a>
                )}
                <small className="block muted">{[r.kind, r.nodes ? many(r.nodes, 'node') : '', r.env].filter(Boolean).join(', ')}</small>
              </td>
              <td style={TD}>
                <span style={{ ...LEVEL[r.level][1], whiteSpace: r.state[0] && r.state[0] !== 'ok' ? 'normal' : 'nowrap' }}>{r.state[0] && r.state[0] !== 'ok' ? r.state[1] : LEVEL[r.level][0]}</span>
                {r.n ? <small className="block muted">{many(r.n, 'alert')}</small> : null}
              </td>
              <td style={TD}>
                <Part v={r.cpu} />
              </td>
              <td style={TD}>
                <Part v={r.mem} />
              </td>
              <td style={TD}>
                <Part v={r.sto} more={r.size ? `${room(r.used)} of ${room(r.size)}` : ''} warn={d.store[0] * 10} crit={d.store[1] * 10} />
              </td>
              <td style={TD}>
                {show.lat(r.lat)}
                {r.iops !== null && r.iops >= 0 ? (
                  <small className="block muted" style={{ whiteSpace: 'nowrap' }}>
                    {show.iops(r.iops)} a second
                  </small>
                ) : null}
              </td>
              <td style={TD}>{r.vms}</td>
              <td style={TD}>{r.by.length ? <From by={r.by.join(' ')} /> : '–'}</td>
            </tr>
          ))}
        </Table>
      ) : (
        <p className="muted m-0">{d.rows.length ? 'No cluster has this name.' : 'No cluster in Components yet.'}</p>
      )}
    </>
  );
}

const HOURS: [string, string][] = [
  ['1', '1 hour'],
  ['6', '6 hours'],
  ['24', '24 hours'],
  ['168', '7 days'],
  ['2160', '90 days'],
];

type ChartOf = { s: LiveOne['series']; k: string; title: string; by: string; now: string; more?: string; limit?: number; level?: string };
function Charts({ rows, hours, names }: { rows: ChartOf[]; hours: number; names: Record<string, string> }) {
  const [table, setTable] = useState(false),
    to = Date.now(),
    from = to - hours * 36e5;
  return (
    <>
      <div style={HALF}>
        {rows.map((c) => (
          <section key={c.title} aria-label={c.title} className="card col min-0" style={{ gap: 10, padding: '18px 20px' }}>
            <div className="row wrap middle gap-8">
              <h2 className="h2 m-0" style={{ fontSize: 18 }}>
                {c.title}
              </h2>
              {c.by ? <From by={c.by} /> : null}
            </div>
            <p className="m-0">
              <b style={{ fontSize: 19 }}>{c.now}</b> <span className="muted fs-14">{c.more}</span>
            </p>
            <Chart s={c.s} k={c.k} from={from} to={to} limit={c.limit} level={c.level} />
          </section>
        ))}
      </div>
      <button type="button" className="fs-14" style={{ ...AS_LINK, alignSelf: 'flex-start' }} aria-expanded={table} onClick={() => setTable(!table)}>
        {table ? 'Hide the numbers' : 'The numbers in a table'}
      </button>
      {table ? <Numbers s={rows[0].s} names={names} /> : null}
    </>
  );
}

const highest = (s: LiveOne['series'], k: string): string => {
  const i = s.f.indexOf(k) + 1,
    best = s.p.reduce<(number | null)[] | null>((a, p) => (p[i] !== null && (!a || (p[i] as number) > (a[i] as number)) ? p : a), null);
  return best ? `highest ${show[k](best[i])} at ${at(new Date(best[0] as number).toISOString())}` : '';
};
const over = (v: number | null | undefined, rule: number[] | undefined, by: number): string =>
  !rule || v === null || v === undefined || v < 0 ? '' : rule[1] && v >= rule[1] * by ? 'crit' : v >= rule[0] * by ? 'warn' : '';

function OneCluster({ d, ask, put, onIt, again }: { d: LiveOne; ask: Ask; put: (x: Partial<Ask>) => void; onIt: (a: LiveAlert) => void; again: () => void }) {
  const [q, setQ] = useState(''),
    n = d.now,
    r = d.room,
    esx = d.reads.some((x) => x.by === 'vCenter'),
    numbers = d.reads[0]?.by || '',
    disks = d.side || n,
    level = d.alerts.some((a) => a.sev === 'crit') || d.state[0] === 'bad' ? 'bad' : d.alerts.length || d.state[0] === 'warn' ? 'warn' : d.reads.length ? 'ok' : '',
    hosts = d.hosts.filter((h) => h.n.toLowerCase().includes(q.trim().toLowerCase())),
    rows: ChartOf[] = [
      { s: d.series, k: 'cpu', title: 'CPU', by: numbers, now: pct(n.cpu), more: highest(d.series, 'cpu'), limit: d.rules.hostCpu?.[0] * 10, level: over(n.cpu, d.rules.hostCpu, 10) },
      { s: d.series, k: 'mem', title: 'Memory', by: numbers, now: pct(n.mem), more: highest(d.series, 'mem'), limit: d.rules.hostMem?.[0] * 10, level: over(n.mem, d.rules.hostMem, 10) },
    ];
  const nutanix = d.beside || (numbers === 'Prism' ? d.series : null);
  if (nutanix)
    rows.push(
      { s: nutanix, k: 'lat', title: 'Its disks answer in', by: 'Prism', now: show.lat(disks.lat), more: highest(nutanix, 'lat') },
      { s: nutanix, k: 'iops', title: 'Reads and writes a second', by: 'Prism', now: show.iops(disks.iops), more: disks.bw >= 0 ? rate(disks.bw) : '' },
    );
  return (
    <>
      <div className="row wrap middle gap-10">
        {d.env ? <span style={BLUE}>{d.env}</span> : null}
        <span style={BLUE}>{d.kind}</span>
        <span style={LEVEL[level][1]}>{d.state[0] && d.state[0] !== 'ok' ? d.state[1] : LEVEL[level][0]}</span>
        <span className="muted fs-14">
          {d.reads.map((x) => `${x.by === 'vCenter' ? 'vCenter' : 'Prism Central'} ${x.name} read at ${x.at ? new Date(x.at).toLocaleTimeString('en-GB') : '–'}`).join(', ') ||
            'No source reads it live.'}
        </span>
      </div>
      {d.alerts.length ? <Alerts rows={d.alerts} onIt={onIt} /> : null}
      <Tabs label="How long" on={String(ask.hours)} put={(k) => put({ hours: Number(k) })} rows={HOURS} />
      <Charts rows={rows} hours={d.hours} names={{ cpu: 'CPU', mem: 'Memory', lat: 'Disks answer in', iops: 'Reads and writes a second', bw: 'Throughput', sto: 'Storage' }} />
      <div style={HALF}>
        {r && r.sto ? (
          <section aria-label="Storage" className="card col" style={{ gap: 12, padding: '18px 20px' }}>
            <div className="row wrap middle gap-8">
              <h2 className="h2 m-0" style={{ fontSize: 18 }}>
                {r.from === 'vCenter' ? 'Storage, seen by vCenter' : 'Storage, on the Nutanix disks'}
              </h2>
              <From by={r.from} />
            </div>
            <Part v={r.pct === null ? null : r.pct * 10} more={`${room(r.used)} of ${room(r.sto)}`} warn={d.store[0] * 10} crit={d.store[1] * 10} />
            <p className="muted m-0 fs-14">
              {room(r.free)} free{r.from === 'vCenter' ? ': the number to look at when you add a VM.' : ', copies included.'} {full(d.full)}
              {r.lost ? ` ${many(r.lost, 'datastore')} not shown to the account that reads vCenter.` : ''}
            </p>
          </section>
        ) : null}
        {r && r.phys ? (
          <section aria-label="On the Nutanix disks" className="card col" style={{ gap: 12, padding: '18px 20px' }}>
            <div className="row wrap middle gap-8">
              <h2 className="h2 m-0" style={{ fontSize: 18 }}>
                On the Nutanix disks
              </h2>
              <From by="Prism" />
            </div>
            <Part v={r.phys.pct === null ? null : r.phys.pct * 10} more={`${room(r.phys.used)} of ${room(r.phys.sto)}`} warn={d.store[0] * 10} crit={d.store[1] * 10} />
            <p className="muted m-0 fs-14">Every disk of the nodes, with the copies, after compression. {room(r.phys.free)} free.</p>
          </section>
        ) : null}
      </div>
      {d.stores.length ? (
        <Table label={esx ? 'Datastores' : 'Containers'} cols={[esx ? 'Datastore' : 'Container', 'Type', 'Used', 'VMs', 'From']} min={720}>
          {d.stores.map((s) => (
            <tr key={s.name} style={LINE}>
              <td style={{ ...TD, width: '26%' }} className="break">
                <b>{s.name}</b>
              </td>
              <td style={TD}>
                {s.type ? (s.disk !== null ? 'Container of Nutanix' : s.type + (s.shared === false ? ', disk of the host' : s.nas ? ', ' + s.nas : '')) : 'Container of Nutanix'}
                {s.rf ? `, RF ${s.rf}` : ''}
                {s.also.length ? <small className="block muted">Also on {s.also.join(', ')}</small> : null}
              </td>
              <td style={{ ...TD, width: '28%' }}>
                {s.ok ? (
                  <Part v={s.pct === null ? null : s.pct * 10} more={`${room(s.used)} of ${room(s.max)}`} warn={d.store[0] * 10} crit={d.store[1] * 10} />
                ) : (
                  <span style={RED}>Out of reach</span>
                )}
                {s.full !== null ? <small className="block muted">{full(s.full)}</small> : null}
              </td>
              <td style={TD}>{s.vms}</td>
              <td style={TD}>
                <From by={s.from || 'Prism'} />
              </td>
            </tr>
          ))}
        </Table>
      ) : null}
      {d.hosts.length ? (
        <section aria-label="Hosts" className="col gap-10 min-0">
          <div className="row wrap middle gap-12">
            <h2 className="h2 m-0">Hosts</h2>
            {d.hosts.length > 8 ? <Find q={q} put={setQ} words="Search a host" /> : null}
          </div>
          <Table label="Hosts" cols={['Host', 'State', 'CPU', 'Memory', 'Its VMs']} min={620}>
            {hosts.map((h) => (
              <tr key={h.id} style={LINE}>
                <td style={{ ...TD, width: '30%' }} className="break">
                  {h.n}
                </td>
                <td style={TD}>{h.state[0] ? <span style={h.state[0] === 'ok' ? GREEN : h.state[0] === 'warn' ? AMBER : RED}>{h.state[1]}</span> : '–'}</td>
                <td style={TD}>
                  <Part v={h.cpu} warn={d.rules.hostCpu[0] * 10} crit={d.rules.hostCpu[1] * 10} />
                </td>
                <td style={TD}>
                  <Part v={h.mem} warn={d.rules.hostMem[0] * 10} crit={d.rules.hostMem[1] * 10} />
                </td>
                <td style={TD}>{h.vms}</td>
              </tr>
            ))}
          </Table>
        </section>
      ) : null}
      <Events rows={d.events} title="What happened to it" />
      <Own d={d} again={again} />
    </>
  );
}

const OWNS: [string, string][] = [
  ['hostCpu', 'CPU of a host, %'],
  ['hostMem', 'Memory of a host, %'],
  ['store', 'Datastore or disks, %'],
];
/** The limits of one cluster, when those of everybody do not fit it. */
function Own({ d, again }: { d: LiveOne; again: () => void }) {
  const [r, setR] = useState<Record<string, number[]> | null>(null),
    [err, setErr] = useState('');
  const save = async (rules: Record<string, number[]>) => {
    setErr('');
    try {
      await call('PUT', `/api/admin/live/own/${d.id}`, { rules });
      setR(null);
      again();
    } catch (e) {
      setErr(why(e));
    }
  };
  const own = Object.keys(d.own).length > 0;
  if (!r)
    return (
      <p className="muted m-0 fs-14">
        {own ? 'This cluster has its own limits.' : 'Its limits are those of everybody.'}{' '}
        <button type="button" style={AS_LINK} onClick={() => setR(Object.fromEntries(OWNS.map(([k]) => [k, [...d.rules[k]]])))}>
          Change them for {d.name}
        </button>
      </p>
    );
  return (
    <section aria-label="Its own limits" className="card col gap-14">
      <h2 className="h2 m-0">The limits of {d.name}</h2>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {OWNS.map(([k, l]) => (
        <div key={k} className="row wrap middle gap-12">
          <span style={{ flex: '1 1 200px' }}>{l}</span>
          {(['A warning from', 'Critical from', 'For, in minutes'] as const).map((w, i) => (
            <label key={w} className="col gap-4 fs-14">
              {w}
              <input
                type="number"
                className="field"
                style={{ width: 110 }}
                min={0}
                max={i < 2 ? 100 : 240}
                value={r[k][i]}
                onChange={(e) => setR({ ...r, [k]: r[k].map((x, j) => (j === i ? Number(e.target.value) || 0 : x)) })}
              />
            </label>
          ))}
        </div>
      ))}
      <div className="row wrap gap-10">
        <button type="button" className="btn main" onClick={() => void save(r)}>
          Save
        </button>
        {own ? (
          <button type="button" className="btn" onClick={() => void save({})}>
            As everybody
          </button>
        ) : null}
        <button type="button" className="btn" onClick={() => setR(null)}>
          Cancel
        </button>
      </div>
    </section>
  );
}

// ---------- the VMs

function What({ x }: { x: LiveVm }) {
  if (x.alert)
    return (
      <>
        <span style={SEV[x.alert.sev]}>{x.alert.what}</span>
        <small className="block muted">Since {at(x.alert.first)}</small>
      </>
    );
  return (
    <>
      <span style={x.on ? (x.v ? GREEN : BLUE) : BLUE}>{x.on ? (x.v ? 'Fine' : 'No number yet') : 'Off'}</span>
      {x.last ? (
        <small className="block muted break" title={x.last.what}>
          {x.last.what.length > 70 ? x.last.what.slice(0, 68) + '…' : x.last.what}, {at(x.last.at)}
        </small>
      ) : null}
    </>
  );
}

function Vms({ d, ask, put }: { d: LiveVms; ask: Ask; put: (x: Partial<Ask>, wait?: boolean) => void }) {
  const n = d.n,
    view = ask.view || 'look',
    pages = Math.ceil(d.total / 100);
  return (
    <>
      <div style={GRID}>
        <Box k={d.admin ? 'VMs' : 'Your VMs'} v={n.all.toLocaleString('en-GB')} more={`${n.on} on, ${n.off} off`} />
        <Box k="To look at" v={String(n.look)} more="Slow, or short of something" />
        <Box k="Too big" v={String(n.big)} more="Never above 20% of their CPU in 7 days" />
        <Box k="Changed in the last day" v={String(n.changed)} more="Made, moved, turned off, resized" />
      </div>
      <div className="row wrap middle gap-12">
        <Tabs
          label="Which VMs"
          on={view}
          put={(k) => put({ view: k })}
          rows={[
            ['look', `To look at, ${n.look}`],
            ['all', `All, ${n.all}`],
            ['prod', `Production, ${n.prod}`],
            ...(d.admin ? ([['mine', `Mine, ${n.mine}`]] as [string, string][]) : []),
            ['big', `Too big, ${n.big}`],
          ]}
        />
        <Find q={ask.q} put={(q) => put({ q }, true)} words="Search a VM, an owner, an address or a cluster" />
      </div>
      {d.rows.length ? (
        <Table
          label="VMs"
          min={980}
          cols={[
            ['VM', 'name', ask, put],
            'What',
            ['CPU', 'cpu', ask, put],
            ['Memory', 'mem', ask, put],
            ['Its disks answer in', 'lat', ask, put],
            ['Network', 'net', ask, put],
            ['Where', 'cluster', ask, put],
            'From',
          ]}
        >
          {d.rows.map((x) => (
            <tr key={x.ref} style={LINE}>
              <td style={{ ...TD, width: '19%' }}>
                <a href={vmHref(x.ref)} className="ink w-600 break" style={{ textUnderlineOffset: 3 }}>
                  {x.n}
                </a>
                <small className="block muted break">{[x.env === 'No environment' ? '' : x.env, x.team].filter(Boolean).join(', ')}</small>
              </td>
              <td style={{ ...TD, width: '18%' }}>
                <What x={x} />
              </td>
              <td style={TD}>{x.on ? <Part v={val(x.v, 'cpu')} more={x.cpus ? `${x.cpus} vCPU` : ''} warn={900} crit={1001} /> : '–'}</td>
              <td style={TD}>{x.on ? <Part v={val(x.v, 'mem')} more={room(x.memory)} warn={950} crit={1001} /> : '–'}</td>
              <td style={TD}>
                {x.on ? <b style={x.alert?.k.includes('lat') ? { color: '#a3141b' } : { fontWeight: 500 }}>{show.lat(val(x.v, 'lat'))}</b> : '–'}
                {x.on && val(x.v, 'iops') !== null ? (
                  <small className="block muted" style={{ whiteSpace: 'nowrap' }}>
                    {show.iops(val(x.v, 'iops'))} a second
                  </small>
                ) : null}
              </td>
              <td style={{ ...TD, whiteSpace: 'nowrap' }}>{x.on ? rate(val(x.v, 'net')) : '–'}</td>
              <td style={TD} className="break">
                {x.cl ? (
                  <a href={clHref(x.cl)} className="ink" style={{ textUnderlineOffset: 3 }}>
                    {x.cluster}
                  </a>
                ) : (
                  x.cluster
                )}
                <small className="block muted break">{x.host}</small>
              </td>
              <td style={TD}>
                <From by={x.by} />
              </td>
            </tr>
          ))}
        </Table>
      ) : (
        <p className="muted m-0">
          {ask.q
            ? 'No VM here has these words.'
            : view === 'look'
              ? 'No VM is slow or short of anything.'
              : view === 'big'
                ? 'None. It takes 5 days of numbers to say so.'
                : d.admin
                  ? 'No VM here.'
                  : 'You own no VM: the owner in Prism Central, or a project with the name of your team.'}
        </p>
      )}
      {pages > 1 ? (
        <div className="row wrap middle gap-12">
          <button type="button" className="btn" disabled={!ask.page} onClick={() => put({ page: ask.page - 1 })}>
            Before
          </button>
          <span className="muted">
            {ask.page + 1} of {pages}
          </span>
          <button type="button" className="btn" disabled={ask.page + 1 >= pages} onClick={() => put({ page: ask.page + 1 })}>
            Next
          </button>
        </div>
      ) : null}
    </>
  );
}

// what is read now takes the place of the last look; whether it lasts is still said by the last look
const pick = (r?: { now: string | null; over: boolean }) => (r ? { now: r.now, over: r.over } : {});

function OneVm({ d, now, ask, put, onIt }: { d: LiveVmOne; now: LiveVmNow | null; ask: Ask; put: (x: Partial<Ask>) => void; onIt: (a: LiveAlert) => void }) {
  const live = now && now.v ? now : null,
    v = live ? live.v : d.v,
    g = (k: string) => val(v, k),
    reasons = d.reasons.map((r) => ({
      ...r,
      ...pick(live?.reasons?.find((x) => x.k === r.k)),
    })),
    slow = d.alerts.find((a) => a.kind === 'vm'),
    first = d.around[0],
    by = d.by || (d.h === 'ESXi' ? 'vCenter' : 'Prism'),
    // the number of now is the last point of the lines
    s = live && live.at && d.hours <= 24 ? { f: d.series.f, p: [...d.series.p, [new Date(live.at).getTime(), ...(v || []).map((x) => (x < 0 ? null : x))]] } : d.series;
  return (
    <>
      <div className="row wrap middle gap-10">
        {d.env && d.env !== 'No environment' ? <span style={BLUE}>{d.env}</span> : null}
        <span style={slow ? SEV[slow.sev] : d.on ? GREEN : BLUE}>{slow ? d.slow : d.on ? 'Fine' : 'Off'}</span>
        <span className="muted fs-14 break">
          {[d.cluster + (d.host ? `, ${d.host}` : ''), d.h, d.cpus ? `${d.cpus} vCPU` : '', d.memory ? room(d.memory) : '', d.nd ? many(d.nd, 'disk') : ''].filter(Boolean).join(', ')}.{' '}
          {d.team || d.owner ? `Owner: ${d.team || d.owner}. ` : ''}
          {d.on && d.on === true && d.v ? (live ? `Read now, at ${new Date(live.at).toLocaleTimeString('en-GB')}: every 20 seconds while this page is open.` : now?.err || '') : ''}
        </span>
      </div>
      {slow ? (
        <div style={{ ...LOOK, border: '1px solid #f0dc9b' }} className="col gap-4">
          <b>
            {slow.title
              .split(': ')
              .slice(1)
              .join(': ')
              .replace(/^./, (x) => x.toUpperCase())}{' '}
            since {at(slow.first)}
            {first ? `. At that time on ${d.cluster}: ${first.title}` : ''}
          </b>
          <span>
            {slow.more}.{d.same ? ` ${many(d.same, 'other VM')} of ${d.cluster} ${d.same === 1 ? 'has' : 'have'} the same.` : ` No other VM of ${d.cluster} has it.`}
            {d.around
              .slice(1)
              .map((x) => ` Also at ${at(x.at)}: ${x.title}.`)
              .join('')}
          </span>
          <span>
            <button type="button" style={AS_LINK} onClick={() => onIt(slow)}>
              {slow.seen ? `${slow.seen.by} is on it. Leave it` : 'I am on it'}
            </button>
          </span>
        </div>
      ) : null}
      {d.big !== null ? <p style={LOOK}>In 7 days this VM never went above {pct(d.big)} of its CPU: it could have fewer vCPU.</p> : null}
      <Tabs label="How long" on={String(ask.hours)} put={(k) => put({ hours: Number(k) })} rows={HOURS} />
      <Charts
        hours={d.hours}
        names={{
          cpu: 'CPU',
          mem: 'Memory',
          lat: 'Disks answer in',
          iops: 'Reads and writes a second',
          bw: 'Disks',
          net: 'Network',
          ready: 'Waits for a processor',
          back: 'Memory taken back',
          drop: 'Lost packets',
        }}
        rows={[
          {
            s,
            k: 'lat',
            title: 'Its disks answer in',
            by,
            now: show.lat(g('lat')),
            more: g('iops') === null ? '' : `${show.iops(g('iops'))} reads and writes a second`,
            limit: d.rules.vmLat[0] * 1000,
            level: slow && d.slow === 'Slow disks' ? slow.sev : '',
          },
          { s, k: 'cpu', title: 'CPU', by, now: pct(g('cpu')), more: d.cpus ? `of ${d.cpus} vCPU` : '', limit: d.rules.vmCpu[0] * 10, level: over(g('cpu'), d.rules.vmCpu, 10) },
          { s, k: 'mem', title: 'Memory', by, now: pct(g('mem')), more: d.memory ? `of ${room(d.memory)}` : '', limit: d.rules.vmMem[0] * 10, level: over(g('mem'), d.rules.vmMem, 10) },
          { s, k: 'net', title: 'Network', by, now: rate(g('net')), more: 'in and out' },
        ]}
      />
      {reasons.length ? (
        <section aria-label="What could slow it" className="col gap-10 min-0">
          <h2 className="h2 m-0">What could slow it</h2>
          <ul className="m-0" style={LIST}>
            {reasons.map((r, i) => (
              <li key={r.k} className="row wrap gap-12" style={{ padding: '10px 16px', rowGap: 2, alignItems: 'baseline', ...(i ? LINE : {}) }}>
                <span style={{ flex: '2 1 240px' }}>{r.what}</span>
                <span style={{ flex: '0 0 92px' }}>{r.now === null ? <span className="muted">Not said</span> : r.yes || r.over ? <b style={{ color: '#a3141b' }}>{r.now}</b> : r.now}</span>
                <span className="muted fs-14" style={{ flex: '1 1 130px' }}>
                  A warning above {r.limit}
                </span>
                <span style={{ flex: '0 0 auto' }}>{r.now === null ? '–' : <span style={r.yes ? RED : r.over ? AMBER : GREEN}>{r.yes ? 'Yes' : r.over ? 'At this moment' : 'No'}</span>}</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {live && live.disks.length ? (
        <Table label="Its disks" cols={['Disk', 'Size', 'Reads and writes', 'Answers in']} min={460}>
          {live.disks.map((x) => (
            <tr key={x.n} style={LINE}>
              <td style={TD}>{x.n}</td>
              <td style={TD}>{room(x.size)}</td>
              <td style={TD}>{x.iops < 0 ? '–' : show.iops(x.iops) + ' a second'}</td>
              <td style={TD}>{x.iops >= 20 && x.lat >= d.rules.vmLat[0] * 1000 ? <b style={{ color: '#a3141b' }}>{show.lat(x.lat)}</b> : show.lat(x.lat)}</td>
            </tr>
          ))}
        </Table>
      ) : null}
      {d.backup ? (
        <p className="m-0">
          <span style={FROM.HYCU}>HYCU</span> {d.backup.prot ? `Its policy is ${d.backup.policy || 'set'}. ` : 'It has no policy. '}
          {d.backup.good ? `Its last good backup: ${at(d.backup.good)}, ${since(d.backup.good)} ago.` : 'No good backup is known.'}
        </p>
      ) : null}
      <Events rows={d.events} title="What happened to it" />
      <div className="row wrap gap-10">
        <button type="button" className="btn main" onClick={() => openVm(d.ref)}>
          Its VM page
        </button>
        {d.cl ? (
          <a href={clHref(d.cl)} className="btn">
            {d.cluster}
          </a>
        ) : null}
      </div>
    </>
  );
}

// ---------- the backups

function Backups({ d }: { d: LiveBackups }) {
  const [view, setView] = useState(''),
    [q, setQ] = useState('');
  if (!d.has)
    return (
      <p className="muted m-0">
        No HYCU is read yet.{' '}
        {d.admin ? (
          <>
            Add it in <a href="#LiveAdmin">Administration, Live monitoring</a>. The copies made by Nutanix are in <a href="#Backups">Backup and replication</a>.
          </>
        ) : null}
      </p>
    );
  const none = d.vms.filter((v) => !v.prot),
    late = d.vms.filter((v) => v.late),
    on = view || (d.failed.length ? 'failed' : d.runs.length ? 'runs' : 'vms'),
    word = q.trim().toLowerCase(),
    vms = d.vms.filter((v) => [v.n, v.env, v.policy].join(' ').toLowerCase().includes(word)),
    free = d.targets.filter((t) => t.on && t.size && t.used !== null).reduce((n, t) => n + (t.size || 0) - (t.used || 0), 0),
    vm = (x: { n: string; ref: string; env: string }) => (
      <>
        {x.ref ? (
          <a href={vmHref(x.ref)} className="ink w-600 break" style={{ textUnderlineOffset: 3 }}>
            {x.n}
          </a>
        ) : (
          <b className="break">{x.n}</b>
        )}
        <small className="block muted">{x.env === 'No environment' ? '' : x.env}</small>
      </>
    ),
    good = (x: { good: string; late: boolean; asked: number }) => (
      <>
        {x.good ? at(x.good) : 'None known'}
        <span className="block" style={{ marginTop: 3 }}>
          {x.late ? <span style={RED}>{x.good ? `${since(x.good)}, asks for ${x.asked} h` : `asks for ${x.asked} h`}</span> : x.good && x.asked ? <span style={GREEN}>In time</span> : null}
        </span>
      </>
    );
  return (
    <>
      <span className="muted fs-14">{d.hycu.map((x) => `HYCU ${x.name}${x.ver ? ', version ' + x.ver : ''}, read at ${x.at ? new Date(x.at).toLocaleTimeString('en-GB') : '–'}`).join('; ')}</span>
      <div style={GRID}>
        <Box k="Running now" v={many(d.counts?.runs || 0, 'job')} more={d.counts?.waits ? (d.counts.waits === 1 ? '1 waits for its turn' : `${d.counts.waits} wait for their turn`) : ''} />
        <Box k="Failed, the last 24 hours" v={String(d.counts?.failed || 0)} more={`of ${d.counts?.n || 0} backups`} />
        <Box k="VMs with no policy" v={String(none.length)} more={none.length ? `${none.filter((v) => v.env === 'Production').length} in Production` : ''} />
        {d.admin ? (
          <Box
            k="Room on the targets"
            v={room(free)}
            more={d.targets
              .filter((t) => t.level === 'crit' || t.bad)
              .map((t) => `${t.n} ${t.bad ? 'is not well' : 'is ' + t.pct + '% full'}`)
              .join(', ')}
          />
        ) : (
          <Box k="Late" v={String(late.length)} more="No good backup in the time their environment asks for" />
        )}
      </div>
      <div className="row wrap middle gap-12">
        <Tabs
          label="Backups"
          on={on}
          put={setView}
          rows={[
            ['runs', `Running, ${d.runs.length}`],
            ['failed', `Failed, ${d.failed.length}`],
            ['vms', `Every VM, ${d.vms.length}`],
            ...(d.admin ? ([['targets', `Targets, ${d.targets.length}`]] as [string, string][]) : []),
          ]}
        />
        {on === 'vms' ? <Find q={q} put={setQ} words="Search a VM or a policy" /> : null}
      </div>
      {on === 'runs' ? (
        d.runs.length ? (
          <Table label="Running" cols={['VM', 'What it does', 'How far', 'Began']} min={640}>
            {d.runs.map((x) => (
              <tr key={x.id} style={LINE}>
                <td style={{ ...TD, width: '24%' }}>{x.vm ? vm({ n: x.vm, ref: x.ref, env: '' }) : '–'}</td>
                <td style={TD} className="break">
                  {[x.kind || x.title, x.policy ? 'policy ' + x.policy : ''].filter(Boolean).join(', ')}
                </td>
                <td style={{ ...TD, width: '30%' }}>
                  {x.st === 'waits' ? (
                    <span style={BLUE}>Waits for its turn</span>
                  ) : x.far !== null ? (
                    <Part v={x.far * 10} more={x.size ? room(x.size) : ''} warn={9999} crit={9999} />
                  ) : (
                    <span style={BLUE}>Running</span>
                  )}
                </td>
                <td style={TD}>
                  {at(x.at)}
                  <small className="block muted">{since(x.at)}</small>
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <p className="muted m-0">No job is running.</p>
        )
      ) : on === 'failed' ? (
        d.failed.length ? (
          <Table label="Failed" cols={['VM', 'Policy', 'Last good backup', 'Why, in the words of HYCU']} min={720}>
            {d.failed.map((x) => (
              <tr key={x.n + x.at} style={LINE}>
                <td style={{ ...TD, width: '24%' }}>{vm(x)}</td>
                <td style={TD}>{x.policy || '–'}</td>
                <td style={TD}>{good(x)}</td>
                <td style={TD} className="break">
                  {x.why || 'HYCU gives no reason here'}
                  <small className="block muted">Failed at {at(x.at)}</small>
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <p className="muted m-0">The last backup of each VM is good.</p>
        )
      ) : on === 'targets' ? (
        <Table label="Targets" cols={['Target', 'Kind', 'Used', 'State']} min={620}>
          {d.targets.map((t) => (
            <tr key={t.src + t.id} style={LINE}>
              <td style={{ ...TD, width: '26%' }} className="break">
                <b>{t.n}</b>
              </td>
              <td style={TD}>{t.kind || '–'}</td>
              <td style={{ ...TD, width: '32%' }}>
                {t.pct === null ? 'Not said by HYCU' : <Part v={t.pct * 10} more={`${room(t.used)} of ${room(t.size)}`} warn={d.store[0] * 10} crit={d.store[1] * 10} />}
              </td>
              <td style={TD}>
                <span style={!t.on ? BLUE : t.bad || t.level === 'crit' ? RED : t.level === 'warn' ? AMBER : GREEN}>
                  {!t.on ? 'Not used' : t.bad ? 'Not well' : t.pct !== null && t.pct >= 100 ? 'Full' : t.level ? 'Almost full' : 'Fine'}
                </span>
                {t.why ? <small className="block muted break">{t.why}</small> : null}
              </td>
            </tr>
          ))}
        </Table>
      ) : vms.length ? (
        <Table label="Every VM" cols={['VM', 'Policy', 'Last good backup', 'HYCU says']} min={680}>
          {vms.slice(0, 500).map((x) => (
            <tr key={x.src + x.n + x.ref} style={LINE}>
              <td style={{ ...TD, width: '30%' }}>{vm(x)}</td>
              <td style={TD}>{x.prot ? x.policy || 'Yes' : <span style={AMBER}>No policy</span>}</td>
              <td style={TD}>{x.prot || x.good ? good(x) : '–'}</td>
              <td style={TD}>
                {!x.prot ? (
                  '–'
                ) : (
                  <span style={x.comp === 'GREEN' ? GREEN : x.comp === 'RED' ? RED : x.comp === 'YELLOW' ? AMBER : BLUE}>
                    {x.comp === 'GREEN' ? 'As its policy asks' : x.comp === 'RED' || x.comp === 'YELLOW' ? 'Not as its policy asks' : 'Not known'}
                  </span>
                )}
              </td>
            </tr>
          ))}
        </Table>
      ) : (
        <p className="muted m-0">{word ? 'No VM here has these words.' : 'HYCU knows none of these VMs.'}</p>
      )}
      <p className="muted m-0 fs-14">Reading only: nothing is started, stopped or restored from here.</p>
    </>
  );
}

// ---------- the past

function History({ d, ask, put }: { d: LivePast; ask: Ask; put: (x: Partial<Ask>, wait?: boolean) => void }) {
  return (
    <>
      <div className="row wrap middle gap-12">
        <Tabs
          label="How long"
          on={String(ask.days)}
          put={(k) => put({ days: Number(k) })}
          rows={[
            ['1', '24 hours'],
            ['7', '7 days'],
            ['30', '30 days'],
            ['90', '90 days'],
          ]}
        />
        <Tabs
          label="What"
          on={ask.what}
          put={(k) => put({ what: k })}
          rows={[
            ['all', 'All'],
            ['alerts', 'Alerts'],
            ['events', 'Who changed what'],
          ]}
        />
        <Find q={ask.q} put={(q) => put({ q }, true)} words="Search a cluster, a VM, a person or a word" />
      </div>
      {d.rows.length ? (
        <Table label="History" cols={['At', 'What', 'Who', 'Where', 'From']} min={760}>
          {d.rows.map((x, i) => (
            <tr key={i} style={LINE}>
              <td style={{ ...TD, whiteSpace: 'nowrap', width: 120 }}>{new Date(x.at).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</td>
              <td style={TD} className="break">
                {x.sev ? <span style={{ ...SEV[x.sev], marginRight: 8 }}>{sevWord[x.sev]}</span> : null}
                {x.what}
                <small className="block muted break">
                  {[x.alert ? (x.end ? `Over at ${at(x.end)}, after ${since(x.at, new Date(x.end).getTime())}` : 'Still there') : '', x.more].filter(Boolean).join('. ')}
                </small>
              </td>
              <td style={{ ...TD, width: '14%' }} className="break">
                {x.who || '–'}
              </td>
              <td style={{ ...TD, width: '16%' }} className="break">
                {x.obj ? (
                  <a href={vmHref(x.obj)} className="ink" style={{ textUnderlineOffset: 3 }}>
                    {x.name}
                  </a>
                ) : (
                  x.name || x.cluster || '–'
                )}
              </td>
              <td style={TD}>
                <From by={x.by} />
              </td>
            </tr>
          ))}
        </Table>
      ) : (
        <p className="muted m-0">Nothing here in this time.</p>
      )}
      {d.total > d.rows.length ? (
        <p className="muted m-0 fs-14">
          The newest {d.rows.length} of {d.total.toLocaleString('en-GB')}. Search for a word to see the others.
        </p>
      ) : null}
    </>
  );
}
