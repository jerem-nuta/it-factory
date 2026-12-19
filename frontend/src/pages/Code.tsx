import { errorText } from '../core/words';
import type { Shown } from '../core/shown';
import qrcode from 'qrcode-generator';
import { call, load } from '../core/api';
import { Base } from '../core/page';
import { go, landing, takeAfter } from '../core/router';
import { S, root, set } from '../core/state';
import { recFile } from '../core/tags';

export interface CodeState {
  code?: string;
  rec?: boolean;
  codes?: null | string[];
  bad?: string;
  busy?: boolean;
}

// ---------- phone code: the second step of the sign-in, and the page of each person
export function QR(text: string) {
  const q = qrcode(0, 'M');
  q.addData(text);
  q.make();
  const n = q.getModuleCount();
  let d = '';
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) d += 'M' + c + ' ' + r + 'h1v1h-1z';
  return (
    <svg viewBox={'0 0 ' + n + ' ' + n} width="100%" role="img" aria-label="Picture to scan with your phone" shapeRendering="crispEdges" style={{ display: 'block' }}>
      <path d={d} fill="#000000" />
    </svg>
  );
}

export class Code extends Base<CodeState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const pd = S.pending || {},
      mine = S.codeSetup || null;
    (this as any).mine = !!mine;
    (this as any).first = (this as any).mine || pd.code === 'setup';
    (this as any).key = (mine || pd).key || '';
    (this as any).uri = (mine || pd).uri || '';
    this.state = { code: '', rec: false, codes: S.newCodes || null, bad: '', busy: false }; // the page opens again once signed in: the codes wait in S
  }
  after() {
    if ((this as any).mine) return go('MyCode');
    const to = takeAfter() || landing();
    if (location.hash === '#' + to) root!.move();
    else go(to);
  }
  async enter() {
    const s = this.state,
      short = s.rec ? s.code!.replace('-', '').length !== 8 : s.code!.length !== 6;
    if (s.busy || short) return;
    this.setState({ busy: true, bad: '' });
    try {
      if ((this as any).mine) {
        const d = await call('POST', '/api/code/confirm', { code: s.code as any });
        S.codeSetup = null;
        if (d.state) set(d.state);
        return this.setState({ codes: d.codes, busy: false });
      }
      const d = await call('POST', '/api/login/code', { code: s.code as any, recovery: s.rec });
      S.pending = null;
      if (d.codes && d.codes.length) S.newCodes = d.codes;
      await load();
      if (!S.newCodes) this.after();
    } catch (x) {
      if (/password again|Try again in/.test(errorText(x))) {
        S.pending = null;
        S.loginMsg = errorText(x);
        go('Login');
        return set({});
      }
      this.setState({ busy: false, code: '', bad: errorText(x) });
    }
  }
  renderVals() {
    const s = this.state,
      short = s.rec ? s.code!.replace('-', '').length !== 8 : s.code!.length !== 6;
    return {
      asking: !s.codes,
      codes: s.codes,
      dlCodes: () => recFile(s.codes as any),
      savedCodes: () => {
        S.newCodes = null;
        this.after();
      },
      first: (this as any).first,
      next: !(this as any).first,
      qr: (this as any).first && !s.codes && (this as any).uri ? QR((this as any).uri) : null,
      key: ((this as any).key.match(/.{1,4}/g) || []).join(' '),
      code: s.code,
      codeLabel: s.rec ? 'Recovery code' : 'Code',
      im: s.rec ? 'text' : 'numeric',
      ac: s.rec ? 'off' : 'one-time-code',
      onCode: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) =>
        this.setState({
          code: s.rec
            ? e.target.value
                .toLowerCase()
                .replace(/[^a-z0-9-]/g, '')
                .slice(0, 9)
            : e.target.value.replace(/\D/g, '').slice(0, 6),
          bad: '',
        }),
      onKey: (e: React.KeyboardEvent<HTMLInputElement>) => {
        if (e.key === 'Enter') this.enter();
      },
      short: short || s.busy,
      bad: s.bad,
      enter: () => this.enter(),
      btn: s.busy ? 'Checking' : (this as any).mine ? 'Turn on' : 'Sign in',
      toggleRec: () => this.setState({ rec: !s.rec, code: '', bad: '' }),
      recLabel: s.rec ? 'Use the phone code instead' : 'Use a recovery code instead',
      help: (this as any).first
        ? 'Any of these apps reads the picture: Microsoft Authenticator (choose "Other account"), Okta Verify (choose "Other"), Google Authenticator, FreeOTP or KeePassXC. The phone never talks to ' +
          S.app +
          '.'
        : 'Lost your phone? Use a recovery code, or ask an admin to reset your phone code.',
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Code['vals']>>;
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
            {v.asking ? (
              <>
                {v.first ? (
                  <>
                    <h1 className="m-0 w-700" style={{ lineHeight: '1.15', letterSpacing: '-0.02em', fontSize: '34px' }}>
                      Set up your phone code
                    </h1>
                    <ol className="m-0 col gap-16" style={{ paddingLeft: '22px' }}>
                      <li>On your phone, open a code app, such as Microsoft Authenticator or Google Authenticator.</li>
                      <li>
                        Add an account, and scan this:
                        <div style={{ marginTop: '10px', width: '188px', padding: '10px', border: '1px solid #dce1ee', borderRadius: '16px' }}>{v.qr}</div>
                        <div className="fs-15 muted" style={{ marginTop: '8px' }}>
                          Or type this key:
                        </div>
                        <div className="mono fs-15 break">{v.key}</div>
                      </li>
                      <li>Enter the 6 digits it shows.</li>
                    </ol>
                  </>
                ) : null}
                {v.next ? (
                  <>
                    <h1 className="m-0 w-700" style={{ lineHeight: '1.15', letterSpacing: '-0.02em', fontSize: '34px' }}>
                      Enter your phone code
                    </h1>
                    <p className="m-0 muted">
                      {'The 6 digits that your code app shows for '}
                      {v.app}.
                    </p>
                  </>
                ) : null}
                <div className="col gap-6">
                  <label htmlFor="code" className="w-500">
                    {v.codeLabel}
                  </label>
                  <input
                    id="code"
                    type="text"
                    inputMode={v.im as any}
                    autoComplete={v.ac}
                    autoFocus={v.yes}
                    value={v.code}
                    onChange={v.onCode}
                    onKeyDown={v.onKey}
                    className="border-box same-font ink mono"
                    style={{
                      width: '100%',
                      padding: '0 14px',
                      background: '#ffffff',
                      border: '1px solid #8a94b3',
                      borderRadius: '12px',
                      fontSize: '24px',
                      letterSpacing: '0.2em',
                      minHeight: '56px',
                    }}
                  />
                </div>
                {v.bad ? (
                  <p role="alert" className="m-0 bad-user fs-15">
                    {v.bad}
                  </p>
                ) : null}
                <button type="button" onClick={v.enter} disabled={v.short} className="btn main" style={{ textDecoration: 'none' }}>
                  {v.btn}
                </button>
                {v.next ? (
                  <button
                    type="button"
                    onClick={v.toggleRec}
                    className="accent w-600"
                    style={{ alignSelf: 'flex-start', minHeight: '44px', padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}
                  >
                    {v.recLabel}
                  </button>
                ) : null}
                <p className="m-0 muted fs-15">{v.help}</p>
                <a href="#Login" style={{ padding: '8px 0' }}>
                  Back
                </a>
              </>
            ) : null}
            {v.codes ? (
              <>
                <h1 className="m-0 w-700" style={{ fontSize: '34px', lineHeight: '1.15', letterSpacing: '-0.02em' }}>
                  Phone code is on
                </h1>
                <div className="col gap-12" style={{ padding: '16px', borderRadius: '14px', background: '#fff4d6', color: '#4a2f00' }}>
                  <p className="m-0 w-600">Your recovery codes</p>
                  <p className="m-0 fs-15">Keep them somewhere safe, away from your phone, such as in KeePass or on paper. Each one works once, instead of a phone code. They are shown only now.</p>
                  <ol
                    aria-label="Recovery codes"
                    className="m-0 mono fs-15"
                    style={{ paddingLeft: '28px', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: '6px 20px' }}
                  >
                    {v.codes?.map((rc, i) => (
                      <li key={i}>{rc}</li>
                    ))}
                  </ol>
                  <div className="row wrap gap-8">
                    <button type="button" onClick={v.dlCodes} className="btn" style={{ textDecoration: 'none' }}>
                      Download
                    </button>
                    <button type="button" onClick={v.savedCodes} className="btn main" style={{ textDecoration: 'none' }}>
                      I saved them
                    </button>
                  </div>
                </div>
              </>
            ) : null}
          </div>
        </main>
      </div>
    </>
  );
}
