import { accName } from './core/accounts';
import { errorText } from './core/words';
// 2.3c, Disaster recovery (Jerem, 16 December 13:07 to 14:34, as the 2.4 sample showed it): for admins the overview, the
// recovery plans with their network mappings, the subnet pairs, the requests to answer and the settings; for everyone their
// applications, Ask for a recovery plan (built from a category, existing or new, with a business justification) and Take it out (the
// owner of a VM, with a reason). Everything comes from /api/dr. Who approves (2.5c): an admin, what a user asks; another admin, what an
// admin asks in an environment where IT operations says so (Settings), and nobody elsewhere.
import React from 'react';
import { NotUsed, useUnused, words } from './kit';
import type { Account } from './core/answers';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { JSX } from 'react';
import type { Dr } from './core/answers';

export interface WKept {
  step: number;
  kind: string;
  plan: string;
  planId: string;
  pc: any;
  toPc: any;
  toCls: any[];
  mode: string;
  key: string;
  value: string;
  pick: string;
  vms: any;
  order: string;
  tests: boolean;
  policy: string;
  why: string;
  look: any;
}

const C = {
  navy: '#101a3a',
  blue: '#2346e8',
  line: '#dce1ee',
  soft: '#eef1f8',
  pale: '#f6f8fd',
  grey: '#55607f',
  red: '#9b1219',
  redBg: '#fde8e6',
  amber: '#7a4d00',
  amberBg: '#fff4d6',
  green: '#14532d',
  greenBg: '#dff3e4',
};
const MONO = "'JetBrains Mono', Consolas, monospace";
const PILL: any = { ok: [C.green, C.greenBg], wa: [C.amber, C.amberBg], no: [C.red, C.redBg], in: [C.navy, C.soft] };
const pill = (kind: string, text?: string, key?: string) => (
  <span
    key={key}
    style={{
      display: 'inline-flex',
      alignItems: 'center',
      minHeight: 26,
      padding: '0 10px',
      borderRadius: 999,
      fontSize: 13,
      fontWeight: 650,
      color: PILL[kind][0],
      background: PILL[kind][1],
      whiteSpace: 'nowrap',
    }}
  >
    {text}
  </span>
);
const btn = (label: string, onClick: (() => Promise<void>) | (() => void), o: { small?: boolean; primary?: boolean; key?: string; disabled?: boolean; pressed?: boolean } = {}) => (
  <button
    key={o.key}
    type="button"
    onClick={onClick}
    disabled={o.disabled}
    aria-pressed={o.pressed}
    style={{
      minHeight: o.small ? 36 : 44,
      padding: o.small ? '0 12px' : '0 18px',
      borderRadius: 12,
      border: o.primary ? 0 : '1px solid ' + C.blue,
      background: o.primary ? C.blue : o.pressed ? C.navy : '#fff',
      color: o.primary || o.pressed ? '#fff' : C.blue,
      fontWeight: 600,
      font: 'inherit',
      cursor: o.disabled ? 'default' : 'pointer',
      opacity: o.disabled ? 0.5 : 1,
    }}
  >
    {label}
  </button>
);
const card = ((children: React.JSX.Element[] | (React.JSX.Element | null)[], o: { label?: string; soft?: boolean } = {}) => (
  <section
    aria-label={o.label}
    style={{
      border: '1px solid ' + C.line,
      borderRadius: 16,
      padding: 18,
      background: (o as any).soft ? C.pale : '#fff',
      display: 'flex',
      flexDirection: 'column',
      gap: 12,
      minWidth: 0,
    }}
  >
    {children}
  </section>
)) as any;
const h2 = (t: string) => <h2 style={{ margin: 0, fontSize: 20, fontWeight: 650 }}>{t}</h2>;
const muted = (t: string, key?: string) => (
  <p key={key} style={{ margin: 0, color: C.grey, fontSize: 15, maxWidth: '80ch' }}>
    {t}
  </p>
);
const th = (t: string, w: string) => (
  <th scope="col" style={{ width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line }}>
    {t}
  </th>
);
const td = (x: JSX.Element | JSX.Element[] | string | null | (JSX.Element | null)[], o?: { fontSize: number }) => (
  <td style={{ padding: '10px', borderBottom: '1px solid ' + C.line, verticalAlign: 'top', ...(o || {}) }}>{x}</td>
);
const table = (head: React.JSX.Element[], rows: any, min: number) => (
  <div style={{ overflowX: 'auto' }}>
    <table style={{ width: '100%', minWidth: min || 700, borderCollapse: 'collapse' }}>
      <thead>
        <tr>{head}</tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>
  </div>
);
const input = (o: { width?: number; minWidth?: number; minHeight?: number; padding?: number }) => ({
  minHeight: 42,
  padding: '0 12px',
  borderRadius: 10,
  border: '1px solid #8a94b3',
  font: 'inherit',
  background: '#fff',
  color: C.navy,
  ...o,
});
const field = (label: string, el: React.JSX.Element, key?: string) => (
  <label key={key} style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, color: C.grey, minWidth: 0 }}>
    {label}
    {el}
  </label>
);
const MAP: any = { ok: ['ok', 'Mapped'], missing: ['no', 'Subnet missing'], differs: ['wa', 'Gateway differs'], prism: ['wa', 'Differs from Prism'] };
const REQ = {
  wait: ['wa', 'Waiting for an admin'],
  writing: ['in', 'Being written'],
  written: ['ok', 'Approved and written'],
  failed: ['no', 'A step failed'],
  refused: ['no', 'Refused'],
  cancelled: ['in', 'Cancelled'],
};
const NO_ENV = 'No environment';
// Environments in a sentence: "in Production and Lab", "for VMs with no environment"
const inEnvs = (xs: any) =>
  [words(xs.filter((e: any) => e !== NO_ENV)) && 'in ' + words(xs.filter((e: any) => e !== NO_ENV)), xs.includes(NO_ENV) && 'for VMs with no environment'].filter(Boolean).join(' and ');
const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);
// The state of a request, with who it waits for
const state = (r: any) =>
  r.st === 'wait'
    ? ['wa', r.mine && r.canWrite ? 'Waiting for you' : r.mine && r.on.length ? 'Waiting for another admin' : 'Waiting for an admin']
    : r.st === 'written' && (!r.by || r.by === r.who)
      ? ['ok', 'Written']
      : (REQ as any)[r.st] || ['in', r.st];
const KIND = { new: 'New recovery plan', add: 'VMs added to a plan', out: 'VM taken out', fix: 'Network mappings fixed' };
const STEP = { done: ['ok', 'Done'], exists: ['ok', 'There already'], failed: ['no', 'Failed'] };
const when = (iso: string) => {
  const d = new Date(iso || '');
  return isNaN(d as any) ? '' : d.toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
};
const steps = (list: any) => (
  <ol style={{ margin: 0, paddingLeft: 22, display: 'flex', flexDirection: 'column', gap: 6 }}>
    {list.map((s: any, i: number) => (
      <li key={i}>
        <strong>{s.what}</strong>
        {': '}
        {s.detail} {s.state ? (pill as any)(...((STEP as any)[s.state] || ['in', s.state])) : null}
        {s.note ? <div style={{ color: s.state === 'failed' ? C.red : C.grey, fontSize: 14 }}>{s.note}</div> : null}
      </li>
    ))}
  </ol>
);

// ---------- admins

function Overview({ d, open }: { d: any; open: any }) {
  const o = d.overview;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {o.pairs.length
        ? o.pairs.map((p: any) =>
            card(
              [
                <div key="r" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 14 }}>
                  {h2(p.from + ' to ' + p.to)}
                  {pill('ok', 'Paired by a protection policy or a plan')}
                </div>,
                <div key="f" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 14 }}>
                  <div style={{ padding: 14, borderRadius: 14, background: C.soft, minWidth: 200 }}>
                    <strong>{p.from}</strong>
                    <div style={{ color: C.grey, fontSize: 14 }}>Where the VMs run</div>
                  </div>
                  <span aria-hidden style={{ fontSize: 24, color: C.blue }}>
                    →
                  </span>
                  <div style={{ padding: 14, borderRadius: 14, background: C.soft, minWidth: 200 }}>
                    <strong>{p.to}</strong>
                    <div style={{ color: C.grey, fontSize: 14 }}>Where they start after a disaster</div>
                  </div>
                </div>,
                muted(p.plans.length ? 'Recovery plans: ' + p.plans.join(', ') + '.' : 'No recovery plan yet between them.', 'p'),
              ],
              { label: p.from + ' to ' + p.to },
            ),
          )
        : muted('No protection policy or recovery plan between two Prism Centrals in the last readings.')}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
        {[
          [
            'VMs in a recovery plan',
            o.inPlan,
            nOf(
              o.pairs.reduce((a: any, p: any) => a + p.plans.length, 0),
              'recovery plan',
            ),
          ],
          ['Protected, in no recovery plan', o.noPlan, o.noPlanApps.join(', ')],
          ['Not protected', o.bare, o.bareApps.join(', ')],
        ].map(([t, n, s]: any) => (
          <div key={t} style={{ padding: 16, borderRadius: 16, background: C.pale, border: '1px solid ' + C.line }}>
            <div style={{ color: C.grey, fontSize: 14 }}>{t}</div>
            <div style={{ fontSize: 32, fontWeight: 700 }}>{n}</div>
            <div style={{ color: C.grey, fontSize: 14 }}>{s}</div>
          </div>
        ))}
      </div>
      {card(
        [
          h2('What needs you'),
          o.needs.length
            ? table(
                [th('State', '18%'), th('Recovery plan', '62%'), th('', '20%')],
                o.needs.map((x: any) => (
                  <tr key={x.id}>
                    {td((pill as any)(...MAP[x.state]))}
                    {td([
                      <strong key="n">{x.plan}</strong>,
                      <div key="w" style={{ color: C.grey, fontSize: 14 }}>
                        {x.why}
                      </div>,
                    ])}
                    {td(btn('Look and fix', () => open(x.id), { small: true }))}
                  </tr>
                )),
                600,
              )
            : muted('Every recovery plan maps every subnet of its VMs.'),
        ],
        { label: 'What needs you' },
      )}
    </div>
  );
}
const nOf = (n: any, w: string) => n + ' ' + w + (n === 1 ? '' : 's');

function Plans({
  d,
  sel,
  open,
  call,
  reload,
  toast,
}: {
  d: any;
  sel: string;
  open: React.Dispatch<React.SetStateAction<string>>;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  reload: () => Promise<void>;
  toast: (t: string) => void;
}) {
  const [look, setLook] = React.useState<any>(null);
  const idle = useUnused(call, d.admin);
  const plans = d.overview.plans;
  const p = plans.find((x: any) => x.id === sel);
  if (!p)
    return plans.length
      ? table(
          [th('Recovery plan', '20%'), th('From, to', '22%'), th('Starts', '24%'), th('VMs', '8%'), th('Networks', '14%'), th('', '12%')],
          plans.map((x: any) => (
            <tr key={x.id}>
              {td([<strong key="n">{x.name}</strong>, <NotUsed key="u" rows={idle} what="plan" is={(r: any) => r.id === x.id} />])}
              {td(x.from + ' → ' + x.to, { fontSize: 14 })}
              {td(x.cats.join(', ') || 'by name', { fontSize: 14 })}
              {td(String(x.vms))}
              {td((pill as any)(...MAP[x.state]))}
              {td(btn('Open', () => open(x.id), { small: true }))}
            </tr>
          )),
          800,
        )
      : muted('No recovery plan in the last readings of the Prism Centrals. Ask for one in My applications, or make one in Prism Central.');
  const check = async () => {
    try {
      setLook(await call('POST', '/api/dr/fix', { pc: p.pc, plan: p.id }));
    } catch (e) {
      toast(errorText(e));
    }
  };
  const write = async () => {
    try {
      await call('POST', '/api/dr/fix', { pc: p.pc, plan: p.id, write: true });
      setLook(null);
      toast('Writing in Prism Central: follow it in the requests.');
      reload();
    } catch (e) {
      toast(errorText(e));
    }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div>{btn('Back to the list', () => open(''), { small: true })}</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 16 }}>
        {card(
          [
            h2(p.name),
            <dl key="dl" style={{ margin: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '6px 14px' }}>
              {[
                ['From', p.from + (p.fromCls.length ? ', ' + p.fromCls.join(', ') : '')],
                ['To', p.to + (p.toCls.length ? ', ' + p.toCls.join(', ') : '')],
                ['VMs', p.vms + (p.cats.length ? ', by category ' + p.cats.join(', ') : ', by name')],
              ].flatMap(([k, v]) => [
                <dt key={k} style={{ color: C.grey }}>
                  {k}
                </dt>,
                <dd key={k + 'v'} style={{ margin: 0 }}>
                  {v}
                </dd>,
              ])}
            </dl>,
            <ol key="st" style={{ margin: 0, paddingLeft: 22 }}>
              {p.stages.map((s: any, i: number) => (
                <li key={i}>{(s.cats.join(' and ') || 'by name') + ': ' + (s.vms.join(', ') || 'no VM of yours') + (s.delay ? ', then ' + s.delay + ' s' : '')}</li>
              ))}
            </ol>,
          ],
          { label: 'What it starts' },
        )}
        {card([h2('Last test failover'), muted('A test failover runs in Prism Central, on the test subnets, and is cleaned up there. Its result is not read yet.', 'm')], {
          label: 'Last test',
          soft: true,
        })}
      </div>
      {card(
        [
          <div key="h" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
            {h2('Network mappings')}
            {(pill as any)(...MAP[p.state])}
          </div>,
          table(
            [th('On ' + (p.fromCls.join(', ') || 'the source'), '24%'), th('Recovers to', '22%'), th('Test failover to', '20%'), th('In Prism today', '18%'), th('', '16%')],
            p.maps.map((m: any) => (
              <tr key={m.name}>
                {td([
                  <strong key="n">{m.name}</strong>,
                  <div key="c" style={{ fontFamily: MONO, fontSize: 13 }}>
                    {m.cidr}
                  </div>,
                  <div key="v" style={{ color: C.grey, fontSize: 14 }}>
                    {'VLAN ' + m.vlan + ', ' + nOf(m.vms, 'VM')}
                  </div>,
                ])}
                {td([
                  m.how === 'missing' ? (
                    <span key="r" style={{ color: C.grey }}>
                      none
                    </span>
                  ) : (
                    <span key="r">{m.rec}</span>
                  ),
                  <div key="h" style={{ color: C.grey, fontSize: 14 }}>
                    {m.howText}
                  </div>,
                ])}
                {td(m.testOk ? m.test : <span style={{ color: C.grey }}>{m.testVlan ? 'none yet: ' + m.test + ', VLAN ' + m.testVlan : 'none'}</span>)}
                {td(m.prism ? <span style={{ fontFamily: MONO, fontSize: 13 }}>{m.prism.net + (m.prism.test ? ' · ' + m.prism.test : '')}</span> : <span style={{ color: C.grey }}>none</span>)}
                {td((pill as any)(...MAP[m.state]))}
              </tr>
            )),
            760,
          ),
          p.fix.length ? (
            <div key="fix" style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: 14, borderRadius: 14, background: C.amberBg }}>
              <strong>IT Factory would write:</strong>
              {steps(p.fix)}
              {look ? (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
                  <span>{'Checked: ' + nOf(look.steps.length, 'step') + ', nothing removed, each change in Activity.'}</span>
                  {btn('Write in Prism Central', write, { primary: true })}
                  {btn('Cancel', () => setLook(null))}
                </div>
              ) : (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
                  {btn('Check before running, then write', check, { primary: true })}
                  <span style={{ color: C.grey, fontSize: 14 }}>Nothing is removed. Each change goes to Activity.</span>
                </div>
              )}
            </div>
          ) : (
            muted('Nothing to change.', 'none')
          ),
        ],
        { label: 'Network mappings' },
      )}
    </div>
  );
}

function Pairs({
  d,
  call,
  reload,
  toast,
}: {
  d: any;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  reload: () => Promise<void>;
  toast: (t: string) => void;
}) {
  const [edit, setEdit] = React.useState<any>(null);
  const save = async () => {
    try {
      await call('PUT', `/api/dr/pairs/${edit.subnet}`, { to: edit.to, test: edit.test });
      setEdit(null);
      reload();
      toast('Pair saved.');
    } catch (e) {
      toast(errorText(e));
    }
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {muted(
        'For each subnet of a VM in a recovery plan, where it recovers. The same addresses on both sites: the pair has the same range and gateway. A subnet whose range is not on the recovery site is paired once here, with the name of its subnet there.',
      )}
      {d.pairs.length
        ? table(
            [th('Subnet', '24%'), th('On the recovery site', '24%'), th('How', '22%'), th('Test subnet', '18%'), th('', '12%')],
            d.pairs.map((x: any) => (
              <tr key={x.name}>
                {td([
                  <strong key="n">{x.name}</strong>,
                  <div key="c" style={{ fontFamily: MONO, fontSize: 13 }}>
                    {x.cidr + ' · VLAN ' + x.vlan}
                  </div>,
                ])}
                {td(x.how === 'missing' ? <span style={{ color: C.grey }}>none yet</span> : x.rec + ' on ' + (x.toCls.join(', ') || x.to))}
                {td(pill(x.how === 'missing' ? 'no' : x.how === 'differs' ? 'wa' : 'ok', x.howText))}
                {td(x.testOk ? x.test : <span style={{ color: C.grey }}>none yet</span>)}
                {td(
                  x.subnet
                    ? btn(x.how === 'paired' ? 'Change the pair' : 'Pair it', () => setEdit({ subnet: x.subnet, name: x.name, to: x.how === 'paired' ? x.rec : '', test: '' }), { small: true })
                    : null,
                )}
              </tr>
            )),
            760,
          )
        : muted('No subnet of a VM in a recovery plan yet.')}
      {edit
        ? card(
            [
              h2('Where ' + edit.name + ' recovers'),
              <div key="f" style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
                {field(
                  'Its subnet on the recovery cluster, by its name there (empty: no pair)',
                  <input value={edit.to} onChange={(e) => setEdit({ ...edit, to: e.target.value })} style={input({ width: 320 })} />,
                )}
                {field('Its test subnet (empty: test-<name>)', <input value={edit.test} onChange={(e) => setEdit({ ...edit, test: e.target.value })} style={input({ width: 260 })} />)}
              </div>,
              <div key="b" style={{ display: 'flex', gap: 10 }}>
                {btn('Save', save, { primary: true })}
                {btn('Cancel', () => setEdit(null))}
              </div>,
            ],
            { label: 'Pair', soft: true },
          )
        : null}
    </div>
  );
}

function Settings({
  d,
  accounts,
  call,
  reload,
  toast,
}: {
  d: any;
  accounts: Account[];
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  reload: () => Promise<void>;
  toast: (t: string) => void;
}) {
  const [acc, setAcc] = React.useState(d.settings.acc || '');
  const [base, setBase] = React.useState(d.settings.testBase || 3000);
  const save = async () => {
    try {
      await call('PUT', '/api/dr/settings', { acc, testBase: +base });
      reload();
      toast('Settings saved.');
    } catch (e) {
      toast(errorText(e));
    }
  };
  return card(
    [
      muted(
        'The vault account IT Factory writes with, in every Prism Central: it creates categories, changes the categories of VMs, a protection policy, recovery plans and subnets. It must open without approval.',
        'm',
      ),
      <div key="f" style={{ display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'flex-end' }}>
        {field(
          'Account of Disaster recovery',
          <select value={acc} onChange={(e) => setAcc(e.target.value)} style={input({ minWidth: 260 })}>
            {[
              <option key="" value="">
                None
              </option>,
            ].concat(
              accounts
                .filter((a: any) => !a.approval)
                .map((a: any) => (
                  <option key={a.id} value={a.id}>
                    {accName(a)}
                  </option>
                )),
            )}
          </select>,
        )}
        {field(
          'First VLAN of the test subnets: it is added to the VLAN of the subnet',
          <input type="number" min={1} max={4000} value={base} onChange={(e) => setBase(e.target.value)} style={input({ width: 140 })} />,
        )}
        {btn('Save', save, { primary: true })}
      </div>,
      <h3 key="h" style={{ margin: '6px 0 0', fontSize: 17, fontWeight: 650 }}>
        Who approves
      </h3>,
      <p key="w" style={{ margin: 0, maxWidth: '80ch' }}>
        {d.settings.on.length
          ? cap(inEnvs(d.settings.on)) + ', another admin approves what you ask here. Elsewhere, it is written at once.'
          : 'No environment needs an approval: what you ask here is written at once.'}
        {' What users ask always waits for an admin.'}
      </p>,
      muted('It is the same choice as in IT operations: the environment of the VMs decides.', 'i'),
      <div key="l">
        <a href="#Operations/settings" style={{ color: C.blue, fontWeight: 600 }}>
          Change it in IT operations, Settings
        </a>
      </div>,
    ],
    { label: 'Settings' },
  );
}

// ---------- everyone

function Requests({
  d,
  admin,
  call,
  reload,
  toast,
}: {
  d: any;
  admin: any;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  reload: () => Promise<boolean>;
  toast: (t: string) => void;
}) {
  const [open, setOpen] = React.useState('');
  const [why, setWhy] = React.useState('');
  const act = async (path: string, body: undefined | { reason: string }, ok: string) => {
    try {
      await call('POST', path, body);
      reload();
      toast(ok);
    } catch (e) {
      toast(errorText(e));
    }
  };
  const list = d.mine.requests;
  if (!list.length) return muted('No request yet.');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {list.map((r: any) =>
        card(
          [
            <div key="h" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
              <strong style={{ fontFamily: MONO }}>{r.num}</strong>
              <strong>{(KIND as any)[r.kind] + ': ' + r.plan}</strong>
              {(pill as any)(...state(r))}
              <span style={{ color: C.grey, fontSize: 14, marginLeft: 'auto' }}>{(r.whoName || r.who) + ', ' + when(r.at)}</span>
            </div>,
            r.kind !== 'fix' ? muted((r.cat.key ? r.cat.key + ': ' + r.cat.value + (r.cat.new ? ' (new)' : '') + ' · ' : '') + r.vms.map((v: any) => v.n).join(', '), 'v') : null,
            <p key="w" style={{ margin: 0 }}>
              <span style={{ color: C.grey }}>{r.kind === 'out' ? 'Reason: ' : 'Why: '}</span>
              {r.why}
            </p>,
            r.reason ? (
              <p key="r" style={{ margin: 0, color: C.red }}>
                {'Refused: ' + r.reason}
              </p>
            ) : null,
            open === r.id ? steps(r.steps) : null,
            <div key="b" style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
              {btn(open === r.id ? 'Hide the steps' : 'Show the ' + nOf(r.steps.length, 'step'), () => setOpen(open === r.id ? '' : r.id), { small: true })}
              {r.canWrite
                ? btn(
                    r.mine ? 'Write it now' : 'Approve and write',
                    () => act(`/api/dr/requests/${r.id}/approve`, undefined, r.mine ? 'Writing in Prism Central.' : 'Approved: writing in Prism Central.'),
                    { small: true, primary: true },
                  )
                : null}
              {r.st === 'wait' && r.on.length && admin && !r.canWrite ? (
                <span style={{ color: C.grey, fontSize: 14 }}>
                  {r.mine ? cap(inEnvs(r.on)) + ', another admin approves your request.' : 'The emergency account cannot approve ' + inEnvs(r.on) + ': sign in with your own account.'}
                </span>
              ) : null}
              {admin && r.st === 'wait' && !r.mine
                ? [
                    <input
                      key="i"
                      aria-label="Why it is refused"
                      placeholder="Why it is refused"
                      value={open === 'refuse:' + r.id ? why : ''}
                      onFocus={() => setOpen('refuse:' + r.id)}
                      onChange={(e) => setWhy(e.target.value)}
                      style={input({ width: 260, minHeight: 36 })}
                    />,
                    btn('Refuse', () => act(`/api/dr/requests/${r.id}/refuse`, { reason: why }, 'Refused.'), {
                      small: true,
                      key: 'rf',
                      disabled: open !== 'refuse:' + r.id || why.trim().length < 5,
                    }),
                  ]
                : null}
              {admin && r.st === 'failed' ? btn('Write again, from the step that failed', () => act(`/api/dr/requests/${r.id}/again`, undefined, 'Writing again.'), { small: true }) : null}
              {r.mine && r.st === 'wait' ? btn('Cancel my request', () => act(`/api/dr/requests/${r.id}/cancel`, undefined, 'Cancelled.'), { small: true }) : null}
            </div>,
          ],
          { label: r.num },
        ),
      )}
    </div>
  );
}

function Mine({ d, ask, out }: { d: any; ask: any; out: any }) {
  const [reason, setReason] = React.useState({ ref: '', text: '' });
  if (!d.mine.apps.length) return muted('No VM of yours in the last readings: a VM is yours when you are its owner in Prism Central, or when its project has the name of one of your teams.');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {d.mine.apps.map((a: any) =>
        card(
          [
            <div key="h" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
              {h2(a.app)}
              {a.vms.every((v: any) => v.plan) ? pill('ok', 'Starts on the other site') : a.vms.some((v: any) => v.protected) ? pill('wa', 'Protected, no recovery plan') : pill('no', 'Not protected')}
              <span style={{ marginLeft: 'auto' }}>
                {a.vms.some((v: any) => !v.plan) ? btn('Ask for a recovery plan', () => ask(a.vms.filter((v: any) => !v.plan)), { small: true, primary: true }) : null}
              </span>
            </div>,
            table(
              [th('VM', '22%'), th('Runs on', '22%'), th('Protection', '18%'), th('Recovery plan', '24%'), th('', '14%')],
              a.vms.map((v: any) => (
                <tr key={v.ref}>
                  {td(<strong>{v.n}</strong>)}
                  {td(v.on + (v.pc ? ' · ' + v.pc : ''), { fontSize: 14 })}
                  {td(v.protected ? pill('ok', 'Protected') : pill('no', 'Not protected'))}
                  {td(v.plan ? v.plan.name + ', stage ' + v.plan.stage + ' (' + v.plan.by + ')' : <span style={{ color: C.grey }}>none</span>, {
                    fontSize: 14,
                  })}
                  {td(
                    v.plan ? (
                      reason.ref === v.ref ? (
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                          <input
                            aria-label={'Why ' + v.n + ' no longer needs to start on the other site'}
                            placeholder="Why it no longer needs to"
                            value={reason.text}
                            onChange={(e) => setReason({ ...reason, text: e.target.value })}
                            style={input({ minHeight: 36 })}
                          />
                          <div style={{ display: 'flex', gap: 6 }}>
                            {btn('Take it out', () => out(v.ref, reason.text), { small: true, disabled: reason.text.trim().length < 5 })}
                            {btn('Cancel', () => setReason({ ref: '', text: '' }), { small: true })}
                          </div>
                        </div>
                      ) : (
                        btn('Take it out', () => setReason({ ref: v.ref, text: '' }), { small: true })
                      )
                    ) : null,
                  )}
                </tr>
              )),
              680,
            ),
          ],
          { label: a.app },
        ),
      )}
    </div>
  );
}

// ---------- Ask for a recovery plan: Sites, VMs by category, Start order, Networks, Check and send (as the sample)
const WSTEPS = ['Sites', 'VMs by category', 'Start order', 'Why', 'Check and send'];

function Ask({
  d,
  start,
  call,
  reload,
  toast,
  close,
}: {
  d: any;
  start: any;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  reload: () => Promise<boolean>;
  toast: (t: string) => void;
  close: any;
}) {
  const f = d.form;
  const allMine = d.mine.apps.flatMap((a: any) => a.vms);
  const pc0 = (start[0] && f.pcs.find((p: any) => p.name === start[0].pc)) || f.pcs[0] || { id: '', clusters: [] };
  const [w, setW] = React.useState<WKept>({
    step: 0,
    kind: 'new',
    plan: '',
    planId: '',
    pc: pc0.id,
    toPc: f.pcs.find((p: any) => p.id !== pc0.id)?.id || '',
    toCls: [],
    mode: 'new',
    key: 'RecoveryPlan',
    value: '',
    pick: '',
    vms: Object.fromEntries(start.map((v: any) => [v.ref, true])),
    order: 'tier',
    tests: true,
    policy: '',
    why: '',
    look: null,
  });
  const set = (o: any) => setW({ ...w, ...o, look: o.look === undefined && o.step === undefined ? null : o.look !== undefined ? o.look : w.look });
  const toPc = f.pcs.find((p: any) => p.id === w.toPc) || { clusters: [] };
  const mineHere = allMine.filter((v: any) => v.pc === f.pcs.find((p: any) => p.id === w.pc)?.name);
  const chosen = w.mode === 'existing' ? mineHere.filter((v: any) => v.cats.includes(w.pick)) : mineHere.filter((v: any) => w.vms[v.ref]);
  const keys = Object.keys(f.cats);
  const body = () => ({
    kind: w.kind,
    plan: w.plan,
    planId: w.planId,
    pc: w.pc,
    toPc: w.toPc,
    toCls: w.toCls,
    cat: w.mode === 'existing' ? { key: w.pick.split(': ')[0], value: w.pick.split(': ').slice(1).join(': ') } : { key: w.key, value: w.value, new: true },
    vms: chosen.map((v: any) => ({ cl: v.cl, id: v.id })),
    order: w.order,
    tests: w.tests,
    policy: w.policy,
    why: w.why,
  });
  const look = async () => {
    try {
      setW({ ...w, step: 4, look: await call('POST', '/api/dr/requests', { ...body(), dry: true }) });
    } catch (e) {
      toast(errorText(e));
    }
  };
  const send = async () => {
    try {
      const r = await call('POST', '/api/dr/requests', body());
      toast(
        r.st === 'wait' ? r.num + ' sent. ' + (d.admin ? 'Another admin' : 'An admin') + ' approves it; you will see it in the requests.' : r.num + ': IT Factory writes it. Each step shows here.',
      );
      reload();
      close(true);
    } catch (e) {
      toast(errorText(e));
    }
  };
  const used = (k: any) => f.inPlan[k];
  const pps = f.pps[w.pc] || [];
  const bare = chosen.filter((v: any) => !v.protected);
  const pages = [
    // Sites
    <div key={0} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
        {field(
          'A new plan, or VMs added to a plan',
          <select value={w.kind} onChange={(e) => set({ kind: e.target.value })} style={input({ minWidth: 220 })}>
            <option value="new">A new recovery plan</option>
            <option value="add">Add VMs to a recovery plan</option>
          </select>,
        )}
        {w.kind === 'new'
          ? field('Name of the plan', <input value={w.plan} placeholder="rp-payroll" onChange={(e) => set({ plan: e.target.value.toLowerCase() })} style={input({ width: 240 })} />)
          : field(
              'Recovery plan',
              <select value={w.planId} onChange={(e) => set({ planId: e.target.value, plan: f.plans.find((p: any) => p.id === e.target.value)?.name || '' })} style={input({ minWidth: 220 })}>
                {[
                  <option key="" value="">
                    Choose one
                  </option>,
                ].concat(
                  f.plans
                    .filter((p: any) => p.pc === w.pc)
                    .map((p: any) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    )),
                )}
              </select>,
            )}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
        {field(
          'Where the VMs run',
          <select value={w.pc} onChange={(e) => set({ pc: e.target.value, vms: {} })} style={input({ minWidth: 220 })}>
            {f.pcs.map((p: any) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>,
        )}
        {field(
          'Where they start after a disaster',
          <select value={w.toPc} onChange={(e) => set({ toPc: e.target.value, toCls: [] })} style={input({ minWidth: 220 })}>
            {f.pcs
              .filter((p: any) => p.id !== w.pc)
              .map((p: any) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
          </select>,
        )}
      </div>
      <fieldset style={{ border: 0, padding: 0, margin: 0, display: 'flex', flexWrap: 'wrap', gap: 14 }}>
        <legend style={{ color: C.grey, fontSize: 14, marginBottom: 6 }}>Recovery clusters</legend>
        {toPc.clusters.map((c: any) => (
          <label key={c.id} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <input type="checkbox" checked={w.toCls.includes(c.id)} onChange={(e) => set({ toCls: e.target.checked ? w.toCls.concat(c.id) : w.toCls.filter((x) => x !== c.id) })} />
            {c.name}
          </label>
        ))}
        {!toPc.clusters.length ? <span style={{ color: C.grey }}>No cluster read on this Prism Central.</span> : null}
      </fieldset>
    </div>,
    // VMs by category
    <div key={1} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div role="radiogroup" aria-label="Category" style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
        {btn('A new category of its own', () => set({ mode: 'new' }), { pressed: w.mode === 'new', small: true })}
        {btn('A category the VMs have', () => set({ mode: 'existing' }), { pressed: w.mode === 'existing', small: true })}
      </div>
      {w.mode === 'new' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
            {field(
              'Key',
              <select value={w.key} onChange={(e) => set({ key: e.target.value })} style={input({ minWidth: 180 })}>
                {[...new Set(['RecoveryPlan', ...keys])].map((k) => (
                  <option key={k} value={k}>
                    {k}
                  </option>
                ))}
              </select>,
            )}
            {field('Value', <input value={w.value} placeholder={w.plan || 'Payroll'} onChange={(e) => set({ value: e.target.value })} style={input({ width: 220 })} />)}
          </div>
          {f.security.includes(w.key) ? (
            <p style={{ margin: 0, padding: 12, borderRadius: 12, background: C.amberBg, color: C.amber }}>
              {w.key + ' is also used by security policies: giving VMs a new ' + w.key + ' value changes the policy they are in. RecoveryPlan is used by no other policy.'}
            </p>
          ) : (
            muted('Created on both Prism Centrals, then put on the VMs you tick. Their other categories stay.', 'n')
          )}
          {table(
            [th('', '8%'), th('VM', '30%'), th('Categories', '62%')],
            mineHere.map((v: any) => (
              <tr key={v.ref}>
                {td(<input type="checkbox" aria-label={v.n} checked={!!w.vms[v.ref]} disabled={!!v.plan} onChange={(e) => set({ vms: { ...w.vms, [v.ref]: e.target.checked } })} />)}
                {td([
                  <strong key="n">{v.n}</strong>,
                  v.plan ? (
                    <div key="p" style={{ color: C.grey, fontSize: 13 }}>
                      {'in ' + v.plan.name}
                    </div>
                  ) : null,
                ])}
                {td(v.cats.join(', ') || 'none', { fontSize: 14 })}
              </tr>
            )),
            500,
          )}
        </div>
      ) : (
        field(
          'The category that starts them',
          <select value={w.pick} onChange={(e) => set({ pick: e.target.value })} style={input({ minWidth: 260 })}>
            {[
              <option key="" value="">
                Choose one
              </option>,
            ].concat(
              [...new Set(mineHere.flatMap((v: any) => v.cats))].sort().map((k) => (
                <option key={k as any} value={k as any} disabled={!!used(k)}>
                  {k + (used(k) ? ' (in ' + used(k) + ')' : '') + (f.security.includes((k as any).split(': ')[0]) ? ' · also used by security policies' : '')}
                </option>
              )),
            )}
          </select>,
        )
      )}
      {muted(chosen.length ? chosen.length + ' VM(s): ' + chosen.map((v: any) => v.n).join(', ') : 'No VM chosen yet.', 'c')}
    </div>,
    // Start order
    <div key={2} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
        {btn('By AppTier: databases first, web last', () => set({ order: 'tier' }), { pressed: w.order === 'tier', small: true })}
        {btn('All together', () => set({ order: 'all' }), { pressed: w.order === 'all', small: true })}
      </div>
      {w.order === 'tier' ? muted('VMs of several tiers: each stage gets a category of its own, such as RecoveryPlan: ' + (w.plan || 'rp-payroll') + ' DB.', 'o') : null}
      <label style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <input type="checkbox" checked={w.tests} onChange={(e) => set({ tests: e.target.checked })} />
        Test subnets too, for a test failover that never reaches the network of production
      </label>
      {bare.length && pps.length
        ? field(
            bare.length + ' VM(s) are not protected: add them to a protection policy',
            <select value={w.policy} onChange={(e) => set({ policy: e.target.value })} style={input({ minWidth: 260 })}>
              {[
                <option key="" value="">
                  None: protect them in Prism Central
                </option>,
              ].concat(
                pps.map((p: any) => (
                  <option key={p.name} value={p.name}>
                    {p.name + (p.to.length ? ', to ' + p.to.join(', ') : '')}
                  </option>
                )),
              )}
            </select>,
          )
        : null}
    </div>,
    // Why
    <div key={3} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {field(
        'Why, for the business: what stops, for whom, if this application does not start on the other site',
        <textarea rows={4} value={w.why} onChange={(e) => set({ why: e.target.value })} style={{ ...input({ padding: 10 }), minHeight: 110 }} />,
      )}
      {muted(
        (d.admin ? 'The check says whether another admin approves it: the environment of the VMs decides.' : 'An admin approves it.') +
          ' Then IT Factory writes every step in Prism Central, and you see each one in the requests.',
        'm',
      )}
    </div>,
    // Check and send
    <div key={4} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {w.look
        ? [
            <strong key="t">{w.look.now ? 'IT Factory will write:' : 'IT Factory will write, after the approval:'}</strong>,
            <div key="s">{steps(w.look.steps)}</div>,
            <p key="w" role="note" style={{ margin: 0, padding: 12, borderRadius: 12, background: w.look.now ? C.soft : C.amberBg, color: w.look.now ? C.navy : C.amber }}>
              {w.look.now
                ? 'No approval is needed ' + inEnvs(w.look.envs) + ': it is written when you press the button.'
                : !w.look.on.length
                  ? 'An admin approves it.'
                  : w.look.others.length
                    ? cap(inEnvs(w.look.on)) + ', another admin approves: ' + words(w.look.others.slice(0, 3)) + (w.look.others.length > 3 ? ' or another one' : '') + '. You cannot.'
                    : cap(inEnvs(w.look.on)) + ', another admin approves, and no other admin has signed in yet. Ask one to sign in once.'}
            </p>,
          ]
        : muted('Check it first.', 'c')}
    </div>,
  ];
  const can = [
    () => (w.kind === 'new' ? /^[a-z0-9][a-z0-9-]{2,62}$/.test(w.plan) : !!w.planId) && w.pc && w.toPc && w.toCls.length,
    () => chosen.length && (w.mode === 'existing' ? !!w.pick : /^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$/.test(w.value)),
    () => true,
    () => w.why.trim().length >= 10,
    () => !!w.look,
  ];
  return card(
    [
      <div key="h" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
        {h2('Ask for a recovery plan')}
        <span style={{ marginLeft: 'auto' }}>{btn('Close', close, { small: true })}</span>
      </div>,
      <ol key="steps" style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
        {WSTEPS.map((t, i) => (
          <li key={t}>
            <span
              aria-current={i === w.step ? 'step' : undefined}
              style={{
                display: 'inline-flex',
                padding: '4px 12px',
                borderRadius: 999,
                background: i === w.step ? C.navy : i < w.step ? C.greenBg : C.soft,
                color: i === w.step ? '#fff' : C.navy,
                fontSize: 14,
                fontWeight: 600,
              }}
            >
              {i + 1 + '. ' + t}
            </span>
          </li>
        ))}
      </ol>,
      pages[w.step],
      <div key="b" style={{ display: 'flex', gap: 10 }}>
        {w.step ? btn('Back', () => setW({ ...w, step: w.step - 1 })) : null}
        {w.step < 3
          ? btn('Next', () => setW({ ...w, step: w.step + 1 }), { primary: true, disabled: !can[w.step]() })
          : w.step === 3
            ? btn('Check', look, { primary: true, disabled: !can[3]() })
            : btn(w.look && w.look.now ? 'Write it in Prism Central' : 'Send for approval', send, {
                primary: true,
                disabled: !w.look || (w.look.on.length > 0 && !w.look.others.length),
              })}
      </div>,
    ],
    { label: 'Ask for a recovery plan', soft: true },
  );
}

export function DrView({
  call,
  accounts,
  toast,
  onAnswered,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  accounts: Account[];
  toast: (t: string) => void;
  onAnswered: () => Promise<boolean>;
}) {
  const [d, setD] = React.useState<Dr | null>(null);
  const [tab, setTab] = React.useState('');
  const [sel, setSel] = React.useState('');
  const [asking, setAsking] = React.useState<any[] | null>(null);
  const reload = () =>
    call('GET', '/api/dr').then(
      (x) => setD(x),
      (e: any) => setD({ err: e.message } as any),
    );
  React.useEffect(() => {
    reload();
  }, []);
  const changed = () => (reload(), onAnswered()); // the number in the menu too
  const writing = !!d && !(d as any).err && d.mine.requests.some((r: any) => r.st === 'writing');
  React.useEffect(() => {
    if (!writing) return undefined;
    const t = setInterval(reload, 4000); // the steps show as they are written
    return () => clearInterval(t);
  }, [writing]);
  if (!d)
    return (
      <p role="status" style={{ color: C.grey }}>
        Reading the recovery plans…
      </p>
    );
  if ((d as any).err) return <p role="alert">{(d as any).err}</p>;
  const tabs = d.admin
    ? [
        ['ov', 'Overview'],
        ['plans', 'Recovery plans'],
        ['pairs', 'Subnet pairs'],
        ['req', 'Requests (' + d.mine.requests.filter((r: any) => r.st === 'wait').length + ' waiting)'],
        ['mine', 'My applications'],
        ['set', 'Settings'],
      ]
    : [
        ['mine', 'My applications'],
        ['req', 'My requests'],
      ];
  const t = tab || tabs[0][0];
  const out = async (ref: string, reason: any) => {
    try {
      const r = await call('POST', '/api/dr/out', { ref, reason });
      toast(r.num + (r.st === 'wait' ? ' sent. Another admin approves it.' : ': taken out of its recovery plan.'));
      changed();
    } catch (e) {
      toast(errorText(e));
    }
  };
  const open = (id: string) => {
    setTab('plans');
    setSel(id);
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div role="tablist" aria-label="Disaster recovery" style={{ display: 'flex', flexWrap: 'wrap', gap: 4, padding: 4, borderRadius: 14, background: C.soft, alignSelf: 'flex-start' }}>
        {tabs.map(([id, n]) => (
          <button
            key={id}
            role="tab"
            type="button"
            aria-selected={t === id}
            onClick={() => (setTab(id), setSel(''))}
            style={{
              minHeight: 44,
              padding: '0 16px',
              border: 0,
              borderRadius: 10,
              color: C.navy,
              background: t === id ? '#fff' : 'transparent',
              fontWeight: t === id ? 650 : 500,
              font: 'inherit',
              cursor: 'pointer',
            }}
          >
            {n}
          </button>
        ))}
      </div>
      {d.admin && !d.form.acc && t !== 'set' ? (
        <p role="note" style={{ margin: 0, padding: 12, borderRadius: 12, background: C.amberBg, color: C.amber }}>
          Nothing can be written yet: choose the account that writes, in Settings. It serves IT operations too.
        </p>
      ) : null}
      {asking ? <Ask key="ask" d={d} start={asking} call={call} reload={changed} toast={toast} close={(sent: any) => (setAsking(null), sent && setTab('req'))} /> : null}
      {t === 'ov' ? <Overview d={d} open={open} /> : null}
      {t === 'plans' ? <Plans d={d} sel={sel} open={setSel} call={call} reload={reload} toast={toast} /> : null}
      {t === 'pairs' ? <Pairs d={d} call={call} reload={reload} toast={toast} /> : null}
      {t === 'req' ? <Requests d={d} admin={d.admin} call={call} reload={changed} toast={toast} /> : null}
      {t === 'mine' ? [<div key="a">{btn('Ask for a recovery plan', () => setAsking([]), { primary: true })}</div>, <Mine key="m" d={d} ask={(vms: any) => setAsking(vms)} out={out} />] : null}
      {t === 'set' && d.admin ? <Settings d={d} accounts={accounts} call={call} reload={reload} toast={toast} /> : null}
    </div>
  );
}
