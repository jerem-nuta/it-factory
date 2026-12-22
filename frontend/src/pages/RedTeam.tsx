import { Shell, type ShellVals } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call } from '../core/api';
import { errorText } from '../core/words';
import { Base } from '../core/page';
import { S, toast } from '../core/state';

// 2.6d: Maintenance, Red team: who may press the red button (sample 4)
interface TeamState {
  dirs: { id: string; name: string }[];
  locals: { name: string; on: boolean; code: boolean }[];
  dir: string;
  name: string;
  picked: string[];
  code: string;
  busy: boolean;
  read: boolean;
}
export class RedTeam extends Base<TeamState> {
  state: TeamState = { dirs: [], locals: [], dir: '', name: '', picked: [], code: '', busy: false, read: false };
  async componentDidMount() {
    try {
      const v = (await call('GET', '/api/maint-admins')) as unknown as { dirs: TeamState['dirs']; locals: TeamState['locals'] };
      const t = S.red.team;
      this.setState({ dirs: v.dirs, locals: v.locals, dir: (t && t.dir) || (v.dirs[0] || { id: '' }).id, name: (t && t.name) || '', picked: (t && t.locals) || [], read: true });
    } catch (e) {
      toast(errorText(e));
    }
  }
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    return View(this.vals());
  }
  renderVals() {
    const st = this.state,
      t = S.red.team,
      frozen = S.red.on;
    return {
      read: st.read,
      frozen,
      dirs: st.dirs,
      dir: st.dir,
      onDir: (e: React.ChangeEvent<HTMLSelectElement>) => this.setState({ dir: e.target.value }),
      name: st.name,
      onName: (e: React.ChangeEvent<HTMLInputElement>) => this.setState({ name: e.target.value }),
      seen: t && t.seen.length ? t.seen.join(', ') : 'nobody yet: a member is named here at their first sign-in with a phone code',
      locals: st.locals.map((a) => {
        const n = a.name.replace(/@local$/, '');
        return {
          name: a.name,
          note: a.code ? 'phone code set' : 'no phone code yet',
          on: st.picked.includes(n),
          id: 'red-local-' + n,
          turn: () => this.setState({ picked: st.picked.includes(n) ? st.picked.filter((x) => x !== n) : [...st.picked, n] }),
        };
      }),
      noLocals: st.read && !st.locals.length,
      saved: t && t.at ? 'Saved by ' + t.by + ' on ' + t.at.slice(0, 16).replace('T', ' ') + '.' : 'Not set yet: nobody can press the red button.',
      code: st.code,
      onCode: (e: React.ChangeEvent<HTMLInputElement>) => this.setState({ code: e.target.value.replace(/\D/g, '').slice(0, 8) }),
      cantSave: st.busy || frozen || st.code.length < 6,
      save: async () => {
        this.setState({ busy: true });
        const d = await act('PUT', '/api/red/team', { dir: st.name.trim() ? st.dir : '', name: st.name.trim(), locals: st.picked, code: st.code }, 'Red team saved');
        this.setState({ busy: false, code: d ? '' : st.code });
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<RedTeam['vals']>>;
const box = { padding: '20px', border: '1px solid var(--line)', borderRadius: '16px', flex: '1 1 380px' };
function View(v: Vals) {
  return (
    <Shell area="maint" page="RedTeam" banner v={v as unknown as ShellVals}>
      <div className="grow border-box col gap-20" style={{ padding: '36px' }}>
        <div className="col gap-8">
          <h1 className="h1">Red team</h1>
          <p className="m-0 muted" style={{ maxWidth: '860px' }}>
            In an incident, one member of the red team closes IT Factory, or one menu, for everybody else: admins, maintenance admins and the emergency account included. Only the red team opens it
            again: two members together.
          </p>
          {v.frozen ? (
            <p className="m-0 w-600" style={{ color: '#b3161f' }}>
              IT Factory is closed by the red team: the red team is frozen until it is open again.
            </p>
          ) : null}
        </div>
        <div className="row wrap gap-18">
          <section className="col gap-12" style={box} aria-label="Its members">
            <h2 className="m-0" style={{ fontSize: '18px' }}>
              Its members
            </h2>
            <label htmlFor="red-dir" className="w-600">
              Directory
            </label>
            <select id="red-dir" value={v.dir} onChange={v.onDir} className="field">
              {v.dirs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
            <label htmlFor="red-group" className="w-600">
              Directory group
            </label>
            <input id="red-group" value={v.name} onChange={v.onName} maxLength={256} placeholder="IT-Factory-RedTeam" className="field" />
            <span className="fs-14 muted">Its members give a phone code at each sign-in. Seen so far: {v.seen}.</span>
            <span className="w-600">Local accounts of the red team</span>
            <span className="fs-14 muted">So that a directory taken over in the incident gives nobody a way in. Made in Maintenance admins, each with a phone code.</span>
            {v.noLocals ? <span className="fs-14">No local account yet: make them in Maintenance admins.</span> : null}
            {v.locals.map((a) => (
              <label key={a.id} htmlFor={a.id} className="row middle gap-10">
                <input id={a.id} type="checkbox" checked={a.on} onChange={a.turn} style={{ width: '20px', height: '20px' }} />
                <span>
                  <span className="w-600">{a.name}</span> <span className="fs-14 muted">{a.note}</span>
                </span>
              </label>
            ))}
          </section>
          <section className="col gap-8" style={box} aria-label="The rules">
            <h2 className="m-0" style={{ fontSize: '18px' }}>
              The rules
            </h2>
            <ul className="m-0 col gap-6" style={{ paddingLeft: '20px' }}>
              <li>A member signs in with a phone code, every time.</li>
              <li>At least two members, so that two can open it again.</li>
              <li>Changed here by a maintenance admin with a fresh phone code; Activity and syslog say it.</li>
              <li>
                <b>Frozen while IT Factory is closed:</b> nobody joins the red team then.
              </li>
              <li>
                The emergency account is closed too. If no member can sign in any more, the last way is on the console of the server, as root: <code>sudo bash scripts/red.sh open</code>, in syslog.
              </li>
            </ul>
          </section>
        </div>
        <div className="row wrap middle gap-12" style={{ padding: '16px 20px', border: '1px solid var(--line)', borderRadius: '16px', background: 'var(--soft)' }}>
          <p className="m-0 grow" style={{ flex: '1 1 300px' }}>
            {v.saved}
          </p>
          <label htmlFor="red-team-code" className="w-600">
            Your phone code
          </label>
          <input id="red-team-code" value={v.code} onChange={v.onCode} inputMode="numeric" autoComplete="one-time-code" className="field" style={{ maxWidth: '180px' }} />
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark">
            Save
          </button>
        </div>
      </div>
    </Shell>
  );
}
