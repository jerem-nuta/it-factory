import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { go } from '../core/router';
import { toast } from '../core/state';
import { KeysView } from '../keys';

// 2.4b: Maintenance, Keys: the master key, the vault key, the key shares, the read-only servers that use them
export class Keys extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return {
      title: 'Keys',
      subtitle: "The keys that open IT Factory's data, who holds the shares, and the read-only servers that use them.",
      keysView: <KeysView key="keys" call={call} toast={toast} go={go} />,
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Keys['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Keys" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0" style={{ color: '#4f6664', marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="min-0">{v.keysView}</div>
      </div>
    </Shell>
  );
}
