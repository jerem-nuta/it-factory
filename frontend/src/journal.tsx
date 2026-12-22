import { useState, type ReactNode } from 'react';
import { act, call } from './core/api';
import { copyText } from './core/browser';
import { DAY, day0, fromMdy, isoDay } from './core/dates';
import { KIND, asText, dayName, isOpen, marks, moment, myDay, near, said, since, things, when, type Mine, type Note, type NoteKind, type Row } from './core/journal';
import { why } from './core/library';
import { readOnly, roToast, toast } from './core/state';

// 2.6k (Jerem, 22 December 2026, 22:13): "can you add on project page some elements that today I did blabla, a ticket is open with, it works,
// plan to do some stuff tomorro". Samples demo-2.6k/journal-1 to 3.
const SMALL = { minHeight: 38, padding: '0 12px', fontSize: 14 };
const TAG = (bg: string, fg: string) => ({
  display: 'inline-block',
  alignSelf: 'flex-start',
  padding: '2px 9px',
  borderRadius: 7,
  fontSize: 13,
  fontWeight: 600,
  whiteSpace: 'nowrap' as const,
  background: bg,
  color: fg,
});
const CHIP = (on: boolean) => ({
  minHeight: 42,
  padding: '0 16px',
  borderRadius: 999,
  border: `1px solid ${on ? 'var(--accent)' : 'var(--line)'}`,
  background: on ? '#e3e9ff' : '#ffffff',
  color: 'var(--ink)',
  fontWeight: on ? 650 : 500,
});
const LIST = { margin: 0, padding: 0, listStyle: 'none' };

function Tag({ n }: { n: Note }) {
  const k = n.kind === 'plan' && n.closed ? KIND.done : KIND[n.kind];
  return <span style={TAG(k.bg, k.fg)}>{k.name}</span>;
}

/** One line: its kind, what it says, who and when, and what can be done with it. */
function Line({ n, sub, children }: { n: Note; sub: string; children?: ReactNode }) {
  return (
    <li className="row wrap" style={{ gap: '6px 14px', alignItems: 'flex-start', padding: '11px 0', borderBottom: '1px solid var(--line)' }}>
      <span style={{ flex: '0 0 84px' }}>
        <Tag n={n} />
      </span>
      <span className="break" style={{ flex: '1 1 170px', minWidth: 0 }}>
        <span className="pre-line">{n.text}</span>
        {n.kind === 'ticket' ? (
          <>
            {' '}
            <b className="w-600">{n.party}</b>
            {n.num ? (
              <>
                , number <span className="mono fs-14">{n.num}</span>
              </>
            ) : null}
            {n.closed ? ', closed' : ''}
          </>
        ) : null}
        <span className="block muted fs-14">{sub}</span>
      </span>
      {children ? <span className="row wrap gap-8">{children}</span> : null}
    </li>
  );
}
const OpenIt = ({ n }: { n: Note }) =>
  n.url ? (
    <a href={n.url} target="_blank" rel="noopener noreferrer" className="btn" style={SMALL} aria-label={`Open the ticket ${n.num || n.text}`}>
      Open it
    </a>
  ) : null;

const close = (pid: string, n: Note, done: boolean) =>
  readOnly()
    ? roToast()
    : void act('PUT', `/api/projects/${pid}/notes/${n.id}`, { done }, n.kind === 'ticket' ? (done ? 'Ticket closed' : 'The ticket is open again') : done ? 'Marked as done' : 'Planned again');

function Fact({ k, v, sub }: { k: string; v: string; sub: string }) {
  return (
    <div className="card min-0" style={{ gap: 4, padding: '14px 16px' }}>
      <span className="muted fs-14">{k}</span>
      <span className="w-600 break" style={{ display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
        {v}
      </span>
      <span className="muted fs-14">{sub}</span>
    </div>
  );
}

/** Last news, tickets, and what comes next. */
export function JournalFacts({ notes }: { notes: Note[] }) {
  if (!notes.length) return null;
  const { last } = marks(notes, true),
    tickets = notes.filter((n) => n.kind === 'ticket' && !n.closed),
    plans = notes.filter((n) => n.kind === 'plan' && !n.closed).sort((a, b) => a.day.localeCompare(b.day)),
    next = plans.find((n) => n.day >= isoDay(Date.now())),
    same = next ? plans.filter((n) => n.day === next.day) : [];
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 12 }}>
      <Fact k="Last news" v={last ? `${said(last)}: ${last.text}` : 'Nothing yet'} sub={last ? moment(when(last)) : ''} />
      <Fact
        k="Tickets"
        v={tickets.length ? `${tickets.length} open, with ${[...new Set(tickets.map((n) => n.party))].join(' and ')}` : 'None open'}
        sub={tickets.length ? since(Math.min(...tickets.map((n) => n.at))).replace(/^o/, 'O') : ''}
      />
      <Fact
        k={next ? `Planned ${(near(next.day) || dayName(next.day)).replace(/^T/, 't')}` : 'Planned'}
        v={next ? things(same.length) : 'Nothing planned'}
        sub={same.map((n) => n.text).join(', then ')}
      />
    </div>
  );
}

function Compose({ pid }: { pid: string }) {
  const [kind, setKind] = useState<NoteKind>('done'),
    [text, setText] = useState(''),
    [party, setParty] = useState(''),
    [num, setNum] = useState(''),
    [url, setUrl] = useState(''),
    [day, setDay] = useState(isoDay(day0() + DAY)),
    [other, setOther] = useState<string | null>(null),
    [busy, setBusy] = useState(false);
  const days = [0, 1, 2, 3, 4].map((i) => isoDay(day0() + i * DAY)),
    typed = other === null ? day : isNaN(fromMdy(other)) ? '' : isoDay(fromMdy(other));
  const ok = text.trim().length > 1 && (kind !== 'ticket' || (party.trim() && (!url.trim() || /^https?:\/\/\S+$/.test(url.trim())))) && (kind !== 'plan' || typed);
  const add = async () => {
    if (readOnly()) return roToast();
    setBusy(true);
    const body = { kind, text: text.trim(), ...(kind === 'ticket' ? { party: party.trim(), num: num.trim(), url: url.trim() } : {}), ...(kind === 'plan' ? { day: typed } : {}) };
    const r = await act('POST', `/api/projects/${pid}/notes`, body, 'Added to the journal');
    setBusy(false);
    if (r) {
      setText('');
      setParty('');
      setNum('');
      setUrl('');
      setOther(null);
    }
  };
  return (
    <div className="card" style={{ gap: 12, padding: 18 }}>
      <div role="group" aria-label="What kind of line" className="row wrap gap-8">
        {(Object.keys(KIND) as NoteKind[]).map((k) => (
          <button key={k} type="button" aria-pressed={kind === k} style={CHIP(kind === k)} onClick={() => setKind(k)}>
            {KIND[k].name}
          </button>
        ))}
      </div>
      <textarea
        className="field"
        aria-label={KIND[kind].ask}
        rows={2}
        maxLength={1000}
        style={{ height: 'auto', padding: '12px 14px', resize: 'vertical', lineHeight: 1.5 }}
        placeholder={KIND[kind].ask}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      {kind === 'ticket' ? (
        <div className="row wrap gap-12">
          <label className="col gap-6 w-500 min-0" style={{ flex: '1 1 180px' }}>
            Open with
            <input className="field" maxLength={80} placeholder="Nutanix, or the network team" value={party} onChange={(e) => setParty(e.target.value)} />
          </label>
          <label className="col gap-6 w-500 min-0" style={{ flex: '1 1 140px' }}>
            Number, if any
            <input className="field" maxLength={60} value={num} onChange={(e) => setNum(e.target.value)} />
          </label>
          <label className="col gap-6 w-500 min-0" style={{ flex: '2 1 240px' }}>
            Its page, if any
            <input className="field" maxLength={500} type="url" placeholder="https://" value={url} onChange={(e) => setUrl(e.target.value)} />
          </label>
        </div>
      ) : null}
      {kind === 'plan' ? (
        <div role="group" aria-label="Planned for" className="row wrap middle gap-8">
          {days.map((d) => (
            <button
              key={d}
              type="button"
              aria-pressed={other === null && day === d}
              style={CHIP(other === null && day === d)}
              onClick={() => {
                setDay(d);
                setOther(null);
              }}
            >
              {near(d)}
            </button>
          ))}
          <button type="button" aria-pressed={other !== null} style={CHIP(other !== null)} onClick={() => setOther('')}>
            Another day
          </button>
          {other !== null ? (
            <input
              className="field"
              style={{ flex: '0 1 170px' }}
              aria-label="The day, as MM/DD/YYYY"
              placeholder="MM/DD/YYYY"
              inputMode="numeric"
              maxLength={10}
              value={other}
              onChange={(e) => setOther(e.target.value)}
            />
          ) : null}
        </div>
      ) : null}
      <div className="row middle wrap gap-12">
        <button type="button" className="btn main" disabled={!ok || busy} onClick={() => void add()}>
          Add
        </button>
        <span className="muted fs-14">Everyone who opens Projects can read it: no password here.</span>
      </div>
    </div>
  );
}

const SHOW = 12;

/** The journal of one project. */
export function Journal({ pid, notes: some, older, can, admin }: { pid: string; notes: Note[]; older: number; can: boolean; admin: boolean }) {
  const [all, setAll] = useState<{ on: boolean; notes: Note[] | null }>({ on: false, notes: null });
  const now = isoDay(Date.now()),
    notes = all.notes ? [...some, ...all.notes.filter((n) => !some.some((x) => x.id === n.id))] : some;
  const open = notes.filter((n) => isOpen(n) && (n.kind === 'ticket' || n.day < now)).sort((a, b) => a.at - b.at),
    plans = notes.filter((n) => n.kind === 'plan' && !n.closed && n.day >= now),
    past = notes.filter((n) => !isOpen(n)).sort((a, b) => when(b) - when(a)),
    seen = all.on ? past : past.slice(0, SHOW);
  const group = (xs: Note[], key: (n: Note) => string) => [...new Set(xs.map(key))].map((k) => ({ k, xs: xs.filter((n) => key(n) === k) }));
  const more = async () => {
    try {
      setAll({ on: true, notes: older ? (await call('GET', `/api/projects/${pid}/notes`)).notes : null });
    } catch (e) {
      toast(why(e));
    }
  };
  const Remove = ({ n }: { n: Note }) => {
    const [sure, setSure] = useState(false);
    return can && (n.me || admin) ? (
      <button
        type="button"
        className="btn"
        style={{ ...SMALL, border: 0, fontWeight: 500, color: 'var(--muted, #55607f)' }}
        aria-label={`Take out: ${n.text}`}
        onClick={() => (readOnly() ? roToast() : sure ? void act('DELETE', `/api/projects/${pid}/notes/${n.id}`, undefined, 'Taken out of the journal') : setSure(true))}
      >
        {sure ? 'Press again' : 'Take out'}
      </button>
    ) : null;
  };
  const doing = (n: Note) => (
    <>
      <OpenIt n={n} />
      {can ? (
        <button type="button" className="btn" style={SMALL} onClick={() => close(pid, n, true)}>
          {n.kind === 'ticket' ? 'Close the ticket' : 'Done'}
        </button>
      ) : null}
      <Remove n={n} />
    </>
  );
  const Day = ({ t, children }: { t: string; children: ReactNode }) => (
    <section>
      <h3 style={{ margin: '0 0 2px', fontSize: 16, fontWeight: 650 }}>{t}</h3>
      <ol style={LIST}>{children}</ol>
    </section>
  );
  return (
    <section className="col gap-16 min-0" aria-label="Journal">
      <h2 className="h2">Journal</h2>
      {can ? <Compose pid={pid} /> : null}
      {!notes.length ? <p className="m-0 muted">Nothing yet. {can ? 'Write what you did, a ticket you opened, what works, what comes next.' : 'Its owner writes here what happens.'}</p> : null}
      {open.length ? (
        <Day t="Still open">
          {open.map((n) => (
            <Line key={n.id} n={n} sub={`${n.by}, ${n.kind === 'ticket' ? since(n.at) : `planned for ${(near(n.day) || dayName(n.day)).replace(/^Y/, 'y')}`}`}>
              {doing(n)}
            </Line>
          ))}
        </Day>
      ) : null}
      {group(
        plans.sort((a, b) => b.day.localeCompare(a.day) || a.at - b.at),
        (n) => n.day,
      ).map(({ k, xs }) => (
        <Day key={`p${k}`} t={k === now ? 'Planned today' : dayName(k)}>
          {xs.map((n) => (
            <Line key={n.id} n={n} sub={n.by}>
              {doing(n)}
            </Line>
          ))}
        </Day>
      ))}
      {group(seen, (n) => isoDay(when(n))).map(({ k, xs }) => (
        <Day key={k} t={dayName(k)}>
          {xs.map((n) => (
            <Line key={n.id} n={n} sub={`${n.closed ? n.closedBy : n.by}, ${moment(when(n)).split(', ').pop()}${n.kind === 'plan' ? ', as planned' : ''}`}>
              {n.closed && can && k === now ? (
                <button type="button" className="btn" style={SMALL} onClick={() => close(pid, n, false)}>
                  Open again
                </button>
              ) : null}
              <Remove n={n} />
            </Line>
          ))}
        </Day>
      ))}
      {!all.on && (past.length > SHOW || older) ? (
        <div>
          <button type="button" className="btn" onClick={() => void more()}>
            Show the {past.length - Math.min(SHOW, past.length) + older} older lines
          </button>
        </div>
      ) : null}
    </section>
  );
}

/** The last news and the marks on the card of a project. */
export function CardNews({ notes, done }: { notes: Note[]; done: boolean }) {
  const { last, tags } = marks(notes, done);
  return (
    <>
      {last ? (
        <span className="block fs-15 break" style={{ padding: '10px 12px', borderRadius: 10, background: 'var(--soft)' }}>
          <span style={{ display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
            <b className="w-600">{said(last)}:</b> {last.text}
          </span>
          <span className="block muted fs-14">{moment(when(last))}</span>
        </span>
      ) : null}
      {tags.length ? (
        <span className="row wrap gap-6">
          {tags.map((t) => (
            <span key={t.t} style={{ ...TAG(t.bg, t.fg), whiteSpace: 'normal' }}>
              {t.t}
            </span>
          ))}
        </span>
      ) : null}
    </>
  );
}

/** My day: what I wrote today in every project, what is open, and what comes next. */
export function MyDay({ projects }: { projects: (Mine & { id: string; can: boolean })[] }) {
  const d = myDay(projects),
    of = (p: string) => projects.find((x) => x.title === p);
  const Box = ({ t, none, xs, sub, right }: { t: string; none: string; xs: Row[]; sub: (r: Row) => string; right?: (r: Row) => ReactNode }) => (
    <section className="card min-0" style={{ padding: '18px 20px', gap: 8 }}>
      <h2 className="h2">
        {t}
        {xs.length ? `, ${xs.length}` : ''}
      </h2>
      {xs.length ? (
        <ol style={LIST}>
          {xs.map((r) => (
            <Line key={r.n.id} n={r.n} sub={sub(r)}>
              {right?.(r)}
            </Line>
          ))}
        </ol>
      ) : (
        <p className="m-0 muted">{none}</p>
      )}
    </section>
  );
  const empty = !d.done.length && !d.plans.length && !d.tickets.length;
  return (
    <>
      <div className="row wrap middle gap-12">
        <p className="muted m-0" style={{ flex: '1 1 300px', maxWidth: '80ch' }}>
          What you wrote today in every project, what is open, and what comes next. Copy it for your team or your manager.
        </p>
        <button type="button" className="btn" disabled={empty} onClick={() => copyText(asText(d), 'My day')}>
          Copy as text
        </button>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 340px), 1fr))', gap: 16, alignItems: 'start' }}>
        <Box t="Done today" none="Nothing written today. Open a project and write in its journal." xs={d.done} sub={(r) => `${r.p}, ${moment(when(r.n)).split(', ').pop()}`} />
        <Box
          t="Planned"
          none="Nothing planned in the next seven days."
          xs={d.plans}
          sub={(r) => `${dayName(r.n.day)}, ${r.p}`}
          right={(r) =>
            of(r.p)?.can ? (
              <button type="button" className="btn" style={SMALL} onClick={() => close(of(r.p)?.id || '', r.n, true)}>
                Done
              </button>
            ) : null
          }
        />
      </div>
      <Box t="Open tickets" none="No ticket is open in your projects." xs={d.tickets} sub={(r) => `${r.p}, ${since(r.n.at)}`} right={(r) => <OpenIt n={r.n} />} />
    </>
  );
}
