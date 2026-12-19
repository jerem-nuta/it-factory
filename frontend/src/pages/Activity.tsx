import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { Base } from '../core/page';
import { toast } from '../core/state';

export interface ActivityState {
  q: string;
  rows: any[];
  more: boolean;
  done: boolean;
}

export class Activity extends Base<ActivityState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: ActivityState = { q: '', rows: [], more: false, done: false };
  componentDidMount() {
    this.read();
  }
  componentWillUnmount() {
    clearTimeout((this as any).timer);
  }
  async read(next?: boolean) {
    const q = this.state.q,
      last = next && this.state.rows.at(-1);
    try {
      const d = await call('GET', `/api/audit?q=${encodeURIComponent(q)}${last ? '&before=' + encodeURIComponent(last.at) : ''}`);
      if (q === this.state.q) this.setState((z: any) => ({ rows: last ? z.rows.concat(d.rows) : d.rows, more: d.more, done: true }));
    } catch (e) {
      toast(errorText(e));
    }
  }
  renderVals() {
    const s = this.state;
    return {
      q: s.q,
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        this.setState({ q: e.target.value });
        clearTimeout((this as any).timer);
        (this as any).timer = setTimeout(() => this.read(), 300);
      },
      rows: s.rows.map((r) => ({ ...r, who: r.who || 'Unknown' })),
      none: s.done && !s.rows.length,
      more: s.more,
      next: () => this.read(true),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Activity['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Activity" banner v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">Activity</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            Every sign-in, every password shown or copied, and every change.
          </p>
        </div>
        <div className="col gap-6">
          <label htmlFor="aq" className="w-500">
            Find
          </label>
          <input id="aq" type="search" value={v.q} onChange={v.onQ} placeholder="A person, an account, an action or an IP address" className="field" />
        </div>
        <div className="scroll-x">
          <table className="t left" style={{ width: '100%', minWidth: '760px' }}>
            <thead>
              <tr>
                <th scope="col" className="th" style={{ width: '21%' }}>
                  When
                </th>
                <th scope="col" className="th" style={{ width: '27%' }}>
                  Who
                </th>
                <th scope="col" className="th" style={{ width: '22%' }}>
                  What
                </th>
                <th scope="col" className="th" style={{ width: '30%' }}>
                  Details
                </th>
              </tr>
            </thead>
            <tbody>
              {v.rows?.map((r: any, i) => (
                <tr key={i}>
                  <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>{r?.when}</td>
                  <td className="break" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                    {r?.who}
                    <div className="fs-14 muted">{r?.ip}</div>
                  </td>
                  <td className="w-600" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                    {r?.action}
                  </td>
                  <td className="break" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                    {r?.target}
                    <div className="fs-14 muted">{r?.detail}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {v.none ? <p className="m-0 muted">Nothing matches.</p> : null}
        {v.more ? (
          <div>
            <button type="button" onClick={v.next} className="btn" style={{ textDecoration: 'none' }}>
              Show more
            </button>
          </div>
        ) : null}
      </div>
    </Shell>
  );
}
