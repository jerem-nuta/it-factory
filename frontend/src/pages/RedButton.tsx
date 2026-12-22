import { Shell, type ShellVals } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act } from '../core/api';
import { Base } from '../core/page';
import { S, toast } from '../core/state';

// 2.6d: the red button, for the members of the red team (Jerem, 20 December 2026, 07:39 and 07:41; samples 5 and 7)
interface RedState {
  menu: string;
  why: string;
  code: string;
  busy: boolean;
}
const time = (x: string) => (x || '').slice(0, 16).replace('T', ' ');

export class RedButton extends Base<RedState> {
  state: RedState = { menu: '', why: '', code: '', busy: false };
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    return View(this.vals());
  }
  renderVals() {
    const r = S.red,
      st = this.state,
      m = S.menus,
      mine = r.ask && r.ask.by === S.me.id;
    const keys = (m.keys || []).filter((k) => k !== 'databases');
    return {
      on: r.on,
      what: r.menu ? (m.labels || {})[r.menu] || r.menu : 'All of IT Factory',
      since: time(r.at),
      by: r.by || '',
      reason: r.why || '',
      asked: r.ask ? r.ask.name + ' asked at ' + time(r.ask.at).slice(11) : '',
      mineAsked: !!mine,
      openText: r.ask && !mine ? 'Open it again, with ' + r.ask.name : 'Ask to open it again',
      out: String(r.out || 0),
      stopped: (r.stopped || []).length ? (r.stopped || []).join('; ') : 'none',
      refused: String(r.refused || 0),
      isAll: !st.menu,
      menus: keys.map((k) => ({ value: k, label: (m.labels || {})[k] || k })),
      menu: st.menu,
      onMenu: (e: React.ChangeEvent<HTMLSelectElement>) => this.setState({ menu: e.target.value }),
      all: () => this.setState({ menu: '' }),
      one: () => this.setState({ menu: st.menu || keys[0] || '' }),
      why: st.why,
      onWhy: (e: React.ChangeEvent<HTMLTextAreaElement>) => this.setState({ why: e.target.value }),
      code: st.code,
      onCode: (e: React.ChangeEvent<HTMLInputElement>) => this.setState({ code: e.target.value.replace(/\D/g, '').slice(0, 8) }),
      cantClose: st.busy || !st.why.trim() || st.code.length < 6,
      cantOpen: st.busy || st.code.length < 6 || !!mine,
      close: async () => {
        if (
          !window.confirm(
            st.menu ? 'Close ' + ((m.labels || {})[st.menu] || st.menu) + ' for everybody but the red team?' : 'Close IT Factory for everybody but the red team? They are signed out at once.',
          )
        )
          return;
        this.setState({ busy: true });
        const d = await act('POST', '/api/red/close', { menu: st.menu, why: st.why.trim(), code: st.code }, 'Closed');
        this.setState({ busy: false, code: '', why: d ? '' : st.why });
      },
      open: async () => {
        this.setState({ busy: true });
        const d = await act('POST', '/api/red/open', { code: st.code });
        this.setState({ busy: false, code: '' });
        if (d) toast(d.open ? 'Open again' : 'Asked: a second member opens it within 30 minutes');
      },
      last: r.last ? 'Last time: closed ' + time(r.last.closed) + ' by ' + r.last.by + ', opened ' + time(r.last.opened) + ' by ' + r.last.who.join(' and ') + '.' : '',
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<RedButton['vals']>>;
const box = { padding: '20px', border: '1px solid var(--line)', borderRadius: '16px', flex: '1 1 380px' };
function View(v: Vals) {
  return (
    <Shell area="user" page="RedButton" v={v as unknown as ShellVals}>
      {v.on ? (
        <div className="banner" style={{ background: '#d4111e', color: '#ffffff', padding: '14px 36px', fontWeight: 700 }}>
          Closed by the red team since {v.since}. Only the red team sees this page.
        </div>
      ) : null}
      <div className="grow border-box col gap-20" style={{ padding: '36px' }}>
        {v.on ? (
          <>
            <h1 className="h1" style={{ color: '#b3161f' }}>
              {v.what === 'All of IT Factory' ? 'IT Factory is closed' : v.what + ' is closed'}
            </h1>
            <p className="m-0">
              Since {v.since}, by {v.by}. Why: {v.reason}
            </p>
            <div className="row wrap gap-18">
              <section className="col gap-12" style={box} aria-label="Open it again">
                <h2 className="m-0" style={{ fontSize: '18px' }}>
                  Open it again
                </h2>
                <p className="m-0 muted">Two members of the red team, each with a phone code. {v.asked}</p>
                <label htmlFor="red-code-open" className="w-600">
                  Your phone code
                </label>
                <input id="red-code-open" value={v.code} onChange={v.onCode} inputMode="numeric" autoComplete="one-time-code" className="field" style={{ maxWidth: '220px' }} />
                <div>
                  <button type="button" onClick={v.open} disabled={v.cantOpen} className="btn dark" style={{ background: '#14532d' }}>
                    {v.openText}
                  </button>
                </div>
                {v.mineAsked ? <p className="m-0 fs-14">You asked. A second member of the red team opens it within 30 minutes.</p> : null}
              </section>
              <section className="col gap-8" style={box} aria-label="While it is closed">
                <h2 className="m-0" style={{ fontSize: '18px' }}>
                  While it is closed
                </h2>
                <p className="m-0">
                  <b>Signed out:</b> {v.out} people
                </p>
                <p className="m-0 break">
                  <b>Tasks stopped after their step:</b> {v.stopped}
                </p>
                <p className="m-0">
                  <b>Calls refused since, on this server:</b> {v.refused}
                </p>
                <p className="m-0">
                  <b>Still running:</b> backups, copies between the servers, syslog, the monitoring. What already ran in Prism Central or NDB goes on there.
                </p>
              </section>
            </div>
          </>
        ) : (
          <>
            <h1 className="h1" style={{ color: '#b3161f' }}>
              Red button
            </h1>
            <p className="m-0 muted">What you close, nobody else can use until two members of the red team open it again. {v.last}</p>
            <div className="row wrap gap-18">
              <section className="col gap-12" style={box} aria-label="What to close">
                <h2 className="m-0" style={{ fontSize: '18px' }}>
                  What to close
                </h2>
                <div className="row wrap gap-6" role="group" aria-label="What to close">
                  <button type="button" onClick={v.all} aria-pressed={v.isAll} className={v.isAll ? 'btn dark' : 'btn'}>
                    All of IT Factory
                  </button>
                  <button type="button" onClick={v.one} aria-pressed={!v.isAll} className={!v.isAll ? 'btn dark' : 'btn'}>
                    One menu
                  </button>
                </div>
                {!v.isAll ? (
                  <select value={v.menu} onChange={v.onMenu} aria-label="The menu to close" className="field" style={{ maxWidth: '320px' }}>
                    {v.menus.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                ) : null}
                <label htmlFor="red-why" className="w-600">
                  Why
                </label>
                <textarea id="red-why" value={v.why} onChange={v.onWhy} maxLength={1000} rows={3} className="field" style={{ padding: '10px 14px' }} />
                <span className="fs-14 muted">Only the red team reads it. The others see that it is closed, not why.</span>
                <label htmlFor="red-code" className="w-600">
                  Your phone code
                </label>
                <input id="red-code" value={v.code} onChange={v.onCode} inputMode="numeric" autoComplete="one-time-code" className="field" style={{ maxWidth: '220px' }} />
                <div>
                  <button
                    type="button"
                    onClick={v.close}
                    disabled={v.cantClose}
                    className="w-700"
                    style={{ minHeight: '52px', padding: '0 26px', borderRadius: '14px', border: 0, background: '#d4111e', color: '#ffffff', fontSize: '17px' }}
                  >
                    {v.isAll ? 'Close IT Factory now' : 'Close this menu now'}
                  </button>
                </div>
              </section>
              <section className="col gap-8" style={box} aria-label="What happens at once">
                <h2 className="m-0" style={{ fontSize: '18px' }}>
                  What happens at once
                </h2>
                <ul className="m-0 col gap-6" style={{ paddingLeft: '20px' }}>
                  <li>
                    <b>Everybody else is signed out</b>, admins, maintenance admins and the emergency account too; a sign-in gets the red page.
                  </li>
                  <li>
                    <b>The vault closes</b> for them; the read-only servers close too.
                  </li>
                  <li>
                    <b>Tasks stop after the step they are in</b>; nothing new starts, no reading, no scan.
                  </li>
                  <li>
                    <b>Still running:</b> backups, copies between the servers, syslog, the monitoring.
                  </li>
                  <li>
                    <b>The red team keeps its menus and the vault</b>; each password it sees is in Activity and syslog.
                  </li>
                  <li>One menu only: it leaves the menu of everybody but the red team; the rest works.</li>
                </ul>
              </section>
            </div>
          </>
        )}
      </div>
    </Shell>
  );
}
