import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { call, signOut } from '../core/api';
import { Base } from '../core/page';
import { S } from '../core/state';

// 2.3: the address of a Maintenance page, for someone outside the Maintenance view
export class MaintLocked extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  componentDidMount() {
    call('GET', '/api/maint-admins').catch(() => {}); // the server writes the refusal in Activity
  }
  renderVals() {
    const need = !!(S.mv && S.mv.needCode);
    return {
      why: need
        ? 'You are in the group of maintenance admins, but you signed in without your phone code. Sign in again: the code is asked, then the Maintenance view opens.'
        : S.role === 'Admin'
          ? 'You are an admin, but not a maintenance admin. Deployment and recovery, Updates, Add-ons, Replication, Database and Maintenance mode are in the Maintenance view, for the directory group that maintenance admins choose and for local accounts.'
          : 'This page is in the Maintenance view, for maintenance admins.',
      backTo: S.role === 'Admin' ? 'Settings' : 'Main',
      needCode: need,
      signOut,
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<MaintLocked['vals']>>;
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
        <main className="border-box col gap-16" style={{ width: '100%', maxWidth: '600px', background: '#ffffff', borderRadius: '20px', padding: '48px 40px' }}>
          <span className="fixed-size row middle centered" style={{ width: '56px', height: '56px', borderRadius: '14px', background: '#fde8e6', color: '#7a0f15' }}>
            <Icon name="padlock" size={28} />
          </span>
          <h1 className="m-0 w-700" style={{ fontSize: '30px', lineHeight: '1.2', letterSpacing: '-0.02em' }}>
            This page is for maintenance admins
          </h1>
          <p className="m-0">{v.why}</p>
          <p className="m-0 muted fs-15">This visit is written in Activity. The server checks the right on every address of these pages, not only in the menu.</p>
          <div className="row wrap gap-12" style={{ marginTop: '8px' }}>
            <a
              href={v.backTo}
              className="inline-row middle centered w-600"
              style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', textDecoration: 'none', background: '#2346e8', color: '#ffffff' }}
            >
              Back
            </a>
            {v.needCode ? (
              <a
                href="#Login"
                onClick={v.signOut}
                className="inline-row middle centered w-600 ink"
                style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', textDecoration: 'none', border: '1px solid #dce1ee' }}
              >
                Sign in again with your phone code
              </a>
            ) : null}
          </div>
        </main>
      </div>
    </>
  );
}
