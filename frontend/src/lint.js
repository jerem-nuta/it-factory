// 2.3c: Check what people paste (itfactory/lint.py). Shown as you type: the line, the column, the problem in plain words, a fix
// when there is one. The server checks again, and it decides.
import React from 'react';

const h = React.createElement;
const C = { ink: '#1d1b16', grey: '#5b554a', red: '#8a1c1c', redBg: '#fdecec', amber: '#5c3b00', amberBg: '#fff4d6', ok: '#14532d', okBg: '#e3f4e8' };
export const KIND_NAMES = { json: 'JSON', yaml: 'YAML', 'cloud-init': 'cloud-init', shell: 'Shell script', unattend: 'Windows autounattend.xml', kickstart: 'Kickstart' };

// Placeholders such as {{field}} become 1 and spaces: the lines and columns stay where they are (as the server does).
export const filled = (t) => String(t || '').replace(/\{\{\s*[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)?\s*\}\}/g, (m) => '1' + ' '.repeat(m.length - 1));

export function useLint(call, kind, text, wait = 500) {
  const [r, setR] = React.useState(null);
  React.useEffect(() => {
    if (!String(text || '').trim()) return setR(null);
    let gone = false;
    const t = setTimeout(() => {
      call('POST', '/api/lint', { kind, text }, true).then(
        (x) => !gone && setR(x),
        (e) => !gone && setR({ ok: false, problems: [{ line: 1, col: 1, level: 'error', msg: e.message, fix: '' }], fixed: '' }),
      );
    }, wait);
    return () => {
      gone = true;
      clearTimeout(t);
    };
  }, [kind, text]);
  return r;
}

export function LintList({ r, onFix, what }) {
  if (!r || !Array.isArray(r.problems)) return null;
  const errs = r.problems.filter((p) => p.level === 'error').length;
  const warns = r.problems.length - errs;
  const head = r.ok
    ? warns
      ? (what || KIND_NAMES[r.kind] || 'It') + ' can be used. ' + warns + (warns === 1 ? ' thing to look at:' : ' things to look at:')
      : 'No problem found' + (KIND_NAMES[r.kind] ? ' (' + KIND_NAMES[r.kind] + ').' : '.')
    : errs + (errs === 1 ? ' problem' : ' problems') + ' to fix' + (KIND_NAMES[r.kind] ? ' (' + KIND_NAMES[r.kind] + ')' : '') + ':';
  return h(
    'div',
    {
      className: 'lint',
      'data-ok': r.ok ? 'yes' : 'no',
      style: {
        display: 'flex',
        flexDirection: 'column',
        gap: 6,
        padding: '10px 14px',
        borderRadius: 12,
        background: r.ok ? (warns ? C.amberBg : C.okBg) : C.redBg,
        color: r.ok ? (warns ? C.amber : C.ok) : C.red,
        fontSize: 15,
      },
    },
    h('strong', null, head),
    r.problems.length
      ? h(
          'ul',
          { style: { margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 3, color: C.ink } },
          r.problems.map((p, i) =>
            h(
              'li',
              { key: i },
              h('span', { style: { fontWeight: 600, color: p.level === 'error' ? C.red : C.amber } }, 'Line ' + p.line + ', column ' + p.col + (p.level === 'error' ? '' : ' (to look at)') + ': '),
              p.msg,
              p.fix ? h('span', { style: { color: C.grey } }, ' ' + p.fix) : null,
            ),
          ),
          r.more ? h('li', null, 'And ' + r.more + ' more.') : null,
        )
      : null,
    r.fixed && onFix
      ? h(
          'div',
          null,
          h(
            'button',
            {
              type: 'button',
              onClick: () => onFix(r.fixed),
              style: { minHeight: 40, padding: '0 14px', borderRadius: 10, border: '1px solid currentColor', background: '#fff', color: C.ink, font: 'inherit', fontWeight: 600, cursor: 'pointer' },
            },
            'Fix it',
          ),
        )
      : null,
  );
}

// Under a text area: checks what is typed, half a second after the last key.
export function LintNote({ call, kind, text, onFix, what }) {
  const r = useLint(call, kind, text);
  return h(
    'div',
    { 'aria-live': 'polite', style: { minWidth: 0 } },
    String(text || '').trim() ? (r ? h(LintList, { r, onFix, what }) : h('span', { style: { color: C.grey, fontSize: 14 } }, 'Checking…')) : null,
  );
}

// The first error of a text, in a sentence, or '' (for a file read in one go, such as a Swagger file).
export async function lintFirst(call, kind, text) {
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
export function CheckView({ call }) {
  const [text, setText] = React.useState('');
  const [kind, setKind] = React.useState('auto');
  const r = useLint(call, kind, text, 400);
  const field = { minHeight: 44, padding: '0 12px', borderRadius: 10, border: '1px solid #8a826f', font: 'inherit', color: C.ink, background: '#fff', boxSizing: 'border-box' };
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 16, maxWidth: 1000 } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'flex-end' } },
      h(
        'label',
        { style: { display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 } },
        'Kind',
        h(
          'select',
          { value: kind, onChange: (e) => setKind(e.target.value), style: { ...field, minWidth: 260 } },
          [['auto', 'Found by itself' + (r && kind === 'auto' && KIND_NAMES[r.kind] ? ' (' + KIND_NAMES[r.kind] + ')' : '')]]
            .concat(Object.entries(KIND_NAMES))
            .map(([v, t]) => h('option', { key: v, value: v }, t)),
        ),
      ),
      h(
        'label',
        { style: { display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 } },
        'Or a file',
        h('input', { type: 'file', onChange: async (e) => e.target.files[0] && setText((await e.target.files[0].text()).slice(0, 512 * 1024)), style: { font: 'inherit' } }),
      ),
    ),
    h(
      'label',
      { style: { display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600 } },
      'Paste it here',
      h('textarea', {
        rows: 16,
        value: text,
        spellCheck: false,
        onChange: (e) => setText(e.target.value),
        placeholder: '#cloud-config\npackages: [git]',
        style: { ...field, padding: 10, minHeight: 300, fontFamily: "'JetBrains Mono', Consolas, monospace", fontSize: 14, fontWeight: 400 },
      }),
    ),
    h('div', { 'aria-live': 'polite' }, text.trim() ? (r ? h(LintList, { r, onFix: setText }) : h('span', { style: { color: C.grey } }, 'Checking…')) : null),
    h(
      'p',
      { style: { margin: 0, color: C.grey, fontSize: 14 } },
      'Checked in IT Factory, never run, never kept: JSON, YAML, cloud-init (with its schema), shell scripts (bash -n and ShellCheck), Windows autounattend.xml and Kickstart. A password, a token or a private key in it is refused.',
    ),
  );
}
