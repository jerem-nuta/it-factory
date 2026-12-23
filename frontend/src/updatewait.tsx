import { useState } from 'react';

// 2.7b (Jerem, 23 December 2026, 21:19): "add to queue to avoid kill a task running". What runs now, and what to do with the update.
export interface Busy {
  what: string;
  title: string;
  pct: number | null;
  left: number | null;
  server: string;
}
const time = (s: number) => (s < 90 ? `${Math.max(1, Math.round(s))} s left` : s < 5400 ? `${Math.round(s / 60)} min left` : `${Math.round(s / 3600)} h left`);

function BusyList({ busy }: { busy: Busy[] }) {
  return (
    <ul aria-label="What runs now" className="m-0 col gap-8" style={{ padding: 0, listStyle: 'none' }}>
      {busy.map((b, i) => (
        <li key={i} className="row wrap top gap-10 fs-15">
          <span style={{ flex: '1 1 240px' }}>
            <span className="block w-600 break">{b.title}</span>
            <span className="block muted fs-14">{b.what}</span>
          </span>
          <span className="muted nowrap">{[b.pct === null ? '' : `${b.pct} %`, b.left ? time(b.left) : ''].filter(Boolean).join(', ') || 'Running'}</span>
        </li>
      ))}
    </ul>
  );
}

/** Before an install: something runs. */
export function Choice({ ver, busy, go, cancel }: { ver: string; busy: Busy[]; go: (when: string) => void; cancel: () => void }) {
  return (
    <div role="group" aria-label="Something is running" className="col gap-14" style={{ padding: '16px 18px', borderRadius: 14, border: '1px solid var(--line)' }}>
      <b>{busy.length === 1 ? 'One task is running. An install would cut it.' : `${busy.length} tasks are running. An install would cut them.`}</b>
      <BusyList busy={busy} />
      <div className="row wrap gap-8">
        <button type="button" className="btn dark" onClick={() => go('end')}>
          Install when {busy.length === 1 ? 'it ends' : 'they end'}
        </button>
        <button type="button" className="btn danger" onClick={() => go('now')}>
          Install now, and cut {busy.length === 1 ? 'it' : 'them'}
        </button>
        <button type="button" className="btn" onClick={cancel}>
          Cancel
        </button>
      </div>
      <p className="m-0 muted fs-14">{ver} then waits, up to 12 hours, and installs by itself. No new long task starts meanwhile. Scans and readings are not waited for: they start again after it.</p>
    </div>
  );
}

/** An install that waits. */
export function Waiting({ busy, by, go, cancel }: { busy: Busy[]; by: string; go: (when: string) => void; cancel: () => void }) {
  const [sure, setSure] = useState(false);
  return (
    <div className="col gap-14">
      <p className="m-0 muted">It installs by itself when these end. You can close this page.{by ? ` Asked by ${by}.` : ''}</p>
      {busy.length ? <BusyList busy={busy} /> : <p className="m-0">Nothing runs any more: it begins in a few seconds.</p>}
      <div className="row wrap gap-8">
        <button type="button" className="btn" onClick={cancel}>
          Do not install it
        </button>
        {busy.length ? (
          <button type="button" className="btn danger" onClick={() => (sure ? go('now') : setSure(true))}>
            {sure ? 'Click again to cut what runs' : 'Install now'}
          </button>
        ) : null}
      </div>
    </div>
  );
}
