import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { load } from '../core/api';
import { endText } from '../core/dates';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S, toast } from '../core/state';

export class Closed extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state = {};
  renderVals() {
    return {
      msg: S.closed!.msg,
      endText: endText(S.closed!.until),
      again: async () => {
        if (await load()) go('Main');
        else toast('Still under maintenance');
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Closed['vals']>>;
function View(v: Vals) {
  return (
    <>
      <div
        className="area-user border-box row middle centered ink"
        style={{
          minHeight: '100vh',
          padding: '24px',
          background: '#11161c',
          fontFamily: "'Onest', 'Segoe UI', sans-serif",
          fontSize: '17px',
          lineHeight: '1.5',
        }}
      >
        <main className="border-box col gap-16" style={{ width: '100%', maxWidth: '560px', background: '#ffffff', borderRadius: '20px', padding: '48px 40px' }}>
          <span className="fixed-size row middle centered accent" style={{ borderRadius: '12px', background: '#e3e9ff', width: '56px', height: '56px' }}>
            <Icon name="wrench" size={26} />
          </span>
          <h1 className="h1">
            {v.app}
            {' is under maintenance'}
          </h1>
          <p className="m-0 break">{v.msg}</p>
          {v.endText ? <p className="m-0 muted">{v.endText}</p> : null}
          <div className="row wrap middle gap-16" style={{ marginTop: '8px' }}>
            <button type="button" onClick={v.again} className="btn main" style={{ textDecoration: 'none' }}>
              Check again
            </button>
            <a href="#Login" style={{ padding: '10px 0' }}>
              Sign in as an admin
            </a>
          </div>
        </main>
      </div>
    </>
  );
}
