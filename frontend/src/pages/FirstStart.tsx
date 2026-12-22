import { accName } from '../core/accounts';
import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call, load } from '../core/api';
import { Base } from '../core/page';
import { compHref } from '../core/router';
import { S, toast } from '../core/state';
import { certLink } from '../kit';
import type { FirstStartEnvironmentsDone, FirstStartPrismDone } from '../core/answers';
import { type ChangeEvent, useEffect, useState } from 'react';
import type { CertificatesInspectDone } from '../core/answers';

export interface FirstStartState {
  d: null | FirstStart | FirstStartPrismDone | FirstStartEnvironmentsDone;
  busy: boolean;
  pc: { fqdn: string; ip: string; region: string; env: string; login: string; password: string; add: boolean; acc?: string };
  vc: { fqdn: string; ip: string; env: string; login: string; password: string; add: boolean; acc?: string };
  pcNote: string;
  vcNote: string;
  pcLines: any[];
  vcLines: any[];
  small: Record<string, Record<string, string | boolean>>; // 2.6c: NDB, Nutanix Central, Flow Security Central
  smallNote: Record<string, string>;
  smallLines: Record<string, string[]>;
}

type Change = (e: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => void;
interface SmallField {
  id: string;
  name: string;
  label: string;
  value: string | boolean;
  on: Change;
  mono?: boolean;
  optional?: boolean;
  secret?: boolean;
  check?: boolean;
  hint?: string;
  options?: { value: string; label: string }[];
  none?: string;
}
interface SmallForm {
  id: string;
  title: string;
  fields: SmallField[];
  addText: string;
  cant: boolean;
  note: string;
  addr: string; // 2.6f: for the link to its certificates
  lines: string[];
  add: () => Promise<void>;
}
interface SmallRow {
  name: string;
  href: string;
  words: string;
  bg: string;
  fg: string;
}
type SmallUrl = '/api/first-start/ndb' | '/api/first-start/central' | '/api/first-start/security';

// 2.6c: the fields of the three short forms (Jerem, 20 December 2026, 21:49: "For the init task can we add also ndb, Nutanix central, flow security central and nkp clusters ?")
// 2.6f (Jerem, 22 December 2026, 06:40: "can we have an option to select an existing accounts in vault ?"): the accounts IT Factory may read with
// by itself: no approval, one password for every environment
const vaultAccounts = () => [
  { value: '', label: 'Type a new one' },
  ...(S.accounts || []).filter((a) => !a.approval && (a.has || []).includes('')).map((a) => ({ value: String(a.id), label: accName(a) + (a.use ? ', from the vault' : ' · from the vault') })),
];

const SMALL: Record<string, { what: string; url: SmallUrl; fields: string[]; text: string; login?: string }> = {
  ndb: {
    what: 'NDB',
    url: '/api/first-start/ndb',
    fields: ['fqdn', 'ip', 'env', 'acc', 'login', 'password', 'add'],
    text: 'Read it, then add it',
    login: 'An account of NDB that may read, such as svc-itf-ro.',
  },
  central: { what: 'Nutanix Central', url: '/api/first-start/central', fields: ['fqdn', 'ip', 'env', 'on'], text: 'Add it' },
  security: { what: 'Flow Security Central', url: '/api/first-start/security', fields: ['fqdn', 'ip', 'env'], text: 'Add it' },
};

// 2.3b: First start, the assistant of a new IT Factory (Administration). Each step says what is there already; Prism Central and vCenter have a short form.
export class FirstStart extends Base<FirstStartState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: FirstStartState = {
    d: null,
    busy: false,
    pc: { fqdn: '', ip: '', region: '', env: '', login: '', password: '', add: true, acc: '' },
    vc: { fqdn: '', ip: '', env: '', login: '', password: '', add: true, acc: '' },
    pcNote: '',
    vcNote: '',
    pcLines: [], // 2.5a: what came with the last one added
    vcLines: [],
    small: { ndb: { add: true }, central: {}, security: {} },
    smallNote: {},
    smallLines: {},
  };
  componentDidMount() {
    this.read();
  }
  async read() {
    try {
      const d = await call('GET', '/api/first-start');
      S.fsSteps = d.steps; // 2.4f: for the way back from the page a step opens
      this.setState({ d: d as any });
    } catch (e) {
      toast(errorText(e));
    }
  }
  async put(body: Record<string, unknown>) {
    const d = await act('PUT', '/api/first-start', body);
    if (d) this.setState({ d: d as any });
    load();
  }
  form(k: string, d: any) {
    const st: any = this.state,
      f = st[k],
      pc = k === 'pc',
      up = (o: any) => this.setState({ [k]: { ...(this.state as any)[k], ...o }, [k + 'Note']: '', [k + 'Lines']: [] } as any);
    const v = (name: string, value: any, on: any) => ({ [k + 'Id' + name]: 'fs-' + k + '-' + name.toLowerCase(), [k + name]: value, [k + 'On' + name]: on });
    return {
      ...v('Fqdn', f.fqdn, (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ fqdn: e.target.value.trim().slice(0, 253) })),
      ...v('Ip', f.ip, (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ ip: e.target.value.trim().slice(0, 45) })),
      ...v('Region', f.region, (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ region: e.target.value.slice(0, 60) })),
      ...v('Env', f.env || d.envs[0] || '', (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ env: e.target.value })),
      ...v('Acc', f.acc || '', (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ acc: e.target.value })),
      [k + 'Accs']: vaultAccounts(),
      [k + 'Typed']: !f.acc,
      ...v('Login', f.login, (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ login: e.target.value.trim().slice(0, 256) })),
      ...v('Password', f.password, (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ password: e.target.value.slice(0, 1000) })),
      ...v('Found', f.add, (e: ChangeEvent<HTMLInputElement>) => up({ add: e.target.checked })),
      [k + 'FoundHelp']: pc
        ? 'Its clusters with their nodes and CVMs, the switches they are plugged into, its subnets (every user sees them in Network) and its VPCs. Then what is new, at each reading.'
        : 'Its clusters with their ESXi hosts, the switches they are plugged into, and the subnets whose range it knows (every user sees them in Network). Then what is new, at each reading.',
      [k + 'LoginHint']: pc
        ? 'A read-only account of Prism Central, such as svc-itf-ro@emeagso2026.local.'
        : 'A read-only account of vCenter: the role Read-only, at the top of the inventory, propagated.',
      [k + 'CantAdd']: st.busy || !f.fqdn || (!f.acc && (!f.login || !f.password)),
      [k + 'AddText']: 'Read it, then add it',
      [k + 'Note']: st[k + 'Note'],
      [k + 'Lines']: st[k + 'Lines'],
      [k + 'HasLines']: st[k + 'Lines'].length > 0,
      [k + 'Add']: async () => {
        this.setState({
          busy: true,
          [k + 'Lines']: [],
          [k + 'Note']: 'Reading ' + f.fqdn + ' with this account' + (f.add ? ', then adding what it finds' : '') + '. It can take a few minutes…',
        } as any);
        try {
          const r = await call('POST', `/api/first-start/${pc ? 'prism' : 'vcenter'}`, { ...f, env: f.env || d.envs[0] || '' }),
            came = (r.lines || []).filter((x) => /^(Added|To check|Good to know|Not added)/.test(x));
          const said = !r.ok ? (
            <span>
              {'Added, but the reading failed: ' + r.error}
              {certLink(r.error, f.fqdn + (pc ? ':9440' : ''))}
            </span>
          ) : came.length ? (
            'Added and read. This came with it:'
          ) : (
            'Added and read. ' + (r.lines || []).slice(0, 3).join('. ')
          );
          this.setState({ d: r, [k]: { ...f, fqdn: '', ip: '', password: '' }, [k + 'Note']: said, [k + 'Lines']: came } as any);
          load();
        } catch (e) {
          this.setState({ [k + 'Note']: errorText(e) } as any);
        }
        this.setState({ busy: false });
      },
    };
  }
  small(k: string, d: { envs: string[] }, pcs: { id: string; name: string }[]): SmallForm {
    const st = this.state,
      def = SMALL[k],
      f: Record<string, string | boolean> = { env: '', ...st.small[k] },
      str = (x: string) => (typeof f[x] === 'string' ? (f[x] as string) : ''),
      env = str('env') || d.envs[0] || '',
      on = str('on') || pcs[0]?.id || '',
      up = (o: Record<string, string | boolean>) => this.setState({ small: { ...st.small, [k]: { ...f, ...o } }, smallNote: { ...st.smallNote, [k]: '' }, smallLines: { ...st.smallLines, [k]: [] } });
    const box = (name: string, label: string, extra: Partial<SmallField> = {}): SmallField => ({
      id: 'fs-' + k + '-' + name,
      name,
      label,
      value: str(name),
      on: (e) => up({ [name]: e.target.value }),
      ...extra,
    });
    const all: Record<string, SmallField> = {
      fqdn: box('fqdn', 'Name (FQDN) or address', { mono: true }),
      ip: box('ip', 'Address', { mono: true, optional: true }),
      env: box('env', 'Environment', { value: env, options: d.envs.map((x) => ({ value: x, label: x })) }),
      on: box('on', 'Runs on', { value: on, options: pcs.map((x) => ({ value: x.id, label: x.name })), none: 'Add a Prism Central first, above.' }),
      acc: box('acc', 'Account', { options: vaultAccounts(), hint: 'One of the vault that opens without approval, or a new one.' }),
      login: box('login', 'User name', { mono: true, hint: def.login }),
      password: box('password', 'Password', { secret: true, hint: 'Kept only in the vault, sealed, for admins.' }),
      add: {
        id: 'fs-' + k + '-add',
        name: 'add',
        check: true,
        label: 'Add what the readings find',
        hint: 'Its DB servers and databases, their time machines, its networks. Then what is new, at each reading.',
        value: !!f.add,
        on: (e) => up({ add: (e.target as HTMLInputElement).checked }),
      },
    };
    const typed = !str('acc'),
      need = def.fields.filter((x) => ['fqdn', 'on'].includes(x) || (typed && ['login', 'password'].includes(x)));
    return {
      id: 'fs-' + k + '-go',
      title: 'Add ' + (def.what === 'NDB' ? 'an' : 'a') + ' ' + def.what,
      fields: def.fields.filter((x) => typed || !['login', 'password'].includes(x)).map((x) => all[x]),
      addText: def.text,
      cant: st.busy || need.some((x) => !(x === 'on' ? on : str(x))),
      note: st.smallNote[k] || '',
      addr: str('fqdn'),
      lines: st.smallLines[k] || [],
      add: async () => {
        const body = {
          fqdn: str('fqdn'),
          ip: str('ip'),
          env,
          ...(k === 'ndb' ? { region: '', acc: str('acc'), login: typed ? str('login') : '', password: typed ? str('password') : '', add: !!f.add } : {}),
          ...(k === 'central' ? { on } : {}),
        };
        this.setState({ busy: true, smallNote: { ...st.smallNote, [k]: (k === 'ndb' ? 'Reading ' : 'Adding ') + body.fqdn + (k === 'ndb' ? ' with this account…' : '…') } });
        try {
          const r = await call('POST', def.url, body);
          const said = r.ok === false ? 'Added, but the reading failed: ' + (r.error || '') : k === 'ndb' ? 'Added and read.' : 'Added.';
          this.setState({
            d: r,
            small: { ...this.state.small, [k]: { ...f, fqdn: '', ip: '', password: '' } },
            smallNote: { ...this.state.smallNote, [k]: said },
            smallLines: { ...this.state.smallLines, [k]: (r.lines || []).slice(0, 8) },
          });
          load();
        } catch (e) {
          this.setState({ smallNote: { ...this.state.smallNote, [k]: errorText(e) } });
        }
        this.setState({ busy: false });
      },
    };
  }
  renderVals() {
    const st = this.state,
      d: any = st.d || { steps: [], done: 0, total: 0, envs: [], maint: false };
    const LABEL: any = {
      CertAdmin: 'Open Certificates',
      General: 'Open General settings',
      Dns: 'Open DNS',
      Settings: 'Open Directories',
      Groups: 'Open Groups and rights',
      MaintAdmins: 'Open Maintenance admins',
      Replication: 'Open Replication',
      Monitoring: 'Open Logs and monitoring',
      Addons: 'Open Add-ons',
    };
    return {
      title: 'First start',
      subtitle: 'What a new IT Factory needs, in order. Each step says what is there already: stop when you want, and come back from the menu.',
      progress: d.done + ' of ' + d.total + ' needed steps done',
      progressNote: 'Optional steps are not counted.',
      pct: d.total ? Math.round((100 * d.done) / d.total) : 0,
      finished: !!d.finished,
      hideText: d.hidden ? 'Open it after sign-in again' : 'Hide this assistant',
      hideNote: d.hidden ? 'Hidden: it stays in Administration, First start.' : 'It opens after each sign-in of an admin until it is hidden.',
      toggleHide: () => this.put({ hidden: !d.hidden }),
      steps: d.steps.map((x: any, i: any) => {
        const pill = x.done ? ['Done', '#e6f6ee', '#07452f'] : x.skipped ? ['Skipped', '#f1ecea', '#4a3633'] : x.optional ? ['Optional', '#eef2f7', '#1f3a5a'] : ['To do', '#fff1d6', '#6b4500'];
        const locked = !!x.maint && !d.maint;
        return {
          aria: 'Step ' + (i + 1) + ': ' + x.title + ', ' + pill[0].toLowerCase(),
          mark: x.done ? '✓' : String(i + 1),
          dotBg: x.done ? '#1f7a4d' : '#f3e6e4',
          dotFg: x.done ? '#ffffff' : '#2a1210',
          border: x.done ? '#cfe9da' : '#ecd9d7',
          title: x.title,
          why: x.why,
          now: x.now,
          pill: pill[0],
          pillBg: pill[1],
          pillFg: pill[2],
          needMaint: locked,
          hasPage: !!x.page && !locked,
          page: x.page ? '#' + x.page : '', // an address made here is not turned into #Page by compile.mjs
          pageLabel: LABEL[x.page] || 'Open',
          hasPage2: !!x.page2,
          page2: x.page2 ? '#' + x.page2 : '',
          page2Label: LABEL[x.page2] || 'Open',
          isEnv: x.action === 'env',
          cantList: st.busy || x.done,
          listThem: async () => {
            this.setState({ busy: true });
            const r = await act('POST', '/api/first-start/environments', undefined, 'Listed in Environments.');
            if (r) this.setState({ d: r });
            this.setState({ busy: false });
            load();
          },
          canSkip: !x.done && !x.optional,
          skipText: x.skipped ? 'Do it after all' : 'Skip for now',
          skip: () => this.put(x.skipped ? { unskip: x.id as any } : { skip: x.id }),
          envs: d.envs,
          hasList: !!(x.list && x.list.length),
          list: (x.list || []).map((r: any) => ({
            name: r.name,
            href: compHref(r.id),
            words:
              r.state === 'ok' && r.at
                ? 'read ' +
                  new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(r.at) ? r.at : r.at + 'Z').toLocaleString('en-GB', {
                    day: 'numeric',
                    month: 'long',
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                : r.words || 'in Components and Environments',
            bg: r.state === 'ok' ? '#e6f6ee' : r.state === 'bad' ? '#fde8e6' : '#f8f0ef',
            fg: r.state === 'ok' ? '#07452f' : r.state === 'bad' ? '#7a0f15' : '#2a1210',
          })),
          formTitle:
            x.form === 'prism'
              ? x.list && x.list.length
                ? 'Add another Prism Central'
                : 'Add a Prism Central'
              : x.form === 'vcenter'
                ? x.list && x.list.length
                  ? 'Add another vCenter'
                  : 'Add a vCenter'
                : '',
          isPc: x.form === 'prism',
          isVc: x.form === 'vcenter',
          isSmall: !!SMALL[x.form],
          small: SMALL[x.form] ? this.small(x.form, d, pcsOf(d.steps)) : null,
          ...(x.form === 'prism' ? this.form('pc', d) : x.form === 'vcenter' ? this.form('vc', d) : {}),
        };
      }),
    };
  }
}

// 2.6c: the Prism Centrals of the step above, for Runs on
function pcsOf(steps: { id: string; list?: { id: string; name: string }[] }[]) {
  return steps.find((y) => y.id === 'prism')?.list || [];
}

// ---------- what the page shows
type Vals = Shown<ReturnType<FirstStart['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="FirstStart" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="col gap-20" style={{ maxWidth: '960px' }}>
          <div className="col gap-8">
            <div className="row wrap baseline between gap-8">
              <span className="w-600">{v.progress}</span>
              <span className="fs-14 muted">{v.progressNote}</span>
            </div>
            <div aria-hidden="true" style={{ height: '8px', borderRadius: '999px', background: '#f3e6e4', overflow: 'hidden' }}>
              <div style={{ height: '8px', borderRadius: '999px', background: '#1f7a4d', width: `${v.pct ?? ''}%` }} />
            </div>
          </div>
          {v.finished ? (
            <p className="m-0" style={{ padding: '14px 18px', borderRadius: '14px', background: '#e6f6ee', color: '#07452f' }}>
              Every needed step is done. You may hide this assistant: it stays in the menu.
            </p>
          ) : null}
          <ol className="m-0 col gap-14" style={{ padding: '0', listStyle: 'none' }}>
            {v.steps?.map((s: any, i: any) => (
              <li key={i} aria-label={s?.aria} style={{ display: 'flex', gap: '16px', padding: '20px', border: `1px solid ${s?.border ?? ''}`, borderRadius: '16px', background: '#ffffff' }}>
                <span
                  aria-hidden="true"
                  style={{
                    flex: 'none',
                    width: '34px',
                    height: '34px',
                    borderRadius: '50%',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: '700',
                    background: s?.dotBg,
                    color: s?.dotFg,
                  }}
                >
                  {s?.mark}
                </span>
                <div className="grow min-0 col gap-10">
                  <div className="row wrap middle" style={{ gap: '8px 12px' }}>
                    <h2 className="m-0" style={{ fontSize: '20px', lineHeight: '1.3' }}>
                      {s?.title}
                    </h2>
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        minHeight: '26px',
                        padding: '0 10px',
                        borderRadius: '999px',
                        fontSize: '14px',
                        fontWeight: '600',
                        background: s?.pillBg,
                        color: s?.pillFg,
                      }}
                    >
                      {s?.pill}
                    </span>
                  </div>
                  <p className="m-0" style={{ color: '#4a3633' }}>
                    {s?.why}
                  </p>
                  <p className="m-0 fs-15">
                    <span className="muted">{'Now: '}</span>
                    {s?.now}
                  </p>
                  {s?.needMaint ? (
                    <p className="m-0 fs-15" style={{ color: '#7a4b00' }}>
                      For maintenance admins: sign in as emergency, or as a member of their group with your phone code, to do this step.
                    </p>
                  ) : null}
                  {s?.isPc ? (
                    <div className="col gap-14" style={{ padding: 'clamp(10px, 3vw, 18px)', borderRadius: '14px', background: '#fbf6f5' }}>
                      {s?.hasList ? (
                        <ul className="m-0 col gap-6" style={{ padding: '0', listStyle: 'none' }}>
                          {s?.list?.map((r: any, i: number) => (
                            <li
                              key={i}
                              style={{
                                display: 'flex',
                                flexWrap: 'wrap',
                                gap: '6px 12px',
                                padding: '8px 12px',
                                borderRadius: '10px',
                                background: r?.bg,
                                color: r?.fg,
                              }}
                            >
                              <a href={r?.href} className="w-600" style={{ color: 'inherit' }}>
                                {r?.name}
                              </a>
                              <span>{r?.words}</span>
                            </li>
                          ))}
                        </ul>
                      ) : null}
                      <h3 className="m-0" style={{ fontSize: '18px' }}>
                        {s?.formTitle}
                      </h3>
                      <div className="row wrap gap-12">
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.pcIdFqdn} className="w-500">
                            Name (FQDN) or address
                          </label>
                          <input id={s?.pcIdFqdn} type="text" data-lpignore="true" data-1p-ignore="true" autoComplete="off" value={s?.pcFqdn} onChange={s?.pcOnFqdn} className="field mono" />
                        </div>
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.pcIdIp} className="w-500">
                            {'Address '}
                            <span className="w-400 muted">(optional)</span>
                          </label>
                          <input id={s?.pcIdIp} type="text" data-lpignore="true" data-1p-ignore="true" autoComplete="off" value={s?.pcIp} onChange={s?.pcOnIp} className="field mono" />
                        </div>
                      </div>
                      <div className="row wrap gap-12">
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.pcIdRegion} className="w-500">
                            {'Region '}
                            <span className="w-400 muted">(such as a datacenter)</span>
                          </label>
                          <input id={s?.pcIdRegion} type="text" data-lpignore="true" data-1p-ignore="true" autoComplete="off" value={s?.pcRegion} onChange={s?.pcOnRegion} className="field" />
                        </div>
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.pcIdEnv} className="w-500">
                            Environment
                          </label>
                          <select id={s?.pcIdEnv} value={s?.pcEnv} onChange={s?.pcOnEnv} className="field">
                            {s?.envs?.map((o: any, i: any) => (
                              <option key={i} value={o}>
                                {o}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>
                      <div className="min-0 col gap-6" style={{ maxWidth: '480px' }}>
                        <label htmlFor={s?.pcIdAcc} className="w-500">
                          Account
                        </label>
                        <select id={s?.pcIdAcc} value={s?.pcAcc} onChange={s?.pcOnAcc} className="field">
                          {(s?.pcAccs || []).map((o: { value: string; label: string }) => (
                            <option key={o.value} value={o.value}>
                              {o.label}
                            </option>
                          ))}
                        </select>
                        <span className="fs-14 muted">One of the vault that opens without approval, or a new one.</span>
                      </div>
                      {s?.pcTyped ? (
                        <div className="row wrap gap-12">
                          <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                            <label htmlFor={s?.pcIdLogin} className="w-500">
                              User name
                            </label>
                            <input id={s?.pcIdLogin} type="text" autoComplete="off" value={s?.pcLogin} onChange={s?.pcOnLogin} className="field mono" />
                            <span className="fs-14 muted">{s?.pcLoginHint}</span>
                          </div>
                          <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                            <label htmlFor={s?.pcIdPassword} className="w-500">
                              Password
                            </label>
                            <input id={s?.pcIdPassword} type="password" autoComplete="off" value={s?.pcPassword} onChange={s?.pcOnPassword} className="field" />
                            <span className="fs-14 muted">Kept only in the vault, sealed, for admins.</span>
                          </div>
                        </div>
                      ) : null}
                      <label htmlFor={s?.pcIdFound} className="row top gap-10">
                        <input
                          id={s?.pcIdFound}
                          type="checkbox"
                          checked={s?.pcFound}
                          onChange={s?.pcOnFound}
                          className="fixed-size"
                          style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2a1210' }}
                        />
                        <span>
                          <span className="w-600">Add what the readings find</span>
                          <span className="block fs-14 muted">{s?.pcFoundHelp}</span>
                        </span>
                      </label>
                      <div className="row wrap middle gap-12">
                        <button
                          type="button"
                          onClick={s?.pcAdd}
                          disabled={s?.pcCantAdd}
                          className="w-600"
                          style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#b3161f', color: '#ffffff' }}
                        >
                          {s?.pcAddText}
                        </button>
                        <span role="status" className="fs-14 muted">
                          {s?.pcNote}
                        </span>
                        {typeof s?.pcNote === 'string' && s?.pcFqdn ? <CertFix key={s.pcNote} err={s.pcNote} addr={s.pcFqdn + ':9440'} again={s?.pcAdd} /> : null}
                      </div>
                      {s?.pcHasLines ? (
                        <ul aria-label="What came with it" className="m-0 col gap-4" style={{ paddingLeft: '20px' }}>
                          {s?.pcLines?.map((l: any, i: number) => (
                            <li key={i} className="break">
                              {l}
                            </li>
                          ))}
                        </ul>
                      ) : null}
                    </div>
                  ) : null}
                  {s?.isVc ? (
                    <div className="col gap-14" style={{ padding: '18px', borderRadius: '14px', background: '#fbf6f5' }}>
                      {s?.hasList ? (
                        <ul className="m-0 col gap-6" style={{ padding: '0', listStyle: 'none' }}>
                          {s?.list?.map((r: any, i: number) => (
                            <li
                              key={i}
                              style={{
                                display: 'flex',
                                flexWrap: 'wrap',
                                gap: '6px 12px',
                                padding: '8px 12px',
                                borderRadius: '10px',
                                background: r?.bg,
                                color: r?.fg,
                              }}
                            >
                              <a href={r?.href} className="w-600" style={{ color: 'inherit' }}>
                                {r?.name}
                              </a>
                              <span>{r?.words}</span>
                            </li>
                          ))}
                        </ul>
                      ) : null}
                      <h3 className="m-0" style={{ fontSize: '18px' }}>
                        {s?.formTitle}
                      </h3>
                      <div className="row wrap gap-12">
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.vcIdFqdn} className="w-500">
                            Name (FQDN) or address
                          </label>
                          <input id={s?.vcIdFqdn} type="text" data-lpignore="true" data-1p-ignore="true" autoComplete="off" value={s?.vcFqdn} onChange={s?.vcOnFqdn} className="field mono" />
                        </div>
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.vcIdIp} className="w-500">
                            {'Address '}
                            <span className="w-400 muted">(optional)</span>
                          </label>
                          <input id={s?.vcIdIp} type="text" data-lpignore="true" data-1p-ignore="true" autoComplete="off" value={s?.vcIp} onChange={s?.vcOnIp} className="field mono" />
                        </div>
                      </div>
                      <div className="row wrap gap-12">
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.vcIdEnv} className="w-500">
                            Environment
                          </label>
                          <select id={s?.vcIdEnv} value={s?.vcEnv} onChange={s?.vcOnEnv} className="field">
                            {s?.envs?.map((o: any, i: any) => (
                              <option key={i} value={o}>
                                {o}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>
                      <div className="min-0 col gap-6" style={{ maxWidth: '480px' }}>
                        <label htmlFor={s?.vcIdAcc} className="w-500">
                          Account
                        </label>
                        <select id={s?.vcIdAcc} value={s?.vcAcc} onChange={s?.vcOnAcc} className="field">
                          {(s?.vcAccs || []).map((o: { value: string; label: string }) => (
                            <option key={o.value} value={o.value}>
                              {o.label}
                            </option>
                          ))}
                        </select>
                        <span className="fs-14 muted">One of the vault that opens without approval, or a new one.</span>
                      </div>
                      {s?.vcTyped ? (
                        <div className="row wrap gap-12">
                          <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                            <label htmlFor={s?.vcIdLogin} className="w-500">
                              User name
                            </label>
                            <input id={s?.vcIdLogin} type="text" autoComplete="off" value={s?.vcLogin} onChange={s?.vcOnLogin} className="field mono" />
                            <span className="fs-14 muted">{s?.vcLoginHint}</span>
                          </div>
                          <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                            <label htmlFor={s?.vcIdPassword} className="w-500">
                              Password
                            </label>
                            <input id={s?.vcIdPassword} type="password" autoComplete="off" value={s?.vcPassword} onChange={s?.vcOnPassword} className="field" />
                            <span className="fs-14 muted">Kept only in the vault, sealed, for admins.</span>
                          </div>
                        </div>
                      ) : null}
                      <label htmlFor={s?.vcIdFound} className="row top gap-10">
                        <input
                          id={s?.vcIdFound}
                          type="checkbox"
                          checked={s?.vcFound}
                          onChange={s?.vcOnFound}
                          className="fixed-size"
                          style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2a1210' }}
                        />
                        <span>
                          <span className="w-600">Add what the readings find</span>
                          <span className="block fs-14 muted">{s?.vcFoundHelp}</span>
                        </span>
                      </label>
                      <div className="row wrap middle gap-12">
                        <button
                          type="button"
                          onClick={s?.vcAdd}
                          disabled={s?.vcCantAdd}
                          className="w-600"
                          style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#b3161f', color: '#ffffff' }}
                        >
                          {s?.vcAddText}
                        </button>
                        <span role="status" className="fs-14 muted">
                          {s?.vcNote}
                        </span>
                        {typeof s?.vcNote === 'string' && s?.vcFqdn ? <CertFix key={s.vcNote} err={s.vcNote} addr={s.vcFqdn} again={s?.vcAdd} /> : null}
                      </div>
                      {s?.vcHasLines ? (
                        <ul aria-label="What came with it" className="m-0 col gap-4" style={{ paddingLeft: '20px' }}>
                          {s?.vcLines?.map((l: any, i: number) => (
                            <li key={i} className="break">
                              {l}
                            </li>
                          ))}
                        </ul>
                      ) : null}
                    </div>
                  ) : null}
                  {s?.isSmall ? <SmallAdd f={s.small} list={s.list} hasList={s.hasList} /> : null}
                  <div className="row wrap middle gap-10">
                    {s?.hasPage ? (
                      <a
                        href={s?.page}
                        className="inline-row middle ink w-600"
                        style={{
                          minHeight: '44px',
                          padding: '0 18px',
                          borderRadius: '12px',
                          border: '1px solid #ecd9d7',
                          background: '#ffffff',
                          textDecoration: 'none',
                        }}
                      >
                        {s?.pageLabel}
                      </a>
                    ) : null}
                    {s?.hasPage2 ? (
                      <a
                        href={s?.page2}
                        className="inline-row middle ink w-600"
                        style={{
                          minHeight: '44px',
                          padding: '0 18px',
                          borderRadius: '12px',
                          border: '1px solid #ecd9d7',
                          background: '#ffffff',
                          textDecoration: 'none',
                        }}
                      >
                        {s?.page2Label}
                      </a>
                    ) : null}
                    {s?.isEnv ? (
                      <button
                        type="button"
                        onClick={s?.listThem}
                        disabled={s?.cantList}
                        className="ink w-600"
                        style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                      >
                        List them in Environments
                      </button>
                    ) : null}
                    {s?.canSkip ? (
                      <button
                        type="button"
                        onClick={s?.skip}
                        className="w-600 muted"
                        style={{
                          minHeight: '44px',
                          padding: '0 18px',
                          borderRadius: '12px',
                          border: '1px solid #ecd9d7',
                          background: '#ffffff',
                          borderColor: 'transparent',
                        }}
                      >
                        {s?.skipText}
                      </button>
                    ) : null}
                  </div>
                </div>
              </li>
            ))}
          </ol>
          <div className="row wrap middle gap-14" style={{ paddingTop: '8px', borderTop: '1px solid #ecd9d7' }}>
            <button
              type="button"
              onClick={v.toggleHide}
              className="ink w-600"
              style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
            >
              {v.hideText}
            </button>
            <span className="fs-14 muted">{v.hideNote}</span>
          </div>
        </div>
      </div>
    </Shell>
  );
}

// 2.6c: the short form of NDB, Nutanix Central and Flow Security Central, in the look of the two above
function SmallAdd({ f, list, hasList }: { f: SmallForm; list: SmallRow[]; hasList: boolean }) {
  return (
    <div className="col gap-14" style={{ padding: '18px', borderRadius: '14px', background: '#fbf6f5' }}>
      {hasList ? (
        <ul className="m-0 col gap-6" style={{ padding: '0', listStyle: 'none' }}>
          {list.map((r, i) => (
            <li key={i} style={{ display: 'flex', flexWrap: 'wrap', gap: '6px 12px', padding: '8px 12px', borderRadius: '10px', background: r.bg, color: r.fg }}>
              <a href={r.href} className="w-600" style={{ color: 'inherit' }}>
                {r.name}
              </a>
              <span>{r.words}</span>
            </li>
          ))}
        </ul>
      ) : null}
      <h3 className="m-0" style={{ fontSize: '18px' }}>
        {f.title}
      </h3>
      <div className="row wrap gap-12">
        {f.fields.map((x) =>
          x.check ? (
            <label key={x.id} htmlFor={x.id} className="row top gap-10" style={{ flex: '1 1 100%' }}>
              <input id={x.id} type="checkbox" checked={!!x.value} onChange={x.on} className="fixed-size" style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2a1210' }} />
              <span>
                <span className="w-600">{x.label}</span>
                <span className="block fs-14 muted">{x.hint}</span>
              </span>
            </label>
          ) : (
            <div key={x.id} className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
              <label htmlFor={x.id} className="w-500">
                {x.label}
                {x.optional ? <span className="w-400 muted">{' (optional)'}</span> : null}
              </label>
              {x.options ? (
                x.options.length ? (
                  <select id={x.id} value={String(x.value)} onChange={x.on} className="field">
                    {x.options.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                ) : (
                  <span id={x.id} className="fs-15" style={{ color: '#7a4b00' }}>
                    {x.none}
                  </span>
                )
              ) : (
                <input
                  id={x.id}
                  type={x.secret ? 'password' : 'text'}
                  autoComplete="off"
                  data-lpignore={x.name === 'login' || x.secret ? undefined : 'true'}
                  value={String(x.value)}
                  onChange={x.on}
                  className={x.mono ? 'field mono' : 'field'}
                />
              )}
              {x.hint ? <span className="fs-14 muted">{x.hint}</span> : null}
            </div>
          ),
        )}
      </div>
      <div className="row wrap middle gap-12">
        <button
          id={f.id}
          type="button"
          onClick={f.add}
          disabled={f.cant}
          className="w-600"
          style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#b3161f', color: '#ffffff' }}
        >
          {f.addText}
        </button>
        <span role="status" className="fs-14 muted">
          {f.note}
        </span>
        {f.addr ? <CertFix key={f.note} err={f.note} addr={f.addr} again={f.add} /> : null}
      </div>
      {f.lines.length ? (
        <ul aria-label="What came with it" className="m-0 col gap-4" style={{ paddingLeft: '20px' }}>
          {f.lines.map((l, i) => (
            <li key={i} className="break">
              {l}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

// 2.6f (Jerem, 22 December 2026, 07:05: "can automaticaly accept the certificates without going to certificates ? so we will be able to use ips and
// fqdn both"): when a step cannot read a server for its certificate, the step reads what the server sends and fixes it there, one press, the
// fingerprint shown: the password of the account goes to whatever answers, so nothing is trusted without a look.
const CERT_ERR = /trusted CA|for another name/i;

function CertFix({ err, addr, again }: { err: string; addr: string; again?: () => unknown }) {
  const [t, setT] = useState<CertificatesInspectDone | null>(null),
    [busy, setBusy] = useState(false),
    [why, setWhy] = useState('');
  const bad = CERT_ERR.test(err || '');
  useEffect(() => {
    if (!bad) return;
    call('POST', '/api/certificates/inspect', { address: addr })
      .then(setT)
      .catch((e) => setWhy(errorText(e)));
  }, [bad, addr]);
  if (!bad) return null;
  const go = async (what: () => Promise<unknown>) => {
    setBusy(true);
    const ok = await what();
    setBusy(false);
    if (ok && again) again();
  };
  const ca = t ? (t.certs.find((x) => x.ca && !x.published && x.pem) ?? (t.found ? { ...t.found, ca: true } : null)) : null;
  const BOX = { padding: 14, borderRadius: 12, border: '1px solid #e2c48a', background: '#fff8ea' } as const;
  if (!t)
    return why ? (
      <p className="m-0 fs-14" style={BOX}>
        {why}
        {certLink(err, addr)}
      </p>
    ) : (
      <p className="m-0 fs-14 muted">Reading the certificates of {addr}…</p>
    );
  if (t.trusted)
    return (
      <div className="row wrap middle gap-10" style={BOX}>
        <span>IT Factory trusts {addr} now.</span>
        {again ? (
          <button type="button" className="btn dark" onClick={() => again()}>
            Read again
          </button>
        ) : null}
      </div>
    );
  if (ca)
    return (
      <div role="group" aria-label="Its certificate authority" className="col gap-8" style={BOX}>
        <span>
          Its certificate is signed by <b>{ca.name}</b>, which IT Factory does not trust yet. Compare its SHA-256 fingerprint with your PKI:
        </span>
        <span className="mono break" style={{ fontSize: 13, userSelect: 'all' }}>
          {ca.fp}
        </span>
        <div>
          <button type="button" className="btn dark" disabled={busy} onClick={() => go(() => act('POST', '/api/certificates/trust', { pem: ca.pem, source: 'First start, ' + addr }))}>
            Trust it and read again
          </button>
        </div>
      </div>
    );
  if (t.could.length)
    return (
      <div role="group" aria-label="The name of its certificate" className="col gap-8" style={BOX}>
        <span>
          Its certificate is for <b className="mono">{t.could[0]}</b>, not for <span className="mono">{t.host}</span>. IT Factory can still call {t.host} and check its certificate for that name.
        </span>
        <div>
          <button type="button" className="btn dark" disabled={busy} onClick={() => go(() => act('POST', '/api/certificates/names', { address: addr, name: t.could[0] }))}>
            Check it for {t.could[0]} and read again
          </button>
        </div>
      </div>
    );
  return (
    <p className="m-0 fs-14" style={BOX}>
      {t.ownSigned
        ? 'It signed its own certificate: give it one signed by your PKI, then trust your PKI here.'
        : t.missing
          ? 'It does not send the certificate authority that signed it (' + t.missing + '): publish it from your PKI.'
          : t.why}
      {certLink(err, addr)}
    </p>
  );
}
