// 2.5e: the page of an NDB (Jerem, 18 December 19:57: "ndb management can be multicluster and ha ... 2 ha proxy (vip), 3 api nodes, 3 repository
// nodes (postgresql) and still one ndb vm agent per cluster"; the picture was validated at 21:52): how it is built, the databases it deployed, its
// start order, its form, and what stops with it. What is found comes from the server (itfactory/ndbform.py); an admin can say it in its place.
import React from 'react';
import { USER, kit, n_of, when } from './kit.js';
import { icon } from './map.js';
import { NdbServers } from './ndb.js';

const h = React.createElement;
const U = kit(USER);
const FIRST = 8; // the databases shown on the page; See them all opens the Application view
const DOT = { ok: '#2f9e5b', bad: '#b3261e', grey: '#8a94b3' };
// the pictures of the parts: HAProxy, an agent; the others are those of the map
const PART = {
  proxy: '<circle cx="5" cy="12" r="2.4"/><path d="M7.4 12H12M12 12l5-6M12 12h5M12 12l5 6"/><circle cx="19" cy="5.5" r="1.8"/><circle cx="19" cy="12" r="1.8"/><circle cx="19" cy="18.5" r="1.8"/>',
  agent: '<circle cx="12" cy="8" r="3.4"/><path d="M5 20a7 7 0 0 1 14 0"/>',
  arrow: '<path d="M4 12h15M13 6l6 6-6 6"/>',
};
const part = (k, size = 20) =>
  PART[k]
    ? h('svg', {
        'aria-hidden': true,
        width: size,
        height: size,
        viewBox: '0 0 24 24',
        fill: 'none',
        stroke: 'currentColor',
        strokeWidth: 1.8,
        strokeLinecap: 'round',
        strokeLinejoin: 'round',
        style: { flex: 'none' },
        dangerouslySetInnerHTML: { __html: PART[k] },
      })
    : icon('', size, { api: 'app', repo: 'db', server: 'ndb' }[k] || 'box');
const FORMS = [
  ['single', 'Single', '1 VM does it all'],
  ['multi', 'Multi-cluster', '1 server, and an agent on each cluster'],
  ['ha', 'High availability', '2 HAProxy with one address, 3 API nodes, 3 repository nodes, and an agent on each cluster'],
];
const ROLES = { single: ['server'], multi: ['server', 'agent'], ha: ['proxy', 'api', 'repo', 'agent'] };
const ROLE = { server: 'NDB server', proxy: 'HAProxy', api: 'API nodes', repo: 'Repository', agent: 'Agents' };
const link = { color: USER.ink, fontWeight: 600, textUnderlineOffset: 3 };
const plain = { all: 'unset', cursor: 'pointer', ...link, textDecoration: 'underline' };

// What the head of the page says: its form, and if all its VMs run. form: what GET /api/components/{id}/ndb gives.
export function ndbChips(form) {
  if (!form) return null;
  const vms = form.roles.flatMap((r) => r.vms),
    off = vms.filter((v) => (v.st || [])[0] === 'bad' || (v.st || [])[1] === 'Off'),
    ran = vms.find((v) => (v.st || [])[2]);
  return h(
    React.Fragment,
    null,
    form.name ? U.chip(form.name, 'info') : null,
    !vms.length || vms.some((v) => !(v.st || []).length)
      ? null
      : ran
        ? U.chip('Its VMs were last read on ' + when(ran.st[2]), 'grey')
        : off.length
          ? U.chip(n_of(off.length, 'VM is', 'VMs are') + ' off', 'bad')
          : U.chip('Everything runs', 'ok'),
  );
}

function VmBox({ v, vip, openVm }) {
  const st = v.st || [],
    tone = st[2] || !st.length ? 'grey' : st[0] === 'ok' ? 'ok' : 'bad';
  return h(
    'button',
    {
      type: 'button',
      onClick: () => openVm(v.cl, v.id),
      title: st.length ? st[1] + (st[2] ? ' on ' + when(st[2]) : '') : 'Its state was not read',
      style: {
        display: 'flex',
        alignItems: 'center',
        gap: 10,
        width: '100%',
        minHeight: 50,
        boxSizing: 'border-box',
        padding: '6px 12px',
        border: '1px solid ' + USER.line,
        borderRadius: 11,
        background: '#ffffff',
        color: USER.ink,
        font: 'inherit',
        textAlign: 'left',
        cursor: 'pointer',
      },
    },
    h('span', { role: 'img', 'aria-label': st.length ? st[1] : 'State not read', style: { flex: 'none', width: 10, height: 10, borderRadius: 999, background: DOT[tone] } }),
    h(
      'span',
      { style: { minWidth: 0, flex: 1 } },
      h('span', { style: { display: 'block', fontWeight: 600, fontSize: 15, lineHeight: 1.3, overflowWrap: 'anywhere' } }, v.n),
      h('span', { style: { display: 'block', color: USER.muted, fontSize: 14, lineHeight: 1.3 } }, 'on ' + [v.on, v.host].filter(Boolean).join(', ')),
    ),
    vip
      ? h(
          'span',
          {
            style: {
              flex: 'none',
              display: 'inline-flex',
              alignItems: 'center',
              minHeight: 22,
              padding: '0 8px',
              borderRadius: 7,
              background: USER.ink,
              color: '#ffffff',
              fontSize: 13,
              fontWeight: 600,
            },
          },
          'VIP',
        )
      : null,
  );
}

const panel = { minWidth: 0, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', gap: 8, padding: 14, borderRadius: 14, background: USER.soft };
function Part({ r, form, openVm, wide }) {
  const n = r.vms.length,
    say = !n
      ? 'Not found in the readings'
      : r.id === 'proxy'
        ? n_of(n, 'VM') + (form.vip ? ', one address: ' + form.vip : '')
        : r.id === 'repo'
          ? n_of(n, 'VM') + ', PostgreSQL'
          : r.id === 'api'
            ? n_of(n, 'VM')
            : r.what;
  return h(
    'section',
    { 'aria-label': r.name, style: { ...panel, flex: wide ? '1 1 100%' : '1 1 210px' } },
    h('h3', { style: { display: 'flex', alignItems: 'center', gap: 8, margin: 0, fontSize: 16, fontWeight: 650 } }, part(r.id), r.name),
    h('p', { style: { margin: '-6px 0 0', color: USER.muted, fontSize: 14 } }, say),
    wide
      ? h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 8 } },
          r.vms.map((v) => h('div', { key: v.ref, style: { flex: '1 1 200px', minWidth: 0 } }, h(VmBox, { v, openVm }))),
        )
      : r.vms.map((v) => h(VmBox, { key: v.ref, v, vip: v.vip, openVm })),
  );
}

// Change it: an admin says the form, and which VM does what
function FormEdit({ comp, d, act, done }) {
  const now = d.form,
    by = new Map(d.vms.map((v) => [v.ref, v])),
    guess = (kind) =>
      Object.fromEntries(
        ROLES[kind].map((r) => [r, r === 'server' ? d.vms.filter((v) => v.mine && !v.role).slice(0, 1) : d.vms.filter((v) => v.role === r)].map((x, i) => (i ? x.map((v) => v.ref) : x))),
      ),
    had = () => Object.fromEntries(now.roles.map((r) => [r.id, r.vms.map((v) => v.ref)]));
  const [kind, setKind] = React.useState(now.by ? now.form : ''),
    [vms, setVms] = React.useState(now.form ? had() : {}),
    [q, setQ] = React.useState({}),
    [busy, setBusy] = React.useState(false),
    [err, setErr] = React.useState('');
  const choose = (k) => {
    setKind(k);
    setErr('');
    if (k) setVms(k === now.form ? had() : guess(k));
  };
  const used = new Set((ROLES[kind] || []).flatMap((r) => vms[r] || [])),
    put = (r, list) => setVms({ ...vms, [r]: list });
  const save = async () => {
    setBusy(true);
    setErr('');
    const r = await act('PUT', '/api/components/' + comp.id + '/ndb/form', { form: kind, vms: kind ? Object.fromEntries(ROLES[kind].map((k) => [k, vms[k] || []])) : {} }, 'Saved');
    setBusy(false);
    if (r) done();
  };
  const role = (r) => {
    const words_ = (q[r] || '').trim().toLowerCase(),
      hits = d.vms.filter((v) => !used.has(v.ref) && (words_ ? v.n.toLowerCase().includes(words_) || v.on.toLowerCase().includes(words_) || v.ip.includes(words_) : v.mine)).slice(0, 8);
    return h(
      'fieldset',
      { key: r, style: { margin: 0, padding: 14, border: '1px solid ' + USER.line, borderRadius: 14, display: 'flex', flexDirection: 'column', gap: 10, minWidth: 0, flex: '1 1 300px' } },
      h('legend', { style: { padding: '0 6px', fontWeight: 650 } }, ROLE[r]),
      (vms[r] || []).length
        ? h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 6 } },
            vms[r].map((ref) =>
              h(
                'span',
                { key: ref, style: { display: 'inline-flex', alignItems: 'center', gap: 4, padding: '2px 4px 2px 10px', borderRadius: 10, background: USER.soft, fontSize: 15 } },
                by.has(ref) ? by.get(ref).n : 'A VM that is gone',
                h(
                  'button',
                  {
                    type: 'button',
                    'aria-label': 'Take out ' + (by.has(ref) ? by.get(ref).n : 'it'),
                    onClick: () =>
                      put(
                        r,
                        vms[r].filter((x) => x !== ref),
                      ),
                    style: { minWidth: 32, minHeight: 32, border: 0, borderRadius: 8, background: 'transparent', color: USER.ink, fontSize: 18, cursor: 'pointer' },
                  },
                  '×',
                ),
              ),
            ),
          )
        : U.muted('None yet.'),
      U.text(q[r] || '', (v) => setQ({ ...q, [r]: v }), { aria: 'Find a VM for ' + ROLE[r], ph: 'Find a VM by its name, its cluster or its address', small: true }),
      hits.length
        ? h(
            'div',
            { role: 'group', 'aria-label': 'VMs found for ' + ROLE[r], style: { display: 'flex', flexWrap: 'wrap', gap: 6 } },
            hits.map((v) =>
              h(
                'button',
                {
                  key: v.ref,
                  type: 'button',
                  onClick: () => put(r, (vms[r] || []).concat(v.ref)),
                  style: {
                    minHeight: 36,
                    padding: '0 10px',
                    borderRadius: 10,
                    border: '1px dashed ' + USER.field,
                    background: '#ffffff',
                    color: USER.ink,
                    font: 'inherit',
                    fontSize: 14,
                    cursor: 'pointer',
                  },
                },
                '+ ' + v.n,
                h('span', { style: { color: USER.muted } }, ' on ' + v.on),
              ),
            ),
          )
        : words_
          ? U.muted('No VM found with this.', 14)
          : null,
    );
  };
  return U.card(
    'Change its form',
    'blue',
    U.h2('Its form'),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 10 } },
      U.radio('ndb-form', 'As IT Factory finds it', now.auto.name ? 'Now: ' + now.auto.name.toLowerCase() : 'Now: not found', !kind, () => choose('')),
      FORMS.map(([k, name, what]) =>
        h(
          React.Fragment,
          { key: k },
          U.radio('ndb-form', name, what, kind === k, () => choose(k)),
        ),
      ),
    ),
    kind ? h('div', { style: { display: 'flex', flexWrap: 'wrap', gap: 12 } }, ROLES[kind].map(role)) : null,
    err ? U.bad(err) : null,
    U.row(10, U.btn(busy ? 'Saving…' : 'Save', save, { look: 'primary', off: busy || (!!kind && !ROLES[kind].some((r) => r !== 'agent' && (vms[r] || []).length)) }), U.btn('Cancel', done)),
  );
}

const facts = (rows) =>
  h(
    'dl',
    { style: { margin: 0, display: 'flex', flexDirection: 'column' } },
    rows.map(([k, v], i) =>
      h(
        'div',
        { key: k, style: { padding: '10px 0', borderTop: i ? '1px solid ' + USER.line : 0 } },
        h('dt', { style: { color: USER.muted, fontSize: 15 } }, k),
        h('dd', { style: { margin: '2px 0 0', fontSize: 15, lineHeight: 1.5 } }, v),
      ),
    ),
  );

// comp: the component; call, act: how the page asks the server; openVm; href(id): the page of a component; seeAll(): its databases in Components;
// tell(form): for the head of the page
export function NdbPage({ comp, call, act, openVm, href, seeAll, tell }) {
  const [d, setD] = React.useState(null),
    [edit, setEdit] = React.useState(false),
    [rev, setRev] = React.useState(0);
  const at = ((comp.meta || {}).ndb || {}).at;
  React.useEffect(() => {
    let live = true;
    call('GET', '/api/components/' + comp.id + '/ndb').then(
      (x) => {
        if (!live) return;
        setD(x);
        tell(x.form);
      },
      (e) => live && setD({ error: e.message }),
    );
    return () => {
      live = false;
    };
  }, [comp.id, at, rev]);
  if (!d) return U.wait('Reading what is known of this NDB…');
  if (d.error) return U.bad(d.error);
  const f = d.form,
    main = f.roles.filter((r) => r.id !== 'agent'),
    agents = f.roles.find((r) => r.id === 'agent'),
    others = FORMS.filter(([k]) => k !== f.form).map(([, name, what]) => name + ': ' + what.replace(/^./, (x) => x.toLowerCase()) + '.'),
    col = { flex: '1 1 300px', minWidth: 0 };
  const change = h('button', { type: 'button', onClick: () => setEdit(true), style: plain }, f.form ? 'Change it' : 'Say how it is built');
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 22, minWidth: 0 } },
    edit
      ? h(FormEdit, {
          comp,
          d,
          act,
          done: () => {
            setEdit(false);
            setRev(rev + 1);
          },
        })
      : null,
    U.card(
      'How it is built',
      'plain',
      U.h2('How it is built'),
      main.length
        ? h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'stretch' } },
            main.map((r, i) =>
              h(
                React.Fragment,
                { key: r.id },
                i ? h('span', { className: 'ndb-arrow', style: { flex: 'none', alignSelf: 'center', color: USER.muted } }, part('arrow', 22)) : null,
                h(Part, { r, form: f, openVm }),
              ),
            ),
          )
        : h('p', { style: { margin: 0 } }, f.how, '. ', change),
      agents && agents.vms.length ? h(Part, { r: agents, form: f, openVm, wide: true }) : null,
      f.gone ? U.bad(n_of(f.gone, 'VM that an admin chose is', 'VMs that an admin chose are') + ' not in the last readings any more.') : null,
    ),
    U.card(
      'Databases it deployed',
      'plain',
      U.row(
        12,
        U.h2('Databases it deployed'),
        d.at ? h('span', { style: { color: USER.muted } }, d.dbs.length + (d.dbs.some((x) => x.id) ? ', in the Application view' : '')) : null,
        d.dbs.some((x) => x.id) ? U.btn('See them all', seeAll, { small: true }) : null,
      ),
      !d.at
        ? U.muted('This NDB was not read yet. Edit it, choose an account of the vault, then Save and read now.')
        : d.dbs.length
          ? U.table(
              'Databases deployed by ' + comp.name,
              [
                ['Database', 18],
                ['Engine', 28],
                ['DB servers', 22],
                ['Clusters', 20],
                ['Environment', 12],
              ],
              d.dbs.slice(0, FIRST).map((x) => ({
                key: x.id || x.name,
                cells: [
                  x.id ? h('a', { href: href(x.id), style: link }, x.name) : x.name,
                  x.engine,
                  x.servers.join(', ') || 'No VM found',
                  x.on.join(', ') || 'Not known',
                  x.env ? U.chip(x.env, x.env === 'Production' ? 'info' : 'grey') : x.id ? 'None' : U.sub('Not in Components: it was deleted there'),
                ],
              })),
              760,
            )
          : U.muted('None yet.'),
      d.dbs.length > FIRST ? U.muted('The first ' + FIRST + ' of ' + d.dbs.length + '. See them all opens the others.', 14) : null,
    ),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 18, alignItems: 'flex-start' } },
      f.start.length
        ? h(
            'div',
            { style: col },
            U.card(
              'Start order',
              'plain',
              U.h2('Start order'),
              f.start.length === 1
                ? h('p', { style: { margin: 0 } }, 'One VM: after the cluster it runs on.')
                : h(
                    'ol',
                    { style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 } },
                    f.start.map((x, i) =>
                      h(
                        'li',
                        { key: x.id, style: { display: 'flex', gap: 12, alignItems: 'flex-start' } },
                        h(
                          'span',
                          {
                            'aria-hidden': true,
                            style: {
                              flex: 'none',
                              width: 26,
                              height: 26,
                              borderRadius: 999,
                              background: USER.soft,
                              fontSize: 14,
                              fontWeight: 600,
                              display: 'inline-flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                            },
                          },
                          i + 1,
                        ),
                        h('span', null, h('b', { style: { fontWeight: 600 } }, x.name), h('span', { style: { display: 'block', color: USER.muted, fontSize: 15 } }, x.why)),
                      ),
                    ),
                  ),
              f.start.length > 1 ? U.muted('To stop it, the other way round. The same order is in Dependency map, Start order.') : null,
            ),
          )
        : null,
      h(
        'div',
        { style: col },
        U.card(
          'Its form',
          'plain',
          U.h2('Its form'),
          facts([
            f.by ? ['Chosen by an admin', f.name] : ['Found', f.auto.words],
            ...(f.by ? [['What IT Factory finds', f.auto.words]] : []),
            [f.form ? 'The other forms' : 'The forms', others.join(' ')],
            ['Wrong?', change],
          ]),
        ),
      ),
      h(
        'div',
        { style: col },
        U.card(
          'If it stops',
          'soft',
          U.h2('If it stops'),
          h('p', { style: { margin: 0, lineHeight: 1.5 } }, 'The databases go on. No new copy of their logs, no clone and no patch until it is back.'),
        ),
      ),
    ),
    d.servers.length ? h(NdbServers, { comp, openVm, data: d }) : null,
  );
}
