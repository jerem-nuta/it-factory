import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { BusinessView } from '../business';
import { call } from '../core/api';
import { Base } from '../core/page';
import { S, toast } from '../core/state';

// 2.3c: the Business view, for the members of a group with the Business right
export class Business extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return { bizView: <BusinessView key="biz" call={call} toast={toast} envs={S.envNames} /> };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Business['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="business" page="Business" v={v as any}>
      <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
        <div>
          <h1 className="h1">Business view</h1>
          <p style={{ margin: '6px 0 0', color: '#5a5470', maxWidth: '80ch' }}>
            The applications and the projects of the company, what each is for, who owns it, where it runs and whether it starts on the other site after a disaster. Ask here for a new business use
            case.
          </p>
        </div>
        <div className="min-0">{v.bizView}</div>
      </div>
    </Shell>
  );
}
