// 2.4b: the keys of IT Factory and its read-only servers, as agreed on 17 December (screens 6 to 11 of the 2.4 sample):
// Maintenance, Keys; the asks and the read-only servers in Deployment and recovery; the locked page of a read-only server;
// its banner, and the alarm banner on the primary's pages.
import React from 'react';

const h = React.createElement;
const C = { ink: '#10201f', grey: '#4f6563', line: '#d5e4e2', soft: '#eef5f4', teal: '#0f5c56', amberBg: '#fff1d6', amber: '#5c3b00', okBg: '#e6f6ee', ok: '#07452f', red: '#9b1219' };
const MONO = "'JetBrains Mono', Consolas, monospace";
const card = (label, ...kids) =>
  h('section', { 'aria-label': label, style: { display: 'flex', flexDirection: 'column', gap: 14, padding: 22, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff' } }, ...kids);
const h2 = (t, size = 20) => h('h2', { style: { margin: 0, fontSize: size } }, t);
const note = (t, warn) => h('p', { style: warn ? { margin: 0, padding: '12px 16px', borderRadius: 12, background: C.amberBg, color: C.amber } : { margin: 0, fontSize: 15, color: C.grey } }, t);
const chip = (t, kind) => {
  const k = { ok: [C.okBg, C.ok], warn: [C.amberBg, C.amber], grey: ['#eef2f1', '#33403f'], teal: ['#e3f1ef', '#0f3d3b'], bad: ['#fde8e6', '#7a0f15'] }[kind || 'ok'];
  return h(
    'span',
    {
      style: { display: 'inline-flex', alignItems: 'center', minHeight: 26, padding: '0 10px', borderRadius: 999, fontSize: 14, fontWeight: 600, background: k[0], color: k[1], whiteSpace: 'nowrap' },
    },
    t,
  );
};
const btn = (main, danger) => ({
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
const field = { minHeight: 46, boxSizing: 'border-box', padding: '0 14px', font: 'inherit', color: C.ink, background: '#fff', border: '1px solid #7c9a97', borderRadius: 12 };
const row = (...kids) => h('div', { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } }, ...kids);
const tick = (t, ok = true) =>
  h(
    'div',
    { style: { display: 'flex', alignItems: 'center', gap: 8, fontSize: 15 } },
    h('span', { 'aria-hidden': true, style: { color: ok ? C.ok : C.amber, fontWeight: 700 } }, ok ? '✓' : '!'),
    h('span', null, t),
  );
const hhmm = (iso) => (iso ? new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '');
const when = (iso) => (iso ? new Date(iso).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '');
const left = (s) => (s >= 3600 ? Math.floor(s / 3600) + ' h ' + Math.floor((s % 3600) / 60) + ' min' : Math.ceil(s / 60) + ' min');
const code6 = (t) => t.replace(/\s/g, '');
function Code({ id, value, onChange }) {
  return h(
    'label',
    { htmlFor: id, style: { display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 } },
    'Your phone code',
    h('input', {
      id,
      type: 'text',
      inputMode: 'numeric',
      autoComplete: 'one-time-code',
      placeholder: '6 digits',
      value,
      onChange: (e) => onChange(e.target.value.slice(0, 7)),
      style: { ...field, width: 180, fontFamily: MONO, fontSize: 18 },
    }),
  );
}

// ---------- Maintenance, Keys

export function KeysView({ call, toast, go }) {
  const [v, setV] = React.useState(null);
  const [code, setCode] = React.useState('');
  const [made, setMade] = React.useState(false);
  const [busy, setBusy] = React.useState('');
  const [err, setErr] = React.useState({});
  const [holders, setHolders] = React.useState(['', '', '']);
  const [shCode, setShCode] = React.useState('');
  const [shown, setShown] = React.useState(null);
  const [asked, setAsked] = React.useState(false);
  const load = React.useCallback(async () => {
    try {
      setV(await call('GET', '/api/keys'));
    } catch (e) {
      setV({ err: e.message });
    }
  }, []);
  React.useEffect(() => {
    load();
  }, []);
  if (!v) return h('p', { role: 'status', style: { margin: 0, color: C.grey } }, 'Reading the keys…');
  if (v.err) return h('p', { role: 'alert', style: { margin: 0 } }, v.err);
  const give = async () => {
    setErr({});
    if (!/^\d{6}$/.test(code6(code))) return setErr({ vault: 'Type the 6 digits your phone shows now.' });
    setBusy('vault');
    try {
      setV(await call('POST', '/api/keys/vault', { code: code6(code), backup: made }));
      toast('The vault has its own key. Make a new break-glass file: it carries both keys.');
    } catch (e) {
      setErr({ vault: e.message });
    }
    setCode('');
    setBusy('');
  };
  const makeShares = async () => {
    setErr({});
    if (holders.some((x) => !x.trim())) return setErr({ shares: 'Name the three holders, one for each share.' });
    if (!/^\d{6}$/.test(code6(shCode))) return setErr({ shares: 'Type the 6 digits your phone shows now.' });
    setBusy('shares');
    try {
      const r = await call('POST', '/api/keys/shares', { code: code6(shCode), holders: holders.map((x) => x.trim()) });
      setShown(r.given);
      setV(r);
      setAsked(false);
    } catch (e) {
      setErr({ shares: e.message });
    }
    setShCode('');
    setBusy('');
  };
  const vault = v.vault,
    sh = v.shares,
    bg = v.breakglass;
  const servers = v.servers.length ? v.servers : [{ name: 'this server', v: v.version, ok: true, vault: vault.here, me: true }];
  const master = card(
    'Master key',
    row(h2('Master key'), chip('key id ' + v.master.id, 'grey')),
    note('Names, Activity, projects, settings, the directory and the phone codes: what sign-in and the inventory need.'),
    tick('On the full servers, root only, in ' + v.master.file),
    tick(v.readonly.length ? 'Never on the disk of ' + v.readonly.map((x) => x.name).join(', ') : 'Never on the disk of a read-only server'),
  );
  const vaultCard = card(
    'Vault key',
    row(h2('Vault key'), vault.id ? chip('key id ' + vault.id, 'grey') : null, vault.on ? chip('In use since ' + when(vault.at)) : chip('Not in use yet', 'warn')),
    note('Account passwords, SSH private keys, My secrets, and the passwords waiting in a rotation or a reset.'),
    vault.on
      ? h('p', { style: { margin: 0 } }, h('b', null, vault.values + ' vault secrets'), ' were sealed again by ' + vault.by + '. Every new one is sealed with the vault key.')
      : h('p', { style: { margin: 0, fontSize: 16 } }, h('b', null, vault.left + ' vault secret' + (vault.left === 1 ? ' is' : 's are')), ' still sealed with the master key.'),
    !vault.on && !vault.here && note('This server has no vault key yet. On it: sudo bash scripts/vault-key.sh (DEPLOYMENT, step 44).', true),
    !vault.on &&
      servers.map((x) => tick(x.name + (x.ok ? ' runs ' + x.v : ' runs ' + (x.v || 'an older version') + ': 2.4b is needed') + (x.vault ? ', with the vault key' : ''), x.ok && (x.vault || x.me))),
    !vault.on && tick(v.backup.ok ? 'A backup was made ' + when(v.backup.at) : 'No backup IT Factory knows of in the last 24 hours', v.backup.ok || made),
    !vault.on &&
      !v.backup.ok &&
      h(
        'label',
        { style: { display: 'flex', alignItems: 'center', gap: 10, fontSize: 15 } },
        h('input', { type: 'checkbox', checked: made, onChange: (e) => setMade(e.target.checked), style: { width: 20, height: 20, margin: 0, accentColor: C.teal } }),
        'I made a backup today: sudo bash scripts/backup.sh',
      ),
    !vault.on &&
      row(
        h(Code, { id: 'kv-code', value: code, onChange: setCode }),
        h(
          'button',
          { type: 'button', onClick: give, disabled: !!busy || !vault.here, style: { ...btn(true), alignSelf: 'flex-end' } },
          busy === 'vault' ? 'Sealing again…' : 'Give the vault its own key',
        ),
      ),
    !vault.on && note('All or nothing: every secret sealed again in one transaction.'),
    err.vault && h('p', { role: 'alert', style: { margin: 0, color: C.red, fontWeight: 600 } }, err.vault),
  );
  const shares = card(
    'Key shares',
    row(h2('Key shares'), chip('2 of 3', 'teal')),
    note('Any two open both keys on a read-only server when the primary is gone. IT Factory keeps only a fingerprint of each share.'),
    sh.made
      ? h(
          'table',
          { style: { width: '100%', borderCollapse: 'collapse', fontSize: 15 } },
          h(
            'thead',
            null,
            h(
              'tr',
              { style: { textAlign: 'left', color: C.grey } },
              ['Share', 'Holder', 'Made', 'State'].map((t) => h('th', { key: t, style: { padding: '8px 10px', fontWeight: 600 } }, t)),
            ),
          ),
          h(
            'tbody',
            null,
            sh.holders.map((x) =>
              h(
                'tr',
                { key: x.n, style: { borderTop: '1px solid #e3eeec' } },
                h('td', { style: { padding: '10px' } }, x.n),
                h('td', { style: { padding: '10px' } }, h('b', null, x.holder)),
                h('td', { style: { padding: '10px' } }, when(x.at)),
                h('td', { style: { padding: '10px' } }, chip('Good')),
              ),
            ),
          ),
        )
      : note('None yet: without them, a read-only server opens from the primary only.', true),
    shown &&
      h(
        'div',
        { role: 'region', 'aria-label': 'The new shares, shown once', style: { display: 'flex', flexDirection: 'column', gap: 10, padding: 16, borderRadius: 14, background: C.amberBg } },
        h('b', null, 'Shown once. Give each holder their own share, then close this.'),
        shown.map((x) =>
          h(
            'div',
            { key: x.n, style: { display: 'flex', flexDirection: 'column', gap: 4 } },
            h('span', null, 'Share ' + x.n + ', for ', h('b', null, x.holder)),
            h('code', { style: { fontFamily: MONO, fontSize: 15, overflowWrap: 'anywhere', padding: '8px 10px', borderRadius: 10, background: '#fff' } }, x.text),
          ),
        ),
        h('div', null, h('button', { type: 'button', onClick: () => setShown(null), style: btn(false) }, 'They are given: close')),
      ),
    !shown && !asked && h('div', null, h('button', { type: 'button', onClick: () => setAsked(true), disabled: !vault.on, style: btn(false) }, sh.made ? 'Make new shares' : 'Make the shares')),
    !vault.on && !sh.made && note('Give the vault its own key first: the shares then open both keys.'),
    asked &&
      h(
        'div',
        { style: { display: 'flex', flexDirection: 'column', gap: 12 } },
        row(
          ...holders.map((x, i) =>
            h(
              'label',
              { key: i, htmlFor: 'ks-h' + i, style: { display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600, flex: '1 1 160px' } },
              'Holder of share ' + (i + 1),
              h('input', { id: 'ks-h' + i, type: 'text', value: x, onChange: (e) => setHolders(holders.map((y, j) => (j === i ? e.target.value.slice(0, 80) : y))), style: field }),
            ),
          ),
        ),
        row(
          h(Code, { id: 'ks-code', value: shCode, onChange: setShCode }),
          h('button', { type: 'button', onClick: makeShares, disabled: !!busy, style: { ...btn(true), alignSelf: 'flex-end' } }, 'Make them'),
          h('button', { type: 'button', onClick: () => setAsked(false), style: { ...btn(false), alignSelf: 'flex-end' } }, 'Cancel'),
        ),
        sh.made && note('New shares make the old ones useless.'),
      ),
    err.shares && h('p', { role: 'alert', style: { margin: 0, color: C.red, fontWeight: 600 } }, err.shares),
    note('Shares stay good after a change of the master or vault key. Make new ones when a holder leaves.'),
  );
  const ro = card(
    'Read-only servers',
    h2('Read-only servers'),
    v.readonly.length
      ? h(
          'ul',
          { style: { margin: 0, paddingLeft: 20 } },
          v.readonly.map((x) => h('li', { key: x.name }, h('b', null, x.name), ' · ' + x.address + (x.site ? ' · ' + x.site : ''))),
        )
      : note('None yet. Add a read-only server once the vault has its own key: it never gets a key file, only keys sealed for its memory.'),
    h('div', null, h('button', { type: 'button', onClick: () => go('Deployment'), style: btn(false) }, v.readonly.length ? 'Deployment and recovery' : 'Add a read-only server')),
  );
  const late = bg && vault.on && !bg.vault;
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 20, color: C.ink } },
    late && note('The break-glass file of ' + when(bg.at) + ' has the master key only. Make a new one: it then carries both keys.', true),
    !bg && vault.on && note('There is no break-glass file yet: make one, it carries both keys.', true),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 20 } },
      h('div', { style: { flex: '1 1 420px', display: 'flex', flexDirection: 'column', gap: 20 } }, master, vaultCard),
      h('div', { style: { flex: '1 1 420px', display: 'flex', flexDirection: 'column', gap: 20 } }, shares, ro),
    ),
  );
}

// ---------- Deployment and recovery: the asks of the read-only servers (on top), and the read-only servers (below the servers)

export function ReadonlyAsks({ ro, call, toast, reload }) {
  const [f, setF] = React.useState({});
  const [err, setErr] = React.useState({});
  if (!ro || !ro.asks.length) return null;
  const set = (id, o) => setF({ ...f, [id]: { what: ro.vault ? 'both' : 'inventory', hours: 12, code: '', ...(f[id] || {}), ...o } });
  const one = (a) => {
    const x = { what: ro.vault ? 'both' : 'inventory', hours: 12, code: '', ...(f[a.id] || {}) };
    const go = async (path, body) => {
      setErr({ ...err, [a.id]: '' });
      try {
        await call('POST', path, body);
        toast(body ? a.server + ' gets its keys through its copy of the database, within a minute.' : 'Refused. ' + a.server + ' asks again later.');
        reload();
      } catch (e) {
        setErr({ ...err, [a.id]: e.message });
        set(a.id, { code: '' });
      }
    };
    const until = new Date(Date.now() + x.hours * 3600 * 1000);
    const radio = (what, title, sub) =>
      h(
        'label',
        {
          key: what,
          style: {
            display: 'flex',
            alignItems: 'flex-start',
            gap: 10,
            padding: '12px 14px',
            borderRadius: 12,
            border: (x.what === what ? 2 : 1) + 'px solid ' + (x.what === what ? C.teal : C.line),
            flex: '1 1 260px',
          },
        },
        h('input', {
          type: 'radio',
          name: 'what-' + a.id,
          checked: x.what === what,
          disabled: what === 'both' && !ro.vault,
          onChange: () => set(a.id, { what }),
          style: { width: 20, height: 20, marginTop: 2, accentColor: C.teal },
        }),
        h('span', null, h('b', null, title), h('br'), h('span', { style: { fontSize: 14, color: C.grey } }, sub)),
      );
    return h(
      'section',
      {
        key: a.id,
        'aria-label': a.server + ' asks for its keys',
        style: { display: 'flex', flexDirection: 'column', gap: 16, padding: 24, borderRadius: 18, border: '2px solid ' + C.teal, background: '#f1f7f6' },
      },
      row(h2(a.server + ' asks for its keys', 23), chip(hhmm(a.at) + (a.why === 'restart' || a.why === 'start' ? ', after a restart' : a.why === 'vault' ? ', for its vault' : ''), 'warn')),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16 } },
        h(
          'div',
          { style: { flex: '1 1 320px', padding: 16, borderRadius: 14, background: '#fff', border: '1px solid ' + C.line } },
          h('div', { style: { fontWeight: 600 } }, 'Fingerprint'),
          h('div', { style: { fontFamily: MONO, fontSize: 26, letterSpacing: '0.06em', color: C.teal } }, a.fp),
          h('div', { style: { fontSize: 14, color: C.grey } }, 'Compare it with ' + a.server + "'s locked page, or its console."),
        ),
        h(
          'div',
          { style: { flex: '1 1 320px', padding: 16, borderRadius: 14, background: '#fff', border: '1px solid ' + C.line, fontSize: 15, display: 'flex', flexDirection: 'column', gap: 4 } },
          tick(
            a.from === a.address ? 'From ' + a.address + ', its registered address' : 'From ' + (a.from || 'an unknown address') + ', not ' + a.address + ' (a NAT on the way?)',
            a.from === a.address,
          ),
          tick('Signed with its own key, made when it was added'),
          tick('Runs ' + (a.version || 'an unknown version')),
        ),
      ),
      h('div', { style: { fontWeight: 600 } }, 'What to open'),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 12 } },
        radio('inventory', 'The inventory', 'Sign-in, components, network, the map. No password.'),
        radio('both', 'The inventory and the vault', ro.vault ? 'Passwords too, with the usual rights and approvals.' : 'Give the vault its own key first (Keys).'),
      ),
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 18 } },
        x.what === 'both' &&
          h(
            'label',
            { style: { display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 } },
            'The vault stays open',
            h(
              'select',
              { value: x.hours, onChange: (e) => set(a.id, { hours: +e.target.value }), style: { ...field, padding: '0 12px' } },
              h('option', { value: 12 }, '12 hours, until ' + hhmm(until.toISOString())),
              h('option', { value: 4 }, '4 hours'),
            ),
          ),
        h(Code, { id: 'ro-code-' + a.id, value: x.code, onChange: (c) => set(a.id, { code: c }) }),
        h(
          'button',
          {
            type: 'button',
            style: btn(true),
            onClick: () =>
              /^\d{6}$/.test(code6(x.code))
                ? go('/api/readonly/asks/' + a.id + '/open', { what: x.what, hours: x.hours, code: code6(x.code) })
                : setErr({ ...err, [a.id]: 'Type the 6 digits your phone shows now.' }),
          },
          'Open it',
        ),
        h('button', { type: 'button', style: btn(false), onClick: () => go('/api/readonly/asks/' + a.id + '/refuse') }, 'Refuse'),
      ),
      err[a.id] && h('p', { role: 'alert', style: { margin: 0, color: C.red, fontWeight: 600 } }, err[a.id]),
      note('The keys go sealed to a key that exists only in ' + a.server + "'s memory: a copy of the answer opens nothing. Written in Activity and in syslog."),
    );
  };
  return h('div', { style: { display: 'flex', flexDirection: 'column', gap: 16 } }, ro.asks.map(one));
}

const RO_STATE = (x) => {
  const st = x.status || {};
  if (!st.at) return ['Not heard from yet', 'grey'];
  if (x.alarm && x.alarm.kind === 'silent') return ['Silent since ' + hhmm(st.at), 'bad'];
  if (!st.open) return ['Locked since ' + hhmm(st.lockedSince || st.at), 'warn'];
  if (st.vault) return ['Vault open, ' + left(x.left) + ' left', x.left <= 1800 ? 'warn' : 'ok'];
  return ['Inventory open, vault closed', 'teal'];
};

export function ReadonlyServers({ ro, ha, call, toast, reload, readKey, job }) {
  const blank = { ip: '', name: 'mirror-1', site: '', dns: '', pw: '', auto: false };
  const [dlg, setDlg] = React.useState('');
  const [a, setA] = React.useState(blank);
  const [fp, setFp] = React.useState({ fp: '', trusted: false, note: '' });
  const [rm, setRm] = React.useState({ name: '', typed: '' });
  const [err, setErr] = React.useState('');
  if (!ro) return null;
  const up = (o) => {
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
      setErr(e.message);
    }
  };
  const remove = async () => {
    try {
      await call('POST', '/api/ha/readonly/' + rm.name + '/remove', { confirm: rm.typed });
      setRm({ name: '', typed: '' });
      toast('Asked: follow it at the top of the page.');
      reload();
    } catch (e) {
      toast(e.message);
    }
  };
  const inp = (id, label, value, on, hint, more) =>
    h(
      'div',
      { style: { flex: '1 1 260px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 6 } },
      h('label', { htmlFor: id, style: { fontWeight: 600 } }, label),
      h('input', { id, type: 'text', autoComplete: 'off', value, onChange: (e) => on(e.target.value), style: { ...field, width: '100%', ...(more || {}) } }),
      hint && h('span', { style: { fontSize: 14, color: C.grey } }, hint),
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
  return h(
    'section',
    { 'aria-label': 'Read-only servers', style: { display: 'flex', flexDirection: 'column', gap: 14 } },
    row(
      h('h2', { style: { margin: '6px 0 0', fontSize: 22, flex: '1 1 auto' } }, 'Read-only servers'),
      h('button', { type: 'button', disabled: !can || !!dlg, onClick: () => setDlg('add'), style: btn(false) }, 'Add a read-only server'),
    ),
    why && note(why),
    ro.servers.length
      ? h(
          'table',
          { style: { width: '100%', borderCollapse: 'collapse', background: '#fff', border: '1px solid ' + C.line, borderRadius: 16, overflow: 'hidden' } },
          h(
            'thead',
            null,
            h(
              'tr',
              { style: { textAlign: 'left', color: C.grey, background: C.soft } },
              ['Server', 'Address', 'Site', 'State', ''].map((t, i) => h('th', { key: i, style: { padding: '12px 14px', fontWeight: 600 } }, t)),
            ),
          ),
          h(
            'tbody',
            null,
            ro.servers.map((x) => {
              const st = RO_STATE(x);
              return h(
                'tr',
                { key: x.name, style: { borderTop: '1px solid #e3eeec' } },
                h('td', { style: { padding: '12px 14px' } }, h('b', null, x.name), h('div', { style: { fontSize: 14, color: C.grey } }, x.dns)),
                h('td', { style: { padding: '12px 14px', fontFamily: MONO } }, x.ip),
                h('td', { style: { padding: '12px 14px' } }, x.site),
                h('td', { style: { padding: '12px 14px' } }, chip(st[0], st[1])),
                h(
                  'td',
                  { style: { padding: '12px 14px', textAlign: 'right' } },
                  h('button', { type: 'button', disabled: !!ha.running, 'aria-label': 'Remove ' + x.name, onClick: () => setRm({ name: x.name, typed: '' }), style: btn(false) }, 'Remove'),
                ),
              );
            }),
          ),
        )
      : note('None yet. A read-only server is a full IT Factory on its own VM, any subnet, with a live copy of the database and every change refused.'),
    rm.name &&
      card(
        'Remove ' + rm.name,
        h2('Remove ' + rm.name),
        h('p', { style: { margin: 0 } }, 'Its replication slot and its account on the primary go; its VM is not deleted and keeps no key. People who used it come back here.'),
        h(
          'div',
          { style: { maxWidth: 360 } },
          inp('ro-rm', 'Type ' + rm.name + ' to confirm', rm.typed, (t) => setRm({ ...rm, typed: t.trim() })),
        ),
        row(
          h('button', { type: 'button', onClick: remove, disabled: rm.typed !== rm.name, style: btn(false, true) }, 'Remove it'),
          h('button', { type: 'button', onClick: () => setRm({ name: '', typed: '' }), style: btn(false) }, 'Cancel'),
        ),
      ),
    dlg === 'add' &&
      h(
        'div',
        { style: { display: 'flex', flexDirection: 'column', gap: 16 } },
        card(
          'Add a read-only server',
          row(h2('Add a read-only server', 22), h('span', { style: { flex: 1 } }), h('button', { type: 'button', onClick: () => setDlg(''), 'aria-label': 'Close', style: btn(false) }, '×')),
          h(
            'p',
            { style: { margin: 0 } },
            'A full IT Factory on its own VM with a live copy of the database, every change refused. It never holds the moving address and never becomes the primary. The new server: Rocky Linux 10, 4 vCPU, 16 GB, a second disk for /data, any subnet, with the account ',
            h('b', null, ha.user || 'sysadmin'),
            ' (sudo, password sign-in on).',
          ),
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
            inp('ro-name', 'Name', a.name, (t) => up({ name: t.trim().toLowerCase().slice(0, 32) }), 'Small letters, digits and dashes.'),
            inp('ro-ip', 'Address', a.ip, (t) => (up({ ip: t.trim().slice(0, 15) }), setFp({ fp: '', trusted: false, note: '' })), 'Any subnet, even on another site', { fontFamily: MONO }),
          ),
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
            inp('ro-dns', 'Its own name for people', a.dns, (t) => up({ dns: t.trim().toLowerCase().slice(0, 253) }), 'Never the moving address', { fontFamily: MONO }),
            inp('ro-site', 'Site', a.site, (t) => up({ site: t.slice(0, 60) }), 'Such as Lyon DC2.'),
          ),
          row(
            h('button', { type: 'button', onClick: read, disabled: !a.ip || job, style: btn(false) }, 'Connect and read its host key'),
            h('span', { role: 'status', style: { fontSize: 14, color: C.grey } }, fp.note),
          ),
          fp.fp &&
            h(
              'div',
              { style: { display: 'flex', flexDirection: 'column', gap: 10, padding: '14px 16px', borderRadius: 12, background: fp.trusted ? C.okBg : C.amberBg } },
              h('span', null, 'Host key of ', h('b', { style: { fontFamily: MONO } }, a.ip), ': ', h('b', { style: { fontFamily: MONO, overflowWrap: 'anywhere' } }, fp.fp)),
              h('span', { style: { fontSize: 14 } }, 'Compare it on the console of the VM in Prism: ', h('span', { style: { fontFamily: MONO } }, 'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub')),
              fp.trusted
                ? h('span', { style: { fontWeight: 600, color: C.ok } }, 'Trusted.')
                : h('div', null, h('button', { type: 'button', onClick: () => setFp({ ...fp, trusted: true }), style: btn(false) }, 'It is the same: trust it')),
            ),
          h(
            'div',
            { style: { maxWidth: 420, display: 'flex', flexDirection: 'column', gap: 6 } },
            h('label', { htmlFor: 'ro-pw', style: { fontWeight: 600 } }, 'Password of ' + (ha.user || 'sysadmin') + ' there'),
            h('input', { id: 'ro-pw', type: 'password', autoComplete: 'off', value: a.pw, onChange: (e) => up({ pw: e.target.value }), style: field }),
            h('span', { style: { fontSize: 14, color: C.grey } }, "Typed once, never saved: it adds the servers' key, then password sign-in is turned off."),
          ),
          h(
            'div',
            { style: { display: 'flex', flexDirection: 'column', gap: 10, padding: '14px 16px', borderRadius: 14, background: C.soft } },
            h('div', { style: { fontWeight: 600 } }, 'Its keys'),
            h('span', { style: { fontSize: 15 } }, 'The vault opens for ', h('b', null, '12 hours'), ' at a time, from the primary, by a maintenance admin with a phone code.'),
            h(
              'label',
              { style: { display: 'flex', alignItems: 'center', gap: 10, fontSize: 15 } },
              h('input', { type: 'checkbox', checked: a.auto, onChange: (e) => up({ auto: e.target.checked }), style: { width: 20, height: 20, accentColor: C.teal } }),
              'Let the primary open its inventory by itself after a restart (off: a maintenance admin opens it)',
            ),
          ),
        ),
        card(
          'What it will do',
          h2('What it will do'),
          h(
            'ol',
            { style: { margin: 0, paddingLeft: 22, display: 'flex', flexDirection: 'column', gap: 6, fontSize: 15 } },
            steps.map((t) => h('li', { key: t }, t)),
          ),
        ),
        card(
          'What the network must let through',
          h2('What the network must let through'),
          h(
            'table',
            { style: { width: '100%', borderCollapse: 'collapse', fontSize: 15 } },
            h(
              'thead',
              null,
              h(
                'tr',
                { style: { textAlign: 'left', color: C.grey } },
                ['From', 'To', 'Port', 'Why'].map((t) => h('th', { key: t, style: { padding: '8px 10px' } }, t)),
              ),
            ),
            h(
              'tbody',
              null,
              [
                [a.name || 'the new server', 'the primary', '5432', 'The copy, over TLS'],
                [a.name || 'the new server', (ha.vip && ha.vip.address) || 'the moving address', '443', 'Asks for its keys, sends its state'],
                ['People', a.name || 'the new server', '443', 'Reading'],
                ['The IT Factory servers', a.name || 'the new server', '22', "Managed with the servers' key"],
              ].map((r) =>
                h(
                  'tr',
                  { key: r.join('|'), style: { borderTop: '1px solid #e3eeec' } },
                  r.map((c, i) => h('td', { key: i, style: { padding: '8px 10px', fontFamily: i === 2 ? MONO : 'inherit' } }, c)),
                ),
              ),
            ),
          ),
        ),
        row(
          h('button', { type: 'button', onClick: add, disabled: !fp.trusted || !a.pw || !a.name || !a.dns || !can, style: btn(true) }, 'Add it'),
          h('button', { type: 'button', onClick: () => setDlg(''), style: btn(false) }, 'Cancel'),
          err && h('span', { role: 'alert', style: { color: C.red, fontWeight: 600 } }, err),
        ),
      ),
  );
}

// ---------- the read-only server itself: its locked page, and its banner once open

export function LockedPage({ pub, call }) {
  const [v, setV] = React.useState(pub.readonly);
  const [name, setName] = React.useState('');
  const [share, setShare] = React.useState('');
  const [err, setErr] = React.useState('');
  const [lag, setLag] = React.useState(null);
  React.useEffect(() => {
    let gone = false;
    const look = async () => {
      try {
        const d = await call('GET', '/api/readonly/here', undefined, true);
        if (gone) return;
        if (d.open) location.reload();
        setV(d);
        setLag(d.copyDown ? 'down' : d.lag);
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
      setErr(e.message);
    }
  };
  const kv = (k, val) =>
    h(
      'div',
      { key: k, style: { display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '4px 16px', padding: '10px 0', borderTop: '1px solid ' + C.line } },
      h('span', { style: { color: C.grey } }, k),
      h('span', { style: { fontWeight: 500 } }, val),
    );
  const asked = v.asked || {};
  const askedText = !asked.at
    ? 'not yet'
    : asked.state === 'refused'
      ? hhmm(asked.at) + ' · refused: it asks again in 10 minutes'
      : asked.error
        ? hhmm(asked.at) + ' · ' + asked.error
        : hhmm(asked.at) + (v.why === 'start' || v.why === 'restart' ? ', after a restart' : '') + ' · waiting for a maintenance admin';
  return h(
    'div',
    {
      style: {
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
      },
    },
    h(
      'div',
      { style: { width: '100%', maxWidth: 760, display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: '#b6c2cf' } },
      h('span', { style: { fontSize: 24, fontWeight: 700, letterSpacing: '-0.03em' } }, pub.app || 'IT Factory'),
      h('span', { style: { padding: '2px 12px', borderRadius: 999, background: '#e3f1ef', color: '#07452f', fontSize: 14, fontWeight: 600 } }, 'Read-only · ' + v.name),
    ),
    h(
      'main',
      { style: { width: '100%', maxWidth: 760, boxSizing: 'border-box', padding: 40, borderRadius: 24, background: '#fff', display: 'flex', flexDirection: 'column', gap: 22 } },
      h(
        'div',
        { style: { display: 'flex', alignItems: 'center', gap: 14 } },
        h(
          'span',
          {
            'aria-hidden': true,
            style: { display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: 56, height: 56, borderRadius: 16, background: C.amberBg, color: C.amber, fontSize: 28 },
          },
          '🔒',
        ),
        h(
          'div',
          null,
          h('h1', { style: { margin: 0, fontSize: 30, lineHeight: 1.15, letterSpacing: '-0.02em' } }, v.name + ' is locked'),
          h('p', { style: { margin: '4px 0 0', color: C.grey } }, 'Read-only copy of IT Factory. Nothing can be read until a maintenance admin opens it.'),
        ),
      ),
      v.fp &&
        h(
          'div',
          { style: { padding: '18px 20px', borderRadius: 16, border: '2px solid ' + teal, display: 'flex', flexDirection: 'column', gap: 6 } },
          h('span', { style: { fontWeight: 600 } }, 'Fingerprint of this start'),
          h('span', { style: { fontFamily: MONO, fontSize: 28, letterSpacing: '0.06em', color: teal } }, v.fp),
          h('span', { style: { fontSize: 15, color: C.grey } }, 'The primary shows the same one with the request. Compare them before it is opened.'),
        ),
      h(
        'div',
        null,
        kv('Asked the primary', askedText),
        kv('Database copy', lag === 'down' ? 'does not answer' : lag == null ? 'streaming' : 'streaming, ' + Math.max(0, Math.round(lag)) + ' s behind'),
        kv('Keys on this server', 'none on its disk, none in memory'),
      ),
      h(
        'section',
        { 'aria-label': 'Open with key shares', style: { display: 'flex', flexDirection: 'column', gap: 14, padding: 20, borderRadius: 16, background: C.soft } },
        row(h2('Open with key shares', 19), chip(v.shares.length + ' of 2 in', v.shares.length ? 'warn' : 'grey')),
        h('p', { style: { margin: 0, fontSize: 15, color: C.grey } }, 'When the primary is gone. Two holders, each with their own share.'),
        v.shares.map((x) =>
          h(
            'div',
            { key: x.n, style: { display: 'flex', alignItems: 'center', gap: 10, padding: '12px 14px', borderRadius: 12, background: '#fff', border: '1px solid ' + C.line } },
            h('span', { 'aria-hidden': true, style: { color: C.ok, fontWeight: 700 } }, '✓'),
            h('span', null, h('b', null, x.name), ' · share ' + x.n + ' accepted at ' + hhmm(x.at)),
          ),
        ),
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 12 } },
          h(
            'label',
            { style: { display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 200px', fontWeight: 600 } },
            'Your name',
            h('input', { type: 'text', value: name, onChange: (e) => setName(e.target.value.slice(0, 80)), style: field }),
          ),
          h(
            'label',
            { style: { display: 'flex', flexDirection: 'column', gap: 6, flex: '3 1 420px', fontWeight: 600 } },
            'Your share',
            h('input', {
              type: 'text',
              autoComplete: 'off',
              spellCheck: false,
              placeholder: 'ITF2-…, 15 groups of 4',
              value: share,
              onChange: (e) => setShare(e.target.value.slice(0, 200)),
              style: { ...field, fontFamily: MONO, fontSize: 15 },
            }),
          ),
        ),
        row(
          h('button', { type: 'button', disabled: !name.trim() || !share.trim() || v.paused > 0, onClick: send, style: { ...btn(true), background: teal } }, 'Add my share'),
          h('span', { style: { fontSize: 14, color: C.grey } }, 'A wrong share is named at once. Each share typed goes to syslog: who and which one, never the share.'),
        ),
        err && h('p', { role: 'alert', style: { margin: 0, color: C.red, fontWeight: 600 } }, err),
      ),
      h('p', { style: { margin: 0, fontSize: 14, color: C.grey } }, "Every attempt is written in this server's Activity and in syslog."),
    ),
  );
}

export function roBanner(ro, go, maint) {
  if (!ro) return null;
  if (ro.here) {
    const x = ro.here,
      v = x.vault;
    const primary = (x.primary || '').replace(/^https?:\/\//, '').replace(/\/$/, '');
    return h(
      'div',
      { className: 'maint ro', role: 'status', style: { background: '#e3f1ef', color: '#07452f' } },
      h('span', null, h('strong', null, 'Read-only server ' + x.name), primary ? ' · a copy of ' + primary : ''),
      h(
        'span',
        null,
        v.open
          ? 'Vault open until ' + hhmm(v.until) + ' · ' + left(v.left) + ' left · you opened ' + ro.mine + ' this hour (' + ro.most + ' at most)'
          : 'Vault closed' + (v.closed ? ': ' + v.closed : ''),
      ),
      h('span', { style: { marginLeft: 'auto' } }, 'Changes are made on the primary'),
    );
  }
  if (!ro.alarms || !ro.alarms.length) return null;
  return ro.alarms.map((a) =>
    h(
      'div',
      { key: a.server + a.kind, className: 'maint ro-alarm', role: 'alert', style: { background: '#f5b301', color: '#2a1210' } },
      h('span', null, h('strong', null, a.text)),
      a.button && maint && h('button', { type: 'button', onClick: () => go('Deployment') }, a.button),
    ),
  );
}
