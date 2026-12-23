import { useEffect, useState } from 'react';
import { accName } from './core/accounts';
import { offCall, onBody, state, under, type AccessAnswer, type AccessKind, type AccessRow } from './core/accessto';
import { act, call } from './core/api';
import { copyText, saveFrom } from './core/browser';
import { HOURS, clock } from './core/dates';
import { Icon } from './core/icons';
import { why } from './core/library';
import { S, readOnly, roToast } from './core/state';
import { copyPassword, openAs } from './core/ways';
import type { Comp } from './core/answers';

// 2.7a (Jerem, 23 December 2026, 08:13): "When the password / username and people are authorized, can it be available on the server object or the app or
// environment ?" Samples demo-2.7, 8 to 11. The server says which accounts this person may use here; the password still comes from the vault.
const SMALL = { minHeight: 38, padding: '0 12px', fontSize: 14, whiteSpace: 'nowrap' as const };
const LIST = { margin: 0, padding: 0, listStyle: 'none' };

/** Ask for an account that needs an approval, here, without going to the vault. */
function Ask({ r, done }: { r: AccessRow; done: () => void }) {
  const [text, setText] = useState(''),
    [hours, setHours] = useState(Math.min(4, r.max));
  return (
    <form
      className="row wrap bottom gap-8"
      style={{ flex: '1 1 100%' }}
      onSubmit={(e) => {
        e.preventDefault();
        void act('POST', '/api/asks', { account: r.id, why: text.trim(), hours }, 'Request sent').then((ok) => ok && done());
      }}
    >
      <label className="col gap-4 fs-14" style={{ flex: '1 1 220px' }}>
        <span className="w-500">Why you need it</span>
        <input className="field" value={text} maxLength={200} autoFocus onChange={(e) => setText(e.target.value)} />
      </label>
      <label className="col gap-4 fs-14">
        <span className="w-500">For how long</span>
        <select className="field" value={hours} onChange={(e) => setHours(+e.target.value)}>
          {HOURS.filter(([v]) => +v <= r.max).map(([v, t]) => (
            <option key={v} value={v}>
              {t}
            </option>
          ))}
        </select>
      </label>
      <button type="submit" className="btn main" disabled={!text.trim()}>
        Send
      </button>
      <button type="button" className="btn" onClick={done}>
        Cancel
      </button>
    </form>
  );
}

function Row({ r, kind, id, comp }: { r: AccessRow; kind: AccessKind; id: string; comp?: Comp | null }) {
  const [asking, setAsking] = useState(false);
  const st = state(r, clock),
    can = r.st === 'ok' || r.st === 'open',
    full = accName(r),
    way = can && comp ? openAs(comp, r.name) : null,
    off = S.role === 'Admin' ? offCall(kind, id, S.accounts.find((a) => a.id === r.id) as any) : null;
  return (
    <li className="row wrap" style={{ gap: '8px 14px', alignItems: 'center', padding: '12px 0', borderBottom: '1px solid var(--line)' }}>
      <span className="min-0 break" style={{ flex: '1 1 220px' }}>
        <a href="#Main" className="ink w-600" style={{ textUnderlineOffset: 3 }} onClick={() => (S.sel = r.id)} aria-label={`${full}, in the vault`}>
          {r.name}
        </a>
        <span className="block muted fs-14">{under(r)}</span>
      </span>
      <span className="row wrap middle gap-8">
        <span style={{ padding: '2px 9px', borderRadius: 7, fontSize: 13, fontWeight: 600, whiteSpace: 'nowrap', background: st.bg, color: st.fg }}>{st.t}</span>
        {way ? (
          <a className="btn" style={SMALL} href={way.href} target={way.target} rel="noopener noreferrer" onClick={way.go} aria-label={way.al}>
            {way.t}
          </a>
        ) : null}
        {can ? (
          <button type="button" className="btn" style={SMALL} onClick={() => copyText(r.name, 'User name')} aria-label={'Copy the user name ' + full}>
            User name
          </button>
        ) : null}
        {can && r.has ? (
          <button type="button" className="btn" style={SMALL} onClick={() => void copyPassword({ id: r.id, name: r.name }, r.env)} aria-label={'Copy the password of ' + full}>
            Password
          </button>
        ) : null}
        {can && r.key ? (
          <button type="button" className="btn" style={SMALL} onClick={() => void saveFrom('POST', `/api/accounts/${r.id}/key`)} aria-label={'Download the SSH key of ' + full}>
            SSH key
          </button>
        ) : null}
        {can && !r.has && !r.key ? <span className="muted fs-14">No password yet</span> : null}
        {r.st === 'ask' && !asking ? (
          <button type="button" className="btn" style={SMALL} onClick={() => (readOnly() ? roToast() : setAsking(true))} aria-label={'Ask for access to ' + full}>
            Ask for access
          </button>
        ) : null}
        {off ? (
          <button
            type="button"
            className="btn"
            style={{ ...SMALL, width: 38, padding: 0 }}
            aria-label={`Take ${full} off this page`}
            title="Take it off this page: the account stays in the vault"
            onClick={() => (readOnly() ? roToast() : void act(off.method, off.path as '/api/accounts/{account_id}/remove', off.body, full + ' is off this page'))}
          >
            <Icon name="close" size={16} />
          </button>
        ) : null}
      </span>
      {asking ? <Ask r={r} done={() => setAsking(false)} /> : null}
    </li>
  );
}

/** An admin links an account of the vault to this thing. */
function Link({ kind, id, here, close }: { kind: AccessKind; id: string; here: Set<string>; close: () => void }) {
  const [q, setQ] = useState(''),
    words = q.trim().toLowerCase().split(/\s+/),
    found = S.accounts.filter((a) => !here.has(a.id) && words.every((w) => [a.name, a.use, a.desc].join(' ').toLowerCase().includes(w))).slice(0, 6);
  return (
    <div className="panel">
      <label className="col gap-6">
        <span className="w-500 fs-15">Find an account</span>
        <input type="text" autoComplete="off" autoFocus value={q} onChange={(e) => setQ(e.target.value)} className="field" data-lpignore="true" />
      </label>
      <div role="group" aria-label="Suggestions" className="col gap-2">
        {found.map((a) => (
          <button
            key={a.id}
            type="button"
            className="suggestion"
            onClick={() => void act('POST', `/api/accounts/${a.id}/add`, onBody(kind, id)!, accName(a) + ' shows here now').then((ok) => ok && close())}
          >
            <span className="accent row">
              <Icon name="plus" size={18} />
            </span>
            <span className="min-0">
              <span className="block w-600 break">{accName(a)}</span>
              <span className="block fs-14 muted">{a.restricted ? 'Admins only' : a.desc}</span>
            </span>
          </button>
        ))}
        {found.length ? null : <p className="m-0 muted fs-15">Nothing matches. Add new accounts in the vault.</p>}
      </div>
    </div>
  );
}

/** The accounts this person may use on one thing. Nothing at all for a user when there is none, unless `none` says so. */
export function AccessCard({ kind, id, of, title = 'Access', comp, none, plain }: { kind: AccessKind; id: string; of?: string; title?: string; comp?: Comp | null; none?: string; plain?: boolean }) {
  const [got, setGot] = useState<AccessAnswer | null>(null),
    [err, setErr] = useState(''),
    [add, setAdd] = useState(false),
    [turn, setTurn] = useState(0);
  const ref = of || `${kind}:${id}`,
    // read again when an account, a request or a row changed since: the state of the app is new after each change
    mark = S.accounts.map((a) => a.id + a.srv.length + a.ask + a.has.length + (a.els || []).length + (a.envs || []).length).join() + S.asks.map((x) => x.id + x.status).join();
  useEffect(() => {
    let live = true;
    (call as any)('GET', '/api/access?of=' + encodeURIComponent(ref), undefined, true).then(
      (x: AccessAnswer) => live && (setGot(x), setErr('')),
      (e: unknown) => live && setErr(why(e)),
    );
    return () => {
      live = false;
    };
  }, [ref, mark, turn]);
  const next = Math.min(...(got?.groups.flatMap((g) => g.rows.map((r) => r.until || Infinity)) || []), Infinity);
  useEffect(() => {
    if (!Number.isFinite(next)) return;
    const t = setTimeout(() => setTurn((n) => n + 1), Math.min(Math.max(next - Date.now(), 0) + 1500, 2 ** 31 - 1)); // an access that ends closes here too
    return () => clearTimeout(t);
  }, [next]);
  const admin = S.role === 'Admin' && !!onBody(kind, id);
  if (err || !got) return err && (admin || none) ? <p className="m-0 muted fs-15">{err}</p> : null;
  if (!got.n && !admin && !none) return null;
  return (
    <section aria-label={title} className={plain ? 'col gap-8 min-0' : 'card col gap-8 min-0'} style={plain ? undefined : { padding: '16px 20px' }}>
      <div className="row middle gap-12">
        <h2 className={plain ? 'grow m-0 w-600' : 'h2 grow'} style={plain ? { fontSize: 16 } : undefined}>
          {title}
        </h2>
        {admin ? (
          <button type="button" className="icon-btn" aria-label="Link an account" aria-expanded={add} onClick={() => (readOnly() ? roToast() : setAdd(!add))}>
            <Icon name={add ? 'close' : 'plus'} />
          </button>
        ) : null}
      </div>
      {add ? <Link kind={kind} id={id} here={new Set(got.groups.flatMap((g) => g.rows.map((r) => r.id)))} close={() => setAdd(false)} /> : null}
      {got.groups.map((g) => (
        <div key={g.title} className="col gap-2">
          {g.title ? (
            <h3 className="m-0 w-600" style={{ fontSize: 16, marginTop: 6 }}>
              {g.title}
            </h3>
          ) : null}
          <ul style={LIST}>
            {g.rows.map((r) => (
              <Row key={r.id} r={r} kind={kind} id={id} comp={comp} />
            ))}
          </ul>
        </div>
      ))}
      {got.n ? (
        <p className="m-0 muted fs-14">Each copy of a password is written in Activity. It leaves the clipboard after 30 seconds.</p>
      ) : (
        <p className="m-0 muted fs-15">{none || 'No account here yet.'}</p>
      )}
    </section>
  );
}
