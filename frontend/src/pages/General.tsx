import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act } from '../core/api';
import { PIC_TYPES, form, kbText } from '../core/browser';
import { Base } from '../core/page';
import { S, nOf } from '../core/state';
import type { ChangeEvent } from 'react';

export interface GeneralState {
  fq: string;
  fqDone: null | { name: string; old: string; ownOk: boolean };
  fqBusy: boolean;
  lk: any;
  picErr: string;
  logoErr: string;
  sec: { mfa: string; idle: string; pause: string };
  name: string;
  w:
    | { mode: string; http: string; https: string; cert: string; certFile: null; keyFile: null }
    | { certFile: null; keyFile: null; mode: string; http: string; https: string; cert: string }
    | { mode: string; http: string; https: string; cert: string; certFile: File | null; keyFile: File | null };
  pfxPass: string;
  note: string;
  busy: boolean;
}

// General settings, Sign-in page: what the admin chose, before saving
export const lookForm = () => {
  const l: any = S.look || {};
  return {
    side: l.side || 'chars',
    welcome: l.welcome || '',
    notice: l.notice || '',
    accept: !!l.accept,
    pic: null,
    logo: null,
    dropPic: false,
    dropLogo: false,
  };
};

export class General extends Base<GeneralState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: GeneralState = {
    fq: S.web!.host || '',
    fqDone: null,
    fqBusy: false,
    lk: lookForm(),
    picErr: '',
    logoErr: '',
    sec: { mfa: S.rules?.mfa || 'no', idle: String(S.rules?.idle || 15), pause: String(S.rules?.pause || 30) },
    name: S.app,
    w: { mode: S.web!.mode, http: S.web!.http, https: S.web!.https, cert: S.web!.cert, certFile: null, keyFile: null },
    pfxPass: '',
    note: '',
    busy: false,
  };
  async save() {
    const s = this.state,
      w = s.w;
    this.setState({ busy: true, note: '' });
    const ru = S.rules || {},
      sec = { mfa: s.sec.mfa, idle: +s.sec.idle, pause: +s.sec.pause };
    if (sec.mfa !== ru.mfa || sec.idle !== ru.idle || sec.pause !== ru.pause) {
      if (!(await act('PUT', '/api/signin-rules', sec))) return this.setState({ busy: false });
    }
    if (this.lookChanged()) {
      const lk = s.lk,
        r = await act(
          'POST',
          '/api/look',
          form({
            side: lk.side,
            welcome: lk.welcome.trim(),
            notice: lk.notice.trim(),
            accept: lk.accept && !!lk.notice.trim(),
            drop_pic: lk.dropPic,
            drop_logo: lk.dropLogo,
            pic: lk.pic && lk.pic.file,
            logo: lk.logo && lk.logo.file,
          }),
        );
      if (!r) return this.setState({ busy: false });
      const l = S.look;
      S.pub = { ...S.pub, look: { side: l!.side, welcome: l!.welcome, notice: l!.notice, accept: l!.accept, pic: l!.pic, logo: l!.logo } };
      this.setState({ lk: lookForm() });
    }
    const r = await act(
      'POST',
      '/api/general',
      form({
        name: s.name.trim(),
        mode: w.mode,
        http: w.http,
        https: w.https,
        cert: w.cert,
        password: s.pfxPass,
        cert_file: w.cert === 'own' ? w.certFile : null,
        key_file: w.cert === 'own' ? w.keyFile : null,
      }),
      'Settings saved',
    );
    this.setState(
      (r
        ? {
            busy: false,
            name: S.app,
            pfxPass: '',
            w: { ...w, certFile: null, keyFile: null },
            note: 'Settings saved. A new certificate, or a change between HTTP and HTTPS, applies within a few seconds.',
          }
        : { busy: false }) as any,
    );
  }
  lookChanged() {
    const lk = this.state.lk,
      o = lookForm();
    return !!(lk.pic || lk.logo || lk.dropPic || lk.dropLogo || ['side', 'welcome', 'notice', 'accept'].some((k) => (k === 'accept' ? lk.accept && !!lk.notice.trim() : lk[k]) !== (o as any)[k]));
  }
  // The picture and the logo are read here for the preview; the server checks their bytes again, and removes the photo details.
  lookVals() {
    const s = this.state,
      lk = s.lk,
      L: any = S.look || {},
      up = (o: any, e?: { [x: number]: string }) => this.setState({ lk: { ...lk, ...o }, ...e, note: 'Changes not saved yet' });
    const read = (max: number, key: string, err: string) => (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
      const f = e.target.files![0];
      e.target.value = '';
      if (!f) return;
      if (!PIC_TYPES.includes(f.type)) return this.setState({ [err]: f.name + ' is not a PNG, JPEG or WebP picture.' } as any);
      if (f.size > max) return this.setState({ [err]: f.name + ' is ' + kbText(f.size) + '. The limit is ' + kbText(max) + '.' } as any);
      const r = new FileReader();
      r.onload = () => up({ [key]: { file: f, url: r.result, name: f.name + ', ' + kbText(f.size) } }, { [err]: '' });
      r.readAsDataURL(f);
    };
    const hasPic = !!lk.pic || (!!L.pic && !lk.dropPic),
      hasLogo = !!lk.logo || (!!L.logo && !lk.dropLogo),
      mine = lk.side === 'mine';
    const picUrl = lk.pic ? lk.pic.url : hasPic ? '/look/pic?v=' + L.pic : '',
      logoUrl = lk.logo ? lk.logo.url : hasLogo ? '/look/logo?v=' + L.logo : '';
    return {
      lkChars: !mine,
      lkMine: mine,
      setChars: () => up({ side: 'chars' }),
      setMine: () => up({ side: 'mine' }),
      lkPic: mine && hasPic,
      lkPicCss: picUrl ? 'url("' + picUrl + '")' : 'none',
      lkPicName: lk.pic ? lk.pic.name + ' is ready. It is saved with the settings.' : hasPic ? L.picName + '.' : '',
      lkPicErr: s.picErr || (mine && !hasPic ? 'Choose a picture, or keep the usual characters.' : ''),
      onPic: read(2097152, 'pic', 'picErr'),
      noPic: () => up({ pic: null, dropPic: !!L.pic, side: 'chars' }),
      lkLogo: logoUrl,
      lkLogoName: lk.logo ? lk.logo.name + ' is ready. It is saved with the settings.' : hasLogo ? L.logoName + '.' : '',
      lkLogoErr: s.logoErr,
      onLogo: read(307200, 'logo', 'logoErr'),
      noLogo: () => up({ logo: null, dropLogo: !!L.logo }),
      lkWelcome: lk.welcome,
      onWelcome: (e: React.ChangeEvent<HTMLTextAreaElement, HTMLTextAreaElement>) => up({ welcome: e.target.value.slice(0, 200) }),
      lkNotice: lk.notice,
      onNotice: (e: React.ChangeEvent<HTMLTextAreaElement, HTMLTextAreaElement>) => up({ notice: e.target.value.slice(0, 800) }),
      // 2.5c: the texts a new IT Factory starts with
      lkFirst: () => up({ ...S.look?.first }),
      lkIsFirst: !S.look?.first || (lk.welcome === S.look.first.welcome && lk.notice === S.look.first.notice),
      lkNoNotice: !lk.notice.trim(),
      lkAccept: lk.accept && !!lk.notice.trim(),
      lkShown: lk.accept ? '' : lk.notice,
      lkSaid: S.look?.accept && lk.notice.trim() === S.look.notice ? ' ' + nOf(S.look.said || 0, 'person has', 'people have') + ' accepted the text of today.' : '',
      onAccept: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ accept: e.target.checked }),
      lkBad: mine && !hasPic,
    };
  }
  renderVals() {
    const s = this.state,
      w = s.w,
      up = (o: { mode?: string; http?: string; https?: string; cert?: string; certFile?: File; keyFile?: File }) => this.setState({ w: { ...w, ...o }, note: 'Changes not saved yet' }),
      num = (e: ChangeEvent<HTMLInputElement, HTMLInputElement>) => e.target.value.replace(/\D/g, '').slice(0, 5);
    const https = w.mode === 'https',
      bad = (p: string) => !p || +p < 1 || +p > 65535,
      host = S.web!.host;
    const portErr = bad(w.http) || bad(w.https) ? 'Use a port from 1 to 65535.' : w.http === w.https ? 'HTTP and HTTPS need different ports.' : '';
    const url = https ? 'https://' + host + (w.https === '443' ? '' : ':' + w.https) : 'http://' + host + (w.http === '80' ? '' : ':' + w.http);
    const fn = w.certFile ? w.certFile.name : '',
      pfx = /\.(pfx|p12)$/i.test(fn),
      own = w.cert === 'own',
      kept = own && S.web!.cert === 'own' && !w.certFile,
      certOk = !own || kept || (w.certFile && (pfx || w.keyFile)),
      moved = !portErr && S.web!.platform === 'docker' && (w.http !== S.web!.envHttp || w.https !== S.web!.envHttps);
    const rule = (k: string) => (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ sec: { ...s.sec, [k]: e.target.value }, note: 'Changes not saved yet' });
    return {
      ...s.sec,
      onMfa: rule('mfa'),
      onIdle: rule('idle'),
      onPause: rule('pause'),
      // The address people type (FQDN), changed on its own: it moves the self-signed certificate and everyone signs in again
      ...(() => {
        const fq = s.fq.trim().toLowerCase().replace(/\.$/, ''),
          now = S.web!.host || '',
          ok = /^(?=.{3,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,62}$/.test(fq),
          d = s.fqDone;
        const url = (n: any) => 'https://' + n + (String(S.web!.https) === '443' ? '' : ':' + S.web!.https) + '/';
        return {
          fq: s.fq,
          onFq: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ fq: e.target.value.slice(0, 253), fqDone: null }),
          fqErr: s.fq.trim() && !ok ? 'A full name, such as it-factory.emeagso2026.local' : '',
          fqCant: !ok || fq === now || s.fqBusy,
          fqSelf: S.web!.cert !== 'own',
          fqNow: now,
          changeFq: async () => {
            if (!ok || fq === now) return;
            this.setState({ fqBusy: true });
            const r = await act('PUT', '/api/general/host', { name: fq });
            this.setState({ fqBusy: false, fqDone: r ? { name: r.host, old: r.old, ownOk: r.own_ok } : null });
          },
          fqDone: !!d,
          fqUrl: d ? url(d.name) : '',
          fqDoneText: d
            ? 'IT Factory is now ' +
              d.name +
              '. ' +
              (S.web!.cert === 'own'
                ? d.ownOk
                  ? 'Your certificate is valid for this name.'
                  : 'Your certificate is for ' + d.old + ': browsers warn until you install one for ' + d.name + ' (Certificates, Request a certificate, then General settings, My own certificate).'
                : 'A new self-signed certificate was made for it.')
            : '',
          fqLeft: d
            ? [
                ['DNS', 'An A record and its reverse (PTR) for ' + d.name + ', to this server. Keep ' + d.old + ' for a while: it still answers, with a certificate warning.'],
                ['Authentik or another provider', 'The return address and the audience shown in Directories now use ' + d.name + ': copy them into the provider.'],
                ['Grafana', 'If you use it: sudo bash scripts/setup-monitoring.sh on the server, for the new name.'],
                ['Everyone', 'Signs in again at ' + url(d.name) + ', and updates their bookmarks.'],
              ].map(([t, x]) => ({ t, x }))
            : [],
        };
      })(),
      name: s.name,
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ name: e.target.value.slice(0, 24), note: 'Changes not saved yet' }),
      renamed: s.name !== 'IT Factory',
      resetName: () => this.setState({ name: 'IT Factory', note: 'Changes not saved yet' }),
      https,
      http: !https,
      setHttps: () => up({ mode: 'https' }),
      setHttp: () => up({ mode: 'http' }),
      httpPort: w.http,
      httpsPort: w.https,
      onHttpPort: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ http: num(e) }),
      onHttpsPort: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ https: num(e) }),
      portErr,
      address: portErr ? 'Fix the ports first' : url,
      redirect: portErr
        ? ''
        : S.web!.behind
          ? 'HTTPS is handled in front of ' + S.app + ', for example by the Kubernetes ingress.'
          : https
            ? 'Anyone using http on port ' + w.http + ' is sent there.'
            : '',
      portNote: moved ? 'After saving, also change the ports on the server: in /opt/it-factory/.env, then run the last line.' : '',
      portCmd: 'HTTP_PORT=' + w.http + '\nHTTPS_PORT=' + w.https + '\n\ncd /opt/it-factory && sudo docker compose up -d',
      selfS: !own,
      own,
      setSelf: () => up({ cert: 'self' }),
      setOwn: () => up({ cert: 'own' }),
      selfExp: S.web!.cert === 'self' ? S.web!.selfExp : 'one year after saving',
      host,
      renew: () => act('POST', '/api/general/self-signed', undefined, 'New self-signed certificate ready'),
      onCert: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ certFile: e.target.files![0] || null }),
      onKey: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ keyFile: e.target.files![0] || null }),
      isPfx: pfx,
      needKey: !pfx,
      pfxPass: s.pfxPass,
      onPfxPass: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ pfxPass: e.target.value }),
      certMsg: kept ? 'Your certificate is in use. It expires on ' + S.web!.selfExp + '.' : own && fn ? (certOk ? fn + ' is ready to use.' : 'Add the private key too.') : '',
      ...this.lookVals(),
      cantSave: !s.name.trim() || !!portErr || !certOk || s.busy || this.lookVals().lkBad,
      note: s.note,
      save: () => this.save(),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<General['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="General" banner v={v as any}>
      <div className="body">
        <h1 className="h1">General settings</h1>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">Name</h2>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="appname" className="w-500">
                  Application name
                </label>
                <input id="appname" type="text" value={v.name} onChange={v.onName} className="field" />
                <span className="fs-14 muted">Shown in the menu, on the sign-in page and in the browser tab.</span>
              </div>
              {v.renamed ? (
                <div>
                  <button type="button" onClick={v.resetName} className="btn" style={{ textDecoration: 'none' }}>
                    Back to IT Factory
                  </button>
                </div>
              ) : null}
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto', paddingTop: '6px' }}>
                <label htmlFor="fqdn" className="w-500">
                  Address of IT Factory (FQDN)
                </label>
                <div className="row wrap gap-8">
                  <input
                    id="fqdn"
                    type="text"
                    value={v.fq}
                    onChange={v.onFq}
                    autoComplete="off"
                    spellCheck="false"
                    aria-invalid={v.fqErr as React.AriaAttributes['aria-invalid']}
                    className="min-0 border-box same-font ink mono fs-15"
                    style={{
                      flex: '1 1 260px',
                      minHeight: '46px',
                      padding: '0 14px',
                      background: '#ffffff',
                      border: '1px solid #a0827f',
                      borderRadius: '12px',
                    }}
                  />
                  <button type="button" onClick={v.changeFq} disabled={v.fqCant} className="btn dark">
                    Change the address
                  </button>
                </div>
                {v.fqErr ? <span className="fs-14 bad">{v.fqErr}</span> : null}
                <span className="fs-14 muted">
                  {'The name people type in their browser, now '}
                  {v.fqNow}. Changing it makes a new self-signed certificate for it, if you use one; syslog and Prometheus follow. Everyone signs in again at the new address. The DNS, your own
                  certificate and Authentik change outside IT Factory: the list comes after the change.
                </span>
              </div>
              {v.fqDone ? (
                <div role="status" className="col gap-10" style={{ padding: '16px', borderRadius: '12px', background: '#e2f4e8', color: '#0f4d27' }}>
                  <strong className="w-600">{v.fqDoneText}</strong>
                  <a href={v.fqUrl} className="w-600" style={{ color: '#0f4d27' }}>
                    {'Open '}
                    {v.fqUrl}
                  </a>
                  <div className="w-600 ink">Still to do, outside IT Factory</div>
                  <ul className="m-0 ink col gap-4" style={{ paddingLeft: '20px' }}>
                    {v.fqLeft?.map((l, i) => (
                      <li key={i}>
                        <strong className="w-600">{l?.t}:</strong> {l?.x}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Web access</h2>
              <fieldset className="group">
                <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                  How people connect
                </legend>
                <div className="col gap-6">
                  <label htmlFor="acc1807" className="option">
                    <input id="acc1807" type="radio" name="acc" checked={v.https} onChange={v.setHttps} className="check" />
                    HTTPS only, HTTP is redirected to HTTPS
                  </label>
                  <label htmlFor="acc462" className="option">
                    <input id="acc462" type="radio" name="acc" checked={v.http} onChange={v.setHttp} className="check" />
                    HTTP, not encrypted
                  </label>
                </div>
              </fieldset>
              {v.http ? (
                <div role="alert" className="row gap-10" style={{ background: '#ffd9a8', color: '#5a3300', padding: '14px 18px', borderRadius: '14px' }}>
                  <Icon name="warning" />
                  <span>Passwords will cross the network unencrypted. Use this only for a short test.</span>
                </div>
              ) : null}
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                  <label htmlFor="hp" className="w-500">
                    HTTP port
                  </label>
                  <input id="hp" type="text" value={v.httpPort} onChange={v.onHttpPort} inputMode="numeric" className="field fs-14 mono" />
                </div>
                {v.https ? (
                  <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                    <label htmlFor="sp" className="w-500">
                      HTTPS port
                    </label>
                    <input id="sp" type="text" value={v.httpsPort} onChange={v.onHttpsPort} inputMode="numeric" className="field fs-14 mono" />
                  </div>
                ) : null}
              </div>
              {v.portErr ? (
                <p role="alert" className="m-0 bad fs-15">
                  {v.portErr}
                </p>
              ) : null}
              <div style={{ padding: '14px 18px', borderRadius: '14px', background: '#f8f0ef' }}>
                <div className="w-500">Address after saving</div>
                <div className="mono fs-15 break">{v.address}</div>
                <div className="fs-14 muted">{v.redirect}</div>
              </div>
              {v.portNote ? (
                <div className="col gap-8" style={{ background: '#ffe2a3', color: '#4a2f00', padding: '14px 18px', borderRadius: '14px' }}>
                  <span>{v.portNote}</span>
                  <div className="mono break" style={{ fontSize: '13px', whiteSpace: 'pre-wrap', userSelect: 'all' }}>
                    {v.portCmd}
                  </div>
                </div>
              ) : null}
            </section>
          </div>
          {v.https ? (
            <section className="col gap-16 min-0">
              <h2 className="h2">HTTPS certificate</h2>
              <fieldset className="group">
                <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                  Which certificate
                </legend>
                <div className="col gap-6">
                  <label htmlFor="crt1634" className="option">
                    <input id="crt1634" type="radio" name="crt" checked={v.selfS} onChange={v.setSelf} className="check" />
                    Self-signed
                  </label>
                  <label htmlFor="crt8610" className="option">
                    <input id="crt8610" type="radio" name="crt" checked={v.own} onChange={v.setOwn} className="check" />
                    My own certificate
                  </label>
                </div>
              </fieldset>
              {v.selfS ? (
                <>
                  <p className="m-0 muted fs-15">Created automatically. Browsers show a warning until people trust it.</p>
                  <div className="m-0 ink">
                    <div className="w-500">{v.host}</div>
                    <div className="fs-15 muted">
                      {'Expires '}
                      {v.selfExp}
                    </div>
                  </div>
                  <div>
                    <button type="button" onClick={v.renew} className="btn" style={{ textDecoration: 'none' }}>
                      Create a new one
                    </button>
                  </div>
                </>
              ) : null}
              {v.own ? (
                <>
                  <div className="col gap-6">
                    <label htmlFor="cf" className="w-500">
                      Certificate
                    </label>
                    <input
                      id="cf"
                      type="file"
                      accept=".pem,.crt,.cer,.pfx,.p12"
                      onChange={v.onCert}
                      className="border-box same-font ink"
                      style={{
                        width: '100%',
                        minHeight: '46px',
                        background: '#ffffff',
                        border: '1px solid #a0827f',
                        borderRadius: '12px',
                        padding: '9px 14px',
                      }}
                    />
                    <span className="fs-14 muted">PEM or PFX. Include the intermediate certificates.</span>
                  </div>
                  {v.needKey ? (
                    <div className="col gap-6">
                      <label htmlFor="ck" className="w-500">
                        Private key
                      </label>
                      <input
                        id="ck"
                        type="file"
                        accept=".pem,.key"
                        onChange={v.onKey}
                        className="border-box same-font ink"
                        style={{
                          width: '100%',
                          minHeight: '46px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                          padding: '9px 14px',
                        }}
                      />
                      <span className="fs-14 muted">Encrypted before it is stored, and never shown again.</span>
                    </div>
                  ) : null}
                  {v.isPfx ? (
                    <div className="col gap-6">
                      <label htmlFor="pfxp" className="w-500">
                        PFX password
                      </label>
                      <input id="pfxp" type="password" autoComplete="off" value={v.pfxPass} onChange={v.onPfxPass} className="field" />
                    </div>
                  ) : null}
                  {v.certMsg ? <p className="m-0 muted fs-15">{v.certMsg}</p> : null}
                </>
              ) : null}
            </section>
          ) : null}
        </div>
        <section className="col gap-16 min-0">
          <h2 className="h2">Sign-in</h2>
          <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
            <label htmlFor="sg1" className="w-500">
              Phone code (MFA)
            </label>
            <select id="sg1" value={v.mfa} onChange={v.onMfa} className="field">
              <option value="no">Nobody</option>
              <option value="choose">Each person chooses</option>
              <option value="admin">Admins</option>
              <option value="all">Everyone</option>
            </select>
            <span className="fs-14 muted">
              After the password, 6 digits from an authenticator app (TOTP). It needs no Internet and no other service. Sign-ins through Authentik or another provider use its own MFA. The emergency
              account is never asked, and each of its sign-ins goes to Activity, syslog and Grafana.
            </span>
          </div>
          <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
            <label htmlFor="sg2" className="w-500">
              Sign out after no activity for
            </label>
            <select id="sg2" value={v.idle} onChange={v.onIdle} className="field">
              <option value="15">15 minutes</option>
              <option value="30">30 minutes</option>
              <option value="60">1 hour</option>
            </select>
          </div>
          <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
            <label htmlFor="sg3" className="w-500">
              After five wrong passwords, wait
            </label>
            <select id="sg3" value={v.pause} onChange={v.onPause} className="field">
              <option value="15">15 minutes</option>
              <option value="30">30 minutes</option>
              <option value="60">1 hour</option>
            </select>
          </div>
        </section>
        <section className="col gap-16 min-0">
          <h2 className="h2">Sign-in page</h2>
          <p className="m-0 muted fs-15">What people see before they sign in. Pictures are kept in the database, so the page loads nothing from outside.</p>
          <fieldset className="group">
            <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
              Left side
            </legend>
            <div className="col gap-6">
              <label htmlFor="lk-c" className="option">
                <input id="lk-c" type="radio" name="lkside" checked={v.lkChars} onChange={v.setChars} className="check" />
                The usual characters
              </label>
              <label htmlFor="lk-p" className="option">
                <input id="lk-p" type="radio" name="lkside" checked={v.lkMine} onChange={v.setMine} className="check" />
                My picture
              </label>
            </div>
          </fieldset>
          {v.lkMine ? (
            <>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="lk-pic" className="w-500">
                  Picture
                </label>
                <input
                  id="lk-pic"
                  type="file"
                  accept=".png,.jpg,.jpeg,.webp"
                  onChange={v.onPic}
                  className="border-box same-font ink"
                  style={{ width: '100%', minHeight: '46px', padding: '9px 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                />
                <span className="fs-14 muted">
                  PNG, JPEG or WebP, up to 2 MB. It fills the left side and is cropped to fit the window: upright works best, such as 1200 × 1600 pixels, with what matters in the middle.
                </span>
              </div>
              {v.lkPicErr ? (
                <p role="alert" className="m-0 bad fs-15">
                  {v.lkPicErr}
                </p>
              ) : null}
              {v.lkPicName ? (
                <div className="row wrap middle gap-12">
                  <span className="min-0 break" style={{ flex: '1 1 200px' }}>
                    {v.lkPicName}
                  </span>
                  <button type="button" onClick={v.noPic} className="btn" style={{ textDecoration: 'none' }}>
                    Remove picture
                  </button>
                </div>
              ) : null}
            </>
          ) : null}
          <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
            <label htmlFor="lk-logo" className="w-500">
              Logo
            </label>
            <input
              id="lk-logo"
              type="file"
              accept=".png,.jpg,.jpeg,.webp"
              onChange={v.onLogo}
              className="border-box same-font ink"
              style={{ width: '100%', minHeight: '46px', padding: '9px 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
            />
            <span className="fs-14 muted">
              Optional. Shown above the title, at most 260 × 64 pixels. Make it wide, about 4 to 1, such as 520 × 128 pixels for sharp screens, on a transparent background with no margin around it.
              PNG, JPEG or WebP, up to 300 KB.
            </span>
          </div>
          {v.lkLogoErr ? (
            <p role="alert" className="m-0 bad fs-15">
              {v.lkLogoErr}
            </p>
          ) : null}
          {v.lkLogoName ? (
            <div className="row wrap middle gap-12">
              <span className="min-0 break" style={{ flex: '1 1 200px' }}>
                {v.lkLogoName}
              </span>
              <button type="button" onClick={v.noLogo} className="btn" style={{ textDecoration: 'none' }}>
                Remove logo
              </button>
            </div>
          ) : null}
          <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
            <label htmlFor="lk-w" className="w-500">
              Welcome text
            </label>
            <textarea
              id="lk-w"
              rows={'2' as any}
              maxLength={'200' as any}
              value={v.lkWelcome}
              onChange={v.onWelcome}
              className="border-box same-font ink"
              style={{ width: '100%', padding: '10px 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', resize: 'vertical' }}
            />
            <span className="fs-14 muted">Optional. Under the title. For example: Lab vault. Sign in with your lab account.</span>
          </div>
          <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
            <label htmlFor="lk-n" className="w-500">
              Notice
            </label>
            <textarea
              id="lk-n"
              rows={'4' as any}
              maxLength={'800' as any}
              value={v.lkNotice}
              onChange={v.onNotice}
              className="border-box same-font ink"
              style={{ width: '100%', padding: '10px 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', resize: 'vertical' }}
            />
            <span className="fs-14 muted">Optional. Who may use it, and what is recorded. Use the wording of your company if it has one.</span>
            <button
              type="button"
              onClick={v.lkFirst}
              disabled={v.lkIsFirst}
              className="ink w-600"
              style={{
                alignSelf: 'flex-start',
                minHeight: '44px',
                padding: '0 18px',
                borderRadius: '12px',
                border: '1px solid #ecd9d7',
                background: '#ffffff',
              }}
            >
              Use the default texts
            </button>
          </div>
          <label htmlFor="lk-a" className="option">
            <input id="lk-a" type="checkbox" checked={v.lkAccept} disabled={v.lkNoNotice} onChange={v.onAccept} className="check" />
            <span>
              People must accept the notice
              <span className="block fs-14 muted">Once for each person, after their password. When you change the text, they accept it again at their next sign-in.{v.lkSaid}</span>
            </span>
          </label>
          <div className="col gap-6">
            <div className="w-500">Preview</div>
            <div aria-hidden="true" style={{ containerType: 'inline-size', width: '100%', maxWidth: '760px' }}>
              <div
                className="row border-box"
                style={{
                  gap: '0.833cqw',
                  padding: '0.833cqw',
                  borderRadius: '1.389cqw',
                  background: '#11161c',
                  aspectRatio: '16 / 10',
                  overflow: 'hidden',
                  fontFamily: "'Onest', 'Segoe UI', sans-serif",
                  lineHeight: '1.5',
                  color: '#101a3a',
                }}
              >
                {v.lkPic ? (
                  <div
                    style={{
                      flex: '4 1 0',
                      minWidth: '0',
                      borderRadius: '1.389cqw',
                      backgroundColor: '#1c2430',
                      backgroundImage: v.lkPicCss,
                      backgroundSize: 'cover',
                      backgroundPosition: 'center',
                    }}
                  />
                ) : null}
                {v.lkChars ? (
                  <div className="min-0 col centered middle mono w-600" style={{ flex: '4 1 0', fontSize: '10.972cqw', lineHeight: '1.15' }}>
                    <div>
                      <span style={{ color: '#47556a' }}>k</span>
                      <span style={{ color: '#47556a' }}>R</span>
                      <span style={{ color: '#8fa5ff' }}>7</span>
                      <span style={{ color: '#ffb870' }}>#</span>
                      <span style={{ color: '#47556a' }}>v</span>
                    </div>
                    <div>
                      <span style={{ color: '#8fa5ff' }}>2</span>
                      <span style={{ color: '#47556a' }}>Q</span>
                      <span style={{ color: '#47556a' }}>z</span>
                      <span style={{ color: '#ffb870' }}>!</span>
                      <span style={{ color: '#8fa5ff' }}>9</span>
                    </div>
                    <div>
                      <span style={{ color: '#47556a' }}>p</span>
                      <span style={{ color: '#47556a' }}>L</span>
                      <span style={{ color: '#ffb870' }}>-</span>
                      <span style={{ color: '#47556a' }}>w</span>
                      <span style={{ color: '#8fa5ff' }}>4</span>
                    </div>
                    <div>
                      <span style={{ color: '#47556a' }}>x</span>
                      <span style={{ color: '#ffb870' }}>?</span>
                      <span style={{ color: '#8fa5ff' }}>8</span>
                      <span style={{ color: '#47556a' }}>T</span>
                      <span style={{ color: '#47556a' }}>n</span>
                    </div>
                  </div>
                ) : null}
                <div className="min-0 border-box row middle centered" style={{ flex: '6 1 0', borderRadius: '1.389cqw', background: '#ffffff', padding: '3.333cqw 2.222cqw', overflow: 'hidden' }}>
                  <div className="col" style={{ width: '100%', maxWidth: '27.778cqw', gap: '1.389cqw' }}>
                    {v.lkLogo ? <img src={v.lkLogo} alt="" style={{ maxHeight: '4.444cqw', maxWidth: '18.056cqw', objectFit: 'contain', alignSelf: 'flex-start' }} /> : null}
                    <div className="w-700" style={{ fontSize: '2.778cqw', lineHeight: '1.15', letterSpacing: '-0.02em' }}>
                      {'Sign in to '}
                      {v.name}
                    </div>
                    {v.lkWelcome ? (
                      <div className="pre-line break" style={{ fontSize: '1.250cqw' }}>
                        {v.lkWelcome}
                      </div>
                    ) : null}
                    {v.lkShown ? (
                      <div
                        className="pre-line break"
                        style={{
                          fontSize: '1.042cqw',
                          padding: '0.972cqw 1.250cqw',
                          borderRadius: '0.972cqw',
                          background: '#eef1f8',
                          borderLeft: '0.278cqw solid #2346e8',
                          maxHeight: '16.667cqw',
                          overflow: 'hidden',
                        }}
                      >
                        {v.lkNotice}
                      </div>
                    ) : null}
                    <div className="col" style={{ gap: '0.417cqw' }}>
                      <div className="w-500" style={{ fontSize: '1.111cqw' }}>
                        User name
                      </div>
                      <div className="border-box" style={{ height: '3.194cqw', border: 'max(1px, 0.069cqw) solid #8a94b3', borderRadius: '0.833cqw' }} />
                    </div>
                    <div className="col" style={{ gap: '0.417cqw' }}>
                      <div className="w-500" style={{ fontSize: '1.111cqw' }}>
                        Password
                      </div>
                      <div className="border-box" style={{ height: '3.194cqw', border: 'max(1px, 0.069cqw) solid #8a94b3', borderRadius: '0.833cqw' }} />
                    </div>
                    <div className="row middle centered w-600" style={{ minHeight: '3.194cqw', borderRadius: '0.833cqw', background: '#2346e8', color: '#ffffff', fontSize: '1.111cqw' }}>
                      Sign in
                    </div>
                    {v.lkAccept ? (
                      <div className="w-600" style={{ color: '#2346e8', textDecoration: 'underline', fontSize: '1.111cqw' }}>
                        Read the notice
                      </div>
                    ) : null}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
        <div className="row wrap middle gap-12" style={{ borderTop: '1px solid #ecd9d7', paddingTop: '24px' }}>
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
            Save settings
          </button>
          <span aria-live="polite" className="muted" style={{ flex: '1 1 320px' }}>
            {v.note}
          </span>
        </div>
      </div>
    </Shell>
  );
}
