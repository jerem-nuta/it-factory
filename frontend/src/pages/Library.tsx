import { cloneElement, useEffect, useId, useRef, useState, type ReactElement, type ReactNode } from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { call } from '../core/api';
import { AppIcon } from '../core/appicon';
import { ALERT, AMBER, BLUE, CODE, GREEN, LOOK, RED, SEG, SEGB, TABLE, TD, TH, day, size, who, why, type Lib, type LibFile, type LibProduct, type LibVersions } from '../core/library';
import { Base } from '../core/page';
import { FromNutanix } from '../nutanixlink';
import { SendImages } from '../sendimages';
import { Inbox } from '../inbox';
import { FromOracle } from '../oraclefiles';
import { AddApp, Distros, DropApp, Families } from '../libviews';
import { Images, LibTabs, type LibView } from './Images';
import { me } from '../core/state';

// 2.6g (Jerem, 22 December 2026, 09:12): "a registry to download and store third party tools like oracle , patches, sql iso". Samples 1 to 3 and 5.
// #Library: the products. #Library/<product>: its files. #Library/upload, fetch, copy: how a file comes in. #Library/prism/<file>: how an image goes out.
type St = { lib: Lib | null; err: string; at: string; id: string };
const MB = 1024 * 1024;
const byLabel = (a: { label: string }, b: { label: string }) => a.label.localeCompare(b.label); // 2.6j: by alphabet
const here = (): { at: string; id: string } => {
  const [, at, id] = location.hash.slice(1).split('/').map(decodeURIComponent);
  return { at: at || '', id: id || '' };
};

export class Library extends Base<St> {
  state: St = { lib: null, err: '', ...here() };
  timer = 0;
  renderVals() {
    return {};
  }
  moved = () => {
    if (location.hash.startsWith('#Library')) this.setState(here());
  };
  componentDidMount() {
    window.addEventListener('hashchange', this.moved);
    void this.load();
  }
  componentWillUnmount() {
    window.removeEventListener('hashchange', this.moved);
    clearTimeout(this.timer);
  }
  load = async (quiet = false) => {
    clearTimeout(this.timer);
    try {
      const lib = await call('GET', '/api/library', undefined, quiet);
      this.setState({ lib, err: '' });
      const busy = lib.files.some((f) => f.state === 'checking' || (f.state === 'part' && f.way !== 'upload')) || lib.builds.some((b) => b.state === 'running');
      if (busy) this.timer = window.setTimeout(() => void this.load(true), 4000);
    } catch (e) {
      this.setState({ err: why(e) });
    }
  };
  render() {
    const { lib, err, at, id } = this.state,
      v = this.common() as unknown as ShellVals,
      p = lib?.products.find((x) => x.key === at);
    const reload = () => void this.load(true);
    const view: LibView = at === 'apps' || at === 'sets' ? at : 'distros',
      top = !at || at === 'apps' || at === 'sets', // 2.7b: the pages of the tabs
      home = p && lib && !lib.distros.includes(p.group) ? '#Library/apps' : '#Library';
    const title =
      at === 'upload'
        ? 'Upload'
        : at === 'fetch'
          ? 'Fetch from a project site'
          : at === 'copy'
            ? 'Copy from Prism Central'
            : at === 'oracle-files'
              ? 'Fetch from Oracle'
              : at === 'nutanix-link'
                ? 'Fetch with a link of Nutanix'
                : at === 'send'
                  ? 'Send images to Prism Central'
                  : at === 'inbox'
                    ? 'Take a file brought with scp'
                    : at === 'prism'
                      ? 'Add to Prism Central'
                      : at === 'images' && id === 'load'
                        ? 'Load an NKP version'
                        : p
                          ? p.label
                          : 'Software library';
    return (
      <Shell area="user" page="Library" v={v}>
        <div className="grow border-box col gap-18 min-0" style={{ padding: '28px' }}>
          <div>
            {!top && (at !== 'images' || id) ? (
              <a href={at === 'images' && id ? '#Library/images' : at === 'oracle-files' ? '#Library/apps' : home} className="fs-14">
                {at === 'images' && id
                  ? 'Software library, Container images'
                  : at === 'oracle-files'
                    ? 'Software library, Applications'
                    : p
                      ? `Software library, ${home === '#Library' ? 'Distributions' : 'Applications'}`
                      : 'Software library'}
              </a>
            ) : null}
            <div className="row middle gap-12">
              {p ? <AppIcon of={p.key} name={p.label} size={44} /> : null}
              <h1 className="h1">{title}</h1>
            </div>
          </div>
          {err ? (
            <p role="alert" style={ALERT}>
              {err}
            </p>
          ) : null}
          {!lib ? (
            err ? null : (
              <p className="muted">Reading…</p>
            )
          ) : top ? (
            <>
              <LibTabs on={view} images={!!lib.images} sets={lib.sets.length > 0} />
              <Products lib={lib} view={view} onDone={reload} />
            </>
          ) : at === 'images' ? (
            <Images at={id} sets={!!lib.sets.length} />
          ) : at === 'upload' ? (
            <Upload lib={lib} onDone={reload} />
          ) : at === 'fetch' ? (
            <Fetch lib={lib} first={id} onDone={reload} />
          ) : at === 'oracle-files' ? (
            <FromOracle onDone={reload} />
          ) : at === 'nutanix-link' ? (
            <FromNutanix onDone={reload} />
          ) : at === 'send' ? (
            <SendImages lib={lib} onDone={reload} />
          ) : at === 'inbox' ? (
            <Inbox lib={lib} onDone={reload} />
          ) : at === 'copy' ? (
            <CopyIn lib={lib} onDone={reload} />
          ) : at === 'prism' ? (
            <ToPrism file={lib.files.find((f) => f.id === id)} onDone={reload} />
          ) : p ? (
            <Product lib={lib} p={p} onDone={reload} />
          ) : (
            <p className="muted">This product is not in your library.</p>
          )}
        </div>
      </Shell>
    );
  }
}

// ---------- the products (sample 1)

function Meter({ part, label }: { part: number; label: string }) {
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuenow={Math.round(part * 100)}
      aria-valuemin={0}
      aria-valuemax={100}
      style={{ height: 10, borderRadius: 6, background: 'var(--soft)', overflow: 'hidden' }}
    >
      <div style={{ height: '100%', width: `${Math.min(100, part * 100)}%`, background: 'var(--accent)' }} />
    </div>
  );
}

function Products({ lib, view, onDone }: { lib: Lib; view: LibView; onDone: () => void }) {
  const [q, setQ] = useState(''),
    [g, setG] = useState('all');
  const d = lib.disk,
    used = d.total ? 1 - (d.free || 0) / d.total : 0,
    late = used * 100 >= lib.warn,
    text = q.trim().toLowerCase();
  const kept = lib.files.filter((f) => f.state === 'kept'),
    found = text ? lib.files.filter((f) => [f.name, f.version, f.patch, f.release, f.kind].join(' ').toLowerCase().includes(text)) : [];
  const all = Object.entries(lib.groups).filter(([k]) => lib.distros.includes(k) === (view === 'distros') && lib.products.some((p) => p.group === k)),
    groups = all.filter(([k]) => g === 'all' || g === k || !all.some(([x]) => x === g));
  return (
    <>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        Vendor files, sources, ISOs and disk images. A file is kept only once its SHA-256 is right. No download is public: each one goes through a link that ends.
      </p>
      {!d.ok ? (
        <p role="alert" style={ALERT}>
          {d.why}
        </p>
      ) : null}
      <div className="row wrap middle gap-12">
        <input
          aria-label="Search"
          placeholder="Search a name, a version or a patch number"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="field"
          style={{ flex: '1 1 280px', width: 'auto' }}
          data-lpignore="true"
        />
        {lib.manage ? (
          <>
            <a href="#Library/upload" className="btn main">
              Upload
            </a>
            <a href="#Library/inbox" className="btn">
              Take a file brought with scp
            </a>
            <a href="#Library/fetch" className="btn">
              Fetch from a project site
            </a>
            <a href="#Library/send" className="btn">
              Send images to Prism Central
            </a>
            <a href="#Library/copy" className="btn">
              Copy from Prism Central
            </a>
          </>
        ) : null}
      </div>
      <div className="row wrap middle between gap-12">
        <div role="group" aria-label="Family" style={{ ...SEG, display: view === 'sets' || text ? 'none' : SEG.display }}>
          {[['all', 'All families'], ...all].map(([k, l]) => (
            <button key={k} type="button" aria-pressed={g === k} onClick={() => setG(k)} style={SEGB(g === k)}>
              {l}
            </button>
          ))}
        </div>
        {d.total ? (
          <div style={{ flex: '0 1 340px' }}>
            <p className="m-0 fs-14" style={late ? { color: '#7a0f15', fontWeight: 650 } : undefined}>
              {size(d.used || 0)} used of {size(d.total)}, {size(d.free || 0)} free
              {late ? ': make room, or give it a bigger disk' : ''}
            </p>
            <Meter part={used} label="Disk of the library" />
          </div>
        ) : null}
      </div>
      {text ? (
        found.length ? (
          <Files files={found} lib={lib} onDone={() => undefined} plain />
        ) : (
          <p className="muted">Nothing has this name or this number.</p>
        )
      ) : view === 'sets' ? (
        <Sets lib={lib} />
      ) : view === 'distros' ? (
        <Distros lib={lib} groups={groups} />
      ) : (
        <>
          {groups.map(([k, l]) => (
            <section key={k} aria-label={l} className="col gap-10">
              <h2 className="h2">{l}</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: 14 }}>
                {lib.products
                  .filter((p) => p.group === k)
                  .sort(byLabel)
                  .map((p) => {
                    const mine = kept.filter((f) => f.product === p.key),
                      versions = [...new Set(mine.map((f) => f.version))].sort((a, b) => b.localeCompare(a, undefined, { numeric: true })).slice(0, 4);
                    return (
                      <a key={p.key} href={'#Library/' + p.key} className="card" style={{ gap: 6, padding: '16px 18px', textDecoration: 'none', color: 'inherit' }}>
                        <span className="row middle gap-10">
                          <AppIcon of={p.key} name={p.label} size={34} />
                          <b className="grow" style={{ fontSize: 17 }}>
                            {p.label}
                          </b>
                          <b style={{ fontSize: 20, color: mine.length ? 'var(--accent)' : 'var(--muted)' }}>{mine.length}</b>
                        </span>
                        <span className="muted fs-14">{versions.length ? versions.join(', ') : p.about}</span>
                        <span className="fs-14">
                          {mine.length ? size(mine.reduce((a, f) => a + f.size, 0)) + ' ' : ''}
                          <Who p={p} />
                        </span>
                      </a>
                    );
                  })}
              </div>
            </section>
          ))}
          {lib.manage ? <AddApp lib={lib} onDone={onDone} /> : null}
        </>
      )}
    </>
  );
}

export const Who = ({ p }: { p: LibProduct }) =>
  p.who.includes('*') ? <span style={GREEN}>Everyone with the menu</span> : <span style={AMBER}>{p.who.length ? p.who.join(', ') : 'Who manages the library'}</span>;

function Sets({ lib }: { lib: Lib }) {
  const last = (kit: string, sys: string) => lib.builds.find((b) => b.kit === kit && b.system === sys);
  const systems = lib.sets[0].systems;
  return (
    <section aria-label="Build sets" className="col gap-10">
      <h2 className="h2">Build sets</h2>
      <p className="muted m-0 fs-14">What a golden image is built from, on one VM. Listed: in the release notes of NDB {lib.ndb}. It warns, it never blocks.</p>
      <div style={{ overflowX: 'auto', border: '1px solid var(--line)', borderRadius: 16 }}>
        <table aria-label="Build sets" style={{ ...TABLE, minWidth: 760 }}>
          <thead>
            <tr>
              {['Set', 'What it holds', ...systems.map((y) => y.label)].map((h) => (
                <th key={h} scope="col" className="muted w-500" style={TH}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {lib.sets.map((k) => (
              <tr key={k.key} style={{ borderTop: '1px solid var(--line)' }}>
                <td style={TD}>
                  <b>{k.key}</b>
                  <small className="block muted">Profile {k.profile}</small>
                </td>
                <td style={TD}>
                  {k.holds}
                  <small className="block muted">{k.note}</small>
                </td>
                {k.systems.map((y) => {
                  const b = last(k.key, y.key);
                  return (
                    <td key={y.key} style={TD}>
                      <a href={`#LibraryBuild/${k.key}/${y.key}`} aria-label={`${k.key} on ${y.label}`}>
                        Open
                      </a>{' '}
                      <span style={y.listed ? GREEN : AMBER}>{y.listed ? 'Listed' : 'Not listed'}</span>
                      <small className="block muted">
                        {y.ver}
                        {', '}
                        {b ? (
                          <a href={`#LibraryBuild/run/${b.id}`}>
                            {b.state === 'good' ? `built ${day(b.at)}` : b.state === 'running' ? 'building now' : `${b.state === 'failed' ? 'failed' : 'stopped'} ${day(b.at)}`}
                          </a>
                        ) : y.listed ? (
                          'never built'
                        ) : (
                          y.says
                        )}
                      </small>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

// ---------- the files of a product (sample 2)

function Product({ lib, p, onDone }: { lib: Lib; p: LibProduct; onDone: () => void }) {
  const mine = lib.files.filter((f) => f.product === p.key),
    list = (f: LibFile) => f.state !== 'retired';
  return (
    <>
      <p className="muted m-0">
        {p.about}. <Who p={p} />
      </p>
      {lib.manage ? (
        <div className="row wrap gap-10">
          <a href="#Library/upload" className="btn">
            Upload
          </a>
          {p.fetch.length ? (
            <a href={'#Library/fetch/' + p.key} className="btn">
              Fetch from its site
            </a>
          ) : null}
          {p.key === 'oracle' || p.key === 'oraclegrid' ? (
            <a href="#Library/oracle-files" className="btn">
              Fetch from Oracle
            </a>
          ) : null}
          {p.key === 'nkp' ? (
            <a href="#Library/nutanix-link" className="btn">
              Fetch with a link of Nutanix
            </a>
          ) : null}
          {p.own && !mine.some((f) => f.state !== 'refused') ? <DropApp p={p} onDone={onDone} /> : null}
        </div>
      ) : null}
      {mine.some(list) ? <Files files={mine.filter(list)} lib={lib} onDone={onDone} /> : <p className="muted">No file here yet.</p>}
      {mine.some((f) => !list(f)) ? (
        <details>
          <summary className="w-600" style={{ minHeight: 40, cursor: 'pointer' }}>
            Retired: hidden from the others, kept for what uses it ({mine.filter((f) => !list(f)).length})
          </summary>
          <Files files={mine.filter((f) => !list(f))} lib={lib} onDone={onDone} />
        </details>
      ) : null}
    </>
  );
}

function Files({ files, lib, onDone, plain }: { files: LibFile[]; lib: Lib; onDone: () => void; plain?: boolean }) {
  return (
    <div className="col gap-12">
      {files.map((f) => (
        <One key={f.id} f={f} lib={lib} onDone={onDone} plain={plain} />
      ))}
    </div>
  );
}

function State({ f }: { f: LibFile }) {
  if (f.state === 'checking') return <span style={BLUE}>Computing its SHA-256…</span>;
  if (f.state === 'part') return <span style={BLUE}>{f.way === 'upload' ? `${f.have || 0} of ${f.parts} parts` : 'Coming in…'}</span>;
  if (f.state === 'refused') return <span style={RED}>Refused, nothing kept</span>;
  if (f.missing) return <span style={RED}>Not here</span>;
  return f.first ? <span style={AMBER}>As first seen</span> : <span style={GREEN}>SHA-256 right</span>;
}

function One({ f, lib, onDone, plain }: { f: LibFile; lib: Lib; onDone: () => void; plain?: boolean }) {
  const [err, setErr] = useState(''),
    [got, setGot] = useState<{ url: string; until: string; curl: string; cloudinit: string } | null>(null),
    [ask, setAsk] = useState('');
  const p = lib.products.find((x) => x.key === f.product),
    ready = f.state === 'kept' || f.state === 'retired';
  const run = async (what: () => Promise<unknown>) => {
    setErr('');
    try {
      await what();
      onDone();
    } catch (e) {
      setErr(why(e));
    }
  };
  const act = (w: 'retire' | 'delete', form: Record<string, unknown> = {}) =>
    run(() => (w === 'retire' ? call('POST', `/api/library/files/${f.id}/retire`, { form }) : call('POST', `/api/library/files/${f.id}/delete`, { form })));
  const link = async (down: boolean) => {
    setErr('');
    setAsk('');
    try {
      const r = await call('POST', `/api/library/files/${f.id}/link`, { form: down ? { hours: 1 } : {} });
      if (down) location.assign(new URL(r.url).pathname);
      else setGot(r);
    } catch (e) {
      setErr(why(e));
    }
  };
  const start = (w: string) => (p?.note ? setAsk(w) : void link(w === 'down'));
  return (
    <article aria-label={f.name} className="card" style={{ padding: '16px 18px', gap: 10 }}>
      <div className="row wrap between gap-10">
        <div className="min-0" style={{ flex: '1 1 300px' }}>
          <b style={{ wordBreak: 'break-word' }}>{f.name}</b>
          <p className="muted fs-14 m-0">
            {[plain ? p?.label : '', f.version, f.release, f.kind, f.patch ? 'patch ' + f.patch : '', f.platform, f.size ? size(f.size) : '', `${who(f.by)}, ${day(f.at)}`].filter(Boolean).join(' · ')}
          </p>
          {f.sha && ready ? (
            <p className="mono muted m-0" style={{ fontSize: 12, wordBreak: 'break-all' }}>
              {f.sha}
              {f.sum ? <span style={{ fontFamily: 'inherit' }}> · {f.sum}</span> : null}
            </p>
          ) : null}
          {f.why ? (
            <p className="m-0 fs-14" style={{ color: '#7a0f15' }}>
              {f.why}
            </p>
          ) : null}
          {f.missing ? (
            <p className="m-0 fs-14" style={{ color: '#7a0f15' }}>
              {f.missing}
            </p>
          ) : null}
          {f.on.length ? <p className="m-0 fs-14">On {f.on.map((o) => `${o.pc} as ${o.name}`).join(', ')}</p> : null}
          {f.used?.length ? <p className="m-0 fs-14 muted">Used by {f.used.join('; ')}</p> : null}
        </div>
        <State f={f} />
      </div>
      {f.ask ? (
        <div className="row wrap middle gap-10" style={LOOK}>
          <span className="grow">{f.ask.name} asks to delete this file. Another person who manages the library approves.</span>
          {f.ask.by !== me() ? (
            <button type="button" className="btn danger" onClick={() => void act('delete')}>
              Approve and delete
            </button>
          ) : null}
          <button type="button" className="btn" onClick={() => void act('delete', { no: true })}>
            Keep it
          </button>
        </div>
      ) : null}
      {ask ? (
        <div className="row wrap middle gap-10" style={LOOK}>
          <span className="grow">{p?.note}</span>
          <button type="button" className="btn main" onClick={() => void link(ask === 'down')}>
            I agree
          </button>
          <button type="button" className="btn" onClick={() => setAsk('')}>
            Cancel
          </button>
        </div>
      ) : null}
      {got ? (
        <div className="col gap-8">
          <p className="m-0 fs-14">
            For this file only, until <b>{day(got.until)}</b>. On a VM:
          </p>
          <pre style={CODE}>{got.curl}</pre>
          <p className="m-0 fs-14">Under runcmd of a cloud-init file:</p>
          <pre style={CODE}>{got.cloudinit}</pre>
          <div className="row wrap gap-10">
            <Copy text={got.curl} label="Copy the command" />
            <Copy text={got.cloudinit} label="Copy the cloud-init line" />
          </div>
        </div>
      ) : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <div className="row wrap gap-10">
        {ready && !f.missing ? (
          <>
            <button type="button" className="btn" onClick={() => start('down')}>
              Download
            </button>
            <button type="button" className="btn" onClick={() => start('link')}>
              Link for a VM
            </button>
            {lib.manage && f.image && f.state === 'kept' ? (
              <a href={'#Library/prism/' + f.id} className="btn">
                Add to Prism Central
              </a>
            ) : null}
          </>
        ) : null}
        {lib.manage && !plain ? (
          <>
            {f.state === 'kept' ? (
              <button type="button" className="btn" onClick={() => void act('retire', { on: true })}>
                Retire
              </button>
            ) : null}
            {f.state === 'retired' ? (
              <button type="button" className="btn" onClick={() => void act('retire', { on: false })}>
                Bring it back
              </button>
            ) : null}
            {f.state === 'part' && f.way === 'upload' ? (
              <a href="#Library/upload" className="btn">
                Go on with this upload
              </a>
            ) : null}
            {f.state === 'refused' || (f.state === 'part' && f.way === 'upload') ? (
              <button type="button" className="btn" onClick={() => void act('delete')}>
                Remove
              </button>
            ) : null}
            {f.state === 'retired' && !f.ask ? (
              <button type="button" className="btn danger" onClick={() => void act('delete')}>
                Ask to delete
              </button>
            ) : null}
          </>
        ) : null}
      </div>
    </article>
  );
}

export function Copy({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className="btn"
      onClick={() => {
        void navigator.clipboard.writeText(text).then(() => {
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        });
      }}
    >
      {done ? 'Copied' : label}
    </button>
  );
}

type Field = ReactElement<{ id?: string; 'aria-describedby'?: string }>;
export function F({ label, note, children, wide }: { label: string; note?: ReactNode; children: Field; wide?: boolean }) {
  const id = useId();
  return (
    <div className="col gap-6 field-box" style={{ flex: wide ? '1 1 100%' : '1 1 210px', minWidth: 0 }}>
      <label htmlFor={id} className="w-500">
        {label}
      </label>
      {cloneElement(children, { id, 'aria-describedby': note ? `${id}n` : undefined })}
      {note ? (
        <small id={`${id}n`} className="muted">
          {note}
        </small>
      ) : null}
    </div>
  );
}

// ---------- upload (sample 3)

type Up = { product: string; version: string; kind: string; platform: string; release: string; patch: string; sha: string; sum: string };
const NEW = '+new';
const EMPTY: Up = { product: '', version: '', kind: '', platform: '', release: '', patch: '', sha: '', sum: '' };

function Upload({ lib, onDone }: { lib: Lib; onDone: () => void }) {
  const [file, setFile] = useState<File | null>(null),
    [f, setF] = useState<Up>(EMPTY),
    [read, setRead] = useState(false),
    [done, setDone] = useState(-1),
    [total, setTotal] = useState(0),
    [err, setErr] = useState(''),
    [last, setLast] = useState(''),
    [own, setOwn] = useState({ label: '', family: '' }); // 2.7b: an application that is not in the list
  const stop = useRef(false),
    p = lib.products.find((x) => x.key === f.product),
    going = done >= 0,
    put = (x: Partial<Up>) => setF({ ...f, ...x });
  useEffect(
    () => () => {
      stop.current = true;
    },
    [],
  );
  const mine = lib.files.find((x) => x.id === last);
  const pick = async (x: File | null) => {
    setFile(x);
    setErr('');
    setLast('');
    if (!x) return;
    try {
      const g = await call('POST', '/api/library/guess', { form: { name: x.name } });
      const cut = lib.files.find((y) => y.name === x.name && y.size === x.size && y.state === 'part' && y.way === 'upload');
      setF({ ...EMPTY, product: g.product, version: cut?.version || g.version, kind: g.kind, platform: g.platform, patch: g.patch, sha: cut?.sha || '', release: cut?.release || '' });
      setRead(true);
    } catch (e) {
      setErr(why(e));
    }
  };
  const send = async () => {
    if (!file) return setErr('Choose the file.');
    setErr('');
    stop.current = false;
    try {
      let product = f.product;
      if (product === NEW) {
        product = (await call('POST', '/api/library/apps', { form: own })).key;
        setF({ ...f, product }); // it exists now, whatever comes next
        onDone();
      }
      const b = await call('POST', '/api/library/files', { form: { ...f, product, sha: f.sha.replace(/\s/g, ''), name: file.name, size: file.size, sum: 'typed by who uploaded it' } });
      setLast(b.id);
      setTotal(b.parts);
      const todo = Array.from({ length: b.parts }, (_, i) => i).filter((i) => !b.have.includes(i));
      let n = b.have.length;
      setDone(n);
      const one = async (i: number) => {
        for (let t = 0; ; t++) {
          if (stop.current) throw Error('Stopped. Choose the same file again to go on from there.');
          const d = new FormData();
          d.append('part', file.slice(i * b.part, (i + 1) * b.part), 'part');
          try {
            await call('POST', `/api/library/files/${b.id}/parts/${i}`, d);
            break;
          } catch (e) {
            if (t >= 5 || (e as { status?: number }).status) throw e;
            await new Promise((r) => setTimeout(r, 2000 * (t + 1))); // the network went away for a moment
          }
        }
        setDone(++n);
      };
      const work = async () => {
        while (todo.length) await one(todo.shift() as number);
      };
      await Promise.all([work(), work(), work()]);
      await call('POST', `/api/library/files/${b.id}/done`);
      setDone(-1);
      setFile(null);
      setRead(false);
      setF(EMPTY);
    } catch (e) {
      setErr(why(e));
      setDone(-1);
    }
    onDone();
  };
  return (
    <div className="col gap-18" style={{ maxWidth: 860 }}>
      <p className="muted m-0">
        A file goes in parts of 16 MB. Close this page and come back with the same file: it goes on from where it was. Its SHA-256 is compared at the end: another one, and nothing is kept.
      </p>
      <section className="card" aria-label="The file">
        <h2 className="h2">The file</h2>
        <input type="file" aria-label="The file" disabled={going} onChange={(e) => void pick(e.target.files?.[0] || null)} />
        {file ? (
          <p className="m-0">
            <b style={{ wordBreak: 'break-word' }}>{file.name}</b> · {size(file.size)}
          </p>
        ) : null}
        {going ? (
          <>
            <Meter part={total ? done / total : 0} label="Upload" />
            <div className="row middle between gap-10">
              <span role="status">
                {total ? Math.round((done / total) * 100) : 0} %, {done} of {total} parts ({size(Math.min(done * 16 * MB, file?.size || 0))})
              </span>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  stop.current = true;
                }}
              >
                Stop
              </button>
            </div>
          </>
        ) : null}
      </section>
      {read ? (
        <section className="card" aria-label="What it is">
          <h2 className="h2">What it is</h2>
          <p className="muted m-0 fs-14">Read from its name. Correct what is wrong.</p>
          <div className="row wrap gap-14">
            <F label="Product">
              <select className="field" value={f.product} onChange={(e) => put({ product: e.target.value, kind: lib.products.find((x) => x.key === e.target.value)?.kinds[0] || f.kind || 'File' })}>
                {[...lib.products].sort(byLabel).map((x) => (
                  <option key={x.key} value={x.key}>
                    {x.label}
                  </option>
                ))}
                <option value={NEW}>Not in the list: add it</option>
              </select>
            </F>
            {f.product === NEW ? (
              <>
                <F label="Its name">
                  <input className="field" value={own.label} placeholder="HYCU" onChange={(e) => setOwn({ ...own, label: e.target.value })} data-lpignore="true" />
                </F>
                <F label="Its family" note="One of the list, or a new one, such as Backup.">
                  <input className="field" list="lib-families" value={own.family} onChange={(e) => setOwn({ ...own, family: e.target.value })} data-lpignore="true" />
                </F>
                <Families lib={lib} />
              </>
            ) : null}
            <F label="Version">
              <input className="field" value={f.version} onChange={(e) => put({ version: e.target.value })} data-lpignore="true" />
            </F>
            <F label="Kind">
              <select className="field" value={f.kind} onChange={(e) => put({ kind: e.target.value })}>
                {[...new Set([...(p?.kinds || []), f.kind].filter(Boolean))].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </F>
            <F label="Patch number (if it has one)" note="A number, such as 36866578. Not the SHA-256: its field is the last one.">
              <input
                className="field"
                value={f.patch}
                onChange={(e) => {
                  const v = e.target.value.replace(/\s/g, '');
                  // 2.7e: a SHA-256 pasted here goes to its own field
                  if (/^[0-9a-fA-F]{64}$/.test(v)) put({ patch: '', sha: v.toLowerCase() });
                  else put({ patch: e.target.value });
                }}
                data-lpignore="true"
              />
            </F>
            <F label="Platform (if it has one)">
              <input className="field" value={f.platform} onChange={(e) => put({ platform: e.target.value })} data-lpignore="true" />
            </F>
            <F label="Release (if it has one)" note="Such as 19.33. Shown in the list.">
              <input className="field" value={f.release} onChange={(e) => put({ release: e.target.value })} data-lpignore="true" />
            </F>
            <F label="SHA-256 from its vendor" note="Paste it from the page where you downloaded the file, not from the file itself." wide>
              <input className="field mono" value={f.sha} onChange={(e) => put({ sha: e.target.value })} data-lpignore="true" />
            </F>
          </div>
          <div>
            <button type="button" className="btn main" disabled={going || (f.product === NEW && !(own.label.trim() && own.family.trim()))} onClick={() => void send()}>
              {going ? 'Sending…' : 'Upload it'}
            </button>
          </div>
        </section>
      ) : null}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {mine && !going ? <Files files={[mine]} lib={lib} onDone={onDone} plain /> : null}
    </div>
  );
}

// ---------- the project sites

// 2.6j (Jerem, 22 December 2026, 19:06): "major versions available AND supported by ndb then choose the minor version"
const NDBSAYS = { '': '', yes: 'NDB lists it', no: 'not listed by NDB', major: 'NDB lists its major version', ask: 'see the release notes of NDB' };
function Versions({ p, what, onPick }: { p?: LibProduct; what: string; onPick: (v: string) => void }) {
  const [all, setAll] = useState<LibVersions | null>(null),
    [err, setErr] = useState(''),
    [typed, setTyped] = useState(false),
    [m, setM] = useState(''),
    [v, setV] = useState('');
  const put = (x: string) => {
    setV(x);
    onPick(x);
  };
  useEffect(() => {
    let here = true;
    onPick('');
    if (p)
      call('GET', `/api/library/versions/${p.key}?what=${encodeURIComponent(what)}`)
        .then((r) => {
          if (!here) return;
          setAll(r);
          setM(r.majors[0]?.v || '');
          setV(r.majors[0]?.best || '');
          onPick(r.majors[0]?.best || '');
          setTyped(!r.majors.length);
        })
        .catch((e: unknown) => {
          if (!here) return;
          setErr(why(e));
          setTyped(true);
        });
    return () => {
      here = false;
    };
  }, []);
  const major = all?.majors.find((x) => x.v === m),
    minor = major?.minors.find((x) => x.v === v);
  if (!all && !err)
    return (
      <p className="muted m-0" role="status">
        Reading the versions of {p?.label} on its site…
      </p>
    );
  return (
    <div className="col gap-10">
      <div className="row wrap gap-14">
        {typed ? (
          <F label="Version" note={p?.like ? `The full version, such as ${p.like}` : undefined}>
            <input className="field" value={v} data-lpignore="true" onChange={(e) => put(e.target.value.trim())} />
          </F>
        ) : (
          <>
            <F label="Major version">
              <select
                className="field"
                value={m}
                onChange={(e) => {
                  setM(e.target.value);
                  put(all?.majors.find((x) => x.v === e.target.value)?.best || '');
                }}
              >
                {(all?.majors || []).map((x) => (
                  <option key={x.v} value={x.v}>
                    {x.v}
                    {all?.ndb && x.minors.some((y) => y.ndb)
                      ? x.listed
                        ? `, listed by NDB ${all.ndb}`
                        : x.minors.some((y) => y.ndb === 'ask')
                          ? ', see the release notes of NDB'
                          : ', not listed by NDB'
                      : ''}
                  </option>
                ))}
              </select>
            </F>
            <F label="Version">
              <select className="field" value={v} onChange={(e) => put(e.target.value)}>
                {(major?.minors || []).map((x, i) => (
                  <option key={x.v} value={x.v}>
                    {[x.v, i ? '' : 'newest', NDBSAYS[x.ndb], x.set.length ? 'build set' : ''].filter(Boolean).join(', ')}
                  </option>
                ))}
              </select>
            </F>
          </>
        )}
      </div>
      {!typed && minor ? (
        <p className="m-0 fs-14" role="status">
          {minor.ndb === '' ? null : minor.ndb === 'yes' || minor.ndb === 'major' ? (
            <>
              <span style={GREEN}>{minor.ndb === 'yes' ? `Listed by NDB ${all?.ndb}` : `NDB ${all?.ndb} lists ${major?.v}`}</span>{' '}
              {minor.on.length ? minor.on.filter((x) => x !== 'yes').join('; ') : major?.tested ? `Nutanix names versions up to ${major.tested}` : null}
            </>
          ) : (
            <span style={AMBER}>{minor.ndb === 'ask' ? `See the release notes of NDB ${all?.ndb}` : `Not listed by NDB ${all?.ndb}`}</span>
          )}
          {minor.set.length ? <span className="block muted">The build sets use it: {minor.set.join(', ')}.</span> : null}
        </p>
      ) : null}
      {all?.note ? <p className="m-0 fs-14 muted">{all.note}</p> : null}
      {all?.err || err ? (
        <p className="m-0" style={LOOK}>
          {all?.err || err}
          {all?.majors.length ? ' These are the ones IT Factory knows.' : ''}
        </p>
      ) : null}
      {all?.majors.length ? (
        <div>
          <button type="button" className="btn" onClick={() => setTyped(!typed)}>
            {typed ? 'Choose in the list' : 'Type another version'}
          </button>
        </div>
      ) : null}
    </div>
  );
}

function Fetch({ lib, first, onDone }: { lib: Lib; first: string; onDone: () => void }) {
  const some = lib.products.filter((p) => p.fetch.length).sort(byLabel);
  const [key, setKey] = useState(first || some[0]?.key || ''),
    [what, setWhat] = useState(''),
    [version, setVersion] = useState(''),
    [sha, setSha] = useState(''),
    [a, setA] = useState<{ url: string; sums: string; proxy: string } | null>(null),
    [err, setErr] = useState(''),
    [sent, setSent] = useState('');
  const p = some.find((x) => x.key === key);
  const form = { product: key, what: what || p?.fetch[0] || '', version };
  const look = async () => {
    setErr('');
    setSent('');
    setA(null);
    try {
      setA(await call('POST', '/api/library/address', { form }));
    } catch (e) {
      setErr(why(e));
    }
  };
  const send = async () => {
    setErr('');
    try {
      await call('POST', '/api/library/fetch', { form: { ...form, sha: sha.trim() } });
      setSent(`${p?.label} ${version}`);
      setA(null);
      setSha('');
    } catch (e) {
      setErr(why(e));
    }
    onDone();
  };
  const now = lib.files.filter((f) => f.way === 'fetch' && f.product === key).slice(0, 4);
  return (
    <div className="col gap-18" style={{ maxWidth: 860 }}>
      <p className="muted m-0">
        Only from the site of the project: the list of its versions when you choose a product, the file when you press Fetch. Vendor files (Oracle, SQL Server, Windows, VirtIO) are uploaded.
      </p>
      <section className="card" aria-label="What to fetch">
        <div className="row wrap gap-14">
          <F label="Product">
            <select
              className="field"
              value={key}
              onChange={(e) => {
                setKey(e.target.value);
                setWhat('');
                setA(null);
              }}
            >
              {some.map((x) => (
                <option key={x.key} value={x.key}>
                  {x.label}
                </option>
              ))}
            </select>
          </F>
          {p && p.fetch.length > 1 ? (
            <F label="File">
              <select
                className="field"
                value={form.what}
                onChange={(e) => {
                  setWhat(e.target.value);
                  setA(null);
                }}
              >
                {p.fetch.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </F>
          ) : null}
        </div>
        <Versions
          key={`${key}/${form.what}`}
          p={p}
          what={form.what}
          onPick={(v) => {
            setVersion(v);
            setA(null);
          }}
        />
        <div>
          <button type="button" className={a ? 'btn' : 'btn main'} onClick={() => void look()}>
            Show its address
          </button>
        </div>
        {a ? (
          <>
            <table aria-label="What will be called" style={TABLE}>
              <tbody>
                {[
                  [
                    'The file',
                    a.url.startsWith('pypi:') ? 'pypi.org, then files.pythonhosted.org' : a.url.startsWith('oracle:') ? `${a.url.slice(7)}, the newest build of Oracle: yum.oracle.com` : a.url,
                  ],
                  ['Its SHA-256', a.sums === 'pypi' ? 'published on pypi.org' : a.sums || 'This project publishes none'],
                  ['Through', a.proxy || 'no proxy: straight from this server'],
                ].map(([k, v]) => (
                  <tr key={k} style={{ borderTop: '1px solid var(--line)' }}>
                    <th scope="row" style={TH}>
                      {k}
                    </th>
                    <td style={{ ...TD, wordBreak: 'break-all' }}>{v}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {a.sums ? null : (
              <F label="SHA-256, if you have it from another place" note="Left empty, the file is kept as first seen, and the list says so." wide>
                <input className="field mono" value={sha} onChange={(e) => setSha(e.target.value)} data-lpignore="true" />
              </F>
            )}
            <div>
              <button type="button" className="btn main" onClick={() => void send()}>
                Fetch
              </button>
            </div>
          </>
        ) : null}
        {sent ? <p role="status" className="m-0">{`${sent} is on its way. You can close this page.`}</p> : null}
        {err ? (
          <p role="alert" style={ALERT}>
            {err}
          </p>
        ) : null}
      </section>
      {now.length ? <Files files={now} lib={lib} onDone={onDone} /> : null}
    </div>
  );
}

// ---------- Prism Central (sample 5)

type There = { clusters: { id: string; name: string }[]; images: { id: string; name: string; iso: boolean; size: number; sha: string }[] };

function usePrism() {
  const [pcs, setPcs] = useState<{ id: string; name: string }[] | null>(null),
    [pc, setPc] = useState(''),
    [there, setThere] = useState<There | null>(null),
    [err, setErr] = useState('');
  useEffect(() => {
    call('GET', '/api/library/prisms')
      .then((r) => {
        setPcs(r.prisms);
        if (r.prisms.length === 1) setPc(r.prisms[0].id);
      })
      .catch((e: unknown) => setErr(why(e)));
  }, []);
  useEffect(() => {
    setThere(null);
    if (!pc) return;
    setErr('');
    call('GET', `/api/library/prisms/${pc}`)
      .then(setThere)
      .catch((e: unknown) => setErr(why(e)));
  }, [pc]);
  const box = (
    <F label="Prism Central" note={pcs && !pcs.length ? 'None has an address for its readings yet (Components, Edit).' : ''}>
      <select className="field" value={pc} onChange={(e) => setPc(e.target.value)}>
        <option value="">Choose</option>
        {(pcs || []).map((x) => (
          <option key={x.id} value={x.id}>
            {x.name}
          </option>
        ))}
      </select>
    </F>
  );
  return { pc, name: pcs?.find((x) => x.id === pc)?.name || '', there, err, setErr, box };
}

function ToPrism({ file, onDone }: { file?: LibFile; onDone: () => void }) {
  const { pc, name: pcName, there, err, setErr, box } = usePrism();
  const [name, setName] = useState(file ? file.name.replace(/\.(iso|qcow2|img|raw|vmdk)$/i, '') : ''),
    [on, setOn] = useState<string[]>([]),
    [desc, setDesc] = useState(''),
    [sent, setSent] = useState(false);
  if (!file) return <p className="muted">This file is not in the library.</p>;
  const taken = !!there && there.images.some((i) => i.name.toLowerCase() === name.trim().toLowerCase()),
    clusters = (there?.clusters || []).filter((c) => on.includes(c.id)).map((c) => c.name);
  const run = async () => {
    setErr('');
    try {
      await call('POST', `/api/library/files/${file.id}/prism`, { form: { pc, name: name.trim(), clusters: on, description: desc } });
      setSent(true);
    } catch (e) {
      setErr(why(e));
    }
    onDone();
  };
  return (
    <div className="col gap-18" style={{ maxWidth: 860 }}>
      <p className="m-0">
        <b>{file.name}</b> · {size(file.size)} · {/\.iso$/i.test(file.name) ? 'ISO image' : 'disk image'}
      </p>
      <section className="card" aria-label="Where">
        <h2 className="h2">Where</h2>
        <div className="row wrap gap-14">
          {box}
          <F label="Name in Prism Central" note={taken ? 'An image has this name already.' : ''}>
            <input className="field" value={name} onChange={(e) => setName(e.target.value)} data-lpignore="true" />
          </F>
          <F label="Description" wide>
            <input className="field" value={desc} onChange={(e) => setDesc(e.target.value)} data-lpignore="true" />
          </F>
        </div>
        {pc && !there && !err ? <p className="muted m-0">Reading its clusters and its images…</p> : null}
        {there ? (
          <fieldset className="group">
            <legend className="w-500">On these clusters</legend>
            <div className="row wrap gap-14">
              {there.clusters.map((c) => (
                <label key={c.id} className="row middle gap-8" style={{ minHeight: 40 }}>
                  <input type="checkbox" className="check" checked={on.includes(c.id)} onChange={(e) => setOn(e.target.checked ? [...on, c.id] : on.filter((x) => x !== c.id))} />
                  {c.name}
                </label>
              ))}
            </div>
          </fieldset>
        ) : null}
      </section>
      <section className="card" aria-label="The steps, in order">
        <h2 className="h2">The steps, in order</h2>
        <ol className="m-0 col gap-8" style={{ paddingLeft: 20 }}>
          <li>IT Factory makes a link for this file only, valid 6 hours</li>
          <li>
            {pcName || 'Prism Central'} copies the file from that link, and compares its SHA-256 <code className="block mono fs-14">POST /api/vmm/v4.0/content/images</code>
          </li>
          <li>IT Factory follows its task to the end{clusters.length ? `. The image is on ${clusters.join(' and ')}` : ''}</li>
          <li>In Activity: who, when, where</li>
        </ol>
        <p className="muted m-0 fs-14">Prism Central must trust the certificate of IT Factory. Nothing is written there before you press Run it.</p>
        <div>
          <button type="button" className="btn main" disabled={sent || !there || taken || !on.length || !name.trim()} onClick={() => void run()}>
            Run it
          </button>
        </div>
        {sent ? <p role="status" className="m-0">{`${name} is being copied by ${pcName}. Its progress is in the tasks, at the top right.`}</p> : null}
        {err ? (
          <p role="alert" style={ALERT}>
            {err}
          </p>
        ) : null}
      </section>
    </div>
  );
}

function CopyIn({ lib, onDone }: { lib: Lib; onDone: () => void }) {
  const { pc, there, err, setErr, box } = usePrism();
  const [image, setImage] = useState(''),
    [product, setProduct] = useState('golden'),
    [version, setVersion] = useState(''),
    [sent, setSent] = useState('');
  const i = there?.images.find((x) => x.id === image),
    now = lib.files.filter((f) => f.way === 'prism').slice(0, 4);
  const run = async () => {
    setErr('');
    try {
      await call('POST', '/api/library/copy', { form: { pc, image, product, version } });
      setSent(i?.name || '');
    } catch (e) {
      setErr(why(e));
    }
    onDone();
  };
  return (
    <div className="col gap-18" style={{ maxWidth: 860 }}>
      <p className="muted m-0">An image made in one Prism Central comes into the library, to add it to another one later. Nothing is written in Prism Central.</p>
      <section className="card" aria-label="The image">
        <div className="row wrap gap-14">
          {box}
          <F label="Image">
            <select
              className="field"
              value={image}
              onChange={(e) => {
                setImage(e.target.value);
                setVersion(there?.images.find((x) => x.id === e.target.value)?.name.slice(0, 60) || '');
              }}
            >
              <option value="">{pc && !there && !err ? 'Reading…' : 'Choose'}</option>
              {(there?.images || []).map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name} ({x.iso ? 'ISO' : 'disk'}, {size(x.size)})
                </option>
              ))}
            </select>
          </F>
          <F label="Product">
            <select className="field" value={product} onChange={(e) => setProduct(e.target.value)}>
              {lib.products.map((x) => (
                <option key={x.key} value={x.key}>
                  {x.label}
                </option>
              ))}
            </select>
          </F>
          <F label="Version">
            <input className="field" value={version} onChange={(e) => setVersion(e.target.value)} data-lpignore="true" />
          </F>
        </div>
        <div>
          <button type="button" className="btn main" disabled={!image || !version.trim()} onClick={() => void run()}>
            Copy it into the library
          </button>
        </div>
        {sent ? <p role="status" className="m-0">{`${sent} is on its way. You can close this page.`}</p> : null}
        {err ? (
          <p role="alert" style={ALERT}>
            {err}
          </p>
        ) : null}
      </section>
      {now.length ? <Files files={now} lib={lib} onDone={onDone} /> : null}
    </div>
  );
}
