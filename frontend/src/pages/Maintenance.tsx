import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act } from '../core/api';
import { endText } from '../core/dates';
import { Base } from '../core/page';
import { S } from '../core/state';

export interface MaintenanceState {
  mode: string;
  msg: string;
  until: string;
}

export class Maintenance extends Base<MaintenanceState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: MaintenanceState = { mode: S.maint.mode, msg: S.maint.msg, until: S.maint.until };
  renderVals() {
    const s = this.state,
      on = S.maint.on,
      past = !!s.until && new Date(s.until) <= new Date(),
      keep = (o: { on?: boolean }, t: string) => act('PUT', '/api/maintenance', { on: true, mode: s.mode, msg: s.msg, until: past ? '' : s.until, ...o } as any, t);
    return {
      on,
      off: !on,
      since: S.maint.since,
      effect: S.maint.mode === 'closed' ? 'Users see the maintenance page. Admins work normally.' : 'Users can look but not change anything. Admins work normally.',
      closed: s.mode === 'closed',
      ro: s.mode === 'ro',
      setClosed: () => this.setState({ mode: 'closed' }),
      setRo: () => this.setState({ mode: 'ro' }),
      msg: s.msg,
      onMsg: (e: React.ChangeEvent<HTMLTextAreaElement, HTMLTextAreaElement>) => this.setState({ msg: e.target.value.slice(0, 300) }),
      until: s.until,
      onUntil: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ until: e.target.value }),
      past,
      endText: past ? '' : endText(s.until),
      turnOn: async () => {
        await keep({} as any, 'Maintenance is on');
        window.scrollTo(0, 0);
      },
      turnOff: async () => {
        await keep({ on: false }, 'Maintenance is off');
        this.setState({ until: '' });
      },
      update: () => keep({} as any, 'Message updated'),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Maintenance['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Maintenance" banner v={v as any}>
      <div className="body">
        <h1 className="h1">Maintenance</h1>
        {v.off ? (
          <section aria-label="Status" className="row wrap middle gap-12" style={{ padding: '18px 20px', borderRadius: '16px', background: '#d8f3e6', color: '#07452f' }}>
            <h2 className="h2">Maintenance is off</h2>
            <span>
              {'Everyone can use '}
              {v.app}.
            </span>
          </section>
        ) : null}
        {v.on ? (
          <section aria-label="Status" className="row wrap middle gap-16" style={{ padding: '18px 20px', borderRadius: '16px', background: '#ffe2a3', color: '#4a2f00' }}>
            <div style={{ flex: '1 1 320px' }}>
              <h2 className="h2">
                {'Maintenance is on since '}
                {v.since}
              </h2>
              <div>{v.effect}</div>
            </div>
            <button type="button" onClick={v.turnOff} className="btn dark" style={{ textDecoration: 'none' }}>
              Turn off maintenance
            </button>
          </section>
        ) : null}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          <div className="col gap-20 min-0">
            <fieldset className="group">
              <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                What can users do meanwhile?
              </legend>
              <div className="col gap-6">
                <label htmlFor="mm4105" className="option">
                  <input id="mm4105" type="radio" name="mm" checked={v.closed} onChange={v.setClosed} className="check" />
                  Nothing, they see a maintenance page
                </label>
                <label htmlFor="mm5469" className="option">
                  <input id="mm5469" type="radio" name="mm" checked={v.ro} onChange={v.setRo} className="check" />
                  Look, but not change anything
                </label>
              </div>
            </fieldset>
            <div className="col gap-6">
              <label htmlFor="mmsg" className="w-500">
                Message to users
              </label>
              <textarea
                id="mmsg"
                rows={'3' as any}
                value={v.msg}
                onChange={v.onMsg}
                className="border-box same-font ink"
                style={{
                  width: '100%',
                  minHeight: '46px',
                  background: '#ffffff',
                  border: '1px solid #a0827f',
                  borderRadius: '12px',
                  padding: '12px 14px',
                  lineHeight: '1.5',
                }}
              />
            </div>
            <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
              <label htmlFor="muntil" className="w-500">
                Expected end, if you know it
              </label>
              <input id="muntil" type="datetime-local" value={v.until} onChange={v.onUntil} className="field" />
              <span className="fs-14 muted">Shown to users. Maintenance stays on until an admin turns it off.</span>
            </div>
            {v.past ? (
              <p role="alert" className="m-0 bad fs-15">
                Choose a time in the future.
              </p>
            ) : null}
            {v.off ? (
              <>
                <div className="row gap-10" style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>
                  <Icon name="warning" />
                  <span>Anyone filling in a form loses what they have not saved. Admins can still sign in and work normally.</span>
                </div>
                <div className="row wrap middle gap-8">
                  <button type="button" onClick={v.turnOn} disabled={v.past} className="btn dark" style={{ textDecoration: 'none' }}>
                    Turn on maintenance
                  </button>
                </div>
              </>
            ) : null}
            {v.on ? (
              <div className="row wrap middle gap-8">
                <button type="button" onClick={v.update} disabled={v.past} className="btn dark" style={{ textDecoration: 'none' }}>
                  Update message
                </button>
              </div>
            ) : null}
          </div>
          <section className="col gap-16 min-0">
            <h2 className="h2">What users will see</h2>
            {v.closed ? (
              <div style={{ padding: '32px 24px', borderRadius: '20px', background: '#11161c' }}>
                <div className="col gap-10" style={{ padding: '28px 24px', borderRadius: '16px', background: '#ffffff' }}>
                  <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#fde8e6' }}>
                    <Icon name="wrench" />
                  </span>
                  <div className="w-700" style={{ fontSize: '22px', lineHeight: '1.2' }}>
                    {v.app}
                    {' is under maintenance'}
                  </div>
                  <div className="break">{v.msg}</div>
                  <div className="muted">{v.endText}</div>
                </div>
              </div>
            ) : null}
            {v.ro ? (
              <div style={{ borderRadius: '20px', overflow: 'clip', border: '1px solid #ecd9d7' }}>
                <div className="row gap-10 break" style={{ padding: '12px 20px', background: '#ffe2a3', color: '#4a2f00' }}>
                  <Icon name="wrench" />
                  <span>
                    <strong className="w-600">Read only.</strong> {v.msg} {v.endText}
                  </span>
                </div>
                <div className="muted" style={{ padding: '28px 20px' }}>
                  The usual pages, with saving turned off.
                </div>
              </div>
            ) : null}
          </section>
        </div>
      </div>
    </Shell>
  );
}
