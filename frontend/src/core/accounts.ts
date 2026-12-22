// 2.6h: an account of the vault is its user name and what it opens (Jerem, 22 December 2026, 17:20: admin for AWX, admin for Prism Central 1 and 2)
import { S } from './state';

/** The account as people read it, as Account.label on the server: admin · Prism Central pc-1. */
export const accName = (a: { name: string; use?: string }): string => (a.use ? a.name + ' · ' + a.use : a.name);

/** A user that each system has for itself, as accfor.OWN on the server: without its For, nobody knows which one it is. */
export const OWN = /^(admin|administrator|root|nutanix)$|@vsphere\.local$/i;

/** What an account opens, from a component, as accfor.words on the server. */
export const useOf = (kind: string, name: string): string => ((kind === 'Database service' ? 'NDB' : kind) + ' ' + name).trim();

/** The components an account may open, for the field For: not the nodes and CVMs of a cluster until they are searched. */
export const useChoices = (typed: string, most = 5): { use: string; sub: string; at: string[] }[] => {
  const q = typed.trim().toLowerCase();
  return S.elements
    .filter((x) => q || !x.part)
    .map((x) => ({ use: useOf(x.kind, x.name), sub: x.fqdns[0] || x.ips[0] || '', at: x.fqdns.concat(x.name).map((f) => f.toLowerCase()) }))
    .filter((x) => x.use.toLowerCase() !== q && q.split(/\s+/).every((w) => (x.use + ' ' + x.sub).toLowerCase().includes(w)))
    .slice(0, most);
};
