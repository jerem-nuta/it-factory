import { useEffect, useState } from 'react';
import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call } from '../core/api';
import { form, pickFile, saveFrom } from '../core/browser';
import { split } from '../core/nets';
import { Base, KIND, USE, facts } from '../core/page';
import { S, short, toast } from '../core/state';
import type { CertAsk } from '../core/answers';
import type { CertificatesInspectDone } from '../core/answers';

export interface CertAdminState {
  sel: null | string;
  rejecting: boolean;
  reason: string;
  note: string;
  pub: boolean;
  pk: string;
  pv: string;
  file: null | File;
  signed: null | File;
  names: any;
  wd: string;
  n: number;
  busy: boolean;
  tAddr: string;
  tRes: null | CertificatesInspectDone;
  tErr: string;
  tBusy: boolean;
}

// ---------- certificates (admins)
export class CertAdmin extends Base<CertAdminState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: CertAdminState = {
    sel: null,
    rejecting: false,
    reason: '',
    note: '',
    pub: false,
    pk: 'Linux',
    pv: 'all',
    file: null,
    signed: null,
    names: {},
    wd: '',
    n: 0,
    busy: false,
    tAddr: '',
    tRes: null,
    tErr: '',
    tBusy: false,
  };
  // Coming from "Look at its certificates" (Versions from Prism): read that server at once.
  componentDidMount() {
    if (!S.trustAddr) return;
    const a = S.trustAddr;
    S.trustAddr = '';
    this.setState({ tAddr: a }, () => {
      this.trustLook();
      setTimeout(() => document.getElementById('trust')?.scrollIntoView({ block: 'start' }));
    });
  }
  // Trust the CA of a server: read what it sends. Nothing is trusted until an admin publishes a CA.
  async trustLook() {
    const a = this.state.tAddr.trim();
    if (a.length < 3 || this.state.tBusy) return;
    this.setState({ tBusy: true, tErr: '', tRes: null });
    try {
      const d = await call('POST', '/api/certificates/inspect', { address: a });
      this.setState({ tBusy: false, tRes: d });
    } catch (e) {
      this.setState({ tBusy: false, tErr: errorText(e) });
    }
  }
  trustVals() {
    const s = this.state,
      t = s.tRes,
      at = t ? t.host + ':' + t.port : '';
    return {
      tRes: t, // 2.6f
      tAgain: () => t && this.trustLook(),
      tAddr: s.tAddr,
      onTAddr: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ tAddr: e.target.value }),
      tKey: (e: React.KeyboardEvent<HTMLInputElement>) => {
        if (e.key === 'Enter') this.trustLook();
      },
      tLook: () => this.trustLook(),
      tNoLook: s.tBusy || s.tAddr.trim().length < 3,
      tLookLabel: s.tBusy ? 'Reading…' : 'Look at its certificates',
      tErr: s.tErr,
      tHas: !!t,
      tSummary: !t ? '' : t.trusted ? 'IT Factory trusts ' + at + '. Calls to it will work.' : 'IT Factory does not trust ' + at + ' yet. ' + t.why,
      tBg: t && t.trusted ? '#e3f4ec' : '#fde8e6',
      tFg: t && t.trusted ? '#07452f' : '#7a1712',
      // 2.5c: a vCenter signs with a CA of its own that it does not send: IT Factory read it on the vCenter, an admin trusts it here
      tFound: t && t.found ? { ...t.found, title: t.found.name + ', valid until ' + t.found.until } : null,
      tFoundAt: at,
      tTrust: async () => {
        const d = await act('POST', '/api/certificates/trust', { pem: t!.found!.pem, source: t!.found!.at });
        if (d) {
          toast(at + ' is trusted: its certificate authority is published');
          this.trustLook();
        }
      },
      tMissing:
        t && t.missing && !t.found
          ? 'The server does not send the certificate authority that signed the last certificate below (' +
            t.missing +
            '). Publish it from your PKI with "Publish a certificate", for "Certificate authority", then look again.'
          : '',
      tOwn:
        t && t.ownSigned
          ? 'The server uses a certificate it signed itself. Better: give it one signed by your PKI (on Prism: Settings, SSL Certificate, Replace certificate), then publish your PKI certificate authority here.'
          : '',
      tCerts: t
        ? t.certs.map((x: any, i: number) => ({
            ...x,
            pos: i === 0 ? 'Its own certificate' : 'Sent with it',
            what: x.ca ? (x.selfSigned ? 'Root certificate authority' : 'Certificate authority') : x.selfSigned ? 'Server, signed by itself' : 'Server',
            namesText: x.names.join(', '),
            canPub: x.ca && !x.published,
            isPub: x.published,
            pubAl: 'Publish ' + x.name + ' as certificate authority',
            publish: async () => {
              const d = await act('POST', '/api/certificates/trust', { pem: x.pem, source: at });
              if (d) {
                toast(d.names.join(', ') + ' published as certificate authority');
                this.trustLook();
              }
            },
          }))
        : [],
    };
  }
  look(r: CertAsk) {
    if (r && r.id && this.state.names[r.id] === undefined) {
      this.state.names[r.id] = null;
      call('GET', `/api/requests/${r.id}/names`).then(
        (d) => this.setState((z: any) => ({ names: { ...z.names, [r.id]: d } })),
        () => {},
      );
    }
  }
  renderVals() {
    const s = this.state,
      open = S.reqs.filter((r) => r.status === 'Waiting'),
      cur = open.find((r) => r.id === s.sel) || open[0] || { aliases: [], ips: [], name: '', type: 'server', who: '', kind: 'Linux', key: '', why: '' },
      dom = S.dirs.find((d) => d.type === 'Active Directory')?.name || '';
    if (cur.id) setTimeout(() => this.look(cur));
    const reset = { rejecting: false, reason: '', signed: null },
      inside = s.names[cur.id],
      dns = (cur.type === 'app' ? [] : [cur.name]).concat(cur.aliases),
      inDom = dns.every((n) => !n.includes('.') || n.endsWith('.' + dom)),
      ipsOf = S.servers.flatMap((v) => split(v.ip)),
      unknownIps = cur.ips.filter((x) => !ipsOf.includes(x)),
      known = S.servers.some((x) => x.f === cur.name),
      dup = S.certs.some((c) => c.name === cur.name && c.kind === cur.kind);
    const check = (t: string, ok: boolean, bad: string) => ({ t, s: ok ? 'Yes' : bad, k: ok ? '#0b6b4a' : '#8a4b00' }),
      base =
        cur.name
          .toLowerCase()
          .replace(/[^a-z0-9.]+/g, '-')
          .replace(/^[-.]+|[-.]+$/g, '') || 'certificate';
    return {
      ...this.trustVals(),
      heading: open.length === 0 ? 'No request is waiting' : open.length === 1 ? '1 request is waiting' : open.length + ' requests are waiting',
      note: s.note,
      hasReq: open.length > 0,
      cur: {
        ...cur,
        who: short(cur.who),
        kind:
          (cur.type === 'app' ? 'Application only, for ' : 'Server, for ') +
          (USE as any)[cur.kind].toLowerCase().replace('linux', 'Linux').replace('windows', 'Windows') +
          ', asked by ' +
          short(cur.who),
      },
      facts: facts(cur),
      reqs: open.map((r) => ({
        ...r,
        who: short(r.who),
        on: r.id === cur.id,
        bg: r.id === cur.id ? '#fde8e6' : 'transparent',
        pick: () => this.setState({ sel: r.id, note: '', ...reset, n: s.n + 1 }),
      })),
      checks: [
        dom && dns.length && check('Names end in ' + dom, inDom, 'No, check before signing'),
        cur.type === 'server' && check('Server is listed in Environments', known, 'No, check before signing'),
        cur.ips.length && check('IP addresses are listed in Environments', !unknownIps.length, 'Not listed: ' + unknownIps.join(', ')),
        inside && cur.key === 'From a CSR' && check('The pasted request holds only these names', !inside.extra.length, 'No, also: ' + inside.extra.join(', ')),
        check('No certificate has this name yet', !dup, 'No, it will be replaced'),
      ].filter(Boolean),
      signCmd: 'certreq -submit -attrib "CertificateTemplate:WebServer" ' + base + '.csr ' + base + '.cer',
      onSigned: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ signed: e.target.files![0] || null }),
      noSigned: !s.signed || s.busy,
      rejecting: s.rejecting,
      deciding: !s.rejecting,
      reason: s.reason,
      noReason: !s.reason.trim(),
      onReason: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ reason: e.target.value }),
      startReject: () => this.setState({ rejecting: true }),
      stopReject: () => this.setState({ rejecting: false, reason: '' }),
      dlCsr: () => saveFrom('POST', `/api/requests/${cur.id}/csr`),
      approve: async () => {
        this.setState({ busy: true });
        const d = await act('POST', `/api/requests/${cur.id}/issue`, form({ file: s.signed }));
        this.setState(
          (d
            ? {
                ...reset,
                busy: false,
                note:
                  'Issued. ' +
                  short(cur.who) +
                  ' can download ' +
                  cur.name +
                  ' now.' +
                  (d.missing.length ? ' Warning: the certificate does not hold ' + d.missing.join(', ') + '.' : '') +
                  (d.cas.length ? ' Also published: ' + d.cas.join(', ') + '.' : ''),
              }
            : { busy: false }) as any,
        );
      },
      reject: async () => {
        if (await act('POST', `/api/requests/${cur.id}/reject`, { reason: s.reason.trim() })) this.setState({ ...reset, note: 'Rejected. ' + short(cur.who) + ' can see the reason.' });
      },
      pub: s.pub,
      togglePub: () => this.setState({ pub: !s.pub, file: null }),
      pk: s.pk,
      onPk: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ pk: e.target.value }),
      pv: s.pv,
      onPv: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ pv: e.target.value }),
      onFile: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ file: e.target.files![0] || null }),
      publish: async () => {
        if (!s.file) return toast('Choose a certificate file first');
        const d = await act('POST', '/api/certs', form({ file: s.file, kind: s.pk === 'Certificate authority' ? 'CA' : s.pk, hidden: (s.pv === 'admin') as any }));
        if (d) {
          this.setState({ pub: false, file: null });
          toast(d.names.join(', ') + ' published');
        }
      },
      pubs: S.certs.map((c) => ({
        ...c,
        kindText: (KIND as any)[c.kind] + (c.hidden ? ', admins only' : ''),
        exp: c.exp + (c.soon ? ', ' + c.soon.toLowerCase() : ''),
        replace: async () => {
          const f = await pickFile('.pem,.crt,.cer,.p7b');
          if (f) act('PUT', `/api/certs/${c.id}/file`, form({ file: f }), c.name + ' replaced');
        },
        wl: s.wd === c.id ? 'Click again' : 'Withdraw',
        withdraw: async () => {
          if (s.wd !== c.id) return this.setState({ wd: c.id });
          await act('DELETE', `/api/certs/${c.id}`, undefined, c.name + ' withdrawn');
          this.setState({ wd: '' });
        },
      })),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<CertAdmin['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="CertAdmin" banner v={v as any}>
      <div className="body">
        <h1 className="h1">Certificates</h1>
        <section className="col gap-14">
          <h2 className="h2">{v.heading}</h2>
          <p aria-live="polite" className="m-0" style={{ color: '#07452f' }}>
            {v.note}
          </p>
          {v.hasReq ? (
            <div className="row wrap" style={{ border: '1px solid #ecd9d7', borderRadius: '20px', overflow: 'clip' }}>
              <div role="group" aria-label="Requests" className="min-0 border-box col gap-4" style={{ flex: '1 1 280px', padding: '16px', background: '#fdf7f6' }}>
                {v.reqs?.map((r, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={r?.pick}
                    aria-pressed={r?.on}
                    style={{
                      minHeight: '64px',
                      padding: '8px 14px',
                      border: '0',
                      borderRadius: '12px',
                      background: r?.bg,
                      color: '#2a1210',
                      textAlign: 'left',
                      lineHeight: '1.35',
                    }}
                  >
                    <strong className="w-600 break">{r?.name}</strong>
                    <br />
                    <span className="fs-14 muted">
                      {r?.who}
                      {', '}
                      {r?.sent}
                    </span>
                  </button>
                ))}
              </div>
              <div className="min-0 border-box col gap-20" style={{ flex: '3 1 440px', padding: '24px', borderLeft: '1px solid #ecd9d7' }}>
                <div>
                  <h3 className="m-0 break" style={{ fontSize: '22px', lineHeight: '1.25' }}>
                    {v.cur?.name}
                  </h3>
                  <p className="m-0 muted" style={{ marginTop: '4px' }}>
                    {v.cur?.kind}
                    {'. '}
                    {v.cur?.key}.
                  </p>
                </div>
                <div className="gap-16" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(200px, 100%), 1fr))' }}>
                  {v.facts?.map((f, i) => (
                    <div key={i} className="min-0">
                      <div className="w-500">{f?.t}</div>
                      <div className="mono fs-14 break pre-line">{f?.v}</div>
                    </div>
                  ))}
                </div>
                <div>
                  <div className="w-500">Reason</div>
                  <div>{v.cur?.why}</div>
                </div>
                <div>
                  <button type="button" onClick={v.dlCsr} className="btn" style={{ textDecoration: 'none' }}>
                    Download request (CSR)
                  </button>
                </div>
                <ul className="m-0 col gap-6" style={{ listStyle: 'none', padding: '14px 18px', borderRadius: '14px', background: '#f8f0ef' }}>
                  {v.checks?.map((c: any, i) => (
                    <li key={i} className="row between gap-16">
                      <span>{c?.t}</span>
                      <span style={{ fontWeight: '600', color: c?.k }}>{c?.s}</span>
                    </li>
                  ))}
                </ul>
                <div className="col gap-10" style={{ padding: '18px 20px', borderRadius: '16px', background: '#f8f0ef' }}>
                  <h4 className="m-0 w-600" style={{ fontSize: '17px' }}>
                    Sign it with your PKI
                  </h4>
                  <ol className="m-0 col gap-8" style={{ paddingLeft: '22px' }}>
                    <li>Download the request with the button above, and copy it to your Windows PKI server.</li>
                    <li>
                      On that server, run this command.
                      <div
                        className="mono break"
                        style={{
                          fontSize: '13px',
                          userSelect: 'all',
                          background: '#2a1210',
                          color: '#ffe2a3',
                          borderRadius: '12px',
                          padding: '12px 14px',
                          marginTop: '6px',
                        }}
                      >
                        {v.signCmd}
                      </div>
                    </li>
                    <li>Choose the signed certificate here, then issue it.</li>
                  </ol>
                  <div className="col gap-6">
                    <label htmlFor="sf" className="w-500">
                      Signed certificate
                    </label>
                    <input
                      id="sf"
                      type="file"
                      accept=".pem,.crt,.cer,.p7b"
                      onChange={v.onSigned}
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
                    <span className="fs-14 muted">PEM, CRT, CER or P7B.</span>
                  </div>
                </div>
                {v.rejecting ? (
                  <>
                    <div className="col gap-6">
                      <label htmlFor="rs" className="w-500">
                        Why is it rejected? The user will see this.
                      </label>
                      <input id="rs" type="text" value={v.reason} onChange={v.onReason} className="field" />
                    </div>
                    <div className="row wrap gap-8">
                      <button type="button" onClick={v.reject} disabled={v.noReason} className="btn danger" style={{ textDecoration: 'none' }}>
                        Reject request
                      </button>
                      <button type="button" onClick={v.stopReject} className="btn" style={{ textDecoration: 'none' }}>
                        Cancel
                      </button>
                    </div>
                  </>
                ) : null}
                {v.deciding ? (
                  <div className="row wrap gap-8">
                    <button type="button" onClick={v.approve} disabled={v.noSigned} className="btn dark" style={{ textDecoration: 'none' }}>
                      Issue certificate
                    </button>
                    <button type="button" onClick={v.startReject} className="btn danger" style={{ textDecoration: 'none' }}>
                      Reject
                    </button>
                  </div>
                ) : null}
              </div>
            </div>
          ) : null}
        </section>
        <section className="col gap-14">
          <div className="row wrap middle gap-12">
            <h2 className="h2" style={{ flex: '1 1 260px' }}>
              Published certificates
            </h2>
            <button type="button" onClick={v.togglePub} aria-expanded={v.pub} className="btn dark" style={{ textDecoration: 'none' }}>
              <Icon name="plus" />
              Publish a certificate
            </button>
          </div>
          {v.pub ? (
            <div className="col gap-16" style={{ padding: '20px', borderRadius: '16px', background: '#f8f0ef' }}>
              <div className="col gap-6">
                <label htmlFor="file" className="w-500">
                  Certificate file (PEM, CRT, CER or P7B)
                </label>
                <input
                  id="file"
                  type="file"
                  accept=".pem,.crt,.cer,.p7b"
                  onChange={v.onFile}
                  className="border-box same-font ink"
                  style={{ width: '100%', minHeight: '46px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', padding: '9px 14px' }}
                />
              </div>
              <div className="row wrap gap-12">
                <div className="col gap-6" style={{ flex: '1 1 180px' }}>
                  <label htmlFor="pk" className="w-500">
                    For
                  </label>
                  <select id="pk" value={v.pk} onChange={v.onPk} className="field">
                    <option>Linux</option>
                    <option>Windows</option>
                    <option>Other</option>
                    <option>Certificate authority</option>
                  </select>
                </div>
                <div className="col gap-6" style={{ flex: '1 1 180px' }}>
                  <label htmlFor="pv" className="w-500">
                    Who can see it
                  </label>
                  <select id="pv" value={v.pv} onChange={v.onPv} className="field">
                    <option value="all">Users and admins</option>
                    <option value="admin">Admins only</option>
                  </select>
                </div>
              </div>
              <p className="m-0 muted fs-15">The name and expiry date are read from the file.</p>
              <div className="row wrap gap-8">
                <button type="button" onClick={v.publish} className="btn dark" style={{ textDecoration: 'none' }}>
                  Publish
                </button>
                <button type="button" onClick={v.togglePub} className="btn" style={{ textDecoration: 'none' }}>
                  Cancel
                </button>
              </div>
            </div>
          ) : null}
          <div className="scroll-x">
            <table className="t left" style={{ width: '100%', minWidth: '720px' }}>
              <thead>
                <tr>
                  <th scope="col" className="th" style={{ width: '34%' }}>
                    Certificate
                  </th>
                  <th scope="col" className="th" style={{ width: '16%' }}>
                    For
                  </th>
                  <th scope="col" className="th" style={{ width: '22%' }}>
                    Expires
                  </th>
                  <th scope="col" className="th" style={{ width: '28%' }}>
                    <br />
                  </th>
                </tr>
              </thead>
              <tbody>
                {v.pubs?.map((p, i) => (
                  <tr key={i}>
                    <th scope="row" className="w-600 break" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                      {p?.name}
                    </th>
                    <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>{p?.kindText}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>{p?.exp}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                      <div className="row gap-8">
                        <button type="button" onClick={p?.replace} className="btn" style={{ textDecoration: 'none' }}>
                          Replace
                        </button>
                        <button type="button" onClick={p?.withdraw} className="btn danger" style={{ textDecoration: 'none' }}>
                          {p?.wl}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section id="trust" aria-labelledby="trust-t" className="col gap-14">
          <h2 id="trust-t" className="h2">
            Trust the CA of a server
          </h2>
          <p className="m-0 muted">
            When IT Factory calls a server (Prism, a directory, syslog) and says its certificate is not signed by a trusted CA, read what the server sends here. Compare the SHA-256 fingerprint with
            your PKI, then publish the certificate authority. IT Factory trusts only the certificate authorities published here.
          </p>
          <div className="row wrap bottom gap-8">
            <div className="min-0 col gap-6" style={{ flex: '1 1 320px' }}>
              <label htmlFor="ta" className="w-500">
                Server address
              </label>
              <input
                id="ta"
                type="text"
                data-lpignore="true"
                data-1p-ignore="true"
                data-bwignore="true"
                value={v.tAddr}
                onChange={v.onTAddr}
                onKeyDown={v.tKey}
                placeholder="pc-anna.emeagso2026.local:9440"
                autoComplete="off"
                className="field mono"
              />
            </div>
            <button type="button" onClick={v.tLook} disabled={v.tNoLook} className="btn dark" style={{ textDecoration: 'none' }}>
              {v.tLookLabel}
            </button>
          </div>
          {v.tErr ? (
            <p role="alert" className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fde8e6', color: '#7a1712' }}>
              {v.tErr}
            </p>
          ) : null}
          <Named key={v.tRes ? v.tRes.host + v.tRes.named : ''} again={v.tAgain} />
          {v.tHas ? (
            <>
              <p role="status" style={{ margin: '0', padding: '12px 16px', borderRadius: '12px', background: v.tBg, color: v.tFg, fontWeight: '500' }}>
                {v.tSummary}
              </p>
              {v.tRes ? <NameFor res={v.tRes} again={v.tAgain} /> : null}
              {v.tFound ? (
                <div role="group" aria-labelledby="tf-t" className="col gap-10" style={{ padding: '16px', borderRadius: '14px', border: '1px solid #a9dcc2', background: '#f1faf5' }}>
                  <h3 id="tf-t" className="m-0" style={{ fontSize: '18px' }}>
                    {v.tFound?.title}
                  </h3>
                  <p className="m-0">
                    {'It signed the certificate of '}
                    {v.tFoundAt}
                    {'. The server does not send it, so IT Factory read it at '}
                    <span className="mono fs-14 break">{v.tFound?.at}</span>, where a vCenter gives its own certificate authority.
                  </p>
                  <p className="m-0 fs-14 muted">SHA-256 fingerprint, to compare if you want to be sure:</p>
                  <p className="m-0 mono break" style={{ fontSize: '13px', userSelect: 'all' }}>
                    {v.tFound?.fp}
                  </p>
                  <div>
                    <button type="button" onClick={v.tTrust} className="btn dark" style={{ textDecoration: 'none' }}>
                      Trust it
                    </button>
                  </div>
                </div>
              ) : null}
              {v.tMissing ? (
                <p className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                  {v.tMissing}
                </p>
              ) : null}
              {v.tOwn ? (
                <p className="m-0" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                  {v.tOwn}
                </p>
              ) : null}
              <div className="scroll-x">
                <table aria-label="Certificates the server sends" className="t left" style={{ width: '100%', minWidth: '760px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th" style={{ width: '26%' }}>
                        Certificate
                      </th>
                      <th scope="col" className="th" style={{ width: '22%' }}>
                        Signed by
                      </th>
                      <th scope="col" className="th" style={{ width: '12%' }}>
                        Valid until
                      </th>
                      <th scope="col" className="th" style={{ width: '22%' }}>
                        SHA-256 fingerprint
                      </th>
                      <th scope="col" className="th" style={{ width: '18%' }}>
                        <br />
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.tCerts?.map((x: any, i: number) => (
                      <tr key={i}>
                        <th scope="row" className="v-top w-600 break" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                          {x?.name}
                          <div className="w-400 fs-14 muted">
                            {x?.pos}
                            {'. '}
                            {x?.what}.
                          </div>
                          {x?.namesText ? (
                            <div className="w-400 muted mono" style={{ fontSize: '13px' }}>
                              {x?.namesText}
                            </div>
                          ) : null}
                        </th>
                        <td className="v-top fs-14 break" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                          {x?.issuer}
                        </td>
                        <td className="v-top" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                          {x?.until}
                        </td>
                        <td className="v-top mono break" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7', fontSize: '12px', userSelect: 'all' }}>
                          {x?.fp}
                        </td>
                        <td className="v-top" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                          {x?.canPub ? (
                            <button type="button" onClick={x?.publish} aria-label={x?.pubAl} className="btn dark" style={{ textDecoration: 'none' }}>
                              Publish as CA
                            </button>
                          ) : null}
                          {x?.isPub ? (
                            <span className="w-600" style={{ color: '#0b6b4a' }}>
                              Published
                            </span>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="m-0 fs-14 muted">
                {'Fingerprint of a file from your PKI, to compare: '}
                <span className="mono" style={{ userSelect: 'all' }}>
                  openssl x509 -in ROOTCA.cer -noout -fingerprint -sha256
                </span>
                {' (add '}
                <span className="mono">-inform der</span>
                {' if the file is binary).'}
              </p>
            </>
          ) : null}
        </section>
      </div>
    </Shell>
  );
}

// 2.6f (Jerem, 22 December 2026, 06:51: "we may sometimes needs to use the ip and not fqdn"): a server called by its address, whose certificate
// names its server only: IT Factory checks it for that name, still calling the address.
function NameFor({ res, again }: { res: CertificatesInspectDone; again: () => void }) {
  const [name, setName] = useState(res.could[0] || ''),
    [busy, setBusy] = useState(false);
  if (res.named)
    return (
      <p className="m-0" style={{ padding: '12px 16px', borderRadius: 12, background: '#eef2ff', color: '#1d3aa8' }}>
        Calls to <b className="mono">{res.host}</b> check its certificate for <b className="mono">{res.named}</b>.
      </p>
    );
  if (!res.could.length) return null;
  return (
    <div role="group" aria-labelledby="nf-t" className="col gap-10" style={{ padding: 16, borderRadius: 14, border: '1px solid #b9c7f5', background: '#f4f6ff' }}>
      <h3 id="nf-t" className="m-0" style={{ fontSize: 18 }}>
        Call it by its address
      </h3>
      <p className="m-0">
        Its certificate is signed by a trusted certificate authority, for {res.could.join(', ')}, not for <span className="mono">{res.host}</span>. IT Factory can still call{' '}
        <span className="mono">{res.host}</span>, and check its certificate for one of its names.
      </p>
      <div className="row wrap bottom gap-8">
        <div className="col gap-6">
          <label htmlFor="nf-n" className="w-500">
            Check its certificate for
          </label>
          <select id="nf-n" value={name} onChange={(e) => setName(e.target.value)} className="field mono">
            {res.could.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </div>
        <button
          type="button"
          className="btn dark"
          disabled={busy || !name}
          onClick={async () => {
            setBusy(true);
            const d = await act('POST', '/api/certificates/names', { address: res.host + ':' + res.port, name });
            setBusy(false);
            if (d) {
              toast(res.host + ' is checked for ' + d.name);
              again();
            }
          }}
        >
          Use this name
        </button>
      </div>
      <p className="m-0 fs-14 muted">Better, when you can: a certificate that names its address too, from your PKI.</p>
    </div>
  );
}

function Named({ again }: { again: () => void }) {
  const [rows, setRows] = useState<{ address: string; name: string }[]>([]);
  const read = () =>
    call('GET', '/api/certificates/names')
      .then((d) => setRows(d.names))
      .catch(() => setRows([]));
  useEffect(() => {
    read();
  }, []);
  if (!rows.length) return null;
  return (
    <div className="col gap-6">
      <h3 className="m-0" style={{ fontSize: 16 }}>
        Called by their address, checked for a name
      </h3>
      {rows.map((r) => (
        <div key={r.address} className="row wrap middle gap-12" style={{ padding: '8px 12px', border: '1px solid var(--line)', borderRadius: 12 }}>
          <span className="mono">{r.address}</span>
          <span className="muted fs-14">its certificate checked for</span>
          <span className="mono">{r.name}</span>
          <button
            type="button"
            className="btn"
            style={{ marginLeft: 'auto' }}
            onClick={async () => {
              if (await act('DELETE', `/api/certificates/names/${encodeURIComponent(r.address)}`)) {
                toast(r.address + ' is checked for its address again');
                read();
                again();
              }
            }}
          >
            Check it for its address again
          </button>
        </div>
      ))}
    </div>
  );
}
