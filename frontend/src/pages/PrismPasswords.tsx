import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Base } from '../core/page';
import { PrismPasswords as PrismPasswordsView } from '../prismpw';

// 2.7e: the passwords of Prism, reading only (prismpw.tsx): #PrismPasswords, for admins
export class PrismPasswords extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  renderVals() {
    return { view: <PrismPasswordsView /> };
  }
  render() {
    return View(this.vals());
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<PrismPasswords['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="PrismPasswords" v={v as any}>
      <div className="body col gap-18">
        <div>
          <h1 className="h1">Passwords of Prism</h1>
          <p className="m-0 muted" style={{ marginTop: 6 }}>
            What each Prism Central says of its own accounts: the admin of the Prism Central and of each cluster, nutanix on the CVMs, the AHV hosts and the IPMI.
          </p>
        </div>
        {v.view}
      </div>
    </Shell>
  );
}
