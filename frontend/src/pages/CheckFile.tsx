import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { CheckView } from '../lint';

// 2.3c: Check a file (Administration): the checks of what people paste, for any file
export class CheckFile extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return { checkView: <CheckView key="ck" call={call} /> };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<CheckFile['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="CheckFile" v={v as any}>
      <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
        <div>
          <h1 className="h1">Check a file</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
            {
              'Paste or choose a file to check it before you use it: cloud-init, YAML, JSON, a shell script, a Windows answer file or a Kickstart file. It says the line of each mistake, and when a password is in clear. Nothing is kept. The same checks run wherever you paste in '
            }
            {v.app}.
          </p>
        </div>
        <div className="min-0">{v.checkView}</div>
      </div>
    </Shell>
  );
}
