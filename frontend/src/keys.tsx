import { errorText } from './core/words';
// 2.4b: the keys of IT Factory and its read-only servers, as agreed on 17 December (screens 6 to 11 of the 2.4 sample):
// Maintenance, Keys; the asks and the read-only servers in Deployment and recovery; the locked page of a read-only server;
// its banner, and the alarm banner on the primary's pages.
import React from 'react';
import type { Public, ReadOnly } from './core/answers';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { Keys, KeysSharesDone, KeysSharesGiven } from './core/answers';

const C = {
  ink: '#10201f',
  grey: '#4f6563',
  line: '#d5e4e2',
  soft: '#eef5f4',
  teal: '#0f5c56',
  amberBg: '#fff1d6',
  amber: '#5c3b00',
  okBg: '#e6f6ee',
  ok: '#07452f',
  red: '#9b1219',
};
const MONO = "'JetBrains Mono', Consolas, monospace";
const card = (label: string, ...kids: any) => (
  <section aria-label={label} style={{ display: 'flex', flexDirection: 'column', gap: 14, padding: 22, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff' }}>
    {kids}
  </section>
);
const h2 = (t: string, size = 20) => <h2 style={{ margin: 0, fontSize: size }}>{t}</h2>;
const note = (t: string, warn?: boolean) => (
  <p style={warn ? { margin: 0, padding: '12px 16px', borderRadius: 12, background: C.amberBg, color: C.amber } : { margin: 0, fontSize: 15, color: C.grey }}>{t}</p>
);
const chip = (t: string, kind?: string) => {
  const k = { ok: [C.okBg, C.ok], warn: [C.amberBg, C.amber], grey: ['#eef2f1', '#33403f'], teal: ['#e3f1ef', '#0f3d3b'], bad: ['#fde8e6', '#7a0f15'] }[kind || 'ok'];
  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        minHeight: 26,
        padding: '0 10px',
        borderRadius: 999,
        fontSize: 14,
        fontWeight: 600,
        background: k![0],
        color: k![1],
        whiteSpace: 'nowrap',
      }}
    >
      {t}
    </span>
  );
};
const btn = (main: boolean, danger?: boolean) => ({
  minHeight: 46,
  padding: '0 20px',
  borderRadius: 12,
  border: main ? 0 : '1px solid #cfe0de',
  background: danger ? C.red : main ? C.teal : '#fff',
  color: main || danger ? '#fff' : C.ink,
  font: 'inherit',
  fontWeight: 600,
  cursor: 'pointer',
});
const field = {
  minHeight: 46,
  boxSizing: 'border-box',
  padding: '0 14px',
  font: 'inherit',
  color: C.ink,
  background: '#fff',
  border: '1px solid #7c9a97',
  borderRadius: 12,
};
const row = (...kids: any) => <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>{kids}</div>;
const tick = (t: string, ok = true) => (
  <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 15 }}>
    <span aria-hidden style={{ color: ok ? C.ok : C.amber, fontWeight: 700 }}>
      {ok ? '✓' : '!'}
    </span>
    <span>{t}</span>
  </div>
);
const hhmm = (iso: string) => (iso ? new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '');
const when = (iso: string) => (iso ? new Date(iso).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '');
const left = (s: number) => (s >= 3600 ? Math.floor(s / 3600) + ' h ' + Math.floor((s % 3600) / 60) + ' min' : Math.ceil(s / 60) + ' min');
const code6 = (t: string) => t.replace(/\s/g, '');
function Code({ id, value, onChange }: { id: string; value: string; onChange: React.Dispatch<React.SetStateAction<string>> }) {
  return (
    <label htmlFor={id} style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 }}>
      Your phone code
      <input
        id={id}
        type="text"
        inputMode="numeric"
        autoComplete="one-time-code"
        placeholder="6 digits"
        value={value}
        onChange={(e) => onChange(e.target.value.slice(0, 7))}
        style={{ ...field, width: 180, fontFamily: MONO, fontSize: 18 } as any}
      />
    </label>
  );
}

// ---------- Maintenance, Keys

export function KeysView({
  call,
  toast,
  go,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  go: (p: string) => void;
}) {
  const [v, setV] = React.useState<Keys | { err: string } | KeysSharesDone | null>(null);
  const [code, setCode] = React.useState('');
  const [made, setMade] = React.useState(false);
  const [busy, setBusy] = React.useState('');
  const [err, setErr] = React.useState<{ vault: string } | { shares: string }>({} as any);
  const [holders, setHolders] = React.useState(['', '', '']);
  const [shCode, setShCode] = React.useState('');
  const [shown, setShown] = React.useState<KeysSharesGiven[] | null>(null);
  const [asked, setAsked] = React.useState(false);
  const load = React.useCallback(async () => {
    try {
      setV(await call('GET', '/api/keys'));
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
        Reading the keys…
      </p>
    );
  if ((v as any).err)
    return (
      <p role="alert" style={{ margin: 0 }}>
        {(v as any).err}
      </p>
    );
  const give = async () => {
    setErr({} as any);
    if (!/^\d{6}$/.test(code6(code))) return setErr({ vault: 'Type the 6 digits your phone shows now.' });
    setBusy('vault');
    try {
      setV(await call('POST', '/api/keys/vault', { code: code6(code), backup: made }));
      toast('The vault has its own key. Make a new break-glass file: it carries both keys.');
    } catch (e) {
      setErr({ vault: errorText(e) });
    }
    setCode('');
    setBusy('');
  };
  const makeShares = async () => {
    setErr({} as any);
    if (holders.some((x) => !x.trim())) return setErr({ shares: 'Name the three holders, one for each share.' });
    if (!/^\d{6}$/.test(code6(shCode))) return setErr({ shares: 'Type the 6 digits your phone shows now.' });
    setBusy('shares');
    try {
      const r = await call('POST', '/api/keys/shares', { code: code6(shCode), holders: holders.map((x) => x.trim()) });
      setShown(r.given);
      setV(r);
      setAsked(false);
    } catch (e) {
      setErr({ shares: errorText(e) });
    }
    setShCode('');
    setBusy('');
  };
  const vault = (v as any).vault,
    sh = (v as any).shares,
    bg = (v as any).breakglass;
  const servers = (v as any).servers.length ? (v as any).servers : [{ name: 'this server', v: (v as any).version, ok: true, vault: vault.here, me: true }];
  const master = card(
    'Master key',
    row(h2('Master key'), chip('key id ' + (v as any).master.id, 'grey')),
    note('Names, Activity, projects, settings, the directory and the phone codes: what sign-in and the inventory need.'),
    tick('On the full servers, root only, in ' + (v as any).master.file),
    tick((v as any).readonly.length ? 'Never on the disk of ' + (v as any).readonly.map((x: any) => x.name).join(', ') : 'Never on the disk of a read-only server'),
  );
  const vaultCard = card(
    'Vault key',
    row(h2('Vault key'), vault.id ? chip('key id ' + vault.id, 'grey') : null, vault.on ? chip('In use since ' + when(vault.at)) : chip('Not in use yet', 'warn')),
    note('Account passwords, SSH private keys, My secrets, and the passwords waiting in a rotation or a reset.'),
    vault.on ? (
      <p style={{ margin: 0 }}>
        <b>{vault.values + ' vault secrets'}</b>
        {' were sealed again by ' + vault.by + '. Every new one is sealed with the vault key.'}
      </p>
    ) : (
      <p style={{ margin: 0, fontSize: 16 }}>
        <b>{vault.left + ' vault secret' + (vault.left === 1 ? ' is' : 's are')}</b>
        {' still sealed with the master key.'}
      </p>
    ),
    !vault.on && !vault.here && note('This server has no vault key yet. On it: sudo bash scripts/vault-key.sh (DEPLOYMENT, step 44).', true),
    !vault.on &&
      servers.map((x: any) =>
        tick(x.name + (x.ok ? ' runs ' + x.v : ' runs ' + (x.v || 'an older version') + ': 2.4b is needed') + (x.vault ? ', with the vault key' : ''), x.ok && (x.vault || x.me)),
      ),
    !vault.on && tick((v as any).backup.ok ? 'A backup was made ' + when((v as any).backup.at) : 'No backup IT Factory knows of in the last 24 hours', (v as any).backup.ok || made),
    !vault.on && !(v as any).backup.ok && (
      <label style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 15 }}>
        <input type="checkbox" checked={made} onChange={(e) => setMade(e.target.checked)} style={{ width: 20, height: 20, margin: 0, accentColor: C.teal }} />I made a backup today: sudo bash
        scripts/backup.sh
      </label>
    ),
    !vault.on &&
      row(
        <Code id="kv-code" value={code} onChange={setCode} />,
        <button type="button" onClick={give} disabled={!!busy || !vault.here} style={{ ...btn(true), alignSelf: 'flex-end' }}>
          {busy === 'vault' ? 'Sealing again…' : 'Give the vault its own key'}
        </button>,
      ),
    !vault.on && note('All or nothing: every secret sealed again in one transaction.'),
    (err as any).vault && (
      <p role="alert" style={{ margin: 0, color: C.red, fontWeight: 600 }}>
        {(err as any).vault}
      </p>
    ),
  );
  const shares = card(
    'Key shares',
    row(h2('Key shares'), chip('2 of 3', 'teal')),
    note('Any two open both keys on a read-only server when the primary is gone. IT Factory keeps only a fingerprint of each share.'),
    sh.made ? (
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 15 }}>
        <thead>
          <tr style={{ textAlign: 'left', color: C.grey }}>
            {['Share', 'Holder', 'Made', 'State'].map((t) => (
              <th key={t} style={{ padding: '8px 10px', fontWeight: 600 }}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sh.holders.map((x: any) => (
            <tr key={x.n} style={{ borderTop: '1px solid #e3eeec' }}>
              <td style={{ padding: '10px' }}>{x.n}</td>
              <td style={{ padding: '10px' }}>
                <b>{x.holder}</b>
              </td>
              <td style={{ padding: '10px' }}>{when(x.at)}</td>
              <td style={{ padding: '10px' }}>{chip('Good')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    ) : (
      note('None yet: without them, a read-only server opens from the primary only.', true)
    ),
    shown && (
      <div role="region" aria-label="The new shares, shown once" style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: 16, borderRadius: 14, background: C.amberBg }}>
        <b>Shown once. Give each holder their own share, then close this.</b>
        {shown.map((x) => (
          <div key={x.n} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span>
              {'Share ' + x.n + ', for '}
              <b>{x.holder}</b>
            </span>
            <code style={{ fontFamily: MONO, fontSize: 15, overflowWrap: 'anywhere', padding: '8px 10px', borderRadius: 10, background: '#fff' }}>{x.text}</code>
          </div>
        ))}
        <div>
          <button type="button" onClick={() => setShown(null)} style={btn(false)}>
            They are given: close
          </button>
        </div>
      </div>
    ),
    !shown && !asked && (
      <div>
        <button type="button" onClick={() => setAsked(true)} disabled={!vault.on} style={btn(false)}>
          {sh.made ? 'Make new shares' : 'Make the shares'}
        </button>
      </div>
    ),
    !vault.on && !sh.made && note('Give the vault its own key first: the shares then open both keys.'),
    asked && (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {row(
          ...holders.map((x, i) => (
            <label key={i} htmlFor={'ks-h' + i} style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600, flex: '1 1 160px' }}>
              {'Holder of share ' + (i + 1)}
              <input id={'ks-h' + i} type="text" value={x} onChange={(e) => setHolders(holders.map((y, j) => (j === i ? e.target.value.slice(0, 80) : y)))} style={field as any} />
            </label>
          )),
        )}
        {row(
          <Code id="ks-code" value={shCode} onChange={setShCode} />,
          <button type="button" onClick={makeShares} disabled={!!busy} style={{ ...btn(true), alignSelf: 'flex-end' }}>
            Make them
          </button>,
          <button type="button" onClick={() => setAsked(false)} style={{ ...btn(false), alignSelf: 'flex-end' }}>
            Cancel
          </button>,
        )}
        {sh.made && note('New shares make the old ones useless.')}
      </div>
    ),
    (err as any).shares && (
      <p role="alert" style={{ margin: 0, color: C.red, fontWeight: 600 }}>
        {(err as any).shares}
      </p>
    ),
    note('Shares stay good after a change of the master or vault key. Make new ones when a holder leaves.'),
  );
  const ro = card(
    'Read-only servers',
    h2('Read-only servers'),
    (v as any).readonly.length ? (
      <ul style={{ margin: 0, paddingLeft: 20 }}>
        {(v as any).readonly.map((x: any) => (
          <li key={x.name}>
            <b>{x.name}</b>
            {' · ' + x.address + (x.site ? ' · ' + x.site : '')}
          </li>
        ))}
      </ul>
    ) : (
      note('None yet. Add a read-only server once the vault has its own key: it never gets a key file, only keys sealed for its memory.')
    ),
    <div>
      <button type="button" onClick={() => go('Deployment')} style={btn(false)}>
        {(v as any).readonly.length ? 'Deployment and recovery' : 'Add a read-only server'}
      </button>
    </div>,
  );
  const late = bg && vault.on && !bg.vault;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20, color: C.ink }}>
      {late && note('The break-glass file of ' + when(bg.at) + ' has the master key only. Make a new one: it then carries both keys.', true)}
      {!bg && vault.on && note('There is no break-glass file yet: make one, it carries both keys.', true)}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 20 }}>
        <div style={{ flex: '1 1 420px', display: 'flex', flexDirection: 'column', gap: 20 }}>
          {master}
          {vaultCard}
        </div>
        <div style={{ flex: '1 1 420px', display: 'flex', flexDirection: 'column', gap: 20 }}>
          {shares}
          {ro}
        </div>
      </div>
    </div>
  );
}

// ---------- Deployment and recovery: the asks of the read-only servers (on top), and the read-only servers (below the servers)

export function ReadonlyAsks({
  ro,
  call,
  toast,
  reload,
}: {
  ro: any;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  reload: () => Promise<void>;
}) {
  const [f, setF] = React.useState<any>({});
  const [err, setErr] = React.useState<any>({});
  if (!ro || !ro.asks.length) return null;
  const set = (id: string, o: { code: string } | { what: string } | { hours: number }) => setF({ ...f, [id]: { what: ro.vault ? 'both' : 'inventory', hours: 12, code: '', ...(f[id] || {}), ...o } });
  const one = (a: any) => {
    const x = { what: ro.vault ? 'both' : 'inventory', hours: 12, code: '', ...(f[a.id] || {}) };
    const go = async (path: string, body?: any) => {
      setErr({ ...err, [a.id]: '' });
      try {
        await call('POST', path, body);
        toast(body ? a.server + ' gets its keys through its copy of the database, within a minute.' : 'Refused. ' + a.server + ' asks again later.');
        reload();
      } catch (e) {
        setErr({ ...err, [a.id]: errorText(e) });
        set(a.id, { code: '' });
      }
    };
    const until = new Date(Date.now() + x.hours * 3600 * 1000);
    const radio = (what: string, title: string, sub: string) => (
      <label
        key={what}
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: 10,
          padding: '12px 14px',
          borderRadius: 12,
          border: (x.what === what ? 2 : 1) + 'px solid ' + (x.what === what ? C.teal : C.line),
          flex: '1 1 260px',
        }}
      >
        <input
          type="radio"
          name={'what-' + a.id}
          checked={x.what === what}
          disabled={what === 'both' && !ro.vault}
          onChange={() => set(a.id, { what })}
          style={{ width: 20, height: 20, marginTop: 2, accentColor: C.teal }}
        />
        <span>
          <b>{title}</b>
          <br />
          <span style={{ fontSize: 14, color: C.grey }}>{sub}</span>
        </span>
      </label>
    );
    return (
      <section
        key={a.id}
        aria-label={a.server + ' asks for its keys'}
        style={{ display: 'flex', flexDirection: 'column', gap: 16, padding: 24, borderRadius: 18, border: '2px solid ' + C.teal, background: '#f1f7f6' }}
      >
        {row(h2(a.server + ' asks for its keys', 23), chip(hhmm(a.at) + (a.why === 'restart' || a.why === 'start' ? ', after a restart' : a.why === 'vault' ? ', for its vault' : ''), 'warn'))}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16 }}>
          <div style={{ flex: '1 1 320px', padding: 16, borderRadius: 14, background: '#fff', border: '1px solid ' + C.line }}>
            <div style={{ fontWeight: 600 }}>Fingerprint</div>
            <div style={{ fontFamily: MONO, fontSize: 26, letterSpacing: '0.06em', color: C.teal }}>{a.fp}</div>
            <div style={{ fontSize: 14, color: C.grey }}>{'Compare it with ' + a.server + "'s locked page, or its console."}</div>
          </div>
          <div
            style={{
              flex: '1 1 320px',
              padding: 16,
              borderRadius: 14,
              background: '#fff',
              border: '1px solid ' + C.line,
              fontSize: 15,
              display: 'flex',
              flexDirection: 'column',
              gap: 4,
            }}
          >
            {tick(
              a.from === a.address ? 'From ' + a.address + ', its registered address' : 'From ' + (a.from || 'an unknown address') + ', not ' + a.address + ' (a NAT on the way?)',
              a.from === a.address,
            )}
            {tick('Signed with its own key, made when it was added')}
            {tick('Runs ' + (a.version || 'an unknown version'))}
          </div>
        </div>
        <div style={{ fontWeight: 600 }}>What to open</div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
          {radio('inventory', 'The inventory', 'Sign-in, components, network, the map. No password.')}
          {radio('both', 'The inventory and the vault', ro.vault ? 'Passwords too, with the usual rights and approvals.' : 'Give the vault its own key first (Keys).')}
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 18 }}>
          {x.what === 'both' && (
            <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 }}>
              The vault stays open
              <select value={x.hours} onChange={(e) => set(a.id, { hours: +e.target.value })} style={{ ...field, padding: '0 12px' } as any}>
                <option value={12}>{'12 hours, until ' + hhmm(until.toISOString())}</option>
                <option value={4}>4 hours</option>
              </select>
            </label>
          )}
          <Code id={'ro-code-' + a.id} value={x.code} onChange={(c: any) => set(a.id, { code: c })} />
          <button
            type="button"
            style={btn(true)}
            onClick={() =>
              /^\d{6}$/.test(code6(x.code))
                ? go(`/api/readonly/asks/${a.id}/open`, { what: x.what, hours: x.hours, code: code6(x.code) })
                : setErr({ ...err, [a.id]: 'Type the 6 digits your phone shows now.' })
            }
          >
            Open it
          </button>
          <button type="button" style={btn(false)} onClick={() => go(`/api/readonly/asks/${a.id}/refuse`)}>
            Refuse
          </button>
        </div>
        {err[a.id] && (
          <p role="alert" style={{ margin: 0, color: C.red, fontWeight: 600 }}>
            {err[a.id]}
          </p>
        )}
        {note('The keys go sealed to a key that exists only in ' + a.server + "'s memory: a copy of the answer opens nothing. Written in Activity and in syslog.")}
      </section>
    );
  };
  return <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>{ro.asks.map(one)}</div>;
}

const RO_STATE = (x: any) => {
  const st = x.status || {};
  if (!st.at) return ['Not heard from yet', 'grey'];
  if (x.alarm && x.alarm.kind === 'silent') return ['Silent since ' + hhmm(st.at), 'bad'];
  if (!st.open) return ['Locked since ' + hhmm(st.lockedSince || st.at), 'warn'];
  if (st.vault) return ['Vault open, ' + left(x.left) + ' left', x.left <= 1800 ? 'warn' : 'ok'];
  return ['Inventory open, vault closed', 'teal'];
};

export function ReadonlyServers({
  ro,
  ha,
  call,
  toast,
  reload,
  readKey,
  job,
}: {
  ro: any;
  ha: any;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  reload: () => Promise<void>;
  readKey: any;
  job: boolean;
}) {
  const blank = { ip: '', name: 'mirror-1', site: '', dns: '', pw: '', auto: false };
  const [dlg, setDlg] = React.useState('');
  const [a, setA] = React.useState(blank);
  const [fp, setFp] = React.useState({ fp: '', trusted: false, note: '' });
  const [rm, setRm] = React.useState({ name: '', typed: '' });
  const [err, setErr] = React.useState('');
  if (!ro) return null;
  const up = (o: { name?: string; ip?: string; dns?: string; site?: string; pw?: string; auto?: boolean }) => {
    setA({ ...a, ...o });
    setErr('');
  };
  const can = ha.ready && !ha.running && ro.vault && ha.key && ha.scenario <= 2;
  const why = !ro.vault
    ? 'Give the vault its own key first (Keys): a read-only server never gets a key file, only keys sealed for its memory.'
    : !ha.key
      ? "Make the servers' key first, below."
      : ha.scenario > 2
        ? 'In 2.4b a read-only server copies the built-in database of one or two servers; with three servers it comes once tried on the check cluster.'
        : '';
  const read = async () => {
    setFp({ fp: '', trusted: false, note: 'Connecting to ' + a.ip + '…' });
    const r = await readKey(a.ip);
    setFp({ fp: r.fp || '', trusted: false, note: r.note || '' });
  };
  const add = async () => {
    setErr('');
    try {
      await call('POST', '/api/ha/readonly', { ip: a.ip, name: a.name, site: a.site, dns: a.dns, fp: fp.fp, auto: a.auto, password: a.pw });
      setDlg('');
      setA(blank);
      setFp({ fp: '', trusted: false, note: '' });
      toast('Asked: follow it at the top of the page.');
      reload();
    } catch (e) {
      setErr(errorText(e));
    }
  };
  const remove = async () => {
    try {
      await call('POST', `/api/ha/readonly/${rm.name}/remove`, { confirm: rm.typed });
      setRm({ name: '', typed: '' });
      toast('Asked: follow it at the top of the page.');
      reload();
    } catch (e) {
      toast(errorText(e));
    }
  };
  const inp = (id: string, label: string, value: string, on: (a: string) => void, hint?: string, more?: { fontFamily: string }) => (
    <div style={{ flex: '1 1 260px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 6 }}>
      <label htmlFor={id} style={{ fontWeight: 600 }}>
        {label}
      </label>
      <input id={id} type="text" autoComplete="off" value={value} onChange={(e) => on(e.target.value)} style={{ ...field, width: '100%', ...(more || {}) } as any} />
      {hint && <span style={{ fontSize: 14, color: C.grey }}>{hint}</span>}
    </div>
  );
  const steps = [
    'Checks the host key of ' + (a.ip || 'the new server'),
    "Adds the servers' SSH key and checks it, then turns password sign-in off",
    'Checks the server: no swap, core dumps off, the time',
    'Installs Docker',
    'Copies IT Factory, with no key file',
    'Makes its certificate and its own identity key for asking the primary',
    'Streams the database: 5432 over TLS, slot ro_' + (a.name || 'name').replace(/-/g, '_') + ', account itfactory_ro (SELECT only)',
    'Starts locked, and asks the primary for its keys',
  ];
  return (
    <section aria-label="Read-only servers" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {row(
        <h2 style={{ margin: '6px 0 0', fontSize: 22, flex: '1 1 auto' }}>Read-only servers</h2>,
        <button type="button" disabled={!can || !!dlg} onClick={() => setDlg('add')} style={btn(false)}>
          Add a read-only server
        </button>,
      )}
      {why && note(why)}
      {ro.servers.length ? (
        <table style={{ width: '100%', borderCollapse: 'collapse', background: '#fff', border: '1px solid ' + C.line, borderRadius: 16, overflow: 'hidden' }}>
          <thead>
            <tr style={{ textAlign: 'left', color: C.grey, background: C.soft }}>
              {['Server', 'Address', 'Site', 'State', ''].map((t, i) => (
                <th key={i} style={{ padding: '12px 14px', fontWeight: 600 }}>
                  {t}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ro.servers.map((x: any) => {
              const st = RO_STATE(x);
              return (
                <tr key={x.name} style={{ borderTop: '1px solid #e3eeec' }}>
                  <td style={{ padding: '12px 14px' }}>
                    <b>{x.name}</b>
                    <div style={{ fontSize: 14, color: C.grey }}>{x.dns}</div>
                  </td>
                  <td style={{ padding: '12px 14px', fontFamily: MONO }}>{x.ip}</td>
                  <td style={{ padding: '12px 14px' }}>{x.site}</td>
                  <td style={{ padding: '12px 14px' }}>{chip(st[0], st[1])}</td>
                  <td style={{ padding: '12px 14px', textAlign: 'right' }}>
                    <button type="button" disabled={!!ha.running} aria-label={'Remove ' + x.name} onClick={() => setRm({ name: x.name, typed: '' })} style={btn(false)}>
                      Remove
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      ) : (
        note('None yet. A read-only server is a full IT Factory on its own VM, any subnet, with a live copy of the database and every change refused.')
      )}
      {rm.name &&
        card(
          'Remove ' + rm.name,
          h2('Remove ' + rm.name),
          <p style={{ margin: 0 }}>Its replication slot and its account on the primary go; its VM is not deleted and keeps no key. People who used it come back here.</p>,
          <div style={{ maxWidth: 360 }}>{inp('ro-rm', 'Type ' + rm.name + ' to confirm', rm.typed, (t) => setRm({ ...rm, typed: t.trim() }))}</div>,
          row(
            <button type="button" onClick={remove} disabled={rm.typed !== rm.name} style={btn(false, true)}>
              Remove it
            </button>,
            <button type="button" onClick={() => setRm({ name: '', typed: '' })} style={btn(false)}>
              Cancel
            </button>,
          ),
        )}
      {dlg === 'add' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {card(
            'Add a read-only server',
            row(
              h2('Add a read-only server', 22),
              <span style={{ flex: 1 }} />,
              <button type="button" onClick={() => setDlg('')} aria-label="Close" style={btn(false)}>
                ×
              </button>,
            ),
            <p style={{ margin: 0 }}>
              {
                'A full IT Factory on its own VM with a live copy of the database, every change refused. It never holds the moving address and never becomes the primary. The new server: Rocky Linux 10, 4 vCPU, 16 GB, a second disk for /data, any subnet, with the account '
              }
              <b>{ha.user || 'sysadmin'}</b>
              {' (sudo, password sign-in on).'}
            </p>,
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 18 }}>
              {inp('ro-name', 'Name', a.name, (t) => up({ name: t.trim().toLowerCase().slice(0, 32) }), 'Small letters, digits and dashes.')}
              {inp('ro-ip', 'Address', a.ip, (t) => (up({ ip: t.trim().slice(0, 15) }), setFp({ fp: '', trusted: false, note: '' })), 'Any subnet, even on another site', { fontFamily: MONO })}
            </div>,
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 18 }}>
              {inp('ro-dns', 'Its own name for people', a.dns, (t) => up({ dns: t.trim().toLowerCase().slice(0, 253) }), 'Never the moving address', {
                fontFamily: MONO,
              })}
              {inp('ro-site', 'Site', a.site, (t) => up({ site: t.slice(0, 60) }), 'Such as Lyon DC2.')}
            </div>,
            row(
              <button type="button" onClick={read} disabled={!a.ip || job} style={btn(false)}>
                Connect and read its host key
              </button>,
              <span role="status" style={{ fontSize: 14, color: C.grey }}>
                {fp.note}
              </span>,
            ),
            fp.fp && (
              <div
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 10,
                  padding: '14px 16px',
                  borderRadius: 12,
                  background: fp.trusted ? C.okBg : C.amberBg,
                }}
              >
                <span>
                  {'Host key of '}
                  <b style={{ fontFamily: MONO }}>{a.ip}</b>
                  {': '}
                  <b style={{ fontFamily: MONO, overflowWrap: 'anywhere' }}>{fp.fp}</b>
                </span>
                <span style={{ fontSize: 14 }}>
                  {'Compare it on the console of the VM in Prism: '}
                  <span style={{ fontFamily: MONO }}>ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub</span>
                </span>
                {fp.trusted ? (
                  <span style={{ fontWeight: 600, color: C.ok }}>Trusted.</span>
                ) : (
                  <div>
                    <button type="button" onClick={() => setFp({ ...fp, trusted: true })} style={btn(false)}>
                      It is the same: trust it
                    </button>
                  </div>
                )}
              </div>
            ),
            <div style={{ maxWidth: 420, display: 'flex', flexDirection: 'column', gap: 6 }}>
              <label htmlFor="ro-pw" style={{ fontWeight: 600 }}>
                {'Password of ' + (ha.user || 'sysadmin') + ' there'}
              </label>
              <input id="ro-pw" type="password" autoComplete="off" value={a.pw} onChange={(e) => up({ pw: e.target.value })} style={field as any} />
              <span style={{ fontSize: 14, color: C.grey }}>Typed once, never saved: it adds the servers' key, then password sign-in is turned off.</span>
            </div>,
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: '14px 16px', borderRadius: 14, background: C.soft }}>
              <div style={{ fontWeight: 600 }}>Its keys</div>
              <span style={{ fontSize: 15 }}>
                {'The vault opens for '}
                <b>12 hours</b>
                {' at a time, from the primary, by a maintenance admin with a phone code.'}
              </span>
              <label style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 15 }}>
                <input type="checkbox" checked={a.auto} onChange={(e) => up({ auto: e.target.checked })} style={{ width: 20, height: 20, accentColor: C.teal }} />
                Let the primary open its inventory by itself after a restart (off: a maintenance admin opens it)
              </label>
            </div>,
          )}
          {card(
            'What it will do',
            h2('What it will do'),
            <ol style={{ margin: 0, paddingLeft: 22, display: 'flex', flexDirection: 'column', gap: 6, fontSize: 15 }}>
              {steps.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ol>,
          )}
          {card(
            'What the network must let through',
            h2('What the network must let through'),
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 15 }}>
              <thead>
                <tr style={{ textAlign: 'left', color: C.grey }}>
                  {['From', 'To', 'Port', 'Why'].map((t) => (
                    <th key={t} style={{ padding: '8px 10px' }}>
                      {t}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[
                  [a.name || 'the new server', 'the primary', '5432', 'The copy, over TLS'],
                  [a.name || 'the new server', (ha.vip && ha.vip.address) || 'the moving address', '443', 'Asks for its keys, sends its state'],
                  ['People', a.name || 'the new server', '443', 'Reading'],
                  ['The IT Factory servers', a.name || 'the new server', '22', "Managed with the servers' key"],
                ].map((r) => (
                  <tr key={r.join('|')} style={{ borderTop: '1px solid #e3eeec' }}>
                    {r.map((c: any, i) => (
                      <td key={i} style={{ padding: '8px 10px', fontFamily: i === 2 ? MONO : 'inherit' }}>
                        {c}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>,
          )}
          {row(
            <button type="button" onClick={add} disabled={!fp.trusted || !a.pw || !a.name || !a.dns || !can} style={btn(true)}>
              Add it
            </button>,
            <button type="button" onClick={() => setDlg('')} style={btn(false)}>
              Cancel
            </button>,
            err && (
              <span role="alert" style={{ color: C.red, fontWeight: 600 }}>
                {err}
              </span>
            ),
          )}
        </div>
      )}
    </section>
  );
}

// ---------- the read-only server itself: its locked page, and its banner once open

export function LockedPage({
  pub,
  call,
}: {
  pub: Public;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
}) {
  const [v, setV] = React.useState(pub.readonly);
  const [name, setName] = React.useState('');
  const [share, setShare] = React.useState('');
  const [err, setErr] = React.useState('');
  const [lag, setLag] = React.useState<any>(null);
  React.useEffect(() => {
    let gone = false;
    const look = async () => {
      try {
        const d = await call('GET', '/api/readonly/here', undefined, true);
        if (gone) return;
        if (d.open) location.reload();
        setV(d);
        setLag((d as any).copyDown ? 'down' : d.lag);
      } catch (e) {
        /* the next look says it */
      }
    };
    look();
    const t = setInterval(look, 5000);
    return () => {
      gone = true;
      clearInterval(t);
    };
  }, []);
  const teal = '#0f5c56';
  const send = async () => {
    setErr('');
    try {
      const d = await call('POST', '/api/readonly/here/share', { name: name.trim(), share: share.trim() });
      setShare('');
      setName('');
      if (d.open) return location.reload();
      setV(d);
    } catch (e) {
      setErr(errorText(e));
    }
  };
  const kv = (k: string, val: string) => (
    <div key={k} style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '4px 16px', padding: '10px 0', borderTop: '1px solid ' + C.line }}>
      <span style={{ color: C.grey }}>{k}</span>
      <span style={{ fontWeight: 500 }}>{val}</span>
    </div>
  );
  const asked = v!.asked || {};
  const askedText = !asked.at
    ? 'not yet'
    : asked.state === 'refused'
      ? hhmm(asked.at) + ' · refused: it asks again in 10 minutes'
      : asked.error
        ? hhmm(asked.at) + ' · ' + asked.error
        : hhmm(asked.at) + (v!.why === 'start' || v!.why === 'restart' ? ', after a restart' : '') + ' · waiting for a maintenance admin';
  return (
    <div
      style={{
        minHeight: '100vh',
        boxSizing: 'border-box',
        padding: '48px 24px',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: 18,
        background: '#11161c',
        color: C.ink,
        fontFamily: "'Onest', 'Segoe UI', sans-serif",
        fontSize: 16,
        lineHeight: 1.5,
      }}
    >
      <div style={{ width: '100%', maxWidth: 760, display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: '#b6c2cf' }}>
        <span style={{ fontSize: 24, fontWeight: 700, letterSpacing: '-0.03em' }}>{pub.app || 'IT Factory'}</span>
        <span style={{ padding: '2px 12px', borderRadius: 999, background: '#e3f1ef', color: '#07452f', fontSize: 14, fontWeight: 600 }}>{'Read-only · ' + v!.name}</span>
      </div>
      <main
        style={{
          width: '100%',
          maxWidth: 760,
          boxSizing: 'border-box',
          padding: 40,
          borderRadius: 24,
          background: '#fff',
          display: 'flex',
          flexDirection: 'column',
          gap: 22,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <span
            aria-hidden
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: 56,
              height: 56,
              borderRadius: 16,
              background: C.amberBg,
              color: C.amber,
              fontSize: 28,
            }}
          >
            🔒
          </span>
          <div>
            <h1 style={{ margin: 0, fontSize: 30, lineHeight: 1.15, letterSpacing: '-0.02em' }}>{v!.name + ' is locked'}</h1>
            <p style={{ margin: '4px 0 0', color: C.grey }}>Read-only copy of IT Factory. Nothing can be read until a maintenance admin opens it.</p>
          </div>
        </div>
        {v!.fp && (
          <div style={{ padding: '18px 20px', borderRadius: 16, border: '2px solid ' + teal, display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span style={{ fontWeight: 600 }}>Fingerprint of this start</span>
            <span style={{ fontFamily: MONO, fontSize: 28, letterSpacing: '0.06em', color: teal }}>{v!.fp}</span>
            <span style={{ fontSize: 15, color: C.grey }}>The primary shows the same one with the request. Compare them before it is opened.</span>
          </div>
        )}
        <div>
          {kv('Asked the primary', askedText)}
          {kv('Database copy', lag === 'down' ? 'does not answer' : lag == null ? 'streaming' : 'streaming, ' + Math.max(0, Math.round(lag)) + ' s behind')}
          {kv('Keys on this server', 'none on its disk, none in memory')}
        </div>
        <section aria-label="Open with key shares" style={{ display: 'flex', flexDirection: 'column', gap: 14, padding: 20, borderRadius: 16, background: C.soft }}>
          {row(h2('Open with key shares', 19), chip(v!.shares.length + ' of 2 in', v!.shares.length ? 'warn' : 'grey'))}
          <p style={{ margin: 0, fontSize: 15, color: C.grey }}>When the primary is gone. Two holders, each with their own share.</p>
          {v!.shares.map((x) => (
            <div
              key={x.n}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 10,
                padding: '12px 14px',
                borderRadius: 12,
                background: '#fff',
                border: '1px solid ' + C.line,
              }}
            >
              <span aria-hidden style={{ color: C.ok, fontWeight: 700 }}>
                ✓
              </span>
              <span>
                <b>{x.name}</b>
                {' · share ' + x.n + ' accepted at ' + hhmm(x.at)}
              </span>
            </div>
          ))}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 200px', fontWeight: 600 }}>
              Your name
              <input type="text" value={name} onChange={(e) => setName(e.target.value.slice(0, 80))} style={field as any} />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 6, flex: '3 1 420px', fontWeight: 600 }}>
              Your share
              <input
                type="text"
                autoComplete="off"
                spellCheck={false}
                placeholder="ITF2-…, 15 groups of 4"
                value={share}
                onChange={(e) => setShare(e.target.value.slice(0, 200))}
                style={{ ...field, fontFamily: MONO, fontSize: 15 } as any}
              />
            </label>
          </div>
          {row(
            <button type="button" disabled={!name.trim() || !share.trim() || v!.paused > 0} onClick={send} style={{ ...btn(true), background: teal }}>
              Add my share
            </button>,
            <span style={{ fontSize: 14, color: C.grey }}>A wrong share is named at once. Each share typed goes to syslog: who and which one, never the share.</span>,
          )}
          {err && (
            <p role="alert" style={{ margin: 0, color: C.red, fontWeight: 600 }}>
              {err}
            </p>
          )}
        </section>
        <p style={{ margin: 0, fontSize: 14, color: C.grey }}>Every attempt is written in this server's Activity and in syslog.</p>
      </main>
    </div>
  );
}

export function roBanner(ro: null | ReadOnly, go: (p: string) => void, maint: boolean) {
  if (!ro) return null;
  if (ro.here) {
    const x = ro.here,
      v = x.vault;
    const primary = (x.primary || '').replace(/^https?:\/\//, '').replace(/\/$/, '');
    return (
      <div className="maint ro" role="status" style={{ background: '#e3f1ef', color: '#07452f' }}>
        <span>
          <strong>{'Read-only server ' + x.name}</strong>
          {primary ? ' · a copy of ' + primary : ''}
        </span>
        <span>
          {v.open
            ? 'Vault open until ' + hhmm(v.until) + ' · ' + left(v.left) + ' left · you opened ' + ro.mine + ' this hour (' + ro.most + ' at most)'
            : 'Vault closed' + (v.closed ? ': ' + v.closed : '')}
        </span>
        <span style={{ marginLeft: 'auto' }}>Changes are made on the primary</span>
      </div>
    );
  }
  if (!ro.alarms || !ro.alarms.length) return null;
  return ro.alarms.map((a) => (
    <div key={a.server + a.kind} className="maint ro-alarm" role="alert" style={{ background: '#f5b301', color: '#2a1210' }}>
      <span>
        <strong>{a.text}</strong>
      </span>
      {a.button && maint && (
        <button type="button" onClick={() => go('Deployment')}>
          {a.button}
        </button>
      )}
    </div>
  ));
}
