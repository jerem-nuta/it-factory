import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { saveFrom } from '../core/browser';
import { Base } from '../core/page';
import { toast } from '../core/state';
import { PitrView } from '../pitr';

// 2.5f: Maintenance, Restore to any minute
export class Minute extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return {
      title: 'Restore to any minute',
      subtitle: 'A full backup each week, the differences each night and every change as it happens, encrypted, in a bucket of Nutanix Objects.',
      minuteView: <PitrView key="minute" call={call} toast={toast} take={(name: string) => saveFrom('GET', `/api/pitr/file/${name}`)} />,
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Minute['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Minute" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0" style={{ color: '#4f6664', marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="min-0">{v.minuteView}</div>
      </div>
    </Shell>
  );
}
