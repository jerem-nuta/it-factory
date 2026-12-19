import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { BreakGlassView } from '../breakglass';
import { call, load } from '../core/api';
import { download } from '../core/browser';
import { Base } from '../core/page';
import { toast } from '../core/state';

// 2.3c: the break-glass export, on the Maintenance view
export class BreakGlass extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return {
      title: 'Break-glass export',
      subtitle: 'The passwords that rebuild the lab, the master key and the emergency password, in one file locked with a password of its own. It opens without IT Factory, offline.',
      bgView: <BreakGlassView key="bg" call={call} toast={toast} download={download} onMade={load} />, // the menu's count of what changed since the last file
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<BreakGlass['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="BreakGlass" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0" style={{ color: '#4f6664', marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="min-0">{v.bgView}</div>
      </div>
    </Shell>
  );
}
