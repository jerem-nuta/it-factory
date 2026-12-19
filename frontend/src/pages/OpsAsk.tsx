import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S, set, toast } from '../core/state';
import { OpsAskView } from '../opsask';

// 2.5a: what people ask of IT operations (opsask.js): #OpsAsk/policy, /container, /copies
export class OpsAsk extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    const sent = (d: any) => {
      if (d.state) set(d.state);
      S.demOpen = d.id;
      go('Demands');
    };
    return { opsAskView: <OpsAskView key={'opsask' + location.hash} call={call} toast={toast} sent={sent} /> };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<OpsAsk['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Demands" v={v as any}>
      <div className="grow border-box col gap-24" style={{ padding: '36px' }}>
        <div className="min-0">{v.opsAskView}</div>
      </div>
    </Shell>
  );
}
