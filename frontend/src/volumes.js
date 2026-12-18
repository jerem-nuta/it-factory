// 2.5d: two things the pages of a component and of a cluster share.
// VolumeGroups: who uses each volume group (Jerem, 18 December 21:29: "which one is used by which vms ?"): GET /api/clusters/{id}/vgs.
// ReadLists: what each list of the last reading gave (21:34: "the api doens't return all the objects"), with those that are not complete.
import React, { useEffect, useState } from 'react';
import { ADMIN, USER, kit, n_of, size, when, words } from './kit.js';

const h = React.createElement;
const U = kit(USER);
const REST = { k8s: ['Kubernetes', 'info'], ndb: ['NDB', 'info'], own: ['Nutanix', 'info'], kept: ['Copied', 'info'], ask: ['Not sure', 'warn'] };
const line = (...kids) => h('span', { style: { display: 'block', marginBottom: 6 } }, ...kids);
const link = (t, onClick) => h('button', { type: 'button', onClick, style: { all: 'unset', cursor: 'pointer', color: USER.link, textDecoration: 'underline', fontWeight: 600 } }, t);

function UsedBy({ x, openVm, admin, pc }) {
  const k = x.claim,
    vol = k ? (k.ns ? k.ns + ' / ' : '') + k.name + ' in ' + k.on : '';
  return h(
    React.Fragment,
    null,
    ...x.by.map((b, i) =>
      h(
        React.Fragment,
        { key: i },
        b.k === 'vm'
          ? line(
              link(b.n, () => openVm(b.cl, b.id)),
              U.sub('VM on ' + b.on + (b.how === 'iSCSI' ? ', over iSCSI' : '') + (b.dbs && b.dbs.length ? ' · ' + words(b.dbs) + ' in NDB' : '')),
            )
          : b.k === 'locked'
            ? line('A VM of ' + b.n)
            : line(U.mono(b.n), U.sub('iSCSI client: no VM has this name or this address')),
      ),
    ),
    k ? line(U.sub('Volume of Kubernetes: ' + vol)) : null,
    x.state === 'free'
      ? h(
          'span',
          { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
          U.chip('Not used', 'warn'),
          admin ? h('a', { href: '#Operations/clean/vg:' + pc + ':' + x.id, 'aria-label': 'Delete ' + x.name, style: { color: '#9b1219', fontWeight: 600 } }, 'Delete') : null,
        )
      : REST[x.state]
        ? h(React.Fragment, null, U.chip(...REST[x.state]), U.sub(x.why))
        : null,
  );
}

export function VolumeGroups({ call, cl, openVm, title }) {
  const [d, setD] = useState(null),
    [err, setErr] = useState(''),
    [q, setQ] = useState(''),
    [what, setWhat] = useState('all');
  useEffect(() => {
    let on = true;
    setD(null);
    call('GET', '/api/clusters/' + cl + '/vgs').then(
      (x) => on && setD(x),
      (e) => on && setErr(e.message),
    );
    return () => {
      on = false;
    };
  }, [call, cl]);
  if (err) return U.bad(err);
  if (!d) return U.wait('Reading the volume groups…');
  if (!d.at) return U.muted('Not read yet: read its Prism Central (Components, its page).');
  const is = { all: () => true, used: (x) => x.state === 'used', free: (x) => x.state === 'free', rest: (x) => !!REST[x.state] },
    n = (k) => d.rows.filter(is[k]).length,
    word = q.trim().toLowerCase(),
    all = (x) => [x.name, x.descr, ...x.by.flatMap((b) => [b.n, b.on, ...(b.dbs || [])]), x.claim && x.claim.ns, x.claim && x.claim.name].filter(Boolean).join(' ').toLowerCase(),
    rows = d.rows.filter((x) => is[what](x) && (!word || all(x).includes(word))).sort((a, b) => (what === 'free' ? (b.size || 0) - (a.size || 0) : 0)),
    free = d.rows.filter((x) => x.state === 'free');
  return h(
    'section',
    { 'aria-label': title || 'Volume groups', style: { display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 } },
    U.row(
      12,
      title ? U.h2(title) : null,
      U.muted(
        (!d.rows.length
          ? d.admin
            ? 'No volume group on this cluster'
            : 'No volume group of your VMs on this cluster'
          : d.rows.length === d.n
            ? n_of(d.n, 'volume group')
            : n_of(d.rows.length, 'volume group') + ' of your VMs, of ' + d.n + ' on this cluster') +
          (free.length ? ', ' + free.length + ' not used' : '') +
          '. Read ' +
          when(d.at, true) +
          '.',
        14,
      ),
      d.admin && free.length > 1
        ? h(
            'a',
            { href: '#Operations/clean/' + free.map((x) => 'vg:' + d.pcId + ':' + x.id).join(','), style: { color: '#9b1219', fontWeight: 600 } },
            'Delete the ' + free.length + ' that nothing uses (' + size(free.reduce((a, x) => a + (x.size || 0), 0)) + ')',
          )
        : null,
    ),
    d.part ? U.bad('Prism Central gave a part of its volume groups: the others are missing here.') : null,
    d.rows.length > 5
      ? U.row(
          12,
          h('div', { style: { flex: '1 1 260px', maxWidth: 420 } }, U.text(q, setQ, { aria: 'Find a volume group', ph: 'A volume group, a VM, a claim, a database' })),
          U.twoWay(
            'What to show',
            [
              ['all', 'All (' + d.rows.length + ')'],
              ['used', 'Used (' + n('used') + ')'],
              ['free', 'Not used (' + n('free') + ')'],
              ['rest', 'Others (' + n('rest') + ')'],
            ],
            what,
            setWhat,
          ),
        )
      : null,
    rows.length
      ? U.table(
          title || 'Volume groups',
          [
            ['Volume group', 42],
            ['Size', 16],
            ['Used by', 42],
          ],
          rows.map((x) => ({
            key: x.id,
            cells: [
              h(React.Fragment, null, x.name, x.share === 'SHARED' ? U.sub('Shared: several can use it at once') : null, x.descr ? U.sub(x.descr) : null),
              h(React.Fragment, null, x.size === null ? 'Not read' : size(x.size), x.disks === null ? null : U.sub(n_of(x.disks, 'disk'))),
              h(UsedBy, { x, openVm, admin: d.admin, pc: d.pcId }),
            ],
          })),
          460,
        )
      : d.rows.length
        ? U.muted('Nothing found.')
        : null,
  );
}

// tone: the colours of the page it is on
export function ReadLists({ lists, at, admin }) {
  const K = kit(admin ? ADMIN : USER),
    [all, setAll] = useState(false);
  if (!lists || !lists.length) return null;
  const cut = lists.filter((x) => x.cut),
    few = lists.filter((x) => !x.cut && !x.no && x.of > x.n),
    no = lists.filter((x) => x.no),
    away = lists.filter((x) => x.away),
    good = lists.filter((x) => !x.no && (all || x.n));
  const rows = [
    ...cut.map((x) => [
      'bad',
      x.w +
        ': ' +
        n_of(x.n, 'object') +
        ' of ' +
        n_of(x.of, 'object').split(' ')[0] +
        ', then ' +
        x.cut +
        '. ' +
        (x.old ? 'IT Factory keeps those of ' + when(x.at, true) + ', read whole.' : 'The others are missing in IT Factory. Read it again.'),
    ]),
    ...few.map((x) => ['warn', x.w + ': Prism Central counts ' + n_of(x.of, 'object').split(' ')[0] + ', and gave ' + n_of(x.n, 'object').split(' ')[0] + ' to this account.']),
    ...away.map((x) => [
      'warn',
      n_of(x.away, 'VM') +
        (x.away === 1 ? ' is on ' : ' are on ') +
        words(x.awayOn) +
        ', not in Components: add ' +
        (x.awayOn.length > 1 ? 'them' : 'it') +
        ' to see ' +
        (x.away === 1 ? 'it.' : 'them.'),
    ]),
    ...no.filter((x) => !/ 404$/.test(x.no)).map((x) => ['warn', x.w + ': not given. ' + x.no + '.' + (x.at ? ' IT Factory keeps those of ' + when(x.at, true) + '.' : '')]),
  ];
  return h(
    'div',
    { role: 'group', 'aria-label': 'What the last reading gave', style: { display: 'flex', flexDirection: 'column', gap: 10, minWidth: 0 } },
    K.row(
      10,
      h('b', { style: { fontWeight: 600 } }, 'What the last reading gave'),
      cut.length ? K.chip(n_of(cut.length, 'list') + ' not complete', 'bad') : K.chip('Every list is complete', 'ok'),
      at ? K.muted(when(at, true), 14) : null,
    ),
    rows.length ? h(K.Checks, { rows }) : null,
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 6 } },
      ...good.map((x) =>
        h(
          'span',
          { key: x.k },
          K.chip(x.w + ' ' + Number(x.n).toLocaleString('en') + (x.cut || x.of > x.n ? ' of ' + Number(x.of).toLocaleString('en') : x.newest ? ', the newest' : ''), x.cut ? 'bad' : 'grey'),
        ),
      ),
      lists.some((x) => !x.n) ? K.btn(all ? 'Hide the empty ones' : 'All the lists', () => setAll(!all), { small: true }) : null,
    ),
    all && no.length ? K.muted('Not given by this Prism Central: ' + no.map((x) => x.w + ' (' + x.no.replace('Prism Central ', '') + ')').join(', ') + '.', 14) : null,
  );
}
