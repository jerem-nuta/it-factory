import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { go } from '../core/router';
import { set } from '../core/state';
import { BackupsView } from '../stores';

export class Backups extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return {
      backupsView: (
        <BackupsView
          key="backups"
          call={call}
          openVm={(ref: string) => {
            const [, cl, ...id] = ref.split(':');
            set({ over: { k: 'vm', cl, id: id.join(':') } });
          }}
          onMap={(ref: string) => {
            set({ wmNav: { at: { lv: 'focus', ref }, back: [], fwd: [], ctx: {} }, mapView: 'world' });
            go('DepMap');
          }}
        />
      ),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Backups['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Backups" v={v as any}>
      <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
        <div>
          <h1 className="h1">Backup and replication</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
            Every protection policy and protection domain, where its copies go, how often, the newest copy of each VM and whether its RPO is met; the VMs nothing protects.
          </p>
        </div>
        <div className="min-0">{v.backupsView}</div>
      </div>
    </Shell>
  );
}
