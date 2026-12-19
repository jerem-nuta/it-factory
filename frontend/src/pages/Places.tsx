import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { S, set, toast } from '../core/state';
import { PlacesEditor } from '../places';

export class Places extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return {
      placesView: <PlacesEditor key="places" data={S.places} elements={S.elements} teams={S.teams} call={call} act={{ done: (d: any) => d && d.state && set(d.state) }} toast={toast} />,
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Places['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Places" banner v={v as any}>
      <div className="grow border-box col gap-24" style={{ padding: '36px' }}>
        <div>
          <h1 className="h1">Places and links</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
            The regions, sites, rooms, rows and racks of the map of the whole company, the lines between regions and sites, and where each component is. Users never see the racks; they see a site only
            where they have something.
          </p>
        </div>
        <div className="min-0">{v.placesView}</div>
      </div>
    </Shell>
  );
}
