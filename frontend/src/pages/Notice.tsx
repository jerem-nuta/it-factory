import { errorText } from '../core/words';
import type { Shown } from '../core/shown';
import { call, load } from '../core/api';
import { Base } from '../core/page';
import { go, landing, takeAfter } from '../core/router';
import { S, root, set } from '../core/state';

export interface NoticeState {
  busy: boolean;
  bad: string;
}

// 2.5d (Jerem, 18 December 20:34: "Once someone accepts the disclaimer you don't have to keep it no ?"): the notice of the sign-in page, after
// the right password and before anything opens; once for each person, and again when its text changes. After a provider (single sign-on) the
// page is opened from its address, and the text comes from the sign-in page.
export class Notice extends Base<NoticeState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: NoticeState = { busy: false, bad: '' };
  async accept() {
    if (this.state.busy) return;
    this.setState({ busy: true, bad: '' });
    try {
      const d = await call('POST', '/api/login/accept');
      if (d.code) {
        S.pending = d;
        S.codeSetup = null;
        return go('Code');
      }
      S.pending = null;
      await load();
      const to = takeAfter() || landing();
      if (location.hash === '#' + to) root!.move();
      else go(to);
    } catch (x) {
      if (/password again/.test(errorText(x))) return this.leave(errorText(x));
      this.setState({ busy: false, bad: errorText(x) });
    }
  }
  leave(msg?: string) {
    S.pending = null;
    S.loginMsg = msg || '';
    go('Login');
    set({});
  }
  renderVals() {
    return {
      text: (S.pending && S.pending.notice) || S.pub.look?.notice || '',
      busy: this.state.busy,
      bad: this.state.bad,
      accept: () => this.accept(),
      leave: () => this.leave(),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Notice['vals']>>;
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
            <h1 className="m-0 w-700" style={{ fontSize: '34px', lineHeight: '1.15', letterSpacing: '-0.02em' }}>
              Before you go on
            </h1>
            <p className="m-0 muted">Read this notice and accept it. It is asked once: you see it again only when its text changes.</p>
            <div role="note" aria-label="Notice" className="pre-line break" style={{ padding: '16px 18px', borderRadius: '14px', background: '#eef1f8', borderLeft: '4px solid #2346e8' }}>
              {v.text}
            </div>
            {v.bad ? (
              <p role="alert" className="m-0 bad-user fs-15">
                {v.bad}
              </p>
            ) : null}
            <button type="button" onClick={v.accept} disabled={v.busy} autoFocus={v.yes} className="btn main">
              I have read and accept it
            </button>
            <button
              type="button"
              onClick={v.leave}
              className="muted"
              style={{ alignSelf: 'flex-start', border: '0', background: 'transparent', padding: '10px 0', textDecoration: 'underline', minHeight: '44px' }}
            >
              Do not accept, go back
            </button>
          </div>
        </main>
      </div>
    </>
  );
}
