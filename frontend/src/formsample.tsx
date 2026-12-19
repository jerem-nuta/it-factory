import { errorText } from './core/words';
// 2.3c: New form from a sample (IT demand forms). Jerem, 15 December: the check comes first.
// 1 Check: the sample is checked (lib/lint.py); nothing goes further while it has an error; secrets are taken out.
// 2 Fields: each value is a proposed field, its kind guessed; untick what stays fixed.
// 3 Automation: one step with the placeholders in place of the values; the address is fixed by the admin.
// 4 Preview and dry run with the sample's values: the call sent must equal the sample.
// 5 The form opens in the editor as a draft: approval, team and publish, as today.
import React from 'react';
import { LintList } from './lint';
import type { ApiAnswer, ApiBody, Method } from './core/api';

const C = {
  ink: '#2a1210',
  grey: '#5f4a47',
  line: '#ead9d6',
  soft: '#f8f0ef',
  red: '#8a1c1c',
  ok: '#14532d',
  okBg: '#e3f4e8',
  amberBg: '#fff4d6',
  amber: '#5c3b00',
};
const box = { display: 'flex', flexDirection: 'column', gap: 14, padding: 22, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff' };
const input = (o: { padding?: number; minWidth?: number; width?: string; maxWidth?: number }) => ({
  minHeight: 44,
  padding: '0 12px',
  borderRadius: 10,
  border: '1px solid #9c8783',
  font: 'inherit',
  color: C.ink,
  background: '#fff',
  boxSizing: 'border-box',
  ...o,
});
const btn = (main: boolean) => ({
  minHeight: 46,
  padding: '0 20px',
  borderRadius: 12,
  border: main ? 0 : '1px solid #9c8783',
  background: main ? C.ink : '#fff',
  color: main ? '#fff' : C.ink,
  font: 'inherit',
  fontWeight: 600,
  cursor: 'pointer',
});
const SECRET = /(password|passwd|passphrase|pwd|secret|token|api[_-]?key|apikey|access[_-]?key|private[_-]?key)/i;
const IPV4 = '^(25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])(\\.(25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){3}$';
const CIDR = '^(25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])(\\.(25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){3}/([0-9]|[12][0-9]|3[0-2])$';
const KINDS = [
  ['text', 'Text'],
  ['long', 'Long text'],
  ['number', 'Number'],
  ['yesno', 'Yes or no'],
  ['ip', 'IP address'],
  ['subnet', 'Subnet (CIDR)'],
  ['vlan', 'VLAN'],
  ['date', 'Date'],
];
const STEPS = ['Check', 'Fields', 'Automation', 'Preview and dry run', 'Make the form'];
const MOST = 40;

const words = (k: string) =>
  String(k)
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/[_.-]+/g, ' ')
    .trim();
const ACRONYMS = {
  ip: 'IP',
  id: 'ID',
  vlan: 'VLAN',
  dns: 'DNS',
  uuid: 'UUID',
  cidr: 'CIDR',
  url: 'URL',
  uri: 'URI',
  api: 'API',
  vm: 'VM',
  vpc: 'VPC',
  ntp: 'NTP',
  mtu: 'MTU',
  dhcp: 'DHCP',
  fqdn: 'FQDN',
  os: 'OS',
  cpu: 'CPU',
};
const cap = (t: string) =>
  t
    .split(' ')
    .map((w, i) => (ACRONYMS as any)[w.toLowerCase()] || (i === 0 ? w.charAt(0).toUpperCase() + w.slice(1) : w.toLowerCase()))
    .join(' ');
function guessKind(key: string, v: any) {
  if (typeof v === 'boolean') return 'yesno';
  if (typeof v === 'number') return /vlan/i.test(key) && Number.isInteger(v) && v >= 1 && v <= 4094 ? 'vlan' : 'number';
  const s = String(v);
  if (new RegExp(IPV4).test(s)) return 'ip';
  if (new RegExp(CIDR).test(s)) return 'subnet';
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return 'date';
  return s.length > 80 || s.includes('\n') ? 'long' : 'text';
}
const pathText = (p: any[]) => p.reduce((a: any, x: any) => (typeof x === 'number' ? a + '[' + x + ']' : a ? a + '.' + x : String(x)), '');
const keyOf = (p: any) => {
  const k = [...p].reverse().find((x: any) => typeof x === 'string');
  const n = p[p.length - 1];
  return typeof n === 'number' ? (k || 'item') + ' ' + (n + 1) : k || 'value';
};
function makeId(label: string, taken: any) {
  const base =
    String(label)
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^[^a-z]+/, '')
      .replace(/_+$/, '')
      .slice(0, 20) || 'f';
  let id = base,
    n = 2;
  while (taken.has(id)) id = base + n++;
  taken.add(id);
  return id;
}
function leaves(doc: any) {
  const out: any[] = [];
  const walk = (x: any, p: any[]) => {
    if (out.length >= MOST) return;
    if (Array.isArray(x)) x.forEach((y: any, i) => walk(y, p.concat(i)));
    else if (x && typeof x === 'object') Object.entries(x).forEach(([k, y]) => walk(y, p.concat(k)));
    else if (x !== null && x !== '') out.push({ path: p, value: x });
  };
  walk(doc, []);
  return out;
}
function rowsOf(doc: any) {
  const taken = new Set();
  return leaves(doc).map((l: any) => {
    const key = keyOf(l.path);
    const secret = typeof l.value === 'string' && SECRET.test(String([...l.path].reverse().find((x: any) => typeof x === 'string') || '')) && !/^\{\{.*\}\}$/.test(l.value);
    const label = cap(words(key)).slice(0, 80);
    return { path: l.path, value: l.value, secret, use: !secret, label, id: makeId(key, taken), kind: guessKind(key, l.value), req: true };
  });
}
// The body with {{id}} in place of each ticked value, {{vault.password}} in place of each secret.
function template(doc: any, rows: any[]) {
  if (doc === null || doc === undefined) return '';
  const marks: any[][] = [];
  const at = (p: any) => rows.find((r: any) => pathText(r.path) === pathText(p));
  const walk: any = (x: any, p: any[]) => {
    if (Array.isArray(x)) return x.map((y: any, i): any => walk(y, p.concat(i)));
    if (x && typeof x === 'object') return Object.fromEntries(Object.entries(x).map(([k, y]): any => [k, walk(y, p.concat(k))]));
    const r = at(p);
    if (!r || (!r.use && !r.secret)) return x;
    marks.push(r.secret ? ['vault.password', true] : [r.id, typeof x === 'string']);
    return '@@M' + (marks.length - 1) + '@@';
  };
  let text = JSON.stringify(walk(doc, []), null, 2);
  marks.forEach(([id, str]: any, i) => {
    text = text.replace('"@@M' + i + '@@"', str ? '"{{' + id + '}}"' : '{{' + id + '}}');
  });
  return text;
}
function fieldOf(r: any) {
  const x = {
    id: r.id,
    label: r.label || r.id,
    help: 'In the sample: ' + String(r.value).slice(0, 500),
    req: !!r.req,
    default: typeof r.value === 'boolean' ? '' : String(r.value).slice(0, 200),
  };
  if (r.kind === 'ip') return { ...x, kind: 'text', pattern: IPV4 };
  if (r.kind === 'subnet') return { ...x, kind: 'text', pattern: CIDR };
  if (r.kind === 'vlan') return { ...x, kind: 'number', min: 1, max: 4094 };
  return { ...x, kind: r.kind };
}
const canon = (x: any) =>
  JSON.stringify(x, (k, v: any) =>
    v && typeof v === 'object' && !Array.isArray(v)
      ? Object.fromEntries(
          Object.keys(v)
            .sort()
            .map((y) => [y, v[y]]),
        )
      : v,
  );
function differences(a: any, b: any, p: any[] = [], out: any[] = []) {
  if (out.length >= 8) return out;
  if (canon(a) === canon(b)) return out;
  if (a && b && typeof a === 'object' && typeof b === 'object' && Array.isArray(a) === Array.isArray(b)) {
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) differences(a[k], b[k], p.concat(Array.isArray(a) ? Number(k) : k), out);
    return out;
  }
  out.push({ path: pathText(p) || 'the body', sample: a === undefined ? '(none)' : JSON.stringify(a), sent: b === undefined ? '(none)' : JSON.stringify(b) });
  return out;
}

export function FormFromSample({
  call,
  toast,
  accounts,
  curlRead,
  onDone,
  onCancel,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  accounts: { id: string; name: string }[];
  curlRead: any;
  onDone: any;
  onCancel: () => void;
}) {
  const [step, setStep] = React.useState(1);
  const [text, setText] = React.useState('');
  const [kind, setKind] = React.useState('auto');
  const [got, setGot] = React.useState<any>(null); // {k, lint, doc, req, dropped}
  const [rows, setRows] = React.useState<any[]>([]);
  const [st, setSt] = React.useState({ name: '', method: 'POST', base: '', path: '/', auth: 'basic', acc: '', headers: [] });
  const [pv, setPv] = React.useState<any>(null);
  const [name, setName] = React.useState('');
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState('');
  const detect = (t: string) => (/^\s*curl\b/.test(t) ? 'curl' : /^\s*[{[]/.test(t) ? 'json' : 'yaml');
  const k = kind === 'auto' ? detect(text) : kind;
  const check = async () => {
    setErr('');
    setBusy(true);
    try {
      let req = null,
        body = text,
        lk = k;
      if (k === 'curl') {
        req = curlRead(text);
        if (req.error) throw Error(req.error);
        body = req.body || '';
        lk = 'json';
      }
      const lint: any = body.trim() ? await call('POST', '/api/lint', { kind: lk, text: body, data: true }) : { ok: true, kind: lk, problems: [], data: null };
      const blocking = lint.problems.some((p: any) => p.level === 'error' && !p.secret);
      const doc = blocking ? null : lint.data === undefined ? null : lint.data;
      setGot({ k, lint, doc, req, blocking, secrets: lint.problems.filter((p: any) => p.secret && p.level === 'error'), dropped: req ? req.dropped : [] });
      if (!blocking) {
        const r = rowsOf(doc);
        setRows(r);
        setSt({
          name: req ? 'Call ' + req.path.split('?')[0].split('/').filter(Boolean).slice(-2).join(' ') : 'Send the request',
          method: req ? req.method : 'POST',
          base: req ? req.base : '',
          path: req ? req.path : '/',
          auth: 'basic',
          acc: '',
          headers: req ? req.headers : [{ k: 'Content-Type', v: 'application/json' }],
        });
        setName(
          req
            ? cap(
                words(
                  req.path
                    .split('?')[0]
                    .split('/')
                    .filter((x: any) => x && !/^v\d|api|nutanix/i.test(x))
                    .slice(-1)[0] || 'New request',
                ),
              )
            : 'New request',
        );
      }
    } catch (e) {
      setErr(errorText(e));
    }
    setBusy(false);
  };
  const fields = rows.filter((r) => r.use && !r.secret).map(fieldOf);
  const hasSecret = rows.some((r) => r.secret);
  const stepOf = () => ({
    how: 'http',
    name: st.name.trim() || 'Step 1',
    base: st.base.trim(),
    auth: st.auth,
    acc: st.acc,
    method: st.method,
    path: st.path.trim() || '/',
    headers: st.headers,
    body: template(got && got.doc, rows),
    ok: '',
    dry: 'check',
  });
  const answers = () => Object.fromEntries(rows.filter((r) => r.use && !r.secret).map((r) => [r.id, r.value]));
  const preview = async () => {
    setErr('');
    setBusy(true);
    try {
      const r = await call('POST', '/api/demand-forms/automation/preview', { fields, auto: { on: true, when: 'team', steps: [stepOf()] }, answers: answers() });
      const c = (r.calls || [])[0] || { text: '', error: 'Nothing to send here.' };
      if (c.error) throw Error(c.error);
      const [head, ...rest] = c.text.split('\n\n');
      const first = head.split('\n')[0];
      let sent = null;
      try {
        sent = rest.join('\n\n').trim() ? JSON.parse(rest.join('\n\n')) : null;
      } catch (e) {
        sent = rest.join('\n\n');
      }
      const want = got.doc === undefined ? null : got.doc;
      const masked = want === null ? null : JSON.parse(JSON.stringify(want));
      // a secret of the sample is sent as the vault account's password: masked on both sides
      for (const s of rows.filter((x) => x.secret)) {
        let o = masked;
        s.path.slice(0, -1).forEach((p: any) => (o = o[p]));
        let q = sent;
        try {
          s.path.slice(0, -1).forEach((p: any) => (q = q[p]));
          o[s.path[s.path.length - 1]] = q[s.path[s.path.length - 1]];
        } catch (e) {
          /* not there: shown as a difference */
        }
      }
      const url = st.base.replace(/\/+$/, '') + (st.path.startsWith('/') ? '' : '/') + st.path;
      const diffs = (first === st.method + ' ' + url ? [] : [{ path: 'the address', sample: (got.req ? got.req.method : st.method) + ' ' + url, sent: first }]).concat(differences(masked, sent));
      setPv({ text: c.text, diffs });
    } catch (e) {
      setErr(errorText(e));
    }
    setBusy(false);
  };
  const up = (i: number, o: { use?: boolean; label?: string; kind?: string; req?: boolean }) => setRows(rows.map((r, j) => (j === i ? { ...r, ...o } : r)));
  const go = (n: number) => {
    setErr('');
    if (n === 4) setPv(null);
    setStep(n);
    if (n === 4) setTimeout(preview);
  };
  const nav = (back: number, next: number, nextOk: null | boolean | string, nextLabel: string) => (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
      {back ? (
        <button type="button" onClick={() => go(back)} style={btn(false)}>
          Back
        </button>
      ) : (
        <button type="button" onClick={onCancel} style={btn(false)}>
          Cancel
        </button>
      )}
      {next ? (
        <button type="button" disabled={!nextOk || busy} onClick={() => go(next)} style={{ ...btn(true), opacity: nextOk ? 1 : 0.5 }}>
          {nextLabel || 'Next'}
        </button>
      ) : null}
    </div>
  );
  const label = (t: string, el: React.JSX.Element, o?: { fontWeight?: number; flex?: string }) => (
    <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontWeight: 600, ...o }}>
      {t}
      {React.cloneElement(el, { 'aria-label': t })}
    </label>
  );
  return (
    <section aria-label="New form from a sample" style={{ ...box, background: '#fffdfc' } as any}>
      <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
        <h2 style={{ margin: 0, fontSize: 22 }}>New form from a sample</h2>
        <ol aria-label="Steps" style={{ display: 'flex', flexWrap: 'wrap', gap: 6, listStyle: 'none', margin: 0, padding: 0 }}>
          {STEPS.map((t, i) => (
            <li
              key={t}
              aria-current={step === i + 1 ? 'step' : undefined}
              style={{
                padding: '4px 10px',
                borderRadius: 999,
                fontSize: 14,
                fontWeight: step === i + 1 ? 700 : 500,
                background: step === i + 1 ? C.ink : step > i + 1 ? C.okBg : C.soft,
                color: step === i + 1 ? '#fff' : step > i + 1 ? C.ok : C.grey,
              }}
            >
              {i + 1 + ' ' + t}
            </li>
          ))}
        </ol>
      </div>
      {step === 1 ? (
        <>
          <p style={{ margin: 0, color: C.grey }}>
            Paste a sample request: a curl command (Prism Central API explorer, Postman, a browser), a JSON body, the API Equivalent of a Prism Central screen, a ZTF input.yml, or the variables of a
            playbook or of .tf files. It is checked first, and never sent or run.
          </p>
          {label(
            'The sample',
            <textarea
              rows={10}
              value={text}
              spellCheck={false}
              onChange={(e) => (setText(e.target.value), setGot(null))}
              style={{ ...input({ padding: 10 }), fontFamily: "'JetBrains Mono', Consolas, monospace", fontSize: 14, minHeight: 200 } as any}
            />,
          )}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'flex-end' }}>
            {label(
              'Read it as',
              <select value={kind} onChange={(e) => (setKind(e.target.value), setGot(null))} style={input({ minWidth: 240 }) as any}>
                {[
                  ['auto', 'Found by itself (' + { curl: 'curl', json: 'JSON', yaml: 'YAML' }[detect(text)] + ')'],
                  ['curl', 'A curl command'],
                  ['json', 'A JSON body'],
                  ['yaml', 'YAML (input.yml, variables)'],
                ].map(([v, t]) => (
                  <option key={v} value={v}>
                    {t}
                  </option>
                ))}
              </select>,
            )}
            {label(
              'Or a file',
              <input
                type="file"
                accept=".json,.yml,.yaml,.txt,.sh,.tfvars"
                onChange={async (e) => e.target.files![0] && (setText((await e.target.files![0].text()).slice(0, 500000)), setGot(null))}
                style={{ font: 'inherit' }}
              />,
              { fontWeight: 600 },
            )}
            <button type="button" disabled={!text.trim() || busy} onClick={check} style={btn(true)}>
              {busy ? 'Checking…' : 'Check'}
            </button>
          </div>
          {got ? (
            <LintList
              r={{
                ...got.lint,
                ok: !got.blocking,
                problems: got.lint.problems.map((p: any) =>
                  p.secret && p.level === 'error' ? { ...p, level: 'warning', msg: 'A secret, for ' + (p.key || 'a value') + ': taken out of the sample.', fix: '' } : p,
                ),
              }}
              what="The sample"
            />
          ) : null}
          {got && got.dropped.length ? (
            <p style={{ margin: 0, color: C.amber }}>{'Taken out of the curl command: ' + got.dropped.join(', ') + '. The call signs in with a vault account (step 3).'}</p>
          ) : null}
          {got && !got.blocking && got.secrets.length ? (
            <p style={{ margin: 0, color: C.amber }}>
              {got.secrets.length +
                (got.secrets.length === 1 ? ' secret is' : ' secrets are') +
                ' taken out of the sample: the call sends the password of its vault account instead ({{vault.password}}). Choose the account in step 3.'}
            </p>
          ) : null}
          {got && !got.blocking && got.doc === null && !got.req ? (
            <p role="alert" style={{ margin: 0, color: C.red }}>
              The sample has no value to make a field from.
            </p>
          ) : null}
          {nav(0, 2, got && !got.blocking && (got.doc !== null || got.req), 'Next: the fields')}
        </>
      ) : null}
      {step === 2 ? (
        <>
          <p style={{ margin: 0, color: C.grey }}>
            {'Each value of the sample is a proposed field, its kind guessed. Untick what stays fixed: it is sent as in the sample.' +
              (rows.length >= MOST ? ' The first ' + MOST + ' values only.' : '')}
          </p>
          <div style={{ overflowX: 'auto', border: '1px solid ' + C.line, borderRadius: 14 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 15 }}>
              <thead>
                <tr style={{ background: C.soft, textAlign: 'left' }}>
                  {['A field', 'In the sample', 'Label', 'Kind', 'Needed'].map((t) => (
                    <th key={t} scope="col" style={{ padding: '10px 12px' }}>
                      {t}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i} style={{ borderTop: '1px solid ' + C.line }}>
                    <td style={{ padding: '8px 12px' }}>
                      {r.secret ? (
                        <span style={{ color: C.amber, fontWeight: 600 }}>Vault</span>
                      ) : (
                        <input
                          type="checkbox"
                          checked={r.use}
                          onChange={(e) => up(i, { use: e.target.checked })}
                          aria-label={'Make ' + pathText(r.path) + ' a field'}
                          style={{ width: 20, height: 20 }}
                        />
                      )}
                    </td>
                    <td style={{ padding: '8px 12px', fontFamily: "'JetBrains Mono', Consolas, monospace", fontSize: 13 }}>
                      <div style={{ color: C.grey }}>{pathText(r.path)}</div>
                      <div style={{ overflowWrap: 'anywhere' }}>{r.secret ? '••••••' : JSON.stringify(r.value).slice(0, 80)}</div>
                    </td>
                    <td style={{ padding: '8px 12px' }}>
                      {r.secret ? (
                        <span style={{ color: C.grey }}>The password of the vault account</span>
                      ) : (
                        <input
                          value={r.label}
                          disabled={!r.use}
                          onChange={(e) => up(i, { label: e.target.value.slice(0, 80) })}
                          aria-label={'Label of ' + pathText(r.path)}
                          style={input({ width: '100%', minWidth: 160 }) as any}
                        />
                      )}
                    </td>
                    <td style={{ padding: '8px 12px' }}>
                      {r.secret ? null : (
                        <select value={r.kind} disabled={!r.use} onChange={(e) => up(i, { kind: e.target.value })} aria-label={'Kind of ' + pathText(r.path)} style={input({}) as any}>
                          {KINDS.map(([v, t]) => (
                            <option key={v} value={v}>
                              {t}
                            </option>
                          ))}
                        </select>
                      )}
                    </td>
                    <td style={{ padding: '8px 12px' }}>
                      {r.secret ? null : (
                        <input
                          type="checkbox"
                          checked={r.req}
                          disabled={!r.use}
                          onChange={(e) => up(i, { req: e.target.checked })}
                          aria-label={pathText(r.path) + ' is needed'}
                          style={{ width: 20, height: 20 }}
                        />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {nav(1, 3, true, 'Next: the automation')}
        </>
      ) : null}
      {step === 3 ? (
        <>
          <p style={{ margin: 0, color: C.grey }}>One step that sends the call, with the answers in place of the values. The address is fixed here: people who fill the form never change it.</p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
            {label('Name of the step', <input value={st.name} onChange={(e) => setSt({ ...st, name: e.target.value.slice(0, 60) })} style={input({ minWidth: 260 }) as any} />)}
            {label(
              'Method',
              <select value={st.method} onChange={(e) => setSt({ ...st, method: e.target.value })} style={input({}) as any}>
                {['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>,
            )}
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
            {label(
              'Address (https://host:port)',
              <input value={st.base} placeholder="https://pc.emeagso2026.local:9440" onChange={(e) => setSt({ ...st, base: e.target.value.trim() })} style={input({ minWidth: 320 }) as any} />,
              { flex: '1 1 320px' },
            )}
            {label('Path', <input value={st.path} onChange={(e) => setSt({ ...st, path: e.target.value })} style={input({ minWidth: 320 }) as any} />, {
              flex: '2 1 320px',
            })}
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
            {label(
              'Sign in',
              <select value={st.auth} onChange={(e) => setSt({ ...st, auth: e.target.value })} style={input({}) as any}>
                {[
                  ['basic', 'User and password of a vault account'],
                  ['bearer', 'A token: the password of a vault account'],
                  ['none', 'No sign-in (a webhook)'],
                ].map(([v, t]) => (
                  <option key={v} value={v} disabled={v === 'none' && hasSecret}>
                    {t}
                  </option>
                ))}
              </select>,
            )}
            {st.auth !== 'none'
              ? label(
                  'Vault account',
                  <select value={st.acc} onChange={(e) => setSt({ ...st, acc: e.target.value })} style={input({ minWidth: 260 }) as any}>
                    {[
                      <option key="" value="">
                        Choose…
                      </option>,
                    ].concat(
                      (accounts || []).map((a: any) => (
                        <option key={a.id} value={a.id}>
                          {a.name}
                        </option>
                      )),
                    )}
                  </select>,
                )
              : null}
          </div>
          {hasSecret ? (
            <p style={{ margin: 0, color: C.amber }}>{'The secrets of the sample are sent as {{vault.password}}: the password of this vault account, masked wherever the call is shown.'}</p>
          ) : null}
          <div>
            <div style={{ fontWeight: 600, marginBottom: 6 }}>The body, with its placeholders</div>
            <pre tabIndex={0} style={{ margin: 0, padding: 12, borderRadius: 12, background: '#1f1412', color: '#f6ece9', fontSize: 13, overflow: 'auto', maxHeight: 320 }}>
              {template(got && got.doc, rows) || '(no body)'}
            </pre>
          </div>
          {nav(2, 4, /^https:\/\/[^/\s]+$/.test(st.base.replace(/\/+$/, '')) && (st.auth === 'none' || st.acc), 'Next: preview and dry run')}
          {!/^https:\/\/[^/\s]+$/.test(st.base.replace(/\/+$/, '')) ? (
            <p style={{ margin: 0, color: C.grey, fontSize: 14 }}>Give the address, https:// and the host, and choose the vault account.</p>
          ) : null}
        </>
      ) : null}
      {step === 4 ? (
        <>
          <p style={{ margin: 0, color: C.grey }}>The call the form would send with the values of the sample as answers. Nothing is sent.</p>
          {!pv && !err ? (
            <p role="status" style={{ margin: 0 }}>
              Making the call…
            </p>
          ) : null}
          {pv ? (
            <>
              {pv.diffs.length ? (
                <div role="alert" style={{ padding: '12px 14px', borderRadius: 12, background: '#fdecec', color: C.red }}>
                  <strong>It differs from the sample:</strong>
                  <ul style={{ margin: '6px 0 0', paddingLeft: 20, color: C.ink }}>
                    {pv.diffs.map((d: any, i: number) => (
                      <li key={i}>{d.path + ': the sample has ' + d.sample + ', the call sends ' + d.sent + '.'}</li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p role="status" style={{ margin: 0, padding: '12px 14px', borderRadius: 12, background: C.okBg, color: C.ok, fontWeight: 600 }}>
                  The call sent equals the sample.
                </p>
              )}
              <pre tabIndex={0} aria-label="The call" style={{ margin: 0, padding: 12, borderRadius: 12, background: '#1f1412', color: '#f6ece9', fontSize: 13, overflow: 'auto', maxHeight: 360 }}>
                {pv.text}
              </pre>
            </>
          ) : null}
          {nav(3, 5, pv && !pv.diffs.length, 'Next: make the form')}
        </>
      ) : null}
      {step === 5 ? (
        <>
          {label('Name of the form', <input value={name} onChange={(e) => setName(e.target.value.slice(0, 80))} style={input({ maxWidth: 520 }) as any} />)}
          <p style={{ margin: 0, color: C.grey }}>
            {fields.length +
              (fields.length === 1 ? ' field' : ' fields') +
              ' and one step. It opens in the editor as a draft: choose who can ask, whether a manager approves, and the team that answers, then Save and Publish, as for any form.'}
          </p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            <button type="button" onClick={() => go(4)} style={btn(false)}>
              Back
            </button>
            <button
              type="button"
              disabled={!name.trim()}
              onClick={() => {
                onDone({
                  id: '',
                  name: name.trim(),
                  cat: '',
                  descr: 'Made from a sample.',
                  icon: 'other',
                  fields,
                  who: { mode: 'all', teams: [] },
                  approve: true,
                  team: '',
                  time: '',
                  auto: { on: true, when: 'team', steps: [stepOf()] },
                });
                toast('Made from the sample. Check it, then Save and Publish.');
              }}
              style={btn(true)}
            >
              Open it in the editor
            </button>
          </div>
        </>
      ) : null}
      {err ? (
        <p role="alert" style={{ margin: 0, color: C.red, fontWeight: 600 }}>
          {err}
        </p>
      ) : null}
    </section>
  );
}
