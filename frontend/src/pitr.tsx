import { errorText } from './core/words';
// 2.5f: Maintenance, Restore to any minute, as the sample of 2.3 (demo-2.3): how far back, the backups in the bucket of Nutanix Objects, and
// a second of the last 30 days restored beside the database in use: compared, then kept as a file, switched to, or dropped.
// The server does it (scripts/pitr.sh, by the updater); this page asks and follows: itfactory/routes/pitr.py.
import React from 'react';
import type { ChangeEvent } from 'react';
import type { ApiAnswer, ApiBody, Method } from './core/api';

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
const pad = (n: number) => String(n).padStart(2, '0');
const p = (text: string, style?: { color: string; fontSize?: number }) => <p style={{ margin: 0, ...style }}>{text}</p>;
const h2 = (t: string) => <h2 style={{ margin: 0, fontSize: 20 }}>{t}</h2>;
const card = (label: string, ...kids: any) => (
  <section aria-label={label} style={{ display: 'flex', flexDirection: 'column', gap: 16, padding: 22, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff', minWidth: 0 }}>
    {kids}
  </section>
);
const row = (...kids: any) => <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>{kids}</div>;
const chip = (t: string, kind: string) => {
  const k = { ok: [C.okBg, C.ok], warn: [C.amberBg, C.amber], bad: [C.redBg, C.redInk], grey: ['#eef2f1', '#33403f'] }[kind];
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
      }}
    >
      {t}
    </span>
  );
};
const btn = (main: boolean, danger: boolean, off: boolean) => ({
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
const button = (text: string, onClick: (() => Promise<void>) | (() => void), { main, danger, off }: { main?: any; danger?: boolean; off?: boolean } = {}) => (
  <button type="button" onClick={onClick} disabled={!!off} style={btn(main, danger as any, off as any)}>
    {text}
  </button>
);
const FIELD = {
  minHeight: 46,
  boxSizing: 'border-box',
  padding: '0 14px',
  font: 'inherit',
  color: C.ink,
  background: '#fff',
  border: '1px solid #7c9a97',
  borderRadius: 12,
  width: '100%',
};
const field = (label: string, props: any, hint?: string) => (
  <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600, flex: '1 1 220px', minWidth: 0 }}>
    {label}
    <input {...props} style={{ ...FIELD, ...(props.style || {}) }} />
    {hint ? <span style={{ fontSize: 14, fontWeight: 400, color: C.grey }}>{hint}</span> : null}
  </label>
);
const alert = (text: string) => (
  <p role="alert" style={{ margin: 0, padding: '12px 16px', borderRadius: 12, background: C.redBg, color: C.redInk }}>
    {text}
  </p>
);

// ---------- words

export const size = (n: any) => {
  const units = ['bytes', 'KB', 'MB', 'GB', 'TB'];
  let i = 0;
  while (n >= 1000 && i < 4) {
    n /= 1000;
    i++;
  }
  return (i && n < 10 ? n.toFixed(1) : Math.round(n)) + ' ' + units[i];
};
export const when = (iso: string, seconds?: boolean) =>
  iso
    ? new Date(iso).toLocaleString([], {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        ...(seconds ? { second: '2-digit' } : {}),
      })
    : '';
// 12 s ago, 3 min ago, 2 h ago, 4 days ago
export const ago = (iso: string, now = Date.now()) => {
  const s = Math.max(0, Math.round((now - (new Date(iso) as any)) / 1000));
  if (s < 90) return s + ' s ago';
  if (s < 5400) return Math.round(s / 60) + ' min ago';
  return s < 172800 ? Math.round(s / 3600) + ' h ago' : Math.round(s / 86400) + ' days ago';
};
// The day and the time typed here, in the zone of this browser, as the server takes them: 2026-12-16T09:41:00Z
export const utc = (day: any, time: any) => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !/^\d{2}:\d{2}(:\d{2})?$/.test(time)) return '';
  const t = new Date(day + 'T' + (time.length === 5 ? time + ':00' : time));
  return isNaN(t as any) ? '' : t.toISOString().slice(0, 19) + 'Z';
};
const dayOf = (t: Date) => t.getFullYear() + '-' + pad(t.getMonth() + 1) + '-' + pad(t.getDate());
const timeOf = (t: Date) => pad(t.getHours()) + ':' + pad(t.getMinutes()) + ':' + pad(t.getSeconds());
const plural = (n: number, one: string) => n + ' ' + one + (n === 1 ? '' : 's');

// ---------- what the server is doing

function Steps({ job }: { job: any }) {
  return (
    <ol aria-label="Steps" style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
      {(job.steps || []).map((s: any, i: number) => (
        <li key={i} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span
            aria-hidden
            style={{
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
            }}
          >
            {s.state === 'done' ? '✓' : s.state === 'failed' ? '✗' : i + 1}
          </span>
          <span style={{ fontWeight: s.state === 'run' ? 600 : 400 }}>
            {s.label}
            <span className="sr">{s.state === 'done' ? ', done' : s.state === 'run' ? ', running' : s.state === 'failed' ? ', failed' : ''}</span>
          </span>
        </li>
      ))}
    </ol>
  );
}

// ---------- the page

const FEW = 8; // backups shown before Every backup
const EMPTY = { export: false, endpoint: '', bucket: 'it-factory-pitr', region: 'us-east-1', access: '', secret: '' };

export function PitrView({
  call,
  toast,
  take,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  take: any;
}) {
  const [v, setV] = React.useState<{ err: string } | null>(null);
  const [job, setJob] = React.useState<any>(null); // the steps of what runs now
  const [f, setF] = React.useState<any>(null);
  const [at, setAt] = React.useState<{ day: string; time: string } | null>(null);
  const [typed, setTyped] = React.useState<{ switch: string } | { off: string }>({} as any);
  const [err, setErr] = React.useState<{ [x: number]: string }>({});
  const [busy, setBusy] = React.useState('');
  const [every, setEvery] = React.useState(false);
  const [, tick] = React.useState(0);
  const load = React.useCallback(async () => {
    try {
      const d = await call('GET', '/api/pitr', undefined, true);
      setV(d as any);
      setF(
        (x: any) =>
          x || {
            ...EMPTY,
            ...Object.fromEntries(Object.entries(d.cfg).filter(([k, y]) => k in EMPTY && y)),
            export: d.cfg.bucket ? d.cfg.export : d.export.hasSecret,
          },
      );
      setAt((x) => x || { day: dayOf(new Date()), time: timeOf(new Date(Date.now() - 600000)) });
      return d;
    } catch (e) {
      setV((x) => x || { err: errorText(e) }); // PostgreSQL restarts, or everyone changes database: the next look answers
      return null;
    }
  }, [call]);
  const running = v && !v.err && (v as any).running;
  React.useEffect(() => {
    load();
  }, [load]);
  // what runs: its steps every two seconds; nothing runs: the age of the last change, every ten
  React.useEffect(() => {
    if (!running) {
      const t = setInterval(() => (v && (v as any).on ? load() : tick((n) => n + 1)), 10000);
      return () => clearInterval(t);
    }
    let gone = false;
    const look = async () => {
      try {
        const st = await call('GET', `/api/ha/jobs/${running.id}`, undefined, true);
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
  }, [running && running.id, v && (v as any).on]);

  if (!v || !f || !at)
    return v && v.err ? (
      alert(v.err)
    ) : (
      <p role="status" style={{ margin: 0, color: C.grey }}>
        Reading the backups…
      </p>
    );
  const ask = async (key: string, path: string, body?: { when: string } | { kind: string }, said?: string) => {
    setErr({});
    setBusy(key);
    try {
      const d = await call('POST', `/api/pitr/${path}`, body || {});
      setJob(null);
      setV(d);
      setTyped({} as any);
      if (said) toast(said);
    } catch (e) {
      setErr({ [key]: errorText(e) });
    }
    setBusy('');
  };
  const off = !!running || !!busy || !(v as any).ready;
  const st = (v as any).state || {};
  const copy = st.copy;
  const last = (v as any).last;
  const failed = !running && last && last.state === 'failed' ? last : null;
  const steps = running
    ? card(
        running.title,
        row(h2(running.title), chip('Running', 'grey')),
        job && job.id === running.id ? <Steps job={job} /> : p('It starts in a few seconds.', { color: C.grey }),
        running.op === 'pitr-switch' ? p('IT Factory stops for about a minute, then everyone signs in again, you too.', { color: C.grey }) : null,
      )
    : failed
      ? card(failed.title, row(h2(failed.title), chip('Failed', 'bad')), p(failed.error || 'It stopped. Look at Maintenance, Logs.'), p(failed.ended ? when(failed.ended) : '', { color: C.grey }))
      : null;
  const stack = (...kids: any) => <div style={{ display: 'flex', flexDirection: 'column', gap: 18, maxWidth: 1080 }}>{kids}</div>;
  const note = (t: string) => <p style={{ margin: 0, padding: '14px 18px', borderRadius: 14, background: C.amberBg, color: C.amber }}>{t}</p>;

  if ((v as any).mode === 'external') return stack(note((v as any).why));
  if (!(v as any).on) {
    const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });
    const turnOn = (e: React.SubmitEvent<HTMLFormElement>) => {
      e.preventDefault();
      ask('on', 'on', f);
    };
    return stack(
      (v as any).why ? note((v as any).why) : null,
      steps,
      card(
        'Turn it on',
        h2('Turn it on'),
        p('Every change goes to a bucket of Nutanix Objects within a minute, encrypted. You can then look at any second of the last 30 days, and go back to it.'),
        <ul style={{ margin: 0, paddingLeft: 22, display: 'flex', flexDirection: 'column', gap: 6 }}>
          <li>PostgreSQL restarts once: IT Factory does not answer for about 20 seconds.</li>
          <li>Make an empty bucket for it first, such as it-factory-pitr, and give its keys the right to read and write there.</li>
          <li>Make a new break-glass file after: it carries the key of the encryption. Without it, nobody opens the bucket.</li>
        </ul>,
        <form onSubmit={turnOn} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {(v as any).export.hasSecret ? (
            <label style={{ display: 'flex', alignItems: 'center', gap: 10, minHeight: 30 }}>
              <input type="checkbox" checked={f.export} onChange={set('export')} style={{ width: 20, height: 20, accentColor: C.teal }} />
              {'The address and the keys of the export to S3 (' + (v as any).export.endpoint.replace('https://', '') + ')'}
            </label>
          ) : null}
          {f.export && (v as any).export.hasSecret ? (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16 }}>
              {field('Bucket', { value: f.bucket, onChange: set('bucket'), autoComplete: 'off' }, 'Another bucket than the one of the exports')}
            </div>
          ) : (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16 }}>
              {field('Address of Objects', {
                value: f.endpoint,
                onChange: set('endpoint'),
                placeholder: 'https://objects.emeagso2026.local',
                autoComplete: 'off',
              })}
              {field('Bucket', { value: f.bucket, onChange: set('bucket'), autoComplete: 'off' })}
              {field('Region', { value: f.region, onChange: set('region'), autoComplete: 'off' }, 'Nutanix Objects takes us-east-1')}
              {field('Access key', { value: f.access, onChange: set('access'), autoComplete: 'off' })}
              {field('Secret key', { type: 'password', value: f.secret, onChange: set('secret'), autoComplete: 'new-password' }, (v as any).cfg.hasSecret ? 'Empty: the one saved' : '')}
            </div>
          )}
          {(err as any).on ? alert((err as any).on) : null}
          <div>
            <button type="submit" disabled={off} style={btn(true, false, off)}>
              {busy === 'on' ? 'Trying the bucket…' : 'Turn it on'}
            </button>
          </div>
        </form>,
      ),
    );
  }

  const figure = (label: string, big: string, small: string, warn?: any) => (
    <div
      style={{
        flex: '1 1 240px',
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        padding: '18px 22px',
        borderRadius: 16,
        background: warn ? C.amberBg : C.soft,
        color: warn ? C.amber : C.ink,
      }}
    >
      <span style={{ fontSize: 15, color: warn ? C.amber : C.grey }}>{label}</span>
      <span style={{ fontSize: 24, fontWeight: 700, lineHeight: 1.25 }}>{big}</span>
      <span style={{ fontSize: 14, color: warn ? C.amber : C.grey }}>{small}</span>
    </div>
  );
  const backups = (st.backups || []).slice().reverse();
  const full = backups.filter((b: any) => b.type === 'full').length;
  const newest = backups.length ? backups[0].db : 0;
  const damaged = (st.checked && st.checked.bad) || []; // the weekly reading found a damaged file in these
  const stopOf = (l: any) => (backups.find((b: any) => b.label === l) || { stop: '' }).stop;
  const wish = utc(at.day, at.time);
  const TH = { textAlign: 'left', padding: '10px 14px', fontWeight: 500, fontSize: 14, color: C.grey, background: C.soft },
    TD = { padding: '10px 14px', borderTop: '1px solid ' + C.line, verticalAlign: 'top' },
    NUM = { ...TD, fontFamily: MONO, fontSize: 14, whiteSpace: 'nowrap' };
  const table = (heads: string[], rows: React.JSX.Element[]) => (
    <div style={{ overflowX: 'auto', border: '1px solid ' + C.line, borderRadius: 12 }}>
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            {heads.map((x) => (
              <th key={x} scope="col" style={TH as any}>
                {x}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
  );
  const restored =
    copy &&
    card(
      'The restored minute',
      row(h2('Restored: ' + when(copy.when, true)), chip('Beside the database in use', 'ok')),
      p('Nobody works on it: the database in use is as it was. It is dropped by itself after two days.', { color: C.grey }),
      table(
        ['', 'Then', 'Now'],
        Object.keys((v as any).words).map((k) => {
          const a = copy.counts[k],
            b = (v as any).now[k];
          return (
            <tr key={k}>
              <th scope="row" style={{ ...TD, textAlign: 'left', fontWeight: 500 }}>
                {(v as any).words[k]}
              </th>
              <td style={NUM}>{a}</td>
              <td style={{ ...NUM, fontWeight: a === b ? 400 : 700 }}>{b + (a === b ? '' : ' (' + (b > a ? '+' : '') + (b - a) + ')')}</td>
            </tr>
          );
        }),
      ),
      row(
        button('Keep it as a backup file', () => ask('keep', 'keep'), { off }),
        button('Drop it', () => ask('drop', 'drop'), { off }),
      ),
      (err as any).keep || (err as any).drop ? alert((err as any).keep || (err as any).drop) : null,
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12, paddingTop: 16, borderTop: '1px solid ' + C.line }}>
        <h3 style={{ margin: 0, fontSize: 17 }}>Switch to it</h3>
        {p(
          'Everyone goes back to ' +
            when(copy.when, true) +
            ': what was done since is lost. The database in use is saved first in backups/, on the server. IT Factory stops for about a minute, then everyone signs in again.',
        )}
        {row(
          <input
            aria-label="Type switch to confirm"
            placeholder="Type switch"
            value={(typed as any).switch || ''}
            onChange={(e) => setTyped({ ...typed, switch: e.target.value })}
            autoComplete="off"
            style={{ ...FIELD, width: 180 } as any}
          />,
          button('Switch everyone to it', () => ask('switch', 'switch', { confirm: (typed as any).switch } as any), {
            danger: true,
            off: off || ((typed as any).switch || '').trim().toLowerCase() !== 'switch',
          }),
        )}
        {(err as any).switch ? alert((err as any).switch) : null}
      </div>,
    );
  const bad = (v as any).archived.bad;
  return stack(
    (v as any).why ? note((v as any).why) : null,
    st.state && st.state !== 'ok' ? note('The bucket says: ' + st.state + '.') : null,
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
      {figure('It can go back to', st.from ? when(st.from) : 'Not yet', 'Any second since, 30 days at most')}
      {figure(
        'Last change in the bucket',
        (v as any).archived.at ? ago((v as any).archived.at) : 'None yet',
        bad ? 'The bucket did not take the last one, ' + ago(bad) : 'A change is there within a minute',
        !!bad || ((v as any).archived.at && Date.now() - (new Date((v as any).archived.at) as any) > 600000),
      )}
      {figure('Size in the bucket', size(st.stored || 0), plural(full, 'full backup') + ', ' + plural(backups.length - full, 'differential') + ', in ' + st.bucket)}
    </div>,
    steps,
    restored,
    (v as any).files.length
      ? card(
          'Backup files of a minute',
          h2('Backup files of a minute'),
          p('Kept one day here, and in backups/ on the server. They are as the files of scripts/backup.sh: names and addresses can be read in them, the secrets stay encrypted.', { color: C.grey }),
          ...(v as any).files.map((x: any) => (
            <div key={x.name} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
              <span style={{ fontFamily: MONO, fontSize: 14, overflowWrap: 'anywhere', flex: '1 1 320px' }}>{x.name}</span>
              <span style={{ color: C.grey }}>{size(x.size)}</span>
              {button('Download', () => take(x.name))}
            </div>
          )),
        )
      : null,
    card(
      'Restore a minute',
      h2('Restore a minute'),
      p('Into a new database, never over the one in use. You compare, then keep it as a file, switch to it, or drop it.'),
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask('restore', 'restore', { when: wish });
        }}
        style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
      >
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, maxWidth: 520 }}>
          {field('Day', {
            type: 'date',
            value: at.day,
            min: st.from ? dayOf(new Date(st.from)) : undefined,
            max: dayOf(new Date()),
            onChange: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setAt({ ...at, day: e.target.value }),
          })}
          {field('Time', { type: 'time', step: 1, value: at.time, onChange: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setAt({ ...at, time: e.target.value }) })}
        </div>
        {p(wish ? 'Your time. In UTC: ' + wish.replace('T', ' ').replace('Z', '') + '.' : 'Give a day and a time, to the second.', {
          color: C.grey,
          fontSize: 15,
        })}
        {(err as any).restore ? alert((err as any).restore) : null}
        <div>
          <button type="submit" disabled={off || !wish} style={btn(true, false, off || !wish)}>
            {copy ? 'Restore it in place of the one above' : 'Restore it beside the database'}
          </button>
        </div>
      </form>,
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
                (backups.find((b: any) => b.type === 'full' && !damaged.includes(b.label) && b.stop > (damaged.length ? damaged.map(stopOf).sort().pop() : st.checked.at))
                  ? 'A full backup was made since: nothing to do.'
                  : 'Make a full backup now.')
            : 'Every file of the bucket is read back each week, after the full backup.'),
        { color: C.grey },
      ),
      (err as any).backup ? alert((err as any).backup) : null,
      table(
        ['Backup', 'Kind', 'Database', 'In the bucket'],
        backups.slice(0, every ? 100 : FEW).map((b: any) => (
          <tr key={b.label}>
            <td style={{ ...TD, whiteSpace: 'nowrap' }}>
              {when(b.stop)}
              {b.db !== newest ? <div style={{ fontSize: 14, color: C.grey }}>Of the database before</div> : null}
            </td>
            <td style={TD}>{damaged.includes(b.label) ? chip('Damaged', 'bad') : b.type === 'full' ? chip('In full', 'ok') : 'Differences'}</td>
            <td style={NUM}>{size(b.size)}</td>
            <td style={NUM}>{size(b.stored)}</td>
          </tr>
        )),
      ),
      backups.length > FEW ? row(button(every ? 'Only the last ' + FEW : 'Every backup (' + backups.length + ')', () => setEvery(!every))) : null,
    ),
    card(
      'Turn it off',
      h2('Turn it off'),
      p('PostgreSQL restarts once. Nothing new goes to the bucket; what is there stays, until you remove it in Nutanix Objects.', { color: C.grey }),
      row(
        <input
          aria-label="Type off to confirm"
          placeholder="Type off"
          value={(typed as any).off || ''}
          onChange={(e) => setTyped({ ...typed, off: e.target.value })}
          autoComplete="off"
          style={{ ...FIELD, width: 180 } as any}
        />,
        button('Turn it off', () => ask('off', 'off', { confirm: (typed as any).off } as any), { off: off || ((typed as any).off || '').trim().toLowerCase() !== 'off' }),
      ),
      (err as any).off ? alert((err as any).off) : null,
    ),
  );
}
