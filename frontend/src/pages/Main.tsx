import { OWN } from '../core/accounts';
import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call, load } from '../core/api';
import { copyLater, copyText, saveFrom } from '../core/browser';
import { HOURS, clock, howLong, sinceWhen } from '../core/dates';
import { Base, catOpt, color, here, srvOpt } from '../core/page';
import { S, readOnly, roToast, toast, uniq } from '../core/state';
import { CatMenu } from '../core/tags';
import { teamName, whoAnswers } from '../core/teams';

export interface MainState {
  q: string;
  env: string;
  fc: any[];
  left: number;
  pw: string;
  copied: boolean;
  by: 'name' | 'use'; // 2.6j: what the list is sorted by
  add: any;
  aq: string;
  pe: string;
  apForm: boolean;
  apWhy: string;
  apTime: number;
}

// ---------- vault
export class Main extends Base<MainState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: MainState = { q: '', env: 'All environments', fc: [], left: 0, pw: '', copied: false, by: 'name', add: null, aq: '', pe: '', apForm: false, apWhy: '', apTime: 1 };
  componentDidMount() {
    (this as any).tick = setInterval(() => {
      if (S.asks.some((x) => x.mine && x.status === 'open' && x.until! <= Date.now())) {
        this.hide();
        load();
      }
    }, 5000);
  }
  componentWillUnmount() {
    clearInterval((this as any).timer);
    clearInterval((this as any).tick);
  }
  hide() {
    clearInterval((this as any).timer);
    this.setState({ left: 0, pw: '' });
  }
  async get(how: string) {
    try {
      return (await call('POST', `/api/accounts/${(this as any).cur.id}/reveal`, { env: (this as any).env, how })).value;
    } catch (e) {
      toast(errorText(e));
      return null;
    }
  }
  async show() {
    const at = (this as any).cur.id + (this as any).env,
      pw = await this.get('show');
    if (pw === null || at !== (this as any).cur.id + (this as any).env) return;
    clearInterval((this as any).timer);
    this.setState({ left: 30, pw });
    (this as any).timer = setInterval(() => {
      const n = this.state.left - 1;
      if (n <= 0) this.hide();
      else this.setState({ left: n });
    }, 1000);
  }
  renderVals() {
    const s = this.state,
      all = 'All environments',
      q = s.q.trim().toLowerCase(),
      names = this.catNames();
    const go_ = (o: { pe: string; apForm: boolean; apWhy: string } | { q: string } | { env: string } | { pe: string }) => {
      clearInterval((this as any).timer);
      this.setState({ left: 0, pw: '', copied: false, add: null, aq: '', ...o } as any);
    };
    const found = S.accounts
      .map((a) => {
        const mine = S.servers.filter((x) => a.srv.includes(x.id)),
          hosts = mine.filter((x) => s.env === all || x.env === s.env);
        const cats = uniq(a.cats.concat(mine.flatMap((x) => x.cats))),
          hit = hosts.find((x) => x.f.toLowerCase().includes(q) || x.ip.includes(q));
        const ok =
          (hosts.length || s.env === all) &&
          s.fc.every((c) => cats.includes(c)) &&
          (!q || (a.name + ' ' + a.use + ' ' + a.desc).toLowerCase().includes(q) || hit || cats.some((c) => c.toLowerCase().includes(q)));
        return { a, mine, hosts, hit, cats, ok };
      })
      .filter((x) => x.ok);
    // 2.6j (Jerem, 22 December 2026, 19:23): what an account is for has its own column, and sorts the list; the ones that do not say it come last
    if (s.by === 'use') found.sort((x, y) => Number(!x.a.use) - Number(!y.a.use) || x.a.use.localeCompare(y.a.use) || x.a.name.localeCompare(y.a.name));
    const cur = found.find((x) => x.a.id === S.sel) || found[0];
    const add = (o: { server: string }, t: string) => act('POST', `/api/accounts/${cur.a.id}/add`, o, t),
      addCat = (c: any) => add({ category: c } as any, 'Category added'),
      // 2.6d (Jerem, 21 December 2026, 07:41): "add a save button to leave it because you can't or need to change"
      dropCat = (c: string) => act('POST', `/api/accounts/${cur.a.id}/remove`, { category: c }, 'Category removed'),
      dropSrv = (x: { id: string }) => act('DELETE', `/api/accounts/${cur.a.id}/servers/${x.id}`, undefined, 'Server removed');
    const rows = found.map(({ a, mine, hosts, hit, cats }) => {
      const x = (q && hit) || hosts[0],
        more = hosts.length - 1,
        on = !!cur && cur.a.id === a.id;
      return {
        name: a.name,
        use: a.use,
        fill: !a.use && OWN.test(a.name), // admin, root: which one is it?
        restricted: !!a.restricted,
        host: x ? x.f : 'No server yet',
        sub: x ? x.ip + (more ? ', plus ' + more + ' more' : '') : '',
        envText: uniq(mine.map((v) => v.env)).join(', '),
        catText: cats.join(', '),
        on,
        bg: on ? '#e3e9ff' : '#ffffff',
        edit: () => {
          S.editId = a.id;
        },
        pick: () => {
          S.sel = a.id;
          go_({ pe: '', apForm: false, apWhy: '' });
        },
      };
    });
    const sel: any = cur
      ? { ...cur.a, envs: S.envNames.filter((e) => cur.mine.some((x) => x.env === e)).map((env) => ({ env, hosts: cur.mine.filter((x) => x.env === env) })) }
      : { cats: [], srv: [], envs: [] };
    const byEnv = sel.pwMode === 'env',
      pe = byEnv ? (sel.envs.some((e: any) => e.env === s.pe) ? s.pe : sel.envs[0]?.env) : '';
    (this as any).cur = sel;
    (this as any).env = byEnv ? pe || '' : '';
    const has = !!cur && sel.has.includes((this as any).env);
    // an account that needs approval
    const isAdmin = S.role === 'Admin',
      must = !!cur && !!sel.ask, // 2.7a: the server says it: one team may copy it without asking
      ask = must ? S.asks.find((x) => x.account === sel.id && x.mine) : null,
      st = ask ? ask.status : '';
    const opened = st === 'open' && ask!.until! > Date.now(),
      locked = must && !opened,
      max = sel.approval ? sel.approval.max : 0,
      time = Math.min(s.apTime, max);
    const ended = st === 'refused' ? ask!.byName + ' refused' + (ask!.note ? ': ' + ask!.note : '.') + ' ' : st === 'ended' ? 'Your last access closed ' + sinceWhen(ask!.until as any) + '. ' : '';
    return {
      seenBy: !cur || sel.restricted || !(sel.teams || []).length ? null : sel.teams.map(teamName).filter(Boolean),
      change: isAdmin && sel.seenNote,
      openNote: opened ? 'Open for you until ' + clock(ask!.until as any) + '.' : '',
      mustAsk: isAdmin && sel.approval ? 'People must ask before they see this password. Who answers: ' + whoAnswers(sel as any) + '.' : '',
      locked,
      unlocked: !locked,
      apWhy: s.apWhy,
      onApWhy: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ apWhy: e.target.value }),
      apTime: time,
      onApTime: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ apTime: +e.target.value }),
      apTimes: HOURS.filter(([v]) => v <= max).map(([v, t]) => ({ v, t })),
      ap: locked
        ? {
            title: st === 'wait' ? 'Waiting for an answer' : 'Approval needed',
            text:
              st === 'wait'
                ? 'You asked ' + sinceWhen(ask!.at) + ' for ' + howLong(ask!.hours) + ': ' + ask!.why + '. Who answers: ' + whoAnswers(sel as any) + '.'
                : ended + 'Someone must agree before you see this password. Who answers: ' + whoAnswers(sel as any) + '.',
            sent: st === 'wait',
            form: st !== 'wait' && s.apForm,
            start: st !== 'wait' && !s.apForm,
            ask: () => (readOnly() ? roToast() : this.setState({ apForm: true, apWhy: '' })),
            stop: () => this.setState({ apForm: false }),
            cant: !s.apWhy.trim(),
            send: async () => {
              if (await act('POST', '/api/asks', { account: sel.id, why: s.apWhy.trim(), hours: time }, 'Request sent')) this.setState({ apForm: false, apWhy: '' });
            },
            cancel: () => act('POST', `/api/asks/${ask!.id}/cancel`, undefined, 'Request cancelled'),
          }
        : {},
      chars: color(s.pw),
      q: s.q,
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => go_({ q: e.target.value }),
      clear: () => go_({ q: '', env: all, fc: [] } as any),
      envs: [all, ...S.envNames].map((name) => ({
        name,
        on: s.env === name,
        bg: s.env === name ? '#ffffff' : 'transparent',
        fw: s.env === name ? 600 : 500,
        pick: () => go_({ env: name }),
      })),
      fcats: s.fc.map((name) => ({ name, label: 'Stop searching in ' + name, remove: () => go_({ fc: s.fc.filter((c) => c !== name) } as any) })),
      cf: this.combo('cf', names.filter((n) => !s.fc.includes(n)).map(catOpt), (c) => go_({ fc: s.fc.concat(c) } as any)),
      cc: {
        ...this.combo('cc', names.filter((n) => !sel.cats.includes(n as any)).map(catOpt), addCat, addCat),
        menu: <CatMenu taken={sel.cats} pick={addCat} create={addCat as any} done={() => this.setState({ add: null, aq: '' })} />,
      },
      cs: {
        ...this.combo('cs', S.servers.filter((x) => !sel.srv.includes(x.id as any)).map(srvOpt), (id) => add({ server: id }, 'Server added'), null, 'Add new servers in Environments.'),
        here: here(S.servers.filter((x) => sel.srv.includes(x.id as any)).map(srvOpt), s.add === 'cs' ? s.aq : ''),
      },
      dropCat,
      dropSrv,
      rows,
      hasRows: rows.length > 0,
      noRows: rows.length === 0,
      selUse: cur ? cur.a.use : '',
      canClear: S.accounts.length > 0,
      emptyTitle: S.accounts.length ? 'Nothing matches this search' : 'No service account yet',
      emptyText: S.accounts.length ? 'Check the spelling, or search in every environment.' : S.role === 'Admin' ? 'Use the Add button to create the first one.' : 'An admin has not added any yet.',
      hasSel: !!cur,
      sel,
      hasTabs: byEnv && sel.envs.length > 0,
      pwTabs: sel.envs.map((e: any) => ({ name: e.env, on: e.env === pe, bg: e.env === pe ? '#ffffff' : 'transparent', pick: () => go_({ pe: e.env }) })),
      hidden: s.left === 0,
      shown: s.left > 0,
      left: s.left,
      toggle: () => (s.left > 0 ? this.hide() : has ? this.show() : toast('This account has no password yet')),
      toggleLabel: s.left > 0 ? 'Hide' : 'Show',
      copy: async () => {
        if (!has) return toast('This account has no password yet');
        if (!(await copyLater(() => this.get('copy'), 'Password'))) return;
        this.setState({ copied: true });
        setTimeout(() => this.setState({ copied: false }), 2000);
      },
      copyLabel: s.copied ? 'Copied' : 'Copy password',
      // 2.6d (Jerem, 21 December 2026, 09:44): the user name of the account is its name
      copyUser: () => copyText(sel.name, 'User name'),
      copyKey: () => copyText(sel.key, 'Public key'),
      dlKey: () => saveFrom('POST', `/api/accounts/${sel.id}/key`),
      goNew: () => {
        S.editId = null;
      },
      by: s.by,
      sort: (by: 'name' | 'use') => this.setState({ by }),
      goEdit: () => {
        S.editId = sel.id;
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Main['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Main" v={v as any}>
      <div className="grow border-box row wrap" style={{ alignItems: 'stretch' }}>
        <section aria-label="Service accounts" className="min-0 border-box col gap-20" style={{ flex: '999 1 520px', padding: '36px 28px' }}>
          <h1 className="h1">Service accounts</h1>
          <div className="row wrap gap-8">
            <div style={{ flex: '1 1 320px', position: 'relative' }}>
              <label htmlFor="q" className="muted" style={{ position: 'absolute', left: '18px', top: '17px' }}>
                <Icon name="search" size={22} />
              </label>
              <input
                id="q"
                type="search"
                aria-label="Find a service account"
                value={v.q}
                onChange={v.onQ}
                placeholder="Account, server, IP address or category"
                className="border-box same-font ink"
                style={{
                  width: '100%',
                  height: '56px',
                  padding: '0 18px 0 52px',
                  fontSize: '18px',
                  background: '#eef1f8',
                  border: '1px solid transparent',
                  borderRadius: '16px',
                }}
              />
            </div>
            {v.isAdmin ? (
              <a
                onClick={v.goNew}
                href="#EditAccount"
                className="inline-row middle centered gap-8 w-600 border-box"
                style={{
                  minHeight: '56px',
                  padding: '0 20px',
                  borderRadius: '16px',
                  textDecoration: 'none',
                  border: '0',
                  background: '#2346e8',
                  color: '#ffffff',
                }}
              >
                <Icon name="plus" />
                Add
              </a>
            ) : null}
          </div>
          <div role="group" aria-label="Environment" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
            {v.envs?.map((e, i) => (
              <button
                key={i}
                type="button"
                onClick={e?.pick}
                aria-pressed={e?.on}
                style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#101a3a', background: e?.bg, fontWeight: e?.fw }}
              >
                {e?.name}
              </button>
            ))}
          </div>
          <div className="row wrap middle gap-8">
            <span className="w-500">Categories</span>
            {v.fcats?.map((x, i) => (
              <button
                key={i}
                type="button"
                onClick={x?.remove}
                aria-label={x?.label}
                className="inline-row middle gap-8 border-box ink fs-15"
                style={{ padding: '0 12px', borderRadius: '10px', background: '#e3e9ff', minHeight: '44px', border: '0' }}
              >
                {x?.name}
                <Icon name="close" size={16} />
              </button>
            ))}
            <button type="button" aria-label="Search by category" aria-expanded={v.cf?.open} onClick={v.cf?.toggle} className="icon-btn">
              <Icon name="plus" />
            </button>
          </div>
          {v.cf?.open ? (
            <div className="panel">
              <label htmlFor="cf-q" className="w-500 fs-15">
                Search by category
              </label>
              <input id="cf-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
              <div role="group" aria-label="Suggestions" className="col gap-2">
                {v.cf?.opts?.map((o, i) => (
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
                {v.cf?.none ? (
                  <p className="m-0 muted fs-15">
                    {'Nothing matches. '}
                    {v.cf?.hint}
                  </p>
                ) : null}
                {v.cf?.canCreate ? (
                  <button
                    type="button"
                    onClick={v.cf?.create}
                    className="accent w-600 left break"
                    style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                  >
                    {v.cf?.createLabel}
                  </button>
                ) : null}
              </div>
            </div>
          ) : null}
          {v.hasRows ? (
            <div className="scroll-x">
              <table className="t left" aria-label="Service accounts" style={{ width: '100%', minWidth: '640px' }}>
                <thead>
                  <tr>
                    {(
                      [
                        ['name', 'Account'],
                        ['use', 'For'],
                      ] as const
                    ).map(([k, l]) => (
                      <th key={k} scope="col" className="th" aria-sort={v.by === k ? 'ascending' : 'none'} style={{ width: '29%' }}>
                        <button
                          type="button"
                          onClick={() => v.sort(k)}
                          className="inline-row middle gap-6"
                          style={{ border: 0, background: 'none', padding: 0, font: 'inherit', color: 'inherit', minHeight: '32px' }}
                        >
                          {l}
                          <span aria-hidden>{v.by === k ? '↓' : ''}</span>
                        </button>
                      </th>
                    ))}
                    <th scope="col" className="th" style={{ width: '26%' }}>
                      Server
                    </th>
                    <th scope="col" className="th" style={{ width: '16%' }}>
                      Environments
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.rows?.map((r, i) => (
                    <tr key={i}>
                      <th scope="row" style={{ padding: '6px 12px', fontWeight: '400', borderBottom: '1px solid #dce1ee', background: r?.bg }}>
                        <button
                          type="button"
                          onClick={r?.pick}
                          aria-pressed={r?.on}
                          className="row middle gap-12 ink left"
                          style={{ width: '100%', minHeight: '60px', padding: '0', border: '0', borderRadius: '12px', background: 'transparent' }}
                        >
                          <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#e3e9ff' }}>
                            <Icon name="key" />
                          </span>
                          <span className="col top gap-2">
                            <span className="w-600">{r?.name}</span>
                            {r?.restricted ? (
                              <span className="w-600" style={{ background: '#ffd9a8', color: '#5a3300', fontSize: '13px', padding: '0 8px', borderRadius: '6px' }}>
                                Admins only
                              </span>
                            ) : null}
                          </span>
                        </button>
                      </th>
                      <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', background: r?.bg }}>
                        {r.use ? (
                          <span className="w-600 break">{r.use}</span>
                        ) : r.fill ? (
                          <span className="fs-14">
                            <span style={{ background: '#fff0c2', color: '#5c3d00', padding: '2px 9px', borderRadius: '7px', fontWeight: 600 }}>Not filled yet</span>
                            {v.isAdmin ? (
                              <a href="#EditAccount" onClick={r.edit} className="block" style={{ marginTop: '4px' }}>
                                Say what it opens
                              </a>
                            ) : null}
                          </span>
                        ) : null}
                      </td>
                      <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', background: r?.bg }}>
                        <div className="mono break" style={{ fontSize: '13px' }}>
                          {r?.host}
                        </div>
                        <div className="fs-14 muted">{r?.sub}</div>
                      </td>
                      <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '14px', background: r?.bg }}>
                        {r?.envText}
                        <div className="muted">{r?.catText}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {v.noRows ? (
            <div className="col top gap-12" style={{ padding: '40px 0' }}>
              <strong className="h2">{v.emptyTitle}</strong>
              <span>{v.emptyText}</span>
              {v.canClear ? (
                <button type="button" onClick={v.clear} className="btn" style={{ textDecoration: 'none' }}>
                  Clear search
                </button>
              ) : null}
            </div>
          ) : null}
        </section>
        {v.hasSel ? (
          <aside aria-label="Account details" className="min-0 border-box col gap-28" style={{ flex: '1 1 400px', background: '#f7f9fe', borderLeft: '1px solid #dce1ee', padding: '36px 28px' }}>
            <div className="row wrap top gap-12">
              <div style={{ flex: '1 1 200px' }}>
                <h2 className="m-0" style={{ fontSize: '26px', lineHeight: '1.2', letterSpacing: '-0.02em' }}>
                  {(v.sel as any)?.name}
                </h2>
                {v.selUse ? (
                  <p className="m-0 w-600" style={{ fontSize: '18px' }}>
                    {v.selUse}
                  </p>
                ) : null}
                <p className="m-0 muted">{(v.sel as any)?.desc}</p>
              </div>
              {v.isAdmin ? (
                <a onClick={v.goEdit} href="#EditAccount" className="btn">
                  Edit
                </a>
              ) : null}
            </div>
            {(v.sel as any)?.restricted ? (
              <div className="row middle gap-10" style={{ background: '#ffd9a8', color: '#5a3300', padding: '12px 16px', borderRadius: '12px' }}>
                <Icon name="lock" />
                Only admins can see this account.
              </div>
            ) : null}
            {v.seenBy ? (
              <div className="row wrap middle gap-8 fs-15 muted">
                Seen by
                {v.seenBy?.map((k: any, i: number) => (
                  <span key={i} className="inline-row middle ink" style={{ minHeight: '32px', padding: '0 12px', borderRadius: '10px', background: '#e3e9ff' }}>
                    {k}
                  </span>
                ))}
              </div>
            ) : null}
            {v.change ? (
              <div className="row gap-12" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fde0dd', color: '#7c0d14' }}>
                <Icon name="warning" />
                <div className="min-0 break">{v.change}</div>
              </div>
            ) : null}
            {v.openNote ? (
              <div className="row gap-12" style={{ padding: '12px 16px', borderRadius: '12px', background: '#d8f3e6', color: '#07452f' }}>
                <Icon name="clock" />
                <div className="min-0 break">{v.openNote}</div>
              </div>
            ) : null}
            {v.mustAsk ? (
              <div className="row gap-12 ink" style={{ padding: '12px 16px', borderRadius: '12px', background: '#e3e9ff' }}>
                <Icon name="lock" />
                <div className="min-0 break">{v.mustAsk}</div>
              </div>
            ) : null}
            {v.locked ? (
              <section aria-label="Approval" className="col gap-14" style={{ padding: '18px', borderRadius: '16px', background: '#ffffff', border: '1px solid #dce1ee' }}>
                <div className="row middle gap-10">
                  <span className="accent row">
                    <Icon name="lock" />
                  </span>
                  <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                    {v.ap?.title}
                  </h3>
                </div>
                <p className="m-0 muted">{v.ap?.text}</p>
                {v.ap?.form ? (
                  <>
                    <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                      <label htmlFor="apw" className="w-500">
                        Why do you need it?
                      </label>
                      <input id="apw" type="text" autoComplete="off" value={v.apWhy} onChange={v.onApWhy} autoFocus={v.yes} maxLength={'200' as any} className="field" />
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                      <label htmlFor="apt" className="w-500">
                        For how long?
                      </label>
                      <select id="apt" value={v.apTime} onChange={v.onApTime} className="field">
                        {v.apTimes?.map((o, i) => (
                          <option key={i} value={o?.v}>
                            {o?.t}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="row wrap gap-8">
                      <button type="button" onClick={v.ap?.send} disabled={v.ap?.cant} className="btn main" style={{ textDecoration: 'none' }}>
                        Send the request
                      </button>
                      <button type="button" onClick={v.ap?.stop} className="btn" style={{ textDecoration: 'none' }}>
                        Cancel
                      </button>
                    </div>
                  </>
                ) : null}
                {v.ap?.start ? (
                  <div>
                    <button type="button" onClick={v.ap?.ask} className="btn main" style={{ textDecoration: 'none' }}>
                      Ask for access
                    </button>
                  </div>
                ) : null}
                {v.ap?.sent ? (
                  <div>
                    <button type="button" onClick={v.ap?.cancel} className="btn" style={{ textDecoration: 'none' }}>
                      Cancel the request
                    </button>
                  </div>
                ) : null}
              </section>
            ) : null}
            {v.unlocked ? (
              <>
                <div className="col gap-10">
                  <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                    Password
                  </h3>
                  {v.hasTabs ? (
                    <div role="group" aria-label="Environment" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
                      {v.pwTabs?.map((t: any, i: any) => (
                        <button
                          key={i}
                          type="button"
                          onClick={t?.pick}
                          aria-pressed={t?.on}
                          style={{ minHeight: '44px', padding: '0 14px', border: '0', borderRadius: '10px', color: '#101a3a', background: t?.bg }}
                        >
                          {t?.name}
                        </button>
                      ))}
                    </div>
                  ) : null}
                  <div
                    aria-live="polite"
                    className="border-box row middle mono w-600"
                    style={{
                      minHeight: '64px',
                      padding: '14px 18px',
                      borderRadius: '16px',
                      background: '#ffffff',
                      border: '1px solid #dce1ee',
                      fontSize: '20px',
                    }}
                  >
                    {v.hidden ? (
                      <span aria-label="Password hidden" className="muted" style={{ letterSpacing: '0.15em' }}>
                        ••••••••••••
                      </span>
                    ) : null}
                    {v.shown ? (
                      <span className="break">
                        {v.chars?.map((c, i) => (
                          <span key={i} style={{ color: c?.k }}>
                            {c?.c}
                          </span>
                        ))}
                      </span>
                    ) : null}
                  </div>
                  <div className="row wrap middle gap-8">
                    <button type="button" onClick={v.copy} className="btn main" style={{ textDecoration: 'none' }}>
                      {v.copyLabel}
                    </button>
                    <button type="button" onClick={v.copyUser} className="btn" style={{ textDecoration: 'none' }}>
                      Copy user name
                    </button>
                    <button type="button" onClick={v.toggle} className="btn" style={{ textDecoration: 'none' }}>
                      {v.toggleLabel}
                    </button>
                    {v.shown ? (
                      <span className="fs-14 muted">
                        {'Hides in '}
                        {v.left}
                        {' s'}
                      </span>
                    ) : null}
                  </div>
                </div>
                {(v.sel as any)?.key ? (
                  <div className="col gap-10">
                    <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                      SSH key
                    </h3>
                    <div className="mono break muted" style={{ fontSize: '13px' }}>
                      {(v.sel as any)?.key}
                    </div>
                    <div className="row wrap middle gap-8">
                      <button type="button" onClick={v.copyKey} className="btn" style={{ textDecoration: 'none' }}>
                        Copy public key
                      </button>
                      {(v.sel as any)?.hasKey ? (
                        <button type="button" onClick={v.dlKey} className="btn" style={{ textDecoration: 'none' }}>
                          Download private key
                        </button>
                      ) : null}
                    </div>
                  </div>
                ) : null}
              </>
            ) : null}
            <div className="col gap-10">
              <div className="row middle gap-12">
                <h3 className="grow m-0 w-600" style={{ fontSize: '16px' }}>
                  Categories
                </h3>
                {v.isAdmin ? (
                  <button type="button" aria-label="Add a category" aria-expanded={v.cc?.open} onClick={v.cc?.toggle} className="icon-btn">
                    <Icon name="plus" />
                  </button>
                ) : null}
              </div>
              <div className="row wrap gap-8">
                {v.sel?.cats?.map((k: any, i: any) => (
                  <span key={i} className="inline-row middle gap-8 border-box ink fs-15" style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', background: '#e3e9ff' }}>
                    {k}
                    {v.isAdmin ? (
                      <button type="button" aria-label={'Remove ' + k} onClick={() => v.dropCat(k)} className="icon-btn" style={{ width: 28, height: 28 }}>
                        <Icon name="close" size={16} />
                      </button>
                    ) : null}
                  </span>
                ))}
              </div>
              {v.cc?.open ? <> {v.cc?.menu} </> : null}
            </div>
            <div className="col gap-12">
              <div className="row middle gap-12">
                <h3 className="grow m-0 w-600" style={{ fontSize: '16px' }}>
                  Where it is used
                </h3>
                {v.isAdmin ? (
                  <button type="button" aria-label="Add a server that uses this account" aria-expanded={v.cs?.open} onClick={v.cs?.toggle} className="icon-btn">
                    <Icon name="plus" />
                  </button>
                ) : null}
              </div>
              {v.cs?.open ? (
                <div className="panel">
                  <label htmlFor="cs-q" className="w-500 fs-15">
                    Find a server by name, IP address or category
                  </label>
                  <input id="cs-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                  <div role="group" aria-label="Suggestions" className="col gap-2">
                    {v.cs?.opts?.map((o, i) => (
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
                    {v.cs?.none && !v.cs?.here ? (
                      <p className="m-0 muted fs-15">
                        {'Nothing matches. '}
                        {v.cs?.hint}
                      </p>
                    ) : null}
                    {v.cs?.here ? <p className="m-0 muted fs-15">{v.cs?.here}</p> : null}
                    {v.cs?.canCreate ? (
                      <button
                        type="button"
                        onClick={v.cs?.create}
                        className="accent w-600 left break"
                        style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                      >
                        {v.cs?.createLabel}
                      </button>
                    ) : null}
                  </div>
                  <div className="row">
                    <button type="button" id="cs-done" onClick={v.cs?.done} className="btn main">
                      Done
                    </button>
                  </div>
                </div>
              ) : null}
              {v.sel?.envs?.map((v_: any, i: any) =>
                ((v) => (
                  <div key={i} className="col gap-4">
                    <span className="fs-14 muted">{v?.env}</span>
                    {v?.hosts?.map((h: any, i: any) => (
                      <div key={i} className="row wrap between middle mono" style={{ gap: '0 16px', fontSize: '13px' }}>
                        <span className="break grow">{h?.f}</span>
                        <span>{h?.ip}</span>
                        {v.isAdmin ? (
                          <button type="button" aria-label={'Remove ' + h?.f} onClick={() => v.dropSrv(h)} className="icon-btn" style={{ width: 28, height: 28 }}>
                            <Icon name="close" size={16} />
                          </button>
                        ) : null}
                      </div>
                    ))}
                  </div>
                ))({ ...v, ...v_ }),
              )}
            </div>
          </aside>
        ) : null}
      </div>
    </Shell>
  );
}
