import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call, isLdap } from '../core/api';
import { genPw } from '../core/browser';
import { Base, STATUS } from '../core/page';
import { S } from '../core/state';

export interface SettingsState {
  adding: boolean;
  em: boolean;
  emPass: string;
}

export class Settings extends Base<SettingsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: SettingsState = { adding: false, em: false, emPass: '' };
  componentDidMount() {
    S.dirs
      .filter((d) => d.on && isLdap(d))
      .forEach((d) => {
        call('GET', `/api/dirs/${d.id}/status`).then(
          (r) => {
            STATUS[d.id] = r.status as any;
            this.setState({});
          },
          () => {},
        );
      });
  }
  renderVals() {
    const s = this.state,
      n = (id: string) => Object.keys(S.map).filter((k) => k.startsWith(id + '|')).length,
      add = (type: string) => () => {
        S.curDir = 'new:' + type;
      };
    return {
      adding: s.adding,
      addLabel: 'Add directory',
      toggleAdd: () => this.setState({ adding: !s.adding }),
      hasAd: S.dirs.some((d) => d.type === 'Active Directory'),
      addAd: add('Active Directory'),
      addLdap: add('LDAP'),
      addSaml: add('SAML'),
      addOidc: add('OpenID Connect'),
      noDirs: !S.dirs.length,
      dirs: S.dirs.map((d) => {
        const sso = !isLdap(d),
          g = n(d.id);
        return {
          ...d,
          status: !d.on ? 'Turned off' : sso ? 'Turned on' : STATUS[d.id] || 'Checking',
          enc: sso ? 'HTTPS, signed' : d.enc + ', certificate checked',
          groups: g === 0 ? 'No groups' : g === 1 ? '1 group' : g + ' groups',
          sw: 'Allow sign-in from ' + d.name,
          just: d.on ? 'flex-end' : 'flex-start',
          bg: d.on ? '#b3161f' : '#8b7a78',
          toggle: () => act('POST', `/api/dirs/${d.id}/switch`),
          conf: () => {
            S.curDir = d.id;
          },
          goGroups: () => {
            S.curDir = d.id;
          },
        };
      }),
      emState: S.emergency!.on ? 'It is on' + (S.emergency!.changed ? ', its password was changed on ' + S.emergency!.changed : '') + '.' : 'It is off.',
      em: s.em,
      toggleEm: () => this.setState({ em: !s.em, emPass: '' }),
      emPass: s.emPass,
      onEmPass: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ emPass: e.target.value }),
      genEm: () => this.setState({ emPass: genPw(24, false) }),
      emCant: s.emPass.length < 16,
      saveEm: async () => {
        if (await act('PUT', '/api/emergency', { password: s.emPass }, 'Emergency password changed')) this.setState({ em: false, emPass: '' });
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Settings['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Settings" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">Directories</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              Where people's accounts come from when they sign in.
            </p>
          </div>
          {v.hasAd ? (
            <a
              href="#AdPasswords"
              className="inline-row middle w-600 border-box ink"
              style={{ minHeight: '46px', padding: '0 18px', borderRadius: '12px', textDecoration: 'none', border: '1px solid #ecd9d7' }}
            >
              AD passwords
            </a>
          ) : null}
          <button type="button" onClick={v.toggleAdd} aria-expanded={v.adding} className="btn dark" style={{ textDecoration: 'none' }}>
            <Icon name="plus" />
            {v.addLabel}
          </button>
        </div>
        {v.adding ? (
          <section aria-label="Choose a type" className="col gap-16" style={{ padding: '20px', borderRadius: '20px', background: '#f8f0ef' }}>
            <h2 className="h2">What kind of directory?</h2>
            <div className="row wrap gap-12">
              <a
                onClick={v.addAd}
                href="#Connection"
                className="border-box ink col gap-10"
                style={{ flex: '1 1 210px', padding: '18px', borderRadius: '16px', background: '#ffffff', textDecoration: 'none' }}
              >
                <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#fde8e6' }}>
                  <Icon name="server" />
                </span>
                <span>
                  <strong className="w-600">Active Directory</strong>
                  <br />
                  <span className="fs-14 muted">Windows domain, over LDAPS</span>
                </span>
              </a>
              <a
                onClick={v.addLdap}
                href="#Connection"
                className="border-box ink col gap-10"
                style={{ flex: '1 1 210px', padding: '18px', borderRadius: '16px', background: '#ffffff', textDecoration: 'none' }}
              >
                <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#fde8e6' }}>
                  <Icon name="server" />
                </span>
                <span>
                  <strong className="w-600">LDAP</strong>
                  <br />
                  <span className="fs-14 muted">FreeIPA or OpenLDAP, over LDAPS or StartTLS</span>
                </span>
              </a>
              <a
                onClick={v.addSaml}
                href="#Connection"
                className="border-box ink col gap-10"
                style={{ flex: '1 1 210px', padding: '18px', borderRadius: '16px', background: '#ffffff', textDecoration: 'none' }}
              >
                <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#fde8e6' }}>
                  <Icon name="sign-in" />
                </span>
                <span>
                  <strong className="w-600">SAML</strong>
                  <br />
                  <span className="fs-14 muted">Authentik, ADFS or another provider</span>
                </span>
              </a>
              <a
                onClick={v.addOidc}
                href="#Connection"
                className="border-box ink col gap-10"
                style={{ flex: '1 1 210px', padding: '18px', borderRadius: '16px', background: '#ffffff', textDecoration: 'none' }}
              >
                <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#fde8e6' }}>
                  <Icon name="sign-in" />
                </span>
                <span>
                  <strong className="w-600">OpenID Connect</strong>
                  <br />
                  <span className="fs-14 muted">Authentik, Keycloak or another provider</span>
                </span>
              </a>
            </div>
          </section>
        ) : null}
        <div className="row middle gap-12" style={{ padding: '14px 18px', borderRadius: '14px', background: '#d8f3e6', color: '#07452f' }}>
          <Icon name="lock" />
          <span>Every directory connection is encrypted. Their passwords, keys and settings are encrypted in the database too.</span>
        </div>
        <ul className="m-0" style={{ listStyle: 'none', padding: '0' }}>
          {v.dirs?.map((d, i) => (
            <li key={i} className="row wrap middle" style={{ gap: '12px 24px', padding: '20px 0', borderBottom: '1px solid #ecd9d7' }}>
              <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#fde8e6' }}>
                <Icon name="server" />
              </span>
              <div className="min-0" style={{ flex: '2 1 210px' }}>
                <div className="w-600" style={{ fontSize: '18px' }}>
                  {d?.name}
                </div>
                <div className="fs-14 muted">{d?.type}</div>
              </div>
              <div className="min-0 fs-15" style={{ flex: '2 1 180px' }}>
                <div>{d?.status as React.ReactNode}</div>
                <div className="fs-14 muted">{d?.enc}</div>
              </div>
              <a onClick={d?.goGroups} href="#Groups" className="accent" style={{ flex: '0 1 100px', padding: '10px 0' }}>
                {d?.groups}
              </a>
              <div className="row middle gap-12">
                <button
                  type="button"
                  role="switch"
                  aria-checked={d?.on}
                  aria-label={d?.sw}
                  onClick={d?.toggle}
                  style={{ width: '64px', height: '44px', padding: '8px 6px', border: '0', borderRadius: '14px', background: 'transparent' }}
                >
                  <span
                    style={{
                      display: 'flex',
                      justifyContent: d?.just,
                      width: '52px',
                      height: '28px',
                      boxSizing: 'border-box',
                      padding: '3px',
                      borderRadius: '14px',
                      background: d?.bg,
                    }}
                  >
                    <span style={{ width: '22px', height: '22px', borderRadius: '11px', background: '#ffffff' }} />
                  </span>
                </button>
                <a onClick={d?.conf} href="#Connection" className="btn">
                  Configure
                </a>
              </div>
            </li>
          ))}
        </ul>
        {v.noDirs ? <p className="m-0 muted">No directory yet. Add one so that people can sign in with their own account.</p> : null}
        <div className="row wrap middle gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h2 className="h2">Emergency account</h2>
            <p className="m-0 muted">
              {'A local account for when no directory answers. Its user name is emergency. Every use is recorded. '}
              {v.emState}
            </p>
          </div>
          <button type="button" onClick={v.toggleEm} aria-expanded={v.em} className="btn" style={{ textDecoration: 'none' }}>
            Change password
          </button>
        </div>
        {v.em ? (
          <section aria-label="New emergency password" className="col gap-14" style={{ padding: '20px', borderRadius: '16px', background: '#f8f0ef' }}>
            <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
              <label htmlFor="emp" className="w-500">
                New emergency password
              </label>
              <input id="emp" type="text" value={v.emPass} onChange={v.onEmPass} autoComplete="off" className="field fs-14 mono" />
              <span className="fs-14 muted">At least 16 characters. Keep it in a safe place: it is not shown again.</span>
            </div>
            <div className="row wrap middle gap-8">
              <button type="button" onClick={v.saveEm} disabled={v.emCant} className="btn dark" style={{ textDecoration: 'none' }}>
                Save this password
              </button>
              <button type="button" onClick={v.genEm} className="btn" style={{ textDecoration: 'none' }}>
                Generate
              </button>
              <button type="button" onClick={v.toggleEm} className="btn" style={{ textDecoration: 'none' }}>
                Cancel
              </button>
            </div>
          </section>
        ) : null}
      </div>
    </Shell>
  );
}
