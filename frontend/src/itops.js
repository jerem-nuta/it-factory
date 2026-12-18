// 2.5a: Administration, IT operations: the workflows that change Prism Central, as the fifteen screens of the sample of 18 December.
// Addresses: #Operations, #Operations/names, /boxes, /subnet, /container, /policy, /protect, /enforce, /out, /delete, /approve,
// /settings, /change/<id>. A form asks the server what it would write (POST /api/itops/look) each time it is complete and still for a
// moment; nothing is written before its last button (POST /api/itops/changes). The server decides everything again at that moment.
import React from 'react';
import { ADMIN as C, GIB, TIB, icon, n_of, size, when, words, kit } from './kit.js';

const h = React.createElement;
const { useState, useEffect, useRef, useCallback } = React;
const { BOX, Checks, Steps, bad, box, btn, card, chip, cols2, h2, head, label, mono, muted, numH2, pick, radio, row, sub, table, tabs, text, tick, two, twoWay, wait } = kit(C);
const crumbs = (last) =>
  h(
    'nav',
    { 'aria-label': 'Where you are', style: { display: 'flex', flexWrap: 'wrap', gap: 8, fontSize: 15 } },
    h('a', { href: '#Operations', style: { color: C.link, fontWeight: 500 } }, 'IT operations'),
    h('span', { 'aria-hidden': true, style: { color: C.muted } }, '›'),
    h('b', { 'aria-current': 'page', style: { fontWeight: 600 } }, last),
  );
const open = (k) => {
  location.hash = 'Operations' + (k ? '/' + k : '');
};
const chg = (id) => '#Operations/change/' + id;

// What an operation would write, asked each time the form is complete and still for a moment. body: null while something is missing.
function useLook(call, op, body) {
  const [s, set] = useState({ p: null, err: '', busy: false });
  const n = useRef(0),
    key = body ? JSON.stringify(body) : '';
  const ask = useCallback(
    async (b) => {
      const me = ++n.current;
      set((x) => ({ ...x, busy: true, err: '' }));
      try {
        const p = await call('POST', '/api/itops/look', { op, ...b });
        if (me === n.current) set({ p, err: '', busy: false });
      } catch (e) {
        if (me === n.current) set((x) => ({ p: e.data && e.data.more ? x.p : null, err: e.message, busy: false }));
      }
    },
    [call, op],
  );
  useEffect(() => {
    if (!key) {
      n.current++;
      set({ p: null, err: '', busy: false });
      return undefined;
    }
    const t = setTimeout(() => ask(JSON.parse(key)), 700);
    return () => clearTimeout(t);
  }, [key, ask]);
  return { ...s, again: () => key && ask(JSON.parse(key)) };
}

// The end of every form: the steps, what was checked, then the last button; or why, for another admin; or the name to type, for a delete.
function Finish({ call, toast, done, op, body, look, word, missing, red, side, demand, back }) {
  const leave = back || (() => open('')),
    them = look.p && look.p.info && look.p.info.many ? 'them' : 'it';
  const [why, setWhy] = useState(''),
    [typed, setTyped] = useState(''),
    [busy, setBusy] = useState(false),
    [err, setErr] = useState('');
  const p = look.p;
  const send = async () => {
    setBusy(true);
    setErr('');
    try {
      const d = await call('POST', '/api/itops/changes', { op, ...body, why, typed, demand: demand || '' });
      done(d);
      toast(p && p.gate ? 'Asked: another admin approves it' : 'It runs: you can leave this page');
      open('change/' + d.change);
    } catch (e) {
      setErr(e.message);
      setBusy(false);
      if (e.status === 409) look.again();
    }
  };
  if (!body) return missing ? card('Next', 'soft', muted(missing)) : null;
  if (!p) return h(React.Fragment, null, look.busy ? card('Checked', 'soft', wait('Asking the clusters what they have now…')) : null, look.err ? bad(look.err) : null);
  const stop = p.errors.length > 0,
    who = p.others.length ? p.others[0] + (p.others.length > 1 ? ' or ' + n_of(p.others.length - 1, 'other') : '') : '';
  const left = p.steps.length
    ? card('What IT Factory will write', '', h2('What IT Factory will write'), h(Steps, { rows: p.steps }))
    : stop
      ? null
      : card('Nothing to write', 'soft', muted('Nothing to write: it is there already.'));
  const right = h(
    React.Fragment,
    null,
    side || null,
    card('Checked', '', row(12, h2('Checked at ' + when(p.at)), look.busy ? muted('Checking again…', 14) : btn('Check again', look.again, { small: true })), h(Checks, { rows: p.checks })),
  );
  const reason = label(
    'Why',
    h('textarea', { 'aria-label': 'Why', value: why, onChange: (e) => setWhy(e.target.value), rows: 3, style: { ...BOX, minHeight: 84, padding: '12px 14px', resize: 'vertical' } }),
    p.gate ? 'The admin who approves reads it.' : 'Kept in the change and in Activity.',
  );
  const off = busy || stop || !p.steps.length || look.busy || (p.gate && (why.trim().length < 5 || !p.others.length)) || (p.typed && typed.trim() !== p.typed);
  return h(
    React.Fragment,
    null,
    left ? cols2(3, 2, left, right) : right,
    look.err ? bad(look.err) : null,
    err ? bad(err) : null,
    p.steps.length && !stop
      ? card(
          'Last step',
          p.typed || red ? 'red' : '',
          p.gate || p.typed || red ? h('div', null, reason) : null,
          p.typed
            ? h(
                'div',
                { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 10 } },
                h('div', { style: { flex: '0 1 280px' } }, label('Type ' + p.typed + ' to delete ' + them, text(typed, setTyped))),
                btn('Delete ' + them + ' now', send, { look: 'stop', off }),
                btn('Cancel', leave),
              )
            : row(
                12,
                btn(p.gate ? 'Ask another admin' : word, send, { look: 'primary', off, ic: p.gate ? 'two' : undefined }),
                btn('Cancel', leave),
                p.gate
                  ? h(
                      'span',
                      { style: { flex: '1 1 300px', color: p.others.length ? C.muted : C.redInk, fontSize: 15 } },
                      p.others.length ? 'In ' + words(p.gateIn) + ', another admin approves: ' + who + '. You cannot.' : 'No other admin has signed in yet: nobody can approve it.',
                    )
                  : chip('Runs at once'),
              ),
          p.typed ? muted('IT Factory looks once more just before: what something uses meanwhile is not deleted.', 14) : null,
        )
      : null,
  );
}

// ---------- 1. IT operations
const FLOWS = [
  ['names', 'names', 'Same name on every cluster', 'The same VLAN or container has another name on each cluster: give it one.', ''],
  ['subnet', 'net', 'New subnet', 'A VLAN on the AHV and VMware clusters you tick, or a way out for VPCs.', ''],
  ['container', 'disk', 'New storage container', 'The same name and settings on several clusters.', ''],
  ['policy', 'shield', 'New security policy', 'A category, the VMs you pick and the rules.', 'Runs at once, in Monitor'],
  ['protect', 'copies', 'New protection policy', 'Copies on another site, and the recovery plan.', 'plan'],
  ['enforce', 'enforce', 'Monitor to Enforce', 'What a security policy would cut, before it does.', 'gate'],
  ['out', 'out', 'Take VMs out', 'They leave a security policy, a protection policy or a recovery plan.', 'gate'],
  ['delete', 'bin', 'Delete', 'A subnet, a container, a policy, a plan or a category.', 'gate'],
  ['clean', 'broom', 'Clean up', 'What nothing uses any more, on every Prism Central: tick it, and delete it.', 'gate'],
];
const stateChip = (x) =>
  x.st === 'done'
    ? chip('Written', 'ok')
    : x.st === 'running'
      ? chip('Running, step ' + x.step, 'grey')
      : x.st === 'stopped'
        ? chip('Stopped at step ' + x.step, 'bad')
        : x.st === 'refused'
          ? chip('Refused', 'bad')
          : x.st === 'cancelled'
            ? chip('Taken back', 'grey')
            : x.canAnswer
              ? chip('Waiting for you', 'warn')
              : chip('Waiting' + (x.step > 1 ? ' at step ' + x.step : ''), 'warn');

function Home({ d, names, idle }) {
  const [f, setF] = useState('all');
  const on = d.envs.filter((e) => d.approve[e]),
    off = d.envs.filter((e) => !d.approve[e]),
    wh = 'Approval in ' + words(on);
  const tag = (k) =>
    k === 'gate'
      ? on.length
        ? two(wh)
        : chip('Runs at once')
      : k === 'plan'
        ? on.length
          ? row(8, chip('Policy: at once'), two('Plan: approval in ' + words(on)))
          : chip('Runs at once')
        : chip(k || 'Runs at once');
  const is = { all: () => true, running: (x) => x.st === 'running', wait: (x) => x.waits, stopped: (x) => x.st === 'stopped', mine: (x) => x.mine };
  const count = (k) => d.changes.filter(is[k]).length;
  const rows = d.changes.filter(is[f]);
  return h(
    React.Fragment,
    null,
    d.accUsed
      ? null
      : card(
          'The account that writes',
          'amber',
          row(
            16,
            h(
              'p',
              { style: { margin: 0, flex: '1 1 420px' } },
              h('b', null, 'Choose the account that writes first.'),
              ' A vault account that may change Prism Central, and that opens without approval.',
            ),
            btn('Open Settings', () => open('settings'), { look: 'primary' }),
          ),
        ),
    h('p', { style: { margin: 0 } }, 'Start opens the operation: you fill it in, and IT Factory shows each step it will write. ', h('b', null, 'Nothing is written before its last button.')),
    h(
      'div',
      { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(250px, 100%), 1fr))', gap: 14 } },
      FLOWS.map(([k, ic, t, txt, g]) =>
        h(
          'section',
          { key: k, 'aria-label': t, style: { display: 'flex', flexDirection: 'column', gap: 8, padding: 18, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff' } },
          row(
            12,
            h(
              'span',
              { style: { width: 42, height: 42, flex: 'none', borderRadius: 12, background: C.soft, display: 'inline-flex', alignItems: 'center', justifyContent: 'center' } },
              icon(ic, 22, C.ink),
            ),
            h('b', { style: { fontSize: 18, fontWeight: 650, lineHeight: 1.25, flex: '1 1 120px' } }, t),
          ),
          h('span', { style: { fontSize: 15, color: C.muted } }, txt),
          h(
            'span',
            { style: { marginTop: 'auto', paddingTop: 4 } },
            k === 'names' && names ? chip(names === 1 ? '1 name differs' : names + ' names differ', 'warn') : k === 'clean' && idle ? chip(idle + ' not used', 'warn') : tag(g),
          ),
          h(
            'span',
            { style: { display: 'flex', paddingTop: 6 } },
            btn('Start', () => open(k), { small: true, aria: 'Start: ' + t, off: !d.accUsed }),
          ),
        ),
      ),
    ),
    card(
      'Approval',
      'blue',
      row(
        16,
        icon('two', 28, C.blue, 2),
        h(
          'p',
          { style: { margin: 0, flex: '1 1 480px', color: C.blue } },
          on.length
            ? [
                h('b', { key: 1 }, 'In ' + words(on) + ', another admin approves'),
                ' a delete, a security policy moved to Enforce, VMs taken out of a policy or a plan, and a new recovery plan.' +
                  (off.length ? ' Elsewhere they run at once.' : '') +
                  ' Creating and renaming always run at once, after their check. ',
              ]
            : [h('b', { key: 1 }, 'No environment needs an approval.'), ' Everything runs at once, after its check. '],
          h('a', { href: '#Operations/settings', style: { color: C.blue, fontWeight: 600 } }, 'Change it in Settings'),
        ),
      ),
    ),
    row(
      18,
      h2('Changes'),
      twoWay(
        'Which changes',
        [
          ['all', 'All'],
          ['running', 'Running (' + count('running') + ')'],
          ['wait', 'Waiting (' + count('wait') + ')'],
          ['stopped', 'Stopped (' + count('stopped') + ')'],
          ['mine', 'Mine'],
        ],
        f,
        setF,
      ),
    ),
    rows.length
      ? table(
          'Changes',
          [
            ['Change', 33],
            ['Where', 19],
            ['Asked by', 13],
            ['Approved by', 13],
            ['State', 14],
            ['When', 8],
          ],
          rows.map((x) => ({
            key: x.id,
            cells: [
              h(React.Fragment, null, h('a', { href: chg(x.id), style: { color: C.link, fontWeight: 600 } }, x.title), sub(x.num)),
              h(React.Fragment, null, x.place, sub(x.envs.join(', '))),
              x.whoName,
              x.byName ? x.byName : h('span', { style: { color: C.muted } }, x.gate ? (x.canAnswer ? h('b', { style: { color: C.ink } }, 'you') : x.waits ? 'another admin' : 'nobody') : 'not needed'),
              stateChip(x),
              when(x.at),
            ],
          })),
          860,
        )
      : muted(f === 'all' ? 'No change yet.' : 'None.'),
  );
}

// ---------- 2 and 3. Same name on every cluster (2.5d; it was Reconcile names. Jerem, 18 December 19:50: "I don't understand this : Reconcile names")
function Names({ call, toast, done, boxes }) {
  const [d, setD] = useState(null),
    [err, setErr] = useState(''),
    [all, setAll] = useState('diff'),
    [q, setQ] = useState(''),
    [on, setOn] = useState({}),
    [keep, setKeep] = useState({}),
    [other, setOther] = useState({}),
    [busy, setBusy] = useState(false);
  const here = useRef(true);
  // what the last readings say; while a Prism Central is being read, again every 2 seconds, until it is done
  const read = useCallback(
    async (fresh) => {
      for (let n = 0; n < 900; n += 1) {
        const x = await call('GET', '/api/itops/names');
        if (!here.current) return;
        if (!x.reading || (n === 0 && !fresh)) {
          setD(x);
          setKeep((k) => ({ ...Object.fromEntries(x.subnets.map((r) => [r.key, r.keep])), ...(fresh ? {} : k) }));
          if (fresh) setOn({});
        }
        if (!x.reading) return;
        setBusy(true);
        await new Promise((ok) => setTimeout(ok, 2000));
      }
    },
    [call],
  );
  useEffect(() => {
    here.current = true;
    read(false)
      .catch((e) => setErr(e.message))
      .finally(() => here.current && setBusy(false));
    return () => {
      here.current = false;
    };
  }, [read]);
  const again = async () => {
    setBusy(true);
    try {
      await call('POST', '/api/itops/read', {});
      toast('Reading your Prism Centrals: Running tasks shows how far it is');
      await read(true);
    } catch (e) {
      toast(e.message);
    }
    if (here.current) setBusy(false);
  };
  const nameOf = (r) => (keep[r.key] === '\u0000' ? (other[r.key] || '').trim() : keep[r.key]);
  const picks = !d
    ? []
    : d.subnets
        .filter((r) => on[r.key] && nameOf(r))
        .flatMap((r) => Object.values(r.cells).flatMap((xs) => xs.filter((x) => x.name !== nameOf(r)).map((x) => ({ pc: x.pc, id: x.id, new: nameOf(r) }))));
  const body = picks.length ? { pick: picks } : null;
  const look = useLook(call, 'names', boxes ? null : body);
  if (err) return bad(err);
  if (!d) return wait();
  const top = h(
    React.Fragment,
    null,
    crumbs('Same name on every cluster'),
    head(
      'Same name on every cluster',
      'The same network, or the same storage container, can have another name on each cluster. Here you give it one name on all of them.',
      h(
        'div',
        { style: { display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 6 } },
        btn(busy ? 'Reading\u2026' : 'Read now', again, { off: busy }),
        muted(d.read.map((r) => r.pc + (r.at ? ' read ' + when(r.at) : ' never read')).join(', '), 14),
      ),
    ),
    card(
      'Why',
      'soft',
      h(
        'p',
        { style: { margin: 0 } },
        h('b', null, 'Example: '),
        'VLAN 141 is ',
        mono('prod-web'),
        ' on one cluster, ',
        mono('VLAN141'),
        ' on the second and ',
        mono('Prod_Web'),
        ' on the third. It is one network.',
      ),
      muted(
        'A recovery plan finds a network by its name, and the copy of a disk goes to the container of the same name. With another name there, a VM can start without its network. Only the name changes: the VMs keep running.',
      ),
      // 2.5d (Jerem, 18 December 19:51): "for some environments, renaming is not possible or possible but not supported (example nkp use subnet names and not UUID)"
      muted('NKP and NDB find a network by its name too: where they use one, its name stays, and the other clusters can take it. A line can also be left as it is.'),
    ),
    tabs(
      'What to name',
      [
        ['subnets', 'Subnets (' + d.nSubnets + ')', '#Operations/names'],
        ['boxes', 'Storage containers (' + d.nContainers + ')', '#Operations/boxes'],
      ],
      boxes ? 'boxes' : 'subnets',
    ),
  );
  if (!d.clusters.length) return h(React.Fragment, null, top, muted('No AHV cluster was read from a Prism Central yet: Administration, Components, Versions from Prism.'));
  const setLock = async (key, why, yes) => {
    try {
      const x = await call('PUT', '/api/itops/names/lock', { key, why, on: yes });
      setD((o) => ({ ...x, reading: o.reading }));
      setOn((o) => ({ ...o, [key]: false }));
      toast(yes ? 'Left as it is: it is not in the list any more' : 'Its rename is allowed again');
    } catch (e) {
      toast(e.message);
    }
  };
  if (boxes) return h(React.Fragment, null, top, h(Boxes, { call, toast, done, d, setLock }));
  const w = q.trim().toLowerCase();
  const kept = d.subnets.filter((r) => r.many && !r.differs);
  const rows = d.subnets.filter(
    (r) =>
      (all === 'all' || (all === 'kept' ? r.many && !r.differs : r.differs)) &&
      (!w || [r.vlan, r.cidr, ...r.names, ...d.clusters.filter((c) => r.cells[c.id]).map((c) => c.name)].join(' ').toLowerCase().includes(w)),
  );
  const cell = (r, c) => {
    const xs = r.cells[c.id];
    if (!xs) return h('span', { style: { color: C.muted }, 'aria-label': 'not there' }, '–');
    const by = (x) => (x.by.length ? sub(words(x.by) + ': its name stays') : null); // 2.5d: NKP finds it by its name
    return xs.map((x) =>
      x.name === nameOf(r) || r.lock || r.stuck
        ? h('span', { key: x.id }, h('span', { style: { display: 'flex', alignItems: 'center', gap: 6 } }, r.lock || r.stuck ? null : icon('check', 17, '#0b7a4b', 2.4), x.name), by(x))
        : h(
            'span',
            { key: x.id },
            h('span', { style: { display: 'inline-block', padding: '1px 9px', borderRadius: 8, background: C.amberBg, color: C.amber, fontWeight: 600 } }, x.name),
            on[r.key] && nameOf(r) ? sub('becomes ' + nameOf(r)) : null,
            by(x),
          ),
    );
  };
  return h(
    React.Fragment,
    null,
    top,
    row(
      12,
      h(
        'div',
        { style: { flex: '1 1 320px' } },
        h('input', {
          type: 'search',
          value: q,
          onChange: (e) => setQ(e.target.value),
          'aria-label': 'Find a VLAN or a name',
          placeholder: 'VLAN, range, name or cluster',
          style: { ...BOX, background: C.soft, borderColor: 'transparent' },
        }),
      ),
      twoWay(
        'What to show',
        [
          ['diff', 'Only what differs (' + d.nSubnets + ')'],
          ['kept', 'Left as they are (' + kept.length + ')'],
          ['all', 'Every VLAN (' + d.subnets.length + ')'],
        ],
        all,
        setAll,
      ),
    ),
    rows.length
      ? table(
          'VLANs and their name on each cluster',
          [['', 4], ['VLAN', 14], ['Name to keep', 20], ...d.clusters.map((c) => [h(React.Fragment, null, c.name, sub(c.env + (c.place ? ' · ' + c.place.split(' · ').pop() : ''))), 0])],
          rows.map((r) => ({
            key: r.key,
            name: 1,
            cells: [
              box(on[r.key] && !r.lock && !r.stuck, (v) => setOn({ ...on, [r.key]: v }), 'Rename VLAN ' + r.vlan, !!r.lock || !!r.stuck || !r.many),
              h(React.Fragment, null, mono(r.vlan), sub(r.cidr || 'no range')),
              h(
                'div',
                { style: { display: 'flex', flexDirection: 'column', gap: 6, alignItems: 'flex-start' } },
                r.lock
                  ? h(Left, { lock: r.lock, allow: () => setLock(r.key, '', false) })
                  : r.stuck
                    ? muted(r.stuck, 14)
                    : r.only
                      ? h('span', null, h('b', null, r.only), sub('the only name possible: a tool finds it by this name'))
                      : r.many
                        ? pick(
                            keep[r.key],
                            (v) => {
                              setKeep({ ...keep, [r.key]: v });
                              setOn({ ...on, [r.key]: true });
                            },
                            [...r.names.map((n) => [n, n + (n === r.inNetwork ? ' (in Network)' : '')]), ['\u0000', 'Another name…']],
                            { aria: 'Name to keep for VLAN ' + r.vlan, small: true, bold: true },
                          )
                        : h('b', null, r.names[0]),
                keep[r.key] === '\u0000' && !r.lock && !r.stuck && !r.only
                  ? text(other[r.key] || '', (v) => setOther({ ...other, [r.key]: v }), { aria: 'Another name for VLAN ' + r.vlan, small: true })
                  : null,
                r.many && !r.lock && !r.stuck ? h(Leave, { what: 'VLAN ' + r.vlan, save: (why) => setLock(r.key, why, true) }) : null,
              ),
              ...d.clusters.map((c) => cell(r, c)),
            ],
          })),
          420 + 150 * d.clusters.length,
        )
      : muted(
          all === 'diff' && !w
            ? kept.length
              ? 'No other VLAN has several names.'
              : 'Every VLAN has one name on all its clusters.'
            : all === 'kept' && !w
              ? 'No line is left as it is.'
              : 'Nothing found.',
        ),
    muted('A port group of an ESXi cluster lives in vCenter: rename it there.'),
    h(Finish, { call, toast, done, op: 'names', body, look, word: 'Rename ' + n_of(picks.length, 'subnet'), missing: d.nSubnets ? 'Tick the VLANs to rename.' : '' }),
    body ? muted('The old names are kept for 30 days: one click puts them back.') : null,
  );
}

// 2.5d (Jerem, 18 December 19:51: "for some environments, renaming is not possible or possible but not supported (example nkp use subnet names
// and not UUID)"): a line whose names stay as they are, with the reason
function Left({ lock, allow }) {
  return h(React.Fragment, null, h('span', null, h('b', null, 'Do not rename'), lock.why ? sub(lock.why) : null, sub(lock.by + ', ' + when(lock.at))), btn('Allow it again', allow, { small: true }));
}
function Leave({ what, save }) {
  const [open_, setOpen] = useState(false),
    [why, setWhy] = useState('');
  if (!open_)
    return h(
      'button',
      {
        type: 'button',
        onClick: () => setOpen(true),
        'aria-label': 'Leave the names of ' + what + ' as they are',
        style: { border: 0, background: 'transparent', padding: 0, font: 'inherit', fontSize: 14, color: C.link, textDecoration: 'underline', cursor: 'pointer' },
      },
      'Leave as they are',
    );
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 6 } },
    text(why, setWhy, { aria: 'Why the names of ' + what + ' stay', small: true, ph: 'Why: Terraform, a script…' }),
    row(
      8,
      btn('Do not rename', () => save(why), { small: true }),
      btn('Cancel', () => setOpen(false), { small: true }),
    ),
  );
}

function Boxes({ call, toast, done, d, setLock }) {
  const guess = () => {
    const miss = d.containers.flatMap((b) => b.missing.map((m) => [m.cl, b.name]))[0];
    if (!miss) return ['', ''];
    const here = d.containers.filter((b) => b.cells[miss[0]] && Object.keys(b.cells).length === 1).sort((a, b) => b.cells[miss[0]].vms - a.cells[miss[0]].vms)[0];
    return [here ? miss[0] + '|' + here.cells[miss[0]].id : '', miss[1]];
  };
  const [from, setFrom] = useState(() => guess()[0]),
    [to, setTo] = useState(() => guess()[1]),
    [what, setWhat] = useState('all'),
    [leave, setLeave] = useState(false),
    [del, setDel] = useState(true);
  const [cl, id] = from.split('|');
  const body = from && to.trim() ? { cl, id, new: to.trim(), only: what === 'only', leave, del } : null;
  const look = useLook(call, 'ctrmove', body);
  const opts = d.clusters.flatMap((c) =>
    d.containers.filter((b) => b.cells[c.id] && b.cells[c.id].id).map((b) => [c.id + '|' + b.cells[c.id].id, b.name + ' on ' + c.name + ' (' + n_of(b.cells[c.id].vms, 'VM') + ')']),
  );
  const vms = (look.p && look.p.info && look.p.info.vms) || [];
  return h(
    React.Fragment,
    null,
    card(
      'Why a new container',
      'soft',
      row(
        16,
        icon('info', 26, C.ink, 1.9),
        h(
          'p',
          { style: { margin: 0, flex: '1 1 480px' } },
          h('b', null, 'Prism Central cannot rename a container on an AHV cluster.'),
          ' So IT Factory makes one with the right name, moves the disks of the VMs into it, then deletes the old one. The names matter for the copies: replication needs a container of the same name on both clusters.',
        ),
      ),
    ),
    table(
      'Storage containers and the clusters they are on',
      [['Container', 28], ...d.clusters.map((c) => [h(React.Fragment, null, c.name, sub(c.env)), 0])],
      d.containers.map((b) => ({
        key: b.name,
        cells: [
          h(
            'div',
            { style: { display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'flex-start', fontWeight: 400 } },
            h('b', null, b.name),
            b.lock ? h(Left, { lock: b.lock, allow: () => setLock('ctr|' + b.name, '', false) }) : h(Leave, { what: 'the container ' + b.name, save: (why) => setLock('ctr|' + b.name, why, true) }),
          ),
          ...d.clusters.map((c) => {
            const x = b.cells[c.id],
              m = b.missing.find((y) => y.cl === c.id);
            if (x) return h(React.Fragment, null, n_of(x.vms, 'VM'), sub(x.bytes ? size(x.bytes) : 'empty of VM disks'), x.by.length ? sub(words(x.by) + ': it stays') : null);
            return m
              ? h(React.Fragment, null, chip('Missing', 'warn'), sub(m.policy + ' copies ' + n_of(m.vms, 'VM') + ' there'))
              : h('span', { style: { color: C.muted }, 'aria-label': 'not there' }, '–');
          }),
        ],
      })),
      320 + 150 * d.clusters.length,
    ),
    card(
      'What to replace',
      '',
      h2('What to replace'),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } },
        label('This container', pick(from, setFrom, [['', 'Choose a container'], ...opts]), '', 340),
        label('Becomes', text(to, setTo), 'The name it has on the other cluster', 240),
      ),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 12 } },
        radio('ctr', 'Create it, and move the disks', 'One VM at a time, while they run.', what === 'all', () => setWhat('all')),
        radio('ctr', 'Only create it', 'This alone is enough for a protection policy to find its container.', what === 'only', () => setWhat('only')),
      ),
      what === 'all'
        ? tick('Leave the protected VMs where they are', leave, setLeave, 'Nutanix does not move the disks of a protected VM: otherwise each leaves its policy for the time of its move.')
        : null,
      what === 'all' ? tick('Delete the old container once it is empty', del, setDel) : null,
    ),
    h(Finish, {
      call,
      toast,
      done,
      op: 'ctrmove',
      body,
      look,
      word: what === 'only' ? 'Create it' : 'Start',
      missing: 'Choose the container to replace, and its new name.',
      side: vms.length
        ? card(
            'Its VMs',
            '',
            h2(n_of(vms.length, 'VM') + ' in it'),
            table(
              'The VMs of the container',
              [
                ['VM', 40],
                ['Disks', 28],
                ['Protected by', 32],
              ],
              vms.slice(0, 8).map((v) => ({ cells: [v[0], v[1] + ' GiB', v[2] || h('span', { style: { color: C.muted } }, '–')] })),
              300,
            ),
            vms.length > 8 ? muted('And ' + (vms.length - 8) + ' others.') : null,
          )
        : null,
    }),
  );
}

// ---------- the lists the forms offer, read once
function useLists(call) {
  const [d, setD] = useState({ d: null, err: '' });
  useEffect(() => {
    call('GET', '/api/itops/lists')
      .then((x) => setD({ d: x, err: '' }))
      .catch((e) => setD({ d: null, err: e.message }));
  }, [call]);
  return d;
}
const place = (c) => [c.kind.replace(' cluster', ''), c.place ? c.place.split(' · ').pop() : '', c.pcName].filter(Boolean).join(' · ');

// ---------- 4. New subnet
// Written again in 2.5d after Jerem's test of 18 December (20:40 to 20:45): the limit of the VLAN, the virtual switches listed as soon as the
// page opens, one switch on every cluster in one click ("I need to add them in vs1"), the switches of vCenter (standard vSwitch and dvSwitch),
// no range without IPAM, and the options for VPCs, as the window Create Subnet of Prism Central.
const num = (ip) => ip.split('.').reduce((a, b) => a * 256 + Number(b), 0);
const ipOf = (n) => [24, 16, 8, 0].map((k) => Math.floor(n / 2 ** k) % 256).join('.');
const isIp = (t) => /^(\d{1,3}\.){3}\d{1,3}$/.test(t) && t.split('.').every((x) => Number(x) < 256);
const rangeOf = (t) => {
  const m = /^((?:\d{1,3}\.){3}\d{1,3})\/(\d{1,2})$/.exec((t || '').trim());
  if (!m || !isIp(m[1]) || Number(m[2]) < 16 || Number(m[2]) > 30) return null;
  const n = 2 ** (32 - Number(m[2])),
    lo = Math.floor(num(m[1]) / n) * n;
  return { lo, hi: lo + n - 1, n, text: ipOf(lo) + '/' + m[2] };
};
const red = (t) => h('span', { role: 'alert', style: { color: C.redInk, fontWeight: 600 } }, t);
const swName = (x) =>
  x.kind === 'ahv'
    ? x.name + (x.default ? ' (default)' : '')
    : x.name + (x.kind === 'standard' ? ', standard vSwitch' : ', dvSwitch') + (x.on < x.of ? ', on ' + x.on + ' of ' + n_of(x.of, 'host') : x.out ? '' : ', no network card');

function NewSubnet({ call, toast, done, demand }) {
  const { d, err } = useLists(call);
  const [sw, setSw] = useState(null), // the virtual switches of every cluster, asked as soon as the page opens
    [swErr, setSwErr] = useState('');
  const [f, setF] = useState({ name: '', vlan: '', long: false, cidr: '', gw: '', ns: '', who: 'admins', ipam: true, stretched: true, ext: false, nat: true, adv: '' }),
    [on, setOn] = useState({}),
    [pool, setPool] = useState({}),
    [vs, setVs] = useState({});
  useEffect(() => {
    call('GET', '/api/itops/switches')
      .then(setSw)
      .catch((e) => setSwErr(e.message));
  }, [call]);
  const put = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const ipam = f.ipam || f.ext,
    r = rangeOf(f.cidr),
    vlan = f.vlan === '' ? -1 : Number(f.vlan),
    gwIn = isIp(f.gw.trim()) && r && num(f.gw.trim()) > r.lo && num(f.gw.trim()) < r.hi;
  const of = (c) => (sw && sw.clusters[c.id]) || { switches: [], err: '' };
  const rows = [
    ...(d ? d.clusters.filter((c) => c.ahv) : []).map((c) => ({ id: c.id, name: c.name, env: c.env, ahv: true, at: place(c) })),
    ...((sw && sw.vmware) || []).map((c) => ({
      id: c.id,
      name: c.name,
      env: c.env,
      ahv: false,
      vc: c.vc,
      at: [c.kind === 'VMware cluster' ? 'VMware' : 'ESXi on Nutanix', c.vcName && 'vCenter ' + c.vcName, c.hosts ? n_of(c.hosts, 'host') : ''].filter(Boolean).join(' · '),
    })),
  ];
  const can = (c) => c.ahv || (!f.ext && !!c.vc && of(c).switches.length > 0);
  const choice = (c) => vs[c.id] || (of(c).switches.find((x) => x.default) || of(c).switches[0] || { id: '' }).id;
  const picked = rows.filter((c) => on[c.id] && can(c)),
    ahv = picked.filter((c) => c.ahv);
  // each switch name, with the clusters that have it: one click ticks them all
  const all = new Map();
  rows.forEach((c) => can(c) && of(c).switches.forEach((x) => (c.ahv || x.on === x.of) && all.set(x.name, [...(all.get(x.name) || []), [c, x]])));
  const many = [...all].filter(([, list]) => list.length > 1); // one that a single cluster has is chosen on its own row
  const isAll = (list) => list.every(([c, x]) => on[c.id] && choice(c) === x.id);
  const takeAll = (list) => {
    const off = isAll(list);
    setOn({ ...on, ...Object.fromEntries(list.map(([c]) => [c.id, !off])) });
    if (!off) setVs({ ...vs, ...Object.fromEntries(list.map(([c, x]) => [c.id, x.id])) });
  };
  // the pools proposed: the range from its tenth address, shared between the AHV clusters ticked
  const proposed = (c) => {
    if (!r || r.n < 8) return ['', ''];
    const shared = f.stretched || f.ext,
      from = r.lo + (r.n >= 32 ? 10 : 2),
      last = r.hi - 1,
      each = Math.max(1, Math.floor((last - from + 1) / Math.max(1, shared ? ahv.length : 1))),
      i = shared
        ? Math.max(
            0,
            ahv.findIndex((x) => x.id === c.id),
          )
        : 0;
    return [ipOf(from + i * each), ipOf(Math.min(last, from + (i + 1) * each - 1))];
  };
  const poolOf = (c) => pool[c.id] || proposed(c);
  const ns = d && d.dns.find((x) => x.name === f.ns);
  const missing = [
    f.name.trim() ? '' : 'the name',
    vlan >= 0 && vlan <= 4094 ? '' : vlan > 4094 ? 'a VLAN of 4094 at most' : 'the VLAN',
    r || (!ipam && !f.cidr.trim()) ? '' : 'the range',
    gwIn || (!ipam && !f.gw.trim()) ? '' : 'the gateway',
    picked.length ? '' : 'at least one cluster',
  ].filter(Boolean);
  const body = missing.length
    ? null
    : {
        name: f.name.trim(),
        vlan: String(vlan),
        cidr: r ? r.text : '',
        gw: f.gw.trim(),
        ipam,
        ext: f.ext,
        nat: f.nat,
        adv: f.adv,
        stretched: f.stretched || f.ext,
        who: f.who,
        dns: ns && ipam && !f.ext ? ns.servers : [],
        domain: ns && ipam && !f.ext ? ns.name : '',
        clusters: picked.map((c) => ({ cl: c.id, vs: choice(c), ...(c.ahv && ipam ? { from: poolOf(c)[0].trim(), to: poolOf(c)[1].trim() } : {}) })),
      };
  const look = useLook(call, 'subnet', body);
  const usual = (x) => rangeOf(x) && ipOf(rangeOf(x).lo + 1); // the first address: the gateway proposed
  const wrap = (...kids) => h('div', { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } }, ...kids);
  return h(
    React.Fragment,
    null,
    crumbs('New subnet'),
    head('New subnet', 'A VLAN network, created on each cluster you tick: in its Prism Central, or as a port group in its vCenter.'),
    err ? bad(err) : null,
    card(
      'The subnet',
      '',
      h2('The subnet'),
      wrap(
        label('Name', text(f.name, put('name')), '', 300),
        label(
          'VLAN',
          text(f.vlan, (v) => setF((x) => (/^\d{0,4}$/.test(v.trim()) ? { ...x, vlan: v.trim(), long: false } : { ...x, long: true })), { mono: true }),
          vlan > 4094 || f.long ? red(f.long ? 'Digits only, from 1 to 4094' : '4094 at most') : vlan === 0 ? 'No tag: the native VLAN' : '1 to 4094',
          180,
        ),
        h('span', { style: { flex: '3 1 200px' } }),
      ),
      f.ext
        ? muted('For VPCs, the cluster gives the addresses (IPAM): a range, a gateway, and a pool on each cluster.')
        : wrap(
            radio('ip', 'The cluster gives the addresses (IPAM)', 'It needs a range and a gateway, with a pool on each cluster or none.', ipam, () => put('ipam')(true)),
            radio('ip', 'No IPAM', 'A name and a VLAN are enough. The addresses are set in each VM, or come from your DHCP server.', !ipam, () => put('ipam')(false)),
          ),
      wrap(
        label(
          ipam ? 'Range' : 'Range, if you want',
          text(f.cidr, (v) => setF((x) => ({ ...x, cidr: v, gw: ipam && usual(v) && (!x.gw || x.gw === usual(x.cidr)) ? usual(v) : x.gw })), { mono: true, ph: 'Example: 10.68.45.0/25' }),
          r
            ? (f.cidr.trim() === r.text ? '' : 'This is ' + r.text + ': ') + ipOf(r.lo + 1) + ' to ' + ipOf(r.hi - 1)
            : f.cidr.trim()
              ? red('An address and its size, from /16 to /30')
              : ipam
                ? 'An address and its size, from /16 to /30'
                : 'Network then follows its addresses',
          260,
        ),
        label(ipam ? 'Gateway' : 'Gateway, if you want', text(f.gw, put('gw'), { mono: true }), f.gw.trim() && !gwIn ? red(r ? 'An address inside the range' : 'It needs the range') : '', 200),
        ipam && !f.ext
          ? label('DNS', pick(f.ns, put('ns'), [['', 'No DNS servers'], ...((d && d.dns) || []).map((x) => [x.name, x.name + ': ' + x.servers.join(', ')])]), 'From Administration, DNS', 260)
          : null,
        r && !f.ext
          ? label('Who sees it in Network', pick(f.who, put('who'), [['admins', 'The admins only'], ['all', 'Everyone'], ...((d && d.teams) || []).map((x) => [x.id, 'The team ' + x.name])]), '', 220)
          : null,
      ),
      ipam && !f.ext ? tick('Stretched: the VLAN is the same network on every cluster ticked', f.stretched, put('stretched'), 'Their pools must then not overlap.') : null,
    ),
    card(
      'VPCs and who manages the VLAN',
      '',
      h2('VPCs, and who manages the VLAN'),
      tick(
        'External connectivity for VPCs',
        f.ext,
        (v) => setF((x) => ({ ...x, ext: v, adv: v && x.adv === 'basic' ? '' : x.adv })),
        'The VPCs of Flow Virtual Networking go out by this subnet. It needs a range, a gateway and a pool. AHV clusters only.',
      ),
      f.ext
        ? wrap(
            radio('nat', 'With NAT', 'The VMs go out with an address of this subnet. A floating IP lets others reach them.', f.nat, () => put('nat')(true)),
            radio('nat', 'Without NAT (routed)', 'The VMs keep their own addresses: your network must have a route to them.', !f.nat, () => put('nat')(false)),
          )
        : null,
      wrap(
        label(
          'The VLAN is managed by',
          pick(f.adv, put('adv'), [['', 'What Prism Central does by default'], ...(f.ext ? [] : [['basic', 'AHV: VLAN basic networking']]), ['controller', 'The network controller']]),
          'VLAN Basic Networking in the advanced settings of Prism Central',
          360,
        ),
        h('span', { style: { flex: '1 1 200px' } }),
      ),
    ),
    card(
      'Where',
      '',
      h2('Where'),
      swErr ? bad('The virtual switches could not be read: ' + swErr) : null,
      many.length
        ? h(
            'div',
            { role: 'group', 'aria-label': 'One switch on every cluster that has it', style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 } },
            h('span', { style: { color: C.muted, marginRight: 4 } }, 'In one click:'),
            many.map(([name, list]) =>
              h(
                'button',
                {
                  key: name,
                  type: 'button',
                  'aria-pressed': isAll(list),
                  onClick: () => takeAll(list),
                  style: {
                    minHeight: 40,
                    padding: '0 14px',
                    borderRadius: 999,
                    border: '1px solid ' + (isAll(list) ? C.btn : C.field),
                    background: isAll(list) ? C.btn : '#fff',
                    color: isAll(list) ? '#fff' : C.ink,
                    font: 'inherit',
                    fontSize: 15,
                    cursor: 'pointer',
                  },
                },
                h('b', { style: { fontWeight: 650 } }, name),
                ' on ' + n_of(list.length, 'cluster'),
              ),
            ),
          )
        : null,
      d && (rows.length || sw || swErr)
        ? table(
            'Clusters',
            [
              ['', 5],
              ['Cluster', ipam ? 25 : 42],
              ['Virtual switch', ipam ? 25 : 37],
              ...(ipam
                ? [
                    ['Pool, from', 16],
                    ['to', 16],
                  ]
                : []),
              ['Environment', ipam ? 13 : 16],
            ],
            rows.map((c) => {
              const s = of(c),
                tick1 = (v) => setOn({ ...on, [c.id]: v });
              const why = c.ahv ? s.err : !c.vc ? 'Its vCenter was not read yet: Components, its vCenter, Read now.' : f.ext ? 'Not for VPCs' : s.err;
              return {
                key: c.id,
                name: 1,
                cells: [
                  box(on[c.id] && can(c), tick1, 'Create on ' + c.name, !can(c)),
                  h(React.Fragment, null, c.name, sub(c.at)),
                  h(
                    React.Fragment,
                    null,
                    s.switches.length && can(c)
                      ? pick(
                          choice(c),
                          (v) => {
                            setVs({ ...vs, [c.id]: v });
                            tick1(true);
                          },
                          s.switches.map((x) => [x.id, swName(x)]),
                          { aria: 'Virtual switch on ' + c.name, small: true },
                        )
                      : !sw && !swErr
                        ? h('span', { style: { color: C.muted } }, 'Reading…')
                        : null,
                    why ? sub(why) : null,
                  ),
                  ...(ipam
                    ? [0, 1].map((k) =>
                        on[c.id] && c.ahv
                          ? text(poolOf(c)[k], (v) => setPool({ ...pool, [c.id]: k ? [poolOf(c)[0], v] : [v, poolOf(c)[1]] }), {
                              aria: (k ? 'Last address on ' : 'First address on ') + c.name,
                              small: true,
                              mono: true,
                            })
                          : h('span', { style: { color: C.muted } }, '–'),
                      )
                    : []),
                  chip(c.env),
                ],
              };
            }),
            ipam ? 960 : 680,
          )
        : wait(),
      ipam && ahv.length && !f.ext
        ? muted('No pool: empty its two fields. An address is then given by hand, VM by VM.' + (picked.length > ahv.length ? ' vCenter gives no addresses.' : ''), 14)
        : null,
      picked.some((c) => !c.ahv) && sw && !sw.accVc
        ? h(
            'p',
            { role: 'status', style: { margin: 0, padding: '12px 14px', borderRadius: 12, background: C.amberBg, color: C.amber, fontSize: 15 } },
            'Choose first the account that writes in vCenter: ',
            h('a', { href: '#Operations/settings', style: { color: C.amber, fontWeight: 650 } }, 'Settings of IT operations'),
            '.',
          )
        : null,
    ),
    h(Finish, {
      call,
      toast,
      done,
      op: 'subnet',
      body,
      look,
      demand,
      word: 'Create on ' + n_of(picked.length, 'cluster'),
      missing: 'Still missing: ' + words(missing) + '.',
    }),
  );
}

// ---------- 5. New storage container
function NewContainer({ call, toast, done, demand, ask }) {
  const { d, err } = useLists(call);
  const [f, setF] = useState({ name: (ask && ask.name) || '', like: '', rf: '2', comp: '0', dedup: 'OFF', ec: 'OFF', adv: ask ? String(ask.tib || '') : '', res: '' }),
    [on, setOn] = useState(() => Object.fromEntries(((ask && ask.clusters) || []).map((i) => [i, true])));
  const put = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const cls = d ? d.clusters : [],
    picked = cls.filter((c) => on[c.id]);
  const like = (v) => {
    const [c, i] = v.split('|'),
      x = ((cls.find((y) => y.id === c) || {}).boxes || []).find((y) => y.id === i);
    setF((o) => ({
      ...o,
      like: v,
      ...(x
        ? {
            rf: String(x.rf || 2),
            comp: x.comp ? (x.delay ? '3600' : '0') : 'off',
            dedup: x.dedup === 'POST_PROCESS' ? x.dedup : 'OFF',
            ec: x.ec === 'ON' ? 'ON' : 'OFF',
            adv: x.adv ? String(x.adv / TIB) : '',
            res: x.res ? String(x.res / TIB) : '',
          }
        : {}),
    }));
  };
  const tib = (v) => (/^\d+([.,]\d+)?$/.test(v.trim()) ? Math.round(Number(v.trim().replace(',', '.')) * TIB) : v.trim() ? NaN : 0);
  const okSize = !isNaN(tib(f.adv)) && !isNaN(tib(f.res));
  const body =
    f.name.trim() && picked.length && okSize
      ? {
          name: f.name.trim(),
          clusters: picked.map((c) => c.id),
          set: { rf: Number(f.rf), comp: f.comp !== 'off', delay: f.comp === 'off' ? 0 : Number(f.comp), dedup: f.dedup, ec: f.ec, adv: tib(f.adv), res: tib(f.res) },
        }
      : null;
  const look = useLook(call, 'container', body);
  return h(
    React.Fragment,
    null,
    crumbs('New storage container'),
    head('New storage container', 'The same name and the same settings on each cluster you tick.'),
    err ? bad(err) : null,
    card(
      'The container',
      '',
      h2('The container'),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } },
        label('Name', text(f.name, put('name')), '', 260),
        label(
          'Same settings as',
          pick(f.like, like, [['', 'Nothing: I choose them'], ...cls.flatMap((c) => c.boxes.filter((b) => b.id).map((b) => [c.id + '|' + b.id, b.name + ' on ' + c.name]))]),
          '',
          260,
        ),
      ),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } },
        label(
          'Copies of the data',
          pick(f.rf, put('rf'), [
            ['2', '2 (RF 2)'],
            ['3', '3 (RF 3)'],
            ['1', '1 (RF 1, no copy)'],
          ]),
          '',
          180,
        ),
        label(
          'Compression',
          pick(f.comp, put('comp'), [
            ['0', 'Inline'],
            ['3600', 'After 60 minutes'],
            ['off', 'Off'],
          ]),
          '',
          180,
        ),
        label(
          'Deduplication',
          pick(f.dedup, put('dedup'), [
            ['OFF', 'Off'],
            ['POST_PROCESS', 'On'],
          ]),
          '',
          180,
        ),
        label(
          'Erasure coding',
          pick(f.ec, put('ec'), [
            ['OFF', 'Off'],
            ['ON', 'On'],
          ]),
          '',
          180,
        ),
      ),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } },
        label('Size shown to the VMs, in TiB', text(f.adv, put('adv')), 'Empty: the whole storage pool', 260),
        label('Space kept for it, in TiB', text(f.res, put('res')), 'Taken from the pool at once. Empty: none', 260),
      ),
      okSize ? null : bad('A size in TiB, such as 10 or 0.5.'),
    ),
    card(
      'Where',
      '',
      h2('Where'),
      d
        ? table(
            'Clusters',
            [
              ['', 5],
              ['Cluster', 31],
              ['Nodes', 10],
              ['Free', 14],
              ['What it allows', 24],
              ['Environment', 16],
            ],
            cls.map((c) => ({
              key: c.id,
              name: 1,
              cells: [
                box(on[c.id], (v) => setOn({ ...on, [c.id]: v }), 'Create on ' + c.name, !c.ahv),
                h(React.Fragment, null, c.name, sub(place(c))),
                c.nodes || '–',
                size(c.free) || '–',
                c.ahv ? (c.nodes >= 5 ? 'RF 2 or RF 3' : 'RF 2') + (c.nodes >= 4 ? ', erasure coding' : '') : 'It must also be mounted on its hosts: not in 2.5a',
                c.env,
              ],
            })),
            760,
          )
        : wait(),
    ),
    h(Finish, { call, toast, done, op: 'container', body, look, demand, word: 'Create on ' + n_of(picked.length, 'cluster'), missing: 'Give the name, then tick the clusters.' }),
  );
}

// ---------- VMs to choose, found as you type
const VMS = 100, // the VMs of a list to choose from, and how many at most (itopsplan.find_vms)
  MOST_VMS = 20000;
// which: 'none' (in no security policy), 'some' (in a policy or a plan), or nothing
function useVms(call, q, pc, cl, which) {
  const [s, set] = useState({ rows: [], n: 0, busy: true }),
    [limit, setLimit] = useState(VMS);
  useEffect(() => setLimit(VMS), [q, pc, cl, which]);
  useEffect(() => {
    let on = true;
    const t = setTimeout(() => {
      call('GET', '/api/itops/vms?' + new URLSearchParams({ q, pc: pc || '', cl: cl || '', none: which === 'none', some: which === 'some', limit }))
        .then((x) => on && set({ ...x, busy: false }))
        .catch(() => on && set({ rows: [], n: 0, busy: false }));
    }, 250);
    return () => {
      on = false;
      clearTimeout(t);
    };
  }, [call, q, pc, cl, which, limit]);
  return { ...s, next: () => setLimit(limit + 2 * VMS), all: () => setLimit(MOST_VMS) };
}
const find = (q, set, ph) =>
  h('input', { type: 'search', value: q, onChange: (e) => set(e.target.value), 'aria-label': ph, placeholder: ph, style: { ...BOX, background: C.soft, borderColor: 'transparent' } });
// 2.5d: the others are one click away, or found by a few letters
const more = (s) =>
  s.n > s.rows.length
    ? row(
        10,
        h('div', { role: 'status' }, muted(s.rows.length.toLocaleString('en') + ' of ' + n_of(s.n, 'VM') + ' shown. Type a few letters to find one, or:')),
        btn('Show ' + 2 * VMS + ' more', s.next, { small: true }),
        btn('Show all', s.all, { small: true }),
      )
    : null;

// ---------- 6. New security policy
const PROTOS = [
  ['TCP', 'TCP'],
  ['UDP', 'UDP'],
  ['ICMP', 'ICMP'],
  ['ANY', 'Every port'],
];
// the VMs of an IT demand, ticked from the start; a line of traffic, to find it again
const byRef = (ask) => Object.fromEntries(((ask && ask.vms) || []).map((v) => [v.ref, v]));
const lineKey = (r) => [r.dir, r.tier, r.ip, r.proto, r.port].join('|');
function NewPolicy({ call, toast, done, demand, ask }) {
  const { d, err } = useLists(call);
  const [f, setF] = useState({ name: ask ? ask.name : '', value: ask ? ask.value : '', pc: ask ? ask.pc : '', also: {}, within: 'ALLOW', out: 'ticked' }),
    [q, setQ] = useState(''),
    [none, setNone] = useState(true),
    [vms, setVms] = useState(() => byRef(ask)),
    [rules, setRules] = useState(() =>
      ((ask && ask.more) || []).filter((x) => x.ip).map((x, i) => ({ k: 'asked' + i, dir: 'in', tier: x.tier, far: 'ip', ip: x.ip, proto: x.proto, port: x.port, on: true })),
    );
  const put = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const pcs = d ? d.pcs : [];
  const pc = f.pc || (pcs[0] && pcs[0].id) || '';
  const list = useVms(call, q, pc, '', none ? 'none' : '');
  const picked = Object.values(vms);
  const asked = useRef(new Set(((ask && ask.rules) || []).map(lineKey)));
  const vmBody = picked.map((v) => ({ ref: v.ref, tier: v.tier || '' }));
  const peek = useLook(call, 'policy', picked.length && pc ? { peek: true, pc, vms: vmBody } : null);
  const seen = (peek.p && peek.p.rules) || [];
  const key = JSON.stringify(seen);
  useEffect(() => {
    const got = JSON.parse(key);
    setRules((old) => [
      ...got
        .map((r) => ({ ...r, port: String(r.port || ''), seen: true, k: lineKey(r) }))
        .map((r) => ({ ...r, on: (old.find((o) => o.k === r.k) || { on: asked.current.size ? asked.current.has(r.k) : r.on }).on })),
      ...old.filter((o) => !o.seen),
    ]);
  }, [key]);
  const ticked = rules.filter((r) => r.on && (r.far !== 'ip' || r.ip.trim()) && (r.proto === 'ICMP' || r.proto === 'ANY' || String(r.port).trim()));
  const body =
    f.name.trim() && f.value.trim() && picked.length && pc
      ? {
          name: f.name.trim(),
          value: f.value.trim(),
          pc,
          also: pcs.filter((x) => x.id !== pc && f.also[x.id] !== false).map((x) => x.id),
          vms: vmBody,
          rules: ticked.map((r) => ({ dir: r.dir, tier: r.tier, far: r.far, ip: r.ip, proto: r.proto, port: r.port })),
          within: f.within,
          out: f.out,
          mode: 'MONITOR',
        }
      : null;
  const look = useLook(call, 'policy', body);
  const tiers = [...new Set(picked.map((v) => v.tier).filter(Boolean))].map((t) => 'AppTier: ' + t);
  const app = f.value.trim() || 'The application';
  const near = (t) => app + (t ? ', ' + t.replace('AppTier: ', '') : ', every tier');
  const far = (r) =>
    r.far === 'tier'
      ? near(r.ip)
      : r.far === 'any'
        ? 'Anywhere'
        : r.name
          ? h(React.Fragment, null, r.name, sub(r.ip))
          : h(React.Fragment, null, r.ip, sub((r.many ? r.many + ' addresses' : 'no name') + (r.net ? ', in ' + r.net : '')));
  const setRule = (k, o) => setRules((x) => x.map((r) => (r.k === k ? { ...r, ...o } : r)));
  const add = () => setRules((x) => [...x, { k: 'new' + Date.now(), dir: 'in', tier: '', far: 'ip', ip: '', proto: 'TCP', port: '443', on: true }]);
  return h(
    React.Fragment,
    null,
    crumbs('New security policy'),
    head('New security policy', 'A Flow policy for one application: its category, the VMs you pick, and who may reach them.'),
    err ? bad(err) : null,
    d && !d.flow ? card('Security', 'amber', muted('No Flow policy was read yet. Flow must be on in Prism Central (Network and Security).')) : null,
    card(
      'The application',
      '',
      numH2(1, 'The application'),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } },
        label(
          'The application, as the value of AppType',
          text(
            f.value,
            (v) =>
              setF((x) => ({ ...x, value: v, name: !x.name || x.name === 'app-' + x.value.toLowerCase().replace(/\s+/g, '-') ? (v ? 'app-' + v.toLowerCase().replace(/\s+/g, '-') : '') : x.name })),
            { ph: 'Payroll' },
          ),
          'A new value, or one that no policy uses',
        ),
        label('Name of the policy', text(f.name, put('name'))),
        label(
          'Prism Central',
          pick(
            pc,
            (v) => {
              put('pc')(v);
              setVms({});
            },
            pcs.map((x) => [x.id, x.name + (x.place ? ' · ' + x.place.split(' · ').pop() : '')]),
          ),
          'Where the VMs run',
        ),
      ),
      ...pcs
        .filter((x) => x.id !== pc)
        .map((x) =>
          h(
            React.Fragment,
            { key: x.id },
            tick(
              'The same policy on ' + x.name,
              f.also[x.id] !== false,
              (v) => setF((o) => ({ ...o, also: { ...o.also, [x.id]: v } })),
              'For the day these VMs run on the other site: without it, they have no policy there.',
            ),
          ),
        ),
    ),
    card(
      'Its VMs',
      '',
      row(
        12,
        numH2(2, 'Its VMs'),
        h(
          'span',
          { style: { marginLeft: 'auto' } },
          twoWay(
            'Which VMs',
            [
              ['none', 'In no policy'],
              ['all', 'All of them'],
            ],
            none ? 'none' : 'all',
            (v) => setNone(v === 'none'),
          ),
        ),
      ),
      find(q, setQ, 'Find a VM: name, address, category or cluster'),
      picked.length
        ? row(
            8,
            ...picked.map((v) =>
              h(
                'button',
                {
                  key: v.ref,
                  type: 'button',
                  'aria-label': 'Take ' + v.n + ' off',
                  onClick: () => setVms(Object.fromEntries(Object.entries(vms).filter(([k]) => k !== v.ref))),
                  style: { minHeight: 32, padding: '0 12px', borderRadius: 9, border: 0, background: C.soft, font: 'inherit', fontSize: 15, cursor: 'pointer' },
                },
                v.n + ' ×',
              ),
            ),
          )
        : null,
      table(
        'VMs',
        [
          ['', 5],
          ['VM', 28],
          ['Tier', 20],
          ['AppType today', 18],
          ['Its policy today', 29],
        ],
        list.rows.map((v) => {
          const on = vms[v.ref];
          return {
            key: v.ref,
            name: 1,
            cells: [
              box(!!on, (t) => setVms((o) => (t ? { ...o, [v.ref]: v } : Object.fromEntries(Object.entries(o).filter(([k]) => k !== v.ref)))), v.n),
              h(React.Fragment, null, v.n, sub(v.cl + (v.ip ? ' · ' + v.ip : ''))),
              on
                ? pick(
                    on.tier || '',
                    (t) => setVms({ ...vms, [v.ref]: { ...on, tier: t } }),
                    [
                      ['', 'No tier'],
                      ...[...new Set(['Web', 'App', 'DB', ...((d && d.categories) || []).filter((x) => x.name.startsWith('AppTier: ')).map((x) => x.name.slice(9)), on.tier].filter(Boolean))].map(
                        (t) => [t, t],
                      ),
                    ],
                    { aria: 'Tier of ' + v.n, small: true },
                  )
                : v.tier || '–',
              v.app || '–',
              v.sec.length ? h(React.Fragment, null, v.sec.map((x) => x.name).join(', '), on ? sub('It leaves it') : null) : h('span', { style: { color: C.muted } }, 'none'),
            ],
          };
        }),
        720,
        2000,
      ),
      list.busy ? wait('Looking for VMs…') : list.rows.length ? more(list) : muted(none ? 'Every VM found is in a policy: choose All of them.' : 'No VM found.'),
      muted(n_of(picked.length, 'VM') + ' ticked.'),
    ),
    card(
      'Who talks to whom',
      '',
      row(12, numH2(3, 'Who talks to whom'), h('span', { style: { marginLeft: 'auto' } }, btn('Add a rule', add, { small: true }))),
      muted(
        !picked.length
          ? 'Tick the VMs first.'
          : peek.busy
            ? 'Looking at Flow logs…'
            : seen.length
              ? 'Proposed from what Flow logs saw on these VMs in the last 14 days.'
              : peek.p && !peek.p.seen
                ? 'Flow logs saw nothing in 14 days (step 28 of the deployment guide): add the rules by hand. In Monitor nothing is cut.'
                : 'Flow logs saw nothing on these VMs in 14 days: add the rules by hand.',
      ),
      rules.length
        ? table(
            'Rules',
            [
              ['', 5],
              ['From', 28],
              ['To', 28],
              ['Service', 25],
              ['Seen a day', 14],
            ],
            rules.map((r) => {
              const ends = r.seen
                ? [far(r), near(r.tier)]
                : [
                    text(r.ip, (v) => setRule(r.k, { ip: v }), { aria: 'Address or range', small: true, mono: true, ph: '10.68.40.0/24' }),
                    pick(r.tier, (v) => setRule(r.k, { tier: v }), [['', app + ', every tier'], ...tiers.map((t) => [t, near(t)])], { aria: 'Which tier', small: true }),
                  ];
              return {
                key: r.k,
                name: 1,
                cells: [
                  box(r.on, (v) => setRule(r.k, { on: v }), 'Use this rule'),
                  r.dir === 'in' ? ends[0] : ends[1],
                  r.dir === 'in' ? ends[1] : ends[0],
                  r.seen
                    ? mono(r.proto + (r.port ? ' ' + r.port : ''))
                    : h(
                        'div',
                        { style: { display: 'flex', flexWrap: 'wrap', gap: 6 } },
                        pick(
                          r.dir,
                          (v) => setRule(r.k, { dir: v }),
                          [
                            ['in', 'In'],
                            ['out', 'Out'],
                          ],
                          { aria: 'Direction', small: true },
                        ),
                        pick(r.proto, (v) => setRule(r.k, { proto: v }), PROTOS, { aria: 'Protocol', small: true }),
                        ['TCP', 'UDP'].includes(r.proto) ? text(r.port, (v) => setRule(r.k, { port: v }), { aria: 'Ports', small: true, mono: true, ph: '443' }) : null,
                      ),
                  r.seen ? Number(r.day).toLocaleString('en') : btn('Remove', () => setRules((x) => x.filter((y) => y.k !== r.k)), { small: true }),
                ],
              };
            }),
            860,
          )
        : null,
      row(
        14,
        h('span', null, 'Between VMs of the same application'),
        twoWay(
          'Between VMs of the same application',
          [
            ['ALLOW', 'Allow'],
            ['DENY', 'Only the rules'],
          ],
          f.within,
          put('within'),
        ),
      ),
      row(
        14,
        h('span', null, 'What goes out'),
        twoWay(
          'What goes out',
          [
            ['ticked', 'Only the rules ticked'],
            ['all', 'Everything'],
          ],
          f.out,
          put('out'),
        ),
      ),
    ),
    card(
      'How it starts',
      'soft',
      row(12, numH2(4, 'How it starts'), chip('Monitor', 'ok')),
      muted('Nothing is cut. Flow logs show what the rules would stop. Later, Monitor to Enforce shows what it would cut before it does.'),
    ),
    h(Finish, { call, toast, done, op: 'policy', body, look, demand, word: 'Create in Monitor', missing: 'Give the application and the name of the policy, then tick its VMs.' }),
  );
}

// ---------- 7. New protection policy, with its recovery plan
const RPO = [
  [3600, '1 hour'],
  [0, 'No data lost (synchronous)'],
  [60, '1 minute'],
  [300, '5 minutes'],
  [900, '15 minutes'],
  [7200, '2 hours'],
  [14400, '4 hours'],
  [21600, '6 hours'],
  [43200, '12 hours'],
  [86400, '1 day'],
  [604800, '1 week'],
];
function NewProtection({ call, toast, done, demand, ask }) {
  const { d, err } = useLists(call);
  const [f, setF] = useState({
      name: ask ? ask.name : '',
      own: true,
      cat: '',
      to: ask ? ask.to : '',
      rpo: String((ask && ask.rpo) || 3600),
      type: 'CRASH_CONSISTENT',
      keep: '24',
      toKeep: '48',
      plan: !ask || ask.plan,
      planName: '',
      order: 'tier',
      tests: true,
    }),
    [q, setQ] = useState(''),
    [vms, setVms] = useState(() => byRef(ask));
  const put = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const picked = Object.values(vms),
    cl = picked[0] ? picked[0].clId : '';
  const list = useVms(call, q, '', cl, '');
  const src = d && d.clusters.find((c) => c.id === cl);
  const others = d ? d.clusters.filter((c) => c.ahv && c.id !== cl) : [];
  const to = f.to || (others.find((c) => src && c.pc !== src.pc) || others[0] || {}).id || '';
  const dst = others.find((c) => c.id === to);
  const shared = picked.length ? ((d && d.categories) || []).filter((c) => src && c.pc === src.pc && picked.every((v) => c.name === 'AppType: ' + v.app || c.name === 'AppTier: ' + v.tier)) : [];
  const planName = f.planName || (f.name.trim() ? f.name.trim().replace(/^pp-/, 'rp-') : '');
  const body =
    f.name.trim() && picked.length && to && (f.own || f.cat)
      ? {
          name: f.name.trim(),
          vms: picked.map((v) => v.ref),
          to,
          own: f.own,
          cat: f.cat,
          rpo: Number(f.rpo),
          type: f.type,
          keep: Number(f.keep) || 0,
          toKeep: Number(f.toKeep) || 0,
          plan: { on: f.plan && !!dst && !!src && dst.pc !== src.pc, name: planName, order: f.order, tests: f.tests },
        }
      : null;
  const look = useLook(call, 'protect', body);
  const order = look.p && look.p.info && look.p.info.order;
  const site = (t, c) =>
    h(
      'div',
      { style: { flex: '1 1 240px', minWidth: 0, padding: '16px 18px', borderRadius: 14, background: C.soft } },
      h('div', { style: { fontSize: 14, color: C.muted } }, t),
      h('div', { style: { fontSize: 19, fontWeight: 650 } }, c ? c.name : '–'),
      h('div', { style: { fontSize: 15, color: C.muted } }, c ? place(c) : 'Pick the VMs first'),
    );
  return h(
    React.Fragment,
    null,
    crumbs('New protection policy'),
    head('New protection policy', 'Copies of the VMs you pick on another cluster, and the recovery plan that starts them there.'),
    err ? bad(err) : null,
    card(
      'What it protects',
      '',
      numH2(1, 'What it protects'),
      h('div', { style: { maxWidth: 420 } }, label('Name of the policy', text(f.name, put('name'), { ph: 'pp-payroll' }))),
      picked.length
        ? row(
            8,
            ...picked.map((v) =>
              h(
                'button',
                {
                  key: v.ref,
                  type: 'button',
                  'aria-label': 'Take ' + v.n + ' off',
                  onClick: () => setVms(Object.fromEntries(Object.entries(vms).filter(([k]) => k !== v.ref))),
                  style: { minHeight: 32, padding: '0 12px', borderRadius: 9, border: 0, background: C.soft, font: 'inherit', fontSize: 15, cursor: 'pointer' },
                },
                v.n + ' ×',
              ),
            ),
            muted(picked.reduce((a, v) => a + v.gib, 0).toLocaleString('en') + ' GiB, in ' + words([...new Set(picked.map((v) => v.env))])),
          )
        : null,
      find(q, setQ, 'Find a VM: name, address, category or cluster'),
      table(
        'VMs',
        [
          ['', 5],
          ['VM', 35],
          ['Disks', 15],
          ['Copied today by', 25],
          ['Environment', 20],
        ],
        list.rows.map((v) => ({
          key: v.ref,
          name: 1,
          cells: [
            box(!!vms[v.ref], (t) => setVms((o) => (t ? { ...o, [v.ref]: v } : Object.fromEntries(Object.entries(o).filter(([k]) => k !== v.ref)))), v.n, v.pp.length > 0),
            h(React.Fragment, null, v.n, sub(v.cl + (v.ip ? ' · ' + v.ip : ''))),
            v.gib + ' GiB',
            v.pp.length ? v.pp.map((x) => x.name).join(', ') : h('span', { style: { color: C.muted } }, 'none'),
            v.env,
          ],
        })),
        720,
        2000,
      ),
      list.busy ? wait('Looking for VMs…') : list.rows.length ? more(list) : muted('No VM found.'),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 12 } },
        radio('cat', 'A category of its own', 'ProtectionPolicy: ' + (f.name.trim() || 'its name') + '. Taking a VM out later changes nothing else.', f.own, () => put('own')(true)),
        radio('cat', 'A category the VMs have', 'Every VM with it is copied, now and later.', !f.own, () => put('own')(false)),
      ),
      f.own
        ? null
        : h(
            'div',
            { style: { maxWidth: 420 } },
            label('Category', pick(f.cat, put('cat'), [['', shared.length ? 'Choose a category' : 'These VMs have no category in common'], ...shared.map((c) => [c.name, c.name])])),
          ),
    ),
    card(
      'Where, how often, how long',
      '',
      numH2(2, 'Where, how often, how long'),
      row(14, site('The VMs run on', src), h('div', { style: { fontWeight: 600, fontSize: 15 } }, '→'), site('The copies go to', dst)),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } },
        label(
          'The copies go to',
          pick(
            to,
            put('to'),
            others.map((c) => [c.id, c.name + ' · ' + c.pcName]),
          ),
          '',
          220,
        ),
        label(
          'A copy every',
          pick(
            f.rpo,
            put('rpo'),
            RPO.map(([k, t]) => [String(k), t]),
          ),
          '',
          200,
        ),
        label(
          'Kind of copy',
          pick(f.type, put('type'), [
            ['CRASH_CONSISTENT', 'Crash consistent'],
            ['APPLICATION_CONSISTENT', 'Application consistent'],
          ]),
          '',
          200,
        ),
        f.rpo === '0' ? null : label('Kept on ' + (src ? src.name : 'its cluster'), text(f.keep, put('keep')), '', 160),
        f.rpo === '0' ? null : label('Kept on ' + (dst ? dst.name : 'the other one'), text(f.toKeep, put('toKeep')), '', 160),
      ),
      muted('After a failover, the copies go the other way.'),
    ),
    card(
      'After a disaster',
      '',
      numH2(3, 'After a disaster'),
      src && dst && src.pc === dst.pc
        ? muted('Both clusters are on ' + src.pcName + ': a recovery plan needs the copies on another Prism Central.')
        : h(
            React.Fragment,
            null,
            tick('Start these VMs on ' + (dst ? dst.name : 'the other site') + ', with a recovery plan', f.plan, put('plan')),
            f.plan
              ? h(
                  'div',
                  { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } },
                  label('Name of the plan', text(f.planName || planName, put('planName')), '', 240),
                  label(
                    'They start',
                    pick(f.order, put('order'), [
                      ['tier', 'DB first, then App, then Web (AppTier)'],
                      ['all', 'All together'],
                    ]),
                    order ? order.map((o) => o.name + ': ' + o.vms.join(', ')).join(' · ') : '',
                    320,
                  ),
                )
              : null,
            f.plan ? tick('Test subnets too', f.tests, put('tests'), 'A test of the plan then runs apart, on its own VLAN, with no route out.') : null,
          ),
    ),
    h(Finish, { call, toast, done, op: 'protect', body, look, demand, word: 'Create', missing: 'Give the name of the policy, then pick its VMs.' }),
  );
}

// ---------- 8. Monitor to Enforce, and back
function Enforce({ call, toast, done }) {
  const { d, err } = useLists(call);
  const [sel, setSel] = useState(''),
    [ans, setAns] = useState({}),
    [busy, setBusy] = useState(false);
  const by = {};
  for (const x of (d && d.policies) || []) if (x.kind === 'application' && !x.catchall) (by[x.name] = by[x.name] || []).push(x);
  const names = Object.keys(by),
    mon = names.filter((n) => by[n].some((x) => x.mode === 'monitor')),
    enf = names.filter((n) => by[n].some((x) => x.mode === 'enforced'));
  const name = sel || mon[0] || '',
    pols = by[name] || [],
    one = pols.find((x) => x.mode === 'monitor') || pols[0];
  const body = one && one.mode === 'monitor' ? { policy: pols.map((x) => x.id), answers: Object.entries(ans).map(([key, v]) => ({ key, do: v })) } : null;
  const look = useLook(call, 'enforce', body);
  const p = look.p;
  const back = async (n) => {
    setBusy(true);
    try {
      const x = await call('POST', '/api/itops/changes', { op: 'monitor', policy: by[n].map((y) => y.id) });
      done(x);
      toast(n + ' goes back to Monitor');
      open('change/' + x.change);
    } catch (e) {
      toast(e.message);
      setBusy(false);
    }
  };
  const fact = (a, b) => h('span', { key: a }, h('span', { style: { display: 'block', fontSize: 14, color: C.muted } }, a), h('span', { style: { display: 'block', fontWeight: 600 } }, b));
  return h(
    React.Fragment,
    null,
    crumbs('Monitor to Enforce'),
    head('Monitor to Enforce', 'What a security policy would cut, answered flow by flow before it does.'),
    err ? bad(err) : null,
    !d
      ? wait()
      : card(
          'The policy',
          '',
          row(
            32,
            h(
              'div',
              { style: { flex: '1 1 300px' } },
              label(
                'The policy',
                pick(
                  name,
                  (v) => {
                    setSel(v);
                    setAns({});
                  },
                  [...(mon.length ? [] : [['', 'No policy is in Monitor']]), ...mon.map((n) => [n, n + ', on ' + words([...new Set(by[n].map((x) => x.pcName))])])],
                ),
              ),
            ),
            one
              ? row(
                  36,
                  fact('It secures', one.secures.join(', ')),
                  fact('VMs', one.vms),
                  fact('Rules', one.rules),
                  fact('In Monitor since', when(one.since)),
                  fact('Environment', one.envs.join(', ') || 'none'),
                )
              : null,
          ),
        ),
    p && p.flows
      ? card(
          'What Enforce would cut',
          '',
          h2('What Enforce would cut'),
          muted(
            p.seen
              ? 'Flow logs, the last ' +
                  p.days +
                  ' days: ' +
                  n_of(p.matched, 'connection') +
                  ' matched a rule, and ' +
                  n_of(p.flows.length, 'flow') +
                  ' did not.' +
                  (p.flows.length ? ' Answer each one.' : '')
              : 'Flow logs saw nothing in ' + p.days + ' days.',
          ),
          p.flows.length
            ? table(
                'Flows that no rule allows',
                [
                  ['From', 23],
                  ['To', 20],
                  ['Service', 12],
                  ['Seen', 13],
                  ['Your answer', 32],
                ],
                p.flows.map((x) => {
                  const f = h(React.Fragment, null, x.name || x.ip, sub(x.name ? x.ip : 'no name' + (x.net ? ', in ' + x.net : ''))),
                    v = words(x.vms);
                  return {
                    key: x.key,
                    cells: [
                      x.dir === 'in' ? f : v,
                      x.dir === 'in' ? v : f,
                      mono(x.proto + (x.port ? ' ' + x.port : '')),
                      n_of(x.day, 'time') + ' a day',
                      twoWay(
                        (x.name || x.ip) + ' ' + x.proto + ' ' + x.port,
                        [
                          ['allow', 'Allow it'],
                          ['cut', 'Cut it'],
                        ],
                        ans[x.key] || '',
                        (k) => setAns({ ...ans, [x.key]: k }),
                      ),
                    ],
                  };
                }),
                820,
              )
            : null,
        )
      : null,
    h(Finish, { call, toast, done, op: 'enforce', body, look, word: 'Move it to Enforce', red: true, missing: '' }),
    enf.length
      ? card(
          'Back to Monitor',
          '',
          h2('Back to Monitor'),
          muted('If something stops working: nothing is cut any more, at once, with no approval.'),
          ...enf.map((n) =>
            h(
              'div',
              { key: n },
              row(
                12,
                h('b', { style: { fontWeight: 600, minWidth: 180 } }, n),
                chip('In Enforce', 'ok'),
                btn('Back to Monitor', () => back(n), { small: true, off: busy, aria: 'Back to Monitor: ' + n }),
              ),
            ),
          ),
        )
      : null,
  );
}

// ---------- 9. Take VMs out
function TakeOut({ call, toast, done }) {
  const [q, setQ] = useState(''),
    [on, setOn] = useState({});
  const list = useVms(call, q, '', '', 'some');
  const rows = list.rows;
  const flip = (v, k, id, t) =>
    setOn((o) => {
      const x = { sec: [], pp: [], plan: [], ...(o[v.ref] || {}) };
      return { ...o, [v.ref]: { ...x, [k]: t ? [...x[k], id] : x[k].filter((i) => i !== id) } };
    });
  const picked = Object.entries(on).filter(([, x]) => x.sec.length + x.pp.length + x.plan.length);
  const body = picked.length ? { out: picked.map(([ref, x]) => ({ ref, ...x })) } : null;
  const look = useLook(call, 'out', body);
  const cell = (v, k, word) =>
    v[k].length
      ? v[k].map((x) =>
          h(
            'label',
            { key: x.id, style: { display: 'flex', gap: 10, alignItems: 'flex-start' } },
            box(((on[v.ref] || {})[k] || []).includes(x.id), (t) => flip(v, k, x.id, t), 'Take ' + v.n + ' out of ' + x.name + ', ' + word),
            h('span', null, x.name, k === 'sec' ? sub(x.mode === 'enforced' ? 'in Enforce' : 'in Monitor') : null),
          ),
        )
      : h('span', { style: { color: C.muted } }, '–');
  return h(
    React.Fragment,
    null,
    crumbs('Take VMs out'),
    head('Take VMs out', 'They leave a security policy, a protection policy or a recovery plan, and lose what it gave them.'),
    card(
      'VMs',
      '',
      h2('Tick what each VM leaves'),
      find(q, setQ, 'Find a VM, a policy or a plan'),
      rows.length
        ? table(
            'VMs and what they are in',
            [
              ['VM', 28],
              ['Security policy', 24],
              ['Protection policy', 24],
              ['Recovery plan', 24],
            ],
            rows.map((v) => ({
              key: v.ref,
              cells: [h(React.Fragment, null, v.n, sub(v.cl + (v.ip ? ' · ' + v.ip : ''))), cell(v, 'sec', 'security policy'), cell(v, 'pp', 'protection policy'), cell(v, 'plan', 'recovery plan')],
            })),
            720,
            2000,
          )
        : null,
      list.busy ? wait('Looking for VMs…') : rows.length ? more(list) : muted('No VM found in a policy or a plan.'),
    ),
    h(Finish, { call, toast, done, op: 'out', body, look, word: 'Take them out', red: true, missing: 'Tick what each VM leaves.' }),
  );
}

// ---------- 10. Delete
const KINDS = [
  ['subnet', 'Subnet'],
  ['container', 'Storage container'],
  ['policy', 'Security policy'],
  ['protect', 'Protection policy'],
  ['plan', 'Recovery plan'],
  ['category', 'Category'],
];
const RULES = [
  ['Subnet', 'a VM has a card on it, or a recovery plan maps it', 'The addresses its pool gave'],
  ['Storage container', 'it holds a disk, an image, a volume group or a recovery point', 'Its size and its settings'],
  ['Security policy', '–', 'The VMs that will be in no policy'],
  ['Protection policy', '–', 'The VMs that will not be copied any more; the copies already made stay until they expire'],
  ['Recovery plan', '–', 'The VMs that will not start on the other site'],
  ['Category', 'a policy or a plan uses it', 'The VMs that have it'],
];
function Delete({ call, toast, done }) {
  const { d, err } = useLists(call);
  const [what, setWhat] = useState('subnet'),
    [q, setQ] = useState(''),
    [sel, setSel] = useState(''),
    [off, setOff] = useState({});
  const items = !d
    ? []
    : what === 'subnet'
      ? d.subnets.map((x) => ({ ...x, on: x.cl, more: (x.vlan ? 'VLAN ' + x.vlan : '') + (x.cidr ? ' · ' + x.cidr : '') }))
      : what === 'container'
        ? d.clusters.filter((c) => c.ahv).flatMap((c) => c.boxes.filter((b) => b.id).map((b) => ({ pc: c.pc, id: b.id, name: b.name, on: c.name, more: 'RF ' + (b.rf || 2) })))
        : what === 'policy'
          ? d.policies.map((x) => ({ pc: x.pc, id: x.ext, name: x.name, on: x.pcName, more: n_of(x.vms, 'VM') }))
          : what === 'protect'
            ? d.protections.map((x) => ({ pc: x.pc, id: x.id, name: x.name, on: x.pcName, more: x.cats.join(', ') }))
            : what === 'plan'
              ? d.plans.map((x) => ({ pc: x.pc, id: x.id, name: x.name, on: x.pcName, more: n_of(x.vms, 'VM') }))
              : d.categories.map((x) => ({ pc: x.pc, id: x.id, name: x.name, on: x.pcName, more: '' }));
  const by = {};
  for (const x of items) (by[x.name] = by[x.name] || []).push(x);
  const w = q.trim().toLowerCase();
  const names = Object.keys(by).filter((n) => !w || (n + ' ' + by[n].map((x) => x.on + ' ' + x.more).join(' ')).toLowerCase().includes(w));
  const group = by[sel] || [],
    picked = group.filter((x) => !off[x.pc + x.id]);
  const body = picked.length ? { what, items: picked.map((x) => ({ pc: x.pc, id: x.id })) } : null;
  const look = useLook(call, 'delete', body);
  return h(
    React.Fragment,
    null,
    crumbs('Delete'),
    head('Delete', 'First what still uses it, then why. Its environment says if another admin approves.'),
    err ? bad(err) : null,
    card(
      'What to delete',
      '',
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' } },
        label(
          'What to delete',
          pick(
            what,
            (v) => {
              setWhat(v);
              setSel('');
              setQ('');
              setOff({});
            },
            KINDS,
          ),
          '',
          220,
        ),
        label('Find it', text(q, setQ, { ph: 'Name, VLAN, range or cluster' }), '', 240),
        label(
          'Which one',
          pick(
            sel,
            (v) => {
              setSel(v);
              setOff({});
            },
            [
              [
                '',
                d ? (names.length ? 'Choose one of ' + names.length + (names.length > 2000 ? ', the first 2,000 here: find the others by a part of their name' : '') : 'Nothing found') : 'Reading…',
              ],
              ...names.slice(0, 2000).map((n) => [n, n + (by[n][0].more ? ' · ' + by[n][0].more : '')]),
            ],
          ),
          '',
          380,
        ),
      ),
      group.length > 1
        ? h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
            group.map((x) =>
              h(
                React.Fragment,
                { key: x.pc + x.id },
                tick(x.on, !off[x.pc + x.id], (t) => setOff({ ...off, [x.pc + x.id]: !t }), x.more),
              ),
            ),
          )
        : null,
    ),
    h(Finish, {
      call,
      toast,
      done,
      op: 'delete',
      body,
      look,
      word: 'Delete it now',
      red: true,
      missing: 'Choose what to delete.',
      side: look.p ? card('Kept', 'soft', muted(look.p.info.kept || '')) : null,
    }),
    card(
      'What IT Factory looks at before a delete',
      '',
      h2('What IT Factory looks at before a delete'),
      table(
        'What is looked at before a delete',
        [
          ['To delete', 20],
          ['Refused while', 37],
          ['Otherwise, what you read first', 43],
        ],
        RULES.map((r) => ({ cells: r })),
        620,
      ),
    ),
  );
}

// ---------- 10. Clean up (2.5d, Jerem, 18 December 19:43: "if it is inactive propose to delete things (globaly) and depending the approval
// global policy"). #Operations/clean/<what>:<id> comes from the mark Not used of the other pages, with that one ticked.
const UNUSED = [
  ['subnet', 'Subnets', 'Subnet'],
  ['container', 'Storage containers', 'Storage container'],
  ['vg', 'Volume groups', 'Volume group'],
  ['policy', 'Security policies', 'Security policy'],
  ['protect', 'Protection policies', 'Protection policy'],
  ['plan', 'Recovery plans', 'Recovery plan'],
  ['category', 'Categories', 'Category'],
];
function Clean({ call, toast, done, first, reads }) {
  const [d, setD] = useState(null),
    [err, setErr] = useState(''),
    [what, setWhat] = useState(first ? first.split(':')[0] : 'all'),
    [q, setQ] = useState(''),
    [on, setOn] = useState(Object.fromEntries(first ? first.split(',').map((k) => [k, true]) : []));
  useEffect(() => {
    call('GET', '/api/itops/unused')
      .then(setD)
      .catch((e) => setErr(e.message));
  }, [call]);
  const key = (r) => r.what + ':' + r.pc + ':' + r.id,
    rows = d ? d.rows : [],
    w = q.trim().toLowerCase();
  const shown = rows.filter((r) => (what === 'all' || r.what === what) && (!w || [r.name, r.on, r.pcName, r.more, r.why].join(' ').toLowerCase().includes(w)));
  const picks = rows.filter((r) => on[key(r)]);
  const body = picks.length && picks.length <= (d ? d.most : 60) ? { items: picks.map((r) => ({ what: r.what, pc: r.pc, id: r.id })) } : null;
  const look = useLook(call, 'clean', body);
  const first60 = shown.slice(0, d ? d.most : 0),
    every = first60.length > 0 && first60.every((r) => on[key(r)]);
  const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1);
  if (!d) return h(React.Fragment, null, crumbs('Clean up'), err ? bad(err) : wait('Looking for what nothing uses…'));
  return h(
    React.Fragment,
    null,
    crumbs('Clean up'),
    head(
      'Clean up',
      'What nothing uses any more, on every Prism Central. Tick what can go: each one is looked at again just before its delete.',
      muted(d.read.map((r) => r.pc + (r.at ? ' read ' + when(r.at) : ' never read')).join(', '), 14),
    ),
    rows.length
      ? h(
          React.Fragment,
          null,
          row(
            12,
            h(
              'div',
              { style: { flex: '1 1 260px' } },
              h('input', {
                type: 'search',
                value: q,
                onChange: (e) => setQ(e.target.value),
                'aria-label': 'Find it',
                placeholder: 'Name, VLAN or cluster',
                style: { ...BOX, background: C.soft, borderColor: 'transparent' },
              }),
            ),
            twoWay('What to show', [['all', 'All (' + rows.length + ')'], ...UNUSED.filter(([k]) => d.n[k]).map(([k, t]) => [k, t + ' (' + d.n[k] + ')'])], what, setWhat),
            picks.length > 0 && shown.length > 8 ? btn(picks.length + ' ticked: go on', () => document.getElementById('clean-end').scrollIntoView({ behavior: 'smooth' }), { small: true }) : null,
          ),
          shown.length
            ? table(
                'What nothing uses',
                [
                  [
                    box(
                      every,
                      (v) => setOn({ ...on, ...Object.fromEntries((v ? first60 : shown).map((r) => [key(r), v])) }),
                      'Tick ' + (shown.length > first60.length ? 'the first ' + first60.length : 'all those shown'),
                    ),
                    4,
                  ],
                  ['Name', 25],
                  ['What', 14],
                  ['Where', 17],
                  ['Why', 27],
                  ['Its delete', 13],
                ],
                shown.map((r) => ({
                  key: key(r),
                  name: 1,
                  cells: [
                    box(on[key(r)], (v) => setOn({ ...on, [key(r)]: v }), 'Delete ' + r.name + ' on ' + r.on),
                    h(React.Fragment, null, h('span', { style: { overflowWrap: 'anywhere' } }, r.name), r.more ? sub(r.more) : null),
                    UNUSED.find(([k]) => k === r.what)[2],
                    h(React.Fragment, null, r.on, r.on !== r.pcName ? sub(r.pcName) : null),
                    cap(r.why),
                    r.gate ? two('Needs an approval') : chip('Runs at once'),
                  ],
                })),
                860,
              )
            : muted('Nothing found.'),
          h('span', { id: 'clean-end', 'aria-hidden': true }),
          picks.length > d.most ? bad(n_of(picks.length, 'line') + ' ticked: ' + d.most + ' at a time.') : null,
          h(Finish, {
            call,
            toast,
            done,
            op: 'clean',
            body,
            look,
            word: 'Delete ' + n_of(picks.length, 'thing'),
            red: true,
            missing: 'Tick what to delete.',
            side: look.p && look.p.info.kept ? card('Kept', 'soft', muted(look.p.info.kept)) : null,
          }),
        )
      : card('Nothing', 'soft', muted('Nothing to clean up: something uses each subnet, container, volume group, policy, plan and category that was read.')),
    (d.unsure || []).length
      ? card(
          'Volume groups left out',
          'soft',
          h('b', null, n_of(d.unsure.length, 'volume group') + (d.unsure.length === 1 ? ' has' : ' have') + ' nothing connected, and ' + (d.unsure.length === 1 ? 'is' : 'are') + ' not listed'),
          h(
            'ul',
            { style: { margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 6, fontSize: 15 } },
            [...new Set(d.unsure.map((x) => x.why))].map((why) => {
              const mine = d.unsure.filter((x) => x.why === why),
                names = mine.map((x) => x.name + ' on ' + x.on);
              return h(
                'li',
                { key: why },
                why + ': ' + mine.length + '. ',
                h('span', { style: { color: C.muted, overflowWrap: 'anywhere' } }, names.slice(0, 4).join(', ') + (names.length > 4 ? ' and ' + (names.length - 4) + ' others' : '') + '.'),
              );
            }),
          ),
          muted('Each one is on the page of its cluster, Volume groups. To let IT Factory know a Kubernetes cluster, add it in Security, Sources.'),
        )
      : null,
    card(
      'What is not listed',
      'soft',
      h('b', null, 'What is not listed'),
      muted(
        'Protection domains: an inactive one is normal on the cluster that receives the copies, and its delete would delete them. Also what the other site of a recovery needs, what Kubernetes or NDB finds by its name, the management network of the clusters, and the containers Prism keeps for itself.',
      ),
      reads ? null : muted('A cluster whose VMs were never read is not looked at.'),
    ),
  );
}

// The Delete of Subnets and VLANs (19:32: "it asks where you want to remove it (from which prism central or prism element)")
function GoneNets({ call, toast, done, ids }) {
  const [d, setD] = useState(null),
    [err, setErr] = useState(''),
    [on, setOn] = useState({}),
    [any, setAny] = useState(false);
  useEffect(() => {
    call('GET', '/api/itops/places?ids=' + encodeURIComponent(ids))
      .then((x) => {
        setD(x);
        setOn(Object.fromEntries(x.rows.filter((r) => !r.nVms).map((r) => ['own|' + r.id, true])));
      })
      .catch((e) => setErr(e.message));
  }, [call, ids]);
  const rows = d ? d.rows : [];
  const net = rows.filter((r) => on['own|' + r.id] && (!r.nVms || any)).map((r) => r.id),
    key = (p) => p.what + '|' + p.pc + '|' + p.id,
    may = (p) => !p.why && (p.what === 'group' ? d.accVc : d.acc), // a port group goes with the account that writes in vCenter
    items = rows.flatMap((r) => r.places.filter((p) => may(p) && on[key(p)]).map((p) => ({ what: p.what, pc: p.pc, id: p.id })));
  const body = net.length || items.length ? { items, net, anyway: any } : null;
  const look = useLook(call, 'clean', body);
  const title = rows.length === 1 ? 'Delete ' + rows[0].name : 'Delete ' + n_of(rows.length, 'subnet');
  const back = h(
    'nav',
    { 'aria-label': 'Where you are', style: { display: 'flex', flexWrap: 'wrap', gap: 8, fontSize: 15 } },
    h('a', { href: '#NetAdmin', style: { color: C.link, fontWeight: 500 } }, 'Subnets and VLANs'),
    h('span', { 'aria-hidden': true, style: { color: C.muted } }, '›'),
    h('b', { 'aria-current': 'page', style: { fontWeight: 600 } }, d ? title : 'Delete'),
  );
  if (!d) return h(React.Fragment, null, back, err ? bad(err) : wait('Looking where they are…'));
  const has = (what) => rows.some((r) => r.places.some((p) => p.what === what)),
    noAcc = [!d.acc && has('subnet') && 'Prism Central', !d.accVc && has('group') && 'vCenter'].filter(Boolean);
  const line = (k, t, hint, why, ok) =>
    h(
      'label',
      {
        key: k,
        style: {
          display: 'flex',
          gap: 12,
          alignItems: 'flex-start',
          padding: '12px 14px',
          border: '1px solid ' + (on[k] && ok ? C.blueLine : C.line),
          borderRadius: 12,
          background: ok ? '#fff' : C.tint,
        },
      },
      box(on[k] && ok, (v) => setOn({ ...on, [k]: v }), t, !ok),
      h('span', { style: { flex: 1, minWidth: 0 } }, h('b', null, t), sub(hint)),
      why ? chip(why, 'bad') : chip('Nothing uses it', 'ok'),
    );
  return h(
    React.Fragment,
    null,
    back,
    head(title, 'Choose where. Nothing is deleted where a VM still uses it.'),
    noAcc.length
      ? card(
          'The account that writes',
          'amber',
          row(
            16,
            h('p', { style: { margin: 0, flex: '1 1 420px' } }, 'To delete in ' + noAcc.join(' and in ') + ' too, choose the account that writes there first. In IT Factory it works without it.'),
            btn('Open Settings', () => open('settings')),
          ),
        )
      : null,
    rows.map((r) =>
      card(
        r.name,
        '',
        row(12, h2(r.name), mono(r.cidr), r.vlan ? chip('VLAN ' + r.vlan) : null),
        r.nVms
          ? h(
              'p',
              { style: { margin: 0 } },
              h('b', null, n_of(r.nVms, 'VM') + (r.nVms === 1 ? ' uses it: ' : ' use it: ')),
              r.vms.slice(0, 12).join(', ') + (r.nVms > 12 ? ' and ' + (r.nVms - 12) + ' others' : '') + '.',
            )
          : muted('No VM uses it.'),
        h(
          'div',
          { role: 'group', 'aria-label': 'Where to delete ' + r.name, style: { display: 'flex', flexDirection: 'column', gap: 8 } },
          line(
            'own|' + r.id,
            'IT Factory',
            'The list of Subnets and VLANs' + (r.ips ? ', with ' + n_of(r.ips, 'address', 'addresses') + ' taken in it' : ''),
            r.nVms && !any ? n_of(r.nVms, 'VM') + (r.nVms === 1 ? ' uses it' : ' use it') : r.nVms ? 'Its VMs stay' : '',
            !r.nVms || any,
          ),
          r.places.map((p) => line(key(p), p.clName || 'A cluster not in Components', p.on + (p.what === 'group' || p.name === r.name ? '' : ', under the name ' + p.name), p.why, may(p))),
        ),
        r.places.length ? null : muted('No Prism Central and no vCenter has it.', 14),
      ),
    ),
    rows.some((r) => r.nVms) ? tick('Take it off the list anyway', any, setAny, 'In IT Factory only: its VMs keep running, and IT Factory does not follow their addresses there any more.') : null,
    h(Finish, {
      call,
      toast,
      done,
      op: 'clean',
      body,
      look,
      word: 'Delete',
      red: true,
      missing: 'Choose where to delete ' + (rows.length === 1 ? 'it.' : 'them.'),
      back: () => {
        location.hash = 'NetAdmin';
      },
      side: look.p && look.p.info.kept ? card('Kept', 'soft', muted(look.p.info.kept)) : null,
    }),
  );
}

// ---------- 11. To approve
function Answer({ call, toast, done, x }) {
  const [d, setD] = useState(null),
    [typed, setTyped] = useState(''),
    [reason, setReason] = useState(''),
    [busy, setBusy] = useState(false),
    [err, setErr] = useState('');
  useEffect(() => {
    call('GET', '/api/itops/changes/' + x.id)
      .then(setD)
      .catch((e) => setErr(e.message));
  }, [call, x.id]);
  const send = async (what, body, said) => {
    setBusy(true);
    setErr('');
    try {
      done(await call('POST', '/api/itops/changes/' + x.id + '/' + what, body));
      toast(said);
      if (what === 'approve') open('change/' + x.id);
    } catch (e) {
      setErr(e.message);
      setBusy(false);
    }
  };
  if (!d) return err ? bad(err) : wait();
  const del = d.steps.some((s) => s.gate && /^Delete /.test(s.title));
  return card(
    x.title,
    'soft',
    row(
      12,
      icon(del ? 'bin' : 'two', 24, del ? C.redInk : C.ink),
      h2(x.title),
      h('span', { style: { marginLeft: 'auto', color: C.muted, fontSize: 15 } }, x.num + ' · ' + x.envs.join(', ') + ' · ' + x.whoName + ', ' + when(x.at, true)),
    ),
    x.why ? h('p', { style: { margin: 0 } }, h('span', { style: { color: C.muted } }, 'Why: '), x.why) : null,
    h(Steps, { rows: d.steps, state: true, waits: true }),
    err ? bad(err) : null,
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: '14px 28px', paddingTop: 16, borderTop: '1px solid ' + C.line } },
      h(
        'div',
        { style: { flex: '1 1 380px', display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 10 } },
        x.typed ? h('div', { style: { flex: '1 1 180px' } }, label('Type ' + x.typed + ' to approve', text(typed, setTyped))) : null,
        btn(del ? 'Approve and delete' : 'Approve', () => send('approve', { typed }, 'Approved: it runs now'), { look: del ? 'stop' : 'primary', off: busy || (x.typed && typed.trim() !== x.typed) }),
      ),
      h(
        'div',
        { style: { flex: '1 1 340px', display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 10 } },
        h('div', { style: { flex: '1 1 200px' } }, label('Why you refuse', text(reason, setReason))),
        btn('Refuse', () => send('refuse', { reason }, 'Refused'), { off: busy || reason.trim().length < 5 || !x.canRefuse }),
      ),
    ),
    x.canRefuse ? null : muted('Its first steps still run. You can approve now: it then goes on by itself.', 14),
  );
}

function ToApprove({ call, toast, done, d }) {
  const [sel, setSel] = useState('');
  const asked = d.changes.filter((x) => x.canAnswer).reverse(), // the oldest first
    mine = d.changes.filter((x) => x.waits && x.mine),
    one = asked.find((x) => x.id === sel) || asked[0];
  const line = (x, b) =>
    h(
      'li',
      { key: x.id, style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px 16px', padding: '16px 20px', border: '1px solid ' + C.line, borderRadius: 16 } },
      h(
        'span',
        { style: { flex: '1 1 420px', minWidth: 0 } },
        h('b', { style: { display: 'block', fontWeight: 600, fontSize: 17 } }, x.title),
        h('span', { style: { display: 'block' } }, x.why),
        h(
          'span',
          { style: { display: 'block', fontSize: 15, color: C.muted } },
          [x.num + (x.step > 1 ? ', step ' + x.step : ''), x.envs.join(', '), x.mine ? '' : x.whoName, when(x.at, true)].filter(Boolean).join(' · '),
        ),
      ),
      b,
    );
  const list = { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 };
  const take = async (x) => {
    try {
      done(await call('POST', '/api/itops/changes/' + x.id + '/cancel', {}));
      toast('Taken back');
    } catch (e) {
      toast(e.message);
    }
  };
  return h(
    React.Fragment,
    null,
    h2('Asked by another admin (' + asked.length + ')'),
    d.canAsk ? null : bad('The emergency account cannot approve: sign in with your own account.'),
    one ? h(Answer, { key: one.id, call, toast, done, x: one }) : muted('Nothing waits for you.'),
    asked.length > 1
      ? h(
          'ul',
          { style: list },
          asked
            .filter((x) => x !== one)
            .map((x) =>
              line(
                x,
                btn('Look', () => setSel(x.id), { aria: 'Look: ' + x.title }),
              ),
            ),
        )
      : null,
    mine.length ? h2('Asked by you (' + mine.length + ')') : null,
    mine.length
      ? h(
          'ul',
          { style: list },
          mine.map((x) => line(x, row(10, chip('Waiting', 'warn'), x.canCancel ? btn('Take it back', () => take(x), { aria: 'Take it back: ' + x.title }) : null))),
        )
      : null,
  );
}

// ---------- 12 and 14. One change: running, waiting, written or stopped
function Change({ call, toast, done, id }) {
  const [x, setX] = useState(null),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  const read = useCallback(
    () =>
      call('GET', '/api/itops/changes/' + id, undefined, true)
        .then((d) => {
          setX(d);
          return d;
        })
        .catch((e) => setErr(e.message)),
    [call, id],
  );
  const live = !!x && (x.st === 'running' || (x.st === 'wait' && !x.mine));
  useEffect(() => {
    read();
  }, [read]);
  useEffect(() => {
    if (!x || !['running', 'wait'].includes(x.st)) return undefined;
    const t = setInterval(read, x.st === 'running' ? 2000 : 15000);
    return () => clearInterval(t);
  }, [live, read, x && x.st]);
  const send = async (what, said) => {
    setBusy(true);
    try {
      const d = await call('POST', '/api/itops/changes/' + id + '/' + what, {});
      done(d);
      toast(said);
      if (d.change && d.change !== id) open('change/' + d.change);
      else await read();
    } catch (e) {
      toast(e.message);
    }
    setBusy(false);
  };
  if (err) return bad(err);
  if (!x) return wait();
  const at = x.steps[x.step - 1] || {},
    t = x.task,
    failed = at.state === 'failed',
    vms = at.vms || [];
  const about = [
    ['Asked by', x.whoName + ', ' + when(x.at, true)],
    ['Approved by', x.byName ? x.byName + (x.byAt ? ', ' + when(x.byAt, true) : '') : x.gate ? (x.waits ? 'Waiting for another admin' : 'Nobody') : 'Not needed'],
    ['Environments', x.envs.join(', ')],
    ['Written with', x.accNames.length ? words(x.accNames) + ', from the vault' : 'No account: in IT Factory only'],
    ...(x.canBack ? [['The old names', 'Kept until ' + when(x.keepUntil)]] : []),
    ['In Activity', 'One line for each step, also sent to syslog'],
  ];
  const now =
    x.st === 'running'
      ? card(
          'Now',
          'soft',
          row(
            12,
            icon('ring', 26, C.ink, 2.4),
            h2(at.title ? 'Step ' + x.step + ' of ' + x.steps.length : 'Ending'),
            vms.length > 1 ? h('span', { style: { marginLeft: 'auto', fontWeight: 600 } }, vms.filter((v) => v.ok).length + ' of ' + n_of(vms.length, 'VM')) : null,
          ),
          h(
            'div',
            {
              role: 'progressbar',
              'aria-label': 'How far it is',
              'aria-valuemin': 0,
              'aria-valuemax': 100,
              'aria-valuenow': (t && t.pct) || 0,
              style: { height: 12, borderRadius: 999, background: C.line, overflow: 'hidden' },
            },
            h('div', { style: { width: ((t && t.pct) || 3) + '%', height: '100%', borderRadius: 999, background: C.ink, transition: 'width .5s' } }),
          ),
          t
            ? h(
                'p',
                { style: { margin: 0 } },
                [at.title, at.detail, t.total ? size(t.done * GIB) + ' of ' + size(t.total * GIB) : '', t.left != null && t.left > 90 ? 'about ' + Math.round(t.left / 60) + ' minutes left' : '']
                  .filter(Boolean)
                  .join(' · '),
              )
            : null,
          row(
            16,
            btn(t && t.stop ? 'It stops after this step' : vms.length > 1 ? 'Stop after this VM' : 'Stop after this step', () => send('stop', 'It stops after what is under way'), {
              off: busy || !t || t.stop,
            }),
            h(
              'span',
              { style: { flex: '1 1 420px', color: C.muted, fontSize: 15 } },
              'You can leave this page: the IT Factory server does the work. Running tasks, at the bottom right of every page, shows how far it is.',
            ),
          ),
        )
      : x.st === 'stopped'
        ? card(
            'Stopped',
            failed ? 'red' : 'amber',
            row(12, icon('warn', 26, failed ? C.redInk : C.ink, 2), h2(failed ? 'It stopped at step ' + x.step : 'Stopped ' + (at.note ? 'during' : 'before') + ' step ' + x.step + ', as asked')),
            at.note ? h('p', { style: { margin: 0, overflowWrap: 'anywhere' } }, at.note) : null,
            muted(x.step > 1 ? 'The steps before it are written, and stay.' : 'No step before it.'),
            row(
              10,
              btn((failed ? 'Write step ' : 'Go on from step ') + x.step + (failed ? ' again' : ''), () => send('again', 'It goes on from step ' + x.step), { look: 'primary', off: busy }),
              x.canBack ? btn('Put the old names back', () => send('back', 'The old names come back'), { off: busy, ic: 'undo' }) : null,
            ),
          )
        : x.st === 'wait'
          ? card(
              'Waiting',
              'blue',
              row(
                16,
                icon('two', 28, C.blue, 2),
                h(
                  'p',
                  { style: { margin: 0, flex: '1 1 420px', color: C.blue } },
                  h('b', null, 'Step ' + x.step + ' waits for another admin.'),
                  ' Once approved, it goes on by itself: nobody has to come back here.',
                ),
                x.canAnswer ? btn('Answer it', () => open('approve'), { look: 'primary' }) : x.canCancel ? btn('Take it back', () => send('cancel', 'Taken back'), { off: busy }) : null,
              ),
            )
          : x.st === 'refused'
            ? card('Refused', 'red', h2('Refused by ' + x.byName), h('p', { style: { margin: 0 } }, x.reason))
            : x.canBack || x.canCreate
              ? card(
                  'After it',
                  'soft',
                  row(
                    12,
                    x.canBack ? btn('Put the old names back', () => send('back', 'The old names come back'), { off: busy, ic: 'undo' }) : null,
                    x.canCreate ? btn('Create it again', () => send('recreate', 'It is created again'), { off: busy, ic: 'undo' }) : null,
                    muted(x.canBack ? 'The old names are kept until ' + when(x.keepUntil) + '.' : 'Its settings are kept in this change.'),
                  ),
                )
              : null;
  return h(
    React.Fragment,
    null,
    crumbs(x.num),
    head(x.title, x.place ? 'On ' + x.place + '.' : '', null, stateChip(x)),
    now,
    x.undoBy ? muted('Put back or created again by ' + x.undoBy + '.') : null,
    cols2(
      5,
      3,
      card('Its steps', '', h2('Its steps'), h(Steps, { rows: x.steps, state: true, waits: x.waits })),
      card(
        'About it',
        '',
        h2('About it'),
        h(
          'div',
          { style: { fontSize: 15 } },
          about.map(([a, b], i) =>
            h(
              'div',
              { key: a, style: { borderTop: i ? '1px solid ' + C.line : 0, display: 'flex', flexWrap: 'wrap', gap: '2px 16px', padding: '10px 0' } },
              h('span', { style: { flex: '0 0 120px', color: C.muted } }, a),
              h('span', { style: { flex: '1 1 180px', minWidth: 0 } }, b),
            ),
          ),
        ),
        x.why ? h('p', { style: { margin: 0, fontSize: 15 } }, h('span', { style: { color: C.muted } }, 'Why: '), x.why) : null,
      ),
    ),
  );
}

// ---------- 15. Settings
const ASKS = [
  ['policy', 'A security policy for my application', 'Their VMs, and who must reach them, from what Flow logs saw. The machines of other teams come without their name.'],
  ['container', 'A storage container', 'Its name, about how much space, and on which clusters.'],
  ['copies', 'Copies for my VMs', 'How often, on which site, and if they start there after a disaster.'],
];
function Settings({ call, toast, done, d, accounts }) {
  const [acc, setAcc] = useState(d.acc),
    [accVc, setAccVc] = useState(d.accVc),
    [ap, setAp] = useState(d.approve),
    [ask, setAsk] = useState(d.ask),
    [rows, setRows] = useState(null),
    [vcRows, setVcRows] = useState(null),
    [busy, setBusy] = useState(''),
    [err, setErr] = useState('');
  const [cls, setCls] = useState([]);
  useEffect(() => {
    call('GET', '/api/itops/lists')
      .then((x) => setCls(x.clusters))
      .catch(() => {});
  }, [call]);
  const alone = !d.others.length,
    waitsOff = d.envs.filter((e) => d.approve[e] && !ap[e]);
  const test = async () => {
    setBusy('test');
    setRows(null);
    try {
      setRows((await call('POST', '/api/itops/settings/test', { acc })).rows);
    } catch (e) {
      setErr(e.message);
    }
    setBusy('');
  };
  const testVc = async () => {
    setBusy('vc');
    setVcRows(null);
    try {
      setVcRows((await call('POST', '/api/itops/settings/test', { acc: accVc, vc: true })).rows);
    } catch (e) {
      setErr(e.message);
    }
    setBusy('');
  };
  const save = async () => {
    setBusy('save');
    setErr('');
    try {
      const x = await call('PUT', '/api/itops/settings', { acc, accVc, approve: ap, ask });
      done(x);
      toast(x.change ? 'Saved. Turning the approval off waits for another admin' : 'Saved');
      open('');
    } catch (e) {
      setErr(e.message);
      setBusy('');
    }
  };
  return h(
    React.Fragment,
    null,
    crumbs('Settings'),
    head('Settings of IT operations', 'Where another admin approves, and the accounts that write in Prism Central and in vCenter.'),
    card(
      'Approval by another admin',
      '',
      row(12, icon('two', 26, C.blue, 2), h2('Approval by another admin')),
      h('p', { style: { margin: 0 } }, 'Choose for each environment what happens with a delete, a security policy moved to Enforce, VMs taken out of a policy or a plan, and a new recovery plan.'),
      table(
        'The approval of each environment',
        [
          ['Environment', 19],
          ['Its clusters', 22],
          ['What happens', 40],
          ['Set by', 19],
        ],
        d.envs.map((e) => ({
          key: e,
          cells: [
            e,
            words(cls.filter((c) => c.env === e).map((c) => c.name)) || h('span', { style: { color: C.muted } }, 'none'),
            twoWay(
              'What happens in ' + e,
              [
                ['no', 'Runs at once'],
                ['yes', 'Another admin approves'],
              ],
              ap[e] ? 'yes' : 'no',
              (v) => setAp({ ...ap, [e]: v === 'yes' }),
            ),
            d.approve[e] && d.setBy[e] ? h(React.Fragment, null, d.setBy[e][0], sub(when(d.setBy[e][1], true))) : h('span', { style: { color: C.muted } }, 'not changed'),
          ],
        })),
        760,
      ),
      muted(
        'At first, no environment needs an approval. Creating and renaming never do. A change that touches two environments needs one as soon as one of them does. What admins ask in Disaster recovery follows the same choice.',
      ),
      waitsOff.length
        ? h(
            'p',
            { role: 'status', style: { margin: 0, padding: '12px 14px', borderRadius: 12, background: C.blueBg, color: C.blue, fontSize: 15 } },
            'Turning it off in ' + words(waitsOff) + ' waits for another admin: it stays on until then.',
          )
        : null,
    ),
    cols2(
      1,
      1,
      card(
        'Which environment a change is in',
        '',
        h2('Which environment a change is in'),
        h(Checks, {
          rows: [
            ['info', 'A VM: its category Environment in Prism Central, or else its cluster'],
            ['info', 'A subnet: its environments in Network, or else its clusters'],
            ['info', 'A storage container: its cluster'],
            ['info', 'A policy or a plan: its VMs'],
          ],
        }),
      ),
      card(
        'Who approves',
        '',
        h2('Who approves'),
        h(Checks, {
          rows: [
            alone
              ? ['warn', 'No other admin has signed in since 2.5a: the approval cannot be turned on yet. Ask one to sign in once.']
              : ['ok', 'Any admin but the one who asks: ' + words(d.others.slice(0, 4)) + (d.others.length > 4 ? ' and ' + (d.others.length - 4) + ' others' : '') + '.'],
            ['info', 'The emergency account cannot approve.'],
            ['info', 'Turning the approval off again waits for another admin too.'],
            ['info', 'What users ask for still goes to a manager in IT demands, and to an admin in Disaster recovery.'],
          ],
        }),
      ),
    ),
    card(
      'The account that writes in Prism Central',
      '',
      h2('The account that writes in Prism Central'),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' } },
        h(
          'div',
          { style: { flex: '0 1 420px' } },
          label('Vault account', pick(acc, setAcc, [['', d.accUsed && !d.acc ? 'The one of Disaster recovery: ' + d.accName : 'Choose an account'], ...accounts.map((a) => [a.id, a.name])])),
        ),
        btn(busy === 'test' ? 'Trying…' : 'Test it', test, { off: !!busy || (!acc && !d.accUsed) }),
      ),
      muted(
        'An account of Prism Central that may change subnets, storage containers, VMs, categories, policies and recovery plans. It opens without approval in the vault, so IT Factory can use it by itself.',
      ),
      rows
        ? h(Checks, {
            rows: rows.length
              ? rows.map((r) => [
                  r.ok ? 'ok' : 'bad',
                  r.pc +
                    ': ' +
                    r.said +
                    (r.ok ? ' Nutanix API ' + [...new Set(Object.values(r.has).filter(Boolean))].join(', ') + ', used as ' + [...new Set(Object.values(r.use))].join(', ') + '.' : ''),
                ])
              : [['warn', 'No Prism Central has an address in Components.']],
          })
        : null,
    ),
    d.vcs
      ? card(
          'The account that writes in vCenter',
          '',
          h2('The account that writes in vCenter'),
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' } },
            h('div', { style: { flex: '0 1 420px' } }, label('Vault account for vCenter', pick(accVc, setAccVc, [['', 'None: vCenter is only read'], ...accounts.map((a) => [a.id, a.name])]))),
            btn(busy === 'vc' ? 'Trying…' : 'Test it', testVc, { off: !!busy || !accVc, aria: 'Test the account of vCenter' }),
          ),
          muted('For New subnet and Delete: the port groups. The readings keep their own read-only account. It needs three privileges, on the whole vCenter:'),
          h(Checks, {
            rows: [
              ['info', 'Host, Configuration, Network configuration: a standard vSwitch'],
              ['info', 'dvPort group, Create: a dvSwitch'],
              ['info', 'dvPort group, Delete: a dvSwitch'],
            ],
          }),
          vcRows ? h(Checks, { rows: vcRows.length ? vcRows.map((r) => [r.ok ? 'ok' : 'bad', r.pc + ': ' + r.said]) : [['warn', 'No vCenter has an address in Components.']] }) : null,
        )
      : null,
    card(
      'What people may ask for',
      '',
      h2('What people may ask for'),
      h('p', { style: { margin: 0 } }, 'In IT demands. A manager approves first, then you open the operation, filled in from what they ask. They see only their own VMs.'),
      ASKS.map(([k, t, hint]) =>
        h(
          React.Fragment,
          { key: k },
          tick(t, ask[k], (v) => setAsk({ ...ask, [k]: v }), hint),
        ),
      ),
      h(
        'div',
        { style: { maxWidth: 320 } },
        label(
          'How long it usually takes',
          text(ask.time, (v) => setAsk({ ...ask, time: v.slice(0, 40) })),
          'People read it in the form',
        ),
      ),
    ),
    err ? bad(err) : null,
    row(
      12,
      btn('Save', save, { look: 'primary', off: !!busy }),
      btn('Cancel', () => open('')),
    ),
  );
}

// ---------- the page
// What an IT demand asks, on top of the form it fills in.
const Asked = ({ ask }) =>
  card(
    'IT demand',
    'blue',
    h('p', { style: { margin: 0, color: C.blue } }, h('b', null, ask.num + ', asked by ' + ask.who + (ask.needed ? ', needed by ' + when(ask.needed) : '') + '. '), ask.why),
    ...ask.notes.map((x) => h('p', { key: x, style: { margin: 0, color: C.blue } }, 'To add by hand: ' + x + '.')),
    ask.ask.gone ? h('p', { style: { margin: 0, color: C.blue } }, n_of(ask.ask.gone, 'VM') + ' of the demand ' + (ask.ask.gone === 1 ? 'is' : 'are') + ' not in the last reading any more.') : null,
    h('p', { style: { margin: 0, color: C.blue } }, 'The form below is filled in from it. Once written, the demand is done, and ' + ask.who + ' reads it there.'),
  );

export function ItopsView({ call, toast, set, accounts }) {
  const [p, a, b] = location.hash.slice(1).split('/').map(decodeURIComponent);
  const view = p === 'Operations' ? a || '' : '';
  const [d, setD] = useState(null),
    [names, setNames] = useState(0),
    [idle, setIdle] = useState(0),
    [ask, setAsk] = useState(undefined),
    [err, setErr] = useState('');
  const demand = ['policy', 'container', 'protect'].includes(view) ? b || '' : '';
  const done = useCallback(
    (x) => {
      if (x && x.itops) setD(x.itops);
      if (x && x.state) set(x.state);
    },
    [set],
  );
  useEffect(() => {
    call('GET', '/api/itops')
      .then(setD)
      .catch((e) => setErr(e.message));
    if (!view) {
      call('GET', '/api/itops/names')
        .then((x) => setNames(x.nSubnets + x.nContainers))
        .catch(() => {});
      call('GET', '/api/itops/unused')
        .then((x) => setIdle(x.rows.length))
        .catch(() => {});
    }
  }, [call, view]);
  const busy = !!d && d.changes.some((x) => x.st === 'running');
  useEffect(() => {
    if (view && view !== 'approve') return undefined;
    const t = setInterval(() => call('GET', '/api/itops', undefined, true).then(setD, () => {}), busy ? 4000 : 30000);
    return () => clearInterval(t);
  }, [busy, view, call]);
  useEffect(() => {
    if (!demand) setAsk(null);
    else
      call('GET', '/api/itops/asked/' + demand)
        .then(setAsk)
        .catch((e) => {
          toast(e.message);
          setAsk(null);
        });
  }, [demand, call, toast]);
  const wrap = (...kids) => h('div', { style: { display: 'flex', flexDirection: 'column', gap: 22 } }, ...kids);
  if (err) return wrap(bad(err));
  if (!d || (demand && ask === undefined)) return wrap(wait());
  const o = { call, toast, done };
  const VIEWS = {
    names: Names,
    boxes: Names,
    subnet: NewSubnet,
    container: NewContainer,
    policy: NewPolicy,
    protect: NewProtection,
    enforce: Enforce,
    out: TakeOut,
    delete: Delete,
    clean: Clean,
    nets: GoneNets,
  };
  if (view === 'change' && b) return wrap(h(Change, { key: b, ...o, id: b }));
  if (view === 'settings') return wrap(h(Settings, { ...o, d, accounts }));
  if (view === 'nets' && b) return wrap(h(GoneNets, { key: b, ...o, ids: b })); // 2.5d: in IT Factory, it works without the account that writes
  if (VIEWS[view] && view !== 'nets' && d.accUsed)
    return wrap(
      ask && ask.num ? h(Asked, { ask }) : null,
      h(VIEWS[view], {
        key: view + demand + (view === 'clean' ? b || '' : ''),
        ...o,
        boxes: view === 'boxes',
        first: view === 'clean' ? b || '' : '',
        demand: ask ? demand : '',
        ask: (ask && ask.ask) || null,
      }),
    );
  const n = d.toApprove;
  return wrap(
    head(
      'IT operations',
      'Create, rename and delete in your Prism Centrals, and port groups in your vCenters. Each change is checked first, written step by step, and kept in Activity.',
      h(
        'div',
        { style: { display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 6 } },
        btn('Settings', () => open('settings')),
        d.accName ? muted('Writes with ' + d.accName + (d.accVcName ? ', and ' + d.accVcName + ' in vCenter' : ''), 14) : null,
      ),
    ),
    tabs(
      'Views',
      [
        ['ops', 'Operations', '#Operations'],
        ['approve', 'To approve (' + n + ')', '#Operations/approve'],
      ],
      view === 'approve' ? 'approve' : 'ops',
    ),
    view === 'approve' ? h(ToApprove, { ...o, d }) : h(Home, { d, names, idle }),
  );
}
