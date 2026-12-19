import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call } from '../core/api';
import { copyText, form, kbText, saveFrom } from '../core/browser';
import { DAY, dateField, day0, fromIso } from '../core/dates';
import { Base } from '../core/page';
import { CFG, S, nOf, toast, uniq } from '../core/state';
import type { Comp, StateList2, StateProduct, StateVcenter } from '../core/answers';
import type { StateFile3 } from '../core/answers';
import type { ChangeEvent } from 'react';

export interface LicencesD {
  id: string;
  prod: string;
  serial: string;
  tail: string;
  hasSerial: boolean;
  file: StateFile3 | null;
  newFile: null;
  qty: string;
  end: string;
  noEnd: boolean;
  vc: string;
  pc: string;
  clusters: string[];
  comps: string[];
  contact: { name: string; company: string; email: string; phone: string };
  note: string;
}
export interface LicencesPd {
  id: string;
  name: string;
  vendor: string;
  rule: string;
  cat: string;
  type: string;
  keep: string;
  unit: string;
}
export interface LicencesState {
  tab: string;
  d: null | LicencesD;
  isNew: boolean;
  del: boolean;
  busy: boolean;
  q: string;
  shown: any;
  showKey: boolean;
  pd: null | LicencesPd;
  pIsNew: boolean;
  pDel: boolean;
  cal: any;
  calM: number;
  typed: any;
}
export interface OutVals2 {
  title: string;
  subtitle: string;
  tabs: { name: string; on: boolean; bg: string; fw: number; pick: () => void }[];
  tList: boolean;
  tEdit: boolean;
  tProds: boolean;
  tPedit: boolean;
  needs?: any[];
  allGood?: boolean;
  addLic?: () => void;
  q?: string;
  onQ?: any;
  rows?: any[];
  noRows?: string;
  edTitle?: string;
  back?: () => void;
  prod?: any;
  prodOpts?: { id: string; name: string }[];
  onProd?: any;
  ruleHelp?: string;
  isCat?: boolean;
  catTitle?: string;
  catList?: string;
  isVc?: boolean;
  isVcc?: boolean;
  vc?: any;
  vcOpts?: { id: string; name: string }[];
  onVc?: any;
  noVc?: string;
  clRows?: any[];
  noCl?: string;
  isPc?: boolean;
  pc?: any;
  pcOpts?: { id: string; name: string }[];
  onPc?: any;
  pcHelp?: string;
  isType?: boolean;
  typeLegend?: string;
  tyRows?: any[];
  noTy?: string;
  hasSerialField?: boolean;
  serialLabel?: string;
  serial?: any;
  onSerial?: any;
  keyType?: string;
  showKey?: () => void;
  showKeyLabel?: string;
  showKeyAria?: string;
  hasFileField?: boolean;
  fileLabel?: string;
  hasFile?: boolean;
  fileText?: string;
  onFile?: any;
  dlFile?: () => Promise<boolean>;
  qty?: any;
  onQty?: any;
  qtyLabel?: string;
  qtyWarn?: string;
  hasEnd?: boolean;
  endF?: any;
  noEnd?: boolean;
  onNoEnd?: () => void;
  endInfo?: string;
  endBg?: string;
  endFg?: string;
  cName?: any;
  onCName?: any;
  cCompany?: any;
  onCCompany?: any;
  cEmail?: any;
  onCEmail?: any;
  cPhone?: any;
  onCPhone?: any;
  mailto?: string;
  mailLabel?: string;
  note?: any;
  onNote?: any;
  edErr?: string;
  cantSave?: boolean;
  save?: () => Promise<void>;
  canDel?: boolean;
  delLabel?: string;
  del?: () => Promise<void>;
  addProd?: () => void;
  prodRows?: any[];
  pTitle?: any;
  pBack?: () => void;
  pName?: any;
  onPName?: any;
  pVendor?: any;
  onPVendor?: any;
  pRule?: any;
  ruleOpts?: { id: string; name: string }[];
  pRuleHelp?: string;
  onPRule?: any;
  isCatP?: boolean;
  pCat?: any;
  catOpts?: { id: string; name: string }[];
  onPCat?: any;
  isTypeP?: boolean;
  pType?: any;
  typeOpts?: { id: string; name: string }[];
  onPType?: any;
  keeps?: { id: string; name: string; on: boolean; pick: () => void }[];
  hasUnit?: boolean;
  pUnit?: any;
  onPUnit?: any;
  pErr?: string;
  pCant?: boolean;
  pSave?: () => Promise<void>;
  pCanDel?: boolean;
  pDelLabel?: string;
  pDel?: () => Promise<void>;
}

// ---------- licences: admins only. A product says what its licences attach to; a licence keeps a serial, a file or both.
// The serial number never comes with the page data: Show and Copy ask the server, which writes it in Activity.
export const LIC_RULE = {
  cat: 'Every server of a category',
  vc: 'A vCenter',
  vcc: 'Clusters of a vCenter',
  pc: 'A Prism Central',
  type: 'Components of a type',
  none: 'Nothing, kept on its own',
};

export const LIC_KEEP = { serial: 'Serial number', file: 'Licence file', both: 'Serial number and file' };

export const LIC_LVL: any = { bad: ['#fde8e6', '#7a0f15'], warn: ['#fff4d6', '#4a2f00'], ok: ['#e6f6ee', '#07452f'] };

export const LIC = () => S.lic || { products: [], list: [], vcenters: [] };

export const licProd = (id: string) => LIC().products.find((p) => p.id === id) || { id: '', name: 'Choose a product', vendor: '', rule: 'none', keep: 'serial', unit: '' };

export const licVc = (id: string) => LIC().vcenters.find((v) => v.id === id);

export const elName = (id: string) => {
  const e = S.elements.find((x) => x.id === id),
    v = licVc(id);
  return e ? e.name : v ? v.name : 'a deleted component';
};

export const ofKind = (k: string) => S.elements.filter((e) => e.kind === k);

export const vcClusters = (vc: any) => (licVc(vc)?.clusters || []).map((id) => S.elements.find((e) => e.id === id)).filter(Boolean);

// clusters that depend on the Prism Central; if none, the cluster it runs on (a Prism Central of the management cluster)
export const pcClusters = (pc: string) => {
  const p = S.elements.find((e) => e.id === pc),
    ahv = ofKind('AHV cluster'),
    m = ahv.filter((e) => e.deps.some((d) => d.id === pc));
  return m.length ? m : ahv.filter((e) => p && p.deps.some((d) => d.id === e.id));
};

export const catServers = (c: string) => S.servers.filter((x) => (x.cats || []).includes(c));

export const hostOf = (x: any) => x.f.split('.')[0];

export const longDay = (iso: string) => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

export const daysTo = (iso: string) => Math.round((fromIso(iso) - day0()) / DAY);

export const ruleText = (p: any) => (p.rule === 'cat' ? 'Servers in ' + p.cat : p.rule === 'type' ? p.type + ' components' : (LIC_RULE as any)[p.rule]);

export function licCovers(l: StateList2) {
  const p: any = licProd(l.prod);
  if (p.rule === 'cat') {
    const n = catServers(p.cat).length;
    return n ? nOf(n, 'server', 'servers') + ' in ' + p.cat : 'No server in ' + p.cat + ' yet';
  }
  if (p.rule === 'vc') return l.vc ? elName(l.vc) : 'No vCenter chosen';
  if (p.rule === 'vcc') return (l.vc ? elName(l.vc) : 'No vCenter') + ': ' + (l.comps.map(elName).join(', ') || 'no cluster');
  if (p.rule === 'pc') {
    const cl = pcClusters(l.pc).map((e) => e.name);
    return l.pc ? elName(l.pc) + (cl.length ? ', which manages ' + cl.join(', ') : '') : 'No Prism Central chosen';
  }
  if (p.rule === 'type') return l.comps.map(elName).join(', ') || 'Nothing ticked';
  return 'Nothing linked';
}

// all licences in date of a category product together, against the servers in the category
export function licOver(p: StateProduct | { id: string; name: string; vendor: string; rule: string; keep: string; unit: string }) {
  if (p.rule !== 'cat') return null;
  const ls = LIC().list.filter((l) => l.prod === p.id && (!l.end || daysTo(l.end) >= 0));
  if (!ls.length || ls.some((l) => !l.qty)) return null;
  const bought = ls.reduce((a, l) => a + +l.qty, 0),
    n = catServers((p as any).cat).length;
  return n > bought ? { n, bought } : null;
}

export function licStatus(l: StateList2) {
  const p = licProd(l.prod),
    d = l.end ? daysTo(l.end) : null,
    o = licOver(p);
  if (d !== null && d < 0) return ['Ended ' + nOf(-d, 'day', 'days') + ' ago', 'bad'];
  if (o) return [o.n + ' servers, ' + o.bought + ' bought', 'bad'];
  if (d !== null && d <= 90) return ['Ends in ' + nOf(d, 'day', 'days'), 'warn'];
  return ['OK', 'ok'];
}

export function licNeeds() {
  const L = LIC(),
    out: { t: string; d: string; lvl: string }[] = [],
    P = L.products,
    rule = (l: StateList2) => licProd(l.prod).rule,
    lic = (r: string) => L.list.filter((l) => rule(l) === r);
  L.list.forEach((l) => {
    const p = licProd(l.prod),
      [st, lvl] = licStatus(l),
      c = l.contact;
    if (lvl !== 'ok')
      out.push({
        t: p.name + ':',
        d: st.charAt(0).toLowerCase() + st.slice(1) + (c.name || c.email ? '. Renewal: ' + (c.name || c.email) + (c.company ? ', ' + c.company : '') + '.' : '.'),
        lvl,
      });
  });
  uniq(P.filter((p) => p.rule === 'cat').map((p) => p.cat)).forEach((c) => {
    const xs = catServers(c);
    if (xs.length && !L.list.some((l) => rule(l) === 'cat' && (licProd(l.prod) as any).cat === c)) out.push({ t: 'No licence for ' + c + ':', d: xs.map(hostOf).join(', ') + '.', lvl: 'bad' });
  });
  const miss = (r: string, got: StateVcenter[] | Comp[], what: string) => {
    if (P.some((p) => p.rule === r) && got.length) out.push({ t: what + ':', d: got.map((e) => e.name).join(', ') + '.', lvl: 'bad' });
  };
  miss(
    'vc',
    L.vcenters.filter((v) => !lic('vc').some((l) => l.vc === v.id)),
    'vCenter without a licence',
  );
  miss(
    'vcc',
    ofKind('VMware cluster').filter((e) => !lic('vcc').some((l) => l.comps.includes(e.id))),
    'VMware cluster without an ESXi licence',
  );
  miss(
    'pc',
    ofKind('Prism Central').filter((e) => !lic('pc').some((l) => l.pc === e.id)),
    'Prism Central without a licence file',
  );
  P.filter((p) => p.rule === 'type' && p.type).forEach((p) => {
    const gap = ofKind(p.type).filter((e) => !L.list.some((l) => l.prod === p.id && l.comps.includes(e.id)));
    if (gap.length) out.push({ t: 'No ' + p.name + ' licence for:', d: gap.map((e) => e.name).join(', ') + '.', lvl: 'bad' });
  });
  return out.sort((a, b) => (a.lvl === 'bad' ? 0 : 1) - (b.lvl === 'bad' ? 0 : 1));
}

export const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// the shared calendar is blue; on an admin page it is red
export const redCal = (f: any) => ({
  ...f,
  weeks: f.weeks.map((w: any) => ({
    days: w.days.map((c: any) => ({
      ...c,
      bg: c.bg === '#2346e8' ? '#b3161f' : c.bg,
      fg: c.fg === '#101a3a' ? '#2a1210' : c.fg === '#8a94b3' ? '#a0827f' : c.fg,
      bd: c.bd.replace('#2346e8', '#b3161f'),
    })),
  })),
});

export class Licences extends Base<LicencesState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: LicencesState = {
    tab: 'list',
    d: null,
    isNew: false,
    del: false,
    busy: false,
    q: '',
    shown: {},
    showKey: false,
    pd: null,
    pIsNew: false,
    pDel: false,
    cal: null,
    calM: 0,
    typed: {},
  };
  edit(l: StateList2 | null) {
    const p = l ? licProd(l.prod) : null,
      empty = { name: '', company: '', email: '', phone: '' };
    this.setState({
      tab: 'edit',
      isNew: !l,
      del: false,
      showKey: false,
      cal: null,
      typed: {},
      d: l
        ? {
            id: l.id,
            prod: l.prod,
            serial: '',
            tail: l.tail,
            hasSerial: l.hasSerial,
            file: l.file,
            newFile: null,
            qty: l.qty,
            end: l.end,
            noEnd: !l.end,
            vc: l.vc,
            pc: l.pc,
            clusters: p!.rule === 'vcc' ? l.comps.slice() : [],
            comps: p!.rule === 'type' ? l.comps.slice() : [],
            contact: { ...empty, ...l.contact },
            note: l.note,
          }
        : {
            id: '',
            prod: '',
            serial: '',
            tail: '',
            hasSerial: false,
            file: null,
            newFile: null,
            qty: '',
            end: '',
            noEnd: false,
            vc: '',
            pc: '',
            clusters: [],
            comps: [],
            contact: empty,
            note: '',
          },
    });
  }
  pedit(p: null | StateProduct) {
    this.setState({
      tab: 'pedit',
      pIsNew: !p,
      pDel: false,
      pd: { ...(p || { id: '', name: '', vendor: '', rule: 'cat', cat: '', type: '', keep: 'serial', unit: 'servers' }) },
    });
  }
  async serial(l: StateList2, how: string) {
    try {
      const v = (await call('POST', `/api/licences/${l.id}/serial`, { how })).value;
      return v;
    } catch (e) {
      toast(errorText(e));
      return null;
    }
  }
  renderVals() {
    const s = this.state,
      t = s.tab;
    const tabs = [
      ['list', 'Licences'],
      ['prods', 'Products'],
    ].map(([k, name]) => {
      const on = t === k || (k === 'list' && t === 'edit') || (k === 'prods' && t === 'pedit');
      return { name, on, bg: on ? '#ffffff' : 'transparent', fw: on ? 700 : 500, pick: () => this.setState({ tab: k, d: null, pd: null }) };
    });
    const out: OutVals2 = {
      title: 'Licences',
      subtitle: 'Serial numbers and licence files: what they cover, when they end and who renews them. Only admins see this page.',
      tabs,
      tList: t === 'list',
      tEdit: t === 'edit' && !!s.d,
      tProds: t === 'prods',
      tPedit: t === 'pedit' && !!s.pd,
    };
    if (t === 'list') Object.assign(out, this.listVals());
    if (t === 'edit' && s.d) Object.assign(out, this.editVals());
    if (t === 'prods') Object.assign(out, this.prodsVals());
    if (t === 'pedit' && s.pd) Object.assign(out, this.peditVals());
    return out;
  }
  listVals() {
    const s = this.state,
      q = s.q.trim().toLowerCase(),
      needs = licNeeds();
    const rows = LIC()
      .list.map((l) => {
        const p = licProd(l.prod),
          c = l.contact,
          [st, lvl] = licStatus(l),
          cov = licCovers(l),
          shown = s.shown[l.id];
        const hay = [
          p.name,
          p.vendor,
          cov,
          c.name,
          c.company,
          c.email,
          l.tail,
          l.file ? l.file.name : '',
          p.rule === 'cat'
            ? catServers((p as any).cat)
                .map(hostOf)
                .join(' ')
            : '',
        ]
          .join(' ')
          .toLowerCase();
        return {
          hay,
          prod: p.name,
          vendor: p.vendor,
          open: () => this.edit(l),
          hasSerial: l.hasSerial,
          key: shown || '•••••-•••••-' + l.tail,
          showLabel: shown ? 'Hide' : 'Show',
          showAria: (shown ? 'Hide' : 'Show') + ' the serial number of ' + p.name,
          show: async () => {
            if (shown) return this.setState({ shown: { ...s.shown, [l.id]: '' } });
            const v = await this.serial(l, 'show');
            if (v) this.setState({ shown: { ...this.state.shown, [l.id]: v } });
          },
          copyAria: 'Copy the serial number of ' + p.name,
          copy: async () => {
            const v = await this.serial(l, 'copy');
            if (v) copyText(v, 'Serial number');
          },
          hasFile: !!l.file,
          fileName: l.file ? l.file.name : '',
          dlAria: 'Download ' + (l.file ? l.file.name : ''),
          dl: () => saveFrom('GET', `/api/licences/${l.id}/file`),
          covers: cov,
          ends: l.end ? longDay(l.end) : 'No end date',
          cName: c.name,
          cCompany: c.company,
          cEmail: c.email,
          mailto: c.email ? 'mailto:' + c.email + '?subject=' + encodeURIComponent('Renewal of ' + p.name + (l.end ? ', ending ' + longDay(l.end) : '')) : '',
          st,
          stBg: LIC_LVL[lvl][0],
          stFg: LIC_LVL[lvl][1],
        };
      })
      .filter((r) => !q || r.hay.includes(q))
      .sort((a, b) => a.prod.localeCompare(b.prod));
    return {
      needs: needs.map((n) => ({ t: n.t, d: n.d, bg: LIC_LVL[n.lvl][0], fg: LIC_LVL[n.lvl][1] })),
      allGood: !needs.length,
      addLic: () => this.edit(null),
      q: s.q,
      onQ: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ q: e.target.value }),
      rows,
      noRows: rows.length ? '' : LIC().list.length ? 'No licence matches.' : 'No licence yet. Add the first one.',
    };
  }
  editVals() {
    const s = this.state,
      d: any = s.d,
      p: any = licProd(d!.prod),
      up = (o: { end: string } | { noEnd: boolean; end: string }) => this.setState({ d: { ...this.state.d, ...o } as any, del: false }),
      upC = (o: any) => up({ contact: { ...d.contact, ...o } } as any);
    const tick = (k: string, id: string) => up({ [k]: d[k].includes(id) ? d[k].filter((x: any) => x !== id) : d[k].concat(id) } as any);
    const vcs = LIC().vcenters,
      pcs = ofKind('Prism Central'),
      cls = d!.vc ? vcClusters(d!.vc) : [],
      tys = p.rule === 'type' ? ofKind(p.type) : [];
    const xs = p.rule === 'cat' ? catServers(p.cat) : [],
      wantS = p.keep !== 'file',
      wantF = p.keep !== 'serial',
      dd = d!.end ? daysTo(d!.end) : null;
    const hasS = !!d!.serial.trim() || d!.hasSerial,
      hasF = !!d!.newFile || !!d!.file,
      c = d!.contact;
    const err = !d!.prod
      ? 'Choose a product.'
      : p.keep === 'serial' && !hasS
        ? 'Give the serial number.'
        : p.keep === 'file' && !hasF
          ? 'Add the licence file.'
          : p.keep === 'both' && !hasS && !hasF
            ? 'Give the serial number, the file or both.'
            : (p.rule === 'vc' || p.rule === 'vcc') && !d!.vc
              ? 'Choose the vCenter.'
              : p.rule === 'vcc' && !d!.clusters.length
                ? 'Tick at least one cluster.'
                : p.rule === 'pc' && !d!.pc
                  ? 'Choose the Prism Central.'
                  : p.rule === 'type' && !d!.comps.length
                    ? 'Tick at least one component.'
                    : !d!.noEnd && !d!.end
                      ? 'Give the end date, or tick No end date.'
                      : !c.name.trim() && !c.email.trim()
                        ? 'Give the renewal contact: a name or an email.'
                        : c.email.trim() && !EMAIL.test(c.email.trim())
                          ? 'The email is not valid, such as anne@reseller.example.'
                          : '';
    const n = xs.length,
      qty = +d!.qty || 0,
      others =
        p.rule === 'cat'
          ? LIC()
              .list.filter((l) => l.id !== d!.id && l.prod === p.id && l.qty && (!l.end || daysTo(l.end) >= 0))
              .reduce((a, l) => a + +l.qty, 0)
          : 0;
    const file = d!.newFile ? { name: d!.newFile.name, size: d!.newFile.size } : d!.file,
      back = () => this.setState({ tab: 'list', d: null });
    const body = () => ({
      prod: d!.prod,
      serial: wantS ? d!.serial.trim() : '',
      qty: d!.qty,
      end: d!.noEnd ? '' : d!.end,
      vc: d!.vc,
      clusters: p.rule === 'vcc' ? d!.clusters : [],
      pc: d!.pc,
      comps: p.rule === 'type' ? d!.comps : [],
      contact: { name: c.name.trim(), company: c.company.trim(), email: c.email.trim(), phone: c.phone.trim() },
      note: d!.note,
    });
    return {
      edTitle: s.isNew ? 'New licence' : p.name,
      back,
      prod: d!.prod,
      prodOpts: (d!.prod ? [] : [{ id: '', name: 'Choose a product' }]).concat(LIC().products),
      onProd: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ prod: e.target.value, vc: '', clusters: [], pc: '', comps: [] } as any),
      ruleHelp: !d!.prod ? 'Missing one? Add it in Products.' : (p.vendor ? p.vendor + '. ' : '') + 'Attached to: ' + ruleText(p).charAt(0).toLowerCase() + ruleText(p).slice(1) + '.',
      isCat: p.rule === 'cat',
      catTitle: 'Attached by itself to the ' + nOf(n, 'server', 'servers') + ' in ' + p.cat,
      catList: xs.map((x) => x.f).join(', ') || 'None yet. Put a server in ' + p.cat + ' in Environments.',
      isVc: p.rule === 'vc',
      isVcc: p.rule === 'vcc',
      vc: d!.vc,
      vcOpts: (d!.vc ? [] : [{ id: '', name: 'Choose a vCenter' }]).concat(vcs.map((v) => ({ id: v.id, name: v.name }))),
      onVc: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ vc: e.target.value, clusters: [] } as any),
      noVc: vcs.length ? '' : 'No vCenter in Components yet. Add it there with the type vCenter, or make the VMware cluster with New cluster and its vCenter address.',
      clRows: cls.map((e) => ({ id: 'lc-' + e!.id, name: e!.name, on: d!.clusters.includes(e!.id), toggle: () => tick('clusters', e!.id) })),
      noCl: d!.vc && !cls.length ? 'No VMware cluster of this vCenter in Components.' : '',
      isPc: p.rule === 'pc',
      pc: d!.pc,
      pcOpts: (d!.pc ? [] : [{ id: '', name: 'Choose a Prism Central' }]).concat(pcs.map((e) => ({ id: e.id, name: e.name }))),
      onPc: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ pc: e.target.value } as any),
      pcHelp: d!.pc
        ? pcClusters(d!.pc).length
          ? 'It manages ' +
            pcClusters(d!.pc)
              .map((e) => e.name)
              .join(', ') +
            '.'
          : 'It manages no cluster in Components.'
        : pcs.length
          ? 'The file is linked to it, as in Prism Central > Licensing.'
          : 'No Prism Central in Components yet.',
      isType: p.rule === 'type',
      typeLegend: p.type + ' components it covers',
      tyRows: tys.map((e) => ({ id: 'lt-' + e.id, name: e.name, on: d!.comps.includes(e.id), toggle: () => tick('comps', e.id) })),
      noTy: p.rule === 'type' && !tys.length ? 'No ' + p.type + ' component yet.' : '',
      hasSerialField: !!d!.prod && wantS,
      serialLabel: d!.hasSerial ? 'New serial number (empty keeps the one ending ' + d!.tail + ')' : p.keep === 'both' ? 'Serial number (optional with a file)' : 'Serial number',
      serial: d!.serial,
      onSerial: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ serial: e.target.value.replace(/^\s+/, '').slice(0, 120) } as any),
      keyType: s.showKey ? 'text' : 'password',
      showKey: () => this.setState({ showKey: !s.showKey }),
      showKeyLabel: s.showKey ? 'Hide' : 'Show',
      showKeyAria: (s.showKey ? 'Hide' : 'Show') + ' the serial number you type',
      hasFileField: !!d!.prod && wantF,
      fileLabel: file ? 'Replace the licence file' : 'Licence file',
      hasFile: !!d!.file && !d!.newFile,
      fileText: file
        ? (d!.newFile ? 'To send: ' : 'Kept: ') + file.name + ', ' + (file.size < 1024 ? file.size + ' bytes' : kbText(file.size)) + '. Encrypted like the passwords.'
        : 'Up to 1 MB. Encrypted like the passwords.',
      onFile: (e: ChangeEvent<HTMLInputElement>) => {
        const f = e.target.files && e.target.files[0];
        if (!f) return;
        if (f.size > 1048576) {
          e.target.value = '';
          return toast('A licence file is up to 1 MB');
        }
        up({ newFile: f } as any);
      },
      dlFile: () => saveFrom('GET', `/api/licences/${d!.id}/file`),
      qty: d!.qty,
      onQty: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ qty: e.target.value.replace(/\D/g, '').slice(0, 7) } as any),
      qtyLabel: 'Quantity bought' + (p.unit ? ', in ' + p.unit : '') + ' (optional)',
      qtyWarn:
        p.rule === 'cat' && qty && n > qty + others
          ? 'There are ' + n + ' servers in ' + p.cat + (others ? ', and ' + (qty + others) + ' bought with the other licences of this product.' : ', more than the ' + qty + ' bought.')
          : '',
      hasEnd: !d!.noEnd,
      endF: redCal(dateField(this, 'end', 'End date', d!.end, (v) => up({ end: v }))),
      noEnd: !!d!.noEnd,
      onNoEnd: () => {
        up({ noEnd: !d!.noEnd, end: '' });
        this.setState({ cal: null, typed: {} });
      },
      endInfo: d!.noEnd
        ? 'Perpetual: it never ends.'
        : dd === null
          ? ''
          : dd < 0
            ? 'Ended ' + nOf(-dd, 'day', 'days') + ' ago.'
            : dd <= 90
              ? 'Ends in ' + nOf(dd, 'day', 'days') + '. Time to ask for the renewal.'
              : 'Ends in ' + nOf(dd, 'day', 'days') + '.',
      endBg: dd !== null && dd < 0 ? '#fde8e6' : dd !== null && dd <= 90 ? '#fff4d6' : '#eef1f8',
      endFg: dd !== null && dd < 0 ? '#7a0f15' : dd !== null && dd <= 90 ? '#4a2f00' : '#10237a',
      cName: c.name,
      onCName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upC({ name: e.target.value.slice(0, 80) }),
      cCompany: c.company,
      onCCompany: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upC({ company: e.target.value.slice(0, 80) }),
      cEmail: c.email,
      onCEmail: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upC({ email: e.target.value.trim().slice(0, 120) }),
      cPhone: c.phone,
      onCPhone: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upC({ phone: e.target.value.replace(/[^\d+ ().-]/g, '').slice(0, 30) }),
      mailto:
        EMAIL.test(c.email.trim()) && d!.prod ? 'mailto:' + c.email.trim() + '?subject=' + encodeURIComponent('Renewal of ' + p.name + (d!.end && !d!.noEnd ? ', ending ' + longDay(d!.end) : '')) : '',
      mailLabel: 'Write to ' + (c.name.trim() || c.email.trim()),
      note: d!.note,
      onNote: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ note: e.target.value.slice(0, 1000) } as any),
      edErr: err,
      cantSave: !!err || s.busy,
      save: async () => {
        this.setState({ busy: true });
        const r = await act(
          s.isNew ? 'POST' : 'PUT',
          `/api/licences${s.isNew ? '' : '/' + d!.id}`,
          form({ data: JSON.stringify(body()), file: wantF ? d!.newFile : null }),
          'Licence of ' + p.name + ' saved',
        );
        this.setState((r ? { busy: false, tab: 'list', d: null, shown: {} } : { busy: false }) as any);
      },
      canDel: !s.isNew,
      delLabel: s.del ? 'Click again to delete' : 'Delete',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', `/api/licences/${d!.id}`, undefined, 'Licence of ' + p.name + ' deleted')) back();
      },
    };
  }
  prodsVals() {
    return {
      addProd: () => this.pedit(null),
      prodRows: LIC().products.map((p) => ({
        name: p.name,
        vendor: p.vendor || 'None',
        rule: ruleText(p),
        keep: (LIC_KEEP as any)[p.keep],
        n: LIC().list.filter((l) => l.prod === p.id).length || 'None',
        edit: () => this.pedit(p),
      })),
    };
  }
  peditVals() {
    const s = this.state,
      d = s.pd,
      up = (o: { keep: string }) => this.setState({ pd: { ...this.state.pd, ...o } as any, pDel: false }),
      used = LIC().list.filter((l) => l.prod === d!.id);
    const same = LIC().products.find((p) => p.id !== d!.id && p.name.trim().toLowerCase() === d!.name.trim().replace(/\s+/g, ' ').toLowerCase());
    const err = !d!.name.trim()
      ? 'Give it a name.'
      : same
        ? 'There is already a product called ' + same.name + '.'
        : d!.rule === 'cat' && !d!.cat
          ? 'Choose the category.'
          : d!.rule === 'type' && !d!.type
            ? 'Choose the component type.'
            : '';
    const ruleHelp = {
      cat: 'Each licence covers every server put in this category, now and later. Windows: one category per edition, such as w2k22ServerStd.',
      vc: 'Each licence is for one vCenter you choose.',
      vcc: 'Each licence: you choose a vCenter, then which of its clusters.',
      pc: 'Each licence is linked to one Prism Central you choose, usually with its licence file.',
      type: 'Each licence: you tick which components of this type it covers.',
      none: 'The licence is kept with its end date and contact, linked to nothing.',
    };
    const back = () => this.setState({ tab: 'prods', pd: null });
    return {
      pTitle: s.pIsNew ? 'New product' : d!.name || 'Product',
      pBack: back,
      pName: d!.name,
      onPName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ name: e.target.value.slice(0, 80) } as any),
      pVendor: d!.vendor,
      onPVendor: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ vendor: e.target.value.slice(0, 60) } as any),
      pRule: d!.rule,
      ruleOpts: Object.entries(LIC_RULE).map(([id, name]) => ({ id, name })),
      pRuleHelp: (ruleHelp as any)[d!.rule] + (used.length ? ' Changing it clears what the ' + nOf(used.length, 'licence', 'licences') + ' of this product are attached to.' : ''),
      onPRule: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
        up({ rule: e.target.value, unit: e.target.value === 'cat' ? 'servers' : d!.unit === 'servers' ? '' : d!.unit } as any),
      isCatP: d!.rule === 'cat',
      pCat: d!.cat,
      catOpts: (d!.cat ? [] : [{ id: '', name: 'Choose a category' }]).concat(CFG.cat.all().map((c) => ({ id: c, name: c }))),
      onPCat: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ cat: e.target.value } as any),
      isTypeP: d!.rule === 'type',
      pType: d!.type,
      typeOpts: (d!.type ? [] : [{ id: '', name: 'Choose a type' }]).concat(CFG.type.all().map((x) => ({ id: x, name: x }))),
      onPType: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ type: e.target.value } as any),
      keeps: Object.entries(LIC_KEEP).map(([id, name]) => ({ id: 'lk-' + id, name, on: d!.keep === id, pick: () => up({ keep: id }) })),
      hasUnit: d!.rule !== 'cat',
      pUnit: d!.unit,
      onPUnit: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ unit: e.target.value.slice(0, 30) } as any),
      pErr: err,
      pCant: !!err || s.busy,
      pSave: async () => {
        this.setState({ busy: true });
        const r = await act(
          s.pIsNew ? 'POST' : 'PUT',
          `/api/licence-products${s.pIsNew ? '' : '/' + d!.id}`,
          { name: d!.name, vendor: d!.vendor, rule: d!.rule, cat: d!.cat, type: d!.type, keep: d!.keep, unit: d!.unit },
          'Product ' + d!.name.trim() + ' saved',
        );
        this.setState({ busy: false });
        if (r) back();
      },
      pCanDel: !s.pIsNew,
      pDelLabel: s.pDel ? 'Click again to delete' : 'Delete',
      pDel: async () => {
        if (used.length) return toast('Used by ' + nOf(used.length, 'licence', 'licences') + '. Delete them first.');
        if (!s.pDel) return this.setState({ pDel: true });
        if (await act('DELETE', `/api/licence-products/${d!.id}`, undefined, 'Product ' + d!.name + ' deleted')) back();
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Licences['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Licences" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="col gap-24" style={{ maxWidth: '1100px' }}>
          <div role="group" aria-label="Part" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#f8f0ef', alignSelf: 'flex-start' }}>
            {v.tabs?.map((tb, i) => (
              <button
                key={i}
                type="button"
                onClick={tb?.pick}
                aria-pressed={tb?.on}
                style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#2a1210', background: tb?.bg, fontWeight: tb?.fw }}
              >
                {tb?.name}
              </button>
            ))}
          </div>
          {v.tList ? (
            <>
              <section aria-labelledby="li-need" className="card">
                <h2 id="li-need" className="m-0 w-700" style={{ fontSize: '20px' }}>
                  What needs you
                </h2>
                {v.allGood ? (
                  <p className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#e6f6ee', color: '#07452f' }}>
                    Nothing to do: every licence is in date, and every server and cluster that needs one has one.
                  </p>
                ) : null}
                <ul className="m-0 col gap-8" style={{ padding: '0', listStyle: 'none' }}>
                  {v.needs?.map((n: any, i: number) => (
                    <li key={i} style={{ margin: '0', padding: '12px 14px', borderRadius: '12px', fontSize: '15px', background: n?.bg, color: n?.fg }}>
                      <strong className="w-700">{n?.t}</strong> {n?.d}
                    </li>
                  ))}
                </ul>
              </section>
              <section aria-labelledby="li-list" className="card">
                <div className="row wrap middle between gap-12">
                  <h2 id="li-list" className="m-0 w-700" style={{ fontSize: '20px' }}>
                    Licences
                  </h2>
                  <button type="button" onClick={v.addLic} className="btn dark" style={{ textDecoration: 'none' }}>
                    Add a licence
                  </button>
                </div>
                <div className="row wrap gap-12">
                  <div className="min-0 col gap-4" style={{ flex: '1 1 320px' }}>
                    <label htmlFor="li-q" className="w-500 fs-15">
                      Search
                    </label>
                    <input
                      id="li-q"
                      type="text"
                      value={v.q}
                      onChange={v.onQ}
                      placeholder="Product, server, contact, end of a serial"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                </div>
                <div className="scroll-x">
                  <table className="t left" style={{ width: '100%', minWidth: '980px' }}>
                    <thead>
                      <tr>
                        <th scope="col" className="th">
                          Product
                        </th>
                        <th scope="col" className="th">
                          Serial number or file
                        </th>
                        <th scope="col" className="th">
                          Covers
                        </th>
                        <th scope="col" className="th">
                          Ends
                        </th>
                        <th scope="col" className="th">
                          Renewal contact
                        </th>
                        <th scope="col" className="th">
                          Status
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {v.rows?.map((r: any, i: number) => (
                        <tr key={i}>
                          <th scope="row" className="td w-400 v-top">
                            <button
                              type="button"
                              onClick={r?.open}
                              className="bad-user w-700 left"
                              style={{ minHeight: '44px', padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}
                            >
                              {r?.prod}
                            </button>
                            <span className="block fs-14 muted">{r?.vendor}</span>
                          </th>
                          <td className="td v-top">
                            {r?.hasSerial ? (
                              <>
                                <span className="block mono fs-14 break">{r?.key}</span>
                                <span className="row gap-6" style={{ marginTop: '6px' }}>
                                  <button
                                    type="button"
                                    onClick={r?.show}
                                    aria-label={r?.showAria}
                                    className="inline-row middle ink w-600 fs-14"
                                    style={{ minHeight: '36px', padding: '0 10px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                                  >
                                    {r?.showLabel}
                                  </button>
                                  <button
                                    type="button"
                                    onClick={r?.copy}
                                    aria-label={r?.copyAria}
                                    className="inline-row middle ink w-600 fs-14"
                                    style={{ minHeight: '36px', padding: '0 10px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                                  >
                                    Copy
                                  </button>
                                </span>
                              </>
                            ) : null}
                            {r?.hasFile ? (
                              <>
                                <span className="block mono fs-14 break">{r?.fileName}</span>
                                <span className="row gap-6" style={{ marginTop: '6px' }}>
                                  <button
                                    type="button"
                                    onClick={r?.dl}
                                    aria-label={r?.dlAria}
                                    className="inline-row middle ink w-600 fs-14"
                                    style={{ minHeight: '36px', padding: '0 10px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                                  >
                                    Download
                                  </button>
                                </span>
                              </>
                            ) : null}
                          </td>
                          <td className="td v-top">{r?.covers}</td>
                          <td className="td v-top nowrap">{r?.ends}</td>
                          <td className="td v-top">
                            <span className="block">{r?.cName}</span>
                            <span className="block fs-14 muted">{r?.cCompany}</span>
                            {r?.cEmail ? (
                              <a href={r?.mailto} className="fs-14 bad-user break">
                                {r?.cEmail}
                              </a>
                            ) : null}
                          </td>
                          <td className="td v-top">
                            <span
                              style={{
                                whiteSpace: 'nowrap',
                                padding: '1px 10px',
                                borderRadius: '8px',
                                fontWeight: '600',
                                fontSize: '14px',
                                background: r?.stBg,
                                color: r?.stFg,
                              }}
                            >
                              {r?.st}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {v.noRows ? <p className="m-0 muted">{v.noRows}</p> : null}
              </section>
            </>
          ) : null}
          {v.tEdit ? (
            <section aria-labelledby="li-ed" className="card">
              <div className="row wrap middle between gap-12">
                <h2 id="li-ed" className="m-0 w-700" style={{ fontSize: '20px' }}>
                  {v.edTitle}
                </h2>
                <button
                  type="button"
                  onClick={v.back}
                  className="inline-row middle centered w-600 fs-15 border-box ink"
                  style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Back to the list
                </button>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 340px' }}>
                  <label htmlFor="li-prod" className="w-500 fs-15">
                    Product
                  </label>
                  <select
                    id="li-prod"
                    value={v.prod}
                    onChange={v.onProd}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  >
                    {v.prodOpts?.map((o: any, i: number) => (
                      <option key={i} value={o?.id}>
                        {o?.name}
                      </option>
                    ))}
                  </select>
                  <span className="fs-14 muted">{v.ruleHelp}</span>
                </div>
              </div>
              {v.isCat ? (
                <div className="col wrap gap-6" style={{ padding: '12px', borderRadius: '12px', background: '#fbf6f5', alignItems: 'stretch' }}>
                  <p className="m-0 w-600">{v.catTitle}</p>
                  <p className="m-0 mono fs-14 break">{v.catList}</p>
                  <p className="m-0 fs-14 muted">A server put in this category later is covered too. A server taken out of it is no longer covered.</p>
                </div>
              ) : null}
              {v.isVc ? (
                <>
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-4" style={{ flex: '1 1 300px' }}>
                      <label htmlFor="li-vc" className="w-500 fs-15">
                        vCenter
                      </label>
                      <select
                        id="li-vc"
                        value={v.vc}
                        onChange={v.onVc}
                        className="border-box same-font ink"
                        style={{
                          width: '100%',
                          minHeight: '44px',
                          padding: '0 12px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                        }}
                      >
                        {v.vcOpts?.map((o: any, i: number) => (
                          <option key={i} value={o?.id}>
                            {o?.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  {v.noVc ? (
                    <p className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                      {v.noVc}
                    </p>
                  ) : null}
                </>
              ) : null}
              {v.isVcc ? (
                <>
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-4" style={{ flex: '1 1 300px' }}>
                      <label htmlFor="li-vcc" className="w-500 fs-15">
                        vCenter
                      </label>
                      <select
                        id="li-vcc"
                        value={v.vc}
                        onChange={v.onVc}
                        className="border-box same-font ink"
                        style={{
                          width: '100%',
                          minHeight: '44px',
                          padding: '0 12px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                        }}
                      >
                        {v.vcOpts?.map((o: any, i: number) => (
                          <option key={i} value={o?.id}>
                            {o?.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  {v.noVc ? (
                    <p className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                      {v.noVc}
                    </p>
                  ) : null}
                  <fieldset className="group col gap-6">
                    <legend className="w-500 fs-15" style={{ padding: '0', marginBottom: '6px' }}>
                      VMware clusters it covers
                    </legend>
                    <div className="row wrap gap-8">
                      {v.clRows?.map((c: any, i: number) => (
                        <label key={i} htmlFor={c?.id} className="row middle gap-10" style={{ minHeight: '44px', padding: '0 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                          <input id={c?.id} type="checkbox" checked={c?.on} onChange={c?.toggle} className="check" />
                          {c?.name}
                        </label>
                      ))}
                    </div>
                    {v.noCl ? (
                      <p className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                        {v.noCl}
                      </p>
                    ) : null}
                  </fieldset>
                </>
              ) : null}
              {v.isPc ? (
                <div className="row wrap gap-12">
                  <div className="min-0 col gap-4" style={{ flex: '1 1 300px' }}>
                    <label htmlFor="li-pc" className="w-500 fs-15">
                      Prism Central
                    </label>
                    <select
                      id="li-pc"
                      value={v.pc}
                      onChange={v.onPc}
                      className="border-box same-font ink"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    >
                      {v.pcOpts?.map((o: any, i: number) => (
                        <option key={i} value={o?.id}>
                          {o?.name}
                        </option>
                      ))}
                    </select>
                    <span className="fs-14 muted">{v.pcHelp}</span>
                  </div>
                </div>
              ) : null}
              {v.isType ? (
                <fieldset className="group col gap-6">
                  <legend className="w-500 fs-15" style={{ padding: '0', marginBottom: '6px' }}>
                    {v.typeLegend}
                  </legend>
                  <div className="row wrap gap-8">
                    {v.tyRows?.map((c: any, i: number) => (
                      <label key={i} htmlFor={c?.id} className="row middle gap-10" style={{ minHeight: '44px', padding: '0 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                        <input id={c?.id} type="checkbox" checked={c?.on} onChange={c?.toggle} className="check" />
                        {c?.name}
                      </label>
                    ))}
                  </div>
                  {v.noTy ? (
                    <p className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                      {v.noTy}
                    </p>
                  ) : null}
                </fieldset>
              ) : null}
              {v.hasSerialField ? (
                <div className="row wrap bottom gap-8">
                  <div className="min-0 col gap-4" style={{ flex: '1 1 360px' }}>
                    <label htmlFor="li-key" className="w-500 fs-15">
                      {v.serialLabel}
                    </label>
                    <input
                      id="li-key"
                      type={v.keyType}
                      value={v.serial}
                      onChange={v.onSerial}
                      placeholder="XXXXX-XXXXX-XXXXX-XXXXX-XXXXX"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink mono fs-14"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                  <button
                    type="button"
                    onClick={v.showKey}
                    aria-label={v.showKeyAria}
                    className="inline-row middle centered w-600 fs-15 border-box ink"
                    style={{ padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff', minHeight: '44px' }}
                  >
                    {v.showKeyLabel}
                  </button>
                </div>
              ) : null}
              {v.hasFileField ? (
                <div className="row wrap bottom gap-8">
                  <div className="min-0 col gap-4" style={{ flex: '1 1 360px' }}>
                    <label htmlFor="li-file" className="w-500 fs-15">
                      {v.fileLabel}
                    </label>
                    <input
                      id="li-file"
                      type="file"
                      onChange={v.onFile}
                      className="border-box same-font ink"
                      style={{
                        width: '100%',
                        minHeight: '46px',
                        padding: '9px 14px',
                        background: '#ffffff',
                        border: '1px solid #a0827f',
                        borderRadius: '12px',
                      }}
                    />
                    <span className="fs-14 muted">{v.fileText}</span>
                  </div>
                  {v.hasFile ? (
                    <button
                      type="button"
                      onClick={v.dlFile}
                      className="inline-row middle centered w-600 fs-15 border-box ink"
                      style={{ padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff', minHeight: '44px' }}
                    >
                      Download it
                    </button>
                  ) : null}
                </div>
              ) : null}
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '0 1 280px' }}>
                  <label htmlFor="li-qty" className="w-500 fs-15">
                    {v.qtyLabel}
                  </label>
                  <input
                    id="li-qty"
                    type="text"
                    value={v.qty}
                    onChange={v.onQty}
                    placeholder=""
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink mono fs-14"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
              </div>
              {v.qtyWarn ? (
                <p className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                  {v.qtyWarn}
                </p>
              ) : null}
              <div className="row wrap top gap-12">
                {v.hasEnd ? (
                  <div className="min-0 col gap-4" style={{ flex: '0 1 300px', position: 'relative' }}>
                    <label htmlFor={v.endF?.id} className="w-500 fs-15">
                      {v.endF?.label}
                    </label>
                    <div className="row gap-8">
                      <input
                        id={v.endF?.id}
                        type="text"
                        inputMode="numeric"
                        autoComplete="off"
                        placeholder="MM/DD/YYYY"
                        maxLength={'10' as any}
                        value={v.endF?.text}
                        onChange={v.endF?.onText}
                        className="border-box same-font ink"
                        style={{
                          width: '100%',
                          minHeight: '44px',
                          padding: '0 12px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                        }}
                      />
                      <button
                        type="button"
                        onClick={v.endF?.toggle}
                        aria-label={v.endF?.calLabel}
                        aria-expanded={v.endF?.open}
                        className="fixed-size inline-row middle centered ink"
                        style={{ width: '46px', height: '46px', padding: '0', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                      >
                        <Icon name="calendar" />
                      </button>
                    </div>
                    <span className="fs-14 muted">MM/DD/YYYY</span>
                    {v.endF?.err ? (
                      <p role="alert" className="m-0 fs-14" style={{ color: '#7a0f15' }}>
                        {v.endF?.err}
                      </p>
                    ) : null}
                    {v.endF?.open ? (
                      <div
                        role="dialog"
                        aria-label={`${v.endF?.label ?? ''}: choose a date`}
                        onKeyDown={v.endF?.key}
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
                          border: '1px solid #ecd9d7',
                          background: '#ffffff',
                          boxShadow: '0 12px 32px rgba(42,18,16,0.18)',
                        }}
                      >
                        <div className="row middle between gap-8">
                          <button
                            type="button"
                            onClick={v.endF?.prev}
                            aria-label="Month before"
                            className="inline-row middle centered ink"
                            style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#f8f0ef' }}
                          >
                            <Icon name="chevron-left" />
                          </button>
                          <span aria-live="polite" className="w-650">
                            {v.endF?.month}
                          </span>
                          <button
                            type="button"
                            onClick={v.endF?.next}
                            aria-label="Month after"
                            className="inline-row middle centered ink"
                            style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: '#f8f0ef' }}
                          >
                            <Icon name="chevron-right" />
                          </button>
                        </div>
                        <table role="presentation" style={{ borderCollapse: 'collapse', width: '100%' }}>
                          <thead>
                            <tr>
                              {v.endF?.heads?.map((w: any, i: number) => (
                                <th key={i} scope="col" abbr={w?.long} className="w-600 muted" style={{ padding: '4px 0', fontSize: '13px', textAlign: 'center' }}>
                                  {w?.short}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {v.endF?.weeks?.map((wk: any, i: number) => (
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
                            onClick={v.endF?.today}
                            className="bad-user w-600"
                            style={{ minHeight: '40px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent' }}
                          >
                            Today
                          </button>
                          <button
                            type="button"
                            onClick={v.endF?.toggle}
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
                <label htmlFor="li-noend" className="row middle gap-10" style={{ minHeight: '44px', padding: '0 12px', borderRadius: '12px', background: '#f8f0ef', marginTop: '30px' }}>
                  <input id="li-noend" type="checkbox" checked={v.noEnd} onChange={v.onNoEnd} className="check" />
                  No end date
                </label>
              </div>
              {v.endInfo ? <p style={{ margin: '0', padding: '12px 14px', borderRadius: '12px', fontSize: '15px', background: v.endBg, color: v.endFg }}>{v.endInfo}</p> : null}
              <h3 className="m-0 w-700" style={{ fontSize: '17px' }}>
                Renewal contact
              </h3>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 220px' }}>
                  <label htmlFor="li-cn" className="w-500 fs-15">
                    Name
                  </label>
                  <input
                    id="li-cn"
                    type="text"
                    value={v.cName}
                    onChange={v.onCName}
                    placeholder="Anne Martin"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
                <div className="min-0 col gap-4" style={{ flex: '1 1 220px' }}>
                  <label htmlFor="li-cc" className="w-500 fs-15">
                    Company
                  </label>
                  <input
                    id="li-cc"
                    type="text"
                    value={v.cCompany}
                    onChange={v.onCCompany}
                    placeholder="The reseller"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 260px' }}>
                  <label htmlFor="li-ce" className="w-500 fs-15">
                    Email
                  </label>
                  <input
                    id="li-ce"
                    type="text"
                    value={v.cEmail}
                    onChange={v.onCEmail}
                    placeholder="renewals@reseller.example"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
                <div className="min-0 col gap-4" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="li-ct" className="w-500 fs-15">
                    Phone (optional)
                  </label>
                  <input
                    id="li-ct"
                    type="text"
                    value={v.cPhone}
                    onChange={v.onCPhone}
                    placeholder="+33 5 56 00 00 00"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
              </div>
              {v.mailto ? (
                <div>
                  <a href={v.mailto} className="btn">
                    {v.mailLabel}
                  </a>
                </div>
              ) : null}
              <div className="min-0 col gap-4">
                <label htmlFor="li-note" className="w-500 fs-15">
                  Note (optional)
                </label>
                <textarea
                  id="li-note"
                  value={v.note}
                  onChange={v.onNote}
                  rows={'3' as any}
                  className="border-box same-font ink"
                  style={{ width: '100%', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', padding: '10px 12px', minHeight: '88px' }}
                />
              </div>
              {v.edErr ? (
                <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                  {v.edErr}
                </p>
              ) : null}
              <div className="row wrap gap-8">
                <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
                  Save
                </button>
                <button type="button" onClick={v.back} className="btn" style={{ textDecoration: 'none' }}>
                  Cancel
                </button>
                {v.canDel ? (
                  <button
                    type="button"
                    onClick={v.del}
                    className="inline-row middle centered gap-8 w-600 border-box bad-user"
                    style={{
                      minHeight: '46px',
                      padding: '0 20px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      border: '1px solid #ecd9d7',
                      background: '#ffffff',
                      borderColor: '#e6bdb9',
                    }}
                  >
                    {v.delLabel}
                  </button>
                ) : null}
              </div>
            </section>
          ) : null}
          {v.tProds ? (
            <section aria-labelledby="li-prods" className="card">
              <div className="row wrap middle between gap-12">
                <h2 id="li-prods" className="m-0 w-700" style={{ fontSize: '20px' }}>
                  Products
                </h2>
                <button type="button" onClick={v.addProd} className="btn dark" style={{ textDecoration: 'none' }}>
                  Add a product
                </button>
              </div>
              <p className="m-0 muted">A product says what its licences are attached to, and whether you keep a serial number, a file or both.</p>
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '820px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th">
                        Product
                      </th>
                      <th scope="col" className="th">
                        Vendor
                      </th>
                      <th scope="col" className="th">
                        Attached to
                      </th>
                      <th scope="col" className="th">
                        You keep
                      </th>
                      <th scope="col" className="th">
                        Licences
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.prodRows?.map((p: any, i: number) => (
                      <tr key={i}>
                        <th scope="row" className="td w-400">
                          <button
                            type="button"
                            onClick={p?.edit}
                            className="bad-user w-700 left"
                            style={{ minHeight: '44px', padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}
                          >
                            {p?.name}
                          </button>
                        </th>
                        <td className="td">{p?.vendor}</td>
                        <td className="td">{p?.rule}</td>
                        <td className="td">{p?.keep}</td>
                        <td className="td">{p?.n}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}
          {v.tPedit ? (
            <section aria-labelledby="li-ped" className="card">
              <div className="row wrap middle between gap-12">
                <h2 id="li-ped" className="m-0 w-700" style={{ fontSize: '20px' }}>
                  {v.pTitle}
                </h2>
                <button
                  type="button"
                  onClick={v.pBack}
                  className="inline-row middle centered w-600 fs-15 border-box ink"
                  style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Back to the products
                </button>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 300px' }}>
                  <label htmlFor="lp-name" className="w-500 fs-15">
                    Name
                  </label>
                  <input
                    id="lp-name"
                    type="text"
                    value={v.pName}
                    onChange={v.onPName}
                    placeholder="Veeam Backup and Replication"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
                <div className="min-0 col gap-4" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="lp-vendor" className="w-500 fs-15">
                    Vendor
                  </label>
                  <input
                    id="lp-vendor"
                    type="text"
                    value={v.pVendor}
                    onChange={v.onPVendor}
                    placeholder="Veeam"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 300px' }}>
                  <label htmlFor="lp-rule" className="w-500 fs-15">
                    Its licences are attached to
                  </label>
                  <select
                    id="lp-rule"
                    value={v.pRule}
                    onChange={v.onPRule}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  >
                    {v.ruleOpts?.map((o: any, i: number) => (
                      <option key={i} value={o?.id}>
                        {o?.name}
                      </option>
                    ))}
                  </select>
                  <span className="fs-14 muted">{v.pRuleHelp}</span>
                </div>
                {v.isCatP ? (
                  <div className="min-0 col gap-4" style={{ flex: '1 1 240px' }}>
                    <label htmlFor="lp-cat" className="w-500 fs-15">
                      Category
                    </label>
                    <select
                      id="lp-cat"
                      value={v.pCat}
                      onChange={v.onPCat}
                      className="border-box same-font ink"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    >
                      {v.catOpts?.map((o: any, i: number) => (
                        <option key={i} value={o?.id}>
                          {o?.name}
                        </option>
                      ))}
                    </select>
                  </div>
                ) : null}
                {v.isTypeP ? (
                  <div className="min-0 col gap-4" style={{ flex: '1 1 240px' }}>
                    <label htmlFor="lp-type" className="w-500 fs-15">
                      Component type
                    </label>
                    <select
                      id="lp-type"
                      value={v.pType}
                      onChange={v.onPType}
                      className="border-box same-font ink"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    >
                      {v.typeOpts?.map((o: any, i: number) => (
                        <option key={i} value={o?.id}>
                          {o?.name}
                        </option>
                      ))}
                    </select>
                  </div>
                ) : null}
              </div>
              <fieldset className="group col gap-6">
                <legend className="w-500 fs-15" style={{ padding: '0', marginBottom: '6px' }}>
                  What you keep for each licence
                </legend>
                <div className="row wrap gap-8">
                  {v.keeps?.map((k: any, i: number) => (
                    <label key={i} htmlFor={k?.id} className="row middle gap-10" style={{ minHeight: '44px', padding: '0 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                      <input id={k?.id} type="radio" name="li-keep" checked={k?.on} onChange={k?.pick} className="check" />
                      {k?.name}
                    </label>
                  ))}
                </div>
              </fieldset>
              {v.hasUnit ? (
                <div className="row wrap gap-12">
                  <div className="min-0 col gap-4" style={{ flex: '0 1 280px' }}>
                    <label htmlFor="lp-unit" className="w-500 fs-15">
                      Counted in (optional)
                    </label>
                    <input
                      id="lp-unit"
                      type="text"
                      value={v.pUnit}
                      onChange={v.onPUnit}
                      placeholder="CPU cores"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                </div>
              ) : null}
              {v.pErr ? (
                <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                  {v.pErr}
                </p>
              ) : null}
              <div className="row wrap gap-8">
                <button type="button" onClick={v.pSave} disabled={v.pCant} className="btn dark" style={{ textDecoration: 'none' }}>
                  Save
                </button>
                <button type="button" onClick={v.pBack} className="btn" style={{ textDecoration: 'none' }}>
                  Cancel
                </button>
                {v.pCanDel ? (
                  <button
                    type="button"
                    onClick={v.pDel}
                    className="inline-row middle centered gap-8 w-600 border-box bad-user"
                    style={{
                      minHeight: '46px',
                      padding: '0 20px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      border: '1px solid #ecd9d7',
                      background: '#ffffff',
                      borderColor: '#e6bdb9',
                    }}
                  >
                    {v.pDelLabel}
                  </button>
                ) : null}
              </div>
            </section>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
