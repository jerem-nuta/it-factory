// 2.7b: the pieces that the pages of the images and of the changes of NKP share: Checked now, What will happen, Where it is (samples of demo-2.7b).
import { useId, useState, type ReactNode } from 'react';
import { copyText } from './core/browser';
import type { CheckLine } from './core/images';
import { CODE } from './core/library';

export const TWO = { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(340px, 100%), 1fr))', gap: 18, alignItems: 'start' };
const DOT = { width: 28, height: 28, borderRadius: 14, display: 'grid', placeItems: 'center', fontWeight: 700, fontSize: 13, flex: '0 0 auto' } as const;
const LOOKS = {
  ok: ['#dff3e4', '#14532d', '✓', 'All right'],
  look: ['#fff0c2', '#5a3b00', '!', 'Look'],
  bad: ['#fde2e0', '#8a0f16', '!', 'To correct'],
  run: ['#fff0c2', '#5a3b00', '…', 'Running'],
} as const;

export function Dot({ lv, n }: { lv: 'ok' | 'look' | 'bad' | 'run' | ''; n?: number }) {
  const [bg, ink, t, says] = lv ? LOOKS[lv] : ['var(--soft)', 'var(--ink)', String(n ?? ''), ''];
  return (
    <span style={{ ...DOT, background: bg, color: ink }} role={says ? 'img' : undefined} aria-label={says || undefined}>
      {t}
    </span>
  );
}

export function Card({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="card col gap-14" style={{ padding: 20, minWidth: 0 }}>
      <h2 className="h2" id={id}>
        {title}
      </h2>
      {children}
    </section>
  );
}

const Row = ({ dot, t, more, right }: { dot: ReactNode; t: string; more?: string; right?: string }) => (
  <li className="row gap-12" style={{ listStyle: 'none', alignItems: 'flex-start' }}>
    {dot}
    <span className="grow min-0" style={{ paddingTop: 2 }}>
      <b className="break">{t}</b>
      {more ? <span className="block muted fs-15 break">{more}</span> : null}
    </span>
    {right ? <span className="muted fs-14 nowrap">{right}</span> : null}
  </li>
);
const UL = { margin: 0, padding: 0 };

export function Checked({ lines, title }: { lines: CheckLine[]; title?: string }) {
  const bad = lines.filter((x) => x.lv === 'bad').length;
  return (
    <Card title={title || (bad ? `Checked now: ${bad} thing${bad > 1 ? 's' : ''} to correct` : 'Checked now')}>
      <ul className="col gap-14" style={UL}>
        {[...lines]
          .sort((a, b) => Number(b.lv === 'bad') - Number(a.lv === 'bad'))
          .map((x) => (
            <Row key={x.t + x.more} dot={<Dot lv={x.lv} />} t={x.t} more={x.more} />
          ))}
      </ul>
    </Card>
  );
}

export function Will({ steps, title = 'What will happen' }: { steps: { t: string; more?: string }[]; title?: string }) {
  return (
    <Card title={title}>
      <ol className="col gap-14" style={UL}>
        {steps.map((x, i) => (
          <Row key={x.t} dot={<Dot lv="" n={i + 1} />} t={x.t} more={x.more} />
        ))}
      </ol>
    </Card>
  );
}

export function Where({ steps }: { steps: { t: string; more?: string; st: '' | 'run' | 'ok' | 'bad'; right?: string }[] }) {
  return (
    <ol className="col gap-14" style={UL}>
      {steps.map((x, i) => (
        <Row key={x.t} dot={<Dot lv={x.st} n={i + 1} />} t={x.t} more={x.more} right={x.right} />
      ))}
    </ol>
  );
}

export function Says({ lines }: { lines: string[] }) {
  return (
    <Card title="What the program says">
      <pre tabIndex={0} aria-label="What the program says" style={{ ...CODE, maxHeight: 340, overflow: 'auto' }}>
        {lines.length ? lines.join('\n') : 'Nothing yet.'}
      </pre>
      <span className="muted fs-14">Passwords never show here.</span>
    </Card>
  );
}

/** A long text behind a button: the command, the objects. */
export function Behind({ label, text, what }: { label: string; text: string; what: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="col gap-10" style={{ flex: open ? '1 1 100%' : '0 0 auto', minWidth: 0 }}>
      <span className="row wrap gap-10">
        <button type="button" className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? 'Hide ' + what.toLowerCase() : label}
        </button>
        {open ? (
          <button type="button" className="btn" onClick={() => copyText(text, what)}>
            Copy
          </button>
        ) : null}
      </span>
      {open ? (
        <pre tabIndex={0} aria-label={what} style={{ ...CODE, maxHeight: 420, overflow: 'auto' }}>
          {text}
        </pre>
      ) : null}
    </div>
  );
}

export function Pick({ on, name, t, more, right, off, set }: { on: boolean; name: string; t: string; more?: string; right?: ReactNode; off?: boolean; set: () => void }) {
  return (
    <label className="option" style={{ alignItems: 'flex-start', padding: '12px 16px', opacity: off ? 0.65 : 1, ...(on ? { boxShadow: '0 0 0 2px var(--accent)' } : {}) }}>
      <input type="radio" className="check" name={name} checked={on} disabled={off} onChange={set} />
      <span className="grow min-0">
        <b className="break">{t}</b>
        {more ? <span className="block muted fs-15">{more}</span> : null}
      </span>
      {right}
    </label>
  );
}

export function Tick({ on, t, more, off, set }: { on: boolean; t: string; more?: string; off?: boolean; set: (on: boolean) => void }) {
  return (
    <label className="option" style={{ alignItems: 'flex-start', padding: '12px 16px' }}>
      <input type="checkbox" className="check" checked={on} disabled={off} onChange={(e) => set(e.target.checked)} />
      <span className="min-0" style={{ overflowWrap: 'anywhere' }}>
        <b>{t}</b>
        {more ? <span className="block muted fs-15">{more}</span> : null}
      </span>
    </label>
  );
}
