import { useCallback, useEffect, useState } from 'react';
import { Card, Checked, Pick, Says, Tick, TWO, Where, Will } from '../checks';
import { call } from '../core/api';
import { copyText } from '../core/browser';
import { type ImgCheck, type Images as All, pushLines, took } from '../core/images';
import { ALERT, BLUE, CODE, GREEN, LOOK, RED, SEG, SEGB, TABLE, TD, TH, day, size, why } from '../core/library';
import { S, toast } from '../core/state';
import { F } from './Library';

// 2.7b (Jerem, 23 December 2026, 12:24: "But I thought to add this fonction to our repository"). Samples 1 to 3 of demo-2.7b.
// #Library/images: the versions of NKP and the other images. #Library/images/load: a version comes in, and how far it is.
export type LibView = 'distros' | 'apps' | 'images' | 'sets';
export const LibTabs = ({ on, images, sets }: { on: LibView; images: boolean; sets: boolean }) => (
  <div role="group" aria-label="Software library" style={SEG}>
    {(
      [
        ['distros', '#Library', 'Distributions', true],
        ['apps', '#Library/apps', 'Applications', true],
        ['images', '#Library/images', 'Container images', images],
        ['sets', '#Library/sets', 'Build sets', sets],
      ] as const
    )
      .filter((x) => x[3])
      .map(([k, to, l]) => (
        <a key={k} href={to} aria-current={k === on ? 'true' : undefined} className="row middle ink" style={{ ...SEGB(k === on), textDecoration: 'none' }}>
          {l}
        </a>
      ))}
  </div>
);

export function Images({ at, sets }: { at: string; sets: boolean }) {
  const [v, setV] = useState<All | null>(null),
    [err, setErr] = useState('');
  const read = useCallback(async (quiet = false) => {
    try {
      setV(await call('GET', '/api/library/images', undefined, quiet));
      setErr('');
    } catch (e) {
      if (!quiet) setErr(why(e));
    }
  }, []);
  const busy = v?.load.st === 'running';
  useEffect(() => void read(), [read, at]);
  useEffect(() => {
    if (!busy) return;
    const t = window.setInterval(() => void read(true), 3000);
    return () => clearInterval(t);
  }, [busy, read]);
  return (
    <>
      {at === 'load' ? null : <LibTabs on="images" images sets={sets} />}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {!v ? (
        err ? null : (
          <p className="muted">Reading…</p>
        )
      ) : at === 'load' ? (
        busy ? (
          <Loading v={v} done={() => void read()} />
        ) : (
          <Load v={v} done={() => void read()} />
        )
      ) : (
        <List v={v} done={() => void read()} />
      )}
    </>
  );
}

const Box = ({ k, t, more, mono }: { k: string; t: string; more?: string; mono?: boolean }) => (
  <div className="card col" style={{ padding: '14px 18px', gap: 4, minWidth: 0 }}>
    <span className="muted fs-14">{k}</span>
    <b className={'break' + (mono ? ' mono' : '')} style={{ fontSize: mono ? 15 : 17 }}>
      {t}
    </b>
    {more ? <span className="muted fs-14 break">{more}</span> : null}
  </div>
);

export const Room = ({ used, total, free }: { used: number; total: number; free: number }) =>
  total ? (
    <div className="col gap-6">
      <span className="fs-14">
        {size(used)} used of {size(total)}, {size(free)} free
      </span>
      <Bar part={used / total} label="Disk of the images" />
    </div>
  ) : null;

const Bar = ({ part, label }: { part: number; label: string }) => (
  <div
    role="progressbar"
    aria-label={label}
    aria-valuenow={Math.round(part * 100)}
    aria-valuemin={0}
    aria-valuemax={100}
    style={{ height: 10, borderRadius: 6, background: 'var(--soft)', maxWidth: 420, overflow: 'hidden' }}
  >
    <div style={{ height: '100%', width: `${Math.min(100, part * 100)}%`, background: 'var(--accent)' }} />
  </div>
);

// ---------- the list (sample 1)

function List({ v, done }: { v: All; done: () => void }) {
  const [copy, setCopy] = useState(false),
    [up, setUp] = useState(false),
    [err, setErr] = useState('');
  const part = (k: string) => v.parts.find((p) => p.key === k)?.label || k;
  const del = async (form: Record<string, string>, what: string) => {
    if (!window.confirm(`Delete ${what}? The images are not kept anywhere else in IT Factory.`)) return;
    setErr('');
    try {
      await call('POST', '/api/library/images/delete', { form });
      toast(what + ' is deleted');
      done();
    } catch (e) {
      setErr(why(e));
    }
  };
  const last = v.load;
  return (
    <>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        The container images that your Kubernetes clusters take from IT Factory: those of NKP, copies from Docker Hub, and those of the teams.
      </p>
      {!v.on ? (
        <p className="m-0" style={LOOK}>
          The registry is off.{' '}
          {S.role === 'Admin' ? (
            <>
              Turn it on in <a href="#LibraryAdmin/images">Administration, Software library</a>.
            </>
          ) : (
            'An admin turns it on.'
          )}
        </p>
      ) : null}
      {v.why ? (
        <p role="alert" style={ALERT}>
          {v.why}
        </p>
      ) : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {last.st === 'running' ? (
        <p className="m-0 row wrap middle gap-10" style={{ ...LOOK, background: 'var(--pick)', color: 'var(--ink)' }}>
          <span>
            NKP {last.v} is being loaded: {last.n} of {last.all || '…'} images.
          </span>
          <a href="#Library/images/load">See where it is</a>
        </p>
      ) : last.st === 'failed' && !v.versions.some((x) => x.v === last.v && x.ok) ? (
        <p className="m-0" style={ALERT}>
          <b>NKP {last.v} was not loaded.</b> {last.why} <a href="#Library/images/load">Load it again</a>
        </p>
      ) : null}
      <div className="row wrap gap-10">
        {v.may.load ? (
          <a href="#Library/images/load" className="btn main">
            Load an NKP version
          </a>
        ) : null}
        {v.may.copy && v.on ? (
          <button type="button" className="btn" aria-expanded={copy} onClick={() => setCopy(!copy)}>
            Copy an image from Docker Hub
          </button>
        ) : null}
        {v.on && v.teams.length ? (
          <button type="button" className="btn" aria-expanded={up} onClick={() => setUp(!up)}>
            Upload an image
          </button>
        ) : null}
      </div>
      {copy ? <Copy v={v} done={done} /> : null}
      {up ? <Upload v={v} /> : null}
      {v.on ? (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 14 }}>
            <Box k="Address" t={v.address} mono more="HTTPS, the certificate of IT Factory" />
            <Box k="Used by" t={v.used.length ? `${v.used.length} cluster${v.used.length > 1 ? 's' : ''}` : 'No cluster yet'} more={v.used.join(', ')} />
            <Box
              k="Docker Hub"
              t={v.hub.on ? 'Connected' : 'Not asked'}
              more={v.hub.on ? `${v.hub.user ? 'Account ' + v.hub.user + ', ' : ''}for ${v.folders.join(', ')}` : 'Only the images loaded here are given'}
            />
          </div>
          <Room {...v.disk} />
        </>
      ) : null}
      <h2 className="h2">NKP versions</h2>
      {v.versions.length ? (
        <Table label="NKP versions" heads={['Version', 'What is in it', 'Size', 'Loaded', 'Used by', '']}>
          {v.versions.map((x) => (
            <tr key={x.to + x.v} style={{ borderTop: '1px solid var(--line)' }}>
              <td style={TD}>
                <b>NKP {x.v}</b>
                <span className="block" style={{ marginTop: 4 }}>
                  <span style={x.ok ? GREEN : RED}>{x.ok ? 'Complete' : 'Not complete'}</span>
                </span>
              </td>
              <td style={TD}>
                {x.parts.map(part).join(', ')}
                <small className="block muted">
                  {x.n} images{x.to === 'own' ? '' : `, in ${x.where}`}
                </small>
              </td>
              <td style={{ ...TD, whiteSpace: 'nowrap' }}>{size(x.size)}</td>
              <td style={TD}>
                {day(x.at)}
                <small className="block muted">{x.by}</small>
              </td>
              <td style={TD}>{x.used.length ? x.used.join(', ') : <span className="muted">None</span>}</td>
              <td style={TD}>
                {v.may.load && v.may.del.includes('*') && !x.used.length ? (
                  <button type="button" className="btn" aria-label={`Delete NKP ${x.v}`} onClick={() => void del({ version: x.v, to: x.to }, `NKP ${x.v}`)}>
                    Delete
                  </button>
                ) : null}
              </td>
            </tr>
          ))}
        </Table>
      ) : (
        <p className="muted m-0">No version yet. Upload the bundle without internet in the library, then load it here.</p>
      )}
      {v.on ? (
        <>
          <h2 className="h2">Other images</h2>
          {v.images.length ? (
            <Table label="Other images" heads={['Image', 'Where it came from', 'Size', 'Used by', '']}>
              {v.images.map((x) => (
                <tr key={x.name} style={{ borderTop: '1px solid var(--line)' }}>
                  <td style={TD}>
                    <b className="break">{x.name}</b>
                    <small className="block muted">{x.tags.slice(0, 6).join(', ')}</small>
                  </td>
                  <td style={TD}>{x.from}</td>
                  <td style={{ ...TD, whiteSpace: 'nowrap' }}>{size(x.size)}</td>
                  <td style={TD}>{x.used.length ? x.used.join(', ') : <span className="muted">None</span>}</td>
                  <td style={TD}>
                    {x.del && !x.used.length ? (
                      <button
                        type="button"
                        className="btn"
                        aria-label={`Delete ${x.name}:${x.tags[x.tags.length - 1]}`}
                        onClick={() => void del({ name: x.name, tag: x.tags[x.tags.length - 1] }, `${x.name}:${x.tags[x.tags.length - 1]}`)}
                      >
                        Delete {x.tags.length > 1 ? 'the oldest' : ''}
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </Table>
          ) : (
            <p className="muted m-0">None yet.</p>
          )}
          <p className="muted m-0 fs-14">An image that a cluster uses cannot be deleted. What the clusters use comes from their last reading.</p>
        </>
      ) : null}
    </>
  );
}

const Table = ({ label, heads, children }: { label: string; heads: string[]; children: React.ReactNode }) => (
  <div style={{ overflowX: 'auto', border: '1px solid var(--line)', borderRadius: 16 }}>
    <table aria-label={label} style={{ ...TABLE, minWidth: 720 }}>
      <thead>
        <tr>
          {heads.map((h) => (
            <th key={h || 'do'} scope="col" className="muted w-500" style={TH}>
              {h || <span className="sr-only">Change</span>}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>{children}</tbody>
    </table>
  </div>
);

function Copy({ v, done }: { v: All; done: () => void }) {
  const [image, setImage] = useState(''),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    setErr('');
    try {
      const r = await call('POST', '/api/library/images/copy', { form: { image } });
      toast(r.image + ' is in the registry');
      setImage('');
      done();
    } catch (e) {
      setErr(why(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card title="Copy an image from Docker Hub">
      {v.hub.on ? null : <p className="m-0 muted">The registry has no Docker Hub account yet: Administration, Software library.</p>}
      <div className="row wrap gap-12" style={{ alignItems: 'flex-end' }}>
        <F label="Image, with its version" note={`From these folders of Docker Hub: ${v.folders.join(', ')}`}>
          <input className="field" placeholder="nginx:1.29" value={image} onChange={(e) => setImage(e.target.value)} data-lpignore="true" />
        </F>
      </div>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <div>
        <button type="button" className="btn main" disabled={busy || !image.trim() || !v.hub.on} onClick={() => void run()}>
          {busy ? 'Copying…' : 'Copy it'}
        </button>
      </div>
    </Card>
  );
}

function Upload({ v }: { v: All }) {
  const [f, setF] = useState(v.teams[0].folder),
    t = v.teams.find((x) => x.folder === f) || v.teams[0],
    lines = pushLines(v.address, t.folder, t.user);
  const pass = async () => {
    try {
      const r = await call('POST', '/api/library/images/account', { form: { folder: t.folder } });
      copyText(r.value, 'The password');
    } catch (e) {
      toast(why(e));
    }
  };
  return (
    <Card title="Upload an image">
      {v.teams.length > 1 ? (
        <F label="Folder">
          <select className="field" value={f} onChange={(e) => setF(e.target.value)}>
            {v.teams.map((x) => (
              <option key={x.folder}>{x.folder}</option>
            ))}
          </select>
        </F>
      ) : null}
      <p className="m-0">
        From the machine that built it, with the account of the folder <b>{t.folder}</b>. It writes in this folder only.
      </p>
      <pre tabIndex={0} aria-label="The commands" style={{ ...CODE, overflow: 'auto' }}>
        {lines}
      </pre>
      <div className="row wrap gap-10">
        <button type="button" className="btn" onClick={() => copyText(lines, 'The commands')}>
          Copy the commands
        </button>
        <button type="button" className="btn" onClick={() => void pass()}>
          Copy the password
        </button>
      </div>
    </Card>
  );
}

// ---------- a version comes in (sample 2)

function Load({ v, done }: { v: All; done: () => void }) {
  const [file, setFile] = useState(v.bundles[0]?.id || ''),
    [parts, setParts] = useState<string[]>(['platform', 'apps']),
    [to, setTo] = useState(v.on || !v.others.length ? 'own' : v.others[0].id),
    [gone, setGone] = useState(true),
    [ck, setCk] = useState<ImgCheck | null>(null),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  const b = v.bundles.find((x) => x.id === file);
  const key = [file, to, parts.join()].join('|');
  const check = useCallback(async () => {
    if (!file) return;
    setBusy(true);
    setErr('');
    try {
      const [f, t, p] = key.split('|');
      setCk(await call('POST', '/api/library/images/check', { form: { file: f, to: t, parts: p.split(',') } }));
    } catch (e) {
      setCk(null);
      setErr(why(e));
    } finally {
      setBusy(false);
    }
  }, [file, key]);
  useEffect(() => void check(), [check]);
  const go = async () => {
    setBusy(true);
    setErr('');
    try {
      await call('POST', '/api/library/images/load', { form: { file, to, parts, gone } });
      done();
    } catch (e) {
      setErr(why(e));
      setBusy(false);
    }
  };
  const last = v.load;
  if (!v.may.load) return <p className="muted">Your groups may not load a version of NKP.</p>;
  return (
    <>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        The bundle holds every image of one NKP version. IT Factory puts them in the registry. Nothing comes from the internet.
      </p>
      {last.st && last.st !== 'running' ? <Last v={v} /> : null}
      {v.bundles.length ? null : (
        <p className="m-0" style={LOOK}>
          No bundle in the library. Download <span className="mono fs-14">nkp-air-gapped-bundle</span> from the Nutanix portal, with its SHA-256, then <a href="#Library/upload">upload it</a>, or{' '}
          <a href="#Library/nutanix-link">fetch it with its link</a>: product Nutanix Kubernetes Platform, kind Bundle.
        </p>
      )}
      <div style={TWO}>
        <Card title="The bundle">
          <F label="File, from the Software library" note={b ? `${size(b.size)}, SHA-256 checked, ${day(b.at)}` : ''}>
            <select className="field" value={file} onChange={(e) => setFile(e.target.value)}>
              {v.bundles.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
          </F>
          <b className="fs-15">What to load</b>
          {v.parts.map((p) => (
            <Tick
              key={p.key}
              t={p.label}
              more={p.more}
              on={parts.includes(p.key)}
              off={p.key === 'platform'}
              set={(on) => setParts(v.parts.map((x) => x.key).filter((k) => (k === p.key ? on : parts.includes(k))))}
            />
          ))}
        </Card>
        <Card title="Where">
          <Pick name="to" on={to === 'own'} off={!v.on} t="The registry of IT Factory" more={v.on ? `${v.address}. ${size(v.disk.free)} free` : 'It is off'} set={() => setTo('own')} />
          {v.others.map((x) => (
            <Pick key={x.id} name="to" on={to === x.id} t={x.name} more={`${x.host}${x.project ? ', project ' + x.project : ''}`} set={() => setTo(x.id)} />
          ))}
          <b className="fs-15">After it</b>
          <Tick t="Delete the bundle from the library" more={`It is not needed any more${b ? `, and gives ${size(b.size)} back` : ''}. The program nkp stays`} on={gone} set={setGone} />
        </Card>
      </div>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {file ? (
        <div style={TWO}>
          {ck ? <Checked lines={ck.lines} /> : <p className="muted">{busy ? 'Checking…' : ''}</p>}
          <Will
            steps={[
              { t: 'The bundle is opened', more: 'Read whole, once. The list of images of each part is read' },
              { t: 'The images go to the registry', more: 'With nkp push bundle, one part after the other. An image that is there already is not sent again' },
              { t: 'Every image is read again', more: 'A version is Complete only when nothing is missing' },
            ]}
          />
        </div>
      ) : null}
      <div className="row wrap middle gap-12">
        <button type="button" className="btn main" disabled={busy || !ck?.ok} onClick={() => void go()}>
          Load it
        </button>
        <button type="button" className="btn" disabled={busy || !file} onClick={() => void check()}>
          Check again
        </button>
        <span className="muted fs-14">You can close the page.</span>
      </div>
    </>
  );
}

function Last({ v }: { v: All }) {
  const l = v.load,
    ok = l.st === 'done';
  return (
    <p className="m-0" style={ok ? { ...LOOK, background: '#dff3e4', color: '#14532d' } : ALERT}>
      <b>
        NKP {l.v}, {day(l.end || l.at || '')}: {ok ? 'loaded' : l.st === 'stopped' ? 'stopped' : 'not loaded'}.
      </b>{' '}
      {ok ? `${l.all} images in ${(l.where || '').replace('The', 'the')}, each one read again.` : l.why}
    </p>
  );
}

// ---------- how far it is (sample 3)

function Loading({ v, done }: { v: All; done: () => void }) {
  const l = v.load,
    steps = l.steps || [],
    at = steps.findIndex((s) => s.st === 'run');
  const stop = async () => {
    try {
      await call('POST', '/api/library/images/stop');
      toast('It stops after the image that is being sent');
      done();
    } catch (e) {
      toast(why(e));
    }
  };
  return (
    <>
      <h2 className="h2">Loading NKP {l.v}</h2>
      <div className="row wrap middle gap-12">
        <span style={BLUE}>
          Step {at + 1} of {steps.length}
        </span>
        <span className="muted fs-15">
          Started {day(l.at || '')} by {l.name}, to {(l.where || '').replace('The', 'the')}
        </span>
        <button type="button" className="btn" onClick={() => void stop()}>
          Stop
        </button>
      </div>
      <Card title="Where it is">
        <Where steps={steps.map((s) => ({ t: s.t, more: s.say, st: s.st, right: took(s.sec) }))} />
        {l.all ? (
          <div className="col gap-6">
            <span className="fs-14">
              {l.n} of {l.all} images
            </span>
            <Bar part={(l.n || 0) / l.all} label="Images sent" />
          </div>
        ) : null}
      </Card>
      <Says lines={l.lines || []} />
      <Card title="If it stops">
        <span className="muted">Load it again: only what is missing is sent. A version that is not complete is never offered for a new cluster.</span>
      </Card>
    </>
  );
}
