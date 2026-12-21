import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import React from 'react';
import { call } from '../core/api';
import { clusterDraftOf } from '../core/clusters';
import { FAB_MODES, byName, compText, isClusterRoot, isFabric, needText, openSpace, treeActs, treeFolders, viewText } from '../core/comps';
import { LOOK, keep, kept, lookAgain } from '../core/kept';
import { plainNum } from '../core/nets';
import { Base, RED_T } from '../core/page';
import { compHref, openComp } from '../core/router';
import { CFG, S, nOf, set, toast, uniq, verText, versOf } from '../core/state';
import { tagChips, viewName } from '../core/tags';
import { teamName } from '../core/teams';
import { NX_KINDS } from '../core/ways';
import { icon, linksOf, loopsOf } from '../map';
import { ReadAll } from '../readall';
import { TwoViews, VIEWS, viewOf } from '../twoviews';
import { capLines } from '../views22';
import { VER_PRODUCTS, verUsual } from './CompEdit';
import { verCmp } from './CompPage';
import type { Comp } from '../core/answers';
import type { ComponentsViewsEls, ComponentsViewsNs } from '../core/answers';
import type { ChangeEvent } from 'react';

export interface CompAdminState {
  q: string;
  view: string;
  prod: string;
  sort: string;
  parts: string;
  side: string;
  open: any;
  info: null | { els: Record<string, ComponentsViewsEls>; ns: ComponentsViewsNs[] };
  shown: any[];
  arrange: boolean;
  fabric: any;
}
export interface FabricEditState {
  busy?: boolean;
  err?: string;
  sure?: boolean;
  switches?: any;
  name?: string;
  mode?: string;
  desc?: string;
}
export interface FabricEditProps {
  draft: any;
  onDone: () => void;
}
export interface TreeEditState {
  folders: { types: string[]; id: string; name: string; parent: string }[];
  add: any;
  err: string;
  note: string;
  busy: boolean;
}
export interface TreeEditProps {
  onDone: () => void;
}

export const spaceText = (n: any) => [n.name, n.as, n.a, n.b, n.team].join(' ').toLowerCase();

export const ARRANGE_BTN = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: 8,
  minHeight: 44,
  padding: '0 16px',
  borderRadius: 12,
  border: '1px solid ' + RED_T.rule,
  background: '#ffffff',
  color: RED_T.ink,
  font: 'inherit',
  fontSize: 15,
  fontWeight: 600,
  cursor: 'pointer',
};

export class CompAdmin extends Base<CompAdminState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: CompAdminState = {
    q: kept('comp.q', ''),
    view: kept('comp.view', 'tree'),
    prod: kept('comp.prod', ''),
    sort: kept('comp.sort', 'name'),
    parts: kept('comp.parts', ''), // 2.5a: 'all' shows the nodes and the CVMs in the list
    side: kept('comp.side', 'management'), // 2.5e: the Management view or the Application view
    open: kept('comp.open2', null), // what is open in the tree; null: never chosen here
    info: LOOK.info, // what the server says of each component (GET /api/components/views)
    shown: [], // the clusters whose parts were opened one by one
    arrange: false,
    fabric: takeFabric(),
  };
  // keep the filter, the view, the product and the order for the next visit of this page
  setState(o: any, cb: any) {
    for (const k of ['q', 'view', 'prod', 'sort', 'parts', 'side']) if (o && typeof o === 'object' && k in o) keep('comp.' + k, o[k]);
    if (o && typeof o === 'object' && 'open' in o) keep('comp.open2', o.open);
    return super.setState(o, cb);
  }
  componentDidMount() {
    this.look();
  }
  componentDidUpdate() {
    this.look();
  }
  componentWillUnmount() {
    (this as any).gone = true;
  }
  look() {
    lookAgain(this, (info) => !(this as any).gone && (this.setState as any)({ info }));
  }
  renderVals() {
    const q = this.state.q.trim().toLowerCase(),
      side = this.state.side,
      mine = S.elements.filter((c) => viewOf(S.tree, c.kind) === side),
      spaces = side === 'application' ? (this.state.info && this.state.info.ns) || [] : [],
      found = mine.filter((c) => !q || compText(c).includes(q) || verText(c).toLowerCase().includes(q)),
      loops = loopsOf(S.elements, linksOf(S.elements)),
      edit = (id: string | null) => () => {
        S.compEdit = id;
        S.compBack = 'CompAdmin';
      };
    // the Tree (2.0b): Edit opens the whole cluster for a cluster, as in the list
    // 2.0d: a switch fabric opens its own editor, here on this page
    const fabEdit = (c: Comp | null) => (e: any) => {
      if (e && e.preventDefault) e.preventDefault();
      (this.setState as any)({ fabric: fabricDraft(c), arrange: false });
      window.scrollTo(0, 0);
    };
    const editOf = (c: Comp) =>
      isFabric(c)
        ? { href: '#CompAdmin', label: 'Edit the switch fabric ' + c.name, onClick: fabEdit(c) }
        : isClusterRoot(c)
          ? { href: '#ClusterNew', label: 'Edit the whole cluster ' + c.name, onClick: () => (S.clusterDraft = clusterDraftOf(c)) }
          : { href: '#CompEdit', label: 'Edit ' + c.name, onClick: edit(c.id) };
    const vals = (this as any).versions(edit, mine),
      fab = this.state.fabric,
      tree = this.state.view === 'tree';
    return {
      ...vals,
      // while a fabric is edited, only its editor shows
      ...(fab ? { tabList: false, tabVers: false } : {}),
      fabricOpen: !!fab,
      readAll: fab ? null : <ReadAll elements={S.elements} call={call} set={set} toast={toast} />, // 2.5c: the sources set before 2.5a
      notFab: !fab,
      fabricEdit: fab ? <FabricEdit key={fab.id || 'new'} draft={fab} onDone={() => (this.setState as any)({ fabric: null })} /> : null,
      newFabric: fabEdit(null),
      arranging: !fab && tree && this.state.arrange,
      twoViews: fab ? null : (
        <TwoViews
          t={RED_T}
          list={S.elements}
          info={this.state.info}
          tree={S.tree}
          view={side}
          setView={(v: any) => (this.setState as any)({ side: v })}
          tabs={vals.views}
          showTree={tree && !this.state.arrange}
          q={this.state.q}
          setQ={vals.tabVers || this.state.arrange ? null : (v: any) => (this.setState as any)({ q: v })}
          open={this.state.open}
          setOpen={(v: any) => (this.setState as any)({ open: v })}
          text={viewText}
          act={{ ...treeActs(RED_T), edit: editOf }}
          foot={
            <div>
              <button type="button" onClick={() => (this.setState as any)({ arrange: true })} style={ARRANGE_BTN}>
                {FOLDER_SVG}Arrange the folders
              </button>
            </div>
          }
        />
      ),
      treeEdit: <TreeEdit onDone={() => (this.setState as any)({ arrange: false })} />,
      add: edit(null),
      hasLoops: loops.length > 0,
      loops: loops.map((g: any) => g.map((id: string) => S.elements.find((c) => c.id === id)!.name).join(' and ')),
      none: !found.length && !spaces.some((n) => !q || spaceText(n).includes(q)),
      noneText: q
        ? 'Nothing matches this search in the ' + VIEWS.find(([id]) => id === side)![1] + ' view.'
        : side === 'application'
          ? 'Nothing yet. The databases come with the reading of an NDB, the applications with the category AppType of the VMs.'
          : 'No component yet. Add the first one, such as your network.',
      // 2.2: the capacity of each cluster, read from its Prism Central; sort by it
      sort: this.state.sort,
      onSort: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => (this.setState as any)({ sort: e.target.value }),
      // 2.5a (Jerem, 18 December 15:10: "do not show all the sub components automaticaly"): a cluster or a fabric on one line, its parts
      // under it when they are asked for; a search looks in the parts too
      partsAll: this.state.parts === 'all',
      onPartsAll: () => (this.setState as any)({ parts: this.state.parts === 'all' ? '' : 'all', shown: [] }),
      partsN: String(mine.filter((c) => c.part).length),
      hasPartsAll: !q && mine.some((c) => c.part),
      rows: (q ? found : found.filter((c) => !c.part || !S.elements.some((x) => x.id === c.part)))
        .slice()
        .sort((a, b) => {
          const k = this.state.sort,
            used = (c: Comp) => {
              const x = (c.meta as any)?.cap || {};
              return k === 'cpu' ? x.cpuPct : k === 'mem' ? (x.mem ? x.memUsed / x.mem : null) : k === 'sto' ? (x.sto ? x.stoUsed / x.sto : null) : null;
            };
          if (['cpu', 'mem', 'sto'].includes(k)) {
            const ua = used(a),
              ub = used(b);
            if (ua !== ub) return ub === null || ub === undefined ? -1 : ua === null || ua === undefined ? 1 : ub - ua;
          }
          return k === 'kind' ? a.kind.localeCompare(b.kind) || byName(a, b) : byName(a, b);
        })
        .flatMap((c) => (!q && (this.state.parts === 'all' || this.state.shown.includes(c.id)) ? [c].concat(S.elements.filter((x) => x.part === c.id).sort(byName)) : [c]))
        .map((c) => {
          const e = editOf(c),
            cap = capLines(c),
            isCl = NX_KINDS.includes(c.kind),
            n = S.elements.filter((x) => x.part === c.id).length,
            open_ = this.state.shown.includes(c.id);
          return {
            pad: !q && c.part ? '44px' : '12px',
            hasParts: !q && n > 0 && this.state.parts !== 'all',
            partsText: (open_ ? 'Hide its ' : 'Show its ') + n + (n === 1 ? ' part' : ' parts'),
            partsOpen: open_ ? 'true' : 'false',
            partsAria: (open_ ? 'Hide' : 'Show') + ' the parts of ' + c.name,
            partsTurn: () => (this.setState as any)({ shown: open_ ? this.state.shown.filter((x) => x !== c.id) : this.state.shown.concat(c.id) }),
            hasCap: cap.length > 0,
            noCap: !cap.length,
            capNone: isCl ? 'Not read yet' : '—',
            cap: cap.map((l) => ({ k: l.k, t: l.t, w: Math.min(100, l.p || 0) + '%', c: l.p >= 85 ? '#b3161f' : l.p >= 70 ? '#d97706' : '#7a3b36' })),
            isCl,
            page: () => set({ over: { k: 'cl', id: c.id, tab: 'ov' } }),
            pageAria: 'Open the page of ' + c.name,
            name: c.name,
            kind: c.kind,
            tags: tagChips(c, RED_T),
            icon: icon(c.kind),
            fq: c.fqdns.join('\n'),
            ip: c.ips.join('\n'),
            vers: verText(c) || '—',
            needs: needText(c) || 'Nothing',
            // 2.5e: what a reading added for a team is seen by this team and the admins
            who: c.restricted || ((c.meta as any)?.src && !c.team) ? 'Admins only' : (c.meta as any)?.src ? teamName(c.team) || 'Admins only' : 'Everyone',
            canEdit: true,
            el: e.label,
            ol: 'Open ' + c.name,
            edit: e.onClick,
            editHref: e.href,
            open: (openComp as any)(c.id),
            href: compHref(c.id),
          };
        })
        .concat(
          // 2.5e: the namespaces, in the Application view: no component, so nothing to edit
          spaces
            .filter((n) => !q || spaceText(n).includes(q))
            .map((n) => ({
              pad: '12px',
              hasParts: false,
              hasCap: false,
              noCap: true,
              capNone: '—',
              isCl: false,
              name: n.name,
              kind: n.as,
              icon: icon('Namespace'),
              fq: n.a,
              ip: '',
              vers: '—',
              needs: n.b,
              who: n.team || 'Admins only',
              canEdit: false,
              ol: 'Open ' + n.name + ' on the map',
              open: () => openSpace(n.k8s.sid, n.k8s.ns),
              href: '#DepMap',
            })) as any,
        ),
    };
  }
}

export const fabricDraft = (c: any) =>
  c
    ? { id: c.id, name: c.name, mode: c.meta?.fabric?.mode || 'MLAG', switches: S.elements.filter((x) => x.part === c.id).map((x) => x.id), desc: c.desc || '' }
    : { id: null, name: '', mode: 'MLAG', switches: [], desc: '' };

// the fabric a component page asked to edit (Edit on its page)
export const takeFabric = () => {
  const c = S.fabEdit && S.elements.find((x) => x.id === S.fabEdit);
  S.fabEdit = null;
  return isFabric(c as any) ? fabricDraft(c) : null;
};

// The name the switches of a pair share: ecx-r1r3-tor-sw1 and ecx-r1r3-tor-sw2 give ecx-r1r3-tor
export const fabricStem = (n: string) => (/\.[a-z]/i.test(n) ? n.split('.')[0] : n).replace(/[-_.]?(?:sw|switch|leaf|spine|member|unit)?[-_.]?(?:\d+|[ab])$/i, '').replace(/[-_.]+$/, '');

// Switches not in a fabric yet whose names say they are a pair (or more)
export function fabricSuggestions() {
  const free = S.elements.filter((c) => c.kind === 'Switch' && !c.part),
    by = new Map();
  free.forEach((c) => {
    const st = fabricStem(c.name),
      k = st.toLowerCase();
    if (!st || k === c.name.toLowerCase()) return;
    const g = by.get(k) || { name: st, ids: [] };
    by.set(k, { ...g, ids: g.ids.concat(c.id) });
  });
  return [...by.values()].filter((g: any) => g.ids.length > 1 && !S.elements.some((c) => c.name.toLowerCase() === g.name.toLowerCase()));
}

export class FabricEdit extends React.Component<FabricEditProps, FabricEditState> {
  state: FabricEditState = { ...this.props.draft, busy: false, err: '', sure: false };
  async save() {
    const { id, name, mode, switches, desc } = this.state as any;
    if (!name!.trim()) return this.setState({ err: 'Give the fabric a name, such as ecx-r1r3-tor.' });
    if (switches.length < 2) return this.setState({ err: 'Tick two switches or more.' });
    this.setState({ busy: true, err: '' });
    try {
      const d = await call(id ? 'PUT' : 'POST', id ? `/api/fabrics/${encodeURIComponent(id)}` : '/api/fabrics', { name: name!.trim(), mode, switches, desc });
      if (d.state) set(d.state);
      toast(id ? 'Switch fabric ' + name!.trim() + ' saved.' : 'Switch fabric ' + name!.trim() + ' created.');
      this.props.onDone();
    } catch (e) {
      this.setState({ busy: false, err: errorText(e) });
    }
  }
  async remove() {
    const { id, name } = this.state as any;
    this.setState({ busy: true, err: '' });
    try {
      const d = await call('DELETE', `/api/components/${encodeURIComponent(id)}`);
      if (d.state) set(d.state);
      toast('Switch fabric ' + name + ' deleted. Its switches stay, on their own.');
      this.props.onDone();
    } catch (e) {
      this.setState({ busy: false, err: errorText(e), sure: false });
    }
  }
  render() {
    const t = RED_T,
      { id, name, mode, switches, desc, busy, err, sure } = this.state as any,
      was = id ? S.elements.find((x) => x.id === id) : null,
      all = S.elements.filter((c) => c.kind === 'Switch').sort((a, b) => plainNum(a.name, b.name)),
      sugg = id ? [] : fabricSuggestions(),
      nameOf_ = (x: string) => S.elements.find((c) => c.id === x)?.name,
      btn = {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 8,
        minHeight: 46,
        padding: '0 20px',
        borderRadius: 12,
        border: '1px solid ' + t.rule,
        background: '#ffffff',
        color: t.ink,
        font: 'inherit',
        fontWeight: 600,
        cursor: 'pointer',
        boxSizing: 'border-box',
      },
      dark = { ...btn, border: 0, background: t.ink, color: '#ffffff' },
      field = {
        width: '100%',
        minHeight: 46,
        boxSizing: 'border-box',
        padding: '0 14px',
        font: 'inherit',
        color: t.ink,
        background: '#ffffff',
        border: '1px solid ' + t.line,
        borderRadius: 12,
      },
      label = { display: 'block', fontWeight: 600, marginBottom: 6 },
      tick = (x: string) => () => this.setState({ switches: switches.includes(x) ? switches.filter((y: any) => y !== x) : switches.concat(x), err: '' });
    return (
      <section aria-labelledby="fab-t" style={{ display: 'flex', flexDirection: 'column', gap: 20, padding: 24, border: '1px solid ' + t.rule, borderRadius: 18 }}>
        <div>
          <h2 id="fab-t" style={{ margin: 0, fontSize: 24, fontWeight: 700 }}>
            {was ? 'Switch fabric ' + was.name : 'New switch fabric'}
          </h2>
          <p style={{ margin: '6px 0 0', color: t.muted, maxWidth: '75ch' }}>
            Two switches or more that work as one, such as a top-of-rack pair. On the dependency map the switches fold into the fabric; each node keeps each card on its own switch, so what one switch
            down stops stays exact.
          </p>
        </div>
        {sugg.length ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <span style={{ fontWeight: 600 }}>Found in the switch names</span>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {sugg.map((g: any) => (
                <button
                  key={g.name}
                  type="button"
                  onClick={() => this.setState({ name: g.name, switches: g.ids, err: '' })}
                  aria-pressed={name === g.name && switches.length === g.ids.length && g.ids.every((x: any) => switches.includes(x))}
                  style={{ ...btn, minHeight: 44, padding: '6px 14px', textAlign: 'left', flexDirection: 'column', alignItems: 'flex-start', gap: 0 } as any}
                >
                  <span>{g.name}</span>
                  <span style={{ fontSize: 14, fontWeight: 400, color: t.muted }}>{g.ids.map(nameOf_).join(', ')}</span>
                </button>
              ))}
            </div>
          </div>
        ) : null}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16 }}>
          <div style={{ flex: '1 1 280px' }}>
            <label htmlFor="fab-name" style={label}>
              Name
            </label>
            <input id="fab-name" value={name} maxLength={80} placeholder="ecx-r1r3-tor" onChange={(e) => this.setState({ name: e.target.value, err: '' })} style={field as any} />
          </div>
          <div style={{ flex: '1 1 280px' }}>
            <label htmlFor="fab-mode" style={label}>
              How they work together
            </label>
            <select id="fab-mode" value={mode} onChange={(e) => this.setState({ mode: e.target.value })} style={field as any}>
              {FAB_MODES.map(([v, n]) => (
                <option key={v} value={v}>
                  {n}
                </option>
              ))}
            </select>
          </div>
        </div>
        <fieldset style={{ margin: 0, padding: 0, border: 0, display: 'flex', flexDirection: 'column', gap: 6, minWidth: 0 }}>
          <legend style={{ padding: 0, fontWeight: 600, marginBottom: 6 }}>{'Its switches, two or more (' + switches.length + ' ticked)'}</legend>
          {all.length ? (
            all.map((c) => {
              const other = c.part && c.part !== id ? nameOf_(c.part) : '',
                hasParts = S.elements.some((x) => x.part === c.id),
                off = !!other || hasParts,
                fid = 'fab-sw-' + c.id;
              return (
                <div
                  key={c.id}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 12,
                    minHeight: 44,
                    padding: '2px 10px',
                    borderRadius: 10,
                    background: switches.includes(c.id) ? t.pick : 'transparent',
                  }}
                >
                  <input
                    id={fid}
                    type="checkbox"
                    checked={switches.includes(c.id)}
                    disabled={off}
                    onChange={tick(c.id)}
                    style={{ width: 20, height: 20, margin: 0, accentColor: t.accent, flex: 'none' }}
                  />
                  <label htmlFor={fid} style={{ display: 'flex', flexWrap: 'wrap', gap: '0 12px', minWidth: 0, color: off ? t.muted : t.ink, cursor: off ? 'default' : 'pointer' }}>
                    <span style={{ fontWeight: 600 }}>{c.name}</span>
                    <span style={{ fontFamily: "'JetBrains Mono', Consolas, monospace", fontSize: 13, alignSelf: 'center' }}>{c.ips[0] || c.fqdns[0] || ''}</span>
                    {other ? (
                      <span style={{ fontSize: 15 }}>{'In ' + other + ': take it out there first'}</span>
                    ) : hasParts ? (
                      <span style={{ fontSize: 15 }}>Other components are part of it</span>
                    ) : null}
                  </label>
                </div>
              );
            })
          ) : (
            <p style={{ margin: 0, color: t.muted }}>No switch yet. Add the switches first, as components of type Switch, or read a Prism Central: it adds the switches its nodes see by LLDP.</p>
          )}
        </fieldset>
        <div>
          <label htmlFor="fab-desc" style={label}>
            Description (optional)
          </label>
          <textarea
            id="fab-desc"
            value={desc}
            maxLength={300}
            rows={2}
            onChange={(e) => this.setState({ desc: e.target.value })}
            style={{ ...field, padding: '10px 14px', resize: 'vertical' } as any}
          />
        </div>
        {err ? (
          <p role="alert" style={{ margin: 0, color: '#9b1219', fontWeight: 500 }}>
            {err}
          </p>
        ) : null}
        {sure ? (
          <div
            role="group"
            aria-label="Delete"
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              gap: 8,
              padding: '14px 18px',
              borderRadius: 14,
              background: '#ffe2a3',
              color: '#4a2f00',
            }}
          >
            <span style={{ flex: '1 1 260px' }}>{'Delete the fabric ' + (was ? was.name : '') + '? Its switches stay, on their own, with their links to the nodes.'}</span>
            <button type="button" disabled={busy} onClick={() => this.remove()} style={{ ...dark, background: '#9b1219' } as any}>
              Yes, delete it
            </button>
            <button type="button" onClick={() => this.setState({ sure: false })} style={btn as any}>
              Keep it
            </button>
          </div>
        ) : (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            <button type="button" disabled={busy} onClick={() => this.save()} style={dark as any}>
              {busy ? 'Saving…' : was ? 'Save the fabric' : 'Create the fabric'}
            </button>
            <button type="button" onClick={() => this.props.onDone()} style={btn as any}>
              Cancel
            </button>
            {was ? (
              <button type="button" onClick={() => this.setState({ sure: true })} style={{ ...btn, marginLeft: 'auto', color: '#9b1219' } as any}>
                Delete the fabric
              </button>
            ) : null}
          </div>
        )}
      </section>
    );
  }
}

// ---------- the folders of the Components tree (2.0b): an admin defines them, each holding component types (Administration, Components, Tree).
// 2.5e: the tree itself is in twoviews.js, in two views.
export const NO_FOLDER = 'Not in a folder';

export const FOLDER_SVG = (
  <svg aria-hidden width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" style={{ flex: 'none' }}>
    <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
  </svg>
);

// The folder editor (admins): folders and subfolders, the types in each. Saved all at once.
export const newFolderId = (folders: any) => {
  let id: string;
  do id = 'f' + Math.random().toString(36).slice(2, 8);
  while (folders.some((f: any) => f.id === id));
  return id;
};

export const treeFlat = (folders: { types: string[]; id: string; name: string; parent: string }[]) => {
  const sub = new Map(),
    out: any[] = [];
  folders.forEach((f: any) => sub.set(f.parent || '', (sub.get(f.parent || '') || []).concat(f)));
  const walk = (p: string, d: number) => (sub.get(p) || []).forEach((f: any) => (out.push({ f, d }), walk(f.id, d + 1)));
  walk('', 1);
  return out;
};

export const treeHeight = (folders: any, id: string) => 1 + Math.max(0, ...folders.filter((x: any) => x.parent === id).map((x: any) => treeHeight(folders, x.id)));

export const TREE_DEPTH = 4;

export class TreeEdit extends React.Component<TreeEditProps, TreeEditState> {
  state: TreeEditState = { folders: treeFolders().map((f) => ({ ...f, types: (f.types || []).slice() })), add: {}, err: '', note: '', busy: false };
  change(fn: any, note = '') {
    this.setState(((z: any) => {
      const folders = z.folders.map((f: any) => ({ ...f, types: f.types.slice() }));
      const err = fn(folders) || '';
      return err ? { err, note: '' } : { folders: treeFlat(folders).map((x: any) => x.f), err: '', note };
    }) as any);
  }
  render() {
    const t = RED_T,
      { folders, add, err, note, busy } = this.state,
      flat = treeFlat(folders),
      depthOf = new Map(flat.map((x: any) => [x.f.id, x.d])),
      inUse = (k: any) => S.elements.filter((c) => c.kind.toLowerCase() === k.toLowerCase()).length,
      placed = new Map(folders.flatMap((f) => f.types.map((k) => [k.toLowerCase(), f]))),
      known = uniq(CFG.type.all().concat(((S.tree && S.tree.usual) || []).flatMap((f) => f.types))),
      loose = known.filter((k) => !placed.has(k.toLowerCase())),
      looseUsed = loose.filter(inUse),
      btn = {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 6,
        minHeight: 40,
        minWidth: 40,
        padding: '0 12px',
        borderRadius: 10,
        border: '1px solid ' + t.line,
        background: '#ffffff',
        color: t.ink,
        font: 'inherit',
        fontSize: 15,
        fontWeight: 600,
        cursor: 'pointer',
        boxSizing: 'border-box',
      },
      field = {
        minHeight: 42,
        boxSizing: 'border-box',
        padding: '0 12px',
        font: 'inherit',
        color: t.ink,
        background: '#ffffff',
        border: '1px solid ' + t.line,
        borderRadius: 10,
      };
    // the views a folder shows in: the one of its types, and of those of its subfolders
    const sees: any = (f: any) =>
      f.types
        .map((k: any) => viewName(viewOf(S.tree, k)))
        .concat(f.id === 'k8sapps' ? [viewName('application')] : [])
        .concat(folders.filter((x) => x.parent === f.id).flatMap(sees));
    const sibs = (folders_: { types: string[]; id: string; name: string; parent: string }[], f: any) => folders_.filter((x: any) => (x.parent || '') === (f.parent || ''));
    const ops = {
      up: (id: string) =>
        this.change((fs: any) => {
          const f = fs.find((x: any) => x.id === id),
            s = sibs(fs, f),
            j = s.indexOf(f);
          if (j < 1) return;
          const a = fs.indexOf(f),
            b = fs.indexOf(s[j - 1]);
          [fs[a], fs[b]] = [fs[b], fs[a]];
        }),
      down: (id: string) =>
        this.change((fs: any) => {
          const f = fs.find((x: any) => x.id === id),
            s = sibs(fs, f),
            j = s.indexOf(f);
          if (j < 0 || j >= s.length - 1) return;
          const a = fs.indexOf(f),
            b = fs.indexOf(s[j + 1]);
          [fs[a], fs[b]] = [fs[b], fs[a]];
        }),
      into: (id: string) =>
        this.change((fs: any) => {
          const f = fs.find((x: any) => x.id === id),
            s = sibs(fs, f),
            j = s.indexOf(f);
          if (j < 1) return 'There is no folder above it at the same level to move it into.';
          const p = s[j - 1];
          if (depthOf.get(p.id) + treeHeight(fs, f.id) > TREE_DEPTH) return 'Keep at most ' + TREE_DEPTH + ' levels of folders.';
          f.parent = p.id;
          fs.splice(fs.indexOf(f), 1);
          fs.push(f);
        }),
      out: (id: string) =>
        this.change((fs: any) => {
          const f = fs.find((x: any) => x.id === id),
            p = fs.find((x: any) => x.id === f.parent);
          if (!p) return;
          f.parent = p.parent || '';
          fs.splice(fs.indexOf(f), 1);
          fs.splice(fs.indexOf(p) + 1, 0, f);
        }),
      addSub: (id: string) =>
        this.change((fs: any) => {
          if (id && depthOf.get(id) >= TREE_DEPTH) return 'Keep at most ' + TREE_DEPTH + ' levels of folders.';
          fs.push({ id: newFolderId(fs), name: 'New folder', parent: id || '', types: [] });
        }),
      del: (id: string) =>
        this.change((fs: any) => {
          const f = fs.find((x: any) => x.id === id),
            kids = fs.filter((x: any) => x.parent === id);
          kids.forEach((x: any) => {
            x.parent = f.parent || '';
            fs.splice(fs.indexOf(x), 1);
          });
          fs.splice(fs.indexOf(f), 1, ...kids);
        }, 'Folder deleted. Its subfolders moved up one level, and its types are in no folder now.'),
      name: (id: string, v: string) => this.change((fs: any) => void (fs.find((x: any) => x.id === id).name = v.slice(0, 60))),
      addType: (id: string) => {
        const k = (add[id] || '').trim().replace(/\s+/g, ' ');
        if (!k) return;
        if (k.length > 40) return this.setState({ err: 'A type has at most 40 characters.' });
        const same = known.find((x) => x.toLowerCase() === k.toLowerCase()) || k,
          was = placed.get(k.toLowerCase());
        this.setState({ add: { ...add, [id]: '' } });
        this.change(
          (fs: any) => {
            fs.forEach((x: any) => (x.types = x.types.filter((y: any) => y.toLowerCase() !== k.toLowerCase())));
            fs.find((x: any) => x.id === id).types.push(same);
          },
          was && was.id !== id ? same + ' moved here from ' + was.name + '.' : known.includes(same) ? '' : same + ' is a new type: it joins Component types when you save.',
        );
      },
      dropType: (id: string, k: any) => this.change((fs: any) => void (fs.find((x: any) => x.id === id).types = fs.find((x: any) => x.id === id).types.filter((y: any) => y !== k))),
    };
    const save = async () => {
      if (flat.some((x: any) => !x.f.name.trim())) return this.setState({ err: 'Give every folder a name.' });
      this.setState({ busy: true, err: '' });
      try {
        const d = await call('PUT', '/api/names/tree', { folders: flat.map(({ f }: { f: any }) => ({ id: f.id, name: f.name, parent: f.parent || '', types: f.types })) });
        if (d.state) set(d.state);
        toast('Folders saved');
        this.props.onDone();
      } catch (e) {
        this.setState({ err: errorText(e), busy: false });
      }
    };
    const icoBtn = (label: string, onClick: () => void, text: string, off?: boolean) => (
      <button type="button" aria-label={label} title={label} onClick={onClick} disabled={!!off} style={{ ...btn, opacity: off ? 0.4 : 1, cursor: off ? 'default' : 'pointer' } as any}>
        {text}
      </button>
    );
    return (
      <section aria-label="Arrange the folders" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <h2 style={{ margin: 0, fontSize: 21, fontWeight: 650 }}>Arrange the folders</h2>
        <p style={{ margin: 0, color: t.muted, maxWidth: '80ch' }}>
          {'Each folder holds component types, and shows in the view of these types (Component types: Management or Application). A component shows in the folder of its type; a cluster shows under its Prism Central or its vCenter, and its CVMs and hosts under it. A type sits in one folder. Everyone sees these folders, each with only the components they may see. At most ' +
            TREE_DEPTH +
            ' levels.'}
        </p>
        <ol style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
          {flat.map(({ f, d }: { f: any; d: any }, i) => {
            const s = sibs(folders, f),
              j = s.indexOf(f),
              listId = 'tt-' + f.id;
            return (
              <li key={f.id} style={{ marginLeft: (d - 1) * 32, padding: 12, borderRadius: 14, background: t.soft, display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
                  <span style={{ color: t.accent, display: 'flex' }}>{FOLDER_SVG}</span>
                  <label htmlFor={'tn-' + f.id} style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)' }}>
                    {'Name of folder ' + (i + 1)}
                  </label>
                  <input id={'tn-' + f.id} value={f.name} maxLength={60} onChange={(e) => ops.name(f.id, e.target.value)} style={{ ...field, flex: '1 1 220px', fontWeight: 600 } as any} />
                  <span style={{ color: t.muted, fontSize: 15 }}>{uniq(sees(f)).join(' and ')}</span>
                  {icoBtn('Move ' + f.name + ' up', () => ops.up(f.id), '↑', j < 1)}
                  {icoBtn('Move ' + f.name + ' down', () => ops.down(f.id), '↓', j >= s.length - 1)}
                  {icoBtn('Move ' + f.name + ' out of its folder', () => ops.out(f.id), '←', !f.parent)}
                  {icoBtn('Move ' + f.name + ' into the folder above it', () => ops.into(f.id), '→', j < 1)}
                  {icoBtn('Add a subfolder to ' + f.name, () => ops.addSub(f.id), '+ Subfolder', d >= TREE_DEPTH)}
                  {icoBtn('Delete ' + f.name, () => ops.del(f.id), 'Delete')}
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
                  {f.types.length ? null : (
                    <span style={{ color: t.muted, fontSize: 15 }}>
                      {f.id === 'k8sapps' ? 'The namespaces of the Kubernetes clusters that Security reads show in it.' : 'No type: only its subfolders show in it.'}
                    </span>
                  )}
                  {f.types.map((k: any) => (
                    <span
                      key={k}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 4,
                        padding: '2px 4px 2px 10px',
                        borderRadius: 10,
                        background: '#ffffff',
                        border: '1px solid ' + t.line,
                        fontSize: 15,
                      }}
                    >
                      {k}
                      <span style={{ color: t.muted, fontSize: 13 }}>{inUse(k) ? ' · ' + inUse(k) : ' · none yet'}</span>
                      <button
                        type="button"
                        aria-label={'Take ' + k + ' out of ' + f.name}
                        onClick={() => ops.dropType(f.id, k)}
                        style={{ ...btn, minHeight: 30, minWidth: 30, padding: 0, border: 0 } as any}
                      >
                        ×
                      </button>
                    </span>
                  ))}
                  <label htmlFor={'ta-' + f.id} style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)' }}>
                    {'Add a type to ' + f.name}
                  </label>
                  <input
                    id={'ta-' + f.id}
                    list={listId}
                    value={add[f.id] || ''}
                    placeholder="Add a type"
                    maxLength={40}
                    onChange={(e) => this.setState({ add: { ...add, [f.id]: e.target.value } })}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault();
                        ops.addType(f.id);
                      }
                    }}
                    style={{ ...field, flex: '0 1 220px', minHeight: 38 } as any}
                  />
                  <datalist id={listId}>
                    {loose.map((k) => (
                      <option key={k} value={k} />
                    ))}
                  </datalist>
                  <button type="button" onClick={() => ops.addType(f.id)} style={btn as any}>
                    Add
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
        <div>
          <button type="button" onClick={() => ops.addSub('')} style={btn as any}>
            + Add a folder
          </button>
        </div>
        {looseUsed.length ? <p style={{ margin: 0, color: t.muted }}>{'In no folder, so under “' + NO_FOLDER + '”: ' + looseUsed.join(', ') + '.'}</p> : null}
        {note ? (
          <p role="status" style={{ margin: 0, color: '#1f5a33' }}>
            {note}
          </p>
        ) : null}
        {err ? (
          <p role="alert" style={{ margin: 0, color: '#9b1219', fontWeight: 600 }}>
            {err}
          </p>
        ) : null}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          <button type="button" onClick={save} disabled={busy} style={{ ...btn, minHeight: 46, padding: '0 20px', background: t.ink, color: '#ffffff', border: 0 } as any}>
            {busy ? 'Saving…' : 'Save the folders'}
          </button>
          <button type="button" onClick={() => this.props.onDone()} style={{ ...btn, minHeight: 46 } as any}>
            Cancel
          </button>
          <button
            type="button"
            onClick={() =>
              this.setState({
                folders: ((S.tree && S.tree.usual) || []).map((f) => ({ ...f, types: f.types.slice() })),
                note: 'The usual folders are back. Save to keep them.',
                err: '',
              })
            }
            style={{ ...btn, minHeight: 46 } as any}
          >
            Back to the usual folders
          </button>
        </div>
      </section>
    );
  }
}

// Components, Versions in use: each product, each version, which components run it, the newest first
(CompAdmin.prototype as any).versions = function (edit: any, list: any) {
  const s = this.state,
    all = list.flatMap((c: any) => versOf(c).map((x) => ({ c, p: x.p, v: x.v.trim() }))),
    prods = uniq(all.map((x: any) => x.p)).sort((a, b) => VER_PRODUCTS.indexOf(a as any) - VER_PRODUCTS.indexOf(b as any));
  const prod = prods.includes(s.prod) ? s.prod : '',
    shown = prod ? [prod] : prods;
  const groups = shown.map((p) => {
    const vs = uniq(all.filter((x: any) => x.p === p).map((x: any) => x.v)).sort((a, b) => verCmp(b as any, a as any)),
      newest = vs[0];
    return {
      p,
      count: nOf(all.filter((x: any) => x.p === p).length, 'component', 'components') + ', ' + nOf(vs.length, 'version', 'versions'),
      rows: vs.map((v, i) => {
        const on = all
          .filter((x: any) => x.p === p && x.v === v)
          .map((x: any) => x.c)
          .sort(byName);
        return {
          v,
          tag: i === 0 ? (vs.length > 1 ? 'Newest here' : 'The only version here') : 'Behind ' + newest,
          tagBg: i === 0 ? '#dff3e6' : '#fff1cc',
          tagFg: i === 0 ? '#1f5a33' : '#4a2f00',
          n: nOf(on.length, 'component', 'components'),
          comps: on.map((c: any) => ({ name: c.name, href: compHref(c.id), open: (openComp as any)(c.id), el: 'Edit ' + c.name, edit: edit(c.id) })),
        };
      }),
    };
  });
  const behind = groups.reduce((n, g) => n + g.rows.slice(1).reduce((k, r) => k + r.comps.length, 0), 0),
    none = list.filter((c: any) => verUsual(c).length && !versOf(c).length);
  return {
    tabList: s.view === 'list',
    tabVers: s.view === 'vers',
    views: [
      ['tree', 'Tree'],
      ['list', 'List'],
      ['vers', 'Versions in use'],
    ].map(([id, n]) => ({
      name: n,
      on: s.view === id,
      bg: s.view === id ? '#ffffff' : 'transparent',
      fw: s.view === id ? 600 : 500,
      pick: () => (this.setState as any)({ view: id, arrange: false }),
    })),
    prod,
    prods: [{ v: '', t: 'Every product' }].concat(prods.map((p) => ({ v: p, t: p })) as any),
    onProd: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => (this.setState as any)({ prod: e.target.value }),
    vgroups: groups,
    noVers: !groups.length,
    versSummary: !all.length
      ? 'No version yet. Add them in each component: Edit, Versions.'
      : nOf(behind, 'component runs', 'components run') +
        ' a version behind the newest one here.' +
        (none.length
          ? ' ' +
            nOf(none.length, 'component has', 'components have') +
            ' no version yet: ' +
            none
              .slice(0, 6)
              .map((c: any) => c.name)
              .join(', ') +
            (none.length > 6 ? '…' : '') +
            '.'
          : ''),
    versHelp: 'Newest here means the newest version among your components, not the newest one released.',
  };
};

// ---------- what the page shows
type Vals = Shown<ReturnType<CompAdmin['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="CompAdmin" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">Components</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              What runs the platform, and what runs for people. A component is in one view only.
            </p>
          </div>
          <a onClick={v.add} href="#CompEdit" className="btn dark">
            <Icon name="plus" />
            Add a component
          </a>
          <a href="#ClusterNew" className="btn">
            <Icon name="cluster" />
            New cluster
          </a>
          <button type="button" onClick={v.newFabric} className="btn">
            <Icon name="hosts" />
            New switch fabric
          </button>
        </div>
        {v.fabricOpen ? <div className="min-0">{v.fabricEdit}</div> : null} {v.readAll}{' '}
        {v.hasLoops ? (
          <div className="row gap-12" style={{ padding: '14px 18px', borderRadius: '14px', background: '#ffe2a3', color: '#4a2f00' }}>
            <Icon name="warning" />
            <div className="min-0">
              {v.loops?.map((l: any, i: number) => (
                <div key={i}>
                  <strong className="w-650">{l}</strong>
                  {' need each other, so none of them can start first. Choose “Works with limits” for one of them if that is true.'}
                </div>
              ))}
            </div>
          </div>
        ) : null}
        {v.notFab ? <div className="min-0">{v.twoViews}</div> : null}
        {v.arranging ? <div className="min-0">{v.treeEdit}</div> : null}
        {v.tabList ? (
          <div className="row wrap middle gap-10">
            <label htmlFor="csort" className="w-500">
              Sort by
            </label>
            <select
              id="csort"
              value={v.sort}
              onChange={v.onSort}
              className="same-font"
              style={{ minHeight: '44px', padding: '0 10px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
            >
              <option value="name">Name</option>
              <option value="kind">Type and name</option>
              <option value="cpu">CPU used</option>
              <option value="mem">Memory used</option>
              <option value="sto">Storage used</option>
            </select>
            {v.hasPartsAll ? (
              <label htmlFor="cparts" className="row middle gap-8" style={{ minHeight: '44px', marginLeft: '10px' }}>
                <input id="cparts" type="checkbox" checked={v.partsAll} onChange={v.onPartsAll} className="check dark" />
                Show the parts of clusters too ({v.partsN}
                {' nodes, CVMs and switches)'}
              </label>
            ) : null}
          </div>
        ) : null}
        {v.tabList ? (
          <>
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '1040px' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th" style={{ width: '20%' }}>
                      Component
                    </th>
                    <th scope="col" className="th" style={{ width: '26%' }}>
                      FQDN and IP addresses
                    </th>
                    <th scope="col" className="th" style={{ width: '14%' }}>
                      Versions
                    </th>
                    <th scope="col" className="th" style={{ width: '14%' }}>
                      Capacity
                    </th>
                    <th scope="col" className="th" style={{ width: '13%' }}>
                      Depends on
                    </th>
                    <th scope="col" className="th" style={{ width: '10%' }}>
                      Seen by
                    </th>
                    <th scope="col" className="th" style={{ width: '17%' }}>
                      <br />
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.rows?.map((r: any, i: number) => (
                    <tr key={i}>
                      <th scope="row" style={{ padding: `4px 12px 4px ${r?.pad ?? ''}`, fontWeight: '400', borderBottom: '1px solid #ecd9d7' }}>
                        <a
                          onClick={r?.canEdit ? r?.edit : r?.open}
                          href={r?.canEdit ? r?.editHref : r?.href}
                          className="row middle gap-12 ink"
                          style={{ minHeight: '60px', borderRadius: '12px', textDecoration: 'none' }}
                        >
                          <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#fde8e6' }}>
                            {r?.icon}
                          </span>
                          <span className="min-0">
                            <span className="block w-600 accent break" style={{ lineHeight: '1.3' }}>
                              {r?.name}
                            </span>
                            <span className="block fs-15 muted">{r?.kind}</span>
                            {r?.tags}
                          </span>
                        </a>
                        {r?.hasParts ? (
                          <button
                            type="button"
                            onClick={r?.partsTurn}
                            aria-expanded={r?.partsOpen}
                            aria-label={r?.partsAria}
                            className="ink fs-14 w-600"
                            style={{
                              margin: '4px 0 10px 54px',
                              minHeight: '32px',
                              padding: '0 10px',
                              border: '1px solid #ecd9d7',
                              borderRadius: '8px',
                              background: '#ffffff',
                            }}
                          >
                            {r?.partsText}
                          </button>
                        ) : null}
                      </th>
                      <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                        <div className="mono row wrap pre-line break" style={{ fontSize: '13px', gap: '0 16px' }}>
                          <span>{r?.fq}</span>
                          <span>{r?.ip}</span>
                        </div>
                      </td>
                      <td className="fs-14 pre-line mono" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.vers}
                      </td>
                      <td className="fs-14 pre-line" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7', fontFamily: "'Onest', 'Segoe UI', sans-serif" }}>
                        {r?.hasCap ? (
                          <div className="col gap-6" style={{ minWidth: '190px' }}>
                            {r?.cap?.map((k: any, i: number) => (
                              <div key={i} className="col gap-2">
                                <span className="row between gap-8 fs-14">
                                  <span className="muted">{k?.k}</span>
                                  <span>{k?.t}</span>
                                </span>
                                <span aria-hidden="true" className="block" style={{ height: '6px', borderRadius: '3px', background: '#f1e4e2', overflow: 'hidden' }}>
                                  <span style={{ display: 'block', height: '100%', width: k?.w, background: k?.c }} />
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : null}
                        {r?.noCap ? <span className="block muted">{r?.capNone}</span> : null}
                        {r?.isCl ? (
                          <button
                            type="button"
                            onClick={r?.page}
                            aria-label={r?.pageAria}
                            aria-haspopup="dialog"
                            className="bad w-600"
                            style={{
                              marginTop: '8px',
                              minHeight: '36px',
                              padding: '0 12px',
                              border: '1px solid #b3161f',
                              borderRadius: '10px',
                              background: '#ffffff',
                            }}
                          >
                            Its page
                          </button>
                        ) : null}
                      </td>
                      <td className="td">{r?.needs}</td>
                      <td className="td">{r?.who}</td>
                      <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                        <div className="row wrap gap-8">
                          {r?.canEdit ? (
                            <a onClick={r?.edit} href={r?.editHref} aria-label={r?.el} className="btn">
                              Edit
                            </a>
                          ) : null}
                          <a onClick={r?.open} href={r?.href} aria-label={r?.ol} className="btn">
                            Open
                          </a>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {v.none ? <p className="m-0 muted">{v.noneText}</p> : null}
          </>
        ) : null}
        {v.tabVers ? (
          <div className="col gap-16">
            <div className="row wrap middle gap-12">
              <label htmlFor="vprod" className="w-500">
                Product
              </label>
              <select
                id="vprod"
                value={v.prod}
                onChange={v.onProd}
                className="border-box same-font ink"
                style={{ flex: '0 1 280px', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
              >
                {v.prods?.map((o: any, i: number) => (
                  <option key={i} value={o?.v}>
                    {o?.t}
                  </option>
                ))}
              </select>
            </div>
            <p role="status" className="m-0">
              {v.versSummary}
            </p>
            <p className="m-0 fs-14 muted">{v.versHelp}</p>
            {v.vgroups?.map((g: any, i: number) => (
              <section key={i} className="col gap-8">
                <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
                  {g?.p}{' '}
                  <span className="fs-15 w-500 muted">
                    {'· '}
                    {g?.count}
                  </span>
                </h2>
                <div className="scroll-x">
                  <table className="t left" style={{ width: '100%', minWidth: '860px' }}>
                    <thead>
                      <tr>
                        <th scope="col" className="th" style={{ width: '18%' }}>
                          Version
                        </th>
                        <th scope="col" className="th" style={{ width: '22%' }}>
                          Compared
                        </th>
                        <th scope="col" className="th" style={{ width: '60%' }}>
                          Runs on
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {g?.rows?.map((r: any, i: number) => (
                        <tr key={i}>
                          <th scope="row" className="w-600 mono" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                            {r?.v}
                          </th>
                          <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                            <span
                              style={{
                                display: 'inline-block',
                                padding: '4px 10px',
                                borderRadius: '8px',
                                fontSize: '14px',
                                fontWeight: '600',
                                background: r?.tagBg,
                                color: r?.tagFg,
                              }}
                            >
                              {r?.tag}
                            </span>
                          </td>
                          <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                            <div className="fs-14 muted" style={{ marginBottom: '6px' }}>
                              {r?.n}
                            </div>
                            <div className="row wrap gap-6">
                              {r?.comps?.map((c: any, i: number) => (
                                <a
                                  key={i}
                                  onClick={c?.open}
                                  href={c?.href}
                                  className="inline-row middle accent w-600"
                                  style={{
                                    minHeight: '36px',
                                    padding: '0 12px',
                                    borderRadius: '10px',
                                    border: '1px solid #ecd9d7',
                                    background: '#ffffff',
                                    textDecoration: 'none',
                                  }}
                                >
                                  {c?.name}
                                </a>
                              ))}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            ))}
          </div>
        ) : null}
      </div>
    </Shell>
  );
}
