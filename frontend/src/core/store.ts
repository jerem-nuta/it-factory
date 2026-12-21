// What this browser knows: what the server gives (State), and where this person is in the pages.
import type { Answers, Ask, State } from './answers';

// a place on the map of the whole company
export interface MapPlace {
  lv: string;
  id?: string;
  ref?: string;
  view?: string;
  ns?: string;
}
// the page of a cluster or of a VM, on top of any page
export type Over = { k: 'cl'; id: string; tab?: string } | { k: 'vm'; cl: string; id: string; from?: Over | null };

export interface Local {
  started: boolean;
  ready: boolean;
  closed: { msg: string; until?: string | null } | null;
  redShut: { on: boolean; at?: string } | null; // 2.6d: closed by the red team: the red page
  redLogin?: boolean; // 2.6d: a member of the red team asked for the sign-in page
  pub: Answers['GET /api/public'];
  pending: Partial<Answers['POST /api/login']> | null; // a sign-in that waits for a phone code, or for the notice
  loginMsg: string;
  toast: string;
  codeSetup: Answers['POST /api/code/start'] | null;
  newCodes: string[] | null;
  fsBack: { n: number; title: string } | null;
  fsSteps: Answers['GET /api/first-start']['steps'] | null;
  trustAddr: string;
  signAs: Record<string, string>;
  stands: Record<string, any>;
  ops: Record<string, any>; // the operations of an API model, read once
  over: Over | null;
  // the vault
  sel: string;
  srvSel: string;
  editId: string | null;
  // directories
  curDir: string;
  // network
  netOpen: string | null;
  netIp: string;
  netEdit: string | null;
  netOf: string | null;
  netView: string;
  netVlOpen: Record<string, boolean>;
  // API forms, IT demands, projects
  formId: string | null;
  apiTab: string;
  demOpen: string | null;
  projOpen: string | null;
  // the map, and the components
  mapView: string;
  wmNav: { at: MapPlace; back: MapPlace[]; fwd: MapPlace[]; ctx: Record<string, any> } | null;
  needCen: string | null;
  needHist: string[];
  talkCen: string | null;
  talkHist: string[];
  mapLv: string | null;
  mapSel: string | null;
  mapAlso: string[];
  unfold: string[];
  mapQ: string;
  mapOnly: string[];
  mapEvery: boolean;
  mapDrill: { steps: { id: string; kind: string }[] } | null;
  focus: { id: string; lv: string } | null;
  compId: string | null;
  compEdit: string | null;
  compBack: string;
  fabEdit: string | null;
  clusterDraft: any;
  vmCache: Record<string, any> | null;
  vmCl: string;
}
export type Store = State & Local;
export type { Ask };
