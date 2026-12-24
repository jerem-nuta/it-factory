import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S, set } from '../core/state';
import { AdResetAsk } from '../adreset';

// 2.7e: Reset an AD password, a built-in form of IT demands (adreset.tsx): #AdReset
export class AdReset extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    const sent = (d: { id: string; state?: unknown }) => {
      if (d.state) set(d.state as Parameters<typeof set>[0]);
      S.demOpen = d.id;
      go('Demands');
    };
    return { view: <AdResetAsk sent={sent} back={() => go('Demands')} /> };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<AdReset['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Demands" v={v as any}>
      <div className="grow border-box col gap-24" style={{ padding: '36px' }}>
        <div className="min-0">{v.view}</div>
      </div>
    </Shell>
  );
}
