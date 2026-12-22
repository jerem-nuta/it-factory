import { useState } from 'react';
import { call } from '../core/api';

// 2.6e (Jerem, 21 December 2026): the databases IT Factory asked NDB for, on Applications › Databases, with what can be done to each:
// Add storage and Delete when it is made; Keep longer and Delete now while the backups of a deleted one are kept (told 3 days before, red the day before).
export interface Made {
  id: string;
  name: string;
  tag: string;
  owner: string;
  by: string;
  state: string;
  why: string;
  at: string;
  ha: boolean;
  shared: Record<string, string>;
  size: number;
  until: string;
  deleted: string;
  left: number | null;
  mine: boolean;
}
interface Plan {
  steps: { what: string; how: string }[];
  problems: string[];
  kept: number;
  until: string;
  login: boolean;
}
const STATE: Record<string, [string, string]> = {
  asked: ['Asked', '#55607f'],
  'being made': ['Being made', '#2346e8'],
  made: ['Made', '#0b6b4a'],
  failed: ['Not made', '#9b1219'],
  'being deleted': ['Being deleted', '#2346e8'],
  'backups kept': ['Deleted, backups kept', '#55607f'],
  deleted: ['Deleted', '#55607f'],
};
const WHY = (e: unknown) => (e instanceof Error ? e.message : String(e));
const BOX = { padding: 14, borderRadius: 12, background: 'var(--soft)', flex: '1 1 100%' } as const;
const ALERT = { padding: '10px 12px', borderRadius: 10, background: '#fde8e6', color: '#7a0f15' } as const;
const plus = (days: number) => new Date(Date.now() + days * 864e5).toISOString().slice(0, 10);

function Login({ id, login, setLogin, pw, setPw }: { id: string; login: string; setLogin: (x: string) => void; pw: string; setPw: (x: string) => void }) {
  return (
    <div className="row wrap gap-12">
      <div className="col gap-6" style={{ flex: '1 1 200px' }}>
        <label htmlFor={`${id}-u`} className="w-500">
          Your NDB user name
        </label>
        <input id={`${id}-u`} type="text" autoComplete="username" value={login} onChange={(e) => setLogin(e.target.value)} className="field" />
      </div>
      <div className="col gap-6" style={{ flex: '1 1 200px' }}>
        <label htmlFor={`${id}-p`} className="w-500">
          Your NDB password
        </label>
        <input id={`${id}-p`} type="password" autoComplete="current-password" value={pw} onChange={(e) => setPw(e.target.value)} className="field" />
      </div>
      <p className="muted m-0" style={{ flex: '1 1 100%', fontSize: 13 }}>
        Used for this operation only, never kept.
      </p>
    </div>
  );
}

function One({ m, boss, me, admin, onDone }: { m: Made; boss: boolean; me: string; admin: boolean; onDone: () => void }) {
  const [open, setOpen] = useState(''),
    [plan, setPlan] = useState<Plan | null>(null),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false),
    [login, setLogin] = useState(me.split('@')[0]),
    [pw, setPw] = useState(''),
    [add, setAdd] = useState('50'),
    [pre, setPre] = useState(''),
    [post, setPost] = useState(''),
    [until, setUntil] = useState(m.until ? plus(Math.max(1, (m.left || 0) + 7)) : '');
  const [word, colour] = STATE[m.state] || [m.state, '#55607f'];
  const late = m.state === 'backups kept' && m.left !== null && m.left <= 3,
    red = m.state === 'backups kept' && m.left !== null && m.left <= 1;
  const go = async (what: () => Promise<unknown>) => {
    setBusy(true);
    setErr('');
    try {
      await what();
      setPw('');
      setOpen('');
      onDone();
    } catch (e) {
      setErr(WHY(e));
      setPw('');
    }
    setBusy(false);
  };
  const show = async (w: string) => {
    setErr('');
    if (open === w) return setOpen('');
    setOpen(w);
    if (w === 'delete') {
      try {
        setPlan((await call('GET', `/api/databases/${m.id}/delete`)) as Plan);
      } catch (e) {
        setErr(WHY(e));
      }
    }
  };
  const ask = !boss;
  return (
    <div className="row wrap middle gap-12" style={{ padding: '12px 14px', border: `1px solid ${red ? '#9b1219' : late ? '#b26a00' : 'var(--line)'}`, borderRadius: 14 }}>
      <b>{m.name}</b>
      <span className="muted fs-14">
        {m.tag} · {m.ha ? 'high availability' : 'single VM'} · {m.size ? `${m.size} GB · ` : ''}owner {m.owner}
        {Object.keys(m.shared || {}).length
          ? ` · shared: ${Object.entries(m.shared)
              .map(([w, l]) => `${w} ${l}`)
              .join(', ')}`
          : ''}
      </span>
      <span className="w-600 fs-14" style={{ marginLeft: 'auto', color: colour }}>
        {word}
      </span>
      {m.state === 'backups kept' ? (
        <p role={late ? 'alert' : undefined} className="m-0 fs-14" style={{ flex: '1 1 100%', color: red ? '#9b1219' : late ? '#8a5200' : undefined, fontWeight: late ? 650 : 400 }}>
          Its backups are kept until {m.until}: {m.left === 0 ? 'deleted today' : `${m.left} day${m.left === 1 ? '' : 's'} left`}. Then IT Factory deletes them in NDB.
        </p>
      ) : null}
      {m.why ? (
        <small className="block muted" style={{ flex: '1 1 100%' }}>
          {m.why}
        </small>
      ) : null}
      {m.mine && (m.state === 'made' || m.state === 'backups kept') ? (
        <div className="row wrap gap-8" style={{ flex: '1 1 100%' }}>
          {m.state === 'made' ? (
            <>
              <button type="button" className="btn" aria-expanded={open === 'storage'} onClick={() => void show('storage')}>
                Add storage
              </button>
              <button type="button" className="btn" aria-expanded={open === 'delete'} onClick={() => void show('delete')}>
                Delete
              </button>
            </>
          ) : (
            <>
              <button type="button" className="btn" aria-expanded={open === 'keep'} onClick={() => void show('keep')}>
                Keep longer
              </button>
              <button type="button" className="btn" aria-expanded={open === 'now'} onClick={() => void show('now')}>
                Delete now
              </button>
            </>
          )}
        </div>
      ) : null}
      {open === 'storage' ? (
        <div className="col gap-12" style={BOX}>
          <div className="col gap-6" style={{ maxWidth: 220 }}>
            <label htmlFor={`${m.id}-a`} className="w-500">
              GB to add
            </label>
            <input id={`${m.id}-a`} type="number" min={1} max={16384} value={add} onChange={(e) => setAdd(e.target.value)} className="field" />
          </div>
          {admin ? (
            <div className="row wrap gap-12">
              <div className="col gap-6" style={{ flex: '1 1 240px' }}>
                <label htmlFor={`${m.id}-b`} className="w-500">
                  Command before, on its VM
                </label>
                <input id={`${m.id}-b`} type="text" className="field mono" value={pre} onChange={(e) => setPre(e.target.value)} placeholder="None" />
              </div>
              <div className="col gap-6" style={{ flex: '1 1 240px' }}>
                <label htmlFor={`${m.id}-c`} className="w-500">
                  Command after, on its VM
                </label>
                <input id={`${m.id}-c`} type="text" className="field mono" value={post} onChange={(e) => setPost(e.target.value)} placeholder="None" />
              </div>
            </div>
          ) : null}
          {ask ? <Login id={`${m.id}-s`} login={login} setLogin={setLogin} pw={pw} setPw={setPw} /> : null}
          <div>
            <button
              type="button"
              className="btn main"
              disabled={busy || !(Number(add) >= 1) || (ask && !pw)}
              onClick={() => void go(() => call('POST', `/api/databases/${m.id}/storage`, { add: Number(add), pre, post, login, password: pw }))}
            >
              Add {Number(add) || 0} GB
            </button>
          </div>
        </div>
      ) : null}
      {open === 'delete' ? (
        <div className="col gap-12" style={BOX}>
          {plan ? (
            <>
              <ol className="m-0 col gap-6" style={{ paddingLeft: 20 }}>
                {plan.steps.map((s) => (
                  <li key={s.what}>
                    <b>{s.what}</b>
                    <small className="block muted">{s.how}</small>
                  </li>
                ))}
              </ol>
              <p className="m-0">
                {plan.kept ? (
                  <>
                    Its backups stay <b>{plan.kept} days</b>, until {plan.until}: you are told 3 days before, and you can keep them longer.
                  </>
                ) : (
                  <b>In Lab, its backups are deleted with it.</b>
                )}
              </p>
              {plan.problems.map((p) => (
                <p key={p} role="alert" className="m-0" style={ALERT}>
                  {p}
                </p>
              ))}
              {plan.login ? <Login id={`${m.id}-d`} login={login} setLogin={setLogin} pw={pw} setPw={setPw} /> : null}
              <div>
                <button
                  type="button"
                  className="btn main"
                  style={{ background: '#9b1219', borderColor: '#9b1219' }}
                  disabled={busy || !!plan.problems.length || (plan.login && !pw)}
                  onClick={() => void go(() => call('POST', `/api/databases/${m.id}/delete`, { login, password: pw }))}
                >
                  Delete {m.name}
                </button>
              </div>
            </>
          ) : (
            <p className="muted m-0">Reading…</p>
          )}
        </div>
      ) : null}
      {open === 'keep' ? (
        <div className="row wrap gap-12" style={{ ...BOX, alignItems: 'flex-end' }}>
          <div className="col gap-6">
            <label htmlFor={`${m.id}-k`} className="w-500">
              Keep its backups until
            </label>
            <input
              id={`${m.id}-k`}
              type="date"
              value={until}
              min={plus(1)}
              max={m.deleted ? new Date(Date.parse(m.deleted) + 90 * 864e5).toISOString().slice(0, 10) : undefined}
              onChange={(e) => setUntil(e.target.value)}
              className="field"
            />
          </div>
          <button type="button" className="btn main" disabled={busy || !until} onClick={() => void go(() => call('POST', `/api/databases/${m.id}/keep`, { until }))}>
            Keep until {until}
          </button>
          <p className="muted m-0" style={{ flex: '1 1 100%', fontSize: 13 }}>
            90 days after the delete at most.
          </p>
        </div>
      ) : null}
      {open === 'now' ? (
        <div className="col gap-12" style={BOX}>
          <p className="m-0">
            Its backups are deleted in NDB now. <b>It cannot be undone</b>: no restore of {m.name} after that.
          </p>
          <div>
            <button
              type="button"
              className="btn main"
              style={{ background: '#9b1219', borderColor: '#9b1219' }}
              disabled={busy}
              onClick={() => void go(() => call('POST', `/api/databases/${m.id}/backups/delete`))}
            >
              Delete its backups now
            </button>
          </div>
        </div>
      ) : null}
      {err ? (
        <p role="alert" className="m-0" style={{ ...ALERT, flex: '1 1 100%' }}>
          {err}
        </p>
      ) : null}
    </div>
  );
}

export function MadeDbs({ made, boss, me, admin, onDone }: { made: Made[]; boss: boolean; me: string; admin: boolean; onDone: () => void }) {
  const soon = made.filter((m) => m.state === 'backups kept' && m.left !== null && m.left <= 3);
  return (
    <div className="col gap-12">
      {soon.length ? (
        <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: 12, background: '#fff4e0', color: '#6b3d00' }}>
          <b>Backups end soon:</b> {soon.map((m) => `${m.name} (${m.until})`).join(', ')}. Keep longer if you may need them.
        </p>
      ) : null}
      <div className="row wrap middle between gap-12">
        <h2 className="h2">Asked from IT Factory</h2>
        <a href="#NewDatabase" className="btn main" style={{ textDecoration: 'none' }}>
          New database
        </a>
      </div>
      {made.length ? (
        <div className="col gap-8">
          {made.map((m) => (
            <One key={`${m.id}-${m.state}-${m.until}`} m={m} boss={boss} me={me} admin={admin} onDone={onDone} />
          ))}
        </div>
      ) : (
        <p className="muted m-0">None yet: New database asks NDB for a PostgreSQL database, single VM or high availability.</p>
      )}
    </div>
  );
}
