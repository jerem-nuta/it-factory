// 2.4d, Kubernetes inside the Dependency map (Jerem, 17 December 19:05 and 19:25; screens 17 to 19 of the 2.4 sample, "perfect" at 19:45).
// Nodes, for admins and the Security right: the VM and the AHV host behind each node, the switch ports, CPU and memory (metrics-server),
// storage (CSI) and network (CNI). Namespaces: the lines their NetworkPolicies allow, between them and with the outside. Then one
// namespace with its workloads and pods. A team sees the namespaces it owns; those of other teams are locked boxes that say only their
// team. Every answer comes from /api/map/k8s (itfactory/k8sinv.py), already cut by the server for the person.
import React from 'react';
import { Wires, mapIcon as icon, mapBar as bar } from './world.js';

const h = React.createElement;
const MONO = "'JetBrains Mono', Consolas, monospace";
const WARN = 85;
const SYSTEM = ['kube-system', 'kube-public', 'kube-node-lease'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const n1 = (x) => (Math.round(x * 10) / 10).toLocaleString('en-US');
const none = (x) => x === null || x === undefined;
const cores = (c) => (none(c) ? '–' : n1(c));
const milli = (c) => (none(c) ? '–' : c < 1 ? Math.round(c * 1000) + 'm' : n1(c));
const gib = (b) => (none(b) ? '–' : n1(b / 1073741824));
const mem = (b) => (none(b) ? '–' : b >= 1073741824 ? n1(b / 1073741824) + ' GiB' : Math.round(b / 1048576) + ' MiB');
const size = (b) => (!b ? '–' : b >= 1099511627776 ? n1(b / 1099511627776) + ' TiB' : Math.round(b / 1073741824).toLocaleString('en-US') + ' GiB');
const pct = (a, b) => (none(a) || !b ? null : Math.round((100 * a) / b));
const plural = (n, one, many) => (n || 0) + ' ' + (n === 1 ? one : many || one + 's');
const isSystem = (key) => SYSTEM.some((s) => key === 'ns:' + s);
const ofTeam = (t) => (/\bteam\b/i.test(t || '') ? t : 'team ' + (t || 'another team')); // "Platform team" stays so
function when(iso) {
  const t = new Date(iso || '');
  if (!iso || isNaN(t)) return '';
  const now = new Date(),
    hm = String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0'),
    day = (d) => d.getFullYear() * 400 + d.getMonth() * 32 + d.getDate();
  if (day(t) === day(now)) return 'today ' + hm;
  if (day(t) === day(new Date(now.getTime() - 864e5))) return 'yesterday ' + hm;
  return t.getDate() + ' ' + MONTHS[t.getMonth()] + ' ' + hm;
}

// Security opens where this browser tab left it (security.js keeps that in the session): written here, then the page opens.
function toSecurity(nav) {
  try {
    sessionStorage.setItem('itfactory.security.nav', JSON.stringify({ tab: nav.pick ? 'prot' : 'map', ref: nav.ref || '', pick: nav.pick || '' }));
  } catch (e) {
    // no storage here: Security opens on its first page
  }
  location.hash = 'Security';
}

// how a line is drawn
function look(x) {
  if (x.state === 'open') return { color: 'var(--m-warn)', dash: '6 4', word: 'open: no policy limits it' };
  if (x.state === 'wide') return { color: 'var(--m-warn)', dash: undefined, word: 'from every namespace' };
  if (isSystem(x.a) || isSystem(x.b)) return { color: 'var(--m-wire)', dash: '2 5', word: "the cluster's own traffic" };
  return { color: 'var(--m-ok)', dash: undefined, word: 'allowed by a NetworkPolicy' };
}

// ---------- small parts

const row = (label, value, color) =>
  h(
    'div',
    { key: label, style: { display: 'flex', justifyContent: 'space-between', gap: 12, padding: '7px 0', borderBottom: '1px solid var(--m-line)', fontSize: 14 } },
    h('span', { style: { color: 'var(--m-muted)', flex: 'none' } }, label),
    h('span', { style: { textAlign: 'right', minWidth: 0, overflowWrap: 'anywhere', color, fontWeight: color ? 600 : undefined } }, value),
  );
const title = (what, name) => h(React.Fragment, null, h('h3', { className: 'wm-h' }, what), h('div', { className: 'wm-bn', style: { fontSize: 19, overflowWrap: 'anywhere' } }, name));
const main = (text, onClick, ic) =>
  h(
    'button',
    { type: 'button', className: 'wm-btn', onClick, style: { justifyContent: 'center', minHeight: 42, background: 'var(--m-sel)', borderColor: 'var(--m-sel)', color: 'var(--m-bg)' } },
    ic ? icon(ic, 18) : null,
    text,
  );
const other = (text, onClick, ic) => h('button', { type: 'button', className: 'wm-btn', onClick, style: { justifyContent: 'center', minHeight: 42 } }, ic ? icon(ic, 18) : null, text);
const note = (text) => h('p', { className: 'wm-muted', style: { margin: 0, fontSize: 13 } }, text);
const heading = (text) => h('h3', { className: 'wm-h', style: { marginBottom: 8 } }, text);
const grid = { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: 12 };

function meter(label, text, p) {
  const hot = !none(p) && p >= WARN;
  return h(
    'span',
    { style: { display: 'flex', flexDirection: 'column', gap: 3 } },
    h(
      'span',
      { style: { display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 13 } },
      h('span', { style: { color: 'var(--m-muted)' } }, label),
      h('span', { style: hot ? { color: 'var(--m-warn)', fontWeight: 650 } : null }, text),
    ),
    bar(p),
  );
}

function Legend() {
  const line = (color, dash, text) =>
    h(
      'span',
      { key: text, style: { display: 'inline-flex', alignItems: 'center', gap: 8 } },
      h('svg', { width: 40, height: 10, 'aria-hidden': true }, h('path', { d: 'M2,5 H38', stroke: color, strokeWidth: 2, strokeDasharray: dash, fill: 'none' })),
      text,
    );
  return h(
    'div',
    { className: 'wm-row', style: { gap: 22, marginTop: 18, fontSize: 13, color: 'var(--m-muted)' } },
    line('var(--m-ok)', undefined, 'Allowed by a NetworkPolicy'),
    line('var(--m-warn)', '6 4', 'Open: no policy limits it'),
    line('var(--m-warn)', undefined, 'From every namespace'),
    line('var(--m-wire)', '2 5', "The cluster's own traffic"),
  );
}

function Chips({ d }) {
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
  return h(
    'div',
    { className: 'wm-row', style: { marginBottom: 16 } },
    list.map(([t, warn]) => h('span', { key: t, className: 'wm-chip' + (warn ? ' wm-warn' : '') }, t)),
  );
}

// a far end of a line: outside the cluster, a workload of another namespace, or the pods of another team (locked)
const endIcon = (b) => (b.locked ? 'lock' : b.kind === 'VM' ? 'vm' : b.kind === 'Anything' ? 'globe' : b.kind === 'Subnet' ? 'net' : b.kind === 'Every namespace' || b.ns ? 'group' : 'app');
const endName = (b) => (b.locked ? (b.kind === 'Pods' ? 'Pods' : b.kind || 'Locked') : b.name);
function endSub(b) {
  if (b.locked) return ofTeam(b.team);
  if (b.ns) return b.kind + ' · ' + b.ns;
  if (b.kind === 'Anything') return 'Any address, inside or outside';
  if (b.kind === 'Every namespace') return 'Any pod of any namespace';
  return [b.kind, b.addr, b.sub && 'in ' + b.sub, b.note].filter(Boolean).join(' · ');
}

function EndBox({ b, wire, sel, pick, lines, dim }) {
  const ports = [...new Set(lines.flatMap((x) => x.ports))].slice(0, 4).join(', ');
  const open = lines.some((x) => x.state === 'open');
  return h(
    'button',
    {
      type: 'button',
      'data-wire': wire,
      className: 'wm-box' + (b.locked ? ' locked' : '') + (sel ? ' sel' : '') + (dim ? ' dim' : ''),
      'aria-pressed': sel,
      onClick: pick,
      style: { cursor: 'pointer', alignItems: 'flex-start', borderStyle: open ? 'dashed' : undefined, borderColor: open && !sel ? 'var(--m-warn)' : undefined },
    },
    h('span', { style: { color: b.locked ? 'var(--m-muted)' : 'var(--m-sel)', display: 'flex', paddingTop: 2 } }, icon(endIcon(b), 20)),
    h(
      'span',
      { style: { minWidth: 0, flex: 1 } },
      h('span', { className: 'wm-bn' }, endName(b)),
      h('span', { className: 'wm-bs' }, endSub(b)),
      ports ? h('span', { className: 'wm-bs', style: { fontFamily: MONO, fontSize: 12.5 } }, ports) : null,
    ),
  );
}

// the lines of the selected item, each with its policy: a button opens it in Security
function LineList({ lines, name, here }) {
  if (!lines.length) return note('No line drawn.');
  return h(
    'ul',
    { style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 } },
    lines.map((x, i) => {
      const lk = look(x),
        into = here(x.b);
      return h(
        'li',
        { key: i, style: { fontSize: 14, borderLeft: '3px solid ' + lk.color, paddingLeft: 10 } },
        h(
          'span',
          { style: { display: 'block', fontWeight: 600 } },
          (into ? 'From ' + name(x.a) : 'To ' + name(x.b)) + ' · ',
          h('span', { style: { fontFamily: MONO, fontSize: 13 } }, x.ports.join(', ')),
        ),
        h('span', { className: 'wm-bs' }, lk.word),
        x.policies.length
          ? h(
              'span',
              { style: { display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 4 } },
              x.policies.map((p, j) =>
                h(
                  'button',
                  {
                    key: p,
                    type: 'button',
                    className: 'wm-chip',
                    style: { border: 0, cursor: 'pointer' },
                    onClick: () => toSecurity({ pick: (x.pids || [])[j] }),
                    'aria-label': 'Open the policy ' + p + ' in Security',
                  },
                  icon('fw', 13),
                  p,
                ),
              ),
            )
          : null,
      );
    }),
  );
}

// ---------- Nodes (admins and the Security right)

function NodeCard({ n, sel, pick, dim }) {
  const ok = n.ready && !n.cordoned;
  const cpu = none(n.cpu.used)
    ? ['CPU asked', cores(n.cpu.req) + ' of ' + cores(n.cpu.total) + ' cores', pct(n.cpu.req, n.cpu.total)]
    : ['CPU', cores(n.cpu.used) + ' of ' + cores(n.cpu.total) + ' cores', n.cpu.pct];
  const ram = none(n.mem.used)
    ? ['Memory asked', gib(n.mem.req) + ' of ' + gib(n.mem.total) + ' GiB', pct(n.mem.req, n.mem.total)]
    : ['Memory', gib(n.mem.used) + ' of ' + gib(n.mem.total) + ' GiB', n.mem.pct];
  return h(
    'button',
    {
      type: 'button',
      'data-wire': 'node:' + n.name,
      className: 'wm-box' + (sel ? ' sel' : '') + (dim ? ' dim' : ''),
      'aria-pressed': sel,
      onClick: pick,
      style: { flexDirection: 'column', alignItems: 'stretch', gap: 7, borderColor: n.needs.length && !sel ? 'var(--m-warn)' : undefined },
    },
    h(
      'span',
      { style: { display: 'flex', alignItems: 'center', gap: 8 } },
      h('span', { style: { color: 'var(--m-sel)', display: 'flex' } }, icon('server', 18)),
      h('span', { className: 'wm-bn', style: { flex: 1, minWidth: 0 } }, n.name),
      h('span', { style: { fontSize: 13, fontWeight: 650, color: ok ? 'var(--m-ok)' : 'var(--m-bad)' } }, !n.ready ? 'Not ready' : n.cordoned ? 'Cordoned' : 'Ready'),
    ),
    h('span', { className: 'wm-bs' }, [n.role, n.cidrs.length ? 'pods ' + n.cidrs.join(', ') : ''].filter(Boolean).join(' · ')),
    h(
      'span',
      { className: 'wm-bs' },
      n.vm
        ? [h('span', { key: 'i', style: { verticalAlign: '-3px', marginRight: 4, display: 'inline-flex' } }, icon('vm', 14)), n.vm.name + (n.host ? ' · on ' + n.host.name : '')]
        : n.ip
          ? n.ip + ' · no VM of Prism Central at this address'
          : 'No address read',
    ),
    n.ports && n.ports.length ? h('span', { className: 'wm-bs' }, n.ports.map((p) => p.nic + ' → ' + p.to + ' ' + p.port).join(' · ')) : null,
    meter(cpu[0], cpu[1], cpu[2]),
    meter(ram[0], ram[1], ram[2]),
    h('span', { className: 'wm-bs' }, n.pods[0] + ' of ' + n.pods[1] + ' pods'),
    n.needs.length ? h('span', { className: 'wm-bs', style: { color: 'var(--m-warn)', fontWeight: 600 } }, n.needs.join(' · ')) : null,
  );
}

function NodesBody({ d, sel, setSel, onlyMe, go }) {
  if (!d.nodes.length)
    return note(
      d.read.nodes === false
        ? 'The account of this cluster may not list its nodes: apply the YAML of Security again (Security, Sources, this cluster), then Read now.'
        : 'Nothing read inside this cluster yet: it is read at its next reading (Security, Sources, Read now).',
    );
  const cp = d.nodes.filter((n) => n.role === 'control plane'),
    wk = d.nodes.filter((n) => n.role !== 'control plane'),
    card = (n) => h(NodeCard, { key: n.name, n, sel: sel === n.name, pick: () => setSel(n.name), dim: onlyMe && !n.needs.length });
  const subnets = {};
  d.nodes.forEach((n) => {
    const k = n.subnet ? n.subnet.cidr : '';
    subnets[k] = subnets[k] || { s: n.subnet, n: 0 };
    subnets[k].n += 1;
  });
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 22 } },
    cp.length ? h('section', { 'aria-label': 'Control plane' }, heading('Control plane (' + cp.length + ')'), h('div', { style: grid }, cp.map(card))) : null,
    wk.length ? h('section', { 'aria-label': 'Workers' }, heading('Workers (' + wk.length + ')'), h('div', { style: grid }, wk.map(card))) : null,
    h(
      'section',
      { 'aria-label': 'Where they are plugged' },
      heading('Where they are plugged'),
      d.hosts.length
        ? h(
            'div',
            { style: grid },
            d.hosts.map((x) =>
              h(
                'button',
                { key: x.ref, type: 'button', className: 'wm-box', onClick: () => go({ lv: 'focus', ref: x.ref }), style: { alignItems: 'flex-start' } },
                h('span', { style: { color: 'var(--m-sel)', display: 'flex', paddingTop: 2 } }, icon('server', 20)),
                h(
                  'span',
                  { style: { minWidth: 0, flex: 1 } },
                  h('span', { className: 'wm-bn' }, x.name),
                  h('span', { className: 'wm-bs' }, 'AHV node of ' + x.cluster + ' · ' + x.nodes.join(' and ')),
                  x.ports.length ? h('span', { className: 'wm-bs' }, x.ports.map((p) => p.nic + ' → ' + p.to + ' ' + p.port).join(' · ')) : h('span', { className: 'wm-bs' }, 'No switch port known'),
                ),
              ),
            ),
          )
        : note('No node was found among the VMs of Prism Central (by its address): where they run and are plugged shows once it is.'),
    ),
    h(
      'section',
      { 'aria-label': 'Storage (CSI)', className: 'wm-card', style: { overflowX: 'auto' } },
      heading('Storage (CSI)'),
      d.classes.length
        ? h(
            'table',
            null,
            h(
              'thead',
              null,
              h(
                'tr',
                null,
                ['Storage class', 'Driver', 'Volumes', 'Size', 'Reclaim', 'Needs you'].map((t) => h('th', { key: t, scope: 'col' }, t)),
              ),
            ),
            h(
              'tbody',
              null,
              d.classes.map((c) =>
                h(
                  'tr',
                  { key: c.name },
                  h('td', null, h('span', { className: 'wm-bn' }, c.name), c.default ? h('span', { className: 'wm-bs' }, 'the default') : null),
                  h('td', { style: { fontFamily: MONO, fontSize: 13 } }, c.driver),
                  h('td', null, c.volumes),
                  h('td', null, size(c.bytes)),
                  h('td', null, c.reclaim),
                  h(
                    'td',
                    null,
                    c.pending
                      ? h('span', { className: 'wm-chip wm-warn' }, plural(c.pending, 'claim') + ' waiting')
                      : c.binding === 'WaitForFirstConsumer'
                        ? h('span', { className: 'wm-bs' }, 'bound when a pod starts')
                        : null,
                  ),
                ),
              ),
            ),
          )
        : note(d.read.classes === false ? 'The account may not list the storage classes: apply the YAML of Security again.' : 'No storage class.'),
      d.pending.length
        ? h(
            'p',
            { style: { margin: '10px 0 0', fontSize: 14, color: 'var(--m-warn)' } },
            'Waiting for a volume: ' +
              d.pending
                .slice(0, 8)
                .map((x) => x.ns + '/' + x.name + (x.class ? ' (' + x.class + ')' : ''))
                .join(', ') +
              (d.pending.length > 8 ? ' and ' + (d.pending.length - 8) + ' more' : '') +
              '.',
          )
        : null,
    ),
    h(
      'section',
      { 'aria-label': 'Network (CNI)', className: 'wm-card', style: { overflowX: 'auto' } },
      heading('Network (CNI)'),
      h(
        'table',
        null,
        h(
          'thead',
          null,
          h(
            'tr',
            null,
            ['Network', 'Value', 'From'].map((t) => h('th', { key: t, scope: 'col' }, t)),
          ),
        ),
        h(
          'tbody',
          null,
          h(
            'tr',
            null,
            h('td', null, 'Network plugin'),
            h('td', null, d.cni.name ? d.cni.name + (d.cni.version ? ' ' + d.cni.version : '') : 'Not found among its DaemonSets'),
            h('td', null, d.cni.ds ? 'its DaemonSet ' + d.cni.ds : ''),
          ),
          h(
            'tr',
            null,
            h('td', null, 'Pods'),
            h(
              'td',
              null,
              h('span', { style: { fontFamily: MONO, fontSize: 13 } }, d.pods.slice(0, 6).join(', ') + (d.pods.length > 6 ? ' …' : '')),
              d.pods.length ? h('span', { className: 'wm-bs' }, plural(d.pods.length, 'range') + ', one per node') : null,
            ),
            h('td', null, 'the nodes (podCIDR)'),
          ),
          h(
            'tr',
            null,
            h('td', null, 'Services'),
            h('td', null, d.kube ? h('span', { style: { fontFamily: MONO, fontSize: 13 } }, 'kubernetes at ' + d.kube) : '–'),
            h('td', null, 'the Service default/kubernetes'),
          ),
          h(
            'tr',
            null,
            h('td', null, 'LoadBalancer addresses'),
            h(
              'td',
              null,
              d.lb.length
                ? d.lb.map((x) =>
                    h(
                      'span',
                      { key: x.ns + x.name + x.ip, style: { display: 'block' } },
                      h('span', { style: { fontFamily: MONO, fontSize: 13 } }, x.ip),
                      ' · ' + x.ns + '/' + x.name,
                      h('span', { className: 'wm-bs', style: x.subnet ? null : { color: 'var(--m-warn)' } }, x.subnet ? 'in the subnet ' + x.subnet.name + ' of Network' : 'in no subnet of Network'),
                    ),
                  )
                : 'None',
            ),
            h('td', null, 'the Services of type LoadBalancer'),
          ),
          h(
            'tr',
            null,
            h('td', null, 'Nodes'),
            h(
              'td',
              null,
              Object.entries(subnets).map(([k, x]) =>
                h(
                  'span',
                  { key: k || 'none', style: { display: 'block' } },
                  k ? h('span', { style: { fontFamily: MONO, fontSize: 13 } }, k) : null,
                  h(
                    'span',
                    { className: 'wm-bs', style: k ? null : { color: 'var(--m-warn)' } },
                    k ? 'the subnet ' + x.s.name + ' of Network · ' + plural(x.n, 'node') : plural(x.n, 'node') + ' in no subnet of Network',
                  ),
                ),
              ),
            ),
            h('td', null, 'Prism Central and Network'),
          ),
        ),
      ),
    ),
  );
}

function NodeSide({ d, n, go, openVm }) {
  if (!n) return note('Pick a node to see where it runs and is plugged.');
  const path = [
    n.name + (n.cidrs.length ? ', pods ' + n.cidrs.join(', ') : ''),
    n.vm ? 'VM ' + n.vm.name + ' (' + n.vm.on + ')' : '',
    n.host ? 'AHV host ' + n.host.name : '',
    ...(n.ports || []).map((p) => p.nic + ' → ' + p.to + ' ' + p.port),
  ].filter(Boolean);
  return h(
    React.Fragment,
    null,
    title('Selected node', n.name),
    h(
      'div',
      null,
      row('Role', n.role),
      row('Status', (!n.ready ? 'Not ready' : n.cordoned ? 'Cordoned' : 'Ready') + (n.kubelet ? ' · kubelet ' + n.kubelet : ''), n.ready && !n.cordoned ? 'var(--m-ok)' : 'var(--m-bad)'),
      row(
        'CPU',
        (none(n.cpu.used) ? 'not read' : cores(n.cpu.used) + ' used') + ' of ' + cores(n.cpu.total) + ' cores · asks ' + cores(n.cpu.req),
        !none(n.cpu.pct) && n.cpu.pct >= WARN ? 'var(--m-warn)' : undefined,
      ),
      row(
        'Memory',
        (none(n.mem.used) ? 'not read' : gib(n.mem.used) + ' used') + ' of ' + gib(n.mem.total) + ' GiB · asks ' + gib(n.mem.req),
        !none(n.mem.pct) && n.mem.pct >= WARN ? 'var(--m-warn)' : undefined,
      ),
      row('Pods', n.pods[0] + ' of ' + n.pods[1]),
      d.cni.name ? row(d.cni.name, n.agent ? 'agent ' + n.agent : 'agent not found', n.agent === 'ready' ? 'var(--m-ok)' : 'var(--m-warn)') : null,
      row('Address', n.ip + (n.subnet ? ' · ' + n.subnet.name : '')),
      n.os ? row('System', n.os) : null,
      n.runtime ? row('Runtime', n.runtime) : null,
    ),
    n.needs.length
      ? h('div', { role: 'note', className: 'wm-chip wm-warn', style: { whiteSpace: 'normal', borderRadius: 10, padding: '6px 10px', fontSize: 13.5 } }, 'Needs a look: ' + n.needs.join(', '))
      : null,
    h('h3', { className: 'wm-h' }, 'Where it is plugged'),
    h(
      'ol',
      { style: { margin: 0, paddingLeft: 20, fontSize: 14, display: 'flex', flexDirection: 'column', gap: 3 } },
      path.map((t, i) => h('li', { key: i }, t)),
    ),
    n.vm && openVm ? main('Its VM page', () => openVm(n.vm.ref), 'vm') : null,
    n.host && n.host.ref ? other('Its AHV host on the map', () => go({ lv: 'focus', ref: n.host.ref }), 'server') : null,
    other('Its namespaces', () => go({ lv: 'k8s', id: d.cluster.id, view: 'ns' }), 'group'),
    note('Usage from metrics-server, read at each reading. The path from the node to the switch port comes from Prism Central and LLDP, as for any VM.'),
  );
}

// ---------- Namespaces

// a column of boxes, or what it lacks
function Column({ label, kids, empty, gap }) {
  return h(
    'section',
    { 'aria-label': label, style: { display: 'flex', flexDirection: 'column', gap: gap || 14, minWidth: 0 } },
    h('h3', { className: 'wm-h' }, label),
    kids.length ? kids : note(empty),
  );
}

// the ends of the lines, for each side: what comes in (left) and what goes out (right)
function sides(lines, here, ends) {
  const ins = [],
    outs = [];
  lines.forEach((x) => {
    if (!here(x.a) && ends[x.a] && !ins.includes(x.a)) ins.push(x.a);
    if (!here(x.b) && ends[x.b] && !outs.includes(x.b)) outs.push(x.b);
  });
  return [ins, outs];
}

// the lines as Wires draws them: two boxes of one column, not next to each other, joined beside the column
function wires(lines, here, order, sel, touches) {
  let n = 0;
  return lines.map((x) => {
    const lk = look(x),
      e = { a: here(x.a) ? x.a : 'L:' + x.a, b: here(x.b) ? x.b : 'R:' + x.b, color: lk.color, dash: lk.dash, faint: !!sel && !touches(x) };
    if (here(x.a) && here(x.b) && Math.abs(order.indexOf(x.a) - order.indexOf(x.b)) > 1) {
      e.mode = 'side';
      e.side = n % 2 ? 'r' : 'l';
      e.off = 18 + 8 * Math.floor(n / 2);
      n += 1;
    }
    return e;
  });
}

function NsBox({ b, sel, pick, open, dim }) {
  if (b.locked)
    return h(
      'button',
      { type: 'button', 'data-wire': b.key, className: 'wm-box locked' + (sel ? ' sel' : '') + (dim ? ' dim' : ''), 'aria-pressed': sel, onClick: pick },
      h('span', { style: { color: 'var(--m-muted)', display: 'flex' } }, icon('lock', 20)),
      h('span', { style: { minWidth: 0, flex: 1 } }, h('span', { className: 'wm-bn' }, b.count > 1 ? 'Namespaces × ' + b.count : 'A namespace'), h('span', { className: 'wm-bs' }, ofTeam(b.team))),
    );
  const sys = SYSTEM.includes(b.name),
    openText = sys ? '' : b.openIn && b.openOut ? 'no policy: open both ways' : b.openIn ? 'open coming in' : b.openOut ? 'open going out' : '';
  return h(
    'button',
    {
      type: 'button',
      'data-wire': b.key,
      className: 'wm-box' + (sel ? ' sel' : '') + (dim ? ' dim' : ''),
      'aria-pressed': sel,
      onClick: pick,
      onDoubleClick: open,
      style: { alignItems: 'flex-start', borderColor: openText && !sel ? 'var(--m-warn)' : undefined },
    },
    h('span', { style: { color: 'var(--m-sel)', display: 'flex', paddingTop: 2 } }, icon('group', 20)),
    h(
      'span',
      { style: { minWidth: 0, flex: 1 } },
      h('span', { className: 'wm-bn' }, b.name),
      h('span', { className: 'wm-bs' }, sys ? 'the cluster itself' : b.team ? ofTeam(b.team) : 'no team yet'),
      h('span', { className: 'wm-bs' }, plural(b.workloads, 'workload') + ' · ' + plural(b.pods, 'pod')),
      h('span', { className: 'wm-bs', style: openText ? { color: 'var(--m-warn)', fontWeight: 600 } : null }, openText || plural(b.policies, 'policy', 'policies')),
    ),
  );
}

function NsBody({ d, sel, setSel, onlyMe, go }) {
  const root = React.useRef(null);
  if (!d.namespaces.length) return note('Nothing read inside this cluster yet: it is read at its next reading.');
  const boxes = Object.fromEntries(d.namespaces.map((b) => [b.key, b])),
    ends = Object.fromEntries(d.outside.map((e) => [e.key, e])),
    here = (k) => !!boxes[k],
    order = d.namespaces.map((b) => b.key),
    [ins, outs] = sides(d.lines, here, ends),
    touches = (x) => x.a === sel || x.b === sel || 'L:' + x.a === sel || 'R:' + x.b === sel,
    edges = wires(d.lines, here, order, sel, touches),
    open = (b) => go({ lv: 'k8s', id: d.cluster.id, view: 'ns', ns: b.name }),
    endKid = (k, side) =>
      h(EndBox, {
        key: side + k,
        b: ends[k],
        wire: side + k,
        sel: sel === side + k,
        pick: () => setSel(sel === side + k ? '' : side + k),
        lines: d.lines.filter((x) => (side === 'L:' ? x.a : x.b) === k),
        dim: onlyMe && !d.lines.some((x) => (side === 'L:' ? x.a : x.b) === k && x.state !== 'allowed'),
      });
  return h(
    'div',
    null,
    h(
      'div',
      { ref: root, style: { position: 'relative' } },
      h(Wires, { root, edges, dep: JSON.stringify([order, ins, outs, sel, onlyMe]), moving: true }),
      h(
        'div',
        { className: 'wm-layer', style: { display: 'grid', gridTemplateColumns: 'minmax(180px, 1fr) minmax(220px, 300px) minmax(180px, 1fr)', gap: 64, alignItems: 'start' } },
        h(Column, { label: 'Comes in from outside', kids: ins.map((k) => endKid(k, 'L:')), empty: 'Nothing allowed in from outside.' }),
        h(Column, {
          label: 'Namespaces of ' + d.cluster.name,
          kids: d.namespaces.map((b) =>
            h(NsBox, {
              key: b.key,
              b,
              sel: sel === b.key,
              pick: () => setSel(sel === b.key ? '' : b.key),
              open: () => !b.locked && open(b),
              dim: onlyMe && (b.locked || SYSTEM.includes(b.name) || !(b.openIn || b.openOut || d.lines.some((x) => x.state === 'wide' && x.b === b.key))),
            }),
          ),
          empty: 'No namespace.',
          gap: 28, // room for the lines between two namespaces
        }),
        h(Column, { label: 'Outside the cluster', kids: outs.map((k) => endKid(k, 'R:')), empty: 'Nothing allowed out of the cluster.' }),
      ),
    ),
    h(Legend),
  );
}

function TeamPick({ d, b, call, reload }) {
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState('');
  const put = async (team) => {
    setBusy(true);
    setErr('');
    try {
      await call('PUT', '/api/map/k8s/team', { id: d.cluster.id, ns: b.name, team });
      reload();
    } catch (e) {
      setErr(e.message || 'This could not be saved.');
      setBusy(false);
    }
  };
  return h(
    'label',
    { style: { display: 'flex', flexDirection: 'column', gap: 6, fontSize: 14, fontWeight: 600 } },
    'Its team',
    h(
      'select',
      {
        value: b.teamFrom === 'admin' ? b.teamId : '',
        disabled: busy,
        onChange: (e) => put(e.target.value),
        style: { minHeight: 40, padding: '0 10px', borderRadius: 10, border: '1px solid var(--m-line)', background: 'var(--m-card)', color: 'var(--m-ink)', font: 'inherit' },
      },
      h('option', { value: '' }, 'As its label team= says' + (b.teamFrom === 'label' ? ' (' + b.team + ')' : b.label ? ' (' + b.label + ': no such team)' : ' (none)')),
      d.teams.map((t) => h('option', { key: t.id, value: t.id }, t.name)),
    ),
    err ? h('span', { role: 'alert', style: { color: 'var(--m-bad)', fontWeight: 600 } }, err) : null,
  );
}

function NsSide({ d, sel, go, call, reload }) {
  const boxes = Object.fromEntries(d.namespaces.map((b) => [b.key, b])),
    ends = Object.fromEntries(d.outside.map((e) => [e.key, e])),
    name = (k) => (boxes[k] ? (boxes[k].locked ? 'the namespaces of ' + ofTeam(boxes[k].team) : boxes[k].name) : ends[k] ? endName(ends[k]) : k),
    help = note('A team sees the namespaces it owns; the others are locked boxes that say only their team. An admin sets the owner team of each namespace, or IT Factory reads the label team= on it.');
  const k = sel.replace(/^[LR]:/, '');
  if (!sel || (!boxes[k] && !ends[k]))
    return h(React.Fragment, null, title('Namespaces', d.cluster.name), note('Pick a namespace or an end to see its lines. Double-click a namespace to open it.'), help);
  if (ends[k]) {
    const inSide = sel.startsWith('L:'),
      lines = d.lines.filter((x) => (inSide ? x.a : x.b) === k);
    return h(React.Fragment, null, title(inSide ? 'Comes in from' : 'Goes out to', endName(ends[k])), note(endSub(ends[k])), h(LineList, { lines, name, here: (x) => !!boxes[x] }), help);
  }
  const b = boxes[k],
    lines = d.lines.filter((x) => x.a === k || x.b === k);
  if (b.locked)
    return h(
      React.Fragment,
      null,
      title('Locked', (b.count > 1 ? b.count + ' namespaces of ' : 'A namespace of ') + ofTeam(b.team)),
      note('Only ' + ofTeam(b.team) + ' sees them in full. Their lines to yours show here.'),
      h(LineList, { lines, name, here: (x) => x === k }),
      help,
    );
  const sys = SYSTEM.includes(b.name);
  return h(
    React.Fragment,
    null,
    title('Selected namespace', b.name),
    h(
      'div',
      null,
      row('Team', sys ? 'the cluster itself' : b.team || 'no team yet'),
      row('Workloads', String(b.workloads)),
      row('Pods', String(b.pods)),
      row('Policies', String(b.policies)),
      sys ? null : row('Coming in', b.openIn ? 'open: no policy limits it' : 'only what its policies allow', b.openIn ? 'var(--m-warn)' : undefined),
      sys ? null : row('Going out', b.openOut ? 'open: no policy limits it' : 'only what its policies allow', b.openOut ? 'var(--m-warn)' : undefined),
      row('Seen', 'Hubble not read: what is allowed, not what flows'),
    ),
    d.cluster.admin && b.teamFrom !== undefined ? h(TeamPick, { key: b.key, d, b, call, reload }) : null,
    main('Open ' + b.name, () => go({ lv: 'k8s', id: d.cluster.id, view: 'ns', ns: b.name }), 'group'),
    other('Its rules in Security', () => toSecurity({ ref: 'cat:' + d.cluster.id + ':namespace: ' + b.name }), 'fw'),
    h('h3', { className: 'wm-h' }, 'Its lines (' + lines.length + ')'),
    h(LineList, { lines, name, here: (x) => x === k }),
    help,
  );
}

// ---------- One namespace: its workloads and pods

function Workload({ w, sel, pick }) {
  return h(
    'div',
    { 'data-wire': w.key, className: 'wm-card', style: { display: 'flex', flexDirection: 'column', gap: 6, padding: '10px 12px' } },
    h(
      'div',
      { style: { display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' } },
      h('span', { style: { color: 'var(--m-sel)', display: 'inline-flex', alignSelf: 'center' } }, icon('group', 18)),
      h('span', { className: 'wm-bn' }, w.name),
      h('span', { className: 'wm-bs', style: { flex: 1 } }, w.kind),
      w.services.length ? h('span', { className: 'wm-bs', style: { textAlign: 'right' } }, 'Service ' + w.services.join('; ')) : null,
    ),
    w.pods.map((p) =>
      h(
        'button',
        {
          key: p.name,
          type: 'button',
          className: 'wm-box' + (sel === p.name ? ' sel' : ''),
          'aria-pressed': sel === p.name,
          onClick: () => pick(p.name),
          style: { minHeight: 34, padding: '4px 10px', gap: '2px 8px', flexWrap: 'wrap' }, // a long name: its address and node go under it
        },
        h('span', { style: { display: 'flex', color: p.phase === 'Running' ? 'var(--m-sel)' : 'var(--m-warn)' } }, icon('app', 14)),
        h('span', { style: { flex: '1 1 auto', minWidth: 0, fontFamily: MONO, fontSize: 13, overflowWrap: 'anywhere' } }, p.name),
        h('span', { className: 'wm-bs', style: { marginLeft: 'auto', textAlign: 'right' } }, [p.ip, p.node].filter(Boolean).join(' · ')),
      ),
    ),
    w.count > w.pods.length ? h('span', { className: 'wm-bs' }, '+' + (w.count - w.pods.length) + ' more pods') : null,
    w.count ? null : h('span', { className: 'wm-bs' }, 'No pod running'),
  );
}

function Rest({ text, open, wire }) {
  return h(
    'div',
    {
      'data-wire': wire,
      className: 'wm-box',
      style: { borderStyle: 'dashed', cursor: 'default', alignItems: 'flex-start', borderColor: open ? 'var(--m-warn)' : 'var(--m-locked-line)', background: 'transparent' },
    },
    h('span', { style: { color: open ? 'var(--m-warn)' : 'var(--m-muted)', display: 'flex', paddingTop: 2 } }, icon(open ? 'globe' : 'group', 20)),
    h('span', { style: { minWidth: 0, flex: 1 } }, h('span', { className: 'wm-bn' }, 'Anything else'), h('span', { className: 'wm-bs', style: open ? { color: 'var(--m-warn)' } : null }, text)),
  );
}

function PodsBody({ d, sel, setSel, line, setLine }) {
  const root = React.useRef(null);
  const wls = Object.fromEntries(d.workloads.map((w) => [w.key, w])),
    ends = Object.fromEntries(d.ends.map((e) => [e.key, e])),
    here = (k) => !!wls[k],
    order = d.workloads.map((w) => w.key),
    [ins, outs] = sides(d.lines, here, ends),
    touches = (x) => x.a === line || x.b === line || 'L:' + x.a === line || 'R:' + x.b === line,
    edges = wires(d.lines, here, order, line, touches).concat([
      { a: 'L:rest', b: 'center', color: d.rest.openIn ? 'var(--m-warn)' : 'var(--m-muted)', dash: d.rest.openIn ? '6 4' : '2 6', faint: !!line },
      { a: 'center', b: 'R:rest', color: d.rest.openOut ? 'var(--m-warn)' : 'var(--m-muted)', dash: d.rest.openOut ? '6 4' : '2 6', faint: !!line },
    ]),
    endKid = (k, side) =>
      h(EndBox, {
        key: side + k,
        b: ends[k],
        wire: side + k,
        sel: line === side + k,
        pick: () => setLine(line === side + k ? '' : side + k),
        lines: d.lines.filter((x) => (side === 'L:' ? x.a : x.b) === k),
      });
  return h(
    'div',
    null,
    h(
      'div',
      { ref: root, style: { position: 'relative' } },
      h(Wires, { root, edges, dep: JSON.stringify([order, ins, outs, line, sel]), moving: true }),
      h(
        'div',
        { className: 'wm-layer', style: { display: 'grid', gridTemplateColumns: 'minmax(150px, 0.8fr) minmax(320px, 1.6fr) minmax(150px, 0.8fr)', gap: 48, alignItems: 'start' } },
        h(Column, {
          label: 'Comes in',
          kids: ins.map((k) => endKid(k, 'L:')).concat([h(Rest, { key: 'rest', text: d.rest.in, open: d.rest.openIn, wire: 'L:rest' })]),
          empty: '',
        }),
        h(
          'section',
          { 'aria-label': 'Namespace ' + d.ns + ': workloads and pods', style: { display: 'flex', flexDirection: 'column', gap: 14, minWidth: 0 } },
          h('h3', { className: 'wm-h' }, 'Namespace ' + d.ns + ': workloads and pods'),
          h(
            'div',
            { 'data-wire': 'center', style: { display: 'flex', flexDirection: 'column', gap: 26 } },
            d.workloads.length ? d.workloads.map((w) => h(Workload, { key: w.key, w, sel, pick: setSel })) : note('No workload read in ' + d.ns + '.'),
          ),
        ),
        h(Column, {
          label: 'Goes out',
          kids: outs.map((k) => endKid(k, 'R:')).concat([h(Rest, { key: 'rest', text: d.rest.out, open: d.rest.openOut, wire: 'R:rest' })]),
          empty: '',
        }),
      ),
    ),
    h(Legend),
  );
}

function PodSide({ d, sel, line, go }) {
  const wls = Object.fromEntries(d.workloads.map((w) => [w.key, w])),
    ends = Object.fromEntries(d.ends.map((e) => [e.key, e])),
    name = (k) => (wls[k] ? wls[k].name : ends[k] ? endName(ends[k]) : k);
  const k = line.replace(/^[LR]:/, '');
  if (line && ends[k]) {
    const inSide = line.startsWith('L:'),
      lines = d.lines.filter((x) => (inSide ? x.a : x.b) === k);
    return h(React.Fragment, null, title(inSide ? 'Comes in from' : 'Goes out to', endName(ends[k])), note(endSub(ends[k])), h(LineList, { lines, name, here: (x) => !!wls[x] }));
  }
  const w = d.workloads.find((x) => x.pods.some((p) => p.name === sel)),
    p = w && w.pods.find((x) => x.name === sel);
  if (!p) return h(React.Fragment, null, title('Namespace', d.ns), note('Pick a pod to see where it runs, or an end to see its lines.'));
  const lines = d.lines.filter((x) => x.a === w.key || x.b === w.key);
  return h(
    React.Fragment,
    null,
    title('Selected pod', p.name),
    h(
      'div',
      null,
      row('Workload', w.name + ' · ' + w.kind),
      row('Node', p.node + (p.host ? ' · ' + p.host : '')),
      row('Address', p.ip || '–'),
      row('Status', (p.phase || 'Unknown') + ' · ' + plural(p.restarts, 'restart'), p.phase === 'Running' ? 'var(--m-ok)' : 'var(--m-warn)'),
      row('CPU', p.use ? milli(p.use[0]) + ' of ' + milli(p.req[0]) + ' asked' : 'asks ' + milli(p.req[0])),
      row('Memory', p.use ? mem(p.use[1]) + ' of ' + mem(p.req[1]) + ' asked' : 'asks ' + mem(p.req[1])),
      row('Image', h('span', { style: { fontFamily: MONO, fontSize: 12.5 } }, p.image || '–')),
      row('Policies', w.policies ? plural(w.policies, 'selects it', 'select it') : 'none selects it', w.policies ? undefined : 'var(--m-warn)'),
    ),
    main('Its lines in Security', () => toSecurity({ ref: w.key }), 'fw'),
    d.cluster.full && p.node ? other('Its node', () => go({ lv: 'k8s', id: d.cluster.id, view: 'nodes', node: p.node }), 'server') : null,
    h('h3', { className: 'wm-h' }, 'Lines of ' + w.name + ' (' + lines.length + ')'),
    h(LineList, { lines, name, here: (x) => x === w.key }),
    note('Each pod with its address and its node; the lines are those of its workload. IT Factory never opens a shell in a pod and never reads its logs or its secrets.'),
  );
}

// ---------- the level

function first(d, at) {
  if (d.view === 'nodes') {
    const n = d.nodes.find((x) => x.name === at.node) || d.nodes.find((x) => x.needs.length) || d.nodes[0];
    return n ? n.name : '';
  }
  if (d.view === 'pods') {
    const w = d.workloads.find((x) => x.pods.length);
    return w ? w.pods[0].name : '';
  }
  const b = d.namespaces.find((x) => !x.locked && !SYSTEM.includes(x.name));
  return b ? b.key : '';
}

export function K8sLevel({ d, at, go, onlyMe, call, openVm, reload }) {
  const [sel, setSel] = React.useState(() => first(d, at));
  const [line, setLine] = React.useState('');
  let body, side;
  if (d.view === 'nodes') {
    body = h(NodesBody, { d, sel, setSel, onlyMe, go });
    side = h(NodeSide, { d, n: d.nodes.find((x) => x.name === sel), go, openVm });
  } else if (d.view === 'pods') {
    body = h(PodsBody, { d, sel, setSel: (p) => (setSel(p), setLine('')), line, setLine });
    side = h(PodSide, { d, sel, line, go });
  } else {
    body = h(NsBody, { d, sel, setSel, onlyMe, go });
    side = h(NsSide, { d, sel, go, call, reload });
  }
  return h(React.Fragment, null, h('div', { className: 'wm-canvas' }, h(Chips, { d }), body), h('aside', { className: 'wm-side', 'aria-label': 'Details' }, side));
}

// the band Kubernetes clusters of a site's logical view
export function K8sOnSite({ list, go, onlyMe }) {
  if (!list || !list.length) return null;
  return h(
    'section',
    { 'aria-label': 'Kubernetes clusters' },
    heading('Kubernetes clusters'),
    h(
      'div',
      { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 12 } },
      list.map((k) =>
        h(
          'button',
          {
            key: k.id,
            type: 'button',
            'data-wire': 'k8s:' + k.id,
            className: 'wm-box' + (onlyMe && !k.needs ? ' dim' : ''),
            onClick: () => go({ lv: 'k8s', id: k.id, view: k.full ? 'nodes' : 'ns' }),
          },
          h('span', { style: { color: 'var(--m-sel)', display: 'flex' } }, icon('server', 20)),
          h(
            'span',
            { style: { minWidth: 0, flex: 1 } },
            h('span', { className: 'wm-bn' }, k.name),
            h('span', { className: 'wm-bs' }, ['Kubernetes' + (k.version ? ' ' + k.version : ''), plural(k.nodes, 'node'), plural(k.pods, 'pod')].join(' · ')),
            k.on.length || k.cni ? h('span', { className: 'wm-bs' }, [k.on.length ? 'on ' + k.on.join(', ') : '', k.cni].filter(Boolean).join(' · ')) : null,
          ),
          k.needs ? h('span', { className: 'wm-dotk', style: { background: 'var(--m-warn)' }, role: 'img', 'aria-label': plural(k.needs, 'node needs', 'nodes need') + ' a look' }) : null,
        ),
      ),
    ),
  );
}
