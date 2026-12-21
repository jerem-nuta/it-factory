// 2.5e: Components in two views, Management and Application (Jerem, 18 December 13:50: "have a management view and an application view. NDB is
// management view, oracle deployed by ndb is in application"; the pictures were validated at 21:52). The tree of Administration, Components, and
// the one of the Dependency map. A Nutanix cluster opens on its CVMs, a CVM on its host (21:46).
// What each component sits under, its words and its state come from the server (itfactory/views.py); nothing is guessed here.
import React from 'react';
import { MONO, n_of, when, words } from './kit';
import { icon } from './map';
import type { Comp, StateTree } from './core/answers';

export const VIEWS = [
  ['management', 'Management', 'What runs the platform', 'hub', 'Name, type, FQDN or IP address'],
  ['application', 'Application', 'What runs for people', 'app', 'Name, engine, VM, NDB, application or team'],
];
// the view of a component type; every type that the server does not name is in Management
export const viewOf = (tree: StateTree, kind: string) => (tree && tree.views)?.[kind] || 'management';
const MOST = 50; // the VMs shown under one component; its page and the map have them all
const FEW = 10; // an engine with no more databases than this is open at first
// open at the first visit; the network, the storage, the services and the power stay closed, as in the validated picture
const OPEN0 = ['pc', 'vc', 'nsx', 'ndb', 'k8s', 'hyperv', 'clusters', 'db', 'apps', 'k8sapps'];
const NS_FOLDER = { id: 'k8sapps', name: 'Kubernetes applications', parent: '', types: [] };

const byName = (a: any, b: any) => a.name.localeCompare(b.name, undefined, { numeric: true });
// several of a type: Switches, directories, DNS services; Storage and Power stay as they are
const SAME = /^(storage|object storage|backup|power|network|nodes)$/i;
const many = (k: any) => (SAME.test(k) || /s$/i.test(k) ? k : /[^aeiou]y$/i.test(k) ? k.slice(0, -1) + 'ies' : /(x|ch|sh)$/i.test(k) ? k + 'es' : k + 's');
// Switches, firewalls: a capital only at the start, and in a name such as DNS or ESXi
const listed = (a: any[]) => a.map((k: any, i: number) => (i && /^[A-Z][^A-Z]*$/.test(k) ? k[0].toLowerCase() + k.slice(1) : k)).join(', ');
// under a cluster its CVMs, then its hosts, then the rest
const rank = (c: any) => (c.kind === 'CVM' ? 0 : /^(node|nodes|.* host)$/i.test(c.kind || '') ? 1 : 2);

// What a state says: Running; Read at 21:40; and, once its reading is older than a day, the day (the server makes it grey)
export const stateWords = ([, what, at]: any) => {
  if (!at) return what;
  const today = new Date(at).toDateString() === new Date().toDateString();
  return what + (what === 'Read' && today ? ' at ' : ' on ') + when(at);
};

// The folders of a view, with their components and what is under each.
// list: the components; info: {els, ns} of GET /api/components/views, or null for a person who is no admin, and until it is there;
// text(c): what a search looks in. Gives { folders, n }.
export function viewFolders({ list, info, tree, view, text }: { list: any; info: any; tree: any; view: string; text: any }) {
  const at = (c: any) => (info && info.els)?.[c.id] || {},
    mine = list.filter((c: any) => viewOf(tree, c.kind) === view),
    by = new Map(mine.map((c: any) => [c.id, c])),
    all = new Map(list.map((c: any) => [c.id, c])),
    names = view === 'application' ? (info && info.ns) || [] : [],
    nsBy = new Map(names.map((n: any) => [n.key, n]));
  const above = (c: any) => {
    const up = 'up' in at(c) ? at(c).up : c.part;
    return up && up !== c.id && by.has(up) ? up : '';
  };
  // two that sit under each other stand on their own: nothing is lost from the page
  const loops = (c: any) => {
    const seen = new Set();
    for (let x = c; x; x = by.get(above(x))) {
      if (seen.has(x.id)) return true;
      seen.add(x.id);
    }
    return false;
  };
  const under = new Map();
  mine.forEach((c: any) => {
    const up = loops(c) ? '' : above(c);
    under.set(up, (under.get(up) || []).concat(c));
  });
  const looked = (x: any) => [x.name, x.as, x.a, x.b, x.m, x.by && x.by.name].filter(Boolean).join(' ').toLowerCase(),
    vm = (own: string, r: any) => ({
      ...r,
      key: own + '|' + r.key,
      kind: r.vm ? (/^DB server/.test(r.as) ? 'DB server' : /^Node/.test(r.as) ? 'Node' : 'VM') : r.as,
      kids: [],
      text: looked(r),
    }),
    space = (n: any, key?: string) => ({
      ...n,
      key: key || n.key,
      kind: 'Namespace',
      kids: key ? [] : (n.rows || []).map((r: any) => ({ ...r, kind: 'Workload', k8s: n.k8s, kids: [], text: looked(r) })),
      text: looked(n),
    });
  const leaf = (c: any, key: string) => {
    const x = at(c),
      first = c.kind === 'vCenter' ? (c.fqdns || [])[0] || (c.ips || [])[0] : (c.ips || [])[0] || (c.fqdns || [])[0];
    return {
      key,
      c,
      name: c.name,
      kind: c.kind,
      as: x.as || c.kind,
      a: x.a,
      b: x.b,
      m: x.m || (x.a && x.b ? '' : first) || '',
      st: x.st,
      by: x.by,
      kids: [],
      text: (text ? text(c) : '') + ' ' + looked({ ...x, name: c.name }),
    };
  };
  const node = (c: any) => {
    const x = at(c),
      own = 'c:' + c.id;
    return {
      ...leaf(c, own),
      kids: (under.get(c.id) || [])
        .slice()
        .sort((a: any, b: any) => rank(a) - rank(b) || byName(a, b))
        .map(node)
        .concat(
          (x.els || []).filter((id: string) => all.has(id)).map((id: string) => ({ ...leaf(all.get(id), own + '|c:' + id), also: true })), // the databases of an application: in their folder too
          (x.ns || []).filter((k: any) => nsBy.has(k)).map((k: any) => ({ ...space(nsBy.get(k), own + '|' + k), also: true })),
          (x.rows || []).map((r: any) => vm(own, r)),
        ),
    };
  };
  const folders = (tree && tree.folders) || [],
    typeAt = new Map();
  folders.forEach((f: any) => (f.types || []).forEach((k: any) => typeAt.has(k.toLowerCase()) || typeAt.set(k.toLowerCase(), f.id)));
  const inside = new Map();
  (under.get('') || [])
    .slice()
    .sort(byName)
    .forEach((c: any) => {
      const f = typeAt.get((c.kind || '').toLowerCase()) || '';
      inside.set(f, (inside.get(f) || []).concat(node(c)));
    });
  if (names.length)
    inside.set(
      NS_FOLDER.id,
      names.map((n: any) => space(n)),
    );
  const make = (f: any) => {
    const subs = f.id ? folders.filter((x: any) => x.parent === f.id).map(make) : [],
      nodes = inside.get(f.id) || [],
      n = nodes.length + subs.reduce((a: any, x: any) => a + x.n, 0),
      at_ = (k: any) => (f.types || []).indexOf(k),
      kinds = [...new Set(nodes.map((x: any) => x.kind))].sort((x, y) => at_(x) - at_(y)), // in the order of the folder
      shown = subs.filter((x: any) => x.n);
    return {
      key: 'f:' + f.id,
      name: f.name,
      subs,
      nodes,
      n,
      says: shown.length ? shown.map((x: any) => x.name).join(', ') : kinds.length === 1 && (kinds[0] === f.name || (f.types || []).length < 2) ? '' : listed(kinds.map(many)),
    };
  };
  const top = folders
    .filter((f: any) => !f.parent)
    .concat(names.length && !folders.some((f: any) => f.id === NS_FOLDER.id) ? [NS_FOLDER] : [], [{ id: '', name: 'Not in a folder', types: [] }])
    .map(make)
    .filter((f: any) => f.n);
  return { folders: top, n: mine.length + names.length };
}

// What is open at the first visit: the managers, the databases by engine, the applications
export const firstOpen = (folders: any) => folders.flatMap((f: any) => (OPEN0.includes(f.key.slice(2)) ? [f.key].concat(f.subs.filter((x: any) => x.n && x.n <= FEW).map((x: any) => x.key)) : []));
// Everything that can be opened
export const everyKey = (folders: any) => {
  const out: any[] = [],
    node = (x: any) => x.kids.length && (out.push(x.key), x.kids.forEach(node)),
    folder = (f: any) => (out.push(f.key), f.subs.forEach(folder), f.nodes.forEach(node));
  folders.forEach(folder);
  return out;
};

// The lines of the tree, in order. A search opens what holds a match, and shows only that; what matches can still be opened, on all that is under it.
export function viewRows(folders: any, q: string, isOpen: () => boolean) {
  const want = (q || '').trim().toLowerCase().split(/\s+/).filter(Boolean),
    out: any[] = [],
    seen = { comps: 0, vms: 0 };
  const look = (x: any) => {
    const below = x.kids.map(look).some(Boolean);
    x.hit = !want.length || want.every((w: any) => x.text.includes(w));
    x.has = want.length > 0 && below;
    if (want.length && x.hit && !x.also) seen[x.c || x.kind === 'Namespace' ? 'comps' : 'vms']++;
    return x.hit || below;
  };
  const put = (x: any, depth: any, free: boolean) => {
    const by = (isOpen as any)(x.key),
      kids = free || (x.hit && by) ? x.kids : x.kids.filter((y: any) => y.hit || y.has),
      open = kids.length > 0 && (by || (!free && x.has));
    out.push({ t: 'row', key: x.key, x, depth, n: x.kids.length, open });
    if (!open) return;
    kids.slice(0, MOST).forEach((y: any) => put(y, depth + 1, free || (x.hit && by)));
    if (kids.length > MOST) out.push({ t: 'more', key: x.key + '|more', x, n: kids.length - MOST, depth: depth + 1 });
  };
  const folder = (f: any, depth: number) => {
    const nodes = f.nodes.filter((x: any) => x.hit || x.has),
      n = want.length ? f.seen : f.n,
      open = want.length > 0 || (isOpen as any)(f.key);
    if (!n) return;
    out.push({ t: 'folder', key: f.key, name: f.name, n, says: f.says, depth, open });
    if (!open) return;
    f.subs.forEach((x: any) => folder(x, depth + 1));
    nodes.forEach((x: any) => put(x, depth + 1, !want.length));
  };
  const count = (f: any) => (f.seen = f.nodes.map(look).filter(Boolean).length + f.subs.reduce((a: any, x: any) => a + count(x), 0));
  folders.forEach(count);
  folders.forEach((f: any) => folder(f, 0));
  return { rows: out, seen };
}

// ---------- what is drawn
const CHIP: any = { ok: ['#d8f3e6', '#07452f'], warn: ['#fff1d6', '#5c3b00'], bad: ['#fde0dd', '#8c0f16'], info: ['#e3e9ff', '#1b2f8f'] };
export const StateChip = ({ st, t }: { st: any; t: { ink: string; soft: string; line: string; accent: string; muted: string; pick: string; rule: string } }) =>
  st && st.length ? (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        minHeight: 26,
        padding: '0 10px',
        borderRadius: 999,
        fontSize: 14,
        fontWeight: 600,
        whiteSpace: 'nowrap',
        background: (CHIP[st[0]] || [t.soft])[0],
        color: (CHIP[st[0]] || [0, t.ink])[1],
      }}
    >
      {stateWords(st)}
    </span>
  ) : null;
const line = (d: string, w = 2, size = 18) => (
  <svg aria-hidden width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" style={{ flex: 'none' }}>
    <path d={d} />
  </svg>
);
const chev = (open: any) => line(open ? 'M6 9l6 6 6-6' : 'M9 6l6 6-6 6');
export const FOLDER = 'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z';
const mono = (v: any) => <span style={{ fontFamily: MONO, fontSize: 14, overflowWrap: 'anywhere' }}>{v}</span>;
// 10.68.40.11 · IPMI 10.68.41.11
const address = (m: any) => {
  const [a, b] = m.split(' · IPMI ');
  return b ? [mono(a), ' · IPMI ', <span key="i">{mono(b)}</span>] : mono(m);
};
const btnOf = (t: any) => ({
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: 8,
  minHeight: 44,
  padding: '0 14px',
  borderRadius: 12,
  border: '1px solid ' + t.rule,
  background: '#ffffff',
  color: t.ink,
  font: 'inherit',
  fontSize: 15,
  fontWeight: 600,
  textDecoration: 'none',
  boxSizing: 'border-box',
  cursor: 'pointer',
});

// The two cards: how many are in each view, and what each is for
export function ViewCards({ t, view, setView, counts }: { t: any; view: any; setView: any; counts: any }) {
  return (
    <div role="group" aria-label="Views" style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
      {VIEWS.map(([id, name, what, ic]) => {
        const on = view === id;
        return (
          <button
            key={id}
            type="button"
            aria-pressed={on}
            onClick={() => setView(id)}
            style={{
              flex: '1 1 320px',
              minWidth: 0,
              boxSizing: 'border-box',
              display: 'flex',
              alignItems: 'center',
              gap: 14,
              padding: on ? '14px 18px' : '15px 19px',
              borderRadius: 14,
              border: (on ? 2 : 1) + 'px solid ' + (on ? t.ink : t.rule),
              background: on ? '#ffffff' : t.soft,
              color: t.ink,
              font: 'inherit',
              textAlign: 'left',
              cursor: 'pointer',
            }}
          >
            <span
              style={{
                flex: 'none',
                width: 42,
                height: 42,
                borderRadius: 12,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                background: on ? t.ink : '#ffffff',
                color: on ? '#ffffff' : t.ink,
              }}
            >
              {icon('', 22, ic)}
            </span>
            <span style={{ minWidth: 0 }}>
              <span style={{ display: 'block', fontWeight: 650, fontSize: 17 }}>
                {name} <span style={{ fontWeight: 500, color: t.muted }}>{counts[id]}</span>
              </span>
              <span style={{ display: 'block', color: t.muted, fontSize: 15 }}>{what}</span>
            </span>
          </button>
        );
      })}
    </div>
  );
}

// One line of the tree: a folder, a component, a VM or a namespace
function Row({ r, t, toggle, act }: { r: any; t: any; toggle: any; act: any }) {
  const pad = 8 + r.depth * 28;
  if (r.t === 'folder')
    return (
      <li>
        <button
          type="button"
          aria-expanded={r.open}
          onClick={toggle}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            width: '100%',
            minHeight: 48,
            boxSizing: 'border-box',
            padding: '0 16px 0 ' + pad + 'px',
            border: 0,
            borderRadius: 12,
            background: t.soft,
            color: t.ink,
            font: 'inherit',
            textAlign: 'left',
            cursor: 'pointer',
          }}
        >
          {chev(r.open)}
          <span style={{ color: t.accent, display: 'flex' }}>{line(FOLDER, 1.8, 20)}</span>
          <span style={{ fontWeight: 650 }}>{r.name}</span>
          <span style={{ marginLeft: 4, padding: '1px 9px', borderRadius: 8, background: '#ffffff', color: t.muted, fontSize: 14, fontWeight: 600 }}>{r.n}</span>
          {!r.open && r.says ? <span style={{ marginLeft: 'auto', color: t.muted, fontSize: 15, fontWeight: 400, textAlign: 'right' }}>{r.says}</span> : null}
        </button>
      </li>
    );
  if (r.t === 'more')
    return (
      <li style={{ padding: '8px 8px 8px ' + (pad + 56) + 'px', borderBottom: '1px solid ' + t.rule, color: t.muted, fontSize: 15 }}>
        {'and ' + n_of(r.n, 'more') + '. Find one with the search, or look at them all on '}
        <a href={act.mapHref ? act.mapHref(r.x) : '#DepMap'} onClick={() => act.onMap && act.onMap(r.x)} style={{ color: t.accent, fontWeight: 600 }}>
          {'the map of ' + r.x.name}
        </a>
        .
      </li>
    );
  const x = r.x,
    c = x.c,
    open = c ? { href: act.href(c.id) } : x.vm ? { onClick: () => act.openVm(x.vm.cl, x.vm.id) } : x.k8s && act.openNs ? { onClick: () => act.openNs(x.k8s.sid, x.k8s.ns) } : null,
    tags = c && act.tags ? act.tags(c) : null,
    // 2.6c: in Administration, the name opens its form; Open keeps its page
    named: { href?: string; onClick?: (e: React.MouseEvent) => void } = (c && act.edit ? act.edit(c) : open) || {},
    first = x.a ? (
      <>
        {x.a}
        {x.by ? (
          <>
            {' '}
            <a href={act.href(x.by.id)} style={{ color: t.ink, fontWeight: 600, textUnderlineOffset: 3 }}>
              {x.by.name}
            </a>
          </>
        ) : null}
      </>
    ) : x.m ? (
      address(x.m)
    ) : null,
    second = x.b || (x.a && x.m ? address(x.m) : null),
    face = [
      <span
        key="i"
        style={{
          flex: 'none',
          width: 38,
          height: 38,
          borderRadius: 11,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          background: t.pick,
          color: t.accent,
        }}
      >
        {icon(x.kind)}
      </span>,
      <span key="n" style={{ minWidth: 0 }}>
        <span style={{ display: 'block', fontWeight: 600, color: t.accent, overflowWrap: 'anywhere', lineHeight: 1.3 }}>{x.name}</span>
        <span style={{ display: 'block', fontSize: 15, color: t.muted }}>
          {x.as}
          {c && c.restricted && act.admin ? ' · Admins only' : ''}
        </span>
        {tags}
      </span>,
    ],
    style = {
      display: 'flex',
      alignItems: 'center',
      gap: 12,
      minHeight: 52,
      flex: '1 1 auto',
      minWidth: 0,
      color: t.ink,
      textDecoration: 'none',
      background: 'transparent',
      border: 0,
      padding: 0,
      font: 'inherit',
      textAlign: 'left',
    };
  return (
    <li
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: '4px 12px',
        padding: '6px 8px 6px ' + pad + 'px',
        borderBottom: '1px solid ' + t.rule,
      }}
    >
      <span style={{ display: 'flex', alignItems: 'center', gap: 12, flex: '1 1 306px', minWidth: 0 }}>
        {r.n ? (
          <button
            type="button"
            aria-expanded={r.open}
            aria-label={(r.open ? 'Close ' : 'Open ') + x.name + ' in the tree'}
            onClick={toggle}
            style={{ ...btnOf(t), padding: 0, width: 44, border: 0, background: 'transparent', flex: 'none' } as any}
          >
            {chev(r.open)}
          </button>
        ) : (
          <span style={{ width: 44, flex: 'none' }} />
        )}
        {!open ? (
          <span style={style as any}>{face}</span>
        ) : named.href ? (
          <a href={named.href} onClick={named.onClick} style={style as any}>
            {face}
          </a>
        ) : (
          <button type="button" onClick={open.onClick} style={{ ...style, cursor: 'pointer' } as any}>
            {face}
          </button>
        )}
      </span>
      <span style={{ flex: '1 1 290px', minWidth: 0, fontSize: 15, lineHeight: 1.45, overflowWrap: 'anywhere' }}>
        {first ? <span style={{ display: 'block' }}>{first}</span> : null}
        {second ? <span style={{ display: 'block', color: t.muted }}>{second}</span> : null}
      </span>
      <span style={{ flex: 'none', minWidth: 116 }}>
        <StateChip st={x.st} t={t} />
      </span>
      <span style={{ flex: 'none', minWidth: 68 }}>
        {!open ? null : open.href ? (
          <a href={open.href} aria-label={'Open the page of ' + x.name} style={btnOf(t) as any}>
            Open
          </a>
        ) : (
          <button type="button" onClick={open.onClick} aria-label={'Open ' + x.name} style={btnOf(t) as any}>
            Open
          </button>
        )}
      </span>
    </li>
  );
}

const NOTHING = {
  management: 'No component yet. Add the first one, such as your network, or read a Prism Central.',
  application:
    'Nothing yet. The databases come with the reading of an NDB, the applications with the category AppType of the VMs, and the namespaces with each Kubernetes cluster that Security reads. You can add one by hand too.',
};

// The cards, the line with the search, and the tree.
// tabs: [{name, on, pick}] for Tree, List, Versions in use; tree: false when another tab shows. act: what a click does (see Row).
export function TwoViews({
  t,
  list,
  info,
  tree,
  view,
  setView,
  tabs,
  showTree = true,
  q,
  setQ,
  open,
  setOpen,
  text,
  act,
  foot,
  note,
}: {
  t: { ink: string; soft: string; line: string; accent: string; muted: string; pick: string; rule: string };
  list: Comp[];
  info: any;
  tree: StateTree;
  view: string;
  setView: any;
  tabs?: any;
  showTree?: boolean;
  q: string;
  setQ?: any;
  open: any;
  setOpen: any;
  text: (c: Comp) => string;
  act: any;
  foot?: React.JSX.Element;
  note?: any;
}) {
  const made = Object.fromEntries(VIEWS.map(([id]) => [id, viewFolders({ list, info, tree, view: id, text })])),
    { folders, n } = made[view],
    on = new Set(open || VIEWS.flatMap(([id]) => firstOpen(made[id].folders))),
    searching = !!q.trim(),
    { rows, seen } = showTree ? viewRows(folders, q, ((k: any) => on.has(k)) as any) : { rows: [], seen: {} },
    other = VIEWS.find(([id]) => id !== view),
    there = showTree && searching && !rows.length ? viewRows(made[other![0]].folders, q, () => false).seen : null,
    toggle = (k: any) => () => setOpen(on.has(k) ? [...on].filter((x) => x !== k) : [...on, k]),
    found = [seen.comps && n_of(seen.comps, 'component'), seen.vms && n_of(seen.vms, view === 'application' ? 'VM or workload' : 'VM', view === 'application' ? 'VMs or workloads' : 'VMs')].filter(
      Boolean,
    );
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22, minWidth: 0 }}>
      <ViewCards t={t} view={view} setView={setView} counts={{ management: made.management.n, application: made.application.n }} />
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
        {tabs ? (
          <div role="group" aria-label="View" style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 4, padding: 4, borderRadius: 14, background: t.soft }}>
            {tabs.map((v: any) => (
              <button
                key={v.name}
                type="button"
                onClick={v.pick}
                aria-pressed={v.on}
                style={{
                  minHeight: 44,
                  padding: '0 16px',
                  border: 0,
                  borderRadius: 10,
                  font: 'inherit',
                  color: t.ink,
                  fontWeight: v.on ? 600 : 500,
                  background: v.on ? '#ffffff' : 'transparent',
                  boxShadow: v.on ? '0 1px 2px rgba(0,0,0,0.16)' : 'none',
                  cursor: 'pointer',
                }}
              >
                {v.name}
              </button>
            ))}
          </div>
        ) : null}
        {setQ ? (
          <label style={{ flex: '1 1 300px', position: 'relative', display: 'block', minWidth: 0 }}>
            <span style={{ position: 'absolute', left: 16, top: 13, color: t.muted, display: 'flex' }}>{line('M18 11a7 7 0 1 1-14 0 7 7 0 0 1 14 0M20 20l-4-4', 1.8, 20)}</span>
            <input
              id="cq"
              type="search"
              aria-label="Find a component"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder={VIEWS.find(([id]) => id === view)![4]}
              style={{
                width: '100%',
                minHeight: 46,
                boxSizing: 'border-box',
                padding: '0 14px 0 48px',
                font: 'inherit',
                color: t.ink,
                background: '#ffffff',
                border: '1px solid ' + t.line,
                borderRadius: 12,
              }}
            />
          </label>
        ) : null}
        {showTree && !searching && folders.length ? (
          <button type="button" onClick={() => setOpen([...new Set([...on, ...everyKey(folders)])])} style={btnOf(t) as any}>
            Open all
          </button>
        ) : null}
        {showTree && !searching && folders.length ? (
          <button
            type="button"
            onClick={() => {
              const shut = new Set(everyKey(folders));
              setOpen([...on].filter((k) => !shut.has(k)));
            }}
            style={btnOf(t) as any}
          >
            Close all
          </button>
        ) : null}
      </div>
      {note || null}
      {showTree && searching ? (
        <p role="status" style={{ margin: 0, color: t.muted }}>
          {found.length
            ? words(found) + (seen.comps! + seen.vms! === 1 ? ' matches' : ' match') + ' this search, with what holds ' + (seen.comps! + seen.vms! === 1 ? 'it' : 'them') + '.'
            : 'Nothing matches this search here.'}
          {there && there.comps + there.vms ? (
            <>
              {' '}
              <button type="button" onClick={() => setView(other![0])} style={{ ...btnOf(t), minHeight: 36, marginLeft: 6 } as any}>
                {'Look in ' + other![1] + ', ' + n_of(there.comps + there.vms, 'match', 'matches')}
              </button>
            </>
          ) : null}
        </p>
      ) : null}
      {showTree && rows.length ? (
        <ul aria-label={VIEWS.find(([id]) => id === view)![1]} style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 4 }}>
          {rows.map((r: any) => (
            <Row key={r.key} r={r} t={t} toggle={toggle(r.key)} act={act} />
          ))}
        </ul>
      ) : null}
      {showTree && !n ? <p style={{ margin: 0, color: t.muted, maxWidth: '80ch' }}>{(NOTHING as any)[view]}</p> : null}
      {showTree ? foot || null : null}
    </div>
  );
}
