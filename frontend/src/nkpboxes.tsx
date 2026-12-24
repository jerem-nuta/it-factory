import { useCallback, useEffect, useState } from 'react';
import { Card, Checked, Tick, TWO, Where, Will } from './checks';
import { call } from './core/api';
import type { BoxForm, BoxLook, BoxRow, BoxView, KubeUsual } from './core/kube';
import { ALERT, AMBER, BLUE, GREEN, LOOK, RED, TABLE, TD, TH, day, size, why } from './core/library';
import { toast } from './core/state';
import { F } from './pages/Library';

// 2.7d (samples 1, 2 and 11 of demo-2.7d): the Linux VMs where the program nkp runs, in place of the server of IT Factory.
// Jerem, 24 December 2026, 08:41: "the setup of remote node for nkp cli instead of on the server"; 09:00: "multiple nkp cli box".

const CHIPS: Record<BoxRow['st'], [typeof GREEN, string]> = { new: [BLUE, 'Being set up'], ready: [GREEN, 'Free'], failed: [RED, 'Not set up'], lost: [RED, 'Does not answer'] };

export function Machines() {
  const [v, setV] = useState<BoxView | null>(null),
    [err, setErr] = useState(''),
    [open, setOpen] = useState(''),
    [adding, setAdding] = useState(false);
  const load = useCallback(async (quiet = false) => {
    try {
      setV(await call('GET', '/api/admin/nkp-machines', undefined, quiet));
      setErr('');
    } catch (e) {
      if (!quiet) setErr(why(e));
    }
  }, []);
  useEffect(() => void load(), [load]);
  const live = !!v?.rows.some((r) => r.st === 'new' || r.busy);
  useEffect(() => {
    if (!live) return;
    const t = setInterval(() => void load(true), 4000);
    return () => clearInterval(t);
  }, [live, load]);
  if (err)
    return (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    );
  if (!v) return <p className="muted">Reading…</p>;
  const one = v.rows.find((r) => r.id === open);
  return (
    <Card title="The machines for nkp">
      <span className="muted" style={{ maxWidth: '80ch' }}>
        The program nkp runs on a Linux VM of its own, never on the server of IT Factory, which holds your vault. Each machine does one job at a time: with several, several clusters are made side by
        side, and each site can have its own.
      </span>
      {v.server ? (
        <p className="m-0" style={LOOK}>
          No machine is ready yet: nkp still runs on the server of IT Factory, as before 2.7d. From the first machine that is ready, the trials, the first cluster and the loads go there.
        </p>
      ) : null}
      {v.rows.length ? (
        <div style={{ overflowX: 'auto' }}>
          <table style={TABLE}>
            <thead>
              <tr>
                {['Machine', 'It works for', 'Now', 'Room', 'NKP', ''].map((h) => (
                  <th key={h} style={TH} scope="col">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {v.rows.map((r) => (
                <tr key={r.id} style={{ borderTop: '1px solid var(--line)' }}>
                  <td style={TD}>
                    <b>{r.name}</b>
                    <br />
                    <span className="muted fs-14">{r.host}</span>
                  </td>
                  <td style={TD}>{r.pcs.length ? r.pcs.map((p) => p.name).join(', ') : 'Every Prism Central'}</td>
                  <td style={TD}>
                    {r.busy ? <span style={BLUE}>Busy</span> : <span style={CHIPS[r.st][0]}>{CHIPS[r.st][1]}</span>}
                    {r.busy || r.why ? (
                      <>
                        <br />
                        <span className="muted fs-14 break">{r.busy ? r.job : r.why}</span>
                      </>
                    ) : null}
                  </td>
                  <td style={TD}>{r.disk ? `${size(r.free)} free` : ''}</td>
                  <td style={TD}>{r.versions.join(', ') || <span className="muted">None yet</span>}</td>
                  <td style={TD}>
                    <button type="button" className="btn" aria-expanded={open === r.id} onClick={() => setOpen(open === r.id ? '' : r.id)}>
                      {open === r.id ? 'Close' : 'Open'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {one ? <One key={one.id} r={one} v={v} load={load} /> : null}
      {adding ? (
        <Add
          v={v}
          done={async (id) => {
            setAdding(false);
            setOpen(id);
            await load();
          }}
          cancel={() => setAdding(false)}
        />
      ) : (
        <div className="row wrap gap-10">
          <button type="button" className="btn main" onClick={() => setAdding(true)}>
            Add a machine
          </button>
        </div>
      )}
    </Card>
  );
}

function One({ r, v, load }: { r: BoxRow; v: BoxView; load: () => Promise<void> }) {
  const [busy, setBusy] = useState(''),
    [ver, setVer] = useState('');
  const act = async (what: string, said: string, version = '') => {
    setBusy(what);
    try {
      await call('POST', `/api/admin/nkp-machines/${r.id}/${what}`, { form: { version } });
      toast(said);
    } catch (e) {
      toast(why(e));
    }
    setBusy('');
    await load();
  };
  const more = v.versions.filter((x) => !r.versions.includes(x));
  return (
    <div className="col gap-16" style={{ borderTop: '1px solid var(--line)', paddingTop: 16 }}>
      <b className="fs-17">{r.name}</b>
      {r.st === 'new' || r.st === 'failed' ? (
        <Card title={r.st === 'new' ? 'Being set up' : 'It stopped'}>
          <Where steps={r.steps.map((s) => ({ t: s.t, more: s.say, st: s.st }))} />
        </Card>
      ) : (
        <div style={TWO}>
          <Checked lines={r.lines} title={`What it has${r.seen ? `, looked at ${day(r.seen)}` : ''}`} />
          <Card title="Programs on it">
            {r.versions.length ? (
              <ul className="col gap-8" style={{ listStyle: 'none', margin: 0, padding: 0 }}>
                {r.versions.map((x) => (
                  <li key={x} className="row middle between gap-10">
                    <span>
                      <b>nkp {x}</b> <span style={GREEN}>The same as the library</span>
                    </span>
                    <button type="button" className="btn" disabled={!!busy || r.busy} onClick={() => void act('drop', `NKP ${x} is removed from ${r.name}`, x)}>
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <span className="muted">None yet. A version is copied when it is first used.</span>
            )}
            {more.length ? (
              <div className="row wrap gap-10 bottom">
                <F label="Add a version of the library">
                  <select className="field" value={ver || more[0]} onChange={(e) => setVer(e.target.value)}>
                    {more.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </F>
                <button type="button" className="btn" disabled={!!busy || r.busy} onClick={() => void act('version', `NKP ${ver || more[0]} is on ${r.name}`, ver || more[0])}>
                  {busy === 'version' ? 'Copying…' : 'Copy it'}
                </button>
              </div>
            ) : null}
            <span className="muted fs-14">
              {r.system}
              {r.tool ? `, ${r.tool}` : ''}. No password stays on it: each job brings its own and takes it away.
            </span>
          </Card>
        </div>
      )}
      {r.ran.length ? (
        <div style={{ overflowX: 'auto' }}>
          <table style={TABLE}>
            <caption className="w-600" style={{ textAlign: 'left', padding: '0 12px 6px' }}>
              What ran there
            </caption>
            <thead>
              <tr>
                {['When', 'What', 'How it ended'].map((h) => (
                  <th key={h} style={TH} scope="col">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.ran.map((x) => (
                <tr key={x.at + x.t} style={{ borderTop: '1px solid var(--line)' }}>
                  <td style={TD}>{day(x.at)}</td>
                  <td style={TD}>{x.t}</td>
                  <td style={TD}>
                    <span style={x.ok ? GREEN : RED}>{x.ok ? 'Good' : 'Stopped'}</span> <span className="muted fs-14 break">{x.say}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      <div className="row wrap gap-10">
        {r.busy ? (
          <button
            type="button"
            className="btn"
            disabled={!!busy}
            onClick={() =>
              window.confirm(`Stop the job of ${r.name}? ${r.job}. Its change will say that it stopped. What it made in Prism Central stays.`) && void act('stop', `The job of ${r.name} is stopped`)
            }
          >
            {busy === 'stop' ? 'Stopping…' : 'Stop its job'}
          </button>
        ) : null}
        {r.st === 'ready' || r.st === 'lost' ? (
          <>
            <button type="button" className="btn" disabled={!!busy} onClick={() => void act('look', `${r.name} was looked at`)}>
              {busy === 'look' ? 'Looking…' : 'Look again'}
            </button>
            <button
              type="button"
              className="btn"
              disabled={!!busy || r.busy}
              onClick={() => window.confirm(`Clean ${r.name}? What a stopped install left there is removed. Nothing is touched in Prism Central.`) && void act('clean', `${r.name} is clean`)}
            >
              Clean it
            </button>
          </>
        ) : null}
        <button
          type="button"
          className="btn"
          disabled={!!busy || r.busy || r.st === 'new'}
          onClick={() =>
            window.confirm(`Take ${r.name} away? IT Factory removes its own files and its sudo rule there. The clusters it made are not touched.`) && void act('leave', `${r.name} is taken away`)
          }
        >
          Take it away
        </button>
      </div>
    </div>
  );
}

const STEPS = (user: string, version: string) => [
  { t: `A user of its own, ${user}, and a new SSH key`, more: 'The key is made by IT Factory and kept sealed in its database. It opens from the address of IT Factory only' },
  { t: 'One program and one folder, /var/lib/it-factory-nkp', more: 'This user may run this program with sudo, and nothing else' },
  { t: 'Docker or Podman', more: 'Kept when one is there. Else Podman, from the repositories of this machine: nothing is downloaded from elsewhere' },
  {
    t: version ? `nkp and kubectl ${version}` : 'No version now',
    more: version ? 'Copied from your Software library, their SHA-256 compared on both sides' : 'A version is copied when it is first used',
  },
  { t: 'A trial', more: 'nkp answers there, with the key of IT Factory' },
];

function Add({ v, done, cancel }: { v: BoxView; done: (id: string) => Promise<void>; cancel: () => void }) {
  const [f, setF] = useState<BoxForm>({ port: 22, user: '', pcs: [], version: v.versions[0] || '' }),
    [key, setKey] = useState<{ type: string; fp: string } | null>(null),
    [same, setSame] = useState(false),
    [seen, setSeen] = useState<BoxLook | null>(null),
    [busy, setBusy] = useState(''),
    [err, setErr] = useState('');
  const put = (y: BoxForm) => {
    setF({ ...f, ...y });
    if ('host' in y || 'port' in y) {
      setKey(null);
      setSame(false);
    }
    setSeen(null);
  };
  const form: BoxForm = { ...f, fp: same && key ? key.fp : '' };
  const run = async (what: 'key' | 'look' | 'setup') => {
    setBusy(what);
    setErr('');
    try {
      if (what === 'key') setKey(await call('POST', '/api/admin/nkp-machines/key', { form }));
      else if (what === 'look') setSeen(await call('POST', '/api/admin/nkp-machines/look', { form }));
      else await done((await call('POST', '/api/admin/nkp-machines', { form })).id);
    } catch (e) {
      setErr(why(e));
    }
    setBusy('');
  };
  const text = (label: string, k: 'name' | 'host' | 'user' | 'from', ph: string, note = '') => (
    <F label={label} note={note}>
      <input className="field" placeholder={ph} value={String(f[k] ?? '')} onChange={(e) => put({ [k]: e.target.value })} autoComplete="off" data-lpignore="true" />
    </F>
  );
  return (
    <div className="col gap-16" style={{ borderTop: '1px solid var(--line)', paddingTop: 16 }}>
      <b className="fs-17">Add a machine</b>
      <span className="muted" style={{ maxWidth: '80ch' }}>
        A Linux VM that you made: Rocky Linux 9 or 10, RHEL 9 or Ubuntu, with 4 vCPU, 16 GB of memory and 128 GB of disk, reached over SSH. It must reach Prism Central, IT Factory and its registry.
      </span>
      <div style={TWO}>
        <Card title="The machine">
          <div className="row wrap gap-14">
            {text('Name', 'name', 'nkp-tools-01', 'Small letters, digits and dashes')}
            {text('Address', 'host', '192.0.2.60', 'Its name or its address')}
          </div>
          <div className="row wrap gap-14">
            {text('User', 'user', 'sysadmin', 'It may use sudo')}
            <F label="Password" note="Used once, never kept. Or its private key, below">
              <input className="field" type="password" value={f.password || ''} onChange={(e) => put({ password: e.target.value })} autoComplete="new-password" data-lpignore="true" />
            </F>
          </div>
          <F label="Or the private key of this user" note="For a VM made with cloud-init, which takes no password. Used once, never kept" wide>
            <textarea
              className="field mono"
              rows={3}
              placeholder="-----BEGIN OPENSSH PRIVATE KEY-----"
              value={f.key || ''}
              onChange={(e) => put({ key: e.target.value })}
              autoComplete="off"
              spellCheck={false}
              data-lpignore="true"
            />
          </F>
          <fieldset className="col gap-8" style={{ border: 0, margin: 0, padding: 0 }}>
            <legend className="w-500" style={{ padding: 0, marginBottom: 6 }}>
              It works for
            </legend>
            {v.pcs.length ? (
              v.pcs.map((p) => <Tick key={p.id} t={p.name} on={!!f.pcs?.includes(p.id)} set={(on) => put({ pcs: on ? [...(f.pcs || []), p.id] : (f.pcs || []).filter((x) => x !== p.id) })} />)
            ) : (
              <span className="muted">No Prism Central in Components yet.</span>
            )}
            <small className="muted">None ticked: every Prism Central.</small>
          </fieldset>
          <div className="row wrap gap-14">
            <F label="NKP version to copy now" note={v.versions.length ? 'From the Software library' : 'None in the Software library yet: it is copied later'}>
              <select className="field" value={f.version || ''} onChange={(e) => put({ version: e.target.value })}>
                <option value="">None now</option>
                {v.versions.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </F>
            {text('Other servers of IT Factory', 'from', '192.0.2.11, 192.0.2.12', 'Only with several servers: their addresses, which may sign in there too')}
          </div>
        </Card>
        <div className="col gap-18">
          <Card title="Is it the right machine?">
            {key ? (
              <>
                <span>
                  Its fingerprint is <code className="mono break">{key.fp}</code> ({key.type}). Compare it with the console of the VM:{' '}
                  <code className="mono">ssh-keygen -lf /etc/ssh/ssh_host_{key.type}_key.pub</code>
                </span>
                <Tick t="The fingerprint is the same" on={same} set={setSame} />
              </>
            ) : (
              <span className="muted">Nothing is sent to the machine before you compared its SSH key.</span>
            )}
            <div className="row wrap gap-10">
              <button type="button" className="btn" disabled={!f.host || !!busy} onClick={() => void run('key')}>
                {busy === 'key' ? 'Reading…' : key ? 'Read its key again' : 'Read its SSH key'}
              </button>
              <button type="button" className="btn" disabled={!same || !f.user || (!f.password && !f.key) || !!busy} onClick={() => void run('look')}>
                {busy === 'look' ? 'Looking…' : 'Look at it'}
              </button>
            </div>
          </Card>
          {seen ? <Checked lines={seen.lines} title={`What it has, looked at now: ${seen.system}`} /> : null}
        </div>
      </div>
      <Will steps={STEPS(v.user, f.version || '')} title="What will be done there" />
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {seen && !seen.ok ? (
        <p className="m-0" style={LOOK}>
          Correct what is in red first, then look at it again.
        </p>
      ) : null}
      <div className="row wrap gap-10 middle">
        <button type="button" className="btn main" disabled={!seen?.ok || !f.name || !!busy} onClick={() => void run('setup')}>
          {busy === 'setup' ? 'Starting…' : 'Set it up'}
        </button>
        <button type="button" className="btn" onClick={cancel}>
          Cancel
        </button>
        <span className="muted">About 5 minutes. Nothing is changed before you press.</span>
        {seen?.kit ? <span style={AMBER}>IT Factory was on this machine before: it is set up again</span> : null}
      </div>
    </div>
  );
}

// 2.7d (sample 13): what the form of a new cluster proposes, set once for each cluster of Nutanix.
export function Usual() {
  const [v, setV] = useState<KubeUsual | null>(null),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    call('GET', '/api/admin/kubernetes/usual').then(setV, (e) => setErr(why(e)));
  }, []);
  if (!v)
    return err ? (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    ) : null;
  const rows = (v.pcs || []).flatMap((p) => p.clusters.map((k) => ({ pc: p.name, ...k })));
  const set = (name: string, y: KubeUsual['clusters'][string]) => setV({ ...v, clusters: { ...v.clusters, [name]: { ...v.clusters[name], ...y } } });
  const save = async () => {
    setBusy(true);
    try {
      await call('PUT', '/api/admin/kubernetes/usual', { clusters: v.clusters, lb: v.lb, subnet: v.subnet, type: v.type });
      toast('Usual choices saved');
      setErr('');
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
  };
  const pick = (name: string, k: 'subnet' | 'ctr' | 'project', of: string[], label: string) => (
    <select className="field" aria-label={`${label} for ${name}`} value={v.clusters[name]?.[k] || ''} onChange={(e) => set(name, { [k]: e.target.value })}>
      <option value="">IT Factory chooses</option>
      {of.map((x) => (
        <option key={x}>{x}</option>
      ))}
    </select>
  );
  const ip = (name: string, k: 'from' | 'to', label: string, ph: string) => (
    <input className="field" aria-label={`${label} for ${name}`} placeholder={ph} value={v.clusters[name]?.[k] || ''} onChange={(e) => set(name, { [k]: e.target.value })} style={{ minWidth: 130 }} />
  );
  return (
    <Card title="Usual choices for new clusters">
      <span className="muted" style={{ maxWidth: '80ch' }}>
        What the form proposes, so a person has little to choose. The nodes take their addresses from a pool of Prism Central or a DHCP; the API and the load balancer take fixed addresses outside that
        pool.
      </span>
      {rows.length ? (
        <div style={{ overflowX: 'auto' }}>
          <table style={TABLE}>
            <thead>
              <tr>
                {['Cluster', 'Subnet of the nodes', 'Fixed addresses kept for NKP', 'Container', 'Project'].map((h) => (
                  <th key={h} style={TH} scope="col">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((k) => (
                <tr key={k.pc + k.name} style={{ borderTop: '1px solid var(--line)' }}>
                  <td style={TD}>
                    <b>{k.name}</b>
                    <br />
                    <span className="muted fs-14">{k.pc}</span>
                  </td>
                  <td style={TD}>{pick(k.name, 'subnet', k.subnets, 'Subnet')}</td>
                  <td style={TD}>
                    <span className="row gap-6 middle">
                      {ip(k.name, 'from', 'First fixed address', '192.0.2.140')} to {ip(k.name, 'to', 'Last fixed address', '192.0.2.164')}
                    </span>
                  </td>
                  <td style={TD}>{pick(k.name, 'ctr', k.boxes, 'Container')}</td>
                  <td style={TD}>{pick(k.name, 'project', k.projects, 'Project')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <span className="muted">No AHV cluster is read from a Prism Central yet.</span>
      )}
      <div className="row wrap gap-14 bottom">
        <F label="Addresses for the load balancer" note="How many the form proposes, 1 to 64">
          <input className="field" type="number" min={1} max={64} value={v.lb} onChange={(e) => setV({ ...v, lb: Number(e.target.value) })} />
        </F>
      </div>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <div className="row wrap gap-10 middle">
        <button type="button" className="btn main" disabled={busy} onClick={() => void save()}>
          Save the usual choices
        </button>
        <span className="muted fs-14">With no line for a cluster, the form proposes a subnet that has a pool, and free addresses outside it.</span>
      </div>
    </Card>
  );
}
