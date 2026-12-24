import { useEffect, useState } from 'react';
import { call } from './core/api';
import { ALERT, GREEN, LOOK, type Lib, size, why } from './core/library';
import { F } from './pages/Library';

// 2.7e (Jerem, 23 December 2026, 20:38: "i can grab a file ... using scp and upload it"): a file copied to the folder inbox of the library, on the server,
// is taken into the library here: what it is, and the SHA-256 of its vendor. IT Factory moves it and compares.
interface Row {
  name: string;
  size: number;
  why: string;
  product?: string;
  version?: string;
  kind?: string;
  platform?: string;
  patch?: string;
}

export function Inbox({ lib, onDone }: { lib: Lib; onDone: () => void }) {
  const [rows, setRows] = useState<Row[] | null>(null),
    [pick, setPick] = useState<Row | null>(null),
    [f, setF] = useState({ product: '', version: '', kind: '', sha: '' }),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false),
    [sent, setSent] = useState('');
  const load = () =>
    call('GET', '/api/library/inbox').then(
      (r) => setRows(r.rows),
      (e) => setErr(why(e)),
    );
  useEffect(() => {
    void load();
  }, []);
  const choose = (r: Row) => {
    setPick(r);
    setSent('');
    setF({ product: r.product || '', version: r.version || '', kind: r.kind || '', sha: '' });
  };
  const p = lib.products.find((x) => x.key === f.product);
  const take = async () => {
    if (!pick) return;
    setBusy(true);
    setErr('');
    try {
      await call('POST', '/api/library/inbox', { form: { name: pick.name, ...f, sha: f.sha.replace(/\s/g, ''), platform: pick.platform || '', patch: pick.patch || '' } });
      setSent(pick.name);
      setPick(null);
      onDone();
      void load();
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
  };
  return (
    <div className="col gap-18" style={{ maxWidth: 900 }}>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        For a file too big for a browser, or one you already have on another machine: copy it with scp to the folder <b>inbox</b> of the library, on the server of IT Factory, then take it here. Step
        76 of DEPLOYMENT.md has the command.
      </p>
      {sent ? (
        <p className="m-0" role="status">
          <span style={GREEN}>Taken</span> {sent} is in the library once its SHA-256 is compared: see Running tasks.
        </p>
      ) : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <section className="card col gap-10" aria-label="The inbox">
        <div className="row between middle wrap gap-10">
          <h2 className="h2">In the inbox</h2>
          <button type="button" className="btn" onClick={() => void load()}>
            Look again
          </button>
        </div>
        {rows === null ? <span className="muted">Reading…</span> : null}
        {rows?.length === 0 ? <span className="muted">No file there now.</span> : null}
        {(rows || []).map((r) => (
          <label key={r.name} className="option" style={{ alignItems: 'flex-start', padding: '12px 16px' }}>
            <input type="radio" name="inbox" className="check" checked={pick?.name === r.name} disabled={!!r.why} onChange={() => choose(r)} />
            <span className="min-0" style={{ overflowWrap: 'anywhere' }}>
              <b>{r.name}</b>
              <span className="block muted fs-15">{r.why || size(r.size)}</span>
            </span>
          </label>
        ))}
      </section>
      {pick ? (
        <section className="card col gap-14" aria-label="What it is">
          <h2 className="h2">What {pick.name} is</h2>
          <div className="row wrap gap-14">
            <F label="Product">
              <select className="field" value={f.product} onChange={(e) => setF({ ...f, product: e.target.value, kind: '' })}>
                <option value="">Choose</option>
                {lib.products.map((x) => (
                  <option key={x.key} value={x.key}>
                    {x.label}
                  </option>
                ))}
              </select>
            </F>
            <F label="Version">
              <input className="field" value={f.version} onChange={(e) => setF({ ...f, version: e.target.value })} data-lpignore="true" />
            </F>
            <F label="Kind">
              <select className="field" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>
                {[...new Set([...(p?.kinds || []), f.kind].filter(Boolean))].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </F>
            <F label="SHA-256 from its vendor" note="From the page where the file was downloaded, not computed from the file itself." wide>
              <input className="field mono" value={f.sha} onChange={(e) => setF({ ...f, sha: e.target.value })} data-lpignore="true" />
            </F>
          </div>
          <p className="m-0" style={LOOK}>
            If the SHA-256 is not the one of the file, the file is removed and nothing is kept: copy it again.
          </p>
          <div>
            <button type="button" className="btn main" disabled={busy || !f.product || !f.version.trim() || !f.sha.trim()} onClick={() => void take()}>
              {busy ? 'Taking…' : 'Take it into the library'}
            </button>
          </div>
        </section>
      ) : null}
    </div>
  );
}
