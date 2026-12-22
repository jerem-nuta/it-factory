import { accName } from '../core/accounts';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { Fragment } from 'react';
import { act } from '../core/api';
import { Base } from '../core/page';
import { CFG, OTHER, S, mainIn, mainsIn, nOf, readOnly, roToast, tagsOf, uniq } from '../core/state';
import { viewName } from '../core/tags';
import { ICONS, icon } from '../map';
import { VIEWS, viewOf } from '../twoviews';
import type { NameKind } from '../core/state';
import type { MouseEvent } from 'react';

export interface NameListState {
  d: null | { kind: string; orig: string; name: string; main: string; mainName: string; icon: string } | { kind: string; orig: string; name: string };
  del: boolean;
  busy: boolean;
  pop: any;
}

export const ICON_NAMES = {
  net: 'Network',
  shield: 'Shield',
  bolt: 'Power',
  cube: 'Cube',
  hub: 'Hub',
  globe: 'Globe',
  group: 'People',
  db: 'Database',
  disk: 'Disk',
  server: 'Server',
  layers: 'Layers',
  app: 'Window',
  box: 'Box',
  ndb: 'NDB',
  cvm: 'CVM',
  vm: 'VM',
  wheel: 'Wheel',
};

// ---------- shell
// ---------- Administration, Categories and Administration, Component types: one page for both lists
// The whole list behind "and 6 more", as a table to sort and filter: servers, accounts or components
export const POP_COLS: any = {
  server: [
    ['f', 'Server'],
    ['ip', 'IP address'],
    ['env', 'Environment'],
    ['cats', 'Categories'],
  ],
  account: [
    ['name', 'Account'],
    ['desc', 'Description'],
    ['srv', 'Servers'],
    ['cats', 'Categories'],
  ],
  component: [
    ['name', 'Component'],
    ['ips', 'Addresses'],
    ['env', 'Environment'],
    ['part', 'Part of'],
  ],
};

export function popRows(kind: string, n: any, cfg: NameKind) {
  const elName = (id: string) => S.elements.find((x) => x.id === id)?.name || '';
  if (kind === 'server') return S.servers.filter((x) => x.cats.includes(n)).map((x) => ({ f: x.f, ip: x.ip, env: x.env, cats: x.cats.join(', ') }));
  if (kind === 'account')
    return S.accounts
      .filter((a) => a.cats.includes(n))
      .map((a) => ({
        name: accName(a),
        desc: a.desc || '',
        srv: a.srv
          .map((id) => S.servers.find((v) => v.id === id)?.f)
          .filter(Boolean)
          .join(', '),
        cats: a.cats.join(', '),
      }));
  return S.elements.filter((c) => (cfg.icons ? c.kind === n : tagsOf(c).includes(n))).map((c) => ({ name: c.name, ips: c.ips.concat(c.fqdns).join(', '), env: c.env || '', part: elName(c.part) }));
}

export const few = (names: string[]) => (!names.length ? 'None' : names.length <= 4 ? names.join(', ') : names.slice(0, 4).join(', ') + ' and ' + (names.length - 4) + ' more');

export const USUAL_CATS = ['Directory', 'DNS', 'Network', 'Databases', 'Storage', 'Backup', 'Web apps', 'Virtualization', 'Monitoring', 'Remote access'];

export class NameList extends Base<NameListState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return this.props.page === 'Types' ? TypesView(v) : CategoriesView(v);
  }
  state: NameListState = { d: null, del: false, busy: false, pop: null };
  renderVals() {
    const cfg = this.props.page === 'Types' ? CFG.type : CFG.cat,
      L = cfg.L(),
      N = cfg.noun,
      Ns = cfg.nouns,
      mainWord = cfg.icons ? 'main type' : 'main category',
      base = `/api/names/${cfg.key}`;
    const s = this.state,
      d: any = s.d,
      names = cfg.all(),
      same = (a: string, b: any) => a.toLowerCase() === b.toLowerCase(),
      isCat = !!d && d.kind === 'cat',
      isMain = !!d && d.kind === 'main',
      own = L.mains || [];
    const mo = (x: string) => mainIn(cfg, x),
      mainsAll = uniq(own.concat(mainsIn(cfg, names))),
      withOther = mainsAll.filter((m) => m !== OTHER).concat(names.some((c) => mo(c) === OTHER) ? [OTHER] : []),
      inMain = (m: string) => names.filter((c) => mo(c) === m);
    const useOf = (n: any) => cfg.usedBy(n).filter((u) => u[2].length),
      useText = (n: any) =>
        useOf(n)
          .map((u) => nOf(u[2].length, u[0], u[1]))
          .join(', ')
          .replace(/, ([^,]*)$/, ' and $1');
    const nm = d ? d.name.trim() : '',
      isNew = !!d && !d.orig,
      pool = isCat ? names : mainsAll.concat(OTHER),
      other = d && nm ? pool.find((c) => same(c, nm) && c !== d.orig) : null;
    const used = isCat ? !isNew && useOf(d.orig).length > 0 : isMain && !isNew && inMain(d.orig).length > 0,
      uses = isCat && d.orig ? useText(d.orig) : isMain && d.orig ? nOf(inMain(d.orig).length, N, Ns) : '';
    const join = !isNew && other && !same(other, d!.orig),
      taken = isNew && other ? other + ' already exists.' : '';
    const newMain = isCat && d.main === '__new',
      mn = d && d.mainName ? d.mainName.trim() : '';
    const save = async () => {
      if (!nm || taken || (newMain && !mn) || s.busy) return;
      if (readOnly()) return roToast();
      this.setState({ busy: true });
      const r = isCat
        ? await act(
            'PUT',
            base + '/items',
            { orig: d.orig, name: nm, main: newMain ? mn : d.main, icon: d.icon || '', ...(cfg.icons ? { view: d.view || 'management' } : {}) },
            isNew ? cfg.Noun + ' ' + nm + ' added' : join ? d.orig + ' joined into ' + other : d.orig !== nm ? d.orig + ' is now ' + nm + (used ? ', on ' + uses : '') : cfg.Noun + ' saved',
          )
        : await act('PUT', base + '/mains', { orig: d!.orig, name: nm }, isNew ? 'Main ' + N + ' ' + nm + ' added' : join ? d!.orig + ' joined into ' + other : 'Saved');
      this.setState((r ? { d: null, busy: false } : { busy: false }) as any);
    };
    const openCat = (c: string) => this.setState({ d: { kind: 'cat', orig: c, name: c, main: mo(c), mainName: '', icon: L.icons?.[c] || '', view: viewOf(S.tree, c) } as any, del: false });
    const P = s.pop,
      close = () => {
        const back = P && document.getElementById(P.from);
        this.setState({ pop: null });
        if (back) setTimeout(() => back.focus());
      };
    const cell = (c: string, x: [one: string, many: string, names: string[]], j: number) => {
      const kind = x[0],
        id = 'more-' + j + '-' + c.replace(/[^A-Za-z0-9]+/g, '-');
      return {
        text: few(x[2]),
        more: x[2].length > 4,
        id,
        al: 'See all ' + nOf(x[2].length, x[0], x[1]) + ' in ' + c,
        open: () => {
          this.setState({ pop: { n: c, kind, many: x[1], q: '', k: POP_COLS[kind][0][0], asc: true, from: id } });
          setTimeout(() => {
            const f = document.getElementById('pop-q');
            if (f) f.focus();
          });
        },
      };
    };
    const pop = (() => {
      if (!P) return { on: false };
      const cols = POP_COLS[P.kind],
        all = popRows(P.kind, P.n, cfg),
        q = P.q.trim().toLowerCase(),
        cmp = (
          a: { f?: string; ip?: string; env?: string; cats?: string; name?: string; desc?: string; srv?: string; ips?: string; part?: string },
          b: { f?: string; ip?: string; env?: string; cats?: string; name?: string; desc?: string; srv?: string; ips?: string; part?: string },
        ) => String((a as any)[P.k]).localeCompare(String((b as any)[P.k]), undefined, { numeric: true, sensitivity: 'base' });
      const rows = all
        .filter(
          (r) =>
            !q ||
            cols.some(([k]: any) =>
              String((r as any)[k])
                .toLowerCase()
                .includes(q),
            ),
        )
        .sort((a, b) => (P.asc ? cmp(a, b) : cmp(b, a)));
      return {
        on: true,
        title: P.n + ': ' + nOf(all.length, P.many.replace(/s$/, ''), P.many),
        q: P.q,
        onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ pop: { ...P, q: e.target.value.slice(0, 80) } }),
        shown: q ? rows.length + ' of ' + all.length + ' shown' : 'Click a column title to sort by it.',
        none: !rows.length,
        heads: cols.map(([k, label]: any) => ({
          label,
          sort: P.k === k ? (P.asc ? 'ascending' : 'descending') : 'none',
          mark: P.k === k ? (P.asc ? ' ▲' : ' ▼') : '',
          al: 'Sort by ' + label.toLowerCase(),
          pick: () => this.setState({ pop: { ...P, k, asc: P.k === k ? !P.asc : true } }),
        })),
        rows: rows.map((r: any) => ({ first: r[cols[0][0]], rest: cols.slice(1).map(([k]: any) => r[k] || '—') })),
        close,
        key: (e: React.KeyboardEvent<HTMLDivElement>) => {
          if (e.key === 'Escape') close();
        },
        back: (e: React.MouseEvent<HTMLDivElement, MouseEvent>) => {
          if (e.target === e.currentTarget) close();
        },
      };
    })();
    return {
      pop,
      listing: !d,
      editing: !!d,
      isCat,
      icons: !!cfg.icons,
      isIcon: isCat && !!cfg.icons,
      heads: cfg.icons ? ['View in Components', 'Used by'] : ['Servers', 'Accounts', 'Components'],
      span: cfg.icons ? 4 : 5,
      firstHead: cfg.Noun,
      addLabel: 'Add a ' + N,
      addMainLabel: 'Add a ' + mainWord,
      title: !d ? cfg.page : isCat ? (isNew ? 'New ' + N : 'Edit ' + d.orig) : isNew ? 'New ' + mainWord : 'Edit ' + mainWord + ' ' + d.orig,
      subtitle: d
        ? ''
        : cfg.icons
          ? 'Types describe the components of the dependency map and choose their icon and their view, Management or Application. Each one sits under a main type, so the menus stay short. Rename one here, and every component that has it follows.'
          : 'Categories sort the servers in Environments, the accounts in the Vault and the components. IT Factory gives Nutanix, AHV, ESXi, Hyper-V and VMware by itself. Each one sits under a main category, so the menus stay short. Rename one here, and everything that has it follows.',
      has: names.length + mainsAll.length > 0,
      none: !names.length && !mainsAll.length,
      usual: USUAL_CATS.join(', '),
      canUsual: !cfg.icons,
      addUsual: () => act('POST', '/api/names/cat/usual', {}, 'The usual categories are added'),
      add: () => this.setState({ d: { kind: 'cat', orig: '', name: '', main: own[0] || OTHER, mainName: '', icon: '' }, del: false }),
      addMain: () => this.setState({ d: { kind: 'main', orig: '', name: '' }, del: false }),
      groups: withOther.map((m) => {
        const list = inMain(m);
        return {
          name: m,
          count: list.length ? nOf(list.length, N, Ns) : 'Empty',
          canEdit: m !== OTHER,
          el: 'Rename the ' + mainWord + ' ' + m,
          edit: () => this.setState({ d: { kind: 'main', orig: m, name: m }, del: false }),
          rows: list.map((c) => {
            const u = cfg.usedBy(c);
            return {
              name: c,
              ic: cfg.icons ? icon(c, 20) : null,
              unused: u.every((x) => !x[2].length),
              cols: (cfg.icons ? [{ text: viewName(viewOf(S.tree, c)) }] : []).concat(u.map((x, j) => cell(c, x, j))),
              el: 'Edit ' + c,
              edit: () => openCat(c),
            };
          }),
        };
      }),
      nameLabel: isMain ? 'Name of the ' + mainWord : 'Name',
      nameHelp: isMain
        ? (cfg.icons ? 'Such as Network, Compute or Storage.' : 'Such as Infrastructure, Data or Applications.') + ' At most 40 characters.'
        : (cfg.icons ? 'Such as Load balancer, NAS or Hypervisor.' : 'Such as Hypervisor, Backup or Monitoring.') + ' At most 40 characters.',
      mainLabel: cfg.icons ? 'Main type' : 'Main category',
      mainHelp: 'The menus show the ' + mainWord + 's first, then the ' + Ns + ' under the one you point at.',
      newMainLabel: 'Name of the new ' + mainWord,
      name: d ? d.name : '',
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ d: { ...d, name: e.target.value.slice(0, 40) } as any, del: false }),
      key: (e: React.KeyboardEvent<HTMLInputElement>) => {
        if (e.key === 'Enter') save();
      },
      main: isCat ? d.main : '',
      onMain: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ d: { ...d, main: e.target.value } as any }),
      mainOpts: uniq(own.concat(OTHER))
        .map((m) => ({ v: m, t: m }))
        .concat({ v: '__new', t: 'New ' + mainWord + '…' }),
      newMain,
      mainName: (d && d.mainName) || '',
      onMainName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ d: { ...d, mainName: e.target.value.slice(0, 40) } as any }),
      iconVal: isCat ? d.icon || '' : '',
      onIcon: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ d: { ...d, icon: e.target.value } as any }),
      iconOpts: [{ v: '', t: 'Guess from the name' }].concat(ICONS.map((k) => ({ v: k, t: (ICON_NAMES as any)[k] || k }))),
      iconNow: isCat && cfg.icons ? icon(nm || 'box', 28, d.icon || undefined) : null,
      // 2.5e: the view of Components where its components are
      viewVal: isCat ? d.view || 'management' : 'management',
      onView: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ d: { ...d, view: e.target.value as any } }),
      viewOpts: VIEWS.map(([v, name, what]) => ({ v, t: name + ': ' + what[0].toLowerCase() + what.slice(1) })),
      taken,
      joins: join ? other + ' already exists. Saving joins the two: ' + (used ? 'the ' + uses + ' of ' + d!.orig + ' go into ' + other + ', and ' : '') + d!.orig + ' disappears.' : '',
      renames: !isNew && !join && used && nm && nm !== d!.orig ? (isCat ? 'Saving renames it on its ' + uses + '.' : 'Its ' + uses + ' stay in it.') : '',
      usedBy:
        isCat && used
          ? useOf(d.orig)
              .map((u) => u[1][0].toUpperCase() + u[1].slice(1) + ': ' + few(u[2]))
              .join('. ')
          : isMain && used
            ? cfg.Nouns + ': ' + few(inMain(d.orig))
            : '',
      saveLabel: isNew ? (isCat ? 'Add ' + N : 'Add ' + mainWord) : join ? 'Join into ' + other : isCat ? 'Save ' + N : 'Save ' + mainWord,
      cantSave: !nm || !!taken || (newMain && !mn) || s.busy,
      save,
      cancel: () => this.setState({ d: null }),
      // 2.0d: a category in use can be deleted too: it is taken off its servers, accounts and components, which stay. A type in use cannot.
      canDel: !!d && !isNew && (!used || (isCat && !cfg.icons)),
      delLabel: s.del ? (used ? 'Click again: take it off its ' + uses + ' and delete it' : 'Click again to delete') : 'Delete ' + (isCat ? N : mainWord),
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        const everywhere = isCat && used ? '?everywhere=true' : '';
        const r = await act('DELETE', base + (isCat ? '/items/' : '/mains/') + encodeURIComponent(d!.orig) + everywhere, null, d!.orig + ' deleted' + (everywhere ? ', taken off its ' + uses : ''));
        if (r) this.setState({ d: null, del: false });
      },
      cantDel:
        d && !isNew && used
          ? isCat && !cfg.icons
            ? 'Deleting it takes it off its ' + uses + ': they stay, without this ' + N + '. Or join it into another ' + N + ' by giving it that name.'
            : isCat
              ? 'To delete it, remove it from its ' + uses + ' first, or join it into another ' + N + ' by giving it that name.'
              : 'To delete it, move its ' + Ns + ' to another ' + mainWord + ' first, or join it into another one by giving it that name.'
          : '',
    };
  }
}

// ---------- what Categories shows
type Vals = Shown<ReturnType<NameList['vals']>>;
function CategoriesView(v: Vals) {
  return (
    <Shell area="admin" page="Categories" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
          {v.listing ? (
            <div className="row wrap gap-8">
              <button type="button" onClick={v.addMain} className="btn" style={{ textDecoration: 'none' }}>
                {v.addMainLabel}
              </button>
              <button type="button" onClick={v.add} className="btn dark" style={{ textDecoration: 'none' }}>
                <Icon name="plus" />
                {v.addLabel}
              </button>
            </div>
          ) : null}
        </div>
        {v.listing ? (
          <>
            {v.has ? (
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '720px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th" style={{ width: '28%' }}>
                        {v.firstHead}
                      </th>
                      {v.heads?.map((hd, i) => (
                        <th key={i} scope="col" className="th">
                          {hd}
                        </th>
                      ))}
                      <th scope="col" className="th" style={{ width: '12%' }}>
                        <br />
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.groups?.map((g, i) => (
                      <Fragment key={i}>
                        <tr>
                          <th colSpan={v.span} scope="colgroup" className="left" style={{ padding: '20px 12px 8px', borderBottom: '1px solid #ecd9d7' }}>
                            <div className="row wrap middle" style={{ gap: '8px 12px' }}>
                              <span className="w-700 break" style={{ fontSize: '18px' }}>
                                {g?.name}
                              </span>
                              <span className="fs-14 w-400 muted">{g?.count}</span>
                              <span className="grow" />
                              {g?.canEdit ? (
                                <button
                                  type="button"
                                  onClick={g?.edit}
                                  aria-label={g?.el}
                                  className="inline-row middle centered gap-8 w-600 border-box ink"
                                  style={{
                                    padding: '0 20px',
                                    borderRadius: '12px',
                                    textDecoration: 'none',
                                    minHeight: '40px',
                                    border: '1px solid #ecd9d7',
                                    background: '#ffffff',
                                  }}
                                >
                                  Rename
                                </button>
                              ) : null}
                            </div>
                          </th>
                        </tr>
                        {g?.rows?.map((r, i) => (
                          <tr key={i}>
                            <th scope="row" className="w-600 break" style={{ padding: '12px 12px 12px 28px', borderBottom: '1px solid #ecd9d7' }}>
                              <span className="row middle gap-10">
                                {v.icons ? <span className="accent row">{r?.ic}</span> : null}
                                <span>
                                  {r?.name}
                                  {r?.unused ? <span className="block fs-14 w-400 muted">Not used yet</span> : null}
                                </span>
                              </span>
                            </th>
                            {r?.cols?.map((cv: any, i) => (
                              <td key={i} className="td break">
                                {cv?.text}
                                {cv?.more ? (
                                  <button
                                    type="button"
                                    id={cv?.id}
                                    onClick={cv?.open}
                                    aria-label={cv?.al}
                                    title={cv?.al}
                                    className="inline-row middle centered ink w-600"
                                    style={{
                                      width: '32px',
                                      height: '32px',
                                      marginLeft: '8px',
                                      verticalAlign: 'middle',
                                      padding: '0',
                                      borderRadius: '10px',
                                      border: '1px solid #ecd9d7',
                                      background: '#ffffff',
                                      fontSize: '20px',
                                      lineHeight: '1',
                                    }}
                                  >
                                    +
                                  </button>
                                ) : null}
                              </td>
                            ))}
                            <td className="td">
                              <button type="button" onClick={r?.edit} aria-label={r?.el} className="btn" style={{ textDecoration: 'none' }}>
                                Edit
                              </button>
                            </td>
                          </tr>
                        ))}
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            {v.none ? (
              <div className="col top gap-12">
                <p className="m-0 muted">
                  Nothing yet.
                  {v.canUsual ? (
                    <>
                      {' Add your own, or start with the usual ones: '}
                      {v.usual}.
                    </>
                  ) : null}
                </p>
                {v.canUsual ? (
                  <button type="button" onClick={v.addUsual} className="btn" style={{ textDecoration: 'none' }}>
                    Add the usual ones
                  </button>
                ) : null}
              </div>
            ) : null}
          </>
        ) : null}
        {v.editing ? (
          <div className="col gap-24" style={{ maxWidth: '620px' }}>
            <div className="col gap-6">
              <label htmlFor="cat-n" className="w-500">
                {v.nameLabel}
              </label>
              <input id="cat-n" type="text" autoComplete="off" value={v.name} onChange={v.onName} onKeyDown={v.key} aria-describedby="cat-h" className="field" />
              <span id="cat-h" className="fs-14 muted">
                {v.nameHelp}
              </span>
            </div>
            {v.taken ? (
              <p role="alert" className="m-0 bad fs-15">
                {v.taken}
              </p>
            ) : null}
            {v.isCat ? (
              <>
                <div className="col gap-6">
                  <label htmlFor="cat-m" className="w-500">
                    {v.mainLabel}
                  </label>
                  <select id="cat-m" value={v.main} onChange={v.onMain} aria-describedby="cat-mh" className="field">
                    {v.mainOpts?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                  <span id="cat-mh" className="fs-14 muted">
                    {v.mainHelp}
                  </span>
                </div>
                {v.newMain ? (
                  <div className="col gap-6">
                    <label htmlFor="cat-mn" className="w-500">
                      {v.newMainLabel}
                    </label>
                    <input id="cat-mn" type="text" autoComplete="off" value={v.mainName} onChange={v.onMainName} className="field" />
                  </div>
                ) : null}
              </>
            ) : null}
            {v.isIcon ? (
              <div className="col gap-6">
                <label htmlFor="cat-i" className="w-500">
                  Icon on the map
                </label>
                <div className="row middle gap-12">
                  <span className="fixed-size inline-row middle centered accent" style={{ width: '46px', height: '46px', borderRadius: '12px', background: '#fde8e6' }}>
                    {v.iconNow}
                  </span>
                  <select id="cat-i" value={v.iconVal} onChange={v.onIcon} className="field">
                    {v.iconOpts?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            ) : null}
            {v.joins ? (
              <p role="status" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                {v.joins}
              </p>
            ) : null}
            {v.renames ? <p className="m-0 muted fs-15">{v.renames}</p> : null}
            {v.usedBy ? (
              <div className="col gap-6">
                <span className="w-500">Used by</span>
                <p className="m-0 fs-15 break">{v.usedBy}</p>
              </div>
            ) : null}
            <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #ecd9d7', paddingTop: '24px' }}>
              <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
                {v.saveLabel}
              </button>
              <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
                Cancel
              </button>
              <span className="grow" />
              {v.canDel ? (
                <button type="button" onClick={v.del} className="btn danger" style={{ textDecoration: 'none' }}>
                  {v.delLabel}
                </button>
              ) : null}
            </div>
            {v.cantDel ? <p className="m-0 muted fs-15">{v.cantDel}</p> : null}
          </div>
        ) : null}
      </div>
      {v.pop?.on ? (
        <div
          onClick={v.pop?.back as any}
          onKeyDown={v.pop?.key}
          className="row middle centered"
          style={{ position: 'fixed', inset: '0', zIndex: '50', padding: '24px', background: 'rgba(42,18,16,0.35)' }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="pop-t"
            className="col gap-14 border-box"
            style={{
              width: 'min(1100px, 100%)',
              maxHeight: 'calc(100vh - 48px)',
              padding: '22px',
              borderRadius: '18px',
              background: '#ffffff',
              boxShadow: '0 18px 48px rgba(42,18,16,0.28)',
            }}
          >
            <div className="row middle between gap-12">
              <h2 id="pop-t" className="m-0 w-650" style={{ fontSize: '20px' }}>
                {v.pop?.title}
              </h2>
              <button
                type="button"
                onClick={v.pop?.close}
                className="inline-row middle centered border-box w-600 ink"
                style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
              >
                Close
              </button>
            </div>
            <div className="row wrap middle gap-12">
              <label htmlFor="pop-q" className="w-500">
                Filter
              </label>
              <input
                id="pop-q"
                type="search"
                value={v.pop?.q}
                onChange={v.pop?.onQ}
                placeholder="A name, an address, an environment"
                className="border-box same-font ink"
                style={{ flex: '0 1 360px', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #8a7370', borderRadius: '12px' }}
              />
              <span role="status" className="fs-14 muted">
                {v.pop?.shown}
              </span>
            </div>
            <div style={{ overflow: 'auto', border: '1px solid #ecd9d7', borderRadius: '12px' }}>
              <table className="t left" style={{ width: '100%', minWidth: '860px', borderCollapse: 'collapse' }}>
                <thead>
                  <tr>
                    {v.pop?.heads?.map((hd: any, i: number) => (
                      <th key={i} scope="col" aria-sort={hd?.sort} className="th" style={{ position: 'sticky', top: '0', background: '#ffffff' }}>
                        <button type="button" onClick={hd?.pick} aria-label={hd?.al} className="w-600 ink" style={{ padding: '6px 0', border: '0', background: 'transparent' }}>
                          {hd?.label}
                          {hd?.mark}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {v.pop?.rows?.map((pr, i) => (
                    <tr key={i}>
                      <th scope="row" className="w-600 fs-15 break" style={{ padding: '10px 12px', borderBottom: '1px solid #ecd9d7' }}>
                        {pr?.first}
                      </th>
                      {pr?.rest?.map((pc: any, i: number) => (
                        <td key={i} className="fs-15 break" style={{ padding: '10px 12px', borderBottom: '1px solid #ecd9d7' }}>
                          {pc}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {v.pop?.none ? <p className="m-0 muted">Nothing matches this filter.</p> : null}
          </div>
        </div>
      ) : null}
    </Shell>
  );
}

// ---------- what Types shows
function TypesView(v: Vals) {
  return (
    <Shell area="admin" page="Types" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
          {v.listing ? (
            <div className="row wrap gap-8">
              <button type="button" onClick={v.addMain} className="btn" style={{ textDecoration: 'none' }}>
                {v.addMainLabel}
              </button>
              <button type="button" onClick={v.add} className="btn dark" style={{ textDecoration: 'none' }}>
                <Icon name="plus" />
                {v.addLabel}
              </button>
            </div>
          ) : null}
        </div>
        {v.listing ? (
          <>
            {v.has ? (
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '720px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th" style={{ width: '28%' }}>
                        {v.firstHead}
                      </th>
                      {v.heads?.map((hd, i) => (
                        <th key={i} scope="col" className="th">
                          {hd}
                        </th>
                      ))}
                      <th scope="col" className="th" style={{ width: '12%' }}>
                        <br />
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.groups?.map((g, i) => (
                      <Fragment key={i}>
                        <tr>
                          <th colSpan={'4' as any} scope="colgroup" className="left" style={{ padding: '20px 12px 8px', borderBottom: '1px solid #ecd9d7' }}>
                            <div className="row wrap middle" style={{ gap: '8px 12px' }}>
                              <span className="w-700 break" style={{ fontSize: '18px' }}>
                                {g?.name}
                              </span>
                              <span className="fs-14 w-400 muted">{g?.count}</span>
                              <span className="grow" />
                              {g?.canEdit ? (
                                <button
                                  type="button"
                                  onClick={g?.edit}
                                  aria-label={g?.el}
                                  className="inline-row middle centered gap-8 w-600 border-box ink"
                                  style={{
                                    padding: '0 20px',
                                    borderRadius: '12px',
                                    textDecoration: 'none',
                                    minHeight: '40px',
                                    border: '1px solid #ecd9d7',
                                    background: '#ffffff',
                                  }}
                                >
                                  Rename
                                </button>
                              ) : null}
                            </div>
                          </th>
                        </tr>
                        {g?.rows?.map((r, i) => (
                          <tr key={i}>
                            <th scope="row" className="w-600 break" style={{ padding: '12px 12px 12px 28px', borderBottom: '1px solid #ecd9d7' }}>
                              <span className="row middle gap-10">
                                {v.icons ? <span className="accent row">{r?.ic}</span> : null}
                                <span>
                                  {r?.name}
                                  {r?.unused ? <span className="block fs-14 w-400 muted">Not used yet</span> : null}
                                </span>
                              </span>
                            </th>
                            {r?.cols?.map((cv: any, i) => (
                              <td key={i} className="td break">
                                {cv?.text}
                                {cv?.more ? (
                                  <button
                                    type="button"
                                    id={cv?.id}
                                    onClick={cv?.open}
                                    aria-label={cv?.al}
                                    title={cv?.al}
                                    className="inline-row middle centered ink w-600"
                                    style={{
                                      width: '32px',
                                      height: '32px',
                                      marginLeft: '8px',
                                      verticalAlign: 'middle',
                                      padding: '0',
                                      borderRadius: '10px',
                                      border: '1px solid #ecd9d7',
                                      background: '#ffffff',
                                      fontSize: '20px',
                                      lineHeight: '1',
                                    }}
                                  >
                                    +
                                  </button>
                                ) : null}
                              </td>
                            ))}
                            <td className="td">
                              <button type="button" onClick={r?.edit} aria-label={r?.el} className="btn" style={{ textDecoration: 'none' }}>
                                Edit
                              </button>
                            </td>
                          </tr>
                        ))}
                      </Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            {v.none ? (
              <div className="col top gap-12">
                <p className="m-0 muted">
                  Nothing yet.
                  {v.canUsual ? (
                    <>
                      {' Add your own, or start with the usual ones: '}
                      {v.usual}.
                    </>
                  ) : null}
                </p>
                {v.canUsual ? (
                  <button type="button" onClick={v.addUsual} className="btn" style={{ textDecoration: 'none' }}>
                    Add the usual ones
                  </button>
                ) : null}
              </div>
            ) : null}
          </>
        ) : null}
        {v.editing ? (
          <div className="col gap-24" style={{ maxWidth: '620px' }}>
            <div className="col gap-6">
              <label htmlFor="cat-n" className="w-500">
                {v.nameLabel}
              </label>
              <input id="cat-n" type="text" autoComplete="off" value={v.name} onChange={v.onName} onKeyDown={v.key} aria-describedby="cat-h" className="field" />
              <span id="cat-h" className="fs-14 muted">
                {v.nameHelp}
              </span>
            </div>
            {v.taken ? (
              <p role="alert" className="m-0 bad fs-15">
                {v.taken}
              </p>
            ) : null}
            {v.isCat ? (
              <>
                <div className="col gap-6">
                  <label htmlFor="cat-m" className="w-500">
                    {v.mainLabel}
                  </label>
                  <select id="cat-m" value={v.main} onChange={v.onMain} aria-describedby="cat-mh" className="field">
                    {v.mainOpts?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                  <span id="cat-mh" className="fs-14 muted">
                    {v.mainHelp}
                  </span>
                </div>
                {v.newMain ? (
                  <div className="col gap-6">
                    <label htmlFor="cat-mn" className="w-500">
                      {v.newMainLabel}
                    </label>
                    <input id="cat-mn" type="text" autoComplete="off" value={v.mainName} onChange={v.onMainName} className="field" />
                  </div>
                ) : null}
              </>
            ) : null}
            {v.isIcon ? (
              <div className="col gap-6">
                <label htmlFor="cat-i" className="w-500">
                  Icon on the map
                </label>
                <div className="row middle gap-12">
                  <span className="fixed-size inline-row middle centered accent" style={{ width: '46px', height: '46px', borderRadius: '12px', background: '#fde8e6' }}>
                    {v.iconNow}
                  </span>
                  <select id="cat-i" value={v.iconVal} onChange={v.onIcon} className="field">
                    {v.iconOpts?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            ) : null}
            {v.isIcon ? (
              <div className="col gap-6">
                <label htmlFor="cat-v" className="w-500">
                  View in Components
                </label>
                <select id="cat-v" value={v.viewVal} onChange={v.onView} aria-describedby="cat-vh" className="field">
                  {v.viewOpts?.map((o, i) => (
                    <option key={i} value={o?.v}>
                      {o?.t}
                    </option>
                  ))}
                </select>
                <span id="cat-vh" className="fs-14 muted">
                  Its components are in this view only, in Components and on the Dependency map.
                </span>
              </div>
            ) : null}
            {v.joins ? (
              <p role="status" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                {v.joins}
              </p>
            ) : null}
            {v.renames ? <p className="m-0 muted fs-15">{v.renames}</p> : null}
            {v.usedBy ? (
              <div className="col gap-6">
                <span className="w-500">Used by</span>
                <p className="m-0 fs-15 break">{v.usedBy}</p>
              </div>
            ) : null}
            <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #ecd9d7', paddingTop: '24px' }}>
              <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
                {v.saveLabel}
              </button>
              <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
                Cancel
              </button>
              <span className="grow" />
              {v.canDel ? (
                <button type="button" onClick={v.del} className="btn danger" style={{ textDecoration: 'none' }}>
                  {v.delLabel}
                </button>
              ) : null}
            </div>
            {v.cantDel ? <p className="m-0 muted fs-15">{v.cantDel}</p> : null}
          </div>
        ) : null}
      </div>
      {v.pop?.on ? (
        <div
          onClick={v.pop?.back as any}
          onKeyDown={v.pop?.key}
          className="row middle centered"
          style={{ position: 'fixed', inset: '0', zIndex: '50', padding: '24px', background: 'rgba(42,18,16,0.35)' }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="pop-t"
            className="col gap-14 border-box"
            style={{
              width: 'min(1100px, 100%)',
              maxHeight: 'calc(100vh - 48px)',
              padding: '22px',
              borderRadius: '18px',
              background: '#ffffff',
              boxShadow: '0 18px 48px rgba(42,18,16,0.28)',
            }}
          >
            <div className="row middle between gap-12">
              <h2 id="pop-t" className="m-0 w-650" style={{ fontSize: '20px' }}>
                {v.pop?.title}
              </h2>
              <button
                type="button"
                onClick={v.pop?.close}
                className="inline-row middle centered border-box w-600 ink"
                style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
              >
                Close
              </button>
            </div>
            <div className="row wrap middle gap-12">
              <label htmlFor="pop-q" className="w-500">
                Filter
              </label>
              <input
                id="pop-q"
                type="search"
                value={v.pop?.q}
                onChange={v.pop?.onQ}
                placeholder="A name, an address, an environment"
                className="border-box same-font ink"
                style={{ flex: '0 1 360px', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #8a7370', borderRadius: '12px' }}
              />
              <span role="status" className="fs-14 muted">
                {v.pop?.shown}
              </span>
            </div>
            <div style={{ overflow: 'auto', border: '1px solid #ecd9d7', borderRadius: '12px' }}>
              <table className="t left" style={{ width: '100%', minWidth: '860px', borderCollapse: 'collapse' }}>
                <thead>
                  <tr>
                    {v.pop?.heads?.map((hd: any, i: number) => (
                      <th key={i} scope="col" aria-sort={hd?.sort} className="th" style={{ position: 'sticky', top: '0', background: '#ffffff' }}>
                        <button type="button" onClick={hd?.pick} aria-label={hd?.al} className="w-600 ink" style={{ padding: '6px 0', border: '0', background: 'transparent' }}>
                          {hd?.label}
                          {hd?.mark}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {v.pop?.rows?.map((pr, i) => (
                    <tr key={i}>
                      <th scope="row" className="w-600 fs-15 break" style={{ padding: '10px 12px', borderBottom: '1px solid #ecd9d7' }}>
                        {pr?.first}
                      </th>
                      {pr?.rest?.map((pc: any, i: number) => (
                        <td key={i} className="fs-15 break" style={{ padding: '10px 12px', borderBottom: '1px solid #ecd9d7' }}>
                          {pc}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {v.pop?.none ? <p className="m-0 muted">Nothing matches this filter.</p> : null}
          </div>
        </div>
      ) : null}
    </Shell>
  );
}
