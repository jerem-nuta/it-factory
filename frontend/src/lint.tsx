// 2.3c: Check what people paste (itfactory/lint.py). Shown as you type: the line, the column, the problem in plain words, a fix
// when there is one. The server checks again, and it decides.
import React from 'react';
import type { ApiAnswer, ApiBody, Method } from './core/api';

const C = { ink: '#1d1b16', grey: '#5b554a', red: '#8a1c1c', redBg: '#fdecec', amber: '#5c3b00', amberBg: '#fff4d6', ok: '#14532d', okBg: '#e3f4e8' };
export const KIND_NAMES: any = {
  json: 'JSON',
  yaml: 'YAML',
  'cloud-init': 'cloud-init',
  shell: 'Shell script',
  unattend: 'Windows autounattend.xml',
  kickstart: 'Kickstart',
};

// Placeholders such as {{field}} become 1 and spaces: the lines and columns stay where they are (as the server does).
export const filled = (t: any) => String(t || '').replace(/\{\{\s*[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)?\s*\}\}/g, (m) => '1' + ' '.repeat(m.length - 1));

export function useLint(
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>,
  kind: string,
  text: string,
  wait = 500,
) {
  const [r, setR] = React.useState<any>(null);
  React.useEffect(() => {
    if (!String(text || '').trim()) return setR(null);
    let gone = false;
    const t = setTimeout(() => {
      call('POST', '/api/lint', { kind, text }, true).then(
        (x: any) => !gone && setR(x),
        (e: any) => !gone && setR({ ok: false, problems: [{ line: 1, col: 1, level: 'error', msg: e.message, fix: '' }], fixed: '' }),
      );
    }, wait);
    return () => {
      gone = true;
      clearTimeout(t);
    };
  }, [kind, text]);
  return r;
}

export function LintList({ r, onFix, what }: { r: any; onFix?: React.Dispatch<React.SetStateAction<string>>; what?: any }) {
  if (!r || !Array.isArray(r.problems)) return null;
  const errs = r.problems.filter((p: any) => p.level === 'error').length;
  const warns = r.problems.length - errs;
  const head = r.ok
    ? warns
      ? (what || KIND_NAMES[r.kind] || 'It') + ' can be used. ' + warns + (warns === 1 ? ' thing to look at:' : ' things to look at:')
      : 'No problem found' + (KIND_NAMES[r.kind] ? ' (' + KIND_NAMES[r.kind] + ').' : '.')
    : errs + (errs === 1 ? ' problem' : ' problems') + ' to fix' + (KIND_NAMES[r.kind] ? ' (' + KIND_NAMES[r.kind] + ')' : '') + ':';
  return (
    <div
      className="lint"
      data-ok={r.ok ? 'yes' : 'no'}
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 6,
        padding: '10px 14px',
        borderRadius: 12,
        background: r.ok ? (warns ? C.amberBg : C.okBg) : C.redBg,
        color: r.ok ? (warns ? C.amber : C.ok) : C.red,
        fontSize: 15,
      }}
    >
      <strong>{head}</strong>
      {r.problems.length ? (
        <ul style={{ margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 3, color: C.ink }}>
          {r.problems.map((p: any, i: number) => (
            <li key={i}>
              <span style={{ fontWeight: 600, color: p.level === 'error' ? C.red : C.amber }}>{'Line ' + p.line + ', column ' + p.col + (p.level === 'error' ? '' : ' (to look at)') + ': '}</span>
              {p.msg}
              {p.fix ? <span style={{ color: C.grey }}>{' ' + p.fix}</span> : null}
            </li>
          ))}
          {r.more ? <li>{'And ' + r.more + ' more.'}</li> : null}
        </ul>
      ) : null}
      {r.fixed && onFix ? (
        <div>
          <button
            type="button"
            onClick={() => onFix(r.fixed)}
            style={{
              minHeight: 40,
              padding: '0 14px',
              borderRadius: 10,
              border: '1px solid currentColor',
              background: '#fff',
              color: C.ink,
              font: 'inherit',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Fix it
          </button>
        </div>
      ) : null}
    </div>
  );
}

// Under a text area: checks what is typed, half a second after the last key.
export function LintNote({
  call,
  kind,
  text,
  onFix,
  what,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  kind: any;
  text: string;
  onFix?: any;
  what: any;
}) {
  const r = useLint(call, kind, text);
  return (
    <div aria-live="polite" style={{ minWidth: 0 }}>
      {String(text || '').trim() ? r ? <LintList r={r} onFix={onFix} what={what} /> : <span style={{ color: C.grey, fontSize: 14 }}>Checking…</span> : null}
    </div>
  );
}

// The first error of a text, in a sentence, or '' (for a file read in one go, such as a Swagger file).
export async function lintFirst(
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>,
  kind: string,
  text: string,
) {
  if (!text || text.length > 512 * 1024) return '';
  try {
    const r = await call('POST', '/api/lint', { kind, text }, true);
    const e = r.problems.find((p) => p.level === 'error');
    return e ? 'Line ' + e.line + ', column ' + e.col + ': ' + e.msg : '';
  } catch (e) {
    return '';
  }
}

// Administration, Check a file: any text, of any kind the server checks. Nothing is kept.
export function CheckView({ call }: { call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>> }) {
  const [text, setText] = React.useState('');
  const [kind, setKind] = React.useState('auto');
  const r = useLint(call, kind, text, 400);
  const field = {
    minHeight: 44,
    padding: '0 12px',
    borderRadius: 10,
    border: '1px solid #8a826f',
    font: 'inherit',
    color: C.ink,
    background: '#fff',
    boxSizing: 'border-box',
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16, maxWidth: 1000 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'flex-end' }}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 }}>
          Kind
          <select value={kind} onChange={(e) => setKind(e.target.value)} style={{ ...field, minWidth: 260 } as any}>
            {[['auto', 'Found by itself' + (r && kind === 'auto' && KIND_NAMES[r.kind] ? ' (' + KIND_NAMES[r.kind] + ')' : '')]].concat(Object.entries(KIND_NAMES)).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </select>
        </label>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 }}>
          Or a file
          <input type="file" onChange={async (e) => e.target.files![0] && setText((await e.target.files![0].text()).slice(0, 512 * 1024))} style={{ font: 'inherit' }} />
        </label>
      </div>
      <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 }}>
        Paste it here
        <textarea
          rows={16}
          value={text}
          spellCheck={false}
          onChange={(e) => setText(e.target.value)}
          placeholder={'#cloud-config\npackages: [git]'}
          style={{ ...field, padding: 10, minHeight: 300, fontFamily: "'JetBrains Mono', Consolas, monospace", fontSize: 14, fontWeight: 400 } as any}
        />
      </label>
      <div aria-live="polite">{text.trim() ? r ? <LintList r={r} onFix={setText} /> : <span style={{ color: C.grey }}>Checking…</span> : null}</div>
      <p style={{ margin: 0, color: C.grey, fontSize: 14 }}>
        Checked in IT Factory, never run, never kept: JSON, YAML, cloud-init (with its schema), shell scripts (bash -n and ShellCheck), Windows autounattend.xml and Kickstart. A password, a token or a
        private key in it is refused.
      </p>
    </div>
  );
}
