import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { S, toast } from '../core/state';
import { SecurityView } from '../security';

// 2.4a: Security, for everyone (cut for each person by the server: itfactory/security.py)
export class Security extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return { securityView: <SecurityView key="security" call={call} toast={toast} admin={S.role === 'Admin'} /> };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Security['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Security" v={v as any}>
      <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
        <div>
          <h1 className="h1">Security</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
            The protections IT Factory reads, drawn around what you choose: Nutanix Flow from 2.4a, Kubernetes from 2.4c; NSX and the clouds' own rules come in a later version. Reading only: a rule is
            changed where it lives.
          </p>
        </div>
        <div className="min-0">{v.securityView}</div>
      </div>
    </Shell>
  );
}
