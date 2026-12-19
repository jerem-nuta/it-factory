import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { MyCloudsView } from '../clouds';
import { call } from '../core/api';
import { Base } from '../core/page';
import { toast } from '../core/state';

export class MyClouds extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return { myCloudsView: <MyCloudsView key="myclouds" call={call} toast={toast} /> };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<MyClouds['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="MyClouds" v={v as any}>
      <div className="grow border-box col gap-24" style={{ padding: '36px' }}>
        <div>
          <h1 className="h1">My clouds</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
            Your own cloud accounts, beside My secrets: a sandbox, a subscription of your own. Only you see what they hold.
          </p>
        </div>
        <div className="min-0">{v.myCloudsView}</div>
      </div>
    </Shell>
  );
}
