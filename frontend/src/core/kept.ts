import { errorText } from './words';
import { call } from './api';
import { S } from './state';
import type { Comp, ComponentsViewsEls, ComponentsViewsNs } from './answers';

// 2.0b: what a person typed in a filter stays when they open an item, save it and come back (in this browser tab)
export const KEPT: Record<string, any> = {};

export const kept = <T>(k: string, d: T): T => {
  if (k in KEPT) return KEPT[k];
  try {
    const v = sessionStorage.getItem('itfactory.keep.' + k);
    if (v !== null) return (KEPT[k] = JSON.parse(v));
  } catch {
    // no storage here: kept in memory only
  }
  return d;
};

export const forgetKept = () => {
  Object.keys(KEPT).forEach((k) => delete KEPT[k]);
  try {
    Object.keys(sessionStorage)
      .filter((k) => k.startsWith('itfactory.keep.'))
      .forEach((k) => sessionStorage.removeItem(k));
  } catch {
    // no storage here
  }
};

export const keep = (k: string, v: unknown): void => {
  KEPT[k] = v;
  try {
    sessionStorage.setItem('itfactory.keep.' + k, JSON.stringify(v));
  } catch {
    // no storage here: kept in memory only
  }
};

export async function look() {
  try {
    S.pub = await call('GET', '/api/public');
    S.app = S.pub.app;
  } catch (e) {
    S.loginMsg = errorText(e);
  }
}

// 2.5e: the words and the state of each component in the Management view and the Application view (GET /api/components/views, for admins), read
// again when a component changed or a source was read
export const LOOK = { info: null };

export const lookAgain = (page: object, give: (a: { els: Record<string, ComponentsViewsEls>; ns: ComponentsViewsNs[] }) => void) => {
  if (S.role !== 'Admin') return;
  const read = (c: Comp) => ['prism', 'vc', 'ndb', 'nsx'].map((k) => (c.meta as any)?.[k]?.at || '').join(),
    sig = S.elements.map((c) => [c.id, c.name, c.kind, c.env, c.team, c.part, c.deps.length, read(c)].join('|')).join('\n');
  const seen = page as { lookSig?: string };
  if (sig === seen.lookSig) return;
  seen.lookSig = sig;
  call('GET', '/api/components/views').then(
    (info) => {
      LOOK.info = info as any;
      give(info);
    },
    () => {},
  );
};
