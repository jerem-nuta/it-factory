import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { adDate, daysUntil } from '../core/dates';
import { Base } from '../core/page';
import { newPwRules } from '../core/passwords';
import { S, set } from '../core/state';
import type { SubmitEvent } from 'react';
import type { MeAdPassword } from '../core/answers';

export interface MyAdPasswordState {
  info: null | MeAdPassword | { ends: string };
  err: string;
  old: string;
  n1: string;
  n2: string;
  others: boolean;
  busy: boolean;
  res: string;
  ok: boolean;
}

export class MyAdPassword extends Base<MyAdPasswordState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: MyAdPasswordState = { info: null, err: '', old: '', n1: '', n2: '', others: true, busy: false, res: '', ok: false };
  componentDidMount() {
    call('GET', '/api/me/ad-password').then(
      (info) => this.setState({ info }),
      (e: any) => this.setState({ err: e.message }),
    );
  }
  async submit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const s = this.state;
    if (s.busy) return;
    this.setState({ busy: true, res: '' });
    try {
      const d = await call('POST', '/api/me/ad-password', { old: s.old, new: s.n1, others: s.others });
      if (d.state) set(d.state);
      const info = { ...(s.info || {}), ends: d.ends };
      this.setState({
        busy: false,
        old: '',
        n1: '',
        n2: '',
        info,
        ok: true,
        res:
          'Your AD password is changed.' +
          (d.ends ? ' It ends on ' + adDate(d.ends) + '.' : '') +
          (s.others ? ' Signed out on ' + d.closed + ' other device' + (d.closed === 1 ? '' : 's') + '.' : '') +
          ' Use the new password everywhere now.',
      });
    } catch (x) {
      this.setState({ busy: false, ok: false, res: errorText(x) });
    }
  }
  renderVals() {
    const s = this.state,
      i: any = s.info || {},
      left = i.ends ? daysUntil(i.ends) : null,
      warn = (S.adpw && S.adpw.warn) || 14;
    return {
      who: S.me.id,
      dirName: i.dir || (S.adpw && S.adpw.dir) || 'AD',
      loading: !s.info && !s.err,
      loadErr: s.err,
      facts: s.info
        ? [
            {
              k: 'Ends on',
              v: i.ends ? adDate(i.ends) : 'Never',
              more: left === null ? '' : left <= 0 ? ' · today' : ' · in ' + left + ' day' + (left === 1 ? '' : 's'),
              bg: left !== null && left <= 3 ? '#fde2e1' : left !== null && left <= warn ? '#ffe2a3' : '#eef1f8',
              fg: left !== null && left <= 3 ? '#7a1712' : left !== null && left <= warn ? '#4a2f00' : '#101a3a',
            },
            { k: 'Last changed', v: i.last ? adDate(i.last) : '—', more: '', bg: '#eef1f8', fg: '#101a3a' },
            { k: 'Can change it again', v: i.again ? adDate(i.again) : 'now', more: '', bg: '#eef1f8', fg: '#101a3a' },
          ]
        : [],
      old: s.old,
      n1: s.n1,
      n2: s.n2,
      others: s.others,
      onOld: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ old: e.target.value, res: '' }),
      onN1: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ n1: e.target.value, res: '' }),
      onN2: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ n2: e.target.value, res: '' }),
      onOthers: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ others: e.target.checked }),
      rules: newPwRules(s.n1, s.n2, S.me.id, s.old, i.policy || null).concat((i.rules || []).filter((t: any) => /last|once/i.test(t)).map((t: any) => ({ t, mark: '·', c: '#55607f' }))),
      result: s.res,
      resBg: s.ok ? '#dff3e4' : '#fde2e1',
      resFg: s.ok ? '#14532d' : '#7a1712',
      cant: s.busy || !s.info || !s.old || !s.n1 || s.n1 !== s.n2 || s.n1 === s.old,
      label: s.busy ? 'Changing' : 'Change my password',
      submit: (e: React.SubmitEvent<HTMLFormElement>) => this.submit(e),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<MyAdPassword['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="MyAdPassword" v={v as any}>
      <div className="grow border-box col gap-24" style={{ padding: '36px' }}>
        <div>
          <h1 className="h1">My AD password</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '760px' }}>
            {'The password of '}
            <b className="w-600 ink">{v.who}</b>
            {', for everything that signs in with the directory '}
            {v.dirName}
            {': Windows, Prism, VPN and '}
            {v.app}.
          </p>
        </div>
        {v.loading ? (
          <p role="status" className="m-0 muted">
            Reading your account in the directory…
          </p>
        ) : null}
        {v.loadErr ? (
          <p role="alert" className="m-0" style={{ padding: '14px 18px', borderRadius: '14px', background: '#fde2e1', color: '#7a1712' }}>
            {v.loadErr}
          </p>
        ) : null}
        <div className="row wrap gap-12">
          {v.facts?.map((f, i) => (
            <div key={i} style={{ flex: '1 1 200px', padding: '14px 18px', borderRadius: '14px', background: f?.bg, color: f?.fg }}>
              <div className="fs-14">{f?.k}</div>
              <b className="w-650" style={{ fontSize: '20px' }}>
                {f?.v}
              </b>
              <span className="fs-15">{f?.more}</span>
            </div>
          ))}
        </div>
        <div className="row wrap gap-28 top">
          <form onSubmit={v.submit} className="min-0 m-0 col gap-18" style={{ flex: '1 1 420px', maxWidth: '520px' }}>
            <div className="col gap-6">
              <label htmlFor="ad-old" className="w-500">
                Current password
              </label>
              <input id="ad-old" type="password" value={v.old} onChange={v.onOld} autoComplete="current-password" className="field" />
            </div>
            <div className="col gap-6">
              <label htmlFor="ad-n1" className="w-500">
                New password
              </label>
              <input id="ad-n1" type="password" value={v.n1} onChange={v.onN1} autoComplete="new-password" className="field" />
            </div>
            <div className="col gap-6">
              <label htmlFor="ad-n2" className="w-500">
                New password, again
              </label>
              <input id="ad-n2" type="password" value={v.n2} onChange={v.onN2} autoComplete="new-password" className="field" />
            </div>
            <label className="row gap-10 middle" style={{ minHeight: '44px' }}>
              <input type="checkbox" checked={v.others} onChange={v.onOthers} className="check" />
              {' Sign me out of '}
              {v.app}
              {' everywhere else'}
            </label>
            {v.result ? (
              <div role="status" style={{ padding: '16px 18px', borderRadius: '14px', background: v.resBg, color: v.resFg, overflowWrap: 'anywhere' }}>
                {v.result}
              </div>
            ) : null}
            <button
              type="submit"
              disabled={v.cant}
              className="w-600"
              style={{
                alignSelf: 'flex-start',
                minHeight: '48px',
                padding: '0 24px',
                border: '0',
                borderRadius: '12px',
                background: '#2346e8',
                color: '#ffffff',
              }}
            >
              {v.label}
            </button>
          </form>
          <aside className="min-0 col gap-14" style={{ flex: '1 1 300px', maxWidth: '460px' }}>
            <div style={{ padding: '18px 20px', borderRadius: '16px', background: '#eef1f8' }}>
              <div className="w-650" style={{ marginBottom: '8px' }}>
                {'The rules of '}
                {v.dirName}
              </div>
              <ul className="m-0 col gap-6" style={{ padding: '0', listStyle: 'none' }}>
                {v.rules?.map((r, i) => (
                  <li key={i} className="row gap-10 baseline">
                    <span aria-hidden="true" style={{ flex: '0 0 18px', fontWeight: '700', color: r?.c }}>
                      {r?.mark}
                    </span>
                    <span>{r?.t}</span>
                  </li>
                ))}
              </ul>
              <div className="fs-14 muted" style={{ marginTop: '10px' }}>
                Read from the domain. AD has the last word: it checks the history and the minimum age itself.
              </div>
            </div>
            <div className="fs-15" style={{ padding: '18px 20px', borderRadius: '16px', border: '1px solid #dce1ee' }}>
              {v.app}
              {' sends a change over LDAPS: “remove the current password, add the new one”. AD checks the current one. The password is never saved, and never written in Activity.'}
            </div>
          </aside>
        </div>
      </div>
    </Shell>
  );
}
