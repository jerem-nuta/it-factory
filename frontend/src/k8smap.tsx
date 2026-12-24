import { errorText } from './core/words';
// 2.4d, Kubernetes inside the Dependency map (Jerem, 17 December 19:05 and 19:25; screens 17 to 19 of the 2.4 sample, "perfect" at 19:45).
// Nodes, for admins and the Security right: the VM and the AHV host behind each node, the switch ports, CPU and memory (metrics-server),
// storage (CSI) and network (CNI). Namespaces: the lines their NetworkPolicies allow, between them and with the outside. Then one
// namespace with its workloads and pods. A team sees the namespaces it owns; those of other teams are locked boxes that say only their
// team. Every answer comes from /api/map/k8s (itfactory/k8sinv.py), already cut by the server for the person.
import React from 'react';
import { Wires, mapIcon as icon, mapBar as bar } from './world';

export interface EVals {
  a: any;
  b: any;
  color: string;
  dash: undefined | string;
  faint: boolean;
  mode?: string;
  side?: string;
  off?: number;
}

const MONO = "'JetBrains Mono', Consolas, monospace";
const WARN = 85;
const SYSTEM = ['kube-system', 'kube-public', 'kube-node-lease'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const n1 = (x: number) => (Math.round(x * 10) / 10).toLocaleString('en-US');
const none = (x: any) => x === null || x === undefined;
const cores = (c: any) => (none(c) ? '–' : n1(c));
const milli = (c: any) => (none(c) ? '–' : c < 1 ? Math.round(c * 1000) + 'm' : n1(c));
const gib = (b: any) => (none(b) ? '–' : n1(b / 1073741824));
const mem = (b: any) => (none(b) ? '–' : b >= 1073741824 ? n1(b / 1073741824) + ' GiB' : Math.round(b / 1048576) + ' MiB');
const size = (b: any) => (!b ? '–' : b >= 1099511627776 ? n1(b / 1099511627776) + ' TiB' : Math.round(b / 1073741824).toLocaleString('en-US') + ' GiB');
const pct = (a: any, b: any) => (none(a) || !b ? null : Math.round((100 * a) / b));
const plural = (n: any, one: string, many?: string) => (n || 0) + ' ' + (n === 1 ? one : many || one + 's');
const isSystem = (key: string) => SYSTEM.some((s) => key === 'ns:' + s);
const ofTeam = (t: any) => (/\bteam\b/i.test(t || '') ? t : 'team ' + (t || 'another team')); // "Platform team" stays so
function when(iso: string) {
  const t = new Date(iso || '');
  if (!iso || isNaN(t as any)) return '';
  const now = new Date(),
    hm = String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0'),
    day = (d: Date) => d.getFullYear() * 400 + d.getMonth() * 32 + d.getDate();
  if (day(t) === day(now)) return 'today ' + hm;
  if (day(t) === day(new Date(now.getTime() - 864e5))) return 'yesterday ' + hm;
  return t.getDate() + ' ' + MONTHS[t.getMonth()] + ' ' + hm;
}

// Security opens where this browser tab left it (security.js keeps that in the session): written here, then the page opens.
function toSecurity(nav: any) {
  try {
    sessionStorage.setItem('itfactory.security.nav', JSON.stringify({ tab: nav.pick ? 'prot' : 'map', ref: nav.ref || '', pick: nav.pick || '' }));
  } catch (e) {
    // no storage here: Security opens on its first page
  }
  location.hash = 'Security';
}

// how a line is drawn
function look(x: any) {
  if (x.state === 'open') return { color: 'var(--m-warn)', dash: '6 4', word: 'open: no policy limits it' };
  if (x.state === 'wide') return { color: 'var(--m-warn)', dash: undefined, word: 'from every namespace' };
  if (isSystem(x.a) || isSystem(x.b)) return { color: 'var(--m-wire)', dash: '2 5', word: "the cluster's own traffic" };
  return { color: 'var(--m-ok)', dash: undefined, word: 'allowed by a NetworkPolicy' };
}

// ---------- small parts

const row = (label: string, value: string | React.JSX.Element, color?: string | undefined) => (
  <div key={label} style={{ display: 'flex', justifyContent: 'space-between', gap: 12, padding: '7px 0', borderBottom: '1px solid var(--m-line)', fontSize: 14 }}>
    <span style={{ color: 'var(--m-muted)', flex: 'none' }}>{label}</span>
    <span style={{ textAlign: 'right', minWidth: 0, overflowWrap: 'anywhere', color, fontWeight: color ? 600 : undefined }}>{value}</span>
  </div>
);
const title = (what: string, name: string) => (
  <>
    <h3 className="wm-h">{what}</h3>
    <div className="wm-bn" style={{ fontSize: 19, overflowWrap: 'anywhere' }}>
      {name}
    </div>
  </>
);
const main = (text: string, onClick: () => void, ic: string) => (
  <button type="button" className="wm-btn" onClick={onClick} style={{ justifyContent: 'center', minHeight: 42, background: 'var(--m-sel)', borderColor: 'var(--m-sel)', color: 'var(--m-bg)' }}>
    {ic ? icon(ic, 18) : null}
    {text}
  </button>
);
const other = (text: string, onClick: () => void, ic: string) => (
  <button type="button" className="wm-btn" onClick={onClick} style={{ justifyContent: 'center', minHeight: 42 }}>
    {ic ? icon(ic, 18) : null}
    {text}
  </button>
);
const note = (text: string) => (
  <p className="wm-muted" style={{ margin: 0, fontSize: 13 }}>
    {text}
  </p>
);
const heading = (text: string) => (
  <h3 className="wm-h" style={{ marginBottom: 8 }}>
    {text}
  </h3>
);
const grid = { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: 12 };

function meter(label: string, text: string, p: any) {
  const hot = !none(p) && p >= WARN;
  return (
    <span style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
      <span style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 13 }}>
        <span style={{ color: 'var(--m-muted)' }}>{label}</span>
        <span style={(hot ? { color: 'var(--m-warn)', fontWeight: 650 } : null) as any}>{text}</span>
      </span>
      {bar(p)}
    </span>
  );
}

function Legend() {
  const line = (color: string, dash: undefined | string, text: string) => (
    <span key={text} style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
      <svg width={40} height={10} aria-hidden>
        <path d="M2,5 H38" stroke={color} strokeWidth={2} strokeDasharray={dash} fill="none" />
      </svg>
      {text}
    </span>
  );
  return (
    <div className="wm-row" style={{ gap: 22, marginTop: 18, fontSize: 13, color: 'var(--m-muted)' }}>
      {line('var(--m-ok)', undefined, 'Allowed by a NetworkPolicy')}
      {line('var(--m-warn)', '6 4', 'Open: no policy limits it')}
      {line('var(--m-warn)', undefined, 'From every namespace')}
      {line('var(--m-wire)', '2 5', "The cluster's own traffic")}
    </div>
  );
}

function Chips({ d }: { d: any }) {
  const c = d.cluster,
    list = [];
  if (c.version) list.push(['Kubernetes ' + c.version]);
  if (d.view === 'nodes') {
    if (d.cni && d.cni.name) list.push(['CNI: ' + d.cni.name + (d.cni.version ? ' ' + d.cni.version : '')]);
    list.push([(d.drivers || []).length ? 'CSI: ' + d.drivers.join(', ') : 'CSI: no driver read', !(d.drivers || []).length]);
    list.push([d.read.node_metrics ? 'metrics-server: on' : 'metrics-server: not read', !d.read.node_metrics]);
    list.push(['Hubble: not read']);
  } else list.push(['Seen traffic: Hubble, when it is on']);
  if (c.at) list.push(['Read ' + when(c.at)]);
  return (
    <div className="wm-row" style={{ marginBottom: 16 }}>
      {list.map(([t, warn]) => (
        <span key={t as any} className={'wm-chip' + (warn ? ' wm-warn' : '')}>
          {t}
        </span>
      ))}
    </div>
  );
}

// a far end of a line: outside the cluster, a workload of another namespace, or the pods of another team (locked)
const endIcon = (b: any) => (b.locked ? 'lock' : b.kind === 'VM' ? 'vm' : b.kind === 'Anything' ? 'globe' : b.kind === 'Subnet' ? 'net' : b.kind === 'Every namespace' || b.ns ? 'group' : 'app');
const endName = (b: any) => (b.locked ? (b.kind === 'Pods' ? 'Pods' : b.kind || 'Locked') : b.name);
function endSub(b: any) {
  if (b.locked) return ofTeam(b.team);
  if (b.ns) return b.kind + ' · ' + b.ns;
  if (b.kind === 'Anything') return 'Any address, inside or outside';
  if (b.kind === 'Every namespace') return 'Any pod of any namespace';
  return [b.kind, b.addr, b.sub && 'in ' + b.sub, b.note].filter(Boolean).join(' · ');
}

function EndBox({ b, wire, sel, pick, lines, dim }: { b: any; wire: string; sel: boolean; pick: any; lines: any; dim?: any }) {
  const ports = [...new Set(lines.flatMap((x: any) => x.ports))].slice(0, 4).join(', ');
  const open = lines.some((x: any) => x.state === 'open');
  return (
    <button
      type="button"
      data-wire={wire}
      className={'wm-box' + (b.locked ? ' locked' : '') + (sel ? ' sel' : '') + (dim ? ' dim' : '')}
      aria-pressed={sel}
      onClick={pick}
      style={{ cursor: 'pointer', alignItems: 'flex-start', borderStyle: open ? 'dashed' : undefined, borderColor: open && !sel ? 'var(--m-warn)' : undefined }}
    >
      <span style={{ color: b.locked ? 'var(--m-muted)' : 'var(--m-sel)', display: 'flex', paddingTop: 2 }}>{icon(endIcon(b), 20)}</span>
      <span style={{ minWidth: 0, flex: 1 }}>
        <span className="wm-bn">{endName(b)}</span>
        <span className="wm-bs">{endSub(b)}</span>
        {ports ? (
          <span className="wm-bs" style={{ fontFamily: MONO, fontSize: 12.5 }}>
            {ports}
          </span>
        ) : null}
      </span>
    </button>
  );
}

// the lines of the selected item, each with its policy: a button opens it in Security
function LineList({ lines, name, here }: { lines: any; name: any; here: any }) {
  if (!lines.length) return note('No line drawn.');
  return (
    <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
      {lines.map((x: any, i: number) => {
        const lk = look(x),
          into = here(x.b);
        return (
          <li key={i} style={{ fontSize: 14, borderLeft: '3px solid ' + lk.color, paddingLeft: 10 }}>
            <span style={{ display: 'block', fontWeight: 600 }}>
              {(into ? 'From ' + name(x.a) : 'To ' + name(x.b)) + ' · '}
              <span style={{ fontFamily: MONO, fontSize: 13 }}>{x.ports.join(', ')}</span>
            </span>
            <span className="wm-bs">{lk.word}</span>
            {x.policies.length ? (
              <span style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 4 }}>
                {x.policies.map((p: any, j: number) => (
                  <button
                    key={p}
                    type="button"
                    className="wm-chip"
                    style={{ border: 0, cursor: 'pointer' }}
                    onClick={() => toSecurity({ pick: (x.pids || [])[j] } as any)}
                    aria-label={'Open the policy ' + p + ' in Security'}
                  >
                    {icon('fw', 13)}
                    {p}
                  </button>
                ))}
              </span>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}

// ---------- Nodes (admins and the Security right)

function NodeCard({ n, sel, pick, dim }: { n: any; sel: boolean; pick: any; dim: any }) {
  const ok = n.ready && !n.cordoned;
  const cpu = none(n.cpu.used)
    ? ['CPU asked', cores(n.cpu.req) + ' of ' + cores(n.cpu.total) + ' cores', pct(n.cpu.req, n.cpu.total)]
    : ['CPU', cores(n.cpu.used) + ' of ' + cores(n.cpu.total) + ' cores', n.cpu.pct];
  const ram = none(n.mem.used)
    ? ['Memory asked', gib(n.mem.req) + ' of ' + gib(n.mem.total) + ' GiB', pct(n.mem.req, n.mem.total)]
    : ['Memory', gib(n.mem.used) + ' of ' + gib(n.mem.total) + ' GiB', n.mem.pct];
  return (
    <button
      type="button"
      data-wire={'node:' + n.name}
      className={'wm-box' + (sel ? ' sel' : '') + (dim ? ' dim' : '')}
      aria-pressed={sel}
      onClick={pick}
      style={{ flexDirection: 'column', alignItems: 'stretch', gap: 7, borderColor: n.needs.length && !sel ? 'var(--m-warn)' : undefined }}
    >
      <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{ color: 'var(--m-sel)', display: 'flex' }}>{icon('server', 18)}</span>
        <span className="wm-bn" style={{ flex: 1, minWidth: 0 }}>
          {n.name}
        </span>
        <span style={{ fontSize: 13, fontWeight: 650, color: ok ? 'var(--m-ok)' : 'var(--m-bad)' }}>{!n.ready ? 'Not ready' : n.cordoned ? 'Cordoned' : 'Ready'}</span>
      </span>
      <span className="wm-bs">{[n.role, n.cidrs.length ? 'pods ' + n.cidrs.join(', ') : ''].filter(Boolean).join(' · ')}</span>
      <span className="wm-bs">
        {n.vm
          ? [
              <span key="i" style={{ verticalAlign: '-3px', marginRight: 4, display: 'inline-flex' }}>
                {icon('vm', 14)}
              </span>,
              n.vm.name + (n.host ? ' · on ' + n.host.name : ''),
            ]
          : n.ip
            ? n.ip + ' · no VM of Prism Central at this address'
            : 'No address read'}
      </span>
      {n.ports && n.ports.length ? <span className="wm-bs">{n.ports.map((p: any) => p.nic + ' → ' + p.to + ' ' + p.port).join(' · ')}</span> : null}
      {meter(cpu[0], cpu[1], cpu[2])}
      {meter(ram[0], ram[1], ram[2])}
      <span className="wm-bs">{n.pods[0] + ' of ' + n.pods[1] + ' pods'}</span>
      {n.needs.length ? (
        <span className="wm-bs" style={{ color: 'var(--m-warn)', fontWeight: 600 }}>
          {n.needs.join(' · ')}
        </span>
      ) : null}
    </button>
  );
}

function NodesBody({ d, sel, setSel, onlyMe, go }: { d: any; sel: any; setSel: any; onlyMe: any; go: any }) {
  if (!d.nodes.length)
    return note(
      d.read.nodes === false
        ? 'The account of this cluster may not list its nodes: apply the YAML of Security again (Security, Sources, this cluster), then Read now.'
        : 'Nothing read inside this cluster yet: it is read at its next reading (Security, Sources, Read now).',
    );
  const cp = d.nodes.filter((n: any) => n.role === 'control plane'),
    wk = d.nodes.filter((n: any) => n.role !== 'control plane'),
    card = (n: any) => <NodeCard key={n.name} n={n} sel={sel === n.name} pick={() => setSel(n.name)} dim={onlyMe && !n.needs.length} />;
  const subnets: Record<string, any> = {};
  d.nodes.forEach((n: any) => {
    const k = n.subnet ? n.subnet.cidr : '';
    subnets[k] = subnets[k] || { s: n.subnet, n: 0 };
    subnets[k].n += 1;
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
      {cp.length ? (
        <section aria-label="Control plane">
          {heading('Control plane (' + cp.length + ')')}
          <div style={grid}>{cp.map(card)}</div>
        </section>
      ) : null}
      {wk.length ? (
        <section aria-label="Workers">
          {heading('Workers (' + wk.length + ')')}
          <div style={grid}>{wk.map(card)}</div>
        </section>
      ) : null}
      <section aria-label="Where they are plugged">
        {heading('Where they are plugged')}
        {d.hosts.length ? (
          <div style={grid}>
            {d.hosts.map((x: any) => (
              <button key={x.ref} type="button" className="wm-box" onClick={() => go({ lv: 'focus', ref: x.ref })} style={{ alignItems: 'flex-start' }}>
                <span style={{ color: 'var(--m-sel)', display: 'flex', paddingTop: 2 }}>{icon('server', 20)}</span>
                <span style={{ minWidth: 0, flex: 1 }}>
                  <span className="wm-bn">{x.name}</span>
                  <span className="wm-bs">{'AHV node of ' + x.cluster + ' · ' + x.nodes.join(' and ')}</span>
                  {x.ports.length ? <span className="wm-bs">{x.ports.map((p: any) => p.nic + ' → ' + p.to + ' ' + p.port).join(' · ')}</span> : <span className="wm-bs">No switch port known</span>}
                </span>
              </button>
            ))}
          </div>
        ) : (
          note('No node was found among the VMs of Prism Central (by its address): where they run and are plugged shows once it is.')
        )}
      </section>
      <section aria-label="Storage (CSI)" className="wm-card" style={{ overflowX: 'auto' }}>
        {heading('Storage (CSI)')}
        {d.classes.length ? (
          <table>
            <thead>
              <tr>
                {['Storage class', 'Driver', 'Volumes', 'Size', 'Reclaim', 'Needs you'].map((t) => (
                  <th key={t} scope="col">
                    {t}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {d.classes.map((c: any) => (
                <tr key={c.name}>
                  <td>
                    <span className="wm-bn">{c.name}</span>
                    {c.default ? <span className="wm-bs">the default</span> : null}
                  </td>
                  <td style={{ fontFamily: MONO, fontSize: 13 }}>{c.driver}</td>
                  <td>{c.volumes}</td>
                  <td>{size(c.bytes)}</td>
                  <td>{c.reclaim}</td>
                  <td>
                    {c.pending ? (
                      <span className="wm-chip wm-warn">{plural(c.pending, 'claim') + ' waiting'}</span>
                    ) : c.binding === 'WaitForFirstConsumer' ? (
                      <span className="wm-bs">bound when a pod starts</span>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          note(d.read.classes === false ? 'The account may not list the storage classes: apply the YAML of Security again.' : 'No storage class.')
        )}
        {d.pending.length ? (
          <p style={{ margin: '10px 0 0', fontSize: 14, color: 'var(--m-warn)' }}>
            {'Waiting for a volume: ' +
              d.pending
                .slice(0, 8)
                .map((x: any) => x.ns + '/' + x.name + (x.class ? ' (' + x.class + ')' : ''))
                .join(', ') +
              (d.pending.length > 8 ? ' and ' + (d.pending.length - 8) + ' more' : '') +
              '.'}
          </p>
        ) : null}
      </section>
      <section aria-label="Network (CNI)" className="wm-card" style={{ overflowX: 'auto' }}>
        {heading('Network (CNI)')}
        <table>
          <thead>
            <tr>
              {['Network', 'Value', 'From'].map((t) => (
                <th key={t} scope="col">
                  {t}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Network plugin</td>
              <td>{d.cni.name ? d.cni.name + (d.cni.version ? ' ' + d.cni.version : '') : 'Not found among its DaemonSets'}</td>
              <td>{d.cni.ds ? 'its DaemonSet ' + d.cni.ds : ''}</td>
            </tr>
            <tr>
              <td>Pods</td>
              <td>
                <span style={{ fontFamily: MONO, fontSize: 13 }}>{d.pods.slice(0, 6).join(', ') + (d.pods.length > 6 ? ' …' : '')}</span>
                {d.pods.length ? <span className="wm-bs">{plural(d.pods.length, 'range') + ', one per node'}</span> : null}
              </td>
              <td>the nodes (podCIDR)</td>
            </tr>
            <tr>
              <td>Services</td>
              <td>{d.kube ? <span style={{ fontFamily: MONO, fontSize: 13 }}>{'kubernetes at ' + d.kube}</span> : '–'}</td>
              <td>the Service default/kubernetes</td>
            </tr>
            <tr>
              <td>LoadBalancer addresses</td>
              <td>
                {d.lb.length
                  ? d.lb.map((x: any) => (
                      <span key={x.ns + x.name + x.ip} style={{ display: 'block' }}>
                        <span style={{ fontFamily: MONO, fontSize: 13 }}>{x.ip}</span>
                        {' · ' + x.ns + '/' + x.name}
                        <span className="wm-bs" style={(x.subnet ? null : { color: 'var(--m-warn)' }) as any}>
                          {x.subnet ? 'in the subnet ' + x.subnet.name + ' of Network' : 'in no subnet of Network'}
                        </span>
                      </span>
                    ))
                  : 'None'}
              </td>
              <td>the Services of type LoadBalancer</td>
            </tr>
            <tr>
              <td>Nodes</td>
              <td>
                {Object.entries(subnets).map(([k, x]) => (
                  <span key={k || 'none'} style={{ display: 'block' }}>
                    {k ? <span style={{ fontFamily: MONO, fontSize: 13 }}>{k}</span> : null}
                    <span className="wm-bs" style={(k ? null : { color: 'var(--m-warn)' }) as any}>
                      {k ? 'the subnet ' + x.s.name + ' of Network · ' + plural(x.n, 'node') : plural(x.n, 'node') + ' in no subnet of Network'}
                    </span>
                  </span>
                ))}
              </td>
              <td>Prism Central and Network</td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>
  );
}

function NodeSide({ d, n, go, openVm }: { d: any; n: any; go: any; openVm: any }) {
  if (!n) return note('Pick a node to see where it runs and is plugged.');
  const path = [
    n.name + (n.cidrs.length ? ', pods ' + n.cidrs.join(', ') : ''),
    n.vm ? 'VM ' + n.vm.name + ' (' + n.vm.on + ')' : '',
    n.host ? 'AHV host ' + n.host.name : '',
    ...(n.ports || []).map((p: any) => p.nic + ' → ' + p.to + ' ' + p.port),
  ].filter(Boolean);
  return (
    <>
      {title('Selected node', n.name)}
      <div>
        {row('Role', n.role)}
        {row('Status', (!n.ready ? 'Not ready' : n.cordoned ? 'Cordoned' : 'Ready') + (n.kubelet ? ' · kubelet ' + n.kubelet : ''), n.ready && !n.cordoned ? 'var(--m-ok)' : 'var(--m-bad)')}
        {row(
          'CPU',
          (none(n.cpu.used) ? 'not read' : cores(n.cpu.used) + ' used') + ' of ' + cores(n.cpu.total) + ' cores · asks ' + cores(n.cpu.req),
          !none(n.cpu.pct) && n.cpu.pct >= WARN ? 'var(--m-warn)' : undefined,
        )}
        {row(
          'Memory',
          (none(n.mem.used) ? 'not read' : gib(n.mem.used) + ' used') + ' of ' + gib(n.mem.total) + ' GiB · asks ' + gib(n.mem.req),
          !none(n.mem.pct) && n.mem.pct >= WARN ? 'var(--m-warn)' : undefined,
        )}
        {row('Pods', n.pods[0] + ' of ' + n.pods[1])}
        {d.cni.name ? row(d.cni.name, n.agent ? 'agent ' + n.agent : 'agent not found', n.agent === 'ready' ? 'var(--m-ok)' : 'var(--m-warn)') : null}
        {row('Address', n.ip + (n.subnet ? ' · ' + n.subnet.name : ''))}
        {n.os ? row('System', n.os) : null}
        {n.runtime ? row('Runtime', n.runtime) : null}
      </div>
      {n.needs.length ? (
        <div role="note" className="wm-chip wm-warn" style={{ whiteSpace: 'normal', borderRadius: 10, padding: '6px 10px', fontSize: 13.5 }}>
          {'Needs a look: ' + n.needs.join(', ')}
        </div>
      ) : null}
      <h3 className="wm-h">Where it is plugged</h3>
      <ol style={{ margin: 0, paddingLeft: 20, fontSize: 14, display: 'flex', flexDirection: 'column', gap: 3 }}>
        {path.map((t: any, i) => (
          <li key={i}>{t}</li>
        ))}
      </ol>
      {n.vm && openVm ? main('Its VM page', () => openVm(n.vm.ref), 'vm') : null}
      {n.host && n.host.ref ? other('Its AHV host on the map', () => go({ lv: 'focus', ref: n.host.ref }), 'server') : null}
      {other('Its namespaces', () => go({ lv: 'k8s', id: d.cluster.id, view: 'ns' }), 'group')}
      {note('Usage from metrics-server, read at each reading. The path from the node to the switch port comes from Prism Central and LLDP, as for any VM.')}
    </>
  );
}

// ---------- Namespaces

// a column of boxes, or what it lacks
function Column({ label, kids, empty, gap }: { label: string; kids: React.JSX.Element[]; empty: any; gap?: number }) {
  return (
    <section aria-label={label} style={{ display: 'flex', flexDirection: 'column', gap: gap || 14, minWidth: 0 }}>
      <h3 className="wm-h">{label}</h3>
      {kids.length ? kids : note(empty)}
    </section>
  );
}

// the ends of the lines, for each side: the input (left) and the output (right). Jerem, 24 December 2026, 21:24: "replace comes in by input and output for flows"
function sides(lines: any, here: any, ends: any) {
  const ins: any[] = [],
    outs: any[] = [];
  lines.forEach((x: any) => {
    if (!here(x.a) && ends[x.a] && !ins.includes(x.a)) ins.push(x.a);
    if (!here(x.b) && ends[x.b] && !outs.includes(x.b)) outs.push(x.b);
  });
  return [ins, outs];
}

// the lines as Wires draws them: two boxes of one column, not next to each other, joined beside the column
function wires(lines: any, here: any, order: any, sel: any, touches: any) {
  let n = 0;
  return lines.map((x: any) => {
    const lk = look(x),
      e: EVals = { a: here(x.a) ? x.a : 'L:' + x.a, b: here(x.b) ? x.b : 'R:' + x.b, color: lk.color, dash: lk.dash, faint: !!sel && !touches(x) };
    if (here(x.a) && here(x.b) && Math.abs(order.indexOf(x.a) - order.indexOf(x.b)) > 1) {
      e.mode = 'side';
      e.side = n % 2 ? 'r' : 'l';
      e.off = 18 + 8 * Math.floor(n / 2);
      n += 1;
    }
    return e;
  });
}

function NsBox({ b, sel, pick, open, dim }: { b: any; sel: boolean; pick: any; open: any; dim: any }) {
  if (b.locked)
    return (
      <button type="button" data-wire={b.key} className={'wm-box locked' + (sel ? ' sel' : '') + (dim ? ' dim' : '')} aria-pressed={sel} onClick={pick}>
        <span style={{ color: 'var(--m-muted)', display: 'flex' }}>{icon('lock', 20)}</span>
        <span style={{ minWidth: 0, flex: 1 }}>
          <span className="wm-bn">{b.count > 1 ? 'Namespaces × ' + b.count : 'A namespace'}</span>
          <span className="wm-bs">{ofTeam(b.team)}</span>
        </span>
      </button>
    );
  const sys = SYSTEM.includes(b.name),
    openText = sys ? '' : b.openIn && b.openOut ? 'no policy: open both ways' : b.openIn ? 'input open' : b.openOut ? 'output open' : '';
  return (
    <button
      type="button"
      data-wire={b.key}
      className={'wm-box' + (sel ? ' sel' : '') + (dim ? ' dim' : '')}
      aria-pressed={sel}
      onClick={pick}
      onDoubleClick={open}
      style={{ alignItems: 'flex-start', borderColor: openText && !sel ? 'var(--m-warn)' : undefined }}
    >
      <span style={{ color: 'var(--m-sel)', display: 'flex', paddingTop: 2 }}>{icon('group', 20)}</span>
      <span style={{ minWidth: 0, flex: 1 }}>
        <span className="wm-bn">{b.name}</span>
        <span className="wm-bs">{sys ? 'the cluster itself' : b.team ? ofTeam(b.team) : 'no team yet'}</span>
        <span className="wm-bs">{plural(b.workloads, 'workload') + ' · ' + plural(b.pods, 'pod')}</span>
        <span className="wm-bs" style={(openText ? { color: 'var(--m-warn)', fontWeight: 600 } : null) as any}>
          {openText || plural(b.policies, 'policy', 'policies')}
        </span>
      </span>
    </button>
  );
}

function NsBody({ d, sel, setSel, onlyMe, go }: { d: any; sel: any; setSel: any; onlyMe: any; go: any }) {
  const root = React.useRef(null);
  if (!d.namespaces.length) return note('Nothing read inside this cluster yet: it is read at its next reading.');
  const boxes = Object.fromEntries(d.namespaces.map((b: any) => [b.key, b])),
    ends = Object.fromEntries(d.outside.map((e: any) => [e.key, e])),
    here = (k: any) => !!boxes[k],
    order = d.namespaces.map((b: any) => b.key),
    [ins, outs] = sides(d.lines, here, ends),
    touches = (x: any) => x.a === sel || x.b === sel || 'L:' + x.a === sel || 'R:' + x.b === sel,
    edges = wires(d.lines, here, order, sel, touches),
    open = (b: any) => go({ lv: 'k8s', id: d.cluster.id, view: 'ns', ns: b.name }),
    endKid = (k: any, side: string) => (
      <EndBox
        key={side + k}
        b={ends[k]}
        wire={side + k}
        sel={sel === side + k}
        pick={() => setSel(sel === side + k ? '' : side + k)}
        lines={d.lines.filter((x: any) => (side === 'L:' ? x.a : x.b) === k)}
        dim={onlyMe && !d.lines.some((x: any) => (side === 'L:' ? x.a : x.b) === k && x.state !== 'allowed')}
      />
    );
  return (
    <div>
      <div ref={root} style={{ position: 'relative' }}>
        <Wires root={root} edges={edges} dep={JSON.stringify([order, ins, outs, sel, onlyMe])} moving />
        <div className="wm-layer" style={{ display: 'grid', gridTemplateColumns: 'minmax(180px, 1fr) minmax(220px, 300px) minmax(180px, 1fr)', gap: 64, alignItems: 'start' }}>
          <Column label="Input from outside" kids={ins.map((k: any) => endKid(k, 'L:'))} empty="Nothing allowed in from outside." />
          <Column
            label={'Namespaces of ' + d.cluster.name}
            kids={d.namespaces.map((b: any) => (
              <NsBox
                key={b.key}
                b={b}
                sel={sel === b.key}
                pick={() => setSel(sel === b.key ? '' : b.key)}
                open={() => !b.locked && open(b)}
                dim={onlyMe && (b.locked || SYSTEM.includes(b.name) || !(b.openIn || b.openOut || d.lines.some((x: any) => x.state === 'wide' && x.b === b.key)))}
              />
            ))}
            empty="No namespace."
            gap={28}
            /* room for the lines between two namespaces */
          />
          <Column label="Outside the cluster" kids={outs.map((k: any) => endKid(k, 'R:'))} empty="Nothing allowed out of the cluster." />
        </div>
      </div>
      <Legend />
    </div>
  );
}

function TeamPick({ d, b, call, reload }: { d: any; b: any; call: any; reload: any }) {
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState('');
  const put = async (team: string) => {
    setBusy(true);
    setErr('');
    try {
      await call('PUT', '/api/map/k8s/team', { id: d.cluster.id, ns: b.name, team });
      reload();
    } catch (e) {
      setErr(errorText(e) || 'This could not be saved.');
      setBusy(false);
    }
  };
  return (
    <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 14, fontWeight: 600 }}>
      Its team
      <select
        value={b.teamFrom === 'admin' ? b.teamId : ''}
        disabled={busy}
        onChange={(e) => put(e.target.value)}
        style={{
          minHeight: 40,
          padding: '0 10px',
          borderRadius: 10,
          border: '1px solid var(--m-line)',
          background: 'var(--m-card)',
          color: 'var(--m-ink)',
          font: 'inherit',
        }}
      >
        <option value="">{'As its label team= says' + (b.teamFrom === 'label' ? ' (' + b.team + ')' : b.label ? ' (' + b.label + ': no such team)' : ' (none)')}</option>
        {d.teams.map((t: any) => (
          <option key={t.id} value={t.id}>
            {t.name}
          </option>
        ))}
      </select>
      {err ? (
        <span role="alert" style={{ color: 'var(--m-bad)', fontWeight: 600 }}>
          {err}
        </span>
      ) : null}
    </label>
  );
}

function NsSide({ d, sel, go, call, reload }: { d: any; sel: any; go: any; call: any; reload: any }) {
  const boxes = Object.fromEntries(d.namespaces.map((b: any) => [b.key, b])),
    ends = Object.fromEntries(d.outside.map((e: any) => [e.key, e])),
    name = (k: any) => (boxes[k] ? (boxes[k].locked ? 'the namespaces of ' + ofTeam(boxes[k].team) : boxes[k].name) : ends[k] ? endName(ends[k]) : k),
    help = note('A team sees the namespaces it owns; the others are locked boxes that say only their team. An admin sets the owner team of each namespace, or IT Factory reads the label team= on it.');
  const k = sel.replace(/^[LR]:/, '');
  if (!sel || (!boxes[k] && !ends[k]))
    return (
      <>
        {title('Namespaces', d.cluster.name)}
        {note('Pick a namespace or an end to see its lines. Double-click a namespace to open it.')}
        {help}
      </>
    );
  if (ends[k]) {
    const inSide = sel.startsWith('L:'),
      lines = d.lines.filter((x: any) => (inSide ? x.a : x.b) === k);
    return (
      <>
        {title(inSide ? 'Input from' : 'Output to', endName(ends[k]))}
        {note(endSub(ends[k]))}
        <LineList lines={lines} name={name} here={(x: any) => !!boxes[x]} />
        {help}
      </>
    );
  }
  const b = boxes[k],
    lines = d.lines.filter((x: any) => x.a === k || x.b === k);
  if (b.locked)
    return (
      <>
        {title('Locked', (b.count > 1 ? b.count + ' namespaces of ' : 'A namespace of ') + ofTeam(b.team))}
        {note('Only ' + ofTeam(b.team) + ' sees them in full. Their lines to yours show here.')}
        <LineList lines={lines} name={name} here={(x: any) => x === k} />
        {help}
      </>
    );
  const sys = SYSTEM.includes(b.name);
  return (
    <>
      {title('Selected namespace', b.name)}
      <div>
        {row('Team', sys ? 'the cluster itself' : b.team || 'no team yet')}
        {row('Workloads', String(b.workloads))}
        {row('Pods', String(b.pods))}
        {row('Policies', String(b.policies))}
        {sys ? null : row('Input', b.openIn ? 'open: no policy limits it' : 'only what its policies allow', b.openIn ? 'var(--m-warn)' : undefined)}
        {sys ? null : row('Output', b.openOut ? 'open: no policy limits it' : 'only what its policies allow', b.openOut ? 'var(--m-warn)' : undefined)}
        {row('Seen', 'Hubble not read: what is allowed, not what flows')}
      </div>
      {d.cluster.admin && b.teamFrom !== undefined ? <TeamPick key={b.key} d={d} b={b} call={call} reload={reload} /> : null}
      {main('Open ' + b.name, () => go({ lv: 'k8s', id: d.cluster.id, view: 'ns', ns: b.name }), 'group')}
      {other('Its rules in Security', () => toSecurity({ ref: 'cat:' + d.cluster.id + ':namespace: ' + b.name }), 'fw')}
      <h3 className="wm-h">{'Its lines (' + lines.length + ')'}</h3>
      <LineList lines={lines} name={name} here={(x: any) => x === k} />
      {help}
    </>
  );
}

// ---------- One namespace: its workloads and pods

function Workload({ w, sel, pick }: { w: any; sel: any; pick: any }) {
  return (
    <div data-wire={w.key} className="wm-card" style={{ display: 'flex', flexDirection: 'column', gap: 6, padding: '10px 12px' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}>
        <span style={{ color: 'var(--m-sel)', display: 'inline-flex', alignSelf: 'center' }}>{icon('group', 18)}</span>
        <span className="wm-bn">{w.name}</span>
        <span className="wm-bs" style={{ flex: 1 }}>
          {w.kind}
        </span>
        {w.services.length ? (
          <span className="wm-bs" style={{ textAlign: 'right' }}>
            {'Service ' + w.services.join('; ')}
          </span>
        ) : null}
      </div>
      {w.pods.map((p: any) => (
        <button
          key={p.name}
          type="button"
          className={'wm-box' + (sel === p.name ? ' sel' : '')}
          aria-pressed={sel === p.name}
          onClick={() => pick(p.name)}
          style={{ minHeight: 34, padding: '4px 10px', gap: '2px 8px', flexWrap: 'wrap' }}
          /* a long name: its address and node go under it */
        >
          <span style={{ display: 'flex', color: p.phase === 'Running' ? 'var(--m-sel)' : 'var(--m-warn)' }}>{icon('app', 14)}</span>
          <span style={{ flex: '1 1 auto', minWidth: 0, fontFamily: MONO, fontSize: 13, overflowWrap: 'anywhere' }}>{p.name}</span>
          <span className="wm-bs" style={{ marginLeft: 'auto', textAlign: 'right' }}>
            {[p.ip, p.node].filter(Boolean).join(' · ')}
          </span>
        </button>
      ))}
      {w.count > w.pods.length ? <span className="wm-bs">{'+' + (w.count - w.pods.length) + ' more pods'}</span> : null}
      {w.count ? null : <span className="wm-bs">No pod running</span>}
    </div>
  );
}

function Rest({ text, open, wire }: { text: any; open: any; wire: any }) {
  return (
    <div
      data-wire={wire}
      className="wm-box"
      style={{
        borderStyle: 'dashed',
        cursor: 'default',
        alignItems: 'flex-start',
        borderColor: open ? 'var(--m-warn)' : 'var(--m-locked-line)',
        background: 'transparent',
      }}
    >
      <span style={{ color: open ? 'var(--m-warn)' : 'var(--m-muted)', display: 'flex', paddingTop: 2 }}>{icon(open ? 'globe' : 'group', 20)}</span>
      <span style={{ minWidth: 0, flex: 1 }}>
        <span className="wm-bn">Anything else</span>
        <span className="wm-bs" style={(open ? { color: 'var(--m-warn)' } : null) as any}>
          {text}
        </span>
      </span>
    </div>
  );
}

function PodsBody({ d, sel, setSel, line, setLine }: { d: any; sel: any; setSel: any; line: string; setLine: React.Dispatch<React.SetStateAction<string>> }) {
  const root = React.useRef(null);
  const wls = Object.fromEntries(d.workloads.map((w: any) => [w.key, w])),
    ends = Object.fromEntries(d.ends.map((e: any) => [e.key, e])),
    here = (k: any) => !!wls[k],
    order = d.workloads.map((w: any) => w.key),
    [ins, outs] = sides(d.lines, here, ends),
    touches = (x: any) => x.a === line || x.b === line || 'L:' + x.a === line || 'R:' + x.b === line,
    edges = wires(d.lines, here, order, line, touches).concat([
      { a: 'L:rest', b: 'center', color: d.rest.openIn ? 'var(--m-warn)' : 'var(--m-muted)', dash: d.rest.openIn ? '6 4' : '2 6', faint: !!line },
      { a: 'center', b: 'R:rest', color: d.rest.openOut ? 'var(--m-warn)' : 'var(--m-muted)', dash: d.rest.openOut ? '6 4' : '2 6', faint: !!line },
    ]),
    endKid = (k: any, side: string) => (
      <EndBox
        key={side + k}
        b={ends[k]}
        wire={side + k}
        sel={line === side + k}
        pick={() => setLine(line === side + k ? '' : side + k)}
        lines={d.lines.filter((x: any) => (side === 'L:' ? x.a : x.b) === k)}
      />
    );
  return (
    <div>
      <div ref={root} style={{ position: 'relative' }}>
        <Wires root={root} edges={edges} dep={JSON.stringify([order, ins, outs, line, sel])} moving />
        <div className="wm-layer" style={{ display: 'grid', gridTemplateColumns: 'minmax(150px, 0.8fr) minmax(320px, 1.6fr) minmax(150px, 0.8fr)', gap: 48, alignItems: 'start' }}>
          <Column label="Input" kids={ins.map((k: any) => endKid(k, 'L:')).concat([<Rest key="rest" text={d.rest.in} open={d.rest.openIn} wire="L:rest" />])} empty="" />
          <section aria-label={'Namespace ' + d.ns + ': workloads and pods'} style={{ display: 'flex', flexDirection: 'column', gap: 14, minWidth: 0 }}>
            <h3 className="wm-h">{'Namespace ' + d.ns + ': workloads and pods'}</h3>
            <div data-wire="center" style={{ display: 'flex', flexDirection: 'column', gap: 26 }}>
              {d.workloads.length ? d.workloads.map((w: any) => <Workload key={w.key} w={w} sel={sel} pick={setSel} />) : note('No workload read in ' + d.ns + '.')}
            </div>
          </section>
          <Column label="Output" kids={outs.map((k: any) => endKid(k, 'R:')).concat([<Rest key="rest" text={d.rest.out} open={d.rest.openOut} wire="R:rest" />])} empty="" />
        </div>
      </div>
      <Legend />
    </div>
  );
}

function PodSide({ d, sel, line, go }: { d: any; sel: any; line: string; go: any }) {
  const wls = Object.fromEntries(d.workloads.map((w: any) => [w.key, w])),
    ends = Object.fromEntries(d.ends.map((e: any) => [e.key, e])),
    name = (k: any) => (wls[k] ? wls[k].name : ends[k] ? endName(ends[k]) : k);
  const k = line.replace(/^[LR]:/, '');
  if (line && ends[k]) {
    const inSide = line.startsWith('L:'),
      lines = d.lines.filter((x: any) => (inSide ? x.a : x.b) === k);
    return (
      <>
        {title(inSide ? 'Input from' : 'Output to', endName(ends[k]))}
        {note(endSub(ends[k]))}
        <LineList lines={lines} name={name} here={(x: any) => !!wls[x]} />
      </>
    );
  }
  const w = d.workloads.find((x: any) => x.pods.some((p: any) => p.name === sel)),
    p = w && w.pods.find((x: any) => x.name === sel);
  if (!p)
    return (
      <>
        {title('Namespace', d.ns)}
        {note('Pick a pod to see where it runs, or an end to see its lines.')}
      </>
    );
  const lines = d.lines.filter((x: any) => x.a === w.key || x.b === w.key);
  return (
    <>
      {title('Selected pod', p.name)}
      <div>
        {row('Workload', w.name + ' · ' + w.kind)}
        {row('Node', p.node + (p.host ? ' · ' + p.host : ''))}
        {row('Address', p.ip || '–')}
        {row('Status', (p.phase || 'Unknown') + ' · ' + plural(p.restarts, 'restart'), p.phase === 'Running' ? 'var(--m-ok)' : 'var(--m-warn)')}
        {row('CPU', p.use ? milli(p.use[0]) + ' of ' + milli(p.req[0]) + ' asked' : 'asks ' + milli(p.req[0]))}
        {row('Memory', p.use ? mem(p.use[1]) + ' of ' + mem(p.req[1]) + ' asked' : 'asks ' + mem(p.req[1]))}
        {row('Image', <span style={{ fontFamily: MONO, fontSize: 12.5 }}>{p.image || '–'}</span>)}
        {row('Policies', w.policies ? plural(w.policies, 'selects it', 'select it') : 'none selects it', w.policies ? undefined : 'var(--m-warn)')}
      </div>
      {main('Its lines in Security', () => toSecurity({ ref: w.key }), 'fw')}
      {d.cluster.full && p.node ? other('Its node', () => go({ lv: 'k8s', id: d.cluster.id, view: 'nodes', node: p.node }), 'server') : null}
      <h3 className="wm-h">{'Lines of ' + w.name + ' (' + lines.length + ')'}</h3>
      <LineList lines={lines} name={name} here={(x: any) => x === w.key} />
      {note('Each pod with its address and its node; the lines are those of its workload. IT Factory never opens a shell in a pod and never reads its logs or its secrets.')}
    </>
  );
}

// ---------- the level

function first(d: any, at: any) {
  if (d.view === 'nodes') {
    const n = d.nodes.find((x: any) => x.name === at.node) || d.nodes.find((x: any) => x.needs.length) || d.nodes[0];
    return n ? n.name : '';
  }
  if (d.view === 'pods') {
    const w = d.workloads.find((x: any) => x.pods.length);
    return w ? w.pods[0].name : '';
  }
  const b = d.namespaces.find((x: any) => !x.locked && !SYSTEM.includes(x.name));
  return b ? b.key : '';
}

export function K8sLevel({ d, at, go, onlyMe, call, openVm, reload }: { d: any; at: any; go: any; onlyMe: boolean; call: any; openVm: any; reload: () => void }) {
  const [sel, setSel] = React.useState(() => first(d, at));
  const [line, setLine] = React.useState('');
  let body, side;
  if (d.view === 'nodes') {
    body = <NodesBody d={d} sel={sel} setSel={setSel} onlyMe={onlyMe} go={go} />;
    side = <NodeSide d={d} n={d.nodes.find((x: any) => x.name === sel)} go={go} openVm={openVm} />;
  } else if (d.view === 'pods') {
    body = <PodsBody d={d} sel={sel} setSel={(p: any) => (setSel(p), setLine(''))} line={line} setLine={setLine} />;
    side = <PodSide d={d} sel={sel} line={line} go={go} />;
  } else {
    body = <NsBody d={d} sel={sel} setSel={setSel} onlyMe={onlyMe} go={go} />;
    side = <NsSide d={d} sel={sel} go={go} call={call} reload={reload} />;
  }
  return (
    <>
      <div className="wm-canvas">
        <Chips d={d} />
        {body}
      </div>
      <aside className="wm-side" aria-label="Details">
        {side}
      </aside>
    </>
  );
}

// the band Kubernetes clusters of a site's logical view
export function K8sOnSite({ list, go, onlyMe }: { list: any; go: any; onlyMe: any }) {
  if (!list || !list.length) return null;
  return (
    <section aria-label="Kubernetes clusters">
      {heading('Kubernetes clusters')}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 12 }}>
        {list.map((k: any) => (
          <button
            key={k.id}
            type="button"
            data-wire={'k8s:' + k.id}
            className={'wm-box' + (onlyMe && !k.needs ? ' dim' : '')}
            onClick={() => go({ lv: 'k8s', id: k.id, view: k.full ? 'nodes' : 'ns' })}
          >
            <span style={{ color: 'var(--m-sel)', display: 'flex' }}>{icon('server', 20)}</span>
            <span style={{ minWidth: 0, flex: 1 }}>
              <span className="wm-bn">{k.name}</span>
              <span className="wm-bs">{['Kubernetes' + (k.version ? ' ' + k.version : ''), plural(k.nodes, 'node'), plural(k.pods, 'pod')].join(' · ')}</span>
              {k.on.length || k.cni ? <span className="wm-bs">{[k.on.length ? 'on ' + k.on.join(', ') : '', k.cni].filter(Boolean).join(' · ')}</span> : null}
            </span>
            {k.needs ? <span className="wm-dotk" style={{ background: 'var(--m-warn)' }} role="img" aria-label={plural(k.needs, 'node needs', 'nodes need') + ' a look'} /> : null}
          </button>
        ))}
      </div>
    </section>
  );
}
