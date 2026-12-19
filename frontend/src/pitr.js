// 2.5f: Maintenance, Restore to any minute, as the sample of 2.3 (demo-2.3): how far back, the backups in the bucket of Nutanix Objects, and
// a second of the last 30 days restored beside the database in use: compared, then kept as a file, switched to, or dropped.
// The server does it (scripts/pitr.sh, by the updater); this page asks and follows: itfactory/routes/pitr.py.
import React from 'react';

const h = React.createElement;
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
  redBg: '#fde8e6',
  redInk: '#7a0f15',
};
const MONO = "'JetBrains Mono', Consolas, monospace";
const pad = (n) => String(n).padStart(2, '0');
const p = (text, style) => h('p', { style: { margin: 0, ...style } }, text);
const h2 = (t) => h('h2', { style: { margin: 0, fontSize: 20 } }, t);
const card = (label, ...kids) =>
  h(
    'section',
    { 'aria-label': label, style: { display: 'flex', flexDirection: 'column', gap: 16, padding: 22, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff', minWidth: 0 } },
    ...kids,
  );
const row = (...kids) => h('div', { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } }, ...kids);
const chip = (t, kind) => {
  const k = { ok: [C.okBg, C.ok], warn: [C.amberBg, C.amber], bad: [C.redBg, C.redInk], grey: ['#eef2f1', '#33403f'] }[kind];
  return h('span', { style: { display: 'inline-flex', alignItems: 'center', minHeight: 26, padding: '0 10px', borderRadius: 999, fontSize: 14, fontWeight: 600, background: k[0], color: k[1] } }, t);
};
const btn = (main, danger, off) => ({
  minHeight: 46,
  padding: '0 20px',
  borderRadius: 12,
  border: main || danger ? 0 : '1px solid #cfe0de',
  background: danger ? C.red : main ? C.teal : '#fff',
  color: main || danger ? '#fff' : C.ink,
  font: 'inherit',
  fontWeight: 600,
  cursor: off ? 'default' : 'pointer',
  opacity: off ? 0.55 : 1,
});
const button = (text, onClick, { main, danger, off } = {}) => h('button', { type: 'button', onClick, disabled: !!off, style: btn(main, danger, off) }, text);
const FIELD = { minHeight: 46, boxSizing: 'border-box', padding: '0 14px', font: 'inherit', color: C.ink, background: '#fff', border: '1px solid #7c9a97', borderRadius: 12, width: '100%' };
const field = (label, props, hint) =>
  h(
    'label',
    { style: { display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600, flex: '1 1 220px', minWidth: 0 } },
    label,
    h('input', { ...props, style: { ...FIELD, ...(props.style || {}) } }),
    hint ? h('span', { style: { fontSize: 14, fontWeight: 400, color: C.grey } }, hint) : null,
  );
const alert = (text) => h('p', { role: 'alert', style: { margin: 0, padding: '12px 16px', borderRadius: 12, background: C.redBg, color: C.redInk } }, text);

// ---------- words

export const size = (n) => {
  const units = ['bytes', 'KB', 'MB', 'GB', 'TB'];
  let i = 0;
  while (n >= 1000 && i < 4) {
    n /= 1000;
    i++;
  }
  return (i && n < 10 ? n.toFixed(1) : Math.round(n)) + ' ' + units[i];
};
export const when = (iso, seconds) =>
  iso ? new Date(iso).toLocaleString([], { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', ...(seconds ? { second: '2-digit' } : {}) }) : '';
// 12 s ago, 3 min ago, 2 h ago, 4 days ago
export const ago = (iso, now = Date.now()) => {
  const s = Math.max(0, Math.round((now - new Date(iso)) / 1000));
  if (s < 90) return s + ' s ago';
  if (s < 5400) return Math.round(s / 60) + ' min ago';
  return s < 172800 ? Math.round(s / 3600) + ' h ago' : Math.round(s / 86400) + ' days ago';
};
// The day and the time typed here, in the zone of this browser, as the server takes them: 2026-12-16T09:41:00Z
export const utc = (day, time) => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !/^\d{2}:\d{2}(:\d{2})?$/.test(time)) return '';
  const t = new Date(day + 'T' + (time.length === 5 ? time + ':00' : time));
  return isNaN(t) ? '' : t.toISOString().slice(0, 19) + 'Z';
};
const dayOf = (t) => t.getFullYear() + '-' + pad(t.getMonth() + 1) + '-' + pad(t.getDate());
const timeOf = (t) => pad(t.getHours()) + ':' + pad(t.getMinutes()) + ':' + pad(t.getSeconds());
const plural = (n, one) => n + ' ' + one + (n === 1 ? '' : 's');

// ---------- what the server is doing

function Steps({ job }) {
  return h(
    'ol',
    { 'aria-label': 'Steps', style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 } },
    (job.steps || []).map((s, i) =>
      h(
        'li',
        { key: i, style: { display: 'flex', alignItems: 'center', gap: 10 } },
        h(
          'span',
          {
            'aria-hidden': true,
            style: {
              width: 26,
              height: 26,
              borderRadius: 999,
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              flex: 'none',
              fontSize: 14,
              fontWeight: 700,
              background: s.state === 'done' ? '#1f7a4d' : s.state === 'failed' ? C.red : s.state === 'run' ? C.teal : '#e3eeec',
              color: s.state ? '#fff' : C.ink,
            },
          },
          s.state === 'done' ? '✓' : s.state === 'failed' ? '✗' : i + 1,
        ),
        h(
          'span',
          { style: { fontWeight: s.state === 'run' ? 600 : 400 } },
          s.label,
          h('span', { className: 'sr' }, s.state === 'done' ? ', done' : s.state === 'run' ? ', running' : s.state === 'failed' ? ', failed' : ''),
        ),
      ),
    ),
  );
}

// ---------- the page

const FEW = 8; // backups shown before Every backup
const EMPTY = { export: false, endpoint: '', bucket: 'it-factory-pitr', region: 'us-east-1', access: '', secret: '' };

export function PitrView({ call, toast, take }) {
  const [v, setV] = React.useState(null);
  const [job, setJob] = React.useState(null); // the steps of what runs now
  const [f, setF] = React.useState(null);
  const [at, setAt] = React.useState(null);
  const [typed, setTyped] = React.useState({});
  const [err, setErr] = React.useState({});
  const [busy, setBusy] = React.useState('');
  const [every, setEvery] = React.useState(false);
  const [, tick] = React.useState(0);
  const load = React.useCallback(async () => {
    try {
      const d = await call('GET', '/api/pitr', undefined, true);
      setV(d);
      setF((x) => x || { ...EMPTY, ...Object.fromEntries(Object.entries(d.cfg).filter(([k, y]) => k in EMPTY && y)), export: d.cfg.bucket ? d.cfg.export : d.export.hasSecret });
      setAt((x) => x || { day: dayOf(new Date()), time: timeOf(new Date(Date.now() - 600000)) });
      return d;
    } catch (e) {
      setV((x) => x || { err: e.message }); // PostgreSQL restarts, or everyone changes database: the next look answers
      return null;
    }
  }, [call]);
  const running = v && !v.err && v.running;
  React.useEffect(() => {
    load();
  }, [load]);
  // what runs: its steps every two seconds; nothing runs: the age of the last change, every ten
  React.useEffect(() => {
    if (!running) {
      const t = setInterval(() => (v && v.on ? load() : tick((n) => n + 1)), 10000);
      return () => clearInterval(t);
    }
    let gone = false;
    const look = async () => {
      try {
        const st = await call('GET', '/api/ha/jobs/' + running.id, undefined, true);
        if (gone) return;
        setJob(st);
        if (st.state === 'done' || st.state === 'failed') load();
      } catch {
        if (!gone) load();
      }
    };
    look();
    const t = setInterval(look, 2000);
    return () => {
      gone = true;
      clearInterval(t);
    };
  }, [running && running.id, v && v.on]);

  if (!v || !f || !at) return v && v.err ? alert(v.err) : h('p', { role: 'status', style: { margin: 0, color: C.grey } }, 'Reading the backups…');
  const ask = async (key, path, body, said) => {
    setErr({});
    setBusy(key);
    try {
      const d = await call('POST', '/api/pitr/' + path, body || {});
      setJob(null);
      setV(d);
      setTyped({});
      if (said) toast(said);
    } catch (e) {
      setErr({ [key]: e.message });
    }
    setBusy('');
  };
  const off = !!running || !!busy || !v.ready;
  const st = v.state || {};
  const copy = st.copy;
  const last = v.last;
  const failed = !running && last && last.state === 'failed' ? last : null;
  const steps = running
    ? card(
        running.title,
        row(h2(running.title), chip('Running', 'grey')),
        job && job.id === running.id ? h(Steps, { job }) : p('It starts in a few seconds.', { color: C.grey }),
        running.op === 'pitr-switch' ? p('IT Factory stops for about a minute, then everyone signs in again, you too.', { color: C.grey }) : null,
      )
    : failed
      ? card(failed.title, row(h2(failed.title), chip('Failed', 'bad')), p(failed.error || 'It stopped. Look at Maintenance, Logs.'), p(failed.ended ? when(failed.ended) : '', { color: C.grey }))
      : null;
  const stack = (...kids) => h('div', { style: { display: 'flex', flexDirection: 'column', gap: 18, maxWidth: 1080 } }, ...kids);
  const note = (t) => h('p', { style: { margin: 0, padding: '14px 18px', borderRadius: 14, background: C.amberBg, color: C.amber } }, t);

  if (v.mode === 'external') return stack(note(v.why));
  if (!v.on) {
    const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });
    const turnOn = (e) => {
      e.preventDefault();
      ask('on', 'on', f);
    };
    return stack(
      v.why ? note(v.why) : null,
      steps,
      card(
        'Turn it on',
        h2('Turn it on'),
        p('Every change goes to a bucket of Nutanix Objects within a minute, encrypted. You can then look at any second of the last 30 days, and go back to it.'),
        h(
          'ul',
          { style: { margin: 0, paddingLeft: 22, display: 'flex', flexDirection: 'column', gap: 6 } },
          h('li', null, 'PostgreSQL restarts once: IT Factory does not answer for about 20 seconds.'),
          h('li', null, 'Make an empty bucket for it first, such as it-factory-pitr, and give its keys the right to read and write there.'),
          h('li', null, 'Make a new break-glass file after: it carries the key of the encryption. Without it, nobody opens the bucket.'),
        ),
        h(
          'form',
          { onSubmit: turnOn, style: { display: 'flex', flexDirection: 'column', gap: 16 } },
          v.export.hasSecret
            ? h(
                'label',
                { style: { display: 'flex', alignItems: 'center', gap: 10, minHeight: 30 } },
                h('input', { type: 'checkbox', checked: f.export, onChange: set('export'), style: { width: 20, height: 20, accentColor: C.teal } }),
                'The address and the keys of the export to S3 (' + v.export.endpoint.replace('https://', '') + ')',
              )
            : null,
          f.export && v.export.hasSecret
            ? h(
                'div',
                { style: { display: 'flex', flexWrap: 'wrap', gap: 16 } },
                field('Bucket', { value: f.bucket, onChange: set('bucket'), autoComplete: 'off' }, 'Another bucket than the one of the exports'),
              )
            : h(
                'div',
                { style: { display: 'flex', flexWrap: 'wrap', gap: 16 } },
                field('Address of Objects', { value: f.endpoint, onChange: set('endpoint'), placeholder: 'https://objects.emeagso2026.local', autoComplete: 'off' }),
                field('Bucket', { value: f.bucket, onChange: set('bucket'), autoComplete: 'off' }),
                field('Region', { value: f.region, onChange: set('region'), autoComplete: 'off' }, 'Nutanix Objects takes us-east-1'),
                field('Access key', { value: f.access, onChange: set('access'), autoComplete: 'off' }),
                field('Secret key', { type: 'password', value: f.secret, onChange: set('secret'), autoComplete: 'new-password' }, v.cfg.hasSecret ? 'Empty: the one saved' : ''),
              ),
          err.on ? alert(err.on) : null,
          h('div', null, h('button', { type: 'submit', disabled: off, style: btn(true, false, off) }, busy === 'on' ? 'Trying the bucket…' : 'Turn it on')),
        ),
      ),
    );
  }

  const figure = (label, big, small, warn) =>
    h(
      'div',
      { style: { flex: '1 1 240px', display: 'flex', flexDirection: 'column', gap: 4, padding: '18px 22px', borderRadius: 16, background: warn ? C.amberBg : C.soft, color: warn ? C.amber : C.ink } },
      h('span', { style: { fontSize: 15, color: warn ? C.amber : C.grey } }, label),
      h('span', { style: { fontSize: 24, fontWeight: 700, lineHeight: 1.25 } }, big),
      h('span', { style: { fontSize: 14, color: warn ? C.amber : C.grey } }, small),
    );
  const backups = (st.backups || []).slice().reverse();
  const full = backups.filter((b) => b.type === 'full').length;
  const newest = backups.length ? backups[0].db : 0;
  const damaged = (st.checked && st.checked.bad) || []; // the weekly reading found a damaged file in these
  const stopOf = (l) => (backups.find((b) => b.label === l) || { stop: '' }).stop;
  const wish = utc(at.day, at.time);
  const TH = { textAlign: 'left', padding: '10px 14px', fontWeight: 500, fontSize: 14, color: C.grey, background: C.soft },
    TD = { padding: '10px 14px', borderTop: '1px solid ' + C.line, verticalAlign: 'top' },
    NUM = { ...TD, fontFamily: MONO, fontSize: 14, whiteSpace: 'nowrap' };
  const table = (heads, rows) =>
    h(
      'div',
      { style: { overflowX: 'auto', border: '1px solid ' + C.line, borderRadius: 12 } },
      h(
        'table',
        { style: { width: '100%', borderCollapse: 'collapse' } },
        h(
          'thead',
          null,
          h(
            'tr',
            null,
            heads.map((x) => h('th', { key: x, scope: 'col', style: TH }, x)),
          ),
        ),
        h('tbody', null, rows),
      ),
    );
  const restored =
    copy &&
    card(
      'The restored minute',
      row(h2('Restored: ' + when(copy.when, true)), chip('Beside the database in use', 'ok')),
      p('Nobody works on it: the database in use is as it was. It is dropped by itself after two days.', { color: C.grey }),
      table(
        ['', 'Then', 'Now'],
        Object.keys(v.words).map((k) => {
          const a = copy.counts[k],
            b = v.now[k];
          return h(
            'tr',
            { key: k },
            h('th', { scope: 'row', style: { ...TD, textAlign: 'left', fontWeight: 500 } }, v.words[k]),
            h('td', { style: NUM }, a),
            h('td', { style: { ...NUM, fontWeight: a === b ? 400 : 700 } }, b + (a === b ? '' : ' (' + (b > a ? '+' : '') + (b - a) + ')')),
          );
        }),
      ),
      row(
        button('Keep it as a backup file', () => ask('keep', 'keep'), { off }),
        button('Drop it', () => ask('drop', 'drop'), { off }),
      ),
      err.keep || err.drop ? alert(err.keep || err.drop) : null,
      h(
        'div',
        { style: { display: 'flex', flexDirection: 'column', gap: 12, paddingTop: 16, borderTop: '1px solid ' + C.line } },
        h('h3', { style: { margin: 0, fontSize: 17 } }, 'Switch to it'),
        p(
          'Everyone goes back to ' +
            when(copy.when, true) +
            ': what was done since is lost. The database in use is saved first in backups/, on the server. IT Factory stops for about a minute, then everyone signs in again.',
        ),
        row(
          h('input', {
            'aria-label': 'Type switch to confirm',
            placeholder: 'Type switch',
            value: typed.switch || '',
            onChange: (e) => setTyped({ ...typed, switch: e.target.value }),
            autoComplete: 'off',
            style: { ...FIELD, width: 180 },
          }),
          button('Switch everyone to it', () => ask('switch', 'switch', { confirm: typed.switch }), { danger: true, off: off || (typed.switch || '').trim().toLowerCase() !== 'switch' }),
        ),
        err.switch ? alert(err.switch) : null,
      ),
    );
  const bad = v.archived.bad;
  return stack(
    v.why ? note(v.why) : null,
    st.state && st.state !== 'ok' ? note('The bucket says: ' + st.state + '.') : null,
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 14 } },
      figure('It can go back to', st.from ? when(st.from) : 'Not yet', 'Any second since, 30 days at most'),
      figure(
        'Last change in the bucket',
        v.archived.at ? ago(v.archived.at) : 'None yet',
        bad ? 'The bucket did not take the last one, ' + ago(bad) : 'A change is there within a minute',
        !!bad || (v.archived.at && Date.now() - new Date(v.archived.at) > 600000),
      ),
      figure('Size in the bucket', size(st.stored || 0), plural(full, 'full backup') + ', ' + plural(backups.length - full, 'differential') + ', in ' + st.bucket),
    ),
    steps,
    restored,
    v.files.length
      ? card(
          'Backup files of a minute',
          h2('Backup files of a minute'),
          p('Kept one day here, and in backups/ on the server. They are as the files of scripts/backup.sh: names and addresses can be read in them, the secrets stay encrypted.', { color: C.grey }),
          ...v.files.map((x) =>
            h(
              'div',
              { key: x.name, style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } },
              h('span', { style: { fontFamily: MONO, fontSize: 14, overflowWrap: 'anywhere', flex: '1 1 320px' } }, x.name),
              h('span', { style: { color: C.grey } }, size(x.size)),
              button('Download', () => take(x.name)),
            ),
          ),
        )
      : null,
    card(
      'Restore a minute',
      h2('Restore a minute'),
      p('Into a new database, never over the one in use. You compare, then keep it as a file, switch to it, or drop it.'),
      h(
        'form',
        {
          onSubmit: (e) => {
            e.preventDefault();
            ask('restore', 'restore', { when: wish });
          },
          style: { display: 'flex', flexDirection: 'column', gap: 14 },
        },
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 16, maxWidth: 520 } },
          field('Day', { type: 'date', value: at.day, min: st.from ? dayOf(new Date(st.from)) : undefined, max: dayOf(new Date()), onChange: (e) => setAt({ ...at, day: e.target.value }) }),
          field('Time', { type: 'time', step: 1, value: at.time, onChange: (e) => setAt({ ...at, time: e.target.value }) }),
        ),
        p(wish ? 'Your time. In UTC: ' + wish.replace('T', ' ').replace('Z', '') + '.' : 'Give a day and a time, to the second.', { color: C.grey, fontSize: 15 }),
        err.restore ? alert(err.restore) : null,
        h(
          'div',
          null,
          h('button', { type: 'submit', disabled: off || !wish, style: btn(true, false, off || !wish) }, copy ? 'Restore it in place of the one above' : 'Restore it beside the database'),
        ),
      ),
    ),
    card(
      'The backups',
      row(
        h2('The backups'),
        button('Back up now', () => ask('backup', 'backup', { kind: 'diff' }, 'A differential backup starts.'), { off }),
        button('Full backup now', () => ask('backup', 'backup', { kind: 'full' }, 'A full backup starts.'), { off }),
      ),
      p(
        'In full each week, the differences each night, every change as it happens. ' +
          (st.checked && st.checked.at
            ? st.checked.ok
              ? 'Every file of the bucket was read back on ' + when(st.checked.at) + ': all right.'
              : 'Every file of the bucket was read back on ' +
                when(st.checked.at) +
                ': ' +
                (damaged.length ? 'a file is damaged in ' + plural(damaged.length, 'backup') + ', in red below. ' : 'one could not be read. ') +
                (backups.find((b) => b.type === 'full' && !damaged.includes(b.label) && b.stop > (damaged.length ? damaged.map(stopOf).sort().pop() : st.checked.at))
                  ? 'A full backup was made since: nothing to do.'
                  : 'Make a full backup now.')
            : 'Every file of the bucket is read back each week, after the full backup.'),
        { color: C.grey },
      ),
      err.backup ? alert(err.backup) : null,
      table(
        ['Backup', 'Kind', 'Database', 'In the bucket'],
        backups
          .slice(0, every ? 100 : FEW)
          .map((b) =>
            h(
              'tr',
              { key: b.label },
              h('td', { style: { ...TD, whiteSpace: 'nowrap' } }, when(b.stop), b.db !== newest ? h('div', { style: { fontSize: 14, color: C.grey } }, 'Of the database before') : null),
              h('td', { style: TD }, damaged.includes(b.label) ? chip('Damaged', 'bad') : b.type === 'full' ? chip('In full', 'ok') : 'Differences'),
              h('td', { style: NUM }, size(b.size)),
              h('td', { style: NUM }, size(b.stored)),
            ),
          ),
      ),
      backups.length > FEW ? row(button(every ? 'Only the last ' + FEW : 'Every backup (' + backups.length + ')', () => setEvery(!every))) : null,
    ),
    card(
      'Turn it off',
      h2('Turn it off'),
      p('PostgreSQL restarts once. Nothing new goes to the bucket; what is there stays, until you remove it in Nutanix Objects.', { color: C.grey }),
      row(
        h('input', {
          'aria-label': 'Type off to confirm',
          placeholder: 'Type off',
          value: typed.off || '',
          onChange: (e) => setTyped({ ...typed, off: e.target.value }),
          autoComplete: 'off',
          style: { ...FIELD, width: 180 },
        }),
        button('Turn it off', () => ask('off', 'off', { confirm: typed.off }), { off: off || (typed.off || '').trim().toLowerCase() !== 'off' }),
      ),
      err.off ? alert(err.off) : null,
    ),
  );
}
