import type { KubeChange } from './kube';
// 2.7a: what /api/kubernetes says (itfactory/nkp.py), and the words of its pages.
export type Level = 'ok' | 'info' | 'warn' | 'bad' | 'off';
export interface KubeRow {
  id: string;
  name: string;
  comp: boolean; // in Components; false: only its management cluster knows it
  env: string;
  team: string;
  desc: string;
  nkp: string;
  k8s: string;
  is: string;
  boss: boolean;
  manages: number;
  by: string;
  nodes: [all: number, ready: number, control: number];
  on: string[];
  newer: string;
  st: [Level, string];
  since: string;
  n: number;
  at: string;
  names: string;
}
export interface KubeList {
  rows: KubeRow[];
  full: boolean;
  new?: boolean; // 2.7b: this person may make a cluster
  changes?: KubeChange[];
  admin: boolean;
  again: string[]; // the clusters whose account may not read what 2.7a reads
  yaml: string;
  sources: number;
}
export interface KubePool {
  name: string;
  cp: boolean;
  want: number | null;
  min: number | null;
  max: number | null;
  taints: string[];
  labels: Record<string, string>;
  cpu?: number;
  mem?: number;
  disk?: number;
  image?: string;
  gpus?: number;
  n: number;
  ready: number;
  use: [number, number] | null;
}
export interface KubeNode {
  name: string;
  ip: string;
  cp: boolean;
  pool: string;
  ready: boolean;
  cordoned: boolean;
  joining: boolean;
  pressure: string[];
  ver: string;
  why: string;
  since: string;
  phase: string;
  os: string;
  cpu: number | null;
  mem: number | null;
  pods: [number, number] | null;
  vm: string;
  vmRef: string;
  on: string;
}
export interface KubePlan {
  name: string;
  to: string;
  k8s: string;
  phase: string;
  steps: { name: string; st: string; msg: string }[];
  at: string;
}
export interface KubeOne extends KubeRow {
  todo: { lv: Level; t: string; more: string; since: string }[];
  pools: KubePool[];
  list: KubeNode[];
  spaces: { name: string; team: string; own: boolean; pods: number; sick: number }[];
  plan: KubePlan | null;
  held: { ns: string; name: string; pods: number }[];
  read: { own: boolean; man: boolean };
  source: string;
  err: string;
  host: string;
  hostIn: string;
  ws: string;
  pc: string;
  lb: { ranges: [string, string][]; used: number | null; total: number } | null;
  image: string;
  cni: string;
  projects: [string, number][];
  project: string;
  ctr: string[];
  disks: number;
  can?: { nodes: boolean; upgrade: boolean; why: string }; // 2.7b
  bossName: string;
  bossRef: string;
}

export const many = (n: number, what: string): string => `${n} ${what}${n === 1 ? '' : 's'}`;

/** 192.0.2.121 to .130: the end of a range without what it shares with the start. */
export const range = ([a, b]: [string, string]): string => {
  if (!b || a === b) return a;
  const x = a.split('.'),
    y = b.split('.');
  return x.length === 4 && y.length === 4 && x.slice(0, 3).join() === y.slice(0, 3).join() ? `${a} to .${y[3]}` : `${a} to ${b}`;
};

/** 3 control, 6 workers. */
export const split = ([all, , cp]: KubeRow['nodes']): string => (all ? [cp ? `${cp} control` : '', all - cp ? many(all - cp, 'worker') : ''].filter(Boolean).join(', ') : '');

export const gb = (n?: number): string => (!n ? '' : n >= 1024 ** 4 ? `${(n / 1024 ** 4).toFixed(1)} TB` : `${Math.round(n / 1024 ** 3)} GB`);

/** 8 vCPU, 32 GB, 120 GB disk. */
export const vm = (p: KubePool): string => [p.cpu ? `${p.cpu} vCPU` : '', gb(p.mem), p.disk ? `${gb(p.disk)} disk` : '', p.gpus ? many(p.gpus, 'GPU') : ''].filter(Boolean).join(', ');

export const poolName = (p: { cp: boolean; name: string }): string => (p.cp ? 'Control plane' : p.name || 'Workers');

/** Who may use a pool: its taints keep the other pods away. */
export const forWhom = (p: KubePool): string => (p.cp ? '' : p.taints.length ? `Only pods that ask for it: ${p.taints.join(', ')}` : 'Any pod');

export const scaler = (p: KubePool): string => (p.cp ? 'Never' : p.min !== null && p.max !== null ? (p.min === p.max ? `On, ${p.min} nodes` : `On, ${p.min} to ${p.max} nodes`) : 'Off');

/** What adds up over the list, for the four boxes on top. */
export const totals = (rows: KubeRow[]) => {
  const newest = rows
      .map((r) => r.newer)
      .filter(Boolean)
      .sort()
      .pop(),
    bad = rows.filter((r) => r.st[0] === 'bad'),
    all = rows.reduce((n, r) => n + r.nodes[0], 0),
    ready = rows.reduce((n, r) => n + r.nodes[1], 0);
  return { all, ready, bosses: rows.filter((r) => r.boss).length, old: rows.filter((r) => r.newer).length, newest: newest || '', bad };
};
