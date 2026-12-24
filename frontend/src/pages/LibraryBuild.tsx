import { useEffect, useState } from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { call } from '../core/api';
import { ALERT, AMBER, BLUE, CODE, GOOD, GREEN, LOOK, RED, SEG, SEGB, TABLE, TD, TH, day, gib, size, time, why, type LibBuildOne, type LibCheck, type LibKit } from '../core/library';
import { Base } from '../core/page';
import { go } from '../core/router';
import { Copy, F } from './Library';

// 2.6g (Jerem, 22 December 2026, 13:58 to 14:12), samples 4 and 7 to 9. #LibraryBuild/<set>/<system>: what a golden image is built from, and Build it
// on a VM over SSH. #LibraryBuild/run/<build>: the build as it goes, then its runbook and its script.
type St = { a: string; b: string };
const here = (): St => {
  const [, a, b] = location.hash.slice(1).split('/').map(decodeURIComponent);
  return { a: a || '', b: b || '' };
};

export class LibraryBuild extends Base<St> {
  state: St = here();
  renderVals() {
    return {};
  }
  moved = () => {
    if (location.hash.startsWith('#LibraryBuild')) this.setState(here());
  };
  componentDidMount() {
    window.addEventListener('hashchange', this.moved);
  }
  componentWillUnmount() {
    window.removeEventListener('hashchange', this.moved);
  }
  render() {
    const { a, b } = this.state,
      v = this.common() as unknown as ShellVals;
    return (
      <Shell area="user" page="Library" v={v}>
        <div className="grow border-box col gap-18 min-0" style={{ padding: '28px' }}>
          {a === 'run' ? <Run key={b} id={b} /> : <Kit key={a + b} kit={a} system={b} />}
        </div>
      </Shell>
    );
  }
}

const Says = ({ says }: { says: LibKit['says'] }) => (
  <table aria-label="What NDB says" style={TABLE}>
    <tbody>
      {says.map((x) => (
        <tr key={x.t} style={{ borderTop: '1px solid var(--line)' }}>
          <td style={TD}>
            {x.t}
            <small className="block muted">{x.note}</small>
          </td>
          <td style={{ ...TD, textAlign: 'right' }}>
            <span style={x.ok ? GREEN : AMBER}>{x.ok ? 'Listed' : 'Not listed'}</span>
          </td>
        </tr>
      ))}
    </tbody>
  </table>
);

const SYSTEMS = [
  ['rocky97', 'Rocky Linux 9.7'],
  ['rocky10', 'Rocky Linux 10'],
  ['ubuntu2404', 'Ubuntu 24.04'],
];

function Kit({ kit, system }: { kit: string; system: string }) {
  const [k, setK] = useState<LibKit | null>(null),
    [err, setErr] = useState(''),
    [build, setBuild] = useState(false),
    [open, setOpen] = useState('');
  useEffect(() => {
    call('GET', `/api/library/sets/${kit}/${system}`)
      .then(setK)
      .catch((e: unknown) => setErr(why(e)));
  }, [kit, system]);
  return (
    <>
      <div>
        <a href="#Library" className="fs-14">
          Software library
        </a>
        <h1 className="h1">{build ? `Build ${kit}` : kit}</h1>
        <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
          {k ? `${k.name}, for the NDB profile ${k.profile}. ` : ''}
          {kit === 'mongodb' ? 'From the official release files, on one VM: NDB makes the servers from its image.' : 'Built from source on one VM: NDB makes the servers from its image.'}
        </p>
      </div>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {!build ? (
        <div className="row wrap middle gap-12">
          <div role="group" aria-label="System" style={SEG}>
            {SYSTEMS.map(([id, l]) => (
              <button key={id} type="button" aria-pressed={id === system} onClick={() => go(`LibraryBuild/${kit}/${id}`)} style={SEGB(id === system)}>
                {l}
              </button>
            ))}
          </div>
          {k?.manage ? (
            <button type="button" className="btn main" onClick={() => setBuild(true)}>
              Build it on my VM
            </button>
          ) : null}
        </div>
      ) : null}
      {!k ? (
        err ? null : (
          <p className="muted">Reading…</p>
        )
      ) : build ? (
        <Build kit={k} onBack={() => setBuild(false)} />
      ) : (
        <div className="row wrap gap-18" style={{ alignItems: 'flex-start' }}>
          <section className="card min-0" aria-label="The steps" style={{ flex: '2 1 460px' }}>
            <h2 className="h2">The steps, on {k.label}</h2>
            <ol className="m-0 col gap-12" style={{ paddingLeft: 22 }}>
              {k.steps.map((s) => (
                <li key={s.k}>
                  <b>{s.t}</b>
                  <span className="block muted fs-14">{s.why}</span>
                  <button
                    type="button"
                    aria-expanded={open === s.k}
                    onClick={() => setOpen(open === s.k ? '' : s.k)}
                    style={{ border: 0, background: 'none', padding: 0, minHeight: 32, color: 'var(--accent)', textDecoration: 'underline', font: 'inherit', fontSize: 14 }}
                  >
                    {open === s.k ? 'Hide its commands' : 'Its commands'}
                  </button>
                  {open === s.k ? <pre style={CODE}>{s.cmd}</pre> : null}
                </li>
              ))}
            </ol>
          </section>
          <div className="col gap-18 min-0" style={{ flex: '1 1 300px' }}>
            <section className="card" aria-label="What NDB 2.12 says">
              <h2 className="h2">What NDB 2.12 says</h2>
              <Says says={k.says} />
              {k.listed ? null : <p style={LOOK}>For tests. The build can work, and NDB can still refuse the profile or a deployment.</p>}
            </section>
            <section className="card" aria-label="The script">
              <h2 className="h2">The script</h2>
              <p className="m-0 fs-14">
                <span className="mono">{k.file}</span> does the same alone, on a VM that IT Factory does not reach. <code className="mono">check</code> changes nothing.
              </p>
              <div className="row wrap gap-10">
                <button type="button" className="btn" onClick={() => save(k.file, k.script)}>
                  Download the script
                </button>
                <Copy text={k.script} label="Copy it" />
              </div>
            </section>
          </div>
        </div>
      )}
    </>
  );
}

function save(name: string, text: string) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

// ---------- Build it, on a VM of the person (sample 7)

const USES = [
  ['', 'Not used'],
  ['software', 'Software'],
  ['data', 'Data'],
  ['logs', 'Logs'],
];

function Build({ kit, onBack }: { kit: LibKit; onBack: () => void }) {
  const [f, setF] = useState({ host: '', port: '22', user: '', password: '', key: '', proxy: kit.proxy, aim: 'image', ndbuser: 'ndb', sources: '', keep: true }),
    [withKey, setWithKey] = useState(false),
    [fp, setFp] = useState<{ type: string; fp: string } | null>(null),
    [ok, setOk] = useState(false),
    [c, setC] = useState<LibCheck | null>(null),
    [layout, setLayout] = useState<'auto' | 'none' | 'own'>('auto'),
    [use, setUse] = useState<Record<string, string>>({}),
    [busy, setBusy] = useState(''),
    [err, setErr] = useState('');
  const put = (x: Partial<typeof f>, again = true) => {
    setF({ ...f, ...x });
    if (again) setC(null);
  };
  const run = async (what: string, fn: () => Promise<void>) => {
    setBusy(what);
    setErr('');
    try {
      await fn();
    } catch (e) {
      setErr(why(e));
    }
    setBusy('');
  };
  const base = { ...f, port: Number(f.port) || 22, kit: kit.kit, fp: fp?.fp || '', key: withKey ? f.key : '' };
  const see = () =>
    run('key', async () => {
      setC(null);
      setOk(false);
      setFp(null);
      setFp(await call('POST', '/api/library/hostkey', { form: base }));
    });
  const check = () =>
    run('check', async () => {
      const r = await call('POST', '/api/library/check', { form: { ...base, layout: 'auto' } });
      setC(r);
      const plan: Record<string, string> = {};
      for (const k of ['software', 'data', 'logs'] as const) for (const d of r.plan[k]) plan[d] = k;
      setUse(plan);
      const empty = r.disks.filter((d) => d.use === 'empty').length;
      setLayout(Object.keys(plan).length ? 'auto' : empty ? 'own' : 'none');
    });
  const of = (k: string) => (layout === 'none' || !c ? [] : c.disks.filter((d) => d.use === 'empty' && use[d.name] === k).map((d) => d.name));
  const disks = [...of('software'), ...of('data'), ...of('logs')],
    empty = c ? c.disks.filter((d) => d.use === 'empty') : [];
  // the disks named by the person can be right where the script could not choose: only that line is then left out
  const bad = c ? c.lines.filter((x) => x.s === 'bad' && !/empty disks|sizes do not say/.test(x.t)) : [];
  const ready = !!c && !c.busy && !bad.length && (layout === 'none' || of('software').length === 1);
  const go_ = () =>
    run('build', async () => {
      if (!c) return;
      const r = await call('POST', '/api/library/builds', {
        form: { ...base, system: c.system, os: c.os, cpu: c.cpu, layout: disks.length ? 'named' : 'none', software: of('software'), data: of('data'), logs: of('logs'), format: disks.length > 0 },
      });
      go(`LibraryBuild/run/${r.id}`);
    });
  const packs = kit.packs;
  return (
    <div className="row wrap gap-18" style={{ alignItems: 'flex-start' }}>
      <div className="col gap-18 min-0" style={{ flex: '2 1 480px' }}>
        <section className="card" aria-label="The VM">
          <h2 className="h2">1. The VM</h2>
          <div className="row wrap gap-14">
            <F label="Name or address">
              <input className="field" value={f.host} onChange={(e) => (put({ host: e.target.value.trim() }), setFp(null), setOk(false))} data-lpignore="true" />
            </F>
            <F label="SSH port">
              <input className="field" inputMode="numeric" value={f.port} onChange={(e) => (put({ port: e.target.value }), setFp(null), setOk(false))} data-lpignore="true" />
            </F>
          </div>
          <div>
            <button type="button" className={fp ? 'btn' : 'btn main'} disabled={!f.host || !!busy} onClick={() => void see()}>
              {busy === 'key' ? 'Reading…' : 'Read its SSH key'}
            </button>
          </div>
          {fp ? (
            <div className="col gap-8" style={{ padding: 14, borderRadius: 12, background: 'var(--soft)' }}>
              <span>
                Its host key ({fp.type}):{' '}
                <b className="mono" style={{ wordBreak: 'break-all' }}>
                  {fp.fp}
                </b>
              </span>
              <small className="muted">
                Compare it on the console of the VM:{' '}
                <code className="mono" style={{ wordBreak: 'break-all' }}>
                  ssh-keygen -lf /etc/ssh/ssh_host_{fp.type.startsWith('ecdsa') ? 'ecdsa' : fp.type}_key.pub
                </code>
              </small>
              <label className="row middle gap-8" style={{ minHeight: 40 }}>
                <input type="checkbox" className="check" checked={ok} onChange={(e) => setOk(e.target.checked)} />
                It is this VM
              </label>
            </div>
          ) : null}
        </section>
        {ok ? (
          <section className="card" aria-label="Sign in">
            <h2 className="h2">2. Sign in</h2>
            <div className="row wrap gap-14">
              <F label="User" note="With sudo on the VM">
                <input className="field" value={f.user} autoComplete="off" onChange={(e) => put({ user: e.target.value.trim() })} />
              </F>
              <F label={withKey ? 'Password for sudo, if it asks one' : 'Password'} note="Used now, never kept">
                <input className="field" type="password" autoComplete="off" value={f.password} onChange={(e) => put({ password: e.target.value }, false)} />
              </F>
            </div>
            <label className="row middle gap-8" style={{ minHeight: 40 }}>
              <input type="checkbox" className="check" checked={withKey} onChange={(e) => setWithKey(e.target.checked)} />
              This user signs in with an SSH key
            </label>
            {withKey ? (
              <F label="Its private key" note="Without a passphrase. Used now, never kept." wide>
                <textarea className="field mono" rows={5} style={{ padding: 12, fontSize: 13 }} value={f.key} onChange={(e) => put({ key: e.target.value }, false)} data-lpignore="true" />
              </F>
            ) : null}
            <div className="row wrap gap-14">
              <F label="Proxy, if the VM needs one" note="http://name:port">
                <input className="field" value={f.proxy} onChange={(e) => put({ proxy: e.target.value.trim() })} data-lpignore="true" />
              </F>
              {kit.server && f.aim === 'server' ? null : (
                <F label="The user NDB signs in with" note="Made on the VM with sudo without a password, and no password: you give it one after the build. Write none when the VM has yours.">
                  <input className="field" value={f.ndbuser} onChange={(e) => put({ ndbuser: e.target.value.trim() })} data-lpignore="true" autoComplete="off" />
                </F>
              )}
              {packs.length ? (
                <F label="The sources come from" note="From the library, the VM does not need the project sites">
                  <select className="field" value={f.sources} onChange={(e) => put({ sources: e.target.value }, false)}>
                    <option value="">The project sites</option>
                    {packs.map((x) => (
                      <option key={x.id} value={x.id}>
                        The library: {day(x.at)}, {size(x.size)}
                      </option>
                    ))}
                  </select>
                </F>
              ) : null}
            </div>
            {f.sources ? null : (
              <label className="row middle gap-8" style={{ minHeight: 40 }}>
                <input type="checkbox" className="check" checked={f.keep} onChange={(e) => put({ keep: e.target.checked }, false)} />
                Keep its sources in the library, in one file, for the next VM
              </label>
            )}
            {kit.server ? (
              <div className="col gap-6">
                <span className="w-500">What it is for</span>
                <div role="group" aria-label="What it is for" style={SEG}>
                  {[
                    ['image', 'An image for NDB'],
                    ['server', 'A server to use now'],
                  ].map(([k, l]) => (
                    <button key={k} type="button" aria-pressed={f.aim === k} onClick={() => put({ aim: k })} style={SEGB(f.aim === k)}>
                      {l}
                    </button>
                  ))}
                </div>
                <small className="muted">{f.aim === 'image' ? 'Every service is stopped, and does not start with the VM: NDB starts them.' : 'A first database, started now and with the VM.'}</small>
              </div>
            ) : null}
            <div>
              <button type="button" className={c ? 'btn' : 'btn main'} disabled={!f.user || !!busy || (withKey ? !f.key : !f.password)} onClick={() => void check()}>
                {busy === 'check' ? 'Reading the VM…' : c ? 'Check again' : 'Check the VM'}
              </button>{' '}
              <small className="muted">Reads only. Nothing is written on the VM.</small>
            </div>
          </section>
        ) : null}
        {c ? (
          <>
            <section className="card" aria-label="What IT Factory found">
              <h2 className="h2">3. What IT Factory found</h2>
              <p className="m-0">
                <b>{c.os}</b> · {c.hostname} · {c.cpu} vCPU, {gib(c.memory)} · sudo {c.sudo}
              </p>
              <ul className="m-0 col gap-6" style={{ listStyle: 'none', padding: 0 }}>
                {c.lines.map((x, i) => (
                  <li key={i} className="row gap-10" style={{ alignItems: 'flex-start' }}>
                    <span style={{ ...(x.s === 'ok' ? GREEN : x.s === 'bad' ? RED : AMBER), flex: 'none', minWidth: 44, textAlign: 'center', boxSizing: 'border-box' }}>
                      {x.s === 'ok' ? 'OK' : x.s === 'bad' ? 'No' : 'Look'}
                    </span>
                    <span style={{ wordBreak: 'break-word', minWidth: 0 }}>{x.t}</span>
                  </li>
                ))}
              </ul>
              {c.busy ? <p style={ALERT}>Another build of IT Factory is on this VM (/var/lib/it-factory-build). Open it in the library: Go on, or Leave this VM.</p> : null}
              {c.system !== kit.system ? <p style={LOOK}>This VM runs {c.os}: the steps for this system are used.</p> : null}
              {c.listed ? null : <p style={LOOK}>NDB 2.12 does not list this set on this system. For tests.</p>}
            </section>
            <section className="card" aria-label="The disks">
              <h2 className="h2">4. The disks</h2>
              <div role="group" aria-label="The disks" style={SEG}>
                {(
                  [
                    ['none', 'No other disk'],
                    ['auto', of('data').length || c.plan.data.length ? '4 data + 2 logs' : 'Found by itself'],
                    ['own', 'My own layout'],
                  ] as const
                )
                  .filter(([k]) => k === 'none' || (k === 'auto' ? c.plan.software.length > 0 : empty.length > 0))
                  .map(([k, l]) => (
                    <button
                      key={k}
                      type="button"
                      aria-pressed={layout === k}
                      style={SEGB(layout === k)}
                      onClick={() => {
                        setLayout(k);
                        if (k === 'auto') setUse(Object.fromEntries((['software', 'data', 'logs'] as const).flatMap((u) => c.plan[u].map((d) => [d, u]))));
                      }}
                    >
                      {l}
                    </button>
                  ))}
              </div>
              <div style={{ overflowX: 'auto' }}>
                <table aria-label="The disks" style={{ ...TABLE, minWidth: 460 }}>
                  <thead>
                    <tr>
                      {['Disk', 'Size', 'Use', 'Mounted on'].map((h) => (
                        <th key={h} scope="col" className="muted w-500" style={TH}>
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {c.disks.map((d) => {
                      const u = layout === 'none' || d.use !== 'empty' ? '' : use[d.name] || '';
                      return (
                        <tr key={d.name} style={{ borderTop: '1px solid var(--line)' }}>
                          <td style={TD}>
                            <b>{d.name}</b>
                          </td>
                          <td style={TD}>{gib(d.size)}</td>
                          <td style={TD}>
                            {d.use === 'system' ? (
                              'System'
                            ) : d.use === 'used' ? (
                              <span className="muted">Not empty: left alone</span>
                            ) : layout === 'own' ? (
                              <select aria-label={`Use of ${d.name}`} className="field" style={{ width: 160 }} value={u} onChange={(e) => setUse({ ...use, [d.name]: e.target.value })}>
                                {USES.map(([k, l]) => (
                                  <option key={k} value={k}>
                                    {l}
                                  </option>
                                ))}
                              </select>
                            ) : (
                              <span style={u ? BLUE : undefined}>{USES.find(([k]) => k === u)?.[1]}</span>
                            )}
                          </td>
                          <td className="mono fs-14" style={TD}>
                            {d.use === 'system' ? '/' : u === 'software' ? kit.home : u === 'data' ? kit.data : u === 'logs' ? kit.logs : ''}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {layout === 'none' ? <p style={LOOK}>The software goes on the system disk. NDB wants it on a disk of its own for a profile.</p> : null}
              {of('data').length > 1 ? <p className="muted m-0 fs-14">The {of('data').length} data disks work together (striped), and so do those for the logs.</p> : null}
            </section>
          </>
        ) : null}
        {err ? (
          <p role="alert" style={ALERT}>
            {err}
          </p>
        ) : null}
      </div>
      <aside className="card" aria-label="Before you press" style={{ flex: '1 1 280px', background: 'var(--soft)' }}>
        <h2 className="h2">Before you press</h2>
        {disks.length ? (
          <p style={LOOK}>
            <b>
              {disks.length} disk{disks.length > 1 ? 's' : ''} will be formatted: {disks.join(', ')}.
            </b>{' '}
            Only empty disks are taken. If one has a partition or a file system by then, the build stops.
          </p>
        ) : (
          <p className="m-0">No disk is formatted.</p>
        )}
        <ol className="m-0 col gap-8" style={{ paddingLeft: 20 }}>
          <li>A key made for this build, and a sudo rule for one program, go on the VM. Your password is forgotten.</li>
          <li>{(c?.steps || kit.steps).length} steps, each with its check, inside the VM: close this page if you want.</li>
          <li>The VM restarts, then the final tests.</li>
          <li>The key, the rule and the sources are removed. The runbook and the script are kept with the build.</li>
        </ol>
        <p className="muted m-0 fs-14">{kit.time}</p>
        <button type="button" className={disks.length ? 'btn danger' : 'btn main'} disabled={!ready || !!busy} onClick={() => void go_()}>
          {busy === 'build' ? 'Starting…' : disks.length ? `Format ${disks.length} disk${disks.length > 1 ? 's' : ''} and build` : 'Build'}
        </button>
        <button type="button" className="btn" onClick={onBack}>
          Back to the set
        </button>
      </aside>
    </div>
  );
}

// ---------- a build (samples 8 and 9)

const STATE: Record<string, [string, typeof GREEN]> = { running: ['Running', BLUE], good: ['Built and tested', GREEN], failed: ['Stopped on a problem', RED], stopped: ['Stopped', AMBER] };
const PHASE: Record<string, string> = {
  start: 'The files go to the VM',
  pack: 'Its sources come to the library',
  restart: 'The VM restarts',
  tests: 'The final tests, after the restart',
  end: 'The runbook is written, the VM is cleaned',
};

function Run({ id }: { id: string }) {
  const [b, setB] = useState<LibBuildOne | null>(null),
    [err, setErr] = useState(''),
    [show, setShow] = useState(''),
    [now, setNow] = useState(Date.now()),
    [n, setN] = useState(0);
  useEffect(() => {
    let t = 0,
      off = false;
    const read = async () => {
      try {
        const x = await call('GET', `/api/library/builds/${id}`, undefined, true);
        if (off) return;
        setB(x);
        setNow(Date.now());
        if (x.state === 'running') t = window.setTimeout(() => void read(), 4000);
      } catch (e) {
        if (!off) setErr(why(e));
      }
    };
    void read();
    return () => {
      off = true;
      clearTimeout(t);
    };
  }, [id, n]);
  const act = async (what: 'stop' | 'again' | 'leave') => {
    setErr('');
    try {
      await call('POST', `/api/library/builds/${id}/${what}` as `/api/library/builds/${string}/${string}`);
    } catch (e) {
      setErr(why(e));
    }
    setTimeout(() => setN(n + 1), what === 'stop' ? 1500 : 0);
  };
  const down = async (what: string) => {
    const r = await call('GET', `/api/library/builds/${id}/files/${what}`).catch((e: unknown) => setErr(why(e)));
    if (!r) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(r.blob);
    a.download = r.name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  };
  if (!b) return err ? <p style={ALERT}>{err}</p> : <p className="muted">Reading…</p>;
  const [word, chip] = STATE[b.state],
    md = b.file.replace('.sh', '.md'),
    done = b.steps.filter((s) => s.sec !== null && s.sec !== undefined).length,
    bad = b.state === 'failed' || b.state === 'stopped';
  return (
    <>
      <div>
        <a href={`#LibraryBuild/${b.kit}/${b.system}`} className="fs-14">
          {b.kit} on {b.label}
        </a>
        <h1 className="h1 row wrap middle gap-12">
          {b.state === 'running' ? 'Building ' : ''}
          {b.kit} <span style={{ ...chip, letterSpacing: 0 }}>{word}</span>
        </h1>
        <p className="muted" style={{ margin: '6px 0 0' }}>
          On <b>{b.vm}</b>, {b.os || b.label}, started by {b.byName || b.by}, {day(b.at)}.
          {b.state === 'running' ? ' You can close this page: the build goes on inside the VM.' : b.state === 'good' ? ` Built in ${time(b.seconds)}.` : ''}
        </p>
      </div>
      {bad ? (
        <div className="col gap-10" style={ALERT}>
          <b>{b.why || 'It was stopped.'}</b>
          <span>The VM is left as it is, to look at it.</span>
          {b.manage && b.key ? (
            <div className="row wrap gap-10">
              <button type="button" className="btn" onClick={() => void act('again')}>
                Go on from this step
              </button>
              <button type="button" className="btn" onClick={() => void act('leave')}>
                Leave this VM: remove IT Factory&apos;s key
              </button>
            </div>
          ) : (
            <span className="fs-14">Nothing of IT Factory is left on the VM.</span>
          )}
        </div>
      ) : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {b.state === 'good' ? (
        <section className="card" aria-label="Attached to this build">
          <h2 className="h2">Attached to this build</h2>
          {[
            ['md', md, 'The runbook: from the access to the server to the end. Each step in order, its commands, its check, and what the check answered.', b.runbook],
            ['sh', b.file, 'The script: the same steps and checks, alone. It asks before it formats a disk.', b.script],
            ['log', b.file.replace('.sh', '.log'), 'Everything the build said.', ''],
          ].map(([k, name, what, text]) => (
            <div key={k} className="col gap-8">
              <div className="row wrap middle between gap-10">
                <div className="min-0" style={{ flex: '1 1 280px' }}>
                  <b className="mono" style={{ wordBreak: 'break-word' }}>
                    {name}
                  </b>
                  <span className="block muted fs-14">{what}</span>
                </div>
                <div className="row wrap gap-10">
                  {text ? (
                    <button type="button" className="btn" aria-expanded={show === k} onClick={() => setShow(show === k ? '' : k)}>
                      {show === k ? 'Close' : 'Read'}
                    </button>
                  ) : null}
                  <button type="button" className="btn" onClick={() => void down(k)}>
                    Download
                  </button>
                </div>
              </div>
              {text && show === k ? <pre style={{ ...CODE, maxHeight: 520, overflow: 'auto' }}>{text}</pre> : null}
            </div>
          ))}
          <p className="muted m-0 fs-14">Made from this build: the commands that ran, the answers they gave. Kept with it, never changed after.</p>
        </section>
      ) : null}
      <div className="row wrap gap-18" style={{ alignItems: 'flex-start' }}>
        <section className="card min-0" aria-label="The steps" style={{ flex: '2 1 440px', gap: 10 }}>
          <h2 className="h2">The steps {b.state === 'running' ? `(${done} of ${b.steps.length} done)` : ''}</h2>
          {b.steps.map((s, i) => {
            const ok = s.sec !== null && s.sec !== undefined,
              cur = !ok && b.cur === s.k;
            return (
              <div
                key={s.k}
                className="row gap-12"
                aria-current={cur ? 'step' : undefined}
                style={{ alignItems: 'flex-start', padding: '8px 10px', borderRadius: 12, background: cur ? 'var(--soft)' : undefined }}
              >
                <span
                  style={{
                    flex: 'none',
                    width: 28,
                    height: 28,
                    borderRadius: 14,
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: 13,
                    fontWeight: 650,
                    background: ok ? '#e0f3e8' : cur && bad ? '#fde8e6' : cur ? 'var(--accent)' : 'var(--soft)',
                    color: ok ? '#14532d' : cur && bad ? '#7a0f15' : cur ? '#ffffff' : 'var(--muted)',
                  }}
                >
                  {ok ? '✓' : cur && bad ? '!' : i + 1}
                </span>
                <div className="grow min-0">
                  <b>{s.t}</b>
                  {cur && b.tail.length ? (
                    <pre className="mono muted" style={{ margin: '4px 0 0', fontSize: 12, whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>
                      {b.tail.slice(-3).join('\n')}
                    </pre>
                  ) : null}
                </div>
                <span className="muted fs-14" style={{ flex: 'none' }}>
                  {ok ? time(s.sec || 0) : cur && b.state === 'running' && b.since ? time(Math.max(0, Math.round(now / 1000 - b.since))) : ''}
                </span>
              </div>
            );
          })}
          {b.state === 'running' && PHASE[b.phase] ? (
            <p role="status" className="m-0 w-600">
              {PHASE[b.phase]}…
            </p>
          ) : null}
        </section>
        <div className="col gap-18 min-0" style={{ flex: '1 1 300px' }}>
          {b.state === 'good' ? (
            <section className="card" aria-label="Next">
              <h2 className="h2">Next</h2>
              {b.for === 'server' ? (
                <p className="m-0">{b.engine} runs, and starts with the VM. Part 6 of the runbook makes a first user and a database.</p>
              ) : (
                <>
                  <p className="m-0">Every service is stopped, and none started with the VM.</p>
                  <p className="m-0">Register the VM in NDB, then make its software profile: part 6 of the runbook, by hand. IT Factory does it in 2.9.</p>
                </>
              )}
              {b.packed ? <p style={GOOD}>Its sources are in the library, for the next VM.</p> : null}
              {b.packWhy ? <p style={LOOK}>Its sources did not come to the library: {b.packWhy}. The build is good all the same.</p> : null}
            </section>
          ) : null}
          {b.after ? (
            <section className="card" aria-label="The final tests">
              <h2 className="h2">The final tests, after the restart</h2>
              <pre style={{ ...CODE, maxHeight: 420, overflow: 'auto' }}>{b.after}</pre>
            </section>
          ) : null}
          <section className="card" aria-label="Log">
            <h2 className="h2">Log</h2>
            <pre style={{ ...CODE, maxHeight: 320, overflow: 'auto' }}>{b.log.slice(-2500) || 'Nothing yet.'}</pre>
            <div className="row wrap gap-10">
              {b.log ? (
                <button type="button" className="btn" onClick={() => void down('log')}>
                  Whole log
                </button>
              ) : null}
              {b.manage && b.state === 'running' ? (
                <button type="button" className="btn danger" onClick={() => void act('stop')}>
                  Stop
                </button>
              ) : null}
            </div>
          </section>
        </div>
      </div>
    </>
  );
}
