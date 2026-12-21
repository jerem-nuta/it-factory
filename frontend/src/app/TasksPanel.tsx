import React from 'react';
import { act, call } from '../core/api';
import { DEMO, S } from '../core/state';
import type { TasksRunning } from '../core/answers';
import type { KeyboardEvent } from 'react';

export interface DKept {
  running: TasksRunning[];
  recent: TasksRunning[];
  at?: string;
}

// 2.3: Running tasks, on every page: what runs now (its step, how far, the time left, Stop after this step) and what ended lately.
// The tasks are kept in the database: if a server stops, another one takes its tasks over, or says where they stopped.
export const TASK_ST = {
  running: ['#e3e9ff', '#10237a', 'Running'],
  queued: ['#eceef3', '#3d4459', 'Waiting its turn'],
  done: ['#e6f6ee', '#07452f', 'Done'],
  failed: ['#fde8e6', '#7a0f15', 'Failed'],
  stopped: ['#fff4d6', '#4a2f00', 'Stopped'],
  lost: ['#fde8e6', '#7a0f15', 'Its server stopped'],
};

export function leftText(s: any) {
  if (s == null) return '';
  return s >= 90 ? 'about ' + Math.round(s / 60) + ' min left' : s + ' s left';
}

export function taskText(t: any) {
  if (t.state === 'queued') return 'Waits for the one before it' + (t.stop ? ' · will not start' : '');
  if (t.state !== 'running') return t.detail || '';
  const parts = [];
  if (t.total) parts.push(t.done + ' of ' + t.total);
  if (t.stepName) parts.push(t.steps ? 'Step ' + t.step + ' of ' + t.steps + ': ' + t.stepName : t.stepName);
  if (t.pct != null) parts.push(t.pct + ' %');
  if (t.left != null) parts.push(leftText(t.left));
  else if (t.late != null) parts.push('longer than usual (usually ' + leftText(t.late).replace(' left', '') + ')');
  if (t.stop) parts.push('stops after this step');
  return parts.join(' · ');
}

export function TaskBar(t: any) {
  const pct = t.state === 'done' ? 100 : t.pct;
  const c = t.state === 'done' ? '#1f8a4c' : t.state === 'failed' || t.state === 'lost' ? '#b3261e' : '#2346e8';
  return (
    <div
      role="progressbar"
      aria-label={t.title}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={pct == null ? undefined : pct}
      style={{ height: 10, borderRadius: 999, background: '#eef1f8', overflow: 'hidden' }}
    >
      <div
        className={pct == null && t.state === 'running' ? 'tbar-ind' : ''}
        style={{ height: '100%', width: (pct == null ? 35 : pct) + '%', borderRadius: 'inherit', background: c, transition: 'width .5s' }}
      />
    </div>
  );
}

export function TasksPanel() {
  const [d, setD] = React.useState<DKept>({ running: [], recent: [] });
  const [open, setOpen] = React.useState(false);
  const [n, setN] = React.useState(0);
  React.useEffect(() => {
    if (!S.ready || S.closed) return undefined;
    let t: number,
      alive = true;
    const read = async () => {
      let x;
      try {
        x = await call('GET', '/api/tasks', undefined, true);
      } catch (e) {
        x = null;
      }
      if (!alive) return;
      if (x) setD(x);
      // fast while something runs or the panel is open; otherwise a look each minute, and at each page change.
      // The demo replays one recording: read once.
      if (!DEMO) t = setTimeout(read, open || (x && x.running.length) ? 3000 : 60000);
    };
    read();
    const again = () => setN((k) => k + 1);
    window.addEventListener('hashchange', again);
    return () => {
      alive = false;
      clearTimeout(t);
      window.removeEventListener('hashchange', again);
    };
  }, [open, n]);
  React.useEffect(() => {
    if (!open) return undefined;
    const esc = (e: KeyboardEvent<HTMLInputElement>) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('keydown', esc as any);
    return () => document.removeEventListener('keydown', esc as any);
  }, [open]);
  if (!S.ready || S.closed) return null;
  const run = (d.running || []).slice().sort((a, b) => ((a.state === 'queued') as any) - ((b.state === 'queued') as any)),
    old = (d.recent || []).slice(0, 8);
  const stop = async (t: any) => {
    const r = await act('POST', `/api/tasks/${t.id}/stop`, {}, 'It stops after the step under way');
    if (r) setN((k) => k + 1);
  };
  const card = (t: any) => {
    const [bg, fg, word] = (TASK_ST as any)[t.state] || TASK_ST.running;
    return (
      <li
        key={t.id}
        style={{
          listStyle: 'none',
          border: '1px solid #dce1ee',
          borderRadius: 14,
          padding: 14,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
          background: t.state === 'running' ? '#fff' : '#f6f8fd',
        }}
      >
        <div style={{ display: 'flex', gap: 8, justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontWeight: 650, overflowWrap: 'anywhere' }}>
              {t.kind === 'itops' && S.role === 'Admin' ? (
                <a href={'#Operations/change/' + t.ref} onClick={() => setOpen(false)} style={{ color: 'inherit' }}>
                  {t.title}
                </a>
              ) : (
                t.title
              )}
            </div>
            <div style={{ fontSize: 13.5, color: '#55607f' }}>{t.what + ' · on ' + t.server + (t.by ? ' · by ' + t.by : '')}</div>
          </div>
          <span
            style={{
              flex: 'none',
              display: 'inline-flex',
              alignItems: 'center',
              minHeight: 26,
              padding: '0 10px',
              borderRadius: 999,
              fontSize: 13,
              fontWeight: 600,
              background: bg,
              color: fg,
            }}
          >
            {word}
          </span>
        </div>
        {TaskBar(t)}
        <div style={{ fontSize: 13.5, color: '#55607f', overflowWrap: 'anywhere' }}>{taskText(t)}</div>
        {t.canStop && (
          <div>
            <button type="button" onClick={() => stop(t)} style={{ minHeight: 36, padding: '0 12px', borderRadius: 10, border: '1px solid #dce1ee', background: '#fff', fontWeight: 600 }}>
              Stop after this step
            </button>
          </div>
        )}
      </li>
    );
  };
  return (
    <>
      <button type="button" className="tasks-btn noprint" aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(!open)}>
        {run.length ? <span className="tspin" aria-hidden /> : null}Running tasks
        {run.length ? (
          <span className="tcount" aria-label={run.length + ' running'}>
            {run.length}
          </span>
        ) : null}
      </button>
      {open && <div className="tscrim" onClick={() => setOpen(false)} />}
      {open && (
        <aside className="tdrawer" role="dialog" aria-label="Running tasks">
          <header style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '18px 20px', borderBottom: '1px solid #dce1ee' }}>
            <h2 style={{ flex: 1, margin: 0, fontSize: 20 }}>Running tasks</h2>
            <button
              type="button"
              autoFocus
              onClick={() => setOpen(false)}
              aria-label="Close"
              style={{ minWidth: 40, minHeight: 40, borderRadius: 10, border: '1px solid #dce1ee', background: '#fff', fontSize: 20 }}
            >
              ×
            </button>
          </header>
          <div style={{ overflowY: 'auto', padding: '16px 20px 30px', display: 'flex', flexDirection: 'column', gap: 12 }}>
            <p style={{ margin: 0, fontSize: 14, color: '#55607f' }}>Kept in the database: if a server stops, another one takes its task over within 3 minutes, or says where it stopped.</p>
            <h3 style={{ margin: 0, fontSize: 17 }}>Now</h3>
            {run.length ? (
              <ul style={{ margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>{run.map(card)}</ul>
            ) : (
              <p style={{ margin: 0, color: '#55607f' }}>Nothing runs now.</p>
            )}
            <h3 style={{ margin: 0, fontSize: 17 }}>Ended lately</h3>
            {old.length ? <ul style={{ margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>{old.map(card)}</ul> : <p style={{ margin: 0, color: '#55607f' }}>Nothing yet.</p>}
          </div>
        </aside>
      )}
    </>
  );
}
