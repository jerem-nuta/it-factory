import { errorText } from './core/words';
import { Fragment } from 'react';
// 2.5a: Administration, IT operations: the workflows that change Prism Central, as the fifteen screens of the sample of 18 December.
// Addresses: #Operations, #Operations/names, /boxes, /subnet, /container, /policy, /protect, /enforce, /out, /delete, /approve,
// /settings, /change/<id>. A form asks the server what it would write (POST /api/itops/look) each time it is complete and still for a
// moment; nothing is written before its last button (POST /api/itops/changes). The server decides everything again at that moment.
import React from 'react';
import { ADMIN as C, GIB, TIB, icon, n_of, size, when, words, kit } from './kit';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { Store } from './core/store';
import type { JSX } from 'react';

export interface KeptKept {
  p: any;
  err: string;
  busy: boolean;
}
export interface DKept2 {
  d: any;
  err: string;
}
export interface FKept {
  name: any;
  value: string;
  pc: any;
  also: any;
  within: string;
  out: string;
}

const h = React.createElement;
const { useState, useEffect, useRef, useCallback } = React;
const { BOX, Checks, Steps, bad, box, btn, card, chip, cols2, h2, head, label, mono, muted, numH2, pick, radio, row, sub, table, tabs, text, tick, two, twoWay, wait } = kit(C);
const crumbs = (last: string) => (
  <nav aria-label="Where you are" style={{ display: 'flex', flexWrap: 'wrap', gap: 8, fontSize: 15 }}>
    <a href="#Operations" style={{ color: C.link, fontWeight: 500 }}>
      IT operations
    </a>
    <span aria-hidden style={{ color: C.muted }}>
      ›
    </span>
    <b aria-current="page" style={{ fontWeight: 600 }}>
      {last}
    </b>
  </nav>
);
const open = (k: string) => {
  location.hash = 'Operations' + (k ? '/' + k : '');
};
const chg = (id: string) => '#Operations/change/' + id;

// What an operation would write, asked each time the form is complete and still for a moment. body: null while something is missing.
function useLook(call: any, op: string, body: any) {
  const [s, set] = useState<KeptKept>({ p: null, err: '', busy: false });
  const n = useRef(0),
    key = body ? JSON.stringify(body) : '';
  const ask = useCallback(
    async (b: any) => {
      const me = ++n.current;
      set((x) => ({ ...x, busy: true, err: '' }));
      try {
        const p = await call('POST', '/api/itops/look', { op, ...b });
        if (me === n.current) set({ p, err: '', busy: false });
      } catch (e: any) {
        if (me === n.current) set((x) => ({ p: e.data && e.data.more ? x.p : null, err: errorText(e), busy: false }));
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
function Finish({
  call,
  toast,
  done,
  op,
  body,
  look,
  word,
  missing,
  red,
  side,
  demand,
  back,
}: {
  call: any;
  toast: any;
  done: any;
  op: any;
  body: any;
  look: { again: () => '' | Promise<void>; p: null; err: string; busy: boolean };
  word: string;
  missing: string;
  red?: boolean;
  side?: null | JSX.Element;
  demand?: any;
  back?: () => void;
}) {
  const leave = back || (() => open('')),
    them = look.p && (look.p as any).info && (look.p as any).info.many ? 'them' : 'it';
  const [why, setWhy] = useState(''),
    [typed, setTyped] = useState(''),
    [busy, setBusy] = useState(false),
    [err, setErr] = useState('');
  const p: any = look.p;
  const send = async () => {
    setBusy(true);
    setErr('');
    try {
      const d = await call('POST', '/api/itops/changes', { op, ...body, why, typed, demand: demand || '' });
      done(d);
      toast(p && p.gate ? 'Asked: another admin approves it' : 'It runs: you can leave this page');
      open('change/' + d.change);
    } catch (e) {
      setErr(errorText(e));
      setBusy(false);
      if ((e as any).status === 409) look.again();
    }
  };
  if (!body) return missing ? card('Next', 'soft', muted(missing)) : null;
  if (!p)
    return (
      <>
        {look.busy ? card('Checked', 'soft', wait('Asking the clusters what they have now…')) : null}
        {look.err ? bad(look.err) : null}
      </>
    );
  const stop = p.errors.length > 0,
    who = p.others.length ? p.others[0] + (p.others.length > 1 ? ' or ' + n_of(p.others.length - 1, 'other') : '') : '';
  const left = p.steps.length
    ? card('What IT Factory will write', '', h2('What IT Factory will write'), <Steps rows={p.steps} />)
    : stop
      ? null
      : card('Nothing to write', 'soft', muted('Nothing to write: it is there already.'));
  const right = (
    <>
      {side || null}
      {card(
        'Checked',
        '',
        row(12, h2('Checked at ' + when(p.at)), look.busy ? muted('Checking again…', 14) : btn('Check again', look.again, { small: true })),
        <Checks rows={p.checks} />,
        p.accBad ? btn('Choose another account', () => open('settings'), { look: 'primary' }) : null,
      )}
    </>
  );
  const reason = label(
    'Why',
    <textarea aria-label="Why" value={why} onChange={(e) => setWhy(e.target.value)} rows={3} style={{ ...BOX, minHeight: 84, padding: '12px 14px', resize: 'vertical' } as any} />,
    p.gate ? 'The admin who approves reads it.' : 'Kept in the change and in Activity.',
  );
  const off = busy || stop || !p.steps.length || look.busy || (p.gate && (why.trim().length < 5 || !p.others.length)) || (p.typed && typed.trim() !== p.typed);
  return (
    <>
      {left ? cols2(3, 2, left, right) : right}
      {look.err ? bad(look.err) : null}
      {err ? bad(err) : null}
      {p.steps.length && !stop
        ? card(
            'Last step',
            p.typed || red ? 'red' : '',
            p.gate || p.typed || red ? <div>{reason}</div> : null,
            p.typed ? (
              <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 10 }}>
                <div style={{ flex: '0 1 280px' }}>{label('Type ' + p.typed + ' to delete ' + them, text(typed, setTyped))}</div>
                {btn('Delete ' + them + ' now', send, { look: 'stop', off })}
                {btn('Cancel', leave)}
              </div>
            ) : (
              row(
                12,
                btn(p.gate ? 'Ask another admin' : word, send, { look: 'primary', off, ic: p.gate ? 'two' : undefined }),
                btn('Cancel', leave),
                p.gate ? (
                  <span style={{ flex: '1 1 300px', color: p.others.length ? C.muted : C.redInk, fontSize: 15 }}>
                    {p.others.length ? 'In ' + words(p.gateIn) + ', another admin approves: ' + who + '. You cannot.' : 'No other admin has signed in yet: nobody can approve it.'}
                  </span>
                ) : (
                  chip('Runs at once')
                ),
              )
            ),
            p.typed ? muted('IT Factory looks once more just before: what something uses meanwhile is not deleted.', 14) : null,
          )
        : null}
    </>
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
const stateChip = (x: any) =>
  x.st === 'done' && x.left
    ? chip(x.left === x.n ? 'Failed' : x.left + ' of ' + x.n + ' failed', 'bad') // 2.6b: it said Written
    : x.st === 'done'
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

// 2.6b: why a change has no environment: it comes from the VMs of a policy or a plan, and from the cluster of the rest
const NO_VM = 'No environment: no VM is concerned, or its cluster has none',
  NO_ENV: Record<string, string> = { clean: NO_VM, delete: NO_VM, enforce: NO_VM, out: NO_VM, policy: NO_VM, protect: NO_VM };

// 2.6b: the account a change goes on with, when it is not the one it began with
const withNow = (x: { accNow?: string[]; accNames: string[] }) => (x.accNow && x.accNow.length && x.accNow.join() !== x.accNames.join() ? ' It goes on with ' + words(x.accNow) + '.' : '');

// 2.6b (Jerem, 20 December 2026, 20:22: "it used the read only account"): the account chosen has only a viewer role
const onlyReads = (d: { accName: string; accReads: { pc: string; roles: string[] }[] }) =>
  card(
    'The account only reads',
    'red',
    row(
      16,
      icon('warn', 26, C.redInk, 2),
      <p style={{ margin: 0, flex: '1 1 420px' }}>
        <b>{d.accName + ' only reads on ' + words(d.accReads.map((r) => r.pc)) + '.'}</b>
        {' Its role there is ' + words([...new Set(d.accReads.flatMap((r) => r.roles))]) + '. Nothing can be written there: choose an account with the role Prism Admin.'}
      </p>,
      btn('Choose another account', () => open('settings'), { look: 'primary' }),
    ),
  );

function Home({ d, names, idle }: { d: any; names: number; idle: number }) {
  const [f, setF] = useState('all');
  const on = d.envs.filter((e: any) => d.approve[e]),
    off = d.envs.filter((e: any) => !d.approve[e]),
    wh = 'Approval in ' + words(on);
  const tag = (k: string) =>
    k === 'gate'
      ? on.length
        ? two(wh)
        : chip('Runs at once')
      : k === 'plan'
        ? on.length
          ? row(8, chip('Policy: at once'), two('Plan: approval in ' + words(on)))
          : chip('Runs at once')
        : chip(k || 'Runs at once');
  const is: any = { all: () => true, running: (x: any) => x.st === 'running', wait: (x: any) => x.waits, stopped: (x: any) => x.st === 'stopped' || x.left > 0, mine: (x: any) => x.mine };
  const count = (k: string) => d.changes.filter(is[k]).length;
  const rows = d.changes.filter(is[f]);
  return (
    <>
      {d.accReads && d.accReads.length ? onlyReads(d) : null}
      {d.accUsed
        ? null
        : card(
            'The account that writes',
            'amber',
            row(
              16,
              <p style={{ margin: 0, flex: '1 1 420px' }}>
                <b>Choose the account that writes first.</b>
                {' A vault account that may change Prism Central, and that opens without approval.'}
              </p>,
              btn('Open Settings', () => open('settings'), { look: 'primary' }),
            ),
          )}
      <p style={{ margin: 0 }}>
        {'Start opens the operation: you fill it in, and IT Factory shows each step it will write. '}
        <b>Nothing is written before its last button.</b>
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(250px, 100%), 1fr))', gap: 14 }}>
        {FLOWS.map(([k, ic, t, txt, g]) => (
          <section key={k} aria-label={t} style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 18, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff' }}>
            {row(
              12,
              <span
                style={{
                  width: 42,
                  height: 42,
                  flex: 'none',
                  borderRadius: 12,
                  background: C.soft,
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                {icon(ic, 22, C.ink)}
              </span>,
              <b style={{ fontSize: 18, fontWeight: 650, lineHeight: 1.25, flex: '1 1 120px' }}>{t}</b>,
            )}
            <span style={{ fontSize: 15, color: C.muted }}>{txt}</span>
            <span style={{ marginTop: 'auto', paddingTop: 4 }}>
              {k === 'names' && names ? chip(names === 1 ? '1 name differs' : names + ' names differ', 'warn') : k === 'clean' && idle ? chip(idle + ' not used', 'warn') : tag(g)}
            </span>
            <span style={{ display: 'flex', paddingTop: 6 }}>{btn('Start', () => open(k), { small: true, aria: 'Start: ' + t, off: !d.accUsed })}</span>
          </section>
        ))}
      </div>
      {card(
        'Approval',
        'blue',
        row(
          16,
          icon('two', 28, C.blue, 2),
          <p style={{ margin: 0, flex: '1 1 480px', color: C.blue }}>
            {on.length
              ? [
                  <b key={1}>{'In ' + words(on) + ', another admin approves'}</b>,
                  ' a delete, a security policy moved to Enforce, VMs taken out of a policy or a plan, and a new recovery plan.' +
                    (off.length ? ' Elsewhere they run at once.' : '') +
                    ' Creating and renaming always run at once, after their check. ',
                ]
              : [<b key={1}>No environment needs an approval.</b>, ' Everything runs at once, after its check. ']}
            <a href="#Operations/settings" style={{ color: C.blue, fontWeight: 600 }}>
              Change it in Settings
            </a>
          </p>,
        ),
      )}
      {row(
        18,
        h2('Changes'),
        twoWay(
          'Which changes',
          [
            ['all', 'All'],
            ['running', 'Running (' + count('running') + ')'],
            ['wait', 'Waiting (' + count('wait') + ')'],
            ['stopped', 'Failed or stopped (' + count('stopped') + ')'],
            ['mine', 'Mine'],
          ],
          f,
          setF,
        ),
      )}
      {rows.length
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
            rows.map((x: any) => ({
              key: x.id,
              cells: [
                <>
                  <a href={chg(x.id)} style={{ color: C.link, fontWeight: 600 }}>
                    {x.title}
                  </a>
                  {sub(x.num)}
                </>,
                <>
                  {x.place}
                  {sub(x.envs.join(', '))}
                </>,
                x.whoName,
                x.byName ? x.byName : <span style={{ color: C.muted }}>{x.gate ? x.canAnswer ? <b style={{ color: C.ink }}>you</b> : x.waits ? 'another admin' : 'nobody' : 'not needed'}</span>,
                stateChip(x),
                when(x.at),
              ],
            })),
            860,
          )
        : muted(f === 'all' ? 'No change yet.' : 'None.')}
    </>
  );
}

// ---------- 2 and 3. Same name on every cluster (2.5d; it was Reconcile names. Jerem, 18 December 19:50: "I don't understand this : Reconcile names")
function Names({ call, toast, done, boxes }: { call: any; toast: any; done: any; boxes: any }) {
  const [d, setD] = useState<any>(null),
    [err, setErr] = useState(''),
    [all, setAll] = useState('diff'),
    [q, setQ] = useState(''),
    [on, setOn] = useState<any>({}),
    [keep, setKeep] = useState<any>({}),
    [other, setOther] = useState<any>({}),
    [busy, setBusy] = useState(false);
  const here = useRef(true);
  // what the last readings say; while a Prism Central is being read, again every 2 seconds, until it is done
  const read = useCallback(
    async (fresh: boolean) => {
      for (let n = 0; n < 900; n += 1) {
        const x = await call('GET', '/api/itops/names');
        if (!here.current) return;
        if (!x.reading || (n === 0 && !fresh)) {
          setD(x);
          setKeep((k: any) => ({ ...Object.fromEntries(x.subnets.map((r: any) => [r.key, r.keep])), ...(fresh ? {} : k) }));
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
      .catch((e: any) => setErr(e.message))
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
      toast(errorText(e));
    }
    if (here.current) setBusy(false);
  };
  const nameOf = (r: any) => (keep[r.key] === '\u0000' ? (other[r.key] || '').trim() : keep[r.key]);
  const picks = !d
    ? []
    : d.subnets
        .filter((r: any) => on[r.key] && nameOf(r))
        .flatMap((r: any) => Object.values(r.cells).flatMap((xs) => (xs as any).filter((x: any) => x.name !== nameOf(r)).map((x: any) => ({ pc: x.pc, id: x.id, new: nameOf(r) }))));
  const body = picks.length ? { pick: picks } : null;
  const look = useLook(call, 'names', boxes ? null : body);
  if (err) return bad(err);
  if (!d) return wait();
  const top = (
    <>
      {crumbs('Same name on every cluster')}
      {head(
        'Same name on every cluster',
        'The same network, or the same storage container, can have another name on each cluster. Here you give it one name on all of them.',
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 6 }}>
          {btn(busy ? 'Reading\u2026' : 'Read now', again, { off: busy })}
          {muted(d.read.map((r: any) => r.pc + (r.at ? ' read ' + when(r.at) : ' never read')).join(', '), 14)}
        </div>,
      )}
      {card(
        'Why',
        'soft',
        <p style={{ margin: 0 }}>
          <b>{'Example: '}</b>
          {'VLAN 141 is '}
          {mono('prod-web')}
          {' on one cluster, '}
          {mono('VLAN141')}
          {' on the second and '}
          {mono('Prod_Web')}
          {' on the third. It is one network.'}
        </p>,
        muted(
          'A recovery plan finds a network by its name, and the copy of a disk goes to the container of the same name. With another name there, a VM can start without its network. Only the name changes: the VMs keep running.',
        ),
        // 2.5d (Jerem, 18 December 19:51): "for some environments, renaming is not possible or possible but not supported (example nkp use subnet names and not UUID)"
        muted('NKP and NDB find a network by its name too: where they use one, its name stays, and the other clusters can take it. A line can also be left as it is.'),
      )}
      {tabs(
        'What to name',
        [
          ['subnets', 'Subnets (' + d.nSubnets + ')', '#Operations/names'],
          ['boxes', 'Storage containers (' + d.nContainers + ')', '#Operations/boxes'],
        ],
        boxes ? 'boxes' : 'subnets',
      )}
    </>
  );
  if (!d.clusters.length)
    return (
      <>
        {top}
        {muted('No AHV cluster was read from a Prism Central yet: Administration, Components, Versions from Prism.')}
      </>
    );
  const setLock = async (key: string, why: string, yes: boolean) => {
    try {
      const x = await call('PUT', '/api/itops/names/lock', { key, why, on: yes });
      setD((o: any) => ({ ...x, reading: o.reading }));
      setOn((o: any) => ({ ...o, [key]: false }));
      toast(yes ? 'Left as it is: it is not in the list any more' : 'Its rename is allowed again');
    } catch (e) {
      toast(errorText(e));
    }
  };
  if (boxes)
    return (
      <>
        {top}
        <Boxes call={call} toast={toast} done={done} d={d} setLock={setLock} />
      </>
    );
  const w = q.trim().toLowerCase();
  const kept = d.subnets.filter((r: any) => r.many && !r.differs);
  const rows = d.subnets.filter(
    (r: any) =>
      (all === 'all' || (all === 'kept' ? r.many && !r.differs : r.differs)) &&
      (!w || [r.vlan, r.cidr, ...r.names, ...d.clusters.filter((c: any) => r.cells[c.id]).map((c: any) => c.name)].join(' ').toLowerCase().includes(w)),
  );
  const cell = (r: any, c: any) => {
    const xs = r.cells[c.id];
    if (!xs)
      return (
        <span style={{ color: C.muted }} aria-label="not there">
          –
        </span>
      );
    const by = (x: any) => (x.by.length ? sub(words(x.by) + ': its name stays') : null); // 2.5d: NKP finds it by its name
    return xs.map((x: any) =>
      x.name === nameOf(r) || r.lock || r.stuck ? (
        <span key={x.id}>
          <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            {r.lock || r.stuck ? null : icon('check', 17, '#0b7a4b', 2.4)}
            {x.name}
          </span>
          {by(x)}
        </span>
      ) : (
        <span key={x.id}>
          <span style={{ display: 'inline-block', padding: '1px 9px', borderRadius: 8, background: C.amberBg, color: C.amber, fontWeight: 600 }}>{x.name}</span>
          {on[r.key] && nameOf(r) ? sub('becomes ' + nameOf(r)) : null}
          {by(x)}
        </span>
      ),
    );
  };
  return (
    <>
      {top}
      {row(
        12,
        <div style={{ flex: '1 1 320px' }}>
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            aria-label="Find a VLAN or a name"
            placeholder="VLAN, range, name or cluster"
            style={{ ...BOX, background: C.soft, borderColor: 'transparent' } as any}
          />
        </div>,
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
      )}
      {rows.length
        ? table(
            'VLANs and their name on each cluster',
            [
              ['', 4],
              ['VLAN', 14],
              ['Name to keep', 20],
              ...d.clusters.map((c: any) => [
                <>
                  {c.name}
                  {sub(c.env + (c.place ? ' · ' + c.place.split(' · ').pop() : ''))}
                </>,
                0,
              ]),
            ],
            rows.map((r: any) => ({
              key: r.key,
              name: 1,
              cells: [
                box(on[r.key] && !r.lock && !r.stuck, (v) => setOn({ ...on, [r.key]: v }), 'Rename VLAN ' + r.vlan, !!r.lock || !!r.stuck || !r.many),
                <>
                  {mono(r.vlan)}
                  {sub(r.cidr || 'no range')}
                </>,
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6, alignItems: 'flex-start' }}>
                  {r.lock ? (
                    <Left lock={r.lock} allow={() => setLock(r.key, '', false)} />
                  ) : r.stuck ? (
                    muted(r.stuck, 14)
                  ) : r.only ? (
                    <span>
                      <b>{r.only}</b>
                      {sub('the only name possible: a tool finds it by this name')}
                    </span>
                  ) : r.many ? (
                    pick(
                      keep[r.key],
                      (v) => {
                        setKeep({ ...keep, [r.key]: v });
                        setOn({ ...on, [r.key]: true });
                      },
                      [...r.names.map((n: any) => [n, n + (n === r.inNetwork ? ' (in Network)' : '')]), ['\u0000', 'Another name…']],
                      { aria: 'Name to keep for VLAN ' + r.vlan, small: true, bold: true },
                    )
                  ) : (
                    <b>{r.names[0]}</b>
                  )}
                  {keep[r.key] === '\u0000' && !r.lock && !r.stuck && !r.only
                    ? text(other[r.key] || '', (v) => setOther({ ...other, [r.key]: v }), { aria: 'Another name for VLAN ' + r.vlan, small: true })
                    : null}
                  {r.many && !r.lock && !r.stuck ? <Leave what={'VLAN ' + r.vlan} save={(why: string) => setLock(r.key, why, true)} /> : null}
                </div>,
                ...d.clusters.map((c: any) => cell(r, c)),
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
          )}
      {muted('A port group of an ESXi cluster lives in vCenter: rename it there.')}
      <Finish call={call} toast={toast} done={done} op="names" body={body} look={look} word={'Rename ' + n_of(picks.length, 'subnet')} missing={d.nSubnets ? 'Tick the VLANs to rename.' : ''} />
      {body ? muted('The old names are kept for 30 days: one click puts them back.') : null}
    </>
  );
}

// 2.5d (Jerem, 18 December 19:51: "for some environments, renaming is not possible or possible but not supported (example nkp use subnet names
// and not UUID)"): a line whose names stay as they are, with the reason
function Left({ lock, allow }: { lock: any; allow: () => Promise<void> }) {
  return (
    <>
      <span>
        <b>Do not rename</b>
        {lock.why ? sub(lock.why) : null}
        {sub(lock.by + ', ' + when(lock.at))}
      </span>
      {btn('Allow it again', allow, { small: true })}
    </>
  );
}
function Leave({ what, save }: { what: string; save: any }) {
  const [open_, setOpen] = useState(false),
    [why, setWhy] = useState('');
  if (!open_)
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={'Leave the names of ' + what + ' as they are'}
        style={{
          border: 0,
          background: 'transparent',
          padding: 0,
          font: 'inherit',
          fontSize: 14,
          color: C.link,
          textDecoration: 'underline',
          cursor: 'pointer',
        }}
      >
        Leave as they are
      </button>
    );
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {text(why, setWhy, { aria: 'Why the names of ' + what + ' stay', small: true, ph: 'Why: Terraform, a script…' })}
      {row(
        8,
        btn('Do not rename', () => save(why), { small: true }),
        btn('Cancel', () => setOpen(false), { small: true }),
      )}
    </div>
  );
}

function Boxes({ call, toast, done, d, setLock }: { call: any; toast: any; done: any; d: any; setLock: any }) {
  const guess = () => {
    const miss = d.containers.flatMap((b: any) => b.missing.map((m: any) => [m.cl, b.name]))[0];
    if (!miss) return ['', ''];
    const here = d.containers.filter((b: any) => b.cells[miss[0]] && Object.keys(b.cells).length === 1).sort((a: any, b: any) => b.cells[miss[0]].vms - a.cells[miss[0]].vms)[0];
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
  const opts = d.clusters.flatMap((c: any) =>
    d.containers.filter((b: any) => b.cells[c.id] && b.cells[c.id].id).map((b: any) => [c.id + '|' + b.cells[c.id].id, b.name + ' on ' + c.name + ' (' + n_of(b.cells[c.id].vms, 'VM') + ')']),
  );
  const vms = (look.p && look.p.info && look.p.info.vms) || [];
  return (
    <>
      {card(
        'Why a new container',
        'soft',
        row(
          16,
          icon('info', 26, C.ink, 1.9),
          <p style={{ margin: 0, flex: '1 1 480px' }}>
            <b>Prism Central cannot rename a container on an AHV cluster.</b>
            {
              ' So IT Factory makes one with the right name, moves the disks of the VMs into it, then deletes the old one. The names matter for the copies: replication needs a container of the same name on both clusters.'
            }
          </p>,
        ),
      )}
      {table(
        'Storage containers and the clusters they are on',
        [
          ['Container', 28],
          ...d.clusters.map((c: any) => [
            <>
              {c.name}
              {sub(c.env)}
            </>,
            0,
          ]),
        ],
        d.containers.map((b: any) => ({
          key: b.name,
          cells: [
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'flex-start', fontWeight: 400 }}>
              <b>{b.name}</b>
              {b.lock ? (
                <Left lock={b.lock} allow={() => setLock('ctr|' + b.name, '', false)} />
              ) : (
                <Leave what={'the container ' + b.name} save={(why: string) => setLock('ctr|' + b.name, why, true)} />
              )}
            </div>,
            ...d.clusters.map((c: any) => {
              const x = b.cells[c.id],
                m = b.missing.find((y: any) => y.cl === c.id);
              if (x)
                return (
                  <>
                    {n_of(x.vms, 'VM')}
                    {sub(x.bytes ? size(x.bytes) : 'empty of VM disks')}
                    {x.by.length ? sub(words(x.by) + ': it stays') : null}
                  </>
                );
              return m ? (
                <>
                  {chip('Missing', 'warn')}
                  {sub(m.policy + ' copies ' + n_of(m.vms, 'VM') + ' there')}
                </>
              ) : (
                <span style={{ color: C.muted }} aria-label="not there">
                  –
                </span>
              );
            }),
          ],
        })),
        320 + 150 * d.clusters.length,
      )}
      {card(
        'What to replace',
        '',
        h2('What to replace'),
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
          {label('This container', pick(from, setFrom, [['', 'Choose a container'], ...opts]), '', 340)}
          {label('Becomes', text(to, setTo), 'The name it has on the other cluster', 240)}
        </div>,
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
          {radio('ctr', 'Create it, and move the disks', 'One VM at a time, while they run.', what === 'all', () => setWhat('all'))}
          {radio('ctr', 'Only create it', 'This alone is enough for a protection policy to find its container.', what === 'only', () => setWhat('only'))}
        </div>,
        what === 'all'
          ? tick('Leave the protected VMs where they are', leave, setLeave, 'Nutanix does not move the disks of a protected VM: otherwise each leaves its policy for the time of its move.')
          : null,
        what === 'all' ? tick('Delete the old container once it is empty', del, setDel) : null,
      )}
      <Finish
        call={call}
        toast={toast}
        done={done}
        op="ctrmove"
        body={body}
        look={look}
        word={what === 'only' ? 'Create it' : 'Start'}
        missing="Choose the container to replace, and its new name."
        side={
          vms.length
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
                  vms.slice(0, 8).map((v: any) => ({ cells: [v[0], v[1] + ' GiB', v[2] || <span style={{ color: C.muted }}>–</span>] })),
                  300,
                ),
                vms.length > 8 ? muted('And ' + (vms.length - 8) + ' others.') : null,
              )
            : null
        }
      />
    </>
  );
}

// ---------- the lists the forms offer, read once
function useLists(call: any) {
  const [d, setD] = useState<DKept2>({ d: null, err: '' });
  useEffect(() => {
    call('GET', '/api/itops/lists')
      .then((x: any) => setD({ d: x, err: '' }))
      .catch((e: any) => setD({ d: null, err: e.message }));
  }, [call]);
  return d;
}
const place = (c: any) => [c.kind.replace(' cluster', ''), c.place ? c.place.split(' · ').pop() : '', c.pcName].filter(Boolean).join(' · ');

// ---------- 4. New subnet
// Written again in 2.5d after Jerem's test of 18 December (20:40 to 20:45): the limit of the VLAN, the virtual switches listed as soon as the
// page opens, one switch on every cluster in one click ("I need to add them in vs1"), the switches of vCenter (standard vSwitch and dvSwitch),
// no range without IPAM, and the options for VPCs, as the window Create Subnet of Prism Central.
const num = (ip: string) => ip.split('.').reduce((a, b) => a * 256 + Number(b), 0);
const ipOf = (n: number) => [24, 16, 8, 0].map((k) => Math.floor(n / 2 ** k) % 256).join('.');
const isIp = (t: string) => /^(\d{1,3}\.){3}\d{1,3}$/.test(t) && t.split('.').every((x) => Number(x) < 256);
const rangeOf = (t: string) => {
  const m = /^((?:\d{1,3}\.){3}\d{1,3})\/(\d{1,2})$/.exec((t || '').trim());
  if (!m || !isIp(m[1]) || Number(m[2]) < 16 || Number(m[2]) > 30) return null;
  const n = 2 ** (32 - Number(m[2])),
    lo = Math.floor(num(m[1]) / n) * n;
  return { lo, hi: lo + n - 1, n, text: ipOf(lo) + '/' + m[2] };
};
const red = (t: string) => (
  <span role="alert" style={{ color: C.redInk, fontWeight: 600 }}>
    {t}
  </span>
);
const swName = (x: any) =>
  x.kind === 'ahv'
    ? x.name + (x.default ? ' (default)' : '')
    : x.name + (x.kind === 'standard' ? ', standard vSwitch' : ', dvSwitch') + (x.on < x.of ? ', on ' + x.on + ' of ' + n_of(x.of, 'host') : x.out ? '' : ', no network card');

function NewSubnet({ call, toast, done, demand }: { call: any; toast: any; done: any; demand: any }) {
  const { d, err } = useLists(call);
  const [sw, setSw] = useState<any>(null), // the virtual switches of every cluster, asked as soon as the page opens
    [swErr, setSwErr] = useState('');
  const [f, setF] = useState({
      name: '',
      vlan: '',
      long: false,
      cidr: '',
      gw: '',
      ns: '',
      who: 'admins',
      ipam: true,
      stretched: true,
      ext: false,
      nat: true,
      adv: '',
    }),
    [on, setOn] = useState<any>({}),
    [pool, setPool] = useState<any>({}),
    [vs, setVs] = useState<any>({});
  useEffect(() => {
    call('GET', '/api/itops/switches')
      .then(setSw)
      .catch((e: any) => setSwErr(e.message));
  }, [call]);
  const put = (k: string) => (v: boolean) => setF((x) => ({ ...x, [k]: v }));
  const ipam = f.ipam || f.ext,
    r = rangeOf(f.cidr),
    vlan = f.vlan === '' ? -1 : Number(f.vlan),
    gwIn = isIp(f.gw.trim()) && r && num(f.gw.trim()) > r.lo && num(f.gw.trim()) < r.hi;
  const of = (c: any) => (sw && sw.clusters[c.id]) || { switches: [], err: '' };
  const rows = [
    ...(d ? d.clusters.filter((c: any) => c.ahv) : []).map((c: any) => ({ id: c.id, name: c.name, env: c.env, ahv: true, at: place(c) })),
    ...((sw && sw.vmware) || []).map((c: any) => ({
      id: c.id,
      name: c.name,
      env: c.env,
      ahv: false,
      vc: c.vc,
      at: [c.kind === 'VMware cluster' ? 'VMware' : 'ESXi on Nutanix', c.vcName && 'vCenter ' + c.vcName, c.hosts ? n_of(c.hosts, 'host') : ''].filter(Boolean).join(' · '),
    })),
  ];
  const can = (c: any) => c.ahv || (!f.ext && !!c.vc && of(c).switches.length > 0);
  const choice = (c: any) => vs[c.id] || (of(c).switches.find((x: any) => x.default) || of(c).switches[0] || { id: '' }).id;
  const picked = rows.filter((c: any) => on[c.id] && can(c)),
    ahv = picked.filter((c: any) => c.ahv);
  // each switch name, with the clusters that have it: one click ticks them all
  const all = new Map();
  rows.forEach((c: any) => can(c) && of(c).switches.forEach((x: any) => (c.ahv || x.on === x.of) && all.set(x.name, [...(all.get(x.name) || []), [c, x]])));
  const many = [...all].filter(([, list]: any) => list.length > 1); // one that a single cluster has is chosen on its own row
  const isAll = (list: any) => list.every(([c, x]: any) => on[c.id] && choice(c) === x.id);
  const takeAll = (list: any) => {
    const off = isAll(list);
    setOn({ ...on, ...Object.fromEntries(list.map(([c]: any) => [c.id, !off])) });
    if (!off) setVs({ ...vs, ...Object.fromEntries(list.map(([c, x]: any) => [c.id, x.id])) });
  };
  // the pools proposed: the range from its tenth address, shared between the AHV clusters ticked
  const proposed = (c: any) => {
    if (!r || r.n < 8) return ['', ''];
    const shared = f.stretched || f.ext,
      from = r.lo + (r.n >= 32 ? 10 : 2),
      last = r.hi - 1,
      each = Math.max(1, Math.floor((last - from + 1) / Math.max(1, shared ? ahv.length : 1))),
      i = shared
        ? Math.max(
            0,
            ahv.findIndex((x: any) => x.id === c.id),
          )
        : 0;
    return [ipOf(from + i * each), ipOf(Math.min(last, from + (i + 1) * each - 1))];
  };
  const poolOf = (c: any) => pool[c.id] || proposed(c);
  const ns = d && d.dns.find((x: any) => x.name === f.ns);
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
        clusters: picked.map((c: any) => ({ cl: c.id, vs: choice(c), ...(c.ahv && ipam ? { from: poolOf(c)[0].trim(), to: poolOf(c)[1].trim() } : {}) })),
      };
  const look = useLook(call, 'subnet', body);
  const usual = (x: string) => rangeOf(x) && ipOf(rangeOf(x)!.lo + 1); // the first address: the gateway proposed
  const wrap = (...kids: any) => <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>{kids}</div>;
  return (
    <>
      {crumbs('New subnet')}
      {head('New subnet', 'A VLAN network, created on each cluster you tick: in its Prism Central, or as a port group in its vCenter.')}
      {err ? bad(err) : null}
      {card(
        'The subnet',
        '',
        h2('The subnet'),
        wrap(
          label('Name', text(f.name, put('name') as any), '', 300),
          label(
            'VLAN',
            text(f.vlan, (v) => setF((x) => (/^\d{0,4}$/.test(v.trim()) ? { ...x, vlan: v.trim(), long: false } : { ...x, long: true })), { mono: true }),
            vlan > 4094 || f.long ? red(f.long ? 'Digits only, from 1 to 4094' : '4094 at most') : vlan === 0 ? 'No tag: the native VLAN' : '1 to 4094',
            180,
          ),
          <span style={{ flex: '3 1 200px' }} />,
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
            text(f.cidr, (v) => setF(((x: any) => ({ ...x, cidr: v, gw: ipam && usual(v) && (!x.gw || x.gw === usual(x.cidr)) ? usual(v) : x.gw })) as any), {
              mono: true,
              ph: 'Example: 10.68.45.0/25',
            }),
            r
              ? (f.cidr.trim() === r.text ? '' : 'This is ' + r.text + ': ') + ipOf(r.lo + 1) + ' to ' + ipOf(r.hi - 1)
              : f.cidr.trim()
                ? red('An address and its size, from /16 to /30')
                : ipam
                  ? 'An address and its size, from /16 to /30'
                  : 'Network then follows its addresses',
            260,
          ),
          label(
            ipam ? 'Gateway' : 'Gateway, if you want',
            text(f.gw, put('gw') as any, { mono: true }),
            f.gw.trim() && !gwIn ? red(r ? 'An address inside the range' : 'It needs the range') : '',
            200,
          ),
          ipam && !f.ext
            ? label(
                'DNS',
                pick(f.ns, put('ns') as any, [['', 'No DNS servers'], ...((d && d.dns) || []).map((x: any) => [x.name, x.name + ': ' + x.servers.join(', ')])]),
                'From Administration, DNS',
                260,
              )
            : null,
          r && !f.ext
            ? label(
                'RBAC settings in Network',
                pick(f.who, put('who') as any, [['admins', 'The admins only'], ['all', 'Everyone'], ...((d && d.teams) || []).map((x: any) => [x.id, 'The team ' + x.name])]),
                '',
                220,
              )
            : null,
        ),
        ipam && !f.ext ? tick('Stretched: the VLAN is the same network on every cluster ticked', f.stretched, put('stretched'), 'Their pools must then not overlap.') : null,
      )}
      {card(
        'VPCs and who manages the VLAN',
        '',
        h2('VPCs, and who manages the VLAN'),
        tick(
          'External connectivity for VPCs',
          f.ext,
          (v: any) => setF((x) => ({ ...x, ext: v, adv: v && x.adv === 'basic' ? '' : x.adv })),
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
            pick(f.adv, put('adv') as any, [['', 'What Prism Central does by default'], ...(f.ext ? [] : [['basic', 'AHV: VLAN basic networking']]), ['controller', 'The network controller']]),
            'VLAN Basic Networking in the advanced settings of Prism Central',
            360,
          ),
          <span style={{ flex: '1 1 200px' }} />,
        ),
      )}
      {card(
        'Where',
        '',
        h2('Where'),
        swErr ? bad('The virtual switches could not be read: ' + swErr) : null,
        many.length ? (
          <div role="group" aria-label="One switch on every cluster that has it" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
            <span style={{ color: C.muted, marginRight: 4 }}>In one click:</span>
            {many.map(([name, list]: any) => (
              <button
                key={name}
                type="button"
                aria-pressed={isAll(list)}
                onClick={() => takeAll(list)}
                style={{
                  minHeight: 40,
                  padding: '0 14px',
                  borderRadius: 999,
                  border: '1px solid ' + (isAll(list) ? C.btn : C.field),
                  background: isAll(list) ? C.btn : '#fff',
                  color: isAll(list) ? '#fff' : C.ink,
                  font: 'inherit',
                  fontSize: 15,
                  cursor: 'pointer',
                }}
              >
                <b style={{ fontWeight: 650 }}>{name}</b>
                {' on ' + n_of(list.length, 'cluster')}
              </button>
            ))}
          </div>
        ) : null,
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
              rows.map((c: any) => {
                const s = of(c),
                  tick1 = (v: boolean) => setOn({ ...on, [c.id]: v });
                const why = c.ahv ? s.err : !c.vc ? 'Its vCenter was not read yet: Components, its vCenter, Read now.' : f.ext ? 'Not for VPCs' : s.err;
                return {
                  key: c.id,
                  name: 1,
                  cells: [
                    box(on[c.id] && can(c), tick1, 'Create on ' + c.name, !can(c)),
                    <>
                      {c.name}
                      {sub(c.at)}
                    </>,
                    <>
                      {s.switches.length && can(c) ? (
                        pick(
                          choice(c),
                          (v) => {
                            setVs({ ...vs, [c.id]: v });
                            tick1(true);
                          },
                          s.switches.map((x: any) => [x.id, swName(x)]),
                          { aria: 'Virtual switch on ' + c.name, small: true },
                        )
                      ) : !sw && !swErr ? (
                        <span style={{ color: C.muted }}>Reading…</span>
                      ) : null}
                      {why ? sub(why) : null}
                    </>,
                    ...(ipam
                      ? [0, 1].map((k) =>
                          on[c.id] && c.ahv ? (
                            text(poolOf(c)[k], (v) => setPool({ ...pool, [c.id]: k ? [poolOf(c)[0], v] : [v, poolOf(c)[1]] }), {
                              aria: (k ? 'Last address on ' : 'First address on ') + c.name,
                              small: true,
                              mono: true,
                            })
                          ) : (
                            <span style={{ color: C.muted }}>–</span>
                          ),
                        )
                      : []),
                    chip(c.env),
                  ],
                };
              }) as any,
              ipam ? 960 : 680,
            )
          : wait(),
        ipam && ahv.length && !f.ext
          ? muted('No pool: empty its two fields. An address is then given by hand, VM by VM.' + (picked.length > ahv.length ? ' vCenter gives no addresses.' : ''), 14)
          : null,
        picked.some((c: any) => !c.ahv) && sw && !sw.accVc ? (
          <p role="status" style={{ margin: 0, padding: '12px 14px', borderRadius: 12, background: C.amberBg, color: C.amber, fontSize: 15 }}>
            {'Choose first the account that writes in vCenter: '}
            <a href="#Operations/settings" style={{ color: C.amber, fontWeight: 650 }}>
              Settings of IT operations
            </a>
            .
          </p>
        ) : null,
      )}
      <Finish
        call={call}
        toast={toast}
        done={done}
        op="subnet"
        body={body}
        look={look}
        demand={demand}
        word={'Create on ' + n_of(picked.length, 'cluster')}
        missing={'Still missing: ' + words(missing) + '.'}
      />
    </>
  );
}

// ---------- 5. New storage container
function NewContainer({ call, toast, done, demand, ask }: { call: any; toast: any; done: any; demand: any; ask: any }) {
  const { d, err } = useLists(call);
  const [f, setF] = useState({
      name: (ask && ask.name) || '',
      like: '',
      rf: '2',
      comp: '0',
      dedup: 'OFF',
      ec: 'OFF',
      adv: ask ? String(ask.tib || '') : '',
      res: '',
    }),
    [on, setOn] = useState(() => Object.fromEntries(((ask && ask.clusters) || []).map((i: any) => [i, true])));
  const put = (k: string) => (v: any) => setF((x) => ({ ...x, [k]: v }));
  const cls = d ? d.clusters : [],
    picked = cls.filter((c: any) => on[c.id]);
  const like = (v: any) => {
    const [c, i] = v.split('|'),
      x = (cls.find((y: any) => y.id === c)?.boxes || []).find((y: any) => y.id === i);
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
  const tib = (v: string) => (/^\d+([.,]\d+)?$/.test(v.trim()) ? Math.round(Number(v.trim().replace(',', '.')) * TIB) : v.trim() ? NaN : 0);
  const okSize = !isNaN(tib(f.adv)) && !isNaN(tib(f.res));
  const body =
    f.name.trim() && picked.length && okSize
      ? {
          name: f.name.trim(),
          clusters: picked.map((c: any) => c.id),
          set: {
            rf: Number(f.rf),
            comp: f.comp !== 'off',
            delay: f.comp === 'off' ? 0 : Number(f.comp),
            dedup: f.dedup,
            ec: f.ec,
            adv: tib(f.adv),
            res: tib(f.res),
          },
        }
      : null;
  const look = useLook(call, 'container', body);
  return (
    <>
      {crumbs('New storage container')}
      {head('New storage container', 'The same name and the same settings on each cluster you tick.')}
      {err ? bad(err) : null}
      {card(
        'The container',
        '',
        h2('The container'),
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
          {label('Name', text(f.name, put('name')), '', 260)}
          {label(
            'Same settings as',
            pick(f.like, like, [['', 'Nothing: I choose them'], ...cls.flatMap((c: any) => c.boxes.filter((b: any) => b.id).map((b: any) => [c.id + '|' + b.id, b.name + ' on ' + c.name]))]),
            '',
            260,
          )}
        </div>,
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
          {label(
            'Copies of the data',
            pick(f.rf, put('rf'), [
              ['2', '2 (RF 2)'],
              ['3', '3 (RF 3)'],
              ['1', '1 (RF 1, no copy)'],
            ]),
            '',
            180,
          )}
          {label(
            'Compression',
            pick(f.comp, put('comp'), [
              ['0', 'Inline'],
              ['3600', 'After 60 minutes'],
              ['off', 'Off'],
            ]),
            '',
            180,
          )}
          {label(
            'Deduplication',
            pick(f.dedup, put('dedup'), [
              ['OFF', 'Off'],
              ['POST_PROCESS', 'On'],
            ]),
            '',
            180,
          )}
          {label(
            'Erasure coding',
            pick(f.ec, put('ec'), [
              ['OFF', 'Off'],
              ['ON', 'On'],
            ]),
            '',
            180,
          )}
        </div>,
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
          {label('Size shown to the VMs, in TiB', text(f.adv, put('adv')), 'Empty: the whole storage pool', 260)}
          {label('Space kept for it, in TiB', text(f.res, put('res')), 'Taken from the pool at once. Empty: none', 260)}
        </div>,
        okSize ? null : bad('A size in TiB, such as 10 or 0.5.'),
      )}
      {card(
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
              cls.map((c: any) => ({
                key: c.id,
                name: 1,
                cells: [
                  box(on[c.id], (v) => setOn({ ...on, [c.id]: v }), 'Create on ' + c.name, !c.ahv),
                  <>
                    {c.name}
                    {sub(place(c))}
                  </>,
                  c.nodes || '–',
                  size(c.free) || '–',
                  c.ahv ? (c.nodes >= 5 ? 'RF 2 or RF 3' : 'RF 2') + (c.nodes >= 4 ? ', erasure coding' : '') : 'It must also be mounted on its hosts: not in 2.5a',
                  c.env,
                ],
              })),
              760,
            )
          : wait(),
      )}
      <Finish
        call={call}
        toast={toast}
        done={done}
        op="container"
        body={body}
        look={look}
        demand={demand}
        word={'Create on ' + n_of(picked.length, 'cluster')}
        missing="Give the name, then tick the clusters."
      />
    </>
  );
}

// ---------- VMs to choose, found as you type
const VMS = 100, // the VMs of a list to choose from, and how many at most (itopsplan.find_vms)
  MOST_VMS = 20000;
// which: 'none' (in no security policy), 'some' (in a policy or a plan), or nothing
function useVms(call: any, q: string, pc: string, cl: string, which: string) {
  const [s, set] = useState({ rows: [], n: 0, busy: true }),
    [limit, setLimit] = useState(VMS);
  useEffect(() => setLimit(VMS), [q, pc, cl, which]);
  useEffect(() => {
    let on = true;
    const t = setTimeout(() => {
      call('GET', `/api/itops/vms?${new URLSearchParams({ q, pc: pc || '', cl: cl || '', none: which === 'none', some: which === 'some', limit } as any)}`)
        .then((x: any) => on && set({ ...x, busy: false }))
        .catch(() => on && set({ rows: [], n: 0, busy: false }));
    }, 250);
    return () => {
      on = false;
      clearTimeout(t);
    };
  }, [call, q, pc, cl, which, limit]);
  return { ...s, next: () => setLimit(limit + 2 * VMS), all: () => setLimit(MOST_VMS) };
}
const find = (q: string, set: React.Dispatch<React.SetStateAction<string>>, ph: string) => (
  <input type="search" value={q} onChange={(e) => set(e.target.value)} aria-label={ph} placeholder={ph} style={{ ...BOX, background: C.soft, borderColor: 'transparent' } as any} />
);
// 2.5d: the others are one click away, or found by a few letters
const more = (s: any) =>
  s.n > s.rows.length
    ? row(
        10,
        <div role="status">{muted(s.rows.length.toLocaleString('en') + ' of ' + n_of(s.n, 'VM') + ' shown. Type a few letters to find one, or:')}</div>,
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
const byRef = (ask: any) => Object.fromEntries(((ask && ask.vms) || []).map((v: any) => [v.ref, v]));
const lineKey = (r: any) => [r.dir, r.tier, r.ip, r.proto, r.port].join('|');
function NewPolicy({ call, toast, done, demand, ask }: { call: any; toast: any; done: any; demand: any; ask: any }) {
  const { d, err } = useLists(call);
  const [f, setF] = useState<FKept>({ name: ask ? ask.name : '', value: ask ? ask.value : '', pc: ask ? ask.pc : '', also: {}, within: 'ALLOW', out: 'ticked' }),
    [q, setQ] = useState(''),
    [none, setNone] = useState(true),
    [vms, setVms] = useState(() => byRef(ask)),
    [rules, setRules] = useState(() =>
      ((ask && ask.more) || []).filter((x: any) => x.ip).map((x: any, i: number) => ({ k: 'asked' + i, dir: 'in', tier: x.tier, far: 'ip', ip: x.ip, proto: x.proto, port: x.port, on: true })),
    );
  const put = (k: string) => (v: string) => setF((x) => ({ ...x, [k]: v }));
  const pcs = d ? d.pcs : [];
  const pc = f.pc || (pcs[0] && pcs[0].id) || '';
  const list = useVms(call, q, pc, '', none ? 'none' : '');
  const picked = Object.values(vms);
  const asked = useRef(new Set(((ask && ask.rules) || []).map(lineKey)));
  const vmBody = picked.map((v: any) => ({ ref: v.ref, tier: v.tier || '' }));
  const peek = useLook(call, 'policy', picked.length && pc ? { peek: true, pc, vms: vmBody } : null);
  const seen = (peek.p && peek.p.rules) || [];
  const key = JSON.stringify(seen);
  useEffect(() => {
    const got = JSON.parse(key);
    setRules((old: any) => [
      ...got
        .map((r: any) => ({ ...r, port: String(r.port || ''), seen: true, k: lineKey(r) }))
        .map((r: any) => ({ ...r, on: (old.find((o: any) => o.k === r.k) || { on: asked.current.size ? asked.current.has(r.k) : r.on }).on })),
      ...old.filter((o: any) => !o.seen),
    ]);
  }, [key]);
  const ticked = rules.filter((r: any) => r.on && (r.far !== 'ip' || r.ip.trim()) && (r.proto === 'ICMP' || r.proto === 'ANY' || String(r.port).trim()));
  const body =
    f.name.trim() && f.value.trim() && picked.length && pc
      ? {
          name: f.name.trim(),
          value: f.value.trim(),
          pc,
          also: pcs.filter((x: any) => x.id !== pc && f.also[x.id] !== false).map((x: any) => x.id),
          vms: vmBody,
          rules: ticked.map((r: any) => ({ dir: r.dir, tier: r.tier, far: r.far, ip: r.ip, proto: r.proto, port: r.port })),
          within: f.within,
          out: f.out,
          mode: 'MONITOR',
        }
      : null;
  const look = useLook(call, 'policy', body);
  const tiers = [...new Set(picked.map((v: any) => v.tier).filter(Boolean))].map((t: any) => 'AppTier: ' + t);
  const app = f.value.trim() || 'The application';
  const near = (t: string) => app + (t ? ', ' + t.replace('AppTier: ', '') : ', every tier');
  const far = (r: any) =>
    r.far === 'tier' ? (
      near(r.ip)
    ) : r.far === 'any' ? (
      'Anywhere'
    ) : r.name ? (
      <>
        {r.name}
        {sub(r.ip)}
      </>
    ) : (
      <>
        {r.ip}
        {sub((r.many ? r.many + ' addresses' : 'no name') + (r.net ? ', in ' + r.net : ''))}
      </>
    );
  const setRule = (k: any, o: { ip?: string; tier?: string; on?: boolean; dir?: string; proto?: string; port?: string }) => setRules((x: any) => x.map((r: any) => (r.k === k ? { ...r, ...o } : r)));
  const add = () => setRules((x: any) => [...x, { k: 'new' + Date.now(), dir: 'in', tier: '', far: 'ip', ip: '', proto: 'TCP', port: '443', on: true }]);
  return (
    <>
      {crumbs('New security policy')}
      {head('New security policy', 'A Flow policy for one application: its category, the VMs you pick, and who may reach them.')}
      {err ? bad(err) : null}
      {d && !d.flow ? card('Security', 'amber', muted('No Flow policy was read yet. Flow must be on in Prism Central (Network and Security).')) : null}
      {card(
        'The application',
        '',
        numH2(1, 'The application'),
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
          {label(
            'The application, as the value of AppType',
            text(
              f.value,
              (v) =>
                setF((x) => ({
                  ...x,
                  value: v,
                  name: !x.name || x.name === 'app-' + x.value.toLowerCase().replace(/\s+/g, '-') ? (v ? 'app-' + v.toLowerCase().replace(/\s+/g, '-') : '') : x.name,
                })),
              { ph: 'Payroll' },
            ),
            'A new value, or one that no policy uses',
          )}
          {label('Name of the policy', text(f.name, put('name')))}
          {label(
            'Prism Central',
            pick(
              pc,
              (v) => {
                put('pc')(v);
                setVms({});
              },
              pcs.map((x: any) => [x.id, x.name + (x.place ? ' · ' + x.place.split(' · ').pop() : '')]),
            ),
            'Where the VMs run',
          )}
        </div>,
        ...pcs
          .filter((x: any) => x.id !== pc)
          .map((x: any) => (
            <Fragment key={x.id}>
              {tick(
                'The same policy on ' + x.name,
                f.also[x.id] !== false,
                (v: any) => setF((o) => ({ ...o, also: { ...o.also, [x.id]: v } })),
                'For the day these VMs run on the other site: without it, they have no policy there.',
              )}
            </Fragment>
          )),
      )}
      {card(
        'Its VMs',
        '',
        row(
          12,
          numH2(2, 'Its VMs'),
          <span style={{ marginLeft: 'auto' }}>
            {twoWay(
              'Which VMs',
              [
                ['none', 'In no policy'],
                ['all', 'All of them'],
              ],
              none ? 'none' : 'all',
              (v) => setNone(v === 'none'),
            )}
          </span>,
        ),
        find(q, setQ, 'Find a VM: name, address, category or cluster'),
        picked.length
          ? row(
              8,
              ...picked.map((v: any) => (
                <button
                  key={v.ref}
                  type="button"
                  aria-label={'Take ' + v.n + ' off'}
                  onClick={() => setVms(Object.fromEntries(Object.entries(vms).filter(([k]) => k !== v.ref)))}
                  style={{ minHeight: 32, padding: '0 12px', borderRadius: 9, border: 0, background: C.soft, font: 'inherit', fontSize: 15, cursor: 'pointer' }}
                >
                  {v.n + ' ×'}
                </button>
              )),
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
          list.rows.map((v: any) => {
            const on = vms[v.ref];
            return {
              key: v.ref,
              name: 1,
              cells: [
                box(!!on, (t) => setVms((o) => (t ? { ...o, [v.ref]: v } : Object.fromEntries(Object.entries(o).filter(([k]) => k !== v.ref)))), v.n),
                <>
                  {v.n}
                  {sub(v.cl + (v.ip ? ' · ' + v.ip : ''))}
                </>,
                on
                  ? pick(
                      on.tier || '',
                      (t) => setVms({ ...vms, [v.ref]: { ...on, tier: t } }),
                      [
                        ['', 'No tier'],
                        ...[
                          ...new Set(['Web', 'App', 'DB', ...((d && d.categories) || []).filter((x: any) => x.name.startsWith('AppTier: ')).map((x: any) => x.name.slice(9)), on.tier].filter(Boolean)),
                        ].map((t: any) => [t, t]),
                      ],
                      { aria: 'Tier of ' + v.n, small: true },
                    )
                  : v.tier || '–',
                v.app || '–',
                v.sec.length ? (
                  <>
                    {v.sec.map((x: any) => x.name).join(', ')}
                    {on ? sub('It leaves it') : null}
                  </>
                ) : (
                  <span style={{ color: C.muted }}>none</span>
                ),
              ],
            };
          }),
          720,
          2000,
        ),
        list.busy ? wait('Looking for VMs…') : list.rows.length ? more(list) : muted(none ? 'Every VM found is in a policy: choose All of them.' : 'No VM found.'),
        muted(n_of(picked.length, 'VM') + ' ticked.'),
      )}
      {card(
        'Who talks to whom',
        '',
        row(12, numH2(3, 'Who talks to whom'), <span style={{ marginLeft: 'auto' }}>{btn('Add a rule', add, { small: true })}</span>),
        muted(
          !picked.length
            ? 'Tick the VMs first.'
            : peek.busy
              ? 'Looking at Flow logs…'
              : seen.length
                ? 'Proposed from what Flow logs saw on these VMs in the last 14 days.'
                : peek.p && !peek.p.seen
                  ? 'Flow logs saw nothing in 14 days (step 28 of the deployment guide): add the rules by hand. In Monitor nothing is cut.'
                  : 'Flow logs saw nothing on these VMs in 14 days: add the rules by hand. From Prism Central 7.6, the VMs of a project have no hit logs.',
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
              rules.map((r: any) => {
                const ends = r.seen
                  ? [far(r), near(r.tier)]
                  : [
                      text(r.ip, (v) => setRule(r.k, { ip: v }), { aria: 'Address or range', small: true, mono: true, ph: '10.68.40.0/24' }),
                      pick(r.tier, (v) => setRule(r.k, { tier: v }), [['', app + ', every tier'], ...tiers.map((t) => [t, near(t)])], {
                        aria: 'Which tier',
                        small: true,
                      }),
                    ];
                return {
                  key: r.k,
                  name: 1,
                  cells: [
                    box(r.on, (v) => setRule(r.k, { on: v }), 'Use this rule'),
                    r.dir === 'in' ? ends[0] : ends[1],
                    r.dir === 'in' ? ends[1] : ends[0],
                    r.seen ? (
                      mono(r.proto + (r.port ? ' ' + r.port : ''))
                    ) : (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {pick(
                          r.dir,
                          (v) => setRule(r.k, { dir: v }),
                          [
                            ['in', 'Input'],
                            ['out', 'Output'],
                          ],
                          { aria: 'Direction', small: true },
                        )}
                        {pick(r.proto, (v) => setRule(r.k, { proto: v }), PROTOS, { aria: 'Protocol', small: true })}
                        {['TCP', 'UDP'].includes(r.proto) ? text(r.port, (v) => setRule(r.k, { port: v }), { aria: 'Ports', small: true, mono: true, ph: '443' }) : null}
                      </div>
                    ),
                    r.seen ? Number(r.day).toLocaleString('en') : btn('Remove', () => setRules((x: any) => x.filter((y: any) => y.k !== r.k)), { small: true }),
                  ],
                };
              }),
              860,
            )
          : null,
        row(
          14,
          <span>Between VMs of the same application</span>,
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
          <span>What goes out</span>,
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
      )}
      {card(
        'How it starts',
        'soft',
        row(12, numH2(4, 'How it starts'), chip('Monitor', 'ok')),
        muted('Nothing is cut. Flow logs show what the rules would stop. Later, Monitor to Enforce shows what it would cut before it does.'),
      )}
      <Finish
        call={call}
        toast={toast}
        done={done}
        op="policy"
        body={body}
        look={look}
        demand={demand}
        word="Create in Monitor"
        missing="Give the application and the name of the policy, then tick its VMs."
      />
    </>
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
function NewProtection({ call, toast, done, demand, ask }: { call: any; toast: any; done: any; demand: any; ask: any }) {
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
  const put = (k: string) => (v: boolean) => setF((x) => ({ ...x, [k]: v }));
  const picked = Object.values(vms),
    cl = picked[0] ? picked[0].clId : '';
  const list = useVms(call, q, '', cl, '');
  const src = d && d.clusters.find((c: any) => c.id === cl);
  const others = d ? d.clusters.filter((c: any) => c.ahv && c.id !== cl) : [];
  const to = f.to || (others.find((c: any) => src && c.pc !== src.pc) || others[0])?.id || '';
  const dst = others.find((c: any) => c.id === to);
  const shared = picked.length
    ? ((d && d.categories) || []).filter((c: any) => src && c.pc === src.pc && picked.every((v: any) => c.name === 'AppType: ' + v.app || c.name === 'AppTier: ' + v.tier))
    : [];
  const planName = f.planName || (f.name.trim() ? f.name.trim().replace(/^pp-/, 'rp-') : '');
  const body =
    f.name.trim() && picked.length && to && (f.own || f.cat)
      ? {
          name: f.name.trim(),
          vms: picked.map((v: any) => v.ref),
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
  const site = (t: string, c: any) => (
    <div style={{ flex: '1 1 240px', minWidth: 0, padding: '16px 18px', borderRadius: 14, background: C.soft }}>
      <div style={{ fontSize: 14, color: C.muted }}>{t}</div>
      <div style={{ fontSize: 19, fontWeight: 650 }}>{c ? c.name : '–'}</div>
      <div style={{ fontSize: 15, color: C.muted }}>{c ? place(c) : 'Pick the VMs first'}</div>
    </div>
  );
  return (
    <>
      {crumbs('New protection policy')}
      {head('New protection policy', 'Copies of the VMs you pick on another cluster, and the recovery plan that starts them there.')}
      {err ? bad(err) : null}
      {card(
        'What it protects',
        '',
        numH2(1, 'What it protects'),
        <div style={{ maxWidth: 420 }}>{label('Name of the policy', text(f.name, put('name') as any, { ph: 'pp-payroll' }))}</div>,
        picked.length
          ? row(
              8,
              ...picked.map((v: any) => (
                <button
                  key={v.ref}
                  type="button"
                  aria-label={'Take ' + v.n + ' off'}
                  onClick={() => setVms(Object.fromEntries(Object.entries(vms).filter(([k]) => k !== v.ref)))}
                  style={{ minHeight: 32, padding: '0 12px', borderRadius: 9, border: 0, background: C.soft, font: 'inherit', fontSize: 15, cursor: 'pointer' }}
                >
                  {v.n + ' ×'}
                </button>
              )),
              muted(picked.reduce((a: any, v: any) => a + v.gib, 0).toLocaleString('en') + ' GiB, in ' + words([...new Set(picked.map((v: any) => v.env))])),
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
          list.rows.map((v: any) => ({
            key: v.ref,
            name: 1,
            cells: [
              box(!!vms[v.ref], (t) => setVms((o) => (t ? { ...o, [v.ref]: v } : Object.fromEntries(Object.entries(o).filter(([k]) => k !== v.ref)))), v.n, v.pp.length > 0),
              <>
                {v.n}
                {sub(v.cl + (v.ip ? ' · ' + v.ip : ''))}
              </>,
              v.gib + ' GiB',
              v.pp.length ? v.pp.map((x: any) => x.name).join(', ') : <span style={{ color: C.muted }}>none</span>,
              v.env,
            ],
          })),
          720,
          2000,
        ),
        list.busy ? wait('Looking for VMs…') : list.rows.length ? more(list) : muted('No VM found.'),
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
          {radio('cat', 'A category of its own', 'ProtectionPolicy: ' + (f.name.trim() || 'its name') + '. Taking a VM out later changes nothing else.', f.own, () => put('own')(true))}
          {radio('cat', 'A category the VMs have', 'Every VM with it is copied, now and later.', !f.own, () => put('own')(false))}
        </div>,
        f.own ? null : (
          <div style={{ maxWidth: 420 }}>
            {label('Category', pick(f.cat, put('cat') as any, [['', shared.length ? 'Choose a category' : 'These VMs have no category in common'], ...shared.map((c: any) => [c.name, c.name])]))}
          </div>
        ),
      )}
      {card(
        'Where, how often, how long',
        '',
        numH2(2, 'Where, how often, how long'),
        row(14, site('The VMs run on', src), <div style={{ fontWeight: 600, fontSize: 15 }}>→</div>, site('The copies go to', dst)),
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
          {label(
            'The copies go to',
            pick(
              to,
              put('to') as any,
              others.map((c: any) => [c.id, c.name + ' · ' + c.pcName]),
            ),
            '',
            220,
          )}
          {label(
            'A copy every',
            pick(
              f.rpo,
              put('rpo') as any,
              RPO.map(([k, t]) => [String(k), t]),
            ),
            '',
            200,
          )}
          {label(
            'Kind of copy',
            pick(f.type, put('type') as any, [
              ['CRASH_CONSISTENT', 'Crash consistent'],
              ['APPLICATION_CONSISTENT', 'Application consistent'],
            ]),
            '',
            200,
          )}
          {f.rpo === '0' ? null : label('Kept on ' + (src ? src.name : 'its cluster'), text(f.keep, put('keep') as any), '', 160)}
          {f.rpo === '0' ? null : label('Kept on ' + (dst ? dst.name : 'the other one'), text(f.toKeep, put('toKeep') as any), '', 160)}
        </div>,
        muted('After a failover, the copies go the other way.'),
      )}
      {card(
        'After a disaster',
        '',
        numH2(3, 'After a disaster'),
        src && dst && src.pc === dst.pc ? (
          muted('Both clusters are on ' + src.pcName + ': a recovery plan needs the copies on another Prism Central.')
        ) : (
          <>
            {tick('Start these VMs on ' + (dst ? dst.name : 'the other site') + ', with a recovery plan', f.plan, put('plan'))}
            {f.plan ? (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
                {label('Name of the plan', text(f.planName || planName, put('planName') as any), '', 240)}
                {label(
                  'They start',
                  pick(f.order, put('order') as any, [
                    ['tier', 'DB first, then App, then Web (AppTier)'],
                    ['all', 'All together'],
                  ]),
                  order ? order.map((o: any) => o.name + ': ' + o.vms.join(', ')).join(' · ') : '',
                  320,
                )}
              </div>
            ) : null}
            {f.plan ? tick('Test subnets too', f.tests, put('tests'), 'A test of the plan then runs apart, on its own VLAN, with no route out.') : null}
          </>
        ),
      )}
      <Finish call={call} toast={toast} done={done} op="protect" body={body} look={look} demand={demand} word="Create" missing="Give the name of the policy, then pick its VMs." />
    </>
  );
}

// ---------- 8. Monitor to Enforce, and back
function Enforce({ call, toast, done }: { call: any; toast: any; done: any }) {
  const { d, err } = useLists(call);
  const [sel, setSel] = useState(''),
    [ans, setAns] = useState<any>({}),
    [busy, setBusy] = useState(false);
  const by: Record<string, any> = {};
  for (const x of (d && d.policies) || []) if (x.kind === 'application' && !x.catchall) (by[x.name] = by[x.name] || []).push(x);
  const names = Object.keys(by),
    mon = names.filter((n) => by[n].some((x: any) => x.mode === 'monitor')),
    enf = names.filter((n) => by[n].some((x: any) => x.mode === 'enforced'));
  const name = sel || mon[0] || '',
    pols = by[name] || [],
    one = pols.find((x: any) => x.mode === 'monitor') || pols[0];
  const body = one && one.mode === 'monitor' ? { policy: pols.map((x: any) => x.id), answers: Object.entries(ans).map(([key, v]) => ({ key, do: v })) } : null;
  const look = useLook(call, 'enforce', body);
  const p = look.p;
  const back = async (n: string) => {
    setBusy(true);
    try {
      const x = await call('POST', '/api/itops/changes', { op: 'monitor', policy: by[n].map((y: any) => y.id) });
      done(x);
      toast(n + ' goes back to Monitor');
      open('change/' + x.change);
    } catch (e) {
      toast(errorText(e));
      setBusy(false);
    }
  };
  const fact = (a: string, b: string) => (
    <span key={a}>
      <span style={{ display: 'block', fontSize: 14, color: C.muted }}>{a}</span>
      <span style={{ display: 'block', fontWeight: 600 }}>{b}</span>
    </span>
  );
  return (
    <>
      {crumbs('Monitor to Enforce')}
      {head('Monitor to Enforce', 'What a security policy would cut, answered flow by flow before it does.')}
      {err ? bad(err) : null}
      {!d
        ? wait()
        : card(
            'The policy',
            '',
            row(
              32,
              <div style={{ flex: '1 1 300px' }}>
                {label(
                  'The policy',
                  pick(
                    name,
                    (v) => {
                      setSel(v);
                      setAns({});
                    },
                    [...(mon.length ? [] : [['', 'No policy is in Monitor']]), ...mon.map((n) => [n, n + ', on ' + words([...new Set(by[n].map((x: any) => x.pcName))] as any)])],
                  ),
                )}
              </div>,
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
          )}
      {p && p.flows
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
                  p.flows.map((x: any) => {
                    const f = (
                        <>
                          {x.name || x.ip}
                          {sub(x.name ? x.ip : 'no name' + (x.net ? ', in ' + x.net : ''))}
                        </>
                      ),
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
        : null}
      <Finish call={call} toast={toast} done={done} op="enforce" body={body} look={look} word="Move it to Enforce" red missing="" />
      {enf.length
        ? card(
            'Back to Monitor',
            '',
            h2('Back to Monitor'),
            muted('If something stops working: nothing is cut any more, at once, with no approval.'),
            ...enf.map((n) => (
              <div key={n}>
                {row(
                  12,
                  <b style={{ fontWeight: 600, minWidth: 180 }}>{n}</b>,
                  chip('In Enforce', 'ok'),
                  btn('Back to Monitor', () => back(n), { small: true, off: busy, aria: 'Back to Monitor: ' + n }),
                )}
              </div>
            )),
          )
        : null}
    </>
  );
}

// ---------- 9. Take VMs out
function TakeOut({ call, toast, done }: { call: any; toast: any; done: any }) {
  const [q, setQ] = useState(''),
    [on, setOn] = useState<any>({});
  const list = useVms(call, q, '', '', 'some');
  const rows = list.rows;
  const flip = (v: any, k: string, id: string, t: boolean) =>
    setOn((o: any) => {
      const x = { sec: [], pp: [], plan: [], ...(o[v.ref] || {}) };
      return { ...o, [v.ref]: { ...x, [k]: t ? [...x[k], id] : x[k].filter((i: any) => i !== id) } };
    });
  const picked = Object.entries(on).filter(([, x]) => (x as any).sec.length + (x as any).pp.length + (x as any).plan.length);
  const body = picked.length ? { out: picked.map(([ref, x]) => ({ ref, ...(x as object) }) as any) } : null;
  const look = useLook(call, 'out', body);
  const cell = (v: any, k: string, word: string) =>
    v[k].length ? (
      v[k].map((x: any) => (
        <label key={x.id} style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
          {box((on[v.ref]?.[k] || []).includes(x.id), (t) => flip(v, k, x.id, t), 'Take ' + v.n + ' out of ' + x.name + ', ' + word)}
          <span>
            {x.name}
            {k === 'sec' ? sub(x.mode === 'enforced' ? 'in Enforce' : 'in Monitor') : null}
          </span>
        </label>
      ))
    ) : (
      <span style={{ color: C.muted }}>–</span>
    );
  return (
    <>
      {crumbs('Take VMs out')}
      {head('Take VMs out', 'They leave a security policy, a protection policy or a recovery plan, and lose what it gave them.')}
      {card(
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
              rows.map((v: any) => ({
                key: v.ref,
                cells: [
                  <>
                    {v.n}
                    {sub(v.cl + (v.ip ? ' · ' + v.ip : ''))}
                  </>,
                  cell(v, 'sec', 'security policy'),
                  cell(v, 'pp', 'protection policy'),
                  cell(v, 'plan', 'recovery plan'),
                ],
              })),
              720,
              2000,
            )
          : null,
        list.busy ? wait('Looking for VMs…') : rows.length ? more(list) : muted('No VM found in a policy or a plan.'),
      )}
      <Finish call={call} toast={toast} done={done} op="out" body={body} look={look} word="Take them out" red missing="Tick what each VM leaves." />
    </>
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
function Delete({ call, toast, done }: { call: any; toast: any; done: any }) {
  const { d, err } = useLists(call);
  const [what, setWhat] = useState('subnet'),
    [q, setQ] = useState(''),
    [sel, setSel] = useState(''),
    [off, setOff] = useState<any>({});
  const items = !d
    ? []
    : what === 'subnet'
      ? d.subnets.map((x: any) => ({ ...x, on: x.cl, more: (x.vlan ? 'VLAN ' + x.vlan : '') + (x.cidr ? ' · ' + x.cidr : '') }))
      : what === 'container'
        ? d.clusters.filter((c: any) => c.ahv).flatMap((c: any) => c.boxes.filter((b: any) => b.id).map((b: any) => ({ pc: c.pc, id: b.id, name: b.name, on: c.name, more: 'RF ' + (b.rf || 2) })))
        : what === 'policy'
          ? d.policies.map((x: any) => ({ pc: x.pc, id: x.ext, name: x.name, on: x.pcName, more: n_of(x.vms, 'VM') }))
          : what === 'protect'
            ? d.protections.map((x: any) => ({ pc: x.pc, id: x.id, name: x.name, on: x.pcName, more: x.cats.join(', ') }))
            : what === 'plan'
              ? d.plans.map((x: any) => ({ pc: x.pc, id: x.id, name: x.name, on: x.pcName, more: n_of(x.vms, 'VM') }))
              : d.categories.map((x: any) => ({ pc: x.pc, id: x.id, name: x.name, on: x.pcName, more: '' }));
  const by: Record<string, any> = {};
  for (const x of items) (by[x.name] = by[x.name] || []).push(x);
  const w = q.trim().toLowerCase();
  const names = Object.keys(by).filter((n) => !w || (n + ' ' + by[n].map((x: any) => x.on + ' ' + x.more).join(' ')).toLowerCase().includes(w));
  const group = by[sel] || [],
    picked = group.filter((x: any) => !off[x.pc + x.id]);
  const body = picked.length ? { what, items: picked.map((x: any) => ({ pc: x.pc, id: x.id })) } : null;
  const look = useLook(call, 'delete', body);
  return (
    <>
      {crumbs('Delete')}
      {head('Delete', 'First what still uses it, then why. Its environment says if another admin approves.')}
      {err ? bad(err) : null}
      {card(
        'What to delete',
        '',
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
          {label(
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
          )}
          {label('Find it', text(q, setQ, { ph: 'Name, VLAN, range or cluster' }), '', 240)}
          {label(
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
          )}
        </div>,
        group.length > 1 ? (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 18 }}>
            {group.map((x: any) => (
              <Fragment key={x.pc + x.id}>{tick(x.on, !off[x.pc + x.id], (t: any) => setOff({ ...off, [x.pc + x.id]: !t }), x.more)}</Fragment>
            ))}
          </div>
        ) : null,
      )}
      <Finish
        call={call}
        toast={toast}
        done={done}
        op="delete"
        body={body}
        look={look}
        word="Delete it now"
        red
        missing="Choose what to delete."
        side={look.p ? card('Kept', 'soft', muted(look.p.info.kept || '')) : null}
      />
      {card(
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
      )}
    </>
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
function Clean({ call, toast, done, first, reads }: { call: any; toast: any; done: any; first: any; reads: any }) {
  const [d, setD] = useState<any>(null),
    [err, setErr] = useState(''),
    [what, setWhat] = useState(first ? first.split(':')[0] : 'all'),
    [q, setQ] = useState(''),
    [on, setOn] = useState(Object.fromEntries(first ? first.split(',').map((k: any) => [k, true]) : [])),
    [by, setBy] = useState('kind'), // 2.5g: By kind or By owner (Jerem, 19 December 10:04)
    [again, setAgain] = useState(0);
  useEffect(() => {
    call('GET', '/api/itops/unused')
      .then(setD)
      .catch((e: any) => setErr(e.message));
  }, [call, again]);
  const key = (r: any) => r.what + ':' + r.pc + ':' + r.id,
    rows = d ? d.rows : [],
    w = q.trim().toLowerCase();
  const shown = rows.filter((r: any) => (what === 'all' || r.what === what) && (!w || [r.name, r.on, r.pcName, r.more, r.why].join(' ').toLowerCase().includes(w)));
  const picks = rows.filter((r: any) => on[key(r)] && !r.mayNot);
  const body = picks.length && picks.length <= (d ? d.most : 60) ? { items: picks.map((r: any) => ({ what: r.what, pc: r.pc, id: r.id })) } : null;
  const look = useLook(call, 'clean', body);

  const cap = (t: any) => t.charAt(0).toUpperCase() + t.slice(1);
  // 2.5g: what each owner says, and the questions to the owners
  const said = (r: any) => {
    const a = r.ask;
    if (!(r.owner && r.owner.key)) return chip('No owner');
    if (!a) return chip('Not asked');
    if (a.st === 'go') return chip('Delete it', 'ok');
    if (a.st === 'kept')
      return (
        <>
          {chip('Keep it', 'info')}
          {sub('“' + a.note + '”' + (a.by ? ', ' + a.by : '') + '. Not asked again before ' + a.until + '.')}
        </>
      );
    if (a.st === 'late')
      return (
        <>
          {chip('No answer', 'bad')}
          {sub('Asked in ' + a.num + ', by ' + a.due + '. It goes only with the reason of your change.')}
        </>
      );
    return (
      <>
        {chip('Waiting', 'warn')}
        {sub(a.num + ', by ' + a.due)}
      </>
    );
  };
  const toAsk = rows.filter((r: any) => r.owner && r.owner.key && !r.ask),
    owners = [...new Set(toAsk.map((r: any) => r.owner.key))];
  const askOwners = async () => {
    try {
      const x: any = await call('POST', '/api/itops/unused/ask', { keys: toAsk.map((r: any) => r.what + '|' + r.pc + '|' + r.id) });
      toast(x.asked.length === 1 ? x.asked[0] + ' sent to its owner.' : x.asked.length + ' questions sent: ' + x.asked.join(', ') + '.');
      setAgain(again + 1);
    } catch (e: any) {
      toast(errorText(e));
    }
  };
  const remind = async (id: string) => {
    try {
      await call('POST', `/api/itops/unused/asks/${id}/remind`);
      toast('Reminded.');
    } catch (e: any) {
      toast(errorText(e));
    }
  };
  const cleanTable = (list: any[]) =>
    table(
      'What nothing uses',
      [
        [
          box(
            list.some((r: any) => !r.mayNot) && list.filter((r: any) => !r.mayNot).every((r: any) => on[key(r)]),
            (v) =>
              setOn({
                ...on,
                ...Object.fromEntries(
                  list
                    .filter((r: any) => !r.mayNot)
                    .slice(0, d ? d.most : 0)
                    .map((r: any) => [key(r), v]),
                ),
              }),
            'Tick those that can go',
          ),
          4,
        ],
        ['Name', 21],
        ['What', 12],
        ['Where', 15],
        ['Why', 22],
        ['Its owner says', 15],
        ['Its delete', 11],
      ],
      list.map((r: any) => ({
        key: key(r),
        name: 1,
        cells: [
          r.mayNot ? (
            <span title={'Not now: ' + r.mayNot} aria-label={'Not now: ' + r.mayNot}>
              –
            </span>
          ) : (
            box(on[key(r)], (v) => setOn({ ...on, [key(r)]: v }), 'Delete ' + r.name + ' on ' + r.on)
          ),
          <>
            <span style={{ overflowWrap: 'anywhere' }}>{r.name}</span>
            {r.more ? sub(r.more) : null}
          </>,
          UNUSED.find(([k]) => k === r.what)![2],
          <>
            {r.on}
            {r.on !== r.pcName ? sub(r.pcName) : null}
          </>,
          cap(r.why),
          <>
            {said(r)}
            {by !== 'owner' && r.owner && r.owner.key ? sub(r.owner.name) : null}
          </>,
          r.gate ? two('Needs an approval') : chip('Runs at once'),
        ],
      })),
      960,
    );
  if (!d)
    return (
      <>
        {crumbs('Clean up')}
        {err ? bad(err) : wait('Looking for what nothing uses…')}
      </>
    );
  return (
    <>
      {crumbs('Clean up')}
      {head(
        'Clean up',
        by === 'owner'
          ? 'What nothing uses any more, on every Prism Central, by owner. Each owner says what can go before it is offered to delete; what has no owner is yours to decide.'
          : 'What nothing uses any more, on every Prism Central. Tick what can go: each one is looked at again just before its delete.',
        muted(d.read.map((r: any) => r.pc + (r.at ? ' read ' + when(r.at) : ' never read')).join(', '), 14),
      )}
      {rows.length ? (
        <>
          {row(
            12,
            <div style={{ flex: '1 1 260px' }}>
              <input
                type="search"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                aria-label="Find it"
                placeholder="Name, VLAN or cluster"
                style={{ ...BOX, background: C.soft, borderColor: 'transparent' } as any}
              />
            </div>,
            twoWay(
              'Show them',
              [
                ['kind', 'By kind'],
                ['owner', 'By owner'],
              ],
              by,
              setBy,
            ),
            twoWay('What to show', [['all', 'All (' + rows.length + ')'], ...UNUSED.filter(([k]) => d.n[k]).map(([k, t]) => [k, t + ' (' + d.n[k] + ')'])], what, setWhat),
            picks.length > 0 && shown.length > 8 ? btn(picks.length + ' ticked: go on', () => document.getElementById('clean-end')!.scrollIntoView({ behavior: 'smooth' }), { small: true }) : null,
          )}
          {by === 'owner' && toAsk.length
            ? card(
                'Ask the owners',
                'soft',
                <b>{'Ask the ' + n_of(owners.length, 'owner') + ' (' + n_of(toAsk.length, 'item') + ')'}</b>,
                muted('One question in IT demands to each owner, with only their own items. They answer Delete it or Keep it within 14 days. Nothing is deleted when they answer.'),
                btn('Ask the ' + n_of(owners.length, 'owner'), askOwners),
              )
            : null}
          {by === 'owner'
            ? [...new Set(shown.map((r: any) => (r.owner && r.owner.key) || ''))]
                .sort((a: any, b: any) => (a === '' ? -1 : b === '' ? 1 : 0))
                .map((k: any) => {
                  const mine = shown.filter((r: any) => ((r.owner && r.owner.key) || '') === k),
                    o = mine[0].owner || { name: 'No owner known', src: '' },
                    a = mine.map((r: any) => r.ask).find((x: any) => x && (x.st === 'waiting' || x.st === 'late'));
                  return (
                    <Fragment key={k || 'none'}>
                      {row(
                        10,
                        <b style={{ fontSize: 17 }}>{o.name}</b>,
                        muted(mine.length + ' · ' + (o.src || '') + (o.said ? ' (' + o.said + ')' : '')),
                        !k ? chip('You decide') : a ? btn('Remind', () => remind(a.ask), { small: true }) : null,
                      )}
                      {cleanTable(mine)}
                    </Fragment>
                  );
                })
            : null}
          {by !== 'owner' && shown.length ? cleanTable(shown) : by !== 'owner' ? muted('Nothing found.') : null}
          <span id="clean-end" aria-hidden />
          {picks.length > d.most ? bad(n_of(picks.length, 'line') + ' ticked: ' + d.most + ' at a time.') : null}
          <Finish
            call={call}
            toast={toast}
            done={done}
            op="clean"
            body={body}
            look={look}
            word={'Delete ' + n_of(picks.length, 'thing')}
            red
            missing="Tick what to delete."
            side={look.p && look.p.info.kept ? card('Kept', 'soft', muted(look.p.info.kept)) : null}
          />
        </>
      ) : (
        card('Nothing', 'soft', muted('Nothing to clean up: something uses each subnet, container, volume group, policy, plan and category that was read.'))
      )}
      {(d.unsure || []).length
        ? card(
            'Volume groups left out',
            'soft',
            <b>{n_of(d.unsure.length, 'volume group') + (d.unsure.length === 1 ? ' has' : ' have') + ' nothing connected, and ' + (d.unsure.length === 1 ? 'is' : 'are') + ' not listed'}</b>,
            <ul style={{ margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 6, fontSize: 15 }}>
              {[...new Set(d.unsure.map((x: any) => x.why))].map((why) => {
                const mine = d.unsure.filter((x: any) => x.why === why),
                  names = mine.map((x: any) => x.name + ' on ' + x.on);
                return (
                  <li key={why as any}>
                    {why + ': ' + mine.length + '. '}
                    <span style={{ color: C.muted, overflowWrap: 'anywhere' }}>{names.slice(0, 4).join(', ') + (names.length > 4 ? ' and ' + (names.length - 4) + ' others' : '') + '.'}</span>
                  </li>
                );
              })}
            </ul>,
            muted('Each one is on the page of its cluster, Volume groups. To let IT Factory know a Kubernetes cluster, add it in Security, Sources.'),
          )
        : null}
      {(d.refused || []).length
        ? card(
            'Containers left out',
            'soft',
            <b>Prism Central refused to delete {d.refused.length === 1 ? 'this container' : 'these containers'}</b>,
            <ul style={{ margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 6, fontSize: 15 }}>
              {d.refused.map((x: { name: string; on: string; why: string }) => (
                <li key={x.on + x.name}>
                  {x.name} on {x.on}: {x.why}.
                </li>
              ))}
            </ul>,
            muted('Nutanix Files, Objects or a project may hold it, though nothing is in it. Take it out there first. It is listed again 30 days after the refusal.'),
          )
        : null}
      {card(
        'What is not listed',
        'soft',
        <b>What is not listed</b>,
        muted(
          'Protection domains: an inactive one is normal on the cluster that receives the copies, and its delete would delete them. Also what the other site of a recovery needs, what Kubernetes or NDB finds by its name, the management network of the clusters, and the containers Prism keeps for itself.',
        ),
        reads ? null : muted('A cluster whose VMs were never read is not looked at.'),
      )}
    </>
  );
}

// The Delete of Subnets and VLANs (19:32: "it asks where you want to remove it (from which prism central or prism element)")
function GoneNets({
  call,
  toast,
  done,
  ids,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  done: any;
  ids: string;
}) {
  const [d, setD] = useState<any>(null),
    [err, setErr] = useState(''),
    [on, setOn] = useState<any>({}),
    [any, setAny] = useState(false);
  useEffect(() => {
    call('GET', `/api/itops/places?ids=${encodeURIComponent(ids)}`)
      .then((x: any) => {
        setD(x);
        setOn(Object.fromEntries(x.rows.filter((r: any) => !r.nVms).map((r: any) => ['own|' + r.id, true])));
      })
      .catch((e: any) => setErr(e.message));
  }, [call, ids]);
  const rows = d ? d.rows : [];
  const net = rows.filter((r: any) => on['own|' + r.id] && (!r.nVms || any)).map((r: any) => r.id),
    key = (p: any) => p.what + '|' + p.pc + '|' + p.id,
    may = (p: any) => !p.why && (p.what === 'group' ? d.accVc : d.acc), // a port group goes with the account that writes in vCenter
    items = rows.flatMap((r: any) => r.places.filter((p: any) => may(p) && on[key(p)]).map((p: any) => ({ what: p.what, pc: p.pc, id: p.id })));
  const body = net.length || items.length ? { items, net, anyway: any } : null;
  const look = useLook(call, 'clean', body);
  const title = rows.length === 1 ? 'Delete ' + rows[0].name : 'Delete ' + n_of(rows.length, 'subnet');
  const back = (
    <nav aria-label="Where you are" style={{ display: 'flex', flexWrap: 'wrap', gap: 8, fontSize: 15 }}>
      <a href="#NetAdmin" style={{ color: C.link, fontWeight: 500 }}>
        Subnets and VLANs
      </a>
      <span aria-hidden style={{ color: C.muted }}>
        ›
      </span>
      <b aria-current="page" style={{ fontWeight: 600 }}>
        {d ? title : 'Delete'}
      </b>
    </nav>
  );
  if (!d)
    return (
      <>
        {back}
        {err ? bad(err) : wait('Looking where they are…')}
      </>
    );
  const has = (what: string) => rows.some((r: any) => r.places.some((p: any) => p.what === what)),
    noAcc = [!d.acc && has('subnet') && 'Prism Central', !d.accVc && has('group') && 'vCenter'].filter(Boolean);
  const line = (k: string, t: string, hint: string, why: string, ok: boolean) => (
    <label
      key={k}
      style={{
        display: 'flex',
        gap: 12,
        alignItems: 'flex-start',
        padding: '12px 14px',
        border: '1px solid ' + (on[k] && ok ? C.blueLine : C.line),
        borderRadius: 12,
        background: ok ? '#fff' : C.tint,
      }}
    >
      {box(on[k] && ok, (v) => setOn({ ...on, [k]: v }), t, !ok)}
      <span style={{ flex: 1, minWidth: 0 }}>
        <b>{t}</b>
        {sub(hint)}
      </span>
      {why ? chip(why, 'bad') : chip('Nothing uses it', 'ok')}
    </label>
  );
  return (
    <>
      {back}
      {head(title, 'Choose where. Nothing is deleted where a VM still uses it.')}
      {noAcc.length
        ? card(
            'The account that writes',
            'amber',
            row(
              16,
              <p style={{ margin: 0, flex: '1 1 420px' }}>{'To delete in ' + noAcc.join(' and in ') + ' too, choose the account that writes there first. In IT Factory it works without it.'}</p>,
              btn('Open Settings', () => open('settings')),
            ),
          )
        : null}
      {rows.map((r: any) =>
        card(
          r.name,
          '',
          row(12, h2(r.name), mono(r.cidr), r.vlan ? chip('VLAN ' + r.vlan) : null),
          r.nVms ? (
            <p style={{ margin: 0 }}>
              <b>{n_of(r.nVms, 'VM') + (r.nVms === 1 ? ' uses it: ' : ' use it: ')}</b>
              {r.vms.slice(0, 12).join(', ') + (r.nVms > 12 ? ' and ' + (r.nVms - 12) + ' others' : '') + '.'}
            </p>
          ) : (
            muted('No VM uses it.')
          ),
          <div role="group" aria-label={'Where to delete ' + r.name} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {line(
              'own|' + r.id,
              'IT Factory',
              'The list of Subnets and VLANs' + (r.ips ? ', with ' + n_of(r.ips, 'address', 'addresses') + ' taken in it' : ''),
              r.nVms && !any ? n_of(r.nVms, 'VM') + (r.nVms === 1 ? ' uses it' : ' use it') : r.nVms ? 'Its VMs stay' : '',
              !r.nVms || any,
            )}
            {r.places.map((p: any) => line(key(p), p.clName || 'A cluster not in Components', p.on + (p.what === 'group' || p.name === r.name ? '' : ', under the name ' + p.name), p.why, may(p)))}
          </div>,
          r.places.length ? null : muted('No Prism Central and no vCenter has it.', 14),
        ),
      )}
      {rows.some((r: any) => r.nVms)
        ? tick('Take it off the list anyway', any, setAny, 'In IT Factory only: its VMs keep running, and IT Factory does not follow their addresses there any more.')
        : null}
      <Finish
        call={call}
        toast={toast}
        done={done}
        op="clean"
        body={body}
        look={look}
        word="Delete"
        red
        missing={'Choose where to delete ' + (rows.length === 1 ? 'it.' : 'them.')}
        back={() => {
          location.hash = 'NetAdmin';
        }}
        side={look.p && look.p.info.kept ? card('Kept', 'soft', muted(look.p.info.kept)) : null}
      />
    </>
  );
}

// ---------- 11. To approve
function Answer({ call, toast, done, x }: { call: any; toast: any; done: any; x: any }) {
  const [d, setD] = useState<any>(null),
    [typed, setTyped] = useState(''),
    [reason, setReason] = useState(''),
    [busy, setBusy] = useState(false),
    [err, setErr] = useState('');
  useEffect(() => {
    call('GET', `/api/itops/changes/${x.id}`)
      .then(setD)
      .catch((e: any) => setErr(e.message));
  }, [call, x.id]);
  const send = async (what: string, body: { typed?: string; reason?: string }, said: string) => {
    setBusy(true);
    setErr('');
    try {
      done(await call('POST', `/api/itops/changes/${x.id}/${what}`, body));
      toast(said);
      if (what === 'approve') open('change/' + x.id);
    } catch (e) {
      setErr(errorText(e));
      setBusy(false);
    }
  };
  if (!d) return err ? bad(err) : wait();
  const del = d.steps.some((s: any) => s.gate && /^Delete /.test(s.title));
  return card(
    x.title,
    'soft',
    row(
      12,
      icon(del ? 'bin' : 'two', 24, del ? C.redInk : C.ink),
      h2(x.title),
      <span style={{ marginLeft: 'auto', color: C.muted, fontSize: 15 }}>{x.num + ' · ' + x.envs.join(', ') + ' · ' + x.whoName + ', ' + when(x.at, true)}</span>,
    ),
    x.why ? (
      <p style={{ margin: 0 }}>
        <span style={{ color: C.muted }}>{'Why: '}</span>
        {x.why}
      </p>
    ) : null,
    <Steps rows={d.steps} state waits />,
    err ? bad(err) : null,
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: '14px 28px', paddingTop: 16, borderTop: '1px solid ' + C.line }}>
      <div style={{ flex: '1 1 380px', display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 10 }}>
        {x.typed ? <div style={{ flex: '1 1 180px' }}>{label('Type ' + x.typed + ' to approve', text(typed, setTyped))}</div> : null}
        {btn(del ? 'Approve and delete' : 'Approve', () => send('approve', { typed }, 'Approved: it runs now'), {
          look: del ? 'stop' : 'primary',
          off: busy || (x.typed && typed.trim() !== x.typed),
        })}
      </div>
      <div style={{ flex: '1 1 340px', display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 10 }}>
        <div style={{ flex: '1 1 200px' }}>{label('Why you refuse', text(reason, setReason))}</div>
        {btn('Refuse', () => send('refuse', { reason }, 'Refused'), { off: busy || reason.trim().length < 5 || !x.canRefuse })}
      </div>
    </div>,
    x.canRefuse ? null : muted('Its first steps still run. You can approve now: it then goes on by itself.', 14),
  );
}

function ToApprove({
  call,
  toast,
  done,
  d,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  done: any;
  d: any;
}) {
  const [sel, setSel] = useState('');
  const asked = d.changes.filter((x: any) => x.canAnswer).reverse(), // the oldest first
    mine = d.changes.filter((x: any) => x.waits && x.mine),
    one = asked.find((x: any) => x.id === sel) || asked[0];
  const line = (x: any, b: React.JSX.Element) => (
    <li
      key={x.id}
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: '8px 16px',
        padding: '16px 20px',
        border: '1px solid ' + C.line,
        borderRadius: 16,
      }}
    >
      <span style={{ flex: '1 1 420px', minWidth: 0 }}>
        <b style={{ display: 'block', fontWeight: 600, fontSize: 17 }}>{x.title}</b>
        <span style={{ display: 'block' }}>{x.why}</span>
        <span style={{ display: 'block', fontSize: 15, color: C.muted }}>
          {[x.num + (x.step > 1 ? ', step ' + x.step : ''), x.envs.join(', '), x.mine ? '' : x.whoName, when(x.at, true)].filter(Boolean).join(' · ')}
        </span>
      </span>
      {b}
    </li>
  );
  const list = { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 };
  const take = async (x: any) => {
    try {
      done(await call('POST', `/api/itops/changes/${x.id}/cancel`, {}));
      toast('Taken back');
    } catch (e) {
      toast(errorText(e));
    }
  };
  return (
    <>
      {h2('Asked by another admin (' + asked.length + ')')}
      {d.canAsk ? null : bad('The emergency account cannot approve: sign in with your own account.')}
      {one ? <Answer key={one.id} call={call} toast={toast} done={done} x={one} /> : muted('Nothing waits for you.')}
      {asked.length > 1 ? (
        <ul style={list as any}>
          {asked
            .filter((x: any) => x !== one)
            .map((x: any) =>
              line(
                x,
                btn('Look', () => setSel(x.id), { aria: 'Look: ' + x.title }),
              ),
            )}
        </ul>
      ) : null}
      {mine.length ? h2('Asked by you (' + mine.length + ')') : null}
      {mine.length ? (
        <ul style={list as any}>{mine.map((x: any) => line(x, row(10, chip('Waiting', 'warn'), x.canCancel ? btn('Take it back', () => take(x), { aria: 'Take it back: ' + x.title }) : null)))}</ul>
      ) : null}
    </>
  );
}

// ---------- 12 and 14. One change: running, waiting, written or stopped
function Change({
  call,
  toast,
  done,
  id,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  done: any;
  id: string;
}) {
  const [x, setX] = useState<any>(null),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  const read = useCallback(
    () =>
      call('GET', `/api/itops/changes/${id}`, undefined, true)
        .then((d: any) => {
          setX(d);
          return d;
        })
        .catch((e: any) => setErr(e.message)),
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
  const send = async (what: string, said: string) => {
    setBusy(true);
    try {
      const d = await call('POST', `/api/itops/changes/${id}/${what}`, {});
      done(d);
      toast(said);
      if (d.change && d.change !== id) open('change/' + d.change);
      else await read();
    } catch (e) {
      toast(errorText(e));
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
    // 2.6b (Jerem, 20 December 2026, 20:36: "not sure why environments say (no Environment)")
    ['Environments', x.envs.join() === 'No environment' ? NO_ENV[x.kind] || 'No environment' : x.envs.join(', ')],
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
            vms.length > 1 ? <span style={{ marginLeft: 'auto', fontWeight: 600 }}>{vms.filter((v: any) => v.ok).length + ' of ' + n_of(vms.length, 'VM')}</span> : null,
          ),
          <div
            role="progressbar"
            aria-label="How far it is"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={(t && t.pct) || 0}
            style={{ height: 12, borderRadius: 999, background: C.line, overflow: 'hidden' }}
          >
            <div style={{ width: ((t && t.pct) || 3) + '%', height: '100%', borderRadius: 999, background: C.ink, transition: 'width .5s' }} />
          </div>,
          t ? (
            <p style={{ margin: 0 }}>
              {[at.title, at.detail, t.total ? size(t.done * GIB) + ' of ' + size(t.total * GIB) : '', t.left != null && t.left > 90 ? 'about ' + Math.round(t.left / 60) + ' minutes left' : '']
                .filter(Boolean)
                .join(' · ')}
            </p>
          ) : null,
          row(
            16,
            btn(t && t.stop ? 'It stops after this step' : vms.length > 1 ? 'Stop after this VM' : 'Stop after this step', () => send('stop', 'It stops after what is under way'), {
              off: busy || !t || t.stop,
            }),
            <span style={{ flex: '1 1 420px', color: C.muted, fontSize: 15 }}>
              You can leave this page: the IT Factory server does the work. Running tasks, at the bottom right of every page, shows how far it is.
            </span>,
          ),
        )
      : x.st === 'stopped'
        ? card(
            'Stopped',
            failed ? 'red' : 'amber',
            row(12, icon('warn', 26, failed ? C.redInk : C.ink, 2), h2(failed ? 'It stopped at step ' + x.step : 'Stopped ' + (at.note ? 'during' : 'before') + ' step ' + x.step + ', as asked')),
            at.note ? <p style={{ margin: 0, overflowWrap: 'anywhere' }}>{at.note}</p> : null,
            muted((x.step > 1 ? 'The steps before it are written, and stay.' : 'No step before it.') + withNow(x)),
            row(
              10,
              btn((failed ? 'Write step ' : 'Go on from step ') + x.step + (failed ? ' again' : ''), () => send('again', 'It goes on from step ' + x.step), {
                look: 'primary',
                off: busy,
              }),
              x.refused ? btn('Choose another account', () => open('settings')) : null,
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
                <p style={{ margin: 0, flex: '1 1 420px', color: C.blue }}>
                  <b>{'Step ' + x.step + ' waits for another admin.'}</b>
                  {' Once approved, it goes on by itself: nobody has to come back here.'}
                </p>,
                x.canAnswer ? btn('Answer it', () => open('approve'), { look: 'primary' }) : x.canCancel ? btn('Take it back', () => send('cancel', 'Taken back'), { off: busy }) : null,
              ),
            )
          : x.st === 'refused'
            ? card('Refused', 'red', h2('Refused by ' + x.byName), <p style={{ margin: 0 }}>{x.reason}</p>)
            : x.left
              ? card(
                  'Failed',
                  'red',
                  row(12, icon('warn', 26, C.redInk, 2), h2(x.left === x.n ? 'It failed: nothing was written' : x.left + ' of ' + n_of(x.n, 'step') + ' failed')),
                  <p style={{ margin: 0, overflowWrap: 'anywhere' }}>{(x.steps.find((s: { left: boolean; note: string }) => s.left) || {}).note}</p>,
                  muted((x.left === 1 ? 'It is' : 'They are') + ' checked again first: what something uses since stays.' + withNow(x)),
                  row(
                    10,
                    btn('Write ' + (x.left === 1 ? 'it' : 'them') + ' again', () => send('again', 'It is checked, then written again'), { look: 'primary', off: busy }),
                    x.refused ? btn('Choose another account', () => open('settings')) : null,
                    x.canCreate ? btn('Create again what was deleted', () => send('recreate', 'It is created again'), { off: busy, ic: 'undo' }) : null,
                  ),
                )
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
  return (
    <>
      {crumbs(x.num)}
      {head(x.title, x.place ? 'On ' + x.place + '.' : '', null, stateChip(x))}
      {now}
      {x.undoBy ? muted('Put back or created again by ' + x.undoBy + '.') : null}
      {cols2(
        5,
        3,
        card('Its steps', '', h2('Its steps'), <Steps rows={x.steps} state waits={x.waits} />),
        card(
          'About it',
          '',
          h2('About it'),
          <div style={{ fontSize: 15 }}>
            {about.map(([a, b]: any, i) => (
              <div key={a} style={{ borderTop: i ? '1px solid ' + C.line : 0, display: 'flex', flexWrap: 'wrap', gap: '2px 16px', padding: '10px 0' }}>
                <span style={{ flex: '0 0 120px', color: C.muted }}>{a}</span>
                <span style={{ flex: '1 1 180px', minWidth: 0 }}>{b}</span>
              </div>
            ))}
          </div>,
          x.why ? (
            <p style={{ margin: 0, fontSize: 15 }}>
              <span style={{ color: C.muted }}>{'Why: '}</span>
              {x.why}
            </p>
          ) : null,
        ),
      )}
    </>
  );
}

// ---------- 15. Settings
const ASKS = [
  ['policy', 'A security policy for my application', 'Their VMs, and who must reach them, from what Flow logs saw. The machines of other teams come without their name.'],
  ['container', 'A storage container', 'Its name, about how much space, and on which clusters.'],
  ['copies', 'Copies for my VMs', 'How often, on which site, and if they start there after a disaster.'],
];
function Settings({
  call,
  toast,
  done,
  d,
  accounts,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  done: any;
  d: any;
  accounts: { id: string; name: string }[];
}) {
  const [acc, setAcc] = useState(d.acc),
    [accVc, setAccVc] = useState(d.accVc),
    [ap, setAp] = useState(d.approve),
    [ask, setAsk] = useState(d.ask),
    [rows, setRows] = useState<any>(null),
    [vcRows, setVcRows] = useState<any>(null),
    [busy, setBusy] = useState(''),
    [err, setErr] = useState('');
  const [sure, setSure] = useState<boolean>(!!d.sure), // 2.6b: it may write, whatever its role says
    [reads, setReads] = useState<boolean>(!!d.sure || !!(d.accReads && d.accReads.length));
  const [cls, setCls] = useState<any>([]);
  useEffect(() => {
    call('GET', '/api/itops/lists')
      .then((x: any) => setCls(x.clusters))
      .catch(() => {});
  }, [call]);
  const alone = !d.others.length,
    waitsOff = d.envs.filter((e: any) => d.approve[e] && !ap[e]);
  const test = async () => {
    setBusy('test');
    setRows(null);
    try {
      const got = (await call('POST', '/api/itops/settings/test', { acc })).rows as { may?: boolean | null }[];
      setRows(got);
      setReads(got.some((r) => r.may === false));
    } catch (e) {
      setErr(errorText(e));
    }
    setBusy('');
  };
  const testVc = async () => {
    setBusy('vc');
    setVcRows(null);
    try {
      setVcRows((await call('POST', '/api/itops/settings/test', { acc: accVc, vc: true })).rows);
    } catch (e) {
      setErr(errorText(e));
    }
    setBusy('');
  };
  const save = async () => {
    setBusy('save');
    setErr('');
    try {
      const x = await call('PUT', '/api/itops/settings', { acc, accVc, approve: ap, ask, sure: sure && reads });
      done(x);
      toast(x.change ? 'Saved. Turning the approval off waits for another admin' : 'Saved');
      open('');
    } catch (e) {
      setErr(errorText(e));
      setReads((r) => r || errorText(e).includes('only reads'));
      setBusy('');
    }
  };
  return (
    <>
      {crumbs('Settings')}
      {head('Settings of IT operations', 'Where another admin approves, and the accounts that write in Prism Central and in vCenter.')}
      {card(
        'Approval by another admin',
        '',
        row(12, icon('two', 26, C.blue, 2), h2('Approval by another admin')),
        <p style={{ margin: 0 }}>Choose for each environment what happens with a delete, a security policy moved to Enforce, VMs taken out of a policy or a plan, and a new recovery plan.</p>,
        table(
          'The approval of each environment',
          [
            ['Environment', 19],
            ['Its clusters', 22],
            ['What happens', 40],
            ['Set by', 19],
          ],
          d.envs.map((e: any) => ({
            key: e,
            cells: [
              e,
              words(cls.filter((c: any) => c.env === e).map((c: any) => c.name)) || <span style={{ color: C.muted }}>none</span>,
              twoWay(
                'What happens in ' + e,
                [
                  ['no', 'Runs at once'],
                  ['yes', 'Another admin approves'],
                ],
                ap[e] ? 'yes' : 'no',
                (v) => setAp({ ...ap, [e]: v === 'yes' }),
              ),
              d.approve[e] && d.setBy[e] ? (
                <>
                  {d.setBy[e][0]}
                  {sub(when(d.setBy[e][1], true))}
                </>
              ) : (
                <span style={{ color: C.muted }}>not changed</span>
              ),
            ],
          })),
          760,
        ),
        muted(
          'At first, no environment needs an approval. Creating and renaming never do. A change that touches two environments needs one as soon as one of them does. What admins ask in Disaster recovery follows the same choice.',
        ),
        waitsOff.length ? (
          <p role="status" style={{ margin: 0, padding: '12px 14px', borderRadius: 12, background: C.blueBg, color: C.blue, fontSize: 15 }}>
            {'Turning it off in ' + words(waitsOff) + ' waits for another admin: it stays on until then.'}
          </p>
        ) : null,
      )}
      {cols2(
        1,
        1,
        card(
          'Which environment a change is in',
          '',
          h2('Which environment a change is in'),
          <Checks
            rows={[
              ['info', 'A VM: its category Environment in Prism Central, or else its cluster'],
              ['info', 'A subnet: its environments in Network, or else its clusters'],
              ['info', 'A storage container: its cluster'],
              ['info', 'A policy or a plan: its VMs'],
            ]}
          />,
        ),
        card(
          'Who approves',
          '',
          h2('Who approves'),
          <Checks
            rows={[
              alone
                ? ['warn', 'No other admin has signed in since 2.5a: the approval cannot be turned on yet. Ask one to sign in once.']
                : ['ok', 'Any admin but the one who asks: ' + words(d.others.slice(0, 4)) + (d.others.length > 4 ? ' and ' + (d.others.length - 4) + ' others' : '') + '.'],
              ['info', 'The emergency account cannot approve.'],
              ['info', 'Turning the approval off again waits for another admin too.'],
              ['info', 'What users ask for still goes to a manager in IT demands, and to an admin in Disaster recovery.'],
            ]}
          />,
        ),
      )}
      {card(
        'The account that writes in Prism Central',
        '',
        h2('The account that writes in Prism Central'),
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' }}>
          <div style={{ flex: '0 1 420px' }}>
            {label('Vault account', pick(acc, setAcc, [['', d.accUsed && !d.acc ? 'The one of Disaster recovery: ' + d.accName : 'Choose an account'], ...accounts.map((a: any) => [a.id, a.name])]))}
          </div>
          {btn(busy === 'test' ? 'Trying…' : 'Test it', test, { off: !!busy || (!acc && !d.accUsed) })}
        </div>,
        muted(
          'An account with the role Prism Admin, the same on every Prism Central: it changes subnets, storage containers, VMs, categories, policies and recovery plans. It is not the one of the readings, which only reads. It opens without approval in the vault, so IT Factory can use it by itself.',
        ),
        reads ? tick('This account may write, whatever its role says', sure, setSure, 'Tick it only when you are sure: IT Factory read in Prism Central that its role only reads.') : null,
        rows ? (
          <Checks
            rows={
              rows.length
                ? rows.map((r: any) => [
                    !r.ok || r.may === false ? 'bad' : r.may ? 'ok' : 'warn',
                    r.pc +
                      ': ' +
                      r.said +
                      (r.ok ? ' Nutanix API ' + [...new Set(Object.values(r.has).filter(Boolean))].join(', ') + ', used as ' + [...new Set(Object.values(r.use))].join(', ') + '.' : ''),
                  ])
                : [['warn', 'No Prism Central has an address in Components.']]
            }
          />
        ) : null,
      )}
      {d.vcs
        ? card(
            'The account that writes in vCenter',
            '',
            h2('The account that writes in vCenter'),
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' }}>
              <div style={{ flex: '0 1 420px' }}>{label('Vault account for vCenter', pick(accVc, setAccVc, [['', 'None: vCenter is only read'], ...accounts.map((a: any) => [a.id, a.name])]))}</div>
              {btn(busy === 'vc' ? 'Trying…' : 'Test it', testVc, { off: !!busy || !accVc, aria: 'Test the account of vCenter' })}
            </div>,
            muted('For New subnet and Delete: the port groups. The readings keep their own read-only account. It needs three privileges, on the whole vCenter:'),
            <Checks
              rows={[
                ['info', 'Host, Configuration, Network configuration: a standard vSwitch'],
                ['info', 'dvPort group, Create: a dvSwitch'],
                ['info', 'dvPort group, Delete: a dvSwitch'],
              ]}
            />,
            vcRows ? <Checks rows={vcRows.length ? vcRows.map((r: any) => [r.ok ? 'ok' : 'bad', r.pc + ': ' + r.said]) : [['warn', 'No vCenter has an address in Components.']]} /> : null,
          )
        : null}
      {card(
        'What people may ask for',
        '',
        h2('What people may ask for'),
        <p style={{ margin: 0 }}>In IT demands. A manager approves first, then you open the operation, filled in from what they ask. They see only their own VMs.</p>,
        ASKS.map(([k, t, hint]) => <Fragment key={k}>{tick(t, ask[k], (v: any) => setAsk({ ...ask, [k]: v }), hint)}</Fragment>),
        <div style={{ maxWidth: 320 }}>
          {label(
            'How long it usually takes',
            text(ask.time, (v) => setAsk({ ...ask, time: v.slice(0, 40) })),
            'People read it in the form',
          )}
        </div>,
      )}
      {err ? bad(err) : null}
      {row(
        12,
        btn('Save', save, { look: 'primary', off: !!busy }),
        btn('Cancel', () => open('')),
      )}
    </>
  );
}

// ---------- the page
// What an IT demand asks, on top of the form it fills in.
const Asked = ({ ask }: { ask: any }) =>
  card(
    'IT demand',
    'blue',
    <p style={{ margin: 0, color: C.blue }}>
      <b>{ask.num + ', asked by ' + ask.who + (ask.needed ? ', needed by ' + when(ask.needed) : '') + '. '}</b>
      {ask.why}
    </p>,
    ...ask.notes.map((x: any) => (
      <p key={x} style={{ margin: 0, color: C.blue }}>
        {'To add by hand: ' + x + '.'}
      </p>
    )),
    ask.ask.gone ? <p style={{ margin: 0, color: C.blue }}>{n_of(ask.ask.gone, 'VM') + ' of the demand ' + (ask.ask.gone === 1 ? 'is' : 'are') + ' not in the last reading any more.'}</p> : null,
    <p style={{ margin: 0, color: C.blue }}>{'The form below is filled in from it. Once written, the demand is done, and ' + ask.who + ' reads it there.'}</p>,
  );

export function ItopsView({
  call,
  toast,
  set,
  accounts,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  set: (o: Partial<Store>) => void;
  accounts: { id: string; name: string }[];
}) {
  const [p, a, b] = location.hash.slice(1).split('/').map(decodeURIComponent);
  const view = p === 'Operations' ? a || '' : '';
  const [d, setD] = useState<any>(null),
    [names, setNames] = useState(0),
    [idle, setIdle] = useState(0),
    [ask, setAsk] = useState<any>(undefined),
    [err, setErr] = useState('');
  const demand = ['policy', 'container', 'protect'].includes(view) ? b || '' : '';
  const done = useCallback(
    (x: any) => {
      if (x && x.itops) setD(x.itops);
      if (x && x.state) set(x.state);
    },
    [set],
  );
  useEffect(() => {
    call('GET', '/api/itops')
      .then(setD)
      .catch((e: any) => setErr(e.message));
    if (!view) {
      call('GET', '/api/itops/names')
        .then((x) => setNames(x.nSubnets + x.nContainers))
        .catch(() => {});
      call('GET', '/api/itops/unused')
        .then((x) => setIdle(x.rows.length))
        .catch(() => {});
    }
  }, [call, view]);
  const busy = !!d && d.changes.some((x: any) => x.st === 'running');
  useEffect(() => {
    if (view && view !== 'approve') return undefined;
    const t = setInterval(() => call('GET', '/api/itops', undefined, true).then(setD, () => {}), busy ? 4000 : 30000);
    return () => clearInterval(t);
  }, [busy, view, call]);
  useEffect(() => {
    if (!demand) setAsk(null);
    else
      call('GET', `/api/itops/asked/${demand}`)
        .then(setAsk)
        .catch((e: any) => {
          toast(e.message);
          setAsk(null);
        });
  }, [demand, call, toast]);
  const wrap = (...kids: any) => <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>{kids}</div>;
  if (err) return wrap(bad(err));
  if (!d || (demand && ask === undefined)) return wrap(wait());
  const o = { call, toast, done };
  const VIEWS: any = {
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
  if (view === 'change' && b) return wrap(<Change key={b} {...o} id={b} />);
  if (view === 'settings') return wrap(<Settings {...o} d={d} accounts={accounts} />);
  if (view === 'nets' && b) return wrap(<GoneNets key={b} {...o} ids={b} />); // 2.5d: in IT Factory, it works without the account that writes
  if (VIEWS[view] && view !== 'nets' && d.accUsed)
    return wrap(
      ask && ask.num ? <Asked ask={ask} /> : null,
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
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 6 }}>
        {btn('Settings', () => open('settings'))}
        {d.accName ? muted('Writes with ' + d.accName + (d.accVcName ? ', and ' + d.accVcName + ' in vCenter' : ''), 14) : null}
      </div>,
    ),
    tabs(
      'Views',
      [
        ['ops', 'Operations', '#Operations'],
        ['approve', 'To approve (' + n + ')', '#Operations/approve'],
      ],
      view === 'approve' ? 'approve' : 'ops',
    ),
    view === 'approve' ? <ToApprove {...o} d={d} /> : <Home d={d} names={names} idle={idle} />,
  );
}
