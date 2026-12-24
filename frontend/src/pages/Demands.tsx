import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import { CleanAsks } from '../cleanasks';
import { AdResetBox } from '../adreset';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { Fragment } from 'react';
import { act, call, load } from '../core/api';
import { demWhen, isoText } from '../core/dates';
import { DEM, demAnswers, demChoices, demFieldVals, demIcon, demStart, runSteps, typedBody, typedPh } from '../core/demands';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S, nOf, readOnly, roToast, set, toast, uniq } from '../core/state';
import { andList } from '../core/teams';
import type { Demand } from '../core/answers';
import type { ChangeEvent } from 'react';
import type { AccountsGone } from '../core/answers';
import type { DemandsSubnets } from '../core/answers';

export interface DemandsGv {
  id: string;
  data: DemandsSubnets;
  pick: string;
  name: string;
  owner: string;
  hand: boolean;
  err: string;
  pr: { [k: string]: boolean };
  pf: string;
  pt: string;
}
export interface DemandsState {
  tab: string;
  fill: null | string;
  ans: any;
  errs: Record<string, string>;
  needed: string;
  project: string;
  open: null | string;
  note: string;
  msg: string;
  cDel: boolean;
  busy: boolean;
  q: string;
  sendErr: string;
  gv: null | DemandsGv | { id: string; data: null; err: string };
  rerun?: string;
  dPass?: string;
  dSign?: string;
  dKind?: any;
  dLogin?: any;
}
export interface OutVals2 {
  tabs: { name: string; on: boolean; bg: string; fw: number; pick: () => void }[];
  tLists: boolean;
  tFill: boolean;
  tOne: boolean;
  back: () => void;
  q: string;
  onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => void;
  tForms?: boolean;
  tList?: boolean;
  cats?: { name: string; forms: { name: string; descr: string; team: string; approve: boolean; time: string; aria: string; pick: () => void }[] }[];
  noForms?: string;
  listName?: undefined | string;
  listNote?: string;
  rows?: any[];
  noRows?: undefined | string;
  fill?: undefined | { name: string; sub: string; after: string };
  items?: any[];
  needed?: undefined | string;
  onNeeded?: any;
  project?: undefined | string;
  onProject?: any;
  projects?: undefined | { v: string; t: string }[];
  busy?: undefined | boolean;
  sendErr?: undefined | string;
  send?: any;
  o?: any;
  note?: undefined | string;
  onNote?: any;
  noNote?: undefined | boolean;
  msg?: undefined | string;
  onMsg?: any;
  noMsg?: undefined | boolean;
  approve?: undefined | (() => void);
  refuse?: undefined | (() => void);
  take?: undefined | (() => void);
  run?: undefined | (() => void);
  dryRun?: undefined | (() => void);
  dVault?: undefined | boolean;
  dTyped?: undefined | boolean;
  pickVault?: undefined | (() => void);
  pickTyped?: undefined | (() => void);
  dKind?: any;
  onKind?: any;
  dLogin?: any;
  dLoginPh?: undefined | string;
  onLogin?: any;
  dPass?: any;
  onPass?: any;
  done?: undefined | (() => void);
  sendMsg?: undefined | (() => void);
  cancelLabel?: undefined | string;
  cancel?: undefined | (() => void);
}

export const DEM_ST: any = {
  wait: ['Waiting for a manager', '#fff4d6', '#4a2f00'],
  todo: ['Waiting for the team', '#e3e9ff', '#1b2f99'],
  doing: ['In progress', '#2346e8', '#ffffff'],
  done: ['Done', '#dff3e4', '#14532d'],
  refused: ['Refused', '#fde2e1', '#7a1712'],
  cancelled: ['Cancelled', '#eef1f8', '#55607f'],
};

export class Demands extends Base<DemandsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: DemandsState = {
    tab: 'forms',
    fill: null,
    ans: {},
    errs: {},
    needed: '',
    project: '',
    open: null,
    note: '',
    msg: '',
    cDel: false,
    busy: false,
    q: '',
    sendErr: '',
    gv: null,
  };
  componentDidMount() {
    if (S.demOpen) {
      this.setState({ open: S.demOpen, tab: 'mine' });
      S.demOpen = null;
    }
  }
  renderVals() {
    const s = this.state,
      D = DEM(),
      admin = S.role === 'Admin',
      guard = (f: () => void) => () => (readOnly() ? roToast() : f());
    const toApprove = D.list.filter((d) => d.canApprove),
      toAnswer = D.list.filter((d) => d.canWork && (d.myTeam || !d.team || admin));
    const views = [
      ['forms', 'Forms'],
      ['mine', 'My demands'],
    ]
      .concat(S.manager || toApprove.length ? [['approve', 'To approve' + (toApprove.length ? ' (' + toApprove.length + ')' : '')]] : [])
      .concat(S.myTeams.length || admin ? [['answer', 'To answer' + (toAnswer.length ? ' (' + toAnswer.length + ')' : '')]] : [])
      .concat(admin ? [['all', 'All']] : []);
    const pickTab = (k: string) => this.setState({ tab: k, fill: null, open: null });
    const out: OutVals2 = {
      tabs: views.map(([k, name]) => ({
        name,
        on: s.tab === k,
        bg: s.tab === k ? '#ffffff' : 'transparent',
        fw: s.tab === k ? 600 : 500,
        pick: () => pickTab(k),
      })),
      tLists: !s.fill && !s.open,
      tFill: !!s.fill,
      tOne: !!s.open && !s.fill,
      back: () => this.setState({ fill: null, open: null, note: '', msg: '', cDel: false, sendErr: '' }),
      q: s.q,
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ q: e.target.value }),
    };
    if (out.tLists) {
      out.tForms = s.tab === 'forms';
      out.tList = !out.tForms;
      if (out.tForms) {
        const A = D.subnetAsk || {},
          built = A.on
            ? [
                {
                  id: '',
                  builtIn: 'SubnetAsk',
                  name: 'Ask for a subnet',
                  cat: 'Network',
                  icon: 'net',
                  team: A.teamName,
                  approve: A.approve,
                  time: A.time,
                  descr: 'A free subnet, already on the switches, for your VMs. On one site, or stretched across two.',
                },
              ]
            : [];
        // 2.7e: Reset an AD password, when an admin turned it on (Administration, Directories, Passwords)
        const P = S.adpw;
        if (P.reset)
          built.push({
            id: '',
            builtIn: 'AdReset',
            name: 'Reset an AD password',
            cat: 'Accounts',
            icon: 'key',
            team: P.resetTeam || '',
            approve: !!P.resetApprove,
            time: P.resetTime || '',
            descr: 'For a service or test account you look after. The team resets it; the new password is shown to you one time, or goes into the vault.',
          });
        // 2.5a: what IT operations offers: a security policy, a storage container, copies
        for (const f of D.opsAsk || []) built.push({ id: '', builtIn: 'OpsAsk/' + f.kind, name: f.name, cat: f.cat, icon: f.icon, team: '', approve: true, time: f.time, descr: f.descr });
        const q = s.q.trim().toLowerCase(),
          hit = built.concat(D.forms as any).filter((f) => !q || (f.name + ' ' + f.descr + ' ' + f.cat).toLowerCase().includes(q));
        const cats = uniq(hit.map((f) => f.cat)).sort((a, b) => ((a === 'Other') as any) - ((b === 'Other') as any) || a.localeCompare(b));
        out.cats = cats.map((name) => ({
          name,
          forms: hit
            .filter((f) => f.cat === name)
            .map((f) => ({
              ...demIcon(f.icon),
              name: f.name,
              descr: f.descr,
              team: 'Answered by ' + (f.team || 'the admins'),
              approve: f.approve,
              time: f.time,
              aria: 'Ask with the form ' + f.name,
              pick: f.builtIn ? guard(() => go(f.builtIn)) : guard(() => this.setState({ fill: f.id, ans: demStart((f as any).fields), errs: {}, needed: '', project: '', sendErr: '' })),
            })),
        }));
        out.noForms = D.forms.length || built.length ? (hit.length ? '' : 'No form matches.') : 'No form yet. The admins publish them in Administration, IT demand forms.';
      } else {
        const list = { mine: D.list.filter((d) => d.mine), approve: toApprove, answer: toAnswer, all: D.list }[s.tab] || [];
        out.listName = { mine: 'My demands', approve: 'To approve', answer: 'To answer', all: 'All demands' }[s.tab];
        out.listNote =
          {
            approve: 'Demands that wait for a manager. Nobody approves their own.',
            answer: 'Demands for your teams. Take one, write to the person, and mark it done.',
            all: 'Every demand, as an admin sees them.',
          }[s.tab] || '';
        out.rows = list.map((d) => {
          const [st, bg, fg] = DEM_ST[d.st] || DEM_ST.wait;
          return {
            ...demIcon(d.icon),
            title: d.num + ' · ' + d.form,
            st,
            stBg: bg,
            stFg: fg,
            sub: (d.mine ? 'Asked' : 'Asked by ' + d.whoName) + ' on ' + demWhen(d.at) + ' · ' + (d.team || 'the admins') + (d.needed ? ' · needed by ' + isoText(d.needed) : ''),
            open: () => this.setState({ open: d.id, note: '', msg: '', cDel: false }),
          };
        });
        out.noRows = list.length
          ? ''
          : {
              mine: 'You have not asked anything yet. Choose a form in Forms.',
              approve: 'Nothing to approve.',
              answer: 'Nothing to answer.',
              all: 'No demand yet.',
            }[s.tab];
      }
    }
    if (out.tFill) Object.assign(out, this.fillVals(guard));
    if (out.tOne) Object.assign(out, this.oneVals(guard));
    return out;
  }
  fillVals(guard: (a: () => Promise<void>) => any) {
    const s = this.state,
      f = DEM().forms.find((x) => x.id === s.fill);
    if (!f) return { tFill: false, tLists: true };
    const put = (id: string, v: any) => this.setState({ ans: { ...this.state.ans, [id]: v }, errs: { ...this.state.errs, [id]: '' }, sendErr: '' });
    return {
      fill: {
        name: f.name,
        sub: f.descr,
        after: (f.approve ? 'A manager approves it first, then ' : 'Then ') + (f.team || 'the admins') + ' answer' + (f.team ? 's' : '') + (f.time ? ', usually in ' + f.time : '') + '.',
      },
      items: demFieldVals('dm-f-', f.fields, s.ans, put, s.errs),
      needed: s.needed,
      onNeeded: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ needed: e.target.value }),
      project: s.project,
      onProject: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ project: e.target.value }),
      projects: [{ v: '', t: 'No project' }].concat(demChoices('projects')),
      busy: s.busy,
      sendErr: s.sendErr,
      send: guard(async () => {
        const { out, errs } = demAnswers(f.fields, s.ans);
        if (Object.keys(errs).length) {
          this.setState({ errs, sendErr: 'Some answers are needed: see the fields marked.' });
          const first = document.getElementById('dm-f-' + Object.keys(errs)[0]);
          if (first) first.focus();
          return;
        }
        this.setState({ busy: true });
        try {
          const d = await call('POST', '/api/demands', { form: f.id, answers: out, needed: s.needed || null, project: s.project });
          if (d.state) set(d.state);
          this.setState({ busy: false, fill: null, open: d.id, tab: 'mine' });
          toast('Sent: ' + d.num);
        } catch (e) {
          this.setState({ busy: false, sendErr: errorText(e) });
        }
      }),
    };
  }
  // While its automation runs, the open demand is read again every 2 seconds.
  // 2.2, Ask for a subnet: the free subnets that fit, the smallest first; the others by hand. Read when the demand opens.
  // 2.2: where the subnet was created in Prism, cluster by cluster; Create in Prism again where it failed
  prismVals(d: Demand, guard: (a: () => Promise<AccountsGone | null>) => any) {
    const rows = (d.ask && d.ask.prism) || [];
    if (!rows.length) return { inPrism: false };
    const busy = rows.some((r) => r.state === 'waiting' || r.state === 'running'),
      failed = rows.filter((r) => r.state === 'failed');
    this.follow(busy);
    const W: any = {
      waiting: ['Waiting', '#eef1f8', '#55607f'],
      running: ['Creating…', '#e3e9ff', '#101a3a'],
      created: ['Created', '#dff3e4', '#14532d'],
      exists: ['Already there', '#dff3e4', '#14532d'],
      failed: ['Not created', '#fde2e1', '#7a1712'],
    };
    return {
      inPrism: true,
      prismRows: rows.map((r) => ({
        name: r.name,
        where: r.region + (r.pc ? ' · ' + r.pc : ''),
        st: W[r.state][0],
        stBg: W[r.state][1],
        stFg: W[r.state][2],
        detail: r.detail,
      })),
      prismBusy: busy ? 'Prism Central is working on it. This page follows it.' : '',
      canAgain: !busy && failed.length > 0 && d.canTeam,
      againLabel: 'Create in Prism again on ' + failed.map((r) => r.name).join(', '),
      again: guard(() => act('POST', `/api/demands/${d.id}/subnet/prism`, { clusters: failed.map((r) => r.cl) }, 'Prism Central is asked again')),
    };
  }
  giveVals(d: Demand, guard: (a: () => Promise<void>) => any) {
    if (!d.ask || d.ask.op || !d.canWork || d.formId === 'adreset') return { give: false }; // 2.7e: a reset of an AD password gives no subnet
    const g = this.state.gv;
    if (!g || g.id !== d.id) {
      this.loadGive(d.id);
      return { give: true, giveLoading: true, giveOpts: [], giveOthers: [], giveHand: false };
    }
    if (!g.data) return { give: true, giveLoading: !g.err, giveErr: g.err || '', giveOpts: [], giveOthers: [] };
    const up = (o: { hand: boolean } | { owner: string } | { err: string }) => this.setState({ gv: { ...g, ...o } });
    const inPrism = (g.data.prism || []).filter((t: any) => t.ok && g.pr?.[t.id]);
    const all = g.data.fits.concat(g.hand ? g.data.others : []),
      sel = all.find((x: any) => x.id === g.pick) || g.data.fits[0] || null;
    const row = (x: any, other: boolean) => ({
      id: 'dg-' + x.id,
      on: !!sel && sel.id === x.id,
      pick: () => up({ pick: x.id, name: g.name || '' } as any),
      head: (x.vlan ? 'VLAN ' + x.vlan + ' · ' : '') + x.cidr,
      tag: other ? 'By hand' : x.best ? 'Smallest that fits' : x.room >= g.data.need * 4 ? 'Larger than needed' : 'Fits',
      tagBg: other ? '#fff4d6' : x.best ? '#dff3e4' : '#eef1f8',
      line: nOf(x.room, 'address', 'addresses') + (x.gw ? ' · gateway ' + x.gw : '') + (x.st ? ' · stretched: ' + andList(x.sites) + (x.how ? ', ' + x.how : '') : ' · one site'),
      reach: x.reach.length ? 'Reaches ' + x.reach.join(', ') : 'Not used on a cluster yet',
      border: !!sel && sel.id === x.id ? '#2346e8' : '#dce1ee',
      bg: !!sel && sel.id === x.id ? '#f3f6ff' : '#ffffff',
    });
    const team = d.team || 'The admins';
    return {
      give: true,
      giveLoading: false,
      giveErr: g.err || '',
      giveIntro:
        'Free ' + (d.ask.st ? 'stretched' : 'one-site') + ' subnets of ' + d.ask.env + ' that reach every cluster asked, with room for about ' + g.data.need + ' addresses. The smallest comes first.',
      giveOpts: g.data.fits.map((x: any) => row(x, false)),
      giveNone: g.data.fits.length ? '' : 'No free subnet fits. Mark one free in Administration, Network, Free subnets, or choose one by hand.',
      giveOthers: g.hand ? g.data.others.map((x: any) => row(x, true)) : [],
      giveHand: g.hand,
      canHand: g.data.others.length > 0,
      toggleHand: () => up({ hand: !g.hand }),
      handLabel: g.hand ? 'Hide the other free subnets' : 'Choose another free subnet by hand (' + g.data.others.length + ')',
      giveName: g.name ?? '',
      onGiveName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ name: e.target.value.slice(0, 40) } as any),
      ownerAsker: g.owner === 'asker',
      ownerTeam: g.owner === 'team',
      ownerAll: g.owner === 'all',
      pickAsker: () => up({ owner: 'asker' }),
      pickTeam: () => up({ owner: 'team' }),
      pickAll: () => up({ owner: 'all' }),
      askerName: d.whoName,
      teamOwner: team,
      cantGive: !sel || !(g.name || '').trim(),
      giveLabel: sel ? 'Give ' + (sel.vlan ? 'VLAN ' + sel.vlan : sel.cidr) + (inPrism.length ? ' and create it in Prism on ' + inPrism.map((t: any) => t.name).join(', ') : '') : 'Give it',
      prismTargets: (g.data.prism || []).map((t: any) => ({
        domId: 'dg-p-' + t.id,
        name: t.name,
        where: t.region + (t.pc ? ' · through ' + t.pc : ''),
        on: !!g.pr?.[t.id] && t.ok,
        off: !t.ok,
        why: t.why,
        toggle: () => up({ pr: { ...(g.pr || {}), [t.id]: !g.pr?.[t.id] } } as any),
      })),
      hasPrism: (g.data.prism || []).length > 0,
      showPool: g.data.pool && inPrism.length > 0,
      poolFrom: g.pf || (sel && sel.pool ? sel.pool[0] : ''),
      poolTo: g.pt || (sel && sel.pool ? sel.pool[1] : ''),
      onPoolFrom: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ pf: e.target.value.trim() } as any),
      onPoolTo: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ pt: e.target.value.trim() } as any),
      poolHelp: sel ? 'Inside ' + sel.cidr + ', without the gateway' + (sel.gw ? ' ' + sel.gw : '') + '. The VMs of each cluster get their address from it.' : '',
      giveIt: guard(async () => {
        if (!sel) return;
        const other = !g.data.fits.some((x: any) => x.id === sel.id),
          pool = g.data.pool && inPrism.length ? { poolFrom: g.pf || (sel.pool || [])[0] || '', poolTo: g.pt || (sel.pool || [])[1] || '' } : {};
        try {
          const r = await call('POST', `/api/demands/${d.id}/subnet`, {
            subnet: sel.id,
            name: (g.name || '').trim(),
            owner: g.owner,
            byHand: other,
            prism: inPrism.map((t: any) => t.id),
            ...pool,
          });
          if (r.state) set(r.state);
          toast('Given: ' + sel.cidr + '. The demand is done.');
          this.setState({ gv: null });
        } catch (e) {
          up({ err: errorText(e) });
        }
      }),
    };
  }
  async loadGive(id: string) {
    if ((this as any).giveBusy === id) return;
    (this as any).giveBusy = id;
    try {
      const data = await call('GET', `/api/demands/${id}/subnets`);
      const d = DEM().list.find((x) => x.id === id);
      const what = d ? d.answers.find((a) => a.f === 'what')?.show || '' : '';
      const name = what
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '')
        .slice(0, 40);
      const pr = Object.fromEntries((data.prism || []).filter((t) => t.ok).map((t) => [t.id, true]));
      this.setState({ gv: { id, data, pick: data.fits[0]?.id || '', name, owner: 'asker', hand: false, err: '', pr, pf: '', pt: '' } });
    } catch (e) {
      this.setState({ gv: { id, data: null, err: errorText(e) } });
    }
    (this as any).giveBusy = null;
  }
  follow(on: boolean | undefined) {
    if (!on || (this as any).timer) return;
    (this as any).timer = setTimeout(async () => {
      (this as any).timer = null;
      await load();
    }, 2000);
  }
  componentWillUnmount() {
    clearTimeout((this as any).timer);
    (this as any).timer = null;
  }
  oneVals(guard: (f: () => void) => () => void) {
    const s = this.state,
      d = DEM().list.find((x) => x.id === s.open);
    if (!d) return { tOne: false, tLists: true };
    this.follow(d.running);
    const [st, bg, fg] = DEM_ST[d.st] || DEM_ST.wait,
      live = ['wait', 'todo', 'doing'].includes(d.st);
    const refusedByMgr = d.st === 'refused' && d.log.some((e) => e[2].startsWith('Refused by the manager'));
    const keys = ['sent'].concat(d.approve ? ['mgr'] : []).concat(['team', 'done']);
    const at =
      d.st === 'wait'
        ? 'mgr'
        : d.st === 'todo' || d.st === 'doing'
          ? 'team'
          : d.st === 'done'
            ? 'end'
            : refusedByMgr
              ? 'mgr'
              : d.st === 'refused'
                ? 'team'
                : keys[Math.min(keys.length - 2, keys.indexOf(d.approve && !d.mgrName ? 'mgr' : 'team'))];
    const cur = at === 'end' ? keys.length : keys.indexOf(at);
    const names = { sent: 'Sent', mgr: 'Manager approves', team: d.team || 'The admins', done: 'Done' };
    const subs = (k: string, i: number) =>
      k === 'sent'
        ? demWhen(d.at)
        : i < cur
          ? (k === 'mgr' ? d.mgrName : k === 'team' ? d.takerName : demWhen(d.changed)) || 'Done'
          : i === cur
            ? d.st === 'refused'
              ? 'Refused'
              : d.st === 'cancelled'
                ? 'Cancelled'
                : k === 'team' && d.takerName
                  ? 'Taken by ' + d.takerName
                  : 'Now'
            : 'Next';
    const steps = keys.map((k, i) => {
      const done = i < cur || k === 'sent' || (k === 'done' && d.st === 'done'),
        now = i === cur && !done,
        stop = now && (d.st === 'refused' || d.st === 'cancelled');
      return {
        name: (names as any)[k],
        sub: k === 'done' && d.st === 'done' ? demWhen(d.changed) : subs(k, i),
        bg: stop ? (d.st === 'refused' ? '#fde2e1' : '#eef1f8') : done ? '#dff3e4' : now ? '#2346e8' : '#eef1f8',
        fg: stop ? (d.st === 'refused' ? '#7a1712' : '#55607f') : done ? '#14532d' : now ? '#ffffff' : '#55607f',
      };
    });
    const proj = d.project ? S.projects.find((p) => p.id === d.project)?.title : '';
    const answers = d.answers.map((a) =>
      a.kind === 'table'
        ? { label: a.label, isTable: true, cols: a.cols!.map((k) => k.label), rows: (a.v as any).map((r: any) => a.cols!.map((k) => String(r[k.id] ?? ''))) }
        : { label: a.label, text: true, show: a.show },
    );
    const post = (path: string, body: undefined | { text: string }, ok: string) => act('POST', `/api/demands/${d.id}/${path}`, body, ok),
      note = s.note.trim();
    return {
      o: {
        title: d.num + ' · ' + d.form,
        st,
        stBg: bg,
        stFg: fg,
        steps,
        answers,
        sub: 'Asked by ' + d.whoName + ' on ' + demWhen(d.at) + (proj ? ' · Project ' + proj : '') + (d.needed ? ' · Needed by ' + isoText(d.needed) : ''),
        reasonTitle: d.st === 'done' ? 'Answer of ' + (d.team || 'the admins') : 'Reason of the refusal',
        reasonText: d.st === 'done' || d.st === 'refused' ? d.reason : '',
        reasonBg: d.st === 'done' ? '#dff3e4' : '#fde2e1',
        events: d.log.filter((e) => e[3] !== 'msg').map((e) => demWhen(Date.parse(e[0])) + ', ' + e[1] + ': ' + e[2]),
        msgs: d.log.filter((e) => e[3] === 'msg').map((e) => ({ who: e[1] + ' · ' + demWhen(Date.parse(e[0])), text: e[2] })),
        noMsg: !d.log.some((e) => e[3] === 'msg'),
        canApprove: d.canApprove,
        canWork: d.canWork,
        canTake: d.canWork && d.st === 'todo',
        teamTitle: d.team || 'The admins',
        canCancel: d.mine && live,
        ...demAutoVals(d, s.rerun === d.id),
        ...this.giveVals(d, guard),
        ...this.prismVals(d, guard),
        ops: !!(d.ask && d.ask.op) && d.canWork && S.role === 'Admin',
        adreset: d.formId === 'adreset' ? <AdResetBox key={d.id + d.st} d={d} done={(st) => st && set(st as Parameters<typeof set>[0])} /> : null,
        openOps: () => go('Operations/' + d.ask?.op + '/' + d.id),
      },
      note: s.note,
      onNote: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ note: e.target.value }),
      noNote: !note,
      msg: s.msg,
      onMsg: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ msg: e.target.value }),
      noMsg: !s.msg.trim(),
      approve: guard(async () => {
        if (await post('approve', undefined, 'Approved: the team can start')) this.setState({ note: '' });
      }),
      refuse: guard(async () => {
        if (!note) return toast('Give the reason first');
        if (await post('refuse', { text: note }, 'Refused')) this.setState({ note: '' });
      }),
      take: guard(() => post('take', undefined, 'It is yours')),
      run: guard(async () => {
        if (d.runs!.some((r) => !r.dry) && s.rerun !== d.id) return this.setState({ rerun: d.id });
        this.setState({ rerun: '' });
        if (await post('run', { dry: false, ...typedBody(s, 'd') } as any, 'Automation started')) this.setState({ dPass: '' });
      }),
      dryRun: guard(async () => {
        if (await post('run', { dry: true, ...typedBody(s, 'd') } as any, 'Dry run started: nothing that writes is sent')) this.setState({ dPass: '' });
      }),
      dVault: s.dSign !== 'typed',
      dTyped: s.dSign === 'typed',
      pickVault: () => this.setState({ dSign: 'vault', dPass: '' }),
      pickTyped: () => this.setState({ dSign: 'typed' }),
      dKind: s.dKind || 'directory',
      onKind: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ dKind: e.target.value }),
      dLogin: s.dLogin || '',
      dLoginPh: typedPh(s.dKind),
      onLogin: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ dLogin: e.target.value }),
      dPass: s.dPass || '',
      onPass: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ dPass: e.target.value }),
      done: guard(async () => {
        if (await post('done', { text: note }, 'Marked done')) this.setState({ note: '' });
      }),
      sendMsg: guard(async () => {
        if (!s.msg.trim()) return;
        if (await post('messages', { text: s.msg.trim() }, 'Message sent')) this.setState({ msg: '' });
      }),
      cancelLabel: s.cDel ? 'Click again to cancel the demand' : 'Cancel the demand',
      cancel: guard(async () => {
        if (!s.cDel) return this.setState({ cDel: true });
        await post('cancel', undefined, 'Demand cancelled');
        this.setState({ cDel: false });
      }),
    };
  }
}

export function demAutoVals(d: Demand, again: boolean) {
  if (!d.auto) return { auto: false };
  const when =
    d.autoWhen === 'approved'
      ? 'Runs by itself ' +
        (d.approve ? 'once a manager approves' : 'as soon as it is sent') +
        (d.autoDone ? ', and marks the demand done when every step succeeds.' : '. The team checks the result and marks it done.')
      : 'The team runs it with the button below' + (d.autoDone ? '; the demand is marked done when every step succeeds.' : ', checks the result and marks it done.');
  const st = { ok: ['Succeeded', '#dff3e4', '#14532d'], failed: ['Failed', '#fde2e1', '#7a1712'], running: ['Running', '#eef1f8', '#101a3a'] };
  return {
    auto: true,
    autoWhen: when,
    plan: d.plan || [],
    running: d.running,
    canRun: d.canRun,
    canDry: d.canDry,
    signs: d.signs,
    dryHelp:
      'A dry run sends only what reads: a step that writes is checked with a GET to its address instead, or not sent. It never marks the demand done.' +
      (d.st === 'wait' ? ' It can be done before approval.' : ''),
    runLabel: again ? 'Click again to run it again' : d.runs!.filter((r) => !r.dry).length ? 'Run again' : 'Run the automation',
    runs: d
      .runs!.slice()
      .reverse()
      .map((r) => {
        const [w, bg, fg] = (st as any)[r.state === 'running' && !d.running ? 'failed' : r.state] || st.failed;
        return {
          title:
            (r.dry ? 'Dry run, ' : '') +
            (r.state === 'running' && !d.running ? 'Stopped (IT Factory restarted)' : r.dry ? w.toLowerCase() : w) +
            ', ' +
            demWhen(Date.parse(r.at)) +
            (r.by ? ', ' + r.by : '') +
            (r.typed ? ', as ' + r.typed : ''),
          bg: r.dry && r.state === 'ok' ? '#eef1f8' : bg,
          fg,
          error: r.error || '',
          steps: runSteps(r.steps),
        };
      }),
  };
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Demands['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Demands" v={v as any}>
      <div className="body">
        {v.tLists ? (
          <>
            <CleanAsks />
            <div className="row wrap top gap-16">
              <div style={{ flex: '1 1 360px' }}>
                <h1 className="h1">IT demands</h1>
                <p className="muted" style={{ margin: '6px 0 0' }}>
                  Ask the IT teams for what you need, with the forms they prepared. You follow each demand here, and you can write to the team.
                </p>
              </div>
            </div>
            <div role="group" aria-label="View" className="inline-row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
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
                    color: '#101a3a',
                    font: 'inherit',
                    fontWeight: tb?.fw,
                  }}
                >
                  {tb?.name}
                </button>
              ))}
            </div>
            {v.tForms ? (
              <section aria-label="Forms" className="col gap-24">
                <div style={{ maxWidth: '420px' }}>
                  <label htmlFor="dm-q" className="off">
                    Find a form
                  </label>
                  <input id="dm-q" type="search" value={v.q} onChange={v.onQ} placeholder="Find a form" className="field" />
                </div>
                {v.cats?.map((g: any, i: number) => (
                  <div key={i} className="col gap-12">
                    <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
                      {g?.name}
                    </h2>
                    <div className="gap-14" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))' }}>
                      {g?.forms?.map((x: any, i: number) => (
                        <button
                          key={i}
                          type="button"
                          onClick={x?.pick}
                          aria-label={x?.aria}
                          className="col top gap-8 ink left"
                          style={{ padding: '18px', border: '1px solid #dce1ee', borderRadius: '16px', background: '#ffffff' }}
                        >
                          <span className="inline-row middle centered accent" style={{ width: '44px', height: '44px', borderRadius: '12px', background: '#e3e9ff' }}>
                            {x?.i_net ? <Icon name="tree" size={24} /> : null}
                            {x?.i_fw ? <Icon name="firewall" size={24} /> : null}
                            {x?.i_dns ? <Icon name="globe" size={24} /> : null}
                            {x?.i_vm ? <Icon name="screen" size={24} /> : null}
                            {x?.i_app ? <Icon name="box" size={24} /> : null}
                            {x?.i_key ? <Icon name="key" size={24} /> : null}
                            {x?.i_db ? <Icon name="database" size={24} /> : null}
                            {x?.i_disk ? <Icon name="port" size={24} /> : null}
                            {x?.i_other ? <Icon name="clipboard" size={24} /> : null}
                          </span>
                          <span className="w-650" style={{ fontSize: '18px' }}>
                            {x?.name}
                          </span>
                          <span className="muted fs-15">{x?.descr}</span>
                          <span className="row wrap gap-6" style={{ marginTop: 'auto' }}>
                            <span className="w-600" style={{ padding: '2px 10px', borderRadius: '999px', background: '#eef1f8', fontSize: '13px' }}>
                              {x?.team}
                            </span>
                            {x?.approve ? (
                              <span className="w-600" style={{ padding: '2px 10px', borderRadius: '999px', background: '#fff4d6', color: '#4a2f00', fontSize: '13px' }}>
                                A manager approves first
                              </span>
                            ) : null}
                            {x?.time ? <span style={{ padding: '2px 10px', borderRadius: '999px', background: '#eef1f8', fontSize: '13px' }}>{x?.time}</span> : null}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
                {v.noForms ? <p className="m-0 muted">{v.noForms}</p> : null}
              </section>
            ) : null}
            {v.tList ? (
              <section aria-label={v.listName} className="col gap-12">
                {v.listNote ? <p className="m-0 muted">{v.listNote}</p> : null}
                <ul className="m-0 col gap-10" style={{ padding: '0', listStyle: 'none' }}>
                  {v.rows?.map((x: any, i: number) => (
                    <li key={i} className="row wrap middle" style={{ gap: '8px 16px', padding: '14px 16px', border: '1px solid #dce1ee', borderRadius: '14px' }}>
                      <span className="inline-row accent">
                        {x?.i_net ? <Icon name="tree" size={22} /> : null}
                        {x?.i_fw ? <Icon name="firewall" size={22} /> : null}
                        {x?.i_dns ? <Icon name="globe" size={22} /> : null}
                        {x?.i_vm ? <Icon name="screen" size={22} /> : null}
                        {x?.i_app ? <Icon name="box" size={22} /> : null}
                        {x?.i_key ? <Icon name="key" size={22} /> : null}
                        {x?.i_db ? <Icon name="database" size={22} /> : null}
                        {x?.i_disk ? <Icon name="port" size={22} /> : null}
                        {x?.i_other ? <Icon name="clipboard" size={22} /> : null}
                      </span>
                      <div className="min-0" style={{ flex: '1 1 320px' }}>
                        <button type="button" onClick={x?.open} className="accent w-600 left" style={{ padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}>
                          {x?.title}
                        </button>
                        <span className="block fs-15 muted">{x?.sub}</span>
                      </div>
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
                    </li>
                  ))}
                </ul>
                {v.noRows ? <p className="m-0 muted">{v.noRows}</p> : null}
              </section>
            ) : null}
          </>
        ) : null}
        {v.tFill ? (
          <section aria-labelledby="dm-fill-h" className="col" style={{ gap: '22px', maxWidth: '820px' }}>
            <div className="row wrap top gap-16">
              <div style={{ flex: '1 1 360px' }}>
                <h1 id="dm-fill-h" className="h1">
                  {v.fill?.name}
                </h1>
                <p className="muted" style={{ margin: '6px 0 0' }}>
                  {v.fill?.sub}
                </p>
              </div>
              <button type="button" onClick={v.back} className="btn" style={{ textDecoration: 'none' }}>
                Back to the forms
              </button>
            </div>
            {v.items?.map((f: any, i: number) => (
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
                      {f?.optional ? <span className="w-400 muted">{' (optional)'}</span> : null}
                      {f?.ado ? (
                        <span
                          title="The choices come from IT Factory"
                          className="ink w-600"
                          style={{ marginLeft: '8px', padding: '1px 8px', borderRadius: '999px', background: '#e3e9ff', fontSize: '13px' }}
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
                        className="field"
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
                        className="field"
                        style={{ maxWidth: '240px' }}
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
                        className="field"
                        style={{ maxWidth: '240px' }}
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
                    ) : null}
                    {f?.isSelect ? (
                      <select id={f?.domId} value={f?.value} onChange={f?.onValue} aria-describedby={f?.desc} aria-invalid={f?.bad} aria-required={f?.req} className="field">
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
                          className="field"
                        />
                        <datalist id={f?.listId}>
                          {f?.opts?.map((o: any, i: number) => (
                            <option key={i} value={o?.t} />
                          ))}
                        </datalist>
                      </>
                    ) : null}
                    {f?.help ? (
                      <span id={f?.helpId} className="fs-14 muted pre-line">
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
                      {f?.optional ? <span className="w-400 muted">{' (optional)'}</span> : null}
                      {f?.ado ? (
                        <span
                          title="The choices come from IT Factory"
                          className="ink w-600"
                          style={{ marginLeft: '8px', padding: '1px 8px', borderRadius: '999px', background: '#e3e9ff', fontSize: '13px' }}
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
                              <input id={k?.id} type="checkbox" checked={k?.on} onChange={k?.toggle} className="check" />
                              {k?.t}
                            </label>
                          ))}
                        </div>
                        {f?.noChoice ? <span className="muted">{f?.noChoice}</span> : null}
                      </>
                    ) : null}
                    {f?.isYesno ? (
                      <div className="row wrap gap-8">
                        <label htmlFor={`${f?.domId ?? ''}-y`} className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#eef1f8' }}>
                          <input id={`${f?.domId ?? ''}-y`} type="radio" name={f?.domId} checked={f?.yes} onChange={f?.pickYes} className="check" />
                          Yes
                        </label>
                        <label htmlFor={`${f?.domId ?? ''}-n`} className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#eef1f8' }}>
                          <input id={`${f?.domId ?? ''}-n`} type="radio" name={f?.domId} checked={f?.no} onChange={f?.pickNo} className="check" />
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
                                  <th key={i} scope="col" className="fs-14 w-500 muted" style={{ padding: '6px', borderBottom: '1px solid #dce1ee' }}>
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
                                          className="border-box same-font ink"
                                          style={{
                                            width: '100%',
                                            padding: '0 14px',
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
                                          className="border-box same-font ink"
                                          style={{
                                            width: '100%',
                                            padding: '0 14px',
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
                                      className="muted"
                                      style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: 'transparent' }}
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
                            className="inline-row middle centered gap-8 w-600 border-box ink"
                            style={{
                              minHeight: '40px',
                              padding: '0 14px',
                              borderRadius: '12px',
                              textDecoration: 'none',
                              border: '1px solid #dce1ee',
                              background: '#ffffff',
                            }}
                          >
                            <Icon name="plus" size={18} />
                            Add a row
                          </button>{' '}
                          <span className="fs-14 muted">{f?.rowsLeft}</span>
                        </div>
                      </>
                    ) : null}
                    {f?.help ? (
                      <span id={f?.helpId} className="fs-14 muted pre-line">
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
            <div className="row wrap gap-16" style={{ paddingTop: '8px', borderTop: '1px solid #dce1ee' }}>
              <div className="col gap-6" style={{ flex: '0 1 240px' }}>
                <label htmlFor="dm-needed" className="w-500">
                  Needed by<span className="w-400 muted">{' (optional)'}</span>
                </label>
                <input id="dm-needed" type="date" value={v.needed} onChange={v.onNeeded} className="field" />
              </div>
              <div className="col gap-6" style={{ flex: '1 1 300px' }}>
                <label htmlFor="dm-project" className="w-500">
                  Project<span className="w-400 muted">{' (optional)'}</span>
                </label>
                <select id="dm-project" value={v.project} onChange={v.onProject} className="field">
                  {v.projects?.map((o: any, i: number) => (
                    <option key={i} value={o?.v}>
                      {o?.t}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            {v.sendErr ? (
              <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde2e1', color: '#7a1712' }}>
                {v.sendErr}
              </p>
            ) : null}
            <div className="row wrap middle gap-12">
              <button type="button" onClick={v.send} disabled={v.busy} className="btn main" style={{ textDecoration: 'none' }}>
                Send the demand
              </button>
              <span className="muted">{v.fill?.after}</span>
            </div>
          </section>
        ) : null}
        {v.tOne ? (
          <section aria-labelledby="dm-one-h" className="col" style={{ gap: '22px' }}>
            <div className="row wrap top gap-16">
              <div style={{ flex: '1 1 360px' }}>
                <h1 id="dm-one-h" className="h1">
                  {v.o?.title}
                </h1>
                <p className="muted" style={{ margin: '6px 0 0' }}>
                  {v.o?.sub}
                </p>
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
                    background: v.o?.stBg,
                    color: v.o?.stFg,
                  }}
                >
                  {v.o?.st}
                </span>
                <button type="button" onClick={v.back} className="btn" style={{ textDecoration: 'none' }}>
                  Back
                </button>
              </div>
            </div>
            <ol aria-label="Steps" className="m-0 row wrap gap-10" style={{ padding: '0', listStyle: 'none' }}>
              {v.o?.steps?.map((p: any, i: number) => (
                <li key={i} style={{ flex: '1 1 160px', boxSizing: 'border-box', padding: '12px 14px', borderRadius: '12px', background: p?.bg, color: p?.fg }}>
                  <span className="block w-650">{p?.name}</span>
                  <span className="block fs-14">{p?.sub}</span>
                </li>
              ))}
            </ol>
            <div className="row wrap gap-20 top">
              <div className="min-0 col gap-16" style={{ flex: '999 1 420px' }}>
                <div style={{ padding: '20px', border: '1px solid #dce1ee', borderRadius: '16px' }}>
                  <h2 className="w-650" style={{ margin: '0 0 8px', fontSize: '19px' }}>
                    The answers
                  </h2>
                  <dl className="m-0">
                    {v.o?.answers?.map((a: any, i: number) => (
                      <div key={i} className="row wrap" style={{ gap: '4px 16px', padding: '10px 0', borderBottom: '1px solid #dce1ee' }}>
                        <dt className="muted" style={{ flex: '0 1 200px' }}>
                          {a?.label}
                        </dt>
                        <dd className="m-0 min-0 break pre-line" style={{ flex: '1 1 260px' }}>
                          {a?.text ? <>{a?.show}</> : null}
                          {a?.isTable ? (
                            <div className="scroll-x">
                              <table className="left fs-15" style={{ borderCollapse: 'collapse' }}>
                                <thead>
                                  <tr>
                                    {a?.cols?.map((h: any, i: number) => (
                                      <th key={i} scope="col" className="w-500 muted" style={{ padding: '4px 12px 4px 0' }}>
                                        {h}
                                      </th>
                                    ))}
                                  </tr>
                                </thead>
                                <tbody>
                                  {a?.rows?.map((r: any, i: number) => (
                                    <tr key={i}>
                                      {r?.map((v: any, i: number) => (
                                        <td key={i} style={{ padding: '4px 12px 4px 0' }}>
                                          {v}
                                        </td>
                                      ))}
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          ) : null}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </div>
                {v.o?.give ? (
                  <section aria-labelledby="dm-give-h" className="col gap-14" style={{ padding: '20px', border: '2px solid #2346e8', borderRadius: '16px' }}>
                    <h2 id="dm-give-h" className="m-0 w-650" style={{ fontSize: '19px' }}>
                      Subnet to give
                    </h2>
                    {v.o?.giveLoading ? (
                      <p role="status" className="m-0 muted">
                        Looking for the free subnets that fit…
                      </p>
                    ) : null}
                    {v.o?.giveIntro ? <p className="m-0 muted">{v.o?.giveIntro}</p> : null}
                    <div role="radiogroup" aria-labelledby="dm-give-h" className="col gap-10">
                      {v.o?.giveOpts?.map((x: any, i: number) => (
                        <label
                          key={i}
                          htmlFor={x?.id}
                          style={{
                            display: 'flex',
                            gap: '14px',
                            alignItems: 'flex-start',
                            padding: '14px 16px',
                            borderRadius: '14px',
                            border: `2px solid ${x?.border ?? ''}`,
                            background: x?.bg,
                          }}
                        >
                          <input
                            id={x?.id}
                            type="radio"
                            name="dm-give"
                            checked={x?.on}
                            onChange={x?.pick}
                            className="fixed-size"
                            style={{ width: '20px', height: '20px', margin: '3px 0 0', accentColor: '#2346e8' }}
                          />
                          <span className="col gap-4 min-0">
                            <span className="row wrap gap-10 baseline">
                              <span className="w-650 mono fs-15">{x?.head}</span>
                              <span style={{ padding: '1px 8px', borderRadius: '8px', background: x?.tagBg, fontSize: '13px', fontWeight: '600' }}>{x?.tag}</span>
                            </span>
                            <span className="fs-15">{x?.line}</span>
                            <span className="fs-14 muted">{x?.reach}</span>
                          </span>
                        </label>
                      ))}
                      {v.o?.giveOthers?.map((x: any, i: number) => (
                        <label
                          key={i}
                          htmlFor={x?.id}
                          style={{
                            display: 'flex',
                            gap: '14px',
                            alignItems: 'flex-start',
                            padding: '14px 16px',
                            borderRadius: '14px',
                            border: `2px solid ${x?.border ?? ''}`,
                            background: x?.bg,
                          }}
                        >
                          <input
                            id={x?.id}
                            type="radio"
                            name="dm-give"
                            checked={x?.on}
                            onChange={x?.pick}
                            className="fixed-size"
                            style={{ width: '20px', height: '20px', margin: '3px 0 0', accentColor: '#2346e8' }}
                          />
                          <span className="col gap-4 min-0">
                            <span className="row wrap gap-10 baseline">
                              <span className="w-650 mono fs-15">{x?.head}</span>
                              <span style={{ padding: '1px 8px', borderRadius: '8px', background: x?.tagBg, fontSize: '13px', fontWeight: '600' }}>{x?.tag}</span>
                            </span>
                            <span className="fs-15">{x?.line}</span>
                            <span className="fs-14 muted">{x?.reach}</span>
                          </span>
                        </label>
                      ))}
                    </div>
                    {v.o?.giveNone ? (
                      <p className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                        {v.o?.giveNone}
                      </p>
                    ) : null}
                    {v.o?.canHand ? (
                      <div>
                        <button
                          type="button"
                          onClick={v.o?.toggleHand}
                          className="accent"
                          style={{ padding: '0', border: '0', background: 'transparent', textDecoration: 'underline', minHeight: '32px' }}
                        >
                          {v.o?.handLabel}
                        </button>
                      </div>
                    ) : null}
                    <div className="row wrap gap-16">
                      <div className="min-0 col gap-6" style={{ flex: '1 1 240px' }}>
                        <label htmlFor="dm-give-name" className="w-500">
                          Its name, once in use
                        </label>
                        <input id="dm-give-name" type="text" value={v.o?.giveName} onChange={v.o?.onGiveName} maxLength={'40' as any} className="field" />
                      </div>
                      <fieldset className="group min-0 col gap-6" style={{ flex: '2 1 320px' }}>
                        <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                          Who can take addresses in it
                        </legend>
                        <div className="row wrap gap-8">
                          <label htmlFor="dm-ow-a" className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#eef1f8' }}>
                            <input id="dm-ow-a" type="radio" name="dm-owner" checked={v.o?.ownerAsker} onChange={v.o?.pickAsker} className="check" />
                            {v.o?.askerName}, who asked
                          </label>
                          <label htmlFor="dm-ow-t" className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#eef1f8' }}>
                            <input id="dm-ow-t" type="radio" name="dm-owner" checked={v.o?.ownerTeam} onChange={v.o?.pickTeam} className="check" />
                            {v.o?.teamOwner}
                          </label>
                          <label htmlFor="dm-ow-e" className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#eef1f8' }}>
                            <input id="dm-ow-e" type="radio" name="dm-owner" checked={v.o?.ownerAll} onChange={v.o?.pickAll} className="check" />
                            Everyone
                          </label>
                        </div>
                      </fieldset>
                    </div>
                    {v.o?.hasPrism ? (
                      <fieldset className="group min-0 col gap-8">
                        <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                          Create it in Prism on
                        </legend>
                        {v.o?.prismTargets?.map((t: any, i: number) => (
                          <label key={i} htmlFor={t?.domId} className="row middle gap-12" style={{ minHeight: '46px', padding: '6px 14px', borderRadius: '12px', background: '#eef1f8' }}>
                            <input id={t?.domId} type="checkbox" checked={t?.on} disabled={t?.off} onChange={t?.toggle} className="check fixed-size" />
                            <span className="col min-0">
                              <span>
                                <span className="w-600">{t?.name}</span>{' '}
                                <span className="muted fs-14">
                                  {'· '}
                                  {t?.where}
                                </span>
                              </span>
                              {t?.why ? (
                                <span className="fs-14" style={{ color: '#7a1712' }}>
                                  {t?.why}
                                </span>
                              ) : null}
                            </span>
                          </label>
                        ))}
                      </fieldset>
                    ) : null}
                    {v.o?.showPool ? (
                      <div className="row wrap gap-16 bottom">
                        <div className="col gap-6" style={{ flex: '0 1 220px' }}>
                          <label htmlFor="dg-pf" className="w-500">
                            Pool, from
                          </label>
                          <input
                            id="dg-pf"
                            type="text"
                            value={v.o?.poolFrom}
                            onChange={v.o?.onPoolFrom}
                            maxLength={'15' as any}
                            className="border-box mono ink"
                            style={{
                              width: '100%',
                              minHeight: '46px',
                              padding: '0 14px',
                              background: '#ffffff',
                              border: '1px solid #8a94b3',
                              borderRadius: '12px',
                            }}
                          />
                        </div>
                        <div className="col gap-6" style={{ flex: '0 1 220px' }}>
                          <label htmlFor="dg-pt" className="w-500">
                            to
                          </label>
                          <input
                            id="dg-pt"
                            type="text"
                            value={v.o?.poolTo}
                            onChange={v.o?.onPoolTo}
                            maxLength={'15' as any}
                            className="border-box mono ink"
                            style={{
                              width: '100%',
                              minHeight: '46px',
                              padding: '0 14px',
                              background: '#ffffff',
                              border: '1px solid #8a94b3',
                              borderRadius: '12px',
                            }}
                          />
                        </div>
                        <span className="fs-14 muted" style={{ flex: '1 1 260px' }}>
                          {v.o?.poolHelp}
                        </span>
                      </div>
                    ) : null}
                    {v.o?.giveErr ? (
                      <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde2e1', color: '#7a1712' }}>
                        {v.o?.giveErr}
                      </p>
                    ) : null}
                    <div className="row wrap middle gap-12">
                      <button
                        type="button"
                        onClick={v.o?.giveIt}
                        disabled={v.o?.cantGive}
                        className="inline-row middle centered w-600 border-box"
                        style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '0', background: '#2346e8', color: '#ffffff' }}
                      >
                        {v.o?.giveLabel}
                      </button>
                      <span className="muted fs-15">The demand is then done: the person who asked sees the VLAN, the range and the gateway.</span>
                    </div>
                  </section>
                ) : null}
                {v.o?.inPrism ? (
                  <section aria-labelledby="dm-pr-h" className="col gap-10" style={{ padding: '20px', border: '1px solid #dce1ee', borderRadius: '16px' }}>
                    <h2 id="dm-pr-h" className="m-0 w-650" style={{ fontSize: '19px' }}>
                      In Prism
                    </h2>
                    {v.o?.prismBusy ? (
                      <p role="status" className="m-0 w-600" style={{ padding: '10px 14px', borderRadius: '12px', background: '#eef1f8' }}>
                        {v.o?.prismBusy}
                      </p>
                    ) : null}
                    <ul className="m-0 col gap-8" style={{ padding: '0', listStyle: 'none' }}>
                      {v.o?.prismRows?.map((r: any, i: number) => (
                        <li key={i} className="row wrap middle" style={{ gap: '6px 14px', padding: '10px 14px', border: '1px solid #dce1ee', borderRadius: '12px' }}>
                          <span className="min-0" style={{ flex: '1 1 240px' }}>
                            <span className="w-600">{r?.name}</span>{' '}
                            <span className="muted fs-14">
                              {'· '}
                              {r?.where}
                            </span>
                            {r?.detail ? <span className="block fs-14 muted break">{r?.detail}</span> : null}
                          </span>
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
                              background: r?.stBg,
                              color: r?.stFg,
                            }}
                          >
                            {r?.st}
                          </span>
                        </li>
                      ))}
                    </ul>
                    {v.o?.canAgain ? (
                      <div>
                        <button
                          type="button"
                          onClick={v.o?.again}
                          className="inline-row middle centered w-600 border-box accent"
                          style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '1px solid #2346e8', background: '#ffffff' }}
                        >
                          {v.o?.againLabel}
                        </button>
                      </div>
                    ) : null}
                  </section>
                ) : null}
                {v.o?.auto ? (
                  <section aria-labelledby="dm-au-t" className="col gap-10" style={{ padding: '20px', border: '1px solid #dce1ee', borderRadius: '16px' }}>
                    <h2 id="dm-au-t" className="m-0 w-650" style={{ fontSize: '19px' }}>
                      Automation
                    </h2>
                    <p className="m-0 muted">{v.o?.autoWhen}</p>
                    {v.o?.plan ? (
                      <ol aria-label="What it calls" className="m-0 col gap-4 fs-15 break" style={{ paddingLeft: '20px' }}>
                        {v.o?.plan?.map((l: any, i: number) => (
                          <li key={i}>{l}</li>
                        ))}
                      </ol>
                    ) : null}
                    {v.o?.running ? (
                      <p role="status" className="m-0 w-600" style={{ padding: '10px 14px', borderRadius: '12px', background: '#eef1f8' }}>
                        Running now. This page follows it.
                      </p>
                    ) : null}
                    {v.o?.canDry ? (
                      <div className="col gap-10" style={{ padding: '12px 14px', borderRadius: '12px', border: '1px solid #d6dbe8', background: '#ffffff' }}>
                        {v.o?.signs ? (
                          <>
                            <fieldset className="group col gap-6">
                              <legend className="w-600" style={{ marginBottom: '4px' }}>
                                Sign in with
                              </legend>
                              <label htmlFor="dm-sv" className="row middle gap-10">
                                <input id="dm-sv" type="radio" name="dm-sign" checked={v.dVault} onChange={v.pickVault} className="check" />
                                The vault accounts of the form
                              </label>
                              <label htmlFor="dm-st" className="row middle gap-10">
                                <input id="dm-st" type="radio" name="dm-sign" checked={v.dTyped} onChange={v.pickTyped} className="check" />
                                My own account, typed now for this run only (never saved)
                              </label>
                            </fieldset>
                            {v.dTyped ? (
                              <div className="row wrap gap-10">
                                <label htmlFor="dm-tk" className="col gap-4 w-500 min-0" style={{ flex: '1 1 240px' }}>
                                  Kind of account
                                  <select
                                    id="dm-tk"
                                    value={v.dKind}
                                    onChange={v.onKind}
                                    className="border-box same-font ink"
                                    style={{
                                      width: '100%',
                                      minHeight: '44px',
                                      padding: '0 12px',
                                      background: '#ffffff',
                                      border: '1px solid #8a94b3',
                                      borderRadius: '10px',
                                    }}
                                  >
                                    <option value="directory">Company ID (a directory account: user@domain)</option>
                                    <option value="local">Nutanix local account (such as admin)</option>
                                  </select>
                                </label>
                                <label htmlFor="dm-tl" className="col gap-4 w-500 min-0" style={{ flex: '1 1 220px' }}>
                                  User name
                                  <input
                                    id="dm-tl"
                                    type="text"
                                    value={v.dLogin}
                                    onChange={v.onLogin}
                                    autoComplete="off"
                                    spellCheck="false"
                                    placeholder={v.dLoginPh}
                                    maxLength={'200' as any}
                                    className="border-box same-font ink"
                                    style={{
                                      width: '100%',
                                      minHeight: '44px',
                                      padding: '0 12px',
                                      background: '#ffffff',
                                      border: '1px solid #8a94b3',
                                      borderRadius: '10px',
                                    }}
                                  />
                                </label>
                                <label htmlFor="dm-tp" className="col gap-4 w-500 min-0" style={{ flex: '1 1 220px' }}>
                                  Password or token
                                  <input
                                    id="dm-tp"
                                    type="password"
                                    value={v.dPass}
                                    onChange={v.onPass}
                                    autoComplete="new-password"
                                    maxLength={'500' as any}
                                    className="border-box same-font ink"
                                    style={{
                                      width: '100%',
                                      minHeight: '44px',
                                      padding: '0 12px',
                                      background: '#ffffff',
                                      border: '1px solid #8a94b3',
                                      borderRadius: '10px',
                                    }}
                                  />
                                </label>
                              </div>
                            ) : null}
                          </>
                        ) : null}
                        <div className="row wrap gap-8">
                          <button
                            type="button"
                            onClick={v.dryRun}
                            className="inline-row middle centered gap-8 w-600 border-box accent"
                            style={{ minHeight: '46px', padding: '0 18px', borderRadius: '12px', border: '1px solid #2346e8', background: '#ffffff' }}
                          >
                            Dry run
                          </button>
                          {v.o?.canRun ? (
                            <button type="button" onClick={v.run} className="btn main" style={{ textDecoration: 'none' }}>
                              {v.o?.runLabel}
                            </button>
                          ) : null}
                        </div>
                        <p className="m-0 fs-14 muted">{v.o?.dryHelp}</p>
                      </div>
                    ) : null}
                    {v.o?.runs?.map((r: any, i: number) => (
                      <div key={i} role="group" aria-label={r?.title} style={{ display: 'flex', flexDirection: 'column', gap: '6px', padding: '12px 14px', borderRadius: '12px', background: r?.bg }}>
                        <strong style={{ color: r?.fg }}>{r?.title}</strong>
                        {r?.error ? <p className="m-0">{r?.error}</p> : null}
                        {r?.steps?.map((x: any, i: number) => (
                          <div key={i} className="fs-15">
                            <span style={{ fontWeight: '600', color: x?.fg }}>
                              {x?.mark} {x?.name}
                            </span>
                            {': '}
                            {x?.result}
                            {x?.keptText ? (
                              <span className="muted">
                                {'. Kept: '}
                                {x?.keptText}
                              </span>
                            ) : null}
                            {x?.req ? (
                              <details style={{ marginTop: '4px' }}>
                                <summary className="muted" style={{ cursor: 'pointer' }}>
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
                                    background: '#101a3a',
                                    color: '#e6ebff',
                                    maxHeight: '320px',
                                    overflow: 'auto',
                                  }}
                                >
                                  {x?.req}
                                </pre>
                                {x?.answer ? (
                                  <pre
                                    className="mono break"
                                    style={{
                                      fontSize: '13px',
                                      whiteSpace: 'pre-wrap',
                                      margin: '6px 0 0',
                                      padding: '10px 12px',
                                      borderRadius: '10px',
                                      background: '#101a3a',
                                      color: '#e6ebff',
                                      maxHeight: '320px',
                                      overflow: 'auto',
                                    }}
                                  >
                                    {x?.answer}
                                  </pre>
                                ) : null}
                              </details>
                            ) : null}
                          </div>
                        ))}
                      </div>
                    ))}
                  </section>
                ) : null}
                {v.o?.adreset}
                {v.o?.reasonText ? (
                  <div style={{ padding: '16px 20px', borderRadius: '16px', background: v.o?.reasonBg }}>
                    <h2 className="w-650" style={{ margin: '0 0 4px', fontSize: '17px' }}>
                      {v.o?.reasonTitle}
                    </h2>
                    <p className="m-0 pre-line break">{v.o?.reasonText}</p>
                  </div>
                ) : null}
                <details style={{ padding: '0 4px' }}>
                  <summary className="muted" style={{ cursor: 'pointer' }}>
                    History
                  </summary>
                  <ul className="muted fs-15" style={{ margin: '8px 0 0', paddingLeft: '18px' }}>
                    {v.o?.events?.map((e: any, i: number) => (
                      <li key={i}>{e}</li>
                    ))}
                  </ul>
                </details>
              </div>
              <div className="min-0 col gap-16" style={{ flex: '1 1 320px', padding: '20px', borderRadius: '16px', background: '#eef1f8' }}>
                {v.o?.canApprove ? (
                  <div className="col gap-10">
                    <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
                      Manager
                    </h2>
                    <label htmlFor="dm-reason" className="off">
                      A reason, needed to refuse
                    </label>
                    <textarea
                      id="dm-reason"
                      rows={'3' as any}
                      value={v.note}
                      onChange={v.onNote}
                      maxLength={'1000' as any}
                      placeholder="A reason, needed to refuse"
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
                    <div className="row wrap gap-8">
                      <button type="button" onClick={v.approve} className="btn main" style={{ textDecoration: 'none' }}>
                        Approve
                      </button>
                      <button type="button" onClick={v.refuse} disabled={v.noNote} className="btn" style={{ textDecoration: 'none' }}>
                        Refuse
                      </button>
                    </div>
                  </div>
                ) : null}
                {v.o?.canWork ? (
                  <div className="col gap-10">
                    <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
                      {v.o?.teamTitle}
                    </h2>
                    {v.o?.ops ? (
                      <>
                        <p className="m-0 muted fs-15">IT operations opens filled in from this demand: you read each step, then write it. The demand is then done.</p>
                        <button
                          type="button"
                          onClick={v.o?.openOps}
                          className="inline-row middle centered w-600 border-box"
                          style={{
                            minHeight: '46px',
                            padding: '0 20px',
                            borderRadius: '12px',
                            border: '1px solid #2346e8',
                            background: '#2346e8',
                            color: '#ffffff',
                          }}
                        >
                          Open it in IT operations
                        </button>
                      </>
                    ) : null}
                    {v.o?.canTake ? (
                      <button type="button" onClick={v.take} className="btn main" style={{ textDecoration: 'none', alignSelf: 'flex-start' }}>
                        Take it
                      </button>
                    ) : null}
                    <label htmlFor="dm-done" className="w-500">
                      What was done, or why it cannot be
                    </label>
                    <textarea
                      id="dm-done"
                      rows={'3' as any}
                      value={v.note}
                      onChange={v.onNote}
                      maxLength={'1000' as any}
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
                    <div className="row wrap gap-8">
                      <button type="button" onClick={v.done} className="btn main" style={{ textDecoration: 'none' }}>
                        Mark done
                      </button>
                      <button type="button" onClick={v.refuse} disabled={v.noNote} className="btn" style={{ textDecoration: 'none' }}>
                        Refuse
                      </button>
                    </div>
                  </div>
                ) : null}
                <div className="col gap-10">
                  <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
                    Messages
                  </h2>
                  {v.o?.msgs?.map((m: any, i: number) => (
                    <div key={i} style={{ padding: '10px 14px', borderRadius: '12px', background: '#ffffff' }}>
                      <span className="block fs-14 w-600">{m?.who}</span>
                      <span className="block pre-line break">{m?.text}</span>
                    </div>
                  ))}
                  {v.o?.noMsg ? <p className="m-0 muted">No message yet.</p> : null}
                  <label htmlFor="dm-msg" className="off">
                    Write to the person or the team
                  </label>
                  <textarea
                    id="dm-msg"
                    rows={'2' as any}
                    value={v.msg}
                    onChange={v.onMsg}
                    maxLength={'1000' as any}
                    placeholder="Write to the person or the team"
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
                  <button type="button" onClick={v.sendMsg} disabled={v.noMsg} className="btn" style={{ textDecoration: 'none', alignSelf: 'flex-start' }}>
                    Send the message
                  </button>
                </div>
                {v.o?.canCancel ? (
                  <button
                    type="button"
                    onClick={v.cancel}
                    className="inline-row middle centered gap-8 w-600 border-box"
                    style={{
                      minHeight: '46px',
                      padding: '0 20px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      border: '1px solid #dce1ee',
                      background: '#ffffff',
                      alignSelf: 'flex-start',
                      color: '#7a1712',
                    }}
                  >
                    {v.cancelLabel}
                  </button>
                ) : null}
              </div>
            </div>
          </section>
        ) : null}
      </div>
    </Shell>
  );
}
