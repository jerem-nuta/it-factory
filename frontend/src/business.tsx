import { errorText } from './core/words';
// 2.3c: the Business view (Jerem, 16 December 13:55): the applications and projects, read-only, and Ask for a new business use case,
// which an admin approves in Approvals before it becomes a project. For the members of a group with the Business right.
import React from 'react';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { Business } from './core/answers';

const C = {
  navy: '#101a3a',
  blue: '#5b21b6',
  line: '#e4def2',
  soft: '#f3effb',
  grey: '#5a5470',
  red: '#9b1219',
  green: '#14532d',
  greenBg: '#dff3e4',
  amber: '#7a4d00',
  amberBg: '#fff4d6',
};
const pill = (ok: boolean, t?: string) => (
  <span
    style={{
      display: 'inline-flex',
      minHeight: 26,
      alignItems: 'center',
      padding: '0 10px',
      borderRadius: 999,
      fontSize: 13,
      fontWeight: 650,
      color: ok ? C.green : C.amber,
      background: ok ? C.greenBg : C.amberBg,
    }}
  >
    {t}
  </span>
);
const input = (o?: { maxWidth?: number; minWidth?: number; padding?: number }) => ({
  minHeight: 44,
  padding: '0 12px',
  borderRadius: 10,
  border: '1px solid #8f86ad',
  font: 'inherit',
  background: '#fff',
  color: C.navy,
  ...o,
});
const field = (label: string, el: React.JSX.Element) => (
  <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, color: C.grey, minWidth: 0 }}>
    {label}
    {el}
  </label>
);
const DR = { all: [true, 'Starts on the other site'], some: [false, 'Partly on the other site'], none: [false, 'Does not start on the other site'] };
const ST = { wait: 'Waiting for an admin', approved: 'Approved: now a project', refused: 'Refused', cancelled: 'Cancelled' };

export function BusinessView({
  call,
  toast,
  envs,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  envs: string[];
}) {
  const [d, setD] = React.useState<Business | null>(null);
  const [tab, setTab] = React.useState('apps');
  const [f, setF] = React.useState({ what: '', who: '', rto: '4 hours', rpo: '1 hour', envs: ['Production'], needed: '', why: '' });
  const [q, setQ] = React.useState('');
  React.useEffect(() => {
    call('GET', '/api/business').then(setD, (e: any) => setD({ err: e.message } as any));
  }, []);
  if (!d)
    return (
      <p role="status" style={{ color: C.grey }}>
        Reading the applications…
      </p>
    );
  if ((d as any).err) return <p role="alert">{(d as any).err}</p>;
  const send = async () => {
    try {
      const r = await call('POST', '/api/business/requests', f);
      setD(r.business);
      setTab('mine');
      toast('Sent. An admin looks at it; you see the answer here.');
    } catch (e) {
      toast(errorText(e));
    }
  };
  const apps = d.apps.filter((a: any) => !q || (a.name + ' ' + a.what + ' ' + a.owner.join(' ')).toLowerCase().includes(q.toLowerCase()));
  const tabs = [
    ['apps', 'Applications (' + d.apps.length + ')'],
    ['projects', 'Projects (' + d.projects.length + ')'],
    ['ask', 'Ask for a new business use case'],
    ['mine', 'My use cases (' + d.asks.length + ')'],
  ];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18, color: C.navy }}>
      <div role="tablist" aria-label="Business view" style={{ display: 'flex', flexWrap: 'wrap', gap: 4, padding: 4, borderRadius: 14, background: C.soft, alignSelf: 'flex-start' }}>
        {tabs.map(([id, n]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            style={{
              minHeight: 44,
              padding: '0 16px',
              border: 0,
              borderRadius: 10,
              background: tab === id ? '#fff' : 'transparent',
              color: C.navy,
              fontWeight: tab === id ? 650 : 500,
              font: 'inherit',
              cursor: 'pointer',
            }}
          >
            {n}
          </button>
        ))}
      </div>
      {tab === 'apps' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Find an application, its purpose or its owner"
            aria-label="Find an application"
            style={input({ maxWidth: 480 })}
          />
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 14 }}>
            {apps.map((a: any) => (
              <section key={a.name} aria-label={a.name} style={{ border: '1px solid ' + C.line, borderRadius: 16, padding: 16, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <h2 style={{ margin: 0, fontSize: 19 }}>{a.name}</h2>
                {a.what ? <p style={{ margin: 0 }}>{a.what}</p> : null}
                <dl style={{ margin: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '4px 12px', fontSize: 15 }}>
                  {[
                    ['Owner', a.owner.join(', ') || 'not known'],
                    ['Runs on', a.where.join(', ') || '–'],
                    ['Size', a.vms + ' VM' + (a.vms === 1 ? '' : 's') + (a.env.length ? ', ' + a.env.join(', ') : '')],
                    ['Databases', a.dbs.join(', ') || 'none known'],
                    ['Last test', a.test || 'not read yet'],
                  ].flatMap(([k, v]: any) => [
                    <dt key={k} style={{ color: C.grey }}>
                      {k}
                    </dt>,
                    <dd key={k + 'v'} style={{ margin: 0 }}>
                      {v}
                    </dd>,
                  ])}
                </dl>
                <div>
                  {(pill as any)(...(DR as any)[a.dr])}
                  {a.plans.length ? <span style={{ color: C.grey, fontSize: 14, marginLeft: 8 }}>{a.plans.join(', ')}</span> : null}
                </div>
              </section>
            ))}
          </div>
          {!apps.length ? <p style={{ margin: 0, color: C.grey }}>No application matches.</p> : null}
        </div>
      ) : null}
      {tab === 'projects' ? (
        <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
          {d.projects.map((p: any, i: number) => (
            <li key={i} style={{ border: '1px solid ' + C.line, borderRadius: 14, padding: 14 }}>
              <strong>{p.title}</strong>
              {p.critical ? pill(false, 'Critical') : null}
              <div style={{ color: C.grey, fontSize: 14 }}>{'Due ' + p.due + ' · ' + ({ todo: 'To do', doing: 'In progress', wait: 'Waiting', done: 'Done' } as any)[p.status]}</div>
              {p.why ? <p style={{ margin: '6px 0 0' }}>{p.why}</p> : null}
            </li>
          ))}
          {!d.projects.length ? <li style={{ color: C.grey }}>No project yet.</li> : null}
        </ul>
      ) : null}
      {tab === 'ask' ? (
        <section aria-label="Ask for a new business use case" style={{ display: 'flex', flexDirection: 'column', gap: 14, maxWidth: 760 }}>
          {field('What it is for', <input value={f.what} maxLength={80} onChange={(e) => setF({ ...f, what: e.target.value })} style={input()} />)}
          {field(
            'Who uses it',
            <input value={f.who} maxLength={300} placeholder="A team, a department, customers, how many people" onChange={(e) => setF({ ...f, who: e.target.value })} style={input()} />,
          )}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
            {field(
              'How long it may stop',
              <select value={f.rto} onChange={(e) => setF({ ...f, rto: e.target.value })} style={input({ minWidth: 200 })}>
                {d.rto.map((x: any) => (
                  <option key={x} value={x}>
                    {x}
                  </option>
                ))}
              </select>,
            )}
            {field(
              'How much recent work may be lost',
              <select value={f.rpo} onChange={(e) => setF({ ...f, rpo: e.target.value })} style={input({ minWidth: 200 })}>
                {d.rpo.map((x: any) => (
                  <option key={x} value={x}>
                    {x}
                  </option>
                ))}
              </select>,
            )}
            {field('Needed by', <input type="date" value={f.needed} onChange={(e) => setF({ ...f, needed: e.target.value })} style={input()} />)}
          </div>
          <fieldset style={{ border: 0, margin: 0, padding: 0, display: 'flex', flexWrap: 'wrap', gap: 14 }}>
            <legend style={{ color: C.grey, fontSize: 14, marginBottom: 6 }}>Environments</legend>
            {(envs || ['Production', 'Test', 'Development']).map((x) => (
              <label key={x} style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <input type="checkbox" checked={f.envs.includes(x)} onChange={(e) => setF({ ...f, envs: e.target.checked ? f.envs.concat(x) : f.envs.filter((y) => y !== x) })} />
                {x}
              </label>
            ))}
          </fieldset>
          {field(
            'Why, for the business: what it brings, what it costs not to have it',
            <textarea rows={4} value={f.why} maxLength={300} onChange={(e) => setF({ ...f, why: e.target.value })} style={{ ...input({ padding: 10 }), minHeight: 110 }} />,
          )}
          <div>
            <button
              type="button"
              onClick={send}
              style={{
                minHeight: 46,
                padding: '0 22px',
                borderRadius: 12,
                border: 0,
                background: C.blue,
                color: '#fff',
                fontWeight: 650,
                font: 'inherit',
                cursor: 'pointer',
              }}
            >
              Send for approval
            </button>
          </div>
          <p style={{ margin: 0, color: C.grey }}>An admin looks at it in Approvals; once approved, it becomes a project and IT plans its environments, its copies and its recovery.</p>
        </section>
      ) : null}
      {tab === 'mine' ? (
        <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
          {d.asks.map((a: any) => (
            <li key={a.id} style={{ border: '1px solid ' + C.line, borderRadius: 14, padding: 14, display: 'flex', flexDirection: 'column', gap: 6 }}>
              <div>
                <strong>{a.title}</strong> {pill(a.status === 'approved', (ST as any)[a.status] || a.status)}
              </div>
              <span style={{ color: C.grey, fontSize: 14 }}>{'For ' + a.use.who + ' · may stop ' + a.use.rto + ' · may lose ' + a.use.rpo.toLowerCase() + ' · needed by ' + a.use.needed}</span>
              {a.note ? <span>{'Answer: ' + a.note}</span> : null}
            </li>
          ))}
          {!d.asks.length ? <li style={{ color: C.grey }}>No use case asked yet.</li> : null}
        </ul>
      ) : null}
    </div>
  );
}
