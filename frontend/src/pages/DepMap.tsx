import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import React, { Fragment } from 'react';
import { call } from '../core/api';
import { byName, compText, isFabric, treeActs, viewText } from '../core/comps';
import { LOOK, keep, kept, lookAgain } from '../core/kept';
import { BLUE, Base } from '../core/page';
import { compHref, go, mapHref, openComp, tabHref } from '../core/router';
import { S, nOf, set, uniq } from '../core/state';
import { LevelMap } from '../levels';
import { MapView, TYPES, around, hiddenNear, icon, impact, linksOf, loopsOf, shapeOf, startOrder } from '../map';
import { startPlan } from '../startplan';
import { TwoViews } from '../twoviews';
import { NeedView, RunView, TalkView } from '../views22';
import { WorldMap } from '../world';
import { TwoCards } from '../worldapps';
import type { Comp } from '../core/answers';
import type { CompMeta, StateAccess, StateDep, StateNet, StateRange } from '../core/answers';

export interface BoxesRow {
  note: string;
  fqdns: string[];
  ips: string[];
  id: string;
  name: string;
  kind: string;
  desc: string;
  env: string;
  restricted: boolean;
  all: string;
  part: string;
  net: StateNet[];
  deps: StateDep[];
  roles: Record<string, string>;
  ranges: StateRange[];
  nets: { cidr: string; role: string }[];
  meta: CompMeta;
  access: StateAccess[];
  team: string;
  place?: string;
  u?: number;
  uh?: number;
}
export interface BoxesRow2 {
  note: string;
  id: string;
  name: string;
  kind: string;
  desc: string;
  env: string;
  fqdns: string[];
  ips: string[];
  restricted: boolean;
  all: string;
  part: string;
  net: StateNet[];
  deps: StateDep[];
  roles: Record<string, string>;
  ranges: StateRange[];
  nets: { cidr: string; role: string }[];
  meta: CompMeta;
  access: StateAccess[];
  team: string;
  place?: string;
  u?: number;
  uh?: number;
}

// The Tree of the Dependency map: the same two views, for everyone, with the components this person may see
export function MapTree({ list }: { list: Comp[] }) {
  const [side, setSide] = React.useState(kept('map.side', 'management')),
    [open, setOpen] = React.useState<any>(kept('map.open2', null)),
    [info, setInfo] = React.useState<any>(LOOK.info),
    page = React.useRef({});
  React.useEffect(() => lookAgain(page.current, setInfo));
  return (
    <TwoViews
      t={BLUE}
      list={list}
      info={S.role === 'Admin' ? info : null}
      tree={S.tree}
      view={side}
      setView={(v: any) => (keep('map.side', v), setSide(v))}
      q={S.mapQ}
      open={open}
      setOpen={(v: any) => (keep('map.open2', v), setOpen(v))}
      text={viewText}
      act={treeActs(BLUE)}
    />
  );
}

// 2.5e: the VMs of an NDB, in the order to start them (its page says the same)
export const ndbOrder = (c: any) => {
  const x: any = LOOK.info && (LOOK.info as any).els[c.id]?.start;
  return x && x.length > 1 ? x.join(', then ') : '';
};

export class DepMap extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  componentDidUpdate() {
    if (S.mapView === 'order') lookAgain(this, () => !(this as any).gone && this.forceUpdate());
  }
  componentWillUnmount() {
    (this as any).gone = true;
  }
  // 2.5a: what is a VM and what is a machine, for the start order (admins; GET /api/places/stands)
  componentDidMount() {
    if (S.role === 'Admin')
      call('GET', '/api/places/stands').then(
        (x) => set({ stands: x.rows || {} }),
        () => {},
      );
    this.componentDidUpdate();
  }
  renderVals() {
    const list = S.elements,
      links = linksOf(list),
      by = new Map(list.map((c) => [c.id, c])),
      name = (id: string) => by.get(id)!.name,
      view = S.mapView;
    // What is shown: the focus first, then the types picked, then the search only marks
    const f = S.focus && by.has(S.focus.id) ? S.focus : null,
      near = f ? around(links, f.id, f.lv === 'all' ? 0 : +f.lv) : null;
    const kinds = [...new Set(list.map((c) => c.kind))].sort((a, b) => (TYPES.indexOf(a) + 1 || 99) - (TYPES.indexOf(b) + 1 || 99) || a.localeCompare(b)),
      only = S.mapOnly.filter((k) => kinds.includes(k));
    // 2.0b: looking inside, step by step: a cluster, then its CVMs, then one CVM, its node, then the node's network attachment.
    // Each step is a component and the kind of what is shown under it: its parts and what it needs directly, of that kind.
    const partsAll = new Map();
    list.forEach((c) => {
      if (c.part && by.has(c.part) && c.part !== c.id) partsAll.set(c.part, (partsAll.get(c.part) || []).concat(c.id));
    });
    const under = (id: string) => {
      const out = new Map(),
        add = (x: any) => {
          const c = by.get(x);
          if (c && x !== id) out.set(c.kind, uniq((out.get(c.kind) || []).concat(x)));
        };
      (partsAll.get(id) || []).forEach(add);
      links.forEach((l: any) => l.a === id && !l.all && add(l.b));
      return out;
    };
    const drill = ((S.mapDrill && S.mapDrill.steps) || []).filter((st) => by.has(st.id)),
      last = drill[drill.length - 1],
      drillIds = drill.length ? new Set(drill.map((st) => st.id).concat((under(last.id).get(last.kind) || []).filter((x: any) => !drill.some((st) => st.id === x)))) : null;
    // 2.0d: switches shown with their fabric
    if (drillIds)
      [...drillIds].forEach((x) => {
        const c = by.get(x);
        if (c && c.kind === 'Switch' && c.part && isFabric(by.get(c.part))) drillIds.add(c.part);
      });
    const shown = drillIds ? list.filter((c) => drillIds.has(c.id)) : list.filter((c) => (!near || near.has(c.id)) && (!only.length || only.includes(c.kind) || (f && c.id === f.id))),
      ids = new Set(shown.map((c) => c.id)),
      part = shown.length < list.length;
    const q = S.mapQ.trim().toLowerCase(),
      found = shown.filter((c) => !q || compText(c).includes(q)),
      onQ = (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => set({ mapQ: e.target.value });
    const loops = loopsOf(list, links),
      { steps, late } = startPlan(list, links, S.stands, startOrder),
      say = (x: string[]) =>
        x
          .map(name)
          .sort((a, b) => a.localeCompare(b))
          .join(', ');
    const pool = near ? list.filter((c) => near.has(c.id)) : list,
      count = (k: string) => pool.filter((c) => c.kind === k).length;
    const shared = f ? list.filter((c) => c.all && !near!.has(c.id) && c.id !== f.id) : [],
      fc = f && by.get(f.id);
    const focus = (id: string) => go(mapHref(id.startsWith('fold:') ? id.slice(5) : id, f ? f.lv : '1'));
    // Folding: the nodes and CVMs of a cluster show as one box until it is unfolded. 2.0d: the switches of a fabric fold into
    // the fabric's own box, when the fabric is shown.
    const partsOf = new Map();
    list.forEach((c) => {
      if (c.part && by.has(c.part) && c.part !== c.id) partsOf.set(c.part, (partsOf.get(c.part) || []).concat(c.id));
    });
    const foldOf = new Map();
    partsOf.forEach((m: any, cl: number) => {
      if (S.unfold.includes(cl as any) || drillIds) return;
      const fab = isFabric(by.get(cl as any));
      if (fab && !ids.has(cl as any)) return;
      m.forEach((x: any) => foldOf.set(x, fab ? cl : 'fold:' + cl));
    });
    const folded = (x: string) => partsOf.has(x) && foldOf.get(partsOf.get(x)[0]) === x, // a fabric with its switches in its box
      disp = (x: string) => foldOf.get(x) || x,
      real = (x: any) => (x.startsWith('fold:') ? partsOf.get(x.slice(5)) : folded(x) ? [x].concat(partsOf.get(x)) : [x]);
    const plural = (k: string) => (/s$/i.test(k) ? k : /(x|ch|sh)$/i.test(k) ? k + 'es' : k + 's'),
      noteOf = (c: Comp) =>
        (c.deps || [])
          .filter((d) => d.ids && d.ids.length)
          .map((d) => Math.min(d.need as any, d.ids!.length) + ' of ' + d.ids!.length + (by.has(d.ids![0]) ? ' ' + plural(by.get(d.ids![0])!.kind) : ''))
          .join(', ');
    const boxes: (BoxesRow | Comp | BoxesRow2)[] = [];
    shown.forEach((c) => {
      const fid = foldOf.get(c.id);
      if (!fid && folded(c.id)) {
        const sw = partsOf.get(c.id).map((x: any) => by.get(x));
        return boxes.push({
          ...c,
          note: ((c.meta as any)?.fabric?.mode || 'Fabric') + ': ' + sw.map((x: any) => x.name).join(', '),
          fqdns: c.fqdns.concat(sw.flatMap((x: any) => x.fqdns)),
          ips: c.ips.concat(sw.flatMap((x: any) => x.ips)),
        });
      }
      if (!fid) return boxes.push(noteOf(c) ? { ...c, note: noteOf(c) } : c);
      if (!fid.startsWith('fold:') || boxes.some((b: any) => b.id === fid)) return;
      const m = partsOf
          .get(c.part)
          .filter((x: any) => ids.has(x))
          .map((x: any) => by.get(x)),
        kinds = [...new Set(m.map((x: any) => x.kind))];
      boxes.push({
        restricted: false,
        all: '',
        deps: [],
        desc: '',
        id: fid,
        fold: c.part,
        many: true,
        name: by.get(c.part)!.name + ' nodes',
        kind: kinds
          .map(
            (k) =>
              m.filter((x: any) => x.kind === k).length +
              ' ' +
              plural(k as any)
                .toLowerCase()
                .replace('cvms', 'CVMs'),
          )
          .join(', '),
        env: by.get(c.part)!.env,
        fqdns: m.flatMap((x: any) => x.fqdns),
        ips: m.flatMap((x: any) => x.ips),
      } as any);
    });
    const dl = new Map();
    links.forEach((l: any) => {
      const a = disp(l.a),
        b = disp(l.b);
      if (a === b || !ids.has(l.a) || !ids.has(l.b)) return;
      const key = a + ' ' + b,
        was = dl.get(key);
      if (!was || (was.k === 'limit' && l.k === 'stop')) dl.set(key, { a, b, k: l.k, all: l.all });
    });
    // 2.0b: with every type shown, a link is not drawn when its end is reached anyway through other links: the cluster to a
    // node (through its CVM), the cluster to a switch (through its nodes). They still count for what stops. "Show them" draws them.
    const drawn = new Map(dl),
      implied = [];
    if (!only.length && !S.mapEvery) {
      const out = new Map();
      drawn.forEach((l: any) => out.set(l.a, (out.get(l.a) || []).concat(l)));
      const reach = (from: any, to: any, skip: any) => {
        const seen = new Set([from]),
          todo = [from];
        while (todo.length) {
          const x = todo.pop();
          for (const l of out.get(x) || []) {
            if (l === skip || seen.has(l.b)) continue;
            if (l.b === to) return true;
            seen.add(l.b);
            todo.push(l.b);
          }
        }
        return false;
      };
      [...drawn.entries()].forEach(([key, l]: any) => {
        if (!reach(l.a, l.b, l)) return;
        drawn.delete(key);
        out.set(
          l.a,
          out.get(l.a).filter((x: any) => x !== l),
        );
        implied.push(l);
      });
    }
    const hiddenReal = hiddenNear(links, ids),
      hid = new Map();
    hiddenReal.forEach((n: any, x: number) => hid.set(disp(x as any), (hid.get(disp(x as any)) || 0) + n));
    const impactOf = (sels: any) => {
      const r = impact(links, sels.flatMap(real)),
        gone = (x: any) => (r.stop as any).has(x as any) || sels.flatMap(real).includes(x),
        stop = new Set(),
        limit = new Set();
      boxes.forEach((b: any) => {
        const m = real(b.id);
        if (sels.includes(b.id)) return;
        if (m.every(gone)) stop.add(b.id);
        else if (m.some((x: any) => gone(x) || r.limit.has(x))) limit.add(b.id);
      });
      return { stop, limit, nStop: (r.stop as any).size, nLimit: r.limit.size };
    };
    const selD = S.mapSel && ids.has(S.mapSel) ? disp(S.mapSel) : S.mapSel && S.mapSel.startsWith('fold:') && boxes.some((b: any) => b.id === S.mapSel) ? S.mapSel : null;
    const fold = (cl: any, open: boolean) =>
      set({
        unfold: open ? S.unfold.concat(cl) : S.unfold.filter((x) => x !== cl),
        mapSel: open ? S.mapSel : isFabric(by.get(cl)) ? cl : 'fold:' + cl,
        mapAlso: [],
      });
    // what to look at inside the selected one: View its CVMs (4), View its node, View its network attachment (2 switches)
    const words = (k: string) => {
        const p = plural(k);
        return /^[A-Z][a-z]/.test(p) ? p[0].toLowerCase() + p.slice(1) : p;
      },
      viewLabel = (c: Comp, k: any, n: any) =>
        ['net', 'shield'].includes(shapeOf(k) as any) && (c.net || []).length
          ? 'View its network attachment (' + n + ' ' + (n === 1 ? (/^[A-Z][a-z]/.test(k) ? k.toLowerCase() : k) : words(k)) + ')'
          : 'View its ' + (n === 1 ? (/^[A-Z][a-z]/.test(k) ? k.toLowerCase() : k) : words(k) + ' (' + n + ')'),
      inside = (id: string) => {
        const c = by.get(id);
        if (!c) return [];
        return [...under(id).entries()].map(([k, xs]: any) => [
          viewLabel(c, k, xs.length),
          () => {
            const at = drill.findIndex((st) => st.id === id),
              steps = (at >= 0 ? drill.slice(0, at) : drill.length && drillIds!.has(id) ? drill : []).concat({ id, kind: k });
            set({ mapDrill: { steps }, mapSel: id, mapAlso: [] });
          },
        ]);
      };
    const actions = (id: string) => {
      const c = by.get(id),
        cl = id.startsWith('fold:') ? id.slice(5) : c && partsOf.has(id) ? id : c && c.part && partsOf.has(c.part) ? c.part : null;
      const more = id.startsWith('fold:') ? [] : inside(id);
      if (!cl || drillIds) return more;
      const open = S.unfold.includes(cl);
      return [[open ? 'Fold ' + by.get(cl)!.name : id.startsWith('fold:') ? 'Unfold' : 'Unfold ' + by.get(cl)!.name, () => fold(cl, !open)]].concat(more);
    };
    // the network attachment of the last one looked at: each vswitch, its bond mode, each card on its switch and port
    const lastC = last && by.get(last.id),
      attach =
        lastC && ['net', 'shield'].includes(shapeOf(last.kind) as any) && (lastC.net || []).length
          ? lastC.net.map(
              (v) =>
                v.name +
                (v.mode ? ' · ' + v.mode : '') +
                ': ' +
                (v.nics.length
                  ? v.nics
                      .map((n) => {
                        const sw = by.get(n.sw),
                          fab = sw && sw.part && isFabric(by.get(sw.part)) ? ' (fabric ' + by.get(sw.part)!.name + ')' : '';
                        return n.nic + ' → ' + (sw ? sw.name : 'a switch') + (n.port ? ' ' + n.port : '') + fab;
                      })
                      .join('; ')
                  : 'no card on a known switch'),
            )
          : [];
    // 2.2: the three views
    const NEW = ['world', 'run', 'need', 'talk'],
      isNew = NEW.includes(view),
      center = (k: string) => ({
        center: (S as any)[k + 'Cen'],
        setCenter: (id: string, cur: any) => set({ [k + 'Cen']: id, [k + 'Hist']: (S as any)[k + 'Hist'].concat(cur || []).slice(-30) }),
        canBack: (S as any)[k + 'Hist'].length > 0,
        back: () => {
          const hs = (S as any)[k + 'Hist'].slice();
          set({ [k + 'Cen']: hs.pop(), [k + 'Hist']: hs });
        },
      });
    const openCl = (id: string) => set({ over: { k: 'cl', id, tab: 'ov' } }),
      openVm = (cl: any, id: string) => set({ over: { k: 'vm', cl, id } });
    return {
      views22: [
        ['world', 'The whole company'],
        ['run', 'Where it runs'],
        ['need', 'What it needs'],
        ['talk', 'VM traffic'],
        ['order', 'Start order'], // 2.5e: beside them, as in the validated picture
      ].map(([id, n]) => ({
        name: n,
        on: view === id,
        bg: view === id ? '#ffffff' : 'transparent',
        fw: view === id ? 600 : 500,
        pick: () => set({ mapView: id }),
      })),
      oldView: !isNew,
      v22: isNew,
      view22: !isNew ? null : view === 'world' ? (
        <>
          <WorldMap
            call={call}
            admin={S.role === 'Admin'}
            nav={S.wmNav}
            setNav={(v: any) => set({ wmNav: v })}
            openVm={(ref: string) => {
              const [, cl, ...id] = ref.split(':');
              openVm(cl, id.join(':'));
            }}
            openCl={(id: string) => set({ over: { k: 'cl', id, tab: 'vm' } })}
            /* 2.5d: the VMs of a cluster, in a table */
            /* 2.5d: the VMs of a cluster, in a table */
            openComp={(id: string) => go(compHref(id))}
          />
          <TwoCards />
        </>
      ) : view === 'run' ? (
        <RunView list={list} subnets={S.subnets} openCl={openCl} openVm={openVm} findVm={(q: string) => call('GET', `/api/vms/find?q=${encodeURIComponent(q)}`).catch(() => ({ vms: [], more: 0 }))} />
      ) : view === 'need' ? (
        <NeedView list={list} openCl={openCl} {...center('need')} />
      ) : (
        <TalkView load={() => call('GET', '/api/traffic')} openVm={openVm} openComp={(id: string) => go(compHref(id))} {...center('talk')} />
      ),
      add: () => {
        S.compEdit = null;
        S.compBack = 'DepMap';
      },
      q: S.mapQ,
      onQ,
      views: [
        ['levels', 'By levels'],
        ['map', 'Map'],
        ['tree', 'Tree'],
        ['list', 'List'],
      ].map(([id, n]) => ({
        name: n,
        on: view === id,
        bg: view === id ? '#ffffff' : 'transparent',
        fw: view === id ? 600 : 500,
        pick: () => set({ mapView: id }),
      })),
      // 2.1: Nutanix Central, Prism Centrals by region, vCenters, clusters, others by type, fabrics; then a Prism Central, a cluster, a CVM
      vLevels: view === 'levels' && list.length > 0,
      levelsView:
        view === 'levels' ? (
          <LevelMap
            list={list}
            view={S.mapLv || { v: 'all' }}
            setView={(v: any) => set({ mapLv: v })}
            open={(id: string) => go(compHref(id))}
            byType={(k: any) => set({ mapView: 'map', mapOnly: [k], mapDrill: null })}
            match={q ? (c: any) => compText(c).includes(q) : null}
          />
        ) : null,
      empty: !list.length && !isNew,
      none: !isNew && !!q && !found.length && shown.length > 0,
      vMap: view === 'map' && shown.length > 0,
      vList: view === 'list' && found.length > 0,
      vTree: view === 'tree' && found.length > 0,
      treeView: view === 'tree' ? <MapTree list={shown} /> : null,
      vOrder: view === 'order' && list.length > 0,
      notOrder: !['order', 'levels', ...NEW].includes(view) && list.length > 0,
      // focus
      isFocus: !!f,
      fName: fc ? fc.name : '',
      fKind: fc ? fc.kind : '',
      levels: [
        ['1', '1 level'],
        ['2', '2 levels'],
        ['all', 'Everything linked'],
      ].map(([v, n]) => ({
        name: n,
        on: !!f && f.lv === v,
        bg: f && f.lv === v ? '#ffffff' : 'transparent',
        fw: f && f.lv === v ? 600 : 500,
        pick: () => go(mapHref(f!.id, v)),
      })),
      fTab: f ? tabHref(mapHref(f.id, f.lv)) : '',
      fPage: f ? compHref(f.id) : '',
      fShared: shared.length ? 'It also uses what everything uses: ' + say(shared.map((c) => c.id)) + '.' : '',
      // types
      types: [{ name: 'All types', n: pool.length, on: !only.length, pick: () => set({ mapOnly: [] }) }]
        .concat(
          kinds
            .filter((k) => count(k) > 0 || only.includes(k))
            .map((k) => ({
              name: k,
              n: count(k),
              on: only.includes(k),
              pick: () => set({ mapOnly: only.includes(k) ? only.filter((x) => x !== k) : only.concat(k) }),
            })),
        )
        .map((t) => ({ ...t, bg: t.on ? '#101a3a' : '#ffffff', fg: t.on ? '#ffffff' : '#101a3a', label: t.name + ', ' + t.n })),
      showing: part ? 'Showing ' + shown.length + ' of ' + list.length + ' components.' : list.length + ' components.',
      isPart: part && !drillIds,
      drill: !!drillIds,
      crumbs: drill.map((st, i) => ({
        name: by.get(st.id)!.name,
        what:
          '› ' +
          (['net', 'shield'].includes(shapeOf(st.kind) as any) && (by.get(st.id)!.net || []).length
            ? 'its network attachment'
            : 'its ' +
              ((under(st.id).get(st.kind) || []).length === 1 && /^[A-Z][a-z]/.test(st.kind) ? st.kind.toLowerCase() : (under(st.id).get(st.kind) || []).length === 1 ? st.kind : words(st.kind))) +
          (i < drill.length - 1 ? ' ›' : ''),
        go: () => set({ mapDrill: { steps: drill.slice(0, i + 1) }, mapSel: st.id, mapAlso: [] }),
        cur: i === drill.length - 1,
      })),
      leaveDrill: () => set({ mapDrill: null, mapSel: last ? last.id : S.mapSel }),
      hasAttach: attach.length > 0,
      attach,
      hasImplied: view === 'map' && !only.length && (implied.length > 0 || !!S.mapEvery),
      everyLink: !!S.mapEvery,
      implied: S.mapEvery ? 'Every link is drawn.' : nOf(implied.length, 'link is', 'links are') + ' not drawn: other links already lead there.',
      impliedBtn: S.mapEvery ? 'Only the direct ones' : 'Show them',
      toggleImplied: () => set({ mapEvery: !S.mapEvery }),
      showAll: () => {
        set({ mapOnly: [], mapDrill: null });
        if (f) go('DepMap');
      },
      mapView: (
        <MapView
          key={(f ? f.id + f.lv : 'all') + only.join() + (drillIds ? '|' + drill.map((st) => st.id + st.kind).join() : '')}
          list={boxes}
          links={[...drawn.values()]}
          impactOf={impactOf}
          hidden={hid}
          sel={selD}
          also={S.mapAlso.map(disp)}
          onAlso={(x: any) => set({ mapAlso: x })}
          actions={actions}
          onDouble={(id: string) => (id.startsWith('fold:') ? fold(id.slice(5), true) : go(compHref(id)))}
          match={q ? new Set(found.map((c) => disp(c.id))) : null}
          q={S.mapQ}
          onQ={onQ}
          onSel={(id: string) => set({ mapSel: id, mapAlso: [] })}
          onFocus={focus}
          tabHref={(id: string) => tabHref(id.startsWith('fold:') ? mapHref(id.slice(5)) : compHref(id))}
          onOpen={(id: string) => go(compHref(id.startsWith('fold:') ? id.slice(5) : id))}
        />
      ),
      rows: found
        .slice()
        .sort(byName)
        .map((c) => ({
          name: c.name,
          kind: c.kind,
          icon: icon(c.kind),
          fq: c.fqdns.join('\n'),
          ip: c.ips.join('\n'),
          needs: say(links.filter((l: any) => l.a === c.id && !l.all).map((l: any) => l.b)),
          used: c.all ? 'Everything' : say(links.filter((l: any) => l.b === c.id).map((l: any) => l.a)),
          open: (openComp as any)(c.id),
          href: compHref(c.id),
        })),
      steps: steps
        .map((x: any) => ({
          title: x.title,
          hint: x.hint,
          items: x.ids
            .map((id: string) => by.get(id))
            .sort(byName)
            .map((c: any) => ({
              name: c.name,
              icon: icon(c.kind),
              sub: ndbOrder(c) || c.ips[0] || c.fqdns[0] || c.kind,
              open: (openComp as any)(c.id),
              href: compHref(c.id),
            })),
        }))
        .concat(
          // the VMs of each cluster, which have no component of their own
          list.some((c) => (c.meta as any)?.cap?.vms)
            ? [
                {
                  title: 'The VMs of each cluster',
                  hint: 'Databases first, then applications, then web servers.',
                  items: list
                    .filter((c) => (c.meta as any)?.cap?.vms)
                    .sort(byName)
                    .map((c) => ({
                      name: 'VMs of ' + c.name,
                      icon: icon('Server'),
                      sub:
                        (c.meta as any).cap.vms +
                        ((c.meta as any).cap.vms === 1 ? ' VM' : ' VMs') +
                        ((c.meta as any).cap.vmsOn != null ? ', ' + (c.meta as any).cap.vmsOn + ' on at the last reading' : ''),
                      open: (e: any) => {
                        if (e && e.preventDefault) e.preventDefault();
                        set({ over: { k: 'cl', id: c.id, tab: 'ov' } }); // 2.5d: it opened empty, on a tab with no such name (Jerem, 18 December 21:27)
                      },
                      href: compHref(c.id),
                    })),
                },
              ]
            : [],
        )
        .map((x, i) => ({ ...x, n: i + 1, hasHint: !!x.hint })),
      hasLoops: loops.length > 0,
      loops: loops.map((g: any) => g.map(name).join(' and ')),
      hasNotes: late.length > 0,
      notes: late.map((l: any) => name(l.a) + ' stops without ' + name(l.b) + ', which starts after it: check this dependency, or run ' + name(l.b) + ' somewhere else.'),
      print: () => window.print(),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<DepMap['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="DepMap" v={v as any}>
      <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
        <div className="row wrap middle gap-16">
          <h1 className="h1" style={{ flex: '1 1 300px' }}>
            Dependency map
          </h1>
          {v.isAdmin ? (
            <a onClick={v.add} href="#CompEdit" className="noprint btn main">
              <Icon name="plus" />
              Add a component
            </a>
          ) : null}
        </div>
        <div className="noprint row wrap middle" style={{ gap: '12px 16px' }}>
          {v.oldView ? (
            <div style={{ position: 'relative', flex: '1 1 320px' }}>
              <label htmlFor="mq" className="muted" style={{ position: 'absolute', left: '18px', top: '17px' }}>
                <Icon name="search" size={22} />
              </label>
              <input
                id="mq"
                type="search"
                aria-label="Find a component"
                value={v.q}
                onChange={v.onQ}
                placeholder="Name, type, FQDN or IP address"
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
          ) : null}
          <div role="group" aria-label="View" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
            {v.views22?.map((e, i) => (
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
          <div role="group" aria-label="Other views" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
            <span className="fs-14 muted" style={{ alignSelf: 'center', padding: '0 6px' }}>
              Other views
            </span>
            {v.views?.map((e, i) => (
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
        </div>
        {v.isFocus ? (
          <section aria-label="Focus" className="noprint col gap-10" style={{ padding: '14px 18px', borderRadius: '16px', background: '#e3e9ff' }}>
            <div className="row wrap middle" style={{ gap: '10px 16px' }}>
              <p className="m-0" style={{ flex: '1 1 320px' }}>
                {'Focus on '}
                <strong className="w-650">{v.fName}</strong>
                {', '}
                {v.fKind}: only what it needs and what needs it.
              </p>
              <div role="group" aria-label="How far" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#c9d4fb' }}>
                {v.levels?.map((v_, i) =>
                  ((v) => (
                    <button
                      key={i}
                      type="button"
                      onClick={v?.pick}
                      aria-pressed={v?.on}
                      style={{ minHeight: '40px', padding: '0 14px', border: '0', borderRadius: '10px', color: '#101a3a', background: v?.bg, fontWeight: v?.fw }}
                    >
                      {v?.name}
                    </button>
                  ))({ ...v, ...v_ }),
                )}
              </div>
            </div>
            <div className="row wrap gap-8">
              <a
                href="#DepMap"
                className="inline-row middle centered gap-8 w-600 border-box ink"
                style={{
                  minHeight: '44px',
                  padding: '0 16px',
                  borderRadius: '12px',
                  textDecoration: 'none',
                  border: '1px solid #dce1ee',
                  background: '#ffffff',
                }}
              >
                Back to the full map
              </a>
              <a
                href={v.fPage}
                className="inline-row middle centered gap-8 w-600 border-box ink"
                style={{
                  minHeight: '44px',
                  padding: '0 16px',
                  borderRadius: '12px',
                  textDecoration: 'none',
                  border: '1px solid #dce1ee',
                  background: '#ffffff',
                }}
              >
                Open its page
              </a>
              <a
                href={v.fTab}
                target="_blank"
                rel="noopener"
                className="inline-row middle centered gap-8 w-600 border-box ink"
                style={{
                  minHeight: '44px',
                  padding: '0 16px',
                  borderRadius: '12px',
                  textDecoration: 'none',
                  border: '1px solid #dce1ee',
                  background: '#ffffff',
                }}
              >
                Open this view in a new tab
              </a>
            </div>
            {v.fShared ? (
              <p className="m-0 fs-15" style={{ color: '#33406a' }}>
                {v.fShared}
              </p>
            ) : null}
          </section>
        ) : null}
        {v.notOrder ? (
          <>
            <div className="noprint row wrap middle gap-8">
              <span id="tl" className="fs-15 muted" style={{ marginRight: '4px' }}>
                Show
              </span>
              <div role="group" aria-labelledby="tl" style={{ display: 'contents' }}>
                {v.types?.map((t, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={t?.pick}
                    aria-pressed={t?.on}
                    aria-label={t?.label}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '8px',
                      minHeight: '40px',
                      padding: '0 14px',
                      border: '1px solid #dce1ee',
                      borderRadius: '20px',
                      color: t?.fg,
                      background: t?.bg,
                      fontWeight: '500',
                    }}
                  >
                    {t?.name}
                    <span className="mono" style={{ fontSize: '13px', opacity: '0.75' }}>
                      {t?.n}
                    </span>
                  </button>
                ))}
              </div>
            </div>
            <div role="status" className="row wrap middle muted fs-15" style={{ gap: '8px 14px' }}>
              <span>
                {v.showing}
                {' Ctrl+click or middle-click a component to open its page in a new tab.'}
              </span>
              {v.isPart ? (
                <button
                  type="button"
                  onClick={v.showAll}
                  className="accent w-600"
                  style={{ minHeight: '36px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent', textDecoration: 'underline' }}
                >
                  Show everything
                </button>
              ) : null}
              {v.hasImplied ? (
                <>
                  <span>{v.implied}</span>
                  <button
                    type="button"
                    onClick={v.toggleImplied}
                    aria-pressed={v.everyLink}
                    className="accent w-600"
                    style={{ minHeight: '36px', padding: '0 12px', border: '0', borderRadius: '10px', background: 'transparent', textDecoration: 'underline' }}
                  >
                    {v.impliedBtn}
                  </button>
                </>
              ) : null}
            </div>
          </>
        ) : null}
        {v.none ? (
          <p role="status" className="m-0 muted">
            Nothing matches this search.
          </p>
        ) : null}
        {v.empty ? <p className="m-0 muted">No component yet. An admin adds them.</p> : null}
        {v.drill ? (
          <>
            <nav aria-label="Looking inside" className="noprint row wrap middle ink" style={{ gap: '6px 8px', padding: '10px 14px', borderRadius: '14px', background: '#e3e9ff' }}>
              <span className="w-600" style={{ marginRight: '4px' }}>
                Looking inside:
              </span>
              {v.crumbs?.map((c, i) => (
                <Fragment key={i}>
                  <button
                    type="button"
                    onClick={c?.go}
                    aria-current={c?.cur}
                    className="accent w-600"
                    style={{ minHeight: '36px', padding: '0 10px', border: '0', borderRadius: '10px', background: '#ffffff' }}
                  >
                    {c?.name}
                  </button>
                  <span className="muted">{c?.what}</span>
                </Fragment>
              ))}
              <button
                type="button"
                onClick={v.leaveDrill}
                className="push ink w-600"
                style={{ minHeight: '36px', padding: '0 12px', border: '1px solid #8a94b3', borderRadius: '10px', background: '#ffffff' }}
              >
                Back to the whole map
              </button>
            </nav>
            {v.hasAttach ? (
              <ul aria-label="Network attachment" className="m-0 mono fs-14 col gap-4" style={{ padding: '12px 16px 12px 34px', borderRadius: '14px', background: '#eef1f8' }}>
                {v.attach?.map((a, i) => (
                  <li key={i}>{a}</li>
                ))}
              </ul>
            ) : null}
          </>
        ) : null}
        {v.v22 ? <div>{v.view22}</div> : null}
        {v.vLevels ? <div>{v.levelsView}</div> : null}
        {v.vMap ? <div className="min-0">{v.mapView}</div> : null}
        {v.vTree ? <div className="min-0">{v.treeView}</div> : null}
        {v.vList ? (
          <div className="scroll-x">
            <table className="t left" style={{ width: '100%', minWidth: '900px' }}>
              <thead>
                <tr>
                  <th scope="col" className="th" style={{ width: '24%' }}>
                    Component
                  </th>
                  <th scope="col" className="th" style={{ width: '34%' }}>
                    FQDN and IP addresses
                  </th>
                  <th scope="col" className="th" style={{ width: '21%' }}>
                    Depends on
                  </th>
                  <th scope="col" className="th" style={{ width: '21%' }}>
                    Used by
                  </th>
                </tr>
              </thead>
              <tbody>
                {v.rows?.map((r, i) => (
                  <tr key={i}>
                    <th scope="row" className="w-400" style={{ padding: '4px 12px', borderBottom: '1px solid #dce1ee' }}>
                      <a onClick={r?.open} href={r?.href} className="row middle gap-12 ink" style={{ minHeight: '60px', borderRadius: '12px', textDecoration: 'none' }}>
                        <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#e3e9ff' }}>
                          {r?.icon}
                        </span>
                        <span className="min-0">
                          <span className="block w-600 accent break" style={{ lineHeight: '1.3' }}>
                            {r?.name}
                          </span>
                          <span className="block fs-15 muted">{r?.kind}</span>
                        </span>
                      </a>
                    </th>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                      <div className="mono row wrap pre-line break" style={{ fontSize: '13px', gap: '0 16px' }}>
                        <span>{r?.fq}</span>
                        <span>{r?.ip}</span>
                      </div>
                    </td>
                    <td className="td">{r?.needs}</td>
                    <td className="td">{r?.used}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {v.vOrder ? (
          <>
            <div className="row wrap top gap-16">
              <p className="m-0 muted" style={{ flex: '1 1 420px', maxWidth: '72ch' }}>
                {'After a power cut, start in this order, one step at a time. To shut down, begin with the last step. Keep a printed copy: '}
                {v.app}
                {' may be off too.'}
              </p>
              <span className="noprint">
                <button type="button" onClick={v.print} className="btn" style={{ textDecoration: 'none' }}>
                  Print
                </button>
              </span>
            </div>
            {v.hasLoops ? (
              <div className="row gap-12" style={{ padding: '14px 18px', borderRadius: '14px', background: '#ffe2a3', color: '#4a2f00' }}>
                <Icon name="warning" />
                <div className="min-0">
                  {v.loops?.map((l: any, i) => (
                    <div key={i}>
                      <strong className="w-650">{l}</strong>
                      {' need each other, so none of them can start first.'}
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
            <ol className="m-0 col gap-8" style={{ listStyle: 'none', padding: '0' }}>
              {v.steps?.map((s, i) => (
                <li key={i} className="row top" style={{ gap: '8px 16px', padding: '14px', borderRadius: '16px', background: '#eef1f8', breakInside: 'avoid' }}>
                  <span className="mono fixed-size w-600" style={{ minWidth: '44px', fontSize: '26px', lineHeight: '40px', textAlign: 'center' }}>
                    {s?.n}
                  </span>
                  <div className="grow min-0 col gap-10">
                    <div className="row wrap baseline border-box" style={{ gap: '2px 12px', minHeight: '40px', paddingTop: '6px' }}>
                      <h2 className="h2">{s?.title}</h2>
                      {s?.hasHint ? <span className="muted">{s?.hint}</span> : null}
                    </div>
                    <div className="gap-8" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(250px, 100%), 1fr))' }}>
                      {s?.items?.map((r: any, i: number) => (
                        <a
                          key={i}
                          onClick={r?.open}
                          href={r?.href}
                          className="row middle gap-12 min-0 border-box ink"
                          style={{ minHeight: '56px', padding: '6px 12px', borderRadius: '12px', background: '#ffffff', textDecoration: 'none' }}
                        >
                          <span className="accent row">{r?.icon}</span>
                          <span className="min-0" style={{ lineHeight: '1.3' }}>
                            <span className="block w-600 break">{r?.name}</span>
                            <span className="block mono muted break" style={{ fontSize: '13px' }}>
                              {r?.sub}
                            </span>
                          </span>
                        </a>
                      ))}
                    </div>
                  </div>
                </li>
              ))}
            </ol>
            {v.hasNotes ? (
              <section className="col gap-16 min-0">
                <h2 className="h2">Good to know</h2>
                <ul className="m-0 col gap-4" style={{ paddingLeft: '20px' }}>
                  {v.notes?.map((l: any, i: number) => (
                    <li key={i}>{l}</li>
                  ))}
                </ul>
              </section>
            ) : null}
          </>
        ) : null}
      </div>
    </Shell>
  );
}
