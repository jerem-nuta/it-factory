import { accName } from '../core/accounts';
import { Shell } from '../app/Shell';
import { Icon } from '../core/icons';
import { Fragment } from 'react';
import { act } from '../core/api';
import { form, pickFile, saveFrom } from '../core/browser';
import { byName } from '../core/comps';
import { DAY, dateField, dateText, day0, dayN, fromIso, fromMdy, isoDay, isoText } from '../core/dates';
import { gName } from '../core/nets';
import { Base } from '../core/page';
import { S, me, readOnly, roToast, set, short, toast } from '../core/state';
import { linkName, teamName } from '../core/teams';
import type { Note } from '../core/journal';
import { CardNews, Journal, JournalFacts, MyDay } from '../journal';
import type { AccountsGone, StateFile, StateLog, StateUrl } from '../core/answers';
import type { ChangeEvent } from 'react';
import type { Project } from '../core/answers';

export interface ProjectsState {
  who: string;
  team: string;
  status: string;
  open: null | string;
  form: any;
  add: any;
  aq: string;
  del: boolean;
  busy: boolean;
  lName: string;
  lUrl: string;
  flName: string;
  flUrl: string;
  obj: null | string;
  ed: null | string;
  fv: { start?: string; est?: string; due?: string };
  why2: string;
  cal: any;
  calM: number;
  typed: any;
}

export interface EndIsoX {
  s0: number;
  d0: number;
  e0: number;
  id: string;
  title: string;
  why: string;
  owner: { u?: string; t?: string };
  ownerName: string;
  admin: string;
  adminName: string;
  start: string;
  due: string;
  status: string;
  objective: string;
  critical: boolean;
  firm: string;
  links: string[];
  past: string[];
  log: StateLog[];
  urls: StateUrl[];
  files: StateFile[];
  notes: Note[];
  older: number;
  canChange: boolean;
}

export interface IsLateX {
  s0: number;
  d0: number;
  e0: number;
  id: string;
  title: string;
  why: string;
  owner: { u?: string; t?: string };
  ownerName: string;
  admin: string;
  adminName: string;
  start: string;
  due: string;
  status: string;
  objective: string;
  critical: boolean;
  firm: string;
  links: string[];
  past: string[];
  log: StateLog[];
  urls: StateUrl[];
  files: StateFile[];
  notes: Note[];
  older: number;
  canChange: boolean;
}

export interface StOfX {
  s0: number;
  d0: number;
  e0: number;
  id: string;
  title: string;
  why: string;
  owner: { u?: string; t?: string };
  ownerName: string;
  admin: string;
  adminName: string;
  start: string;
  due: string;
  status: string;
  objective: string;
  critical: boolean;
  firm: string;
  links: string[];
  past: string[];
  log: StateLog[];
  urls: StateUrl[];
  files: StateFile[];
  notes: Note[];
  older: number;
  canChange: boolean;
}

export interface IsMineX {
  s0: number;
  d0: number;
  e0: number;
  id: string;
  title: string;
  why: string;
  owner: { u?: string; t?: string };
  ownerName: string;
  admin: string;
  adminName: string;
  start: string;
  due: string;
  status: string;
  objective: string;
  critical: boolean;
  firm: string;
  links: string[];
  past: string[];
  log: StateLog[];
  urls: StateUrl[];
  files: StateFile[];
  notes: Note[];
  older: number;
  canChange: boolean;
}

export const personName = (id: undefined | string) => S.persons.find((x) => x.id === id)?.name || short(id as any);

export const PSTATUS: any = {
  todo: ['To do', '#eef1f8', '#3b4566', '#8a94b3'],
  doing: ['In progress', '#e3e9ff', '#1c34b8', '#2346e8'],
  wait: ['Waiting', '#fff1cc', '#6b4100', '#d99a00'],
  done: ['Done', '#d8f3e6', '#07452f', '#1d8a5c'],
  late: ['Late', '#fde0dd', '#7c0d14', '#b3161f'],
};

export const endIso = (x: IsMineX | StOfX | IsLateX | Project | EndIsoX) => (x.critical ? x.firm : x.due);
// a critical project ends at its due date, others at their estimated due date
export const isLate = (x: IsMineX | StOfX | IsLateX) => x.status !== 'done' && fromIso(endIso(x)) < day0() - DAY / 2;

export const projEnd = (x: IsMineX) => (x.critical ? 'Due ' + isoText(x.firm) : 'Estimated ' + isoText(x.due));

export const pClock = (ms: number) => {
  const at = new Date(ms).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return isoDay(ms) === isoDay(Date.now()) ? at : dateText(ms) + ', ' + at;
};

export const fsize = (n: number) => (n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' KB' : (n / 1048576).toFixed(1) + ' MB');

export const TOOLS = [
  [/(^|\.)lucid\.app$|(^|\.)lucidchart\.com$/, 'Lucidchart'],
  [/(^|\.)atlassian\.net$|confluence/, 'Confluence'],
  [/(^|\.)sharepoint\.com$/, 'SharePoint'],
  [/(^|\.)diagrams\.net$|(^|\.)draw\.io$/, 'draw.io'],
  [/(^|\.)miro\.com$/, 'Miro'],
  [/^docs\.google\.com$/, 'Google Docs'],
];

export const hostText = (url: string) => {
  let host = '';
  try {
    host = new URL(url).host;
  } catch (e) {
    return '';
  }
  const tool = TOOLS.find(([re]) => (re as any).test(host));
  return tool ? tool[1] + ', ' + host : host;
};

export const okUrl = (u: string) => /^https?:\/\/[^\s/]+\.[^\s]*$/.test(u);

export const FILE_TYPES = '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.vsd,.vsdx,.drawio,.png,.jpg,.jpeg,.svg,.txt,.md,.csv,.sh,.yaml,.yml';

export const stOf = (x: IsMineX | StOfX) => {
  const k = isLate(x) ? 'late' : x.status,
    v = PSTATUS[k];
  return { name: k === 'late' ? 'Late, ' + PSTATUS[x.status][0].toLowerCase() : v[0], bg: v[1], fg: v[2], bar: v[3] };
};

export const ownerName = (x: IsMineX | StOfX) => (x.owner.t ? teamName(x.owner.t) || 'A deleted team' : x.ownerName || personName(x.owner.u));

export const initials = (n: string) =>
  n
    .split(/[\s,]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('');

export const isMine = (x: IsMineX) => x.owner.u === me() || x.admin === me() || (x.past || []).includes(me()) || (!!x.owner.t && S.myTeams.includes(x.owner.t));

// ---------- projects: cards on a timeline, vertical or horizontal
export class Projects extends Base<ProjectsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: ProjectsState = {
    who: 'all',
    team: '',
    status: 'open',
    open: S.projOpen,
    form: null,
    add: null,
    aq: '',
    del: false,
    busy: false,
    lName: '',
    lUrl: '',
    flName: '',
    flUrl: '',
    obj: null,
    ed: null,
    fv: {},
    why2: '',
    cal: null,
    calM: 0,
    typed: {},
  };
  componentDidMount() {
    S.projOpen = null;
  }
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      view = S.prefs.projects || 'v',
      guard = (f: (() => void) | (() => Promise<void>) | (() => Promise<AccountsGone | null>)) => () => (readOnly() ? roToast() : f());
    const all = S.projects.map((x) => ({ ...x, s0: fromIso(x.start), d0: fromIso(x.due), e0: fromIso(endIso(x)) })); // e0: the end, due date of a critical project
    const shown = all.filter((x) => (s.who === 'all' || isMine(x)) && (!s.team || x.owner.t === s.team) && (s.status === 'all' || (s.status === 'open' ? x.status !== 'done' : x.status === s.status)));
    const openP = (x: IsMineX) => () => this.setState({ open: x.id, add: null, aq: '', del: false, obj: null, ed: null, cal: null, typed: {} });
    const cardOf = (x: IsMineX) => ({
      title: x.title,
      sub: ownerName(x) + (x.owner.t ? ', team' : ''),
      ini: initials(ownerName(x)),
      st: stOf(x),
      crit: !!x.critical,
      news: { notes: x.notes, done: x.status === 'done' },
      links: x.links.map(linkName),
      al: x.title + ', ' + ownerName(x) + ', ' + stOf(x).name + (x.critical ? ', critical' : '') + ', ' + projEnd(x).toLowerCase(),
      open: openP(x),
    });
    const byDay: Record<string, any> = {};
    shown
      .slice()
      .sort((a, b) => a.e0 - b.e0)
      .forEach((x) => {
        (byDay[endIso(x)] = byDay[endIso(x)] || []).push(x);
      });
    const today = isoDay(Date.now());
    const days = Object.entries(byDay).map(([k, xs]) => ({
      label: dateText(xs[0].e0) + (k === today ? ', today' : ''),
      sub: xs.length + (xs.length === 1 ? ' project' : ' projects'),
      dot: k === today ? '#2346e8' : k < today ? '#8a94b3' : '#55607f',
      fill: k === today ? '#2346e8' : '#ffffff',
      cards: xs.map(cardOf),
    }));
    const lo = Math.min(dayN(-3), ...shown.map((x) => x.s0)),
      hi = Math.max(lo + 14 * DAY, dayN(4), ...shown.map((x) => x.e0 + DAY)),
      pct = (ms: number) => (((ms - lo) / (hi - lo)) * 100).toFixed(2) + '%';
    const n = Math.round((hi - lo) / DAY),
      step = Math.max(1, Math.ceil(n / 7)),
      ticks = [];
    for (let i = 0; i < n; i += step) {
      const ms = lo + i * DAY;
      ticks.push({ left: pct(ms), label: dateText(ms).slice(0, 5), fg: isoDay(ms) === today ? '#2346e8' : '#55607f', fw: isoDay(ms) === today ? 700 : 400 });
    }
    const bars = shown
      .slice()
      .sort((a, b) => a.s0 - b.s0 || a.e0 - b.e0)
      .map((x) => ({
        ...cardOf(x),
        sub: ownerName(x) + ', ' + stOf(x).name.toLowerCase() + (x.critical ? ', critical, due ' + isoText(x.firm) : ''),
        left: pct(x.s0),
        width: (((x.e0 + DAY - x.s0) / (hi - lo)) * 100).toFixed(2) + '%',
        bg: stOf(x).bar,
      }));
    const mineWait = S.preqs.filter((r) => r.status === 'wait' && r.who === me()).length;
    const base = {
      listing: !s.open && !s.form,
      opened: !!s.open,
      creating: !!s.form,
      teamOpts: S.teams.slice().sort(byName),
      who: s.who,
      team: s.team,
      status: s.status,
      onWho: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ who: e.target.value }),
      onTeam: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ team: e.target.value }),
      onStatus: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ status: e.target.value }),
      subtitle: admin ? 'Everyone sees the projects. Admins create them; people ask for them in Approvals.' : 'Everyone sees the projects. To start one, ask: an admin answers in Approvals.',
      views: [
        ['v', 'Vertical'],
        ['h', 'Horizontal'],
        ['d', 'My day'],
      ].map(([k, name]) => ({
        name,
        on: view === k,
        bg: view === k ? '#ffffff' : 'transparent',
        fw: view === k ? 600 : 500,
        pick: () => {
          if (view !== k) {
            S.prefs = { ...S.prefs, projects: k };
            set({});
            act('PUT', '/api/me/prefs', { projects: k });
          }
        },
      })),
      addLabel: admin ? 'New project' : 'Ask for a project',
      add: guard(() =>
        this.setState({
          form: { title: '', why: '', objective: '', start: isoDay(dayN(0)), due: isoDay(dayN(7)), links: [], urls: [], files: [] },
          add: null,
          aq: '',
          cal: null,
          typed: {},
          flName: '',
          flUrl: '',
        }),
      ),
      myWait: mineWait ? 'You asked for ' + (mineWait === 1 ? 'a project' : mineWait + ' projects') + '. An admin answers in Approvals.' : '',
      myday: view === 'd',
      dayOf: all.map((x) => ({ id: x.id, title: x.title, notes: x.notes, mine: isMine(x), can: x.canChange })),
      vertical: view === 'v' && shown.length > 0,
      horizontal: view === 'h' && shown.length > 0,
      days,
      ticks,
      bars,
      todayLeft: dayN(0) >= lo && dayN(0) <= hi ? pct(dayN(0)) : '',
      none: shown.length || view === 'd' ? '' : S.projects.length ? 'No project matches these filters.' : admin ? 'No project yet. Create the first one.' : 'No project yet. Ask for the first one.',
    };
    const x = s.open && all.find((v) => v.id === s.open);
    if (s.open && !x) setTimeout(() => this.setState({ open: null }));
    let p: Record<string, any> = {},
      cg: Record<
        string,
        {
          open: boolean;
          hint: string;
          canCreate: boolean;
          createLabel: string;
          none: boolean;
          toggle: () => void;
          opts: { pick: () => void; id: string; name: string; sub: string }[];
          create: () => void;
        }
      > = {},
      giveHelp = '';
    if (x) {
      const can = x.canChange,
        mine = S.persons.find((v) => v.id === me()),
        dir = mine ? mine.dir : '';
      const people = S.persons
        .filter((v) => (dir === 'local' || v.dir === dir) && v.id !== x.owner.u && v.dir !== 'local')
        .map((v) => ({ id: 'u|' + v.id, name: v.name, sub: 'Person, ' + short(v.id) }));
      const teams = S.teams.filter((v) => v.id !== x.owner.t).map((v) => ({ id: 't|' + v.id, name: v.name, sub: 'Team' + (v.groups.length ? ', ' + v.groups.map(gName).join(', ') : '') }));
      cg = this.combo('cg', teams.concat(people), async (id) => {
        if (readOnly()) return roToast();
        const [kind, k] = [id.slice(0, 1), id.slice(2)],
          to = kind === 't' ? 'the team ' + teamName(k) : personName(k),
          still = !admin && !(kind === 't' ? S.myTeams.includes(k) : k === me());
        if (await act('POST', `/api/projects/${x.id}/give`, { to: id }, still ? 'Given to ' + to + '. You still see it, but cannot change it.' : 'Given to ' + to)) this.setState({ add: null });
      }) as any;
      giveHelp = 'People who signed in at least once, or a team. ' + (admin ? 'As an admin, you can still change it afterwards.' : 'After that, you still see it, but cannot change it.');
      const at = `/api/projects/${x.id}`,
        mgr = S.manager;
      const dt = (() => {
        // dates: start and estimated due by the owner and admins; the due date of a critical project by managers
        const ed: any = s.ed,
          fv: any = s.fv,
          ms = (k: string) => fromIso(fv[k] || ''),
          ty = s.typed || {},
          typing = ['start', 'est', 'due'].some((n) => ty[n] !== undefined && isNaN(fromMdy(ty[n])));
        const ask = S.dreqs.find((r) => r.pid === x.id && r.status === 'wait'),
          close = () => this.setState({ ed: null, cal: null, typed: {}, why2: '' });
        const open = (kind: string, vals: { start?: string; est?: string; due?: string }) => guard(() => this.setState({ ed: kind, fv: vals, cal: null, typed: {}, why2: '' }));
        const field = (k: string, label: string) => dateField(this, k, label, fv[k] || '', (v) => this.setState((z: any) => ({ fv: { ...z.fv, [k]: v } })));
        const ST = (
          {
            dates: ['Change dates', 'Save the dates'],
            firm: ['Change the due date', 'Save the due date'],
            ask: ['Ask to change the due date', 'Send to the managers'],
            mark: ['Mark as critical', 'Mark as critical'],
            unmark: ['No longer critical', 'Remove the critical mark'],
          } as any
        )[ed] || ['', ''];
        const f0 = fromIso(x.firm),
          st = ed === 'dates' ? ms('start') : x.s0,
          due = ms('due'),
          est = ms('est');
        const err = typing
          ? 'Enter the dates as MM/DD/YYYY.'
          : ed === 'dates' && est < st
            ? 'The estimated due date is before the start.'
            : ['firm', 'ask', 'mark'].includes(ed as any) && due < x.s0
              ? 'The due date is before the start, ' + dateText(x.s0) + '.'
              : ed === 'dates' && x.critical && f0 < st
                ? 'The start is after the due date, ' + dateText(f0) + '.'
                : '';
        const help =
          (
            {
              dates: x.critical ? 'The due date, ' + dateText(f0) + ', stays: only a manager changes it.' : 'Everyone who follows this project sees the change in its history.',
              firm: 'As a manager, you change it at once. Now ' + dateText(f0) + '.',
              ask: 'Now ' + dateText(f0) + '. A manager agrees or refuses in Approvals.',
              mark: 'A critical project has a due date that only managers change. Its estimated due date, ' + dateText(x.d0) + ', stays.',
              unmark: 'The due date, ' + (x.firm ? dateText(f0) : '') + ', is removed; the estimated due date, ' + dateText(x.d0) + ', stays.',
            } as any
          )[ed] || '';
        const same = ed === 'dates' ? isoDay(st) === x.start && isoDay(est) === x.due : ['firm', 'ask'].includes(ed as any) && isoDay(due) === x.firm;
        const bad = ed === 'dates' ? isNaN(st) || isNaN(est) : ['firm', 'ask', 'mark'].includes(ed as any) ? isNaN(due) : false;
        const save = guard(async () => {
          this.setState({ busy: true });
          let r = null;
          if (ed === 'dates') r = await act('PUT', at + '/dates', { start: isoDay(st), due: isoDay(est) }, 'Dates saved');
          if (ed === 'firm') r = await act('PUT', at + '/firm', { firm: isoDay(due) }, 'Due date moved to ' + dateText(due));
          if (ed === 'mark') r = await act('PUT', at + '/critical', { critical: true, firm: isoDay(due) }, 'Marked as critical');
          if (ed === 'unmark') r = await act('PUT', at + '/critical', { critical: false }, 'No longer critical');
          if (ed === 'ask') r = await act('POST', at + '/due-requests', { firm: isoDay(due), why: s.why2.trim() }, 'Sent to the managers');
          this.setState({ busy: false });
          if (r) close();
        });
        return {
          critical: !!x.critical,
          canDates: x.canChange && !ed,
          canFirm: mgr && x.critical && !ed,
          canAskFirm: !mgr && x.canChange && x.critical && !ask && !ed,
          canMark: mgr && !x.critical && !ed,
          canUnmark: mgr && x.critical && !ed,
          edDates: ed === 'dates',
          edFirm: ed === 'firm',
          edAsk: ed === 'ask',
          edMark: ed === 'mark',
          edUnmark: ed === 'unmark',
          openDates: open('dates', { start: x.start, est: x.due }),
          openFirm: open('firm', { due: x.firm }),
          openAsk: open('ask', { due: x.firm }),
          openMark: open('mark', { due: x.due }),
          openUnmark: open('unmark', {}),
          ed: !!ed,
          edTitle: ST[0],
          edLabel: ST[1],
          edStart: ed === 'dates',
          edEst: ed === 'dates',
          edDue: ['firm', 'ask', 'mark'].includes(ed as any),
          edWhy: ed === 'ask',
          why2: s.why2,
          onWhy2: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ why2: e.target.value.slice(0, 100) }),
          fStart: field('start', 'Start'),
          fEst: field('est', 'Estimated due date'),
          fDue: field('due', 'Due date'),
          edHelp: help,
          edErr: err,
          edCant: bad || !!err || same || s.busy || (ed === 'ask' && !s.why2.trim()),
          edSave: save,
          edCancel: close,
          pending: ask ? 'Waiting for a manager: ' + ask.whoName + ' asks to move the due date to ' + isoText(ask.new) + '.' : '',
          canCancelAsk: !!ask && ask.who === me(),
          cancelAsk: guard(() => act('POST', `/api/due-requests/${ask?.id}/cancel`, undefined, 'Request cancelled')),
          dates: 'Start ' + dateText(x.s0) + '\nEstimated due ' + dateText(x.d0) + (x.critical ? '\nDue ' + dateText(f0) + ', critical' : '') + (isLate(x) ? '\nLate' : ''),
        };
      })();
      p = {
        ...dt,
        id: x.id,
        notes: x.notes,
        older: x.older,
        title: x.title,
        why: x.why,
        st: stOf(x),
        owner: ownerName(x),
        ownerSub: x.owner.t ? 'Team' : 'Person',
        ini: initials(ownerName(x)),
        admin: x.adminName,
        objective: x.objective || '',
        objSection: !!x.objective || can,
        objShow: !!x.objective && s.obj === null,
        objNone: !x.objective && s.obj === null,
        canObj: can && s.obj === null,
        objEditing: s.obj !== null,
        objText: s.obj || '',
        onObj: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ obj: e.target.value.slice(0, 500) }),
        objLeft: 'Up to 500 characters: ' + (500 - (s.obj || '').length) + ' left.',
        objOpen: guard(() => this.setState({ obj: x.objective || '' })),
        objCancel: () => this.setState({ obj: null }),
        objCant: !(s.obj || '').trim() || (s.obj || '').trim() === (x.objective || ''),
        objSave: guard(async () => {
          if (await act('PUT', at + '/objective', { objective: s.obj!.trim() }, 'Objective saved')) this.setState({ obj: null });
        }),
        can,
        cant: !can,
        status: x.status,
        onStatus: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
          if (readOnly()) return roToast();
          const v = e.target.value;
          act('PUT', `/api/projects/${x.id}/status`, { status: v }, 'Moved to ' + PSTATUS[v][0]);
        },
        away:
          !can && (x.past || []).includes(me())
            ? 'You gave this project away. You still see it, but cannot change it.'
            : !can
              ? 'Only ' + ownerName(x) + ' and the admins can change this project.'
              : '',
        links: x.links.map((k) => ({
          name: linkName(k),
          acc: k.startsWith('a|'),
          text: !k.startsWith('a|'),
          go: () => {
            S.sel = k.slice(2);
          },
        })),
        noLinks: !x.links.length,
        log: x.log
          .slice()
          .reverse()
          .map((l) => ({ when: pClock(l.at), text: l.text })),
        canDel: admin,
        admin_: admin,
        urls: (x.urls || []).map((l) => {
          const host = hostText(l.url);
          return {
            name: l.name,
            url: l.url,
            host,
            can,
            rl: 'Remove the link ' + l.name,
            remove: guard(() => act('DELETE', `/api/projects/${x.id}/links/${l.id}`, undefined, 'Link removed')),
          };
        }),
        files: (x.files || []).map((f) => ({
          name: f.name,
          dl: 'Download ' + f.name,
          sub: fsize(f.size) + ', ' + f.byName + ', ' + pClock(f.at),
          can,
          rf: 'Remove the file ' + f.name,
          get: () => saveFrom('GET', `/api/projects/${x.id}/files/${f.id}`),
          remove: guard(() => act('DELETE', `/api/projects/${x.id}/files/${f.id}`, undefined, 'File removed')),
        })),
        noUrls: !(x.urls || []).length && !(x.files || []).length,
        lName: s.lName,
        onLName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ lName: e.target.value }),
        lUrl: s.lUrl,
        onLUrl: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ lUrl: e.target.value.trim() }),
        cantLink: !s.lName.trim() || !/^https?:\/\/\S+$/.test(s.lUrl),
        addLink: guard(async () => {
          if (await act('POST', `/api/projects/${x.id}/links`, { name: s.lName.trim(), url: s.lUrl }, 'Link added')) this.setState({ lName: '', lUrl: '' });
        }),
        addFile: guard(async () => {
          const f = await pickFile(FILE_TYPES);
          if (!f) return;
          if (f.size > 10485760) return toast('This file is larger than 10 MB.');
          act('POST', `/api/projects/${x.id}/files`, form({ file: f }), 'File added');
        }),
      };
    }
    const f = s.form,
      upf = (o: { start: string } | { due: string }) => this.setState({ form: { ...f, ...o } });
    let fv: Record<string, any> = {};
    if (f) {
      const st = fromIso(f.start),
        du = fromIso(f.due),
        ty = s.typed || {},
        err =
          isNaN(st) || isNaN(du) || ['start', 'due'].some((n) => ty[n] !== undefined && isNaN(fromMdy(ty[n])))
            ? 'Enter both dates as MM/DD/YYYY.'
            : du < st
              ? 'The estimated due date is before the start.'
              : '';
      const opts = S.accounts
        .map((a) => ({ id: 'a|' + a.id, name: accName(a), sub: 'Account' + (a.desc ? ', ' + a.desc : '') }))
        .concat(S.servers.map((v) => ({ id: 's|' + v.id, name: v.f, sub: 'Server, ' + v.env })))
        .filter((o) => !f.links.includes(o.id));
      fv = {
        formTitle: admin ? 'New project' : 'Ask for a project',
        formHelp: admin
          ? 'You will be its owner and its admin. You can give it to someone else afterwards.'
          : 'An admin answers in Approvals. If they agree, the project starts with you as its owner.',
        fName: f.title,
        onFName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upf({ title: e.target.value } as any),
        fWhy: f.why,
        onFWhy: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upf({ why: e.target.value.slice(0, 100) } as any),
        whyLeft: 'Up to 100 characters: ' + (100 - f.why.length) + ' left.',
        fObj: f.objective,
        onFObj: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upf({ objective: e.target.value.slice(0, 500) } as any),
        objLeft: 'What the project must achieve, and how you know it is done. Up to 500 characters: ' + (500 - f.objective.length) + ' left.',
        fs: dateField(this, 'start', 'Start', f.start, (v) => upf({ start: v })),
        fd: dateField(this, 'due', 'Estimated due date', f.due, (v) => upf({ due: v })),
        fUrls: f.urls.map((l: any) => ({
          name: l.name,
          host: hostText(l.url),
          rl: 'Remove the link ' + l.name,
          remove: () => upf({ urls: f.urls.filter((v: any) => v !== l) } as any),
        })),
        fFiles: f.files.map((v: any) => ({
          name: v.name,
          sub: fsize(v.size),
          rf: 'Remove the file ' + v.name,
          remove: () => upf({ files: f.files.filter((z: any) => z !== v) } as any),
        })),
        fLName: s.flName,
        onFLName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ flName: e.target.value }),
        fLUrl: s.flUrl,
        onFLUrl: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ flUrl: e.target.value.trim() }),
        fLinkErr: s.flUrl && !okUrl(s.flUrl) ? 'Enter an address that starts with https:// or http://.' : '',
        fCantLink: !s.flName.trim() || !okUrl(s.flUrl) || f.urls.length >= 20,
        fAddLink: () => {
          upf({ urls: f.urls.concat({ name: s.flName.trim(), url: s.flUrl }) } as any);
          this.setState({ flName: '', flUrl: '' });
        },
        fAddFile: async () => {
          const v = await pickFile(FILE_TYPES);
          if (!v) return;
          if (v.size > 10485760) return toast('This file is larger than 10 MB.');
          if (f.files.length >= 20) return toast('Up to 20 files.');
          this.setState((z: any) => ({ form: { ...z.form, files: z.form.files.concat(v) } }));
        },
        fLinks: f.links.map((k: any) => ({ name: linkName(k), label: 'Remove ' + linkName(k), remove: () => upf({ links: f.links.filter((v: any) => v !== k) } as any) })),
        cl: this.combo('cl', opts, (id) => upf({ links: f.links.concat(id) } as any)),
        formErr: f.title.trim() && f.why.trim() && f.objective.trim() ? err : '',
        cantSend: !f.title.trim() || !f.why.trim() || !f.objective.trim() || !!err || s.busy,
        sendLabel: admin ? 'Create project' : 'Send the request',
        cancel: () => this.setState({ form: null, cal: null, typed: {} }),
        send: guard(async () => {
          this.setState({ busy: true });
          const body = { title: f.title.trim(), why: f.why.trim(), objective: f.objective.trim(), start: f.start, due: f.due, links: f.links, urls: f.urls };
          const r = await act('POST', admin ? '/api/projects' : '/api/project-requests', body, f.files.length ? '' : admin ? 'Project created' : 'Request sent');
          if (r && f.files.length) {
            // the files go one by one, once the project or the request exists
            let n = 0;
            for (const v of f.files) if (await act('POST', (admin ? '/api/projects/' : '/api/project-requests/') + r.id + '/files', form({ file: v }))) n++;
            toast((admin ? 'Project created' : 'Request sent') + (n === f.files.length ? '' : '. ' + (f.files.length - n) + ' file' + (f.files.length - n === 1 ? ' was' : 's were') + ' not added.'));
          }
          this.setState((r ? { form: null, busy: false, open: admin ? r.id : null, cal: null, typed: {} } : { busy: false }) as any);
        }),
      };
    }
    return {
      ...base,
      ...fv,
      p,
      cg,
      giveHelp,
      back: () => this.setState({ open: null, del: false, ed: null, obj: null, cal: null, typed: {} }),
      delLabel: s.del ? 'Click again to delete' : 'Delete project',
      del: guard(async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', `/api/projects/${s.open}`, undefined, 'Project deleted')) this.setState({ open: null, del: false });
      }),
    };
  }
}

// ---------- what the page shows
function View(v: any) {
  return (
    <Shell area="user" page="Projects" v={v as any}>
      <div className="body">
        {v.listing ? (
          <>
            <div className="row wrap top gap-16">
              <div style={{ flex: '1 1 360px' }}>
                <h1 className="h1">Projects</h1>
                <p className="m-0 muted" style={{ marginTop: '6px' }}>
                  {v.subtitle}
                </p>
              </div>
              <div className="row wrap middle gap-8">
                <div role="group" aria-label="View" className="inline-row gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', flexWrap: 'wrap' }}>
                  {v.views?.map((v_: any, i: any) =>
                    ((v) => (
                      <button
                        key={i}
                        type="button"
                        aria-pressed={v?.on}
                        onClick={v?.pick}
                        style={{
                          minHeight: '40px',
                          padding: '0 16px',
                          border: '0',
                          borderRadius: '10px',
                          background: v?.bg,
                          color: '#101a3a',
                          fontWeight: v?.fw,
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {v?.name}
                      </button>
                    ))({ ...v, ...v_ }),
                  )}
                </div>
                <button type="button" onClick={v.add} className="btn main" style={{ textDecoration: 'none' }}>
                  <Icon name="plus" />
                  {v.addLabel}
                </button>
              </div>
            </div>
            {v.myWait ? (
              <div className="row gap-12 ink" style={{ padding: '12px 16px', borderRadius: '12px', background: '#e3e9ff' }}>
                <Icon name="clock" />
                <div className="min-0 break">
                  {v.myWait} <a href="#Approvals">See Approvals</a>
                </div>
              </div>
            ) : null}
            {v.myday ? <MyDay projects={v.dayOf} /> : null}
            <div className="row wrap gap-12" hidden={v.myday} style={v.myday ? { display: 'none' } : undefined}>
              <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                <label htmlFor="pf1" className="w-500">
                  Show
                </label>
                <select id="pf1" value={v.who} onChange={v.onWho} className="field">
                  <option value="all">All projects</option>
                  <option value="mine">Mine and my teams</option>
                </select>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                <label htmlFor="pf2" className="w-500">
                  Team
                </label>
                <select id="pf2" value={v.team} onChange={v.onTeam} className="field">
                  <option value="">All teams</option>
                  {v.teamOpts?.map((o: any, i: any) => (
                    <option key={i} value={o?.id}>
                      {o?.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                <label htmlFor="pf3" className="w-500">
                  Status
                </label>
                <select id="pf3" value={v.status} onChange={v.onStatus} className="field">
                  <option value="open">Not done</option>
                  <option value="all">All, with done</option>
                  <option value="todo">To do</option>
                  <option value="doing">In progress</option>
                  <option value="wait">Waiting</option>
                  <option value="done">Done</option>
                </select>
              </div>
            </div>
            {v.vertical ? (
              <div className="col" style={{ gap: '22px', paddingLeft: '6px' }}>
                {v.days?.map((d: any, i: any) => (
                  <section key={i} aria-label={d?.label} className="col gap-10" style={{ position: 'relative', padding: '0 0 8px 26px', borderLeft: '2px solid #dce1ee' }}>
                    <span
                      aria-hidden="true"
                      style={{
                        position: 'absolute',
                        left: '-8px',
                        top: '6px',
                        width: '10px',
                        height: '10px',
                        borderRadius: '50%',
                        border: `2px solid ${d?.dot ?? ''}`,
                        background: d?.fill,
                      }}
                    />
                    <h2 className="h2">
                      {d?.label} <span className="w-400 fs-15 muted">{d?.sub}</span>
                    </h2>
                    <div className="gap-12" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(250px, 1fr))' }}>
                      {d?.cards?.map((c: any, i: number) => (
                        <button
                          key={i}
                          type="button"
                          onClick={c?.open}
                          aria-label={c?.al}
                          className="col gap-10 ink left"
                          style={{
                            alignItems: 'stretch',
                            padding: '14px 16px',
                            borderRadius: '16px',
                            border: '1px solid #dce1ee',
                            background: '#ffffff',
                            lineHeight: '1.35',
                          }}
                        >
                          <span className="row middle gap-12">
                            <span
                              aria-hidden="true"
                              className="fixed-size inline-row middle centered ink fs-14 w-700"
                              style={{ width: '36px', height: '36px', borderRadius: '50%', background: '#e3e9ff' }}
                            >
                              {c?.ini}
                            </span>
                            <span className="min-0">
                              <span className="block w-600 break">{c?.title}</span>
                              <span className="block fs-14 muted">{c?.sub}</span>
                            </span>
                          </span>
                          <CardNews {...c.news} />
                          <span className="row wrap gap-6">
                            {c?.crit ? (
                              <span className="inline-row middle gap-4 fs-14 w-700" style={{ minHeight: '28px', padding: '0 10px', borderRadius: '8px', background: '#fde0dd', color: '#7c0d14' }}>
                                Critical
                              </span>
                            ) : null}
                            <span
                              style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                minHeight: '28px',
                                padding: '0 10px',
                                borderRadius: '8px',
                                fontSize: '14px',
                                fontWeight: '600',
                                background: c?.st?.bg,
                                color: c?.st?.fg,
                              }}
                            >
                              {c?.st?.name}
                            </span>
                            {c?.links?.map((l: any, i: number) => (
                              <span key={i} className="inline-row middle ink fs-14" style={{ minHeight: '30px', padding: '0 10px', borderRadius: '8px', background: '#eef1f8' }}>
                                {l}
                              </span>
                            ))}
                          </span>
                        </button>
                      ))}
                    </div>
                  </section>
                ))}
              </div>
            ) : null}
            {v.horizontal ? (
              <div className="scroll-x">
                <div style={{ minWidth: '620px' }}>
                  <div aria-hidden="true" style={{ position: 'relative', height: '26px', borderBottom: '1px solid #dce1ee' }}>
                    {v.ticks?.map((t: any, i: any) => (
                      <span
                        key={i}
                        style={{
                          position: 'absolute',
                          left: t?.left,
                          paddingLeft: '4px',
                          borderLeft: '1px solid #dce1ee',
                          fontSize: '13px',
                          color: t?.fg,
                          fontWeight: t?.fw,
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {t?.label}
                      </span>
                    ))}
                  </div>
                  <div style={{ position: 'relative' }}>
                    {v.todayLeft ? <span aria-hidden="true" style={{ position: 'absolute', top: '0', bottom: '0', left: v.todayLeft, borderLeft: '2px solid #2346e8' }} /> : null}
                    {v.bars?.map((b: any, i: any) => (
                      <div key={i} style={{ padding: '10px 0', borderBottom: '1px solid #dce1ee' }}>
                        <button type="button" onClick={b?.open} aria-label={b?.al} className="block ink left" style={{ width: '100%', padding: '0', border: '0', background: 'transparent' }}>
                          <span style={{ display: 'block', paddingLeft: b?.left, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                            <span className="w-600" style={{ position: 'relative', paddingRight: '6px', background: '#ffffff' }}>
                              {b?.title} <span className="w-400 muted">{b?.sub}</span>
                            </span>
                          </span>
                          <span className="block" style={{ position: 'relative', height: '14px', marginTop: '6px' }}>
                            <span
                              style={{
                                position: 'absolute',
                                top: '0',
                                bottom: '0',
                                left: b?.left,
                                width: b?.width,
                                minWidth: '10px',
                                borderRadius: '7px',
                                background: b?.bg,
                              }}
                            />
                          </span>
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : null}
            {v.none ? <p className="m-0 muted">{v.none}</p> : null}
          </>
        ) : null}
        {v.opened ? (
          <>
            <div>
              <button
                type="button"
                onClick={v.back}
                className="inline-row middle gap-6 accent w-600"
                style={{ minHeight: '40px', padding: '0 10px 0 4px', border: '0', borderRadius: '10px', background: 'transparent' }}
              >
                <Icon name="chevron-left" />
                All projects
              </button>
            </div>
            <div className="row wrap top" style={{ gap: '12px 16px' }}>
              <div className="min-0" style={{ flex: '1 1 380px' }}>
                <h1 className="h1 break">{v.p?.title}</h1>
                <p className="m-0 muted break" style={{ marginTop: '6px' }}>
                  {v.p?.why}
                </p>
              </div>
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  minHeight: '28px',
                  padding: '0 10px',
                  borderRadius: '8px',
                  fontSize: '14px',
                  fontWeight: '600',
                  background: v.p?.st?.bg,
                  color: v.p?.st?.fg,
                }}
              >
                {v.p?.st?.name}
              </span>
              {v.p?.critical ? (
                <span className="inline-row middle gap-4 fs-14 w-700" style={{ minHeight: '28px', padding: '0 10px', borderRadius: '8px', background: '#fde0dd', color: '#7c0d14' }}>
                  <Icon name="flag" size={16} />
                  Critical
                </span>
              ) : null}
            </div>
            {v.p?.away ? (
              <div className="row gap-12 ink" style={{ padding: '12px 16px', borderRadius: '12px', background: '#e3e9ff' }}>
                <Icon name="lock" />
                <div className="min-0 break">{v.p?.away}</div>
              </div>
            ) : null}
            <JournalFacts notes={v.p?.notes || []} />
            <Journal key={v.p?.id} pid={v.p?.id} notes={v.p?.notes || []} older={v.p?.older || 0} can={!!v.p?.can} admin={!!v.p?.admin_} />
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                gap: '20px 28px',
                padding: '20px',
                borderRadius: '16px',
                border: '1px solid #dce1ee',
              }}
            >
              <div className="col gap-4 min-0">
                <span className="fs-14 muted">Owner</span>
                <div className="break">
                  <div className="row middle gap-10">
                    <span aria-hidden="true" className="fixed-size inline-row middle centered ink fs-14 w-700" style={{ width: '36px', height: '36px', borderRadius: '50%', background: '#e3e9ff' }}>
                      {v.p?.ini}
                    </span>
                    <span>
                      <span className="block w-600">{v.p?.owner}</span>
                      <span className="block fs-14 muted">{v.p?.ownerSub}</span>
                    </span>
                  </div>
                </div>
              </div>
              <div className="col gap-4 min-0">
                <span className="fs-14 muted">Admin of the project</span>
                <div className="break">{v.p?.admin}</div>
              </div>
              <div className="col gap-4 min-0">
                <span className="fs-14 muted">Dates</span>
                <div className="break pre-line">{v.p?.dates}</div>
                {v.p?.canDates ? (
                  <button
                    type="button"
                    onClick={v.p?.openDates}
                    aria-expanded={v.p?.edDates}
                    className="inline-row middle gap-6 accent w-600"
                    style={{ alignSelf: 'flex-start', minHeight: '40px', padding: '0', border: '0', background: 'transparent' }}
                  >
                    <Icon name="calendar" size={18} />
                    Change dates
                  </button>
                ) : null}
                {v.p?.canFirm ? (
                  <button
                    type="button"
                    onClick={v.p?.openFirm}
                    aria-expanded={v.p?.edFirm}
                    className="inline-row middle gap-6 accent w-600"
                    style={{ alignSelf: 'flex-start', minHeight: '40px', padding: '0', border: '0', background: 'transparent' }}
                  >
                    <Icon name="calendar" size={18} />
                    Change due date
                  </button>
                ) : null}
                {v.p?.canAskFirm ? (
                  <button
                    type="button"
                    onClick={v.p?.openAsk}
                    aria-expanded={v.p?.edAsk}
                    className="inline-row middle gap-6 accent w-600"
                    style={{ alignSelf: 'flex-start', minHeight: '40px', padding: '0', border: '0', background: 'transparent' }}
                  >
                    <Icon name="calendar" size={18} />
                    Ask to change the due date
                  </button>
                ) : null}
                {v.p?.canMark ? (
                  <button
                    type="button"
                    onClick={v.p?.openMark}
                    aria-expanded={v.p?.edMark}
                    className="inline-row middle gap-6 accent w-600"
                    style={{ alignSelf: 'flex-start', minHeight: '40px', padding: '0', border: '0', background: 'transparent' }}
                  >
                    <Icon name="flag" size={18} />
                    Mark as critical
                  </button>
                ) : null}
                {v.p?.canUnmark ? (
                  <button
                    type="button"
                    onClick={v.p?.openUnmark}
                    aria-expanded={v.p?.edUnmark}
                    className="inline-row middle gap-6 accent w-600"
                    style={{ alignSelf: 'flex-start', minHeight: '40px', padding: '0', border: '0', background: 'transparent' }}
                  >
                    <Icon name="flag" size={18} />
                    No longer critical
                  </button>
                ) : null}
              </div>
              <div className="col gap-4 min-0">
                {v.p?.can ? (
                  <>
                    <label htmlFor="pst" className="fs-14 muted">
                      Status
                    </label>
                    <select id="pst" value={v.p?.status} onChange={v.p?.onStatus} className="field">
                      <option value="todo">To do</option>
                      <option value="doing">In progress</option>
                      <option value="wait">Waiting</option>
                      <option value="done">Done</option>
                    </select>
                  </>
                ) : null}
                {v.p?.cant ? (
                  <>
                    <span className="fs-14 muted">Status</span>
                    <div>{v.p?.st?.name}</div>
                  </>
                ) : null}
              </div>
            </div>
            {v.p?.pending ? (
              <div className="row gap-12" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fff1cc', color: '#6b4100' }}>
                <Icon name="calendar" />
                <div className="min-0 break">
                  <span>{v.p?.pending}</span>
                  {v.p?.canCancelAsk ? (
                    <button
                      type="button"
                      onClick={v.p?.cancelAsk}
                      className="w-700"
                      style={{ marginLeft: '8px', padding: '0', border: '0', background: 'transparent', color: '#6b4100', textDecoration: 'underline' }}
                    >
                      Cancel my request
                    </button>
                  ) : null}
                </div>
              </div>
            ) : null}
            {v.p?.ed ? (
              <div className="col gap-14" style={{ padding: '20px', borderRadius: '16px', background: '#eef1f8' }}>
                <h2 className="h2">{v.p?.edTitle}</h2>
                <div className="row wrap gap-12 top">
                  {v.p?.edStart ? (
                    <div className="min-0 col gap-6" style={{ flex: '0 1 300px', position: 'relative' }}>
                      <label htmlFor={v.p?.fStart?.id} className="w-500">
                        {v.p?.fStart?.label}
                      </label>
                      <div className="row gap-8">
                        <input
                          id={v.p?.fStart?.id}
                          type="text"
                          inputMode="numeric"
                          autoComplete="off"
                          placeholder="MM/DD/YYYY"
                          maxLength={'10' as any}
                          value={v.p?.fStart?.text}
                          onChange={v.p?.fStart?.onText}
                          className="field"
                        />
                        <button
                          type="button"
                          onClick={v.p?.fStart?.toggle}
                          aria-label={v.p?.fStart?.calLabel}
                          aria-expanded={v.p?.fStart?.open}
                          className="fixed-size inline-row middle centered ink"
                          style={{ width: '46px', height: '46px', padding: '0', border: '1px solid #8a94b3', borderRadius: '12px', background: '#ffffff' }}
                        >
                          <Icon name="calendar" />
                        </button>
                      </div>
                      <span className="fs-14 muted">MM/DD/YYYY</span>
                      {v.p?.fStart?.err ? (
                        <p role="alert" className="m-0 fs-14 bad-user">
                          {v.p?.fStart?.err}
                        </p>
                      ) : null}
                      {v.p?.fStart?.open ? (
                        <div
                          role="dialog"
                          aria-label={`${v.p?.fStart?.label ?? ''}: choose a date`}
                          onKeyDown={v.p?.fStart?.key}
                          className="border-box col gap-10"
                          style={{
                            position: 'absolute',
                            top: '100%',
                            left: '0',
                            zIndex: '5',
                            marginTop: '6px',
                            padding: '14px',
                            width: '310px',
                            borderRadius: '16px',
                            border: '1px solid #dce1ee',
                            background: '#ffffff',
                            boxShadow: '0 12px 32px rgba(16,26,58,0.18)',
                          }}
                        >
                          <div className="row middle between gap-8">
                            <button
                              type="button"
                              onClick={v.p?.fStart?.prev}
                              aria-label="Month before"
                              className="inline-row middle centered ink"
                              style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                            >
                              <Icon name="chevron-left" />
                            </button>
                            <span aria-live="polite" className="w-650">
                              {v.p?.fStart?.month}
                            </span>
                            <button
                              type="button"
                              onClick={v.p?.fStart?.next}
                              aria-label="Month after"
                              className="inline-row middle centered ink"
                              style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                            >
                              <Icon name="chevron-right" />
                            </button>
                          </div>
                          <table role="presentation" style={{ borderCollapse: 'collapse', width: '100%' }}>
                            <thead>
                              <tr>
                                {v.p?.fStart?.heads?.map((w: any, i: number) => (
                                  <th key={i} scope="col" abbr={w?.long} className="w-600 muted" style={{ padding: '4px 0', fontSize: '13px', textAlign: 'center' }}>
                                    {w?.short}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {v.p?.fStart?.weeks?.map((wk: any, i: number) => (
                                <tr key={i}>
                                  {wk?.days?.map((c: any, i: number) => (
                                    <td key={i} style={{ padding: '2px', textAlign: 'center' }}>
                                      <button
                                        type="button"
                                        onClick={c?.pick}
                                        aria-label={c?.label}
                                        aria-pressed={c?.on}
                                        style={{
                                          width: '38px',
                                          height: '38px',
                                          padding: '0',
                                          border: c?.bd,
                                          borderRadius: '10px',
                                          background: c?.bg,
                                          color: c?.fg,
                                          fontWeight: c?.fw,
                                          fontSize: '15px',
                                        }}
                                      >
                                        {c?.n}
                                      </button>
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                          <div className="row between middle">
                            <button
                              type="button"
                              onClick={v.p?.fStart?.today}
                              className="accent w-600"
                              style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                            >
                              Today
                            </button>
                            <button
                              type="button"
                              onClick={v.p?.fStart?.toggle}
                              className="ink w-600"
                              style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                            >
                              Close
                            </button>
                          </div>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                  {v.p?.edEst ? (
                    <div className="min-0 col gap-6" style={{ flex: '0 1 300px', position: 'relative' }}>
                      <label htmlFor={v.p?.fEst?.id} className="w-500">
                        {v.p?.fEst?.label}
                      </label>
                      <div className="row gap-8">
                        <input
                          id={v.p?.fEst?.id}
                          type="text"
                          inputMode="numeric"
                          autoComplete="off"
                          placeholder="MM/DD/YYYY"
                          maxLength={'10' as any}
                          value={v.p?.fEst?.text}
                          onChange={v.p?.fEst?.onText}
                          className="field"
                        />
                        <button
                          type="button"
                          onClick={v.p?.fEst?.toggle}
                          aria-label={v.p?.fEst?.calLabel}
                          aria-expanded={v.p?.fEst?.open}
                          className="fixed-size inline-row middle centered ink"
                          style={{ width: '46px', height: '46px', padding: '0', border: '1px solid #8a94b3', borderRadius: '12px', background: '#ffffff' }}
                        >
                          <Icon name="calendar" />
                        </button>
                      </div>
                      <span className="fs-14 muted">MM/DD/YYYY</span>
                      {v.p?.fEst?.err ? (
                        <p role="alert" className="m-0 fs-14 bad-user">
                          {v.p?.fEst?.err}
                        </p>
                      ) : null}
                      {v.p?.fEst?.open ? (
                        <div
                          role="dialog"
                          aria-label={`${v.p?.fEst?.label ?? ''}: choose a date`}
                          onKeyDown={v.p?.fEst?.key}
                          className="border-box col gap-10"
                          style={{
                            position: 'absolute',
                            top: '100%',
                            left: '0',
                            zIndex: '5',
                            marginTop: '6px',
                            padding: '14px',
                            width: '310px',
                            borderRadius: '16px',
                            border: '1px solid #dce1ee',
                            background: '#ffffff',
                            boxShadow: '0 12px 32px rgba(16,26,58,0.18)',
                          }}
                        >
                          <div className="row middle between gap-8">
                            <button
                              type="button"
                              onClick={v.p?.fEst?.prev}
                              aria-label="Month before"
                              className="inline-row middle centered ink"
                              style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                            >
                              <Icon name="chevron-left" />
                            </button>
                            <span aria-live="polite" className="w-650">
                              {v.p?.fEst?.month}
                            </span>
                            <button
                              type="button"
                              onClick={v.p?.fEst?.next}
                              aria-label="Month after"
                              className="inline-row middle centered ink"
                              style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                            >
                              <Icon name="chevron-right" />
                            </button>
                          </div>
                          <table role="presentation" style={{ borderCollapse: 'collapse', width: '100%' }}>
                            <thead>
                              <tr>
                                {v.p?.fEst?.heads?.map((w: any, i: number) => (
                                  <th key={i} scope="col" abbr={w?.long} className="w-600 muted" style={{ padding: '4px 0', fontSize: '13px', textAlign: 'center' }}>
                                    {w?.short}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {v.p?.fEst?.weeks?.map((wk: any, i: number) => (
                                <tr key={i}>
                                  {wk?.days?.map((c: any, i: number) => (
                                    <td key={i} style={{ padding: '2px', textAlign: 'center' }}>
                                      <button
                                        type="button"
                                        onClick={c?.pick}
                                        aria-label={c?.label}
                                        aria-pressed={c?.on}
                                        style={{
                                          width: '38px',
                                          height: '38px',
                                          padding: '0',
                                          border: c?.bd,
                                          borderRadius: '10px',
                                          background: c?.bg,
                                          color: c?.fg,
                                          fontWeight: c?.fw,
                                          fontSize: '15px',
                                        }}
                                      >
                                        {c?.n}
                                      </button>
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                          <div className="row between middle">
                            <button
                              type="button"
                              onClick={v.p?.fEst?.today}
                              className="accent w-600"
                              style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                            >
                              Today
                            </button>
                            <button
                              type="button"
                              onClick={v.p?.fEst?.toggle}
                              className="ink w-600"
                              style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                            >
                              Close
                            </button>
                          </div>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                  {v.p?.edDue ? (
                    <div className="min-0 col gap-6" style={{ flex: '0 1 300px', position: 'relative' }}>
                      <label htmlFor={v.p?.fDue?.id} className="w-500">
                        {v.p?.fDue?.label}
                      </label>
                      <div className="row gap-8">
                        <input
                          id={v.p?.fDue?.id}
                          type="text"
                          inputMode="numeric"
                          autoComplete="off"
                          placeholder="MM/DD/YYYY"
                          maxLength={'10' as any}
                          value={v.p?.fDue?.text}
                          onChange={v.p?.fDue?.onText}
                          className="field"
                        />
                        <button
                          type="button"
                          onClick={v.p?.fDue?.toggle}
                          aria-label={v.p?.fDue?.calLabel}
                          aria-expanded={v.p?.fDue?.open}
                          className="fixed-size inline-row middle centered ink"
                          style={{ width: '46px', height: '46px', padding: '0', border: '1px solid #8a94b3', borderRadius: '12px', background: '#ffffff' }}
                        >
                          <Icon name="calendar" />
                        </button>
                      </div>
                      <span className="fs-14 muted">MM/DD/YYYY</span>
                      {v.p?.fDue?.err ? (
                        <p role="alert" className="m-0 fs-14 bad-user">
                          {v.p?.fDue?.err}
                        </p>
                      ) : null}
                      {v.p?.fDue?.open ? (
                        <div
                          role="dialog"
                          aria-label={`${v.p?.fDue?.label ?? ''}: choose a date`}
                          onKeyDown={v.p?.fDue?.key}
                          className="border-box col gap-10"
                          style={{
                            position: 'absolute',
                            top: '100%',
                            left: '0',
                            zIndex: '5',
                            marginTop: '6px',
                            padding: '14px',
                            width: '310px',
                            borderRadius: '16px',
                            border: '1px solid #dce1ee',
                            background: '#ffffff',
                            boxShadow: '0 12px 32px rgba(16,26,58,0.18)',
                          }}
                        >
                          <div className="row middle between gap-8">
                            <button
                              type="button"
                              onClick={v.p?.fDue?.prev}
                              aria-label="Month before"
                              className="inline-row middle centered ink"
                              style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                            >
                              <Icon name="chevron-left" />
                            </button>
                            <span aria-live="polite" className="w-650">
                              {v.p?.fDue?.month}
                            </span>
                            <button
                              type="button"
                              onClick={v.p?.fDue?.next}
                              aria-label="Month after"
                              className="inline-row middle centered ink"
                              style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                            >
                              <Icon name="chevron-right" />
                            </button>
                          </div>
                          <table role="presentation" style={{ borderCollapse: 'collapse', width: '100%' }}>
                            <thead>
                              <tr>
                                {v.p?.fDue?.heads?.map((w: any, i: number) => (
                                  <th key={i} scope="col" abbr={w?.long} className="w-600 muted" style={{ padding: '4px 0', fontSize: '13px', textAlign: 'center' }}>
                                    {w?.short}
                                  </th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {v.p?.fDue?.weeks?.map((wk: any, i: number) => (
                                <tr key={i}>
                                  {wk?.days?.map((c: any, i: number) => (
                                    <td key={i} style={{ padding: '2px', textAlign: 'center' }}>
                                      <button
                                        type="button"
                                        onClick={c?.pick}
                                        aria-label={c?.label}
                                        aria-pressed={c?.on}
                                        style={{
                                          width: '38px',
                                          height: '38px',
                                          padding: '0',
                                          border: c?.bd,
                                          borderRadius: '10px',
                                          background: c?.bg,
                                          color: c?.fg,
                                          fontWeight: c?.fw,
                                          fontSize: '15px',
                                        }}
                                      >
                                        {c?.n}
                                      </button>
                                    </td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                          <div className="row between middle">
                            <button
                              type="button"
                              onClick={v.p?.fDue?.today}
                              className="accent w-600"
                              style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                            >
                              Today
                            </button>
                            <button
                              type="button"
                              onClick={v.p?.fDue?.toggle}
                              className="ink w-600"
                              style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                            >
                              Close
                            </button>
                          </div>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </div>
                {v.p?.edWhy ? (
                  <div className="col gap-6" style={{ maxWidth: '640px' }}>
                    <label htmlFor="edw" className="w-500">
                      Why
                    </label>
                    <input id="edw" type="text" autoComplete="off" value={v.p?.why2} onChange={v.p?.onWhy2} maxLength={'100' as any} className="field" />
                  </div>
                ) : null}
                <p className="m-0 muted">{v.p?.edHelp}</p>
                {v.p?.edErr ? (
                  <p role="alert" className="m-0 fs-15 bad-user">
                    {v.p?.edErr}
                  </p>
                ) : null}
                <div className="row wrap gap-12">
                  <button type="button" onClick={v.p?.edSave} disabled={v.p?.edCant} className="btn main" style={{ textDecoration: 'none' }}>
                    {v.p?.edLabel}
                  </button>
                  <button type="button" onClick={v.p?.edCancel} className="btn" style={{ textDecoration: 'none' }}>
                    Cancel
                  </button>
                </div>
              </div>
            ) : null}
            {v.p?.objSection ? (
              <section className="col gap-10 min-0">
                <div className="row wrap middle" style={{ gap: '8px 16px' }}>
                  <h2 className="h2">Objective</h2>
                  {v.p?.canObj ? (
                    <button
                      type="button"
                      onClick={v.p?.objOpen}
                      aria-label="Edit the objective"
                      className="inline-row middle accent w-600"
                      style={{ minHeight: '40px', padding: '0', border: '0', background: 'transparent' }}
                    >
                      Edit
                    </button>
                  ) : null}
                </div>
                {v.p?.objShow ? (
                  <p className="m-0 break" style={{ whiteSpace: 'pre-wrap', lineHeight: '1.55' }}>
                    {v.p?.objective}
                  </p>
                ) : null}
                {v.p?.objNone ? <p className="m-0 muted">No objective yet.</p> : null}
                {v.p?.objEditing ? (
                  <div className="col gap-10" style={{ maxWidth: '640px' }}>
                    <label htmlFor="pobj" className="w-500">
                      Objective
                    </label>
                    <textarea
                      id="pobj"
                      rows={'5' as any}
                      value={v.p?.objText}
                      onChange={v.p?.onObj}
                      maxLength={'500' as any}
                      aria-describedby="pobj-n"
                      className="border-box same-font ink"
                      style={{
                        width: '100%',
                        minHeight: '46px',
                        background: '#ffffff',
                        border: '1px solid #8a94b3',
                        borderRadius: '12px',
                        padding: '10px 14px',
                        lineHeight: '1.5',
                        resize: 'vertical',
                      }}
                    />
                    <span id="pobj-n" className="fs-14 muted">
                      {v.p?.objLeft}
                    </span>
                    <div className="row wrap gap-12">
                      <button type="button" onClick={v.p?.objSave} disabled={v.p?.objCant} className="btn main" style={{ textDecoration: 'none' }}>
                        Save the objective
                      </button>
                      <button type="button" onClick={v.p?.objCancel} className="btn" style={{ textDecoration: 'none' }}>
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : null}
              </section>
            ) : null}
            <section className="col gap-16 min-0">
              <h2 className="h2">What it touches</h2>
              <div className="row wrap gap-8">
                {v.p?.links?.map((l: any, i: number) => (
                  <Fragment key={i}>
                    {l?.acc ? (
                      <a
                        href="#Main"
                        onClick={l?.go}
                        className="inline-row middle fs-14 accent w-600"
                        style={{ padding: '0 10px', borderRadius: '8px', background: '#eef1f8', minHeight: '40px', textDecoration: 'none' }}
                      >
                        {l?.name}
                      </a>
                    ) : null}
                    {l?.text ? (
                      <span className="inline-row middle ink fs-14" style={{ padding: '0 10px', borderRadius: '8px', background: '#eef1f8', minHeight: '40px' }}>
                        {l?.name}
                      </span>
                    ) : null}
                  </Fragment>
                ))}
                {v.p?.noLinks ? <p className="m-0 muted">Nothing linked.</p> : null}
              </div>
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Links and files</h2>
              <div className="col gap-8">
                {v.p?.urls?.map((l: any, i: number) => (
                  <div key={i} className="row wrap middle" style={{ gap: '8px 12px', padding: '8px 12px', borderRadius: '12px', background: '#eef1f8' }}>
                    <span className="accent row">
                      <Icon name="link" size={18} />
                    </span>
                    <a href={l?.url} target="_blank" rel="noopener noreferrer" className="min-0 w-600 accent break" style={{ flex: '1 1 200px' }}>
                      {l?.name}
                    </a>
                    <span className="fs-14 muted break">{l?.host}</span>
                    {l?.can ? (
                      <button
                        type="button"
                        onClick={l?.remove}
                        aria-label={l?.rl}
                        className="inline-row middle centered gap-8 w-600 border-box bad"
                        style={{
                          minHeight: '40px',
                          padding: '0 14px',
                          borderRadius: '12px',
                          textDecoration: 'none',
                          border: '1px solid #e0a19b',
                          background: '#ffffff',
                        }}
                      >
                        Remove
                      </button>
                    ) : null}
                  </div>
                ))}
                {v.p?.files?.map((f: any, i: number) => (
                  <div key={i} className="row wrap middle" style={{ gap: '8px 12px', padding: '8px 12px', borderRadius: '12px', background: '#eef1f8' }}>
                    <span className="muted row">
                      <Icon name="file" size={18} />
                    </span>
                    <button
                      type="button"
                      onClick={f?.get}
                      aria-label={f?.dl}
                      className="min-0 accent w-600 left break"
                      style={{ flex: '1 1 200px', padding: '0', border: '0', background: 'transparent' }}
                    >
                      {f?.name}
                    </button>
                    <span className="fs-14 muted">{f?.sub}</span>
                    {f?.can ? (
                      <button
                        type="button"
                        onClick={f?.remove}
                        aria-label={f?.rf}
                        className="inline-row middle centered gap-8 w-600 border-box bad"
                        style={{
                          minHeight: '40px',
                          padding: '0 14px',
                          borderRadius: '12px',
                          textDecoration: 'none',
                          border: '1px solid #e0a19b',
                          background: '#ffffff',
                        }}
                      >
                        Remove
                      </button>
                    ) : null}
                  </div>
                ))}
                {v.p?.noUrls ? <p className="m-0 muted">No link or file yet.</p> : null}
              </div>
              {v.p?.can ? (
                <>
                  <div className="row wrap bottom gap-12">
                    <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                      <label htmlFor="lkn" className="w-500">
                        Link name
                      </label>
                      <input id="lkn" type="text" autoComplete="off" value={v.p?.lName} onChange={v.p?.onLName} maxLength={'80' as any} className="field" />
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '2 1 260px' }}>
                      <label htmlFor="lku" className="w-500">
                        Address
                      </label>
                      <input id="lku" type="text" autoComplete="off" value={v.p?.lUrl} onChange={v.p?.onLUrl} maxLength={'500' as any} placeholder="https://" className="field" />
                    </div>
                    <button type="button" onClick={v.p?.addLink} disabled={v.p?.cantLink} className="btn" style={{ textDecoration: 'none' }}>
                      Add the link
                    </button>
                    <button type="button" onClick={v.p?.addFile} className="btn" style={{ textDecoration: 'none' }}>
                      <Icon name="plus" />
                      Add a file
                    </button>
                  </div>
                  <span className="fs-14 muted">
                    Documents and diagrams up to 10 MB: PDF, Word, Excel, PowerPoint, Visio, draw.io, PNG, JPG, SVG, text. Files are always downloaded, never opened here.
                  </span>
                </>
              ) : null}
            </section>
            {v.p?.can ? (
              <div className="col top gap-8">
                <button type="button" onClick={v.cg?.toggle as any} aria-expanded={v.cg?.open} className="btn" style={{ textDecoration: 'none' }}>
                  <Icon name="arrow-right" />
                  Give to someone else
                </button>
                {v.cg?.open ? (
                  <div className="panel" style={{ maxWidth: '520px' }}>
                    <label htmlFor="cg-q" className="w-500 fs-15">
                      Find a person or a team
                    </label>
                    <input id="cg-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                    <div role="group" aria-label="Suggestions" className="col gap-2">
                      {(v.cg?.opts as any)?.map((o: any, i: number) => (
                        <button key={i} type="button" onClick={o?.pick} className="suggestion">
                          <span className="accent row">
                            <Icon name="arrow-right" size={18} />
                          </span>
                          <span className="min-0">
                            <span className="block w-600">{o?.name}</span>
                            <span className="block fs-14 muted">{o?.sub}</span>
                          </span>
                        </button>
                      ))}
                      {v.cg?.none ? <p className="m-0 muted fs-15">Nothing matches.</p> : null}
                    </div>
                    <span className="fs-14 muted">{v.giveHelp}</span>
                  </div>
                ) : null}
              </div>
            ) : null}
            <section className="col gap-16 min-0">
              <h2 className="h2">History</h2>
              <ol className="m-0 col" style={{ padding: '0', listStyle: 'none', gap: '0' }}>
                {v.p?.log?.map((l: any, i: number) => (
                  <li key={i} className="row wrap" style={{ gap: '4px 16px', padding: '10px 0', borderBottom: '1px solid #dce1ee' }}>
                    <span className="muted fs-15" style={{ flex: '0 0 170px' }}>
                      {l?.when}
                    </span>
                    <span style={{ flex: '1 1 260px' }}>{l?.text}</span>
                  </li>
                ))}
              </ol>
            </section>
            {v.p?.canDel ? (
              <div style={{ borderTop: '1px solid #dce1ee', paddingTop: '24px' }}>
                <button type="button" onClick={v.del} className="btn danger" style={{ textDecoration: 'none' }}>
                  {v.delLabel}
                </button>
              </div>
            ) : null}
          </>
        ) : null}
        {v.creating ? (
          <>
            <div>
              <h1 className="h1">{v.formTitle}</h1>
              <p className="m-0 muted" style={{ marginTop: '6px' }}>
                {v.formHelp}
              </p>
            </div>
            <div className="col" style={{ gap: '22px', maxWidth: '640px' }}>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="pn" className="w-500">
                  Name
                </label>
                <input id="pn" type="text" autoComplete="off" value={v.fName} onChange={v.onFName} maxLength={'80' as any} className="field" />
              </div>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="pw" className="w-500">
                  Why
                </label>
                <input id="pw" type="text" autoComplete="off" value={v.fWhy} onChange={v.onFWhy} maxLength={'100' as any} aria-describedby="pw-n" className="field" />
                <span id="pw-n" className="fs-14 muted">
                  {v.whyLeft}
                </span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="po" className="w-500">
                  Objective
                </label>
                <textarea
                  id="po"
                  rows={'5' as any}
                  value={v.fObj}
                  onChange={v.onFObj}
                  maxLength={'500' as any}
                  aria-describedby="po-n"
                  className="border-box same-font ink"
                  style={{
                    width: '100%',
                    minHeight: '46px',
                    background: '#ffffff',
                    border: '1px solid #8a94b3',
                    borderRadius: '12px',
                    padding: '10px 14px',
                    lineHeight: '1.5',
                    resize: 'vertical',
                  }}
                />
                <span id="po-n" className="fs-14 muted">
                  {v.objLeft}
                </span>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px', position: 'relative' }}>
                  <label htmlFor={v.fs?.id} className="w-500">
                    {v.fs?.label}
                  </label>
                  <div className="row gap-8">
                    <input
                      id={v.fs?.id}
                      type="text"
                      inputMode="numeric"
                      autoComplete="off"
                      placeholder="MM/DD/YYYY"
                      maxLength={'10' as any}
                      value={v.fs?.text}
                      onChange={v.fs?.onText}
                      className="field"
                    />
                    <button
                      type="button"
                      onClick={v.fs?.toggle}
                      aria-label={v.fs?.calLabel}
                      aria-expanded={v.fs?.open}
                      className="fixed-size inline-row middle centered ink"
                      style={{ width: '46px', height: '46px', padding: '0', border: '1px solid #8a94b3', borderRadius: '12px', background: '#ffffff' }}
                    >
                      <Icon name="calendar" />
                    </button>
                  </div>
                  <span className="fs-14 muted">MM/DD/YYYY</span>
                  {v.fs?.err ? (
                    <p role="alert" className="m-0 fs-14 bad-user">
                      {v.fs?.err}
                    </p>
                  ) : null}
                  {v.fs?.open ? (
                    <div
                      role="dialog"
                      aria-label={`${v.fs?.label ?? ''}: choose a date`}
                      onKeyDown={v.fs?.key}
                      className="border-box col gap-10"
                      style={{
                        position: 'absolute',
                        top: '100%',
                        left: '0',
                        zIndex: '5',
                        marginTop: '6px',
                        padding: '14px',
                        width: '310px',
                        borderRadius: '16px',
                        border: '1px solid #dce1ee',
                        background: '#ffffff',
                        boxShadow: '0 12px 32px rgba(16,26,58,0.18)',
                      }}
                    >
                      <div className="row middle between gap-8">
                        <button
                          type="button"
                          onClick={v.fs?.prev}
                          aria-label="Month before"
                          className="inline-row middle centered ink"
                          style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                        >
                          <Icon name="chevron-left" />
                        </button>
                        <span aria-live="polite" className="w-650">
                          {v.fs?.month}
                        </span>
                        <button
                          type="button"
                          onClick={v.fs?.next}
                          aria-label="Month after"
                          className="inline-row middle centered ink"
                          style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                        >
                          <Icon name="chevron-right" />
                        </button>
                      </div>
                      <table role="presentation" style={{ borderCollapse: 'collapse', width: '100%' }}>
                        <thead>
                          <tr>
                            {v.fs?.heads?.map((w: any, i: number) => (
                              <th key={i} scope="col" abbr={w?.long} className="w-600 muted" style={{ padding: '4px 0', fontSize: '13px', textAlign: 'center' }}>
                                {w?.short}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {v.fs?.weeks?.map((wk: any, i: number) => (
                            <tr key={i}>
                              {wk?.days?.map((c: any, i: number) => (
                                <td key={i} style={{ padding: '2px', textAlign: 'center' }}>
                                  <button
                                    type="button"
                                    onClick={c?.pick}
                                    aria-label={c?.label}
                                    aria-pressed={c?.on}
                                    style={{
                                      width: '38px',
                                      height: '38px',
                                      padding: '0',
                                      border: c?.bd,
                                      borderRadius: '10px',
                                      background: c?.bg,
                                      color: c?.fg,
                                      fontWeight: c?.fw,
                                      fontSize: '15px',
                                    }}
                                  >
                                    {c?.n}
                                  </button>
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      <div className="row between middle">
                        <button
                          type="button"
                          onClick={v.fs?.today}
                          className="accent w-600"
                          style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                        >
                          Today
                        </button>
                        <button
                          type="button"
                          onClick={v.fs?.toggle}
                          className="ink w-600"
                          style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                        >
                          Close
                        </button>
                      </div>
                    </div>
                  ) : null}
                </div>
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px', position: 'relative' }}>
                  <label htmlFor={v.fd?.id} className="w-500">
                    {v.fd?.label}
                  </label>
                  <div className="row gap-8">
                    <input
                      id={v.fd?.id}
                      type="text"
                      inputMode="numeric"
                      autoComplete="off"
                      placeholder="MM/DD/YYYY"
                      maxLength={'10' as any}
                      value={v.fd?.text}
                      onChange={v.fd?.onText}
                      className="field"
                    />
                    <button
                      type="button"
                      onClick={v.fd?.toggle}
                      aria-label={v.fd?.calLabel}
                      aria-expanded={v.fd?.open}
                      className="fixed-size inline-row middle centered ink"
                      style={{ width: '46px', height: '46px', padding: '0', border: '1px solid #8a94b3', borderRadius: '12px', background: '#ffffff' }}
                    >
                      <Icon name="calendar" />
                    </button>
                  </div>
                  <span className="fs-14 muted">MM/DD/YYYY</span>
                  {v.fd?.err ? (
                    <p role="alert" className="m-0 fs-14 bad-user">
                      {v.fd?.err}
                    </p>
                  ) : null}
                  {v.fd?.open ? (
                    <div
                      role="dialog"
                      aria-label={`${v.fd?.label ?? ''}: choose a date`}
                      onKeyDown={v.fd?.key}
                      className="border-box col gap-10"
                      style={{
                        position: 'absolute',
                        top: '100%',
                        left: '0',
                        zIndex: '5',
                        marginTop: '6px',
                        padding: '14px',
                        width: '310px',
                        borderRadius: '16px',
                        border: '1px solid #dce1ee',
                        background: '#ffffff',
                        boxShadow: '0 12px 32px rgba(16,26,58,0.18)',
                      }}
                    >
                      <div className="row middle between gap-8">
                        <button
                          type="button"
                          onClick={v.fd?.prev}
                          aria-label="Month before"
                          className="inline-row middle centered ink"
                          style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                        >
                          <Icon name="chevron-left" />
                        </button>
                        <span aria-live="polite" className="w-650">
                          {v.fd?.month}
                        </span>
                        <button
                          type="button"
                          onClick={v.fd?.next}
                          aria-label="Month after"
                          className="inline-row middle centered ink"
                          style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                        >
                          <Icon name="chevron-right" />
                        </button>
                      </div>
                      <table role="presentation" style={{ borderCollapse: 'collapse', width: '100%' }}>
                        <thead>
                          <tr>
                            {v.fd?.heads?.map((w: any, i: number) => (
                              <th key={i} scope="col" abbr={w?.long} className="w-600 muted" style={{ padding: '4px 0', fontSize: '13px', textAlign: 'center' }}>
                                {w?.short}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {v.fd?.weeks?.map((wk: any, i: number) => (
                            <tr key={i}>
                              {wk?.days?.map((c: any, i: number) => (
                                <td key={i} style={{ padding: '2px', textAlign: 'center' }}>
                                  <button
                                    type="button"
                                    onClick={c?.pick}
                                    aria-label={c?.label}
                                    aria-pressed={c?.on}
                                    style={{
                                      width: '38px',
                                      height: '38px',
                                      padding: '0',
                                      border: c?.bd,
                                      borderRadius: '10px',
                                      background: c?.bg,
                                      color: c?.fg,
                                      fontWeight: c?.fw,
                                      fontSize: '15px',
                                    }}
                                  >
                                    {c?.n}
                                  </button>
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      <div className="row between middle">
                        <button
                          type="button"
                          onClick={v.fd?.today}
                          className="accent w-600"
                          style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                        >
                          Today
                        </button>
                        <button
                          type="button"
                          onClick={v.fd?.toggle}
                          className="ink w-600"
                          style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                        >
                          Close
                        </button>
                      </div>
                    </div>
                  ) : null}
                </div>
              </div>
              <div className="col gap-8">
                <span className="w-500">Accounts and servers it touches</span>
                <div className="row wrap gap-8">
                  {v.fLinks?.map((x: any, i: number) => (
                    <button
                      key={i}
                      type="button"
                      onClick={x?.remove}
                      aria-label={x?.label}
                      className="inline-row middle gap-8 border-box ink fs-15"
                      style={{ minHeight: '44px', padding: '0 12px', border: '0', borderRadius: '10px', background: '#e3e9ff' }}
                    >
                      {x?.name}
                      <Icon name="close" size={16} />
                    </button>
                  ))}
                  <button type="button" aria-label="Add an account or a server" aria-expanded={v.cl?.open} onClick={v.cl?.toggle} className="icon-btn">
                    <Icon name="plus" />
                  </button>
                </div>
                {v.cl?.open ? (
                  <div className="panel">
                    <label htmlFor="cl-q" className="w-500 fs-15">
                      Find an account or a server
                    </label>
                    <input id="cl-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                    <div role="group" aria-label="Suggestions" className="col gap-2">
                      {v.cl?.opts?.map((o: any, i: number) => (
                        <button key={i} type="button" onClick={o?.pick} className="suggestion">
                          <span className="accent row">
                            <Icon name="plus" size={18} />
                          </span>
                          <span className="min-0">
                            <span className="block w-600 break">{o?.name}</span>
                            <span className="block fs-14 muted">{o?.sub}</span>
                          </span>
                        </button>
                      ))}
                      {v.cl?.none ? (
                        <p className="m-0 muted fs-15">
                          {'Nothing matches. '}
                          {v.cl?.hint}
                        </p>
                      ) : null}
                    </div>
                  </div>
                ) : null}
              </div>
              <div className="col gap-10">
                <span className="w-500">Documents and links</span>
                {v.fUrls?.map((l: any, i: number) => (
                  <div key={i} className="row wrap middle" style={{ gap: '8px 12px', padding: '8px 12px', borderRadius: '12px', background: '#eef1f8' }}>
                    <span className="accent row">
                      <Icon name="link" size={18} />
                    </span>
                    <span className="min-0 break" style={{ flex: '1 1 200px' }}>
                      <span className="block w-600">{l?.name}</span>
                      <span className="block fs-14 muted">{l?.host}</span>
                    </span>
                    <button
                      type="button"
                      onClick={l?.remove}
                      aria-label={l?.rl}
                      className="inline-row middle gap-6 bad w-600"
                      style={{ minHeight: '40px', padding: '0 12px', border: '1px solid #e0a19b', borderRadius: '10px', background: '#ffffff' }}
                    >
                      Remove
                    </button>
                  </div>
                ))}
                {v.fFiles?.map((f: any, i: number) => (
                  <div key={i} className="row wrap middle" style={{ gap: '8px 12px', padding: '8px 12px', borderRadius: '12px', background: '#eef1f8' }}>
                    <span className="muted row">
                      <Icon name="file" size={18} />
                    </span>
                    <span className="min-0 break" style={{ flex: '1 1 200px' }}>
                      <span className="block w-600">{f?.name}</span>
                      <span className="block fs-14 muted">{f?.sub}</span>
                    </span>
                    <button
                      type="button"
                      onClick={f?.remove}
                      aria-label={f?.rf}
                      className="inline-row middle gap-6 bad w-600"
                      style={{ minHeight: '40px', padding: '0 12px', border: '1px solid #e0a19b', borderRadius: '10px', background: '#ffffff' }}
                    >
                      Remove
                    </button>
                  </div>
                ))}
                <div className="row wrap bottom gap-12">
                  <div className="min-0 col gap-6" style={{ flex: '1 1 160px' }}>
                    <label htmlFor="fkn" className="w-500">
                      Link name
                    </label>
                    <input id="fkn" type="text" autoComplete="off" value={v.fLName} onChange={v.onFLName} maxLength={'80' as any} placeholder="Network diagram" className="field" />
                  </div>
                  <div className="min-0 col gap-6" style={{ flex: '2 1 240px' }}>
                    <label htmlFor="fku" className="w-500">
                      Address
                    </label>
                    <input id="fku" type="text" autoComplete="off" value={v.fLUrl} onChange={v.onFLUrl} maxLength={'500' as any} placeholder="https://lucid.app/…" className="field" />
                  </div>
                  <button type="button" onClick={v.fAddLink} disabled={v.fCantLink} className="btn" style={{ textDecoration: 'none' }}>
                    Add the link
                  </button>
                  <button type="button" onClick={v.fAddFile} className="btn" style={{ textDecoration: 'none' }}>
                    <Icon name="plus" />
                    Add a file
                  </button>
                </div>
                {v.fLinkErr ? (
                  <p role="alert" className="m-0 fs-14 bad-user">
                    {v.fLinkErr}
                  </p>
                ) : null}
                <span className="fs-14 muted">
                  Links to documents kept elsewhere, such as Lucidchart, Confluence, SharePoint or draw.io: http or https only. Files up to 10 MB each: PDF, Word, Excel, PowerPoint, Visio, draw.io,
                  PNG, JPG, SVG, text.
                </span>
              </div>
              {v.formErr ? (
                <p role="alert" className="m-0 bad-user fs-15">
                  {v.formErr}
                </p>
              ) : null}
              <div className="row wrap gap-8" style={{ borderTop: '1px solid #dce1ee', paddingTop: '24px' }}>
                <button type="button" onClick={v.send} disabled={v.cantSend} className="btn main" style={{ textDecoration: 'none' }}>
                  {v.sendLabel}
                </button>
                <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
                  Cancel
                </button>
              </div>
            </div>
          </>
        ) : null}
      </div>
    </Shell>
  );
}
