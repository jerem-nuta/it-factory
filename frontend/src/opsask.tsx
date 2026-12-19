import { errorText } from './core/words';
import { Fragment } from 'react';
// 2.5a: what people ask of IT operations, in IT demands: #OpsAsk/policy, #OpsAsk/container, #OpsAsk/copies. A manager approves, then an
// admin writes it. They see only their own VMs; the machines of other teams come without their name and their address (itopsask.py).
import React from 'react';
import { USER as C, icon, kit, n_of, words } from './kit';
import type { ApiAnswer, ApiBody, Method } from './core/api';

const h = React.createElement;
const { useState, useEffect, useRef } = React;
const { BOX, Checks, bad, box, btn, card, cols2, h2, head, label, mono, muted, numH2, pick, radio, row, sub, table, text, tick, wait } = kit(C);

const KIND: any = {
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
const crumbs = (k: string) => (
  <nav aria-label="Where you are" style={{ display: 'flex', flexWrap: 'wrap', gap: 8, fontSize: 15 }}>
    <a href="#Demands" style={{ color: C.link, fontWeight: 500 }}>
      IT demands
    </a>
    <span aria-hidden style={{ color: C.muted }}>
      ›
    </span>
    <span>My VMs</span>
    <span aria-hidden style={{ color: C.muted }}>
      ›
    </span>
    <b aria-current="page" style={{ fontWeight: 600 }}>
      {KIND[k][0]}
    </b>
  </nav>
);
const none = (d: any) =>
  d.vms.length
    ? null
    : card(
        'Your VMs',
        'amber',
        <b>IT Factory knows no VM of yours.</b>,
        muted('Yours are the VMs you own in Prism Central, and those of a project named after one of your teams. Ask an admin to set their owner or their project.'),
      );
const end = (e: any) =>
  e.lock ? (
    <span>
      {icon('lock', 16, C.muted)} {e.t}
      {e.sub ? sub(e.sub) : null}
    </span>
  ) : (
    <span>
      {e.t}
      {e.sub ? sub(e.sub) : null}
    </span>
  );

// What happens once it is sent, beside every form.
const Next = ({ kind, time }: { kind: any; time: any }) =>
  card(
    'What happens next',
    '',
    h2('What happens next'),
    <ol style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 14 }}>
      {[['You send it', 'It gets a number, such as DEM-0061.'], ['A manager approves', 'Never the person who asks.'], ...(NEXT as any)[kind]].map(([t, x]: any, i) => (
        <li key={t} style={{ display: 'flex', gap: 14 }}>
          <span
            aria-hidden
            style={{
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
            }}
          >
            {i + 1}
          </span>
          <span>
            <b style={{ fontWeight: 600 }}>{t}</b>
            {sub(x)}
          </span>
        </li>
      ))}
    </ol>,
    time ? muted('Usually ' + time + '.') : null,
  );

// The VMs of this person, to tick.
function Mine({ d, on, set, tiers, seen }: { d: any; on: any; set: React.Dispatch<React.SetStateAction<Record<string, never>>>; tiers?: any; seen: any }) {
  const [q, setQ] = useState('');
  const rows = d.vms.filter((v: any) => !q.trim() || (v.n + ' ' + v.app + ' ' + v.cl + ' ' + v.tier).toLowerCase().includes(q.trim().toLowerCase()));
  const put = (v: any, o: { on: boolean; tier?: string }) => set({ ...on, [v.ref]: { ...(on[v.ref] || { tier: v.tier }), ...o } });
  return (
    <>
      {d.vms.length > 8 ? (
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          aria-label="Find a VM"
          placeholder="Find a VM: name, application or cluster"
          style={{ ...BOX, border: 0, background: C.soft } as any}
        />
      ) : null}
      {table(
        'Your VMs',
        [['', 7], ['VM', 35], ...(tiers ? [['What it does', 28]] : [['Runs on', 28]]), [tiers ? 'Today' : 'Copies today', 30]],
        rows.map((v: any) => ({
          key: v.ref,
          name: 1,
          cells: [
            box(on[v.ref] && on[v.ref].on, (x) => put(v, { on: x }), v.n),
            <>
              {v.n}
              {sub(tiers ? v.cl : n_of(v.gib, 'GiB', 'GiB'))}
            </>,
            tiers
              ? pick((on[v.ref] || v).tier || '', (x) => put(v, { tier: x, on: true }), [['', 'Not said'], ...tiers.map((x: any) => [x, x])], {
                  small: true,
                  aria: 'What ' + v.n + ' does',
                })
              : v.cl + (v.site !== v.cl ? ', ' + v.site : ''),
            seen(v),
          ],
        })),
        560,
      )}
    </>
  );
}

function Policy({ call, d, send, busy, err }: { call: any; d: any; send: any; busy: any; err: any }) {
  const [on, setOn] = useState<any>({}),
    [app, setApp] = useState(''),
    [rules, setRules] = useState<any[]>([]),
    [look, setLook] = useState(''),
    [more, setMore] = useState<{ who: string; tier: string; proto: string; port: string }[]>([]),
    [why, setWhy] = useState(''),
    [needed, setNeeded] = useState('');
  const picked = d.vms.filter((v: any) => on[v.ref] && on[v.ref].on).map((v: any) => ({ ref: v.ref, tier: on[v.ref].tier || '' }));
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
        setRules((old) => x.rules.map((r: any) => ({ ...r, on: (old.find((o) => o.k === r.k) || r).on })));
        setLook('');
      } catch (e) {
        if (me === n.current) setLook(errorText(e));
      }
    }, 500);
    return () => clearTimeout(t);
  }, [key, call]);
  const tiers = [...new Set(picked.map((v: any) => v.tier).filter(Boolean))];
  const up = (i: number, o: { who?: string; tier?: string; proto?: string; port?: string }) => setMore(more.map((x, k) => (k === i ? { ...x, ...o } : x)));
  const go = () =>
    send({
      app: app.trim(),
      vms: picked,
      rules: rules.filter((r) => r.on).map((r) => r.k),
      more: more.filter((x) => x.who.trim() || x.port.trim()),
      why,
      needed,
    });
  return (
    <Form
      kind="policy"
      time={d.time}
      go={go}
      busy={busy}
      err={err}
      why={why}
      setWhy={setWhy}
      needed={needed}
      setNeeded={setNeeded}
      n={3}
      off={!picked.length || !app.trim()}
      parts={[
        card(
          'Your VMs',
          '',
          numH2(1, 'Your VMs'),
          muted('Only yours: the VMs you own in Prism Central, and those of your projects.'),
          <div style={{ maxWidth: 380 }}>
            {label(
              'Your application',
              text(app, (v) => setApp(v.slice(0, 60)), { ph: 'Web shop' }),
              'Its name, as people call it',
            )}
          </div>,
          <Mine d={d} on={on} set={setOn} tiers={d.tiers} seen={(v: any) => (v.sec.length ? 'In ' + words(v.sec) : 'In no policy')} />,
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
          ...more.map((x, i) => (
            <fieldset
              key={'m' + i}
              style={{
                margin: 0,
                padding: '12px 14px',
                border: '1px solid ' + C.line,
                borderRadius: 14,
                display: 'flex',
                flexWrap: 'wrap',
                gap: 12,
                alignItems: 'flex-end',
                minWidth: 0,
              }}
            >
              <legend style={{ padding: '0 6px', fontSize: 14, color: C.muted }}>Someone else</legend>
              {label(
                'Who',
                text(x.who, (v) => up(i, { who: v.slice(0, 80) }), { ph: 'A name, an address or a range', small: true }),
                '',
                200,
              )}
              {label(
                'Reaches',
                pick(x.tier, (v) => up(i, { tier: v }), [['', 'All of them'], ...tiers.map((t) => [String(t), String(t)])], { small: true }),
                '',
                130,
              )}
              {label(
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
              )}
              {label(
                'Port',
                text(x.port, (v) => up(i, { port: v.slice(0, 40) }), { ph: '443', small: true, w: 80 }),
                '',
                100,
              )}
              {btn('Remove', () => setMore(more.filter((_, k) => k !== i)), { small: true, aria: 'Remove ' + (x.who || 'this line') })}
            </fieldset>
          )),
          picked.length && more.length < 20
            ? row(
                10,
                btn('Someone else must reach them', () => setMore([...more, { who: '', tier: '', proto: 'TCP', port: '' }]), { small: true }),
              )
            : null,
        ),
      ]}
      top={none(d)}
    />
  );
}

function Container({ d, send, busy, err }: { d: any; send: any; busy: any; err: any }) {
  const [f, setF] = useState({ name: '', tib: '' }),
    [on, setOn] = useState<any>({}),
    [why, setWhy] = useState(''),
    [needed, setNeeded] = useState('');
  const ids = Object.keys(on).filter((k) => on[k]);
  return (
    <Form
      kind="container"
      time={d.time}
      go={() => send({ name: f.name.trim(), tib: f.tib.trim(), clusters: ids, why, needed })}
      busy={busy}
      err={err}
      why={why}
      setWhy={setWhy}
      needed={needed}
      setNeeded={setNeeded}
      n={3}
      off={!f.name.trim() || !f.tib.trim() || !ids.length}
      parts={[
        card(
          'The container',
          '',
          numH2(1, 'The container'),
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16 }}>
            {label(
              'Name',
              text(f.name, (v) => setF({ ...f, name: v.slice(0, 75) }), { ph: 'shop-data' }),
              'Letters, digits, dots, dashes',
            )}
            {label(
              'About how much space, in TiB',
              text(f.tib, (v) => setF({ ...f, tib: v.slice(0, 8) }), { ph: '5' }),
              'The admins set the limit from it',
            )}
          </div>,
        ),
        card(
          'Where',
          '',
          numH2(2, 'Where'),
          muted('The clusters where your VMs run, and the one of their copies if they have some: the copies look for the same name.'),
          ...d.sites.map((s: any) => (
            <fieldset
              key={s.name}
              style={{
                margin: 0,
                padding: '12px 16px',
                border: '1px solid ' + C.line,
                borderRadius: 14,
                display: 'flex',
                flexWrap: 'wrap',
                gap: '10px 22px',
                minWidth: 0,
              }}
            >
              <legend style={{ padding: '0 6px', fontWeight: 600 }}>{s.name}</legend>
              {s.clusters.map((c: any) => (
                <Fragment key={c.id}>{tick(c.name, on[c.id], (v: any) => setOn({ ...on, [c.id]: v }), c.env)}</Fragment>
              ))}
            </fieldset>
          )),
        ),
      ]}
    />
  );
}

function Copies({ d, send, busy, err }: { d: any; send: any; busy: any; err: any }) {
  const [on, setOn] = useState<any>({}),
    [f, setF] = useState({ app: '', every: '3600', site: '', start: true }),
    [why, setWhy] = useState(''),
    [needed, setNeeded] = useState('');
  const picked = d.vms.filter((v: any) => on[v.ref] && on[v.ref].on),
    here = picked[0] || null;
  // a site where a copy can go: it has another cluster than the one of the VMs
  const sites = d.sites.filter((s: any) => s.clusters.some((c: any) => !here || c.id !== here.clId)),
    other = sites.filter((s: any) => !here || s.name !== here.site);
  const site = sites.some((s: any) => s.name === f.site) ? f.site : ((other[0] || sites[0]) && (other[0] || sites[0]).name) || '';
  return (
    <Form
      kind="copies"
      time={d.time}
      go={() => send({ app: f.app.trim(), vms: picked.map((v: any) => ({ ref: v.ref })), every: Number(f.every), site, start: f.start, why, needed })}
      busy={busy}
      err={err}
      why={why}
      setWhy={setWhy}
      needed={needed}
      setNeeded={setNeeded}
      n={3}
      off={!picked.length || !f.app.trim() || !site}
      parts={[
        card(
          'Your VMs',
          '',
          numH2(1, 'Your VMs'),
          muted('Only yours: the VMs you own in Prism Central, and those of your projects.'),
          <div style={{ maxWidth: 380 }}>
            {label(
              'Your application',
              text(f.app, (v) => setF({ ...f, app: v.slice(0, 60) }), { ph: 'Web shop' }),
              'Its name, as people call it',
            )}
          </div>,
          <Mine d={d} on={on} set={setOn} seen={(v: any) => (v.pp.length ? words(v.pp) : 'none')} />,
        ),
        card(
          'How often, and where',
          '',
          numH2(2, 'How often, and where'),
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16 }}>
            {label(
              'A copy',
              pick(f.every, (v) => setF({ ...f, every: v }), d.every),
              'What you can lose: the work since the last copy',
            )}
            {label(
              'On the site',
              pick(site, (v) => setF({ ...f, site: v }), sites.length ? sites.map((s: any) => [s.name, s.name]) : [['', 'No other site']]),
              here ? 'Your VMs run in ' + here.site : 'Not the one of your VMs',
            )}
          </div>,
          <div role="radiogroup" aria-label="After a disaster" style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
            {radio('oa-start', 'They start on that site after a disaster', 'With a recovery plan, tested apart from the real network.', f.start, () => setF({ ...f, start: true }))}
            {radio('oa-start', 'Only keep the copies', 'Nothing starts by itself: an admin brings a VM back when you ask.', !f.start, () => setF({ ...f, start: false }))}
          </div>,
        ),
      ]}
      top={none(d)}
    />
  );
}

// The frame of the three forms: their parts, why and when, the last button, and what happens next.
function Form({
  kind,
  time,
  parts,
  top,
  n,
  why,
  setWhy,
  needed,
  setNeeded,
  go,
  busy,
  err,
  off,
}: {
  kind: any;
  time: any;
  parts: React.JSX.Element[];
  top?: null | React.JSX.Element;
  n: number;
  why: string;
  setWhy: React.Dispatch<React.SetStateAction<string>>;
  needed: string;
  setNeeded: React.Dispatch<React.SetStateAction<string>>;
  go: any;
  busy: any;
  err: any;
  off: boolean;
}) {
  return (
    <>
      {crumbs(kind)}
      {head(KIND[kind][0], KIND[kind][1])}
      {top || null}
      {cols2(
        3,
        2,
        <>
          {parts}
          {card(
            'Why, and when',
            '',
            numH2(n, 'Why, and when'),
            <div>
              {label(
                'What it is for',
                <textarea
                  aria-label="What it is for"
                  value={why}
                  onChange={(e) => setWhy(e.target.value.slice(0, 2000))}
                  rows={3}
                  style={{ ...BOX, minHeight: 84, padding: '12px 14px', resize: 'vertical' } as any}
                />,
                'The manager reads it before answering',
              )}
            </div>,
            <div style={{ maxWidth: 260 }}>
              {label('Needed by', <input type="date" aria-label="Needed by" value={needed} onChange={(e) => setNeeded(e.target.value)} style={BOX as any} />, 'If there is a date')}
            </div>,
          )}
          {err ? bad(err) : null}
          {row(
            12,
            btn(busy ? 'Sending…' : 'Send to a manager', go, { look: 'primary', off: busy || off || why.trim().length < 10 }),
            btn('Cancel', () => (location.hash = 'Demands')),
          )}
        </>,
        <Next kind={kind} time={time} />,
      )}
    </>
  );
}

export function OpsAskView({
  call,
  toast,
  sent,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  sent: any;
}) {
  const kind = location.hash.slice(1).split('/')[1] || '';
  const [d, setD] = useState<any>(null),
    [off, setOff] = useState(''),
    [busy, setBusy] = useState(false),
    [err, setErr] = useState('');
  useEffect(() => {
    if (!KIND[kind]) location.hash = 'Demands';
    else
      call('GET', `/api/ops-ask/${kind}`)
        .then(setD)
        .catch((e: any) => setOff(e.message));
  }, [kind, call]);
  const send = async (body: any) => {
    setBusy(true);
    setErr('');
    try {
      const x = await call('POST', `/api/ops-ask/${kind}`, body);
      toast(x.num + ' sent: a manager approves first');
      sent(x);
    } catch (e) {
      setErr(errorText(e));
      setBusy(false);
    }
  };
  const wrap = (...kids: any) => <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>{kids}</div>;
  if (off) return wrap(crumbs(kind), head(KIND[kind][0], off), <Checks rows={[['info', 'The admins turn it on in Administration, IT operations, Settings.']]} />);
  if (!d) return wrap(wait());
  return wrap(h({ policy: Policy, container: Container, copies: Copies }[kind] as any, { call, d, send, busy, err }));
}
