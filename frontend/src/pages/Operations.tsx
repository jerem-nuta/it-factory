import { accName } from '../core/accounts';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { S, set, toast } from '../core/state';
import { ItopsView } from '../itops';

// 2.5a: Administration, IT operations: the workflows that change Prism Central
export class Operations extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return {
      itopsView: <ItopsView key={'itops' + location.hash} call={call} toast={toast} set={set} accounts={S.accounts.filter((a) => !a.approval).map((a) => ({ id: a.id, name: accName(a) }))} />,
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Operations['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Operations" banner v={v as any}>
      <div className="grow border-box col gap-24" style={{ padding: '36px' }}>
        <div className="min-0">{v.itopsView}</div>
      </div>
    </Shell>
  );
}
