// 2.7c: the charts of live monitoring: one measure each, one line, its limit dotted. The numbers are under the pointer, under the arrows of the
// keyboard, and in a table. Drawn by hand: nothing is fetched, and no library is needed.
import { useId, useState } from 'react';
import { TABLE, TD, TH } from './core/library';
import { type Series, show } from './core/live';

const H = 132;
const hour = (t: number, long: boolean) => new Date(t).toLocaleString('en-GB', long ? { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' } : { hour: '2-digit', minute: '2-digit' });

/** The parts of a line: it is cut where nothing was read for a while. */
export const parts = (pts: [number, number | null][]): [number, number][][] => {
  const gaps = pts
      .slice(1)
      .map((p, i) => p[0] - pts[i][0])
      .sort((a, b) => a - b),
    usual = gaps[Math.floor(gaps.length / 2)] || 0,
    out: [number, number][][] = [];
  let last = -Infinity;
  for (const [t, v] of pts) {
    if (v === null) continue;
    if (!out.length || t - last > usual * 3.5) out.push([]);
    out[out.length - 1].push([t, v]);
    last = t;
  }
  return out;
};

/** The top of the axis: 100 % for a share, else a little above the highest point and the limit. */
export const top = (k: string, values: number[], limit?: number): number => (['cpu', 'mem', 'sto', 'pct'].includes(k) ? 1000 : Math.max(1, ...values, limit || 0) * 1.15);

export function Chart({ s, k, from, to, limit, level, height = H }: { s: Series; k: string; from: number; to: number; limit?: number; level?: string; height?: number }) {
  const [on, setOn] = useState<number | null>(null),
    says = useId(),
    i = s.f.indexOf(k) + 1,
    pts = s.p.map((p) => [p[0] as number, p[i]] as [number, number | null]),
    here = pts.filter((p): p is [number, number] => p[1] !== null),
    max = top(
      k,
      here.map((p) => p[1]),
      limit,
    ),
    x = (t: number) => ((t - from) / (to - from)) * 1000,
    y = (v: number) => height - (Math.min(v, max) / max) * (height - 6),
    long = to - from > 864e5 * 1.5,
    ink = level === 'crit' ? '#a3141b' : level === 'warn' ? '#a85f00' : '#2346e8';
  if (!here.length)
    return (
      <p className="muted m-0 fs-14" style={{ height, display: 'flex', alignItems: 'center' }}>
        Nothing was read in this time.
      </p>
    );
  const near = (part: number) => {
    const t = from + part * (to - from);
    let best = 0;
    here.forEach((p, n) => Math.abs(p[0] - t) < Math.abs(here[best][0] - t) && (best = n));
    setOn(best);
  };
  const p = on === null ? null : here[Math.min(on, here.length - 1)];
  return (
    <div className="col gap-4 min-0">
      <div
        role="img"
        aria-label={`From ${hour(from, long)} to ${hour(to, long)}: ${show[k](Math.min(...here.map((q) => q[1])))} to ${show[k](Math.max(...here.map((q) => q[1])))}, now ${show[k](here[here.length - 1][1])}`}
        aria-describedby={says}
        tabIndex={0}
        style={{ position: 'relative', height, touchAction: 'pan-y' }}
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          near((e.clientX - r.left) / r.width);
        }}
        onPointerLeave={() => setOn(null)}
        onBlur={() => setOn(null)}
        onKeyDown={(e) => {
          const step = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
          if (!step) return;
          e.preventDefault();
          setOn(Math.max(0, Math.min(here.length - 1, (on === null ? here.length : on) + step)));
        }}
      >
        <svg aria-hidden width="100%" height={height} viewBox={`0 0 1000 ${height}`} preserveAspectRatio="none" style={{ display: 'block', overflow: 'visible' }}>
          <line x1={0} x2={1000} y1={height} y2={height} stroke="#dce1ee" strokeWidth={1} vectorEffect="non-scaling-stroke" />
          {limit && limit <= max ? <line x1={0} x2={1000} y1={y(limit)} y2={y(limit)} stroke="#b9802f" strokeWidth={1} strokeDasharray="4 5" vectorEffect="non-scaling-stroke" /> : null}
          {parts(pts).map((part) =>
            part.length > 1 ? (
              <polyline
                key={part[0][0]}
                points={part.map(([t, v]) => `${x(t).toFixed(1)},${y(v).toFixed(1)}`).join(' ')}
                fill="none"
                stroke={ink}
                strokeWidth={2}
                strokeLinejoin="round"
                strokeLinecap="round"
                vectorEffect="non-scaling-stroke"
              />
            ) : null,
          )}
        </svg>
        {parts(pts)
          .filter((part) => part.length === 1)
          .map(([[t, v]]) => (
            <span key={t} aria-hidden style={{ position: 'absolute', left: `calc(${x(t) / 10}% - 4px)`, top: y(v) - 4, width: 8, height: 8, borderRadius: 4, background: ink }} />
          ))}
        {limit && limit <= max ? (
          <span aria-hidden style={{ fontSize: 12, position: 'absolute', right: 0, top: Math.max(0, y(limit) - 18), color: '#7a5200', background: 'rgba(255,255,255,.8)', padding: '0 2px' }}>
            {show[k](limit)}
          </span>
        ) : null}
        {p ? (
          <>
            <span aria-hidden style={{ position: 'absolute', left: `${x(p[0]) / 10}%`, top: 0, height, width: 1, background: '#8a94b3' }} />
            <span
              aria-hidden
              style={{
                position: 'absolute',
                left: `calc(${x(p[0]) / 10}% - 5px)`,
                top: y(p[1]) - 5,
                width: 10,
                height: 10,
                borderRadius: 5,
                background: ink,
                border: '2px solid #fff',
                boxSizing: 'border-box',
              }}
            />
            <span
              style={{
                fontSize: 13,
                position: 'absolute',
                top: -6,
                ...(x(p[0]) > 500 ? { right: `calc(${100 - x(p[0]) / 10}% + 10px)` } : { left: `calc(${x(p[0]) / 10}% + 10px)` }),
                padding: '5px 9px',
                borderRadius: 9,
                background: '#101a3a',
                color: '#fff',
                whiteSpace: 'nowrap',
                pointerEvents: 'none',
              }}
            >
              <b>{show[k](p[1])}</b> {hour(p[0], long)}
            </span>
          </>
        ) : null}
      </div>
      <div className="row between muted" style={{ fontSize: 12 }} aria-hidden>
        <span>{hour(from, long)}</span>
        <span>{hour((from + to) / 2, long)}</span>
        <span>{hour(to, long)}</span>
      </div>
      <span id={says} role="status" className="sr-only">
        {p ? `${show[k](p[1])}, ${hour(p[0], long)}` : 'The arrows left and right read the numbers one by one.'}
      </span>
    </div>
  );
}

/** The same numbers as a table, the newest first. */
export function Numbers({ s, names }: { s: Series; names: Record<string, string> }) {
  const cols = s.f.filter((k) => names[k] && s.p.some((p) => p[s.f.indexOf(k) + 1] !== null)),
    rows = s.p.slice(-200).reverse();
  return (
    <div tabIndex={0} role="region" aria-label="The numbers" style={{ overflow: 'auto', maxHeight: 420, border: '1px solid var(--line)', borderRadius: 16 }}>
      <table style={{ ...TABLE, minWidth: 120 * (cols.length + 1) }}>
        <thead>
          <tr>
            {['At', ...cols.map((k) => names[k])].map((t) => (
              <th key={t} scope="col" className="muted w-500" style={TH}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((p) => (
            <tr key={p[0]} style={{ borderTop: '1px solid var(--line)' }}>
              <th scope="row" className="w-500" style={{ ...TD, padding: '6px 12px', textAlign: 'left' }}>
                {hour(p[0] as number, true)}
              </th>
              {cols.map((k) => (
                <td key={k} style={{ ...TD, padding: '6px 12px', fontVariantNumeric: 'tabular-nums' }}>
                  {show[k](p[s.f.indexOf(k) + 1])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
