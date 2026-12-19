import { errorText } from './core/words';
// 2.3c: the break-glass export (Maintenance view): the accounts that rebuild the lab, the master key and the emergency password,
// in one HTML file locked with a password of its own, made by a maintenance admin with a phone code. The server keeps nothing of it.
import React from 'react';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { BreakGlass } from './core/answers';

const C = {
  ink: '#0f1f1e',
  grey: '#4f6563',
  line: '#d5e4e2',
  soft: '#eef5f4',
  teal: '#0f3d3b',
  red: '#7a1f1f',
  amberBg: '#fff1d6',
  amber: '#5c3b00',
  okBg: '#dff3e4',
  ok: '#14532d',
};
const box = { display: 'flex', flexDirection: 'column', gap: 14, padding: 22, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff' };
const input = (o: { maxWidth?: number; fontWeight: number; width?: number; letterSpacing?: string }) => ({
  minHeight: 46,
  padding: '0 12px',
  borderRadius: 12,
  border: '1px solid #7f9794',
  font: 'inherit',
  color: C.ink,
  background: '#fff',
  boxSizing: 'border-box',
  ...o,
});
const btn = (main: boolean) => ({
  minHeight: 46,
  padding: '0 20px',
  borderRadius: 12,
  border: main ? 0 : '1px solid #7f9794',
  background: main ? C.red : '#fff',
  color: main ? '#fff' : C.ink,
  font: 'inherit',
  fontWeight: 600,
  cursor: 'pointer',
});
const pill = (bg: string, fg: string, t: string) => (
  <span
    style={{
      display: 'inline-flex',
      alignItems: 'center',
      minHeight: 24,
      padding: '0 9px',
      borderRadius: 999,
      background: bg,
      color: fg,
      fontSize: 13,
      fontWeight: 650,
      whiteSpace: 'nowrap',
    }}
  >
    {t}
  </span>
);
const day = (iso: string) => (iso ? new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' }) : '');

export function BreakGlassView({
  call,
  toast,
  download,
  onMade,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  download: (name: string, data: BlobPart) => void;
  onMade: () => Promise<boolean>;
}) {
  const [v, setV] = React.useState<BreakGlass | { err: string } | null>(null);
  const [ids, setIds] = React.useState<string[]>([]);
  const [master, setMaster] = React.useState(true);
  const [q, setQ] = React.useState('');
  const [f, setF] = React.useState({ password: '', again: '', emergency: '', code: '' });
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState('');
  const load = React.useCallback(async () => {
    try {
      const d = await call('GET', '/api/break-glass');
      setV(d);
      setIds(d.accounts.filter((a) => a.in).map((a) => a.id));
      setMaster(d.master);
    } catch (e) {
      setV({ err: errorText(e) });
    }
  }, []);
  React.useEffect(() => {
    load();
  }, []);
  if (!v)
    return (
      <p role="status" style={{ margin: 0, color: C.grey }}>
        Reading the vault…
      </p>
    );
  if ((v as any).err)
    return (
      <p role="alert" style={{ margin: 0 }}>
        {(v as any).err}
      </p>
    );
  const byId = Object.fromEntries((v as any).accounts.map((a: any) => [a.id, a]));
  const kit = ids.map((i) => byId[i]).filter(Boolean);
  const found =
    q.trim().length < 2
      ? []
      : (v as any).accounts.filter((a: any) => !ids.includes(a.id) && (a.name + ' ' + a.descr + ' ' + a.where.join(' ')).toLowerCase().includes(q.trim().toLowerCase())).slice(0, 8);
  const tooShort = f.password.length < (v as any).least;
  const same = f.password === f.again;
  const make = async () => {
    setErr('');
    if (!ids.length && !master) return setErr('Tick at least one account, or the master key.');
    if (tooShort) return setErr('The password of the file needs ' + (v as any).least + ' characters or more. A sentence is easier to keep.');
    if (!same) return setErr('The two passwords of the file are not the same.');
    if (!/^\d{6}$/.test(f.code.replace(/\s/g, ''))) return setErr('Type the 6 digits your phone shows now.');
    setBusy(true);
    try {
      const r = await call('POST', '/api/break-glass', {
        ids,
        master,
        password: f.password,
        again: f.again,
        emergency: f.emergency,
        code: f.code.replace(/\s/g, ''),
      });
      if (r.blob && r.name) download(r.name, r.blob); // the demo makes no file
      setF({ password: '', again: '', emergency: '', code: '' });
      toast('Made. Open it once now with its password, then keep it offline.');
      await load();
      if (onMade) onMade();
    } catch (e) {
      setErr(errorText(e));
      setF({ ...f, code: '' });
    }
    setBusy(false);
  };
  const late = (v as any).changed.length || (v as any).gone.length || (v as any).keyChanged || (v as any).bucketChanged;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22, maxWidth: 1000, color: C.ink }}>
      {(v as any).last ? (
        <section aria-label="The last file" style={{ ...box, background: late ? C.amberBg : C.okBg, borderColor: late ? '#e7c66b' : '#a9d8b6', color: late ? C.amber : C.ok } as any}>
          <h2 style={{ margin: 0, fontSize: 20 }}>{late ? 'The last file is out of date' : 'The last file is up to date'}</h2>
          <p style={{ margin: 0 }}>
            {'Made on ' +
              day((v as any).last.at) +
              ' by ' +
              (v as any).last.by +
              ': ' +
              (v as any).last.n +
              ' account' +
              ((v as any).last.n === 1 ? '' : 's') +
              ((v as any).last.master ? ', the master key' : '') +
              ((v as any).last.emergency ? ', the emergency password' : '') +
              '.'}
          </p>
          {(v as any).changed.length ? <p style={{ margin: 0 }}>{'Changed since: ' + (v as any).changed.join(', ') + '.'}</p> : null}
          {(v as any).gone.length ? <p style={{ margin: 0 }}>{'No longer in the vault: ' + (v as any).gone.join(', ') + '.'}</p> : null}
          {(v as any).keyChanged ? <p style={{ margin: 0 }}>The master key changed since.</p> : null}
          {(v as any).bucketChanged ? <p style={{ margin: 0 }}>It has not the keys that the bucket of Restore to any minute has now: without them, nobody opens it.</p> : null}
          {late ? <p style={{ margin: 0, fontWeight: 600 }}>Make a new file, and destroy the old copies.</p> : null}
        </section>
      ) : (
        <p style={{ margin: 0, padding: '14px 18px', borderRadius: 14, background: C.amberBg, color: C.amber }}>
          No file made yet. Make one once the lab is built, and each time a password in it changes.
        </p>
      )}
      <section aria-label="What goes in the file" style={box as any}>
        <h2 style={{ margin: 0, fontSize: 22 }}>What goes in the file</h2>
        <p style={{ margin: 0, color: C.grey }}>
          The 10 to 20 accounts that rebuild the lab: the domain, the CAs, Prism Central, the CVMs and IPMI, Objects, Harbor, the service account of IT Factory.
        </p>
        <ul style={{ listStyle: 'none', margin: 0, padding: 0, border: '1px solid ' + C.line, borderRadius: 14, overflow: 'hidden' }}>
          {kit.map((a: any) => (
            <li key={a.id} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10, padding: '10px 14px', borderTop: '1px solid ' + C.line }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 10, minHeight: 30, flex: '1 1 260px', fontWeight: 600 }}>
                <input type="checkbox" checked onChange={() => setIds(ids.filter((x) => x !== a.id))} style={{ width: 20, height: 20 }} />
                {a.name}
              </label>
              <span style={{ color: C.grey, fontSize: 14, flex: '2 1 280px' }}>
                {[a.descr, a.where.join(', ') + (a.more ? ' +' + a.more : ''), a.envs.length ? (a.envs.length > 1 ? a.envs.length + ' passwords' : '') : a.key ? 'SSH key only' : 'no password']
                  .filter(Boolean)
                  .join(' · ')}
              </span>
              {a.since ? pill(C.amberBg, C.amber, 'Changed ' + day(a.changed)) : null}
              {a.approval ? pill(C.soft, C.teal, 'Needs approval in the vault') : null}
            </li>
          ))}
          <li style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '10px 14px', borderTop: kit.length ? '1px solid ' + C.line : 0 }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 10, minHeight: 30, flex: '1 1 260px', fontWeight: 600 }}>
              <input type="checkbox" checked={master} onChange={(e) => setMaster(e.target.checked)} style={{ width: 20, height: 20 }} />
              {(v as any).bucket ? 'IT Factory master key, and the keys of the bucket of Restore to any minute' : 'IT Factory master key'}
            </label>
            <span style={{ color: C.grey, fontSize: 14, flex: '2 1 280px' }}>{'On a sheet of its own, to keep apart from the database backups · key id ' + (v as any).keyId}</span>
          </li>
        </ul>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 }}>
          Add an account from the vault
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="A name, a server, what it is for" style={input({ maxWidth: 520, fontWeight: 400 }) as any} />
        </label>
        {found.length ? (
          <ul aria-label="Accounts found" style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 6, maxWidth: 720 }}>
            {found.map((a: any) => (
              <li key={a.id}>
                <button
                  type="button"
                  onClick={() => (setIds(ids.concat(a.id)), setQ(''))}
                  style={{ ...btn(false), width: '100%', textAlign: 'left', fontWeight: 500, display: 'flex', gap: 10, alignItems: 'center' }}
                >
                  <strong>{a.name}</strong>
                  <span style={{ color: C.grey, fontSize: 14 }}>{[a.descr, a.where.join(', ')].filter(Boolean).join(' · ')}</span>
                </button>
              </li>
            ))}
          </ul>
        ) : q.trim().length >= 2 ? (
          <p style={{ margin: 0, color: C.grey }}>No other account matches.</p>
        ) : null}
        {ids.length > (v as any).most ? (
          <p role="alert" style={{ margin: 0, color: C.red }}>
            {(v as any).most + ' accounts at most in one file.'}
          </p>
        ) : null}
      </section>
      <section aria-label="Make the file" style={box as any}>
        <h2 style={{ margin: 0, fontSize: 22 }}>Make the file</h2>
        <p style={{ margin: 0, color: C.grey }}>
          {
            'One HTML page, it-factory-break-glass-<date>.html, encrypted with AES-256. It opens in any browser, offline, without IT Factory. The server keeps nothing of it, and never keeps the passwords you type here.'
          }
        </p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600, flex: '1 1 300px' }}>
            Password of the file
            <input type="password" autoComplete="new-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} style={input({ fontWeight: 400 }) as any} />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600, flex: '1 1 300px' }}>
            Again
            <input type="password" autoComplete="new-password" value={f.again} onChange={(e) => setF({ ...f, again: e.target.value })} style={input({ fontWeight: 400 }) as any} />
          </label>
        </div>
        <p style={{ margin: 0, fontSize: 14, color: f.password && tooShort ? C.red : C.grey }}>{(v as any).least + ' characters or more. Keep it apart from the file: on paper, in another safe.'}</p>
        {(v as any).emergencyOn ? (
          <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600, maxWidth: 620 }}>
            Emergency password, to put it in the file (optional)
            <input type="password" autoComplete="off" value={f.emergency} onChange={(e) => setF({ ...f, emergency: e.target.value })} style={input({ fontWeight: 400 }) as any} />
            <span style={{ fontWeight: 400, fontSize: 14, color: C.grey }}>IT Factory keeps only its hash: it is checked, put in the file, and not kept.</span>
          </label>
        ) : null}
        {(v as any).code ? (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'flex-end' }}>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 }}>
              Phone code
              <input
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={7}
                value={f.code}
                onChange={(e) => setF({ ...f, code: e.target.value })}
                style={input({ width: 160, fontWeight: 400, letterSpacing: '0.1em' }) as any}
              />
            </label>
            <button type="button" disabled={busy} onClick={make} style={btn(true)}>
              {busy ? 'Making the file…' : 'Make the file'}
            </button>
          </div>
        ) : (
          <p role="alert" style={{ margin: 0, padding: '14px 18px', borderRadius: 14, background: C.amberBg, color: C.amber }}>
            Making this file needs your phone code, and this account has none. The emergency account cannot make it: sign in with your own maintenance account.
          </p>
        )}
        {err ? (
          <p role="alert" style={{ margin: 0, color: C.red, fontWeight: 600 }}>
            {err}
          </p>
        ) : null}
      </section>
      <section aria-label="Keep it" style={box as any}>
        <h2 style={{ margin: 0, fontSize: 20 }}>Keep it</h2>
        <ul style={{ margin: 0, paddingLeft: 22, display: 'flex', flexDirection: 'column', gap: 4 }}>
          <li>Open it once now, on this PC, with its password: the accounts show. With a wrong password, nothing shows.</li>
          <li>Copy it to two USB sticks kept in two safes, never next to the database backups. Keep its password on paper, apart.</li>
          <li>Printed, the master key comes on a sheet of its own: keep that sheet apart too.</li>
          <li>Each quarter, open it on a PC with no network. After you use it, change each password you used, and make a new file.</li>
        </ul>
      </section>
    </div>
  );
}
