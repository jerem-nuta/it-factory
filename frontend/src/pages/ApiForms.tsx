import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act } from '../core/api';
import { httpsOk, loginOf, modelOf, owns, sees, urlErrText } from '../core/apiforms';
import { Base } from '../core/page';
import { S, me, readOnly, roToast, short } from '../core/state';
import type { ApiEnv, ApiForm } from '../core/answers';

export interface ApiFormsState {
  del: null | string;
  xn: string;
  xu: string;
  xm: string;
  xl: string;
  xr: string;
  call: null | string;
}

export class ApiForms extends Base<ApiFormsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: ApiFormsState = { del: null, xn: '', xu: '', xm: S.models[0]?.id || '', xl: '', xr: '', call: null };
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      forms = S.forms.filter(sees as any),
      envs = S.apiEnvs.filter(sees),
      calls = S.calls,
      who = (x: ApiForm | ApiEnv) => (x.shared ? 'Everyone' : x.owner === me() ? 'Only you' : short(x.owner)),
      mn = (id: string) => (modelOf(id) || { name: 'Removed' }).name,
      call = calls.find((c) => c.id === s.call),
      xErr = urlErrText(s.xu);
    return {
      add: () => {
        S.formId = null;
      },
      tabs: [
        ['forms', 'Saved forms'],
        ['envs', 'Environments'],
        ['calls', 'History'],
      ].map(([id, name]) => ({
        name,
        on: S.apiTab === id,
        bg: S.apiTab === id ? '#ffffff' : 'transparent',
        fw: S.apiTab === id ? 600 : 500,
        pick: () => {
          S.apiTab = id;
          this.setState({ del: null, call: null });
        },
      })),
      tForms: S.apiTab === 'forms',
      tEnvs: S.apiTab === 'envs',
      tCalls: S.apiTab === 'calls',
      hasForms: forms.length > 0,
      noForms: !forms.length,
      forms: forms.map((f) => ({
        name: f.name,
        sys: mn(f.model),
        act: f.act || 'This action is no longer in the model',
        who: who(f),
        mine: owns(f),
        ul: 'Use ' + f.name,
        el: 'Edit ' + f.name,
        use: () => {
          S.formId = f.id;
        },
        edit: () => {
          S.formId = f.id;
        },
        delLabel: s.del === f.id ? 'Click again' : 'Delete',
        del: () => {
          if (readOnly()) return roToast();
          if (s.del !== f.id) return this.setState({ del: f.id });
          act('DELETE', `/api/forms/${f.id}`, undefined, 'Form deleted');
        },
      })),
      envs: envs.map((e) => ({
        ...e,
        sys: mn(e.model),
        who: who(e),
        mine: owns(e),
        canShare: admin && !e.shared,
        shareLabel: 'Share',
        share: () => act('POST', `/api/envs/${e.id}/share`, undefined, e.name + ' is now for everyone'),
        del: () => {
          if (readOnly()) return roToast();
          act('DELETE', `/api/envs/${e.id}`, undefined, e.name + ' removed');
        },
      })),
      models: S.models,
      xn: s.xn,
      xu: s.xu,
      xm: s.xm,
      onXn: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ xn: e.target.value }),
      onXu: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ xu: e.target.value }),
      onXm: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ xm: e.target.value, xl: '' }),
      xl: s.xl || loginOf(s.xm),
      onXl: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ xl: e.target.value }),
      xPve: (s.xl || loginOf(s.xm)) === 'pve',
      xr: s.xr,
      onXr: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ xr: e.target.value }),
      xErr,
      xCant: !s.xm || !s.xn.trim() || !httpsOk(s.xu.trim()) || readOnly(),
      addEnv: async () => {
        if (
          await act('POST', '/api/envs', { model: s.xm, name: s.xn.trim(), url: s.xu.trim().replace(/\/+$/, ''), login: s.xl || loginOf(s.xm), realm: s.xr.trim(), shared: admin }, 'Environment added')
        )
          this.setState({ xn: '', xu: '', xr: '' });
      },
      hasCalls: calls.length > 0,
      noCalls: !calls.length,
      calls: calls.map((c) => ({
        ...c,
        account: c.account + (c.by !== c.account ? ', by ' + short(c.by) : ''),
        open: s.call === c.id,
        pick: () => this.setState({ call: s.call === c.id ? null : c.id }),
      })),
      call: call && { ...call, full: call.req + (call.resp ? '\n\n' + call.result + '\n' + call.resp : '') },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<ApiForms['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="ApiForms" v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">API forms</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              Forms that create things on your other systems, always under your own name.
            </p>
          </div>
          <a onClick={v.add} href="#FormEdit" className="btn main">
            <Icon name="plus" />
            New form
          </a>
        </div>
        <div role="group" aria-label="Section" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
          {v.tabs?.map((e, i) => (
            <button
              key={i}
              type="button"
              onClick={e?.pick}
              aria-pressed={e?.on}
              style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#101a3a', background: e?.bg, fontWeight: e?.fw }}
            >
              {e?.name}
            </button>
          ))}
        </div>
        {v.tForms ? (
          <>
            {v.hasForms ? (
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '820px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th" style={{ width: '26%' }}>
                        Form
                      </th>
                      <th scope="col" className="th" style={{ width: '30%' }}>
                        What it does
                      </th>
                      <th scope="col" className="th" style={{ width: '16%' }}>
                        For
                      </th>
                      <th scope="col" className="th" style={{ width: '28%' }}>
                        <br />
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.forms?.map((r, i) => (
                      <tr key={i}>
                        <th scope="row" className="w-600" style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                          {r?.name}
                        </th>
                        <td className="td">
                          {r?.sys}
                          <div className="muted fs-14">{r?.act}</div>
                        </td>
                        <td className="td">{r?.who}</td>
                        <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                          <div className="row wrap gap-8">
                            <a onClick={r?.use} href="#FormRun" aria-label={r?.ul} className="btn main">
                              Use
                            </a>
                            {r?.mine ? (
                              <>
                                <a onClick={r?.edit} href="#FormEdit" aria-label={r?.el} className="btn">
                                  Edit
                                </a>
                                <button
                                  type="button"
                                  onClick={r?.del}
                                  className="inline-row middle centered gap-8 w-600 border-box bad-user"
                                  style={{
                                    minHeight: '46px',
                                    padding: '0 20px',
                                    borderRadius: '12px',
                                    textDecoration: 'none',
                                    border: '1px solid #e6bdb9',
                                    background: '#ffffff',
                                  }}
                                >
                                  {r?.delLabel}
                                </button>
                              </>
                            ) : null}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            {v.noForms ? <p className="m-0 muted">No form yet. Create one from an API model.</p> : null}
          </>
        ) : null}
        {v.tEnvs ? (
          <>
            <p className="m-0 muted">The systems your forms can call.</p>
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '900px' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th" style={{ width: '20%' }}>
                      Environment
                    </th>
                    <th scope="col" className="th" style={{ width: '30%' }}>
                      Address
                    </th>
                    <th scope="col" className="th" style={{ width: '14%' }}>
                      System
                    </th>
                    <th scope="col" className="th" style={{ width: '12%' }}>
                      For
                    </th>
                    <th scope="col" className="th" style={{ width: '24%' }}>
                      <br />
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.envs?.map((r, i) => (
                    <tr key={i}>
                      <th scope="row" className="w-600" style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                        {r?.name}
                      </th>
                      <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                        <span className="mono fs-14 break">{r?.url}</span>
                      </td>
                      <td className="td">{r?.sys}</td>
                      <td className="td">{r?.who}</td>
                      <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                        <div className="row wrap gap-8">
                          {r?.canShare ? (
                            <button type="button" onClick={r?.share} className="btn" style={{ textDecoration: 'none' }}>
                              {r?.shareLabel}
                            </button>
                          ) : null}
                          {r?.mine ? (
                            <button
                              type="button"
                              onClick={r?.del}
                              className="inline-row middle centered gap-8 w-600 border-box bad-user"
                              style={{
                                minHeight: '46px',
                                padding: '0 20px',
                                borderRadius: '12px',
                                textDecoration: 'none',
                                border: '1px solid #e6bdb9',
                                background: '#ffffff',
                              }}
                            >
                              Remove
                            </button>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <section aria-label="New environment" className="col gap-16" style={{ padding: '20px', borderRadius: '16px', background: '#eef1f8' }}>
              <h2 className="h2">Add an environment</h2>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="xn" className="w-500">
                    Name
                  </label>
                  <input id="xn" type="text" value={v.xn} onChange={v.onXn} className="field" />
                </div>
                <div className="min-0 col gap-6" style={{ flex: '2 1 300px' }}>
                  <label htmlFor="xu" className="w-500">
                    Address
                  </label>
                  <input id="xu" type="text" value={v.xu} onChange={v.onXu} placeholder="https://pc.myhomelab.local:9440" className="field fs-14 mono" />
                </div>
                <div className="min-0 col gap-6" style={{ flex: '1 1 160px' }}>
                  <label htmlFor="xm" className="w-500">
                    System
                  </label>
                  <select id="xm" value={v.xm} onChange={v.onXm} className="field">
                    {v.models?.map((o, i) => (
                      <option key={i} value={o?.id}>
                        {o?.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '2 1 280px' }}>
                  <label htmlFor="xl" className="w-500">
                    How this system wants the user name
                  </label>
                  <select id="xl" value={v.xl} onChange={v.onXl} className="field">
                    <option value="full">With the domain: claire@myhomelab.local</option>
                    <option value="short">Without the domain: claire</option>
                    <option value="pve">Proxmox, with a realm: claire@realm</option>
                  </select>
                </div>
                {v.xPve ? (
                  <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                    <label htmlFor="xr" className="w-500">
                      Proxmox realm
                    </label>
                    <input id="xr" type="text" value={v.xr} onChange={v.onXr} className="field fs-14 mono" />
                  </div>
                ) : null}
              </div>
              {v.xErr ? (
                <p role="alert" className="m-0 bad-user fs-15">
                  {v.xErr}
                </p>
              ) : null}
              <div>
                <button type="button" onClick={v.addEnv} disabled={v.xCant} className="btn main" style={{ textDecoration: 'none' }}>
                  Add environment
                </button>
              </div>
            </section>
          </>
        ) : null}
        {v.tCalls ? (
          <>
            {v.hasCalls ? (
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '860px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th" style={{ width: '22%' }}>
                        Form
                      </th>
                      <th scope="col" className="th" style={{ width: '18%' }}>
                        When
                      </th>
                      <th scope="col" className="th" style={{ width: '20%' }}>
                        Environment
                      </th>
                      <th scope="col" className="th" style={{ width: '26%' }}>
                        Account used
                      </th>
                      <th scope="col" className="th" style={{ width: '14%' }}>
                        Result
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.calls?.map((r, i) => (
                      <tr key={i}>
                        <th scope="row" className="w-400" style={{ padding: '4px 12px', borderBottom: '1px solid #dce1ee' }}>
                          <button
                            type="button"
                            onClick={r?.pick}
                            aria-expanded={r?.open}
                            className="accent w-600 left"
                            style={{ minHeight: '48px', padding: '0', border: '0', borderRadius: '8px', background: 'transparent' }}
                          >
                            {r?.form}
                          </button>
                        </th>
                        <td className="td">{r?.when}</td>
                        <td className="td">{r?.env}</td>
                        <td className="td break">{r?.account}</td>
                        <td className="td">
                          <span className="w-600" style={{ background: '#d8f3e6', color: '#07452f', padding: '1px 10px', borderRadius: '8px' }}>
                            {r?.result}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            {v.noCalls ? <p className="m-0 muted">No call yet.</p> : null}
            {v.call ? (
              <section aria-label="Call details" className="col gap-12">
                <h2 className="h2">{v.call?.form}</h2>
                <p className="m-0 muted">
                  {'Sent by '}
                  {v.call?.by}
                  {' with the account '}
                  {v.call?.account}, who owns what was created.
                </p>
                <pre
                  className="m-0 mono break"
                  style={{
                    fontSize: '13px',
                    lineHeight: '1.55',
                    whiteSpace: 'pre-wrap',
                    background: '#11161c',
                    color: '#b6c2cf',
                    borderRadius: '14px',
                    padding: '16px 18px',
                  }}
                >
                  {v.call?.full}
                </pre>
              </section>
            ) : null}
          </>
        ) : null}
      </div>
    </Shell>
  );
}
