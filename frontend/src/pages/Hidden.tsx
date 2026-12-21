import { Shell, type ShellVals } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act } from '../core/api';
import { menuOf } from '../core/menus';
import { Base } from '../core/page';
import { S } from '../core/state';

// 2.6d: the address of a menu that this person's groups do not see (sample 3), or that the red team closed
export class Hidden extends Base<{ why: string; busy: boolean }> {
  state = { why: '', busy: false };
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    return View(this.vals());
  }
  renderVals() {
    const page = location.hash.slice(1).split('/')[0],
      key = menuOf(page),
      label = (S.menus.labels || {})[key] || 'This menu',
      red = S.red.on && S.red.menu === key,
      asked = (S.menus.asked || []).filter((a) => a.menu === key).slice(-1)[0];
    return {
      label,
      red,
      redAt: (S.red.at || '').slice(11, 16),
      asked: !!asked && asked.open,
      answered: !!asked && !asked.open,
      said: asked && asked.said ? asked.said : 'No answer written',
      askedAt: asked ? asked.at.slice(0, 16).replace('T', ' ') : '',
      why: this.state.why,
      onWhy: (e: React.ChangeEvent<HTMLInputElement>) => this.setState({ why: e.target.value }),
      cantAsk: this.state.busy,
      ask: async () => {
        this.setState({ busy: true });
        await act('POST', '/api/menus/ask', { menu: key, why: this.state.why.trim() }, 'Asked: an admin answers in Menus and groups');
        this.setState({ busy: false, why: '' });
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Hidden['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Hidden" v={v as unknown as ShellVals}>
      <div className="grow border-box col gap-20" style={{ padding: '36px', maxWidth: '900px' }}>
        {v.red ? (
          <>
            <h1 className="h1" style={{ color: '#b3161f' }}>
              {v.label} is closed
            </h1>
            <p className="m-0">The red team closed it at {v.redAt}, for everybody but the red team. It opens again when the red team says so. Nothing you entered is lost.</p>
          </>
        ) : (
          <>
            <h1 className="h1">Not shown to you</h1>
            <p className="m-0">
              {v.label} is not in your menu: your groups do not see it. An admin gives menus to groups in Administration, People, Menus and groups. The server refuses its calls too, and this visit is
              in Activity.
            </p>
            {v.asked ? (
              <p className="m-0 w-600">You asked for it on {v.askedAt}. An admin answers in Menus and groups.</p>
            ) : (
              <div className="col gap-10" style={{ padding: '18px 20px', border: '1px solid var(--rule)', borderRadius: '16px' }}>
                {v.answered ? <p className="m-0">Your last ask was answered: {v.said}</p> : null}
                <label htmlFor="hidden-why" className="w-600">
                  Ask for {v.label}
                </label>
                <input id="hidden-why" value={v.why} onChange={v.onWhy} maxLength={300} placeholder="Why you need it" className="field" />
                <div>
                  <button type="button" onClick={v.ask} disabled={v.cantAsk} className="btn dark">
                    Ask the admins
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </Shell>
  );
}
