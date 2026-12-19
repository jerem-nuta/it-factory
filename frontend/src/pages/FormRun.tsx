import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { call, isLdap, load } from '../core/api';
import { applies, httpsOk, inputs, loginOf, modelOf, needOps, opOf, sees, urlErrText } from '../core/apiforms';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S, me, readOnly, set } from '../core/state';
import { setPath } from '../models';

export interface FormRunState {
  env?: string;
  nName?: string;
  nUrl?: string;
  nLogin?: string;
  nRealm?: string;
  vals?: any;
  acct?: string;
  pass?: string;
  busy?: boolean;
  done?: string;
  failed?: string;
  answer?: string;
}

// only accounts from a directory that checks passwords: never a local account
export function accountErr(v: any) {
  const t = v.trim().toLowerCase(),
    ok = S.dirs.filter((d) => d.on && isLdap(d)).map((d) => d.name.toLowerCase());
  if (!t) return '';
  const p = t.split('@');
  if (p.length === 2 && p[0] && ok.includes(p[1])) return '';
  return 'Local accounts are refused. Use your directory account, ending in @' + ok.join(' or @') + '.';
}

export const myAccount = () => {
  const l = S.dirs.filter((d) => d.on && isLdap(d));
  return l.some((d) => me().endsWith('@' + d.name.toLowerCase())) ? me() : l.length ? '@' + l[0].name : '';
};

// the request as text. Passwords inside it are always masked.
export function buildReq(form: any, op: any, vals: any, base: any) {
  let path = op.path;
  const body: Record<string, any> = {},
    query: string[] = [],
    head = op.auto ? [op.auto + ': created for each call'] : [];
  form.fields.forEach((x: any) => {
    const f = op.fields.find((y: any) => y.id === x.id);
    if (!f || !applies(form.fields, f, vals)) return;
    let v = x.mode === 'fixed' ? x.value : vals[f.id];
    if (v === undefined || v === '') {
      if (f.in === 'path') path = path.replace('{' + f.key + '}', '…');
      return;
    }
    if (f.secret) v = '••••••';
    else if (f.type === 'number') v = Number(v);
    if (f.type === 'bool') v = v === true || v === 'true';
    if (f.type === 'list')
      v = String(v)
        .split(',')
        .map((z) => z.trim())
        .filter(Boolean);
    if (f.in === 'path') path = path.replace('{' + f.key + '}', encodeURIComponent(v));
    else if (f.in === 'query') query.push(encodeURIComponent(f.key) + '=' + encodeURIComponent(v));
    else if (f.in === 'header') head.push(f.key + ': ' + v);
    else setPath(body, f.key, v);
  });
  return (
    'POST ' +
    base.replace(/\/+$/, '') +
    path +
    (query.length ? '?' + query.join('&') : '') +
    (head.length ? '\n' + head.join('\n') : '') +
    (Object.keys(body).length ? '\n\n' + JSON.stringify(body, null, 2) : '')
  );
}

export class FormRun extends Base<FormRunState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const f = S.forms.find((x) => x.id === S.formId);
    (this as any).f = f && f.act ? f : null;
    if ((this as any).f) needOps(f!.model);
    else setTimeout(() => go('ApiForms'));
    const e = (this as any).f && S.apiEnvs.filter(sees).find((x) => x.model === f!.model);
    this.state = {
      env: e ? e.id : '+',
      nName: '',
      nUrl: '',
      nLogin: f ? loginOf(f.model) : 'full',
      nRealm: '',
      vals: {},
      acct: myAccount(),
      pass: '',
      busy: false,
      done: '',
      failed: '',
      answer: '',
    };
  }
  renderVals() {
    const s = this.state,
      f = (this as any).f;
    if (!f || !opOf(f)) return { title: f ? f.name : '', fields: [], envs: [] };
    const op = opOf(f),
      envs = S.apiEnvs.filter((x) => x.model === f.model && sees(x)),
      env = envs.find((x) => x.id === s.env),
      isNew = !env,
      base = isNew ? s.nUrl!.trim().replace(/\/+$/, '') : env.url,
      okUrl = httpsOk(base),
      up = (o: any) => this.setState({ done: '', failed: '', answer: '', ...o });
    const ins = inputs(f.fields, op, s.vals, (id: string, v: any) => up({ vals: { ...s.vals, [id]: v } }), 'rf-'),
      need = ins.filter((x: any) => x.need),
      acErr = accountErr(s.acct),
      busy = s.busy,
      mineAcct = s.acct!.trim().toLowerCase() === me(),
      host = okUrl ? new URL(base).host : 'the environment you choose',
      req = buildReq(f, op, s.vals, okUrl ? base : 'https://…'),
      name = isNew ? s.nName!.trim() : env.name;
    const why =
      isNew && !s.nName!.trim()
        ? 'Name the new environment.'
        : !okUrl
          ? 'Enter the address of the environment.'
          : need.length
            ? 'Fill in ' + need[0].label.toLowerCase() + '.'
            : ins.some((x: any) => x.err)
              ? 'Correct the fields in red.'
              : !s.acct!.trim()
                ? 'Enter your user name.'
                : acErr
                  ? 'Use a directory account.'
                  : !s.pass
                    ? 'Enter your password.'
                    : readOnly()
                      ? 'Read only during maintenance.'
                      : '';
    return {
      title: f.name,
      sub: op.title + ' on ' + modelOf(f.model)!.name,
      envs,
      env: isNew ? '+' : s.env,
      onEnv: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ env: e.target.value }),
      newEnv: isNew,
      oldEnv: !isNew,
      url: base,
      nLogin: s.nLogin,
      onNLogin: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ nLogin: e.target.value }),
      nPve: s.nLogin === 'pve',
      nRealm: s.nRealm,
      onNRealm: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ nRealm: e.target.value }),
      nName: s.nName,
      onNName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ nName: e.target.value }),
      nUrl: s.nUrl,
      onNUrl: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ nUrl: e.target.value }),
      urlErr: isNew ? urlErrText(s.nUrl as any) : '',
      fields: ins,
      roles: op.roles.join(', '),
      acct: s.acct,
      onAcct: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ acct: e.target.value }),
      acErr,
      acNote: !acErr && s.acct!.trim() && !mineAcct ? 'You are signed in as ' + me() + '. Both names will be recorded.' : '',
      pass: s.pass,
      onPass: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ pass: e.target.value }),
      host,
      req,
      steps: null,
      done: s.done,
      failed: s.failed,
      answer: s.answer,
      sendLabel: busy ? 'Sending' : 'Send',
      cantSend: !!why || busy,
      missing: busy || s.done || s.failed ? '' : why,
      send: async () => {
        if (why || busy) return;
        this.setState({ busy: true, done: '', failed: '', answer: '' });
        try {
          const d = await call('POST', '/api/calls', {
            form: f.id,
            env: isNew ? '' : s.env,
            new: isNew ? { model: f.model, name, url: base, login: s.nLogin, realm: s.nRealm!.trim() } : null,
            values: s.vals,
            account: s.acct!.trim(),
            password: s.pass as any,
          });
          const made = isNew && d.state.apiEnvs.find((x) => x.url === base && x.name === name);
          set(d.state);
          this.setState({
            busy: false,
            pass: '',
            answer: d.answer,
            ...(made ? { env: made.id } : {}),
            ...(d.ok ? { done: d.result + '. Its owner is ' + s.acct!.trim().toLowerCase() + '.' } : { failed: d.result + '.' }),
          });
        } catch (e) {
          this.setState({ busy: false, pass: '', failed: errorText(e) });
          load();
        }
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<FormRun['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="ApiForms" v={v as any}>
      <div className="body">
        <div className="col gap-4">
          <a href="#ApiForms" className="row middle gap-8 w-600" style={{ minHeight: '44px', alignSelf: 'flex-start', textDecoration: 'none' }}>
            <Icon name="arrow-left" />
            All forms
          </a>
          <h1 className="h1">{v.title}</h1>
          <p className="m-0 muted">{v.sub}</p>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">Where</h2>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="re" className="w-500">
                  Environment
                </label>
                <select id="re" value={v.env} onChange={v.onEnv} className="field">
                  {v.envs?.map((o, i) => (
                    <option key={i} value={o?.id}>
                      {o?.name}
                    </option>
                  ))}
                  <option value="+">New environment</option>
                </select>
              </div>
              {v.newEnv ? (
                <>
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-6" style={{ flex: '1 1 160px' }}>
                      <label htmlFor="rn" className="w-500">
                        Name
                      </label>
                      <input id="rn" type="text" value={v.nName} onChange={v.onNName} className="field" />
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '2 1 240px' }}>
                      <label htmlFor="ru" className="w-500">
                        Address
                      </label>
                      <input id="ru" type="text" value={v.nUrl} onChange={v.onNUrl} placeholder="https://" className="field fs-14 mono" />
                    </div>
                  </div>
                  {v.urlErr ? (
                    <p role="alert" className="m-0 bad-user fs-15">
                      {v.urlErr}
                    </p>
                  ) : null}
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-6" style={{ flex: '2 1 200px' }}>
                      <label htmlFor="rl" className="w-500">
                        How this system wants the user name
                      </label>
                      <select id="rl" value={v.nLogin} onChange={v.onNLogin} className="field">
                        <option value="full">With the domain</option>
                        <option value="short">Without the domain</option>
                        <option value="pve">Proxmox, with a realm</option>
                      </select>
                    </div>
                    {v.nPve ? (
                      <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                        <label htmlFor="rr" className="w-500">
                          Proxmox realm
                        </label>
                        <input id="rr" type="text" value={v.nRealm} onChange={v.onNRealm} className="field fs-14 mono" />
                      </div>
                    ) : null}
                  </div>
                  <p className="m-0 muted fs-15">It is saved for you, so you can choose it next time.</p>
                </>
              ) : null}
              {v.oldEnv ? <div className="mono fs-14 muted break">{v.url}</div> : null}
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">What</h2>
              {v.fields?.map((f: any, i: number) => (
                <div key={i} className="col gap-6">
                  {f?.isBool ? (
                    <label htmlFor={f?.hid} className="row middle gap-12" style={{ minHeight: '46px' }}>
                      <input id={f?.hid} type="checkbox" checked={f?.val} onChange={f?.onCheck} className="check" />
                      {f?.label}
                    </label>
                  ) : null}
                  {f?.isBox ? (
                    <label htmlFor={f?.hid} className="w-500">
                      {f?.label}
                      {f?.star}
                    </label>
                  ) : null}
                  {f?.isEnum ? (
                    <select id={f?.hid} value={f?.val} onChange={f?.on} className="field">
                      <option value="">Choose</option>
                      {f?.enums?.map((o: any, i: number) => (
                        <option key={i} value={o?.v}>
                          {o?.t}
                        </option>
                      ))}
                    </select>
                  ) : null}
                  {f?.listBox ? <>{f?.listBox}</> : null}
                  {f?.isText ? <input id={f?.hid} type={f?.itype} value={f?.val} onChange={f?.on} autoComplete="off" className="field" /> : null}
                  {f?.err ? (
                    <p role="alert" className="m-0 bad-user fs-15">
                      {f?.err}
                    </p>
                  ) : null}
                  {f?.desc ? <span className="fs-14 muted break">{f?.desc}</span> : null}
                </div>
              ))}
            </section>
          </div>
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">Your account</h2>
              <p className="m-0 muted fs-15">Asked every time, so each call has an owner. It must be a directory account, never a local one.</p>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="ac" className="w-500">
                  User name
                </label>
                <input id="ac" type="text" value={v.acct} onChange={v.onAcct} autoComplete="off" className="field fs-14 mono" />
              </div>
              {v.acErr ? (
                <p role="alert" className="m-0 bad-user fs-15">
                  {v.acErr}
                </p>
              ) : null}
              {v.roles ? (
                <p className="m-0 muted fs-15">
                  {'On this system, it needs one of these roles: '}
                  {v.roles}.
                </p>
              ) : null}
              {v.acNote ? (
                <p className="m-0 fs-15" style={{ color: '#8a4b00' }}>
                  {v.acNote}
                </p>
              ) : null}
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="ap" className="w-500">
                  Password
                </label>
                <input id="ap" type="password" value={v.pass} onChange={v.onPass} autoComplete="off" className="field" />
              </div>
              <div className="row gap-10" style={{ padding: '14px 18px', borderRadius: '14px', background: '#d8f3e6', color: '#07452f' }}>
                <Icon name="lock" />
                <span className="min-0 break">
                  {v.app}
                  {' checks your password with the directory, then sends it only to '}
                  {v.host}. It is never saved.
                </span>
              </div>
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">What will be sent</h2>
              <pre
                className="m-0 mono break"
                style={{
                  fontSize: '13px',
                  lineHeight: '1.55',
                  whiteSpace: 'pre-wrap',
                  background: '#11161c',
                  color: '#b6c2cf',
                  borderRadius: '14px',
                  padding: '16px 18px',
                }}
              >
                {v.req}
              </pre>
            </section>
            {v.steps ? (
              <section aria-label="Progress" style={{ padding: '18px 20px', borderRadius: '16px', background: '#eef1f8' }}>
                <ul aria-live="polite" className="m-0 col gap-8" style={{ listStyle: 'none', padding: '0' }}>
                  {(v.steps as any)?.map((p: any, i: number) => (
                    <li key={i} className="row between gap-16">
                      <span className="min-0 break">{p?.t}</span>
                      <span style={{ flex: 'none', fontWeight: '600', color: p?.k }}>{p?.s}</span>
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
            {v.failed ? (
              <div role="alert" className="break" style={{ background: '#fde0dd', color: '#8c0f16', padding: '14px 18px', borderRadius: '14px' }}>
                <strong className="w-600">{v.failed}</strong>
              </div>
            ) : null}
            {v.done ? (
              <div role="status" style={{ padding: '16px 18px', borderRadius: '14px', background: '#d8f3e6', color: '#07452f' }}>
                <strong className="w-600">{v.done}</strong>
                <br />
                The call is in the history.
              </div>
            ) : null}
            {v.answer ? (
              <section className="col gap-8 min-0">
                <h2 className="h2">Answer</h2>
                <pre
                  className="m-0 mono break"
                  style={{
                    fontSize: '13px',
                    whiteSpace: 'pre-wrap',
                    background: '#eef1f8',
                    borderRadius: '12px',
                    padding: '14px',
                    maxHeight: '320px',
                    overflowY: 'auto',
                  }}
                >
                  {v.answer}
                </pre>
              </section>
            ) : null}
          </div>
        </div>
        <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #dce1ee', paddingTop: '24px' }}>
          <button type="button" onClick={v.send} disabled={v.cantSend} className="btn main" style={{ textDecoration: 'none' }}>
            {v.sendLabel}
          </button>
          <span className="muted">{v.missing}</span>
        </div>
      </div>
    </Shell>
  );
}
