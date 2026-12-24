import { useEffect, useState } from 'react';
import { call } from './core/api';
import { ALERT, GREEN, LOOK, why } from './core/library';

// 2.7e: Reset an AD password, a built-in form of IT demands (AD passwords, part 2; Jerem, 16 and 24 December 2026).
// Anyone asks, for an account of the OUs an admin allowed; a manager approves when the admins want it; the team that answers reads the
// steps, then resets. The new password is made by IT Factory: shown one time to the person who asked, or put in the vault.
interface Found {
  dir: string;
  dirName: string;
  name: string;
  dn: string;
  ou: string;
  ok: boolean;
  why: string;
  vault: boolean;
}

export function AdResetAsk({ sent, back }: { sent: (d: { id: string; state?: unknown }) => void; back: () => void }) {
  const [q, setQ] = useState(''),
    [list, setList] = useState<Found[] | null>(null),
    [pick, setPick] = useState<Found | null>(null),
    [f, setF] = useState({ why: '', must: true, unlock: true, dest: 'me' }),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    const text = q.trim();
    if (text.length < 2) {
      setList(null);
      return;
    }
    const t = setTimeout(() => {
      call('GET', '/api/adpw/accounts?q=' + encodeURIComponent(text)).then(
        (r) => setList(r.list),
        (e) => setErr(why(e)),
      );
    }, 300);
    return () => clearTimeout(t);
  }, [q]);
  const send = async () => {
    if (!pick) return;
    setBusy(true);
    setErr('');
    try {
      sent(await call('POST', '/api/adpw-requests', { dir: pick.dir, dn: pick.dn, why: f.why.trim(), must: f.must, unlock: f.unlock, dest: pick.vault ? f.dest : 'me' }));
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
  };
  const short = f.why.trim().length < 10;
  return (
    <div className="col gap-18" style={{ maxWidth: 760 }}>
      <div>
        <button type="button" className="btn" onClick={back}>
          Back to IT demands
        </button>
      </div>
      <h1 className="m-0" style={{ fontSize: 28 }}>
        Reset an AD password
      </h1>
      <p className="m-0 muted">For an account you cannot sign in with any more: a service account you look after, a test account. Your own password is changed in My AD password.</p>
      <section className="card col gap-12" aria-label="The account">
        <h2 className="h2">1. The account</h2>
        <label className="col gap-6">
          <span className="w-500">Its name, or a part of it</span>
          <input className="field" value={q} onChange={(e) => setQ(e.target.value)} data-lpignore="true" autoComplete="off" />
        </label>
        {list && !list.length ? <p style={LOOK}>No account has this in its name.</p> : null}
        {(list || []).map((r) => (
          <label key={r.dir + r.dn} className="option" style={{ alignItems: 'flex-start', padding: '12px 16px' }}>
            <input type="radio" name="adreset" className="check" checked={pick?.dn === r.dn} disabled={!r.ok} onChange={() => setPick(r)} />
            <span className="col gap-4 min-0">
              <b style={{ overflowWrap: 'anywhere' }}>{r.name}</b>
              <small className="muted" style={{ overflowWrap: 'anywhere' }}>
                {r.ou}, {r.dirName}
              </small>
              {r.ok ? null : <small style={{ color: '#7a0f15' }}>{r.why}</small>}
            </span>
          </label>
        ))}
      </section>
      {pick ? (
        <section className="card col gap-12" aria-label="The demand">
          <h2 className="h2">2. Why, and where the new password goes</h2>
          <label className="col gap-6">
            <span className="w-500">Why {pick.name} needs a new password</span>
            <textarea className="field" rows={3} style={{ padding: 12 }} value={f.why} onChange={(e) => setF({ ...f, why: e.target.value })} />
            <small className="muted">The manager and the team read it. 10 characters at least.</small>
          </label>
          <div role="radiogroup" aria-label="The new password goes" className="col gap-8">
            <label className="option" style={{ padding: '10px 14px' }}>
              <input type="radio" name="dest" className="check" checked={!pick.vault || f.dest === 'me'} onChange={() => setF({ ...f, dest: 'me' })} />
              <span>To me: shown one time, within 24 hours after the reset</span>
            </label>
            {pick.vault ? (
              <label className="option" style={{ padding: '10px 14px' }}>
                <input type="radio" name="dest" className="check" checked={f.dest === 'vault'} onChange={() => setF({ ...f, dest: 'vault' })} />
                <span>Into the vault, account {pick.name}: nobody sees it</span>
              </label>
            ) : null}
          </div>
          {!pick.vault || f.dest === 'me' ? (
            <label className="option" style={{ padding: '10px 14px' }}>
              <input type="checkbox" className="check" checked={f.must} onChange={(e) => setF({ ...f, must: e.target.checked })} />
              <span>It must be changed at the next logon</span>
            </label>
          ) : null}
          <label className="option" style={{ padding: '10px 14px' }}>
            <input type="checkbox" className="check" checked={f.unlock} onChange={(e) => setF({ ...f, unlock: e.target.checked })} />
            <span>Unlock the account too</span>
          </label>
          {err ? (
            <p role="alert" style={ALERT}>
              {err}
            </p>
          ) : null}
          <div>
            <button type="button" className="btn main" disabled={busy || short} onClick={() => void send()}>
              Send the demand
            </button>
          </div>
          <small className="muted">Nothing changes in Active Directory now: the team that answers reads the steps, then resets.</small>
        </section>
      ) : err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
    </div>
  );
}

interface Look {
  lines: { ok: boolean | null; t: string }[];
  steps?: string[];
  can: boolean;
  as?: string;
}
interface Dem {
  id: string;
  st: string;
  mine: boolean;
  canWork: boolean;
  whoName: string;
  ask?: object | null;
}

// In the page of the demand: the steps and the button for the team; the new password, one time, for the person who asked.
export function AdResetBox({ d, done }: { d: Dem; done: (state: unknown) => void }) {
  const [look, setLook] = useState<Look | null>(null),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false),
    [pw, setPw] = useState(''),
    [copied, setCopied] = useState(false);
  const work = d.canWork && (d.st === 'todo' || d.st === 'doing'),
    a = (d.ask || {}) as { dest?: string; shown?: string; until?: string; name?: string; must?: boolean },
    waits = d.mine && d.st === 'done' && a.dest === 'me' && !a.shown && !!a.until && Date.parse(a.until) > Date.now();
  useEffect(() => {
    if (!work) return;
    setLook(null);
    call('GET', `/api/demands/${d.id}/adreset`).then(setLook, (e) => setErr(why(e)));
  }, [d.id, work]);
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErr('');
    try {
      await fn();
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
  };
  if (!work && !waits && !pw && !(d.mine && a.shown)) return null;
  return (
    <section className="card col gap-12" aria-label="Reset an AD password">
      {work ? (
        <>
          <h2 className="h2">Before the reset</h2>
          {look ? (
            <>
              <ul className="col gap-6 m-0" style={{ listStyle: 'none', padding: 0 }}>
                {look.lines.map((x) => (
                  <li key={x.t} className="row gap-8" style={{ alignItems: 'flex-start' }}>
                    <span style={x.ok === false ? { ...GREEN, background: '#fde8e6', color: '#7a0f15' } : x.ok ? GREEN : { ...GREEN, background: '#eef0f4', color: '#333' }}>
                      {x.ok === false ? 'No' : x.ok ? 'OK' : 'Note'}
                    </span>
                    <span style={{ overflowWrap: 'anywhere' }}>{x.t}</span>
                  </li>
                ))}
              </ul>
              <h3 className="m-0 w-600" style={{ fontSize: 16 }}>
                What IT Factory writes in Active Directory{look.as ? `, as ${look.as}` : ''}
              </h3>
              <ol className="m-0 col gap-4" style={{ paddingLeft: 22 }}>
                {(look.steps || []).map((x) => (
                  <li key={x} style={{ overflowWrap: 'anywhere' }}>
                    {x}
                  </li>
                ))}
              </ol>
              <div>
                <button
                  type="button"
                  className="btn main"
                  disabled={busy || !look.can}
                  onClick={() =>
                    void run(async () => {
                      const r = await call('POST', `/api/demands/${d.id}/adreset`);
                      done(r.state);
                    })
                  }
                >
                  Reset the password
                </button>
              </div>
              {look.can ? null : <p style={LOOK}>It cannot be reset as it is: see the lines that say No.</p>}
            </>
          ) : err ? null : (
            <p className="m-0 muted">Reading the directory…</p>
          )}
        </>
      ) : null}
      {waits && !pw ? (
        <>
          <h2 className="h2">The new password</h2>
          <p className="m-0">
            It is shown <b>one time</b>, then removed from IT Factory. Be ready to copy it where it must go.
          </p>
          <div>
            <button
              type="button"
              className="btn main"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  const r = await call('POST', `/api/demands/${d.id}/adreset/show`);
                  setPw(r.password);
                })
              }
            >
              Show the new password
            </button>
          </div>
        </>
      ) : null}
      {pw ? (
        <>
          <h2 className="h2">The new password of {a.name}</h2>
          <code className="mono" style={{ padding: '12px 14px', borderRadius: 12, background: '#f3f4f8', fontSize: 18, overflowWrap: 'anywhere', userSelect: 'all' }}>
            {pw}
          </code>
          <div className="row gap-10 wrap middle">
            <button
              type="button"
              className="btn"
              onClick={() => {
                void navigator.clipboard?.writeText(pw).then(() => setCopied(true));
              }}
            >
              Copy
            </button>
            {copied ? <span style={GREEN}>Copied</span> : null}
          </div>
          <p style={LOOK}>It is not kept: once this page is closed, only a new reset gives another one.{a.must ? ' Active Directory asks for a new one at the first logon.' : ''}</p>
        </>
      ) : d.mine && a.shown && !work ? (
        <p className="m-0 muted">The new password was shown to you one time, and is not kept.</p>
      ) : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
    </section>
  );
}
