import { useState } from 'react';
import { call } from './core/api';
import { ALERT, GREEN, TABLE, TD, TH, why } from './core/library';

// 2.7b (Jerem, 23 December 2026, 20:38): "for oracle, i can grab a file which authorize the download". The script is read by the server, never run; the token is
// kept by nobody: neither here once it is sent, nor there.
interface Named {
  name: string;
  what: string;
  product: string;
  version: string;
  have: boolean;
}
interface Pick extends Named {
  on: boolean;
  sha: string;
}

export function FromOracle({ onDone }: { onDone: () => void }) {
  const [script, setScript] = useState(''),
    [rows, setRows] = useState<Pick[]>([]),
    [token, setToken] = useState(''),
    [err, setErr] = useState(''),
    [sent, setSent] = useState(0);
  const chosen = rows.filter((r) => r.on);
  const read = async (f: File | undefined) => {
    setErr('');
    setRows([]);
    setSent(0);
    if (!f) return;
    try {
      const text = await f.text(),
        r = await call('POST', '/api/library/oracle/look', { form: { script: text } });
      setScript(text);
      setRows(r.files.map((x: Named) => ({ ...x, on: !!x.what && !x.have, sha: '' })));
    } catch (e) {
      setErr(why(e));
    }
  };
  const put = (name: string, x: Partial<Pick>) => setRows((all) => all.map((r) => (r.name === name ? { ...r, ...x } : r)));
  const send = async () => {
    setErr('');
    try {
      const r = await call('POST', '/api/library/oracle', { form: { script, token, files: chosen.map(({ name, product, version, sha }) => ({ name, product, version, sha })) } });
      setSent(r.tasks.length);
      setRows([]);
      setScript('');
      onDone();
    } catch (e) {
      setErr(why(e));
    }
    setToken('');
  };
  return (
    <div className="col gap-18" style={{ maxWidth: 980 }}>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        Under your Oracle agreement. On Oracle Software Delivery Cloud, accept the agreement, then take <b>WGET Options</b>: its script, and an access token that ends after one hour.
      </p>
      <section className="card" aria-label="The script of Oracle">
        <h2 className="h2">1. The script</h2>
        <input type="file" aria-label="The script of Oracle, wget.sh" accept=".sh,.txt" onChange={(e) => void read(e.target.files?.[0])} />
        <p className="muted m-0 fs-14">IT Factory reads the names of the files in it. It never runs it, and does not keep it.</p>
      </section>
      {rows.length ? (
        <>
          <section className="card" aria-label="The files">
            <h2 className="h2">2. The files</h2>
            <div className="lib-kinds">
              <table aria-label="The files of the script" style={TABLE}>
                <thead>
                  <tr>
                    {['File', 'What it is', 'Kept in', 'Version', 'SHA-256, on Oracle’s page'].map((h) => (
                      <th key={h} scope="col" className="muted w-500" style={TH}>
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.name} style={{ borderTop: '1px solid var(--line)' }}>
                      <td style={TD}>
                        <label className="row middle gap-10">
                          <input type="checkbox" checked={r.on} disabled={r.have} onChange={(e) => put(r.name, { on: e.target.checked })} />
                          {r.name}
                        </label>
                      </td>
                      <td data-l="What it is" style={TD}>
                        {r.have ? <span style={GREEN}>In the library</span> : r.what || <span className="muted">See the list on Oracle’s page</span>}
                      </td>
                      <td data-l="Kept in" style={TD}>
                        <select className="field" aria-label={`Product of ${r.name}`} value={r.product} disabled={!r.on} onChange={(e) => put(r.name, { product: e.target.value })}>
                          <option value="oracle">Oracle Database</option>
                          <option value="oraclegrid">Oracle Grid Infrastructure</option>
                        </select>
                      </td>
                      <td data-l="Version" style={{ ...TD, width: 110 }}>
                        <input
                          className="field"
                          aria-label={`Version of ${r.name}`}
                          value={r.version}
                          disabled={!r.on}
                          onChange={(e) => put(r.name, { version: e.target.value })}
                          data-lpignore="true"
                        />
                      </td>
                      <td data-l="SHA-256" style={TD}>
                        <input
                          className="field mono"
                          aria-label={`SHA-256 of ${r.name}`}
                          placeholder="Optional, better with it"
                          value={r.sha}
                          disabled={!r.on}
                          onChange={(e) => put(r.name, { sha: e.target.value })}
                          data-lpignore="true"
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="card" aria-label="The token">
            <h2 className="h2">3. The access token</h2>
            <label className="col gap-6">
              <b className="fs-15">Token, from the same window of Oracle</b>
              <input className="field" type="password" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" data-lpignore="true" />
            </label>
            <p className="muted m-0 fs-14">In memory for these downloads only. The files come one after the other: each one must begin before the token ends.</p>
            <div>
              <button type="button" className="btn main" disabled={!token.trim() || !chosen.length || chosen.some((r) => !r.version.trim())} onClick={() => void send()}>
                Fetch {chosen.length} {chosen.length === 1 ? 'file' : 'files'}
              </button>
            </div>
          </section>
        </>
      ) : null}
      {sent ? (
        <p role="status" className="m-0">
          {sent} {sent === 1 ? 'file is' : 'files are'} on the way. You can close this page. <a href="#Library/oracle">Oracle Database</a>, <a href="#Library/oraclegrid">Oracle Grid Infrastructure</a>
        </p>
      ) : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
    </div>
  );
}
