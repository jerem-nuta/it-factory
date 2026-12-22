import { Shell } from '../app/Shell';
import { accName, useChoices } from '../core/accounts';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act } from '../core/api';
import { genPw } from '../core/browser';
import { HOURS } from '../core/dates';
import { gName } from '../core/nets';
import { Base, RED_T, catOpt, srvOpt } from '../core/page';
import { go } from '../core/router';
import { S, uniq } from '../core/state';
import { CatMenu } from '../core/tags';
import { teamName } from '../core/teams';
import type { StateApproval } from '../core/answers';

export interface EditAccountD {
  id: string;
  name: string;
  use: string;
  desc: string;
  cats: string[];
  restricted: boolean;
  pwMode: string;
  has: string[];
  key: string;
  hasKey: boolean;
  srv: string[];
  teams: string[];
  approval: StateApproval | null;
  seenNote?: string;
}
export interface EditAccountState {
  vis?: string;
  add?: any;
  aq?: string;
  find?: boolean; // the components proposed under For
  showPw?: any;
  imp?: boolean;
  impText?: string;
  del?: boolean;
  busy?: boolean;
  pw?: { '': string };
  key?: { do: string; text: string };
  d?: EditAccountD;
}

// ---------- edit account
export class EditAccount extends Base<EditAccountState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const a = S.accounts.find((x) => x.id === S.editId);
    (this as any).old = a || null;
    this.state = {
      vis: a && a.restricted ? 'adm' : a && (a.teams || []).length ? 'team' : 'all',
      add: null,
      aq: '',
      showPw: {},
      imp: false,
      impText: '',
      del: false,
      busy: false,
      pw: (a ? {} : { '': genPw() }) as any,
      key: { do: 'keep', text: '' },
      d: (a
        ? ({ ...a, teams: a.teams ?? [], approval: a.approval ?? null } as any)
        : { name: '', use: '', desc: '', cats: [], restricted: false, pwMode: 'one', has: [], key: '', srv: [], teams: [], approval: null }) as any,
    };
  }
  async save() {
    const s = this.state,
      d = s.d;
    this.setState({ busy: true });
    const r = await act(
      (this as any).old ? 'PUT' : 'POST',
      `/api/accounts${(this as any).old ? '/' + (this as any).old.id : ''}`,
      {
        name: d!.name.trim(),
        use: d!.use.trim(),
        desc: d!.desc,
        cats: d!.cats,
        restricted: s.vis === 'adm',
        teams: s.vis === 'team' ? d!.teams.filter(teamName) : [],
        approval: s.vis === 'adm' || !d!.approval ? null : { by: teamName(d!.approval.by) ? d!.approval.by : '', max: d!.approval.max },
        pwMode: d!.pwMode,
        passwords: Object.fromEntries(Object.entries(s.pw as any).filter(([k, v]) => v && (d!.pwMode === 'one') === (k === ''))),
        key: s.key,
        srv: d!.srv,
      },
      'Account saved',
    );
    if (r) {
      S.sel = S.editId || ('id' in r ? r.id : '');
      go('Main');
    } else this.setState({ busy: false });
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      up = (o: { name: string } | { use: string; srv?: string[] } | { desc: string } | { approval: { by: string; max: number } | null } | { pwMode: string }) =>
        this.setState((st: any) => ({ d: { ...st.d, ...o } })),
      srv = d!.srv,
      mine = S.servers.filter((x) => srv.includes(x.id)),
      envs = S.envNames.filter((e) => mine.some((x) => x.env === e));
    // 2.6h: the same user name may be there for something else: AWX, each Prism Central
    const user = d!.name.trim(),
      use = d!.use,
      was = S.accounts.find((a) => a.id === S.editId),
      useKey = (t: string) => t.trim().split(/\s+/).join(' ').toLowerCase(),
      same = S.accounts.filter((a) => user && a.name === user && a.id !== S.editId),
      taken = same.some((a) => useKey(a.use) === useKey(use)),
      addCat = (c: any) => up({ cats: uniq(d!.cats.concat(c)) } as any),
      byEnv = d!.pwMode === 'env';
    const put = (k: string, v: string) => this.setState((st: any) => ({ pw: { ...st.pw, [k]: v } }));
    const pwRow = (k: string, label: string) => ({
      id: 'pw-' + (k || 'one'),
      label,
      val: (s.pw! as any)[k] || '',
      ph: d!.has.includes(k) ? 'Unchanged' : '',
      type: s.showPw[k] ? 'text' : 'password',
      on: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => put(k, e.target.value),
      gen: () => {
        put(k, genPw());
        this.setState({ showPw: { ...s.showPw, [k]: true } });
      },
      showLabel: s.showPw[k] ? 'Hide' : 'Show',
      show: () => this.setState({ showPw: { ...s.showPw, [k]: !s.showPw[k] } }),
    });
    return {
      title: was ? 'Edit ' + accName(was) : 'New service account',
      exists: !!(this as any).old,
      taken,
      name: d!.name,
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ name: e.target.value }),
      use,
      onUse: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        up({ use: e.target.value.slice(0, 120) });
        this.setState({ find: true });
      },
      useFind: () => this.setState({ find: true }),
      uses: s.find
        ? useChoices(use).map((x) => ({
            ...x,
            pick: () => {
              const row = S.servers.find((v) => x.at.includes(v.f.toLowerCase())); // its row in Environments: where the account is used
              up({ use: x.use, srv: row ? uniq(srv.concat(row.id)) : srv });
              this.setState({ find: false });
            },
          }))
        : [],
      others: same.filter((a) => a.use).map((a) => a.use),
      bare: same.some((a) => !a.use),
      takenText: accName({ name: user, use: use.trim() }) + ' is in the vault already.' + (use.trim() ? '' : ' Say below what this one opens.'),
      desc: d!.desc,
      onDesc: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ desc: e.target.value }),
      visAll: s.vis === 'all',
      visTeam: s.vis === 'team',
      visAdm: s.vis === 'adm',
      setAll: () => this.setState({ vis: 'all' }),
      setTeam: () => this.setState({ vis: 'team' }),
      setAdm: () => this.setState({ vis: 'adm' }),
      teams: d!.teams.filter(teamName).map((id: string) => ({ name: teamName(id), label: 'Remove ' + teamName(id), remove: () => up({ teams: d!.teams.filter((x: any) => x !== id) } as any) })),
      ct: this.combo(
        'ct',
        S.teams.filter((x) => !d!.teams.includes(x.id)).map((x) => ({ id: x.id, name: x.name, sub: x.groups.map(gName).join(', ') })),
        (id) => up({ teams: d!.teams.concat(id) } as any),
      ),
      noTeam: s.vis === 'team' && !d!.teams.filter(teamName).length ? (S.teams.length ? 'Add at least one team.' : 'No team yet. Create one in Teams.') : '',
      canAsk: s.vis !== 'adm',
      apOn: !!d!.approval,
      onApOn: () => up({ approval: d!.approval ? null : { by: '', max: 4 } }),
      apBy: d!.approval && teamName(d!.approval.by) ? d!.approval.by : '',
      onApBy: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ approval: { ...d!.approval, by: e.target.value } as any }),
      apMax: d!.approval ? d!.approval.max : 4,
      onApMax: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ approval: { ...d!.approval, max: +e.target.value } as any }),
      teamOpts: S.teams,
      maxOpts: HOURS.map(([v, t]) => ({ v, t })),
      pwOne: !byEnv,
      pwEnv: byEnv,
      setOne: () => up({ pwMode: 'one' }),
      setEnv: () => up({ pwMode: 'env' }),
      pws: byEnv ? envs.map((e) => pwRow(e, 'Password for ' + e)) : [pwRow('', 'Password')],
      noPws: byEnv && envs.length === 0,
      keepNote: d!.has.length > 0,
      keyText: { new: 'A new key will be created when you save.', import: 'The key you pasted will be saved.', remove: 'The key will be removed when you save.' }[s.key!.do] || d!.key || 'No key yet',
      keyLabel: d!.key ? 'Replace with a new key' : 'Generate a key',
      hasKey: !!d!.key,
      genKey: () => this.setState({ key: { do: 'new', text: '' } }),
      dropKey: () => this.setState({ key: { do: 'remove', text: '' } }),
      imp: s.imp,
      toggleImp: () => this.setState({ imp: !s.imp }),
      impText: s.impText,
      onImp: (e: React.ChangeEvent<HTMLTextAreaElement, HTMLTextAreaElement>) => this.setState({ impText: e.target.value }),
      useImp: () => {
        if (s.impText!.trim()) this.setState({ key: { do: 'import', text: s.impText!.trim() } });
        this.setState({ imp: false, impText: '' });
      },
      cats: d!.cats.map((name: string) => ({ name, label: 'Remove category ' + name, remove: () => up({ cats: d!.cats.filter((c: any) => c !== name) } as any) })),
      cc: {
        ...this.combo(
          'cc',
          uniq(this.catNames().concat(d!.cats))
            .filter((n) => !d!.cats.includes(n))
            .map(catOpt),
          addCat,
          addCat,
        ),
        menu: <CatMenu taken={d!.cats} pick={addCat} create={addCat as any} t={RED_T} done={() => this.setState({ add: null, aq: '' })} />,
      },
      cs: this.combo('cs', S.servers.filter((x) => !srv.includes(x.id)).map(srvOpt), (id) => up({ srv: srv.concat(id) } as any), null, 'Add new servers in Environments.'),
      envs: envs.map((env) => ({
        env,
        hosts: mine
          .filter((x) => x.env === env)
          .map((x) => ({ ...x, info: [x.ip, ...x.cats].join(', '), label: 'Remove ' + x.f, remove: () => up({ srv: d!.srv.filter((i: any) => i !== x.id) } as any) })),
      })),
      cantSave: !user || taken || s.busy || (s.vis === 'team' && !d!.teams.filter(teamName).length),
      save: () => this.save(),
      delLabel: s.del ? 'Click again to delete' : 'Delete account',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', `/api/accounts/${(this as any).old.id}`, undefined, 'Account deleted')) go('Main');
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<EditAccount['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Main" banner menu="user" v={v as any}>
      <div className="body">
        <h1 className="h1">{v.title}</h1>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          <div className="col min-0" style={{ gap: '32px' }}>
            <section className="col gap-16 min-0">
              <h2 className="h2">Account</h2>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="an" className="w-500">
                  User name
                </label>
                <input id="an" type="text" value={v.name} onChange={v.onName} autoCapitalize="none" autoComplete="off" spellCheck={false} data-lpignore="true" className="field" />
              </div>
              {v.taken ? (
                <p role="alert" className="m-0 bad">
                  {v.takenText}
                </p>
              ) : null}
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="au" className="w-500">
                  For
                </label>
                <input id="au" type="text" value={v.use} onChange={v.onUse} onFocus={v.useFind} autoComplete="off" data-lpignore="true" aria-describedby="au-h" className="field" />
                {v.uses.length ? (
                  <div role="group" aria-label="Components" className="panel col gap-2">
                    {v.uses.map((x, i) => (
                      <button key={i} type="button" onClick={x.pick} className="suggestion">
                        <span className="accent row">
                          <Icon name="plus" size={18} />
                        </span>
                        <span className="min-0">
                          <span className="block w-600 break">{x.use}</span>
                          <span className="block fs-14 muted">{x.sub}</span>
                        </span>
                      </button>
                    ))}
                  </div>
                ) : null}
                <p id="au-h" className="m-0 fs-14 muted">
                  What this account opens: a component of your list, or your own words, such as AWX. Leave it empty for a service account that opens several.
                </p>
              </div>
              {!v.taken && (v.others.length || v.bare) ? (
                <div role="status" className="fs-15" style={{ background: '#fdf0ee', borderRadius: '12px', padding: '12px 16px' }}>
                  <b className="w-600">{v.name.trim()}</b>
                  {' is in the vault already'}
                  {v.others.length ? (
                    <>
                      {' for '}
                      <b className="w-600">{v.others.slice(0, 4).join(', ')}</b>
                      {v.others.length > 4 ? ' and ' + (v.others.length - 4) + ' more' : ''}
                    </>
                  ) : null}
                  {'. This one is another account, with its own password, its own rights and its own Activity.'}
                </div>
              ) : null}
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="ad" className="w-500">
                  Description
                </label>
                <input id="ad" type="text" value={v.desc} onChange={v.onDesc} className="field" />
              </div>
              <div className="col gap-8">
                <span className="w-500">Categories</span>
                <div className="row wrap gap-8">
                  {v.cats?.map((x: any, i: number) => (
                    <button
                      key={i}
                      type="button"
                      onClick={x?.remove}
                      aria-label={x?.label}
                      className="inline-row middle gap-8 border-box ink fs-15"
                      style={{ padding: '0 12px', borderRadius: '10px', background: '#fde8e6', minHeight: '44px', border: '0' }}
                    >
                      {x?.name}
                      <Icon name="close" size={16} />
                    </button>
                  ))}
                  <button type="button" aria-label="Add a category" aria-expanded={v.cc?.open} onClick={v.cc?.toggle} className="icon-btn dark">
                    <Icon name="plus" />
                  </button>
                </div>
                {v.cc?.open ? <> {v.cc?.menu} </> : null}
              </div>
              <fieldset className="group">
                <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                  Who can see it
                </legend>
                <div className="col gap-6">
                  <label htmlFor="vis2891" className="option">
                    <input id="vis2891" type="radio" name="vis" checked={v.visAll} onChange={v.setAll} className="check" />
                    Everyone
                  </label>
                  <label htmlFor="visT" className="option">
                    <input id="visT" type="radio" name="vis" checked={v.visTeam} onChange={v.setTeam} className="check" />
                    Some teams
                  </label>
                  <label htmlFor="vis7128" className="option">
                    <input id="vis7128" type="radio" name="vis" checked={v.visAdm} onChange={v.setAdm} className="check" />
                    Admins only
                  </label>
                </div>
              </fieldset>
              {v.visTeam ? (
                <>
                  <div className="col gap-8">
                    <span className="w-500">Teams</span>
                    <div className="row wrap gap-8">
                      {v.teams?.map((x: any, i: number) => (
                        <button
                          key={i}
                          type="button"
                          onClick={x?.remove}
                          aria-label={x?.label}
                          className="inline-row middle gap-8 border-box ink fs-15"
                          style={{ minHeight: '44px', padding: '0 12px', border: '0', borderRadius: '10px', background: '#fde8e6' }}
                        >
                          {x?.name}
                          <Icon name="close" size={16} />
                        </button>
                      ))}
                      <button type="button" aria-label="Add a team" aria-expanded={v.ct?.open} onClick={v.ct?.toggle} className="icon-btn dark">
                        <Icon name="plus" />
                      </button>
                    </div>
                    {v.ct?.open ? (
                      <div className="panel">
                        <label htmlFor="ct-q" className="w-500 fs-15">
                          Find a team
                        </label>
                        <input id="ct-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                        <div role="group" aria-label="Suggestions" className="col gap-2">
                          {v.ct?.opts?.map((o, i) => (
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
                          {v.ct?.none ? (
                            <p className="m-0 muted fs-15">
                              {'Nothing matches. '}
                              {v.ct?.hint}
                            </p>
                          ) : null}
                        </div>
                      </div>
                    ) : null}
                  </div>
                  {v.noTeam ? (
                    <p role="alert" className="m-0 bad fs-15">
                      {v.noTeam}
                    </p>
                  ) : null}
                </>
              ) : null}
              {v.canAsk ? (
                <div className="col gap-12">
                  <span className="w-500">Approval</span>
                  <label htmlFor="apon" className="option">
                    <input id="apon" type="checkbox" checked={v.apOn} onChange={v.onApOn} className="check" />
                    People must ask before they see the password
                  </label>
                  {v.apOn ? (
                    <>
                      <div className="row wrap gap-12">
                        <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                          <label htmlFor="apby" className="w-500">
                            Who answers
                          </label>
                          <select id="apby" value={v.apBy} onChange={v.onApBy} className="field">
                            <option value="">Admins</option>
                            {v.teamOpts?.map((o, i) => (
                              <option key={i} value={o?.id}>
                                {o?.name}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                          <label htmlFor="apmax" className="w-500">
                            Open for at most
                          </label>
                          <select id="apmax" value={v.apMax} onChange={v.onApMax} className="field">
                            {v.maxOpts?.map((o, i) => (
                              <option key={i} value={o?.v}>
                                {o?.t}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>
                      <span className="fs-14 muted">Nobody can answer their own request. Admins can always answer, and do not have to ask.</span>
                    </>
                  ) : null}
                </div>
              ) : null}
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Password and SSH key</h2>
              <fieldset className="group">
                <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                  Password use
                </legend>
                <div className="col gap-6">
                  <label htmlFor="pu1370" className="option">
                    <input id="pu1370" type="radio" name="pu" checked={v.pwOne} onChange={v.setOne} className="check" />
                    Same password on every server
                  </label>
                  <label htmlFor="pu3508" className="option">
                    <input id="pu3508" type="radio" name="pu" checked={v.pwEnv} onChange={v.setEnv} className="check" />
                    Different password in each environment
                  </label>
                </div>
              </fieldset>
              {v.pws?.map((w, i) => (
                <div key={i} className="row wrap bottom gap-8">
                  <div className="col gap-6" style={{ flex: '1 1 220px' }}>
                    <label htmlFor={w?.id} className="w-500">
                      {w?.label}
                    </label>
                    <input id={w?.id} type={w?.type} autoComplete="new-password" placeholder={w?.ph} value={w?.val} onChange={w?.on} className="field fs-14 mono" />
                  </div>
                  <button type="button" onClick={w?.gen} className="btn" style={{ textDecoration: 'none' }}>
                    Generate
                  </button>
                  <button type="button" onClick={w?.show} className="btn" style={{ textDecoration: 'none' }}>
                    {w?.showLabel}
                  </button>
                </div>
              ))}
              {v.keepNote ? <p className="m-0 muted fs-15">Leave a password empty to keep the present one.</p> : null}
              {v.noPws ? <p className="m-0 muted">Add a server first, then set a password for its environment.</p> : null}
              <div className="col gap-6">
                <span className="w-500">SSH public key</span>
                <div className="mono break muted" style={{ fontSize: '13px' }}>
                  {v.keyText}
                </div>
              </div>
              <div className="row wrap middle gap-8">
                <button type="button" onClick={v.genKey} className="btn" style={{ textDecoration: 'none' }}>
                  {v.keyLabel}
                </button>
                <button type="button" onClick={v.toggleImp} className="btn" style={{ textDecoration: 'none' }}>
                  Import a key
                </button>
                {v.hasKey ? (
                  <button type="button" onClick={v.dropKey} className="btn danger" style={{ textDecoration: 'none' }}>
                    Remove the key
                  </button>
                ) : null}
              </div>
              {v.imp ? (
                <div className="col gap-8">
                  <label htmlFor="imp" className="w-500">
                    Paste a private key, or only a public key
                  </label>
                  <textarea
                    id="imp"
                    rows={'3' as any}
                    value={v.impText}
                    onChange={v.onImp}
                    className="border-box same-font fs-14 ink mono"
                    style={{ width: '100%', minHeight: '46px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', padding: '12px 14px' }}
                  />
                  <div>
                    <button type="button" onClick={v.useImp} className="btn" style={{ textDecoration: 'none' }}>
                      Use this key
                    </button>
                  </div>
                </div>
              ) : null}
            </section>
          </div>
          <section className="col gap-16 min-0">
            <div className="row middle gap-12">
              <h2 className="h2 grow">Where it is used</h2>
              <button type="button" aria-label="Add a server that uses this account" aria-expanded={v.cs?.open} onClick={v.cs?.toggle} className="icon-btn dark">
                <Icon name="plus" />
              </button>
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
                  {v.cs?.none ? (
                    <p className="m-0 muted fs-15">
                      {'Nothing matches. '}
                      {v.cs?.hint}
                    </p>
                  ) : null}
                  {v.cs?.canCreate ? (
                    <button
                      type="button"
                      onClick={v.cs?.create}
                      className="accent w-600 left break"
                      style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #b3161f', borderRadius: '10px', background: '#ffffff' }}
                    >
                      {v.cs?.createLabel}
                    </button>
                  ) : null}
                </div>
              </div>
            ) : null}
            {v.envs?.map((v_, i) =>
              ((v) => (
                <div key={i} className="col gap-4">
                  <span className="w-500">{v?.env}</span>
                  {v?.hosts?.map((h, i) => (
                    <div key={i} className="row middle gap-12" style={{ minHeight: '64px', padding: '6px 8px 6px 14px', borderRadius: '14px', background: '#f8f0ef' }}>
                      <div className="grow min-0">
                        <div className="mono fs-14 break">{h?.f}</div>
                        <div className="fs-14 muted">{h?.info}</div>
                      </div>
                      <button
                        type="button"
                        onClick={h?.remove}
                        aria-label={h?.label}
                        className="fixed-size inline-row middle centered bad"
                        style={{ width: '44px', height: '44px', padding: '0', border: '0', borderRadius: '12px', background: 'transparent' }}
                      >
                        <Icon name="close" />
                      </button>
                    </div>
                  ))}
                </div>
              ))({ ...v, ...v_ }),
            )}
          </section>
        </div>
        <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #ecd9d7', paddingTop: '24px' }}>
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
            Save changes
          </button>
          <a href="#Main" className="btn">
            Cancel
          </a>
          <span className="grow" />
          {v.exists ? (
            <button type="button" onClick={v.del} className="btn danger" style={{ textDecoration: 'none' }}>
              {v.delLabel}
            </button>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
