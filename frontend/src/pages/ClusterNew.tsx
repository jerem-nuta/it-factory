import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act } from '../core/api';
import { download, pickFile } from '../core/browser';
import { MODES, NETW, NX_MODES, PLATS, brOf, defDomain, firstNet, freePort, modeFor, portAt, swPair, usedPorts } from '../core/clusters';
import { byName } from '../core/comps';
import { cidrOf, ip2n, isV4, n2ip, parseCsv } from '../core/nets';
import { Base } from '../core/page';
import { compHref, go } from '../core/router';
import { CFG, S, mainIn, nOf, toast, uniq } from '../core/state';
import { CatMenu } from '../core/tags';
import { PRISM_USER, WAYS, toAccess, wayCmd, wayLink, wayName } from '../core/ways';
import type { Comp, StateNet, StateRange2, Subnet } from '../core/answers';
import type { ChangeEvent } from 'react';

export interface StVals {
  plat: string;
  nodes: any;
  ctls: any;
  cl: any;
  need: any;
  wNeed: any;
  shown: any;
  err: string;
  dom?: any;
  env?: string;
  dist?: string;
  cni?: string;
  runOn?: string;
  envCats?: any[];
  deps?: any;
  envOn?: boolean;
  take?: boolean;
  name?: any;
  lbFrom?: string;
  lbTo?: string;
  pods?: any;
  svc?: any;
  cp?: string;
  w?: string;
  n?: string;
  vss?: any[];
  step?: number;
}
export interface ClusterNewState {
  step: number;
  plat: string;
  name: string;
  dom: string;
  env: string;
  n: number;
  nodes: any;
  ctls: any;
  vss: any[];
  busy: boolean;
  cl: any;
  need: any;
  deps: { [k: string]: boolean };
  take: boolean;
  waysOn: boolean;
  dist: string;
  cp: string;
  w: string;
  runOn: any;
  lbFrom: string;
  lbTo: string;
  cni: string;
  pods: string;
  svc: string;
  wNeed: any;
  envOn: boolean;
  envPick: { cl: boolean; nodes: boolean; ctls: boolean; ws: boolean };
  envCats: null | string[];
  catOpen: boolean;
  err: string;
  shown: Record<string, boolean>;
  over?: any[];
  imp?: null | { file: string; err: string };
}
export interface UpO {
  cp?: string;
  w?: string;
  need?: never;
  wNeed?: never;
  dist: string;
}

export const DISTS = [
  { id: 'kubeadm', t: 'Kubernetes (kubeadm)' },
  { id: 'nkp', t: 'Nutanix NKP' },
  { id: 'rke2', t: 'RKE2' },
  { id: 'k3s', t: 'k3s' },
  { id: 'openshift', t: 'OpenShift' },
  { id: 'mini', t: 'minikube or kind, one node' },
];

export const CNIS = ['Calico', 'Cilium', 'Flannel', 'Canal', 'Antrea', 'Other'];

// a network of a cluster (pods, services): /8 to /28
export const cnetOf = (t: string) => {
  const m = /^(\d+\.\d+\.\d+\.\d+)\/(\d{1,2})$/.exec((t || '').trim());
  if (!m || !isV4(m[1]) || +m[2] < 8 || +m[2] > 28) return null;
  const size = 2 ** (32 - (m as any)[2]),
    lo = Math.floor(ip2n(m[1]) / size) * size;
  return { lo, hi: lo + size - 1, text: n2ip(lo) + '/' + m[2] };
};

export const isHost = (e: any) => mainIn(CFG.type, e.kind) === 'Clusters' && !['Kubernetes', 'Oracle RAC'].includes(e.kind);

// ---------- New cluster from a CSV file: one line per setting, address, virtual switch (or bridge, or bond) and NIC
// columns: item, name, for, value
export const CL_CSV = {
  nutanix: {
    name: 'ahv-dr',
    set: [
      ['redundancy', '2'],
      ['category', 'Virtualization'],
      ['depends on', 'Core network'],
    ],
    cl: [
      ['Cluster virtual IP', '192.168.1.110'],
      ['Data services IP', '10.40.0.90'],
    ],
    items: [
      [
        'node',
        'n',
        3,
        [
          ['AHV host', '192.168.1.111'],
          ['IPMI', '172.16.10.91'],
        ],
      ],
      [
        'cvm',
        'cvm',
        3,
        [
          ['CVM', '192.168.1.114'],
          ['Backplane', '10.40.0.91'],
        ],
      ],
    ],
    net: [
      [
        'virtual switch',
        'vs0',
        'Management and CVM',
        'Active-backup',
        [
          ['eth0', 'sw-leaf-a Ethernet1/30'],
          ['eth1', 'sw-leaf-b Ethernet1/30'],
        ],
      ],
      [
        'virtual switch',
        'vs1',
        'Workloads',
        'LACP (802.3ad)',
        [
          ['eth2', 'sw-leaf-a Ethernet1/40'],
          ['eth3', 'sw-leaf-b Ethernet1/40'],
        ],
      ],
    ],
  },
  vmware: {
    name: 'vsphere-prod',
    set: [
      ['redundancy', '1'],
      ['category', 'Virtualization'],
      ['depends on', 'Core network'],
    ],
    cl: [['vCenter', '192.168.1.100']],
    items: [
      [
        'host',
        'h',
        2,
        [
          ['Management', '192.168.1.101'],
          ['vMotion', '10.40.0.101'],
          ['vSAN', '10.40.0.111'],
          ['iDRAC / iLO', '172.16.10.101'],
        ],
      ],
    ],
    net: [
      [
        'virtual switch',
        'vSwitch0',
        'Management and vMotion',
        'Active-backup',
        [
          ['vmnic0', 'sw-leaf-a Ethernet1/50'],
          ['vmnic1', 'sw-leaf-b Ethernet1/50'],
        ],
      ],
    ],
  },
  microsoft: {
    name: 'hv-clu',
    set: [
      ['redundancy', '2'],
      ['category', 'Virtualization'],
      ['depends on', 'Active Directory'],
    ],
    cl: [['Cluster name (CNO)', '192.168.1.140']],
    items: [
      [
        'host',
        'h',
        3,
        [
          ['Management', '192.168.1.141'],
          ['Storage 1 (SMB)', '10.40.0.141'],
          ['Storage 2 (SMB)', '10.40.0.151'],
          ['BMC', '172.16.10.141'],
        ],
      ],
    ],
    net: [
      [
        'virtual switch',
        'SETswitch0',
        'Management, storage and live migration',
        'Active-backup',
        [
          ['NIC1', 'sw-leaf-a Ethernet1/60'],
          ['NIC2', 'sw-leaf-b Ethernet1/60'],
        ],
      ],
    ],
  },
  oracle: {
    name: 'ora-rac',
    set: [
      ['redundancy', '1'],
      ['category', 'Database'],
      ['depends on', 'DNS'],
    ],
    cl: [
      ['SCAN 1', '192.168.1.160'],
      ['SCAN 2', '192.168.1.161'],
      ['SCAN 3', '192.168.1.162'],
    ],
    items: [
      [
        'node',
        'n',
        2,
        [
          ['Public', '192.168.1.163'],
          ['Node VIP', '192.168.1.165'],
          ['Private interconnect', '10.40.0.163'],
        ],
      ],
    ],
    net: [
      [
        'bond',
        'bond0',
        'Public and node VIP',
        'Active-backup',
        [
          ['eno1', 'sw-leaf-a Ethernet1/70'],
          ['eno2', 'sw-leaf-b Ethernet1/70'],
        ],
      ],
      [
        'bond',
        'bond1',
        'Private interconnect',
        'Active-backup',
        [
          ['eno3', 'sw-leaf-a Ethernet1/72'],
          ['eno4', 'sw-leaf-b Ethernet1/72'],
        ],
      ],
    ],
  },
  k8s: {
    name: 'k8s-lab',
    set: [
      ['distribution', 'Nutanix NKP'],
      ['runs on', 'ahv-prod'],
      ['network plugin', 'Calico'],
      ['redundancy', '2'],
      ['workers redundancy', '1'],
      ['category', 'Kubernetes'],
      ['depends on', 'Core network'],
    ],
    cl: [
      ['API server VIP', '10.20.0.40'],
      ['Ingress (public IP)', '10.20.0.50'],
    ],
    pool: '10.20.0.60-10.20.0.79',
    nets: [
      ['Pod network', '10.244.0.0/16'],
      ['Service network', '10.96.0.0/12'],
    ],
    items: [
      ['control plane', 'cp', 3, [['Node IP', '10.20.0.41']]],
      ['worker', 'w', 2, [['Node IP', '10.20.0.44']]],
    ],
    net: [],
  },
  other: {
    name: 'pve-prod',
    set: [
      ['redundancy', '2'],
      ['category', 'Virtualization'],
      ['depends on', 'Core network'],
    ],
    cl: [['Cluster virtual IP', '192.168.1.230']],
    items: [['node', 'n', 3, [['Management', '192.168.1.231']]]],
    net: [
      [
        'bridge',
        'vmbr0',
        'Management and virtual machines',
        'Active-backup',
        [
          ['eno1', 'sw-leaf-a Ethernet1/80'],
          ['eno2', 'sw-leaf-b Ethernet1/80'],
        ],
      ],
    ],
  },
};

export const csvCell = (v: any) => (/[",;\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v);

export const csvNames = (t: any) => {
  const sw = S.elements
      .filter((e) => e.kind === 'Switch')
      .sort(byName)
      .map((e) => e.name),
    host = S.elements.filter(isHost).sort(byName)[0],
    netw = S.elements.find((e) => e.kind === 'Network');
  const swap = (v: any) => v.replace(/^sw-leaf-a /, (sw[0] || 'sw-leaf-a') + ' ').replace(/^sw-leaf-b /, (sw[1] || sw[0] || 'sw-leaf-b') + ' ');
  return {
    ...t,
    set: t.set
      .map(([k, v]: any) => [k, k === 'runs on' ? (host ? host.name : 'bare metal') : k === 'depends on' && v === 'Core network' ? (netw ? netw.name : v) : v])
      .filter(([k, v]: any) => !(k === 'depends on' && !S.elements.some((e) => e.name.toLowerCase() === v.toLowerCase()))),
    net: t.net.map(([item, nm, use, mode, nics]: any) => [item, nm, use, mode, nics.map(([k, v]: any) => [k, swap(v)])]),
  };
};

export const clusterCsv = (plat: string) => {
  const t = csvNames((CL_CSV as any)[plat]),
    P_ = PLATS.find((x) => x.id === plat),
    rows = [
      ['item', 'name', 'for', 'value'],
      ['setting', 'platform', '', P_!.label],
      ['setting', 'domain', '', defDomain()],
      ['setting', 'environment', '', S.envNames[0]],
    ];
  t.set.forEach(([k, v]: any) => rows.push(['setting', k, '', v]));
  rows.push(['setting', 'add to environments', '', 'yes'], ['setting', 'take addresses in network', '', 'yes']);
  t.cl.forEach(([r, v]: any) => rows.push(['cluster', t.name, r, v]));
  if (t.pool) rows.push(['pool', t.name, 'Load balancer pool', t.pool]);
  (t.nets || []).forEach(([r, v]: any) => rows.push(['network', t.name, r, v]));
  t.items.forEach(([item, pre, count, roles]: any) => {
    for (let i = 0; i < count; i++) roles.forEach(([r, v]: any) => rows.push([item, t.name + '-' + pre + (i + 1), r, n2ip(ip2n(v) + i)]));
  });
  t.net.forEach(([item, nm, use, mode, nics]: any) => {
    rows.push([item, nm, use, mode]);
    nics.forEach(([k, v]: any) => rows.push(['nic', nm, k, v]));
  });
  return rows.map((r) => r.map(csvCell).join(',')).join('\r\n') + '\r\n';
};

// read a cluster CSV into the state of the New cluster form; returns { state, used, ignored }
export const readClusterCsv = (text: string, cur: any) => {
  const rows = parseCsv(text).rows,
    low = (x: string) => (x || '').trim().toLowerCase(),
    out: { ignored: string[]; notes: string[]; used: number } = { ignored: [], notes: [], used: 0 },
    bad = (r: any, why: string) => out.ignored.push(('Line ' + r.line + ': ' + why) as any);
  if (!rows.length || low(rows[0].cells[0]) !== 'item') return { error: 'The first line must be: item, name, for, value. Start from a template.' };
  const body = rows.slice(1),
    get = (r: any, k: number) => (r.cells[k] || '').trim();
  const setv = (k: string) => body.filter((r: any) => low(r.cells[0]) === 'setting' && low(r.cells[1]) === k).map((r: any) => get(r, 3));
  const platTxt = low(setv('platform')[0]),
    P_ = platTxt ? PLATS.find((x) => low(x.label) === platTxt || x.id === platTxt || low(x.label).split(' ')[0] === platTxt) : PLATS.find((x) => x.id === cur.plat);
  if (!P_) return { error: 'Unknown platform: ' + setv('platform')[0] + '. Use one of: ' + PLATS.map((x) => x.label).join(', ') + '.' };
  const K = !!P_.k8s,
    st: StVals = { plat: P_.id, nodes: {}, ctls: {}, cl: null, need: null, wNeed: null, shown: {}, err: '' };
  const kinds = K ? { 'control plane': 'cp', worker: 'w' } : P_.ctl ? { node: 'node', host: 'node', cvm: 'ctl' } : { node: 'node', host: 'node' };
  const order: any = { node: [], ctl: [], cp: [], w: [] },
    ips: Record<string, any> = {},
    vss: any[] = [],
    cl: any[] = [];
  body.forEach((r: any) => {
    const item = low(r.cells[0]),
      name = get(r, 1).toLowerCase(),
      role = get(r, 2),
      v = get(r, 3);
    if (item === 'setting') {
      const k = low(r.cells[1]);
      out.used++;
      if (k === 'platform') return;
      if (k === 'domain') return (st.dom = v.replace(/^\./, ''));
      if (k === 'environment') {
        const e = S.envNames.find((x) => low(x) === low(v));
        return e ? (st.env = e) : bad(r, 'the environment must be ' + S.envNames.join(', ').replace(/, ([^,]*)$/, ' or $1'));
      }
      if (k === 'redundancy') return /^\d+$/.test(v) ? (st.need = v) : bad(r, 'the redundancy is a number of nodes');
      if (k === 'workers redundancy') return K && /^\d+$/.test(v) ? (st.wNeed = v) : bad(r, K ? 'a number of workers' : 'only for Kubernetes');
      if (k === 'distribution') {
        const d = DISTS.find((x) => low(x.t) === low(v) || x.id === low(v));
        return K && d ? (st.dist = d.id) : bad(r, K ? 'unknown distribution: ' + v : 'only for Kubernetes');
      }
      if (k === 'network plugin') {
        const c = CNIS.find((x) => low(x) === low(v));
        return K && c ? (st.cni = c) : bad(r, 'unknown network plugin: ' + v);
      }
      if (k === 'runs on') {
        if (!K) return bad(r, 'only for Kubernetes');
        if (/bare metal|physical/i.test(v)) return (st.runOn = 'metal');
        const e = S.elements.find((x) => low(x.name) === low(v));
        return e ? (st.runOn = e.id) : bad(r, 'no component is called ' + v);
      }
      if (k === 'category') return (st.envCats = uniq((st.envCats || []).concat(v)));
      if (k === 'depends on') {
        const e = S.elements.find((x) => low(x.name) === low(v));
        if (!e) return bad(r, 'no component is called ' + v);
        return (st.deps = { ...(st.deps || {}), [e.id]: true });
      }
      if (k === 'add to environments') return (st.envOn = /^(yes|y|true|1|oui)$/i.test(v));
      if (k === 'take addresses in network') return (st.take = /^(yes|y|true|1|oui)$/i.test(v));
      out.used--;
      return bad(r, 'unknown setting: ' + get(r, 1));
    }
    if (item === 'cluster') {
      if (st.name && st.name !== name) return bad(r, 'another cluster name than ' + st.name);
      st.name = name;
      if (v) cl.push({ role, v });
      out.used++;
      return;
    }
    if (item === 'pool') {
      const m = /^(\S+)\s*(?:-|–|to)\s*(\S+)$/i.exec(v);
      if (!K || !m) return bad(r, K ? 'write the pool as first-last, like 10.20.0.60-10.20.0.79' : 'only for Kubernetes');
      st.lbFrom = m[1];
      st.lbTo = m[2];
      out.used++;
      return;
    }
    if (item === 'network') {
      if (!K) return bad(r, 'only for Kubernetes');
      if (/^pod/i.test(role)) st.pods = v;
      else if (/^serv/i.test(role)) st.svc = v;
      else return bad(r, 'for must be Pod network or Service network');
      out.used++;
      return;
    }
    if (['virtual switch', 'bridge', 'bond'].includes(item)) {
      const m = MODES.concat(NX_MODES.map((x) => x[0])).find((x) => low(x) === low(v));
      if (v && !m) return bad(r, 'unknown mode: ' + v);
      if (vss.some((x: any) => x.name === get(r, 1))) return bad(r, get(r, 1) + ' is there twice');
      vss.push({ name: get(r, 1), use: role, mode: modeFor(P_.id, m || 'Active-backup'), stop: !vss.length, nics: [] });
      out.used++;
      return;
    }
    if (item === 'nic') {
      let vs = vss.find((x: any) => x.name === get(r, 1));
      if (!vs) {
        vs = { name: get(r, 1), use: '', mode: modeFor(P_.id, 'Active-backup'), stop: !vss.length, nics: [] };
        vss.push(vs);
      }
      const m = /^(\S+)\s+(\S+)$/.exec(v),
        sw = m && S.elements.find((x) => low(x.name) === low(m[1]));
      if (!m || !sw) return bad(r, 'write the switch and the port of the first node, like sw-leaf-a Ethernet1/30');
      vs.nics.push({ nic: role, sw: sw.id, port: m[2] });
      out.used++;
      return;
    }
    const kk = (kinds as any)[item];
    if (!kk)
      return bad(
        r,
        'unknown item “' +
          get(r, 0) +
          '” for ' +
          P_.label +
          ': use ' +
          Object.keys(kinds)
            .concat('cluster', 'setting')
            .concat(K ? ['pool', 'network'] : [], ['nic'])
            .join(', '),
      );
    const roles = kk === 'ctl' ? P_.ctl!.roles : P_.roles,
      rr = roles.find((x) => low(x) === low(role));
    if (!rr) return bad(r, '“' + role + '” is not an address of a ' + (kk === 'ctl' ? P_.ctl!.word : get(r, 0)) + ': use ' + roles.join(', '));
    if (!name) return bad(r, 'no name');
    if (!order[kk].includes(name)) order[kk].push(name);
    ips[kk + '|' + name] = { ...(ips[kk + '|' + name] || {}), [rr]: v };
    out.used++;
  });
  const nodeNames = K ? order.cp.concat(order.w) : order.node,
    kinds2 = K ? order.cp.map(() => 'cp').concat(order.w.map(() => 'w')) : order.node.map(() => 'node');
  if (!nodeNames.length) return { error: 'No ' + (K ? 'control-plane or worker' : P_.word) + ' line: add one line per address of each ' + P_.word + '.' };
  nodeNames.forEach((nm: any, i: any) => {
    st.nodes[i] = { name: nm, ips: ips[kinds2[i] + '|' + nm] || {} };
  });
  order.ctl.forEach((nm: any, i: any) => {
    st.ctls[i] = { name: nm, ips: ips['ctl|' + nm] || {} };
  });
  if (P_.ctl && order.ctl.length !== order.node.length)
    out.notes.push(
      ('The file has ' +
        nOf(order.node.length, 'node', 'nodes') +
        ' and ' +
        nOf(order.ctl.length, P_.ctl.word, P_.ctl.word + 's') +
        ': the form keeps one ' +
        P_.ctl.word +
        ' per node. Give the missing addresses in the ' +
        P_.ctl.word +
        's step.') as any,
    );
  if (K) {
    st.cp = String(order.cp.length);
    st.w = String(order.w.length);
  } else st.n = String(nodeNames.length);
  st.cl = cl.length ? cl : null;
  if (vss.length) st.vss = vss;
  else if (!K) st.vss = firstNet(P_.id, '');
  if (!st.name) st.name = cur.name || '';
  st.step = 5;
  for (let i = 0; i < 64; i++) {
    st.shown['nodes' + i] = true;
    st.shown['ctls' + i] = true;
  }
  return { state: st, used: out.used, ignored: out.ignored, notes: out.notes };
};

export const bump = (ip: string, i: number) => (isV4(ip) ? n2ip(ip2n(ip) + i) : ip);

export const formPorts = (vss: any[], n: number) => {
  const o = new Set();
  vss.forEach((v: any) =>
    v.nics.forEach((k: any) => {
      for (let i = 0; i < n; i++) if (k.port) o.add(k.sw + '|' + portAt(k.port, i));
    }),
  );
  return o;
};

// [kind, label, port, path or user, who signs in to a web page, 'ip' to use the address even when there is a name]
export const USUAL_WAYS = {
  nutanix: {
    cl: [
      ['web', 'Prism Element', '9440', '', PRISM_USER],
      ['ssh', 'Prism leader', '', 'admin', '', 'ip'],
      ['ssh', 'Prism leader', '', 'nutanix', '', 'ip'],
    ],
    node: [['ssh', '', '', 'root']],
    ctl: [
      ['ssh', '', '', 'admin', '', 'ip'],
      ['ssh', '', '', 'nutanix', '', 'ip'],
    ],
    oob: [['web', 'IPMI', '', '', 'ADMIN']],
  },
  'nutanix-esxi': {
    cl: [
      ['web', 'Prism Element', '9440', '', PRISM_USER],
      ['ssh', 'Prism leader', '', 'admin', '', 'ip'],
      ['ssh', 'Prism leader', '', 'nutanix', '', 'ip'],
    ],
    node: [
      ['web', 'Host client', '', '/ui', 'root'],
      ['ssh', '', '', 'root'],
    ],
    ctl: [
      ['ssh', '', '', 'admin', '', 'ip'],
      ['ssh', '', '', 'nutanix', '', 'ip'],
    ],
    oob: [['web', 'IPMI', '', '', 'ADMIN']],
  },
  'nutanix-hyperv': {
    cl: [
      ['web', 'Prism Element', '9440', '', PRISM_USER],
      ['ssh', 'Prism leader', '', 'admin', '', 'ip'],
      ['ssh', 'Prism leader', '', 'nutanix', '', 'ip'],
    ],
    node: [['rdp', '', '', '']],
    ctl: [
      ['ssh', '', '', 'admin', '', 'ip'],
      ['ssh', '', '', 'nutanix', '', 'ip'],
    ],
    oob: [['web', 'IPMI', '', '', 'ADMIN']],
  },
  vmware: {
    vc: [['web', 'vCenter', '', '/ui', 'administrator@vsphere.local']],
    node: [
      ['web', 'Host client', '', '/ui'],
      ['ssh', '', '', 'root'],
    ],
    oob: [['web', 'iDRAC / iLO', '', '']],
  },
  microsoft: { node: [['rdp', '', '', '']], oob: [['web', 'BMC', '', '']] },
  oracle: { node: [['ssh', '', '', 'oracle']] },
  k8s: { node: [['ssh', '', '', '']] },
  other: {
    node: [
      ['web', 'Proxmox', '8006', ''],
      ['ssh', '', '', 'root'],
    ],
  },
};

export class ClusterNew extends Base<ClusterNewState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    if (S.clusterDraft) {
      const d = S.clusterDraft;
      S.clusterDraft = null;
      this.state = { ...this.state, ...d, shown: this.mark(64) };
    }
  }
  state: ClusterNewState = {
    step: 1,
    plat: 'nutanix',
    name: '',
    dom: defDomain(),
    env: S.envNames[0],
    n: 3,
    nodes: {},
    ctls: {},
    vss: firstNet('nutanix', freePort(swPair().filter(Boolean), 3, new Set())),
    busy: false,
    cl: null,
    need: null,
    deps: Object.fromEntries(
      S.elements
        .filter((e) => e.kind === 'Network')
        .slice(0, 1)
        .map((e) => [e.id, true]),
    ),
    take: true,
    waysOn: true,
    dist: 'kubeadm',
    cp: '3',
    w: '3',
    runOn: null,
    lbFrom: '',
    lbTo: '',
    cni: 'Calico',
    pods: '10.244.0.0/16',
    svc: '10.96.0.0/12',
    wNeed: null,
    envOn: true,
    envPick: { cl: true, nodes: true, ctls: true, ws: true },
    envCats: null,
    catOpen: false,
    err: '',
    shown: {},
  };
  renderVals() {
    const s0 = this.state,
      P_ = PLATS.find((x) => x.id === s0.plat),
      s: any = { ...s0, envCats: s0.envCats || [P_!.k8s ? 'Kubernetes' : 'Virtualization'] },
      K = !!P_!.k8s,
      cpN = K ? +s.cp : 0,
      wN = K ? Math.max(0, Math.min(50, Math.floor(+s.w) || 0)) : 0,
      n = K ? cpN + wN : Math.max(1, Math.min(32, +s.n || 1)),
      base = s.name.trim() || 'cluster',
      dom = s.dom.trim().replace(/^\./, ''),
      fq = (x: string) => (x ? x + (dom ? '.' + dom : '') : '');
    const up = (o: any) => this.setState({ ...o, err: '' });
    // Edit the whole cluster: the cluster and its parts are not in their own way (names, addresses, ports, ranges)
    const ED = s.edit || null,
      edIds = new Set(ED ? [ED.id, ...ED.ids] : []),
      edNames = new Set(S.elements.filter((e) => edIds.has(e.id)).map((e) => e.name.toLowerCase()));
    const freeName = (pre: string, i: number, bagKey: string) => {
      const used = new Set(
        Object.values(s[bagKey] || {})
          .map((b) => b && (b as any).name)
          .filter(Boolean),
      );
      let k = i + 1;
      while (used.has(pre + k)) k++;
      return pre + k;
    };
    const nodeName = (i: number) =>
      s.nodes[i] && s.nodes[i].name !== undefined
        ? s.nodes[i].name
        : ED
          ? K
            ? freeName(base + (i < cpN ? '-cp' : '-w'), i < cpN ? i : i - cpN, 'nodes')
            : freeName(base + '-' + (P_!.ctl ? 'n' : P_!.word === 'host' ? 'h' : 'n'), i, 'nodes')
          : K
            ? base + (i < cpN ? '-cp' + (i + 1) : '-w' + (i - cpN + 1))
            : base + '-' + (P_!.ctl ? 'n' : P_!.word === 'host' ? 'h' : 'n') + (i + 1);
    const kindOf = (i: number) => (K ? (i < cpN ? 'Control plane' : 'Worker') : P_!.node);
    const ctlName = (i: number) => (s.ctls[i] && s.ctls[i].name !== undefined ? s.ctls[i].name : ED ? freeName(base + '-cvm', i, 'ctls') : base + '-cvm' + (i + 1));
    const val = (bag: any, i: number, role: string) => bag[i]?.ips?.[role] || '';
    const clIps = s.cl || P_!.clRoles.map((role) => ({ role, v: '' }));
    // every address typed, for duplicates and clashes
    const all: { v: string; who: string; role: string }[] = [];
    for (let i = 0; i < n; i++) {
      P_!.roles.forEach((r) => all.push({ v: val(s.nodes, i, r), who: nodeName(i), role: r }));
      if (P_!.ctl) P_!.ctl.roles.forEach((r) => all.push({ v: val(s.ctls, i, r), who: ctlName(i), role: r }));
    }
    clIps.forEach((c: any) => all.push({ v: c.v, who: base, role: c.role }));
    const count: Record<string, any> = {};
    all.forEach((a: any) => {
      if (a.v.trim()) count[a.v.trim()] = (count[a.v.trim()] || 0) + 1;
    });
    const rangeName = (r: StateRange2, x: Subnet) =>
      r.type === 'dhcp'
        ? 'the DHCP range of ' + x.name
        : r.type === 'ipam'
          ? 'the ' + (r.note ? r.note.toLowerCase() : 'address pool') + ' of ' + (S.elements.find((e) => e.id === r.el)?.name || x.name)
          : 'a reserved range of ' + x.name + (r.note ? ' (' + r.note + ')' : '');
    const subOf = (ip: string) =>
      S.subnets.find((x) => {
        const c = cidrOf(x.cidr);
        return c && isV4(ip) && ip2n(ip) >= c.lo && ip2n(ip) <= c.hi;
      });
    const over = new Set(s.over || []);
    // Components replaced by this cluster (from a scan); deleted at Create, once the name is typed. The same rule as the server for the name.
    const rep = (s.replace || []).map((id: string) => S.elements.find((e) => e.id === id)).filter(Boolean),
      repIds = new Set(rep.map((e: any) => e.id)),
      repNames = new Set(rep.map((e: any) => e.name.toLowerCase()));
    const rpNeed = (() => {
      const by = (l: any[]) => l.sort((a: any, b: any) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
      const l = by(rep.filter((e: any) => rep.some((o: any) => o.part === e.id)));
      const top = l.length ? l : by(rep.filter((e: any) => !e.part));
      return (top[0] || by([...rep])[0])?.name || '';
    })();
    const rpOk = !rep.length || (s.rpTyped || '').trim() === rpNeed;
    const skip = new Set([...repIds, ...edIds]),
      skipNames = new Set([...repNames, ...edNames]);
    // addresses of the form taken in their subnet under another name: they can be taken over
    const otherName = (ip: string) => {
      const x = subOf(ip),
        t = x && x.ips.find((k) => k.ip === ip);
      if (
        !t ||
        S.elements.some((e) => !skip.has(e.id) && e.ips.includes(ip)) ||
        skipNames.has((t.host || '').toLowerCase()) ||
        all.some((a: any) => a.v.trim() === ip && (t.host === a.who || t.fqdn === fq(a.who)))
      )
        return null;
      return { x, t };
    };
    const clash = (v: string) => {
      const ip = v.trim();
      if (!ip) return '';
      if (!isV4(ip)) return 'Not an IPv4 address';
      if (count[ip] > 1) return 'Used twice in this form';
      if (inLb(ip)) return 'In the load balancer pool of this cluster';
      const e = S.elements.find((x) => !skip.has(x.id) && x.ips.includes(ip));
      if (e) return 'Already on ' + e.name;
      const x = subOf(ip);
      if (!x) return '';
      const c = cidrOf(x.cidr);
      if (ip2n(ip) === c!.lo || ip2n(ip) === c!.hi) return (ip2n(ip) === c!.lo ? 'Network' : 'Broadcast') + ' address of ' + x.name;
      if (x.gw === ip) return 'Gateway of ' + x.name;
      // an address taken for the same name (found by a scan, or written before) is taken over by the new component
      // Or, when the admin chose to, an address taken under another name
      const t = x.ips.find((k) => k.ip === ip);
      if (t && !over.has(ip) && !skipNames.has((t.host || '').toLowerCase()) && !all.some((a: any) => a.v.trim() === ip && (t.host === a.who || t.fqdn === fq(a.who))))
        return 'Taken in ' + x.name + ' by ' + (t.host || t.owner);
      if (t) return '';
      const r = (x.ranges || []).find((g) => !edIds.has(g.el) && isV4(g.from) && isV4(g.to) && ip2n(ip) >= ip2n(g.from) && ip2n(ip) <= ip2n(g.to));
      return r ? 'In ' + rangeName(r, x) : '';
    };
    const lb = { a: s.lbFrom.trim(), b: s.lbTo.trim() },
      inLb = (ip: string) => K && isV4(lb.a) && isV4(lb.b) && isV4(ip) && ip2n(ip) >= ip2n(lb.a) && ip2n(ip) <= ip2n(lb.b);
    const lbErr = (() => {
      if (!K || (!lb.a && !lb.b)) return '';
      if (!lb.a || !lb.b) return 'Give both ends of the pool';
      if (!isV4(lb.a) || !isV4(lb.b)) return 'Not an IPv4 address';
      const a = ip2n(lb.a),
        b = ip2n(lb.b);
      if (a > b) return 'The first address is after the last one';
      if (b - a > 1023) return 'At most 1024 addresses';
      const x = subOf(lb.a);
      if (x !== subOf(lb.b)) return 'Both ends must be in the same subnet';
      const mine = all.find((z: any) => isV4(z.v.trim()) && ip2n(z.v.trim()) >= a && ip2n(z.v.trim()) <= b);
      if (mine) return 'Contains ' + mine.v.trim() + ', ' + mine.role + ' of ' + mine.who;
      const e = S.elements.find((el) => !skip.has(el.id) && el.ips.some((ip) => isV4(ip) && ip2n(ip) >= a && ip2n(ip) <= b));
      if (e) return 'Contains an address of ' + e.name;
      if (!x) return '';
      const c = cidrOf(x.cidr);
      if (a <= c!.lo || b >= c!.hi) return 'Contains the network or broadcast address of ' + x.name;
      if (x.gw && ip2n(x.gw) >= a && ip2n(x.gw) <= b) return 'Contains the gateway of ' + x.name;
      const t = x.ips.find((k) => !skipNames.has((k.host || '').toLowerCase()) && ip2n(k.ip) >= a && ip2n(k.ip) <= b);
      if (t) return 'Contains ' + t.ip + ', taken by ' + (t.host || t.owner);
      const r = (x.ranges || []).find((g) => !edIds.has(g.el) && isV4(g.from) && isV4(g.to) && ip2n(g.from) <= b && a <= ip2n(g.to));
      return r ? 'Overlaps ' + rangeName(r, x) : '';
    })();
    const netErr = (t: string, what: string, other: string) => {
      const c = cnetOf(t);
      if (!c) return 'Not a network, like ' + (what === 'pods' ? '10.244.0.0/16' : '10.96.0.0/12');
      const x = S.subnets.find((k) => {
        const d = cidrOf(k.cidr);
        return d && d.lo <= c.hi && c.lo <= d.hi;
      });
      if (x) return 'Overlaps ' + x.name + ', ' + x.cidr + ': ' + what + ' could not reach it';
      const o = cnetOf(other);
      return o && o.lo <= c.hi && c.lo <= o.hi ? 'Overlaps the ' + (what === 'pods' ? 'service' : 'pod') + ' network' : '';
    };
    const podsErr = K ? netErr(s.pods, 'pods', s.svc) : '',
      svcErr = K ? netErr(s.svc, 'services', s.pods) : '';
    const cellErr = (v: any, need: boolean, key: string) => (need && !v.trim() && s.shown[key] ? 'Needed' : clash(v));
    const setIp = (bagKey: string, i: number, role: string, v: string) => {
      const bag = { ...s[bagKey] };
      bag[i] = { ...(bag[i] || {}), ips: { ...(bag[i]?.ips || {}), [role]: v.trim() } };
      up({ [bagKey]: bag });
    };
    const setName = (bagKey: string, i: number, v: string) => {
      const bag = { ...s[bagKey] };
      bag[i] = { ...(bag[i] || {}), name: v.trim().toLowerCase() };
      up({ [bagKey]: bag });
    };
    const fill = (bagKey: string, role: string, label: string) => () => {
      const first = val(s[bagKey], 0, role);
      if (!isV4(first)) return toast('Type the address of the first row, then Fill down.');
      const bag = { ...s[bagKey] };
      for (let i = 1; i < n; i++) bag[i] = { ...(bag[i] || {}), ips: { ...(bag[i]?.ips || {}), [role]: bump(first, i) } };
      up({ [bagKey]: bag });
      toast(label + ': ' + first + ' to ' + bump(first, n - 1));
    };
    const dropAt = (i: number) => {
      const shift = (bag: any) => {
        const o: Record<string, any> = {};
        Object.keys(bag || {})
          .map(Number)
          .forEach((k) => {
            if (k < i) o[k] = bag[k];
            else if (k > i) o[k - 1] = bag[k];
          });
        return o;
      };
      const p1 = i === 0 ? s.nodes[1]?.ports || {} : null,
        vss1 = p1 ? (s.vss || []).map((v: any) => ({ ...v, nics: v.nics.map((k: any) => ({ ...k, port: p1[v.name.trim() + '|' + k.nic.trim()] || k.port })) })) : s.vss;
      up({
        vss: vss1,
        nodes: shift(s.nodes),
        ctls: shift(s.ctls),
        need: null,
        ...(K ? (i < cpN ? { cp: String(cpN - 1) } : { w: String(wN - 1) }) : { n: String(n - 1) }),
      });
    };
    const rows = (bagKey: string, roles: string[], nameOf: (a: number) => any, what: string) =>
      Array.from({ length: n }, (_, i) => ({
        id: s[bagKey][i]?.id || '',
        extra: s[bagKey][i]?.extra || [],
        canDrop: !!ED && bagKey === 'nodes' && n > 1,
        drop: () => dropAt(i),
        dropAl: 'Remove ' + nameOf(i) + (P_!.ctl ? ' and its ' + P_!.ctl.word : ''),
        dropLabel: P_!.ctl ? 'Remove with its ' + P_!.ctl.word : 'Remove',
        name: nameOf(i),
        onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => setName(bagKey, i, e.target.value),
        nameAl: 'Name of ' + what + ' ' + (i + 1),
        fqdn: fq(nameOf(i)),
        sub: (K && bagKey === 'nodes' ? kindOf(i) + ' · ' : '') + fq(nameOf(i)),
        cells: roles.map((r, k) => {
          const v = val(s[bagKey], i, r),
            er = cellErr(v, k === 0, bagKey + i);
          return {
            v,
            on: (e: ChangeEvent<HTMLInputElement, HTMLInputElement>) => setIp(bagKey, i, r, e.target.value),
            al: r + ' address of ' + nameOf(i),
            ph: k === 0 ? 'Needed' : 'Optional',
            err: er,
            bad: !!er,
            line: er ? '#9b1219' : '#a0827f',
          };
        }),
      }));
    const cols = (bagKey: string, roles: string[]) => roles.map((r) => ({ label: r, fill: fill(bagKey, r, r), fillAl: 'Fill the ' + r + ' addresses down from the first row, one more each time' }));
    const nodeRows = rows('nodes', P_!.roles, nodeName, P_!.word),
      ctlRows = P_!.ctl ? rows('ctls', P_!.ctl.roles, ctlName, P_!.ctl.word) : [];
    const steps = [
      { k: 1, label: 'Platform and name' },
      { k: 2, label: P_!.word === 'host' ? 'Hosts' : 'Nodes' },
    ].concat(P_!.ctl ? [{ k: 3, label: P_!.ctl.word + 's' }] : [], [
      { k: 4, label: 'Cluster' },
      { k: 5, label: ED ? 'Check and save' : 'Check and create' },
    ]);
    const order = steps.map((x) => x.k),
      at = order.indexOf(s.step);
    const sameName = (x: string) => S.elements.find((e) => !skip.has(e.id) && e.name.toLowerCase() === x.toLowerCase());
    const showNet = !K || s.runOn === 'metal' || (s.runOn === null && !S.elements.some(isHost)),
      vss = s.vss || [],
      NW = (NETW as any)[P_!.id],
      defUse = NW.use,
      swName = (id: string) => S.elements.find((e) => e.id === id)?.name || '?';
    const useOf = (v: any, j: number) => (v.use === null ? (j === 0 ? defUse : '') : v.use);
    // When editing, each node keeps its own ports (s.nodes[i].ports, by vswitch|NIC); new ones count up from the first node
    const pkey = (v: any, k: any) => v.name.trim() + '|' + k.nic.trim();
    const portOf = (i: number, v: any, k: any) => {
      if (!ED || i === 0) return portAt(k.port, i);
      const o = s.nodes[i]?.ports?.[pkey(v, k)];
      return o != null ? o : portAt(k.port, i);
    };
    const taken = usedPorts(skip),
      count2: Record<string, any> = {};
    vss.forEach((v: any) =>
      v.nics.forEach((k: any) => {
        if (!k.sw) return;
        for (let i = 0; i < n; i++) {
          const pt = portOf(i, v, k);
          if (pt) {
            const key = k.sw + '|' + pt;
            count2[key] = (count2[key] || 0) + 1;
          }
        }
      }),
    );
    const portErrAt = (i: number, v: any, k: any) => {
      const pt = portOf(i, v, k),
        key = k.sw + '|' + pt;
      if (!pt || !k.sw) return '';
      if (count2[key] > 1) return pt + ' on ' + swName(k.sw) + ' is used twice in this form';
      if (taken.has(key)) return pt + ' on ' + swName(k.sw) + ' is already used by ' + taken.get(key);
      return '';
    };
    const portErr = (k: any, v: any) => {
      if (!k.port && !ED) return '';
      for (let i = 0; i < n; i++) {
        const e = portErrAt(i, v, k);
        if (e) return e;
      }
      return '';
    };
    const nicCount: Record<string, any> = {};
    vss.forEach((v: any) =>
      v.nics.forEach((k: any) => {
        const x = k.nic.trim();
        if (x) nicCount[x] = (nicCount[x] || 0) + 1;
      }),
    );
    const nicErr = (k: any) => (!k.nic.trim() ? 'Give the NIC a name' : nicCount[k.nic.trim()] > 1 ? 'Used twice' : '');
    const vsCount: Record<string, any> = {};
    vss.forEach((v: any) => {
      const x = v.name.trim();
      vsCount[x] = (vsCount[x] || 0) + 1;
    });
    const setVs = (j: number, o: { name: string } | { use: string } | { mode: string } | { stop: boolean }) =>
      up({ vss: vss.map((v: any, m: any) => (m === j ? { ...v, ...o } : v)), netTouched: true });
    const setNic = (j: number, q: number, o: { nic?: string; sw?: string; port?: string }) => setVs(j, { nics: vss[j].nics.map((k: any, m: any) => (m === q ? { ...k, ...o } : k)) } as any);
    const nextNic = (plus = 0) => NW.nic + (Math.max(NW.n0 - 1, ...vss.flatMap((v: any) => v.nics.map((k: any) => +((k.nic.match(/(\d+)$/) || [])[1] ?? -1)))) + 1 + plus);
    const names = [base].concat(
      nodeRows.map((r) => r.name),
      ctlRows.map((r) => r.name),
    );
    // what blocks each step
    const issues = (k: number) => {
      const out = [];
      if (k === 1) {
        if (!s.name.trim()) out.push('Give the cluster a name.');
        else if (sameName(base)) out.push('A component is already called ' + base + '.');
        if (K ? !(+s.w >= 0 && +s.w <= 50 && Math.floor(+s.w) === +s.w) : !(+s.n >= 1 && +s.n <= 32)) out.push(K ? 'Between 0 and 50 worker nodes.' : 'Between 1 and 32 ' + P_!.word + 's.');
      }
      const tab = (list: any[], what: string) =>
        list.forEach((r: any, i: number) => {
          if (!r.name.trim()) out.push(what + ' ' + (i + 1) + ' has no name.');
          else if (sameName(r.name)) out.push('A component is already called ' + r.name + '.');
          else if (names.filter((x) => x === r.name).length > 1) out.push(r.name + ' is used twice.');
          r.cells.forEach((c: any, j: number) => {
            if (j === 0 && !c.v) out.push(r.name + ': its ' + (k === 3 ? P_!.ctl!.roles[0] : P_!.roles[0]) + ' address is needed.');
            else if (c.v && clash(c.v)) out.push(r.name + ', ' + c.al.split(' address')[0] + ': ' + clash(c.v) + '.');
          });
        });
      if (k === 2) {
        tab(nodeRows, P_!.node);
        (showNet ? vss : []).forEach((v: any) => {
          const nm_ = v.name.trim();
          if (!nm_) out.push('Give each ' + NW.one + ' a name.');
          else if (vsCount[nm_] > 1) out.push('Two ' + NW.one + (NW.one === 'virtual switch' ? 'es' : 's') + ' are called ' + nm_ + '.');
          v.nics.forEach((q: any) => {
            if (nicErr(q)) out.push((nm_ || 'A ' + NW.one) + ', ' + (q.nic.trim() || 'a NIC') + ': ' + nicErr(q).toLowerCase() + '.');
            if (portErr(q, v)) out.push(portErr(q, v) + '.');
          });
        });
      }
      if (k === 3 && P_!.ctl) tab(ctlRows, P_!.ctl.word);
      if (k === 4 && K) {
        if (lbErr) out.push('Load balancer pool: ' + lbErr + '.');
        if (podsErr) out.push('Pod network: ' + podsErr + '.');
        if (svcErr) out.push('Service network: ' + svcErr + '.');
      }
      if (k === 4)
        clIps.forEach((c: any) => {
          if (c.v && clash(c.v)) out.push(c.role + ': ' + clash(c.v) + '.');
          if (c.v && !c.role.trim()) out.push(c.v + ': say what this address is for.');
        });
      return out;
    };
    const goTo = (k: number) => {
      const bad = order.filter((x) => x < k).find((x) => issues(x).length);
      if (bad && bad !== s.step) return up({ step: bad, shown: { ...s.shown, ...this.mark(n) } });
      up({ step: k });
    };
    const next = () => {
      const bad = issues(s.step);
      if (bad.length) return this.setState({ err: bad[0] + (bad.length > 1 ? ' (and ' + (bad.length - 1) + ' more)' : ''), shown: { ...s.shown, ...this.mark(n) } });
      up({ step: order[at + 1] });
      setTimeout(() => window.scrollTo(0, 0));
    };
    const gN = K ? cpN : n,
      needN = s.need === null ? P_!.need(gN) : Math.min(+s.need, gN);
    const wNeedN = s.wNeed === null ? Math.min(1, wN) : Math.min(+s.wNeed, wN),
      gWord = K ? 'control-plane node' : P_!.ctl ? P_!.ctl.word : P_!.word;
    const hosts = S.elements.filter(isHost).sort(byName);
    const runOn = s.runOn !== null ? s.runOn : (hosts.find((e) => e.env === s.env) || hosts[0])?.id || 'metal',
      onHost = K && runOn !== 'metal' && hosts.find((e) => e.id === runOn);
    const deps = S.elements.filter((e) => ['Network', 'Switch', 'DNS service', 'Directory'].includes(e.kind));
    const swUsed = new Set(showNet ? vss.flatMap((v: any) => v.nics.map((k: any) => k.sw)).filter(Boolean) : []),
      swFollow = showNet && swUsed.size > 0;
    const depOn = (e: any) => (e.kind === 'Switch' && swFollow ? swUsed.has(e.id) : !!s.deps[e.id]);
    const clRows = clIps.map((c: any, i: any) => {
      const er = c.v ? clash(c.v) : '';
      return {
        role: c.role,
        onRole: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ cl: clIps.map((x: any, j: any) => (j === i ? { ...x, role: e.target.value } : x)) }),
        roleAl: 'What address ' + (i + 1) + ' is for',
        hint: (P_!.hints as any)[c.role] || '',
        v: c.v,
        on: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ cl: clIps.map((x: any, j: any) => (j === i ? { ...x, v: e.target.value.trim() } : x)) }),
        al: c.role + ' address of the cluster',
        ph: 'IP address',
        err: er,
        bad: !!er,
        line: er ? '#9b1219' : '#a0827f',
        del: () => up({ cl: clIps.filter((_: any, j: any) => j !== i) }),
        delAl: 'Remove the address for ' + c.role,
      };
    });
    // review
    const addrs: { ip: string; who: string; role: string }[] = [];
    nodeRows.forEach((r) => r.cells.forEach((c, k) => c.v && addrs.push({ ip: c.v, who: r.name, role: P_!.roles[k] })));
    ctlRows.forEach((r) => r.cells.forEach((c, k) => c.v && addrs.push({ ip: c.v, who: r.name, role: P_!.ctl!.roles[k] })));
    clIps.forEach((c: any) => c.v && addrs.push({ ip: c.v, who: base, role: c.role }));
    const inSub = addrs.filter((a: any) => subOf(a.ip)),
      outSub = addrs.filter((a: any) => !subOf(a.ip)),
      lbSub = K && lb.a && !lbErr ? subOf(lb.a) : null;
    // the network a node gets: the layout with its own ports. When editing, a node keeps the network it has until the layout or a port is changed
    const netFor = (r: any, i: number) =>
      ED && !s.netTouched && elOf(r.id)
        ? elOf(r.id)!.net
        : vss.map((v: any, j: any) => ({
            name: v.name.trim(),
            use: useOf(v, j),
            bond: modeFor(P_!.id, v.mode) === 'No bond' ? '' : NW.bond(v.name.trim()),
            mode: modeFor(P_!.id, v.mode),
            stop: v.stop,
            nics: v.nics.filter((k: any) => k.sw).map((k: any) => ({ nic: k.nic.trim(), sw: k.sw, port: portOf(i, v, k) })),
          }));
    const nicText = (i: number) =>
      vss.length
        ? vss
            .map(
              (v: any) =>
                v.name.trim() + ' (' + modeFor(s.plat, v.mode) + '): ' + (v.nics.map((k: any) => k.nic + ' → ' + swName(k.sw) + (portOf(i, v, k) ? ' ' + portOf(i, v, k) : '')).join(', ') || 'no NIC'),
            )
            .join('; ')
        : 'No uplink';
    const ipText = (r: any, roles: string[]) =>
      r.cells
        .map((c: any, k: number) => (c.v ? roles[k] + ' ' + c.v : ''))
        .filter(Boolean)
        .join(', ');
    const allIssues = order.filter((k) => k < 5).flatMap(issues);
    const inEnv = (f: string) => S.servers.find((x) => x.f.toLowerCase() === f.toLowerCase());
    const clIp = clIps.find((c: any) => c.v)?.v || '';
    const envGroups = (
      K
        ? [
            {
              k: 'nodes',
              label: 'Its ' + nOf(cpN, 'control-plane node', 'control-plane nodes'),
              list: nodeRows.slice(0, cpN).map((r) => ({ id: r.id, name: r.name, f: r.fqdn, ip: r.cells[0].v })),
            },
          ].concat(
            wN
              ? [
                  {
                    k: 'ws',
                    label: 'Its ' + nOf(wN, 'worker', 'workers'),
                    list: nodeRows.slice(cpN).map((r) => ({ id: r.id, name: r.name, f: r.fqdn, ip: r.cells[0].v })),
                  },
                ]
              : [],
          )
        : [{ k: 'nodes', label: 'Its ' + nOf(n, P_!.word, P_!.word + 's'), list: nodeRows.map((r) => ({ id: r.id, name: r.name, f: r.fqdn, ip: r.cells[0].v })) }]
    ).concat(
      P_!.ctl
        ? [
            {
              k: 'ctls',
              label: 'Its ' + nOf(n, P_!.ctl.word, P_!.ctl.word + 's'),
              list: ctlRows.map((r) => ({ id: r.id, name: r.name, f: r.fqdn, ip: r.cells[0].v })),
            },
          ]
        : [],
    );
    const envCl = { id: ED ? ED.id : '', name: base, f: fq(base), ip: clIp },
      envParts = envGroups
        .filter((g) => (s.envPick as any)[g.k])
        .flatMap((g) => g.list)
        .filter((x) => x.f && x.ip);
    const envAll = s.envOn && envCl.ip ? [envCl].concat(envParts) : [];
    const wasIn = (x: any) => {
      const e = x.id && S.elements.find((k) => k.id === x.id);
      return !!(e && (e.fqdns || [])[0] && inEnv(e.fqdns[0]));
    };
    const envNew = envAll.filter((x) => !inEnv(x.f) && !wasIn(x)),
      envOld = envAll.filter((x) => inEnv(x.f) || wasIn(x));
    const UW = (USUAL_WAYS as any)[P_!.id] || {},
      oobRole = P_!.roles.find((r) => /IPMI|iDRAC|iLO|BMC/.test(r));
    const mkWays = (list: any, host: string, ip?: string) =>
      host
        ? (list || []).map(([kind, label, port, extra, user, via]: any) => ({
            kind,
            label,
            host: via === 'ip' ? ip || host : host,
            port,
            extra,
            user: user || '',
            url: '',
          }))
        : [];
    const vcIp = clIps.find((c: any) => c.role === 'vCenter' && c.v)?.v;
    const usual = !s.waysOn
      ? { cl: [], node: () => [], ctl: () => [] }
      : {
          cl: P_!.id === 'vmware' ? mkWays(UW.vc, vcIp) : mkWays(UW.cl, dom ? fq(base) : clIp, clIp),
          node: (r: any) => mkWays(UW.node, dom ? r.fqdn : r.cells[0].v, r.cells[0].v).concat(oobRole ? mkWays(UW.oob, r.cells[P_!.roles.indexOf(oobRole)]?.v) : []),
          ctl: (r: any) => mkWays(UW.ctl, dom ? r.fqdn : r.cells[0].v, r.cells[0].v),
        };
    const wayText = (w: any) => wayName(w) + ' ' + (wayCmd(w) || wayLink(w)) + (w.user ? ' as ' + w.user : '');
    const usualText = [
      usual.cl.length ? usual.cl.map(wayName).join(', ') + ' on the cluster' : '',
      (UW.node || []).length ? (UW.node || []).map(([k, l, , x]: any) => (l || WAYS[k][0]) + (x && k === 'ssh' ? ' ' + x : '')).join(' and ') + ' on each ' + P_!.word : '',
      (UW.ctl || []).length && P_!.ctl ? (UW.ctl || []).map(([k, l, , x]: any) => (l || WAYS[k][0]) + (x ? ' ' + x : '')).join(', ') + ' on each ' + P_!.ctl.word : '',
      oobRole && UW.oob ? 'the ' + oobRole + ' page of each ' + P_!.word + ' that has one' : '',
    ]
      .filter(Boolean)
      .join(', ');
    const review = [
      {
        title: 'The cluster',
        items: [base + ' (' + P_!.cl + (K ? ', ' + DISTS.find((d) => d.id === s.dist)!.t : '') + '), ' + s.env + (dom ? ', ' + fq(base) : '')].concat(
          clIps.filter((c: any) => c.v).map((c: any) => c.role + ': ' + c.v),
          K && lb.a ? ['Load balancer pool: ' + lb.a + ' to ' + lb.b] : [],
          K ? ['Pods: ' + s.pods.trim() + ' (' + s.cni + '), services: ' + s.svc.trim()] : [],
          K && wN ? ['Its workers: it needs at least ' + wNeedN + ' of ' + wN] : [],
          [
            'It needs at least ' + needN + ' of its ' + gN + ' ' + gWord + 's',
            'It depends on: ' +
              (deps
                .filter(depOn)
                .map((e) => e.name)
                .join(', ') || 'nothing else'),
          ],
        ),
      },
      {
        title: nOf(n, P_!.node, P_!.node + 's'),
        items: nodeRows.map((r, i) => r.name + ': ' + (K ? kindOf(i) + ', ' : '') + ipText(r, P_!.roles) + '. ' + (onHost ? 'Runs on ' + onHost.name : nicText(i))),
      },
    ].concat(
      P_!.ctl
        ? [
            {
              title: nOf(n, P_!.ctl.word, P_!.ctl.word + 's'),
              items: ctlRows.map((r, i) => r.name + ': ' + ipText(r, P_!.ctl.roles) + '. Runs on ' + nodeRows[i].name),
            },
          ]
        : [],
      s.take
        ? [
            {
              title: 'Addresses taken in Network',
              items:
                inSub.length || lbSub
                  ? inSub
                      .map((a: any) => a.ip + ' in ' + subOf(a.ip)!.name + ', for ' + a.who + ' (' + a.role + ')')
                      .concat(lbSub ? [lb.a + ' to ' + lb.b + ' in ' + lbSub.name + ', the load balancer pool of ' + base] : [])
                  : ['None of these addresses is in one of your subnets.'],
            },
          ]
        : [],
      outSub.length ? [{ title: 'Not in a subnet: only written on the components', items: outSub.map((a: any) => a.ip + ', ' + a.who + ' (' + a.role + ')') }] : [],
      ED
        ? [
            {
              title: 'How to access them',
              items: ['Every part keeps its own, following its new name and addresses.'].concat(
                s.waysOn
                  ? nodeRows
                      .filter((r) => !r.id)
                      .flatMap((r) => usual.node(r).map((w: any) => r.name + ' (new): ' + wayText(w)))
                      .concat(ctlRows.filter((r) => !r.id).flatMap((r) => usual.ctl(r).map((w: any) => r.name + ' (new): ' + wayText(w))))
                  : [],
              ),
            },
          ]
        : s.waysOn
          ? [
              {
                title: 'How to access them',
                items: [].concat(
                  usual.cl.map((w: any) => base + ': ' + wayText(w)),
                  nodeRows.flatMap((r) => usual.node(r).map((w: any) => r.name + ': ' + wayText(w))) as any,
                  ctlRows.flatMap((r) => usual.ctl(r).map((w: any) => r.name + ': ' + wayText(w))) as any,
                ),
              },
            ]
          : [],
      envAll.length
        ? [
            {
              title: 'Added in Environments',
              items: envNew
                .map((x, k) => (x === envCl ? 'One row: ' : 'Listed under it: ') + x.f + ', ' + x.ip + (x === envCl ? ', ' + s.env + (s.envCats.length ? ', ' + s.envCats.join(', ') : '') : ''))
                .concat(envOld.map((x) => x.f + ' is already there: kept as it is, and listed under it')),
            },
          ]
        : [],
    );
    const pairs = (r: any, roles: string[]) => r.cells.map((cell: any, k: number) => ({ role: roles[k], ip: cell.v })).concat(r.extra || []);
    const elOf = (id: string) => (id ? S.elements.find((e) => e.id === id) : null),
      clEl = ED ? elOf(ED.id) : null;
    // the nodes that do not share the layout of the first one today (the layout of a cluster is one for all)
    const netDiffers = ED
      ? (() => {
          const sh = (l: StateNet[]) => JSON.stringify((l || []).map((v) => [v.name, v.mode, v.nics.map((k) => [k.nic, k.sw])]));
          const ns = nodeRows.map((r) => elOf(r.id)).filter(Boolean);
          return ns.filter((x) => sh(x!.net) !== sh(ns[0]!.net)).map((x) => x!.name);
        })()
      : [];
    const removed = ED
      ? ED.ids
          .filter((id: string) => !nodeRows.some((r) => r.id === id) && !ctlRows.some((r) => r.id === id))
          .map(elOf)
          .filter(Boolean)
      : [];
    const rmOk = !removed.length || (s.rmTyped || '').trim() === ED.name;
    const changes =
      !ED || !clEl
        ? []
        : (() => {
            const out = [],
              oldDom = ED.fq.split('.').slice(1).join('.');
            const cmp = (x: Comp, name: string, list: { role: string; ip: string }[]) => {
              if (x.name !== name) out.push(x.name + ' renamed ' + name);
              const old: Record<string, string> = {},
                nw: Record<string, any> = {};
              Object.entries(x.roles || {}).forEach(([ip, r]) => {
                old[r] = ip;
              });
              x.ips
                .filter((ip) => !x.roles?.[ip])
                .forEach((ip) => {
                  old.Address = ip;
                });
              list.filter(((q: string) => (q as any).ip) as any).forEach(((q: any) => {
                nw[q.role] = q.ip;
              }) as any);
              uniq(Object.keys(old).concat(Object.keys(nw))).forEach((r) => {
                if ((old[r] || '') !== (nw[r] || '')) out.push(name + ' ' + r + ': ' + (old[r] || 'none') + ' → ' + (nw[r] || 'none'));
              });
            };
            if ((clEl.env || '') !== s.env) out.push('Environment: ' + (clEl.env || 'none') + ' → ' + s.env);
            if (oldDom !== dom) out.push('Domain: ' + (oldDom || 'none') + ' → ' + (dom || 'none'));
            cmp(
              clEl,
              base,
              clIps.filter((q: any) => q.v).map((q: any) => ({ role: q.role, ip: q.v })),
            );
            nodeRows.forEach((r) => {
              const x = elOf(r.id);
              if (!x) out.push(r.name + ' added');
              else cmp(x, r.name, pairs(r, P_!.roles));
            });
            ctlRows.forEach((r) => {
              const x = elOf(r.id);
              if (!x) out.push(r.name + ' added');
              else cmp(x, r.name, pairs(r, P_!.ctl!.roles));
            });
            removed.forEach((x: any) => out.push(x.name + ' removed'));
            const g0 = (clEl.deps || []).filter((d) => d.ids);
            if (g0[0] && +g0[0].need! !== needN) out.push('It needs at least ' + needN + ' of its ' + gN + ' ' + gWord + 's (was ' + g0[0].need + ')');
            const d0 = (clEl.deps || [])
                .filter((d) => d.id && !(K && d.id === runOn))
                .map((d) => d.id)
                .sort()
                .join(),
              d1 = deps
                .filter(depOn)
                .map((e) => e.id)
                .sort()
                .join();
            if (d0 !== d1)
              out.push(
                'It depends on: ' +
                  (deps
                    .filter(depOn)
                    .map((e) => e.name)
                    .join(', ') || 'nothing else'),
              );
            const p0 = (clEl.ranges || []).find((r) => r.role === 'Load balancer pool');
            if (K && (p0 ? p0.from + '-' + p0.to : '') !== (lb.a ? lb.a + '-' + lb.b : '')) out.push('Load balancer pool: ' + (lb.a ? lb.a + ' to ' + lb.b : 'none'));
            if (s.netTouched && !onHost) {
              const shape = (l: StateNet[]) => JSON.stringify((l || []).map((v: any) => [v.name, v.use || '', v.mode, !!v.stop, v.nics.map((k: any) => [k.nic, k.sw])]));
              const first = nodeRows.map((r) => elOf(r.id)).find(Boolean),
                nw0 = netFor(nodeRows[0], 0);
              if (!first || shape(first.net) !== shape(nw0) || netDiffers.length)
                out.push(
                  'Network of every ' +
                    P_!.word +
                    ': ' +
                    (vss.map((v: any) => v.name.trim() + ' (' + modeFor(s.plat, v.mode) + '): ' + (v.nics.map((k: any) => k.nic + ' → ' + swName(k.sw)).join(', ') || 'no NIC')).join('; ') ||
                      'no uplink'),
                );
              const lines: string[] = [];
              nodeRows.forEach((r, i) => {
                const x = elOf(r.id);
                if (!x) return;
                const was: Record<string, string> = {};
                (x.net || []).forEach((v) =>
                  v.nics.forEach((k) => {
                    was[v.name + '|' + k.nic] = k.sw + '|' + (k.port || '');
                  }),
                );
                netFor(r, i).forEach((v: any) =>
                  v.nics.forEach((k: any) => {
                    const w = was[v.name + '|' + k.nic],
                      now = k.sw + '|' + k.port;
                    if (w !== undefined && w !== now)
                      lines.push(r.name + ' ' + k.nic + ': ' + swName(w.split('|')[0]) + ' ' + (w.split('|')[1] || 'no port') + ' → ' + swName(k.sw) + ' ' + (k.port || 'no port'));
                  }),
                );
              });
              out.push(...lines.slice(0, 24));
              if (lines.length > 24) out.push('and ' + nOf(lines.length - 24, 'other port', 'other ports'));
            }
            return out;
          })();
    // the ways in of a part follow its new name and addresses
    const moveWays = (x: Comp | undefined | null, name: string, fqdn: string, list: { role: string; ip: string }[]) => {
      const byRole: Record<string, any> = {};
      list.filter(((q: string) => (q as any).ip) as any).forEach(((q: any) => {
        byRole[q.role] = q.ip;
      }) as any);
      const oldFq = (x!.fqdns || [])[0];
      return (x!.access || []).map((w) => {
        if (w.kind === 'other') return w;
        const h0 = (w.host || '').trim();
        let host = h0;
        if (oldFq && h0 === oldFq) host = fqdn || name;
        else if (h0 === x!.name) host = name;
        else if (h0.startsWith(x!.name + '-') || h0.startsWith(x!.name + '.')) host = name + h0.slice(x!.name.length);
        else {
          const r = x!.roles?.[h0];
          if (r && byRole[r]) host = byRole[r];
        }
        return { ...w, host };
      });
    };
    const create = async () => {
      if (allIssues.length || s.busy || !rpOk || !rmOk || (ED && !changes.length)) return;
      const body = {
        platform: P_!.id,
        name: base,
        kind: P_!.cl,
        domain: dom,
        env: s.env,
        desc: (K ? DISTS.find((d) => d.id === s.dist)!.t : P_!.label) + ' cluster of ' + nOf(n, P_!.word, P_!.word + 's'),
        access: toAccess(
          clEl
            ? moveWays(
                clEl,
                base,
                dom ? fq(base) : '',
                clIps.map((q: any) => ({ role: q.role, ip: q.v })),
              )
            : usual.cl,
        ),
        ips: clIps.filter((cell: any) => cell.v).map((cell: any) => ({ role: cell.role.trim(), ip: cell.v })),
        nodes: nodeRows.map((r, i) => ({
          id: r.id,
          name: r.name,
          kind: kindOf(i),
          ips: pairs(r, P_!.roles),
          access: toAccess(elOf(r.id) ? moveWays(elOf(r.id), r.name, dom ? r.fqdn : '', pairs(r, P_!.roles)) : usual.node(r)),
          net: onHost ? [] : netFor(r, i),
        })),
        ctls: ctlRows.map((r, i) => ({
          id: r.id,
          name: r.name,
          kind: P_!.ctl!.type,
          on: i,
          ips: pairs(r, P_!.ctl!.roles),
          access: toAccess(elOf(r.id) ? moveWays(elOf(r.id), r.name, dom ? r.fqdn : '', pairs(r, P_!.ctl!.roles)) : usual.ctl(r)),
        })),
        cp: K ? cpN : 0,
        need: needN,
        wneed: Math.max(1, wNeedN),
        deps: deps.filter(depOn).map((e) => e.id),
        runs_on: onHost ? onHost.id : '',
        pool: K && lb.a ? { from: lb.a, to: lb.b } : null,
        nets: K
          ? [
              { role: 'Pod network', cidr: s.pods.trim() },
              { role: 'Service network', cidr: s.svc.trim() },
            ]
          : [],
        meta: K ? { dist: s.dist, cni: s.cni } : {},
        take: s.take,
        takeover: [...over].filter((ip) => all.some((a: any) => a.v.trim() === ip)),
        servers: envNew.map((x) => x.name),
        cats: s.envCats,
        replace: rep.map((e: any) => e.id),
        confirm: rep.length ? (s.rpTyped || '').trim() : removed.length ? (s.rmTyped || '').trim() : '',
      };
      this.setState({ busy: true });
      if (ED) {
        const d = await act('PUT', `/api/clusters/${ED.id}`, { ...body, replace: [], takeover: body.takeover }, base + ': ' + nOf(changes.length, 'change', 'changes') + ' saved');
        if (!d) return this.setState({ busy: false });
        S.compId = ED.id;
        return go(compHref(ED.id));
      }
      const d = await act('POST', '/api/clusters', body as any);
      if (!d) return this.setState({ busy: false });
      toast(
        base +
          ' created: ' +
          nOf(n, P_!.word, P_!.word + 's') +
          (P_!.ctl ? ', ' + nOf(n, P_!.ctl.word, P_!.ctl.word + 's') : '') +
          (d.taken ? ', ' + nOf(d.taken, 'address', 'addresses') + ' taken' : '') +
          (d.servers ? ', ' + nOf(d.servers, 'server', 'servers') + ' added in Environments' : ''),
      );
      if (rep.length) setTimeout(() => toast(nOf(rep.length, 'component', 'components') + ' replaced: ' + rep.map((e: any) => e.name).join(', ')), 3200);
      go(compHref(d.id));
    };
    const c = (on: boolean) =>
      on ? { bg: '#2a1210', fg: '#ffffff', line: '#2a1210', dotBg: '#ffffff', dotFg: '#2a1210' } : { bg: '#ffffff', fg: '#2a1210', line: '#ecd9d7', dotBg: '#f8f0ef', dotFg: '#2a1210' };
    return {
      s5Title: ED ? 'Check and save' : 'Check and create',
      notEdit: !ED,
      isEd: !!ED,
      edAlone: () => {
        S.compEdit = ED.id;
        S.compBack = 'CompPage';
      },
      edNet:
        ED && s.step === 2 && !showNet
          ? 'The network of the ' +
            P_!.word +
            "s stays as it is: change it on the cluster's page, Network of the nodes (one layout for every " +
            P_!.word +
            ', then the ports). ' +
            (nodeRows.some((r) => !r.id) ? 'New ' + P_!.word + 's get the same layout, without ports: give them there after saving.' : '')
          : '',
      title: ED ? 'Edit ' + ED.name : 'New cluster',
      subtitle: ED
        ? 'Every part keeps what depends on it, its accounts and its history. Check the changes in the last step before saving.'
        : 'Creates its ' +
          P_!.word +
          's' +
          (P_!.ctl ? ', their ' + P_!.ctl.word + 's' : '') +
          ' and the cluster in one go, with what each address is for. You can change everything later in Components.',
      steps: steps.map((x, i) => ({
        ...c(x.k === s.step),
        label: x.label,
        mark: i < at ? '✓' : String(i + 1),
        cur: x.k === s.step ? 'step' : 'false',
        off: false,
        go: () => goTo(x.k),
      })),
      s1: s.step === 1,
      s2: s.step === 2,
      s3: s.step === 3,
      s4: s.step === 4,
      s5: s.step === 5,
      plats: PLATS.filter((x) => !ED || x.id === s.plat).map((x) => ({
        label: x.label,
        desc: x.desc,
        on: x.id === s.plat,
        border: x.id === s.plat ? '2px solid #2a1210' : '1px solid #ecd9d7',
        bg: x.id === s.plat ? '#f8f0ef' : '#ffffff',
        pick: () =>
          !ED &&
          up({
            plat: x.id,
            vss: firstNet(x.id, freePort(swPair().filter(Boolean), x.k8s ? 6 : 3, new Set())),
            cl: null,
            need: null,
            wNeed: null,
            nodes: {},
            ctls: {},
          }),
      })),
      name: s.name,
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ name: e.target.value.toLowerCase().replace(/\s+/g, '-').slice(0, 40) }),
      nameHelp: 'Its ' + P_!.word + 's are named from it: ' + nodeName(0) + (n > 1 ? ', ' + nodeName(K && wN ? cpN : 1) : '') + '…' + (P_!.ctl ? ' and ' + ctlName(0) + '…' : ''),
      dom: s.dom,
      onDom: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ dom: e.target.value.trim() }),
      env: s.env,
      envs: S.envNames,
      onEnv: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ env: e.target.value }),
      countLabel: 'Number of ' + P_!.word + 's',
      n: s.n,
      onN: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ n: e.target.value, need: null }),
      k8s: K,
      notK8s: !K,
      dist: s.dist,
      dists: DISTS,
      onDist: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ dist: e.target.value, ...(e.target.value === 'mini' ? { cp: '1', w: '0', need: null, wNeed: null } : {}) }),
      distHelp:
        s.dist === 'mini'
          ? 'One node runs the control plane and the workloads.'
          : s.dist === 'nkp'
            ? 'Give the addresses of the NKP cluster file, so IT Factory and NKP agree.'
            : 'The addresses and networks are the same for every distribution.',
      cp: s.cp,
      onCp: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ cp: e.target.value, need: null }),
      w: s.w,
      onW: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ w: e.target.value, wNeed: null }),
      runOn,
      onRunOn: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ runOn: e.target.value }),
      runOpts: hosts.map((e) => ({ v: e.id, t: e.name + ' (' + e.kind + ', ' + (e.env || 'every environment') + ')' })).concat({ v: 'metal', t: 'Physical servers (bare metal)' }),
      runHelp: onHost ? 'Each node depends on ' + onHost.name + ': on the map, the cluster stops when ' + onHost.name + ' stops.' : 'Give the network of each node below.',
      showNet,
      lbFrom: s.lbFrom,
      lbTo: s.lbTo,
      onLbFrom: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ lbFrom: e.target.value.trim(), lbTo: s.lbTo || '' }),
      onLbTo: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ lbTo: e.target.value.trim() }),
      lbErr,
      lbErrBad: !!lbErr,
      lbToErr: '',
      lbToErrBad: !!lbErr,
      lbLine: lbErr ? '#9b1219' : '#a0827f',
      lbInfo: lbSub
        ? nOf(ip2n(lb.b) - ip2n(lb.a) + 1, 'address', 'addresses') + ' in ' + lbSub.name + (s.take ? ', kept there for ' + base + '.' : '.')
        : lb.a && lb.b && !lbErr
          ? nOf(ip2n(lb.b) - ip2n(lb.a) + 1, 'address', 'addresses') + ', in none of your subnets.'
          : '',
      cni: s.cni,
      cnis: CNIS,
      onCni: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ cni: e.target.value }),
      pods: s.pods,
      onPods: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ pods: e.target.value.trim() }),
      svc: s.svc,
      onSvc: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ svc: e.target.value.trim() }),
      podsErr,
      podsErrBad: !!podsErr,
      podsLine: podsErr ? '#9b1219' : '#a0827f',
      svcErr,
      svcErrBad: !!svcErr,
      svcLine: svcErr ? '#9b1219' : '#a0827f',
      needLabel: K ? 'Control plane' : 'Redundancy',
      hasW: K && wN > 0,
      wNeed: String(wNeedN),
      onWNeed: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ wNeed: e.target.value }),
      wNeedOpts: Array.from({ length: wN }, (_, i) => ({
        v: String(i + 1),
        t: 'The workloads need at least ' + (i + 1) + ' of its ' + nOf(wN, 'worker', 'workers'),
      })),
      nodesTitle: P_!.word === 'host' ? 'Hosts' : 'Nodes',
      nodesHelp: 'One row for each ' + P_!.word + '. Type the first address of a column, then Fill down: one more for each row. Red means the address is wrong, used twice, or already in use.',
      nodeWord: P_!.node,
      nodeWordLow: P_!.word,
      nodes: nodeRows,
      nodeCols: cols('nodes', P_!.roles),
      netOne: NW.one,
      netOne_: NW.One,
      netMany: NW.one + (NW.one === 'virtual switch' ? 'es' : 's'),
      modeLabel: NW.one === 'bond' ? 'Mode' : 'Bond',
      modes: P_!.id === 'nutanix' ? NX_MODES.map((x) => x[0]) : MODES,
      switches: (S.elements.some((e) => ['Switch', 'Network'].includes(e.kind)) ? [] : [{ id: '', name: 'No switch yet' }]).concat(
        S.elements
          .filter((e) => ['Switch', 'Network'].includes(e.kind))
          .sort(byName)
          .map((e) => ({ id: e.id, name: e.name })),
      ),
      vss: vss.map((v: any, j: any) => {
        const sws = [...new Set(v.nics.map((k: any) => k.sw))],
          two = sws.length > 1 && v.nics.length > 1,
          nm_ = v.name.trim() || NW.one + ' ' + (j + 1);
        return {
          hid: 'cn-vs' + j,
          gl: NW.One + ' ' + nm_,
          name: v.name,
          onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => setVs(j, { name: e.target.value.trim().slice(0, 30) }),
          use: useOf(v, j),
          usePh: j === 0 ? defUse : NW.use2,
          onUse: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => setVs(j, { use: e.target.value.slice(0, 60) }),
          mode: modeFor(s.plat, v.mode),
          onMode: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => setVs(j, { mode: e.target.value }),
          ovs: P_!.id === 'nutanix' && v.name.trim() ? 'OVS bridge ' + brOf(v.name.trim()) + ', uplink bond ' + brOf(v.name.trim()) + '-up' : '',
          k: v.stop ? 'stop' : 'limit',
          onK: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => setVs(j, { stop: e.target.value === 'stop' }),
          nics: v.nics.map((k: any, q: any) => {
            const er = ED ? portErrAt(0, v, k) : portErr(k, v),
              ne = nicErr(k);
            return {
              nic: k.nic,
              onNic: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => setNic(j, q, { nic: e.target.value.trim().slice(0, 20) }),
              nicAl: 'NIC ' + (q + 1) + ' of ' + nm_,
              nicErr: ne,
              nicBad: !!ne,
              nicLine: ne ? '#9b1219' : '#a0827f',
              sw: k.sw,
              onSw: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => setNic(j, q, { sw: e.target.value }),
              swAl: 'Switch of ' + (k.nic || 'NIC ' + (q + 1)) + ', ' + nm_,
              port: k.port,
              onPort: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => setNic(j, q, { port: e.target.value.trim() }),
              portAl: 'Port of ' + (k.nic || 'NIC ' + (q + 1)) + ' on the first ' + P_!.word + ', ' + nm_,
              last: !ED && n > 1 && k.port ? 'Last ' + P_!.word + ': ' + portAt(k.port, n - 1) : '',
              err: er,
              bad: !!er,
              line: er ? '#9b1219' : '#a0827f',
              del: () => setVs(j, { nics: v.nics.filter((_: any, m: any) => m !== q) } as any),
              delAl: 'Remove ' + (k.nic || 'NIC ' + (q + 1)) + ' from ' + nm_,
            };
          }),
          risk: !v.nics.length
            ? 'No NIC: this ' + NW.one + ' reaches no switch.'
            : v.nics.length === 1
              ? 'One NIC: it is down if ' + swName(v.nics[0].sw) + ' or that port fails.'
              : sws.length === 1
                ? 'All its NICs go to ' + swName(sws[0] as any) + ': that switch is a single point of failure.'
                : 'It survives the loss of one switch.',
          bg: two ? '#e2f4e8' : '#ffe2a3',
          fg: two ? '#0f4d27' : '#4a2f00',
          addNic: () => {
            const sw = S.elements.find((e) => e.kind === 'Switch')?.id || '';
            setVs(j, { nics: v.nics.concat({ nic: nextNic(), sw, port: freePort([sw], n, formPorts(vss, n)) }) } as any);
          },
          addNicAl: 'Add a NIC to ' + nm_,
          canDel: vss.length > 1,
          del: () => up({ vss: vss.filter((_: any, m: any) => m !== j), netTouched: true }),
          delAl: 'Remove the ' + NW.one + ' ' + nm_,
        };
      }),
      netHelp: ED
        ? 'One layout for every ' +
          P_!.word +
          ': ' +
          NW.one +
          (NW.one === 'virtual switch' ? 'es' : 's') +
          ', bond mode and the switch of each NIC. Each ' +
          P_!.word +
          ' keeps its own ports, in the table below.'
        : 'The same ' +
          NW.one +
          (NW.one === 'virtual switch' ? 'es' : 's') +
          ' on every ' +
          P_!.word +
          '. Give the port of the first ' +
          P_!.word +
          ': the port number goes up by one for each of the others.',
      netDiff: netDiffers.length
        ? 'Today ' +
          netDiffers.join(', ') +
          (netDiffers.length === 1 ? ' does' : ' do') +
          ' not have the same layout as the first ' +
          P_!.word +
          ': a change here gives every ' +
          P_!.word +
          ' this layout, each with its own ports.'
        : '',
      ...(() => {
        const cl_ = vss.flatMap((v: any, j: any) => v.nics.map((k: any, q: any) => ({ v, k, j, q }))).filter((x: any) => x.k.sw);
        const setPort = (i: number, j: number, q: number, val: string) => {
          if (i === 0) return setNic(j, q, { port: val });
          const v = vss[j],
            k = v.nics[q],
            b = s.nodes[i] || {};
          up({ netTouched: true, nodes: { ...s.nodes, [i]: { ...b, ports: { ...(b.ports || {}), [pkey(v, k)]: val } } } });
        };
        return {
          hasPorts: !!ED && showNet && cl_.length > 0,
          portCols: cl_.map((x: any) => ({ t: x.v.name.trim() + ' ' + x.k.nic, sw: swName(x.k.sw) })),
          portRows: nodeRows.map((r, i) => ({
            name: r.name,
            cells: cl_.map((x: any) => {
              const er = portErrAt(i, x.v, x.k);
              return {
                v: portOf(i, x.v, x.k),
                on: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => setPort(i, x.j, x.q, e.target.value.trim().slice(0, 40)),
                al: 'Port of ' + x.k.nic + ' of ' + r.name + ' on ' + swName(x.k.sw),
                err: er,
                bad: !!er,
                line: er ? '#9b1219' : '#a0827f',
              };
            }),
          })),
          numberPorts: () => {
            const nodes_ = { ...s.nodes };
            for (let i = 1; i < n; i++) {
              const b = nodes_[i] || {},
                pt = { ...(b.ports || {}) };
              cl_.forEach((x: any) => {
                pt[pkey(x.v, x.k)] = portAt(x.k.port, i);
              });
              nodes_[i] = { ...b, ports: pt };
            }
            up({ nodes: nodes_, netTouched: true });
            toast('Ports numbered from the first ' + P_!.word);
          },
          numberAl: 'Number the ports of every ' + P_!.word + ' from the first one, one more each time',
        };
      })(),
      addVs: () => {
        const e0 = nextNic(),
          e1 = nextNic(1),
          [sa, sb] = swPair(),
          p0 = freePort([sa, sb].filter(Boolean), n, formPorts(vss, n));
        up({
          netTouched: true,
          vss: vss.concat({
            name: NW.pre + vss.length,
            use: vss.length === 1 ? NW.use2 : '',
            mode: modeFor(P_!.id, 'LACP (802.3ad)'),
            stop: false,
            nics: [
              { nic: e0, sw: sa, port: sa ? p0 : '' },
              { nic: e1, sw: sb, port: sb ? p0 : '' },
            ],
          }),
        });
        setTimeout(() => {
          const f = document.getElementById('cn-vs' + vss.length + '-n');
          if (f) f.focus();
        });
      },
      ctlTitle: P_!.ctl ? P_!.ctl.word + 's' : '',
      ctlHelp: P_!.ctl ? 'One ' + P_!.ctl.word + ' runs on each node, and stops with it. The cluster needs most of them: you choose how many in the next step.' : '',
      ctlWord: P_!.ctl ? P_!.ctl.word : '',
      ctls: ctlRows,
      ctlCols: P_!.ctl ? cols('ctls', P_!.ctl.roles) : [],
      clHelp: 'The addresses of the cluster itself, which move from ' + P_!.word + ' to ' + P_!.word + '. Change what each one is for, or add others.',
      clIps: clRows,
      roleOpts: P_!.clRoles.concat(P_!.extra).filter((r) => !clIps.some((c: any) => c.role === r)),
      onAddRole: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => {
        const v = e.target.value;
        e.target.value = '';
        if (!v) return;
        up({ cl: clIps.concat({ role: v === '__own' ? '' : v, v: '' }) });
      },
      need: String(needN),
      onNeed: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ need: e.target.value }),
      needOpts: Array.from({ length: gN }, (_, i) => ({
        v: String(i + 1),
        t: 'It needs at least ' + (i + 1) + ' of its ' + gN + ' ' + gWord + (gN === 1 ? '' : 's') + (i + 1 === P_!.need(gN) ? ' (usual)' : ''),
      })),
      needHelp: P_!.needHelp,
      // The switches follow the network of the nodes: ticked when a NIC uses them, never by hand
      deps: deps.map((e) => {
        const sw = e.kind === 'Switch' && swFollow;
        return {
          name: e.name + ' (' + e.kind + ')' + (sw ? (swUsed.has(e.id) ? ', used by the network of the ' + P_!.word + 's' : ', not used by the ' + P_!.word + 's') : ''),
          on: sw ? swUsed.has(e.id) : !!s.deps[e.id],
          locked: sw,
          flip: () => {
            if (!sw) up({ deps: { ...s.deps, [e.id]: !s.deps[e.id] } });
          },
        };
      }),
      take: s.take,
      onTake: () => up({ take: !s.take }),
      waysOn: s.waysOn,
      onWaysOn: () => up({ waysOn: !s.waysOn }),
      waysHelp:
        (ED ? 'For the new parts only; the others keep theirs, following their new names and addresses. ' : '') +
        (usualText ? 'The usual ones: ' + usualText + '. Change or add others later, in Edit.' : 'This platform has no usual ones.'),
      envOn: s.envOn,
      onEnvOn: () => up({ envOn: !s.envOn, catOpen: false }),
      envCl: envCl.f + (envCl.ip ? ' (' + envCl.ip + ')' : ''),
      envWhat: envGroups.map((g) => ({
        label: g.label + ', listed when you select the cluster',
        sub: g.list.map((x) => x.f + (x.ip ? ' (' + x.ip + ')' : '')).join(', '),
        on: !!(s.envPick as any)[g.k],
        flip: () => up({ envPick: { ...s.envPick, [g.k]: !(s.envPick as any)[g.k] } }),
      })),
      envCats: s.envCats.map((c: any) => ({ name: c, delAl: 'Remove the category ' + c, del: () => up({ envCats: s.envCats.filter((x: any) => x !== c) }) })),
      noEnvCat: !s.envCats.length,
      catOpen: s.catOpen,
      catToggle: () => this.setState({ catOpen: !s.catOpen }),
      catMenu: (
        <CatMenu
          taken={s.envCats}
          pick={(c: any) => this.setState({ envCats: uniq(s.envCats.concat(c)), catOpen: false })}
          create={((c: any) => this.setState({ envCats: uniq(s.envCats.concat(c)), catOpen: false })) as any}
          done={() => this.setState({ catOpen: false })}
        />
      ),
      envNote: [
        !envCl.ip ? 'The cluster has no address yet: give it one above, Environments needs it.' : '',
        envOld.length
          ? nOf(envOld.length, 'server is', 'servers are') +
            ' already in Environments: ' +
            envOld.map((x) => x.f).join(', ') +
            '. Kept as ' +
            (envOld.length === 1 ? 'it is' : 'they are') +
            ', with ' +
            (envOld.length === 1 ? 'its' : 'their') +
            ' accounts, and listed under the cluster.'
          : '',
        envCl.ip && envParts.length < envGroups.filter((g) => (s.envPick as any)[g.k]).flatMap((g) => g.list).length ? 'Those without an address yet are not added.' : '',
      ]
        .filter(Boolean)
        .join(' '),
      problems: s.step === 5 && allIssues.length > 0,
      problemsTitle: 'Fix these first:',
      problemList: allIssues,
      review: ED ? [{ title: 'What changes', items: changes.length ? changes : ['Nothing changed yet.'] }].concat(review) : review,
      ...(() => {
        const seen = new Set(),
          rows = all
            .filter((a: any) => {
              const ip = a.v.trim();
              if (!ip || !isV4(ip) || count[ip] > 1 || seen.has(ip)) return false;
              seen.add(ip);
              return !!otherName(ip);
            })
            .map((a: any) => {
              const ip = a.v.trim(),
                o = otherName(ip),
                on = over.has(ip);
              return {
                text: on
                  ? ip + ' will be taken over from ' + (o!.t.host || o!.t.owner) + ' for ' + a.who + ' (' + a.role + ').'
                  : ip + ' is taken in ' + o!.x.name + ' by ' + (o!.t.host || o!.t.owner) + '. It is for ' + a.who + ' (' + a.role + ') here.',
                on,
                label: on ? 'Undo' : 'Take it over',
                aria: (on ? 'Do not take over ' : 'Take over ') + ip,
                act: () => this.setState({ over: on ? [...over].filter((x) => x !== ip) : [...over, ip], err: '' }),
              };
            });
        const left = rows.filter((r) => !r.on);
        return {
          tk: {
            has: rows.length > 0,
            rows,
            many: left.length > 1,
            allLabel: 'Take all ' + left.length + ' over',
            all: () => this.setState({ over: uniq([...over, ...all.map((a: any) => a.v.trim()).filter((ip: string) => ip && otherName(ip))]), err: '' }),
            help: 'Taken under another name, usually by a scan that read the DNS, or by hand. Taking it over gives it to the new component: its name and what it is for change in Network, and Activity keeps the old name.',
          },
        };
      })(),
      err: s.err,
      canBack: at > 0,
      back: () => up({ step: order[at - 1] }),
      canNext: s.step !== 5,
      next,
      nextLabel: 'Next: ' + steps[at + 1]?.label,
      tplLabel: 'Download the template for ' + P_!.label,
      getTpl: () => download('it-factory-cluster-' + P_!.id + '.csv', clusterCsv(P_!.id)),
      upload: async () => {
        const f = await pickFile('.csv,.txt');
        if (f) this.loadCsv(f.name, await f.text());
      },
      imp: !!s.imp,
      impErr: s.imp && s.imp.err ? 'Could not read ' + s.imp.file + '. ' + s.imp.err : '',
      impOk: !!(s.imp && !s.imp.err),
      impText:
        s.imp && (s.imp as any).text
          ? (s.imp as any).text
          : s.imp && !s.imp.err
            ? 'Filled from ' +
              s.imp.file +
              ': ' +
              nOf((s.imp as any).used, 'line', 'lines') +
              ' used' +
              ((s.imp as any).ignored.length ? ', ' + nOf((s.imp as any).ignored.length, 'line', 'lines') + ' ignored.' : '.') +
              ' Check every step, then create.'
            : '',
      impList: s.imp && !s.imp.err ? (s.imp as any).ignored.concat((s.imp as any).notes) : [],
      impClose: () => this.setState({ imp: null }),
      create,
      cantCreate: allIssues.length > 0 || s.busy || !rpOk || !rmOk || (!!ED && !changes.length),
      rp: ED
        ? {
            on: s.step === 5 && removed.length > 0,
            title: 'This removes ' + nOf(removed.length, 'part', 'parts'),
            items: removed.map((e: any) => e.name + ' (' + e.kind + (e.ips.length ? ', ' + e.ips.join(', ') : '') + ')'),
            keep: 'They leave the map, and their addresses are released in Network. Their rows in Environments stay, with their accounts. The other parts are not touched.',
            label: 'Type ' + ED.name + ' to confirm',
            typed: s.rmTyped || '',
            onTyped: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ rmTyped: e.target.value }),
            help: rmOk ? 'Confirmed.' : 'Save stays grey until the name is typed exactly.',
          }
        : {
            on: s.step === 5 && rep.length > 0,
            title: 'This cluster replaces ' + nOf(rep.length, 'component', 'components'),
            items: rep.map((e: any) => e.name + ' (' + e.kind + (e.ips.length ? ', ' + e.ips.join(', ') : '') + ')'),
            keep: 'They are deleted from the map at Create. Their addresses stay taken in Network and go to the new components; what depended on them now depends on the new ones. Environments, accounts and passwords are not touched.',
            label: 'Type ' + rpNeed + ' to confirm',
            typed: s.rpTyped || '',
            onTyped: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ rpTyped: e.target.value }),
            help: rpOk ? 'Confirmed.' : 'Create stays grey until the name is typed exactly.',
          },
      createLabel: ED
        ? changes.length
          ? 'Save ' + nOf(changes.length, 'change', 'changes')
          : 'Nothing changed'
        : 'Create ' + base + ' and its ' + nOf(n + (P_!.ctl ? ctlRows.length : 0), 'part', 'parts'),
    };
  }
  mark(n: number) {
    const o: Record<string, boolean> = {};
    for (let i = 0; i < n; i++) {
      o['nodes' + i] = true;
      o['ctls' + i] = true;
    }
    return o;
  }
  loadCsv(file: string, text: string) {
    const r = readClusterCsv(text, this.state);
    if (r.error) return this.setState({ imp: { file, err: r.error } });
    this.setState({ ...r.state, imp: { file, used: r.used, ignored: r.ignored, notes: r.notes } as any } as any);
    setTimeout(() => window.scrollTo(0, 0));
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<ClusterNew['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="ClusterNew" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="col gap-24" style={{ maxWidth: '980px' }}>
          <nav aria-label="Steps">
            <ol className="row wrap gap-8 m-0" style={{ listStyle: 'none', padding: '0' }}>
              {v.steps?.map((st, i) => (
                <li key={i}>
                  <button
                    type="button"
                    onClick={st?.go}
                    aria-current={st?.cur as React.AriaAttributes['aria-current']}
                    disabled={st?.off}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '8px',
                      minHeight: '40px',
                      padding: '0 14px',
                      borderRadius: '999px',
                      fontWeight: '600',
                      fontSize: '14px',
                      boxSizing: 'border-box',
                      border: `1px solid ${st?.line ?? ''}`,
                      background: st?.bg,
                      color: st?.fg,
                    }}
                  >
                    <span
                      style={{
                        display: 'inline-flex',
                        width: '22px',
                        height: '22px',
                        borderRadius: '50%',
                        alignItems: 'center',
                        justifyContent: 'center',
                        background: st?.dotBg,
                        color: st?.dotFg,
                        fontSize: '13px',
                      }}
                    >
                      {st?.mark}
                    </span>
                    {st?.label}
                  </button>
                </li>
              ))}
            </ol>
          </nav>
          {v.imp ? (
            <div role="status" className="row gap-12 top" style={{ padding: '14px 16px', borderRadius: '12px', background: '#f8f0ef', border: '1px solid #ecd9d7' }}>
              <div className="grow min-0 col gap-6">
                {v.impErr ? <p className="m-0 bad w-600">{v.impErr}</p> : null}
                {v.impOk ? (
                  <>
                    <p className="m-0 w-600">{v.impText}</p>
                    <ul className="m-0 muted fs-14" style={{ paddingLeft: '20px' }}>
                      {v.impList?.map((m: any, i: number) => (
                        <li key={i}>{m}</li>
                      ))}
                    </ul>
                  </>
                ) : null}
              </div>
              <button
                type="button"
                onClick={v.impClose}
                aria-label="Close this message"
                className="inline-row middle centered w-600 fs-14 border-box ink"
                style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
              >
                Close
              </button>
            </div>
          ) : null}
          {v.s1 ? (
            <section aria-labelledby="cn-1" className="card">
              <h2 id="cn-1" className="m-0 w-700" style={{ fontSize: '20px' }}>
                Platform and name
              </h2>
              <fieldset className="group min-0 col gap-8">
                <legend className="w-500" style={{ marginBottom: '8px' }}>
                  Platform
                </legend>
                <div className="gap-8" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))' }}>
                  {v.plats?.map((p, i) => (
                    <label
                      key={i}
                      style={{
                        display: 'flex',
                        gap: '12px',
                        alignItems: 'flex-start',
                        padding: '14px',
                        borderRadius: '12px',
                        border: p?.border,
                        background: p?.bg,
                        cursor: 'pointer',
                      }}
                    >
                      <input type="radio" name="cn-plat" checked={p?.on} onChange={p?.pick} style={{ marginTop: '3px', width: '18px', height: '18px', accentColor: '#2a1210' }} />
                      <span className="col gap-4">
                        <span className="w-600">{p?.label}</span>
                        <span className="fs-14 muted">{p?.desc}</span>
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
              {v.isEd ? (
                <p className="m-0 row wrap middle" style={{ padding: '14px 18px', borderRadius: '14px', background: '#eef1f8', gap: '8px 16px' }}>
                  <span style={{ flex: '1 1 320px' }}>Its description, who can see it, how to access it and its parts, and its other groups are in the form of the cluster alone.</span>
                  <a
                    onClick={v.edAlone}
                    href="#CompEdit"
                    className="inline-row middle centered gap-8 w-600 border-box"
                    style={{
                      minHeight: '46px',
                      padding: '0 20px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      border: '1px solid #dce1ee',
                      background: '#ffffff',
                      color: '#101a3a',
                    }}
                  >
                    Edit the cluster alone
                  </a>
                </p>
              ) : null}
              {v.notEdit ? (
                <div className="col gap-10" style={{ padding: '16px', borderRadius: '12px', background: '#f8f0ef' }}>
                  <span className="w-500">Or fill everything from a CSV file</span>
                  <p className="m-0 muted fs-15">
                    {'One line per setting, address, '}
                    {v.netOne}
                    {
                      ' and NIC, with the columns item, name, for and value. Start from the template of the platform you chose: change the names and addresses, add or remove lines, then upload it. You see every step filled in before anything is created.'
                    }
                  </p>
                  {v.notEdit ? (
                    <div className="row wrap gap-8">
                      <button type="button" onClick={v.getTpl} className="btn" style={{ textDecoration: 'none' }}>
                        {v.tplLabel}
                      </button>
                      <button type="button" onClick={v.upload} className="btn dark" style={{ textDecoration: 'none' }}>
                        Upload a CSV file
                      </button>
                    </div>
                  ) : null}
                </div>
              ) : null}
              <div className="row wrap gap-16">
                <div className="col gap-6" style={{ flex: '2 1 260px' }}>
                  <label htmlFor="cn-name" className="w-500">
                    Name of the cluster
                  </label>
                  <input id="cn-name" type="text" autoComplete="off" value={v.name} onChange={v.onName} aria-describedby="cn-name-h" className="field" />
                  <span id="cn-name-h" className="fs-14 muted">
                    {v.nameHelp}
                  </span>
                </div>
                <div className="col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="cn-dom" className="w-500">
                    Domain
                  </label>
                  <input id="cn-dom" type="text" autoComplete="off" value={v.dom} onChange={v.onDom} className="field" />
                </div>
                <div className="col gap-6" style={{ flex: '1 1 160px' }}>
                  <label htmlFor="cn-env" className="w-500">
                    Environment
                  </label>
                  <select id="cn-env" value={v.env} onChange={v.onEnv} className="field">
                    {v.envs?.map((e, i) => (
                      <option key={i}>{e}</option>
                    ))}
                  </select>
                </div>
                {v.notK8s ? (
                  <div className="col gap-6" style={{ flex: '1 1 140px' }}>
                    <label htmlFor="cn-n" className="w-500">
                      {v.countLabel}
                    </label>
                    <input id="cn-n" type="number" min="1" max="32" value={v.n} onChange={v.onN} className="field" />
                  </div>
                ) : null}
              </div>
              {v.k8s ? (
                <div className="row wrap gap-16">
                  <div className="col gap-6" style={{ flex: '2 1 240px' }}>
                    <label htmlFor="cn-dist" className="w-500">
                      Distribution
                    </label>
                    <select id="cn-dist" value={v.dist} onChange={v.onDist} aria-describedby="cn-dist-h" className="field">
                      {v.dists?.map((d, i) => (
                        <option key={i} value={d?.id}>
                          {d?.t}
                        </option>
                      ))}
                    </select>
                    <span id="cn-dist-h" className="fs-14 muted">
                      {v.distHelp}
                    </span>
                  </div>
                  <div className="col gap-6" style={{ flex: '1 1 200px' }}>
                    <label htmlFor="cn-cp" className="w-500">
                      Control-plane nodes
                    </label>
                    <select id="cn-cp" value={v.cp} onChange={v.onCp} aria-describedby="cn-cp-h" className="field">
                      <option value="1">1, no high availability</option>
                      <option value="3">3</option>
                      <option value="5">5</option>
                    </select>
                    <span id="cn-cp-h" className="fs-14 muted">
                      etcd keeps working with a majority: 3 nodes survive the loss of 1, 5 nodes of 2.
                    </span>
                  </div>
                  <div className="col gap-6" style={{ flex: '1 1 160px' }}>
                    <label htmlFor="cn-w" className="w-500">
                      Worker nodes
                    </label>
                    <input id="cn-w" type="number" min="0" max="50" value={v.w} onChange={v.onW} aria-describedby="cn-w-h" className="field" />
                    <span id="cn-w-h" className="fs-14 muted">
                      0: the control plane runs the workloads too.
                    </span>
                  </div>
                </div>
              ) : null}
            </section>
          ) : null}
          {v.s2 ? (
            <section aria-labelledby="cn-2" className="card">
              <h2 id="cn-2" className="m-0 w-700" style={{ fontSize: '20px' }}>
                {v.nodesTitle}
              </h2>
              <p className="m-0 muted fs-15">{v.nodesHelp}</p>
              <div className="scroll-x">
                <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '560px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                        {v.nodeWord}
                      </th>
                      {v.nodeCols?.map((h, i) => (
                        <th key={i} scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                          <span className="col gap-6 top">
                            <span>{h?.label}</span>
                            <button
                              type="button"
                              onClick={h?.fill}
                              aria-label={h?.fillAl}
                              className="inline-row middle centered w-600 fs-14 border-box ink"
                              style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                            >
                              Fill down
                            </button>
                          </span>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {v.nodes?.map((r, i) => (
                      <tr key={i}>
                        <th scope="row" className="v-top w-400" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                          <input
                            type="text"
                            value={r?.name}
                            onChange={r?.onName}
                            aria-label={r?.nameAl}
                            autoComplete="off"
                            className="border-box same-font fs-15 ink"
                            style={{
                              width: '100%',
                              minWidth: '120px',
                              minHeight: '40px',
                              padding: '0 10px',
                              background: '#ffffff',
                              border: '1px solid #a0827f',
                              borderRadius: '10px',
                            }}
                          />
                          <span className="block muted break" style={{ fontSize: '13px', paddingTop: '4px' }}>
                            {r?.sub}
                          </span>
                          {r?.canDrop ? (
                            <button
                              type="button"
                              onClick={r?.drop}
                              aria-label={r?.dropAl}
                              className="fs-14 w-600 bad"
                              style={{
                                marginTop: '6px',
                                minHeight: '36px',
                                padding: '0 12px',
                                borderRadius: '10px',
                                border: '1px solid #e0a19b',
                                background: '#ffffff',
                              }}
                            >
                              {r?.dropLabel}
                            </button>
                          ) : null}
                        </th>
                        {r?.cells?.map((c, i) => (
                          <td key={i} className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                            <input
                              type="text"
                              inputMode="decimal"
                              value={c?.v}
                              onChange={c?.on}
                              aria-label={c?.al}
                              aria-invalid={c?.bad}
                              placeholder={c?.ph}
                              autoComplete="off"
                              style={{
                                width: '100%',
                                minWidth: '120px',
                                minHeight: '40px',
                                boxSizing: 'border-box',
                                padding: '0 10px',
                                font: 'inherit',
                                fontSize: '15px',
                                color: '#2a1210',
                                background: '#ffffff',
                                border: `1px solid ${c?.line ?? ''}`,
                                borderRadius: '10px',
                              }}
                            />
                            {c?.err ? (
                              <span className="block bad" style={{ fontSize: '13px', paddingTop: '4px' }}>
                                {c?.err}
                              </span>
                            ) : null}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {v.k8s ? (
                <div className="col gap-6" style={{ maxWidth: '520px' }}>
                  <label htmlFor="cn-on" className="w-500">
                    The nodes run on
                  </label>
                  <select id="cn-on" value={v.runOn} onChange={v.onRunOn} aria-describedby="cn-on-h" className="field">
                    {v.runOpts?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                  <span id="cn-on-h" className="fs-14 muted">
                    {v.runHelp}
                  </span>
                </div>
              ) : null}
              {v.edNet ? (
                <p className="m-0" style={{ padding: '14px 18px', borderRadius: '14px', background: '#eef1f8', color: '#101a3a' }}>
                  {v.edNet}
                </p>
              ) : null}
              {v.showNet ? (
                <fieldset className="m-0 min-0 col gap-12" style={{ padding: '16px', border: '1px solid #ecd9d7', borderRadius: '12px' }}>
                  <legend className="w-500" style={{ padding: '0 6px' }}>
                    {'Network of each '}
                    {v.nodeWordLow}
                  </legend>
                  <p className="m-0 muted fs-15">{v.netHelp}</p>
                  {v.netDiff ? (
                    <p role="note" className="m-0 fs-15" style={{ padding: '10px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                      {v.netDiff}
                    </p>
                  ) : null}
                  {v.vss?.map((v_: any, i: any) =>
                    ((v) => (
                      <div key={i} role="group" aria-label={v?.gl} className="col gap-12 min-0" style={{ padding: '16px', borderRadius: '12px', background: '#f8f0ef' }}>
                        <div className="row wrap gap-12">
                          <div className="min-0 col gap-6" style={{ flex: '1 1 120px' }}>
                            <label htmlFor={`${v?.hid ?? ''}-n`} className="w-500">
                              {v.netOne_}
                            </label>
                            <input id={`${v?.hid ?? ''}-n`} type="text" value={v?.name} onChange={v?.onName} autoComplete="off" className="field" />
                          </div>
                          <div className="min-0 col gap-6" style={{ flex: '2 1 200px' }}>
                            <label htmlFor={`${v?.hid ?? ''}-u`} className="w-500">
                              Used for
                            </label>
                            <input id={`${v?.hid ?? ''}-u`} type="text" value={v?.use} onChange={v?.onUse} placeholder={v?.usePh} className="field" />
                          </div>
                          <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                            <label htmlFor={`${v?.hid ?? ''}-m`} className="w-500">
                              {v.modeLabel}
                            </label>
                            <select id={`${v?.hid ?? ''}-m`} value={v?.mode} onChange={v?.onMode} className="field">
                              {v.modes?.map((m: any, i: number) => (
                                <option key={i}>{m}</option>
                              ))}
                            </select>
                            {v?.ovs ? <span className="fs-14 muted">{v?.ovs}</span> : null}
                          </div>
                          <div className="min-0 col gap-6" style={{ flex: '1 1 270px' }}>
                            <label htmlFor={`${v?.hid ?? ''}-k`} className="w-500">
                              If it is down
                            </label>
                            <select id={`${v?.hid ?? ''}-k`} value={v?.k} onChange={v?.onK} className="field">
                              <option value="stop">
                                {'The '}
                                {v.nodeWordLow}
                                {' stops'}
                              </option>
                              <option value="limit">
                                {'The '}
                                {v.nodeWordLow}
                                {' works with limits'}
                              </option>
                            </select>
                          </div>
                        </div>
                        <div className="scroll-x">
                          <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '560px' }}>
                            <thead>
                              <tr>
                                <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                                  NIC
                                </th>
                                <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                                  Switch
                                </th>
                                {v.notEdit ? (
                                  <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                                    {'Port of the first '}
                                    {v.nodeWordLow}
                                  </th>
                                ) : null}
                                <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                                  <br />
                                </th>
                              </tr>
                            </thead>
                            <tbody>
                              {v?.nics?.map((k: any, i: any) => (
                                <tr key={i}>
                                  <td className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                    <input
                                      type="text"
                                      value={k?.nic}
                                      onChange={k?.onNic}
                                      aria-label={k?.nicAl}
                                      aria-invalid={k?.nicBad}
                                      autoComplete="off"
                                      style={{
                                        width: '100%',
                                        minWidth: '120px',
                                        minHeight: '40px',
                                        boxSizing: 'border-box',
                                        padding: '0 10px',
                                        font: 'inherit',
                                        fontSize: '15px',
                                        color: '#2a1210',
                                        background: '#ffffff',
                                        border: `1px solid ${k?.nicLine ?? ''}`,
                                        borderRadius: '10px',
                                      }}
                                    />
                                    {k?.nicErr ? (
                                      <span className="block bad" style={{ fontSize: '13px', paddingTop: '4px' }}>
                                        {k?.nicErr}
                                      </span>
                                    ) : null}
                                  </td>
                                  <td className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                    <select
                                      value={k?.sw}
                                      onChange={k?.onSw}
                                      aria-label={k?.swAl}
                                      className="border-box same-font fs-15 ink"
                                      style={{
                                        width: '100%',
                                        minWidth: '120px',
                                        minHeight: '40px',
                                        padding: '0 10px',
                                        background: '#ffffff',
                                        border: '1px solid #a0827f',
                                        borderRadius: '10px',
                                      }}
                                    >
                                      {v.switches?.map((w: any, i: number) => (
                                        <option key={i} value={w?.id}>
                                          {w?.name}
                                        </option>
                                      ))}
                                    </select>
                                  </td>
                                  {v.notEdit ? (
                                    <td className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                      <input
                                        type="text"
                                        value={k?.port}
                                        onChange={k?.onPort}
                                        aria-label={k?.portAl}
                                        aria-invalid={k?.bad}
                                        placeholder="Ethernet1/1"
                                        autoComplete="off"
                                        style={{
                                          width: '100%',
                                          minWidth: '120px',
                                          minHeight: '40px',
                                          boxSizing: 'border-box',
                                          padding: '0 10px',
                                          font: 'inherit',
                                          fontSize: '15px',
                                          color: '#2a1210',
                                          background: '#ffffff',
                                          border: `1px solid ${k?.line ?? ''}`,
                                          borderRadius: '10px',
                                        }}
                                      />
                                      <span className="block muted" style={{ fontSize: '13px', paddingTop: '4px' }}>
                                        {k?.last}
                                      </span>
                                      {k?.err ? (
                                        <span className="block bad" style={{ fontSize: '13px', paddingTop: '2px' }}>
                                          {k?.err}
                                        </span>
                                      ) : null}
                                    </td>
                                  ) : null}
                                  <td className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                    <button
                                      type="button"
                                      onClick={k?.del}
                                      aria-label={k?.delAl}
                                      className="inline-row middle centered w-600 fs-14 border-box ink"
                                      style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                                    >
                                      Remove
                                    </button>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                        <p role="status" style={{ margin: '0', padding: '6px 12px', borderRadius: '10px', fontSize: '15px', background: v?.bg, color: v?.fg }}>
                          {v?.risk}
                        </p>
                        <div className="row wrap gap-8">
                          <button
                            type="button"
                            onClick={v?.addNic}
                            aria-label={v?.addNicAl}
                            className="inline-row middle centered w-600 fs-14 border-box ink"
                            style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                          >
                            Add a NIC
                          </button>
                          {v?.canDel ? (
                            <button
                              type="button"
                              onClick={v?.del}
                              aria-label={v?.delAl}
                              className="inline-row middle centered w-600 fs-14 border-box bad"
                              style={{
                                minHeight: '36px',
                                padding: '0 12px',
                                borderRadius: '10px',
                                border: '1px solid #ecd9d7',
                                background: '#ffffff',
                                borderColor: '#e0a19b',
                              }}
                            >
                              {'Remove this '}
                              {v.netOne}
                            </button>
                          ) : null}
                        </div>
                      </div>
                    ))({ ...v, ...v_ }),
                  )}
                  <div>
                    <button type="button" onClick={v.addVs} className="btn" style={{ textDecoration: 'none' }}>
                      {'Add a '}
                      {v.netOne}
                    </button>
                  </div>
                  {v.hasPorts ? (
                    <div role="group" aria-label={`Ports of each ${v.nodeWordLow ?? ''}`} className="col gap-10 min-0" style={{ padding: '16px', borderRadius: '12px', border: '1px solid #ecd9d7' }}>
                      <div className="row wrap baseline between" style={{ gap: '8px 16px' }}>
                        <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                          {'Ports of each '}
                          {v.nodeWordLow}
                        </h3>
                        <button
                          type="button"
                          onClick={v.numberPorts}
                          aria-label={v.numberAl}
                          className="inline-row middle centered w-600 fs-14 border-box ink"
                          style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                        >
                          Number them from the first
                        </button>
                      </div>
                      <div className="scroll-x">
                        <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '480px' }}>
                          <thead>
                            <tr>
                              <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                                {v.nodeWord}
                              </th>
                              {v.portCols?.map((pc: any, i: any) => (
                                <th key={i} scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                                  {pc?.t}
                                  <span className="block w-400">{pc?.sw}</span>
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {v.portRows?.map((pr, i) => (
                              <tr key={i}>
                                <th scope="row" className="left w-500 v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7', paddingTop: '14px' }}>
                                  {pr?.name}
                                </th>
                                {pr?.cells?.map((c: any, i: any) => (
                                  <td key={i} className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                    <input
                                      type="text"
                                      value={c?.v}
                                      onChange={c?.on}
                                      aria-label={c?.al}
                                      aria-invalid={c?.bad}
                                      placeholder="Ethernet1/1"
                                      autoComplete="off"
                                      style={{
                                        width: '100%',
                                        minWidth: '120px',
                                        minHeight: '40px',
                                        boxSizing: 'border-box',
                                        padding: '0 10px',
                                        font: 'inherit',
                                        fontSize: '15px',
                                        color: '#2a1210',
                                        background: '#ffffff',
                                        border: `1px solid ${c?.line ?? ''}`,
                                        borderRadius: '10px',
                                      }}
                                    />
                                    {c?.err ? (
                                      <span className="block bad" style={{ fontSize: '13px', paddingTop: '2px' }}>
                                        {c?.err}
                                      </span>
                                    ) : null}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ) : null}
                </fieldset>
              ) : null}
            </section>
          ) : null}
          {v.s3 ? (
            <section aria-labelledby="cn-3" className="card">
              <h2 id="cn-3" className="m-0 w-700" style={{ fontSize: '20px' }}>
                {v.ctlTitle}
              </h2>
              <p className="m-0 muted fs-15">{v.ctlHelp}</p>
              <div className="scroll-x">
                <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '560px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                        {v.ctlWord}
                      </th>
                      {v.ctlCols?.map((h, i) => (
                        <th key={i} scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                          <span className="col gap-6 top">
                            <span>{h?.label}</span>
                            <button
                              type="button"
                              onClick={h?.fill}
                              aria-label={h?.fillAl}
                              className="inline-row middle centered w-600 fs-14 border-box ink"
                              style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                            >
                              Fill down
                            </button>
                          </span>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {v.ctls?.map((r, i) => (
                      <tr key={i}>
                        <th scope="row" className="v-top w-400" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                          <input
                            type="text"
                            value={r?.name}
                            onChange={r?.onName}
                            aria-label={r?.nameAl}
                            autoComplete="off"
                            className="border-box same-font fs-15 ink"
                            style={{
                              width: '100%',
                              minWidth: '120px',
                              minHeight: '40px',
                              padding: '0 10px',
                              background: '#ffffff',
                              border: '1px solid #a0827f',
                              borderRadius: '10px',
                            }}
                          />
                          <span className="block muted break" style={{ fontSize: '13px', paddingTop: '4px' }}>
                            {r?.sub}
                          </span>
                        </th>
                        {r?.cells?.map((c, i) => (
                          <td key={i} className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                            <input
                              type="text"
                              inputMode="decimal"
                              value={c?.v}
                              onChange={c?.on}
                              aria-label={c?.al}
                              aria-invalid={c?.bad}
                              placeholder={c?.ph}
                              autoComplete="off"
                              style={{
                                width: '100%',
                                minWidth: '120px',
                                minHeight: '40px',
                                boxSizing: 'border-box',
                                padding: '0 10px',
                                font: 'inherit',
                                fontSize: '15px',
                                color: '#2a1210',
                                background: '#ffffff',
                                border: `1px solid ${c?.line ?? ''}`,
                                borderRadius: '10px',
                              }}
                            />
                            {c?.err ? (
                              <span className="block bad" style={{ fontSize: '13px', paddingTop: '4px' }}>
                                {c?.err}
                              </span>
                            ) : null}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}
          {v.s4 ? (
            <section aria-labelledby="cn-4" className="card">
              <h2 id="cn-4" className="m-0 w-700" style={{ fontSize: '20px' }}>
                The cluster
              </h2>
              <p className="m-0 muted fs-15">{v.clHelp}</p>
              <div className="scroll-x">
                <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '560px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                        Address for
                      </th>
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                        IP address
                      </th>
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '10px 8px', borderBottom: '1px solid #ecd9d7', verticalAlign: 'bottom' }}>
                        <br />
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.clIps?.map((c: any, i: any) => (
                      <tr key={i}>
                        <th scope="row" className="v-top w-400" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                          <input
                            type="text"
                            value={c?.role}
                            onChange={c?.onRole}
                            aria-label={c?.roleAl}
                            className="border-box same-font fs-15 ink"
                            style={{
                              width: '100%',
                              minWidth: '120px',
                              minHeight: '40px',
                              padding: '0 10px',
                              background: '#ffffff',
                              border: '1px solid #a0827f',
                              borderRadius: '10px',
                            }}
                          />
                          <span className="block muted" style={{ fontSize: '13px', paddingTop: '4px' }}>
                            {c?.hint}
                          </span>
                        </th>
                        <td className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                          <input
                            type="text"
                            inputMode="decimal"
                            value={c?.v}
                            onChange={c?.on}
                            aria-label={c?.al}
                            aria-invalid={c?.bad}
                            placeholder={c?.ph}
                            style={{
                              width: '100%',
                              minWidth: '120px',
                              minHeight: '40px',
                              boxSizing: 'border-box',
                              padding: '0 10px',
                              font: 'inherit',
                              fontSize: '15px',
                              color: '#2a1210',
                              background: '#ffffff',
                              border: `1px solid ${c?.line ?? ''}`,
                              borderRadius: '10px',
                            }}
                          />
                          {c?.err ? (
                            <span className="block bad" style={{ fontSize: '13px', paddingTop: '4px' }}>
                              {c?.err}
                            </span>
                          ) : null}
                        </td>
                        <td className="v-top" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                          <button
                            type="button"
                            onClick={c?.del}
                            aria-label={c?.delAl}
                            className="inline-row middle centered w-600 fs-14 border-box ink"
                            style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="row wrap gap-8 middle">
                <label htmlFor="cn-addrole" className="w-500">
                  Add an address for
                </label>
                <select
                  id="cn-addrole"
                  value=""
                  onChange={v.onAddRole}
                  className="border-box same-font fs-15 ink"
                  style={{
                    minWidth: '120px',
                    minHeight: '40px',
                    padding: '0 10px',
                    background: '#ffffff',
                    border: '1px solid #a0827f',
                    borderRadius: '10px',
                    width: 'auto',
                  }}
                >
                  <option value="">Choose…</option>
                  {v.roleOpts?.map((o, i) => (
                    <option key={i}>{o}</option>
                  ))}
                  <option value="__own">Something else…</option>
                </select>
              </div>
              {v.k8s ? (
                <>
                  <fieldset className="m-0 min-0 col gap-12" style={{ padding: '16px', border: '1px solid #ecd9d7', borderRadius: '12px' }}>
                    <legend className="w-500" style={{ padding: '0 6px' }}>
                      Load balancer pool
                    </legend>
                    <p className="m-0 muted fs-15">Optional. The addresses given to services of type LoadBalancer (MetalLB, kube-vip). In a subnet, they are kept there as a range for this cluster.</p>
                    <div className="row wrap gap-12">
                      <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                        <label htmlFor="cn-lb1" className="w-500">
                          From
                        </label>
                        <input
                          id="cn-lb1"
                          type="text"
                          inputMode="decimal"
                          autoComplete="off"
                          value={v.lbFrom}
                          onChange={v.onLbFrom}
                          aria-invalid={v.lbErrBad}
                          placeholder="IP address"
                          style={{
                            width: '100%',
                            minWidth: '120px',
                            minHeight: '40px',
                            boxSizing: 'border-box',
                            padding: '0 10px',
                            font: 'inherit',
                            fontSize: '15px',
                            color: '#2a1210',
                            background: '#ffffff',
                            border: `1px solid ${v.lbLine ?? ''}`,
                            borderRadius: '10px',
                          }}
                        />
                        {v.lbErr ? (
                          <span className="block bad" style={{ fontSize: '13px', paddingTop: '4px' }}>
                            {v.lbErr}
                          </span>
                        ) : null}
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                        <label htmlFor="cn-lb2" className="w-500">
                          To
                        </label>
                        <input
                          id="cn-lb2"
                          type="text"
                          inputMode="decimal"
                          autoComplete="off"
                          value={v.lbTo}
                          onChange={v.onLbTo}
                          aria-invalid={v.lbToErrBad}
                          placeholder="IP address"
                          style={{
                            width: '100%',
                            minWidth: '120px',
                            minHeight: '40px',
                            boxSizing: 'border-box',
                            padding: '0 10px',
                            font: 'inherit',
                            fontSize: '15px',
                            color: '#2a1210',
                            background: '#ffffff',
                            border: `1px solid ${v.lbLine ?? ''}`,
                            borderRadius: '10px',
                          }}
                        />
                        {v.lbToErr ? (
                          <span className="block bad" style={{ fontSize: '13px', paddingTop: '4px' }}>
                            {v.lbToErr}
                          </span>
                        ) : null}
                      </div>
                    </div>
                    {v.lbInfo ? <p className="m-0 fs-14 muted">{v.lbInfo}</p> : null}
                  </fieldset>
                  <fieldset className="m-0 min-0 col gap-12" style={{ padding: '16px', border: '1px solid #ecd9d7', borderRadius: '12px' }}>
                    <legend className="w-500" style={{ padding: '0 6px' }}>
                      Cluster networks
                    </legend>
                    <p className="m-0 muted fs-15">Used inside the cluster only, so they are not taken in Network. They must not overlap your subnets: pods could not reach them.</p>
                    <div className="row wrap gap-12">
                      <div className="min-0 col gap-6" style={{ flex: '1 1 160px' }}>
                        <label htmlFor="cn-cni" className="w-500">
                          Network plugin (CNI)
                        </label>
                        <select id="cn-cni" value={v.cni} onChange={v.onCni} className="field">
                          {v.cnis?.map((o, i) => (
                            <option key={i}>{o}</option>
                          ))}
                        </select>
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                        <label htmlFor="cn-pods" className="w-500">
                          Pod network
                        </label>
                        <input
                          id="cn-pods"
                          type="text"
                          inputMode="decimal"
                          autoComplete="off"
                          value={v.pods}
                          onChange={v.onPods}
                          aria-invalid={v.podsErrBad}
                          placeholder="10.244.0.0/16"
                          style={{
                            width: '100%',
                            minWidth: '120px',
                            minHeight: '40px',
                            boxSizing: 'border-box',
                            padding: '0 10px',
                            font: 'inherit',
                            fontSize: '15px',
                            color: '#2a1210',
                            background: '#ffffff',
                            border: `1px solid ${v.podsLine ?? ''}`,
                            borderRadius: '10px',
                          }}
                        />
                        {v.podsErr ? (
                          <span className="block bad" style={{ fontSize: '13px', paddingTop: '4px' }}>
                            {v.podsErr}
                          </span>
                        ) : null}
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                        <label htmlFor="cn-svc" className="w-500">
                          Service network
                        </label>
                        <input
                          id="cn-svc"
                          type="text"
                          inputMode="decimal"
                          autoComplete="off"
                          value={v.svc}
                          onChange={v.onSvc}
                          aria-invalid={v.svcErrBad}
                          placeholder="10.96.0.0/12"
                          style={{
                            width: '100%',
                            minWidth: '120px',
                            minHeight: '40px',
                            boxSizing: 'border-box',
                            padding: '0 10px',
                            font: 'inherit',
                            fontSize: '15px',
                            color: '#2a1210',
                            background: '#ffffff',
                            border: `1px solid ${v.svcLine ?? ''}`,
                            borderRadius: '10px',
                          }}
                        />
                        {v.svcErr ? (
                          <span className="block bad" style={{ fontSize: '13px', paddingTop: '4px' }}>
                            {v.svcErr}
                          </span>
                        ) : null}
                      </div>
                    </div>
                  </fieldset>
                </>
              ) : null}
              <div className="row wrap gap-16">
                <div className="col gap-6" style={{ flex: '1 1 320px' }}>
                  <label htmlFor="cn-need" className="w-500">
                    {v.needLabel}
                  </label>
                  <select id="cn-need" value={v.need} onChange={v.onNeed} aria-describedby="cn-need-h" className="field">
                    {v.needOpts?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                  <span id="cn-need-h" className="fs-14 muted">
                    {v.needHelp}
                  </span>
                  {v.hasW ? (
                    <>
                      <label htmlFor="cn-wneed" className="w-500" style={{ marginTop: '10px' }}>
                        Workers
                      </label>
                      <select id="cn-wneed" value={v.wNeed} onChange={v.onWNeed} aria-describedby="cn-wneed-h" className="field">
                        {v.wNeedOpts?.map((o, i) => (
                          <option key={i} value={o?.v}>
                            {o?.t}
                          </option>
                        ))}
                      </select>
                      <span id="cn-wneed-h" className="fs-14 muted">
                        Below that, the workloads stop. Above it, they run with less room.
                      </span>
                    </>
                  ) : null}
                </div>
                <div className="col gap-6" style={{ flex: '1 1 320px' }}>
                  <span className="w-500">It depends on</span>
                  {v.deps?.map((dp, i) => (
                    <label key={i} className="row gap-10 middle" style={{ minHeight: '32px' }}>
                      <input type="checkbox" checked={dp?.on} onChange={dp?.flip} disabled={dp?.locked} style={{ width: '18px', height: '18px', accentColor: '#2a1210' }} />
                      {dp?.name}
                    </label>
                  ))}
                </div>
              </div>
              <label className="row gap-10 top">
                <input type="checkbox" checked={v.take} onChange={v.onTake} style={{ width: '18px', height: '18px', marginTop: '3px', accentColor: '#2a1210' }} />
                <span>
                  <span className="block w-500">Take every address in Network</span>
                  <span className="block fs-14 muted">
                    Each address that falls in one of your subnets is taken there, with the name and what it is for. The others are only written on the components.
                  </span>
                </span>
              </label>
              <label className="row gap-10 top">
                <input type="checkbox" checked={v.waysOn} onChange={v.onWaysOn} style={{ width: '18px', height: '18px', marginTop: '3px', accentColor: '#2a1210' }} />
                <span>
                  <span className="block w-500">Add the usual ways to access them</span>
                  <span className="block fs-14 muted">{v.waysHelp}</span>
                </span>
              </label>
              <label className="row gap-10 top">
                <input type="checkbox" checked={v.envOn} onChange={v.onEnvOn} style={{ width: '18px', height: '18px', marginTop: '3px', accentColor: '#2a1210' }} />
                <span>
                  <span className="block w-500">Add the cluster in Environments</span>
                  <span className="block fs-14 muted break">
                    {'One row: '}
                    {v.envCl}. Its parts are listed when you select it, so you can link accounts to each of them.
                  </span>
                </span>
              </label>
              {v.envOn ? (
                <div role="group" aria-label="What to add in Environments" className="col gap-12" style={{ marginLeft: '28px', padding: '16px', borderRadius: '12px', background: '#f8f0ef' }}>
                  <div className="col gap-4">
                    {v.envWhat?.map((ew, i) => (
                      <label key={i} className="row gap-10 top" style={{ minHeight: '32px' }}>
                        <input type="checkbox" checked={ew?.on} onChange={ew?.flip} style={{ width: '18px', height: '18px', marginTop: '3px', accentColor: '#2a1210' }} />
                        <span>
                          <span className="block">{ew?.label}</span>
                          <span className="block fs-14 muted break">{ew?.sub}</span>
                        </span>
                      </label>
                    ))}
                  </div>
                  <div className="col gap-8">
                    <div className="row wrap middle gap-8">
                      <span className="w-500">Categories</span>
                      {v.envCats?.map((ec: any, i: any) => (
                        <span
                          key={i}
                          className="inline-row middle gap-4 border-box fs-15"
                          style={{ minHeight: '36px', padding: '0 4px 0 12px', borderRadius: '10px', background: '#ffffff', border: '1px solid #ecd9d7' }}
                        >
                          {ec?.name}
                          <button
                            type="button"
                            onClick={ec?.del}
                            aria-label={ec?.delAl}
                            className="muted"
                            style={{
                              width: '32px',
                              height: '32px',
                              padding: '0',
                              border: '0',
                              borderRadius: '8px',
                              background: 'transparent',
                              fontSize: '18px',
                              lineHeight: '1',
                            }}
                          >
                            ×
                          </button>
                        </span>
                      ))}
                      {v.noEnvCat ? <span className="fs-14 muted">None</span> : null}
                      <button
                        type="button"
                        onClick={v.catToggle}
                        aria-expanded={v.catOpen}
                        className="inline-row middle centered w-600 fs-14 border-box ink"
                        style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                      >
                        Add a category
                      </button>
                    </div>
                    {v.catOpen ? <>{v.catMenu}</> : null}
                  </div>
                  {v.envNote ? <p className="m-0 fs-14 muted">{v.envNote}</p> : null}
                </div>
              ) : null}
            </section>
          ) : null}
          {v.s5 ? (
            <section aria-labelledby="cn-5" className="card">
              <h2 id="cn-5" className="m-0 w-700" style={{ fontSize: '20px' }}>
                {v.s5Title}
              </h2>
              {v.problems ? (
                <div role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                  <p className="w-600" style={{ margin: '0 0 6px' }}>
                    {v.problemsTitle}
                  </p>
                  <ul className="m-0" style={{ paddingLeft: '20px' }}>
                    {v.problemList?.map((pb, i) => (
                      <li key={i}>{pb}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {v.review?.map((rv, i) => (
                <div key={i} className="col gap-6">
                  <h3 className="m-0" style={{ fontSize: '17px' }}>
                    {rv?.title}
                  </h3>
                  <ul className="m-0 col gap-4 fs-15" style={{ paddingLeft: '20px' }}>
                    {rv?.items?.map((it, i) => (
                      <li key={i} className="break">
                        {it}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </section>
          ) : null}
          {v.tk?.has ? (
            <section aria-labelledby="tk-t" className="col gap-10" style={{ padding: '16px 18px', borderRadius: '14px', background: '#fff1cc', color: '#4a2f00' }}>
              <h3 id="tk-t" className="m-0 w-650" style={{ fontSize: '17px' }}>
                Addresses taken under another name
              </h3>
              <p className="m-0 fs-15">{v.tk?.help}</p>
              <ul className="m-0 col gap-8" style={{ padding: '0', listStyle: 'none' }}>
                {v.tk?.rows?.map((r, i) => (
                  <li key={i} className="row wrap middle gap-10 between">
                    <span className="fs-15 break" style={{ flex: '1 1 360px' }}>
                      {r?.text}
                    </span>
                    <button
                      type="button"
                      onClick={r?.act}
                      aria-label={r?.aria}
                      className="inline-row middle centered w-600 border-box ink"
                      style={{ minHeight: '40px', padding: '0 16px', borderRadius: '10px', border: '1px solid #b07800', background: '#ffffff' }}
                    >
                      {r?.label}
                    </button>
                  </li>
                ))}
              </ul>
              {v.tk?.many ? (
                <div>
                  <button
                    type="button"
                    onClick={v.tk?.all}
                    className="inline-row middle centered w-600 border-box"
                    style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '0', background: '#2a1210', color: '#ffffff' }}
                  >
                    {v.tk?.allLabel}
                  </button>
                </div>
              ) : null}
            </section>
          ) : null}
          {v.rp?.on ? (
            <section aria-labelledby="rp-t" className="col gap-10" style={{ padding: '16px 18px', borderRadius: '14px', background: '#fde8e6', color: '#4a0a0e' }}>
              <h3 id="rp-t" className="m-0 w-650" style={{ fontSize: '17px' }}>
                {v.rp?.title}
              </h3>
              <ul className="m-0 col gap-4 fs-15" style={{ paddingLeft: '22px' }}>
                {v.rp?.items?.map((it: any, i: number) => (
                  <li key={i} className="break">
                    {it}
                  </li>
                ))}
              </ul>
              <p className="m-0 fs-15">{v.rp?.keep}</p>
              <div className="col gap-6" style={{ maxWidth: '420px' }}>
                <label htmlFor="rp-name" className="w-600">
                  {v.rp?.label}
                </label>
                <input
                  id="rp-name"
                  type="text"
                  autoComplete="off"
                  spellCheck="false"
                  value={v.rp?.typed}
                  onChange={v.rp?.onTyped}
                  aria-describedby="rp-h"
                  className="border-box same-font mono ink"
                  style={{ width: '100%', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #9b1219', borderRadius: '12px' }}
                />
                <span id="rp-h" className="fs-14">
                  {v.rp?.help}
                </span>
              </div>
            </section>
          ) : null}
          {v.err ? (
            <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
              {v.err}
            </p>
          ) : null}
          <div className="row wrap gap-8 middle">
            {v.canBack ? (
              <button type="button" onClick={v.back} className="btn" style={{ textDecoration: 'none' }}>
                Back
              </button>
            ) : null}
            {v.canNext ? (
              <button type="button" onClick={v.next} className="btn dark" style={{ textDecoration: 'none' }}>
                {v.nextLabel}
              </button>
            ) : null}
            {v.s5 ? (
              <button type="button" onClick={v.create} disabled={v.cantCreate} className="btn dark" style={{ textDecoration: 'none' }}>
                {v.createLabel}
              </button>
            ) : null}
            <span className="grow" />
            <a href="#CompAdmin" className="btn">
              Cancel
            </a>
          </div>
        </div>
      </div>
    </Shell>
  );
}
