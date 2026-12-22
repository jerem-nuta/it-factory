// 2.6k: the journal of a project, in words (itfactory/routes/journal.py).
import { isoDay, fromIso, DAY } from './dates';

export type NoteKind = 'done' | 'ticket' | 'works' | 'problem' | 'plan';
export interface Note {
  id: string;
  at: number;
  by: string;
  me: boolean;
  kind: NoteKind;
  text: string;
  party: string;
  num: string;
  url: string;
  day: string;
  closed: number;
  closedBy: string;
  closedMe: boolean;
}
export interface NoteForm {
  kind: string;
  text: string;
  party?: string;
  num?: string;
  url?: string;
  day?: string;
}
export const KIND: Record<NoteKind, { name: string; bg: string; fg: string; ask: string }> = {
  done: { name: 'Done', bg: '#e6eaf3', fg: '#2b3757', ask: 'What did you do today?' },
  ticket: { name: 'Ticket', bg: '#fff0bf', fg: '#5a3d00', ask: 'What is the ticket about?' },
  works: { name: 'It works', bg: '#e0f3e8', fg: '#14532d', ask: 'What works now?' },
  problem: { name: 'Problem', bg: '#fde3e1', fg: '#8a1c14', ask: 'What does not work?' },
  plan: { name: 'Planned', bg: '#e3e9ff', fg: '#1c3bb8', ask: 'What do you plan to do?' },
};
export const isOpen = (n: Note) => (n.kind === 'ticket' || n.kind === 'plan') && !n.closed;
/** The moment a line counts for: a ticket or a planned line, once closed, is news of that day. */
export const when = (n: Note) => n.closed || n.at;
const at = (ms: number) => new Date(ms).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
const gap = (iso: string, now: number) => Math.round((fromIso(iso) - fromIso(isoDay(now))) / DAY);
const long = (iso: string, now: number) =>
  new Date(fromIso(iso)).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', ...(iso.slice(0, 4) === isoDay(now).slice(0, 4) || Math.abs(gap(iso, now)) < 60 ? {} : { year: 'numeric' }) });
/** Today, tomorrow, yesterday, or the day of the week in the coming six days. */
export const near = (iso: string, now = Date.now()): string => {
  const d = gap(iso, now);
  return d === 0 ? 'Today' : d === 1 ? 'Tomorrow' : d === -1 ? 'Yesterday' : d > 1 && d < 7 ? new Date(fromIso(iso)).toLocaleDateString('en-GB', { weekday: 'long' }) : '';
};
export const dayName = (iso: string, now = Date.now()): string => (near(iso, now) ? near(iso, now) + ', ' : '') + long(iso, now);
export const moment = (ms: number, now = Date.now()): string => (near(isoDay(ms), now) || long(isoDay(ms), now)) + ', ' + at(ms);
export const since = (ms: number, now = Date.now()): string => {
  const d = -gap(isoDay(ms), now);
  return d <= 0 ? 'open since today' : d === 1 ? 'open since yesterday' : `open for ${d} days`;
};
/** What a line says, with its kind in front, for the cards and the copied text. */
export const said = (n: Note): string => (n.kind === 'ticket' && n.closed ? 'Ticket closed' : n.kind === 'plan' && n.closed ? 'Done' : KIND[n.kind].name);
export const newest = (xs: Note[]): Note | undefined => xs.filter((n) => n.kind !== 'plan' || n.closed).sort((a, b) => when(b) - when(a))[0];
export const things = (n: number) => n + (n === 1 ? ' thing' : ' things');

export interface Marks {
  last: Note | undefined;
  tags: { t: string; bg: string; fg: string }[];
}
/** What the card of a project says: its last news, the tickets open and with whom, what comes tomorrow, and a silence of more than a week. */
export function marks(xs: Note[], done: boolean, now = Date.now()): Marks {
  const last = newest(xs),
    tickets = xs.filter((n) => n.kind === 'ticket' && !n.closed),
    plans = xs.filter((n) => n.kind === 'plan' && !n.closed),
    tags: Marks['tags'] = [];
  const on = (d: number) => plans.filter((n) => gap(n.day, now) === d).length,
    late = plans.filter((n) => gap(n.day, now) < 0).length,
    quiet = last ? -gap(isoDay(when(last)), now) : 0;
  if (tickets.length)
    tags.push({
      t: `${tickets.length} ${tickets.length === 1 ? 'ticket' : 'tickets'} open, ${[...new Set(tickets.map((n) => n.party))].slice(0, 2).join(' and ')}`,
      bg: KIND.ticket.bg,
      fg: KIND.ticket.fg,
    });
  if (on(0)) tags.push({ t: `${things(on(0))} today`, bg: KIND.plan.bg, fg: KIND.plan.fg });
  if (on(1)) tags.push({ t: `${things(on(1))} tomorrow`, bg: KIND.plan.bg, fg: KIND.plan.fg });
  if (late) tags.push({ t: `${things(late)} planned, not done`, bg: KIND.problem.bg, fg: KIND.problem.fg });
  if (!done && quiet > 7) tags.push({ t: `No news for ${quiet} days`, bg: KIND.problem.bg, fg: KIND.problem.fg });
  return { last, tags };
}

export interface Mine {
  title: string;
  notes: Note[];
  mine: boolean;
}
export interface Row {
  p: string;
  n: Note;
}
/** My day, in every project: what I wrote or finished today; what is planned and the tickets, when they are mine or in a project of mine. */
export function myDay(projects: Mine[], now = Date.now()): { done: Row[]; plans: Row[]; tickets: Row[] } {
  const all = projects.flatMap((p) => p.notes.map((n) => ({ p: p.title, n, mine: p.mine }))),
    today = isoDay(now);
  return {
    done: all.filter(({ n }) => (n.closed ? n.closedMe && isoDay(n.closed) === today : n.me && n.kind !== 'plan' && isoDay(n.at) === today)).sort((a, b) => when(b.n) - when(a.n)),
    plans: all.filter(({ n, mine }) => n.kind === 'plan' && !n.closed && (n.me || mine) && gap(n.day, now) <= 7).sort((a, b) => a.n.day.localeCompare(b.n.day) || a.n.at - b.n.at),
    tickets: all.filter(({ n, mine }) => n.kind === 'ticket' && !n.closed && (n.me || mine)).sort((a, b) => a.n.at - b.n.at),
  };
}
const withWhom = (n: Note) => (n.kind === 'ticket' ? ` ${n.party}${n.num ? `, number ${n.num}` : ''}.` : '');
const dot = (t: string) => (/[.!?]$/.test(t) ? t : t + '.');
/** My day, to paste in a message. */
export function asText(d: ReturnType<typeof myDay>, now = Date.now()): string {
  const part = (t: string, xs: string[]) => (xs.length ? `\n${t}\n${xs.map((x) => `- ${x}`).join('\n')}\n` : '');
  return (
    `${new Date(now).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).replace(',', '')}\n` +
    part(
      'Done today',
      d.done.map(({ p, n }) => `${p}. ${said(n)}: ${dot(n.text)}${withWhom(n)}`),
    ) +
    part(
      'Planned',
      d.plans.map(({ p, n }) => `${dayName(n.day, now)}, ${p}: ${dot(n.text)}`),
    ) +
    part(
      'Open tickets',
      d.tickets.map(({ p, n }) => `${p}: ${dot(n.text)}${withWhom(n)} ${since(n.at, now).replace(/^o/, 'O')}.`),
    )
  );
}
