import type { Comp } from './core/answers';
// The order to start everything after a power cut (Dependency map, Start order). 2.5a, Jerem, 18 December 15:15: "start order is not correct
// first power, then network components, then nodes (esxi, ahv..) , depending the environments the cvm for nutanix, then the cluster then
// the vms .. and so on". Until 2.4f it followed the dependencies alone: a node whose switch was not known started with the switches, and
// Prism Central before the cluster it runs on. Now what a component is gives its stage, and the dependencies the order inside a stage.
export const STAGES = [
  ['power', 'Power', 'Wait until it is stable.'],
  ['net', 'Network', 'Wait until the switches forward: a node that starts before them finds no network.'],
  ['sto', 'Storage arrays', 'Before the hosts that use them.'],
  ['host', 'Nodes and hosts', ''],
  ['cvm', 'CVMs', 'They start by themselves, each with its node. Wait until all of them answer.'],
  ['cl', 'Clusters', 'Nutanix, on one CVM: cluster status, then cluster start if it was stopped.'],
  ['dns', 'DNS and directories', 'The VMs that all the others ask for a name or a sign-in.'],
  ['mgmt', 'Prism Central and vCenter', ''],
  ['db', 'Databases', ''],
  ['k8s', 'Kubernetes clusters', 'Their nodes are VMs. Wait until the nodes are ready: the applications in them start by themselves.'], // 2.5e
  ['app', 'Applications and the other VMs', ''],
];
const CLUSTER = /cluster$/i;
const KIND: any = {
  Network: 'net',
  Switch: 'net',
  Firewall: 'net',
  'Switch fabric': 'net',
  Storage: 'sto',
  Node: 'host',
  Nodes: 'host',
  CVM: 'cvm',
  'DNS service': 'dns',
  Directory: 'dns',
  'Prism Central': 'mgmt',
  'Nutanix Central': 'mgmt',
  vCenter: 'mgmt',
  'NSX Manager': 'mgmt',
  'Database service': 'mgmt', // 2.5e: NDB deploys the databases, it is not one; they go on without it
  'Oracle RAC': 'db',
  Kubernetes: 'k8s',
  Application: 'app',
};

// The stage of a component. on: what the server knows of it ({ as: 'device' | 'vm' | 'node' | 'group' | 'virtual' }), for the types that
// can be a machine or a VM: a server, a firewall, a load balancer.
export function stageOf(c: Comp, on: any, needsCluster: boolean) {
  const k = (c.kind || '').trim(),
    vm = !!on && (on.as === 'vm' || on.as === 'virtual');
  if (/\b(power|ups|pdu|generator)\b/i.test(k)) return 'power';
  if (vm && (KIND[k] === 'net' || KIND[k] === 'host' || KIND[k] === 'sto')) return 'app';
  if (KIND[k]) return KIND[k];
  if (/\bkubernetes\b/i.test(k)) return 'k8s';
  if (CLUSTER.test(k)) return 'cl';
  if (/\bhost$/i.test(k)) return 'host';
  if (/database|\bsql\b|oracle|postgres|\brac\b|mysql|mariadb|mongo/i.test(k)) return 'db';
  if (/\bdns\b|\bntp\b|\bldap\b|active directory/i.test(k)) return 'dns';
  if (vm) return 'app';
  if (/router|gateway|load balancer|\bwan\b/i.test(k)) return 'net';
  if (/array|\bnas\b|\bsan\b/i.test(k)) return 'sto';
  // a server: physical unless a cluster carries it or it has the cards of a VM
  if (k === 'Server') return needsCluster || (((c.meta as any)?.vnics || []).length && !(c.net || []).length) ? 'app' : 'host';
  return 'app';
}

// The steps: { key, title, hint, ids }, a stage with dependencies inside it in several steps. order: startOrder of map.js.
// late: the links that this order cannot follow, such as a cluster that needs the DNS it carries.
export function startPlan(list: Comp[], links: any[], stands: any, order: any) {
  const by = new Map(list.map((c) => [c.id, c])),
    isCl = (id: string) => by.has(id) && CLUSTER.test(by.get(id)!.kind || ''),
    carried = new Set(links.filter((l: any) => !l.all && isCl(l.b)).map((l: any) => l.a)),
    stage = new Map(list.map((c) => [c.id, stageOf(c, stands?.[c.id], carried.has(c.id))])),
    rank = new Map(STAGES.map(([k], i) => [k, i])),
    steps: any[] = [];
  STAGES.forEach(([key, title, hint]) => {
    const mine = list.filter((c) => stage.get(c.id) === key);
    if (!mine.length) return;
    const ids = new Set(mine.map((c) => c.id)),
      parts = order(
        mine,
        links.filter((l: any) => !l.all && ids.has(l.a) && ids.has(l.b)),
      ).steps;
    const more =
        key === 'mgmt'
          ? [
              ['NSX Manager', 'NSX'],
              ['Database service', 'NDB'],
            ]
              .filter(([k]) => mine.some((c) => c.kind === k))
              .map(([, name]) => name)
          : [],
      called = more.length ? ['Prism Central', 'vCenter', ...more].join(', ').replace(/, ([^,]*)$/, ' and $1') : title; // Prism Central, vCenter, NSX and NDB
    parts.forEach((x: any, i: number) => steps.push({ key, title: called + (parts.length > 1 ? ', ' + (i + 1) + ' of ' + parts.length : ''), hint: i ? '' : hint, ids: x }));
  });
  const late = links.filter((l: any) => !l.all && l.k === 'stop' && rank.get(stage.get(l.b))! > rank.get(stage.get(l.a))!);
  return { steps, late, stage };
}
