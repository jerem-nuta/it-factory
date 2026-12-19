import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call, isLdap, untrustedAt } from '../core/api';
import { Base, STATUS, stepList } from '../core/page';
import { go, tabHref } from '../core/router';
import { GROUPS, S, set, toast } from '../core/state';
import { inEnvs } from '../core/tags';
import type { ChangeEvent } from 'react';
import type { DbCheckStep } from '../core/answers';

export interface ConnectionState {
  steps?: null | DbCheckStep[];
  testing?: boolean;
  del?: boolean;
  error?: string;
  busy?: boolean;
  d?: any;
}

export class Connection extends Base<ConnectionState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const isNew = S.curDir.startsWith('new:'),
      d = S.dirs.find((x) => x.id === S.curDir);
    (this as any).isNew = isNew || !d;
    if (!d && !isNew) setTimeout(() => go('Settings'));
    const c: any = d?.config || {},
      type = isNew ? S.curDir.slice(4) : (d || { type: 'Active Directory' }).type,
      id = d ? d.id : [...crypto.getRandomValues(new Uint8Array(8))].map((x) => x.toString(16).padStart(2, '0')).join('');
    this.state = {
      steps: null,
      testing: false,
      del: false,
      error: '',
      busy: false,
      d: {
        id,
        type,
        name: d ? d.name : '',
        servers: c.servers && c.servers.length ? c.servers : ['', ''],
        enc: c.enc || 'LDAPS',
        user: c.user || '',
        password: '',
        base: c.base || '',
        attr: c.attr || '',
        ca: c.ca || '',
        metadata_url: c.metadata_url || '',
        metadata_xml: c.metadata_xml || '',
        issuer: c.issuer || '',
        client_id: c.client_id || '',
        group_attr: c.group_attr || '',
        user_attr: c.user_attr || '',
      },
    };
    (this as any).hasPass = !!(d && d.hasPass);
  }
  body() {
    return { ...this.state.d, name: this.state.d.name.trim(), is_new: (this as any).isNew };
  }
  async test() {
    this.setState({ testing: true, error: '', steps: null });
    try {
      const r = await call('POST', '/api/dirs/test', this.body());
      this.setState({ steps: r.steps, testing: false });
    } catch (e) {
      this.setState({ testing: false, error: errorText(e) });
    }
  }
  async save() {
    this.setState({ busy: true, error: '' });
    try {
      const r = await call('POST', '/api/dirs', this.body());
      delete GROUPS[this.state.d.id];
      delete STATUS[this.state.d.id];
      set(r.state);
      toast('Directory saved' + inEnvs(r.added));
      if ((this as any).isNew) {
        S.curDir = r.id;
        go('Groups');
      } else go('Settings');
    } catch (e) {
      this.setState({ busy: false, error: errorText(e) });
    }
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      ad = d.type === 'Active Directory',
      sso = !isLdap(d),
      up = (o: { [x: string]: string } | { enc: string } | { ca: string }) => this.setState((z: any) => ({ d: { ...z.d, ...o }, steps: null })),
      f = (k: string) => (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement> | React.ChangeEvent<HTMLTextAreaElement, HTMLTextAreaElement>) => up({ [k]: e.target.value }),
      at = location.origin + '/sso/' + d.id,
      base = d.name.includes('.')
        ? d.name
            .trim()
            .split('.')
            .map((x: any) => 'DC=' + x)
            .join(',')
        : 'DC=myhomelab,DC=local';
    const names = sso
      ? ['Reach the provider', 'Check its certificate', 'Read its settings']
      : ['Reach every server', 'Check their certificates', 'Sign in with the service account', 'Find users and groups'];
    const certAt = sso ? '' : untrustedAt((s.steps || []).map((x: any) => x.s).join('; '), d);
    return {
      title: (this as any).isNew ? 'New directory' : d.name,
      type: d.type,
      exists: !(this as any).isNew,
      ldap: !sso,
      sso,
      saml: d.type === 'SAML',
      oidc: d.type === 'OpenID Connect',
      name: d.name,
      onName: f('name'),
      nameHelp: ad ? 'The name of the Windows domain, such as myhomelab.local.' : 'People sign in as name@this.',
      servers: d.servers.map((val: any, i: number) => ({
        id: 'srv' + i,
        label: 'Server ' + (i + 1),
        val,
        rl: 'Remove server ' + (i + 1),
        only: d.servers.length < 2,
        on: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ servers: d.servers.map((x: any, j: number) => (j === i ? e.target.value : x)) }),
        remove: () => up({ servers: d.servers.filter((_: any, j: number) => j !== i) }),
      })),
      addServer: () => up({ servers: d.servers.concat('') }),
      ldaps: d.enc === 'LDAPS',
      stls: d.enc !== 'LDAPS',
      setLdaps: () => up({ enc: 'LDAPS' }),
      setStls: () => up({ enc: 'StartTLS' }),
      ca: d.ca,
      onCa: f('ca'),
      onCaFile: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        const x = e.target.files![0];
        if (x) x.text().then((t) => (t.includes('-----BEGIN') ? up({ ca: t }) : toast('This file is not in PEM format')));
      },
      bind: d.user,
      onBind: f('user'),
      bindHelp: ad ? 'Such as svc-itfactory@' + (d.name.trim() || 'myhomelab.local') + '.' : 'Such as uid=svc-itfactory,cn=users,' + (d.base || 'dc=myhomelab,dc=local') + '.',
      pass: d.password,
      onPass: f('password'),
      passHelp: (this as any).hasPass ? 'Leave empty to keep the present one.' : '',
      base: d.base,
      onBase: f('base'),
      baseHelp: 'Leave empty for ' + base + '.',
      attr: d.attr,
      onAttr: f('attr'),
      attrHelp: 'Leave empty for ' + (ad ? 'sAMAccountName' : 'uid') + '.',
      metaUrl: d.metadata_url,
      onMetaUrl: f('metadata_url'),
      metaXml: d.metadata_xml,
      onMetaXml: f('metadata_xml'),
      issuer: d.issuer,
      onIssuer: f('issuer'),
      clientId: d.client_id,
      onClientId: f('client_id'),
      groupAttr: d.group_attr,
      onGroupAttr: f('group_attr'),
      backLabel: d.type === 'SAML' ? 'Return address, also called ACS URL' : 'Return address, also called redirect URI',
      backUrl: at + (d.type === 'SAML' ? '/acs' : '/callback'),
      spId: at,
      steps: stepList(s.steps || names.map((t) => ({ t, s: s.testing ? 'Testing' : 'Not tested', ok: null }))),
      certErr: !!certAt,
      // in a new tab: this form, its password included, stays as typed
      lookCerts: () => window.open(tabHref('#CertAdmin/' + encodeURIComponent(certAt)), '_blank', 'noopener'),
      test: () => this.test(),
      testing: s.testing,
      testLabel: s.testing ? 'Testing' : s.steps ? 'Test again' : 'Test connection',
      cantSave: !d.name.trim() || s.busy,
      error: s.error,
      save: () => this.save(),
      delLabel: s.del ? 'Click again to delete' : 'Delete directory',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', `/api/dirs/${d.id}`, undefined, 'Directory deleted')) go('Settings');
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Connection['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Settings" banner v={v as any}>
      <div className="body">
        <div className="col gap-18">
          <div>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.type}
            </p>
          </div>
          {v.exists ? (
            <nav aria-label="Directory" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#f8f0ef', alignSelf: 'flex-start' }}>
              <a
                href="#Connection"
                aria-current="page"
                className="row middle ink w-600"
                style={{ minHeight: '44px', padding: '0 18px', borderRadius: '10px', textDecoration: 'none', background: '#ffffff' }}
              >
                Connection
              </a>
              <a href="#Groups" className="row middle ink w-500" style={{ minHeight: '44px', padding: '0 18px', borderRadius: '10px', textDecoration: 'none', background: 'transparent' }}>
                Groups and rights
              </a>
            </nav>
          ) : null}
        </div>
        {v.ldap ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
            <div className="col gap-36 min-0">
              <section className="col gap-16 min-0">
                <h2 className="h2">Servers</h2>
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="dn" className="w-500">
                    Directory name
                  </label>
                  <input id="dn" type="text" value={v.name} onChange={v.onName} className="field fs-14 mono" />
                  <span className="fs-14 muted">{v.nameHelp}</span>
                </div>
                {v.servers?.map((x: any, i: number) => (
                  <div key={i} className="row wrap bottom gap-8">
                    <div className="col gap-6" style={{ flex: '4 1 220px' }}>
                      <label htmlFor={x?.id} className="w-500">
                        {x?.label}
                      </label>
                      <input id={x?.id} type="text" value={x?.val} onChange={x?.on} placeholder="dc01.myhomelab.local" className="field fs-14 mono" />
                    </div>
                    <button type="button" onClick={x?.remove} aria-label={x?.rl} disabled={x?.only} className="btn" style={{ textDecoration: 'none' }}>
                      Remove
                    </button>
                  </div>
                ))}
                <p className="m-0 muted fs-15">
                  {'If the first server does not answer, '}
                  {v.app}
                  {' uses the second.'}
                </p>
                <div className="row wrap middle gap-8">
                  <button type="button" onClick={v.addServer} className="btn" style={{ textDecoration: 'none' }}>
                    <Icon name="plus" />
                    Add server
                  </button>
                </div>
              </section>
              <section className="col gap-16 min-0">
                <h2 className="h2">Encryption</h2>
                <fieldset className="group">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                    Method
                  </legend>
                  <div className="col gap-6">
                    <label htmlFor="enc3190" className="option">
                      <input id="enc3190" type="radio" name="enc" checked={v.ldaps} onChange={v.setLdaps} className="check" />
                      LDAPS, port 636
                    </label>
                    <label htmlFor="enc7824" className="option">
                      <input id="enc7824" type="radio" name="enc" checked={v.stls} onChange={v.setStls} className="check" />
                      StartTLS, port 389
                    </label>
                  </div>
                </fieldset>
                <p className="m-0 muted fs-15">Unencrypted LDAP is not available.</p>
                <div className="col gap-6">
                  <label htmlFor="dca" className="w-500">
                    Certificate of the CA that signed the servers
                  </label>
                  <textarea
                    id="dca"
                    rows={'4' as any}
                    value={v.ca}
                    onChange={v.onCa}
                    placeholder="-----BEGIN CERTIFICATE-----"
                    autoComplete="off"
                    className="border-box same-font ink mono"
                    style={{
                      width: '100%',
                      minHeight: '46px',
                      background: '#ffffff',
                      border: '1px solid #a0827f',
                      borderRadius: '12px',
                      padding: '12px 14px',
                      lineHeight: '1.5',
                      fontSize: '13px',
                      resize: 'vertical',
                    }}
                  />
                  <span className="fs-14 muted">Root CA, in PEM format. Leave empty if it is already published under Certificates.</span>
                </div>
                <div className="col gap-6">
                  <label htmlFor="dcf" className="w-500">
                    Or choose its file
                  </label>
                  <input
                    id="dcf"
                    type="file"
                    accept=".pem,.crt,.cer"
                    onChange={v.onCaFile}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '46px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', padding: '9px 14px' }}
                  />
                </div>
              </section>
            </div>
            <div className="col gap-36 min-0">
              <section className="col gap-16 min-0">
                <h2 className="h2">Service account</h2>
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="du" className="w-500">
                    Account
                  </label>
                  <input id="du" type="text" value={v.bind} onChange={v.onBind} autoComplete="off" className="field fs-14 mono" />
                  <span className="fs-14 muted">{v.bindHelp}</span>
                </div>
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="dp" className="w-500">
                    Password
                  </label>
                  <input id="dp" type="password" value={v.pass} onChange={v.onPass} autoComplete="new-password" className="field" />
                  <span className="fs-14 muted">
                    {'Encrypted before it is stored, and never shown again. '}
                    {v.passHelp}
                  </span>
                </div>
              </section>
              <section className="col gap-16 min-0">
                <h2 className="h2">Where to look</h2>
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="db" className="w-500">
                    Search base
                  </label>
                  <input id="db" type="text" value={v.base} onChange={v.onBase} className="field fs-14 mono" />
                  <span className="fs-14 muted">{v.baseHelp}</span>
                </div>
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="da" className="w-500">
                    User name attribute
                  </label>
                  <input id="da" type="text" value={v.attr} onChange={v.onAttr} className="field fs-14 mono" />
                  <span className="fs-14 muted">{v.attrHelp}</span>
                </div>
              </section>
              <section aria-label="Connection test" className="col gap-14" style={{ padding: '20px', borderRadius: '16px', background: '#f8f0ef' }}>
                <h2 className="h2">Connection test</h2>
                <ul aria-live="polite" className="m-0 col gap-10" style={{ listStyle: 'none', padding: '0' }}>
                  {v.steps?.map((p, i) => (
                    <li key={i} className="row wrap between" style={{ gap: '4px 16px' }}>
                      <span>{p?.t}</span>
                      <span style={{ fontWeight: '600', overflowWrap: 'anywhere', color: p?.k }}>{p?.s}</span>
                    </li>
                  ))}
                </ul>
                <div className="row wrap gap-8">
                  <button type="button" onClick={v.test} disabled={v.testing} className="btn" style={{ textDecoration: 'none' }}>
                    {v.testLabel}
                  </button>
                  {v.certErr ? (
                    <button type="button" onClick={v.lookCerts} className="btn" style={{ textDecoration: 'none' }}>
                      Look at its certificates
                    </button>
                  ) : null}
                </div>
              </section>
            </div>
          </div>
        ) : null}
        {v.sso ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
            <section className="col gap-16 min-0">
              <h2 className="h2">Provider</h2>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="sn" className="w-500">
                  Name
                </label>
                <input id="sn" type="text" value={v.name} onChange={v.onName} className="field" />
                <span className="fs-14 muted">Shown on the sign-in button.</span>
              </div>
              {v.saml ? (
                <>
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="sm" className="w-500">
                      Metadata address
                    </label>
                    <input id="sm" type="text" value={v.metaUrl} onChange={v.onMetaUrl} className="field fs-14 mono" />
                    <span className="fs-14 muted">In Authentik: the provider, then “Copy download URL” of the metadata.</span>
                  </div>
                  <div className="col gap-6">
                    <label htmlFor="sx" className="w-500">
                      Or paste the metadata
                    </label>
                    <textarea
                      id="sx"
                      rows={'4' as any}
                      value={v.metaXml}
                      onChange={v.onMetaXml}
                      placeholder={'<?xml version="1.0"?>'}
                      autoComplete="off"
                      className="border-box same-font ink mono"
                      style={{
                        width: '100%',
                        minHeight: '46px',
                        background: '#ffffff',
                        border: '1px solid #a0827f',
                        borderRadius: '12px',
                        padding: '12px 14px',
                        lineHeight: '1.5',
                        fontSize: '13px',
                        resize: 'vertical',
                      }}
                    />
                  </div>
                </>
              ) : null}
              {v.oidc ? (
                <>
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="oi" className="w-500">
                      Issuer address
                    </label>
                    <input id="oi" type="text" value={v.issuer} onChange={v.onIssuer} className="field fs-14 mono" />
                    <span className="fs-14 muted">In Authentik: “OpenID Configuration Issuer”.</span>
                  </div>
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="oc" className="w-500">
                      Client ID
                    </label>
                    <input id="oc" type="text" value={v.clientId} onChange={v.onClientId} className="field fs-14 mono" />
                  </div>
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="os" className="w-500">
                      Client secret
                    </label>
                    <input id="os" type="password" value={v.pass} onChange={v.onPass} autoComplete="new-password" className="field" />
                    <span className="fs-14 muted">
                      {'Encrypted before it is stored, and never shown again. '}
                      {v.passHelp}
                    </span>
                  </div>
                </>
              ) : null}
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="sg" className="w-500">
                  Group attribute
                </label>
                <input id="sg" type="text" value={v.groupAttr} onChange={v.onGroupAttr} className="field fs-14 mono" />
                <span className="fs-14 muted">
                  {v.app}
                  {" reads each person's groups from this attribute. Leave empty for the usual one."}
                </span>
              </div>
            </section>
            <div className="col gap-36 min-0">
              <section className="col gap-16 min-0">
                <h2 className="h2">Enter these in the provider</h2>
                <div className="col gap-6">
                  <span className="w-500">{v.backLabel}</span>
                  <div className="mono break" style={{ fontSize: '13px', userSelect: 'all', background: '#f8f0ef', borderRadius: '12px', padding: '12px 14px' }}>
                    {v.backUrl}
                  </div>
                </div>
                {v.saml ? (
                  <div className="col gap-6">
                    <span className="w-500">Audience, also called identifier</span>
                    <div className="mono break" style={{ fontSize: '13px', userSelect: 'all', background: '#f8f0ef', borderRadius: '12px', padding: '12px 14px' }}>
                      {v.spId}
                    </div>
                  </div>
                ) : null}
                <p className="m-0 muted fs-15">They use the address you are connected to now.</p>
              </section>
              <section aria-label="Connection test" className="col gap-14" style={{ padding: '20px', borderRadius: '16px', background: '#f8f0ef' }}>
                <h2 className="h2">Connection test</h2>
                <ul aria-live="polite" className="m-0 col gap-10" style={{ listStyle: 'none', padding: '0' }}>
                  {v.steps?.map((p, i) => (
                    <li key={i} className="row wrap between" style={{ gap: '4px 16px' }}>
                      <span>{p?.t}</span>
                      <span style={{ fontWeight: '600', overflowWrap: 'anywhere', color: p?.k }}>{p?.s}</span>
                    </li>
                  ))}
                </ul>
                <div>
                  <button type="button" onClick={v.test} disabled={v.testing} className="btn" style={{ textDecoration: 'none' }}>
                    {v.testLabel}
                  </button>
                </div>
              </section>
            </div>
          </div>
        ) : null}
        {v.error ? (
          <p role="alert" className="m-0 bad fs-15 break">
            {v.error}
          </p>
        ) : null}
        <div className="row wrap middle gap-12" style={{ borderTop: '1px solid #ecd9d7', paddingTop: '24px' }}>
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
            Save directory
          </button>
          <a href="#Settings" className="btn">
            Cancel
          </a>
          <span className="grow" />
          {v.exists ? (
            <button type="button" onClick={v.del} className="btn danger" style={{ textDecoration: 'none' }}>
              {v.delLabel}
            </button>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
