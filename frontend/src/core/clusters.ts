import { byName } from './comps';
import { S } from './state';
import type { Comp } from './answers';

// ---------- Administration, Components, New cluster
export const PLATS = [
  {
    id: 'nutanix',
    label: 'Nutanix AHV',
    desc: 'AHV nodes, one CVM on each, Prism Element',
    cl: 'AHV cluster',
    node: 'Node',
    word: 'node',
    roles: ['AHV host', 'IPMI'],
    ctl: { type: 'CVM', word: 'CVM', roles: ['CVM', 'Backplane'] },
    clRoles: ['Cluster virtual IP', 'Data services IP'],
    extra: ['Replication', 'Volumes (iSCSI)', 'Files', 'Objects', 'Witness'],
    need: (n: number) => Math.max(1, n - 1),
    needHelp: 'With replication factor 2 the cluster keeps running when one CVM is down: it needs N − 1 of N. With RF3 and 5 nodes or more, N − 2.',
    hints: { 'Cluster virtual IP': 'Prism Element and the cluster name', 'Data services IP': 'iSCSI for Volumes, Files and Objects' },
  },
  // 2.0d: Nutanix on ESXi or Hyper-V: CVMs and Prism Element as on AHV, the hosts run another hypervisor (its switches are not OVS)
  {
    id: 'nutanix-esxi',
    label: 'Nutanix on ESXi',
    desc: 'ESXi nodes in a vCenter, one CVM on each, Prism Element',
    cl: 'Nutanix ESXi cluster',
    node: 'Node',
    word: 'node',
    roles: ['ESXi host', 'IPMI'],
    ctl: { type: 'CVM', word: 'CVM', roles: ['CVM', 'Backplane'] },
    clRoles: ['Cluster virtual IP', 'Data services IP', 'vCenter'],
    extra: ['vMotion', 'Replication', 'Volumes (iSCSI)', 'Files', 'Witness'],
    need: (n: any) => Math.max(1, n - 1),
    needHelp: 'With replication factor 2 the cluster keeps running when one CVM is down: it needs N − 1 of N. With RF3 and 5 nodes or more, N − 2.',
    hints: {
      'Cluster virtual IP': 'Prism Element and the cluster name',
      'Data services IP': 'iSCSI for Volumes, Files and Objects',
      vCenter: 'The vCenter that manages these hosts',
    },
  },
  {
    id: 'nutanix-hyperv',
    label: 'Nutanix on Hyper-V',
    desc: 'Hyper-V nodes in a Windows failover cluster, one CVM on each, Prism Element',
    cl: 'Nutanix Hyper-V cluster',
    node: 'Node',
    word: 'node',
    roles: ['Hyper-V host', 'IPMI'],
    ctl: { type: 'CVM', word: 'CVM', roles: ['CVM', 'Backplane'] },
    clRoles: ['Cluster virtual IP', 'Data services IP', 'Cluster name (CNO)'],
    extra: ['Live migration', 'Replication', 'Witness'],
    need: (n: any) => Math.max(1, n - 1),
    needHelp: 'With replication factor 2 the cluster keeps running when one CVM is down: it needs N − 1 of N. With RF3 and 5 nodes or more, N − 2.',
    hints: { 'Cluster virtual IP': 'Prism Element and the cluster name', 'Data services IP': 'iSCSI for Volumes and Files' },
  },
  {
    id: 'vmware',
    label: 'VMware vSphere',
    desc: 'ESXi hosts in a vCenter cluster, with vSAN or shared storage',
    cl: 'VMware cluster',
    node: 'ESXi host',
    word: 'host',
    roles: ['Management', 'vMotion', 'vSAN', 'iDRAC / iLO'],
    ctl: null,
    clRoles: ['vCenter'],
    extra: ['vSAN witness', 'iSCSI target', 'NFS datastore'],
    need: (n: any) => Math.max(1, n - 1),
    needHelp: 'With HA admission control for one host, the workloads keep running when one host is down.',
    hints: { vCenter: 'The vCenter that manages this cluster' },
  },
  {
    id: 'microsoft',
    label: 'Microsoft Hyper-V',
    desc: 'Windows failover cluster or Azure Local, with Storage Spaces Direct',
    cl: 'Windows failover cluster',
    node: 'Hyper-V host',
    word: 'host',
    roles: ['Management', 'Storage 1 (SMB)', 'Storage 2 (SMB)', 'BMC'],
    ctl: null,
    clRoles: ['Cluster name (CNO)'],
    extra: ['Live migration', 'File share witness', 'Scale-out file server'],
    need: (n: any) => Math.floor(n / 2) + 1,
    needHelp: 'A failover cluster needs a majority of its votes. A witness adds one vote.',
    hints: { 'Cluster name (CNO)': 'The cluster name object in Active Directory' },
  },
  {
    id: 'oracle',
    label: 'Oracle RAC',
    desc: 'Database nodes with Grid Infrastructure and SCAN listeners',
    cl: 'Oracle RAC',
    node: 'RAC node',
    word: 'node',
    roles: ['Public', 'Node VIP', 'Private interconnect'],
    ctl: null,
    clRoles: ['SCAN 1', 'SCAN 2', 'SCAN 3'],
    extra: ['Data Guard', 'Backup network'],
    need: () => 1,
    needHelp: 'The database stays open while one node is up.',
    hints: { 'SCAN 1': 'The three SCAN addresses share one name in the DNS' },
  },
  {
    id: 'k8s',
    label: 'Kubernetes',
    desc: 'Control-plane and worker nodes: kubeadm, NKP, RKE2, k3s, OpenShift, or one node like minikube',
    cl: 'Kubernetes',
    node: 'Node',
    word: 'node',
    roles: ['Node IP'],
    ctl: null,
    clRoles: ['API server VIP', 'Ingress (public IP)'],
    extra: ['Egress IP', 'Gateway API', 'Registry mirror'],
    need: (n: any) => Math.floor(n / 2) + 1,
    k8s: true,
    needHelp: 'etcd needs a majority of the control-plane nodes: 1 of 1, 2 of 3, 3 of 5.',
    hints: { 'API server VIP': 'kube-vip or a load balancer in front of the API, port 6443', 'Ingress (public IP)': 'What users and other applications reach' },
  },
  {
    id: 'other',
    label: 'Other',
    desc: 'Proxmox, or anything with nodes and a virtual IP',
    cl: 'Proxmox cluster',
    node: 'Node',
    word: 'node',
    roles: ['Management'],
    ctl: null,
    clRoles: ['Cluster virtual IP'],
    extra: ['Storage', 'Replication', 'Ingress'],
    need: (n: any) => Math.floor(n / 2) + 1,
    needHelp: 'Most clusters need a majority of their nodes to keep a quorum.',
    hints: {},
  },
];

// How each platform names the network of a node: a virtual switch (AHV, vSphere, Hyper-V), a Linux bridge (Proxmox), or a plain bond (Kubernetes, Oracle)
export const NETW = {
  nutanix: {
    one: 'virtual switch',
    One: 'Virtual switch',
    pre: 'vs',
    nic: 'eth',
    n0: 0,
    use: 'Management and CVM',
    use2: 'Workloads',
    bond: (x: any) => brOf(x) + '-up',
  },
  vmware: {
    one: 'virtual switch',
    One: 'Virtual switch',
    pre: 'vSwitch',
    nic: 'vmnic',
    n0: 0,
    use: 'Management and vMotion',
    use2: 'Virtual machines',
    bond: () => '',
  },
  microsoft: {
    one: 'virtual switch',
    One: 'Virtual switch',
    pre: 'SETswitch',
    nic: 'NIC',
    n0: 1,
    use: 'Management, storage and live migration',
    use2: 'Virtual machines',
    bond: () => '',
  },
  oracle: { one: 'bond', One: 'Bond', pre: 'bond', nic: 'eno', n0: 1, use: 'Public and node VIP', use2: 'Private interconnect', bond: (x: any) => x },
  k8s: { one: 'bond', One: 'Bond', pre: 'bond', nic: 'eno', n0: 1, use: 'Node IP', use2: 'Storage', bond: (x: any) => x },
  other: {
    one: 'bridge',
    One: 'Bridge',
    pre: 'vmbr',
    nic: 'eno',
    n0: 1,
    use: 'Management and virtual machines',
    use2: 'Virtual machines',
    bond: (x: any) => 'bond' + x.replace(/\D/g, ''),
  },
};

// the domain proposed for new names: the one of this address (it-factory.myhomelab.local gives myhomelab.local), else the most used one
export const defDomain = () => {
  const hn = location.hostname;
  if (/[a-z]/i.test(hn) && hn.split('.').length > 2) return hn.split('.').slice(1).join('.');
  const n: Record<string, any> = {};
  S.servers.forEach((x) => {
    const d = x.f.split('.').slice(1).join('.');
    if (d) n[d] = (n[d] || 0) + 1;
  });
  return Object.keys(n).sort((a, b) => n[b] - n[a])[0] || '';
};

// the switches NICs go to by default: the first two, or the same one twice, or none
export const swPair = () => {
  const sw = S.elements.filter((e) => e.kind === 'Switch').sort(byName);
  return sw.length ? [sw[0].id, (sw[1] || sw[0]).id] : ['', ''];
};

export const firstNet = (plat: string, port: string) => {
  const w = (NETW as any)[plat],
    [a, b] = swPair();
  return [
    {
      name: w.pre + '0',
      use: null,
      mode: modeFor(plat, 'Active-backup'),
      stop: true,
      nics: [
        { nic: w.nic + w.n0, sw: a, port: a ? port : '' },
        { nic: w.nic + (w.n0 + 1), sw: b, port: b ? port : '' },
      ],
    },
  ];
};

export const MODES = ['Active-backup', 'LACP (802.3ad)', 'Balance-SLB', 'Balance-TCP', 'No bond'];

// 1.8 (preview): AHV bonds as Nutanix names them. Each vswitch vsN is the OVS bridge brN, its uplink bond brN-up.
export const modeFor = (plat: string, m: string): string => (plat === 'nutanix' ? nxMode(m) : m);

export const NX_MODES = [
  ['active-backup', 'active-backup (default, recommended)'],
  ['balance-slb', 'balance-slb'],
  ['balance-tcp with LACP', 'balance-tcp with LACP'],
];

export const nxMode = (m: string): string =>
  ({
    'Active-backup': 'active-backup',
    'LACP (802.3ad)': 'balance-tcp with LACP',
    'Balance-SLB': 'balance-slb',
    'Balance-TCP': 'balance-tcp with LACP',
    'No bond': 'active-backup',
  })[m] || m;

export const brOf = (vs: string): string => 'br' + (vs.match(/\d+$/) || ['0'])[0];

// A Nutanix cluster (AHV): its nodes use OVS bridges, its CVMs the internal 192.168.5.0/24
export const isNx = (cl?: Comp | null): boolean => !!cl && (cl.kind === 'AHV cluster' || (cl.meta as any)?.platform === 'nutanix');

export const portAt = (port: string | null | undefined, i: number): string => (port || '').replace(/(\d+)(?!.*\d)/, (n) => String(+n + i));

// switch port -> who uses it, from the components already in IT Factory
export const usedPorts = (skip?: any) => {
  const m = new Map();
  S.elements.forEach((e) => (skip && skip.has(e.id)) || (e.net || []).forEach((v) => v.nics.forEach((k) => k.sw && k.port && m.set(k.sw + '|' + k.port, e.name + ' (' + k.nic + ')'))));
  return m;
};

// the first Ethernet1/N where N to N+count-1 are free on every switch given
export const freePort = (sws: string[], count: number, also: any) => {
  const u = usedPorts();
  for (let k = 1; k < 200; k++) {
    let free = true;
    for (const sw of sws) for (let i = 0; i < count; i++) if (u.has(sw + '|Ethernet1/' + (k + i)) || also.has(sw + '|Ethernet1/' + (k + i))) free = false;
    if (free) return 'Ethernet1/' + k;
  }
  return '';
};

// Edit the whole cluster: the New cluster form filled with a cluster that exists. Each part keeps its id, so what depends on it,
// its accounts, licences and bookings follow. The network of the nodes stays on its own page (one layout, ports per node).
export function clusterDraftOf(cl: Comp) {
  const parts = S.elements.filter((x) => x.part === cl.id),
    meta: any = cl.meta || {};
  const P_ = PLATS.find((x) => x.id === meta.platform) || PLATS.find((x) => x.cl === cl.kind) || PLATS.find((x) => x.id === 'other'),
    K = !!P_!.k8s;
  const num = (a: any, b: any) => a.name.localeCompare(b.name, undefined, { numeric: true });
  const ctlAll = P_!.ctl ? parts.filter((x) => x.kind === P_!.ctl.type) : [];
  let nodes0 = parts.filter((x) => !ctlAll.includes(x));
  nodes0 = K
    ? nodes0
        .filter((x) => x.kind === 'Control plane')
        .sort(num)
        .concat(nodes0.filter((x) => x.kind !== 'Control plane').sort(num))
    : nodes0.sort(num);
  const left = ctlAll.slice().sort(num),
    hostOf = (x: Comp) => (x.deps || []).map((d) => d.id).find((id) => nodes0.some((nd) => nd.id === id));
  const ctls0 = nodes0
    .map((nd) => {
      const k = left.findIndex((x) => hostOf(x) === nd.id);
      return k >= 0 ? left.splice(k, 1)[0] : null;
    })
    .map((x) => x || left.shift() || null);
  const bag = (x: Comp | null, roles: string[]) => {
    if (!x) return {};
    const ips: Record<string, string> = {},
      extra: { role: string; ip: string }[] = [];
    x.ips.forEach((ip) => {
      const r = x.roles?.[ip] || '';
      if (roles.includes(r) && !ips[r]) ips[r] = ip;
      else extra.push({ role: r || 'Address', ip });
    });
    return { id: x.id, name: x.name, ips, extra };
  };
  const dom = ((cl.fqdns || [])[0] || '').split('.').slice(1).join('.');
  const groups = (cl.deps || []).filter((d) => d.ids),
    outside = (cl.deps || []).filter((d) => d.id);
  const runOn = K ? (nodes0[0] && (nodes0[0].deps || []).map((d) => d.id).find((id) => nodes0.every((nd) => (nd.deps || []).some((d) => d.id === id)))) || 'metal' : null;
  const pool = (cl.ranges || []).find((r) => r.role === 'Load balancer pool'),
    netOf = (re: RegExp) => (cl.nets || []).find((x) => re.test(x.role))?.cidr;
  const row = S.servers.find((x) => x.f === (cl.fqdns || [])[0]);
  const cpN = K ? nodes0.filter((x) => x.kind === 'Control plane').length : 0;
  return {
    plat: P_!.id,
    name: cl.name,
    dom,
    env: cl.env || S.envNames[0],
    n: String(nodes0.length),
    cp: String(cpN || 1),
    w: String(K ? nodes0.length - cpN : 3),
    nodes: Object.fromEntries(nodes0.map((x, i) => [i, { ...bag(x, P_!.roles), ports: Object.fromEntries((x.net || []).flatMap((v) => v.nics.map((k) => [v.name + '|' + k.nic, k.port || '']))) }])),
    ctls: P_!.ctl ? Object.fromEntries(ctls0.map((x, i) => [i, bag(x, P_!.ctl.roles)])) : {},
    cl: cl.ips.map((ip) => ({ role: cl.roles?.[ip] || '', v: ip })),
    need: groups[0] ? String(groups[0].need) : null,
    wNeed: groups[1] ? String(groups[1].need) : null,
    deps: Object.fromEntries(outside.filter((d) => d.id !== runOn).map((d) => [d.id, true])),
    runOn,
    lbFrom: pool ? pool.from : '',
    lbTo: pool ? pool.to : '',
    pods: netOf(/pod/i) || '10.244.0.0/16',
    svc: netOf(/service/i) || '10.96.0.0/12',
    dist: meta.dist || 'kubeadm',
    cni: meta.cni || 'Calico',
    vss: (nodes0[0] && nodes0[0].net) || [],
    envCats: row ? row.cats : null,
    envOn: !!row || parts.some((x) => S.servers.some((v) => v.f === (x.fqdns || [])[0])),
    envPick: (() => {
      const inE = (l: Comp[] | (Comp | null)[]) => l.some((x) => x && S.servers.some((v) => v.f === (x.fqdns || [])[0]));
      return { cl: true, nodes: inE(K ? nodes0.slice(0, cpN) : nodes0), ws: inE(nodes0.slice(cpN)), ctls: inE(ctls0) };
    })(),
    step: 1,
    edit: { id: cl.id, name: cl.name, fq: (cl.fqdns || [])[0] || '', ids: parts.map((x) => x.id) },
  };
}

// ---------- 2.2: Cluster deployment (Administration): the methods, and the clusters people book and an admin deploys
export const CD_ST = {
  free: ['Free', '#dff3e4', '#14532d'],
  booked: ['Booked, to deploy', '#e3e9ff', '#10237a'],
  deploying: ['Being deployed', '#e3e9ff', '#10237a'],
  ready: ['Ready', '#dff3e4', '#14532d'],
  failed: ['Deployment failed', '#fde8e6', '#7a0f15'],
  ending: ['Ending', '#fff4d6', '#4a2f00'],
  over: ['Booking over: end it', '#fff4d6', '#4a2f00'],
  kept: ['Kept as a lab cluster', '#eef1f8', '#55607f'],
};

export const cdLines = (rows: any) =>
  (rows || []).map((l: any) => ({
    k: l.k,
    t: l.t,
    word: l.ok ? (l.warn ? 'Warning: ' : 'OK: ') : 'Failed: ',
    m: l.ok ? (l.warn ? '!' : '✓') : '✕',
    c: l.ok ? (l.warn ? '#6b4300' : '#14532d') : '#7a1712',
  }));

export const cdDefs = () => (BK() && BK().deploy) || { defs: [], meth: {}, cfg: {} };

// ---------- Cluster booking: one or two AHV clusters, dates, what will be deployed, why. The server decides: booked at once, or waits for an admin.
export const BK = () => S.book;
