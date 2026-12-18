// 2.5a: what people ask of IT operations, in IT demands: #OpsAsk/policy, #OpsAsk/container, #OpsAsk/copies. A manager approves, then an
// admin writes it. They see only their own VMs; the machines of other teams come without their name and their address (itopsask.py).
import React from 'react';
import { USER as C, icon, kit, n_of, words } from './kit.js';

const h = React.createElement;
const { useState, useEffect, useRef } = React;
const { BOX, Checks, bad, box, btn, card, cols2, h2, head, label, mono, muted, numH2, pick, radio, row, sub, table, text, tick, wait } = kit(C);

const KIND = {
  policy: ['A security policy for my application', 'Say which VMs, and who must reach them. You see only your own VMs, and what touches them.'],
  container: ['A storage container', 'A place of its own for the disks of your VMs. Say how much space, and where.'],
  copies: ['Copies for my VMs', 'Say how often, and on which site. You see only your own VMs.'],
};
const NEXT = {
  policy: [
    ['An admin creates it', 'In Monitor: nothing is cut. You see it in Security.'],
    ['Two weeks later, Enforce', 'An admin looks at what it would cut, then turns it on.'],
  ],
  container: [['An admin creates it', 'The same name on each cluster you tick. You read it in My demands.']],
  copies: [['An admin creates it', 'The first copies start at once. You see them in Backup and replication.']],
};
const crumbs = (k) =>
  h(
    'nav',
    { 'aria-label': 'Where you are', style: { display: 'flex', flexWrap: 'wrap', gap: 8, fontSize: 15 } },
    h('a', { href: '#Demands', style: { color: C.link, fontWeight: 500 } }, 'IT demands'),
    h('span', { 'aria-hidden': true, style: { color: C.muted } }, '›'),
    h('span', null, 'My VMs'),
    h('span', { 'aria-hidden': true, style: { color: C.muted } }, '›'),
    h('b', { 'aria-current': 'page', style: { fontWeight: 600 } }, KIND[k][0]),
  );
const none = (d) =>
  d.vms.length
    ? null
    : card(
        'Your VMs',
        'amber',
        h('b', null, 'IT Factory knows no VM of yours.'),
        muted('Yours are the VMs you own in Prism Central, and those of a project named after one of your teams. Ask an admin to set their owner or their project.'),
      );
const end = (e) => (e.lock ? h('span', null, icon('lock', 16, C.muted), ' ', e.t, e.sub ? sub(e.sub) : null) : h('span', null, e.t, e.sub ? sub(e.sub) : null));

// What happens once it is sent, beside every form.
const Next = ({ kind, time }) =>
  card(
    'What happens next',
    '',
    h2('What happens next'),
    h(
      'ol',
      { style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 14 } },
      [['You send it', 'It gets a number, such as DEM-0061.'], ['A manager approves', 'Never the person who asks.'], ...NEXT[kind]].map(([t, x], i) =>
        h(
          'li',
          { key: t, style: { display: 'flex', gap: 14 } },
          h(
            'span',
            {
              'aria-hidden': true,
              style: {
                width: 28,
                height: 28,
                flex: 'none',
                borderRadius: 999,
                background: C.soft,
                fontSize: 14,
                fontWeight: 600,
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
              },
            },
            i + 1,
          ),
          h('span', null, h('b', { style: { fontWeight: 600 } }, t), sub(x)),
        ),
      ),
    ),
    time ? muted('Usually ' + time + '.') : null,
  );

// The VMs of this person, to tick.
function Mine({ d, on, set, tiers, seen }) {
  const [q, setQ] = useState('');
  const rows = d.vms.filter((v) => !q.trim() || (v.n + ' ' + v.app + ' ' + v.cl + ' ' + v.tier).toLowerCase().includes(q.trim().toLowerCase()));
  const put = (v, o) => set({ ...on, [v.ref]: { ...(on[v.ref] || { tier: v.tier }), ...o } });
  return h(
    React.Fragment,
    null,
    d.vms.length > 8
      ? h('input', {
          type: 'search',
          value: q,
          onChange: (e) => setQ(e.target.value),
          'aria-label': 'Find a VM',
          placeholder: 'Find a VM: name, application or cluster',
          style: { ...BOX, border: 0, background: C.soft },
        })
      : null,
    table(
      'Your VMs',
      [['', 7], ['VM', 35], ...(tiers ? [['What it does', 28]] : [['Runs on', 28]]), [tiers ? 'Today' : 'Copies today', 30]],
      rows.slice(0, 200).map((v) => ({
        key: v.ref,
        name: 1,
        cells: [
          box(on[v.ref] && on[v.ref].on, (x) => put(v, { on: x }), v.n),
          h(React.Fragment, null, v.n, sub(tiers ? v.cl : n_of(v.gib, 'GiB', 'GiB'))),
          tiers
            ? pick((on[v.ref] || v).tier || '', (x) => put(v, { tier: x, on: true }), [['', 'Not said'], ...tiers.map((x) => [x, x])], { small: true, aria: 'What ' + v.n + ' does' })
            : v.cl + (v.site !== v.cl ? ', ' + v.site : ''),
          seen(v),
        ],
      })),
      560,
    ),
    rows.length > 200 ? muted('The first 200 of ' + rows.length + '. Type a part of the name.') : null,
  );
}

function Policy({ call, d, send, busy, err }) {
  const [on, setOn] = useState({}),
    [app, setApp] = useState(''),
    [rules, setRules] = useState([]),
    [look, setLook] = useState(''),
    [more, setMore] = useState([]),
    [why, setWhy] = useState(''),
    [needed, setNeeded] = useState('');
  const picked = d.vms.filter((v) => on[v.ref] && on[v.ref].on).map((v) => ({ ref: v.ref, tier: on[v.ref].tier || '' }));
  const key = JSON.stringify(picked),
    n = useRef(0);
  useEffect(() => {
    const me = ++n.current,
      vms = JSON.parse(key);
    if (!vms.length) {
      setRules([]);
      return undefined;
    }
    const t = setTimeout(async () => {
      setLook('busy');
      try {
        const x = await call('POST', '/api/ops-ask/policy/seen', { vms });
        if (me !== n.current) return;
        setRules((old) => x.rules.map((r) => ({ ...r, on: (old.find((o) => o.k === r.k) || r).on })));
        setLook('');
      } catch (e) {
        if (me === n.current) setLook(e.message);
      }
    }, 500);
    return () => clearTimeout(t);
  }, [key, call]);
  const tiers = [...new Set(picked.map((v) => v.tier).filter(Boolean))];
  const up = (i, o) => setMore(more.map((x, k) => (k === i ? { ...x, ...o } : x)));
  const go = () => send({ app: app.trim(), vms: picked, rules: rules.filter((r) => r.on).map((r) => r.k), more: more.filter((x) => x.who.trim() || x.port.trim()), why, needed });
  return h(Form, {
    kind: 'policy',
    time: d.time,
    go,
    busy,
    err,
    why,
    setWhy,
    needed,
    setNeeded,
    n: 3,
    off: !picked.length || !app.trim(),
    parts: [
      card(
        'Your VMs',
        '',
        numH2(1, 'Your VMs'),
        muted('Only yours: the VMs you own in Prism Central, and those of your projects.'),
        h(
          'div',
          { style: { maxWidth: 380 } },
          label(
            'Your application',
            text(app, (v) => setApp(v.slice(0, 60)), { ph: 'Web shop' }),
            'Its name, as people call it',
          ),
        ),
        h(Mine, { d, on, set: setOn, tiers: d.tiers, seen: (v) => (v.sec.length ? 'In ' + words(v.sec) : 'In no policy') }),
      ),
      card(
        'Who must reach them',
        '',
        numH2(2, 'Who must reach them'),
        muted(
          !picked.length
            ? 'Tick your VMs first.'
            : d.flow
              ? 'From what was seen in the last 14 days. Untick what should stop. Tick an address with no name only if you know it.'
              : 'No traffic was read yet: write who must reach them.',
        ),
        look === 'busy' ? wait('Reading the traffic…') : look ? bad(look) : null,
        rules.length
          ? table(
              'Who reaches them today',
              [
                ['', 7],
                ['From', 33],
                ['To', 24],
                ['Service', 18],
                ['Seen a day', 18],
              ],
              rules.map((r) => ({
                key: r.k,
                name: 1,
                cells: [
                  box(r.on, (x) => setRules(rules.map((y) => (y.k === r.k ? { ...y, on: x } : y))), r.from.t + ' to ' + r.to.t + ', ' + r.what),
                  end(r.from),
                  end(r.to),
                  mono(r.what),
                  r.day.toLocaleString('en'),
                ],
              })),
              560,
            )
          : picked.length && !look && d.flow
            ? muted('No traffic was seen on these VMs.')
            : null,
        ...more.map((x, i) =>
          h(
            'fieldset',
            {
              key: 'm' + i,
              style: { margin: 0, padding: '12px 14px', border: '1px solid ' + C.line, borderRadius: 14, display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end', minWidth: 0 },
            },
            h('legend', { style: { padding: '0 6px', fontSize: 14, color: C.muted } }, 'Someone else'),
            label(
              'Who',
              text(x.who, (v) => up(i, { who: v.slice(0, 80) }), { ph: 'A name, an address or a range', small: true }),
              '',
              200,
            ),
            label(
              'Reaches',
              pick(x.tier, (v) => up(i, { tier: v }), [['', 'All of them'], ...tiers.map((t) => [t, t])], { small: true }),
              '',
              130,
            ),
            label(
              'On',
              pick(
                x.proto,
                (v) => up(i, { proto: v }),
                [
                  ['TCP', 'TCP'],
                  ['UDP', 'UDP'],
                ],
                { small: true },
              ),
              '',
              90,
            ),
            label(
              'Port',
              text(x.port, (v) => up(i, { port: v.slice(0, 40) }), { ph: '443', small: true, w: 80 }),
              '',
              100,
            ),
            btn('Remove', () => setMore(more.filter((_, k) => k !== i)), { small: true, aria: 'Remove ' + (x.who || 'this line') }),
          ),
        ),
        picked.length && more.length < 20
          ? row(
              10,
              btn('Someone else must reach them', () => setMore([...more, { who: '', tier: '', proto: 'TCP', port: '' }]), { small: true }),
            )
          : null,
      ),
    ],
    top: none(d),
  });
}

function Container({ d, send, busy, err }) {
  const [f, setF] = useState({ name: '', tib: '' }),
    [on, setOn] = useState({}),
    [why, setWhy] = useState(''),
    [needed, setNeeded] = useState('');
  const ids = Object.keys(on).filter((k) => on[k]);
  return h(Form, {
    kind: 'container',
    time: d.time,
    go: () => send({ name: f.name.trim(), tib: f.tib.trim(), clusters: ids, why, needed }),
    busy,
    err,
    why,
    setWhy,
    needed,
    setNeeded,
    n: 3,
    off: !f.name.trim() || !f.tib.trim() || !ids.length,
    parts: [
      card(
        'The container',
        '',
        numH2(1, 'The container'),
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 16 } },
          label(
            'Name',
            text(f.name, (v) => setF({ ...f, name: v.slice(0, 75) }), { ph: 'shop-data' }),
            'Letters, digits, dots, dashes',
          ),
          label(
            'About how much space, in TiB',
            text(f.tib, (v) => setF({ ...f, tib: v.slice(0, 8) }), { ph: '5' }),
            'The admins set the limit from it',
          ),
        ),
      ),
      card(
        'Where',
        '',
        numH2(2, 'Where'),
        muted('The clusters where your VMs run, and the one of their copies if they have some: the copies look for the same name.'),
        ...d.sites.map((s) =>
          h(
            'fieldset',
            { key: s.name, style: { margin: 0, padding: '12px 16px', border: '1px solid ' + C.line, borderRadius: 14, display: 'flex', flexWrap: 'wrap', gap: '10px 22px', minWidth: 0 } },
            h('legend', { style: { padding: '0 6px', fontWeight: 600 } }, s.name),
            s.clusters.map((c) =>
              h(
                React.Fragment,
                { key: c.id },
                tick(c.name, on[c.id], (v) => setOn({ ...on, [c.id]: v }), c.env),
              ),
            ),
          ),
        ),
      ),
    ],
  });
}

function Copies({ d, send, busy, err }) {
  const [on, setOn] = useState({}),
    [f, setF] = useState({ app: '', every: '3600', site: '', start: true }),
    [why, setWhy] = useState(''),
    [needed, setNeeded] = useState('');
  const picked = d.vms.filter((v) => on[v.ref] && on[v.ref].on),
    here = picked[0] || null;
  // a site where a copy can go: it has another cluster than the one of the VMs
  const sites = d.sites.filter((s) => s.clusters.some((c) => !here || c.id !== here.clId)),
    other = sites.filter((s) => !here || s.name !== here.site);
  const site = sites.some((s) => s.name === f.site) ? f.site : ((other[0] || sites[0]) && (other[0] || sites[0]).name) || '';
  return h(Form, {
    kind: 'copies',
    time: d.time,
    go: () => send({ app: f.app.trim(), vms: picked.map((v) => ({ ref: v.ref })), every: Number(f.every), site, start: f.start, why, needed }),
    busy,
    err,
    why,
    setWhy,
    needed,
    setNeeded,
    n: 3,
    off: !picked.length || !f.app.trim() || !site,
    parts: [
      card(
        'Your VMs',
        '',
        numH2(1, 'Your VMs'),
        muted('Only yours: the VMs you own in Prism Central, and those of your projects.'),
        h(
          'div',
          { style: { maxWidth: 380 } },
          label(
            'Your application',
            text(f.app, (v) => setF({ ...f, app: v.slice(0, 60) }), { ph: 'Web shop' }),
            'Its name, as people call it',
          ),
        ),
        h(Mine, { d, on, set: setOn, seen: (v) => (v.pp.length ? words(v.pp) : 'none') }),
      ),
      card(
        'How often, and where',
        '',
        numH2(2, 'How often, and where'),
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 16 } },
          label(
            'A copy',
            pick(f.every, (v) => setF({ ...f, every: v }), d.every),
            'What you can lose: the work since the last copy',
          ),
          label(
            'On the site',
            pick(site, (v) => setF({ ...f, site: v }), sites.length ? sites.map((s) => [s.name, s.name]) : [['', 'No other site']]),
            here ? 'Your VMs run in ' + here.site : 'Not the one of your VMs',
          ),
        ),
        h(
          'div',
          { role: 'radiogroup', 'aria-label': 'After a disaster', style: { display: 'flex', flexWrap: 'wrap', gap: 12 } },
          radio('oa-start', 'They start on that site after a disaster', 'With a recovery plan, tested apart from the real network.', f.start, () => setF({ ...f, start: true })),
          radio('oa-start', 'Only keep the copies', 'Nothing starts by itself: an admin brings a VM back when you ask.', !f.start, () => setF({ ...f, start: false })),
        ),
      ),
    ],
    top: none(d),
  });
}

// The frame of the three forms: their parts, why and when, the last button, and what happens next.
function Form({ kind, time, parts, top, n, why, setWhy, needed, setNeeded, go, busy, err, off }) {
  return h(
    React.Fragment,
    null,
    crumbs(kind),
    head(KIND[kind][0], KIND[kind][1]),
    top || null,
    cols2(
      3,
      2,
      h(
        React.Fragment,
        null,
        ...parts,
        card(
          'Why, and when',
          '',
          numH2(n, 'Why, and when'),
          h(
            'div',
            null,
            label(
              'What it is for',
              h('textarea', {
                'aria-label': 'What it is for',
                value: why,
                onChange: (e) => setWhy(e.target.value.slice(0, 2000)),
                rows: 3,
                style: { ...BOX, minHeight: 84, padding: '12px 14px', resize: 'vertical' },
              }),
              'The manager reads it before answering',
            ),
          ),
          h(
            'div',
            { style: { maxWidth: 260 } },
            label('Needed by', h('input', { type: 'date', 'aria-label': 'Needed by', value: needed, onChange: (e) => setNeeded(e.target.value), style: BOX }), 'If there is a date'),
          ),
        ),
        err ? bad(err) : null,
        row(
          12,
          btn(busy ? 'Sending…' : 'Send to a manager', go, { look: 'primary', off: busy || off || why.trim().length < 10 }),
          btn('Cancel', () => (location.hash = 'Demands')),
        ),
      ),
      h(Next, { kind, time }),
    ),
  );
}

export function OpsAskView({ call, toast, sent }) {
  const kind = location.hash.slice(1).split('/')[1] || '';
  const [d, setD] = useState(null),
    [off, setOff] = useState(''),
    [busy, setBusy] = useState(false),
    [err, setErr] = useState('');
  useEffect(() => {
    if (!KIND[kind]) location.hash = 'Demands';
    else
      call('GET', '/api/ops-ask/' + kind)
        .then(setD)
        .catch((e) => setOff(e.message));
  }, [kind, call]);
  const send = async (body) => {
    setBusy(true);
    setErr('');
    try {
      const x = await call('POST', '/api/ops-ask/' + kind, body);
      toast(x.num + ' sent: a manager approves first');
      sent(x);
    } catch (e) {
      setErr(e.message);
      setBusy(false);
    }
  };
  const wrap = (...kids) => h('div', { style: { display: 'flex', flexDirection: 'column', gap: 22 } }, ...kids);
  if (off) return wrap(crumbs(kind), head(KIND[kind][0], off), h(Checks, { rows: [['info', 'The admins turn it on in Administration, IT operations, Settings.']] }));
  if (!d) return wrap(wait());
  return wrap(h({ policy: Policy, container: Container, copies: Copies }[kind], { call, d, send, busy, err }));
}
