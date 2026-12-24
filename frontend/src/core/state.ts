import { setIconOf } from '../map';
import { applyText } from './text';
import type { Comp } from './answers';
import type { Store } from './store';
export interface Root {
  forceUpdate(): void;
  move(): void;
}
export interface NameTree {
  items: string[];
  map: Record<string, string>;
  mains: string[];
  icons?: Record<string, string>;
}
export interface NameKind {
  key: 'cat' | 'type';
  noun: string;
  nouns: string;
  Noun: string;
  Nouns: string;
  page: string;
  icons?: boolean;
  L: () => NameTree;
  all: () => string[];
  usedBy: (n: string) => [one: string, many: string, names: string[]][];
}

// ---------- what this browser knows
export const NOBODY = (): Store =>
  ({
    book: { clusters: [], list: [], opts: [], maxDays: 30, today: '' } as any,
    dem: { forms: [], list: [] } as any,
    look: {} as any,
    vpc: { list: [], externals: [], under: {} as any },
    ready: false,
    closed: null,
    redShut: null,
    menus: { mine: {}, keys: [], labels: {} },
    red: { on: false, menu: '', at: '', member: false, needCode: false },
    icons: {},
    role: '',
    me: { id: '', name: '' } as any,
    toast: '',
    servers: [],
    accounts: [],
    secrets: [],
    certs: [],
    reqs: [],
    elements: [],
    subnets: [],
    dirs: [],
    map: {},
    people: [],
    models: [],
    apiEnvs: [],
    forms: [],
    calls: [],
    envNames: [],
    maint: { on: false } as any,
    web: {} as any,
    db: {} as any,
    prevDb: null,
    totals: {},
    emergency: {} as any,
    teams: [],
    myTeams: [],
    asks: [],
    projects: [],
    preqs: [],
    dreqs: [],
    manager: false,
    prefs: {},
    persons: [],
    scanFamilies: [],
    portNames: {},
    ops: {},
    projOpen: null,
    sel: '',
    srvSel: '',
    editId: null,
    curDir: '',
    netOpen: null,
    netIp: '',
    netEdit: null,
    formId: null,
    apiTab: 'forms',
    mapView: 'world', // 2.3c: the map of the whole company first (2.2: Where it runs)
    wmNav: null, // 2.3c: where the map of the whole company is, with Back and Forward
    over: null, // 2.2: the page of a cluster or a VM, on top of any page
    needCen: null,
    needHist: [],
    talkCen: null,
    talkHist: [],
    mapLv: null,
    mapSel: null,
    mapAlso: [],
    unfold: [],
    mapQ: '',
    mapOnly: [],
    mapEvery: false, // 2.0b: the map draws the links that other links already imply
    mapDrill: null, // 2.0b: looking inside, step by step: { steps: [{ id, kind }] }
    focus: null,
    compId: null,
    compEdit: null,
    compBack: 'CompAdmin', // where this person is in the pages
    fabEdit: null, // 2.0d: the switch fabric to open in Administration, Components
  }) as any;

export const S: Store = { ...NOBODY(), app: 'IT Factory', pub: { dirs: [], maint: {} as any, emergency: false } as any, started: false, loginMsg: '' };
export let root: Root | null = null,
  toastTimer: number;

export const setRoot = (r: Root): void => {
  root = r;
};

export const set = (o: Partial<Store>): void => {
  Object.assign(S, o);
  applyText();
  root && root.forceUpdate();
};

export const toast = (t: string): void => {
  set({ toast: t });
  clearTimeout(toastTimer);
  // 2.8 (Jerem, 24 December 2026, 21:30: "I have this and can't remove or close"): a long message stayed 70 ms a character, 50 seconds for
  // 700 characters, over the page, with nothing to close it. It now closes on a click, on its × and on Esc, and by itself after 20 s at most.
  toastTimer = setTimeout(() => set({ toast: '' }), Math.min(20000, Math.max(3500, t.length * 70)));
};
export const untoast = (): void => {
  clearTimeout(toastTimer);
  if (S.toast) set({ toast: '' });
};
if (typeof window !== 'undefined')
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && S.toast) untoast();
  });

export const me = () => S.me.id;

export const uniq = <T>(a: T[]): T[] => [...new Set(a)];

export const versOf = (c?: Comp | null): { p: string; v: string }[] => (((c && c.meta) as any)?.vers ? (c!.meta as any).vers.map((x: any) => ({ p: x.product, v: x.version })) : []);

export const verText = (c: Comp): string =>
  versOf(c)
    .map((x) => x.p + ' ' + x.v + ((c.meta as any)?.upd?.[x.p] ? ' (' + (c.meta as any).upd[x.p] + ' available)' : ''))
    .join('\n');

// people are known as login@directory; the directory is only shown when there are several
export const short = (p: string): string => (S.dirs.length > 1 ? p : (p || '').split('@')[0]);

export const readOnly = () => S.maint.on && S.maint.mode === 'ro' && S.role === 'User';

export const roToast = () => toast('Read only during maintenance');

// the groups of each directory, read once from the server
export const GROUPS: Record<string, { n: string; ou: string }[]> = {};

// ---------- names sorted under main names: categories of servers, accounts and components, types of components (Administration, Categories and Component types)
export const OTHER = 'Other';

export const NAMES0: NameTree = { items: [], map: {}, mains: [], icons: {} };

export const CFG: Record<'cat' | 'type', NameKind> = {
  cat: {
    key: 'cat',
    noun: 'category',
    nouns: 'categories',
    Noun: 'Category',
    Nouns: 'Categories',
    page: 'Categories',
    L: () => (S.names && S.names.cat) || NAMES0,
    all: () =>
      uniq(
        (CFG.cat.L().items || []).concat(
          S.servers.flatMap((x) => x.cats),
          S.accounts.flatMap((a) => a.cats),
          S.elements.flatMap((c) => tagsOf(c)),
        ),
      ).sort((a, b) => a.localeCompare(b)),
    usedBy: (n) => [
      ['server', 'servers', S.servers.filter((x) => x.cats.includes(n)).map((x) => x.f)],
      ['account', 'accounts', S.accounts.filter((a) => a.cats.includes(n)).map((a) => (a.use ? a.name + ' · ' + a.use : a.name))],
      ['component', 'components', S.elements.filter((c) => tagsOf(c).includes(n)).map((c) => c.name)],
    ],
  },
  type: {
    key: 'type',
    noun: 'type',
    nouns: 'types',
    Noun: 'Type',
    Nouns: 'Types',
    page: 'Component types',
    icons: true,
    L: () => (S.names && S.names.type) || NAMES0,
    all: () => uniq((CFG.type.L().items || []).concat(S.elements.map((c) => c.kind).filter(Boolean))).sort((a, b) => a.localeCompare(b)),
    usedBy: (n) => [['component', 'components', S.elements.filter((c) => c.kind === n).map((c) => c.name)]],
  },
};

export const mainIn = (cfg: NameKind, x: string): string => cfg.L().map?.[x] || OTHER;

export const mainsIn = (cfg: NameKind, names: string[]): string[] => {
  const used = uniq(names.map((x) => mainIn(cfg, x))),
    own = cfg.L().mains || [];
  return own.filter((m) => used.includes(m)).concat(used.filter((m) => m !== OTHER && !own.includes(m)).sort(), used.includes(OTHER) ? [OTHER] : []);
};

setIconOf((kind: string) => (S && S.names && S.names.type && S.names.type.icons ? S.names.type.icons[kind] : ''));

// 2.5c: the categories of a component (Jerem, 18 December 17:22: "tag automaticaly as nutanix"). IT Factory gives Nutanix, AHV, ESXi, Hyper-V and
// VMware by itself, from the type and the cluster (itfactory/tags.py); an admin adds others, and one taken off does not come back.
export const tagsOf = (c?: { meta?: { tags?: string[] } | null } | null): string[] => (c && c.meta && c.meta.tags) || [];

// The demo: the same interface on sample data, in a window of its own (Open the demo, in the menu). Inside it, the menu
// entry is hidden.
export const DEMO = !!(window as any).IT_FACTORY_DEMO_MODE;

export const openDemo = (e: { preventDefault(): void }): void => {
  e.preventDefault();
  const w = window.open('/demo#Main', 'it-factory-demo', 'popup,width=1440,height=900');
  if (!w) toast('Your browser blocked the window. Allow pop-ups for ' + location.host + ', then try again.');
};

export const nOf = (n: number, one: string, many: string): string => n + ' ' + (n === 1 ? one : many);
