import type { ChangeEvent, KeyboardEvent } from 'react';

export interface WithCalendar {
  state: any;
  setState(o: object): void;
}
// ---------- base
// ---------- teams, approvals, projects: the server decides, these only say it in words
export const HOURS = [
  [1, '1 hour'],
  [4, '4 hours'],
  [8, '8 hours'],
  [24, '1 day'],
  [168, '1 week'],
];

export const howLong = (n: number): string => (HOURS.find((x) => x[0] === n) || [0, n + ' hours'])[1] as any;

export const clock = (ms: number): string => {
  const d = new Date(ms),
    at = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === new Date().toDateString() ? at : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' }) + ', ' + at;
};

export const sinceWhen = (ms: number): string => (new Date(ms).toDateString() === new Date().toDateString() ? 'at ' : 'on ') + clock(ms);

export const DAY = 864e5,
  day0 = () => {
    const d = new Date();
    d.setHours(12, 0, 0, 0);
    return d.getTime();
  },
  dayN = (n: number): number => day0() + n * DAY;

export const fromIso = (s?: string | null): number => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s || '')) return NaN;
  const [y, m, d] = s!.split('-').map(Number);
  return new Date(y, m - 1, d, 12).getTime();
};

export const isoDay = (ms: number): string => {
  const d = new Date(ms);
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
};

export const dateText = (ms: number): string => {
  const d = new Date(ms);
  return String(d.getMonth() + 1).padStart(2, '0') + '/' + String(d.getDate()).padStart(2, '0') + '/' + d.getFullYear();
};
// MM/DD/YYYY in Projects
export const isoText = (s?: string | null): string => dateText(fromIso(s));

// ---------- dates written MM/DD/YYYY, picked in a calendar of our own (the browser's date field follows the browser's language)
export const mdy = dateText;

export const fromMdy = (t?: string | null): number => {
  const m: any = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec((t || '').trim());
  if (!m) return NaN;
  const d = new Date(+m[3], m[1] - 1, +m[2], 12);
  return d.getMonth() === m[1] - 1 && d.getDate() === +m[2] ? d.getTime() : NaN;
};

export const WEEK = [
  ['Su', 'Sunday'],
  ['Mo', 'Monday'],
  ['Tu', 'Tuesday'],
  ['We', 'Wednesday'],
  ['Th', 'Thursday'],
  ['Fr', 'Friday'],
  ['Sa', 'Saturday'],
];

// One date field. The page keeps, in its state: cal (the field whose calendar is open), calM (a day of the month shown), typed (what was typed, by field).
export function dateField(comp: WithCalendar, key: string, label: string, iso: string, pick: (iso: string) => void) {
  const s = comp.state,
    ms = fromIso(iso),
    open = s.cal === key,
    typed = s.typed?.[key],
    text = typed !== undefined ? typed : isNaN(ms) ? '' : mdy(ms);
  const err = typed !== undefined && typed.trim() && isNaN(fromMdy(typed)) ? 'Enter the date as MM/DD/YYYY, such as ' + mdy(dayN(7)) + '.' : '';
  const forget = () => {
    const o = { ...(s.typed || {}) };
    delete o[key];
    return o;
  };
  const choose = (v: number) => {
    pick(isoDay(v));
    comp.setState({ cal: null, typed: forget() });
  };
  const shown = new Date(open && s.calM ? s.calM : isNaN(ms) ? Date.now() : ms),
    y = shown.getFullYear(),
    m = shown.getMonth(),
    first = new Date(y, m, 1, 12),
    weeks = [];
  const move = (n: number) => comp.setState({ calM: new Date(y, m + n, 1, 12).getTime() });
  for (let w = 0, d = new Date(y, m, 1 - first.getDay(), 12); w === 0 || d.getMonth() === m; w++) {
    const days = [];
    for (let i = 0; i < 7; i++, d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1, 12)) {
      const v = d.getTime(),
        on = isoDay(v) === iso,
        now = isoDay(v) === isoDay(Date.now()),
        inM = d.getMonth() === m;
      days.push({
        n: d.getDate(),
        on,
        label: d.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }) + (now ? ', today' : ''),
        pick: () => choose(v),
        bg: on ? '#2346e8' : 'transparent',
        fg: on ? '#ffffff' : inM ? '#101a3a' : '#8a94b3',
        fw: on || now ? 700 : 400,
        bd: now && !on ? '2px solid #2346e8' : '0',
      });
    }
    weeks.push({ days });
  }
  return {
    id: 'dt-' + key,
    label,
    text,
    err,
    open,
    calLabel: (open ? 'Close the calendar for ' : 'Open the calendar for ') + label.toLowerCase(),
    onText: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
      const v = e.target.value.slice(0, 10),
        n = fromMdy(v);
      if (!isNaN(n)) pick(isoDay(n));
      comp.setState({ typed: { ...(s.typed || {}), [key]: v } });
    },
    toggle: () => comp.setState({ cal: open ? null : key, calM: isNaN(ms) ? Date.now() : ms }),
    key: (e: KeyboardEvent<HTMLInputElement>) => {
      if (e.key === 'Escape') comp.setState({ cal: null });
    },
    month: first.toLocaleDateString('en-US', { month: 'long', year: 'numeric' }),
    prev: () => move(-1),
    next: () => move(1),
    today: () => choose(dayN(0)),
    heads: WEEK.map(([sh, long]) => ({ short: sh, long })),
    weeks,
  };
}

export const endText = (u?: string | null): string => (u ? 'Expected back ' + new Date(u).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) + '.' : '');

export const moment_ = (iso: string): string => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });

export const adMs = (x?: string | null): number => (x && x.length > 10 ? new Date(x).getTime() : fromIso(x));
// a date and time from AD, or a day
export const adDate = (x?: string | null): string => dateText(adMs(x));

export const daysUntil = (iso?: string | null): number => Math.ceil((adMs(iso) - Date.now()) / 86400000);

export const agoText = (iso?: string | null): string => {
  if (!iso) return 'Never';
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 6e4);
  return m < 1
    ? 'Just now'
    : m < 60
      ? m + ' minute' + (m > 1 ? 's' : '') + ' ago'
      : m < 1440
        ? Math.round(m / 60) + ' hour' + (Math.round(m / 60) > 1 ? 's' : '') + ' ago'
        : new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
};

export const demWhen = (ms: number): string => {
  const d = new Date(ms);
  return dateText(ms) + ' ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
};
