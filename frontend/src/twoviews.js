// 2.5e: Components in two views, Management and Application (Jerem, 18 December 13:50: "have a management view and an application view. NDB is
// management view, oracle deployed by ndb is in application"; the pictures were validated at 21:52). The tree of Administration, Components, and
// the one of the Dependency map. A Nutanix cluster opens on its CVMs, a CVM on its host (21:46).
// What each component sits under, its words and its state come from the server (itfactory/views.py); nothing is guessed here.
import React from 'react';
import { MONO, n_of, when, words } from './kit.js';
import { icon } from './map.js';

const h = React.createElement;
export const VIEWS = [
  ['management', 'Management', 'What runs the platform', 'hub', 'Name, type, FQDN or IP address'],
  ['application', 'Application', 'What runs for people', 'app', 'Name, engine, VM, NDB, application or team'],
];
// the view of a component type; every type that the server does not name is in Management
export const viewOf = (tree, kind) => ((tree && tree.views) || {})[kind] || 'management';
const MOST = 50; // the VMs shown under one component; its page and the map have them all
const FEW = 10; // an engine with no more databases than this is open at first
// open at the first visit; the network, the storage, the services and the power stay closed, as in the validated picture
const OPEN0 = ['pc', 'vc', 'nsx', 'ndb', 'k8s', 'hyperv', 'clusters', 'db', 'apps', 'k8sapps'];
const NS_FOLDER = { id: 'k8sapps', name: 'Kubernetes applications', parent: '', types: [] };

const byName = (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true });
// several of a type: Switches, directories, DNS services; Storage and Power stay as they are
const SAME = /^(storage|object storage|backup|power|network|nodes)$/i;
const many = (k) => (SAME.test(k) || /s$/i.test(k) ? k : /[^aeiou]y$/i.test(k) ? k.slice(0, -1) + 'ies' : /(x|ch|sh)$/i.test(k) ? k + 'es' : k + 's');
// Switches, firewalls: a capital only at the start, and in a name such as DNS or ESXi
const listed = (a) => a.map((k, i) => (i && /^[A-Z][^A-Z]*$/.test(k) ? k[0].toLowerCase() + k.slice(1) : k)).join(', ');
// under a cluster its CVMs, then its hosts, then the rest
const rank = (c) => (c.kind === 'CVM' ? 0 : /^(node|nodes|.* host)$/i.test(c.kind || '') ? 1 : 2);

// What a state says: Running; Read at 21:40; and, once its reading is older than a day, the day (the server makes it grey)
export const stateWords = ([, what, at]) => {
  if (!at) return what;
  const today = new Date(at).toDateString() === new Date().toDateString();
  return what + (what === 'Read' && today ? ' at ' : ' on ') + when(at);
};

// The folders of a view, with their components and what is under each.
// list: the components; info: {els, ns} of GET /api/components/views, or null for a person who is no admin, and until it is there;
// text(c): what a search looks in. Gives { folders, n }.
export function viewFolders({ list, info, tree, view, text }) {
  const at = (c) => ((info && info.els) || {})[c.id] || {},
    mine = list.filter((c) => viewOf(tree, c.kind) === view),
    by = new Map(mine.map((c) => [c.id, c])),
    all = new Map(list.map((c) => [c.id, c])),
    names = view === 'application' ? (info && info.ns) || [] : [],
    nsBy = new Map(names.map((n) => [n.key, n]));
  const above = (c) => {
    const up = 'up' in at(c) ? at(c).up : c.part;
    return up && up !== c.id && by.has(up) ? up : '';
  };
  // two that sit under each other stand on their own: nothing is lost from the page
  const loops = (c) => {
    const seen = new Set();
    for (let x = c; x; x = by.get(above(x))) {
      if (seen.has(x.id)) return true;
      seen.add(x.id);
    }
    return false;
  };
  const under = new Map();
  mine.forEach((c) => {
    const up = loops(c) ? '' : above(c);
    under.set(up, (under.get(up) || []).concat(c));
  });
  const looked = (x) => [x.name, x.as, x.a, x.b, x.m, x.by && x.by.name].filter(Boolean).join(' ').toLowerCase(),
    vm = (own, r) => ({ ...r, key: own + '|' + r.key, kind: r.vm ? (/^DB server/.test(r.as) ? 'DB server' : /^Node/.test(r.as) ? 'Node' : 'VM') : r.as, kids: [], text: looked(r) }),
    space = (n, key) => ({
      ...n,
      key: key || n.key,
      kind: 'Namespace',
      kids: key ? [] : (n.rows || []).map((r) => ({ ...r, kind: 'Workload', k8s: n.k8s, kids: [], text: looked(r) })),
      text: looked(n),
    });
  const leaf = (c, key) => {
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
  const node = (c) => {
    const x = at(c),
      own = 'c:' + c.id;
    return {
      ...leaf(c, own),
      kids: (under.get(c.id) || [])
        .slice()
        .sort((a, b) => rank(a) - rank(b) || byName(a, b))
        .map(node)
        .concat(
          (x.els || []).filter((id) => all.has(id)).map((id) => ({ ...leaf(all.get(id), own + '|c:' + id), also: true })), // the databases of an application: in their folder too
          (x.ns || []).filter((k) => nsBy.has(k)).map((k) => ({ ...space(nsBy.get(k), own + '|' + k), also: true })),
          (x.rows || []).map((r) => vm(own, r)),
        ),
    };
  };
  const folders = (tree && tree.folders) || [],
    typeAt = new Map();
  folders.forEach((f) => (f.types || []).forEach((k) => typeAt.has(k.toLowerCase()) || typeAt.set(k.toLowerCase(), f.id)));
  const inside = new Map();
  (under.get('') || [])
    .slice()
    .sort(byName)
    .forEach((c) => {
      const f = typeAt.get((c.kind || '').toLowerCase()) || '';
      inside.set(f, (inside.get(f) || []).concat(node(c)));
    });
  if (names.length)
    inside.set(
      NS_FOLDER.id,
      names.map((n) => space(n)),
    );
  const make = (f) => {
    const subs = f.id ? folders.filter((x) => x.parent === f.id).map(make) : [],
      nodes = inside.get(f.id) || [],
      n = nodes.length + subs.reduce((a, x) => a + x.n, 0),
      at_ = (k) => (f.types || []).indexOf(k),
      kinds = [...new Set(nodes.map((x) => x.kind))].sort((x, y) => at_(x) - at_(y)), // in the order of the folder
      shown = subs.filter((x) => x.n);
    return {
      key: 'f:' + f.id,
      name: f.name,
      subs,
      nodes,
      n,
      says: shown.length ? shown.map((x) => x.name).join(', ') : kinds.length === 1 && (kinds[0] === f.name || (f.types || []).length < 2) ? '' : listed(kinds.map(many)),
    };
  };
  const top = folders
    .filter((f) => !f.parent)
    .concat(names.length && !folders.some((f) => f.id === NS_FOLDER.id) ? [NS_FOLDER] : [], [{ id: '', name: 'Not in a folder', types: [] }])
    .map(make)
    .filter((f) => f.n);
  return { folders: top, n: mine.length + names.length };
}

// What is open at the first visit: the managers, the databases by engine, the applications
export const firstOpen = (folders) => folders.flatMap((f) => (OPEN0.includes(f.key.slice(2)) ? [f.key].concat(f.subs.filter((x) => x.n && x.n <= FEW).map((x) => x.key)) : []));
// Everything that can be opened
export const everyKey = (folders) => {
  const out = [],
    node = (x) => x.kids.length && (out.push(x.key), x.kids.forEach(node)),
    folder = (f) => (out.push(f.key), f.subs.forEach(folder), f.nodes.forEach(node));
  folders.forEach(folder);
  return out;
};

// The lines of the tree, in order. A search opens what holds a match, and shows only that; what matches can still be opened, on all that is under it.
export function viewRows(folders, q, isOpen) {
  const want = (q || '').trim().toLowerCase().split(/\s+/).filter(Boolean),
    out = [],
    seen = { comps: 0, vms: 0 };
  const look = (x) => {
    const below = x.kids.map(look).some(Boolean);
    x.hit = !want.length || want.every((w) => x.text.includes(w));
    x.has = want.length > 0 && below;
    if (want.length && x.hit && !x.also) seen[x.c || x.kind === 'Namespace' ? 'comps' : 'vms']++;
    return x.hit || below;
  };
  const put = (x, depth, free) => {
    const by = isOpen(x.key),
      kids = free || (x.hit && by) ? x.kids : x.kids.filter((y) => y.hit || y.has),
      open = kids.length > 0 && (by || (!free && x.has));
    out.push({ t: 'row', key: x.key, x, depth, n: x.kids.length, open });
    if (!open) return;
    kids.slice(0, MOST).forEach((y) => put(y, depth + 1, free || (x.hit && by)));
    if (kids.length > MOST) out.push({ t: 'more', key: x.key + '|more', x, n: kids.length - MOST, depth: depth + 1 });
  };
  const folder = (f, depth) => {
    const nodes = f.nodes.filter((x) => x.hit || x.has),
      n = want.length ? f.seen : f.n,
      open = want.length > 0 || isOpen(f.key);
    if (!n) return;
    out.push({ t: 'folder', key: f.key, name: f.name, n, says: f.says, depth, open });
    if (!open) return;
    f.subs.forEach((x) => folder(x, depth + 1));
    nodes.forEach((x) => put(x, depth + 1, !want.length));
  };
  const count = (f) => (f.seen = f.nodes.map(look).filter(Boolean).length + f.subs.reduce((a, x) => a + count(x), 0));
  folders.forEach(count);
  folders.forEach((f) => folder(f, 0));
  return { rows: out, seen };
}

// ---------- what is drawn
const CHIP = { ok: ['#d8f3e6', '#07452f'], warn: ['#fff1d6', '#5c3b00'], bad: ['#fde0dd', '#8c0f16'], info: ['#e3e9ff', '#1b2f8f'] };
export const StateChip = ({ st, t }) =>
  st && st.length
    ? h(
        'span',
        {
          style: {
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
          },
        },
        stateWords(st),
      )
    : null;
const line = (d, w = 2, size = 18) =>
  h(
    'svg',
    {
      'aria-hidden': true,
      width: size,
      height: size,
      viewBox: '0 0 24 24',
      fill: 'none',
      stroke: 'currentColor',
      strokeWidth: w,
      strokeLinecap: 'round',
      strokeLinejoin: 'round',
      style: { flex: 'none' },
    },
    h('path', { d }),
  );
const chev = (open) => line(open ? 'M6 9l6 6 6-6' : 'M9 6l6 6-6 6');
export const FOLDER = 'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z';
const mono = (v) => h('span', { style: { fontFamily: MONO, fontSize: 14, overflowWrap: 'anywhere' } }, v);
// 10.68.40.11 · IPMI 10.68.41.11
const address = (m) => {
  const [a, b] = m.split(' · IPMI ');
  return b ? [mono(a), ' · IPMI ', h('span', { key: 'i' }, mono(b))] : mono(m);
};
const btnOf = (t) => ({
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
export function ViewCards({ t, view, setView, counts }) {
  return h(
    'div',
    { role: 'group', 'aria-label': 'Views', style: { display: 'flex', flexWrap: 'wrap', gap: 12 } },
    VIEWS.map(([id, name, what, ic]) => {
      const on = view === id;
      return h(
        'button',
        {
          key: id,
          type: 'button',
          'aria-pressed': on,
          onClick: () => setView(id),
          style: {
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
          },
        },
        h(
          'span',
          {
            style: {
              flex: 'none',
              width: 42,
              height: 42,
              borderRadius: 12,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              background: on ? t.ink : '#ffffff',
              color: on ? '#ffffff' : t.ink,
            },
          },
          icon('', 22, ic),
        ),
        h(
          'span',
          { style: { minWidth: 0 } },
          h('span', { style: { display: 'block', fontWeight: 650, fontSize: 17 } }, name, ' ', h('span', { style: { fontWeight: 500, color: t.muted } }, counts[id])),
          h('span', { style: { display: 'block', color: t.muted, fontSize: 15 } }, what),
        ),
      );
    }),
  );
}

// One line of the tree: a folder, a component, a VM or a namespace
function Row({ r, t, toggle, act }) {
  const pad = 8 + r.depth * 28;
  if (r.t === 'folder')
    return h(
      'li',
      null,
      h(
        'button',
        {
          type: 'button',
          'aria-expanded': r.open,
          onClick: toggle,
          style: {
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
          },
        },
        chev(r.open),
        h('span', { style: { color: t.accent, display: 'flex' } }, line(FOLDER, 1.8, 20)),
        h('span', { style: { fontWeight: 650 } }, r.name),
        h('span', { style: { marginLeft: 4, padding: '1px 9px', borderRadius: 8, background: '#ffffff', color: t.muted, fontSize: 14, fontWeight: 600 } }, r.n),
        !r.open && r.says ? h('span', { style: { marginLeft: 'auto', color: t.muted, fontSize: 15, fontWeight: 400, textAlign: 'right' } }, r.says) : null,
      ),
    );
  if (r.t === 'more')
    return h(
      'li',
      { style: { padding: '8px 8px 8px ' + (pad + 56) + 'px', borderBottom: '1px solid ' + t.rule, color: t.muted, fontSize: 15 } },
      'and ' + n_of(r.n, 'more') + '. Find one with the search, or look at them all on ',
      h('a', { href: act.mapHref ? act.mapHref(r.x) : '#DepMap', onClick: () => act.onMap && act.onMap(r.x), style: { color: t.accent, fontWeight: 600 } }, 'the map of ' + r.x.name),
      '.',
    );
  const x = r.x,
    c = x.c,
    open = c ? { href: act.href(c.id) } : x.vm ? { onClick: () => act.openVm(x.vm.cl, x.vm.id) } : x.k8s && act.openNs ? { onClick: () => act.openNs(x.k8s.sid, x.k8s.ns) } : null,
    tags = c && act.tags ? act.tags(c) : null,
    first = x.a
      ? h(React.Fragment, null, x.a, x.by ? h(React.Fragment, null, ' ', h('a', { href: act.href(x.by.id), style: { color: t.ink, fontWeight: 600, textUnderlineOffset: 3 } }, x.by.name)) : null)
      : x.m
        ? address(x.m)
        : null,
    second = x.b || (x.a && x.m ? address(x.m) : null),
    face = [
      h(
        'span',
        { key: 'i', style: { flex: 'none', width: 38, height: 38, borderRadius: 11, display: 'flex', alignItems: 'center', justifyContent: 'center', background: t.pick, color: t.accent } },
        icon(x.kind),
      ),
      h(
        'span',
        { key: 'n', style: { minWidth: 0 } },
        h('span', { style: { display: 'block', fontWeight: 600, color: t.accent, overflowWrap: 'anywhere', lineHeight: 1.3 } }, x.name),
        h('span', { style: { display: 'block', fontSize: 15, color: t.muted } }, x.as, c && c.restricted && act.admin ? ' · Admins only' : ''),
        tags,
      ),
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
  return h(
    'li',
    { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '4px 12px', padding: '6px 8px 6px ' + pad + 'px', borderBottom: '1px solid ' + t.rule } },
    h(
      'span',
      { style: { display: 'flex', alignItems: 'center', gap: 12, flex: '1 1 306px', minWidth: 0 } },
      r.n
        ? h(
            'button',
            {
              type: 'button',
              'aria-expanded': r.open,
              'aria-label': (r.open ? 'Close ' : 'Open ') + x.name + ' in the tree',
              onClick: toggle,
              style: { ...btnOf(t), padding: 0, width: 44, border: 0, background: 'transparent', flex: 'none' },
            },
            chev(r.open),
          )
        : h('span', { style: { width: 44, flex: 'none' } }),
      !open ? h('span', { style }, face) : open.href ? h('a', { href: open.href, style }, face) : h('button', { type: 'button', onClick: open.onClick, style: { ...style, cursor: 'pointer' } }, face),
    ),
    h(
      'span',
      { style: { flex: '1 1 290px', minWidth: 0, fontSize: 15, lineHeight: 1.45, overflowWrap: 'anywhere' } },
      first ? h('span', { style: { display: 'block' } }, first) : null,
      second ? h('span', { style: { display: 'block', color: t.muted } }, second) : null,
    ),
    h('span', { style: { flex: 'none', minWidth: 116 } }, h(StateChip, { st: x.st, t })),
    h(
      'span',
      { style: { flex: 'none', minWidth: 68 } },
      !open
        ? null
        : open.href
          ? h('a', { href: open.href, 'aria-label': 'Open the page of ' + x.name, style: btnOf(t) }, 'Open')
          : h('button', { type: 'button', onClick: open.onClick, 'aria-label': 'Open ' + x.name, style: btnOf(t) }, 'Open'),
    ),
  );
}

const NOTHING = {
  management: 'No component yet. Add the first one, such as your network, or read a Prism Central.',
  application:
    'Nothing yet. The databases come with the reading of an NDB, the applications with the category AppType of the VMs, and the namespaces with each Kubernetes cluster that Security reads. You can add one by hand too.',
};

// The cards, the line with the search, and the tree.
// tabs: [{name, on, pick}] for Tree, List, Versions in use; tree: false when another tab shows. act: what a click does (see Row).
export function TwoViews({ t, list, info, tree, view, setView, tabs, showTree = true, q, setQ, open, setOpen, text, act, foot, note }) {
  const made = Object.fromEntries(VIEWS.map(([id]) => [id, viewFolders({ list, info, tree, view: id, text })])),
    { folders, n } = made[view],
    on = new Set(open || VIEWS.flatMap(([id]) => firstOpen(made[id].folders))),
    searching = !!q.trim(),
    { rows, seen } = showTree ? viewRows(folders, q, (k) => on.has(k)) : { rows: [], seen: {} },
    other = VIEWS.find(([id]) => id !== view),
    there = showTree && searching && !rows.length ? viewRows(made[other[0]].folders, q, () => false).seen : null,
    toggle = (k) => () => setOpen(on.has(k) ? [...on].filter((x) => x !== k) : [...on, k]),
    found = [seen.comps && n_of(seen.comps, 'component'), seen.vms && n_of(seen.vms, view === 'application' ? 'VM or workload' : 'VM', view === 'application' ? 'VMs or workloads' : 'VMs')].filter(
      Boolean,
    );
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 22, minWidth: 0 } },
    h(ViewCards, { t, view, setView, counts: { management: made.management.n, application: made.application.n } }),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } },
      tabs
        ? h(
            'div',
            { role: 'group', 'aria-label': 'View', style: { display: 'inline-flex', flexWrap: 'wrap', gap: 4, padding: 4, borderRadius: 14, background: t.soft } },
            tabs.map((v) =>
              h(
                'button',
                {
                  key: v.name,
                  type: 'button',
                  onClick: v.pick,
                  'aria-pressed': v.on,
                  style: {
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
                  },
                },
                v.name,
              ),
            ),
          )
        : null,
      setQ
        ? h(
            'label',
            { style: { flex: '1 1 300px', position: 'relative', display: 'block', minWidth: 0 } },
            h('span', { style: { position: 'absolute', left: 16, top: 13, color: t.muted, display: 'flex' } }, line('M18 11a7 7 0 1 1-14 0 7 7 0 0 1 14 0M20 20l-4-4', 1.8, 20)),
            h('input', {
              id: 'cq',
              type: 'search',
              'aria-label': 'Find a component',
              value: q,
              onChange: (e) => setQ(e.target.value),
              placeholder: VIEWS.find(([id]) => id === view)[4],
              style: {
                width: '100%',
                minHeight: 46,
                boxSizing: 'border-box',
                padding: '0 14px 0 48px',
                font: 'inherit',
                color: t.ink,
                background: '#ffffff',
                border: '1px solid ' + t.line,
                borderRadius: 12,
              },
            }),
          )
        : null,
      showTree && !searching && folders.length ? h('button', { type: 'button', onClick: () => setOpen([...new Set([...on, ...everyKey(folders)])]), style: btnOf(t) }, 'Open all') : null,
      showTree && !searching && folders.length
        ? h(
            'button',
            {
              type: 'button',
              onClick: () => {
                const shut = new Set(everyKey(folders));
                setOpen([...on].filter((k) => !shut.has(k)));
              },
              style: btnOf(t),
            },
            'Close all',
          )
        : null,
    ),
    note || null,
    showTree && searching
      ? h(
          'p',
          { role: 'status', style: { margin: 0, color: t.muted } },
          found.length
            ? words(found) + (seen.comps + seen.vms === 1 ? ' matches' : ' match') + ' this search, with what holds ' + (seen.comps + seen.vms === 1 ? 'it' : 'them') + '.'
            : 'Nothing matches this search here.',
          there && there.comps + there.vms
            ? h(
                React.Fragment,
                null,
                ' ',
                h(
                  'button',
                  { type: 'button', onClick: () => setView(other[0]), style: { ...btnOf(t), minHeight: 36, marginLeft: 6 } },
                  'Look in ' + other[1] + ', ' + n_of(there.comps + there.vms, 'match', 'matches'),
                ),
              )
            : null,
        )
      : null,
    showTree && rows.length
      ? h(
          'ul',
          { 'aria-label': VIEWS.find(([id]) => id === view)[1], style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 4 } },
          rows.map((r) => h(Row, { key: r.key, r, t, toggle: toggle(r.key), act })),
        )
      : null,
    showTree && !n ? h('p', { style: { margin: 0, color: t.muted, maxWidth: '80ch' } }, NOTHING[view]) : null,
    showTree ? foot || null : null,
  );
}
