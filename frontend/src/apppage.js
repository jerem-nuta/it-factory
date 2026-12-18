// 2.5e: the page of a database and of an application, in the Application view: what it runs on, its DB servers or its VMs, who needs it, and what
// manages it, apart: it goes on when a manager stops. The same answer as the map (GET /api/map/focus), already cut for the person.
import React from 'react';
import { USER, kit, n_of, words } from './kit.js';
import { icon } from './map.js';

const h = React.createElement;
const U = kit(USER);
const MOST = 12; // the VMs of an application shown at first
const link = { color: USER.ink, fontWeight: 600, textUnderlineOffset: 3 };
const facts = (rows) =>
  h(
    'dl',
    { style: { margin: 0, display: 'flex', flexDirection: 'column' } },
    rows.map(([k, v], i) =>
      h(
        'div',
        { key: k, style: { display: 'flex', flexWrap: 'wrap', gap: '2px 16px', padding: '9px 0', borderTop: i ? '1px solid ' + USER.line : 0 } },
        h('dt', { style: { flex: '0 0 150px', color: USER.muted, fontSize: 15 } }, k),
        h('dd', { style: { flex: '1 1 220px', margin: 0, fontSize: 15, lineHeight: 1.5, overflowWrap: 'anywhere' } }, v),
      ),
    ),
  );

// One line of a list: a component or a VM, with a word under it; one of another team is locked
function Item({ b, say, act }) {
  const [, cl, ...id] = (b.ref || '').split(':'),
    open = b.locked || !b.ref ? null : b.ref.startsWith('v:') ? { onClick: () => act.openVm(cl, id.join(':')) } : { href: act.href(cl) },
    style = {
      display: 'flex',
      alignItems: 'center',
      gap: 12,
      minHeight: 54,
      width: '100%',
      boxSizing: 'border-box',
      padding: '6px 12px',
      borderRadius: 12,
      border: '1px solid ' + USER.line,
      background: b.locked ? USER.soft : '#ffffff',
      color: USER.ink,
      font: 'inherit',
      textAlign: 'left',
      textDecoration: 'none',
    },
    kids = [
      h('span', { key: 'i', style: { color: USER.link, display: 'flex' } }, icon(b.kind)),
      h(
        'span',
        { key: 't', style: { minWidth: 0 } },
        h('span', { style: { display: 'block', fontWeight: 600, lineHeight: 1.3, overflowWrap: 'anywhere' } }, b.locked ? b.kind + (b.count > 1 ? ' × ' + b.count : '') : b.name),
        h('span', { style: { display: 'block', fontSize: 14, color: USER.muted } }, b.locked ? (b.team === 'shared service' ? 'Shared service' : 'Of team ' + b.team) : say),
      ),
    ];
  return h(
    'li',
    null,
    !open ? h('div', { style }, kids) : open.href ? h('a', { href: open.href, style }, kids) : h('button', { type: 'button', onClick: open.onClick, style: { ...style, cursor: 'pointer' } }, kids),
  );
}
function List({ title, rows, say, act, none, hint }) {
  const [all, setAll] = React.useState(false),
    shown = all ? rows : rows.slice(0, MOST);
  return h(
    'section',
    { 'aria-label': title, style: { flex: '1 1 280px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 10 } },
    U.row(
      8,
      U.h2(title),
      rows.length
        ? h(
            'span',
            { style: { color: USER.muted } },
            rows.reduce((a, b) => a + (b.count || 1), 0),
          )
        : null,
    ),
    hint ? U.muted(hint, 14) : null,
    rows.length
      ? h(
          'ul',
          { style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 } },
          shown.map((b, i) => h(Item, { key: (b.ref || b.kind + (b.name || b.team)) + i, b, say: say(b), act })),
        )
      : U.muted(none),
    rows.length > shown.length
      ? h(
          'div',
          null,
          U.btn('Show the ' + n_of(rows.length - shown.length, 'other', 'others'), () => setAll(true), { small: true }),
        )
      : null,
  );
}

const vmSay = (b) => [b.kind === 'DB server' ? (b.notes || [])[0] : 'VM', b.on && 'on ' + b.on, (b.os || []).slice(-1)[0], b.power === 'OFF' && 'off'].filter(Boolean).join(' · ');
const boxSay = (b) => (b.kind === 'VM' ? vmSay(b) : [b.kind, b.env, b.port, (b.ports || []).join(', ')].filter(Boolean).join(' · '));

export function AppPage({ comp, call, admin, openVm, openNs, href }) {
  const [d, setD] = React.useState(null);
  React.useEffect(() => {
    let live = true;
    call('GET', '/api/map/focus?ref=' + encodeURIComponent('c:' + comp.id)).then(
      (x) => live && setD(x),
      (e) => live && setD({ error: e.message }),
    );
    return () => {
      live = false;
    };
  }, [comp.id, comp.name, comp.deps.length]);
  if (!d) return U.wait('Reading what it runs on…');
  if (d.error) return U.bad(d.error);
  if (d.missing || !d.app) return null;
  const a = d.app,
    x = a.db,
    by = (d.over || []).find((b) => b.kind === 'Database service'),
    act = { openVm, href },
    src = (comp.meta || {}).src || {},
    parts = a.parts;
  const names = x
    ? [
        ['Engine', x.form || x.engine],
        x.ver ? ['Version', x.ver] : null,
        by
          ? [
              x.own ? 'Deployed by' : 'Registered in',
              [by.locked ? 'An NDB of the admins' : h('a', { key: 'a', href: href(by.ref.slice(2)), style: link }, by.name), x.own && x.made ? ', on ' + x.made : ''],
            ]
          : null,
        ['Name in NDB', x.name],
        x.db && x.db !== x.name ? ['Database', x.db] : null,
        x.inside.length ? ['Databases inside', words(x.inside.slice(0, 12)) + (x.inside.length > 12 ? ' and ' + (x.inside.length - 12) + ' more' : '')] : null,
        x.clone ? ['A clone of', x.clone + (x.fresh ? ', refreshed on ' + x.fresh : '')] : null,
        x.tm ? ['Time machine', x.tm + (x.sla ? ', SLA ' + x.sla : '')] : null,
        x.status ? ['State in NDB', x.status] : null,
      ].filter(Boolean)
    : src.app || a.partsName === 'Its VMs'
      ? [
          ['VMs', a.parts.length ? 'Those with the category AppType: ' + (src.app || comp.name) : 'No VM has the category AppType: ' + (src.app || comp.name)],
          ['Team', d.center.team || 'None yet' + (admin ? ': an admin chooses it, Edit' : '')],
        ]
      : [['Deployed by', admin && src.ndb ? 'Not found in its NDB any more' : 'Not by an NDB that IT Factory reads']];
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 22, minWidth: 0 } },
    U.card('What it is', 'plain', U.h2('What it is'), facts(names)),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'flex-start', gap: 24 } },
      h(List, { title: 'Runs on', rows: a.on, say: (b) => b.kind, act, none: 'Not known yet.' }),
      h(List, { title: a.partsName, rows: parts, say: vmSay, act, none: a.partsName === 'DB servers' ? 'No VM found for it in the last readings.' : 'None in the last readings.' }),
      h(List, {
        title: 'Needs it',
        rows: a.users,
        say: boxSay,
        act,
        none: 'Nobody yet, as far as IT Factory knows.',
        hint: a.users.some((b) => b.flow) ? 'From the traffic of the last ' + (d.hours || 24) + ' hours too.' : '',
      }),
      a.needs.length ? h(List, { title: 'It needs too', rows: a.needs, say: boxSay, act }) : null,
      (a.ns || []).length
        ? h(
            'section',
            { 'aria-label': 'Namespaces', style: { flex: '1 1 280px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 10 } },
            U.h2('Namespaces'),
            a.ns.map((n) =>
              h(
                'button',
                {
                  key: n.key,
                  type: 'button',
                  onClick: () => openNs(n.k8s.sid, n.k8s.ns),
                  style: {
                    minHeight: 54,
                    padding: '6px 12px',
                    borderRadius: 12,
                    border: '1px solid ' + USER.line,
                    background: '#ffffff',
                    color: USER.ink,
                    font: 'inherit',
                    textAlign: 'left',
                    cursor: 'pointer',
                  },
                },
                h('b', { style: { fontWeight: 600 } }, n.name),
                U.sub([n.as, n.a].join(' · ')),
              ),
            ),
          )
        : null,
    ),
    (d.over || []).length
      ? h(
          'section',
          { 'aria-label': 'Managed by', style: { display: 'flex', flexDirection: 'column', gap: 10, padding: 18, border: '1px dashed ' + USER.field, borderRadius: 16 } },
          U.h2('Managed by'),
          U.muted(comp.name + ' goes on when they stop.'),
          h(
            'ul',
            { style: { listStyle: 'none', margin: 0, padding: 0, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(260px, 100%), 1fr))', gap: 8 } },
            d.over.map((b, i) => h(Item, { key: (b.ref || '') + i, b, say: (b.kind === 'Database service' ? 'NDB' : b.kind) + ' · ' + b.why, act })),
          ),
        )
      : null,
  );
}
