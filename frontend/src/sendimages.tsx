import { useEffect, useState } from 'react';
import { Card, Tick, TWO, Will } from './checks';
import { call } from './core/api';
import { ALERT, AMBER, GREEN, LOOK, type Lib, size, why } from './core/library';

// 2.7d (Jerem, 24 December 2026, 10:01: "select and push them on the clusters through prism central"; 10:06: "ok add it"): several ISOs and disk images to
// several Prism Centrals and their clusters, in one go. Every step is shown before anything is written.
interface There {
  clusters: { id: string; name: string }[];
  images: { name: string }[];
}
const IMAGE = /\.(iso|qcow2|img|raw|vmdk)$/i;
const NKP = /^\d+\.\d+\.\d+$/;

export function SendImages({ lib, onDone }: { lib: Lib; onDone: () => void }) {
  const files = lib.files.filter((f) => f.state === 'kept' && IMAGE.test(f.name));
  const [pcs, setPcs] = useState<{ id: string; name: string }[] | null>(null),
    [there, setThere] = useState<Record<string, There | string>>({}),
    [pick, setPick] = useState<string[]>([]),
    [on, setOn] = useState<Record<string, string[]>>({}),
    [err, setErr] = useState(''),
    [where, setWhere] = useState(''),
    [busy, setBusy] = useState(false),
    [sent, setSent] = useState<{ tasks: string[]; skipped: { file: string; pc: string; why: string }[] } | null>(null);
  useEffect(() => {
    call('GET', '/api/library/prisms').then(
      (r) => setPcs(r.prisms),
      (e) => {
        setPcs([]);
        setWhere(why(e));
      },
    );
  }, []);
  const open = async (id: string) => {
    if (there[id]) return;
    try {
      const r = await call('GET', `/api/library/prisms/${id}`);
      setThere((t) => ({ ...t, [id]: r }));
    } catch (e) {
      setThere((t) => ({ ...t, [id]: why(e) }));
    }
  };
  const turn = (pc: string, cl: string, yes: boolean) => setOn({ ...on, [pc]: yes ? [...(on[pc] || []), cl] : (on[pc] || []).filter((x) => x !== cl) });
  const chosen = files.filter((f) => pick.includes(f.id)),
    targets = (pcs || []).filter((p) => (on[p.id] || []).length);
  const has = (pc: string, name: string) => {
    const t = there[pc];
    return typeof t === 'object' && t.images.some((i) => i.name.toLowerCase() === name.toLowerCase());
  };
  const steps = chosen.flatMap((f) =>
    targets.map((p) => {
      const t = there[p.id] as There;
      const names = t.clusters.filter((c) => on[p.id].includes(c.id)).map((c) => c.name);
      return has(p.id, f.name)
        ? { t: `${f.name} is on ${p.name} already`, more: 'Left as it is' }
        : {
            t: `${f.name} to ${p.name}, on ${names.join(', ')}`,
            more: `${size(f.size)}. ${p.name} copies it from IT Factory and compares its SHA-256${f.product === 'nkp' && f.kind === 'Disk image' && NKP.test(f.version) ? `. It gets the category NKPImage: ${f.version}` : ''}`,
          };
    }),
  );
  const run = async () => {
    setBusy(true);
    setErr('');
    try {
      const r = await call('POST', '/api/library/prism', { form: { files: pick, targets: targets.map((p) => ({ pc: p.id, clusters: on[p.id] })) } });
      setSent(r);
      setPick([]);
      onDone();
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
  };
  if (sent)
    return (
      <div className="col gap-14" style={{ maxWidth: 860 }}>
        <p className="m-0" role="status">
          <span style={GREEN}>Started</span> {sent.tasks.length} image{sent.tasks.length === 1 ? '' : 's'} on their way: see Running tasks. Each one is in Activity when it is there.
        </p>
        {sent.skipped.length ? (
          <ul className="col gap-6" style={{ margin: 0 }}>
            {sent.skipped.map((x) => (
              <li key={x.file + x.pc}>
                <span style={AMBER}>Left as it is</span> {x.file} on {x.pc}: {x.why.toLowerCase()}
              </li>
            ))}
          </ul>
        ) : null}
        <a href="#Library" className="btn" style={{ alignSelf: 'flex-start' }}>
          Back to the library
        </a>
      </div>
    );
  return (
    <div className="col gap-18" style={{ maxWidth: 1100 }}>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        Tick the files, then the clusters of each Prism Central. Each Prism Central copies the files from IT Factory itself: it must trust the CA of IT Factory and reach its address.
      </p>
      <div style={TWO}>
        <Card title="1. The files">
          {files.length ? (
            files.map((f) => (
              <Tick
                key={f.id}
                t={f.name}
                more={`${size(f.size)}, ${f.kind}${f.version ? `, ${f.version}` : ''}`}
                on={pick.includes(f.id)}
                set={(yes) => setPick(yes ? [...pick, f.id] : pick.filter((x) => x !== f.id))}
              />
            ))
          ) : (
            <span className="muted">No ISO and no disk image in the library yet.</span>
          )}
        </Card>
        <Card title="2. Where">
          {pcs === null ? <span className="muted">Reading…</span> : null}
          {where ? (
            <p className="m-0" style={LOOK}>
              {where}
            </p>
          ) : pcs?.length === 0 ? (
            <span className="muted">No Prism Central has an address for its readings.</span>
          ) : null}
          {(pcs || []).map((p) => {
            const t = there[p.id];
            return (
              <details key={p.id} onToggle={(e) => (e.target as HTMLDetailsElement).open && void open(p.id)}>
                <summary className="w-600" style={{ minHeight: 40, cursor: 'pointer' }}>
                  {p.name}
                  {(on[p.id] || []).length ? ` · ${on[p.id].length} cluster${on[p.id].length > 1 ? 's' : ''}` : ''}
                </summary>
                {t === undefined ? (
                  <span className="muted">Reading its clusters…</span>
                ) : typeof t === 'string' ? (
                  <p className="m-0" style={LOOK}>
                    {t}
                  </p>
                ) : (
                  <div className="col gap-8">
                    {t.clusters.map((c) => (
                      <Tick key={c.id} t={c.name} on={(on[p.id] || []).includes(c.id)} set={(yes) => turn(p.id, c.id, yes)} />
                    ))}
                  </div>
                )}
              </details>
            );
          })}
        </Card>
      </div>
      {steps.length ? <Will steps={steps} /> : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <div className="row wrap gap-10 middle">
        <button type="button" className="btn main" disabled={!chosen.length || !targets.length || busy} onClick={() => void run()}>
          {busy ? 'Starting…' : `Send ${chosen.length * targets.length || ''} image${chosen.length * targets.length === 1 ? '' : 's'}`}
        </button>
        <a href="#Library" className="btn">
          Cancel
        </a>
        <span className="muted fs-14">Nothing is written in a Prism Central before you press.</span>
      </div>
    </div>
  );
}
