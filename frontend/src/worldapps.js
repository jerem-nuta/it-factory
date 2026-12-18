// 2.5e, the Application view of the map (the picture Jerem validated on 18 December at 21:52): everything that runs for people, to choose from; then
// one database or one application: what it runs on, its DB servers or its VMs, the thing itself, and who needs it. What manages it is apart, in a
// dashed frame: it goes on when they stop. The regions, the sites and the racks are in the Management view, as before.
import React from 'react';
import { dbNames } from './ndb.js';
import { Box, Side, Wires, iconOf, keyOf, mapIcon, size } from './world.js';

const h = React.createElement;
const FIND = 24; // more boxes than this: a field to find one
const cells = (min) => ({ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(' + min + 'px, 100%), 1fr))', gap: 10 });
const line = (...a) => a.filter(Boolean).join(' · ');
const says = (b) => line(b.kind, b.env, b.by && 'deployed by ' + b.by, b.team && 'team ' + b.team);
const count = (rows) => rows.reduce((a, b) => a + (b.count || 1), 0);

// Everything of the Application view: the databases by engine, the applications, the namespaces of Kubernetes
export function AppsLevel({ d, go }) {
  const [q, setQ] = React.useState('');
  const word = q.trim().toLowerCase(),
    ok = (b) => !word || [b.name, b.kind, b.env, b.by, b.team, b.a].filter(Boolean).join(' ').toLowerCase().includes(word),
    total = d.dbs.reduce((a, g) => a + g.rows.length, 0) + d.apps.length + d.ns.length,
    boxes = (rows) =>
      h(
        'div',
        { style: cells(240) },
        rows.map((b, i) => h(Box, { key: (b.ref || b.kind + b.team) + i, b, say: b.locked ? null : says(b), open: () => go({ lv: 'focus', ref: b.ref }) })),
      ),
    part = (title, n, ...kids) =>
      n ? h('section', { key: title, 'aria-label': title, style: { display: 'flex', flexDirection: 'column', gap: 12 } }, h('h3', { className: 'wm-h' }, title + ' (' + n + ')'), ...kids) : null;
  const dbs = d.dbs.map((g) => ({ ...g, rows: g.rows.filter(ok) })).filter((g) => g.rows.length),
    apps = d.apps.filter(ok),
    ns = d.ns.filter(ok);
  if (!total)
    return h(
      'p',
      { className: 'wm-muted', style: { margin: 0, maxWidth: '80ch' } },
      d.admin
        ? 'Nothing yet. The databases come with the reading of an NDB, the applications with the category AppType of the VMs, and the namespaces with each Kubernetes cluster that Security reads.'
        : 'Nothing of your teams yet.',
    );
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 26 } },
    total > FIND
      ? h('input', {
          type: 'search',
          'aria-label': 'Find a database, an application or a namespace',
          placeholder: 'Name, engine, NDB, environment or team',
          value: q,
          onChange: (e) => setQ(e.target.value),
          className: 'wm-btn',
          style: { font: 'inherit', fontWeight: 400, width: '100%', maxWidth: 420, boxSizing: 'border-box', cursor: 'text' },
        })
      : null,
    part(
      'Databases',
      dbs.reduce((a, g) => a + count(g.rows), 0),
      dbs.map((g) =>
        h(
          'div',
          { key: g.name, style: { display: 'flex', flexDirection: 'column', gap: 8 } },
          h('span', { className: 'wm-bn' }, g.name + ' ', h('span', { className: 'wm-muted' }, count(g.rows))),
          boxes(g.rows),
        ),
      ),
    ),
    part('Applications', count(apps), boxes(apps)),
    part(
      'Kubernetes applications',
      ns.length,
      h(
        'div',
        { style: cells(240) },
        ns.map((n) =>
          h(Box, {
            key: n.key,
            b: { ref: n.key, name: n.name, kind: 'Namespace' },
            say: line(n.as, n.a, n.team && 'team ' + n.team),
            open: () => go({ lv: 'k8s', id: n.k8s.sid, view: 'ns', ns: n.k8s.ns }),
          }),
        ),
      ),
    ),
    word && !dbs.length && !apps.length && !ns.length ? h('p', { className: 'wm-muted', role: 'status', style: { margin: 0 } }, 'Nothing matches.') : null,
  );
}

// What manages the thing in the middle: apart, because it goes on without them
export function ManagedBy({ d, go, app }) {
  const rows = d.over || [];
  return rows.length
    ? h(
        'section',
        { 'aria-label': 'Managed by', className: 'wm-over' },
        h('h3', { className: 'wm-bn', style: { margin: 0, fontSize: 16 } }, 'Managed by'),
        h(
          'p',
          { className: 'wm-muted', style: { margin: 0 } },
          d.center.name + (rows.length > 1 ? ' goes on when they stop.' : ' goes on when it stops.') + (app ? ' A click opens the Management view on ' + (rows.length > 1 ? 'them.' : 'it.') : ''),
        ),
        h(
          'div',
          { style: { ...cells(240), gridTemplateColumns: 'repeat(auto-fit, minmax(min(240px, 100%), 1fr))' } },
          rows.map((b, i) =>
            h(Box, {
              key: (b.ref || '') + i,
              b,
              say: b.locked ? null : (b.kind === 'Database service' ? 'NDB' : b.kind) + ' · ' + b.why.replace('deployed it', 'deployed ' + d.center.name),
              open: () => go({ lv: 'focus', ref: b.ref }),
            }),
          ),
        ),
      )
    : null;
}

// The VMs an NDB runs on, by what each does (admins)
export const Built = ({ d, go }) =>
  h(
    'section',
    { 'aria-label': 'Its VMs', className: 'wm-card', style: { display: 'flex', flexDirection: 'column', gap: 12 } },
    h('h3', { className: 'wm-bn', style: { margin: 0, fontSize: 16 } }, 'Its VMs'),
    d.built.map((r) =>
      h(
        'div',
        { key: r.name, style: { display: 'flex', flexDirection: 'column', gap: 6 } },
        h('span', { className: 'wm-bs' }, r.name),
        h(
          'div',
          { style: cells(190) },
          r.boxes.map((b) => h(Box, { key: b.ref, b, say: line('on ' + b.on, b.power === 'OFF' && 'off'), open: () => go({ lv: 'focus', ref: b.ref }) })),
        ),
      ),
    ),
  );

const vmSay = (b) => (b.kind === 'VM' ? line('VM' + (b.on ? ' on ' + b.on : ''), b.cpu && b.mem && b.cpu + ' vCPU, ' + size(b.mem), b.power === 'OFF' && 'off') : undefined);

export function AppFocus({ d, go, by: chosen, onlyMe, openComp }) {
  const root = React.useRef(null),
    [sel, setSel] = React.useState('');
  const c = d.center,
    a = d.app,
    on = a.on,
    by = chosen === 'auto' ? 'on' : chosen, // its VMs have one AppType: many of them are put together by cluster
    of = (p) => 'p:' + (p.ref || p.name),
    folded = (p) => 'p:grp:' + keyOf(p, by),
    seen = new Set(),
    edges = [];
  const wire = (x, y) => {
    if (!seen.has(x + ' ' + y)) {
      seen.add(x + ' ' + y);
      edges.push({ a: x, b: y, mode: 'h' });
    }
  };
  // a cluster to the VMs it runs, these to the thing in the middle (a group of VMs has one line), and it to who needs it
  a.parts.forEach((p) => {
    on.filter((x) => x.name === p.on).forEach((x) => [of(p), folded(p)].forEach((k) => wire('r:' + x.name, k)));
    [of(p), folded(p)].forEach((k) => wire(k, 'center'));
  });
  on.filter((x) => x.name && !a.parts.some((p) => p.on === x.name)).forEach((x) => wire('r:' + x.name, 'center'));
  [...Array(40).keys()].forEach((i) => wire('center', 'u' + i));
  const side = { by: chosen, go, onlyMe, sel, setSel },
    names = a.db && line(dbNames(a.db), a.db.tm && 'time machine ' + a.db.tm, a.db.sla && 'SLA ' + a.db.sla);
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 18 } },
    h(
      'div',
      { ref: root, className: 'wm-fours', style: { position: 'relative' } },
      h(Wires, { root, edges, dep: JSON.stringify([c.ref, on.length, a.parts.length, a.users.length, by, onlyMe]), moving: true }),
      h(
        'div',
        { className: 'wm-layer wm-four' },
        h(
          'div',
          { style: { display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 } },
          h(Side, { ...side, title: 'Runs on', boxes: on, prefix: 'r', wireOf: (b) => 'r:' + b.name, none: 'Not known yet.' }),
          a.needs.length ? h(Side, { ...side, title: 'It needs too', boxes: a.needs, prefix: 'n' }) : null,
        ),
        h(Side, { ...side, by, title: a.partsName, boxes: a.parts, prefix: 'p', wireOf: (b) => 'p:' + (b.ref || b.name), vms: true, say: vmSay, none: 'None in the last readings.' }),
        h(
          'section',
          { 'aria-label': 'In the middle', style: { minWidth: 0, display: 'flex', flexDirection: 'column', gap: 8 } },
          h('h3', { className: 'wm-h' }, 'In the middle'),
          h(
            'div',
            {
              'data-wire': 'center',
              className: 'wm-card',
              style: { borderColor: 'var(--m-sel)', boxShadow: '0 0 0 4px var(--m-glow)', display: 'flex', alignItems: 'flex-start', gap: 12, padding: '16px 14px' },
            },
            h('span', { style: { color: 'var(--m-sel)', display: 'flex', paddingTop: 2 } }, mapIcon(iconOf(c), 26)),
            h(
              'span',
              { style: { minWidth: 0 } },
              h('span', { className: 'wm-bn', style: { fontSize: 18 } }, c.name),
              h('span', { className: 'wm-bs' }, a.db ? a.db.form : c.kind),
              h('span', { className: 'wm-bs' }, line(c.env, c.team && 'Team ' + c.team) || 'No environment, no team'),
              names ? h('span', { className: 'wm-bs', style: { marginTop: 6 } }, names) : null,
              openComp ? h('button', { type: 'button', className: 'wm-btn', style: { marginTop: 10 }, onClick: () => openComp(c.ref.slice(2)) }, 'Open its page') : null,
            ),
          ),
        ),
        h(Side, { ...side, title: 'Needs it', boxes: a.users, prefix: 'u', none: 'Nobody yet, as far as IT Factory knows.' }),
      ),
    ),
    (a.ns || []).length
      ? h(
          'section',
          { 'aria-label': 'Namespaces', style: { display: 'flex', flexDirection: 'column', gap: 8 } },
          h('h3', { className: 'wm-h' }, 'Its namespaces (' + a.ns.length + ')'),
          h(
            'div',
            { style: cells(240) },
            a.ns.map((n) => h(Box, { key: n.key, b: { ref: n.key, name: n.name, kind: 'Namespace' }, say: line(n.as, n.a), open: () => go({ lv: 'k8s', id: n.k8s.sid, view: 'ns', ns: n.k8s.ns }) })),
          ),
        )
      : null,
    h(ManagedBy, { d, go, app: true }),
    h(
      'p',
      { className: 'wm-muted', style: { margin: 0 } },
      'Needs it: what depends on it in Components, and who talked to it in the last ' + (d.hours || 24) + ' hours (Flow logs). Locked boxes belong to other teams.',
    ),
  );
}

// Under the map: what each view is for (the two cards of the picture)
export const TwoCards = () =>
  h(
    'div',
    { className: 'noprint', style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(360px, 100%), 1fr))', gap: 18, marginTop: 20 } },
    [
      ['Application', 'What a database or an application needs to work, and who needs it. Its managers are shown apart: they are not needed to work.'],
      ['Management', 'Each Prism Central, vCenter, NDB and Kubernetes management cluster, with what it manages. The regions, the sites and the racks are there too.'],
    ].map(([name, what]) =>
      h(
        'section',
        { key: name, 'aria-label': name, style: { padding: '18px 22px', border: '1px solid #c9d3f5', borderRadius: 16, background: '#f6f8ff' } },
        h('h2', { style: { margin: '0 0 8px', fontSize: 19, fontWeight: 650 } }, name),
        h('p', { style: { margin: 0, lineHeight: 1.5 } }, what),
      ),
    ),
  );
