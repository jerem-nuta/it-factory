import { BK } from './clusters';
import { S, me } from './state';
import type { StateField2, StateStep } from './answers';
import type { ChangeEvent } from 'react';

export interface XVals {
  key: any;
  domId: string;
  label: any;
  help: any;
  helpId: string;
  err: any;
  errId: string;
  desc: undefined | string;
  bad: boolean;
  req: boolean;
  optional: boolean;
  ado: boolean;
  isHeading: boolean;
  isHelp: boolean;
  value: any;
  onValue: any;
  isPlain?: boolean;
  maxLen?: undefined | number;
  isCombo?: boolean;
  listId?: string;
  opts?: { v: string; t: string }[];
  isSelect?: boolean;
  isGroup?: boolean;
  isMulti?: boolean;
  noChoice?: string;
  checks?: any;
  isYesno?: boolean;
  yes?: boolean;
  no?: boolean;
  pickYes?: any;
  pickNo?: any;
  isTable?: boolean;
  cols?: any;
  full?: boolean;
  rowsLeft?: string;
  addRow?: any;
  rows?: any[];
}

export interface TypedBodyS {
  tab: string;
  fill: null;
  ans: Record<string, never>;
  errs: Record<string, never>;
  needed: string;
  project: string;
  open: null;
  note: string;
  msg: string;
  cDel: boolean;
  busy: boolean;
  q: string;
  sendErr: string;
  gv: null;
}
export interface TypedBodyS2 {
  d: null;
  sel: null;
  tab: string;
  ptab: string;
  over: number;
  preview: boolean;
  pans: Record<string, never>;
  del: boolean;
  busy: boolean;
  err: string;
  dirty: boolean;
  curl: Record<string, never>;
  allIn: Record<string, never>;
  calls: null;
}

// ---------- IT demands. Admins design forms and publish them; people send demands; a manager approves first when the form asks;
// a team takes the demand, writes to the person and marks it done. The server checks every answer again: this code only helps to fill.
export const DEM = () => S.dem;

export const DEM_ICONS = {
  net: 'Network',
  fw: 'Firewall',
  dns: 'DNS',
  vm: 'Virtual machine',
  app: 'Solution',
  key: 'Account or key',
  db: 'Database',
  disk: 'Storage',
  other: 'Other',
};

export const DEM_INPUTS = ['text', 'long', 'number', 'date', 'list', 'multi', 'yesno', 'table'];

export const demIcon = (k: string): Record<string, boolean> => Object.fromEntries(Object.keys(DEM_ICONS).map((x) => ['i_' + x, x === ((DEM_ICONS as any)[k] ? k : 'other')]));

// The choices of a list from IT Factory data, as the server gives them to this person (routes/demands.py, choices()).
export function demChoices(data: string, of?: any) {
  const byName = (a: any, b: any) => a.t.toLowerCase().localeCompare(b.t.toLowerCase());
  const els = (keep: () => boolean) => S.elements.filter(keep).map((e) => ({ v: e.id, t: e.name }));
  if (data === 'envs') return S.envNames.map((e) => ({ v: e, t: e }));
  if (data === 'servers') return S.servers.map((x) => ({ v: x.id, t: x.f + ', ' + x.env }));
  if (data === 'ahv') {
    const on = new Set(
      BK()
        .clusters.filter((c) => c.on)
        .map((c) => c.id),
    );
    return els(((e: any) => e.kind === 'AHV cluster' && (of !== 'booking' || on.has(e.id))) as any);
  }
  if (data === 'kind') return els(((e: any) => (e.kind || '').toLowerCase() === (of || '').toLowerCase()) as any);
  if (data === 'comps') return els(() => true);
  if (data === 'subnets') return S.subnets.map((x) => ({ v: x.id, t: x.name + ', ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') }));
  if (data === 'projects') return S.projects.map((p) => ({ v: p.id, t: p.title })).sort(byName);
  if (data === 'teams') return S.teams.map((t) => ({ v: t.id, t: t.name })).sort(byName);
  return [];
}

export const demOpts = (f: any) =>
  f.src === 'ado'
    ? demChoices(f.data, f.of)
    : (f.opts || [])
        .map((o: any) => o.trim())
        .filter(Boolean)
        .map((o: any) => ({ v: o, t: o }));

// Whether a field is shown, from its "show when" rule, with the answers of the fields shown above it (as the server decides).
export function demShown(f: any, vis: any) {
  const w = f.when;
  if (!w) return true;
  const v = vis[w.f],
    text = Array.isArray(v) ? v.join(', ') : v === true ? 'yes' : v === false ? 'no' : String(v ?? '');
  if (w.op === 'set') return !!text;
  if (w.op === 'unset') return !text;
  const want = (w.v || '').toLowerCase(),
    same = text.toLowerCase() === want || (Array.isArray(v) && v.some((x: any) => String(x).toLowerCase() === want));
  return w.op === 'is' ? same : !same;
}

export const demEmpty = (f: any, v: any) =>
  v === undefined || v === null || v === '' || (Array.isArray(v) && (f.kind !== 'table' ? !v.length : !v.some((r: any) => Object.values(r).some((x) => String(x).trim()))));

export const demStart = (fields: any) => {
  const a: Record<string, Record<string, never>[]> = {};
  fields.forEach((f: any) => {
    if (f.default !== undefined && f.default !== '') a[f.id] = f.default;
    if (f.kind === 'table') a[f.id] = [{}];
  });
  return a;
};

// The fields as people fill them: one object per field for the templates (the same markup in IT demands and in the admins' preview).
export function demFieldVals(prefix: string, fields: StateField2[], ans: any, set: any, errs: any) {
  const vis: Record<string, any> = {},
    out: any[] = [];
  fields.forEach((f: any) => {
    if (!demShown(f, vis)) return;
    const input = DEM_INPUTS.includes(f.kind),
      v = ans[f.id];
    if (input && !demEmpty(f, v)) vis[f.id] = v;
    const domId = prefix + f.id,
      err = (errs && errs[f.id]) || '',
      helpId = f.help ? domId + '-h' : '',
      errId = err ? domId + '-e' : '';
    const x: XVals = {
      key: f.id,
      domId,
      label: f.label,
      help: input || f.kind === 'heading' ? f.help : '',
      helpId,
      err,
      errId,
      desc: [helpId, errId].filter(Boolean).join(' ') || undefined,
      bad: !!err,
      req: !!f.req,
      optional: input && !f.req,
      ado: f.src === 'ado',
      isHeading: f.kind === 'heading',
      isHelp: f.kind === 'help',
      value: v ?? '',
      onValue: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => set(f.id, e.target.value),
    };
    if (f.kind === 'help') x.help = f.help;
    const opts = ['list', 'multi'].includes(f.kind) ? demOpts(f) : [];
    if (['text', 'long', 'number', 'date'].includes(f.kind) || f.kind === 'list') {
      x.isPlain = true;
      x.maxLen = f.kind === 'text' ? Math.min(200, f.max || 200) : f.kind === 'long' ? Math.min(4000, f.max || 4000) : undefined;
      if (f.kind === 'list' && f.new && f.src !== 'ado') Object.assign(x, { isCombo: true, listId: domId + '-dl', opts });
      else if (f.kind === 'list') Object.assign(x, { isSelect: true, opts: [{ v: '', t: opts.length ? 'Choose…' : 'Nothing to choose from yet' }].concat(opts) });
      else (x as any)['is' + ({ text: 'Text', long: 'Long', number: 'Number', date: 'Date' } as any)[f.kind]] = true;
    }
    if (f.kind === 'multi') {
      const now = Array.isArray(v) ? v : [];
      Object.assign(x, {
        isGroup: true,
        isMulti: true,
        noChoice: opts.length ? '' : 'Nothing to choose from yet.',
        checks: opts.map((o: any, i: number) => ({
          id: domId + '-' + i,
          t: o.t,
          on: now.includes(o.v),
          toggle: () => set(f.id, now.includes(o.v) ? now.filter((y: any) => y !== o.v) : now.concat(o.v)),
        })),
      });
    }
    if (f.kind === 'yesno') Object.assign(x, { isGroup: true, isYesno: true, yes: v === true, no: v === false, pickYes: () => set(f.id, true), pickNo: () => set(f.id, false) });
    if (f.kind === 'table') {
      const rows = Array.isArray(v) && v.length ? v : [{}],
        most = f.rows || 10;
      const setCell = (i: number, col: any, val: any) =>
        set(
          f.id,
          rows.map((r: any, j) => (j === i ? { ...r, [col]: val } : r)),
        );
      Object.assign(x, {
        isGroup: true,
        isTable: true,
        cols: f.cols.map((k: any) => ({ t: k.label })),
        full: rows.length >= most,
        rowsLeft: rows.length + ' of ' + most + ' rows',
        addRow: () => set(f.id, rows.concat({})),
        rows: rows.map((r: any, i) => ({
          aria: 'Remove row ' + (i + 1) + ' of ' + f.label,
          remove: () => set(f.id, rows.length > 1 ? rows.filter((_: any, j) => j !== i) : [{}]),
          cells: f.cols.map((k: any) => ({
            aria: k.label + ', row ' + (i + 1),
            value: r[k.id] ?? '',
            onValue: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setCell(i, k.id, e.target.value),
            isList: k.kind === 'list',
            isInput: k.kind !== 'list',
            mode: k.kind === 'number' ? 'decimal' : 'text',
            opts: [{ v: '', t: '' }].concat((k.opts || []).map((o: any) => ({ v: o, t: o }))),
          })),
        })),
      });
    }
    out.push(x);
  });
  return out;
}

// What is sent: the answers of the fields shown, in the types the server expects. Also the first missing answers, to show them in place.
export function demAnswers(fields: StateField2[], ans: any) {
  const vis: Record<string, any> = {},
    out: Record<string, any> = {},
    errs: Record<string, string> = {};
  fields.forEach((f: any) => {
    if (!demShown(f, vis) || !DEM_INPUTS.includes(f.kind)) return;
    let v = ans[f.id];
    if (f.kind === 'table') v = (Array.isArray(v) ? v : []).filter((r: any) => Object.values(r).some((x) => String(x).trim()));
    if (typeof v === 'string') v = v.trim();
    if (demEmpty(f, v)) {
      if (f.req) errs[f.id] = 'This answer is needed.';
      return;
    }
    vis[f.id] = v;
    out[f.id] = v;
  });
  return { out, errs };
}

// the steps of a run or a test, for the page: not sent in a dry run is neither a success nor a failure
export const runSteps = (list: StateStep[]) =>
  (list || []).map((x: any) => ({
    name: x.name,
    result: (x.result || '').replace(/\.$/, ''),
    mark: x.dry === 'not sent' ? '–' : x.ok ? '✓' : '✕',
    fg: x.dry === 'not sent' ? '#55607f' : x.ok ? '#14532d' : '#7a1712',
    keptText: Object.entries(x.kept || {})
      .map(([k, v]) => k + ' = ' + v)
      .join(', '),
    req: x.req || '',
    answer: x.answer || '',
  }));

// an account typed for one run or test: what the server needs, and the example under the user name
export const typedBody = (s: any, pre: string) => {
  const typed = s[pre + 'Sign'] === 'typed';
  return { typed, kind: s[pre + 'Kind'] || 'directory', login: typed ? (s[pre + 'Login'] || '').trim() : '', password: typed ? s[pre + 'Pass'] || '' : '' };
};

export const typedPh = (kind: string): string => {
  if (kind === 'local') return 'admin';
  const id = String(me() || '')
    .split('|')
    .pop();
  return id!.includes('@') ? (id as any) : (id || 'jeremie.moreau') + '@emeagso2026.local';
};

export const SA_SITES = 4;
