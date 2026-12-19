import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act } from '../core/api';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S } from '../core/state';
import { recFile } from '../core/tags';
import type { MouseEvent } from 'react';

export interface MyCodeState {
  codes: null | string[];
  off: boolean;
  busy: boolean;
}

export class MyCode extends Base<MyCodeState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: MyCodeState = { codes: null, off: false, busy: false };
  async setup(e: MouseEvent<HTMLAnchorElement, MouseEvent<Element, globalThis.MouseEvent>>) {
    e.preventDefault();
    const d = await act('POST', '/api/code/start');
    if (d) {
      S.codeSetup = d;
      go('Code');
    }
  }
  renderVals() {
    const s = this.state,
      c = S.code || {},
      on = !!c.on,
      rules = {
        no: 'Not used in ' + S.app + ' at the moment.',
        choose: 'Each person chooses.',
        admin: 'Required for admins, your choice for the others.',
        all: 'Required for everyone.',
      };
    return {
      on,
      off: !on && c.rule !== 'no' && c.here,
      stText: on ? 'On' : 'Off',
      stBg: on ? '#d8f3e6' : '#eef1f8',
      stFg: on ? '#07452f' : '#101a3a',
      left: c.left + ' of 10',
      rule: c.here ? (rules as any)[c.rule] : 'You sign in through a provider: it asks for its own second step.',
      setup: (e: React.MouseEvent<HTMLAnchorElement, MouseEvent>) => this.setup(e),
      newCodes: async () => {
        const d = await act('POST', '/api/code/recovery', undefined, 'New recovery codes made. The old ones no longer work.');
        if (d) this.setState({ codes: d.codes });
      },
      canOff: !c.must,
      must: c.must ? 'The admins require it for ' + (c.rule === 'all' ? 'everyone' : 'admins') + ', so it stays on.' : '',
      offLabel: s.off ? 'Click again to turn off' : 'Turn off',
      turnOff: async () => {
        if (!s.off) return this.setState({ off: true });
        if (await act('DELETE', '/api/code', undefined, 'Phone code turned off')) this.setState({ off: false, codes: null });
      },
      codes: s.codes,
      dlCodes: () => recFile(s.codes as any),
      savedCodes: () => this.setState({ codes: null }),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<MyCode['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="MyCode" v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">Phone code</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            A second step after your password: 6 digits from an app on your phone or PC.
          </p>
        </div>
        <div className="col gap-20" style={{ maxWidth: '760px' }}>
          <section aria-label="Phone code" className="card">
            <dl className="m-0 fs-15" style={{ display: 'grid', gridTemplateColumns: 'minmax(150px, max-content) 1fr', gap: '10px 24px' }}>
              <dt className="muted">Phone code</dt>
              <dd className="m-0">
                <span style={{ padding: '1px 10px', borderRadius: '8px', fontWeight: '600', background: v.stBg, color: v.stFg }}>{v.stText}</span>
              </dd>
              {v.on ? (
                <>
                  <dt className="muted">Recovery codes left</dt>
                  <dd className="m-0">{v.left}</dd>
                </>
              ) : null}
              <dt className="muted">Rule</dt>
              <dd className="m-0">{v.rule}</dd>
            </dl>
            {v.off ? (
              <>
                <p className="m-0 muted">
                  {'After your password, '}
                  {v.app}
                  {
                    ' will also ask for the 6 digits shown by an app: Microsoft Authenticator (choose "Other account"), Okta Verify (choose "Other"), Google Authenticator, FreeOTP, or KeePassXC on your PC. The app needs no Internet and never talks to '
                  }
                  {v.app}.
                </p>
                <div>
                  <a href="#Code" onClick={v.setup as any} className="btn main">
                    Turn on
                  </a>
                </div>
              </>
            ) : null}
            {v.on ? (
              <>
                <div className="row wrap gap-8">
                  <a href="#Code" onClick={v.setup as any} className="btn">
                    Set up a new phone
                  </a>
                  <button type="button" onClick={v.newCodes} className="btn" style={{ textDecoration: 'none' }}>
                    New recovery codes
                  </button>
                  {v.canOff ? (
                    <button
                      type="button"
                      onClick={v.turnOff}
                      className="inline-row middle centered gap-8 w-600 border-box bad-user"
                      style={{
                        minHeight: '46px',
                        padding: '0 20px',
                        borderRadius: '12px',
                        textDecoration: 'none',
                        border: '1px solid #e6bdb9',
                        background: '#ffffff',
                      }}
                    >
                      {v.offLabel}
                    </button>
                  ) : null}
                </div>
                {v.must ? <p className="m-0 muted fs-15">{v.must}</p> : null}
              </>
            ) : null}
            {v.codes ? (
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
            ) : null}
          </section>
        </div>
      </div>
    </Shell>
  );
}
