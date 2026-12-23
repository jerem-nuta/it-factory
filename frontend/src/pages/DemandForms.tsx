import { accName } from '../core/accounts';
import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { Fragment } from 'react';
import { act, call } from '../core/api';
import { DEM, DEM_ICONS, DEM_INPUTS, demAnswers, demChoices, demFieldVals, demIcon, demOpts, demStart, runSteps, typedBody, typedPh } from '../core/demands';
import { Base } from '../core/page';
import { CFG, S, nOf, set, toast, uniq } from '../core/state';
import { FormFromSample } from '../formsample';
import { LintNote, filled } from '../lint';
import { COMMAS, Values } from '../values';
import type { StateForm } from '../core/answers';
import type { DemandFormsAutomationPreviewCall } from '../core/answers';
import type { ChangeEvent, JSX } from 'react';

export interface FVals {
  id: string;
  kind: any;
  label: string;
  help: string;
  req: boolean;
  src?: string;
  data?: any;
  of?: string;
  opts?: string[];
  new?: boolean;
  cols?: any[];
  rows?: number;
}
export interface DemandFormsState {
  d: any;
  sel: any;
  tab: string;
  ptab: string;
  over: number;
  preview: boolean;
  pans: any;
  del: boolean;
  busy: boolean;
  err: string;
  dirty: boolean;
  curl: any;
  allIn: any;
  calls: null | DemandFormsAutomationPreviewCall[];
  test?: any;
  tBusy?: boolean;
  tPass?: string;
  tSure?: boolean;
  tSign?: string;
  tKind?: any;
  tLogin?: any;
  sample?: boolean;
}
export interface UpSO {
  method: string | undefined;
  base: string | undefined;
  path: string | undefined;
  headers: { k: string; v: string }[] | undefined;
  body: string | undefined;
}
export interface VVals {
  hid: string;
  n: any;
  gl: string;
  name: any;
  onName: any;
  how: any;
  hows: { v: string; t: string }[];
  onHow: any;
  base: any;
  onBase: any;
  basePh: string;
  auth: any;
  auths: { v: string; t: string }[];
  onAuth: any;
  needAcc: boolean;
  acc: any;
  accOpts: { v: string; t: string }[];
  onAcc: any;
  accHelp: string;
  hasEnvs: boolean;
  env: any;
  envs: { v: string; t: string }[];
  onEnv: any;
  isBasic: boolean;
  short: boolean;
  toggleShort: () => void;
  isModel: boolean;
  isHttp: boolean;
  isAwx: boolean;
  ok: any;
  onOk: any;
  keep: any;
  addKeep: () => void;
  canUp: boolean;
  canDown: boolean;
  moveUp: () => void;
  moveDown: () => void;
  del: () => void;
  kindTxt: any;
  kindBg: any;
  kindFg: any;
  dryNow: any;
  dryCan: boolean;
  dry: any;
  dryOpts: { v: string; t: string }[];
  onDry: any;
  method?: any;
  methods?: { v: string; t: string }[];
  onMethod?: any;
  path?: any;
  onPath?: any;
  headers?: any;
  addHeader?: () => void;
  body?: any;
  onBody?: any;
  bodyLint?: JSX.Element;
  curl?: any;
  onCurl?: any;
  noCurl?: boolean;
  curlLint?: JSX.Element;
  readCurl?: () => void;
  fromBody?: () => void;
  awxGone?: string;
  model?: any;
  models?: { v: string; t: string }[];
  onModel?: any;
  op?: any;
  opOpts?: { v: string; t: string }[];
  onOp?: any;
  hasOp?: boolean;
  inputs?: any;
  moreIn?: string;
  toggleIn?: () => void;
  makeFields?: () => void;
}
export interface OutVals2 {
  tEdit: boolean;
  title: any;
  d: any;
  st: string;
  stBg: string;
  stFg: string;
  err: string;
  busy: boolean;
  curly: string;
  back: () => void;
  preview: boolean;
  previewLabel: string;
  togglePreview: () => void;
  tabs: { name: string; on: boolean; bg: string; fw: number; pick: () => void }[];
  save: any;
  publish: () => Promise<void>;
  showPreview: boolean;
  tFields: boolean;
  tWho: boolean;
  tAppr: boolean;
  tAuto: boolean;
  pitems?: any[];
  dragEnd?: () => void;
  icons?: { name: string; on: boolean; bd: string; bg: string; pick: () => void }[];
  onName?: any;
  onDescr?: any;
  palette?: any[];
  adoPalette?: any[];
  canvas?: any;
  zoneEnd?: boolean;
  emptyCanvas?: boolean;
  overEnd?: any;
  dropEnd?: any;
  noSel?: undefined | boolean;
  p?: undefined | { on: boolean };
  ptabs?: undefined | { name: string; on: boolean; bg: string; fw: number; pick: () => void }[];
  pLook?: undefined | boolean;
  pValues?: undefined | boolean;
  pRules?: undefined | boolean;
  au?: any;
  whoModes?: { name: string; on: boolean; bd: string; pick: () => void }[];
  whoTeamsOn?: boolean;
  noTeams?: boolean;
  whoTeams?: any[];
  whoHelp?: string;
  toggleApprove?: () => void;
  noManager?: any;
  teamOpts?: { v: string; t: string }[];
  onTeam?: any;
  catOpts?: string[];
  onCat?: any;
  onTime?: any;
  stHelp?: string;
  canHide?: boolean;
  hide?: any;
  delLabel?: string;
  del?: () => Promise<void>;
}

export interface OutVals {
  dragEnd: () => void;
  icons: { name: string; on: boolean; bd: string; bg: string; pick: () => void }[];
  onName: any;
  onDescr: any;
  palette: any[];
  adoPalette: any[];
  canvas: any;
  zoneEnd: boolean;
  emptyCanvas: boolean;
  overEnd: any;
  dropEnd: any;
  noSel?: boolean;
  p?: { on: boolean };
  ptabs?: { name: string; on: boolean; bg: string; fw: number; pick: () => void }[];
  pLook?: boolean;
  pValues?: boolean;
  pRules?: boolean;
}

export const DEM_DATA: any = {
  envs: 'Environments',
  ahv: 'AHV clusters',
  subnets: 'Subnets',
  kind: 'Components of a type',
  comps: 'All components',
  servers: 'Servers of Environments',
  projects: 'Projects',
  teams: 'Teams',
};

export const DEM_KINDS = [
  ['text', 'Short text', 'Aa'],
  ['long', 'Long text', '¶'],
  ['number', 'Number', '12'],
  ['date', 'Date', '▦'],
  ['list', 'List', '▾'],
  ['multi', 'Several choices', '☰'],
  ['yesno', 'Yes or no', '✓'],
  ['table', 'Table', '⊞'],
  ['heading', 'Heading', 'H'],
  ['help', 'Help text', 'i'],
];

export const DEM_KIND_NAME = Object.fromEntries(DEM_KINDS.map(([k, n]) => [k, n]));

// The automation of a demand (1.9b): what it calls, the Run button, and each run with its steps.
// 2.0b: what a step of automation does to the other system, and what a dry run does with it (as automation.kind and automation._dry)
export const autoDry = (st: any) => {
  if (st.how === 'http' && st.method === 'GET') return 'send';
  if (['check', 'skip', 'send'].includes(st.dry) && !(st.dry === 'send' && st.how !== 'http')) return st.dry;
  return st.how === 'http' && st.auth === 'none' ? 'skip' : 'check';
};

export const autoKind = (st: any) => {
  if (st.how === 'awx') return 'removed (AWX)'; // a step of 2.1, kept but never run since 2.2
  if (st.how === 'model') return 'creates';
  const m = st.method || 'POST';
  if (m === 'GET' || autoDry(st) === 'send') return 'only reads';
  return ({ PUT: 'changes', PATCH: 'changes', DELETE: 'deletes' } as any)[m] || (st.auth !== 'none' ? 'creates' : 'sends a message');
};

export const KIND_COLORS: any = {
  'only reads': ['#e3f3ea', '#07452f'],
  creates: ['#e6eefc', '#1d3d99'],
  'sends a message': ['#e6eefc', '#1d3d99'],
  changes: ['#fff0cc', '#6b4300'],
  deletes: ['#fde2e2', '#8f1d1d'],
  'removed (AWX)': ['#fde2e2', '#8f1d1d'],
};

// Examples an admin starts from. Each opens as a draft.
export const DEM_EX = [
  // 2.2: no New subnet example any more: Ask for a subnet is built in, and people never type a VLAN or a range
  {
    name: 'Firewall opening',
    cat: 'Network',
    icon: 'fw',
    descr: 'Open ports between two places, for a while or for good.',
    approve: true,
    time: '1 working day',
    fields: [
      { id: 'from', kind: 'text', label: 'From', help: 'An address, a subnet or a name.', req: true },
      { id: 'to', kind: 'text', label: 'To', help: 'An address, a subnet or a name.', req: true },
      {
        id: 'ports',
        kind: 'table',
        label: 'Ports',
        rows: 20,
        req: true,
        cols: [
          { id: 'port', label: 'Port', kind: 'number', opts: [], min: 1, max: 65535 },
          { id: 'proto', label: 'Protocol', kind: 'list', opts: ['TCP', 'UDP'] },
        ],
      },
      { id: 'until', kind: 'date', label: 'Until', help: 'Leave it empty when the opening stays.' },
      { id: 'why', kind: 'long', label: 'Why', req: true, min: 20 },
    ],
  },
  {
    name: 'DNS record',
    cat: 'Network',
    icon: 'dns',
    descr: 'A new name in one of our DNS zones, or a change to one.',
    approve: false,
    time: 'Same day',
    fields: [
      { id: 'zone', kind: 'list', label: 'Zone', src: 'own', opts: ['emeagso2026.local', 'myhomelab.local'], new: true, req: true },
      { id: 'type', kind: 'list', label: 'Type of record', src: 'own', opts: ['A', 'CNAME', 'PTR', 'SRV', 'TXT'], req: true },
      { id: 'name', kind: 'text', label: 'Name', req: true, pattern: '^[A-Za-z0-9_.-]+$', help: 'Only the part before the zone.' },
      { id: 'value', kind: 'text', label: 'Value', req: true, help: 'An address for A, a name for CNAME.' },
      { id: 'why', kind: 'long', label: 'Why' },
    ],
  },
  {
    name: 'Deploy a solution',
    cat: 'Compute',
    icon: 'app',
    descr: 'NKP, NDB, Objects, Files or another solution on one of our clusters.',
    approve: true,
    time: '3 working days',
    fields: [
      { id: 'h1', kind: 'heading', label: 'What to deploy' },
      {
        id: 'sol',
        kind: 'list',
        label: 'Solution',
        src: 'own',
        opts: ['NKP', 'NDB', 'Objects', 'Files', 'Flow Virtual Networking', 'Other'],
        new: true,
        req: true,
        help: 'Pick one, or type a new one: it is offered to the admins.',
      },
      { id: 'cluster', kind: 'list', label: 'Cluster', src: 'ado', data: 'ahv', of: 'booking', req: true, when: { f: 'sol', op: 'not', v: 'Other' } },
      { id: 'from', kind: 'date', label: 'From' },
      { id: 'to', kind: 'date', label: 'To' },
      {
        id: 'vms',
        kind: 'table',
        label: 'Virtual machines',
        rows: 20,
        cols: [
          { id: 'name', label: 'Name', kind: 'text', opts: [] },
          { id: 'cpu', label: 'vCPU', kind: 'number', opts: [], min: 1, max: 64 },
          { id: 'mem', label: 'Memory (GB)', kind: 'number', opts: [], min: 1, max: 1024 },
          { id: 'disk', label: 'Disk (GB)', kind: 'number', opts: [], min: 10, max: 10000 },
        ],
      },
      { id: 'why', kind: 'long', label: 'Why', req: true, min: 20 },
    ],
  },
  {
    name: 'New virtual machine',
    cat: 'Compute',
    icon: 'vm',
    descr: 'One virtual machine, with its system, size and network.',
    approve: true,
    time: '1 working day',
    fields: [
      { id: 'env', kind: 'list', label: 'Environment', src: 'ado', data: 'envs', req: true },
      { id: 'cluster', kind: 'list', label: 'Cluster', src: 'ado', data: 'kind', of: 'AHV cluster' },
      { id: 'os', kind: 'list', label: 'System', src: 'own', opts: ['Rocky Linux 9', 'Rocky Linux 10', 'Ubuntu 24.04', 'Windows Server 2025'], req: true },
      { id: 'cpu', kind: 'number', label: 'vCPU', min: 1, max: 64, req: true, default: '2' },
      { id: 'mem', kind: 'number', label: 'Memory (GB)', min: 1, max: 1024, req: true, default: '8' },
      { id: 'disk', kind: 'number', label: 'Disk (GB)', min: 20, max: 10000, default: '100' },
      { id: 'subnet', kind: 'list', label: 'Subnet', src: 'ado', data: 'subnets' },
      { id: 'backup', kind: 'yesno', label: 'Backed up every night' },
      { id: 'why', kind: 'long', label: 'Why', req: true },
    ],
  },
  {
    name: 'Service account',
    cat: 'Accounts',
    icon: 'key',
    descr: 'An account for an application or a script, with only the rights it needs.',
    approve: true,
    time: '1 working day',
    fields: [
      { id: 'dir', kind: 'list', label: 'Directory', src: 'own', opts: ['Active Directory', 'FreeIPA', 'Local account on a server'], req: true },
      {
        id: 'name',
        kind: 'text',
        label: 'Name',
        req: true,
        pattern: '^svc-[a-z0-9-]{3,30}$',
        help: 'Starts with svc-, then lower case letters, digits or dashes.',
      },
      { id: 'used', kind: 'list', label: 'Used by', src: 'ado', data: 'comps' },
      {
        id: 'rights',
        kind: 'multi',
        label: 'Rights',
        src: 'own',
        opts: ['Read only', 'Read and write', 'Admin on one server', 'Log on as a service'],
        req: true,
      },
      { id: 'team', kind: 'list', label: 'Team that owns it', src: 'ado', data: 'teams', req: true },
      { id: 'expires', kind: 'date', label: 'Ends on', help: 'Leave it empty when it has no end.' },
      { id: 'why', kind: 'long', label: 'Why', req: true, min: 20 },
    ],
  },
];

// A form field for an input of an API action that no field fills yet.
export function demFieldFromSpec(fields: any, f: any) {
  const base =
    String(f.key.split('.').pop() || 'f')
      .replace(/([a-z])([A-Z])/g, '$1_$2')
      .replace(/[^a-zA-Z0-9]+/g, '_')
      .toLowerCase()
      .replace(/^[^a-z]+/, '')
      .slice(0, 20) || 'f';
  let id = base,
    n = 2;
  while (fields.some((x: any) => x.id === id)) id = base + n++;
  const x = { id, label: String(f.label || f.key).slice(0, 80), help: String(f.desc || '').slice(0, 600), req: !!f.required };
  if (f.type === 'bool') return { ...x, kind: 'yesno' };
  if (f.type === 'number') return { ...x, kind: 'number', min: f.min ?? null, max: f.max ?? null };
  if (f.type === 'enum' && (f.enum || []).length) return { ...x, kind: 'list', src: 'own', opts: f.enum.slice(0, 200).map(String), new: false };
  return { ...x, kind: 'text' };
}

// Make a field of the form for each value of a JSON body, and put {{field}} in its place.
export function demFieldsFromBody(fields: any, body: any) {
  let doc;
  try {
    doc = JSON.parse(body);
  } catch (e) {
    return { error: 'The body must be JSON without placeholders yet, such as one read from a curl command.' };
  }
  const made: { kind: string; id: string; label: string; help: string; req: boolean }[] = [],
    marks: (string | boolean)[][] = [];
  const walk: any = (x: any, key: string) => {
    if (Array.isArray(x)) return x.map((y: any, i): any => walk(y, key));
    if (x && typeof x === 'object') return Object.fromEntries(Object.entries(x).map(([k, y]): any => [k, walk(y, k)]));
    if (made.length >= 30 || x === null) return x;
    const f = demFieldFromSpec(fields.concat(made), {
      key: key || 'value',
      label: String(key || 'Value')
        .replace(/([a-z])([A-Z])/g, '$1 $2')
        .replace(/_/g, ' '),
      type: typeof x === 'number' ? 'number' : typeof x === 'boolean' ? 'bool' : 'text',
    });
    f.label = f.label.charAt(0).toUpperCase() + f.label.slice(1);
    if (typeof x !== 'boolean') (f as any).default = String(x);
    made.push(f);
    marks.push([f.id, typeof x === 'string']);
    return '@@F' + (marks.length - 1) + '@@';
  };
  let text = JSON.stringify(walk(doc, ''), null, 2);
  marks.forEach(([id, str], i) => {
    text = text.replace('"@@F' + i + '@@"', str ? '"{{' + id + '}}"' : '{{' + id + '}}');
  });
  return made.length ? { fields: made, body: text } : { error: 'The body has no value to make a field from.' };
}

// Read a curl command, as Prism Central's API explorer, Postman or a browser give it.
export function curlRead(text: string) {
  const words = [];
  let cur = null,
    q = '';
  const src = text.replace(/\\\r?\n/g, ' ').replace(/\^\r?\n/g, ' ');
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (q) {
      if (ch === q) q = '';
      else if (ch === '\\' && q === '"' && i + 1 < src.length) cur += src[++i];
      else cur += ch;
    } else if (ch === "'" || ch === '"') {
      q = ch;
      cur = cur ?? '';
    } else if (/\s/.test(ch)) {
      if (cur !== null) words.push(cur);
      cur = null;
    } else if (ch === '\\' && i + 1 < src.length) cur = (cur ?? '') + src[++i];
    else cur = (cur ?? '') + ch;
  }
  if (cur !== null) words.push(cur);
  if (words[0] !== 'curl') return { error: 'Paste a command that starts with curl.' };
  let method = '',
    url = '',
    body = '';
  const headers = [],
    dropped = [];
  for (let i = 1; i < words.length; i++) {
    const w = words[i];
    if (w === '-X' || w === '--request') method = (words[++i] || '').toUpperCase();
    else if (w === '-H' || w === '--header') {
      const h = words[++i] || '',
        k = h.split(':')[0].trim(),
        v = h.slice(h.indexOf(':') + 1).trim();
      if (/^(authorization|cookie|content-length|host)$/i.test(k)) dropped.push(k);
      else if (/^(ntnx-request-id|x-request-id|idempotency-key)$/i.test(k)) headers.push({ k, v: '{{demand.uuid}}' });
      else if (!/^(content-type|accept)$/i.test(k) && k) headers.push({ k, v });
    } else if (/^(-d|--data|--data-raw|--data-binary|--json)$/.test(w)) body = words[++i] || '';
    else if (w === '-u' || w === '--user') {
      i++;
      dropped.push('the user name and password');
    } else if (w === '--url') url = words[++i] || '';
    else if (/^https?:\/\//i.test(w)) url = w;
  }
  let u;
  try {
    u = new URL(url);
  } catch (e) {
    return { error: 'No https address in this command.' };
  }
  if (u.protocol !== 'https:') return { error: 'IT Factory calls https addresses only.' };
  try {
    body = body ? JSON.stringify(JSON.parse(body), null, 2) : '';
  } catch (e) {
    /* not JSON: kept as it is, the check on saving says so */
  }
  return { method: method || (body ? 'POST' : 'GET'), base: u.origin, path: (u.pathname || '/') + u.search, headers, body, dropped };
}

export const demBlank = () => ({
  id: '',
  name: 'New form',
  cat: '',
  descr: '',
  icon: 'other',
  fields: [],
  who: { mode: 'all', teams: [] },
  approve: true,
  team: '',
  time: '',
  auto: {},
});

export function demNewField(fields: any, kind: string, data?: string) {
  let n = 1;
  while (fields.some((f: any) => f.id === 'f' + n)) n++;
  const f: FVals = { id: 'f' + n, kind, label: DEM_KIND_NAME[kind], help: '', req: false };
  if (kind === 'list' || kind === 'multi')
    Object.assign(
      f,
      data ? { src: 'ado', data, of: data === 'kind' ? CFG.type.all()[0] || '' : '', opts: [], label: DEM_DATA[data] } : { src: 'own', opts: ['First choice', 'Second choice'], new: false },
    );
  if (kind === 'table')
    Object.assign(f, {
      cols: [
        { id: 'c1', label: 'Name', kind: 'text', opts: [] },
        { id: 'c2', label: 'Quantity', kind: 'number', opts: [] },
      ],
      rows: 10,
    });
  if (kind === 'heading') f.label = 'A new part';
  if (kind === 'help') Object.assign(f, { label: '', help: 'What people need to know here.' });
  return f;
}

// What a field looks like on the designer's canvas: a hint of its control, and its rules.
export function demLook(f: any, all: any) {
  if (f.kind === 'heading' || f.kind === 'help') return '';
  if (f.kind === 'list' || f.kind === 'multi') {
    if (f.src === 'ado')
      return (f.kind === 'multi' ? 'Several of: ' : 'One of: ') + DEM_DATA[f.data] + (f.data === 'kind' ? ' ' + f.of : f.data === 'ahv' && f.of === 'booking' ? ' open to booking' : '');
    return (f.kind === 'multi' ? 'Several of: ' : f.new ? 'Pick one, or type a new one: ' : 'One of: ') + (f.opts || []).slice(0, 6).join(', ') + ((f.opts || []).length > 6 ? '…' : '');
  }
  if (f.kind === 'table') return 'Table: ' + f.cols.map((k: any) => k.label).join(', ') + ' (up to ' + f.rows + ' rows)';
  if (f.kind === 'yesno') return 'Yes / No';
  if (f.kind === 'date') return 'A date';
  if (f.kind === 'number') return f.min != null && f.max != null ? f.min + ' to ' + f.max : 'A number';
  return f.kind === 'long' ? 'Several lines of text' : 'One line of text';
}

export const DEM_OPS = { is: 'is', not: 'is not', set: 'has an answer', unset: 'has no answer' };

export const demWhenText = (f: any, all: any) => {
  if (!f.when) return '';
  const o = all.find((x: any) => x.id === f.when.f);
  if (!o) return '';
  const named =
    o.kind === 'yesno'
      ? [
          { v: 'yes', t: 'Yes' },
          { v: 'no', t: 'No' },
        ]
      : ['list', 'multi'].includes(o.kind)
        ? demOpts(o)
        : [];
  const v = ['set', 'unset'].includes(f.when.op) ? '' : ' ' + (named.find((x: any) => x.v === f.when.v)?.t || f.when.v);
  return 'Shown when ' + (o.label || o.id) + ' ' + (DEM_OPS as any)[f.when.op] + v;
};

export const demNum = (v: any) => (v === '' || v === null || v === undefined || isNaN(+v) ? null : +v);

export class DemandForms extends Base<DemandFormsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: DemandFormsState = {
    d: null,
    sel: null,
    tab: 'fields',
    ptab: 'look',
    over: -1,
    preview: false,
    pans: {},
    del: false,
    busy: false,
    err: '',
    dirty: false,
    curl: {},
    allIn: {},
    calls: null,
  };
  dragging = null;
  ops = {}; // the actions of each API model, read once
  // Automation (1.9b): after approval, call other systems with the answers. See itfactory/automation.py.
  opsOf(mid: any) {
    if (!mid || (this.ops as any)[mid]) return (this.ops as any)[mid] || [];
    (this.ops as any)[mid] = [];
    call('GET', `/api/models/${mid}`).then(
      (m: any) => {
        (this.ops as any)[mid] = m.ops;
        this.setState({});
      },
      () => {},
    );
    return [];
  }
  // 2.0b: a dry run or a test for real of the design on the screen, with the answers of the preview
  componentWillUnmount() {
    clearTimeout((this as any)._tt);
    (this as any)._gone = true;
  }
  async followTest(id: string) {
    clearTimeout((this as any)._tt);
    try {
      const r = await call('GET', `/api/demand-forms/automation/test/${id}`);
      if ((this as any)._gone) return;
      const ended = r.state !== 'running';
      this.setState(ended ? { test: r, tBusy: false, tPass: '' } : { test: r });
      if (!ended) (this as any)._tt = setTimeout(() => this.followTest(id), 1500);
    } catch (e) {
      if (!(this as any)._gone) this.setState({ err: errorText(e), tBusy: false });
    }
  }
  testVals(d: any, au: any) {
    const s = this.state,
      T = s.test,
      busy = !!s.tBusy;
    const go = async (dry: boolean) => {
      if (!dry && !s.tSure) return this.setState({ tSure: true });
      this.setState({ tSure: false, tBusy: true, test: null, err: '' });
      try {
        const r = await call('POST', '/api/demand-forms/automation/test', {
          fields: d.fields,
          auto: au,
          answers: demAnswers(d.fields, s.pans).out,
          name: d.name || '',
          dry,
          sure: !dry,
          ...typedBody(s as any, 't'),
        });
        this.followTest(r.id);
      } catch (e) {
        this.setState({ err: errorText(e), tBusy: false });
        toast(errorText(e));
      }
    };
    const head = !T
      ? 'Starting…'
      : T.state === 'running'
        ? T.dry
          ? 'Dry run running…'
          : 'Running for real…'
        : T.state === 'ok'
          ? T.dry
            ? 'The dry run succeeded: nothing was changed.'
            : 'Every step succeeded.'
          : T.state === 'stopped'
            ? 'The test stopped without an end (IT Factory restarted).'
            : T.dry
              ? 'The dry run found a problem: the steps after it did not run.'
              : 'A step failed: the steps after it did not run.';
    return {
      tVault: s.tSign !== 'typed',
      tTyped: s.tSign === 'typed',
      pickVault: () => this.setState({ tSign: 'vault', tPass: '' }),
      pickTyped: () => this.setState({ tSign: 'typed' }),
      tKind: s.tKind || 'directory',
      onKind: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ tKind: e.target.value }),
      tLogin: s.tLogin || '',
      tLoginPh: typedPh(s.tKind),
      onLogin: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ tLogin: e.target.value }),
      tPass: s.tPass || '',
      onPass: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ tPass: e.target.value }),
      tBusy: busy,
      dryRun: () => go(true),
      realRun: () => go(false),
      realSure: !!s.tSure,
      realLabel: s.tSure ? 'Click again: run for real' : 'Run for real',
      hasTest: busy || !!T,
      tHead: head,
      tColor: !T || T.state === 'running' ? '#2a1210' : T.state === 'ok' ? '#07452f' : '#9b1219',
      tError: T ? T.error || '' : '',
      tSteps: runSteps(T ? T.steps : []).map((x: any) => ({ ...x, color: x.fg, kept: x.keptText, more: !!(x.req || x.answer) })),
    };
  }
  autoVals(d: any) {
    const s = this.state,
      au = d.auto && d.auto.steps ? d.auto : { on: !!(d.auto && d.auto.on), when: 'team', done: false, steps: [] },
      upA = (o: { when: string } | { done: boolean }) => this.up({ auto: { ...au, ...o } } as any),
      upS = (i: any, o: { login: string } | UpSO) => upA({ steps: au.steps.map((x: any, j: number) => (j === i ? { ...x, ...o } : x)) } as any),
      inputs = d.fields.filter((f: any) => DEM_INPUTS.includes(f.kind)),
      accs = S.accounts.filter((a) => !a.approval && a.has.length);
    const parts = {
      subnets: ['cidr', 'network', 'prefix', 'vlan', 'gateway'],
      kind: ['fqdn', 'ip'],
      comps: ['fqdn', 'ip'],
      ahv: ['fqdn', 'ip'],
      servers: ['fqdn', 'ip'],
    };
    const chips = inputs
      .flatMap((f: any) =>
        [{ t: '{{' + f.id + '}}', l: f.label }].concat(
          (f.src === 'ado' && f.kind === 'list' ? (parts as any)[f.data] || [] : []).map((p: any) => ({ t: '{{' + f.id + '.' + p + '}}', l: f.label + ', ' + p })),
          f.kind === 'multi' || f.kind === 'table' ? [{ t: '{{' + f.id + '.json}}', l: f.label + ', as JSON' }] : [],
        ),
      )
      .concat([
        { t: '{{demand.num}}', l: 'the number, DEM-0012' },
        { t: '{{demand.whoName}}', l: 'who asked' },
        { t: '{{demand.needed}}', l: 'needed by' },
        { t: '{{demand.uuid}}', l: 'a new UUID for each call, for NTNX-Request-Id' },
      ])
      .concat(au.steps.flatMap((st: any, i: number) => (st.keep || []).filter((k: any) => k.name).map((k: any) => ({ t: '{{s' + (i + 1) + '.' + k.name + '}}', l: 'kept by step ' + (i + 1) }))));
    const newStep = (n: number) => ({
      name: 'Step ' + n,
      how: 'http',
      base: '',
      auth: 'basic',
      acc: '',
      env: '',
      login: 'full',
      method: 'POST',
      path: '/',
      headers: [],
      body: '',
      ok: '200-299',
      keep: [],
    });
    const opt = (pairs: string[][]) => pairs.map(([v, t]) => ({ v, t }));
    const steps = au.steps.map((st: any, i: number) => {
      const acc = accs.find((a) => a.id === st.acc),
        envs = acc ? acc.has.map((e) => ({ v: e, t: e || 'The same in every environment' })) : [],
        hid = 'au-' + i,
        move = (j: number) => {
          const x = au.steps.slice();
          const [y] = x.splice(i, 1);
          x.splice(j, 0, y);
          upA({ steps: x } as any);
        };
      const v: VVals = {
        hid,
        n: i + 1,
        gl: 'Step ' + (i + 1) + ', ' + (st.name || ''),
        name: st.name,
        onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { name: e.target.value } as any),
        how: st.how,
        hows: opt(
          (st.how === 'awx' ? [['awx', 'An AWX job template: removed in 2.2, choose another kind']] : []).concat([
            ['http', 'A call written by hand, a pasted curl, or a webhook'],
            ['model', 'An action of an API model (Swagger)'],
          ]),
        ),
        onHow: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
          const h = e.target.value;
          upS(
            i,
            h === 'model'
              ? { how: h, auth: st.auth === 'none' ? 'basic' : st.auth, model: st.model || '', op: st.op || '', map: st.map || {} }
              : h === 'awx'
                ? st
                : { how: h, method: st.method || 'POST', path: st.path || '/', headers: st.headers || [], body: st.body || '' },
          );
        },
        base: st.base,
        onBase: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { base: e.target.value } as any),
        basePh: 'https://pc-anna.emeagso2026.local:9440',
        auth: st.auth,
        auths: opt(
          [
            ['basic', 'User name and password'],
            ['bearer', 'A token (Bearer)'],
          ].concat(st.how === 'model' ? [] : [['none', 'No sign-in (a webhook)']]),
        ),
        onAuth: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { auth: e.target.value } as any),
        needAcc: st.auth !== 'none',
        acc: st.acc,
        accOpts: [{ v: '', t: accs.length ? 'Choose an account' : 'No account without approval has a password' }].concat(accs.map((a) => ({ v: a.id, t: accName(a) + (a.desc ? ', ' + a.desc : '') }))),
        onAcc: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
          const a = accs.find((x) => x.id === e.target.value);
          upS(i, { acc: e.target.value, env: a ? a.has[0] : '' } as any);
        },
        accHelp: st.auth === 'bearer' ? 'The token is the password of this account in the vault.' : '',
        hasEnvs: envs.length > 1,
        env: st.env,
        envs,
        onEnv: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { env: e.target.value } as any),
        isBasic: st.auth === 'basic',
        short: st.login === 'short',
        toggleShort: () => upS(i, { login: st.login === 'short' ? 'full' : 'short' }),
        isModel: st.how === 'model',
        isHttp: st.how === 'http',
        isAwx: st.how === 'awx',
        ok: st.ok || '200-299',
        onOk: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { ok: e.target.value } as any),
        keep: (st.keep || []).map((k: any, j: number) => ({
          hid: hid + '-k' + j,
          name: k.name,
          path: k.path,
          onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            upS(i, { keep: st.keep.map((x: any, m: number) => (m === j ? { ...x, name: e.target.value } : x)) } as any),
          onPath: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            upS(i, { keep: st.keep.map((x: any, m: number) => (m === j ? { ...x, path: e.target.value } : x)) } as any),
          del: () => upS(i, { keep: st.keep.filter((x: any, m: number) => m !== j) } as any),
        })),
        addKeep: () => upS(i, { keep: (st.keep || []).concat({ name: '', path: '$.' }) } as any),
        canUp: i > 0,
        canDown: i < au.steps.length - 1,
        moveUp: () => move(i - 1),
        moveDown: () => move(i + 1),
        del: () => upA({ steps: au.steps.filter((x: any, j: number) => j !== i) } as any),
        kindTxt: autoKind(st),
        kindBg: KIND_COLORS[autoKind(st)][0],
        kindFg: KIND_COLORS[autoKind(st)][1],
        dryNow: (
          {
            send: 'In a dry run it is sent: it only reads.',
            skip: 'In a dry run it is not sent.',
            check: 'In a dry run a GET to its address is sent instead.',
          } as any
        )[autoDry(st)],
        dryCan: !(st.how === 'http' && st.method === 'GET'),
        dry: autoDry(st),
        dryOpts: opt(
          [
            ['check', 'Send a GET to its address instead: checks the address, the sign-in, and that it exists'],
            ['skip', 'Send nothing (such as a webhook)'],
          ].concat(st.how === 'http' ? [['send', 'Send it: this call only reads (such as a v3 …/list)']] : []),
        ),
        onDry: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { dry: e.target.value } as any),
      };
      if (st.how === 'http') {
        const pasted = s.curl[i] || '';
        Object.assign(v, {
          method: st.method,
          methods: opt(['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].map((m) => [m, m])),
          onMethod: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { method: e.target.value } as any),
          path: st.path,
          onPath: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { path: e.target.value } as any),
          headers: (st.headers || []).map((h: any, j: number) => ({
            hid: hid + '-h' + j,
            k: h.k,
            v: h.v,
            onK: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
              upS(i, { headers: st.headers.map((x: any, m: number) => (m === j ? { ...x, k: e.target.value } : x)) } as any),
            onV: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
              upS(i, { headers: st.headers.map((x: any, m: number) => (m === j ? { ...x, v: e.target.value } : x)) } as any),
            del: () => upS(i, { headers: st.headers.filter((x: any, m: number) => m !== j) } as any),
          })),
          addHeader: () => upS(i, { headers: (st.headers || []).concat({ k: '', v: '' }) } as any),
          body: st.body,
          onBody: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { body: e.target.value } as any),
          bodyLint: <LintNote key={'bl' + i} call={call} kind="json" text={filled(st.body)} what="The body" />, // 2.3c: the placeholders count as values
          curl: pasted,
          onCurl: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ curl: { ...this.state.curl, [i]: e.target.value } }),
          noCurl: !pasted.trim(),
          curlLint: <LintNote key={'cl' + i} call={call} kind="json" text={(pasted.trim() && !curlRead(pasted).error && curlRead(pasted).body) || ''} what="The body in it" />,
          readCurl: () => {
            const c = curlRead(pasted);
            if (c.error) return toast(c.error);
            upS(i, { method: c.method, base: c.base, path: c.path, headers: c.headers, body: c.body });
            this.setState({ curl: { ...this.state.curl, [i]: '' } });
            toast('Read' + (c.dropped!.length ? '. Not kept: ' + c.dropped!.join(', ') + ' (the sign-in comes from the vault account)' : ''));
          },
          fromBody: () => {
            const r = demFieldsFromBody(d.fields, st.body);
            if (r.error) return toast(r.error);
            this.up({ fields: d.fields.concat(r.fields), auto: { ...au, steps: au.steps.map((x: any, j: number) => (j === i ? { ...x, body: r.body } : x)) } } as any);
            toast(nOf(r.fields!.length, 'field', 'fields') + ' added to the form, at the end');
          },
        });
      }
      if (st.how === 'awx')
        v.awxGone =
          'AWX job template ' +
          (st.tpl || '') +
          ': AWX steps were removed in 2.2 (AWX has had no release since July 2024). This step is kept so you can see it, but the form cannot be saved or published until you change it to another kind, or remove it.';
      if (st.how === 'model') {
        const ops = this.opsOf(st.model),
          op = ops.find((o: any) => o.id === st.op),
          specs = op ? op.fields.filter((f: any) => !f.when) : [],
          mp = st.map || {},
          shownSpecs = s.allIn[i] ? specs : specs.filter((f: any) => f.required || mp[f.id]);
        const setMap = (nm: any) => upS(i, { map: nm } as any);
        Object.assign(v, {
          model: st.model || '',
          models: [{ v: '', t: S.models.length ? 'Choose a model' : 'No API model yet: add one in API forms' }].concat(S.models.map((m) => ({ v: m.id, t: m.name }))),
          onModel: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { model: e.target.value, op: '', map: {} } as any),
          op: st.op || '',
          opOpts: [{ v: '', t: op || !st.model ? 'Choose an action' : ops.length ? 'Choose an action' : 'Reading the model…' }].concat(ops.map((o: any) => ({ v: o.id, t: o.title + ' · ' + o.path }))),
          onOp: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upS(i, { op: e.target.value, map: {} } as any),
          hasOp: !!op,
          inputs: shownSpecs.slice(0, 200).map((f: any, j: number) => {
            const m = mp[f.id] || { m: '', v: '' };
            return {
              hid: hid + '-i' + j,
              label: f.label + (f.required ? ' (needed)' : ''),
              key: f.key + ', ' + f.in + (f.secret ? ', secret' : ''),
              sel: m.m === 'field' ? 'f:' + m.v : m.m,
              opts: [{ v: '', t: f.required ? 'Not filled yet' : 'Not sent' }]
                .concat(inputs.map((x: any) => ({ v: 'f:' + x.id, t: 'Field: ' + x.label })))
                .concat([
                  { v: 'fixed', t: 'A fixed value' },
                  { v: 'text', t: 'A text with placeholders' },
                ])
                .concat(f.secret ? [{ v: 'vault', t: 'The password of the vault account' }] : []),
              onSel: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
                const x = e.target.value,
                  nm = { ...mp };
                if (!x) delete nm[f.id];
                else nm[f.id] = x.startsWith('f:') ? { m: 'field', v: x.slice(2) } : { m: x, v: m.m === x ? m.v : '' };
                setMap(nm);
              },
              hasV: m.m === 'fixed' || m.m === 'text',
              v: m.v,
              onV: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setMap({ ...mp, [f.id]: { ...m, v: e.target.value } }),
              miss: f.required && !mp[f.id],
              bg: f.required && !mp[f.id] ? '#fff4d6' : '#ffffff',
            };
          }),
          moreIn: specs.length > shownSpecs.length ? 'Show all ' + specs.length + ' inputs' : s.allIn[i] && specs.length ? 'Only the needed and filled inputs' : '',
          toggleIn: () => this.setState({ allIn: { ...s.allIn, [i]: !s.allIn[i] } }),
          makeFields: () => {
            const todo = specs.filter((f: any) => f.required && !mp[f.id] && !f.secret);
            if (!todo.length) return toast('Every needed input is filled');
            const made: { kind: string; id: string; label: string; help: string; req: boolean }[] = [],
              nm = { ...mp };
            todo.forEach((f: any) => {
              const x = demFieldFromSpec(d.fields.concat(made), f);
              made.push(x);
              nm[f.id] = { m: 'field', v: x.id };
            });
            this.up({ fields: d.fields.concat(made), auto: { ...au, steps: au.steps.map((x: any, j: number) => (j === i ? { ...x, map: nm } : x)) } } as any);
            toast(nOf(made.length, 'field', 'fields') + ' added to the form, at the end');
          },
        });
      }
      return v;
    });
    return {
      au: {
        on: !!au.on,
        toggleOn: () => upA({ on: !au.on, steps: au.steps.length || au.on ? au.steps : [newStep(1)] } as any),
        teamRuns: au.when !== 'approved',
        selfRuns: au.when === 'approved',
        pickTeam: () => upA({ when: 'team' }),
        pickSelf: () => upA({ when: 'approved' }),
        bdTeam: au.when !== 'approved' ? '2px solid #2a1210' : '1px solid #ecd9d7',
        bdSelf: au.when === 'approved' ? '2px solid #2a1210' : '1px solid #ecd9d7',
        selfHelp: d.approve ? 'Once a manager approves the demand.' : 'Nobody approves this form: as soon as a demand is sent.',
        done: !!au.done,
        toggleDone: () => upA({ done: !au.done }),
        chips,
        steps,
        canAdd: au.steps.length < 5,
        add: () => upA({ steps: au.steps.concat(newStep(au.steps.length + 1)) } as any),
        noAccs: !accs.length,
        warn: (() => {
          const risky = au.steps.map((st: any, i: number) => [i + 1, autoKind(st)]).filter(([, k]: any) => k === 'changes' || k === 'deletes');
          if (au.when !== 'approved' || !risky.length) return '';
          const parts = risky.map(([n, k]: any, j: number) => (j ? 'step ' : 'Step ') + n + ' ' + k);
          return (
            'This form runs by itself as soon as ' +
            (d.approve ? 'a manager approves' : 'a demand is sent') +
            ', and ' +
            (parts.length > 1 ? parts.slice(0, -1).join(', ') + ' and ' + parts[parts.length - 1] : parts[0].toLowerCase()) +
            ' existing things. Test it with a dry run first, or choose The team presses Run.'
          );
        })(),
        ...this.testVals(d, au),
        calls: (s.calls || []).map((c) => ({ ...c, ok: !c.error })),
        hasCalls: !!s.calls,
        preview: async () => {
          try {
            const r = await call('POST', '/api/demand-forms/automation/preview', { fields: d.fields, auto: au, answers: demAnswers(d.fields, s.pans).out });
            this.setState({ calls: r.calls, err: '' });
          } catch (e) {
            this.setState({ err: errorText(e), calls: null });
          }
        },
      },
    };
  }
  edit(d: StateForm) {
    this.setState({
      d: JSON.parse(JSON.stringify(d)),
      sel: null,
      tab: 'fields',
      ptab: 'look',
      over: -1,
      preview: false,
      pans: demStart(d.fields),
      del: false,
      err: '',
      dirty: false,
    });
  }
  up(o: { approve: boolean } | { icon: string }) {
    this.setState({ d: { ...this.state.d, ...o }, dirty: true, err: '' });
  }
  upField(id: string, o: any) {
    this.up({ fields: this.state.d.fields.map((f: any) => (f.id === id ? { ...f, ...o } : f)) } as any);
  }
  insert(i: any, f: any) {
    const fs = this.state.d.fields.slice();
    fs.splice(i, 0, f);
    this.up({ fields: fs } as any);
    this.setState({ sel: f.id, ptab: 'look' });
  }
  dropAt(i: any) {
    const g: any = this.dragging,
      fs = this.state.d.fields;
    this.dragging = null;
    this.setState({ over: -1 });
    if (!g) return;
    if (g.move) {
      const from = fs.findIndex((f: any) => f.id === g.move);
      if (from < 0) return;
      const x = fs.slice();
      const [f] = x.splice(from, 1);
      x.splice(i > from ? i - 1 : i, 0, f);
      this.up({ fields: x } as any);
      this.setState({ sel: f.id });
    } else this.insert(i, demNewField(fs, g.kind, g.data));
  }
  async save(quiet?: boolean) {
    const d = this.state.d,
      body = {
        name: d.name,
        cat: d.cat,
        descr: d.descr,
        icon: d.icon,
        fields: d.fields,
        who: d.who,
        approve: d.approve,
        team: d.team,
        time: d.time,
        auto: d.auto || {},
      };
    this.setState({ busy: true });
    try {
      const r = await call(d.id ? 'PUT' : 'POST', `/api/demand-forms${d.id ? '/' + d.id : ''}`, body);
      if (r.state) set(r.state);
      this.setState({ busy: false, dirty: false, err: '', d: { ...this.state.d, id: d.id || r.id } });
      if (!quiet) toast('Saved: a draft until you publish');
      return d.id || r.id;
    } catch (e) {
      this.setState({ busy: false, err: errorText(e) });
      return null;
    }
  }
  renderVals() {
    const s = this.state,
      D = DEM(),
      adm = D.admin || { forms: [], managers: false };
    if (!s.d) {
      const offers = adm.forms.flatMap((f) => f.offers.map((o) => ({ ...o, form: f })));
      const stOf = (f: StateForm) =>
        !f.published
          ? ['Draft', '#f8f0ef', '#2a1210']
          : !f.on
            ? ['Hidden', '#eeeeee', '#4b4b4b']
            : f.changedSince
              ? ['Published, draft changed', '#fff4d6', '#4a2f00']
              : ['Published', '#dff3e4', '#14532d'];
      const teamName = (id: string) => S.teams.find((t) => t.id === id)?.name || '';
      return {
        tList: true,
        noManager: !adm.managers,
        newForm: () => this.edit(demBlank() as any),
        newSample: () => this.setState({ sample: !this.state.sample }), // 2.3c: New form from a sample
        sampleBox: this.state.sample ? (
          <FormFromSample
            key="sample"
            call={call}
            toast={toast}
            curlRead={curlRead}
            accounts={S.accounts.map((x) => ({ id: x.id, name: accName(x) }))}
            onCancel={() => this.setState({ sample: false })}
            onDone={(f: any) => (this.setState({ sample: false }), this.edit(f))}
          />
        ) : null,
        hasOffers: offers.length > 0,
        noForms: !adm.forms.length,
        offers: offers.map((o) => {
          const fl = o.form.fields.find((x) => x.id === o.f);
          return {
            v: o.v,
            where: 'in ' + (fl ? fl.label : o.f) + ', form ' + o.form.name + ', DEM-' + String(o.num).padStart(4, '0'),
            keep: () => act('POST', `/api/demand-forms/${o.form.id}/offers`, { id: o.id, keep: true }, 'Kept: ' + o.v + ' is now in the list'),
            drop: () => act('POST', `/api/demand-forms/${o.form.id}/offers`, { id: o.id, keep: false }, 'Not kept'),
          };
        }),
        forms: adm.forms.map((f) => {
          const [st, bg, fg] = stOf(f);
          return {
            name: f.name,
            descr: f.descr,
            cat: f.cat || 'Other',
            st,
            stBg: bg,
            stFg: fg,
            n: f.n,
            who: f.who.mode === 'all' ? 'Everyone' : f.who.mode === 'admins' ? 'Admins only' : f.who.teams.map(teamName).filter(Boolean).join(', '),
            team: teamName(f.team) || 'The admins',
            approve: f.approve,
            open: () => this.edit(f),
          };
        }),
        examples: DEM_EX.map((x) => ({
          name: x.name,
          pick: () => {
            let name = x.name,
              i = 2;
            while (adm.forms.some((f) => f.name.toLowerCase() === name.toLowerCase())) name = x.name + ' (' + i++ + ')';
            this.edit({ ...demBlank(), ...JSON.parse(JSON.stringify(x)), name });
          },
        })),
      };
    }
    const d = s.d,
      saved = adm.forms.find((f) => f.id === d.id),
      fs = d.fields;
    const [st, stBg, stFg] =
      !saved || !saved.published
        ? ['Draft', '#f8f0ef', '#2a1210']
        : !saved.on
          ? ['Hidden', '#eeeeee', '#4b4b4b']
          : s.dirty || saved.changedSince
            ? ['Published, draft changed', '#fff4d6', '#4a2f00']
            : ['Published', '#dff3e4', '#14532d'];
    const views = [
      ['fields', 'Fields'],
      ['who', 'RBAC settings'],
      ['appr', 'Approval and team'],
      ['auto', 'Automation'],
    ];
    const out: OutVals2 = {
      tEdit: true,
      title: d.name || 'New form',
      d,
      st,
      stBg,
      stFg,
      err: s.err,
      busy: s.busy,
      curly: '{{field}}',
      back: () => {
        if (s.dirty && !window.confirm('Leave without saving the changes?')) return;
        this.setState({ d: null });
      },
      preview: s.preview,
      previewLabel: s.preview ? 'Back to the design' : 'Preview',
      togglePreview: () => this.setState({ preview: !s.preview, pans: s.preview ? s.pans : demStart(fs) }),
      tabs: views.map(([k, name]) => ({
        name,
        on: s.tab === k && !s.preview,
        bg: s.tab === k && !s.preview ? '#ffffff' : 'transparent',
        fw: s.tab === k && !s.preview ? 600 : 500,
        pick: () => this.setState({ tab: k, preview: false }),
      })),
      save: () => this.save(),
      publish: async () => {
        const id = await this.save(true);
        if (!id) return;
        try {
          const r = await call('POST', `/api/demand-forms/${id}/publish`);
          if (r.state) set(r.state);
          this.setState({ err: '' });
          toast('Published in IT demands');
        } catch (e) {
          this.setState({ err: errorText(e) });
        }
      },
      showPreview: s.preview,
      tFields: !s.preview && s.tab === 'fields',
      tWho: !s.preview && s.tab === 'who',
      tAppr: !s.preview && s.tab === 'appr',
      tAuto: !s.preview && s.tab === 'auto',
    };
    if (s.preview) out.pitems = demFieldVals('df-p-', fs, s.pans, (id: string, v: any) => this.setState({ pans: { ...this.state.pans, [id]: v } }), {});
    if (out.tFields) Object.assign(out, this.fieldVals(d, fs));
    if (out.tAuto) Object.assign(out, this.autoVals(d));
    if (out.tWho) {
      const m = d.who.mode;
      Object.assign(out, {
        whoModes: [
          ['all', 'Everyone'],
          ['teams', 'Some teams'],
          ['admins', 'Admins only'],
        ].map(([k, name]) => ({
          name,
          on: m === k,
          bd: m === k ? '2px solid #2a1210' : '1px solid #ecd9d7',
          pick: () => this.up({ who: { ...d.who, mode: k } } as any),
        })),
        whoTeamsOn: m === 'teams',
        noTeams: !S.teams.length,
        whoTeams: S.teams.map((t) => {
          const on = d.who.teams.includes(t.id);
          return {
            id: 'df-wt-' + t.id,
            name: t.name,
            on,
            toggle: () => this.up({ who: { ...d.who, teams: on ? d.who.teams.filter((x: any) => x !== t.id) : d.who.teams.concat(t.id) } } as any),
          };
        }),
        whoHelp:
          m === 'all'
            ? 'Everyone who signs in to IT Factory sees this form in IT demands.'
            : m === 'teams'
              ? 'Only the members of the teams ticked see it. Admins always do.'
              : 'Only the admins see it, for their own demands.',
      });
    }
    if (out.tAppr)
      Object.assign(out, {
        toggleApprove: () => this.up({ approve: !d.approve }),
        noManager: !adm.managers && d.approve,
        teamOpts: [{ v: '', t: 'The admins' }].concat(S.teams.map((t) => ({ v: t.id, t: t.name }))),
        onTeam: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.up({ team: e.target.value } as any),
        catOpts: uniq(
          adm.forms
            .map((f) => f.cat)
            .filter(Boolean)
            .concat(['Network', 'Compute', 'Storage', 'Accounts', 'Security']),
        ).sort(),
        onCat: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.up({ cat: e.target.value } as any),
        onTime: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.up({ time: e.target.value } as any),
        stHelp: !saved
          ? 'Not saved yet.'
          : !saved.published
            ? 'A draft: nobody sees it in IT demands.'
            : saved.on
              ? 'Published: people see it in IT demands' + (saved.n ? ', and sent ' + nOf(saved.n, 'demand', 'demands') : '') + '.'
              : 'Hidden: published before, but nobody sees it now. Publish to show it again.',
        canHide: !!saved && saved.on,
        hide: () => act('POST', `/api/demand-forms/${d.id}/unpublish`, undefined, 'Hidden from IT demands'),
        delLabel: s.del ? 'Click again to delete the form' : 'Delete the form',
        del: async () => {
          if (!d.id) return this.setState({ d: null });
          if (!s.del) return this.setState({ del: true });
          if (await act('DELETE', `/api/demand-forms/${d.id}`, undefined, 'Form deleted. Its demands keep their answers.')) this.setState({ d: null });
        },
      });
    return out;
  }
  fieldVals(d: any, fs: any) {
    const s = this.state,
      dragEnd = () => {
        this.dragging = null;
        this.setState({ over: -1 });
      };
    const start = (g: any) => (e: any) => {
      this.dragging = g as any;
      try {
        e.dataTransfer.setData('text/plain', g.move || g.kind);
        e.dataTransfer.effectAllowed = g.move ? 'move' : 'copy';
      } catch (x) {
        /* some browsers refuse: the drag still works */
      }
    };
    const over = (i: any) => (e: { preventDefault(): void; stopPropagation(): void }) => {
      if (!this.dragging) return;
      e.preventDefault();
      if (this.state.over !== i) this.setState({ over: i });
    };
    const drop = (i: any) => (e: { preventDefault(): void; stopPropagation(): void }) => {
      e.preventDefault();
      e.stopPropagation();
      this.dropAt(i);
    };
    const move = (i: any, j: number) => {
      const x = fs.slice();
      [x[i], x[j]] = [x[j], x[i]];
      this.up({ fields: x } as any);
    };
    const out: OutVals = {
      dragEnd,
      icons: Object.entries(DEM_ICONS).map(([k, name]) => ({
        ...demIcon(k),
        name,
        on: d.icon === k,
        bd: d.icon === k ? '2px solid #2a1210' : '1px solid #ecd9d7',
        bg: d.icon === k ? '#f8f0ef' : '#ffffff',
        pick: () => this.up({ icon: k }),
      })),
      onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.up({ name: e.target.value } as any),
      onDescr: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.up({ descr: e.target.value } as any),
      palette: DEM_KINDS.map(([k, name, glyph]) => ({
        name,
        glyph,
        aria: 'Add ' + name.toLowerCase(),
        dragStart: start({ kind: k }),
        add: () => this.insert(fs.length, demNewField(fs, k)),
      })),
      adoPalette: Object.entries(DEM_DATA).map(([k, name]) => ({
        name,
        aria: 'Add a list of ' + (name as any).toLowerCase(),
        dragStart: start({ kind: 'list', data: k }),
        add: () => this.insert(fs.length, demNewField(fs, 'list', k)),
      })),
      canvas: fs.map((f: any, i: number) => ({
        zone: s.over === i,
        on: s.sel === f.id,
        bd: s.sel === f.id ? '2px solid #2a1210' : '1px solid #ecd9d7',
        title: f.kind === 'help' ? f.help : f.label || '(no label)',
        fw: f.kind === 'heading' ? 700 : f.kind === 'help' ? 400 : 600,
        fs: f.kind === 'heading' ? '19px' : '16px',
        req: !!f.req,
        ado: f.src === 'ado',
        look: demLook(f, fs),
        note: demWhenText(f, fs),
        dragStart: start({ move: f.id } as any),
        over: over(i),
        drop: drop(i),
        pick: () => this.setState({ sel: f.id }),
        first: i === 0,
        last: i === fs.length - 1,
        up: () => move(i, i - 1),
        down: () => move(i, i + 1),
        remove: () => {
          this.up({ fields: fs.filter((x: any) => x.id !== f.id).map((x: any) => (x.when && x.when.f === f.id ? { ...x, when: null } : x)) } as any);
          if (s.sel === f.id) this.setState({ sel: null });
        },
        upAria: 'Move ' + (f.label || 'the help text') + ' up',
        downAria: 'Move ' + (f.label || 'the help text') + ' down',
        removeAria: 'Remove ' + (f.label || 'the help text'),
      })),
      zoneEnd: s.over === fs.length && fs.length > 0,
      emptyCanvas: !fs.length,
      overEnd: over(fs.length),
      dropEnd: drop(fs.length),
    };
    const f = fs.find((x: any) => x.id === s.sel);
    out.noSel = !f;
    out.p = { on: !!f };
    if (!f) return out;
    const set = (o: { new: boolean } | { of: string } | { rows: number } | { req: boolean } | { min: number | null } | { max: number | null }) => this.upField(f.id, o),
      input = DEM_INPUTS.includes(f.kind),
      choice = f.kind === 'list' || f.kind === 'multi';
    out.ptabs = [
      ['look', 'Look'],
      ['values', 'Values'],
      ['rules', 'Rules'],
    ].map(([k, name]) => ({
      name,
      on: s.ptab === k,
      bg: s.ptab === k ? '#f8f0ef' : 'transparent',
      fw: s.ptab === k ? 600 : 500,
      pick: () => this.setState({ ptab: k }),
    }));
    out.pLook = s.ptab === 'look';
    out.pValues = s.ptab === 'values';
    out.pRules = s.ptab === 'rules';
    const above = fs.slice(0, fs.indexOf(f)).filter((x: any) => DEM_INPUTS.includes(x.kind) && x.kind !== 'table'),
      w = f.when,
      wf = w && above.find((x: any) => x.id === w.f);
    const wVals = wf
      ? wf.kind === 'yesno'
        ? [
            { v: 'yes', t: 'Yes' },
            { v: 'no', t: 'No' },
          ]
        : ['list', 'multi'].includes(wf.kind)
          ? demOpts(wf)
          : null
      : null;
    Object.assign(out.p, {
      id: f.id,
      title: f.kind === 'help' ? 'Help text' : f.label || '(no label)',
      kindName: DEM_KIND_NAME[f.kind] + (f.src === 'ado' ? ', from IT Factory' : ''),
      hasLabel: f.kind !== 'help',
      labelName: f.kind === 'heading' ? 'Heading' : 'Label',
      label: f.label,
      onLabel: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ label: e.target.value } as any),
      helpName: f.kind === 'help' ? 'Text' : 'Help under the field',
      help: f.help || '',
      onHelp: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ help: e.target.value } as any),
      isChoice: choice,
      isList: f.kind === 'list',
      own: choice && f.src !== 'ado',
      adoOn: choice && f.src === 'ado',
      pickOwn: () => set({ src: 'own', opts: f.opts && f.opts.length ? f.opts : ['First choice', 'Second choice'] } as any),
      pickAdo: () => set({ src: 'ado', data: f.data || 'envs', of: f.of || '', new: false } as any),
      optsText: (f.opts || []).join('\n'),
      onOpts: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ opts: e.target.value.split('\n').map((x: any) => x.slice(0, 80)) } as any),
      newOn: !!f.new,
      toggleNew: () => set({ new: !f.new }),
      data: f.data || 'envs',
      dataOpts: Object.entries(DEM_DATA).map(([v, t]) => ({ v, t })),
      onData: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ data: e.target.value, of: e.target.value === 'kind' ? CFG.type.all()[0] || '' : '' } as any),
      isKind: f.data === 'kind',
      types: CFG.type.all(),
      of: f.of || '',
      onOf: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ of: e.target.value }),
      isAhv: f.data === 'ahv',
      booking: f.of === 'booking',
      toggleBooking: () => set({ of: f.of === 'booking' ? '' : 'booking' }),
      count: choice && f.src === 'ado' ? nOf(demChoices(f.data, f.of).length, 'choice for you', 'choices for you') : '',
      isTable: f.kind === 'table',
      rows: String(f.rows || 10),
      onRows: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ rows: Math.max(1, Math.min(50, +e.target.value.replace(/\D/g, '') || 1)) }),
      colsFull: (f.cols || []).length >= 8,
      addCol: () => {
        let n = 1;
        while (f.cols.some((k: any) => k.id === 'c' + n)) n++;
        set({ cols: f.cols.concat({ id: 'c' + n, label: 'Column ' + n, kind: 'text', opts: [] }) } as any);
      },
      cols: (f.cols || []).map((k: any, i: number) => {
        const setK = (o: { min: number | null } | { max: number | null }) => set({ cols: f.cols.map((y: any, j: number) => (j === i ? { ...y, ...o } : y)) } as any);
        return {
          label: k.label,
          onLabel: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setK({ label: e.target.value } as any),
          kind: k.kind,
          onKind: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setK({ kind: e.target.value, opts: e.target.value === 'list' ? (k.opts.length ? k.opts : ['A', 'B']) : [] } as any),
          isList: k.kind === 'list',
          isNum: k.kind === 'number',
          opts: (
            <Values
              id={'df-ko-' + k.id}
              one={'Choice of ' + (k.label || 'this column')}
              many={'Choices of ' + (k.label || 'this column')}
              add="Add a choice"
              list={k.opts}
              onList={(l: any) => setK({ opts: l } as any)}
              cut={COMMAS}
              clean={(x: any) => x.slice(0, 80)}
              most={60}
              width={130}
              small
              plain
            />
          ),
          min: k.min ?? '',
          max: k.max ?? '',
          onMin: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setK({ min: demNum(e.target.value) }),
          onMax: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setK({ max: demNum(e.target.value) }),
          remove: () => (f.cols.length > 1 ? set({ cols: f.cols.filter((_: any, j: number) => j !== i) } as any) : toast('Keep at least one column')),
          labelAria: 'Name of column ' + (i + 1),
          kindAria: 'Kind of column ' + (i + 1),
          optsAria: 'Choices of column ' + (i + 1),
          minAria: 'Minimum of column ' + (i + 1),
          maxAria: 'Maximum of column ' + (i + 1),
          removeAria: 'Remove column ' + (i + 1),
        };
      }),
      hasDefault: ['text', 'long', 'number', 'date'].includes(f.kind) || (f.kind === 'list' && f.src !== 'ado'),
      def: f.default || '',
      onDef: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ default: e.target.value } as any),
      noValues: !choice && f.kind !== 'table' && !['text', 'long', 'number', 'date'].includes(f.kind),
      isInput: input,
      req: !!f.req,
      toggleReq: () => set({ req: !f.req }),
      hasRange: ['number', 'text', 'long'].includes(f.kind),
      minName: f.kind === 'number' ? 'Smallest' : 'Fewest characters',
      maxName: f.kind === 'number' ? 'Largest' : 'Most characters',
      min: f.min ?? '',
      max: f.max ?? '',
      onMin: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ min: demNum(e.target.value) }),
      onMax: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ max: demNum(e.target.value) }),
      isText: f.kind === 'text',
      pattern: f.pattern || '',
      onPattern: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ pattern: e.target.value } as any),
      whenF: w ? w.f : '',
      whenFields: [{ v: '', t: above.length ? 'Always shown' : 'Always shown (no field above to depend on)' }].concat(above.map((x: any) => ({ v: x.id, t: x.label || x.id }))),
      onWhenF: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ when: e.target.value ? { f: e.target.value, op: 'is', v: '' } : null } as any),
      hasWhen: !!wf,
      whenOp: w ? w.op : 'is',
      onWhenOp: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ when: { ...w, op: e.target.value } } as any),
      whenNeedsV: !!w && ['is', 'not'].includes(w.op),
      whenPick: !!wVals,
      whenType: !wVals,
      whenVals: [{ v: '', t: 'Choose…' }].concat(wVals || []),
      whenV: w ? w.v : '',
      onWhenV: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set({ when: { ...w, v: e.target.value } } as any),
    });
    return out;
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<DemandForms['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="DemandForms" banner v={v as any}>
      <div className="grow border-box col gap-24" style={{ padding: '36px' }}>
        {v.tList ? (
          <>
            <div className="row wrap top gap-16">
              <div style={{ flex: '1 1 380px' }}>
                <h1 className="h1">IT demand forms</h1>
                <p className="muted" style={{ margin: '6px 0 0' }}>
                  Design the forms people fill in IT demands: the fields, who can ask, whether a manager approves first, and which team answers.
                </p>
              </div>
              <div className="row wrap gap-10">
                <button type="button" onClick={v.newForm} className="btn dark" style={{ textDecoration: 'none' }}>
                  <Icon name="plus" size={18} />
                  New form
                </button>
                <button
                  type="button"
                  onClick={v.newSample}
                  className="inline-row middle centered gap-8 w-600 border-box ink"
                  style={{
                    minHeight: '46px',
                    padding: '0 20px',
                    borderRadius: '12px',
                    textDecoration: 'none',
                    background: '#ffffff',
                    border: '1px solid #9c8783',
                  }}
                >
                  <Icon name="checklist" size={18} />
                  New form from a sample
                </button>
              </div>
            </div>{' '}
            {v.sampleBox}{' '}
            {v.noManager ? (
              <p role="status" className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                {"Nobody has the Manager right yet, so no form can ask for a manager's approval. Give it to a group in "}
                <a href="#Groups" style={{ color: '#4a2f00' }}>
                  Groups and rights
                </a>
                .
              </p>
            ) : null}
            {v.hasOffers ? (
              <section aria-labelledby="df-off" className="col gap-10" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
                <h2 id="df-off" className="m-0 w-650" style={{ fontSize: '19px' }}>
                  New choices people typed
                </h2>
                <p className="m-0 muted">Keep one to add it to the list of its form, for everyone.</p>
                <ul className="m-0 col gap-8" style={{ padding: '0', listStyle: 'none' }}>
                  {v.offers?.map((x, i) => (
                    <li key={i} className="row wrap middle" style={{ gap: '8px 16px', padding: '10px 14px', borderRadius: '12px', background: '#f8f0ef' }}>
                      <span style={{ flex: '1 1 300px' }}>
                        <strong>{x?.v}</strong> <span className="muted">{x?.where}</span>
                      </span>
                      <button
                        type="button"
                        onClick={x?.keep}
                        className="inline-row middle centered gap-8 w-600 border-box"
                        style={{
                          minHeight: '40px',
                          padding: '0 14px',
                          borderRadius: '12px',
                          textDecoration: 'none',
                          border: '0',
                          background: '#2a1210',
                          color: '#ffffff',
                        }}
                      >
                        Keep it
                      </button>
                      <button
                        type="button"
                        onClick={x?.drop}
                        className="inline-row middle centered gap-8 w-600 border-box ink"
                        style={{
                          minHeight: '40px',
                          padding: '0 14px',
                          borderRadius: '12px',
                          textDecoration: 'none',
                          border: '1px solid #ecd9d7',
                          background: '#ffffff',
                        }}
                      >
                        Not in the list
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '860px', borderCollapse: 'collapse' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th">
                      Form
                    </th>
                    <th scope="col" className="th">
                      Category
                    </th>
                    <th scope="col" className="th">
                      State
                    </th>
                    <th scope="col" className="th">
                      Who can ask
                    </th>
                    <th scope="col" className="th">
                      Answered by
                    </th>
                    <th scope="col" className="th">
                      Demands
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.forms?.map((x, i) => (
                    <tr key={i}>
                      <td className="td v-top">
                        <button type="button" onClick={x?.open} className="ink w-600 left" style={{ padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}>
                          {x?.name}
                        </button>
                        <span className="block fs-14 muted">{x?.descr}</span>
                      </td>
                      <td className="td v-top">{x?.cat}</td>
                      <td className="td v-top">
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            minHeight: '28px',
                            padding: '0 10px',
                            borderRadius: '999px',
                            fontSize: '14px',
                            fontWeight: '600',
                            whiteSpace: 'nowrap',
                            background: x?.stBg,
                            color: x?.stFg,
                          }}
                        >
                          {x?.st}
                        </span>
                      </td>
                      <td className="td v-top">{x?.who}</td>
                      <td className="td v-top">
                        {x?.team}
                        {x?.approve ? <span className="block fs-14 muted">after a manager</span> : null}
                      </td>
                      <td className="td v-top">{x?.n}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {v.noForms ? <p className="m-0 muted">No form yet. Start from an example below, or with an empty form.</p> : null}
            <section aria-labelledby="df-ex" className="col gap-10">
              <h2 id="df-ex" className="m-0 w-650" style={{ fontSize: '19px' }}>
                Start from an example
              </h2>
              <p className="m-0 muted">Each opens as a draft that you change before publishing.</p>
              <div className="row wrap gap-8">
                {v.examples?.map((x, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={x?.pick}
                    className="inline-row middle centered gap-8 w-600 border-box ink"
                    style={{
                      minHeight: '40px',
                      padding: '0 14px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      border: '1px solid #ecd9d7',
                      background: '#ffffff',
                    }}
                  >
                    {x?.name}
                  </button>
                ))}
              </div>
            </section>
          </>
        ) : null}
        {v.tEdit ? (
          <>
            <div className="row wrap top gap-16">
              <div style={{ flex: '1 1 380px' }}>
                <button type="button" onClick={v.back} className="muted fs-14" style={{ padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}>
                  IT demand forms
                </button>
                <h1 className="w-700" style={{ margin: '2px 0 0', fontSize: '30px', lineHeight: '1.15', letterSpacing: '-0.02em' }}>
                  {v.title}
                </h1>
              </div>
              <div className="row wrap middle gap-8">
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    minHeight: '28px',
                    padding: '0 10px',
                    borderRadius: '999px',
                    fontSize: '14px',
                    fontWeight: '600',
                    whiteSpace: 'nowrap',
                    background: v.stBg,
                    color: v.stFg,
                  }}
                >
                  {v.st}
                </span>
                <button type="button" onClick={v.togglePreview} aria-pressed={v.preview} className="btn" style={{ textDecoration: 'none' }}>
                  {v.previewLabel}
                </button>
                <button type="button" onClick={v.save} disabled={v.busy} className="btn" style={{ textDecoration: 'none' }}>
                  Save
                </button>
                <button type="button" onClick={v.publish} disabled={v.busy} className="btn dark" style={{ textDecoration: 'none' }}>
                  Publish in IT demands
                </button>
              </div>
            </div>
            {v.err ? (
              <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a1712' }}>
                {v.err}
              </p>
            ) : null}
            <div role="group" aria-label="Part of the form" className="inline-row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#f8f0ef', alignSelf: 'flex-start' }}>
              {v.tabs?.map((tb, i) => (
                <button
                  key={i}
                  type="button"
                  aria-pressed={tb?.on}
                  onClick={tb?.pick}
                  style={{
                    minHeight: '40px',
                    padding: '0 16px',
                    border: '0',
                    borderRadius: '10px',
                    background: tb?.bg,
                    color: '#2a1210',
                    font: 'inherit',
                    fontWeight: tb?.fw,
                  }}
                >
                  {tb?.name}
                </button>
              ))}
            </div>
            {v.showPreview ? (
              <section
                aria-label="Preview"
                className="col gap-20"
                style={{ maxWidth: '820px', padding: '24px', border: '2px dashed #a0827f', borderRadius: '16px', background: '#ffffff', color: '#101a3a' }}
              >
                <p className="m-0" style={{ padding: '10px 14px', borderRadius: '12px', background: '#e3e9ff' }}>
                  Preview: this is what people see in IT demands. Nothing is sent from here.
                </p>
                <div>
                  <h2 className="m-0 w-700" style={{ fontSize: '28px' }}>
                    {v.d?.name}
                  </h2>
                  <p style={{ margin: '6px 0 0', color: '#55607f' }}>{v.d?.descr}</p>
                </div>
                {v.pitems?.map((f: any, i: number) => (
                  <Fragment key={i}>
                    {f?.isHeading ? (
                      <h2 className="w-650" style={{ margin: '12px 0 0', fontSize: '20px', lineHeight: '1.3' }}>
                        {f?.label}
                      </h2>
                    ) : null}
                    {f?.isHelp ? (
                      <p className="m-0 pre-line" style={{ padding: '12px 16px', borderRadius: '12px', background: '#eef1f8' }}>
                        {f?.help}
                      </p>
                    ) : null}
                    {f?.isPlain ? (
                      <div className="col gap-6">
                        <label htmlFor={f?.domId} className="w-500">
                          {f?.label}
                          {f?.optional ? (
                            <span className="w-400" style={{ color: '#55607f' }}>
                              {' (optional)'}
                            </span>
                          ) : null}
                          {f?.ado ? (
                            <span
                              title="The choices come from IT Factory"
                              className="w-600"
                              style={{
                                marginLeft: '8px',
                                padding: '1px 8px',
                                borderRadius: '999px',
                                background: '#e3e9ff',
                                color: '#101a3a',
                                fontSize: '13px',
                              }}
                            >
                              from IT Factory
                            </span>
                          ) : null}
                        </label>
                        {f?.isText ? (
                          <input
                            id={f?.domId}
                            type="text"
                            value={f?.value}
                            onChange={f?.onValue}
                            maxLength={f?.maxLen}
                            aria-describedby={f?.desc}
                            aria-invalid={f?.bad}
                            aria-required={f?.req}
                            className="border-box same-font"
                            style={{
                              width: '100%',
                              minHeight: '46px',
                              padding: '0 14px',
                              color: '#101a3a',
                              background: '#ffffff',
                              border: '1px solid #8a94b3',
                              borderRadius: '12px',
                            }}
                          />
                        ) : null}
                        {f?.isNumber ? (
                          <input
                            id={f?.domId}
                            type="text"
                            inputMode="decimal"
                            value={f?.value}
                            onChange={f?.onValue}
                            aria-describedby={f?.desc}
                            aria-invalid={f?.bad}
                            aria-required={f?.req}
                            className="border-box same-font"
                            style={{
                              width: '100%',
                              minHeight: '46px',
                              padding: '0 14px',
                              color: '#101a3a',
                              background: '#ffffff',
                              border: '1px solid #8a94b3',
                              borderRadius: '12px',
                              maxWidth: '240px',
                            }}
                          />
                        ) : null}
                        {f?.isDate ? (
                          <input
                            id={f?.domId}
                            type="date"
                            value={f?.value}
                            onChange={f?.onValue}
                            aria-describedby={f?.desc}
                            aria-invalid={f?.bad}
                            aria-required={f?.req}
                            className="border-box same-font"
                            style={{
                              width: '100%',
                              minHeight: '46px',
                              padding: '0 14px',
                              color: '#101a3a',
                              background: '#ffffff',
                              border: '1px solid #8a94b3',
                              borderRadius: '12px',
                              maxWidth: '240px',
                            }}
                          />
                        ) : null}
                        {f?.isLong ? (
                          <textarea
                            id={f?.domId}
                            rows={'4' as any}
                            value={f?.value}
                            onChange={f?.onValue}
                            maxLength={f?.maxLen}
                            aria-describedby={f?.desc}
                            aria-invalid={f?.bad}
                            aria-required={f?.req}
                            className="border-box same-font"
                            style={{
                              width: '100%',
                              minHeight: '46px',
                              color: '#101a3a',
                              background: '#ffffff',
                              border: '1px solid #8a94b3',
                              borderRadius: '12px',
                              padding: '10px 14px',
                              lineHeight: '1.5',
                              resize: 'vertical',
                            }}
                          />
                        ) : null}
                        {f?.isSelect ? (
                          <select
                            id={f?.domId}
                            value={f?.value}
                            onChange={f?.onValue}
                            aria-describedby={f?.desc}
                            aria-invalid={f?.bad}
                            aria-required={f?.req}
                            className="border-box same-font"
                            style={{
                              width: '100%',
                              minHeight: '46px',
                              padding: '0 14px',
                              color: '#101a3a',
                              background: '#ffffff',
                              border: '1px solid #8a94b3',
                              borderRadius: '12px',
                            }}
                          >
                            {f?.opts?.map((o: any, i: number) => (
                              <option key={i} value={o?.v}>
                                {o?.t}
                              </option>
                            ))}
                          </select>
                        ) : null}
                        {f?.isCombo ? (
                          <>
                            <input
                              id={f?.domId}
                              type="text"
                              list={f?.listId}
                              value={f?.value}
                              onChange={f?.onValue}
                              maxLength={'80' as any}
                              placeholder="Pick one, or type a new one"
                              aria-describedby={f?.desc}
                              aria-invalid={f?.bad}
                              aria-required={f?.req}
                              className="border-box same-font"
                              style={{
                                width: '100%',
                                minHeight: '46px',
                                padding: '0 14px',
                                color: '#101a3a',
                                background: '#ffffff',
                                border: '1px solid #8a94b3',
                                borderRadius: '12px',
                              }}
                            />
                            <datalist id={f?.listId}>
                              {f?.opts?.map((o: any, i: number) => (
                                <option key={i} value={o?.t} />
                              ))}
                            </datalist>
                          </>
                        ) : null}
                        {f?.help ? (
                          <span id={f?.helpId} className="fs-14 pre-line" style={{ color: '#55607f' }}>
                            {f?.help}
                          </span>
                        ) : null}
                        {f?.err ? (
                          <p id={f?.errId} role="alert" className="m-0 fs-14 bad-user">
                            {f?.err}
                          </p>
                        ) : null}
                      </div>
                    ) : null}
                    {f?.isGroup ? (
                      <fieldset aria-describedby={f?.desc} aria-invalid={f?.bad} aria-required={f?.req} className="group min-0 col gap-6">
                        <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                          {f?.label}
                          {f?.optional ? (
                            <span className="w-400" style={{ color: '#55607f' }}>
                              {' (optional)'}
                            </span>
                          ) : null}
                          {f?.ado ? (
                            <span
                              title="The choices come from IT Factory"
                              className="w-600"
                              style={{
                                marginLeft: '8px',
                                padding: '1px 8px',
                                borderRadius: '999px',
                                background: '#e3e9ff',
                                color: '#101a3a',
                                fontSize: '13px',
                              }}
                            >
                              from IT Factory
                            </span>
                          ) : null}
                        </legend>
                        {f?.isMulti ? (
                          <>
                            <div className="row wrap gap-8">
                              {f?.checks?.map((k: any, i: number) => (
                                <label key={i} htmlFor={k?.id} className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#eef1f8' }}>
                                  <input id={k?.id} type="checkbox" checked={k?.on} onChange={k?.toggle} className="m-0" style={{ width: '20px', height: '20px', accentColor: '#2346e8' }} />
                                  {k?.t}
                                </label>
                              ))}
                            </div>
                            {f?.noChoice ? <span style={{ color: '#55607f' }}>{f?.noChoice}</span> : null}
                          </>
                        ) : null}
                        {f?.isYesno ? (
                          <div className="row wrap gap-8">
                            <label htmlFor={`${f?.domId ?? ''}-y`} className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#eef1f8' }}>
                              <input
                                id={`${f?.domId ?? ''}-y`}
                                type="radio"
                                name={f?.domId}
                                checked={f?.yes}
                                onChange={f?.pickYes}
                                className="m-0"
                                style={{ width: '20px', height: '20px', accentColor: '#2346e8' }}
                              />
                              Yes
                            </label>
                            <label htmlFor={`${f?.domId ?? ''}-n`} className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#eef1f8' }}>
                              <input
                                id={`${f?.domId ?? ''}-n`}
                                type="radio"
                                name={f?.domId}
                                checked={f?.no}
                                onChange={f?.pickNo}
                                className="m-0"
                                style={{ width: '20px', height: '20px', accentColor: '#2346e8' }}
                              />
                              No
                            </label>
                          </div>
                        ) : null}
                        {f?.isTable ? (
                          <>
                            <div className="scroll-x">
                              <table className="left" style={{ width: '100%', minWidth: '520px', borderCollapse: 'collapse' }}>
                                <thead>
                                  <tr>
                                    {f?.cols?.map((h: any, i: number) => (
                                      <th key={i} scope="col" className="fs-14 w-500" style={{ padding: '6px', color: '#55607f', borderBottom: '1px solid #dce1ee' }}>
                                        {h?.t}
                                      </th>
                                    ))}
                                    <th scope="col" style={{ padding: '6px', borderBottom: '1px solid #dce1ee' }}>
                                      <span className="off">Remove</span>
                                    </th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {f?.rows?.map((r: any, i: number) => (
                                    <tr key={i}>
                                      {r?.cells?.map((x: any, i: number) => (
                                        <td key={i} style={{ padding: '6px', borderBottom: '1px solid #dce1ee' }}>
                                          {x?.isList ? (
                                            <select
                                              aria-label={x?.aria}
                                              value={x?.value}
                                              onChange={x?.onValue}
                                              className="border-box same-font"
                                              style={{
                                                width: '100%',
                                                padding: '0 14px',
                                                color: '#101a3a',
                                                background: '#ffffff',
                                                border: '1px solid #8a94b3',
                                                borderRadius: '12px',
                                                minHeight: '40px',
                                              }}
                                            >
                                              {x?.opts?.map((o: any, i: number) => (
                                                <option key={i} value={o?.v}>
                                                  {o?.t}
                                                </option>
                                              ))}
                                            </select>
                                          ) : null}
                                          {x?.isInput ? (
                                            <input
                                              type="text"
                                              inputMode={x?.mode}
                                              aria-label={x?.aria}
                                              value={x?.value}
                                              onChange={x?.onValue}
                                              maxLength={'200' as any}
                                              className="border-box same-font"
                                              style={{
                                                width: '100%',
                                                padding: '0 14px',
                                                color: '#101a3a',
                                                background: '#ffffff',
                                                border: '1px solid #8a94b3',
                                                borderRadius: '12px',
                                                minHeight: '40px',
                                              }}
                                            />
                                          ) : null}
                                        </td>
                                      ))}
                                      <td style={{ padding: '6px', borderBottom: '1px solid #dce1ee', width: '44px' }}>
                                        <button
                                          type="button"
                                          onClick={r?.remove}
                                          aria-label={r?.aria}
                                          style={{
                                            width: '40px',
                                            height: '40px',
                                            padding: '0',
                                            border: '0',
                                            borderRadius: '10px',
                                            background: 'transparent',
                                            color: '#55607f',
                                          }}
                                        >
                                          <Icon name="close" size={18} />
                                        </button>
                                      </td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                            <div>
                              <button
                                type="button"
                                onClick={f?.addRow}
                                disabled={f?.full}
                                className="inline-row middle centered gap-8 w-600 border-box"
                                style={{
                                  minHeight: '40px',
                                  padding: '0 14px',
                                  borderRadius: '12px',
                                  textDecoration: 'none',
                                  border: '1px solid #dce1ee',
                                  background: '#ffffff',
                                  color: '#101a3a',
                                }}
                              >
                                <Icon name="plus" size={18} />
                                Add a row
                              </button>{' '}
                              <span className="fs-14" style={{ color: '#55607f' }}>
                                {f?.rowsLeft}
                              </span>
                            </div>
                          </>
                        ) : null}
                        {f?.help ? (
                          <span id={f?.helpId} className="fs-14 pre-line" style={{ color: '#55607f' }}>
                            {f?.help}
                          </span>
                        ) : null}
                        {f?.err ? (
                          <p id={f?.errId} role="alert" className="m-0 fs-14 bad-user">
                            {f?.err}
                          </p>
                        ) : null}
                      </fieldset>
                    ) : null}
                  </Fragment>
                ))}
              </section>
            ) : null}
            {v.tFields ? (
              <div className="col gap-20">
                <div className="row wrap gap-16">
                  <div className="col gap-6" style={{ flex: '1 1 280px' }}>
                    <label htmlFor="df-name" className="w-500">
                      Name of the form
                    </label>
                    <input id="df-name" type="text" value={v.d?.name} onChange={v.onName} maxLength={'80' as any} className="field" />
                  </div>
                  <div className="col gap-6" style={{ flex: '2 1 380px' }}>
                    <label htmlFor="df-descr" className="w-500">
                      What it is for
                    </label>
                    <input id="df-descr" type="text" value={v.d?.descr} onChange={v.onDescr} maxLength={'300' as any} placeholder="Shown on the card in IT demands" className="field" />
                  </div>
                </div>
                <fieldset className="group">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                    Icon
                  </legend>
                  <div className="row wrap gap-6">
                    {v.icons?.map((x: any, i: number) => (
                      <button
                        key={i}
                        type="button"
                        onClick={x?.pick}
                        aria-pressed={x?.on}
                        aria-label={x?.name}
                        title={x?.name}
                        style={{
                          width: '46px',
                          height: '46px',
                          padding: '0',
                          borderRadius: '12px',
                          border: x?.bd,
                          background: x?.bg,
                          color: '#2a1210',
                          display: 'inline-flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                        }}
                      >
                        {x?.i_net ? <Icon name="tree" size={22} /> : null}
                        {x?.i_fw ? <Icon name="firewall" size={22} /> : null}
                        {x?.i_dns ? <Icon name="globe" size={22} /> : null}
                        {x?.i_vm ? <Icon name="screen" size={22} /> : null}
                        {x?.i_app ? <Icon name="box" size={22} /> : null}
                        {x?.i_key ? <Icon name="key" size={22} /> : null}
                        {x?.i_db ? <Icon name="database" size={22} /> : null}
                        {x?.i_disk ? <Icon name="port" size={22} /> : null}
                        {x?.i_other ? <Icon name="clipboard" size={22} /> : null}
                      </button>
                    ))}
                  </div>
                </fieldset>
                <div className="row wrap gap-20 top">
                  <div className="col gap-8" style={{ flex: '1 1 210px' }}>
                    <h2 className="m-0 w-650" style={{ fontSize: '17px' }}>
                      Elements
                    </h2>
                    <p className="m-0 fs-14 muted">Drag one onto the form, or click it to add it at the end.</p>
                    {v.palette?.map((x: any, i: number) => (
                      <button
                        key={i}
                        type="button"
                        draggable="true"
                        onDragStart={x?.dragStart}
                        onDragEnd={v.dragEnd}
                        onClick={x?.add}
                        aria-label={x?.aria}
                        className="row middle gap-10 ink left"
                        style={{
                          minHeight: '42px',
                          padding: '0 12px',
                          border: '1px solid #ecd9d7',
                          borderRadius: '12px',
                          background: '#ffffff',
                          cursor: 'grab',
                        }}
                      >
                        <span aria-hidden="true" style={{ color: '#a0827f' }}>
                          ⋮⋮
                        </span>
                        <span aria-hidden="true" className="w-700" style={{ width: '22px', fontSize: '13px', textAlign: 'center' }}>
                          {x?.glyph}
                        </span>
                        {x?.name}
                      </button>
                    ))}
                    <h2 className="w-650" style={{ margin: '12px 0 0', fontSize: '17px' }}>
                      Lists from IT Factory
                    </h2>
                    {v.adoPalette?.map((x: any, i: number) => (
                      <button
                        key={i}
                        type="button"
                        draggable="true"
                        onDragStart={x?.dragStart}
                        onDragEnd={v.dragEnd}
                        onClick={x?.add}
                        aria-label={x?.aria}
                        className="row middle gap-10 ink left"
                        style={{
                          minHeight: '42px',
                          padding: '0 12px',
                          border: '1px solid #ecd9d7',
                          borderRadius: '12px',
                          background: '#ffffff',
                          cursor: 'grab',
                        }}
                      >
                        <span aria-hidden="true" style={{ color: '#a0827f' }}>
                          ⋮⋮
                        </span>
                        <span aria-hidden="true" style={{ width: '22px', textAlign: 'center' }}>
                          ◆
                        </span>
                        {x?.name}
                      </button>
                    ))}
                  </div>
                  <div onDragOver={v.overEnd} onDrop={v.dropEnd} className="min-0 col gap-6" style={{ flex: '3 1 380px', padding: '18px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
                    <p className="w-600 muted" style={{ margin: '0 0 6px', fontSize: '13px', letterSpacing: '0.06em', textTransform: 'uppercase' }}>
                      {'Form · '}
                      {v.d?.name}
                    </p>
                    {v.canvas?.map((f: any, i: number) => (
                      <Fragment key={i}>
                        {f?.zone ? (
                          <div aria-hidden="true" className="muted" style={{ padding: '14px', border: '2px dashed #a0827f', borderRadius: '12px', background: '#f8f0ef' }}>
                            Drop here
                          </div>
                        ) : null}
                        <div
                          draggable="true"
                          onDragStart={f?.dragStart}
                          onDragEnd={v.dragEnd}
                          onDragOver={f?.over}
                          onDrop={f?.drop}
                          style={{
                            display: 'flex',
                            alignItems: 'flex-start',
                            gap: '8px',
                            padding: '12px',
                            border: f?.bd,
                            borderRadius: '12px',
                            background: '#ffffff',
                          }}
                        >
                          <span aria-hidden="true" style={{ paddingTop: '2px', color: '#a0827f', cursor: 'grab' }}>
                            ⋮⋮
                          </span>
                          <button type="button" onClick={f?.pick} aria-pressed={f?.on} className="grow min-0 ink left" style={{ padding: '0', border: '0', background: 'transparent' }}>
                            <span style={{ display: 'block', fontWeight: f?.fw, fontSize: f?.fs }}>
                              {f?.title}
                              {f?.req ? <span className="bad-user">{' *'}</span> : null}
                              {f?.ado ? <span title="List from IT Factory">{' ◆'}</span> : null}
                            </span>
                            {f?.look ? (
                              <span className="block muted fs-15 break" style={{ marginTop: '6px', padding: '8px 12px', border: '1px solid #ecd9d7', borderRadius: '10px' }}>
                                {f?.look}
                              </span>
                            ) : null}
                            {f?.note ? (
                              <span className="block muted" style={{ marginTop: '4px', fontSize: '13px' }}>
                                {f?.note}
                              </span>
                            ) : null}
                          </button>
                          <span className="row gap-4">
                            <button
                              type="button"
                              onClick={f?.up}
                              disabled={f?.first}
                              aria-label={f?.upAria}
                              className="ink inline-row middle centered"
                              style={{ width: '36px', height: '36px', padding: '0', border: '1px solid #ecd9d7', borderRadius: '10px', background: '#ffffff' }}
                            >
                              <Icon name="arrow-up" size={16} />
                            </button>
                            <button
                              type="button"
                              onClick={f?.down}
                              disabled={f?.last}
                              aria-label={f?.downAria}
                              className="ink inline-row middle centered"
                              style={{ width: '36px', height: '36px', padding: '0', border: '1px solid #ecd9d7', borderRadius: '10px', background: '#ffffff' }}
                            >
                              <Icon name="arrow-down" size={16} />
                            </button>
                            <button
                              type="button"
                              onClick={f?.remove}
                              aria-label={f?.removeAria}
                              className="ink inline-row middle centered"
                              style={{ width: '36px', height: '36px', padding: '0', border: '1px solid #ecd9d7', borderRadius: '10px', background: '#ffffff' }}
                            >
                              <Icon name="close" size={16} />
                            </button>
                          </span>
                        </div>
                      </Fragment>
                    ))}
                    {v.zoneEnd ? (
                      <div aria-hidden="true" className="muted" style={{ padding: '14px', border: '2px dashed #a0827f', borderRadius: '12px', background: '#f8f0ef' }}>
                        Drop here
                      </div>
                    ) : null}
                    {v.emptyCanvas ? (
                      <div className="muted" style={{ padding: '28px', border: '2px dashed #ecd9d7', borderRadius: '12px', textAlign: 'center' }}>
                        Drag elements here, or click them.
                      </div>
                    ) : null}
                  </div>
                  <div className="min-0 col gap-12" style={{ flex: '2 1 300px', padding: '18px', borderRadius: '16px', background: '#f8f0ef' }}>
                    {v.noSel ? <p className="m-0 muted">Click a field of the form to set it.</p> : null}
                    {v.p?.on ? (
                      <>
                        <div className="row between gap-8 baseline">
                          <h2 className="m-0 w-650 break" style={{ fontSize: '18px' }}>
                            {(v.p as any)?.title}
                          </h2>
                          <span className="fs-14 muted">{(v.p as any)?.kindName}</span>
                        </div>
                        <div role="group" aria-label="Settings of the field" className="row gap-4" style={{ padding: '4px', borderRadius: '12px', background: '#ffffff' }}>
                          {v.ptabs?.map((tb: any, i: number) => (
                            <button
                              key={i}
                              type="button"
                              aria-pressed={tb?.on}
                              onClick={tb?.pick}
                              style={{
                                flex: '1',
                                minHeight: '40px',
                                padding: '0 10px',
                                border: '0',
                                borderRadius: '10px',
                                background: tb?.bg,
                                color: '#2a1210',
                                font: 'inherit',
                                fontWeight: tb?.fw,
                              }}
                            >
                              {tb?.name}
                            </button>
                          ))}
                        </div>
                        {v.pLook ? (
                          <>
                            {(v.p as any)?.hasLabel ? (
                              <div className="col gap-6">
                                <label htmlFor="df-label" className="w-500">
                                  {(v.p as any)?.labelName}
                                </label>
                                <input id="df-label" type="text" value={(v.p as any)?.label} onChange={(v.p as any)?.onLabel} maxLength={'80' as any} className="field" />
                              </div>
                            ) : null}
                            <div className="col gap-6">
                              <label htmlFor="df-help" className="w-500">
                                {(v.p as any)?.helpName}
                              </label>
                              <textarea
                                id="df-help"
                                rows={'3' as any}
                                value={(v.p as any)?.help}
                                onChange={(v.p as any)?.onHelp}
                                maxLength={'600' as any}
                                className="border-box same-font ink"
                                style={{
                                  width: '100%',
                                  minHeight: '46px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '12px',
                                  padding: '10px 14px',
                                  lineHeight: '1.5',
                                  resize: 'vertical',
                                }}
                              />
                            </div>
                            <p className="m-0 fs-14 muted">
                              {'Key in the answers: '}
                              {(v.p as any)?.id}
                            </p>
                          </>
                        ) : null}
                        {v.pValues ? (
                          <>
                            {(v.p as any)?.isChoice ? (
                              <>
                                <fieldset className="group col gap-4">
                                  <legend className="w-500" style={{ padding: '0', marginBottom: '4px' }}>
                                    Choices come from
                                  </legend>
                                  <label htmlFor="df-src-own" className="row middle gap-10" style={{ minHeight: '36px' }}>
                                    <input id="df-src-own" type="radio" name="df-src" checked={(v.p as any)?.own} onChange={(v.p as any)?.pickOwn} className="check dark" />
                                    Choices I type
                                  </label>
                                  <label htmlFor="df-src-ado" className="row middle gap-10" style={{ minHeight: '36px' }}>
                                    <input id="df-src-ado" type="radio" name="df-src" checked={(v.p as any)?.adoOn} onChange={(v.p as any)?.pickAdo} className="check dark" />
                                    IT Factory data
                                  </label>
                                  <label htmlFor="df-src-api" className="row middle gap-10 muted" style={{ minHeight: '36px' }}>
                                    <input id="df-src-api" type="radio" name="df-src" disabled={v.yes} className="check dark" />
                                    An API (planned)
                                  </label>
                                </fieldset>
                                {(v.p as any)?.own ? (
                                  <>
                                    <div className="col gap-6">
                                      <label htmlFor="df-opts" className="w-500">
                                        The choices, one per line
                                      </label>
                                      <textarea
                                        id="df-opts"
                                        rows={'6' as any}
                                        value={(v.p as any)?.optsText}
                                        onChange={(v.p as any)?.onOpts}
                                        className="border-box same-font ink"
                                        style={{
                                          width: '100%',
                                          minHeight: '46px',
                                          background: '#ffffff',
                                          border: '1px solid #a0827f',
                                          borderRadius: '12px',
                                          padding: '10px 14px',
                                          lineHeight: '1.5',
                                          resize: 'vertical',
                                        }}
                                      />
                                    </div>
                                    {(v.p as any)?.isList ? (
                                      <label htmlFor="df-new" className="row top gap-10">
                                        <input id="df-new" type="checkbox" checked={(v.p as any)?.newOn} onChange={(v.p as any)?.toggleNew} className="check dark" style={{ marginTop: '3px' }} />
                                        People can type a new choice. It is offered to the admins, who keep it in the list or not.
                                      </label>
                                    ) : null}
                                  </>
                                ) : null}
                                {(v.p as any)?.adoOn ? (
                                  <>
                                    <div className="col gap-6">
                                      <label htmlFor="df-data" className="w-500">
                                        Data
                                      </label>
                                      <select id="df-data" value={(v.p as any)?.data} onChange={(v.p as any)?.onData} className="field">
                                        {(v.p as any)?.dataOpts?.map((o: any, i: number) => (
                                          <option key={i} value={o?.v}>
                                            {o?.t}
                                          </option>
                                        ))}
                                      </select>
                                    </div>
                                    {(v.p as any)?.isKind ? (
                                      <div className="col gap-6">
                                        <label htmlFor="df-of" className="w-500">
                                          Component type
                                        </label>
                                        <select id="df-of" value={(v.p as any)?.of} onChange={(v.p as any)?.onOf} className="field">
                                          {(v.p as any)?.types?.map((o: any, i: number) => (
                                            <option key={i} value={o}>
                                              {o}
                                            </option>
                                          ))}
                                        </select>
                                      </div>
                                    ) : null}
                                    {(v.p as any)?.isAhv ? (
                                      <label htmlFor="df-book" className="row middle gap-10">
                                        <input id="df-book" type="checkbox" checked={(v.p as any)?.booking} onChange={(v.p as any)?.toggleBooking} className="check dark" />
                                        Only those open to booking
                                      </label>
                                    ) : null}
                                    <p className="m-0 fs-14 muted">
                                      {'Each person sees only what IT Factory lets them see. Now: '}
                                      {(v.p as any)?.count}.
                                    </p>
                                  </>
                                ) : null}
                              </>
                            ) : null}
                            {(v.p as any)?.isTable ? (
                              <div className="col gap-10">
                                <span className="w-500">Columns</span>
                                {(v.p as any)?.cols?.map((k: any, i: number) => (
                                  <div key={i} className="row wrap gap-6" style={{ padding: '10px', borderRadius: '12px', background: '#ffffff' }}>
                                    <input
                                      type="text"
                                      aria-label={k?.labelAria}
                                      value={k?.label}
                                      onChange={k?.onLabel}
                                      maxLength={'40' as any}
                                      className="border-box same-font ink"
                                      style={{
                                        padding: '0 14px',
                                        background: '#ffffff',
                                        border: '1px solid #a0827f',
                                        borderRadius: '12px',
                                        flex: '2 1 140px',
                                        width: 'auto',
                                        minHeight: '40px',
                                      }}
                                    />
                                    <select
                                      aria-label={k?.kindAria}
                                      value={k?.kind}
                                      onChange={k?.onKind}
                                      className="border-box same-font ink"
                                      style={{
                                        padding: '0 14px',
                                        background: '#ffffff',
                                        border: '1px solid #a0827f',
                                        borderRadius: '12px',
                                        flex: '1 1 100px',
                                        width: 'auto',
                                        minHeight: '40px',
                                      }}
                                    >
                                      <option value="text">Text</option>
                                      <option value="number">Number</option>
                                      <option value="list">List</option>
                                    </select>
                                    <button
                                      type="button"
                                      onClick={k?.remove}
                                      aria-label={k?.removeAria}
                                      className="ink inline-row middle centered"
                                      style={{
                                        padding: '0',
                                        border: '1px solid #ecd9d7',
                                        borderRadius: '10px',
                                        background: '#ffffff',
                                        width: '40px',
                                        height: '40px',
                                      }}
                                    >
                                      <Icon name="close" size={16} />
                                    </button>
                                    {k?.isList ? (
                                      <div className="min-0" style={{ flex: '1 1 100%' }}>
                                        {k?.opts}
                                      </div>
                                    ) : null}
                                    {k?.isNum ? (
                                      <>
                                        <input
                                          type="text"
                                          inputMode="decimal"
                                          aria-label={k?.minAria}
                                          value={k?.min}
                                          onChange={k?.onMin}
                                          placeholder="Minimum"
                                          className="border-box same-font ink"
                                          style={{
                                            padding: '0 14px',
                                            background: '#ffffff',
                                            border: '1px solid #a0827f',
                                            borderRadius: '12px',
                                            flex: '1 1 90px',
                                            width: 'auto',
                                            minHeight: '40px',
                                          }}
                                        />
                                        <input
                                          type="text"
                                          inputMode="decimal"
                                          aria-label={k?.maxAria}
                                          value={k?.max}
                                          onChange={k?.onMax}
                                          placeholder="Maximum"
                                          className="border-box same-font ink"
                                          style={{
                                            padding: '0 14px',
                                            background: '#ffffff',
                                            border: '1px solid #a0827f',
                                            borderRadius: '12px',
                                            flex: '1 1 90px',
                                            width: 'auto',
                                            minHeight: '40px',
                                          }}
                                        />
                                      </>
                                    ) : null}
                                  </div>
                                ))}
                                <button
                                  type="button"
                                  onClick={(v.p as any)?.addCol}
                                  disabled={(v.p as any)?.colsFull}
                                  className="inline-row middle centered gap-8 w-600 border-box ink"
                                  style={{
                                    minHeight: '40px',
                                    padding: '0 14px',
                                    borderRadius: '12px',
                                    textDecoration: 'none',
                                    border: '1px solid #ecd9d7',
                                    background: '#ffffff',
                                    alignSelf: 'flex-start',
                                  }}
                                >
                                  <Icon name="plus" size={18} />
                                  Add a column
                                </button>
                                <div className="col gap-6">
                                  <label htmlFor="df-rows" className="w-500">
                                    Most rows
                                  </label>
                                  <input id="df-rows" type="text" inputMode="numeric" value={(v.p as any)?.rows} onChange={(v.p as any)?.onRows} className="field" style={{ maxWidth: '120px' }} />
                                </div>
                              </div>
                            ) : null}
                            {(v.p as any)?.hasDefault ? (
                              <div className="col gap-6">
                                <label htmlFor="df-def" className="w-500">
                                  Value already filled in
                                </label>
                                <input id="df-def" type="text" value={(v.p as any)?.def} onChange={(v.p as any)?.onDef} maxLength={'200' as any} placeholder="None" className="field" />
                              </div>
                            ) : null}
                            {(v.p as any)?.noValues ? <p className="m-0 muted">Nothing to set here for this kind of field.</p> : null}
                          </>
                        ) : null}
                        {v.pRules ? (
                          <>
                            {(v.p as any)?.isInput ? (
                              <label htmlFor="df-req" className="row middle gap-10" style={{ minHeight: '36px' }}>
                                <input id="df-req" type="checkbox" checked={(v.p as any)?.req} onChange={(v.p as any)?.toggleReq} className="check dark" />
                                An answer is needed
                              </label>
                            ) : null}
                            {(v.p as any)?.hasRange ? (
                              <div className="row wrap gap-10">
                                <div className="col gap-6" style={{ flex: '1 1 120px' }}>
                                  <label htmlFor="df-min" className="w-500">
                                    {(v.p as any)?.minName}
                                  </label>
                                  <input id="df-min" type="text" inputMode="decimal" value={(v.p as any)?.min} onChange={(v.p as any)?.onMin} className="field" />
                                </div>
                                <div className="col gap-6" style={{ flex: '1 1 120px' }}>
                                  <label htmlFor="df-max" className="w-500">
                                    {(v.p as any)?.maxName}
                                  </label>
                                  <input id="df-max" type="text" inputMode="decimal" value={(v.p as any)?.max} onChange={(v.p as any)?.onMax} className="field" />
                                </div>
                              </div>
                            ) : null}
                            {(v.p as any)?.isText ? (
                              <div className="col gap-6">
                                <label htmlFor="df-pat" className="w-500">
                                  Pattern (regular expression)
                                </label>
                                <input
                                  id="df-pat"
                                  type="text"
                                  value={(v.p as any)?.pattern}
                                  onChange={(v.p as any)?.onPattern}
                                  maxLength={'200' as any}
                                  placeholder="Such as ^svc-[a-z0-9-]+$"
                                  className="field mono"
                                />
                              </div>
                            ) : null}
                            <fieldset className="group col gap-6">
                              <legend className="w-500" style={{ padding: '0', marginBottom: '4px' }}>
                                Show when
                              </legend>
                              <select aria-label="Show this field when this field above" value={(v.p as any)?.whenF} onChange={(v.p as any)?.onWhenF} className="field">
                                {(v.p as any)?.whenFields?.map((o: any, i: number) => (
                                  <option key={i} value={o?.v}>
                                    {o?.t}
                                  </option>
                                ))}
                              </select>
                              {(v.p as any)?.hasWhen ? (
                                <>
                                  <select aria-label="Condition" value={(v.p as any)?.whenOp} onChange={(v.p as any)?.onWhenOp} className="field">
                                    <option value="is">is</option>
                                    <option value="not">is not</option>
                                    <option value="set">has an answer</option>
                                    <option value="unset">has no answer</option>
                                  </select>
                                  {(v.p as any)?.whenNeedsV ? (
                                    <>
                                      {(v.p as any)?.whenPick ? (
                                        <select aria-label="Value" value={(v.p as any)?.whenV} onChange={(v.p as any)?.onWhenV} className="field">
                                          {(v.p as any)?.whenVals?.map((o: any, i: number) => (
                                            <option key={i} value={o?.v}>
                                              {o?.t}
                                            </option>
                                          ))}
                                        </select>
                                      ) : null}
                                      {(v.p as any)?.whenType ? (
                                        <input type="text" aria-label="Value" value={(v.p as any)?.whenV} onChange={(v.p as any)?.onWhenV} maxLength={'80' as any} className="field" />
                                      ) : null}
                                    </>
                                  ) : null}
                                </>
                              ) : null}
                            </fieldset>
                          </>
                        ) : null}
                      </>
                    ) : null}
                  </div>
                </div>
              </div>
            ) : null}
            {v.tWho ? (
              <div className="col" style={{ maxWidth: '1000px' }}>
                <div className="row wrap" style={{ gap: '8px 24px', padding: '18px 0', borderBottom: '1px solid #ecd9d7' }}>
                  <span id="df-who-l" className="w-500" style={{ flex: '0 1 220px' }}>
                    Who can ask
                  </span>
                  <div className="min-0 col gap-8" style={{ flex: '1 1 420px' }}>
                    <div role="group" aria-labelledby="df-who-l" className="row wrap gap-8">
                      {v.whoModes?.map((x: any, i: number) => (
                        <button
                          key={i}
                          type="button"
                          onClick={x?.pick}
                          aria-pressed={x?.on}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            gap: '8px',
                            minHeight: '40px',
                            padding: '0 14px',
                            fontSize: '15px',
                            borderRadius: '12px',
                            font: 'inherit',
                            fontWeight: '600',
                            textDecoration: 'none',
                            boxSizing: 'border-box',
                            background: '#ffffff',
                            color: '#2a1210',
                            border: x?.bd,
                          }}
                        >
                          {x?.name}
                        </button>
                      ))}
                    </div>
                    {v.whoTeamsOn ? (
                      <>
                        <fieldset className="group row wrap gap-8">
                          <legend className="off">Teams who can ask</legend>
                          {v.whoTeams?.map((k: any, i: number) => (
                            <label key={i} htmlFor={k?.id} className="inline-row middle gap-8" style={{ minHeight: '40px', padding: '0 12px', borderRadius: '10px', background: '#f8f0ef' }}>
                              <input id={k?.id} type="checkbox" checked={k?.on} onChange={k?.toggle} className="check dark" />
                              {k?.name}
                            </label>
                          ))}
                        </fieldset>
                        {v.noTeams ? (
                          <p className="m-0 fs-14 muted">
                            {'No team yet: make one in '}
                            <a href="#Teams" className="ink">
                              Teams
                            </a>
                            .
                          </p>
                        ) : null}
                      </>
                    ) : null}
                    <span className="fs-14 muted">{v.whoHelp}</span>
                  </div>
                </div>
              </div>
            ) : null}
            {v.tAppr ? (
              <div className="col" style={{ maxWidth: '1000px' }}>
                <div className="row wrap" style={{ gap: '8px 24px', padding: '18px 0', borderBottom: '1px solid #ecd9d7' }}>
                  <span className="w-500" style={{ flex: '0 1 220px' }}>
                    Approval first
                  </span>
                  <div className="min-0 col gap-8" style={{ flex: '1 1 420px' }}>
                    <label htmlFor="df-appr" className="row middle gap-10">
                      <input id="df-appr" type="checkbox" checked={v.d?.approve} onChange={v.toggleApprove} className="check dark" />A manager approves before the team starts
                    </label>
                    <span className="row middle gap-10 muted">
                      <input type="checkbox" checked={v.yes} disabled={v.yes} aria-label="Not the one who asked: always" className="check dark" />
                      Not the one who asked: always
                    </span>
                    <span className="fs-14 muted">A manager is someone in a group with the Manager right. A refusal needs a reason, which the person sees.</span>
                    {v.noManager ? <span style={{ color: '#7a1712' }}>Nobody has the Manager right yet: publishing is refused while this is ticked.</span> : null}
                  </div>
                </div>
                <div className="row wrap" style={{ gap: '8px 24px', padding: '18px 0', borderBottom: '1px solid #ecd9d7' }}>
                  <label htmlFor="df-team" className="w-500" style={{ flex: '0 1 220px' }}>
                    Answered by
                  </label>
                  <div className="min-0 col gap-8" style={{ flex: '1 1 420px' }}>
                    <select id="df-team" value={v.d?.team} onChange={v.onTeam} className="field">
                      {v.teamOpts?.map((o: any, i: number) => (
                        <option key={i} value={o?.v}>
                          {o?.t}
                        </option>
                      ))}
                    </select>
                    <span className="fs-14 muted">Its members see the demand in To answer, take it, write to the person and mark it done. Admins can always step in.</span>
                  </div>
                </div>
                <div className="row wrap" style={{ gap: '8px 24px', padding: '18px 0', borderBottom: '1px solid #ecd9d7' }}>
                  <label htmlFor="df-cat" className="w-500" style={{ flex: '0 1 220px' }}>
                    Category in IT demands
                  </label>
                  <div className="min-0 col gap-8" style={{ flex: '1 1 420px' }}>
                    <input id="df-cat" type="text" list="df-cats" value={v.d?.cat} onChange={v.onCat} maxLength={'40' as any} placeholder="Such as Network" className="field" />
                    <datalist id="df-cats">
                      {v.catOpts?.map((o: any, i: number) => (
                        <option key={i} value={o} />
                      ))}
                    </datalist>
                  </div>
                </div>
                <div className="row wrap" style={{ gap: '8px 24px', padding: '18px 0', borderBottom: '1px solid #ecd9d7' }}>
                  <label htmlFor="df-time" className="w-500" style={{ flex: '0 1 220px' }}>
                    Expected time
                  </label>
                  <div className="min-0 col gap-8" style={{ flex: '1 1 420px' }}>
                    <input id="df-time" type="text" value={v.d?.time} onChange={v.onTime} maxLength={'40' as any} placeholder="Such as 2 working days" className="field" />
                  </div>
                </div>
                <div className="row wrap" style={{ gap: '8px 24px', padding: '18px 0', borderBottom: '1px solid #ecd9d7' }}>
                  <span className="w-500" style={{ flex: '0 1 220px' }}>
                    State
                  </span>
                  <div className="min-0 col gap-8" style={{ flex: '1 1 420px' }}>
                    <span>{v.stHelp}</span>
                    <div className="row wrap gap-8">
                      {v.canHide ? (
                        <button
                          type="button"
                          onClick={v.hide}
                          className="inline-row middle centered gap-8 w-600 border-box ink"
                          style={{
                            minHeight: '40px',
                            padding: '0 14px',
                            borderRadius: '12px',
                            textDecoration: 'none',
                            border: '1px solid #ecd9d7',
                            background: '#ffffff',
                          }}
                        >
                          Hide from IT demands
                        </button>
                      ) : null}
                      <button
                        type="button"
                        onClick={v.del}
                        className="inline-row middle centered gap-8 w-600 border-box"
                        style={{
                          minHeight: '40px',
                          padding: '0 14px',
                          borderRadius: '12px',
                          textDecoration: 'none',
                          border: '1px solid #ecd9d7',
                          background: '#ffffff',
                          color: '#7a1712',
                        }}
                      >
                        {v.delLabel}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            ) : null}
            {v.tAuto ? (
              <div className="col gap-16" style={{ maxWidth: '980px' }}>
                <div>
                  <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
                    After approval, call other systems
                  </h2>
                  <p className="muted" style={{ margin: '4px 0 0' }}>
                    Each step calls an API with the answers of the demand: an action read from a Swagger file, a call written by hand or read from a curl command, or a webhook. Steps run in order; the
                    first that fails stops the others. Calls sign in with an account of the vault that opens without approval; its password never appears here.
                  </p>
                </div>
                <label htmlFor="au-on" className="row middle gap-10 w-600">
                  <input id="au-on" type="checkbox" checked={v.au?.on} onChange={v.au?.toggleOn} className="check dark" />
                  Run actions for each demand of this form
                </label>
                {v.au?.on ? (
                  <>
                    <fieldset className="group col gap-8">
                      <legend className="w-600" style={{ marginBottom: '8px' }}>
                        When it runs
                      </legend>
                      <div className="row wrap gap-10">
                        <button
                          type="button"
                          onClick={v.au?.pickTeam}
                          aria-pressed={v.au?.teamRuns}
                          style={{
                            flex: '1 1 260px',
                            textAlign: 'left',
                            padding: '12px 14px',
                            borderRadius: '12px',
                            border: v.au?.bdTeam,
                            background: '#ffffff',
                            color: '#2a1210',
                            font: 'inherit',
                          }}
                        >
                          <strong>The team presses Run</strong>
                          <br />
                          <span className="fs-14 muted">After approval, a person of the team checks the demand, then runs it.</span>
                        </button>
                        <button
                          type="button"
                          onClick={v.au?.pickSelf}
                          aria-pressed={v.au?.selfRuns}
                          style={{
                            flex: '1 1 260px',
                            textAlign: 'left',
                            padding: '12px 14px',
                            borderRadius: '12px',
                            border: v.au?.bdSelf,
                            background: '#ffffff',
                            color: '#2a1210',
                            font: 'inherit',
                          }}
                        >
                          <strong>By itself</strong>
                          <br />
                          <span className="fs-14 muted">{v.au?.selfHelp}</span>
                        </button>
                      </div>
                    </fieldset>
                    <label htmlFor="au-done" className="row middle gap-10">
                      <input id="au-done" type="checkbox" checked={v.au?.done} onChange={v.au?.toggleDone} className="check dark" />
                      Mark the demand done when every step succeeds (otherwise the team checks and marks it done)
                    </label>
                    {v.au?.warn ? (
                      <p role="alert" className="m-0" style={{ padding: '10px 12px', borderRadius: '10px', background: '#fff4d6', color: '#4a2f00' }}>
                        {v.au?.warn}
                      </p>
                    ) : null}
                    {v.au?.noAccs ? (
                      <p role="alert" className="m-0" style={{ padding: '10px 12px', borderRadius: '10px', background: '#fff4d6', color: '#4a2f00' }}>
                        No account of the vault opens without approval and has a password: add one in the vault first, such as svc-automation, with only the rights the actions need.
                      </p>
                    ) : null}
                    <details style={{ padding: '10px 14px', borderRadius: '12px', background: '#f8f0ef' }}>
                      <summary className="w-600" style={{ cursor: 'pointer' }}>
                        Placeholders you can use in paths, headers, bodies and texts
                      </summary>
                      <ul className="row wrap fs-14" style={{ margin: '8px 0 0', padding: '0', listStyle: 'none', gap: '6px 14px' }}>
                        {v.au?.chips?.map((c: any, i: number) => (
                          <li key={i}>
                            <code className="mono" style={{ userSelect: 'all' }}>
                              {c?.t}
                            </code>{' '}
                            <span className="muted">{c?.l}</span>
                          </li>
                        ))}
                      </ul>
                      <p className="fs-14 muted" style={{ margin: '8px 0 0' }}>
                        In a JSON body, put text values in quotes and numbers or yes/no without: "name": "{v.curly}". In a path, values are URL-encoded.
                      </p>
                    </details>
                    {v.au?.steps?.map((st: any, i: number) => (
                      <section key={i} role="group" aria-label={st?.gl} className="col gap-12" style={{ padding: '16px', borderRadius: '16px', border: '1px solid #ecd9d7', background: '#fdf7f6' }}>
                        <p className="m-0 row wrap middle gap-8 fs-14">
                          <span style={{ padding: '3px 10px', borderRadius: '999px', fontWeight: '600', background: st?.kindBg, color: st?.kindFg }}>
                            {'It '}
                            {st?.kindTxt}
                          </span>
                          <span className="muted">{st?.dryNow}</span>
                        </p>
                        <div className="row wrap bottom gap-8">
                          <label htmlFor={`${st?.hid ?? ''}-n`} className="col gap-4 w-500 min-0" style={{ flex: '1 1 260px' }}>
                            {'Step '}
                            {st?.n}
                            <input
                              id={`${st?.hid ?? ''}-n`}
                              type="text"
                              value={st?.name}
                              onChange={st?.onName}
                              maxLength={'60' as any}
                              className="border-box same-font ink"
                              style={{
                                width: '100%',
                                minHeight: '44px',
                                padding: '0 12px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                              }}
                            />
                          </label>
                          {st?.canUp ? (
                            <button
                              type="button"
                              onClick={st?.moveUp}
                              aria-label={`Move step ${st?.n ?? ''} up`}
                              className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                              style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                            >
                              Up
                            </button>
                          ) : null}
                          {st?.canDown ? (
                            <button
                              type="button"
                              onClick={st?.moveDown}
                              aria-label={`Move step ${st?.n ?? ''} down`}
                              className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                              style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                            >
                              Down
                            </button>
                          ) : null}
                          <button
                            type="button"
                            onClick={st?.del}
                            aria-label={`Remove step ${st?.n ?? ''}`}
                            className="inline-row middle centered gap-6 fs-15 w-600 border-box bad"
                            style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e0a19b', background: '#ffffff' }}
                          >
                            Remove
                          </button>
                        </div>
                        <div className="row wrap gap-10">
                          <label htmlFor={`${st?.hid ?? ''}-how`} className="col gap-4 w-500 min-0" style={{ flex: '1 1 280px' }}>
                            What it calls
                            <select
                              id={`${st?.hid ?? ''}-how`}
                              value={st?.how}
                              onChange={st?.onHow}
                              className="border-box same-font ink"
                              style={{
                                width: '100%',
                                minHeight: '44px',
                                padding: '0 12px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                              }}
                            >
                              {st?.hows?.map((o: any, i: number) => (
                                <option key={i} value={o?.v}>
                                  {o?.t}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label htmlFor={`${st?.hid ?? ''}-b`} className="col gap-4 w-500 min-0" style={{ flex: '2 1 300px' }}>
                            Address (https, no path)
                            <input
                              id={`${st?.hid ?? ''}-b`}
                              type="text"
                              value={st?.base}
                              onChange={st?.onBase}
                              placeholder={st?.basePh}
                              autoComplete="off"
                              className="border-box same-font ink mono fs-14"
                              style={{
                                width: '100%',
                                minHeight: '44px',
                                padding: '0 12px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                              }}
                            />
                          </label>
                        </div>
                        <div className="row wrap gap-10 bottom">
                          <label htmlFor={`${st?.hid ?? ''}-au`} className="col gap-4 w-500 min-0" style={{ flex: '1 1 200px' }}>
                            Sign in with
                            <select
                              id={`${st?.hid ?? ''}-au`}
                              value={st?.auth}
                              onChange={st?.onAuth}
                              className="border-box same-font ink"
                              style={{
                                width: '100%',
                                minHeight: '44px',
                                padding: '0 12px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                              }}
                            >
                              {st?.auths?.map((o: any, i: number) => (
                                <option key={i} value={o?.v}>
                                  {o?.t}
                                </option>
                              ))}
                            </select>
                          </label>
                          {st?.needAcc ? (
                            <>
                              <label htmlFor={`${st?.hid ?? ''}-acc`} className="col gap-4 w-500 min-0" style={{ flex: '2 1 260px' }}>
                                Account of the vault
                                <select
                                  id={`${st?.hid ?? ''}-acc`}
                                  value={st?.acc}
                                  onChange={st?.onAcc}
                                  className="border-box same-font ink"
                                  style={{
                                    width: '100%',
                                    minHeight: '44px',
                                    padding: '0 12px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '10px',
                                  }}
                                >
                                  {st?.accOpts?.map((o: any, i: number) => (
                                    <option key={i} value={o?.v}>
                                      {o?.t}
                                    </option>
                                  ))}
                                </select>
                              </label>
                              {st?.hasEnvs ? (
                                <label htmlFor={`${st?.hid ?? ''}-env`} className="col gap-4 w-500 min-0" style={{ flex: '1 1 160px' }}>
                                  Its password for
                                  <select
                                    id={`${st?.hid ?? ''}-env`}
                                    value={st?.env}
                                    onChange={st?.onEnv}
                                    className="border-box same-font ink"
                                    style={{
                                      width: '100%',
                                      minHeight: '44px',
                                      padding: '0 12px',
                                      background: '#ffffff',
                                      border: '1px solid #a0827f',
                                      borderRadius: '10px',
                                    }}
                                  >
                                    {st?.envs?.map((o: any, i: number) => (
                                      <option key={i} value={o?.v}>
                                        {o?.t}
                                      </option>
                                    ))}
                                  </select>
                                </label>
                              ) : null}
                            </>
                          ) : null}
                        </div>
                        {st?.isBasic ? (
                          <label htmlFor={`${st?.hid ?? ''}-sh`} className="row middle gap-8 fs-15">
                            <input
                              id={`${st?.hid ?? ''}-sh`}
                              type="checkbox"
                              checked={st?.short}
                              onChange={st?.toggleShort}
                              className="m-0"
                              style={{ width: '18px', height: '18px', accentColor: '#2a1210' }}
                            />
                            Send the user name without its domain (svc-auto, not svc-auto@emeagso2026.local)
                          </label>
                        ) : null}
                        {st?.accHelp ? <p className="m-0 fs-14 muted">{st?.accHelp}</p> : null}
                        {st?.isHttp ? (
                          <>
                            <div className="row wrap gap-10">
                              <label htmlFor={`${st?.hid ?? ''}-m`} className="col gap-4 w-500 min-0" style={{ flex: '0 1 130px' }}>
                                Method
                                <select
                                  id={`${st?.hid ?? ''}-m`}
                                  value={st?.method}
                                  onChange={st?.onMethod}
                                  className="border-box same-font ink"
                                  style={{
                                    width: '100%',
                                    minHeight: '44px',
                                    padding: '0 12px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '10px',
                                  }}
                                >
                                  {st?.methods?.map((o: any, i: number) => (
                                    <option key={i} value={o?.v}>
                                      {o?.t}
                                    </option>
                                  ))}
                                </select>
                              </label>
                              <label htmlFor={`${st?.hid ?? ''}-p`} className="col gap-4 w-500 min-0" style={{ flex: '1 1 400px' }}>
                                Path
                                <input
                                  id={`${st?.hid ?? ''}-p`}
                                  type="text"
                                  value={st?.path}
                                  onChange={st?.onPath}
                                  placeholder="/api/networking/v4.0/config/subnets"
                                  autoComplete="off"
                                  className="border-box same-font ink mono fs-14"
                                  style={{
                                    width: '100%',
                                    minHeight: '44px',
                                    padding: '0 12px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '10px',
                                  }}
                                />
                              </label>
                            </div>
                            <div className="col gap-6">
                              <span className="w-500">Headers</span>
                              {st?.headers?.map((h: any, i: number) => (
                                <div key={i} className="row wrap gap-8">
                                  <input
                                    type="text"
                                    aria-label="Header name"
                                    value={h?.k}
                                    onChange={h?.onK}
                                    placeholder="NTNX-Request-Id"
                                    className="border-box same-font ink mono fs-14"
                                    style={{
                                      minHeight: '44px',
                                      padding: '0 12px',
                                      background: '#ffffff',
                                      border: '1px solid #a0827f',
                                      borderRadius: '10px',
                                      flex: '1 1 180px',
                                      width: 'auto',
                                    }}
                                  />
                                  <input
                                    type="text"
                                    aria-label="Header value"
                                    value={h?.v}
                                    onChange={h?.onV}
                                    className="border-box same-font ink mono fs-14"
                                    style={{
                                      minHeight: '44px',
                                      padding: '0 12px',
                                      background: '#ffffff',
                                      border: '1px solid #a0827f',
                                      borderRadius: '10px',
                                      flex: '2 1 260px',
                                      width: 'auto',
                                    }}
                                  />
                                  <button
                                    type="button"
                                    onClick={h?.del}
                                    aria-label="Remove this header"
                                    className="inline-row middle centered gap-6 fs-15 w-600 border-box bad"
                                    style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e0a19b', background: '#ffffff' }}
                                  >
                                    Remove
                                  </button>
                                </div>
                              ))}
                              <div>
                                <button
                                  type="button"
                                  onClick={st?.addHeader}
                                  className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                                  style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                                >
                                  Add a header
                                </button>
                              </div>
                            </div>
                            <label htmlFor={`${st?.hid ?? ''}-body`} className="col gap-4 w-500 min-0">
                              Body (JSON, optional)
                              <textarea
                                id={`${st?.hid ?? ''}-body`}
                                rows={'8' as any}
                                value={st?.body}
                                onChange={st?.onBody}
                                spellCheck="false"
                                className="border-box same-font ink mono fs-14"
                                style={{
                                  width: '100%',
                                  minHeight: '44px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '10px',
                                  padding: '10px 12px',
                                  lineHeight: '1.45',
                                  resize: 'vertical',
                                }}
                              />
                            </label>
                            {st?.bodyLint}{' '}
                            <div>
                              <button
                                type="button"
                                onClick={st?.fromBody}
                                className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                                style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                              >
                                Make form fields from the values of the body
                              </button>
                            </div>
                            <details>
                              <summary className="w-500" style={{ cursor: 'pointer' }}>
                                Paste a curl command (Prism Central API explorer, Postman, a browser)
                              </summary>
                              <div className="col gap-8" style={{ marginTop: '8px' }}>
                                <label htmlFor={`${st?.hid ?? ''}-curl`} className="off">
                                  curl command
                                </label>
                                <textarea
                                  id={`${st?.hid ?? ''}-curl`}
                                  rows={'4' as any}
                                  value={st?.curl}
                                  onChange={st?.onCurl}
                                  spellCheck="false"
                                  placeholder={"curl -X POST https://… -H 'Content-Type: application/json' -d '{…}'"}
                                  className="border-box same-font ink mono fs-14"
                                  style={{
                                    width: '100%',
                                    minHeight: '44px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '10px',
                                    padding: '10px 12px',
                                    lineHeight: '1.45',
                                    resize: 'vertical',
                                  }}
                                />
                                {st?.curlLint}
                                <div>
                                  <button
                                    type="button"
                                    onClick={st?.readCurl}
                                    disabled={st?.noCurl}
                                    className="inline-row middle centered gap-6 fs-15 w-600 border-box"
                                    style={{ minHeight: '42px', padding: '0 16px', borderRadius: '10px', border: '0', background: '#2a1210', color: '#ffffff' }}
                                  >
                                    Read it into this step
                                  </button>
                                </div>
                                <p className="m-0 fs-14 muted">
                                  The method, address, headers and body are read. A user name, a password, an Authorization header or a cookie are never kept: the sign-in comes from the vault account.
                                </p>
                              </div>
                            </details>
                          </>
                        ) : null}
                        {st?.isAwx ? (
                          <p role="alert" className="m-0 fs-14" style={{ padding: '10px 12px', borderRadius: '8px', background: '#fde2e2', color: '#8f1d1d' }}>
                            {st?.awxGone}
                          </p>
                        ) : null}
                        {st?.isModel ? (
                          <>
                            <div className="row wrap gap-10">
                              <label htmlFor={`${st?.hid ?? ''}-mod`} className="col gap-4 w-500 min-0" style={{ flex: '1 1 220px' }}>
                                API model
                                <select
                                  id={`${st?.hid ?? ''}-mod`}
                                  value={st?.model}
                                  onChange={st?.onModel}
                                  className="border-box same-font ink"
                                  style={{
                                    width: '100%',
                                    minHeight: '44px',
                                    padding: '0 12px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '10px',
                                  }}
                                >
                                  {st?.models?.map((o: any, i: number) => (
                                    <option key={i} value={o?.v}>
                                      {o?.t}
                                    </option>
                                  ))}
                                </select>
                              </label>
                              <label htmlFor={`${st?.hid ?? ''}-op`} className="col gap-4 w-500 min-0" style={{ flex: '2 1 340px' }}>
                                Action
                                <select
                                  id={`${st?.hid ?? ''}-op`}
                                  value={st?.op}
                                  onChange={st?.onOp}
                                  className="border-box same-font ink"
                                  style={{
                                    width: '100%',
                                    minHeight: '44px',
                                    padding: '0 12px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '10px',
                                  }}
                                >
                                  {st?.opOpts?.map((o: any, i: number) => (
                                    <option key={i} value={o?.v}>
                                      {o?.t}
                                    </option>
                                  ))}
                                </select>
                              </label>
                            </div>
                            {st?.hasOp ? (
                              <>
                                <div className="scroll-x">
                                  <table className="left fs-15" style={{ width: '100%', minWidth: '640px', borderCollapse: 'collapse' }}>
                                    <thead>
                                      <tr>
                                        <th scope="col" className="w-500 muted" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                          Input of the action
                                        </th>
                                        <th scope="col" className="w-500 muted" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                          Filled by
                                        </th>
                                        <th scope="col" className="w-500 muted" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                          Value
                                        </th>
                                      </tr>
                                    </thead>
                                    <tbody>
                                      {st?.inputs?.map((x: any, i: number) => (
                                        <tr key={i} style={{ background: x?.bg }}>
                                          <th scope="row" className="w-600 break" style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                            {x?.label}
                                            <div className="w-400 muted mono" style={{ fontSize: '13px' }}>
                                              {x?.key}
                                            </div>
                                          </th>
                                          <td style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                            <select
                                              aria-label="Filled by"
                                              value={x?.sel}
                                              onChange={x?.onSel}
                                              className="border-box same-font ink"
                                              style={{
                                                width: '100%',
                                                minHeight: '44px',
                                                padding: '0 12px',
                                                background: '#ffffff',
                                                border: '1px solid #a0827f',
                                                borderRadius: '10px',
                                              }}
                                            >
                                              {x?.opts?.map((o: any, i: number) => (
                                                <option key={i} value={o?.v}>
                                                  {o?.t}
                                                </option>
                                              ))}
                                            </select>
                                          </td>
                                          <td style={{ padding: '6px 8px', borderBottom: '1px solid #ecd9d7' }}>
                                            {x?.hasV ? (
                                              <input
                                                type="text"
                                                aria-label="Value"
                                                value={x?.v}
                                                onChange={x?.onV}
                                                className="border-box same-font ink mono fs-14"
                                                style={{
                                                  width: '100%',
                                                  minHeight: '44px',
                                                  padding: '0 12px',
                                                  background: '#ffffff',
                                                  border: '1px solid #a0827f',
                                                  borderRadius: '10px',
                                                }}
                                              />
                                            ) : null}
                                          </td>
                                        </tr>
                                      ))}
                                    </tbody>
                                  </table>
                                </div>
                                <div className="row wrap gap-8">
                                  <button
                                    type="button"
                                    onClick={st?.makeFields}
                                    className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                                    style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                                  >
                                    Make form fields for the needed inputs not filled
                                  </button>
                                  {st?.moreIn ? (
                                    <button
                                      type="button"
                                      onClick={st?.toggleIn}
                                      className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                                      style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                                    >
                                      {st?.moreIn}
                                    </button>
                                  ) : null}
                                </div>
                              </>
                            ) : null}
                          </>
                        ) : null}
                        <div className="row wrap gap-10">
                          <label htmlFor={`${st?.hid ?? ''}-ok`} className="col gap-4 w-500 min-0" style={{ flex: '0 1 220px' }}>
                            Success codes
                            <input
                              id={`${st?.hid ?? ''}-ok`}
                              type="text"
                              value={st?.ok}
                              onChange={st?.onOk}
                              placeholder="200-299"
                              className="border-box same-font ink mono fs-14"
                              style={{
                                width: '100%',
                                minHeight: '44px',
                                padding: '0 12px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                              }}
                            />
                          </label>
                          {st?.dryCan ? (
                            <label htmlFor={`${st?.hid ?? ''}-dry`} className="col gap-4 w-500 min-0" style={{ flex: '1 1 320px' }}>
                              In a dry run
                              <select
                                id={`${st?.hid ?? ''}-dry`}
                                value={st?.dry}
                                onChange={st?.onDry}
                                className="border-box same-font ink"
                                style={{
                                  width: '100%',
                                  minHeight: '44px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '10px',
                                }}
                              >
                                {st?.dryOpts?.map((o: any, i: number) => (
                                  <option key={i} value={o?.v}>
                                    {o?.t}
                                  </option>
                                ))}
                              </select>
                            </label>
                          ) : null}
                        </div>
                        <div className="col gap-6">
                          <span className="w-500">Values kept from the answer, for the next steps</span>
                          {st?.keep?.map((k: any, i: number) => (
                            <div key={i} className="row wrap gap-8">
                              <input
                                type="text"
                                aria-label="Name of the kept value"
                                value={k?.name}
                                onChange={k?.onName}
                                placeholder="ext_id"
                                className="border-box same-font ink mono fs-14"
                                style={{
                                  minHeight: '44px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '10px',
                                  flex: '1 1 160px',
                                  width: 'auto',
                                }}
                              />
                              <input
                                type="text"
                                aria-label="Where it is in the answer"
                                value={k?.path}
                                onChange={k?.onPath}
                                placeholder="$.data.extId"
                                className="border-box same-font ink mono fs-14"
                                style={{
                                  minHeight: '44px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '10px',
                                  flex: '2 1 260px',
                                  width: 'auto',
                                }}
                              />
                              <button
                                type="button"
                                onClick={k?.del}
                                aria-label="Remove this kept value"
                                className="inline-row middle centered gap-6 fs-15 w-600 border-box bad"
                                style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e0a19b', background: '#ffffff' }}
                              >
                                Remove
                              </button>
                            </div>
                          ))}
                          <div>
                            <button
                              type="button"
                              onClick={st?.addKeep}
                              className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                              style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                            >
                              Keep a value
                            </button>
                          </div>
                        </div>
                      </section>
                    ))}
                    <div className="row wrap gap-8">
                      {v.au?.canAdd ? (
                        <button
                          type="button"
                          onClick={v.au?.add}
                          className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                          style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                        >
                          Add a step
                        </button>
                      ) : null}
                      <button
                        type="button"
                        onClick={v.au?.preview}
                        className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                        style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                      >
                        Show the calls (nothing is sent)
                      </button>
                    </div>
                    <p className="m-0 fs-14 muted">
                      {'Fill the form in '}
                      <strong>Preview</strong>
                      {' first: the calls and the test use your answers there.'}
                    </p>
                    {v.au?.hasCalls ? (
                      <ol aria-label="The calls" className="m-0 col gap-10" style={{ paddingLeft: '20px' }}>
                        {v.au?.calls?.map((c: any, i: number) => (
                          <li key={i}>
                            <strong>{c?.name}</strong>
                            {c?.ok ? (
                              <pre
                                className="mono break"
                                style={{
                                  fontSize: '13px',
                                  whiteSpace: 'pre-wrap',
                                  margin: '6px 0 0',
                                  padding: '10px 12px',
                                  borderRadius: '10px',
                                  background: '#2a1210',
                                  color: '#ffe2a3',
                                }}
                              >
                                {c?.text}
                              </pre>
                            ) : null}
                            {c?.error ? (
                              <p role="alert" style={{ margin: '6px 0 0', padding: '8px 12px', borderRadius: '10px', background: '#fde8e6', color: '#7a1712' }}>
                                {c?.error}
                              </p>
                            ) : null}
                          </li>
                        ))}
                      </ol>
                    ) : null}
                    <section aria-labelledby="au-test-t" className="col gap-12" style={{ padding: '16px', borderRadius: '16px', border: '1px solid #ecd9d7', background: '#ffffff' }}>
                      <h3 id="au-test-t" className="m-0" style={{ fontSize: '18px' }}>
                        Test it
                      </h3>
                      <p className="m-0 fs-14 muted">
                        {'A '}
                        <strong>dry run</strong>
                        {' sends only what reads: a step that writes is checked with a GET to its address instead (or not sent, as the step says). '}
                        <strong>Run for real</strong>
                        {' sends every call, with the answers of the preview. Each test is written in Activity.'}
                      </p>
                      <fieldset className="group col gap-8">
                        <legend className="w-600" style={{ marginBottom: '6px' }}>
                          Sign in for this test with
                        </legend>
                        <label htmlFor="au-sv" className="row middle gap-10">
                          <input id="au-sv" type="radio" name="au-sign" checked={v.au?.tVault} onChange={v.au?.pickVault} className="check dark" />
                          The vault accounts of the steps
                        </label>
                        <label htmlFor="au-st" className="row middle gap-10">
                          <input id="au-st" type="radio" name="au-sign" checked={v.au?.tTyped} onChange={v.au?.pickTyped} className="check dark" />
                          An account I type now, for this test only (never saved)
                        </label>
                      </fieldset>
                      {v.au?.tTyped ? (
                        <>
                          <div className="row wrap gap-10">
                            <label htmlFor="au-tk" className="col gap-4 w-500 min-0" style={{ flex: '1 1 240px' }}>
                              Kind of account
                              <select
                                id="au-tk"
                                value={v.au?.tKind}
                                onChange={v.au?.onKind}
                                className="border-box same-font ink"
                                style={{
                                  width: '100%',
                                  minHeight: '44px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '10px',
                                }}
                              >
                                <option value="directory">Company ID (a directory account: user@domain)</option>
                                <option value="local">Nutanix local account (such as admin)</option>
                              </select>
                            </label>
                            <label htmlFor="au-tl" className="col gap-4 w-500 min-0" style={{ flex: '1 1 220px' }}>
                              User name
                              <input
                                id="au-tl"
                                type="text"
                                value={v.au?.tLogin}
                                onChange={v.au?.onLogin}
                                autoComplete="off"
                                spellCheck="false"
                                placeholder={v.au?.tLoginPh}
                                maxLength={'200' as any}
                                className="border-box same-font ink"
                                style={{
                                  width: '100%',
                                  minHeight: '44px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '10px',
                                }}
                              />
                            </label>
                            <label htmlFor="au-tp" className="col gap-4 w-500 min-0" style={{ flex: '1 1 220px' }}>
                              Password or token
                              <input
                                id="au-tp"
                                type="password"
                                value={v.au?.tPass}
                                onChange={v.au?.onPass}
                                autoComplete="new-password"
                                maxLength={'500' as any}
                                className="border-box same-font ink"
                                style={{
                                  width: '100%',
                                  minHeight: '44px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '10px',
                                }}
                              />
                            </label>
                          </div>
                          <p className="m-0 fs-14 muted">
                            Used for every step that signs in: as user name and password, or as the token of a Bearer step. Kept in this page only, and forgotten when the test ends.
                          </p>
                        </>
                      ) : null}
                      <div className="row wrap gap-8">
                        <button
                          type="button"
                          onClick={v.au?.dryRun}
                          disabled={v.au?.tBusy}
                          className="inline-row middle centered gap-6 fs-15 w-600 border-box"
                          style={{ minHeight: '42px', padding: '0 16px', borderRadius: '10px', border: '0', background: '#2a1210', color: '#ffffff' }}
                        >
                          Dry run
                        </button>
                        <button
                          type="button"
                          onClick={v.au?.realRun}
                          disabled={v.au?.tBusy}
                          className="inline-row middle centered gap-6 fs-15 w-600 border-box bad"
                          style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e0a19b', background: '#ffffff' }}
                        >
                          {v.au?.realLabel}
                        </button>
                      </div>
                      {v.au?.realSure ? (
                        <p role="alert" className="m-0" style={{ padding: '10px 12px', borderRadius: '10px', background: '#fde8e6', color: '#7a1712' }}>
                          Click again to send every call for real, with the answers of the preview: what the steps create, change or delete will be done.
                        </p>
                      ) : null}
                      {v.au?.hasTest ? (
                        <div role="status" aria-live="polite" className="col gap-8">
                          <p style={{ margin: '0', fontWeight: '600', color: v.au?.tColor }}>{v.au?.tHead}</p>
                          {v.au?.tError ? (
                            <p role="alert" className="m-0" style={{ padding: '8px 12px', borderRadius: '10px', background: '#fde8e6', color: '#7a1712' }}>
                              {v.au?.tError}
                            </p>
                          ) : null}
                          <ol className="m-0 col gap-8" style={{ paddingLeft: '20px' }}>
                            {v.au?.tSteps?.map((x: any, i: number) => (
                              <li key={i}>
                                <span aria-hidden="true" style={{ fontWeight: '700', color: x?.color }}>
                                  {x?.mark}
                                </span>{' '}
                                <strong>{x?.name}</strong>
                                {': '}
                                {x?.result}
                                {x?.kept ? (
                                  <>
                                    <br />
                                    <span className="fs-14 muted">
                                      {'Kept: '}
                                      {x?.kept}
                                    </span>
                                  </>
                                ) : null}
                                {x?.more ? (
                                  <details style={{ marginTop: '4px' }}>
                                    <summary className="fs-14" style={{ cursor: 'pointer' }}>
                                      What was sent and what came back
                                    </summary>
                                    <pre
                                      className="mono break"
                                      style={{
                                        fontSize: '13px',
                                        whiteSpace: 'pre-wrap',
                                        margin: '6px 0 0',
                                        padding: '10px 12px',
                                        borderRadius: '10px',
                                        background: '#2a1210',
                                        color: '#ffe2a3',
                                      }}
                                    >
                                      {x?.req}
                                    </pre>
                                    {x?.answer ? (
                                      <pre
                                        className="mono break ink"
                                        style={{
                                          fontSize: '13px',
                                          whiteSpace: 'pre-wrap',
                                          margin: '6px 0 0',
                                          padding: '10px 12px',
                                          borderRadius: '10px',
                                          background: '#f8f0ef',
                                        }}
                                      >
                                        {x?.answer}
                                      </pre>
                                    ) : null}
                                  </details>
                                ) : null}
                              </li>
                            ))}
                          </ol>
                        </div>
                      ) : null}
                    </section>
                  </>
                ) : null}
              </div>
            ) : null}
          </>
        ) : null}
      </div>
    </Shell>
  );
}
