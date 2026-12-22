import React from 'react';
import { icon } from '../map';
import { VIEWS } from '../twoviews';
import { act } from './api';
import { download } from './browser';
import { BLUE } from './page';
import { CFG, OTHER, S, mainIn, mainsIn, tagsOf, uniq } from './state';
import type { Comp } from './answers';
import type { NameKind } from './state';

export interface CatMenuState {
  q: string;
  main: null | string;
  into: null | string;
  tall: number; // 2.6i: the height it had, which it keeps while it is open
}
export interface CatMenuProps {
  taken: string[];
  pick: any;
  create: () => void;
  /** 2.6d: closes the menu: after a pick, with Done, Esc or a click outside (Jerem, 21 December 2026, 07:46: "the list still opens") */
  done?: () => void;
  id?: any;
  cfg?: NameKind;
  t?: { ink: string; soft: string; line: string; accent: string; muted: string; pick: string; rule: string };
}
export interface TagStyleO {
  minHeight: number;
  padding: string;
  border: number;
  font: string;
  fontSize: number;
  fontWeight: number;
  cursor: string;
}
export interface TagStyleO2 {
  minHeight: number;
  padding: string;
  border: string;
  background: string;
  color: string;
  font: string;
  fontSize: number;
  fontWeight: number;
  cursor: string;
}

export class CatMenu extends React.Component<CatMenuProps, CatMenuState> {
  state: CatMenuState = { q: '', main: null, into: null, tall: 0 };
  box = React.createRef<HTMLDivElement>();
  /** 2.6i (Jerem, 22 December 2026, 18:27, a video): a family opens on a click, never because the mouse passes over it. A shorter list let the
   * page slide, which put another family under the mouse, which opened in turn, without end. So the menu does not get shorter while it is open. */
  show(o: { main: string } | { q: string }) {
    const h = this.box.current?.offsetHeight || 0;
    this.setState((st) => ({ ...st, ...o, tall: Math.max(st.tall, h) }));
  }
  outside = (e: MouseEvent) => {
    const at = e.target as Element | null;
    if (!this.props.done || !at || !at.isConnected || this.box.current?.contains(at) || at.closest('[aria-expanded="true"]')) return;
    this.props.done();
  };
  componentDidMount() {
    document.addEventListener('mousedown', this.outside);
  }
  componentWillUnmount() {
    document.removeEventListener('mousedown', this.outside);
  }
  move(e: React.KeyboardEvent<HTMLDivElement>) {
    const col = (e.target as any).dataset && (e.target as any).dataset.col;
    if (!col) return;
    const box = e.currentTarget,
      list = (c: string) => Array.from(box.querySelectorAll('[data-col="' + c + '"]')),
      here = list(col),
      i = here.indexOf(e.target as any);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const n = here[(i + (e.key === 'ArrowDown' ? 1 : here.length - 1)) % here.length];
      n && (n as any).focus();
    } else if (e.key === 'ArrowRight' && col === 'main') {
      e.preventDefault();
      const n = list('cat')[0];
      n && (n as any).focus();
    } else if (e.key === 'ArrowLeft' && col === 'cat') {
      e.preventDefault();
      const n = list('main').find((b) => b.getAttribute('aria-expanded') === 'true');
      n && (n as any).focus();
    }
  }
  render() {
    const { taken = [], pick, create, t = BLUE, id = 'cm', cfg = CFG.cat } = this.props,
      mo = (x: any) => mainIn(cfg, x),
      s = this.state,
      q = s.q.trim(),
      ql = q.toLowerCase();
    const every = cfg.all(),
      free = every.filter((c: any) => !taken.includes(c)),
      mains = mainsIn(cfg, free),
      main = mains.includes(s.main as any) ? s.main : mains[0],
      inMain = free.filter((c: any) => mo(c) === main),
      lead = (c: any) => (cfg.icons ? <span style={{ color: t.accent, display: 'flex' }}>{icon(c, 18)}</span> : plus);
    const btn = (extra?: any) => ({
      display: 'flex',
      alignItems: 'center',
      gap: 10,
      width: '100%',
      minHeight: 44,
      padding: '4px 12px',
      boxSizing: 'border-box',
      border: 0,
      borderRadius: 10,
      background: '#ffffff',
      color: t.ink,
      textAlign: 'left',
      lineHeight: 1.3,
      font: 'inherit',
      ...extra,
    });
    const chev = (
      <svg
        aria-hidden
        width={16}
        height={16}
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
        style={{ flex: 'none', marginLeft: 'auto' }}
      >
        <path d="M9 6l6 6-6 6" />
      </svg>
    );
    const plus = (
      <svg
        aria-hidden
        width={16}
        height={16}
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
        style={{ flex: 'none', color: t.accent }}
      >
        <path d="M12 5v14M5 12h14" />
      </svg>
    );
    const choose = (c: string) => {
      pick(c);
      this.setState({ q: '' });
      if (this.props.done) this.props.done();
    };
    const hits = ql ? free.filter((c: any) => c.toLowerCase().includes(ql) || mo(c).toLowerCase().includes(ql)).slice(0, 8) : [];
    const own = cfg.L().mains || [],
      exists = every.some((c: any) => c.toLowerCase() === ql),
      into = s.into || (s.main && s.main !== OTHER ? s.main : own[0] || OTHER);
    const make = async () => {
      if (!q || exists) return;
      if (S.role === 'Admin' && !(await act('PUT', `/api/names/${cfg.key}/items`, { name: q, main: into }))) return;
      choose(q);
    };
    return (
      <div
        ref={this.box}
        onKeyDown={(e) => {
          if (e.key === 'Escape' && this.props.done) {
            e.preventDefault();
            this.props.done();
            return;
          }
          this.move(e);
        }}
        style={{ padding: 14, borderRadius: 16, background: t.soft, display: 'flex', flexDirection: 'column', gap: 10, boxSizing: 'border-box', minHeight: s.tall || undefined }}
      >
        <label htmlFor={id + '-q'} style={{ fontWeight: 500, fontSize: 15 }}>
          {(create as any) ? 'Find or create a ' + cfg.noun : 'Find a ' + cfg.noun}
        </label>
        <input
          id={id + '-q'}
          type="text"
          autoComplete="off"
          autoFocus
          value={s.q}
          onChange={(e) => this.show({ q: e.target.value.slice(0, 40) })}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && q) {
              e.preventDefault();
              hits[0] ? choose(hits[0]) : (create as any) && make();
            }
            if (e.key === 'ArrowDown') {
              e.preventDefault();
              const n = e.currentTarget.parentNode!.querySelector('[data-col]');
              n && (n as any).focus();
            }
          }}
          style={{
            width: '100%',
            minHeight: 46,
            boxSizing: 'border-box',
            padding: '0 14px',
            font: 'inherit',
            color: t.ink,
            background: '#ffffff',
            border: '1px solid ' + t.line,
            borderRadius: 12,
          }}
        />
        {ql ? (
          <div role="group" aria-label={cfg.Nouns + ' found'} style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            {hits.map((c: any) => (
              <button key={c} type="button" data-col="cat" onClick={() => choose(c)} style={btn()}>
                {lead(c)}
                <span>
                  <span style={{ display: 'block', fontWeight: 600 }}>{c}</span>
                  <span style={{ display: 'block', fontSize: 14, color: t.muted }}>{mo(c)}</span>
                </span>
              </button>
            ))}
            {!hits.length && !((create as any) && !exists) ? <p style={{ margin: 0, color: t.muted, fontSize: 15 }}>{exists ? q + ' is already chosen.' : 'Nothing matches.'}</p> : null}
            {(create as any) && !exists ? (
              <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
                <button
                  type="button"
                  data-col="cat"
                  onClick={make}
                  style={btn({
                    width: 'auto',
                    flex: '1 1 200px',
                    border: '1px dashed ' + t.accent,
                    color: t.accent,
                    fontWeight: 600,
                    overflowWrap: 'anywhere',
                  })}
                >
                  {'Create “' + q + '”'}
                </button>
                {S.role === 'Admin' ? (
                  <label htmlFor={id + '-in'} style={{ fontSize: 15, color: t.muted }}>
                    in
                  </label>
                ) : null}
                {S.role !== 'Admin' ? null : (
                  <select
                    id={id + '-in'}
                    value={into}
                    onChange={(e) => this.setState({ into: e.target.value })}
                    style={{
                      minHeight: 44,
                      padding: '0 10px',
                      font: 'inherit',
                      color: t.ink,
                      background: '#ffffff',
                      border: '1px solid ' + t.line,
                      borderRadius: 10,
                    }}
                  >
                    {uniq(own.concat(OTHER)).map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            ) : null}
          </div>
        ) : !free.length ? (
          <p style={{ margin: 0, color: t.muted, fontSize: 15 }}>
            {every.length ? 'Every ' + cfg.noun + ' is already chosen.' : 'No ' + cfg.noun + ' yet.' + ((create as any) ? ' Type a name to create one.' : '')}
          </p>
        ) : (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'flex-start' }}>
            <div role="group" aria-label={cfg.icons ? 'Main types' : 'Main categories'} style={{ flex: '1 1 190px', display: 'flex', flexDirection: 'column', gap: 2 }}>
              {mains.map((m) => {
                const on = m === main,
                  n = free.filter((c: any) => mo(c) === m).length;
                return (
                  <button
                    key={m}
                    type="button"
                    data-col="main"
                    aria-expanded={on}
                    aria-controls={id + '-sub'}
                    onClick={() => this.show({ main: m })}
                    onFocus={() => this.show({ main: m })}
                    style={btn({ background: on ? t.ink : '#ffffff', color: on ? '#ffffff' : t.ink, fontWeight: on ? 600 : 500 })}
                  >
                    <span style={{ overflowWrap: 'anywhere' }}>{m}</span>
                    <span style={{ fontSize: 14, opacity: 0.75 }}>{n}</span>
                    {chev}
                  </button>
                );
              })}
            </div>
            <div
              id={id + '-sub'}
              role="group"
              aria-label={(cfg.icons ? 'Types in ' : 'Categories in ') + main}
              style={{ flex: '1 1 220px', display: 'flex', flexDirection: 'column', gap: 2, padding: 4, borderRadius: 12, background: '#ffffff' }}
            >
              {inMain.map((c: any) => (
                <button key={c} type="button" data-col="cat" onClick={() => choose(c)} style={btn({ background: t.pick })}>
                  {lead(c)}
                  <span style={{ fontWeight: 600, overflowWrap: 'anywhere' }}>{c}</span>
                </button>
              ))}
            </div>
          </div>
        )}
        {this.props.done ? (
          <div style={{ display: 'flex' }}>
            <button type="button" id={id + '-done'} onClick={this.props.done} className="btn main">
              Done
            </button>
          </div>
        ) : null}
      </div>
    );
  }
}

export const tagStyle = (
  t: { ink: string; soft: string; line: string; accent: string; muted: string; pick: string; rule: string },
  o: { minHeight: number; padding: string; borderRadius?: number; fontSize: number; fontWeight: number; border?: number | string; font?: string; cursor?: string; background?: string; color?: string },
) => ({
  display: 'inline-flex',
  alignItems: 'center',
  gap: 8,
  borderRadius: 10,
  background: t.pick,
  color: t.ink,
  boxSizing: 'border-box',
  overflowWrap: 'anywhere',
  ...o,
});

export const tagChips = (c: { meta: { tags: string[] } } | Comp, t = BLUE) =>
  tagsOf(c).length ? (
    <span style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginTop: 4 }}>
      {tagsOf(c).map((x) => (
        <span key={x} style={tagStyle(t, { minHeight: 22, padding: '0 8px', borderRadius: 7, fontSize: 13, fontWeight: 600 }) as any}>
          {x}
        </span>
      ))}
    </span>
  ) : null;

export const lowKind = (k: string): string => (/^[A-Z][a-z]+(\s|$)/.test(k) ? k[0].toLowerCase() + k.slice(1) : k);

export const viewName = (v: string): string => VIEWS.find(([id]) => id === v)![1];

export const recFile = (codes: string[]): void =>
  download(S.app + '-recovery-codes.txt', S.app + ' recovery codes for ' + (S.me.id || '') + '\nEach one works once, instead of a phone code.\n\n' + codes.join('\n') + '\n');

// 2.5c: the DNS servers and the domain controllers that came in Environments with a Save (itfactory/envlines.py)
export const inEnvs = (added?: string[] | null): string => ((added || []).length ? '. In Environments: ' + added!.join('; ') + '.' : '');
