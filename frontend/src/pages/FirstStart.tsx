import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call, load } from '../core/api';
import { Base } from '../core/page';
import { compHref } from '../core/router';
import { S, toast } from '../core/state';
import { certLink } from '../kit';
import type { FirstStartEnvironmentsDone, FirstStartPrismDone } from '../core/answers';
import type { ChangeEvent } from 'react';

export interface FirstStartState {
  d: null | FirstStart | FirstStartPrismDone | FirstStartEnvironmentsDone;
  busy: boolean;
  pc: { fqdn: string; ip: string; region: string; env: string; login: string; password: string; add: boolean };
  vc: { fqdn: string; ip: string; env: string; login: string; password: string; add: boolean };
  pcNote: string;
  vcNote: string;
  pcLines: any[];
  vcLines: any[];
}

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
    pc: { fqdn: '', ip: '', region: '', env: '', login: '', password: '', add: true },
    vc: { fqdn: '', ip: '', env: '', login: '', password: '', add: true },
    pcNote: '',
    vcNote: '',
    pcLines: [], // 2.5a: what came with the last one added
    vcLines: [],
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
      ...v('Login', f.login, (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ login: e.target.value.trim().slice(0, 256) })),
      ...v('Password', f.password, (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ password: e.target.value.slice(0, 1000) })),
      ...v('Found', f.add, (e: ChangeEvent<HTMLInputElement>) => up({ add: e.target.checked })),
      [k + 'FoundHelp']: pc
        ? 'Its clusters with their nodes and CVMs, the switches they are plugged into, its subnets (every user sees them in Network) and its VPCs. Then what is new, at each reading.'
        : 'Its clusters with their ESXi hosts, the switches they are plugged into, and the subnets whose range it knows (every user sees them in Network). Then what is new, at each reading.',
      [k + 'LoginHint']: pc
        ? 'A read-only account of Prism Central, such as svc-itf-ro@emeagso2026.local.'
        : 'A read-only account of vCenter: the role Read-only, at the top of the inventory, propagated.',
      [k + 'CantAdd']: st.busy || !f.fqdn || !f.login || !f.password,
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
          ...(x.form === 'prism' ? this.form('pc', d) : x.form === 'vcenter' ? this.form('vc', d) : {}),
        };
      }),
    };
  }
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
                          <label htmlFor={s?.pcIdFqdn} className="w-500">
                            Name (FQDN)
                          </label>
                          <input id={s?.pcIdFqdn} type="text" autoComplete="off" value={s?.pcFqdn} onChange={s?.pcOnFqdn} className="field mono" />
                        </div>
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.pcIdIp} className="w-500">
                            {'Address '}
                            <span className="w-400 muted">(optional)</span>
                          </label>
                          <input id={s?.pcIdIp} type="text" autoComplete="off" value={s?.pcIp} onChange={s?.pcOnIp} className="field mono" />
                        </div>
                      </div>
                      <div className="row wrap gap-12">
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.pcIdRegion} className="w-500">
                            {'Region '}
                            <span className="w-400 muted">(such as a datacenter)</span>
                          </label>
                          <input id={s?.pcIdRegion} type="text" autoComplete="off" value={s?.pcRegion} onChange={s?.pcOnRegion} className="field" />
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
                            Name (FQDN)
                          </label>
                          <input id={s?.vcIdFqdn} type="text" autoComplete="off" value={s?.vcFqdn} onChange={s?.vcOnFqdn} className="field mono" />
                        </div>
                        <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                          <label htmlFor={s?.vcIdIp} className="w-500">
                            {'Address '}
                            <span className="w-400 muted">(optional)</span>
                          </label>
                          <input id={s?.vcIdIp} type="text" autoComplete="off" value={s?.vcIp} onChange={s?.vcOnIp} className="field mono" />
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
