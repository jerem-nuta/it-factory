import { errorText } from '../core/words';
import type { Shown } from '../core/shown';
import { call, isLdap, load } from '../core/api';
import { endText } from '../core/dates';
import { Base } from '../core/page';
import { newPwRules } from '../core/passwords';
import { go, landing, takeAfter } from '../core/router';
import { S, root, toast } from '../core/state';
import type { SubmitEvent } from 'react';

export interface LoginState {
  dir?: string;
  em?: boolean;
  user?: string;
  pass?: string;
  error?: string;
  busy?: boolean;
  newPw?: string;
  n1?: string;
  n2?: string;
}

// ---------- sign in
export class Login extends Base<LoginState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const l = S.pub.dirs.filter(isLdap);
    this.state = { dir: l.length ? l[0].id : 'local', em: !l.length && !S.pub.dirs.length, user: '', pass: '', error: S.loginMsg, busy: false };
    S.loginMsg = '';
  }
  async submit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const s = this.state;
    if (s.busy) return;
    this.setState({ busy: true, error: '' });
    try {
      const d = await call('POST', '/api/login', { dir: (s.em ? 'local' : s.dir) as any, user: s.em && !s.user!.trim() ? 'emergency' : s.user!.trim(), password: s.pass as any });
      if (d.change) {
        // 2.2: the password is right but AD wants a new one. The typed password stays in this page only, for the next call.
        this.setState({ busy: false, newPw: d.change, n1: '', n2: '' });
        return;
      }
      await this.signedIn(d);
    } catch (x) {
      this.setState({ busy: false, pass: '', error: errorText(x) });
    }
  }
  async signedIn(d: any) {
    if (d.notice) {
      // 2.5d: the notice of the sign-in page, accepted once by each person
      S.pending = d;
      this.setState({ busy: false, pass: '' });
      if (location.hash === '#Notice') root!.move();
      else go('Notice');
      return;
    }
    if (d.code) {
      S.pending = d;
      S.codeSetup = null;
      this.setState({ busy: false, pass: '' });
      if (location.hash === '#Code') root!.move();
      else go('Code');
      return;
    }
    await load();
    const to = takeAfter() || landing();
    if (location.hash === '#' + to) root!.move();
    else go(to);
  }
  async submitNew(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const s = this.state;
    if (s.busy) return;
    this.setState({ busy: true, error: '' });
    try {
      const d = await call('POST', '/api/login/new-password', { dir: s.dir as any, user: s.user!.trim(), password: s.pass as any, new: s.n1 as any });
      toast('Your AD password is changed');
      await this.signedIn(d);
    } catch (x) {
      this.setState({ busy: false, n1: '', n2: '', error: errorText(x) });
    }
  }
  renderVals() {
    const s = this.state,
      ldap = S.pub.dirs.filter(isLdap),
      sso = S.pub.dirs.filter((d) => !isLdap(d)),
      m = S.pub.maint || {},
      hasForm = s.em ? S.pub.emergency : ldap.length > 0;
    const lk = S.pub.look || {};
    return {
      logo: lk.logo ? '/look/logo?v=' + lk.logo : '',
      redOn: !!(S.pub.red && S.pub.red.on), // 2.6d: closed by the red team: only its members sign in
      welcome: lk.welcome || '',
      notice: lk.accept ? '' : lk.notice || '',
      again: lk.accept ? lk.notice : '', // asked once, after the password: here for who wants to read it again
      version: S.pub.version ? 'Version ' + S.pub.version : '',
      maintMsg: m.on ? (m.mode === 'ro' ? 'Read only. ' : 'Maintenance in progress. ') + m.msg + ' ' + endText(m.until) : '',
      sso: s.em ? [] : sso.map((d) => ({ name: d.name, url: '/sso/' + d.id + '/start' })),
      orText: !s.em && sso.length > 0 && ldap.length > 0,
      hasForm,
      isEm: s.em,
      chooseDir: !s.em && ldap.length > 1,
      dirs: ldap,
      dir: s.dir,
      onDir: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ dir: e.target.value }),
      user: s.user,
      onUser: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ user: e.target.value }),
      pass: s.pass,
      onPass: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ pass: e.target.value }),
      error: s.error,
      submit: (e: React.SubmitEvent<HTMLFormElement>) => this.submit(e),
      showForm: hasForm && !s.newPw,
      newPw: !!s.newPw,
      newTitle: s.newPw === 'must' ? 'Choose a new password' : 'Your password has expired',
      newText:
        s.newPw === 'must'
          ? 'Your directory asks for a new password at this sign-in. Choose it here: it changes your AD password everywhere (Windows, Prism, VPN).'
          : 'Choose a new one here: it changes your AD password everywhere (Windows, Prism, VPN). Your current password is not kept: this page sends it once more with the new one.',
      n1: s.n1 || '',
      n2: s.n2 || '',
      onN1: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ n1: e.target.value }),
      onN2: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ n2: e.target.value }),
      newRules: newPwRules(s.n1 || '', s.n2 || '', s.user as any, s.pass as any, null),
      cantNew: s.busy || !s.n1 || s.n1 !== s.n2 || s.n1 === s.pass,
      newLabel: s.busy ? 'Changing' : 'Change it and sign in',
      submitNew: (e: React.SubmitEvent<HTMLFormElement>) => this.submitNew(e),
      backToSignIn: () => this.setState({ newPw: '', pass: '', n1: '', n2: '', error: '' }),
      cant: s.busy || !s.user!.trim() || !s.pass,
      label: s.busy ? 'Signing in' : 'Sign in',
      nothing: !hasForm && !sso.length && !s.error,
      msgOnly: !hasForm && !!s.error,
      canEm: S.pub.emergency && S.pub.dirs.length > 0 && !s.newPw,
      toEm: () => this.setState({ em: !s.em, error: '', user: '', pass: '' }),
      emLabel: s.em ? 'Sign in with your own account' : 'Use a local account', // 2.3: emergency, or a named one such as jeremie
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Login['vals']>>;
function View(v: Vals) {
  return (
    <>
      <div
        className="area-user border-box row wrap gap-12 ink"
        style={{
          minHeight: '100vh',
          padding: '12px',
          background: '#11161c',
          fontFamily: "'Onest', 'Segoe UI', sans-serif",
          fontSize: '16px',
          lineHeight: '1.5',
        }}
      >
        {v.pic ? (
          <div
            aria-hidden="true"
            style={{
              flex: '1 1 320px',
              minWidth: '0',
              minHeight: '240px',
              borderRadius: '20px',
              backgroundColor: '#1c2430',
              backgroundImage: v.picCss,
              backgroundSize: 'cover',
              backgroundPosition: 'center',
            }}
          />
        ) : null}
        {v.noPic ? (
          <div
            aria-hidden="true"
            className="min-0 col centered middle border-box mono w-600"
            style={{ flex: '1 1 320px', overflow: 'clip', padding: '24px', fontSize: 'clamp(64px, 11vw, 160px)', lineHeight: '1.15' }}
          >
            <div>
              <span style={{ color: '#47556a' }}>k</span>
              <span style={{ color: '#47556a' }}>R</span>
              <span style={{ color: '#8fa5ff' }}>7</span>
              <span style={{ color: '#ffb870' }}>#</span>
              <span style={{ color: '#47556a' }}>v</span>
            </div>
            <div>
              <span style={{ color: '#8fa5ff' }}>2</span>
              <span style={{ color: '#47556a' }}>Q</span>
              <span style={{ color: '#47556a' }}>z</span>
              <span style={{ color: '#ffb870' }}>!</span>
              <span style={{ color: '#8fa5ff' }}>9</span>
            </div>
            <div>
              <span style={{ color: '#47556a' }}>p</span>
              <span style={{ color: '#47556a' }}>L</span>
              <span style={{ color: '#ffb870' }}>-</span>
              <span style={{ color: '#47556a' }}>w</span>
              <span style={{ color: '#8fa5ff' }}>4</span>
            </div>
            <div>
              <span style={{ color: '#47556a' }}>x</span>
              <span style={{ color: '#ffb870' }}>?</span>
              <span style={{ color: '#8fa5ff' }}>8</span>
              <span style={{ color: '#47556a' }}>T</span>
              <span style={{ color: '#47556a' }}>n</span>
            </div>
          </div>
        ) : null}
        <main className="min-0 border-box row middle centered" style={{ flex: '1 1 480px', background: '#ffffff', borderRadius: '20px', padding: '48px 32px' }}>
          <div className="col gap-20" style={{ width: '100%', maxWidth: '400px' }}>
            {v.logo ? <img src={v.logo} alt="" style={{ maxHeight: '64px', maxWidth: '260px', objectFit: 'contain', alignSelf: 'flex-start' }} /> : null}
            <h1 className="m-0 w-700" style={{ lineHeight: '1.15', letterSpacing: '-0.02em', fontSize: '40px' }}>
              {'Sign in to '}
              {v.app}
            </h1>
            {v.redOn ? (
              <p role="alert" className="m-0 w-600" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde2e2', color: '#7a0b12' }}>
                Closed by the red team. Only its members sign in, with their phone code.
              </p>
            ) : null}
            {v.welcome ? (
              <p className="m-0 pre-line break" style={{ fontSize: '18px' }}>
                {v.welcome}
              </p>
            ) : null}
            {v.notice ? (
              <div
                role="note"
                aria-label="Notice"
                className="pre-line break fs-15"
                style={{
                  padding: '14px 18px',
                  borderRadius: '14px',
                  background: '#eef1f8',
                  borderLeft: '4px solid #2346e8',
                  maxHeight: '240px',
                  overflowY: 'auto',
                }}
              >
                {v.notice}
              </div>
            ) : null}
            {v.maintMsg ? (
              <div className="break" style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>
                {v.maintMsg}
              </div>
            ) : null}
            {v.sso?.map((d, i) => (
              <a key={i} href={d?.url} className="btn main">
                {'Sign in with '}
                {d?.name}
              </a>
            ))}
            {v.orText ? (
              <p className="m-0 muted" style={{ textAlign: 'center' }}>
                or with a user name
              </p>
            ) : null}
            {v.newPw ? (
              <form onSubmit={v.submitNew} className="col gap-16 m-0">
                <div>
                  <div className="fs-14 muted">{v.user}</div>
                  <h2 className="w-700" style={{ margin: '4px 0 0', fontSize: '26px', letterSpacing: '-0.02em' }}>
                    {v.newTitle}
                  </h2>
                  <p className="muted" style={{ margin: '6px 0 0' }}>
                    {v.newText}
                  </p>
                </div>
                <div className="col gap-6">
                  <label htmlFor="n1" className="w-500">
                    New password
                  </label>
                  <input id="n1" type="password" value={v.n1} onChange={v.onN1} autoComplete="new-password" className="field" />
                </div>
                <div className="col gap-6">
                  <label htmlFor="n2" className="w-500">
                    New password, again
                  </label>
                  <input id="n2" type="password" value={v.n2} onChange={v.onN2} autoComplete="new-password" className="field" />
                </div>
                <ul className="m-0 col gap-6" style={{ padding: '14px 16px', listStyle: 'none', borderRadius: '14px', background: '#eef1f8' }}>
                  {v.newRules?.map((r, i) => (
                    <li key={i} className="row gap-10 baseline">
                      <span aria-hidden="true" style={{ flex: '0 0 18px', fontWeight: '700', color: r?.c }}>
                        {r?.mark}
                      </span>
                      <span>{r?.t}</span>
                    </li>
                  ))}
                </ul>
                {v.error ? (
                  <p role="alert" className="m-0 bad-user fs-15 break">
                    {v.error}
                  </p>
                ) : null}
                <button
                  type="submit"
                  disabled={v.cantNew}
                  className="inline-row middle centered w-600 border-box"
                  style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '0', background: '#2346e8', color: '#ffffff' }}
                >
                  {v.newLabel}
                </button>
                <button
                  type="button"
                  onClick={v.backToSignIn}
                  className="muted"
                  style={{ alignSelf: 'flex-start', border: '0', background: 'transparent', padding: '10px 0', textDecoration: 'underline', minHeight: '44px' }}
                >
                  Back to sign-in
                </button>
              </form>
            ) : null}
            {v.showForm ? (
              <form onSubmit={v.submit} className="col gap-16 m-0">
                {v.chooseDir ? (
                  <div className="col gap-6">
                    <label htmlFor="dir" className="w-500">
                      Directory
                    </label>
                    <select id="dir" value={v.dir} onChange={v.onDir} className="field">
                      {v.dirs?.map((o, i) => (
                        <option key={i} value={o?.id}>
                          {o?.name}
                        </option>
                      ))}
                    </select>
                  </div>
                ) : null}
                {v.isEm ? <div style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>Emergency account. Every use is recorded.</div> : null}
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="u" className="w-500">
                    User name
                  </label>
                  <input id="u" type="text" value={v.user} onChange={v.onUser} autoComplete="username" autoCapitalize="none" spellCheck="false" className="field" />
                </div>
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="pw" className="w-500">
                    Password
                  </label>
                  <input id="pw" type="password" value={v.pass} onChange={v.onPass} autoComplete="current-password" className="field" />
                </div>
                {v.error ? (
                  <p role="alert" className="m-0 bad-user fs-15 break">
                    {v.error}
                  </p>
                ) : null}
                <button type="submit" disabled={v.cant} className="btn main" style={{ textDecoration: 'none' }}>
                  {v.label}
                </button>
              </form>
            ) : null}
            {v.nothing ? <p className="m-0 muted">No directory is set up yet. An administrator must create the emergency account on the server first.</p> : null}
            {v.msgOnly ? (
              <p role="alert" className="m-0 bad-user fs-15">
                {v.error}
              </p>
            ) : null}
            {v.canEm ? (
              <button
                type="button"
                onClick={v.toEm}
                className="muted"
                style={{ alignSelf: 'flex-start', border: '0', background: 'transparent', padding: '10px 0', textDecoration: 'underline', minHeight: '44px' }}
              >
                {v.emLabel}
              </button>
            ) : null}
            {v.again ? (
              <details>
                <summary className="inline-row middle accent w-600" style={{ minHeight: '44px', textDecoration: 'underline', cursor: 'pointer' }}>
                  Read the notice
                </summary>
                <div role="note" aria-label="Notice" className="pre-line break fs-15" style={{ padding: '14px 18px', borderRadius: '14px', background: '#eef1f8', borderLeft: '4px solid #2346e8' }}>
                  {v.again}
                </div>
              </details>
            ) : null}
            <p className="muted" style={{ margin: '16px 0 0', fontSize: '13px' }}>
              {v.version}
            </p>
          </div>
        </main>
      </div>
    </>
  );
}
