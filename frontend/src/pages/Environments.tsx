import { accName } from '../core/accounts';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { Fragment } from 'react';
import { act } from '../core/api';
import { notIp, split } from '../core/nets';
import { Base, catOpt } from '../core/page';
import { S, nOf, readOnly, roToast, set, uniq } from '../core/state';
import { CatMenu, lowKind } from '../core/tags';
import { NX_KINDS, wayButtons } from '../core/ways';
import { Values } from '../values';
import { AccessCard } from '../accesscard';
import type { Server } from '../core/answers';

export interface EnvironmentsState {
  q: string;
  fc: any[];
  draft: null | { id: string; f: string; ip: string; env: string; cats: string[] };
  add: any;
  aq: string;
  del: string;
  kind: string;
  env: string;
}

// ---------- environments
// A server is part of a cluster when its component is part of a cluster component that has its own server.
// The cluster gets one row; its parts are listed when it is selected.
export const compOfF = (f: string) => S.elements.find((e) => e.fqdns.some((x) => x.toLowerCase() === (f || '').toLowerCase()));

export const srvParent = (x: Server) => {
  const c = compOfF(x.f);
  if (!c || !c.part) return null;
  const cl = S.elements.find((e) => e.id === c.part);
  return (cl && S.servers.find((y) => y.id !== x.id && cl.fqdns.some((f) => f.toLowerCase() === y.f.toLowerCase()))) || null;
};

// 2.2: what a row of Environments is, for its tabs: a Nutanix cluster (with its nodes and CVMs under it) or a server
export const isClusterRow = (x: Server) => {
  const c = compOfF(x.f);
  return !!c && NX_KINDS.includes(c.kind);
};

export class Environments extends Base<EnvironmentsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: EnvironmentsState = { q: '', fc: [], draft: null, add: null, aq: '', del: '', kind: 'all', env: '' };
  renderVals() {
    const s = this.state,
      q = s.q.trim().toLowerCase(),
      A = S.accounts;
    const acc = (x: Server | null) => A.filter((a) => a.srv.includes(x!.id)).map(accName);
    const up_ = new Map(S.servers.map((x) => [x.id, srvParent(x)])),
      top = S.servers.filter((x) => !up_.get(x.id));
    // nodes first, then what runs on them (a CVM depends on its node), then by name
    const onPart = (c: any) => ((c.deps || []).some((d: any) => d.id && S.elements.some((e) => e.id === d.id && e.part && e.part === c.part)) ? 1 : 0);
    const partsOf = (x: Server) =>
      S.servers
        .filter((y) => up_.get(y.id)?.id === x.id)
        .map((y) => ({ y, c: compOfF(y.f) || {} }))
        .sort((a, b) => onPart(a.c) - onPart(b.c) || ((a.c as any).kind || '').localeCompare((b.c as any).kind || '') || a.y.f.localeCompare(b.y.f, undefined, { numeric: true }))
        .map((z) => z.y);
    const match = (x: Server) => s.fc.every((c) => x.cats.includes(c)) && (!q || [x.f, x.ip, x.env, ...x.cats, ...acc(x)].join(' ').toLowerCase().includes(q));
    // 2.2: by kind and by environment
    const ofKind = (x: Server, k: string) => k === 'all' || (k === 'cl') === (isClusterRow(x) || partsOf(x).length > 0),
      inEnv = (x: Server) => !s.env || x.env === s.env,
      found = top.filter((x) => ofKind(x, s.kind) && inEnv(x) && (match(x) || partsOf(x).some(match)));
    const pickd = S.servers.find((x) => x.id === S.srvSel),
      pickUp = pickd && up_.get(pickd.id);
    const editing = !!s.draft,
      isNew = editing && !s.draft!.id,
      sel = pickd && (found.includes(pickd) || (pickUp && found.includes(pickUp))) ? pickd : found[0] || top[0] || S.servers[0],
      cur: any = editing ? s.draft : sel || { f: '', ip: '', env: '', cats: [] },
      curAcc = isNew ? cur!.acc : A.filter((a) => a.srv.includes(cur!.id)).map((a) => a.id);
    const curUp = !editing && sel && up_.get(sel.id),
      curParts = editing || !sel ? [] : partsOf(sel),
      curComp = !editing && sel && compOfF(sel.f);
    const kinds = (list: Server[]) => {
      const m = new Map();
      list.forEach((y) => {
        const k = compOfF(y.f)?.kind || 'Server';
        m.set(k, (m.get(k) || 0) + 1);
      });
      return [...m].map(([k, n]: any) => n + ' ' + lowKind(k) + (n === 1 ? '' : 's')).join(', ');
    };
    const pickSrv = (id: string) => {
      S.srvSel = id;
      this.setState({ draft: null, add: null, aq: '', del: '' });
    };
    const body = (x: null | Server) => ({ f: x!.f, ip: x!.ip, env: x!.env, cats: x!.cats }),
      upd = (o: { cats: string[] } | { f: string } | { env: string }) => this.setState((st: any) => ({ draft: { ...st.draft, ...o } }));
    const link = (n: any) =>
      isNew ? upd({ acc: cur.acc.concat(n) } as any) : act('POST', `/api/accounts/${n}/add`, { server: cur!.id }, A.filter((a) => a.id === n).map(accName) + ' added to this server');
    const names = uniq(this.catNames().concat(cur!.cats)),
      addCat = (c: any) => (editing ? upd({ cats: uniq(cur!.cats.concat(c)) }) : act('PUT', `/api/servers/${cur!.id}`, { ...body(cur), cats: uniq(cur!.cats.concat(c)) }, 'Category added')),
      // 2.0d: an admin takes a category off the server, as it was added
      rmCat = (c: string) =>
        readOnly()
          ? roToast()
          : editing
            ? upd({ cats: cur!.cats.filter((x: any) => x !== c) })
            : act('PUT', `/api/servers/${cur!.id}`, { ...body(cur), cats: cur!.cats.filter((x: any) => x !== c) }, 'Category ' + c + ' removed from ' + cur!.f),
      linked = A.filter((a) => curAcc.includes(a.id));
    const clComp = !editing && sel && isClusterRow(sel) ? compOfF(sel.f) : null;
    return {
      kinds: [
        ['all', 'All'],
        ['srv', 'Servers'],
        ['cl', 'Clusters'],
      ].map(([k, name]) => ({
        name,
        n: top.filter((x) => ofKind(x, k) && inEnv(x)).length,
        on: s.kind === k,
        bg: s.kind === k ? '#ffffff' : 'transparent',
        fw: s.kind === k ? 600 : 500,
        pick: () => this.setState({ kind: k }),
      })),
      envF: s.env,
      onEnvF: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ env: e.target.value }),
      isCl: !!clComp,
      clTabs: clComp
        ? [
            ['ov', 'Overview'],
            ['sto', 'Storage'],
            ['vg', 'Volume groups'],
            ['net', 'Networks'],
            ['pro', 'Protection'],
            ['vm', 'VMs'],
          ].map(([tab, name]) => ({ name, open: () => set({ over: { k: 'cl', id: clComp.id, tab } }) }))
        : [],
      q: s.q,
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ q: e.target.value, add: null, del: '' }),
      fcats: s.fc.map((name) => ({ name, label: 'Stop searching in ' + name, remove: () => this.setState({ fc: s.fc.filter((c) => c !== name) }) })),
      cf: this.combo('cf', names.filter((n) => !s.fc.includes(n)).map(catOpt), (c) => this.setState({ fc: s.fc.concat(c), add: null })),
      cc: {
        ...this.combo('cc', names.filter((n) => !cur!.cats.includes(n)).map(catOpt), addCat, addCat),
        menu: <CatMenu taken={cur!.cats} pick={addCat} create={addCat as any} done={() => this.setState({ add: null, aq: '' })} />,
      },
      catChips: (cur!.cats || []).map((name: any) => ({
        name,
        can: S.role === 'Admin',
        view: S.role !== 'Admin',
        label: 'Remove the category ' + name,
        remove: () => rmCat(name),
      })),
      ca: this.combo(
        'ca',
        A.filter((a) => !curAcc.includes(a.id)).map((a) => ({ id: a.id, name: accName(a), sub: a.restricted ? 'Admins only' : a.desc })),
        link,
        null,
        'Add new accounts in the vault.',
      ),
      rows: found.map((x) => {
        const on = !editing && (x.id === cur!.id || (curUp && curUp.id === x.id)),
          ps = partsOf(x),
          hit = !match(x) && ps.find(match),
          pa = uniq(ps.flatMap(acc));
        return {
          ...x,
          catText: x.cats.join(', '),
          accText: (acc(x).join(', ') || 'None') + (pa.length ? '; on its parts: ' + pa.join(', ') : ''),
          on,
          bg: on ? '#e3e9ff' : '#ffffff',
          partsText: ps.length ? kinds(ps) : '',
          hit: hit ? 'Found in ' + hit.f : '',
          pick: () => pickSrv(hit ? hit.id : x.id),
        };
      }),
      partOf: curUp ? { f: curUp.f, open: () => pickSrv(curUp.id) } : null,
      ...(() => {
        const ways = curComp ? wayButtons(curComp) : [];
        return { hasWays: ways.length > 0, ways };
      })(),
      kindLine: curComp ? curComp.kind + (curUp ? ' of ' + (S.elements.find((e) => e.id === curComp.part)?.name || curUp.f) : curParts.length ? ', made of ' + kinds(curParts) : '') : '',
      hasParts: curParts.length > 0,
      partsTitle: 'Its ' + (curParts.length ? kinds(curParts) : ''),
      partsHelp: 'Open one to see or link the accounts that work on it.',
      parts: curParts.map((y) => {
        const n = acc(y).length;
        return { f: y.f, sub: [compOfF(y.f)?.kind || 'Server', y.ip, n ? nOf(n, 'account', 'accounts') : 'No account'].join(' · '), open: () => pickSrv(y.id) };
      }),
      noRows: found.length === 0,
      cur,
      hasCur: editing || !!sel,
      linked: linked.map((a) => ({
        ...a,
        name: accName(a),
        open: () => {
          S.sel = a.id;
        },
        canUnlink: S.role === 'Admin',
        ul: 'Remove ' + accName(a) + ' from this server',
        unlink: () =>
          readOnly()
            ? roToast()
            : isNew
              ? upd({ acc: (cur.acc || []).filter((n: any) => n !== a.id) } as any)
              : act('DELETE', `/api/accounts/${a.id}/servers/${cur!.id}`, undefined, accName(a) + ' no longer works on ' + cur!.f),
      })),
      noAcc: linked.length === 0,
      // 2.7a: what this person may use on this server; and on a whole environment, when one is chosen
      access: !editing && sel ? <AccessCard key={sel.id} kind="s" id={sel.id} comp={curComp || null} title="Accounts that work here" none="No account here yet." plain /> : null,
      envCard: s.env ? <AccessCard key={s.env} kind="e" id={s.env} title={'Access to every server of ' + s.env} /> : null,
      editing,
      viewing: !editing,
      formTitle: isNew ? 'New server' : 'Edit server',
      startNew: () => {
        this.setState({ draft: { f: '', ip: '', env: S.envNames[0], cats: [], acc: [] } as any, add: null, aq: '' });
      },
      startEdit: () => this.setState({ draft: { ...sel }, add: null, aq: '', del: '' }),
      cancelNew: () => this.setState({ draft: null, add: null }),
      onF: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => upd({ f: e.target.value }),
      curIps: (
        <Values
          id="nip"
          one="IP address"
          many="IP addresses"
          add="Add an IP address"
          list={split(cur!.ip || '')}
          onList={(l: any) => upd({ ip: l.join(', ') } as any)}
          most={10}
          look="user"
          wrong={notIp}
        />
      ),
      onEnv: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => upd({ env: e.target.value }),
      cantSave: !cur!.f.trim() || !cur!.ip.trim(),
      saveNew: async () => {
        const d = s.draft,
          r = await act(d!.id ? 'PUT' : 'POST', `/api/servers${d!.id ? '/' + d!.id : ''}`, { ...body(d), acc: (d! as any).acc || [] }, 'Server saved');
        if (r) {
          S.srvSel = d!.id || r.id;
          this.setState({ draft: null, add: null, q: '', fc: [] });
        }
      },
      delLabel: s.del === cur!.id && cur!.id ? 'Click again to delete' : 'Delete',
      del: async () => {
        if (s.del !== cur!.id) return this.setState({ del: cur!.id });
        if (await act('DELETE', `/api/servers/${cur!.id}`, undefined, 'Server deleted')) this.setState({ del: '' });
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Environments['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Environments" v={v as any}>
      <div className="grow border-box row wrap" style={{ alignItems: 'stretch' }}>
        <section aria-label="Servers" className="min-0 border-box col gap-20" style={{ flex: '999 1 520px', padding: '36px 28px' }}>
          <h1 className="h1">Environments</h1>
          <div className="row wrap gap-8">
            <div style={{ flex: '1 1 320px', position: 'relative' }}>
              <label htmlFor="q" className="muted" style={{ position: 'absolute', left: '18px', top: '17px' }}>
                <Icon name="search" size={22} />
              </label>
              <input
                id="q"
                type="search"
                aria-label="Find a server"
                value={v.q}
                onChange={v.onQ}
                placeholder="Server, IP address, category or account"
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
              <button
                type="button"
                onClick={v.startNew}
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
                Add server
              </button>
            ) : null}
          </div>
          <div className="row wrap middle" style={{ gap: '10px 16px' }}>
            <div role="group" aria-label="Kind" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8' }}>
              {v.kinds?.map((k, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={k?.pick}
                  aria-pressed={k?.on}
                  style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#101a3a', background: k?.bg, fontWeight: k?.fw }}
                >
                  {k?.name} <span className="muted w-500">{k?.n}</span>
                </button>
              ))}
            </div>
            <label htmlFor="env-f" className="w-500">
              Environment
            </label>
            <select
              id="env-f"
              value={v.envF}
              onChange={v.onEnvF}
              className="same-font"
              style={{ minHeight: '44px', padding: '0 10px', border: '1px solid #8a94b3', borderRadius: '12px', background: '#ffffff' }}
            >
              <option value="">All environments</option>
              {v.envNames?.map((o, i) => (
                <option key={i} value={o}>
                  {o}
                </option>
              ))}
            </select>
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
          {v.envCard}
          <div className="scroll-x">
            <table className="t left" style={{ width: '100%', minWidth: '600px' }}>
              <thead>
                <tr>
                  <th scope="col" className="th" style={{ width: '38%' }}>
                    Server
                  </th>
                  <th scope="col" className="th" style={{ width: '17%' }}>
                    Environment
                  </th>
                  <th scope="col" className="th" style={{ width: '20%' }}>
                    Categories
                  </th>
                  <th scope="col" className="th" style={{ width: '25%' }}>
                    Accounts
                  </th>
                </tr>
              </thead>
              <tbody>
                {v.rows?.map((r, i) => (
                  <tr key={i}>
                    <th scope="row" style={{ padding: '2px 12px', fontWeight: '400', borderBottom: '1px solid #dce1ee', background: r?.bg }}>
                      <button
                        type="button"
                        onClick={r?.pick}
                        aria-pressed={r?.on ?? undefined}
                        className="block ink left"
                        style={{ width: '100%', minHeight: '56px', padding: '4px 0', border: '0', borderRadius: '10px', background: 'transparent' }}
                      >
                        <span className="block mono break" style={{ fontSize: '13px' }}>
                          {r?.f}
                        </span>
                        <span className="fs-14 muted">{r?.ip}</span>
                        {r?.partsText ? (
                          <span
                            className="inline-row middle accent w-600"
                            style={{ minHeight: '22px', marginLeft: '8px', padding: '0 8px', borderRadius: '6px', background: '#e3e9ff', fontSize: '13px' }}
                          >
                            {r?.partsText}
                          </span>
                        ) : null}
                        {r?.hit ? (
                          <span className="block muted break" style={{ fontSize: '13px' }}>
                            {r?.hit}
                          </span>
                        ) : null}
                      </button>
                    </th>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '14px', background: r?.bg }}>{r?.env}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '14px', background: r?.bg }}>{r?.catText}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '14px', background: r?.bg }}>{r?.accText}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {v.noRows ? <p className="m-0 muted">Nothing matches this search. Remove a category or change the words.</p> : null}
        </section>
        {v.hasCur ? (
          <aside aria-label="Server details" className="min-0 border-box col gap-28" style={{ flex: '1 1 400px', background: '#f7f9fe', borderLeft: '1px solid #dce1ee', padding: '36px 28px' }}>
            {v.viewing ? (
              <>
                <div className="col gap-6">
                  {v.partOf ? (
                    <button
                      type="button"
                      onClick={v.partOf?.open}
                      className="inline-row middle gap-6 accent w-600 left break"
                      style={{ alignSelf: 'flex-start', minHeight: '36px', padding: '0', border: '0', background: 'transparent' }}
                    >
                      <Icon name="arrow-left" size={18} />
                      {'Part of '}
                      {v.partOf?.f}
                    </button>
                  ) : null}
                  <h2 className="m-0 break" style={{ fontSize: '24px', lineHeight: '1.2', letterSpacing: '-0.02em' }}>
                    {v.cur?.f}
                  </h2>
                  <p className="m-0 muted" style={{ marginTop: '0' }}>
                    {v.cur?.ip}
                    {', '}
                    {v.cur?.env}
                  </p>
                  {v.kindLine ? <p className="m-0 muted">{v.kindLine}</p> : null}
                </div>
                {v.isCl ? (
                  <div className="col gap-8">
                    <h3 className="m-0 w-650" style={{ fontSize: '16px' }}>
                      Its page
                    </h3>
                    <div role="group" aria-label={`The page of ${v.cur?.f ?? ''}`} className="row wrap gap-6">
                      {v.clTabs?.map((ct, i) => (
                        <button
                          key={i}
                          type="button"
                          onClick={ct?.open}
                          aria-haspopup="dialog"
                          className="accent w-600"
                          style={{ minHeight: '40px', padding: '0 12px', border: '1px solid #2346e8', borderRadius: '10px', background: '#ffffff' }}
                        >
                          {ct?.name}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : null}
                {v.isAdmin ? (
                  <div className="row wrap gap-8">
                    <button type="button" onClick={v.startEdit} className="btn" style={{ textDecoration: 'none' }}>
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={v.del}
                      className="inline-row middle centered gap-8 w-600 border-box bad-user"
                      style={{
                        minHeight: '46px',
                        padding: '0 20px',
                        borderRadius: '12px',
                        textDecoration: 'none',
                        border: '1px solid #e6bdb9',
                        background: '#ffffff',
                      }}
                    >
                      {v.delLabel}
                    </button>
                  </div>
                ) : null}
                {v.hasWays ? (
                  <div className="col gap-8">
                    <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                      How to access it
                    </h3>
                    <div role="list" aria-label="How to access it" className="row wrap gap-8">
                      {v.ways?.map((w, i) => (
                        <div
                          key={i}
                          role="listitem"
                          className="inline-row"
                          style={{ alignItems: 'stretch', border: '1px solid #dce1ee', borderRadius: '12px', background: '#ffffff', overflow: 'hidden' }}
                        >
                          <a
                            href={w?.href}
                            onClick={w?.go as any}
                            target={w?.target}
                            rel="noopener noreferrer"
                            aria-label={w?.al}
                            className="inline-row middle gap-8 ink"
                            style={{ minHeight: '44px', padding: '4px 14px', textDecoration: 'none' }}
                          >
                            <svg
                              aria-hidden="true"
                              width="18"
                              height="18"
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="#2346e8"
                              strokeWidth="1.8"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              className="fixed-size"
                            >
                              <path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
                            </svg>
                            <span className="col" style={{ lineHeight: '1.25' }}>
                              <span className="w-600">{w?.name}</span>
                              <span className="muted mono break" style={{ fontSize: '13px' }}>
                                {w?.sub}
                              </span>
                            </span>
                          </a>
                          {w?.cmd ? (
                            <button
                              type="button"
                              onClick={w?.copy}
                              aria-label={w?.cl}
                              className="ink w-600 fs-14"
                              style={{ border: '0', borderLeft: '1px solid #dce1ee', background: '#eef1f8', padding: '0 12px' }}
                            >
                              Copy
                            </button>
                          ) : null}
                          {w?.sign ? (
                            <>
                              {w?.many ? (
                                <select
                                  value={w?.acc}
                                  onChange={w?.onAcc}
                                  aria-label={w?.selAl}
                                  className="ink same-font fs-14"
                                  style={{ border: '0', borderLeft: '1px solid #dce1ee', background: '#ffffff', padding: '0 8px', maxWidth: '180px' }}
                                >
                                  {w?.accs?.map((o, i) => (
                                    <option key={i} value={o?.v}>
                                      {o?.t}
                                    </option>
                                  ))}
                                </select>
                              ) : null}
                              <button
                                type="button"
                                onClick={w?.copyUser}
                                aria-label={w?.cuAl}
                                title={w?.cuAl}
                                className="ink w-600 fs-14"
                                style={{ border: '0', borderLeft: '1px solid #dce1ee', background: '#eef1f8', padding: '0 12px' }}
                              >
                                User name
                              </button>
                              <button
                                type="button"
                                onClick={w?.copyPw}
                                aria-label={w?.cpAl}
                                title={w?.cpAl}
                                className="ink w-600 fs-14"
                                style={{ border: '0', borderLeft: '1px solid #dce1ee', background: '#eef1f8', padding: '0 12px' }}
                              >
                                Password
                              </button>
                            </>
                          ) : null}
                        </div>
                      ))}
                    </div>
                  </div>
                ) : null}
                {v.hasParts ? (
                  <div className="col gap-10">
                    <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                      {v.partsTitle}
                    </h3>
                    <p className="m-0 muted fs-14">{v.partsHelp}</p>
                    <ul aria-label={v.partsTitle} className="m-0 col gap-6" style={{ listStyle: 'none', padding: '0' }}>
                      {v.parts?.map((pt, i) => (
                        <li key={i}>
                          <button
                            type="button"
                            onClick={pt?.open}
                            className="row middle gap-12 border-box ink left"
                            style={{
                              width: '100%',
                              minHeight: '52px',
                              padding: '8px 12px',
                              border: '1px solid #dce1ee',
                              borderRadius: '12px',
                              background: '#ffffff',
                            }}
                          >
                            <span className="grow min-0">
                              <span className="block mono break" style={{ fontSize: '13px' }}>
                                {pt?.f}
                              </span>
                              <span className="block fs-14 muted">{pt?.sub}</span>
                            </span>
                            <svg
                              aria-hidden="true"
                              width="18"
                              height="18"
                              viewBox="0 0 24 24"
                              fill="none"
                              stroke="currentColor"
                              strokeWidth="1.8"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                              className="fixed-size muted"
                            >
                              <path d="M9 6l6 6-6 6" />
                            </svg>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </>
            ) : null}
            {v.editing ? (
              <div className="col gap-16">
                <h2 className="m-0" style={{ fontSize: '24px', lineHeight: '1.2', letterSpacing: '-0.02em' }}>
                  {v.formTitle}
                </h2>
                <div className="col gap-6">
                  <label htmlFor="nf" className="w-500">
                    Server name
                  </label>
                  <input id="nf" type="text" value={v.cur?.f} onChange={v.onF} className="field fs-14 mono" />
                </div>
                <div className="col gap-6">
                  <label htmlFor="nip" className="w-500">
                    IP addresses
                  </label>
                  {v.curIps}
                </div>
                <div className="col gap-6">
                  <label htmlFor="nenv" className="w-500">
                    Environment
                  </label>
                  <select id="nenv" value={v.cur?.env} onChange={v.onEnv} className="field">
                    {v.envNames?.map((o, i) => (
                      <option key={i}>{o}</option>
                    ))}
                  </select>
                </div>
              </div>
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
                {v.catChips?.map((k: any, i: any) => (
                  <Fragment key={i}>
                    {k?.can ? (
                      <button
                        type="button"
                        onClick={k?.remove}
                        aria-label={k?.label}
                        className="inline-row middle gap-8 border-box ink fs-15"
                        style={{ minHeight: '44px', padding: '0 12px', border: '0', borderRadius: '10px', background: '#e3e9ff' }}
                      >
                        {k?.name}
                        <Icon name="close" size={16} />
                      </button>
                    ) : null}
                    {k?.view ? (
                      <span className="inline-row middle gap-8 border-box ink fs-15" style={{ minHeight: '36px', padding: '0 12px', borderRadius: '10px', background: '#e3e9ff' }}>
                        {k?.name}
                      </span>
                    ) : null}
                  </Fragment>
                ))}
              </div>
              {v.cc?.open ? <> {v.cc?.menu} </> : null}
            </div>
            {v.access}
            {v.editing ? (
              <div className="col gap-10">
                <div className="row middle gap-12">
                  <h3 className="grow m-0 w-600" style={{ fontSize: '16px' }}>
                    Accounts that work here
                  </h3>
                  {v.isAdmin ? (
                    <button type="button" aria-label="Add an account to this server" aria-expanded={v.ca?.open} onClick={v.ca?.toggle} className="icon-btn">
                      <Icon name="plus" />
                    </button>
                  ) : null}
                </div>
                {v.ca?.open ? (
                  <div className="panel">
                    <label htmlFor="ca-q" className="w-500 fs-15">
                      Find an account
                    </label>
                    <input id="ca-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                    <div role="group" aria-label="Suggestions" className="col gap-2">
                      {v.ca?.opts?.map((o, i) => (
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
                      {v.ca?.none ? (
                        <p className="m-0 muted fs-15">
                          {'Nothing matches. '}
                          {v.ca?.hint}
                        </p>
                      ) : null}
                      {v.ca?.canCreate ? (
                        <button
                          type="button"
                          onClick={v.ca?.create}
                          className="accent w-600 left break"
                          style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                        >
                          {v.ca?.createLabel}
                        </button>
                      ) : null}
                    </div>
                  </div>
                ) : null}
                {v.linked?.map((a, i) => (
                  <div key={i} className="row middle gap-12">
                    <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#e3e9ff' }}>
                      <Icon name="key" />
                    </span>
                    <a onClick={a?.open} href="#Main" className="w-600" style={{ padding: '10px 0' }}>
                      {a?.name}
                    </a>
                    {a?.restricted ? (
                      <span className="fixed-size w-600 nowrap" style={{ background: '#ffd9a8', color: '#5a3300', fontSize: '13px', padding: '0 8px', borderRadius: '6px' }}>
                        Admins only
                      </span>
                    ) : null}
                    <span className="grow" />
                    {a?.canUnlink ? (
                      <button
                        type="button"
                        onClick={a?.unlink}
                        aria-label={a?.ul}
                        title={a?.ul}
                        className="fixed-size inline-row middle centered bad-user"
                        style={{ width: '36px', height: '36px', padding: '0', border: '1px solid #dce1ee', borderRadius: '10px', background: '#ffffff' }}
                      >
                        <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                          <path d="M6 6l12 12M18 6L6 18" />
                        </svg>
                      </button>
                    ) : null}
                  </div>
                ))}
                {v.noAcc ? <p className="m-0 muted">No account yet.</p> : null}
              </div>
            ) : null}
            {v.editing ? (
              <div className="row wrap gap-8">
                <button type="button" onClick={v.saveNew} disabled={v.cantSave} className="btn main" style={{ textDecoration: 'none' }}>
                  Save server
                </button>
                <button type="button" onClick={v.cancelNew} className="btn" style={{ textDecoration: 'none' }}>
                  Cancel
                </button>
              </div>
            ) : null}
          </aside>
        ) : null}
      </div>
    </Shell>
  );
}
