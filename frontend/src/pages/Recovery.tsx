import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call, load } from '../core/api';
import { Base } from '../core/page';
import { S, toast } from '../core/state';
import { DrView } from '../dr';

// 2.3: Administration, DNS. Namespaces: a domain, its DNS servers, the subnets whose scans ask them.
// 2.3c: Disaster recovery, for everyone (admins see the plans, the pairs, the requests to answer and the settings)
export class Recovery extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return { drView: <DrView key="dr" call={call} accounts={S.accounts || []} toast={toast} onAnswered={load} /> }; // 2.5c: load, for the number in the menu
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Recovery['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Recovery" v={v as any}>
      <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
        <div>
          <h1 className="h1">Disaster recovery</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
            Recovery plans between two Prism Centrals, read at each reading of Prism Central. IT Factory checks their network mappings, creates what is missing, and writes only after a check.
          </p>
        </div>
        <div className="min-0">{v.drView}</div>
      </div>
    </Shell>
  );
}
