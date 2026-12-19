import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { set } from '../core/state';
import { StorageView } from '../stores';

// 2.3c: Storage, and Backup and replication, for everyone (cut for each person by the server)
export class Storage extends Base {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  renderVals() {
    return {
      storageView: (
        <StorageView
          key="storage"
          call={call}
          openVm={(ref: string) => {
            const [, cl, ...id] = ref.split(':');
            set({ over: { k: 'vm', cl, id: id.join(':') } });
          }}
        />
      ),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Storage['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Storage" v={v as any}>
      <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
        <div>
          <h1 className="h1">Storage</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
            Every cluster's containers and volume groups, how full they are and how many VMs each holds, and the storage components. A warning from 85 %, an alert from 95 %.
          </p>
        </div>
        <div className="min-0">{v.storageView}</div>
      </div>
    </Shell>
  );
}
