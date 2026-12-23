import { useState } from 'react';
import { AccessCard } from '../accesscard';
import { Shell, type ShellVals } from '../app/Shell';
import { call } from '../core/api';
import { copyText } from '../core/browser';
import { agoText } from '../core/dates';
import { ALERT, AMBER, BLUE, CODE, GREEN, LOOK, RED, SEG, SEGB, TABLE, TD, TH, day, why } from '../core/library';
import { type KubeList, type KubeNode, type KubeOne, type KubeRow, type Level, forWhom, gb, many, poolName, range, scaler, split, totals, vm } from '../core/nkp';
import { Base } from '../core/page';
import { mapHref } from '../core/router';
import { S, set } from '../core/state';
import { Change, Changes, GoUp, NewCluster, NewPool, Nodes as NodesOf } from '../kubechange';

// 2.7a (Jerem, 23 December 2026, 07:58: "NKP" first). Samples 1 and 2 of demo-2.7. 2.7b: what changes them (kubechange.tsx).
// #Kubernetes: the clusters. #Kubernetes/<cluster>/<tab>: one of them.
type Tab = 'pools' | 'nodes' | 'spaces' | 'upgrade';
type St = { all: KubeList | null; one: KubeOne | null; err: string; at: string; tab: Tab; busy: boolean; said: string; own: string; more: string };
// 2.7b: #Kubernetes/new, first, change/<id>: pages of their own. #Kubernetes/<cluster>/change/<pool>, newpool, goup: what changes it.
const OWN = ['new', 'first', 'change'],
  CHANGES = ['change', 'newpool', 'goup'];
const here = (): { at: string; tab: Tab; own: string; more: string } => {
  const [, at, tab, last] = location.hash.slice(1).split('/').map(decodeURIComponent);
  if (OWN.includes(at)) return { at: '', tab: 'pools', own: at, more: tab || '' };
  return { at: at || '', tab: (['nodes', 'spaces', 'upgrade'].includes(tab) ? tab : 'pools') as Tab, own: CHANGES.includes(tab) ? tab : '', more: last || '' };
};
const href = (id: string, tab: Tab = 'pools') => `#Kubernetes/${encodeURIComponent(id)}${tab === 'pools' ? '' : '/' + tab}`;

export class Kubernetes extends Base<St> {
  state: St = { all: null, one: null, err: '', busy: false, said: '', ...here() };
  timer = 0;
  renderVals() {
    return {};
  }
  moved = () => {
    if (!location.hash.startsWith('#Kubernetes')) return;
    const to = here(),
      same = to.at === this.state.at;
    if (same) this.setState(to, () => !to.at && !to.own && void this.load());
    else this.setState({ ...to, one: null, err: '', said: '' }, () => void this.load());
  };
  componentDidMount() {
    window.addEventListener('hashchange', this.moved);
    void this.load();
    this.timer = window.setInterval(() => document.visibilityState === 'visible' && !this.state.busy && void this.load(true), 60000); // the nodes are read every minute
  }
  componentWillUnmount() {
    window.removeEventListener('hashchange', this.moved);
    clearInterval(this.timer);
  }
  load = async (quiet = false) => {
    const { at, own } = here();
    if (!at && own) return;
    try {
      if (at) {
        const one = await call('GET', `/api/kubernetes/one?ref=${encodeURIComponent(at)}`, undefined, quiet);
        if (here().at === at) this.setState({ one, err: '' });
      } else {
        const all = await call('GET', '/api/kubernetes', undefined, quiet);
        if (!here().at) this.setState({ all, err: '' });
      }
    } catch (e) {
      if (!quiet) this.setState({ err: why(e) });
    }
  };
  read = async () => {
    this.setState({ busy: true, err: '', said: '' });
    try {
      const r = await call('POST', '/api/kubernetes/read', { ref: here().at });
      this.setState({ said: r.bad.length ? '' : 'Read now', err: r.bad.join(' ') });
      await this.load();
    } catch (e) {
      this.setState({ err: why(e) });
    } finally {
      this.setState({ busy: false });
    }
  };
  add = async () => {
    try {
      const r = await call('POST', '/api/kubernetes/add', { ref: here().at });
      location.hash = href(r.id);
    } catch (e) {
      this.setState({ err: why(e) });
    }
  };
  render() {
    const { all, one, err, at, tab, busy, said, own, more } = this.state,
      v = this.common() as unknown as ShellVals,
      full = S.role === 'Admin' || !!all?.full || !!one?.source,
      now = (t: string) => (
        <>
          {full ? (
            <button type="button" className="btn" disabled={busy} onClick={() => void this.read()}>
              {busy ? 'Reading…' : 'Read now'}
            </button>
          ) : null}
          <span className="muted fs-14" role="status">
            {said || (t ? 'Nodes read ' + agoText(t).toLowerCase() : '')}
          </span>
        </>
      );
    return (
      <Shell area="user" page="Kubernetes" v={v}>
        <div className="grow border-box col gap-18 min-0" style={{ padding: '28px' }}>
          <div>
            {at || own ? (
              <a href={at && own ? href(at) : '#Kubernetes'} className="fs-14">
                Kubernetes{at && own && one ? ', ' + one.name : ''}
              </a>
            ) : null}
            <h1 className="h1 break">{titleOf(at, own, more, one)}</h1>
          </div>
          {err ? (
            <p role="alert" style={ALERT}>
              {err}
            </p>
          ) : null}
          {!at && own === 'change' ? <Change key={more} id={more} /> : !at && own ? <NewCluster key={own} first={own === 'first'} /> : null}
          {at && own && one ? own === 'change' ? <NodesOf key={more} x={one} pool={more} /> : own === 'newpool' ? <NewPool x={one} /> : <GoUp x={one} /> : null}
          {at && own ? null : at ? one ? <Cluster x={one} tab={tab} now={now(one.at)} add={this.add} /> : err ? null : <p className="muted">Reading…</p> : null}
          {at || own ? null : all ? <List all={all} now={now(newestAt(all.rows))} /> : err ? null : <p className="muted">Reading…</p>}
        </div>
      </Shell>
    );
  }
}

const titleOf = (at: string, own: string, more: string, one: KubeOne | null): string =>
  !at
    ? own === 'new'
      ? 'New NKP cluster'
      : own === 'first'
        ? 'First NKP cluster'
        : own === 'change'
          ? 'Change'
          : 'Kubernetes'
    : own === 'change'
      ? `Change ${more === 'control' ? 'the control plane' : 'the pool ' + more}`
      : own === 'newpool'
        ? 'New pool'
        : own === 'goup'
          ? `Upgrade ${one?.name || ''}`
          : one?.name || 'Cluster';
const newestAt = (rows: KubeRow[]): string =>
  rows
    .map((r) => r.at)
    .filter(Boolean)
    .sort()
    .pop() || '';
const CHIPS: Record<Level, typeof GREEN> = { ok: GREEN, info: BLUE, warn: AMBER, bad: RED, off: BLUE };
const BOX = { padding: '14px 18px', gap: 4, minWidth: 0 },
  GRID = { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 14 },
  WRAP = { overflowX: 'auto' as const, border: '1px solid var(--line)', borderRadius: 16 },
  LINE = { borderTop: '1px solid var(--line)' };

function Box({ k, v, more, mono }: { k: string; v: string; more?: string; mono?: boolean }) {
  return (
    <div className="card col" style={BOX}>
      <span className="muted fs-14">{k}</span>
      <b className={'break' + (mono ? ' mono' : '')} style={{ fontSize: mono ? 15 : 17 }}>
        {v}
      </b>
      {more ? <span className="muted fs-14 break">{more}</span> : null}
    </div>
  );
}

// ---------- the list (sample 1)

function List({ all, now }: { all: KubeList; now: React.ReactNode }) {
  const [q, setQ] = useState('');
  const words = q.trim().toLowerCase().split(/\s+/),
    rows = all.rows.filter((r) => words.every((w) => [r.name, r.env, r.team, r.nkp, r.k8s, r.on.join(' '), r.by, r.names].join(' ').toLowerCase().includes(w))),
    t = totals(all.rows);
  return (
    <>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        The Kubernetes clusters you may see, those of Nutanix Kubernetes Platform (NKP) first. The state of their nodes is read every minute.
      </p>
      {all.again.length ? <Again names={all.again} yaml={all.yaml} /> : null}
      <div className="row wrap middle gap-12">
        <input
          aria-label="Search"
          placeholder="Search a cluster, a node or an address"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="field"
          style={{ flex: '1 1 280px', width: 'auto' }}
          data-lpignore="true"
        />
        {all.new ? (
          <a href={all.rows.some((r) => r.boss) ? '#Kubernetes/new' : '#Kubernetes/first'} className="btn main">
            New cluster
          </a>
        ) : null}
        {now}
      </div>
      {all.rows.length ? (
        <div style={{ ...GRID, gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))' }}>
          <Box k="Clusters" v={String(all.rows.length)} more={t.bosses ? `${t.bosses} manage${t.bosses === 1 ? 's' : ''} others` : 'None manages others'} />
          <Box k="Nodes" v={String(t.all)} more={t.all ? (t.all === t.ready ? 'All ready' : `${t.ready} ready`) : ''} />
          <Box k="To upgrade" v={String(t.old)} more={t.newest ? `NKP ${t.newest} is available` : 'None is behind its management cluster'} />
          <Box k="To look at" v={t.bad.length ? many(t.bad.length, 'cluster') : 'None'} more={t.bad[0] ? `${t.bad[0].name}: ${t.bad[0].st[1].toLowerCase()}` : 'No node is down'} />
        </div>
      ) : (
        <p className="muted m-0">
          {!all.full ? (
            'No cluster is given to your team yet.'
          ) : (
            <>
              No cluster yet. Add your management cluster of NKP in <a href="#Security">Security</a>, Sources: the ones it manages come with it.
            </>
          )}
        </p>
      )}
      {all.rows.length && !rows.length ? <p className="muted m-0">Nothing has this name or this address.</p> : null}
      {rows.length ? (
        <div style={WRAP}>
          <table aria-label="Clusters" style={{ ...TABLE, minWidth: 760 }}>
            <thead>
              <tr>
                {['Cluster', 'NKP', 'Kubernetes', 'Nodes', 'Runs on', 'State'].map((h) => (
                  <th key={h} scope="col" className="muted w-500" style={TH}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} style={LINE}>
                  <td style={TD}>
                    <a href={href(r.id)} className="ink w-600" style={{ textUnderlineOffset: 3 }}>
                      {r.name}
                    </a>
                    <small className="block muted">
                      {[r.boss ? 'Management cluster' : '', r.env, r.team ? 'team ' + r.team : '', r.comp ? '' : 'not in Components'].filter(Boolean).join(', ') || r.desc}
                    </small>
                  </td>
                  <td style={TD}>{r.nkp || (r.is ? 'Yes' : '—')}</td>
                  <td style={TD}>{r.k8s || '—'}</td>
                  <td style={TD}>
                    {r.nodes[0] || '—'}
                    <small className="block muted">{split(r.nodes)}</small>
                  </td>
                  <td style={TD}>{r.on.join(', ') || '—'}</td>
                  <td style={TD}>
                    <span style={CHIPS[r.st[0]]}>{r.st[1]}</span>
                    {r.since ? <small className="block muted">Since {day(r.since)}</small> : null}
                    {r.n > 1 ? <small className="block muted">and {r.n - 1} more to look at</small> : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      <Changes rows={all.changes || []} />
      {all.new && all.rows.some((r) => r.boss) && S.role === 'Admin' ? (
        <p className="muted m-0 fs-14">
          Another management cluster: <a href="#Kubernetes/first">make it from this server</a>.
        </p>
      ) : null}
    </>
  );
}

/** The read only account of a cluster was made before 2.7a: it needs the new lines of its YAML, once. */
function Again({ names, yaml }: { names: string[]; yaml: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div style={LOOK} className="col gap-10">
      <span>
        <b>{names.join(' and ')}: one step, once.</b> The read only account may not list the machines of NKP yet. Copy the file, save it as itfactory-security-read.yaml, apply it there with kubectl,
        then Read now. The token does not change.
      </span>
      <span className="row wrap gap-8">
        <button type="button" className="btn" onClick={() => copyText(yaml, 'The file')}>
          Copy the file
        </button>
        <button type="button" className="btn" onClick={() => copyText('kubectl apply -f itfactory-security-read.yaml', 'The command')}>
          Copy the command
        </button>
        <button type="button" className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? 'Hide it' : 'Show it'}
        </button>
      </span>
      {open ? (
        <pre tabIndex={0} aria-label="The file to apply" style={{ ...CODE, maxHeight: 320, overflow: 'auto' }}>
          {yaml}
        </pre>
      ) : null}
    </div>
  );
}

// ---------- one cluster (sample 2)

function Cluster({ x, tab, now, add }: { x: KubeOne; tab: Tab; now: React.ReactNode; add: () => void }) {
  const admin = S.role === 'Admin',
    dead = x.nodes[0] - x.nodes[1],
    ready = x.nodes[0] ? (dead ? `${x.nodes[1]} of ${x.nodes[0]} nodes ready` : `${many(x.nodes[0], 'node')} ready`) : '',
    known = x.read.own || x.read.man,
    tabs: [Tab, string][] = [
      ['pools', `Node pools, ${x.pools.length}`],
      ['nodes', `Nodes, ${x.list.length}`],
    ];
  if (x.read.own && x.source) tabs.push(['spaces', `Namespaces, ${x.spaces.length}`]);
  if (x.plan || x.held.length) tabs.push(['upgrade', 'Upgrade']);
  const at = tabs.some(([k]) => k === tab) ? tab : 'pools';
  return (
    <>
      <div className="row wrap middle gap-8">
        {x.env ? <span style={BLUE}>{x.env}</span> : null}
        {x.boss ? <span style={BLUE}>Management cluster</span> : null}
        {ready ? <span style={dead ? RED : GREEN}>{ready}</span> : null}
        {x.newer ? <span style={BLUE}>{x.newer} is available</span> : null}
      </div>
      <div className="row wrap middle gap-10">
        {x.comp ? (
          <a href={'#CompPage/' + x.id} className="btn">
            Its component
          </a>
        ) : null}
        {x.comp ? (
          <a href={mapHref(x.id)} className="btn">
            On the map
          </a>
        ) : null}
        {x.can?.upgrade ? (
          <a href={`#Kubernetes/${encodeURIComponent(x.id)}/goup`} className="btn main">
            Upgrade to {x.newer}
          </a>
        ) : null}
        {x.can?.nodes ? (
          <a href={`#Kubernetes/${encodeURIComponent(x.id)}/newpool`} className="btn">
            New pool
          </a>
        ) : null}
        <a href="#MySecrets" className="btn">
          My kubeconfig files
        </a>
        {now}
      </div>
      {x.todo.length ? (
        <section aria-label="To look at" className="col gap-8">
          {x.todo.map((t) => (
            <p key={t.t} className="m-0 col gap-2" style={t.lv === 'bad' ? ALERT : t.lv === 'warn' ? LOOK : { ...LOOK, background: 'var(--pick)', color: 'var(--ink)' }}>
              <b>
                {t.t}
                {t.since ? `, since ${day(t.since)}` : ''}
              </b>
              {t.more ? <span className="break fs-15">{t.more}</span> : null}
            </p>
          ))}
        </section>
      ) : null}
      {!x.comp && admin ? (
        <p className="m-0 row wrap middle gap-10">
          <span className="muted">Not in Components: no team, no map, no account of its own.</span>
          <button type="button" className="btn" onClick={add}>
            Add it to Components
          </button>
        </p>
      ) : null}
      {x.can?.why ? <p className="m-0 muted fs-15">{x.can.why}</p> : null}
      {known ? <Facts x={x} /> : <p className="muted m-0">Nothing reads this cluster yet: add it in Security, Sources, with its read only account.</p>}
      {x.read.man && !x.read.own && admin ? (
        <p className="m-0 muted fs-15">
          Its nodes come from {x.bossName}. For their CPU and memory, its pods and its namespaces, add {x.name} itself in <a href="#Security">Security</a>, Sources.
        </p>
      ) : null}
      {known ? (
        <>
          <div role="group" aria-label="Show" style={SEG}>
            {tabs.map(([k, l]) => (
              <a key={k} href={href(x.id, k)} aria-current={at === k ? 'true' : undefined} className="row middle ink" style={{ ...SEGB(at === k), textDecoration: 'none' }}>
                {l}
              </a>
            ))}
          </div>
          {at === 'pools' ? <Pools x={x} /> : at === 'nodes' ? <Nodes x={x} /> : at === 'spaces' ? <Spaces x={x} /> : <Upgrade x={x} />}
        </>
      ) : null}
      {x.comp ? <AccessCard kind="c" id={x.id} /> : null}
    </>
  );
}

function Facts({ x }: { x: KubeOne }) {
  const lb = x.lb,
    odd = x.projects.length > 1,
    [first] = x.projects;
  return (
    <div style={GRID}>
      <Box k="Version" v={[x.nkp ? 'NKP ' + x.nkp : '', x.k8s ? 'Kubernetes ' + x.k8s : ''].filter(Boolean).join(', ') || 'Not known'} more={x.image} />
      {x.host ? <Box k="Address of the API" v={x.host} mono more={x.hostIn ? `In Network: ${x.hostIn}` : x.cni ? `Network of the pods: ${x.cni}` : ''} /> : null}
      {lb ? (
        <Box
          k="Load balancer addresses"
          mono={!!lb.ranges.length}
          v={lb.ranges.map(range).join(', ') || addresses(lb.used || 0)}
          more={lb.total ? (lb.used === null ? addresses(lb.total) : `${lb.used} of ${lb.total} used`) : 'Used now'}
        />
      ) : null}
      {x.bossName ? <Box k="Managed by" v={x.bossName === x.name ? 'Itself' : x.bossName} more={x.ws ? `Workspace ${x.ws}` : ''} /> : null}
      {first || x.project ? (
        <Box
          k="In Prism Central"
          v={`Project ${(first && first[0]) || x.project || 'none'}`}
          more={odd ? `Look: its nodes are in ${x.projects.length} projects, NKP 2.19 wants one` : first ? `${first[1]} of ${x.nodes[0]} nodes are in it` : x.pc}
        />
      ) : null}
      {x.ctr.length || x.disks ? <Box k="Disks of the pods" v={x.ctr.length ? `Container ${x.ctr.join(', ')}` : 'On Nutanix'} more={x.disks ? `${gb(x.disks)} asked for` : ''} /> : null}
    </div>
  );
}

const addresses = (n: number): string => `${n} address${n === 1 ? '' : 'es'}`;
const pct = (u: [number, number] | null): string => (u ? `CPU ${u[0]} %, memory ${u[1]} %` : '—');

function Pools({ x }: { x: KubeOne }) {
  return (
    <div style={WRAP}>
      <table aria-label="Node pools" style={{ ...TABLE, minWidth: 720 }}>
        <thead>
          <tr>
            {['Pool', 'Nodes', 'Each node', 'Used now', 'Autoscaler', ...(x.can?.nodes ? [''] : [])].map((h) => (
              <th key={h || 'do'} scope="col" className="muted w-500" style={TH}>
                {h || <span className="sr-only">Change</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {x.pools.map((p) => {
            const want = p.want ?? p.n,
              short = p.ready < Math.max(want, p.n);
            return (
              <tr key={poolName(p)} style={LINE}>
                <td style={TD}>
                  <b className="break">{poolName(p)}</b>
                  <small className="block muted">{forWhom(p)}</small>
                </td>
                <td style={TD}>{short ? <span style={AMBER}>{`${p.ready} of ${Math.max(want, p.n)} ready`}</span> : `${p.ready} of ${Math.max(want, p.n)} ready`}</td>
                <td style={TD}>{vm(p) || '—'}</td>
                <td style={{ ...TD, whiteSpace: 'nowrap' }}>{p.use && Math.max(...p.use) >= 75 ? <span style={AMBER}>{pct(p.use)}</span> : pct(p.use)}</td>
                <td style={TD}>{x.read.man ? <span className={p.cp ? 'muted' : ''}>{scaler(p)}</span> : '—'}</td>
                {x.can?.nodes ? (
                  <td style={TD}>
                    <a href={`#Kubernetes/${encodeURIComponent(x.id)}/change/${encodeURIComponent(p.cp ? 'control' : p.name)}`} className="btn" aria-label={`Change ${poolName(p)}`}>
                      Change
                    </a>
                  </td>
                ) : null}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const LINK = { border: 0, background: 'none', padding: 0, font: 'inherit', fontWeight: 600, textAlign: 'left' as const, textDecoration: 'underline', textUnderlineOffset: 3, cursor: 'pointer' };
const nodeState = (n: KubeNode): [Level, string] =>
  n.joining
    ? ['info', n.phase || 'On the way']
    : !n.ready
      ? ['bad', 'Not ready']
      : n.cordoned
        ? ['warn', 'No new pod']
        : n.pressure.length
          ? ['warn', n.pressure.join(', ') + ' pressure']
          : ['ok', 'Ready'];

function Nodes({ x }: { x: KubeOne }) {
  return (
    <div style={WRAP}>
      <table aria-label="Nodes" style={{ ...TABLE, minWidth: 860 }}>
        <thead>
          <tr>
            {['Node', 'State', 'Pool', 'Address', 'Used now', 'Pods', 'Version', 'Runs on'].map((h) => (
              <th key={h} scope="col" className="muted w-500" style={TH}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {x.list.map((n) => {
            const [lv, t] = nodeState(n),
              [, cl, ...id] = n.vmRef.split(':');
            return (
              <tr key={n.name} style={LINE}>
                <td style={TD}>
                  {n.vmRef ? (
                    <button type="button" className="ink w-600 break" style={LINK} onClick={() => set({ over: { k: 'vm', cl, id: id.join(':') } })}>
                      {n.name}
                    </button>
                  ) : (
                    <b className="break">{n.name}</b>
                  )}
                  {n.why ? <small className="block muted break">{n.why}</small> : null}
                </td>
                <td style={TD}>
                  <span style={CHIPS[lv]}>{t}</span>
                  {n.since ? <small className="block muted">Since {day(n.since)}</small> : null}
                </td>
                <td style={TD}>{poolName({ cp: n.cp, name: n.pool })}</td>
                <td className="mono fs-14" style={TD}>
                  {n.ip || '—'}
                </td>
                <td style={{ ...TD, whiteSpace: 'nowrap' }}>{n.cpu === null ? '—' : pct([n.cpu, n.mem || 0])}</td>
                <td style={TD}>{n.pods ? n.pods[0] : '—'}</td>
                <td style={TD}>{n.ver || '—'}</td>
                <td style={TD}>{n.on || '—'}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Spaces({ x }: { x: KubeOne }) {
  const [own, setOwn] = useState(false),
    mine = x.spaces.filter((n) => own || !n.own),
    left = x.spaces.length - x.spaces.filter((n) => !n.own).length;
  return (
    <div className="col gap-12">
      {left ? (
        <label className="row middle gap-8">
          <input type="checkbox" checked={own} onChange={(e) => setOwn(e.target.checked)} />
          Show the {left} of the cluster itself and of NKP too
        </label>
      ) : null}
      {mine.length ? (
        <div style={WRAP}>
          <table aria-label="Namespaces" style={{ ...TABLE, minWidth: 480 }}>
            <thead>
              <tr>
                {['Namespace', 'Team', 'Pods'].map((h) => (
                  <th key={h} scope="col" className="muted w-500" style={TH}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {mine.map((n) => (
                <tr key={n.name} style={LINE}>
                  <td style={TD}>
                    <b className="break">{n.name}</b>
                  </td>
                  <td style={TD}>{n.team || (n.own ? 'The cluster itself' : '—')}</td>
                  <td style={TD}>
                    {n.pods}
                    {n.sick ? <span style={{ ...AMBER, marginLeft: 8 }}>{n.sick} not running</span> : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="muted m-0">No namespace of an application yet.</p>
      )}
      <p className="m-0 muted fs-14">Its pods, and the lines between them, are on the map. The numbers are those of the last whole reading.</p>
    </div>
  );
}

function Upgrade({ x }: { x: KubeOne }) {
  const p = x.plan;
  return (
    <div className="col gap-14">
      {p ? (
        <section aria-label="Last upgrade" className="card col gap-10" style={{ padding: '16px 20px' }}>
          <h2 className="h2">To {[p.to ? 'NKP ' + p.to : '', p.k8s ? 'Kubernetes ' + p.k8s : ''].filter(Boolean).join(', ')}</h2>
          <span className="muted fs-14">
            {p.phase || 'Not started'}
            {p.at ? `, asked on ${day(p.at)}` : ''}
          </span>
          <ol className="m-0 col gap-8" style={{ paddingLeft: 20 }}>
            {p.steps.map((s, i) => (
              <li key={s.name + i}>
                <b>{s.name}</b> <span className="muted">{s.st}</span>
                {s.msg ? <small className="block break">{s.msg}</small> : null}
              </li>
            ))}
          </ol>
        </section>
      ) : null}
      {x.held.length ? (
        <section aria-label="What would stop an upgrade" className="card col gap-8" style={{ padding: '16px 20px' }}>
          <h2 className="h2">{many(x.held.length, 'rule')} would stop an upgrade</h2>
          <p className="m-0 muted fs-15">
            These pods may not be stopped now (PodDisruptionBudget, 0 to spare). An upgrade empties each node: it would wait there. Add a copy of the pod, or loosen the rule, before.
          </p>
          <ul className="m-0 col gap-4" style={{ paddingLeft: 20 }}>
            {x.held.map((h) => (
              <li key={h.ns + h.name} className="break">
                <b>{h.name}</b> in {h.ns}, {many(h.pods, 'pod')}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
