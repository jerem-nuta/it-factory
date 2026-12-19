import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act } from '../core/api';
import { saveFrom } from '../core/browser';
import { isFqdn, isIp, isName, split } from '../core/nets';
import { Base, KIND, USE, facts } from '../core/page';
import { S, me, readOnly, roToast, uniq } from '../core/state';
import type { CertAsk } from '../core/answers';

export interface CertificatesState {
  q: string;
  kind: string;
  sel: string;
  form: boolean;
  use: string;
  type: string;
  fqdn: string;
  appName: string;
  aliases: any[];
  ips: any[];
  aliasErr: string;
  ipErr: string;
  key: string;
  csrText: string;
  why: string;
  note: string;
  req: null | string;
  add: any;
  aq: string;
  busy: boolean;
}

export const extra = (r: CertAsk) =>
  [
    (r.aliases || []).length ? r.aliases.length + (r.aliases.length === 1 ? ' alias' : ' aliases') : '',
    (r.ips || []).length ? r.ips.length + (r.ips.length === 1 ? ' IP address' : ' IP addresses') : '',
  ]
    .filter(Boolean)
    .join(', ');

export class Certificates extends Base<CertificatesState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: CertificatesState = {
    q: '',
    kind: 'All',
    sel: '',
    form: false,
    use: 'Linux',
    type: 'server',
    fqdn: '',
    appName: '',
    aliases: [],
    ips: [],
    aliasErr: '',
    ipErr: '',
    key: 'gen',
    csrText: '',
    why: '',
    note: '',
    req: null,
    add: null,
    aq: '',
    busy: false,
  };
  renderVals() {
    const s: any = this.state,
      q = s.q.trim().toLowerCase(),
      vis = S.certs;
    const found = vis.filter((c) => (s.kind === 'All' || c.kind === s.kind) && (!q || c.name.toLowerCase().includes(q))),
      cur = found.find((c) => c.id === s.sel) || found[0] || vis[0] || { name: '', kind: 'CA', exp: '' };
    const tone: any = { Waiting: ['#ffe2a3', '#4a2f00'], Issued: ['#d8f3e6', '#07452f'], Rejected: ['#fde0dd', '#8c0f16'] };
    const addIps = (t: string) => {
      const l = split(t),
        bad = l.filter((x) => !isIp(x));
      this.setState((st: any) => ({
        ips: uniq(st.ips.concat(l.filter(isIp).map((x) => x.toLowerCase()))),
        ipErr: bad.length ? 'Not an IP address: ' + bad.join(', ') : '',
      }));
    };
    const addAlias = (t: any) => {
      const l = split(t),
        bad = l.filter((x) => !isName(x)),
        ip = bad.find(isIp);
      this.setState((st: any) => ({
        aliases: uniq(st.aliases.concat(l.filter(isName).map((x) => x.toLowerCase()))),
        aliasErr: ip ? ip + ' is an IP address. Add it below.' : bad.length ? 'Not a valid name: ' + bad.join(', ') : '',
      }));
    };
    const fq = s.fqdn.trim().toLowerCase(),
      server = s.type === 'server';
    const choice = (key: string, list: [string, string][] | string[][]) =>
      list.map(([id, name]) => ({
        name,
        on: s[key] === id,
        bd: s[key] === id ? '#2346e8' : '#dce1ee',
        bg: s[key] === id ? '#e3e9ff' : '#ffffff',
        pick: () => this.setState({ [key]: id } as any),
      }));
    const req = s.req && S.reqs.find((r) => r.id === s.req),
      it = req || cur,
      isCaCert = !req && cur.kind === 'CA',
      base = (it.name || 'certificate').toLowerCase().replace(/[^a-z0-9.]+/g, '-'),
      fileOf = (n: string) =>
        (n || '')
          .toLowerCase()
          .replace(/[^a-z0-9.]+/g, '-')
          .replace(/^[-.]+|[-.]+$/g, '') || 'certificate',
      file = fileOf(it.name) + '.crt',
      cas = S.certs.filter((c) => c.kind === 'CA');
    const fl = (t: string, f: string, run: () => Promise<boolean>) => ({ t, file: f, label: 'Download ' + t, dl: run }),
      part = (t: string, f: string, k: string) => fl(t, f, () => saveFrom('GET', `/api/certs/${cur.id}/files/${k}`)),
      rid = req ? req.id : cur.reqId || undefined,
      asked = S.reqs.find((r) => r.id === rid),
      app = ((asked || it) as any).type === 'app',
      mine = !!asked && asked.who === me(),
      myKey = rid !== undefined && S.secrets.some((x) => x.keyOf === rid),
      roots = cas.filter((c) => c.root),
      rootFile = roots.length === 1 ? fileOf(roots[0].name) + '.crt' : 'root-ca.crt';
    const caFiles = {
      t: 'CA chain',
      files: [part('Root CA only', rootFile, 'root'), part('Root CA + Sub CA', rootFile.replace(/(-root-ca)?\.crt$/, '') + '-ca-chain.crt', 'chain')],
    };
    const saved = asked
      ? [fl('Certificate request', base + '.csr', () => saveFrom('POST', `/api/requests/${rid}/csr`))].concat(
          myKey ? fl('Private key', base + '.key', () => saveFrom('POST', `/api/requests/${rid}/key`)) : [],
        )
      : [];
    const groups = isCaCert
      ? cur.root
        ? [{ t: 'This certificate', files: [part('Root CA only', file, 'root')] }]
        : [{ t: 'This certificate', files: [part('Sub CA only', file, 'cert')] }, caFiles]
      : (req
          ? []
          : [
              {
                t: app ? 'Application certificate' : 'Server certificate',
                files: [part(app ? 'Application only' : 'Server only', base + '.crt', 'cert'), part((app ? 'Application' : 'Server') + ' + Sub CA + Root CA', base + '-full-chain.crt', 'full')],
              },
              caFiles,
            ]
        ).concat(saved.length ? { t: 'Saved with the request', files: saved } : []);
    const keyNote =
      isCaCert || myKey || rid === undefined
        ? ''
        : asked && asked.key === 'From a CSR'
          ? 'The private key stayed with the person who created the CSR.'
          : mine
            ? 'The private key is no longer in My secrets.'
            : 'The private key is only available to the person who requested this certificate.';
    return {
      q: s.q,
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ q: e.target.value }),
      note: s.note,
      kinds: ['All', 'CA', 'Linux', 'Windows', 'Other'].map((id) => ({
        name: id,
        on: s.kind === id,
        bg: s.kind === id ? '#ffffff' : 'transparent',
        fw: s.kind === id ? 600 : 500,
        pick: () => this.setState({ kind: id }),
      })),
      rows: found.map((c) => {
        const on = !s.form && !req && c.id === cur.id;
        return {
          ...c,
          kindText: (KIND as any)[c.kind],
          soon: c.soon || '',
          on,
          bg: on ? '#e3e9ff' : '#ffffff',
          pick: () => this.setState({ sel: c.id, req: null, form: false, note: '' }),
        };
      }),
      noRows: found.length === 0,
      hasReqs: S.reqs.some((r) => r.who === me()),
      noReqs: !S.reqs.some((r) => r.who === me()),
      reqs: S.reqs
        .filter((r) => r.who === me())
        .map((r) => ({
          ...r,
          reason: r.reason || '',
          extra: extra(r),
          pick: () => {
            const c = r.status === 'Issued' && S.certs.find((x) => x.reqId === r.id);
            this.setState((c ? { sel: c.id, req: null, kind: 'All', q: '', form: false, note: '' } : { req: r.id, form: false, note: '' }) as any);
            window.scrollTo(0, 0);
          },
          bg: tone[r.status][0],
          fg: tone[r.status][1],
        })),
      cur: {
        ...it,
        name: it.name || 'No certificate yet',
        file,
        store: cur.root ? 'Root' : 'CA',
        info: req
          ? 'Sent ' + req.sent + '. ' + (req.status === 'Waiting' ? 'An admin has not answered yet.' : req.status + '. ' + (req.reason || ''))
          : !cur.name
            ? 'Nothing is published yet.'
            : (isCaCert ? 'Certificate authority' : 'Certificate') + ', expires ' + cur.exp,
      },
      isCa: isCaCert && !!cur.name,
      csrNote: '',
      viewing: !s.form,
      form: s.form,
      groups: it.name ? groups : [],
      keyNote,
      covers: isCaCert ? [] : facts(it).slice(1),
      openForm: () =>
        readOnly()
          ? roToast()
          : this.setState({
              form: true,
              use: 'Linux',
              type: 'server',
              fqdn: '',
              appName: '',
              aliases: [],
              ips: [],
              aliasErr: '',
              ipErr: '',
              key: 'gen',
              csrText: '',
              why: '',
              note: '',
              add: null,
              aq: '',
            }),
      closeForm: () => this.setState({ form: false, add: null }),
      uses: choice('use', Object.entries(USE)),
      keys: choice('key', [
        ['gen', S.app + ' creates it and saves it in My secrets'],
        ['csr', 'I already have a certificate request (CSR)'],
      ]),
      csr: s.key === 'csr',
      csrText: s.csrText,
      onCsr: (e: React.ChangeEvent<HTMLTextAreaElement, HTMLTextAreaElement>) => this.setState({ csrText: e.target.value }),
      why: s.why,
      onWhy: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ why: e.target.value }),
      types: choice('type', [
        ['server', 'A server, with its FQDN'],
        ['app', 'An application only'],
      ]),
      isServer: server,
      isAppOnly: !server,
      fqdn: s.fqdn,
      onFqdn: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ fqdn: e.target.value }),
      fqdnErr: fq.length > 3 && !isFqdn(fq) ? 'Enter the full name, such as web01.myhomelab.local.' : '',
      fqdnOpts:
        fq.length < 2 || S.servers.some((x) => x.f.toLowerCase() === fq)
          ? []
          : S.servers
              .filter((x) => (x.f + ' ' + x.ip).toLowerCase().includes(fq))
              .slice(0, 4)
              .map((x) => ({
                ...x,
                pick: () => {
                  this.setState({ fqdn: x.f });
                  addIps(x.ip);
                },
              })),
      appName: s.appName,
      onApp: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ appName: e.target.value.slice(0, 64) }),
      aliasErr: s.aliasErr,
      ipErr: s.ipErr,
      aliasChips: s.aliases.map((name: any) => ({
        name,
        label: 'Remove alias ' + name,
        remove: () => this.setState({ aliases: s.aliases.filter((n: any) => n !== name) }),
      })),
      ipChips: s.ips.map((name: any) => ({ name, label: 'Remove IP address ' + name, remove: () => this.setState({ ips: s.ips.filter((n: any) => n !== name) }) })),
      cal: this.combo('cal', [], addAlias, addAlias, '', 'Add'),
      cip: this.combo(
        'cip',
        S.servers.flatMap((x) => split(x.ip).map((ip) => ({ id: ip, name: ip, sub: x.f }))).filter((x) => !s.ips.includes(x.id)),
        addIps,
        addIps,
        '',
        'Add',
      ),
      cantSend: s.busy || readOnly() || (server ? !isFqdn(fq) : !s.appName.trim()) || (s.key === 'csr' && !s.csrText.trim()),
      send: async () => {
        this.setState({ busy: true });
        const r = await act('POST', '/api/requests', {
          type: s.type,
          name: server ? fq : s.appName.trim(),
          aliases: s.aliases,
          ips: s.ips,
          kind: s.use,
          csr: s.key === 'csr' ? s.csrText : '',
          why: s.why,
        });
        this.setState((r ? { busy: false, form: false, add: null, req: r.id, note: 'Request sent to the admins.' } : { busy: false }) as any);
        if (r) window.scrollTo(0, 0);
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Certificates['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Certificates" v={v as any}>
      <div className="grow border-box row wrap" style={{ alignItems: 'stretch' }}>
        <section aria-label="Certificates" className="min-0 border-box col gap-20" style={{ flex: '999 1 520px', padding: '36px 28px' }}>
          <h1 className="h1">Certificates</h1>
          <div className="row wrap gap-8">
            <div style={{ flex: '1 1 260px', position: 'relative' }}>
              <label htmlFor="q" className="muted" style={{ position: 'absolute', left: '18px', top: '17px' }}>
                <Icon name="search" size={22} />
              </label>
              <input
                id="q"
                type="search"
                aria-label="Find a certificate"
                value={v.q}
                onChange={v.onQ}
                placeholder="Server or certificate name"
                className="border-box same-font ink"
                style={{
                  width: '100%',
                  height: '56px',
                  padding: '0 18px 0 52px',
                  fontSize: '18px',
                  background: '#eef1f8',
                  border: '1px solid transparent',
                  borderRadius: '16px',
                }}
              />
            </div>
            <button
              type="button"
              onClick={v.openForm}
              className="inline-row middle centered gap-8 w-600 border-box"
              style={{
                minHeight: '56px',
                padding: '0 20px',
                borderRadius: '16px',
                textDecoration: 'none',
                border: '0',
                background: '#2346e8',
                color: '#ffffff',
              }}
            >
              <Icon name="plus" />
              Request a certificate
            </button>
          </div>
          <div role="group" aria-label="Type" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
            {v.kinds?.map((e, i) => (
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
          <div className="scroll-x">
            <table className="t left" style={{ width: '100%', minWidth: '560px' }}>
              <thead>
                <tr>
                  <th scope="col" className="th" style={{ width: '50%' }}>
                    Certificate
                  </th>
                  <th scope="col" className="th" style={{ width: '20%' }}>
                    For
                  </th>
                  <th scope="col" className="th" style={{ width: '30%' }}>
                    Expires
                  </th>
                </tr>
              </thead>
              <tbody>
                {v.rows?.map((r, i) => (
                  <tr key={i}>
                    <th scope="row" style={{ padding: '4px 12px', fontWeight: '400', borderBottom: '1px solid #dce1ee', background: r?.bg }}>
                      <button
                        type="button"
                        onClick={r?.pick}
                        aria-pressed={r?.on}
                        className="row middle gap-12 ink left"
                        style={{ width: '100%', minHeight: '56px', padding: '0', border: '0', borderRadius: '12px', background: 'transparent' }}
                      >
                        <span className="fixed-size row middle centered accent" style={{ width: '42px', height: '42px', borderRadius: '12px', background: '#e3e9ff' }}>
                          <Icon name="certificate" />
                        </span>
                        <span className="w-600 break" style={{ lineHeight: '1.3' }}>
                          {r?.name}
                        </span>
                      </button>
                    </th>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '15px', background: r?.bg }}>{r?.kindText}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '15px', background: r?.bg }}>
                      {r?.exp}
                      {r?.soon ? (
                        <div>
                          <span className="w-600" style={{ background: '#ffd9a8', color: '#5a3300', fontSize: '13px', padding: '0 8px', borderRadius: '6px' }}>
                            {r?.soon}
                          </span>
                        </div>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {v.noRows ? <p className="m-0 muted">No certificate matches. Change the type or the words, or request one.</p> : null}
          <h2 className="h2" style={{ marginTop: '12px' }}>
            My requests
          </h2>
          <p aria-live="polite" className="m-0" style={{ color: '#07452f' }}>
            {v.note}
          </p>
          {v.hasReqs ? (
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '520px' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th" style={{ width: '50%' }}>
                      Certificate
                    </th>
                    <th scope="col" className="th" style={{ width: '25%' }}>
                      Sent
                    </th>
                    <th scope="col" className="th" style={{ width: '25%' }}>
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.reqs?.map((r, i) => (
                    <tr key={i}>
                      <th scope="row" className="w-600 break" style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                        <button
                          type="button"
                          onClick={r?.pick}
                          className="accent w-600 left break"
                          style={{ padding: '0', minHeight: '44px', border: '0', borderRadius: '8px', background: 'transparent' }}
                        >
                          {r?.name}
                          <span className="block fs-14 w-400 muted">{r?.extra}</span>
                        </button>
                      </th>
                      <td className="td">{r?.sent}</td>
                      <td className="td">
                        <span style={{ display: 'inline-block', padding: '1px 10px', borderRadius: '8px', fontWeight: '600', background: r?.bg, color: r?.fg }}>{r?.status}</span>
                        <div className="fs-14 muted">{r?.reason}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {v.noReqs ? <p className="m-0 muted">You have not requested a certificate yet.</p> : null}
        </section>
        <aside aria-label="Details" className="min-0 border-box col gap-24" style={{ flex: '1 1 400px', background: '#f7f9fe', borderLeft: '1px solid #dce1ee', padding: '36px 28px' }}>
          {v.viewing ? (
            <>
              <div>
                <h2 className="m-0 break" style={{ fontSize: '24px', lineHeight: '1.2', letterSpacing: '-0.02em' }}>
                  {v.cur?.name}
                </h2>
                <p className="m-0 muted" style={{ marginTop: '4px' }}>
                  {v.cur?.info}
                </p>
              </div>
              {v.covers?.map((f, i) => (
                <div key={i}>
                  <div className="w-500">{f?.t}</div>
                  <div className="mono fs-14 break pre-line">{f?.v}</div>
                </div>
              ))}
              {v.groups?.map((g, i) => (
                <div key={i} className="col gap-4">
                  <h3 className="w-600" style={{ margin: '0 0 4px', fontSize: '16px' }}>
                    {g?.t}
                  </h3>
                  {g?.files?.map((f, i) => (
                    <div key={i} className="row middle gap-12" style={{ padding: '8px 8px 8px 14px', borderRadius: '12px', background: '#ffffff', border: '1px solid #dce1ee' }}>
                      <div className="grow min-0">
                        <div className="w-500" style={{ lineHeight: '1.3' }}>
                          {f?.t}
                        </div>
                        <div className="mono muted break" style={{ fontSize: '12px' }}>
                          {f?.file}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={f?.dl}
                        aria-label={f?.label}
                        className="inline-row middle centered gap-8 w-600 border-box ink fixed-size"
                        style={{
                          minHeight: '46px',
                          borderRadius: '12px',
                          textDecoration: 'none',
                          border: '1px solid #dce1ee',
                          background: '#ffffff',
                          padding: '0 14px',
                        }}
                      >
                        Download
                      </button>
                    </div>
                  ))}
                </div>
              ))}
              {v.isCa ? (
                <>
                  <div className="col gap-10">
                    <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                      Trust it on Rocky Linux
                    </h3>
                    <div className="mono break" style={{ fontSize: '13px', background: '#11161c', color: '#b6c2cf', borderRadius: '12px', padding: '12px 14px' }}>
                      {'sudo cp '}
                      {v.cur?.file}
                      {' /etc/pki/ca-trust/source/anchors/'}
                      <br />
                      sudo update-ca-trust
                    </div>
                  </div>
                  <div className="col gap-10">
                    <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                      Trust it on Windows
                    </h3>
                    <div className="mono break" style={{ fontSize: '13px', background: '#11161c', color: '#b6c2cf', borderRadius: '12px', padding: '12px 14px' }}>
                      {'certutil -addstore '}
                      {v.cur?.store} {v.cur?.file}
                    </div>
                  </div>
                </>
              ) : null}
              {v.csrNote ? <p className="m-0 muted">{v.csrNote}</p> : null}
              {v.keyNote ? <p className="m-0 muted">{v.keyNote}</p> : null}
            </>
          ) : null}
          {v.form ? (
            <>
              <div>
                <h2 className="m-0" style={{ fontSize: '24px', lineHeight: '1.2', letterSpacing: '-0.02em' }}>
                  Request a certificate
                </h2>
                <p className="m-0 muted" style={{ marginTop: '4px' }}>
                  An admin checks every request before it is issued.
                </p>
              </div>
              <div className="col gap-6">
                <span className="w-500">Certificate for</span>
                <div role="group" aria-label="Certificate for" className="col gap-6">
                  {v.types?.map((k, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={k?.pick}
                      aria-pressed={k?.on}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        minHeight: '46px',
                        padding: '8px 14px',
                        border: `2px solid ${k?.bd ?? ''}`,
                        borderRadius: '12px',
                        background: k?.bg,
                        color: '#101a3a',
                        textAlign: 'left',
                      }}
                    >
                      {k?.name}
                    </button>
                  ))}
                </div>
              </div>
              {v.isServer ? (
                <div className="col gap-6">
                  <label htmlFor="cfq" className="w-500">
                    FQDN
                  </label>
                  <input id="cfq" type="text" autoComplete="off" value={v.fqdn} onChange={v.onFqdn} placeholder="web01.myhomelab.local" className="field fs-14 mono" />
                  {v.fqdnOpts?.map((o, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={o?.pick}
                      className="col ink left"
                      style={{ minHeight: '46px', padding: '4px 14px', border: '0', borderRadius: '10px', background: '#e3e9ff', lineHeight: '1.3' }}
                    >
                      <span className="w-600 break">{o?.f}</span>
                      <span className="fs-14 muted">{o?.ip}</span>
                    </button>
                  ))}
                  {v.fqdnErr ? (
                    <p role="alert" className="m-0 bad-user fs-15">
                      {v.fqdnErr}
                    </p>
                  ) : null}
                </div>
              ) : null}
              {v.isAppOnly ? (
                <>
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="capp" className="w-500">
                      Application name
                    </label>
                    <input id="capp" type="text" value={v.appName} onChange={v.onApp} className="field" />
                  </div>
                  <p className="m-0 muted fs-14">Not tied to a server. Add an alias if people open it in a browser.</p>
                </>
              ) : null}
              <div className="col gap-8">
                <span className="w-500">Aliases</span>
                <div className="row wrap gap-8">
                  {v.aliasChips?.map((x: any, i: any) => (
                    <button
                      key={i}
                      type="button"
                      onClick={x?.remove}
                      aria-label={x?.label}
                      className="inline-row middle gap-8 border-box ink fs-15"
                      style={{ padding: '0 12px', borderRadius: '10px', background: '#e3e9ff', minHeight: '44px', border: '0' }}
                    >
                      {x?.name}
                      <Icon name="close" size={16} />
                    </button>
                  ))}
                  <button type="button" aria-label="Add an alias" aria-expanded={v.cal?.open} onClick={v.cal?.toggle} className="icon-btn">
                    <Icon name="plus" />
                  </button>
                </div>
                {v.cal?.open ? (
                  <div className="panel">
                    <label htmlFor="cal-q" className="w-500 fs-15">
                      Type another name, such as www.myhomelab.local
                    </label>
                    <input id="cal-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                    <div role="group" aria-label="Suggestions" className="col gap-2">
                      {v.cal?.opts?.map((o, i) => (
                        <button key={i} type="button" onClick={o?.pick} className="suggestion">
                          <span className="accent row">
                            <Icon name="plus" size={18} />
                          </span>
                          <span className="min-0">
                            <span className="block w-600 break">{o?.name}</span>
                            <span className="block fs-14 muted">{o?.sub}</span>
                          </span>
                        </button>
                      ))}
                      {v.cal?.none ? (
                        <p className="m-0 muted fs-15">
                          {'Nothing matches. '}
                          {v.cal?.hint}
                        </p>
                      ) : null}
                      {v.cal?.canCreate ? (
                        <button
                          type="button"
                          onClick={v.cal?.create}
                          className="accent w-600 left break"
                          style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                        >
                          {v.cal?.createLabel}
                        </button>
                      ) : null}
                    </div>
                  </div>
                ) : null}
                {v.aliasErr ? (
                  <p role="alert" className="m-0 bad-user fs-15">
                    {v.aliasErr}
                  </p>
                ) : null}
                <span className="fs-14 muted">Other names people use for it. Optional.</span>
              </div>
              <div className="col gap-8">
                <span className="w-500">IP addresses</span>
                <div className="row wrap gap-8">
                  {v.ipChips?.map((x: any, i: any) => (
                    <button
                      key={i}
                      type="button"
                      onClick={x?.remove}
                      aria-label={x?.label}
                      className="inline-row middle gap-8 border-box ink fs-15"
                      style={{ padding: '0 12px', borderRadius: '10px', background: '#e3e9ff', minHeight: '44px', border: '0' }}
                    >
                      {x?.name}
                      <Icon name="close" size={16} />
                    </button>
                  ))}
                  <button type="button" aria-label="Add an IP address" aria-expanded={v.cip?.open} onClick={v.cip?.toggle} className="icon-btn">
                    <Icon name="plus" />
                  </button>
                </div>
                {v.cip?.open ? (
                  <div className="panel">
                    <label htmlFor="cip-q" className="w-500 fs-15">
                      Find a server, or type an IP address
                    </label>
                    <input id="cip-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                    <div role="group" aria-label="Suggestions" className="col gap-2">
                      {v.cip?.opts?.map((o, i) => (
                        <button key={i} type="button" onClick={o?.pick} className="suggestion">
                          <span className="accent row">
                            <Icon name="plus" size={18} />
                          </span>
                          <span className="min-0">
                            <span className="block w-600 break">{o?.name}</span>
                            <span className="block fs-14 muted">{o?.sub}</span>
                          </span>
                        </button>
                      ))}
                      {v.cip?.none ? (
                        <p className="m-0 muted fs-15">
                          {'Nothing matches. '}
                          {v.cip?.hint}
                        </p>
                      ) : null}
                      {v.cip?.canCreate ? (
                        <button
                          type="button"
                          onClick={v.cip?.create}
                          className="accent w-600 left break"
                          style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                        >
                          {v.cip?.createLabel}
                        </button>
                      ) : null}
                    </div>
                  </div>
                ) : null}
                {v.ipErr ? (
                  <p role="alert" className="m-0 bad-user fs-15">
                    {v.ipErr}
                  </p>
                ) : null}
                <span className="fs-14 muted">Add as many as you need. Optional.</span>
              </div>
              <div className="col gap-6">
                <span className="w-500">Where will it be installed?</span>
                <div role="group" aria-label="Where will it be installed?" className="col gap-6">
                  {v.uses?.map((k, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={k?.pick}
                      aria-pressed={k?.on}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        minHeight: '46px',
                        padding: '8px 14px',
                        border: `2px solid ${k?.bd ?? ''}`,
                        borderRadius: '12px',
                        background: k?.bg,
                        color: '#101a3a',
                        textAlign: 'left',
                      }}
                    >
                      {k?.name}
                    </button>
                  ))}
                </div>
              </div>
              <div className="col gap-6">
                <span className="w-500">Private key</span>
                <div role="group" aria-label="Private key" className="col gap-6">
                  {v.keys?.map((k, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={k?.pick}
                      aria-pressed={k?.on}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '12px',
                        minHeight: '46px',
                        padding: '8px 14px',
                        border: `2px solid ${k?.bd ?? ''}`,
                        borderRadius: '12px',
                        background: k?.bg,
                        color: '#101a3a',
                        textAlign: 'left',
                      }}
                    >
                      {k?.name}
                    </button>
                  ))}
                </div>
              </div>
              {v.csr ? (
                <div className="col gap-6">
                  <label htmlFor="csr" className="w-500">
                    Certificate request (CSR)
                  </label>
                  <textarea
                    id="csr"
                    rows={'5' as any}
                    value={v.csrText}
                    onChange={v.onCsr}
                    placeholder="-----BEGIN CERTIFICATE REQUEST-----"
                    className="border-box same-font fs-14 ink mono"
                    style={{
                      width: '100%',
                      background: '#ffffff',
                      border: '1px solid #8a94b3',
                      borderRadius: '12px',
                      minHeight: '120px',
                      padding: '12px 14px',
                    }}
                  />
                </div>
              ) : null}
              <div className="col gap-6">
                <label htmlFor="why" className="w-500">
                  Why you need it
                </label>
                <input id="why" type="text" value={v.why} onChange={v.onWhy} className="field" />
              </div>
              <div className="row wrap gap-8">
                <button type="button" onClick={v.send} disabled={v.cantSend} className="btn main" style={{ textDecoration: 'none' }}>
                  Send request
                </button>
                <button type="button" onClick={v.closeForm} className="btn" style={{ textDecoration: 'none' }}>
                  Cancel
                </button>
              </div>
            </>
          ) : null}
        </aside>
      </div>
    </Shell>
  );
}
