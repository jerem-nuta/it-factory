import { PLATS } from './clusters';
import { compHref, go } from './router';
import { S, set, tagsOf, verText } from './state';
import { tagChips } from './tags';
import { teamName } from './teams';
import type { Comp } from './answers';
import type { Colours } from './page';
import type { MapPlace } from './store';

export const elOf = (id?: string | null): Comp | undefined => S.elements.find((e) => e.id === id);

// 2.0b: on Nutanix the cluster FQDN is a DNS round-robin on every CVM (vortirgen.emeagso2026.local answers with each CVM address).
export const isCvm = (e?: Comp | null): boolean => !!e && (e.kind === 'CVM' || Object.values(e.roles || {}).includes('CVM'));

// ---------- dependency map
export const compText = (c: Comp): string => [c.name, c.kind, c.env, c.desc, ...c.fqdns, ...c.ips, ...tagsOf(c)].join(' ').toLowerCase();

export const nameOf = (id: string): string => S.elements.find((e) => e.id === id)?.name as any;

export const needText = (c: Comp): string =>
  c.deps
    .filter((d) => d.id && nameOf(d.id))
    .map((d) => nameOf(d.id as any))
    .concat(c.deps.filter((d) => d.ids).map((d) => d.need + ' of ' + d.ids!.map(nameOf).filter(Boolean).join(', ')))
    .join('; ');

export const byName = (a: { name: string }, b: { name: string }): number => a.name.localeCompare(b.name);

export const viewText = (c: Comp): string => [compText(c), verText(c), teamName(c.team) || ''].join(' ').toLowerCase();

export const mapAt = (at: MapPlace): void => set({ wmNav: { at, back: [], fwd: [], ctx: {} }, mapView: 'world' });

export const openSpace = (id: string, ns: string): void => mapAt({ lv: 'k8s', id, view: 'ns', ns });

// what a click does in the tree; t: the colours of the page
export const treeActs = (t: Colours) => ({
  admin: S.role === 'Admin',
  href: compHref,
  // a part says only the categories that its cluster does not have
  tags: (c: any) => {
    const whole = c.part ? tagsOf(elOf(c.part)) : [];
    return tagChips({ meta: { tags: tagsOf(c).filter((x) => !whole.includes(x)) } }, t);
  },
  openVm: (cl: any, id: string) => set({ over: { k: 'vm', cl, id } }),
  openNs: (id: string, ns: any) => {
    openSpace(id, ns);
    go('DepMap');
  },
  onMap: (x: any) => x.c && mapAt({ lv: 'focus', ref: 'c:' + x.c.id }),
});

// ---------- switch fabrics (2.0d): two switches or more that work as one, such as a top-of-rack pair (MLAG, vPC, VLT) or a stack
// A fabric is a component of type Switch fabric; its switches are its parts. Made and changed in Administration, Components.
export const FABRIC = 'Switch fabric',
  FAB_MODES = [
    ['MLAG', 'MLAG (Arista and others)'],
    ['vPC', 'vPC (Cisco Nexus)'],
    ['VLT', 'VLT (Dell)'],
    ['Stack', 'Stack (several switches as one)'],
    ['Other', 'Other'],
  ];

export const isFabric = (c?: Comp | null): boolean => !!c && c.kind === FABRIC;

export const treeFolders = () => (S.tree && S.tree.folders) || [];

// A cluster with parts opens Edit the whole cluster: every setting of the cluster and its nodes in one form
export const isClusterRoot = (c: Comp): boolean =>
  !c.part && !(c.net || []).length && S.elements.some((x) => x.part === c.id) && PLATS.some((p) => p.cl === c.kind || p.id === (c.meta as any)?.platform);
