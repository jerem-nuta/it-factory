// 2.5c: one box for each value, with a + to add one (Jerem, 18 December 17:08: "add a + to add a new value but not ip space and ip2").
// It takes the place of every box where several values were typed together, separated by spaces or commas.
//   list     the values of the page; onList(list) gives the new ones. An empty box stays here: the page never sees it
//   one      what one value is, for the name of its box: "DNS server" (DNS server 1, DNS server 2); many: "DNS servers"
//   add      the name of the +: "Add a DNS server"
//   cut      where a text with several values is cut: SPACES for addresses, COMMAS for names that may hold a space, LINES for whole lines
//   most     the most values; wrong(value) gives why a value is refused, or ''; clean(value) is applied to what is typed
// Enter adds the next box, Backspace in an empty box removes it, and a list that is pasted (a column of a sheet, "ip ip2") fills its own boxes.
import React, { useEffect, useRef, useState } from 'react';
import { ADMIN, USER, MONO } from './kit';

export const SPACES = /[\s,;]+/;
export const COMMAS = /[,;\r\n\t]+/;
export const LINES = /[\r\n]+/;
const kept = (l: any[]) => (l || []).map((x: any) => String(x).trim()).filter(Boolean);
const same = (a: any, b: any) => kept(a).join('\n') === kept(b).join('\n');

export function Values({
  id,
  one,
  many,
  add,
  list,
  onList,
  cut = SPACES,
  most = 20,
  look = 'admin',
  width = 190,
  full,
  ph,
  plain,
  clean = (x: any) => x,
  wrong,
  off,
  small,
}: {
  id: string;
  one: string;
  many: string;
  add: string;
  list: string[];
  onList: any;
  cut?: RegExp;
  most?: number;
  look?: any;
  width?: number;
  full?: boolean;
  ph?: string;
  plain?: boolean;
  clean?: any;
  wrong?: (x: string) => string;
  off?: any;
  small?: boolean;
}) {
  const C = look === 'user' ? USER : ADMIN;
  const [own, setOwn] = useState<any>(null), // the boxes as typed, empty ones included; null: the values of the page
    [at, setAt] = useState(-1), // the box being typed in: nothing is said about it yet
    [over, setOver] = useState(0);
  const boxes = own && same(own, list) ? own : kept(list).length ? kept(list) : [''],
    inputs = useRef<(HTMLInputElement | null)[]>([]),
    plus = useRef(null),
    next = useRef(-1);
  useEffect(() => {
    if (next.current < 0) return;
    const el = inputs.current[next.current];
    next.current = -1;
    if (el) (el as any).focus();
  });
  const put = (l: any[], to?: number) => {
    const out = l.length ? l.slice(0, most) : [''];
    setOver(kept(l.slice(most)).length);
    setOwn(out);
    if (to !== undefined) next.current = Math.max(0, Math.min(to, out.length - 1));
    if (!same(out, list)) onList(kept(out));
  };
  // another box, or the empty one that is there already
  const more = (i = boxes.length - 1) => {
    const empty = boxes.findIndex((x: any) => !x.trim());
    if (empty >= 0) inputs.current[empty] && (inputs.current[empty] as any).focus();
    else if (boxes.length < most) put([...boxes.slice(0, i + 1), '', ...boxes.slice(i + 1)], i + 1);
  };
  const typed = (i: any, t: string) => {
    const parts = t.split(cut).map(clean),
      got = parts.filter((x: any) => x.trim()),
      ended = got.length === 1 && !parts.at(-1); // a space or a comma after a value: the next box
    if (parts.length < 2) return put(boxes.map((x: any, j: number) => (j === i ? parts[0] : x)));
    if (got.length < 2) return put([...boxes.slice(0, i), got[0] || '', ...(ended && boxes.length < most && boxes[i + 1] !== '' ? [''] : []), ...boxes.slice(i + 1)], ended ? i + 1 : i);
    put([...boxes.slice(0, i), ...got, ...boxes.slice(i + 1)], i + got.length - 1);
  };
  const drop = (i: any) => {
    put(boxes.filter((_: any, j: number) => j !== i));
    if (plus.current) (plus.current as any).focus();
  };
  const why = (x: any, i: any) => (wrong && x.trim() && i !== at ? wrong(x.trim()) : ''),
    bad = boxes.map(why),
    high = small ? 40 : 46;
  return (
    <div role="group" aria-label={many} style={{ display: 'flex', flexDirection: 'column', gap: 6, minWidth: 0 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
        {boxes.map((x: any, i: number) => (
          <span key={i} style={{ position: 'relative', display: 'flex', flex: full ? '1 1 100%' : '0 1 ' + width + 'px', minWidth: 0, maxWidth: '100%' }}>
            <input
              id={i ? id + '-' + (i + 1) : id}
              ref={((el: any) => (inputs.current[i] = el as any)) as any}
              type="text"
              value={x}
              disabled={!!off}
              placeholder={i ? undefined : ph}
              aria-label={one + ' ' + (i + 1)}
              aria-invalid={bad[i] ? true : undefined}
              autoComplete="off"
              spellCheck={false}
              onFocus={() => setAt(i)}
              onBlur={() => setAt(-1)}
              onChange={(e) => typed(i, e.target.value)}
              onPaste={(e) => {
                const parts = kept(e.clipboardData.getData('text').split(cut).map(clean));
                if (parts.length < 2) return;
                e.preventDefault();
                const { selectionStart: a, selectionEnd: b } = e.target as HTMLInputElement;
                parts[0] = x.slice(0, a) + parts[0];
                parts[parts.length - 1] += x.slice(b);
                put([...boxes.slice(0, i), ...parts, ...boxes.slice(i + 1)], i + parts.length - 1);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  if (x.trim()) more(i);
                } else if (e.key === 'Backspace' && !x && boxes.length > 1) {
                  e.preventDefault();
                  put(
                    boxes.filter((_: any, j: number) => j !== i),
                    i - 1,
                  );
                }
              }}
              style={{
                width: '100%',
                minHeight: high,
                boxSizing: 'border-box',
                padding: '0 ' + (boxes.length > 1 || x ? (small ? 30 : 38) : 12) + 'px 0 12px',
                font: 'inherit',
                fontWeight: 400,
                color: C.ink,
                background: '#fff',
                border: '1px solid ' + (bad[i] ? C.red : C.field),
                borderRadius: 12,
                ...(plain ? {} : { fontFamily: MONO, fontSize: 14 }),
              }}
            />
            {(boxes.length > 1 || x) && !off ? (
              <button
                type="button"
                aria-label={'Remove ' + (x.trim() || one + ' ' + (i + 1))}
                title="Remove"
                onClick={() => drop(i)}
                style={{
                  position: 'absolute',
                  right: 2,
                  top: 2,
                  width: small ? 28 : 34,
                  height: high - 4,
                  padding: 0,
                  border: 0,
                  borderRadius: 10,
                  background: 'transparent',
                  color: C.muted,
                  fontSize: 18,
                  lineHeight: 1,
                  cursor: 'pointer',
                }}
              >
                ×
              </button>
            ) : null}
          </span>
        ))}
        {boxes.length < most && !off ? (
          <button
            ref={plus}
            type="button"
            aria-label={add}
            title={add}
            onClick={() => more()}
            style={{
              flex: 'none',
              width: small ? 38 : 44,
              height: small ? 38 : 44,
              padding: 0,
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              border: 0,
              borderRadius: 12,
              background: C.btn,
              color: '#fff',
              cursor: 'pointer',
            }}
          >
            <svg aria-hidden width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" style={{ flex: 'none' }}>
              <path d="M12 5v14M5 12h14" />
            </svg>
          </button>
        ) : null}
      </div>
      {bad.some(Boolean) ? (
        <span role="alert" style={{ fontSize: 14, color: C.redInk }}>
          {[...new Set(bad.filter(Boolean))].join(' ')}
        </span>
      ) : null}
      {over ? (
        <span role="alert" style={{ fontSize: 14, color: C.redInk }}>
          {most + ' at most: ' + (over === 1 ? '1 value was' : over + ' values were') + ' not added.'}
        </span>
      ) : null}
    </div>
  );
}
