// 2.6k: what /api/addns says (itfactory/adrecords.py): the DNS records of Active Directory, and what they bring to Network.
type Say = { st: string; say: string };
export interface AdDnsRow {
  id: string;
  n: string;
  z: string;
  ip: string;
  date: string;
  back: Say;
  net: Say;
  ans: { st?: string; say: string; at?: string; old?: boolean | number };
  dc: boolean;
  more: string[];
  look: boolean;
}
export interface AdDnsDir {
  id: string;
  name: string;
  at: string;
  err: string;
  acc: string;
  accName: string;
  auto: boolean;
  zones: { n: string; c: number; rev: boolean }[];
}
export interface AdDnsStep {
  what: string;
  detail: string;
}
export interface AdDnsChange {
  id: string;
  num: string;
  kind: 'add' | 'change' | 'remove' | 'undo';
  title: string;
  why: string;
  by: string;
  mine: boolean;
  at: string;
  state: 'wait' | 'refused' | 'written' | 'failed' | 'undone';
  answered: string;
  note: string;
  steps: AdDnsStep[];
  ask: { n: string; ok: boolean; say: string }[];
  on: string[];
  canUndo: boolean;
  canAnswer: boolean;
}
export interface AdDnsAnswer {
  dirs: AdDnsDir[];
  dir: string;
  n: { all: number; look: number; net: number };
  found?: number;
  rows: AdDnsRow[];
  more: boolean;
  changes: AdDnsChange[];
}
export interface AdDnsLook {
  title: string;
  steps: AdDnsStep[];
  warn: string[];
  bad: string[];
  proof: { id: string; fqdn: string; ip: string; up: boolean; last: string; vm: string; computer: string }[];
  on: string[];
  others: unknown[];
  acc: boolean;
  servers: number;
}
export interface AdDnsCheck {
  ok: boolean;
  say: string;
  zones: { zone: string; ok: boolean; say: string; cmd: string[] }[];
}
export interface AdDnsFill {
  at: string;
  same: number;
  ips: { key: string; ip: string; n: string; fqdn: string; sub: string; st: string; say: string; can: boolean }[];
  nets: { key: string; cidr: string; name: string; site: string; st: string; say: string; can: boolean }[];
}
export interface AdDnsForm {
  form: Record<string, unknown>;
}
export const STATE: Record<AdDnsChange['state'], [string, string, string]> = {
  wait: ['Waits for another admin', '#fff0bf', '#5a3d00'],
  refused: ['Refused', '#fde3e1', '#8a1c14'],
  written: ['Written', '#e0f3e8', '#14532d'],
  failed: ['Nothing written', '#fde3e1', '#8a1c14'],
  undone: ['Undone', '#e6eaf3', '#2b3757'],
};
