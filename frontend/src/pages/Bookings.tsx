import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { Fragment } from 'react';
import { act, call, load } from '../core/api';
import { BK, CD_ST, cdDefs, cdLines } from '../core/clusters';
import { DAY, dateField, dateText, dayN, fromIso, isoDay, isoText } from '../core/dates';
import { Base } from '../core/page';
import { S, me, nOf, readOnly, roToast, toast } from '../core/state';
import type { Booked, StateDef } from '../core/answers';
import type { ChangeEvent } from 'react';

export interface BookingsForm {
  cl: string[];
  def: string;
  start: string;
  end: string;
  what: string;
  size: string;
  cpu: string;
  mem: string;
  disk: string;
  net: string;
  netText: string;
  rep: boolean;
  after: string;
  why: string;
}
export interface BookingsState {
  tab: string;
  w: number;
  open: null | string;
  form: null | BookingsForm;
  reason: string;
  cDel: boolean;
  newOpt: string;
  cfg: null | { clusters: Record<string, never> | { [k: string]: { on: boolean; note: string } }; maxDays: number; opts: string[] };
  busy: boolean;
  cal: any;
  calM: number;
  typed: any;
  dp: any;
}
export interface OutVals2 {
  subtitle: string;
  tabs: { name: string; on: boolean; bg: string; fw: number; pick: () => void }[];
  add: () => void;
  myNote: string;
  tCal: boolean;
  tMine: boolean;
  tWait: boolean;
  tDeploy: boolean;
  tClusters: boolean;
  tForm: boolean;
  tOne: boolean;
  ticks?: { left: string; label: string; fg: string; fw: number }[];
  rows?: { name: string; sub: string; h: string; bars: { top: string; left: string; width: string; label: string; al: string; bg: string; fg: string; bd: string; open: () => void }[] }[];
  todayLeft?: string;
  noClusters?: string;
  legend?: { name: string; bg: string }[];
  prevWeeks?: () => void;
  nextWeeks?: () => void;
  nowWeeks?: () => void;
  mine?: { title: string; sub: string; st: string; stBg: string; stFg: string; clash: string; open: () => void }[];
  noMine?: string;
  waits?: { title: string; sub: string; st: string; stBg: string; stFg: string; clash: string; open: () => void }[];
  noWait?: string;
  cls?: any[];
  maxDays?: string;
  onMaxDays?: any;
  optRows?: { name: string; aria: string; remove: () => void }[];
  newOpt?: string;
  onNewOpt?: any;
  addOpt?: () => void;
  defCards?: any[];
  deployLead?: string;
  noDefs?: string;
  pick?: any[];
  formTitle?: string;
  isDef?: boolean;
  notDef?: boolean;
  defName?: string;
  defInfo?: string;
  fStart?: any;
  fEnd?: any;
  daysText?: string;
  what?: any;
  whatOpts?: string[];
  onWhat?: any;
  whole?: boolean;
  part?: boolean;
  onWhole?: () => void;
  onPart?: () => void;
  cpu?: any;
  mem?: any;
  disk?: any;
  onCpu?: any;
  onMem?: any;
  onDisk?: any;
  nets?: { id: string; name: string; on: boolean; pick: () => void }[];
  netDetail?: boolean;
  netLabel?: string;
  netText?: any;
  onNetText?: any;
  two?: boolean;
  rep?: any;
  onRep?: () => void;
  clean?: boolean;
  keep?: boolean;
  onClean?: () => void;
  onKeep?: () => void;
  why?: any;
  onWhy?: any;
  whyLeft?: string;
  hasClash?: boolean;
  clashes?: string[];
  clashTitle?: string;
  nextFree?: () => void;
  fErr?: string;
  cantSend?: boolean;
  sendLabel?: string;
  closeForm?: () => void;
  send?: any;
  dp?: undefined | { on: boolean };
  o?: any;
  back?: undefined | (() => void);
  reason?: undefined | string;
  onReason?: any;
  cantRefuse?: undefined | boolean;
  approve?: undefined | (() => void);
  refuse?: undefined | (() => void);
  endNow?: undefined | (() => void);
  cancelLabel?: undefined | string;
  cancel?: undefined | (() => void);
}

export const bkToday = () => isoDay(dayN(0));

export const bkCl = (id: string) => BK().clusters.find((c) => c.id === id) || S.elements.find((e) => e.id === id) || { id, name: 'a deleted cluster' };

export const bkActive = (b: Booked) => (b.st === 'booked' || b.st === 'wait') && b.end >= bkToday();

export const bkCross = (a: any, b: Booked) => a.start <= b.end && b.start <= a.end && a.cl.some((c: any) => b.cl.includes(c));

export const bkClashes = (b: Booked) => BK().list.filter((x) => x.id !== b.id && bkActive(x) && bkCross(b, x));

export const bkDays = (b: any) => Math.round((fromIso(b.end) - fromIso(b.start)) / DAY) + 1;

export const bkFirst = (b: Booked) => (b.whoName || '').split(' ')[0];

export const bkTitle = (b: Booked) => b.cl.map((c: any) => bkCl(c).name).join(' and ');

export const bkWhen = (b: Booked) => isoText(b.start) + ' to ' + isoText(b.end) + ', ' + nOf(bkDays(b), 'day', 'days');

export function bkStatus(b: Booked) {
  const t = bkToday();
  if (b.st === 'wait') return ['Waiting for an admin', '#fff4d6', '#4a2f00'];
  if (b.st === 'refused') return ['Refused', '#fde8e6', '#7a0f15'];
  if (b.st === 'cancelled') return ['Cancelled', '#eef1f8', '#55607f'];
  const d = b.dep; // 2.2: a cluster to deploy
  if (d) {
    const r = d.run || {};
    if (d.running) return r.what === 'deploy' ? ['Being deployed', '#e3e9ff', '#10237a'] : ['Ending', '#fff4d6', '#4a2f00'];
    if (d.ended) return ['Ended', '#eef1f8', '#55607f'];
    if (d.made) return b.end < t ? ['Over: to end', '#fff4d6', '#4a2f00'] : ['Ready', '#e6f6ee', '#07452f'];
    if (r.what === 'deploy' && r.state === 'failed') return ['Deployment failed', '#fde8e6', '#7a0f15'];
    if (b.end < t) return ['Ended', '#eef1f8', '#55607f'];
    return ['Booked, to deploy', '#e3e9ff', '#10237a'];
  }
  if (b.end < t) return ['Ended', '#eef1f8', '#55607f'];
  if (b.start <= t) return ['In use', '#e6f6ee', '#07452f'];
  return ['Booked', '#e3e9ff', '#10237a'];
}

export const bkClashText = (x: any) =>
  x.cl.map((c: any) => bkCl(c).name).join(' and ') + ': ' + x.whoName + ', ' + isoText(x.start) + ' to ' + isoText(x.end) + ', ' + x.what + (x.st === 'wait' ? ' (waiting too)' : '');

export const bkLog = (l: any) => dateText(new Date(l[0]).getTime()) + ': ' + l[1];

export const bkWaiting = () => (S.role === 'Admin' ? BK().list.filter((b) => b.st === 'wait' && b.who !== me() && b.end >= bkToday()).length : 0);

export let bkTimer = null;

export class Bookings extends Base<BookingsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: BookingsState = { tab: 'cal', w: 0, open: null, form: null, reason: '', cDel: false, newOpt: '', cfg: null, busy: false, cal: null, calM: 0, typed: {}, dp: null };
  componentWillUnmount() {
    clearTimeout((this as any).runT);
  }
  newForm(def: string) {
    return {
      cl: def ? [def] : [],
      def: def || '',
      start: isoDay(dayN(1)),
      end: isoDay(dayN(5)),
      what: BK().opts[0] || 'Other',
      size: 'whole',
      cpu: '',
      mem: '',
      disk: '',
      net: def ? 'none' : 'vlan',
      netText: '',
      rep: false,
      after: 'clean',
      why: '',
    };
  }
  // 2.2: the run of a cluster to deploy, read again every 3 seconds while it goes on
  async readRun(id: string, quiet: boolean) {
    clearTimeout((this as any).runT);
    let r;
    try {
      r = await call('GET', `/api/bookings/${id}/run`);
    } catch (e) {
      return;
    }
    const was = this.state.dp && this.state.dp.id === id && this.state.dp.running;
    if (this.state.open !== id) return;
    this.setState({ dp: { ...(this.state.dp && this.state.dp.id === id ? this.state.dp : {}), id, ...r } });
    if (r.running) (this as any).runT = setTimeout(() => this.readRun(id, true), 3000);
    else if (was || !quiet) {
      await load();
      if (was) toast(r.run.state === 'ok' ? 'Done: ' + (r.run.text || '') : 'Stopped: ' + (r.run.text || ''));
    }
  }
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      guard = (f: () => void) => () => (readOnly() ? roToast() : f());
    const nWait = bkWaiting();
    const tabs = [
      ['cal', 'Calendar'],
      ['mine', 'My bookings'],
    ]
      .concat(cdDefs().defs.length ? [['deploy', 'Clusters to deploy']] : [])
      .concat(
        admin
          ? [
              ['wait', 'To answer' + (nWait ? ' (' + nWait + ')' : '')],
              ['clusters', 'Clusters'],
            ]
          : [],
      )
      .map(([k, name]) => {
        const on = s.tab === k && !s.open && !s.form;
        return {
          name,
          on,
          bg: on ? '#ffffff' : 'transparent',
          fw: on ? 600 : 500,
          pick: () => this.setState({ tab: k, open: null, form: null, cfg: null, cal: null, typed: {}, dp: null }),
        };
      });
    const mineWait = BK().list.filter((b) => b.who === me() && b.st === 'wait' && b.end >= bkToday()).length;
    const out: OutVals2 = {
      subtitle: 'Ask for one or two Nutanix clusters for a few days. When nobody else has them, they are yours at once; when the dates cross another booking, an admin answers.',
      tabs,
      add: guard(() => this.setState({ form: this.newForm(''), open: null, cal: null, typed: {} })),
      myNote: mineWait && !s.form && !s.open ? 'You have ' + (mineWait === 1 ? 'a booking' : mineWait + ' bookings') + ' waiting for an admin, because the dates cross another booking.' : '',
      tCal: !s.open && !s.form && s.tab === 'cal',
      tMine: !s.open && !s.form && s.tab === 'mine',
      tWait: admin && !s.open && !s.form && s.tab === 'wait',
      tDeploy: !s.open && !s.form && s.tab === 'deploy',
      tClusters: admin && !s.open && !s.form && s.tab === 'clusters',
      tForm: !!s.form,
      tOne: !!s.open && !s.form,
    };
    if (out.tCal) Object.assign(out, this.calVals());
    const cardOf = (b: any) => {
      const [st, bg, fg] = bkStatus(b),
        cx = b.st === 'wait' ? bkClashes(b) : [];
      return {
        title: bkTitle(b) + ', ' + b.what,
        sub: b.whoName + ', ' + bkWhen(b),
        st,
        stBg: bg,
        stFg: fg,
        clash: cx.length
          ? 'Crosses ' +
            cx
              .map(
                (x) =>
                  x.whoName +
                  ' on ' +
                  x.cl
                    .filter((c) => b.cl.includes(c))
                    .map((c) => bkCl(c).name)
                    .join(' and '),
              )
              .join('; ')
          : '',
        open: () => this.setState({ open: b.id, reason: '', cDel: false }),
      };
    };
    if (out.tMine) {
      const m = BK()
        .list.filter((b) => b.who === me())
        .sort((a, b) => (a.start < b.start ? 1 : -1));
      Object.assign(out, { mine: m.map(cardOf), noMine: m.length ? '' : 'No booking yet. Book a cluster to start.' });
    }
    if (out.tWait) {
      const w = BK().list.filter((b) => b.st === 'wait' && b.end >= bkToday());
      Object.assign(out, { waits: w.map(cardOf), noWait: w.length ? '' : 'Nothing to answer.' });
    }
    if (out.tClusters) Object.assign(out, this.clusterVals());
    if (out.tDeploy) Object.assign(out, this.deployVals(guard, admin));
    if (out.tForm) Object.assign(out, this.formVals(guard));
    if (out.tOne) Object.assign(out, this.oneVals(guard, admin));
    return out;
  }
  deployVals(guard: (a: () => void) => any, admin: boolean) {
    const dv = cdDefs();
    const cards = dv.defs.map((d) => {
      const [st, bg, fg] = (CD_ST as any)[d.st] || CD_ST.free,
        b = d.booking ? BK().list.find((x) => x.id === d.booking) : null,
        n = d.nodes,
        z = n[n.length - 1],
        open = () => {
          this.setState({ open: b!.id, reason: '', cDel: false, dp: null });
          this.readRun(b!.id, true);
        };
      return {
        name: d.name,
        st,
        stBg: bg,
        stFg: fg,
        sub: [d.where, d.n + ' nodes' + (d.model ? ' ' + d.model : ''), 'AOS ' + d.aos + ', AHV ' + d.ahv].filter(Boolean).join(' · ') + (admin && d.meth ? ' · ' + (dv.meth as any)[d.meth] : ''),
        addr: 'VIP ' + d.vip + ' · DSIP ' + d.dsip + ' · hosts ' + n[0].host + '–' + z.host.split('.').pop() + ' · VLAN ' + (d.vlan || '?'),
        next: b ? (b.who === me() ? 'Your booking: ' : b.whoName + ': ') + isoText(b.start) + ' to ' + isoText(b.end) : '',
        canBook: !d.kept,
        book: guard(() => this.setState({ form: this.newForm(d.id), open: null, cal: null, typed: {} })),
        canOpen: !!b && (admin || b.who === me()),
        open,
        openLabel: admin && d.st === 'booked' ? 'Deploy it' : admin && (d.st === 'ready' || d.st === 'over') ? 'End the booking' : 'Open the booking',
      };
    });
    return {
      defCards: cards,
      deployLead: admin
        ? 'Clusters defined in Administration, Cluster deployment, each deployed by its own method. Open a booking to deploy the cluster, then to end the booking.'
        : 'Clusters with their nodes and addresses ready. Book one: an admin deploys it for you, then you get its address, and its admin password in My secrets. At the end it is re-imaged: keep nothing on it.',
      noDefs: cards.length ? '' : 'No cluster to deploy yet.',
    };
  }
  calVals() {
    const s = this.state,
      lo = dayN(-7 + 7 * s.w),
      hi = lo + 56 * DAY,
      pct = (ms: number) => (((ms - lo) / (hi - lo)) * 100).toFixed(2) + '%',
      loI = isoDay(lo),
      hiI = isoDay(hi - DAY);
    const ticks = [];
    for (let i = 0; i < 56; i += 7) {
      const ms = lo + i * DAY;
      ticks.push({ left: pct(ms), label: dateText(ms).slice(0, 5), fg: '#55607f', fw: 400 });
    }
    const shown = BK().clusters.filter((c) => c.on || BK().list.some((b) => b.cl.includes(c.id) && b.end >= loI && b.start <= hiI));
    const rows = shown.map((c) => {
      const bs = BK()
          .list.filter((b) => b.cl.includes(c.id) && (b.st === 'booked' || b.st === 'wait') && b.end >= loI && b.start <= hiI)
          .sort((a, b) => (a.start < b.start ? -1 : 1)),
        lanes: string[] = [];
      const bars = bs.map((b) => {
        let l = lanes.findIndex((end) => end < b.start);
        if (l < 0) {
          l = lanes.length;
          lanes.push(b.end);
        } else lanes[l] = b.end;
        const a = Math.max(fromIso(b.start), lo),
          z = Math.min(fromIso(b.end) + DAY, hi),
          [st] = bkStatus(b),
          w = b.st === 'wait',
          ended = st === 'Ended';
        return {
          top: 10 + l * 38 + 'px',
          left: pct(a),
          width: (((z - a) / (hi - lo)) * 100).toFixed(2) + '%',
          label: bkFirst(b) + ', ' + b.what,
          al:
            b.whoName +
            ', ' +
            b.what +
            ', ' +
            bkWhen(b) +
            ', ' +
            st.toLowerCase() +
            (b.cl.length > 1
              ? ', with ' +
                b.cl
                  .filter((x) => x !== c.id)
                  .map((x) => bkCl(x).name)
                  .join(' ')
              : ''),
          bg: w ? '#fff4d6' : ended ? '#dce1ee' : b.who === me() ? '#2346e8' : '#6f86f0',
          fg: w ? '#4a2f00' : ended ? '#55607f' : '#ffffff',
          bd: w ? '1.5px dashed #b07800' : '0',
          open: () => this.setState({ open: b.id, reason: '', cDel: false }),
        };
      });
      return { name: c.name, sub: c.on ? c.note || 'Can be booked' : 'Not open to booking', h: Math.max(52, 20 + lanes.length * 38) + 'px', bars };
    });
    const now = dayN(0);
    return {
      ticks,
      rows,
      todayLeft: now >= lo && now < hi ? pct(now) : '',
      noClusters: rows.length ? '' : 'No cluster can be booked yet.' + (S.role === 'Admin' ? ' Open clusters in the tab Clusters.' : ' An admin opens them.'),
      legend: [
        ['Mine', '#2346e8'],
        ['Booked', '#6f86f0'],
        ['Waiting for an admin', '#fff4d6'],
        ['Ended', '#dce1ee'],
      ].map(([name, bg]) => ({ name, bg })),
      prevWeeks: () => this.setState({ w: s.w - 4 }),
      nextWeeks: () => this.setState({ w: s.w + 4 }),
      nowWeeks: () => this.setState({ w: 0 }),
    };
  }
  formVals(guard: (a: () => Promise<void>) => any) {
    const s = this.state,
      f = s.form,
      up = (o: any) => this.setState({ form: { ...this.state.form, ...o } }),
      t = bkToday(),
      max = BK().maxDays;
    const open = BK().clusters.filter((c) => c.on && !c.def),
      isDef = !!f!.def,
      dd = isDef ? cdDefs().defs.find((x) => x.id === f!.def) : null;
    const pick = open.map((c) => {
      const on = f!.cl.includes(c.id),
        busy = BK()
          .list.filter((b) => bkActive(b) && b.cl.includes(c.id))
          .sort((a, b) => (a.start < b.start ? -1 : 1))[0];
      return {
        id: 'bk-c-' + c.id,
        name: c.name,
        on,
        off: !on && f!.cl.length >= 2,
        sub: (c.note || '') + (busy ? (c.note ? '. ' : '') + 'Next booking: ' + isoText(busy.start) + ' to ' + isoText(busy.end) : ''),
        toggle: () => up({ cl: on ? f!.cl.filter((x: any) => x !== c.id) : f!.cl.concat(c.id), rep: on && f!.cl.length === 2 ? false : f!.rep }),
      };
    });
    const b = { id: '', ...f },
      ok = f!.cl.length && f!.start && f!.end && f!.end >= f!.start,
      cx = ok ? bkClashes(b as any) : [],
      n = ok ? bkDays(b) : 0;
    const num = (v: any) => v.replace(/[^\d]/g, ''),
      why = f!.why.trim();
    const err = !f!.cl.length
      ? 'Choose one or two clusters.'
      : !f!.start || !f!.end
        ? 'Give the start and the end date.'
        : f!.start < t
          ? 'The start date is in the past.'
          : f!.end < f!.start
            ? 'The end date is before the start date.'
            : n > max
              ? 'A booking is at most ' + nOf(max, 'day', 'days') + '. Ask again for what comes next.'
              : f!.size === 'part' && !(+f!.cpu || +f!.mem || +f!.disk)
                ? 'Say how much of the cluster: CPU cores, memory or storage.'
                : isDef && cx.length
                  ? 'These dates cross another booking of ' + (dd ? dd.name : 'this cluster') + ': choose other dates.'
                  : why.length < 20
                    ? 'Say why, in a sentence or two (at least 20 characters).'
                    : '';
    const nextFree = () => {
      const len = bkDays(b) - 1;
      let st = f!.start < t ? t : f!.start;
      for (let i = 0; i < 400; i++) {
        const tryB = { ...b, start: st, end: isoDay(fromIso(st) + len * DAY) };
        if (!bkClashes(tryB as any).length) {
          up({ start: tryB.start, end: tryB.end });
          this.setState({ typed: {} });
          return toast('Free from ' + isoText(tryB.start) + ' to ' + isoText(tryB.end));
        }
        st = isoDay(fromIso(st) + DAY);
      }
      toast('No free dates in the next year');
    };
    const nets = [
      ['vlan', 'A VLAN of the lab'],
      ['vpc', 'An overlay VPC'],
      ['none', 'No network needed'],
    ];
    return {
      pick,
      formTitle: isDef ? 'Book ' + (dd ? dd.name : 'a cluster to deploy') : 'Book one or two clusters',
      isDef,
      notDef: !isDef,
      defName: dd ? dd.name + ': ' + dd.n + ' nodes' + (dd.model ? ' ' + dd.model : '') + ', AOS ' + dd.aos + ', AHV ' + dd.ahv + ', VIP ' + dd.vip : '',
      defInfo:
        'An admin deploys it for you before the first day, in about 90 minutes. Then you get its address, and its admin password in My secrets. Nobody shares it with you. At the end an admin re-images it: keep nothing on it.',
      fStart: dateField(this, 'start', 'Start date', f!.start, (v) => up({ start: v })),
      fEnd: dateField(this, 'end', 'End date', f!.end, (v) => up({ end: v })),
      daysText: n > 0 ? nOf(n, 'day', 'days') + ', ends in the evening of the end date.' : '',
      what: f!.what,
      whatOpts: BK().opts,
      onWhat: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ what: e.target.value }),
      whole: f!.size === 'whole',
      part: f!.size === 'part',
      onWhole: () => up({ size: 'whole' }),
      onPart: () => up({ size: 'part' }),
      cpu: f!.cpu,
      mem: f!.mem,
      disk: f!.disk,
      onCpu: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ cpu: num(e.target.value).slice(0, 4) }),
      onMem: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ mem: num(e.target.value).slice(0, 5) }),
      onDisk: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ disk: (/^\d{0,4}(\.\d?)?/.exec(e.target.value.replace(/[^\d.]/g, '')) || [''])[0] }),
      nets: nets.map(([id, name]) => ({ id: 'bk-n-' + id, name, on: f!.net === id, pick: () => up({ net: id }) })),
      netDetail: f!.net !== 'none',
      netLabel: f!.net === 'vpc' ? 'Which VPC, or what it needs (optional)' : 'Which VLAN, or how many addresses (optional)',
      netText: f!.netText,
      onNetText: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ netText: e.target.value.slice(0, 120) }),
      two: f!.cl.length === 2,
      rep: f!.rep,
      onRep: () => up({ rep: !f!.rep }),
      clean: f!.after === 'clean',
      keep: f!.after === 'keep',
      onClean: () => up({ after: 'clean' }),
      onKeep: () => up({ after: 'keep' }),
      why: f!.why,
      onWhy: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ why: e.target.value.slice(0, 500) }),
      whyLeft: 500 - f!.why.length + ' characters left',
      hasClash: cx.length > 0,
      clashes: cx.map(bkClashText),
      clashTitle: isDef
        ? 'These dates cross another booking of this cluster: choose other dates.'
        : 'These dates cross ' + (cx.length === 1 ? 'another booking' : cx.length + ' other bookings') + ': your booking will wait for an admin.',
      nextFree,
      fErr: err,
      cantSend: !!err || s.busy,
      sendLabel: cx.length && !isDef ? 'Ask an admin' : 'Book',
      closeForm: () => this.setState({ form: null, cal: null, typed: {} }),
      send: guard(async () => {
        if (err || this.state.busy) return;
        this.setState({ busy: true });
        const d = await act('POST', '/api/bookings', {
          cl: f!.cl,
          start: f!.start,
          end: f!.end,
          what: f!.what,
          size: f!.size,
          cpu: f!.cpu,
          mem: f!.mem,
          disk: f!.disk,
          net: f!.net,
          netText: f!.netText,
          rep: f!.rep && f!.cl.length === 2,
          after: f!.after,
          why,
        });
        this.setState({ busy: false });
        if (!d) return;
        const nb = BK().list.find((x) => x.id === d.id);
        this.setState({ form: null, open: d.id, cal: null, typed: {} });
        toast(
          isDef
            ? 'Booked: an admin deploys ' + (dd ? dd.name : 'it') + ' for you before ' + isoText(f!.start)
            : d.st === 'wait'
              ? 'Sent: an admin answers'
              : 'Booked: ' + (nb ? bkTitle(nb) : 'the clusters') + (f!.cl.length > 1 ? ' are' : ' is') + ' yours from ' + isoText(f!.start),
        );
      }),
    };
  }
  oneVals(guard: (f: () => void) => () => void, admin: boolean) {
    const s = this.state,
      b = BK().list.find((x) => x.id === s.open);
    if (!b) return { tOne: false };
    const [st, bg, fg] = bkStatus(b),
      cx = bkClashes(b),
      t = bkToday(),
      mine = b.who === me(),
      live = b.st === 'booked' || b.st === 'wait';
    const facts = [
      ['Asked by', b.whoName],
      ['Dates', bkWhen(b)],
      ['Deployment', b.what],
      ['How much', b.size === 'whole' ? 'The whole cluster' : [b.cpu && b.cpu + ' CPU cores', b.mem && b.mem + ' GB of memory', b.disk && b.disk + ' TB of storage'].filter(Boolean).join(', ')],
      ['Network', { vlan: 'A VLAN of the lab', vpc: 'An overlay VPC', none: 'No network needed' }[b.net] + (b.netText ? ': ' + b.netText : '')],
    ]
      .concat(b.cl.length === 2 ? [['Replication', b.rep ? 'Between the two clusters' : 'No']] : [])
      .concat([
        ['At the end', b.after === 'clean' ? 'Clean the clusters' : 'Kept; ' + bkFirst(b) + ' cleans'],
        ['Justification', b.why],
      ])
      .concat(b.reason ? [['Reason of the refusal', b.reason]] : []);
    const post = (path: string, body: undefined | { reason: string }, ok: string) => act('POST', `/api/bookings/${b.id}/${path}`, body, ok);
    const dd = b.dep ? cdDefs().defs.find((x) => x.id === b.cl[0]) : null;
    if (dd) {
      // 2.2: a cluster to deploy: what it is instead of how much and which network
      facts.splice(
        2,
        facts.length - 2,
        ['Deployment', b.what],
        ['Cluster', dd.n + ' nodes' + (dd.model ? ' ' + dd.model : '') + ', AOS ' + dd.aos + ', AHV ' + dd.ahv + (dd.where ? ', ' + dd.where : '')],
        ['Addresses', 'Prism Element https://' + dd.vip + ':9440 · DSIP ' + dd.dsip + ' · VLAN ' + (dd.vlan || '?')],
        ['Justification', b.why],
      );
      if ((this as any).reading !== b.id) {
        (this as any).reading = b.id;
        setTimeout(() => this.readRun(b.id, true), 0);
      }
    }
    return {
      dp: dd ? this.dpVals(b, dd, guard, admin) : { on: false },
      o: {
        title: bkTitle(b),
        st,
        stBg: bg,
        stFg: fg,
        facts: facts.map(([k, v]) => ({ k, v })),
        hasClash: live && cx.length > 0,
        clashes: live ? cx.map(bkClashText) : [],
        clashTitle: b.st === 'wait' ? 'Why it waits: the dates cross' : 'Shares the cluster with',
        log: b.log.map(bkLog),
        canAnswer: admin && b.st === 'wait' && !mine && b.end >= t,
        canEnd: mine && b.st === 'booked' && b.start <= t && b.end >= t,
        canCancel: (mine || admin) && live && b.start > t && !(b.dep && (b.dep.made || b.dep.running)),
      },
      back: () => {
        clearTimeout((this as any).runT);
        (this as any).reading = null;
        this.setState({ open: null, dp: null });
      },
      reason: s.reason,
      onReason: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ reason: e.target.value.slice(0, 200) }),
      cantRefuse: !s.reason.trim(),
      approve: guard(async () => {
        if (await post('approve', undefined, 'Approved')) this.setState({ open: null, tab: 'wait' });
      }),
      refuse: guard(async () => {
        if (await post('refuse', { reason: s.reason.trim() }, 'Refused')) this.setState({ open: null, tab: 'wait', reason: '' });
      }),
      endNow: guard(() => post('end', undefined, 'Given back: the clusters are free from tomorrow')),
      cancelLabel: s.cDel ? 'Click again to cancel the booking' : 'Cancel the booking',
      cancel: guard(async () => {
        if (!s.cDel) return this.setState({ cDel: true });
        await post('cancel', undefined, 'Booking cancelled');
        this.setState({ cDel: false });
      }),
    };
  }
  // 2.2: deploy a cluster for its booking, follow the run, end the booking
  dpVals(b: Booked, d: StateDef, guard: (a: () => Promise<void>) => any, admin: boolean) {
    const s = this.state,
      x = s.dp && s.dp.id === b.id ? s.dp : { id: b.id },
      dep = b.dep,
      running = x.running !== undefined ? x.running : dep!.running,
      made = x.made !== undefined ? x.made : dep!.made,
      ended = x.ended !== undefined ? x.ended : dep!.ended,
      r = x.run || null,
      t = bkToday(),
      on = x.on || d.nodes.map(() => true),
      up = (o: { busy: string; chk: null } | { busy: string } | { how: string }) => this.setState({ dp: { ...x, ...o } }),
      how = x.how || 'reimage',
      typed = x.typed || '';
    const STEP = {
      ok: ['✓', '#14532d', 'Done: '],
      bad: ['✕', '#7a1712', 'Failed: '],
      warn: ['!', '#6b4300', 'To do by hand: '],
      run: ['…', '#2346e8', 'Going on: '],
    };
    const WHAT: any = { deploy: 'Deployment', continue: 'Deployment, continued', destroy: 'Destroy', reimage: 'Re-image', keep: 'Keep it' };
    const okRun = r && r.state === 'ok',
      badRun = r && (r.state === 'failed' || r.state === 'stopped');
    const canDeploy = admin && b.st === 'booked' && !made && !running && !ended && b.end >= t;
    const checked = x.chk && x.chkFor === JSON.stringify(on),
      chkOk = checked && x.chk.every((l: any) => l.ok),
      n = on.filter(Boolean).length;
    const HOWS = [
      [
        'reimage',
        'Re-image it',
        'For the next booking. ' +
          (d.meth === 'fnd' ? 'The Foundation VM images the nodes again through IPMI' : 'The cluster is destroyed from its first CVM, then Foundation Central images the nodes again') +
          ': AOS ' +
          d.aos +
          ' and AHV ' +
          d.ahv +
          ', nothing left on them. About 60 to 90 minutes.',
      ],
      ['destroy', 'Destroy the cluster', 'Quicker: cluster stop and cluster destroy on its first CVM. The nodes keep their images, without a cluster; the next deployment images them anyway.'],
      ['keep', 'Keep it', 'It stays as a cluster of the lab, in Components, and is no longer offered for booking. Its admin password changes, so the booking ends for ' + b.whoName + '.'],
    ];
    return {
      on: true,
      name: d.name,
      title:
        made && !running ? d.name + ' is deployed' : running ? WHAT[(r && r.what) || 'deploy'] + ' of ' + d.name + ', going on' : ended ? d.name + ': the booking is over' : 'Deployment of ' + d.name,
      ready:
        made && !running
          ? 'Prism Element: https://' +
            d.vip +
            ':9440, as admin. ' +
            (b.who === me()
              ? 'Its password is in My secrets, as ' + d.name + ' admin.'
              : 'Its password is in My secrets of ' + b.whoName + (admin ? ', and in the vault as admin · Prism Element ' + d.name + '.' : '.'))
          : '',
      wait: !admin && !made && !running && !ended && b.st === 'booked' ? 'An admin deploys it before the first day. This page shows each step while it goes on.' : '',
      canDeploy,
      how: 'With ' + ((cdDefs().meth as any)?.[d.meth as any] || d.meth) + '. Check before running reads each node and the servers, and changes nothing.',
      nodes: d.nodes.map((nd, i) => ({
        id: 'dp-n-' + i,
        name: nd.name,
        pos: nd.pos,
        on: on[i],
        sub: 'IPMI ' + nd.ipmi + ' · host ' + nd.host + ' · CVM ' + nd.cvm,
        toggle: () => up({ on: on.map((v: any, j: number) => (j === i ? !v : v)) } as any),
      })),
      busy: !!x.busy,
      checkLabel: x.busy === 'check' ? 'Checking' : 'Check before running',
      check: async () => {
        up({ busy: 'check', chk: null });
        try {
          const res = await call('POST', `/api/bookings/${b.id}/deploy/check`, { on });
          this.setState({ dp: { ...this.state.dp, busy: '', chk: res.lines, chkFor: JSON.stringify(on) } });
        } catch (e) {
          this.setState({ dp: { ...this.state.dp, busy: '', chk: [{ k: 'Check', ok: false, t: errorText(e) }], chkFor: JSON.stringify(on) } });
        }
      },
      cantDeploy: !chkOk || n < 3 || !!x.busy,
      deployHint: n < 3 ? 'Tick at least 3 nodes.' : !checked ? 'Check before running first.' : !chkOk ? 'Fix what failed, then check again.' : 'Checked again just before anything is sent.',
      deploy: guard(async () => {
        up({ busy: 'deploy' });
        const res = await act('POST', `/api/bookings/${b.id}/deploy`, { on }, 'Deployment started: follow it here');
        this.setState({ dp: { ...this.state.dp, busy: '', chk: null } });
        if (res) this.readRun(b.id, true);
      }),
      hasChk: canDeploy && !!x.chk,
      chk: cdLines(x.chk),
      hasRun: !!(r && r.steps && r.steps.length),
      runTitle: r ? (WHAT[r.what] || r.what) + ', by ' + r.by + ', started ' + dateText(new Date(r.at).getTime()) : '',
      steps: ((r && r.steps) || []).map((st: any) => {
        const [m, c, word] = (STEP as any)[st.st] || STEP.run;
        return { k: st.k, t: st.t, m, c, word: st.st === 'run' && !running ? 'Stopped: ' : word };
      }),
      runText: r && !running ? r.text || '' : '',
      runBg: okRun ? '#e6f6ee' : badRun ? '#fde8e6' : '#eef1f8',
      runFg: okRun ? '#07452f' : badRun ? '#7a0f15' : '#101a3a',
      canEnd: admin && made && !running,
      // 2.3: a deployment stopped after the cluster was created goes on from there
      canContinue: admin && !running && !!(r && r.canContinue),
      cont: guard(async () => {
        up({ busy: 'continue' });
        const res = await act('POST', `/api/bookings/${b.id}/deploy/continue`, {}, 'Continued: follow it here');
        this.setState({ dp: { ...this.state.dp, busy: '' } });
        if (res) this.readRun(b.id, true);
      }),
      hows: HOWS.map(([k, name, hint]) => ({ id: 'dp-h-' + k, name, hint, on: how === k, pick: () => up({ how: k }) })),
      needTyped: how !== 'keep',
      typedLabel: 'Type ' + d.name + ' to confirm: its VMs and data are lost',
      typed,
      onTyped: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ typed: e.target.value } as any),
      endLabel: ({ reimage: 'Re-image it', destroy: 'Destroy the cluster', keep: 'Keep it' } as any)[how],
      cantEnd: (how !== 'keep' && typed.trim() !== d.name) || !!x.busy,
      finish: guard(async () => {
        up({ busy: 'end' });
        const res = await act('POST', `/api/bookings/${b.id}/finish`, { how, typed: typed.trim() }, 'Started: follow it here');
        this.setState({ dp: { ...this.state.dp, busy: '', typed: '' } });
        if (res) this.readRun(b.id, true);
      }),
    };
  }
  // admins: a copy of the setting, saved after each change (text fields after a short pause)
  clusterVals() {
    const s = this.state,
      base = { clusters: Object.fromEntries(BK().clusters.map((c) => [c.id, { on: c.on, note: c.note }])), maxDays: BK().maxDays, opts: BK().opts };
    const cfg = s.cfg || base;
    const save = (next: { clusters: Record<string, never> | { [k: string]: { on: boolean; note: string } }; maxDays: number; opts: string[] }, later?: undefined | boolean) => {
      this.setState({ cfg: next });
      clearTimeout(bkTimer as any);
      const go_ = async () => {
        const d = await act('PUT', '/api/booking-settings', next);
        if (d) this.setState({ cfg: null });
      };
      if (later) bkTimer = setTimeout(go_, 700) as any;
      else go_();
    };
    const upC = (id: string, o: { on?: boolean; note?: string }, later?: boolean) =>
      save({ ...cfg, clusters: { ...cfg.clusters, [id]: { on: false, note: '', ...(cfg.clusters as any)[id], ...o } as any } }, later);
    return {
      cls: BK().clusters.map((e) => {
        const c = (cfg.clusters as any)[e.id] || { on: false, note: '' };
        return {
          id: 'bk-on-' + e.id,
          name: e.name,
          sub: e.desc || '',
          on: !!c.on,
          onText: c.on ? 'Yes' : 'No',
          onAria: e.name + ' can be booked',
          toggle: () => {
            upC(e.id, { on: !c.on });
            toast(e.name + (c.on ? ' can no longer be booked' : ' can be booked'));
          },
          note: c.note || '',
          noteAria: 'What people see about ' + e.name,
          onNote: (ev: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upC(e.id, { note: ev.target.value.slice(0, 120) } as any, true),
        };
      }),
      maxDays: String(cfg.maxDays),
      onMaxDays: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
        const v = +e.target.value.replace(/\D/g, '').slice(0, 3);
        save({ ...cfg, maxDays: Math.min(365, Math.max(1, v || 1)) }, true);
      },
      optRows: cfg.opts.map((o) => ({
        name: o,
        aria: 'Remove ' + o,
        remove: () => (cfg.opts.length > 1 ? save({ ...cfg, opts: cfg.opts.filter((x) => x !== o) }) : toast('Keep at least one choice')),
      })),
      newOpt: s.newOpt,
      onNewOpt: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ newOpt: e.target.value.slice(0, 40) }),
      addOpt: () => {
        const v = s.newOpt.trim();
        if (!v) return;
        if (cfg.opts.some((o) => o.toLowerCase() === v.toLowerCase())) return toast('Already in the list');
        save({ ...cfg, opts: cfg.opts.concat(v) });
        this.setState({ newOpt: '' });
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Bookings['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Bookings" v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 360px' }}>
            <h1 className="h1">Cluster booking</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
          <div className="row wrap middle gap-8">
            <div role="group" aria-label="View" className="inline-row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8' }}>
              {v.tabs?.map((tb, i) => (
                <button
                  key={i}
                  type="button"
                  aria-pressed={tb?.on}
                  onClick={tb?.pick}
                  style={{ minHeight: '40px', padding: '0 16px', border: '0', borderRadius: '10px', background: tb?.bg, color: '#101a3a', fontWeight: tb?.fw }}
                >
                  {tb?.name}
                </button>
              ))}
            </div>
            <button type="button" onClick={v.add} className="btn main" style={{ textDecoration: 'none' }}>
              <Icon name="plus" />
              Book a cluster
            </button>
          </div>
        </div>
        {v.myNote ? (
          <div className="row gap-12 ink" style={{ padding: '12px 16px', borderRadius: '12px', background: '#e3e9ff' }}>
            <Icon name="clock" />
            <div className="min-0 break">{v.myNote}</div>
          </div>
        ) : null}
        {v.tCal ? (
          <section aria-label="Calendar" className="col gap-12">
            <div className="row wrap middle fs-14 muted" style={{ gap: '8px 20px' }}>
              {v.legend?.map((lg: any, i: number) => (
                <span key={i} className="inline-row middle gap-8">
                  <span aria-hidden="true" style={{ width: '22px', height: '12px', borderRadius: '6px', background: lg?.bg }} />
                  {lg?.name}
                </span>
              ))}
              <span className="push inline-row gap-4">
                <button
                  type="button"
                  onClick={v.prevWeeks}
                  className="inline-row middle centered gap-8 w-600 border-box ink"
                  style={{
                    borderRadius: '12px',
                    textDecoration: 'none',
                    border: '1px solid #dce1ee',
                    background: '#ffffff',
                    minHeight: '40px',
                    padding: '0 14px',
                  }}
                >
                  Earlier
                </button>
                <button
                  type="button"
                  onClick={v.nowWeeks}
                  className="inline-row middle centered gap-8 w-600 border-box ink"
                  style={{
                    borderRadius: '12px',
                    textDecoration: 'none',
                    border: '1px solid #dce1ee',
                    background: '#ffffff',
                    minHeight: '40px',
                    padding: '0 14px',
                  }}
                >
                  Today
                </button>
                <button
                  type="button"
                  onClick={v.nextWeeks}
                  className="inline-row middle centered gap-8 w-600 border-box ink"
                  style={{
                    borderRadius: '12px',
                    textDecoration: 'none',
                    border: '1px solid #dce1ee',
                    background: '#ffffff',
                    minHeight: '40px',
                    padding: '0 14px',
                  }}
                >
                  Later
                </button>
              </span>
            </div>
            <div className="scroll-x">
              <div style={{ minWidth: '760px' }}>
                <div aria-hidden="true" className="row">
                  <div style={{ flex: '0 0 170px' }} />
                  <div className="grow" style={{ position: 'relative', height: '26px', borderBottom: '1px solid #dce1ee' }}>
                    {v.ticks?.map((t: any, i: number) => (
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
                </div>
                {v.rows?.map((r: any, i: number) => (
                  <div key={i} className="row" style={{ borderBottom: '1px solid #dce1ee' }}>
                    <div className="border-box" style={{ flex: '0 0 170px', padding: '10px 12px 10px 0' }}>
                      <span className="block w-600">{r?.name}</span>
                      <span className="block fs-14 muted">{r?.sub}</span>
                    </div>
                    <div style={{ flex: '1', position: 'relative', height: r?.h }}>
                      {v.todayLeft ? <span aria-hidden="true" style={{ position: 'absolute', top: '0', bottom: '0', left: v.todayLeft, borderLeft: '2px solid #2346e8' }} /> : null}
                      {r?.bars?.map((b: any, i: number) => (
                        <button
                          key={i}
                          type="button"
                          onClick={b?.open}
                          aria-label={b?.al}
                          title={b?.al}
                          style={{
                            position: 'absolute',
                            top: b?.top,
                            left: b?.left,
                            width: b?.width,
                            minWidth: '14px',
                            height: '30px',
                            boxSizing: 'border-box',
                            padding: '0 8px',
                            border: b?.bd,
                            borderRadius: '8px',
                            background: b?.bg,
                            color: b?.fg,
                            font: 'inherit',
                            fontSize: '13px',
                            fontWeight: '600',
                            textAlign: 'left',
                            whiteSpace: 'nowrap',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                          }}
                        >
                          {b?.label}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
            {v.noClusters ? <p className="m-0 muted">{v.noClusters}</p> : null}
          </section>
        ) : null}
        {v.tMine ? (
          <section aria-label="My bookings" className="col gap-12">
            <ul className="m-0 col gap-10" style={{ padding: '0', listStyle: 'none' }}>
              {v.mine?.map((x: any, i: number) => (
                <li key={i} className="row wrap middle" style={{ gap: '8px 16px', padding: '14px 16px', border: '1px solid #dce1ee', borderRadius: '14px' }}>
                  <div className="min-0" style={{ flex: '1 1 320px' }}>
                    <button type="button" onClick={x?.open} className="accent w-600 left" style={{ padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}>
                      {x?.title}
                    </button>
                    <span className="block fs-15 muted">{x?.sub}</span>
                    {x?.clash ? (
                      <span className="block fs-15" style={{ color: '#6b4300' }}>
                        {x?.clash}
                      </span>
                    ) : null}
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
            {v.noMine ? <p className="m-0 muted">{v.noMine}</p> : null}
          </section>
        ) : null}
        {v.tDeploy ? (
          <section aria-label="Clusters to deploy" className="col gap-14">
            <p className="m-0 muted" style={{ maxWidth: '820px' }}>
              {v.deployLead}
            </p>
            <div className="gap-14" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(330px, 1fr))' }}>
              {v.defCards?.map((d: any, i: number) => (
                <section key={i} aria-label={d?.name} className="col gap-8" style={{ padding: '16px', border: '1px solid #dce1ee', borderRadius: '14px' }}>
                  <div className="row wrap middle gap-8">
                    <h3 className="m-0 w-650" style={{ flex: '1 1 150px', fontSize: '19px' }}>
                      {d?.name}
                    </h3>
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
                        background: d?.stBg,
                        color: d?.stFg,
                      }}
                    >
                      {d?.st}
                    </span>
                  </div>
                  <span className="muted">{d?.sub}</span>
                  <span className="fs-14 muted mono break">{d?.addr}</span>
                  {d?.next ? <span className="fs-15">{d?.next}</span> : null}
                  <div className="row wrap gap-8" style={{ marginTop: '4px' }}>
                    {d?.canBook ? (
                      <button type="button" onClick={d?.book} aria-label={`Book ${d?.name ?? ''}`} className="btn main" style={{ textDecoration: 'none' }}>
                        Book it
                      </button>
                    ) : null}
                    {d?.canOpen ? (
                      <button type="button" onClick={d?.open} className="btn" style={{ textDecoration: 'none' }}>
                        {d?.openLabel}
                      </button>
                    ) : null}
                  </div>
                </section>
              ))}
            </div>
            {v.noDefs ? <p className="m-0 muted">{v.noDefs}</p> : null}
          </section>
        ) : null}
        {v.tWait ? (
          <section aria-label="To answer" className="col gap-12">
            <p className="m-0 muted">A booking waits here when its dates cross another booking on the same cluster. Nobody answers their own.</p>
            <ul className="m-0 col gap-10" style={{ padding: '0', listStyle: 'none' }}>
              {v.waits?.map((x: any, i: number) => (
                <li key={i} className="row wrap middle" style={{ gap: '8px 16px', padding: '14px 16px', border: '1px solid #dce1ee', borderRadius: '14px' }}>
                  <div className="min-0" style={{ flex: '1 1 320px' }}>
                    <button type="button" onClick={x?.open} className="accent w-600 left" style={{ padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}>
                      {x?.title}
                    </button>
                    <span className="block fs-15 muted">{x?.sub}</span>
                    {x?.clash ? (
                      <span className="block fs-15" style={{ color: '#6b4300' }}>
                        {x?.clash}
                      </span>
                    ) : null}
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
            {v.noWait ? <p className="m-0 muted">{v.noWait}</p> : null}
          </section>
        ) : null}
        {v.tClusters ? (
          <section aria-label="Clusters that can be booked" className="col gap-16">
            <p className="m-0 muted">Only admins see this. The AHV clusters of Components; tick those people may book, and say what each one is.</p>
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '720px' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th" style={{ width: '22%' }}>
                      Cluster
                    </th>
                    <th scope="col" className="th" style={{ width: '16%' }}>
                      Can be booked
                    </th>
                    <th scope="col" className="th" style={{ width: '62%' }}>
                      What people see
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.cls?.map((c: any, i: number) => (
                    <tr key={i}>
                      <td className="td">
                        <span className="w-600">{c?.name}</span>
                        <span className="block fs-14 muted">{c?.sub}</span>
                      </td>
                      <td className="td">
                        <label htmlFor={c?.id} className="inline-row middle gap-8">
                          <input id={c?.id} type="checkbox" checked={c?.on} onChange={c?.toggle} aria-label={c?.onAria} className="check" />
                          {c?.onText}
                        </label>
                      </td>
                      <td className="td">
                        <input type="text" aria-label={c?.noteAria} value={c?.note} onChange={c?.onNote} maxLength={'120' as any} placeholder="Such as: 4 nodes, 128 cores, 2 TB" className="field" />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="row wrap gap-16">
              <div className="min-0 col gap-6" style={{ flex: '0 1 260px' }}>
                <label htmlFor="bk-max" className="w-500">
                  Longest booking, in days
                </label>
                <input id="bk-max" type="text" autoComplete="off" value={v.maxDays} onChange={v.onMaxDays} inputMode="numeric" maxLength={'3' as any} className="field" />
                <span className="fs-14 muted">From 1 to 365.</span>
              </div>
            </div>
            <fieldset className="group col gap-8">
              <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                What people can deploy
              </legend>
              <div className="row wrap gap-8">
                {v.optRows?.map((o: any, i: number) => (
                  <span key={i} className="inline-row middle gap-8" style={{ minHeight: '44px', padding: '0 6px 0 12px', borderRadius: '10px', background: '#e3e9ff' }}>
                    {o?.name}
                    <button
                      type="button"
                      onClick={o?.remove}
                      aria-label={o?.aria}
                      className="ink inline-row middle centered"
                      style={{ width: '32px', height: '32px', padding: '0', border: '0', borderRadius: '8px', background: 'transparent' }}
                    >
                      <Icon name="close" size={16} />
                    </button>
                  </span>
                ))}
              </div>
              <div className="row wrap bottom gap-8">
                <div className="min-0 col gap-6" style={{ flex: '0 1 320px' }}>
                  <label htmlFor="bk-newopt" className="w-500">
                    Add a choice
                  </label>
                  <input id="bk-newopt" type="text" autoComplete="off" value={v.newOpt} onChange={v.onNewOpt} maxLength={'40' as any} className="field" />
                </div>
                <button type="button" onClick={v.addOpt} className="btn" style={{ textDecoration: 'none' }}>
                  Add
                </button>
              </div>
            </fieldset>
          </section>
        ) : null}
        {v.tForm ? (
          <section aria-label="Book a cluster" className="col" style={{ gap: '22px', maxWidth: '720px' }}>
            <h2 className="h2">{v.formTitle}</h2>
            {v.notDef ? (
              <fieldset className="group col gap-8">
                <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                  Clusters
                </legend>
                {v.pick?.map((c: any, i: number) => (
                  <label key={i} htmlFor={c?.id} className="row middle gap-12" style={{ borderRadius: '12px', background: '#eef1f8', minHeight: '56px', padding: '8px 14px' }}>
                    <input id={c?.id} type="checkbox" checked={c?.on} disabled={c?.off} onChange={c?.toggle} className="check" />
                    <span className="min-0">
                      <span className="block w-600">{c?.name}</span>
                      <span className="block fs-14 muted">{c?.sub}</span>
                    </span>
                  </label>
                ))}
                <span className="fs-14 muted">One or two. Only clusters an admin opened to booking.</span>
              </fieldset>
            ) : null}
            {v.isDef ? (
              <div className="row gap-12 ink" style={{ padding: '12px 16px', borderRadius: '12px', background: '#e3e9ff' }}>
                <Icon name="info" />
                <div className="min-0 break">
                  <span className="block w-600">{v.defName}</span>
                  {v.defInfo}
                </div>
              </div>
            ) : null}
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 200px', position: 'relative' }}>
                <label htmlFor={v.fStart?.id} className="w-500">
                  {v.fStart?.label}
                </label>
                <div className="row gap-8">
                  <input
                    id={v.fStart?.id}
                    type="text"
                    inputMode="numeric"
                    autoComplete="off"
                    placeholder="MM/DD/YYYY"
                    maxLength={'10' as any}
                    value={v.fStart?.text}
                    onChange={v.fStart?.onText}
                    className="field"
                  />
                  <button
                    type="button"
                    onClick={v.fStart?.toggle}
                    aria-label={v.fStart?.calLabel}
                    aria-expanded={v.fStart?.open}
                    className="fixed-size inline-row middle centered ink"
                    style={{ width: '46px', height: '46px', padding: '0', border: '1px solid #8a94b3', borderRadius: '12px', background: '#ffffff' }}
                  >
                    <Icon name="calendar" />
                  </button>
                </div>
                <span className="fs-14 muted">MM/DD/YYYY</span>
                {v.fStart?.err ? (
                  <p role="alert" className="m-0 fs-14 bad-user">
                    {v.fStart?.err}
                  </p>
                ) : null}
                {v.fStart?.open ? (
                  <div
                    role="dialog"
                    aria-label={`${v.fStart?.label ?? ''}: choose a date`}
                    onKeyDown={v.fStart?.key}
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
                        onClick={v.fStart?.prev}
                        aria-label="Month before"
                        className="inline-row middle centered ink"
                        style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                      >
                        <Icon name="chevron-left" />
                      </button>
                      <span aria-live="polite" className="w-650">
                        {v.fStart?.month}
                      </span>
                      <button
                        type="button"
                        onClick={v.fStart?.next}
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
                          {v.fStart?.heads?.map((w: any, i: number) => (
                            <th key={i} scope="col" abbr={w?.long} className="w-600 muted" style={{ padding: '4px 0', fontSize: '13px', textAlign: 'center' }}>
                              {w?.short}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {v.fStart?.weeks?.map((wk: any, i: number) => (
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
                        onClick={v.fStart?.today}
                        className="accent w-600"
                        style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                      >
                        Today
                      </button>
                      <button
                        type="button"
                        onClick={v.fStart?.toggle}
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
                <label htmlFor={v.fEnd?.id} className="w-500">
                  {v.fEnd?.label}
                </label>
                <div className="row gap-8">
                  <input
                    id={v.fEnd?.id}
                    type="text"
                    inputMode="numeric"
                    autoComplete="off"
                    placeholder="MM/DD/YYYY"
                    maxLength={'10' as any}
                    value={v.fEnd?.text}
                    onChange={v.fEnd?.onText}
                    className="field"
                  />
                  <button
                    type="button"
                    onClick={v.fEnd?.toggle}
                    aria-label={v.fEnd?.calLabel}
                    aria-expanded={v.fEnd?.open}
                    className="fixed-size inline-row middle centered ink"
                    style={{ width: '46px', height: '46px', padding: '0', border: '1px solid #8a94b3', borderRadius: '12px', background: '#ffffff' }}
                  >
                    <Icon name="calendar" />
                  </button>
                </div>
                <span className="fs-14 muted">MM/DD/YYYY</span>
                {v.fEnd?.err ? (
                  <p role="alert" className="m-0 fs-14 bad-user">
                    {v.fEnd?.err}
                  </p>
                ) : null}
                {v.fEnd?.open ? (
                  <div
                    role="dialog"
                    aria-label={`${v.fEnd?.label ?? ''}: choose a date`}
                    onKeyDown={v.fEnd?.key}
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
                        onClick={v.fEnd?.prev}
                        aria-label="Month before"
                        className="inline-row middle centered ink"
                        style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#eef1f8' }}
                      >
                        <Icon name="chevron-left" />
                      </button>
                      <span aria-live="polite" className="w-650">
                        {v.fEnd?.month}
                      </span>
                      <button
                        type="button"
                        onClick={v.fEnd?.next}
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
                          {v.fEnd?.heads?.map((w: any, i: number) => (
                            <th key={i} scope="col" abbr={w?.long} className="w-600 muted" style={{ padding: '4px 0', fontSize: '13px', textAlign: 'center' }}>
                              {w?.short}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {v.fEnd?.weeks?.map((wk: any, i: number) => (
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
                        onClick={v.fEnd?.today}
                        className="accent w-600"
                        style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                      >
                        Today
                      </button>
                      <button
                        type="button"
                        onClick={v.fEnd?.toggle}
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
            {v.daysText ? <p className="m-0 muted">{v.daysText}</p> : null}
            <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
              <label htmlFor="bk-what" className="w-500">
                What you will deploy
              </label>
              <select id="bk-what" value={v.what} onChange={v.onWhat} className="field">
                {v.whatOpts?.map((o: any, i: number) => (
                  <option key={i} value={o}>
                    {o}
                  </option>
                ))}
              </select>
            </div>
            {v.notDef ? (
              <>
                <fieldset className="group col gap-8">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                    How much of the cluster
                  </legend>
                  <div className="row wrap gap-8">
                    <label htmlFor="bk-whole" className="option">
                      <input id="bk-whole" type="radio" name="bk-size" checked={v.whole} onChange={v.onWhole} className="check" />
                      The whole cluster
                    </label>
                    <label htmlFor="bk-part" className="option">
                      <input id="bk-part" type="radio" name="bk-size" checked={v.part} onChange={v.onPart} className="check" />
                      Part of it
                    </label>
                  </div>
                  {v.part ? (
                    <div className="row wrap gap-12">
                      <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                        <label htmlFor="bk-cpu" className="w-500">
                          CPU cores
                        </label>
                        <input id="bk-cpu" type="text" autoComplete="off" value={v.cpu} onChange={v.onCpu} inputMode="numeric" maxLength={'4' as any} className="field" />
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                        <label htmlFor="bk-mem" className="w-500">
                          Memory, GB
                        </label>
                        <input id="bk-mem" type="text" autoComplete="off" value={v.mem} onChange={v.onMem} inputMode="numeric" maxLength={'5' as any} className="field" />
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                        <label htmlFor="bk-disk" className="w-500">
                          Storage, TB
                        </label>
                        <input id="bk-disk" type="text" autoComplete="off" value={v.disk} onChange={v.onDisk} inputMode="decimal" maxLength={'5' as any} className="field" />
                      </div>
                    </div>
                  ) : null}
                </fieldset>
                <fieldset className="group col gap-8">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                    Network
                  </legend>
                  <div className="row wrap gap-8">
                    {v.nets?.map((n: any, i: number) => (
                      <label key={i} htmlFor={n?.id} className="option">
                        <input id={n?.id} type="radio" name="bk-net" checked={n?.on} onChange={n?.pick} className="check" />
                        {n?.name}
                      </label>
                    ))}
                  </div>
                  {v.netDetail ? (
                    <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                      <label htmlFor="bk-netd" className="w-500">
                        {v.netLabel}
                      </label>
                      <input id="bk-netd" type="text" autoComplete="off" value={v.netText} onChange={v.onNetText} maxLength={'120' as any} className="field" />
                    </div>
                  ) : null}
                </fieldset>
                {v.two ? (
                  <label htmlFor="bk-rep" className="option">
                    <input id="bk-rep" type="checkbox" checked={v.rep} onChange={v.onRep} className="check" />
                    Replication between the two clusters (protection policy, DR tests)
                  </label>
                ) : null}
                <fieldset className="group col gap-8">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                    At the end
                  </legend>
                  <div className="row wrap gap-8">
                    <label htmlFor="bk-clean" className="option">
                      <input id="bk-clean" type="radio" name="bk-end" checked={v.clean} onChange={v.onClean} className="check" />
                      Clean the clusters: delete what I deployed
                    </label>
                    <label htmlFor="bk-keep" className="option">
                      <input id="bk-keep" type="radio" name="bk-end" checked={v.keep} onChange={v.onKeep} className="check" />
                      Keep it, I clean myself
                    </label>
                  </div>
                </fieldset>
              </>
            ) : null}
            <div className="col gap-6">
              <label htmlFor="bk-why" className="w-500">
                Justification
              </label>
              <textarea
                id="bk-why"
                rows={'4' as any}
                value={v.why}
                onChange={v.onWhy}
                maxLength={'500' as any}
                aria-describedby="bk-why-n"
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
              <span id="bk-why-n" className="fs-14 muted">
                {v.whyLeft}
              </span>
            </div>
            {v.hasClash ? (
              <div role="status" className="col gap-8" style={{ padding: '14px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                <span className="row middle gap-10 w-600">
                  <Icon name="warning" />
                  {v.clashTitle}
                </span>
                <ul className="m-0" style={{ paddingLeft: '22px' }}>
                  {v.clashes?.map((c: any, i: number) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
                <div>
                  <button type="button" onClick={v.nextFree} className="btn" style={{ textDecoration: 'none' }}>
                    Find the next free dates
                  </button>
                </div>
              </div>
            ) : null}
            {v.fErr ? (
              <p role="alert" className="m-0 bad-user fs-15">
                {v.fErr}
              </p>
            ) : null}
            <div className="row wrap gap-8">
              <button type="button" onClick={v.send} disabled={v.cantSend} className="btn main" style={{ textDecoration: 'none' }}>
                {v.sendLabel}
              </button>
              <button type="button" onClick={v.closeForm} className="btn" style={{ textDecoration: 'none' }}>
                Cancel
              </button>
            </div>
          </section>
        ) : null}
        {v.tOne ? (
          <section aria-label="Booking" className="col gap-18" style={{ maxWidth: '760px' }}>
            <button
              type="button"
              onClick={v.back}
              className="inline-row middle gap-6 accent w-600"
              style={{ minHeight: '40px', padding: '0 10px 0 4px', border: '0', borderRadius: '10px', background: 'transparent', alignSelf: 'flex-start' }}
            >
              <Icon name="chevron-left" />
              Back
            </button>
            <div className="row wrap middle" style={{ gap: '8px 16px' }}>
              <h2 className="m-0 w-700" style={{ fontSize: '26px' }}>
                {v.o?.title}
              </h2>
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
            </div>
            <dl className="m-0" style={{ display: 'grid', gridTemplateColumns: 'minmax(140px, max-content) 1fr', gap: '10px 20px' }}>
              {v.o?.facts?.map((f: any, i: number) => (
                <Fragment key={i}>
                  <dt className="muted">{f?.k}</dt>
                  <dd className="m-0 break">{f?.v}</dd>
                </Fragment>
              ))}
            </dl>
            {v.dp?.on ? (
              <section aria-labelledby="dp-t" className="col gap-12" style={{ padding: '16px', borderRadius: '14px', background: '#eef1f8' }}>
                <h3 id="dp-t" className="m-0 w-650" style={{ fontSize: '18px' }}>
                  {(v.dp as any)?.title}
                </h3>
                {(v.dp as any)?.ready ? (
                  <div className="break" style={{ padding: '12px 14px', borderRadius: '12px', background: '#e6f6ee', color: '#07452f' }}>
                    {(v.dp as any)?.ready}
                  </div>
                ) : null}
                {(v.dp as any)?.wait ? <p className="m-0 muted">{(v.dp as any)?.wait}</p> : null}
                {(v.dp as any)?.canDeploy ? (
                  <>
                    <span className="muted">{(v.dp as any)?.how}</span>
                    <fieldset className="group col gap-8">
                      <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                        Nodes to deploy
                      </legend>
                      {(v.dp as any)?.nodes?.map((n: any, i: number) => (
                        <label key={i} htmlFor={n?.id} className="row top gap-12" style={{ minHeight: '46px', padding: '10px 14px', borderRadius: '12px', background: '#ffffff' }}>
                          <input
                            id={n?.id}
                            type="checkbox"
                            checked={n?.on}
                            onChange={n?.toggle}
                            className="fixed-size"
                            style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2346e8' }}
                          />
                          <span className="min-0">
                            <span className="block w-600">
                              {n?.name}
                              {' · position '}
                              {n?.pos}
                            </span>
                            <span className="block fs-14 muted mono">{n?.sub}</span>
                          </span>
                        </label>
                      ))}
                      <span className="fs-14 muted">Untick a node that does not answer: RF2 needs 3.</span>
                    </fieldset>
                    <div className="row wrap middle gap-8">
                      <button type="button" onClick={(v.dp as any)?.check} disabled={(v.dp as any)?.busy} className="btn" style={{ textDecoration: 'none' }}>
                        {(v.dp as any)?.checkLabel}
                      </button>
                      <button type="button" onClick={(v.dp as any)?.deploy} disabled={(v.dp as any)?.cantDeploy} className="btn main" style={{ textDecoration: 'none' }}>
                        Deploy
                      </button>
                      <span className="fs-14 muted">{(v.dp as any)?.deployHint}</span>
                    </div>
                  </>
                ) : null}
                {(v.dp as any)?.hasChk ? (
                  <div role="status" className="col gap-6" style={{ padding: '12px 14px', borderRadius: '12px', background: '#ffffff' }}>
                    {(v.dp as any)?.chk?.map((l: any, i: number) => (
                      <div key={i} className="row gap-10 baseline">
                        <span aria-hidden="true" style={{ flex: '0 0 18px', fontWeight: '700', color: l?.c }}>
                          {l?.m}
                        </span>
                        <span className="break">
                          <span className="w-600">{l?.k}</span> <span className="sr">{l?.word}</span>
                          {l?.t}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : null}
                {(v.dp as any)?.hasRun ? (
                  <div aria-live="polite" className="col gap-8" style={{ padding: '12px 14px', borderRadius: '12px', background: '#ffffff' }}>
                    <span className="w-600">{(v.dp as any)?.runTitle}</span>
                    <ol className="m-0 col gap-6" style={{ paddingLeft: '0', listStyle: 'none' }}>
                      {(v.dp as any)?.steps?.map((x: any, i: number) => (
                        <li key={i} className="row gap-10 baseline">
                          <span aria-hidden="true" style={{ flex: '0 0 18px', fontWeight: '700', color: x?.c }}>
                            {x?.m}
                          </span>
                          <span className="break">
                            <span className="w-600">{x?.k}</span> <span className="sr">{x?.word}</span>
                            <span className="muted">{x?.t}</span>
                          </span>
                        </li>
                      ))}
                    </ol>
                    {(v.dp as any)?.runText ? (
                      <div style={{ padding: '10px 12px', borderRadius: '10px', background: (v.dp as any)?.runBg, color: (v.dp as any)?.runFg, overflowWrap: 'anywhere' }}>
                        {(v.dp as any)?.runText}
                      </div>
                    ) : null}
                  </div>
                ) : null}
                {(v.dp as any)?.canContinue ? (
                  <div className="row wrap middle gap-8">
                    <button type="button" onClick={(v.dp as any)?.cont} disabled={(v.dp as any)?.busy} className="btn main" style={{ textDecoration: 'none' }}>
                      Continue
                    </button>
                    <span className="fs-14 muted">The cluster was created: the steps after it run again, each one checking first.</span>
                  </div>
                ) : null}
                {(v.dp as any)?.canEnd ? (
                  <>
                    <fieldset className="group col gap-8">
                      <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                        {'End the booking: what happens to '}
                        {(v.dp as any)?.name}
                      </legend>
                      {(v.dp as any)?.hows?.map((w: any, i: number) => (
                        <label key={i} htmlFor={w?.id} className="row top gap-12" style={{ minHeight: '46px', padding: '10px 14px', borderRadius: '12px', background: '#ffffff' }}>
                          <input
                            id={w?.id}
                            type="radio"
                            name="dp-how"
                            checked={w?.on}
                            onChange={w?.pick}
                            className="fixed-size"
                            style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2346e8' }}
                          />
                          <span className="min-0">
                            <span className="block w-600">{w?.name}</span>
                            <span className="block fs-14 muted">{w?.hint}</span>
                          </span>
                        </label>
                      ))}
                    </fieldset>
                    {(v.dp as any)?.needTyped ? (
                      <div className="col gap-6">
                        <label htmlFor="dp-typed" className="w-500">
                          {(v.dp as any)?.typedLabel}
                        </label>
                        <input id="dp-typed" type="text" autoComplete="off" value={(v.dp as any)?.typed} onChange={(v.dp as any)?.onTyped} className="field mono" />
                      </div>
                    ) : null}
                    <div>
                      <button type="button" onClick={(v.dp as any)?.finish} disabled={(v.dp as any)?.cantEnd} className="btn main" style={{ textDecoration: 'none' }}>
                        {(v.dp as any)?.endLabel}
                      </button>
                    </div>
                  </>
                ) : null}
              </section>
            ) : null}
            {v.o?.hasClash ? (
              <div className="row gap-12" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                <Icon name="warning" />
                <div className="min-0 break">
                  <span className="w-600">{v.o?.clashTitle}</span>
                  <ul style={{ margin: '6px 0 0', paddingLeft: '22px' }}>
                    {v.o?.clashes?.map((c: any, i: number) => (
                      <li key={i}>{c}</li>
                    ))}
                  </ul>
                </div>
              </div>
            ) : null}
            <div className="col gap-6">
              <h3 className="m-0 w-650" style={{ fontSize: '17px' }}>
                History
              </h3>
              <ul className="m-0 muted" style={{ paddingLeft: '22px' }}>
                {v.o?.log?.map((l: any, i: number) => (
                  <li key={i}>{l}</li>
                ))}
              </ul>
            </div>
            {v.o?.canAnswer ? (
              <div className="col gap-10" style={{ padding: '16px', borderRadius: '14px', background: '#eef1f8' }}>
                <span className="w-600">Answer</span>
                <span className="m-0 muted">Approving lets both bookings share the cluster on the days they cross. Refusing needs a reason; the person sees it.</span>
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="bk-reason" className="w-500">
                    Reason, to refuse
                  </label>
                  <input id="bk-reason" type="text" autoComplete="off" value={v.reason} onChange={v.onReason} maxLength={'200' as any} className="field" />
                </div>
                <div className="row wrap gap-8">
                  <button type="button" onClick={v.approve} className="btn main" style={{ textDecoration: 'none' }}>
                    Approve
                  </button>
                  <button type="button" onClick={v.refuse} disabled={v.cantRefuse} className="btn danger" style={{ textDecoration: 'none' }}>
                    Refuse
                  </button>
                </div>
              </div>
            ) : null}
            <div className="row wrap gap-8">
              {v.o?.canEnd ? (
                <button type="button" onClick={v.endNow} className="btn" style={{ textDecoration: 'none' }}>
                  Give the clusters back now
                </button>
              ) : null}
              {v.o?.canCancel ? (
                <button type="button" onClick={v.cancel} className="btn danger" style={{ textDecoration: 'none' }}>
                  {v.cancelLabel}
                </button>
              ) : null}
            </div>
          </section>
        ) : null}
      </div>
    </Shell>
  );
}
