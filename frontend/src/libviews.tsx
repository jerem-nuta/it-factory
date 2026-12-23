import { useState } from 'react';
import { call } from './core/api';
import { AppIcon } from './core/appicon';
import { ALERT, TABLE, TD, TH, size, why, type Lib, type LibFile, type LibProduct } from './core/library';
import { cells } from './core/libviews';
import { Who } from './pages/Library';

// 2.7b (Jerem, 23 December 2026, 20:54): "distributions (isos, qcow,ova) with different system (family linux redhat, oracle linux, rocky linux, ubuntu, microsoft)".

function One({ f }: { f: LibFile }) {
  return (
    <span className="block" style={{ overflowWrap: 'anywhere' }}>
      {f.name}
      <small className="block muted">{size(f.size)}</small>
    </span>
  );
}

function Distro({ lib, p }: { lib: Lib; p: LibProduct }) {
  const { kinds, rows } = cells(lib.files.filter((f) => f.product === p.key && f.state === 'kept'));
  return (
    <section className="card" aria-label={p.label} style={{ gap: 12 }}>
      <div className="row wrap middle gap-12">
        <AppIcon of={p.key} name={p.label} size={36} />
        <a href={'#Library/' + p.key} className="ink" style={{ fontSize: 18, fontWeight: 650 }}>
          {p.label}
        </a>
        <span className="grow fs-14 nowrap">
          <Who p={p} />
        </span>
        {lib.manage && p.fetch.length ? (
          <a href={'#Library/fetch/' + p.key} className="btn">
            Fetch from its site
          </a>
        ) : null}
        {lib.manage && !p.fetch.length ? (
          <a href="#Library/upload" className="btn">
            Upload
          </a>
        ) : null}
      </div>
      {rows.length ? (
        <div className="lib-kinds">
          <table aria-label={`${p.label}, its versions`} style={{ ...TABLE, tableLayout: 'fixed' }}>
            <thead>
              <tr>
                <th scope="col" className="muted w-500" style={{ ...TH, width: 110 }}>
                  Version
                </th>
                {kinds.map((k) => (
                  <th key={k.key} scope="col" className="muted w-500" style={TH}>
                    {k.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.version} style={{ borderTop: '1px solid var(--line)' }}>
                  <th scope="row" style={{ ...TD, fontWeight: 650, textAlign: 'left' }}>
                    {r.version}
                  </th>
                  {kinds.map((k) => (
                    <td key={k.key} data-l={k.label} style={TD}>
                      {(r.by[k.key] || []).map((f) => (
                        <One key={f.id} f={f} />
                      ))}
                      {r.by[k.key]?.length ? null : <span className="muted">None</span>}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="muted m-0">No file here yet. {p.about}.</p>
      )}
    </section>
  );
}

export function Distros({ lib, groups }: { lib: Lib; groups: [string, string][] }) {
  return (
    <>
      {groups.map(([k, l]) => (
        <section key={k} aria-label={l} className="col gap-10">
          <h2 className="h2">{l}</h2>
          {lib.products
            .filter((p) => p.group === k)
            .map((p) => (
              <Distro key={p.key} lib={lib} p={p} />
            ))}
        </section>
      ))}
    </>
  );
}

export const Families = ({ lib }: { lib: Lib }) => (
  <datalist id="lib-families">
    {Object.entries(lib.groups)
      .filter(([k]) => !lib.distros.includes(k))
      .map(([k, l]) => (
        <option key={k} value={l} />
      ))}
  </datalist>
);

export function AddApp({ lib, onDone }: { lib: Lib; onDone: () => void }) {
  const [open, setOpen] = useState(false),
    [label, setLabel] = useState(''),
    [family, setFamily] = useState(lib.groups.third || ''),
    [err, setErr] = useState('');
  const send = async () => {
    setErr('');
    try {
      await call('POST', '/api/library/apps', { form: { label, family } });
      setLabel('');
      setOpen(false);
      onDone();
    } catch (e) {
      setErr(why(e));
    }
  };
  if (!open)
    return (
      <div>
        <button type="button" className="btn" onClick={() => setOpen(true)}>
          Add an application
        </button>
      </div>
    );
  return (
    <section className="card" aria-label="Add an application">
      <h2 className="h2">Add an application</h2>
      <div className="row wrap gap-14">
        <label className="col gap-6" style={{ flex: '1 1 220px' }}>
          <b className="fs-15">Name</b>
          <input className="field" value={label} placeholder="HYCU" onChange={(e) => setLabel(e.target.value)} data-lpignore="true" />
        </label>
        <label className="col gap-6" style={{ flex: '1 1 220px' }}>
          <b className="fs-15">Family</b>
          <input className="field" list="lib-families" value={family} onChange={(e) => setFamily(e.target.value)} data-lpignore="true" />
          <span className="muted fs-14">One of the list, or a new one, such as Backup</span>
        </label>
        <Families lib={lib} />
      </div>
      <p className="muted m-0 fs-14">Only who manages the library sees it at first. An admin gives it to groups in Administration, Software library.</p>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <div className="row wrap gap-10">
        <button type="button" className="btn main" disabled={!label.trim() || !family.trim()} onClick={() => void send()}>
          Add it
        </button>
        <button type="button" className="btn" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </div>
    </section>
  );
}

export function DropApp({ p, onDone }: { p: LibProduct; onDone: () => void }) {
  const [err, setErr] = useState('');
  const drop = async () => {
    if (!window.confirm(`Take ${p.label} off the library? It has no file.`)) return;
    try {
      await call('DELETE', `/api/library/apps/${p.key}`);
      location.hash = '#Library/apps';
      onDone();
    } catch (e) {
      setErr(why(e));
    }
  };
  return (
    <>
      <button type="button" className="btn" onClick={() => void drop()}>
        Remove this application
      </button>
      {err ? (
        <span role="alert" style={ALERT}>
          {err}
        </span>
      ) : null}
    </>
  );
}
