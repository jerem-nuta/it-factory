import { useCallback, useEffect, useState } from 'react';
import { Card, Tick, TWO } from './checks';
import { call } from './core/api';
import { copyText } from './core/browser';
import type { RegAdmin, RegOther, RegRight } from './core/images';
import { ALERT, AMBER, GREEN, LOOK, RED, TABLE, TD, TH, day, why } from './core/library';
import { S, toast } from './core/state';
import { Refused } from './core/words';
import { Room } from './pages/Images';
import { F } from './pages/Library';
import { Groups } from './pages/LibraryAdmin';

// 2.7b (sample 4 of demo-2.7b): the registry inside IT Factory, the Docker Hub account, another registry, who does what with the images.
export function RegistryAdmin() {
  const [v, setV] = useState<RegAdmin | null>(null),
    [err, setErr] = useState('');
  const load = useCallback(async () => {
    try {
      setV(await call('GET', '/api/admin/library/registry'));
      setErr('');
    } catch (e) {
      setErr(why(e));
    }
  }, []);
  useEffect(() => void load(), [load]);
  if (err)
    return (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    );
  if (!v) return <p className="muted">Reading…</p>;
  return (
    <>
      <Registry v={v} load={load} />
      <Hub v={v} load={load} />
      <Others v={v} load={load} />
      <Rights v={v} load={load} />
    </>
  );
}
type P = { v: RegAdmin; load: () => Promise<void> };
const Err = ({ t }: { t: string }) =>
  t ? (
    <p role="alert" style={ALERT}>
      {t}
    </p>
  ) : null;
const WRAP = { overflowX: 'auto' as const, border: '1px solid var(--line)', borderRadius: 16 };

function Registry({ v, load }: P) {
  const [err, setErr] = useState(''),
    [busy, setBusy] = useState('');
  const turn = async (to: 'on' | 'off') => {
    if (to === 'off' && !window.confirm(`Turn the registry off?${v.used.length ? ` ${v.used.join(', ')} take their images here: a node that is added there would wait.` : ''} Its images are kept.`))
      return;
    setErr('');
    setBusy(to === 'on' ? 'Turning it on…' : 'Turning it off…');
    try {
      const r = await call('POST', '/api/addons/registry', { turn: to }),
        id = String(r.id);
      for (let i = 0; i < 400; i++) {
        await new Promise((f) => setTimeout(f, 3000));
        const j = await call('GET', `/api/addons/jobs/${id}`, undefined, true);
        if (j.state === 'done') break;
        if (j.state === 'failed' || ('late' in j && j.late)) throw Error(j.state === 'failed' ? j.lines[j.lines.length - 1] || 'The script stopped.' : 'The updater of this server does not answer.');
      }
      if (to === 'on') await call('POST', '/api/admin/library/registry/test');
    } catch (e) {
      setErr(why(e));
    } finally {
      setBusy('');
      await load();
    }
  };
  const test = async () => {
    setErr('');
    setBusy('Testing…');
    try {
      const r = await call('POST', '/api/admin/library/registry/test');
      if (!r.ok) setErr(r.why);
    } catch (e) {
      setErr(why(e));
    } finally {
      setBusy('');
      await load();
    }
  };
  const renew = async (name: string, sure = false): Promise<void> => {
    try {
      await call('POST', '/api/admin/library/registry/password', { form: { name, sure } });
      toast(`${name} has a new password`);
    } catch (e) {
      if (e instanceof Refused && e.status === 409 && !sure) {
        if (window.confirm(e.message + ' Change it?')) await renew(name, true);
      } else setErr(why(e));
    }
  };
  const show = async () => {
    try {
      copyText((await call('POST', '/api/admin/library/registry/password', { form: { show: true } })).value, 'The password');
    } catch (e) {
      setErr(why(e));
    }
  };
  return (
    <Card title="Container registry">
      <div className="row wrap middle gap-10">
        <span style={v.on ? GREEN : AMBER}>{v.on ? 'On' : 'Off'}</span>
        {v.on && v.works.at ? <span style={v.works.ok ? GREEN : RED}>{v.works.ok ? `Works, tested ${day(v.works.at)}` : 'Does not work'}</span> : null}
        {v.on ? (
          <button type="button" className="btn" disabled={!!busy} onClick={() => void test()}>
            Test it
          </button>
        ) : null}
        {v.maint ? (
          <button type="button" className={v.on ? 'btn' : 'btn main'} disabled={!!busy} onClick={() => void turn(v.on ? 'off' : 'on')}>
            {v.on ? 'Turn it off' : 'Turn it on'}
          </button>
        ) : (
          <span className="muted fs-14">A maintenance admin turns it {v.on ? 'off' : 'on'}.</span>
        )}
        <span role="status" className="muted fs-14">
          {busy}
        </span>
      </div>
      <Err t={err || (v.on && v.works.at && !v.works.ok ? v.works.why || '' : '')} />
      {v.on ? null : (
        <p className="m-0" style={LOOK}>
          Give its images a disk of their own first, 200 GB advised: <code className="mono">REGISTRY_DIR</code> in <code className="mono">.env</code> (guide, step 65). To turn it on, the server
          downloads the program zot from GitHub (236 MB, its SHA-256 is checked), or takes it from <code className="mono">addons/registry/zot</code>.
        </p>
      )}
      <p className="m-0">
        Address: <b className="mono">{v.address}</b>, with the certificate of IT Factory. An update of IT Factory does not stop it: your clusters go on taking their images. With several servers of IT
        Factory, it is on the one where it was turned on.
      </p>
      {v.on ? <Room {...v.disk} /> : null}
      <div style={WRAP}>
        <table aria-label="Accounts of the registry" style={{ ...TABLE, minWidth: 640 }}>
          <thead>
            <tr>
              {['Account', 'May', 'For', ''].map((h) => (
                <th key={h || 'do'} scope="col" className="muted w-500" style={TH}>
                  {h || <span className="sr-only">Change</span>}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {v.accounts.map((a) => (
              <tr key={a.name} style={{ borderTop: '1px solid var(--line)' }}>
                <td style={TD}>
                  <b>{a.name}</b>
                </td>
                <td style={TD}>{a.may}</td>
                <td style={TD}>{a.for}</td>
                <td style={TD}>
                  {v.on ? (
                    <span className="row wrap gap-8">
                      <button type="button" className="btn" aria-label={`Change the password of ${a.name}`} onClick={() => void renew(a.name)}>
                        Change its password
                      </button>
                      {a.may === 'Read' && S.role === 'Admin' ? (
                        <button type="button" className="btn" aria-label={`Copy the password of ${a.name}`} onClick={() => void show()}>
                          Copy it
                        </button>
                      ) : null}
                    </span>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function Hub({ v, load }: P) {
  const [f, setF] = useState({ ...v.hub, token: '', folders: v.folders.join(', ') }),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  const put = (x: Partial<typeof f>) => setF({ ...f, ...x });
  const save = async (gone = false) => {
    setBusy(true);
    setErr('');
    try {
      const r = await call('PUT', '/api/admin/library/registry/hub', { form: gone ? { user: '' } : { ...f, folders: f.folders.split(/[\s,]+/).filter(Boolean) } });
      setErr(r.why);
      toast(gone ? 'Docker Hub account removed' : 'Docker Hub account saved');
      if (gone) setF({ user: '', token: '', registry: false, clusters: false, server: false, at: '', ok: false, folders: f.folders });
      else put({ token: '' });
      await load();
    } catch (e) {
      setErr(why(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card title="Docker Hub account">
      {v.hub.user ? (
        <div>
          <span style={v.hub.ok ? GREEN : AMBER}>{v.hub.ok ? `Accepted by Docker Hub ${day(v.hub.at)}` : `Not tried: Docker Hub did not answer ${day(v.hub.at)}`}</span>
        </div>
      ) : null}
      <div className="row wrap gap-14">
        <F label="User name">
          <input className="field" value={f.user} onChange={(e) => put({ user: e.target.value })} autoComplete="off" data-lpignore="true" />
        </F>
        <F label="Access token" note="Not your password: a token made in Docker Hub, that only reads. Sealed here, never shown again">
          <input
            className="field"
            type="password"
            value={f.token}
            placeholder={v.hub.user ? 'Kept. Type another one to change it' : ''}
            onChange={(e) => put({ token: e.target.value })}
            autoComplete="new-password"
            data-lpignore="true"
          />
        </F>
      </div>
      <b className="fs-15">Use it for</b>
      <Tick t="The registry" more="An image that is missing is copied from Docker Hub once, then kept. Leave it off for a dark site" on={f.registry} set={(registry) => put({ registry })} />
      {f.registry ? (
        <F label="Folders of Docker Hub" note="Only these are asked for, never the folder of a team: somebody else could have an image of the same name there">
          <input className="field" value={f.folders} onChange={(e) => put({ folders: e.target.value })} data-lpignore="true" />
        </F>
      ) : null}
      <Tick t="New clusters that take their images from the internet" more="Their nodes sign in with it" on={f.clusters} set={(clusters) => put({ clusters })} />
      <Tick
        t="This server"
        more={v.runs ? 'For the images of IT Factory itself, at each update' : 'The updater of this server must be of 2.7b: sudo bash scripts/install-updater.sh'}
        off={!v.runs}
        on={f.server}
        set={(server) => put({ server })}
      />
      <Err t={err} />
      <div className="row wrap gap-10">
        <button type="button" className="btn main" disabled={busy || !f.user.trim() || (!v.hub.user && !f.token)} onClick={() => void save()}>
          {busy ? 'Trying it…' : 'Test and save'}
        </button>
        {v.hub.user ? (
          <button type="button" className="btn" disabled={busy} onClick={() => void save(true)}>
            Remove it
          </button>
        ) : null}
      </div>
    </Card>
  );
}

const NONE: RegOther = { id: '', name: '', host: '', project: '', push: '', pull: '' };

function Others({ v, load }: P) {
  const [f, setF] = useState<RegOther | null>(null),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false),
    accs = [...S.accounts].sort((a, b) => a.name.localeCompare(b.name));
  const send = async (form: Record<string, unknown>, ok: string) => {
    setBusy(true);
    setErr('');
    try {
      await call('PUT', '/api/admin/library/registry/other', { form });
      toast(ok);
      setF(null);
      await load();
    } catch (e) {
      setErr(why(e));
    } finally {
      setBusy(false);
    }
  };
  const acc = (k: 'push' | 'pull', label: string) =>
    f ? (
      <F label={label}>
        <select className="field" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
          <option value="">Choose an account of the vault</option>
          {accs.map((a) => (
            <option key={a.id} value={a.id}>
              {a.use ? `${a.name}, ${a.use}` : a.name}
            </option>
          ))}
        </select>
      </F>
    ) : null;
  return (
    <Card title="Another registry">
      <p className="m-0 muted">Your Harbor, for example: an NKP version can be loaded there too, and a new cluster can take its images there.</p>
      {v.others.map((x) => (
        <div key={x.id} className="row wrap middle gap-10" style={{ borderTop: '1px solid var(--line)', paddingTop: 12 }}>
          <span className="grow min-0">
            <b>{x.name}</b>
            <span className="block muted fs-15 break">
              {x.host}
              {x.project ? `, project ${x.project}` : ''}. Writes: {x.pushName || 'account gone'}. Reads: {x.pullName || 'account gone'}
            </span>
          </span>
          <button type="button" className="btn" aria-label={`Change ${x.name}`} onClick={() => setF({ id: x.id, name: x.name, host: x.host, project: x.project, push: x.push, pull: x.pull })}>
            Change
          </button>
          <button
            type="button"
            className="btn"
            aria-label={`Remove ${x.name}`}
            onClick={() => window.confirm(`Remove ${x.name} from this list? Nothing changes in it.`) && void send({ id: x.id, name: x.name, gone: true }, x.name + ' is removed from the list')}
          >
            Remove
          </button>
        </div>
      ))}
      {f ? (
        <>
          <div className="row wrap gap-14">
            <F label="Name">
              <input className="field" placeholder="Harbor" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} data-lpignore="true" />
            </F>
            <F label="Address">
              <input className="field" placeholder="registry-01.lab.example" value={f.host} onChange={(e) => setF({ ...f, host: e.target.value })} data-lpignore="true" />
            </F>
            <F label="Project">
              <input className="field" placeholder="nkp" value={f.project} onChange={(e) => setF({ ...f, project: e.target.value })} data-lpignore="true" />
            </F>
          </div>
          <div className="row wrap gap-14">
            {acc('push', 'The account that writes')}
            {acc('pull', 'The account that only reads, for the nodes')}
          </div>
        </>
      ) : null}
      <Err t={err} />
      <div className="row wrap gap-10">
        {f ? (
          <>
            <button type="button" className="btn main" disabled={busy} onClick={() => void send({ ...f }, f.name + ' is saved')}>
              {busy ? 'Trying it…' : 'Test and save'}
            </button>
            <button type="button" className="btn" onClick={() => setF(null)}>
              Cancel
            </button>
          </>
        ) : (
          <button type="button" className="btn" onClick={() => setF(NONE)}>
            Add a registry
          </button>
        )}
      </div>
    </Card>
  );
}

function Rights({ v, load }: P) {
  const [rows, setRows] = useState<RegRight[]>(v.rbac),
    [err, setErr] = useState(''),
    put = (i: number, x: Partial<RegRight>) => setRows(rows.map((r, n) => (n === i ? { ...r, ...x } : r)));
  const save = async () => {
    setErr('');
    try {
      await call('PUT', '/api/admin/library/registry/rbac', { form: { rows } });
      toast('RBAC settings saved');
      await load();
    } catch (e) {
      setErr(why(e));
    }
  };
  return (
    <Card title="RBAC settings of the images">
      <p className="muted m-0 fs-14">Who manages the library does everything. A group of this list sees the images; it uploads in its own folder, such as shop/.</p>
      {rows.map((r, i) => (
        <div key={r.group} className="col gap-10" style={{ borderTop: '1px solid var(--line)', paddingTop: 12 }}>
          <div className="row wrap between middle gap-10">
            <b>{r.group}</b>
            <button type="button" className="btn" aria-label={`Remove ${r.group}`} onClick={() => setRows(rows.filter((_, n) => n !== i))}>
              Remove
            </button>
          </div>
          <div style={{ ...TWO, gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
            <F label="Uploads in the folder" note="Empty: it only sees. *: everywhere">
              <input className="field" placeholder="shop" value={r.folder} onChange={(e) => put(i, { folder: e.target.value.trim().toLowerCase() })} data-lpignore="true" />
            </F>
            <Tick t="Deletes there" on={!!r.del && !!r.folder} off={!r.folder} set={(del) => put(i, { del })} />
            <Tick t="Loads NKP" on={!!r.load} set={(l) => put(i, { load: l })} />
          </div>
        </div>
      ))}
      <div style={{ maxWidth: 520 }}>
        <Groups
          label="Images"
          on={[]}
          only
          put={(g) => g[0] && !rows.some((r) => r.group.toLowerCase() === g[0].toLowerCase()) && setRows([...rows, { group: g[0], folder: '', load: false, del: false }])}
        />
      </div>
      <Err t={err} />
      <div>
        <button type="button" className="btn main" disabled={JSON.stringify(rows) === JSON.stringify(v.rbac)} onClick={() => void save()}>
          Save
        </button>
      </div>
    </Card>
  );
}
