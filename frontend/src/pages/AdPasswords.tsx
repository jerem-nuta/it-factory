import { accName } from '../core/accounts';
import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call } from '../core/api';
import { copyText } from '../core/browser';
import { Base } from '../core/page';
import { S } from '../core/state';
import { LINES, Values } from '../values';

export interface AdPasswordsState {
  f?: { banner: boolean; expired: boolean; mine: boolean; reset: boolean; rot: boolean };
  warn?: string;
  approve?: boolean;
  team?: string;
  time?: string;
  dirs?: { [k: string]: { acc: string; ous: string[] } };
  checks?: any;
  busy?: string;
}

export class AdPasswords extends Base<AdPasswordsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const a = S.adpw || {},
      c: any = a.cfg || {};
    this.state = {
      f: { banner: !!c.banner, expired: !!c.expired, mine: !!c.mine, reset: !!c.reset, rot: !!c.rot },
      warn: String(c.warn || 14),
      approve: c.approve !== false,
      team: c.team || '',
      time: c.time || '1 working hour',
      dirs: Object.fromEntries((a.dirs || []).map((d) => [d.id, { acc: d.acc || '', ous: d.ous || [] }])),
      checks: {},
      busy: '',
    };
    (this as any).first = JSON.stringify(this.body());
  }
  async save() {
    if (await act('PUT', '/api/adpw', this.body(), 'AD passwords saved')) {
      (this as any).first = JSON.stringify(this.body());
      this.setState({});
    }
  }
  body() {
    const s = this.state;
    return {
      ...s.f,
      warn: parseInt(s.warn as any, 10) || 14,
      approve: s.approve,
      team: s.team,
      time: s.time,
      dirs: Object.fromEntries(
        Object.entries(s.dirs as any).map(([id, d]) => [
          id,
          {
            acc: (d as any).acc,
            ous: (d as any).ous,
          },
        ]),
      ),
    };
  }
  async check(id: string) {
    this.setState({ busy: id });
    try {
      const r = await call('POST', `/api/adpw/${id}/check`);
      this.setState({ busy: '', checks: { ...this.state.checks, [id]: r } });
    } catch (x) {
      this.setState({ busy: '', checks: { ...this.state.checks, [id]: { lines: [{ ok: false, t: errorText(x) }], ous: [] } } });
    }
  }
  renderVals() {
    const s = this.state,
      a = S.adpw || {},
      NONE = ['No new right', '#dff3e4', '#14532d'],
      RST = ['Needs the account that resets', '#ffe2a3', '#4a2f00'];
    const F = [
      ['banner', 'Warn before the password ends', 'A banner on every page, from the number of days below, red in the last 3.', NONE],
      ['expired', 'Change an expired password at sign-in', 'When AD says the password has expired or must change (532, 773), ask for a new one instead of refusing.', NONE],
      ['mine', 'My AD password, for everyone', 'Under each person’s name. A change: AD checks the current password.', NONE],
      ['reset', 'Reset an AD password, in IT demands', 'The built-in form: a manager approves, the team reads the steps and resets, the new password is shown one time or goes into the vault.', RST],
      ['rot', 'Rotate vault accounts in AD', 'On the vault accounts where an admin turns it on, with the applications that use each one.', RST],
    ];
    const free = S.accounts.filter((x) => !x.approval),
      saved = JSON.stringify(this.body()) === (this as any).first;
    return {
      noAd: !(a.dirs || []).length,
      feats: F.filter(([k]) => k !== 'rot').map(([k, t, h_, g]) => ({
        // 2.7e: the reset by IT demand is here; the rotation of vault accounts is not built yet
        t,
        h: h_,
        on: (s.f! as any)[k as any],
        tag: g[0],
        tagBg: g[1],
        tagFg: g[2],
        toggle: () => this.setState({ f: { ...s.f, [k as string]: !(s.f! as any)[k as any] as any } as any }),
      })),
      warn: s.warn,
      onWarn: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ warn: e.target.value.replace(/\D/g, '').slice(0, 2) }),
      approve: s.approve,
      onApprove: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ approve: e.target.checked }),
      team: s.team,
      onTeam: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ team: e.target.value }),
      teams: [{ v: '', t: 'The admins' }].concat(S.teams.map((t) => ({ v: t.id, t: t.name }))),
      time: s.time,
      onTime: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ time: e.target.value }),
      dirs: (a.dirs || []).map((d) => {
        const x = s.dirs![d.id] || { acc: '', ous: [] },
          up = (o: { acc: string }) => this.setState({ dirs: { ...s.dirs, [d.id]: { ...x, ...o } } }),
          r = s.checks[d.id];
        return {
          name: d.name,
          accId: 'ap-acc-' + d.id,
          ouId: 'ap-ou-' + d.id,
          acc: x.acc,
          onAcc: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ acc: e.target.value }),
          accs: [{ v: '', t: 'None: no resets, no rotation' }].concat(free.map((y) => ({ v: y.id, t: accName(y) }))),
          ous: (
            <Values
              id={'ap-ou-' + d.id}
              one="OU"
              many="OUs where it may reset"
              add="Add an OU"
              list={x.ous}
              onList={(l: any) => up({ ous: l } as any)}
              cut={LINES}
              full
              ph={'OU=Service Accounts,' + d.base}
              wrong={(v: any) => (/^(OU|CN)=[^,]+(,\s*(OU|CN|DC)=[^,]+)*$/i.test(v) ? '' : v + ' is not an OU: write it as OU=Service Accounts,' + d.base + '.')}
            />
          ),
          check: () => this.check(d.id),
          checking: s.busy === d.id,
          checkLabel: s.busy === d.id ? 'Checking' : 'Check now',
          lines: ((r && r.lines) || []).map((l: any) => ({
            t: l.t,
            m: l.ok === true ? '✓' : l.ok === false ? '✕' : '·',
            c: l.ok === true ? '#14532d' : l.ok === false ? '#7a1712' : '#6b5552',
          })),
          ouLines: ((r && r.ous) || []).map((o: any) => ({
            ou: o.ou,
            t: o.t,
            m: o.ok ? '✓' : '✕',
            c: o.ok ? '#14532d' : '#7a1712',
            cmd: o.cmd,
            copy: () => copyText(o.cmd, 'The command'),
          })),
        };
      }),
      cantSave: saved,
      save: () => this.save(),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<AdPasswords['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Settings" v={v as any}>
      <div aria-hidden="true" style={{ height: '10px', background: 'repeating-linear-gradient(135deg, #f5b301 0 14px, #2a1210 14px 28px)' }} />
      <div className="w-500" style={{ padding: '10px 36px', background: '#ffe2a3', color: '#4a2f00' }}>
        Admin area. Changes here apply to everyone.
      </div>
      <div className="grow border-box col" style={{ padding: '32px 36px 36px', gap: '22px' }}>
        <div>
          <a href="#Settings" className="fs-15">
            Directories
          </a>
          <h1 className="w-700" style={{ margin: '4px 0 0', fontSize: '32px', lineHeight: '1.15', letterSpacing: '-0.02em' }}>
            AD passwords
          </h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '820px' }}>
            {'What '}
            {v.app}
            {
              ' may do with Active Directory passwords. The read-only account still only reads: resets and rotation go through an account of their own, limited to the OUs listed below, never on members of protected groups.'
            }
          </p>
        </div>
        {v.noAd ? (
          <p className="m-0" style={{ padding: '14px 18px', borderRadius: '14px', background: '#f8f0ef' }}>
            No Active Directory is set up. Add one in Directories first.
          </p>
        ) : null}
        <section className="col gap-6" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <h2 className="w-650" style={{ margin: '0 0 6px', fontSize: '19px' }}>
            {'What '}
            {v.app}
            {' does'}
          </h2>
          {v.feats?.map((f, i) => (
            <label key={i} className="row gap-12 top" style={{ minHeight: '44px', padding: '8px 0', borderTop: '1px solid #f3e6e4' }}>
              <input type="checkbox" checked={f?.on} onChange={f?.toggle} style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }} />
              <span className="min-0" style={{ flex: '1 1 auto' }}>
                <b className="w-600">{f?.t}</b>
                <span className="block fs-14 muted">{f?.h}</span>
              </span>
              <span style={{ fontSize: '14px', padding: '2px 10px', borderRadius: '999px', background: f?.tagBg, color: f?.tagFg, whiteSpace: 'nowrap' }}>{f?.tag}</span>
            </label>
          ))}
          <div className="row wrap gap-10 middle" style={{ minHeight: '44px' }}>
            <label htmlFor="ap-warn" className="w-500">
              Warn
            </label>
            <input
              id="ap-warn"
              value={v.warn}
              onChange={v.onWarn}
              inputMode="numeric"
              className="border-box same-font"
              style={{ width: '72px', minHeight: '40px', padding: '0 10px', border: '1px solid #a0827f', borderRadius: '10px' }}
            />
            <span>days before the password ends</span>
          </div>
        </section>
        <section className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
            Reset an AD password, in IT demands
          </h2>
          <label className="row gap-10 middle" style={{ minHeight: '44px' }}>
            <input type="checkbox" checked={v.approve} onChange={v.onApprove} className="check" />
            {' A manager approves first'}
          </label>
          <div className="row wrap gap-16">
            <div className="col gap-6" style={{ flex: '1 1 260px' }}>
              <label htmlFor="ap-team" className="w-500">
                The team that resets
              </label>
              <select
                id="ap-team"
                value={v.team}
                onChange={v.onTeam}
                className="same-font"
                style={{ minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
              >
                {v.teams?.map((o, i) => (
                  <option key={i} value={o?.v}>
                    {o?.t}
                  </option>
                ))}
              </select>
            </div>
            <div className="col gap-6" style={{ flex: '1 1 220px' }}>
              <label htmlFor="ap-time" className="w-500">
                Expected time
              </label>
              <input
                id="ap-time"
                value={v.time}
                onChange={v.onTime}
                maxLength={'40' as any}
                className="border-box same-font"
                style={{ minHeight: '46px', padding: '0 14px', border: '1px solid #a0827f', borderRadius: '12px' }}
              />
            </div>
          </div>
        </section>
        {v.dirs?.map((d, i) => (
          <section key={i} className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
            <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
              {d?.name}
            </h2>
            <div className="row wrap gap-20 top">
              <div className="min-0 col gap-14" style={{ flex: '1 1 380px' }}>
                <div className="col gap-6">
                  <label htmlFor={d?.accId} className="w-500">
                    Account that resets, from the vault
                  </label>
                  <select
                    id={d?.accId}
                    value={d?.acc}
                    onChange={d?.onAcc}
                    className="same-font"
                    style={{ minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                  >
                    {d?.accs?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                  <span className="fs-14 muted">
                    {'Only vault accounts that open without approval: '}
                    {v.app}
                    {' uses it by itself.'}
                  </span>
                </div>
                <div className="col gap-6">
                  <label htmlFor={d?.ouId} className="w-500">
                    OUs where it may reset
                  </label>
                  {d?.ous}
                  <span className="fs-14 muted">Never: members of Domain Admins and the other protected groups.</span>
                </div>
              </div>
              <div className="min-0 col gap-10" style={{ flex: '1 1 380px', padding: '16px', borderRadius: '14px', background: '#f8f0ef' }}>
                <div className="row wrap gap-10 middle between">
                  <b className="w-650">Check</b>
                  <button
                    type="button"
                    onClick={d?.check}
                    disabled={d?.checking}
                    className="bad w-600"
                    style={{ minHeight: '44px', padding: '0 16px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff' }}
                  >
                    {d?.checkLabel}
                  </button>
                </div>
                <span className="fs-14 muted">Reads only: LDAPS, the rules, the PDC emulator, and the rights read from each OU's permissions. Nothing changes in AD. Save first.</span>
                {d?.lines?.map((l: any, i: number) => (
                  <div key={i} className="row gap-10 baseline">
                    <span aria-hidden="true" style={{ flex: '0 0 18px', fontWeight: '700', color: l?.c }}>
                      {l?.m}
                    </span>
                    <span className="break">{l?.t}</span>
                  </div>
                ))}
                {d?.ouLines?.map((o: any, i: number) => (
                  <div key={i} className="col gap-6" style={{ padding: '10px 12px', borderRadius: '10px', background: '#ffffff' }}>
                    <div className="row gap-10 baseline">
                      <span aria-hidden="true" style={{ flex: '0 0 18px', fontWeight: '700', color: o?.c }}>
                        {o?.m}
                      </span>
                      <span className="break">
                        <code className="mono" style={{ fontSize: '13px' }}>
                          {o?.ou}
                        </code>
                        {' · '}
                        {o?.t}
                      </span>
                    </div>
                    {o?.cmd ? (
                      <>
                        <pre
                          className="m-0 mono break"
                          style={{
                            padding: '10px 12px',
                            borderRadius: '10px',
                            background: '#2a1210',
                            color: '#fff3f1',
                            fontSize: '13px',
                            whiteSpace: 'pre-wrap',
                          }}
                        >
                          {o?.cmd}
                        </pre>
                        <button
                          type="button"
                          onClick={o?.copy}
                          className="w-600"
                          style={{
                            alignSelf: 'flex-start',
                            minHeight: '40px',
                            padding: '0 14px',
                            border: '0',
                            borderRadius: '10px',
                            background: '#b3161f',
                            color: '#ffffff',
                          }}
                        >
                          Copy the command
                        </button>
                        <span className="fs-14 muted">On a domain controller, in PowerShell as a domain admin.</span>
                      </>
                    ) : null}
                  </div>
                ))}
              </div>
            </div>
          </section>
        ))}
        <div>
          <button
            type="button"
            onClick={v.save}
            disabled={v.cantSave}
            className="w-600"
            style={{ minHeight: '48px', padding: '0 24px', border: '0', borderRadius: '12px', background: '#b3161f', color: '#ffffff' }}
          >
            Save
          </button>
        </div>
      </div>
    </Shell>
  );
}
