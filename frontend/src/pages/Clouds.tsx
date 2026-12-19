import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { CloudsView } from '../clouds';
import { call } from '../core/api';
import { Base } from '../core/page';
import { S, toast } from '../core/state';

// 2.3c: Administration, Places and links (the map of the whole company)
// 2.4c: Administration, Clouds (admins) and My clouds (everyone), as screens 14 and 15 of the sample
export class Clouds extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return { cloudsView: <CloudsView key="clouds" call={call} toast={toast} envNames={S.envNames || []} /> };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Clouds['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Clouds" banner v={v as any}>
      <div className="grow border-box col gap-24" style={{ padding: '36px' }}>
        <div>
          <h1 className="h1">Clouds</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
            {"The company's cloud providers and accounts: who owns each, who sees it, where it sits on the map. Kept and drawn in 2.4c: "}
            {v.app}
            {' calls no cloud API, nothing leaves the lab.'}
          </p>
        </div>
        <div className="min-0">{v.cloudsView}</div>
      </div>
    </Shell>
  );
}
