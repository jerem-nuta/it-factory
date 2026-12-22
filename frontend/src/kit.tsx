// 2.5a: the parts the pages made in React share: the colours, the dates and sizes in words, the cards, tables, fields, steps and checks.
// kit(ADMIN) gives them in the colours of Administration, kit(USER) in those of everyone's pages.
import React from 'react';
import type { JSX } from 'react';

export interface KitC {
  ink: string;
  muted: string;
  line: string;
  soft: string;
  btn: string;
  field: string;
  link: string;
  tint: string;
  blueBg: string;
  blue: string;
  blueLine: string;
  amberBg: string;
  amber: string;
  amberLine: string;
  okBg: string;
  ok: string;
  redBg: string;
  redInk: string;
  red: string;
}
export interface KitC2 {
  ink: string;
  muted: string;
  line: string;
  soft: string;
  btn: string;
  field: string;
  link: string;
  blueBg: string;
  blue: string;
  blueLine: string;
  amberBg: string;
  amber: string;
  amberLine: string;
  okBg: string;
  ok: string;
  redBg: string;
  redInk: string;
  red: string;
  tint: string;
}

const h = React.createElement;
// Administration: dark red.
export const ADMIN = {
  ink: '#2a1210',
  muted: '#6b5552',
  line: '#ecd9d7',
  soft: '#f8f0ef',
  btn: '#2a1210',
  field: '#a0827f',
  link: '#7a0f15',
  blueBg: '#e3e9ff',
  blue: '#1b2f8f',
  blueLine: '#b9c6f5',
  amberBg: '#fff1d6',
  amber: '#5c3b00',
  amberLine: '#e8b44a',
  okBg: '#d8f3e6',
  ok: '#07452f',
  redBg: '#fde0dd',
  redInk: '#8c0f16',
  red: '#b3261e',
  tint: '#fbf6f5',
};
// The pages of everyone: blue.
export const USER = {
  ...ADMIN,
  ink: '#101a3a',
  muted: '#55607f',
  line: '#dce1ee',
  soft: '#eef1f8',
  btn: '#2346e8',
  field: '#8a94b3',
  link: '#2346e8',
  tint: '#f6f8ff',
};
export const MONO = "'JetBrains Mono', Consolas, monospace";
export const GIB = 2 ** 30,
  TIB = 2 ** 40;
const ICON = {
  two: 'M3.2 19.5a5.8 5.8 0 0 1 11.6 0M15.6 5.2a3.3 3.3 0 0 1 0 6M17.4 14.2a5.8 5.8 0 0 1 3.4 5.3M12.3 8.2a3.3 3.3 0 1 1-6.6 0 3.3 3.3 0 0 1 6.6 0',
  names: 'M4 7V5h11v2M9.5 5v13M7 18h5M15 12h6M18 12v6M16.5 18h3',
  net: 'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4',
  disk: 'M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3M20 5.5c0 1.7-3.6 3-8 3s-8-1.3-8-3 3.6-3 8-3 8 1.3 8 3',
  shield: 'M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z',
  copies: 'M3 4h8v12H3zM13 8h8v12h-8zM7 19.5h4M11 19.5l-1.5-1.5M11 19.5l-1.5 1.5',
  enforce: 'M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6zM8.8 12.2l2.3 2.3 4.2-4.6',
  out: 'M13 5H6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h7M10 12h10.5M17 8.5l3.5 3.5-3.5 3.5',
  bin: 'M4 7h16M9 7V4h6v3M6.5 7l1 13h9l1-13M10 11v5M14 11v5',
  broom: 'M14.5 3l-3 8M7.5 10.5l8.5 3-2 7.5H4.5c1.6-2.6 2.4-6 3-10.5zM9.5 21l1-4M6.2 16.5h.01',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  warn: 'M12 4l9 16H3zM12 10v4M12 17h.01',
  x: 'M6 6l12 12M18 6L6 18',
  info: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 11v5M12 8h.01',
  ring: 'M12 3.5a8.5 8.5 0 0 1 8.5 8.5',
  undo: 'M9 7L4 12l5 5M4 12h10a6 6 0 0 1 6 6',
  lock: 'M6.5 11h11a1.5 1.5 0 0 1 1.5 1.5v6a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 18.5v-6A1.5 1.5 0 0 1 6.5 11M8 11V8a4 4 0 0 1 8 0v3',
};
export const icon = (n: string, size = 20, color = 'currentColor', sw = 1.8) => (
  <svg aria-hidden width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" style={{ flex: 'none' }}>
    <path d={(ICON as any)[n]} />
  </svg>
);
// 2.5d (Jerem, 18 December 19:43: "if it is inactive propose to delete things (globaly)"): what nothing uses, for admins. The page that shows
// it marks it Not used, and its Delete opens Clean up in IT operations with it ticked. The server decides again there.
export function useUnused(call: any, admin: boolean) {
  const [rows, set] = React.useState<any>([]);
  React.useEffect(() => {
    if (admin)
      call('GET', '/api/itops/unused').then(
        (d: any) => set(d.rows),
        () => null,
      );
  }, [call, admin]);
  return rows;
}
export const NotUsed = ({ rows, what, is }: { rows: any[]; what: any; is: any }) => {
  const mine = rows.filter((r: any) => r.what === what && is(r));
  return mine.length ? (
    <span style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginTop: 4, fontSize: 14, fontWeight: 400 }}>
      <span
        title={mine[0].why}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          minHeight: 24,
          padding: '0 9px',
          borderRadius: 999,
          background: '#fff4d6',
          color: '#7a4d00',
          fontSize: 13,
          fontWeight: 650,
        }}
      >
        Not used
      </span>
      <a
        href={'#Operations/clean/' + mine.map((r: any) => r.what + ':' + r.pc + ':' + r.id).join(',')}
        aria-label={'Delete ' + mine[0].name}
        title={mine[0].why}
        style={{ color: '#9b1219', fontWeight: 600 }}
      >
        Delete
      </a>
    </span>
  ) : null;
};
export const n_of = (n: number, one: string, many?: string) => Number(n).toLocaleString('en') + ' ' + (n === 1 ? one : many || one + 's');
export const words = (a: string[] | (string | 0 | undefined)[]) => (a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]);
export const size = (b: number) => (b == null ? '' : b >= TIB ? (b / TIB).toFixed(1) + ' TiB' : Math.round(b / GIB).toLocaleString('en') + ' GiB');
const hm = (t: Date) => String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0');
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const when = (iso: string, long?: boolean) => {
  const t = new Date(iso || '');
  if (!iso || isNaN(t as any)) return '';
  const now = new Date();
  if (t.toDateString() === now.toDateString()) return (long ? 'today ' : '') + hm(t);
  return t.getDate() + ' ' + MONTHS[t.getMonth()] + (long ? ' ' + hm(t) : '');
};

// 2.5c: a server whose certificate authority is not trusted yet: a link to the page that reads it there and trusts it
export const certLink = (err: string, url: string) =>
  /trusted CA|for another name/i.test(err || '') && url ? (
    <a href={'#CertAdmin/' + encodeURIComponent(url.trim().replace(/^https:\/\//, ''))} style={{ marginLeft: 8, color: 'inherit', fontWeight: 650 }}>
      Look at its certificates
    </a>
  ) : null;

const hms = (iso: string) => {
  const t = new Date(iso);
  return isNaN(t as any) ? '' : hm(t) + ':' + String(t.getSeconds()).padStart(2, '0');
};

const LONG = 200;
// the first lines of a long list, then the others by 200 or all at once. draw(lines) gives the table
export function Long({ rows, draw, btn, row, muted }: { rows: any; draw: any; btn: any; row: any; muted: any }) {
  const [n, setN] = React.useState(LONG);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, minWidth: 0 }}>
      {draw(rows.slice(0, n))}
      {rows.length > n
        ? row(
            10,
            <div role="status">{muted(n.toLocaleString('en') + ' of ' + rows.length.toLocaleString('en') + ' shown.')}</div>,
            btn('Show 200 more', () => setN(n + LONG), { small: true }),
            btn('Show all', () => setN(rows.length), { small: true }),
          )
        : null}
    </div>
  );
}

export function kit(C: KitC | KitC2) {
  const row = (gap: number, ...kids: any) => <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap }}>{kids}</div>;
  const TONE: any = { plain: [C.line, '#fff'], soft: [C.line, C.tint], blue: [C.blueLine, '#f3f6ff'], amber: [C.amberLine, '#fffaf0'], red: ['#e7a9a4', '#fff7f6'] };
  const card = (label: string, tone: string, ...kids: any) => (
    <section
      aria-label={label}
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 14,
        padding: 22,
        border: '1px solid ' + TONE[tone || 'plain'][0],
        borderRadius: 16,
        background: TONE[tone || 'plain'][1],
      }}
    >
      {kids}
    </section>
  );
  const h2 = (t: string) => <h2 style={{ margin: 0, fontSize: 20, fontWeight: 650, lineHeight: 1.3 }}>{t}</h2>;
  const numH2 = (n: number, t: string) =>
    row(
      12,
      <span
        aria-hidden
        style={{
          width: 30,
          height: 30,
          borderRadius: 999,
          background: C.ink,
          color: '#fff',
          fontSize: 15,
          fontWeight: 600,
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {n}
      </span>,
      h2(t),
    );
  const muted = (t: string, s?: number) => <p style={{ margin: 0, fontSize: s || 15, color: C.muted, maxWidth: '95ch' }}>{t}</p>;
  const sub = (t: string) => <span style={{ display: 'block', fontSize: 14, color: C.muted, fontWeight: 400 }}>{t}</span>;
  const mono = (t: string) => <span style={{ fontFamily: MONO, fontSize: 14 }}>{t}</span>;
  const CHIP: any = { ok: [C.okBg, C.ok], warn: [C.amberBg, C.amber], bad: [C.redBg, C.redInk], info: [C.blueBg, C.blue], grey: [C.soft, C.ink] };
  const chip = (t: string, kind?: string, ic?: string) => (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 6,
        minHeight: 26,
        padding: '0 10px',
        borderRadius: 999,
        fontSize: 14,
        fontWeight: 600,
        whiteSpace: 'nowrap',
        background: CHIP[kind || 'grey'][0],
        color: CHIP[kind || 'grey'][1],
      }}
    >
      {ic ? icon(ic, 16, CHIP[kind || 'grey'][1], 2) : null}
      {t}
    </span>
  );
  const two = (t?: string) => chip(t || 'Another admin approves', 'info', 'two');
  const LOOK = {
    plain: { border: '1px solid ' + C.line, background: '#fff', color: C.ink },
    primary: { border: '1px solid ' + C.btn, background: C.btn, color: '#fff' },
    stop: { border: '1px solid ' + C.red, background: C.red, color: '#fff' },
  };
  const btn = (t: string, f: (() => void) | (() => Promise<void>) | (() => string), o: any = {}) => (
    <button
      type="button"
      onClick={f}
      disabled={!!o.off}
      aria-label={o.aria}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 8,
        minHeight: 44,
        padding: '0 ' + (o.small ? 14 : 20) + 'px',
        borderRadius: 12,
        font: 'inherit',
        fontSize: o.small ? 15 : 16,
        fontWeight: 600,
        cursor: 'pointer',
        opacity: o.off ? 0.55 : 1,
        ...(LOOK as any)[o.look || 'plain'],
      }}
    >
      {o.ic ? icon(o.ic, 18, 'currentColor', 2) : null}
      {t}
    </button>
  );
  const BOX = {
    width: '100%',
    minHeight: 46,
    boxSizing: 'border-box',
    padding: '0 14px',
    font: 'inherit',
    fontWeight: 400,
    color: C.ink,
    background: '#fff',
    border: '1px solid ' + C.field,
    borderRadius: 12,
  };
  const label = (t: string, el: React.JSX.Element, hint?: string | JSX.Element, basis?: number) => (
    <label style={{ display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 ' + (basis || 220) + 'px', minWidth: 0, fontWeight: 600 }}>
      {t}
      {el}
      {hint ? <span style={{ fontSize: 14, color: C.muted, fontWeight: 400 }}>{hint}</span> : null}
    </label>
  );
  const text = (v: string, set: (a: string) => void, o: { aria?: string; ph?: string; small?: boolean; mono?: boolean; w?: number } = {}) => (
    <input
      type="text"
      value={v}
      onChange={(e) => set(e.target.value)}
      aria-label={o.aria}
      placeholder={o.ph}
      autoComplete="off"
      spellCheck={false}
      style={{ ...BOX, ...(o.mono ? { fontFamily: MONO, fontSize: 15 } : {}), ...(o.small ? { minHeight: 44, padding: '0 10px', minWidth: o.w || 110 } : {}) } as any}
    />
  );
  const pick = (v: string, set: (a: string) => void, opts: string[][] | (string | number)[][], o: { aria?: string; small?: boolean; bold?: boolean } = {}) => (
    <select
      value={v}
      onChange={(e) => set(e.target.value)}
      aria-label={o.aria}
      disabled={!!(o as any).off}
      style={{ ...BOX, ...(o.small ? { minHeight: 44, padding: '0 10px', fontSize: 15, fontWeight: o.bold ? 600 : 400, minWidth: 96 } : {}) } as any}
    >
      {opts.map(([k, t]: any) => (
        <option key={k} value={k}>
          {t}
        </option>
      ))}
    </select>
  );
  const box = (on: boolean, set: (a: boolean) => void, aria: undefined | string, off?: boolean) => (
    <input
      type="checkbox"
      checked={!!on}
      disabled={!!off}
      onChange={(e) => set(e.target.checked)}
      aria-label={aria}
      style={{ width: 20, height: 20, margin: '2px 0 0', flex: 'none', accentColor: C.btn }}
    />
  );
  const tick = (t: string, on: boolean, set: React.Dispatch<React.SetStateAction<boolean>> | ((v: boolean) => void), hint?: string, off?: any) => (
    <label style={{ display: 'flex', gap: 10, alignItems: 'flex-start', minHeight: 28 }}>
      {box(on, set, undefined, off)}
      <span>
        {t}
        {hint ? sub(hint) : null}
      </span>
    </label>
  );
  const radio = (name: string, t: string, hint: string, on: boolean, set: () => void) => (
    <label
      style={{
        flex: '1 1 280px',
        minWidth: 0,
        boxSizing: 'border-box',
        display: 'flex',
        gap: 10,
        alignItems: 'flex-start',
        padding: '14px 16px',
        borderRadius: 12,
        border: (on ? 2 : 1) + 'px solid ' + (on ? C.btn : C.line),
        background: on ? C.tint : '#fff',
      }}
    >
      <input type="radio" name={name} checked={on} onChange={set} style={{ width: 20, height: 20, margin: '2px 0 0', flex: 'none', accentColor: C.btn }} />
      <span>
        <b style={{ fontWeight: 600 }}>{t}</b>
        {hint ? <span style={{ display: 'block', fontSize: 15, color: C.muted }}>{hint}</span> : null}
      </span>
    </label>
  );
  const twoWay = (name: string, opts: string[][], v: string, set: (a: string) => void) => (
    <div role="group" aria-label={name} style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 2, padding: 3, borderRadius: 12, background: C.soft }}>
      {opts.map(([k, t]) => (
        <button
          key={k}
          type="button"
          aria-pressed={v === k}
          onClick={() => set(k)}
          style={{
            flex: '1 1 auto',
            minHeight: 44,
            padding: '0 12px',
            borderRadius: 9,
            border: 0,
            font: 'inherit',
            fontSize: 15,
            whiteSpace: 'nowrap',
            cursor: 'pointer',
            fontWeight: v === k ? 600 : 500,
            color: v === k ? '#fff' : C.ink,
            background: v === k ? C.ink : 'transparent',
          }}
        >
          {t}
        </button>
      ))}
    </div>
  );
  // 2.5d: a long table shows its first lines, how many there are, and the others when asked: nothing is left out without saying it
  // most: the lines shown at once, for a list that says itself how many are left
  const table = (aria: string, cols: (string | number)[][] | ((string | number)[] | (number | React.JSX.Element)[])[], rows: { cells: string[] }[], min: number, most = LONG) =>
    rows.length > most ? <Long rows={rows} draw={(some: any) => lines(aria, cols, some, min)} btn={btn} row={row} muted={muted} /> : lines(aria, cols, rows, min);
  const lines = (aria: any, cols: (string | number)[][] | ((string | number)[] | (number | JSX.Element)[])[], rows: any, min: number) => (
    <div style={{ overflowX: 'auto', border: '1px solid ' + C.line, borderRadius: 14 }}>
      <table aria-label={aria} style={{ width: '100%', minWidth: min || 720, borderCollapse: 'separate', borderSpacing: 0, fontSize: 15, lineHeight: '21px' }}>
        <thead>
          <tr>
            {cols.map(([t, w], i) => (
              <th
                key={i}
                scope="col"
                style={{
                  width: w ? w + '%' : undefined,
                  padding: 12,
                  textAlign: 'left',
                  verticalAlign: 'bottom',
                  fontSize: 14,
                  fontWeight: 600,
                  color: C.muted,
                  background: C.soft,
                  borderBottom: '1px solid ' + C.line,
                }}
              >
                {t || <span style={{ fontSize: 0 }}>Choose</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r: any, i: number) => (
            <tr key={r.key || i}>
              {r.cells.map((c: any, k: number) =>
                h(
                  k === (r.name || 0) ? 'th' : 'td',
                  {
                    key: k,
                    ...(k === (r.name || 0) ? { scope: 'row' } : {}),
                    style: {
                      padding: 12,
                      textAlign: 'left',
                      verticalAlign: 'top',
                      fontWeight: k === (r.name || 0) ? 600 : 400,
                      borderBottom: i === rows.length - 1 ? 0 : '1px solid ' + C.line,
                      overflowWrap: 'anywhere',
                    },
                  },
                  c,
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  const MARK: any = { ok: ['check', '#0b7a4b'], warn: ['warn', '#8a5a00'], bad: ['x', C.red], info: ['info', C.ink] };
  const Checks = ({ rows }: { rows: any }) => (
    <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10, fontSize: 15 }}>
      {rows.map(([k, t]: any, i: number) => (
        <li key={i} style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
          <span style={{ paddingTop: 2 }}>{icon(MARK[k][0], 19, MARK[k][1], 2.2)}</span>
          <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>{t}</span>
        </li>
      ))}
    </ul>
  );
  const ST = {
    done: [C.okBg, C.ok, 'check'],
    exists: [C.okBg, C.ok, 'check'],
    later: [C.amberBg, C.amber, 'warn'],
    failed: [C.redBg, C.redInk, 'x'],
    run: [C.ink, '#fff', 'ring'],
    wait: [C.blueBg, C.blue, 'two'],
  };
  const Steps = ({ rows, state, waits }: { rows: any; state?: any; waits?: any }) => {
    const first = state ? rows.findIndex((s: any) => !['done', 'exists', 'later'].includes(s.state)) : -1;
    return (
      <ol style={{ listStyle: 'none', margin: 0, padding: 0 }}>
        {rows.map((s: any, i: number) => {
          const k = state ? (s.left ? 'failed' : s.state || (waits && s.gate ? 'wait' : '')) : '', // left, 2.6b: a step of Clean up that failed while the others went on
            look = (ST as any)[k] || [C.soft, C.ink, ''];
          const right = !state
            ? s.gate
              ? two()
              : null
            : k === 'wait'
              ? two(i === first ? 'Waiting for an admin' : 'Another admin approves')
              : k === 'run'
                ? 'Running'
                : k === 'exists'
                  ? muted('Not needed', 14)
                  : s.left
                    ? chip('Failed', 'bad')
                    : k === 'later'
                      ? chip('Later', 'warn')
                      : s.at && k
                        ? mono(hms(s.at))
                        : null;
          return (
            <li
              key={i}
              style={{
                borderTop: i ? '1px solid ' + C.line : 0,
                display: 'flex',
                flexWrap: 'wrap',
                gap: '6px 14px',
                alignItems: 'flex-start',
                padding: '12px 0',
              }}
            >
              <span
                style={{
                  width: 28,
                  height: 28,
                  flex: 'none',
                  borderRadius: 999,
                  background: look[0],
                  color: look[1],
                  fontSize: 14,
                  fontWeight: 600,
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                {look[2] ? icon(look[2], 16, look[1], 2.4) : i + 1}
              </span>
              <span style={{ flex: '1 1 210px', minWidth: 0 }}>
                <span style={{ display: 'block', fontWeight: 600, overflowWrap: 'anywhere' }}>{s.title}</span>
                <span style={{ display: 'block', fontSize: 15, color: C.muted, overflowWrap: 'anywhere' }}>{s.detail}</span>
                {s.note ? <span style={{ display: 'block', fontSize: 15, color: k === 'failed' ? C.redInk : C.ink, overflowWrap: 'anywhere' }}>{s.note}</span> : null}
              </span>
              <span style={{ flex: 'none', display: 'inline-flex', alignItems: 'center', minHeight: 28 }}>{right}</span>
            </li>
          );
        })}
      </ol>
    );
  };
  const cols2 = (a: number, b: number, left: React.JSX.Element, right: React.JSX.Element) => (
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-start', gap: 18 }}>
      <div style={{ flex: a + ' 1 380px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 18 }}>{left}</div>
      <div style={{ flex: b + ' 1 320px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 18 }}>{right}</div>
    </div>
  );
  const head = (title: string, t: string, right?: React.JSX.Element | null, tags?: React.JSX.Element) => (
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-start', gap: 16 }}>
      <div style={{ flex: '1 1 420px' }}>
        {row(12, <h1 style={{ margin: 0, fontSize: 32, fontWeight: 700, lineHeight: 1.15, letterSpacing: '-0.02em' }}>{title}</h1>, tags || null)}
        <p style={{ margin: '6px 0 0', color: C.muted, maxWidth: 780 }}>{t}</p>
      </div>
      {right || null}
    </div>
  );
  const tabs = (aria: string, opts: string[][], on: string) => (
    <nav aria-label={aria} style={{ display: 'flex', flexWrap: 'wrap', gap: 4, padding: 4, borderRadius: 14, background: C.soft, alignSelf: 'flex-start' }}>
      {opts.map(([k, t, href]) => (
        <a
          key={k}
          href={href}
          aria-current={k === on ? 'page' : undefined}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            minHeight: 44,
            padding: '0 16px',
            borderRadius: 10,
            color: C.ink,
            textDecoration: 'none',
            fontWeight: k === on ? 600 : 500,
            background: k === on ? '#fff' : 'transparent',
            boxShadow: k === on ? '0 1px 2px rgba(0,0,0,0.16)' : 'none',
          }}
        >
          {t}
        </a>
      ))}
    </nav>
  );
  const bad = (t: string) => (
    <p role="alert" style={{ margin: 0, padding: '12px 14px', borderRadius: 12, background: C.redBg, color: C.redInk, fontSize: 15 }}>
      {t}
    </p>
  );
  const wait = (t?: string) => (
    <p role="status" style={{ margin: 0, color: C.muted }}>
      {t || 'Reading…'}
    </p>
  );
  return {
    BOX,
    Checks,
    Steps,
    bad,
    box,
    btn,
    card,
    chip,
    cols2,
    h2,
    head,
    label,
    mono,
    muted,
    numH2,
    pick,
    radio,
    row,
    sub,
    table,
    tabs,
    text,
    tick,
    two,
    twoWay,
    wait,
  };
}
