import { useEffect, useState } from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { call } from '../core/api';
import { AppIcon } from '../core/appicon';
import { accName } from '../core/accounts';
import { copyText } from '../core/browser';
import { host, type DevKind, type DevOne, type DevTool, type DevTools } from '../core/devops';
import { ALERT, AMBER, BLUE, GREEN, LOOK, RED, SEG, SEGB, TABLE, TD, TH, day, time, why } from '../core/library';
import { Base } from '../core/page';
import { S } from '../core/state';
import { copyPassword } from '../core/ways';
import { F } from './Library';
import { Groups } from './LibraryAdmin';

// 2.6j (Jerem, 22 December 2026, 18:38): "a devops tool box for solutions like awx or terraform or anyother devops tools". Samples 1 and 2.
// #DevOps: the tools. #DevOps/<id>: one tool. #DevOps/add and #DevOps/edit/<id>: its form, for who manages the menu.
type St = { all: DevTools | null; one: DevOne | null; err: string; at: string; id: string };
const here = (): { at: string; id: string } => {
  const [, at, id] = location.hash.slice(1).split('/').map(decodeURIComponent);
  return { at: at || '', id: id || '' };
};

export class DevOps extends Base<St> {
  state: St = { all: null, one: null, err: '', ...here() };
  timer = 0;
  renderVals() {
    return {};
  }
  moved = () => {
    if (!location.hash.startsWith('#DevOps')) return;
    this.setState({ ...here(), one: null, err: '' }, () => void this.load());
  };
  componentDidMount() {
    window.addEventListener('hashchange', this.moved);
    void this.load();
    this.timer = window.setInterval(() => document.visibilityState === 'visible' && !['add', 'edit'].includes(this.state.at) && void this.load(true), 60000);
  }
  componentWillUnmount() {
    window.removeEventListener('hashchange', this.moved);
    clearInterval(this.timer);
  }
  load = async (quiet = false) => {
    const { at, id } = here(),
      tool = at === 'edit' ? id : at === 'add' ? '' : at;
    try {
      const all = await call('GET', '/api/devops', undefined, quiet),
        one = tool ? await call('GET', `/api/devops/${tool}`, undefined, quiet) : null;
      if (here().at === at && here().id === id) this.setState({ all, one, err: '' });
    } catch (e) {
      if (!quiet) this.setState({ err: why(e) });
    }
  };
  render() {
    const { all, one, err, at } = this.state,
      v = this.common() as unknown as ShellVals;
    const title = at === 'add' ? 'Add a tool' : at === 'edit' ? `Change ${one?.name || ''}` : at ? one?.name || 'Tool' : 'DevOps tools';
    return (
      <Shell area="user" page="DevOps" v={v}>
        <div className="grow border-box col gap-18 min-0" style={{ padding: '28px' }}>
          <div>
            {at ? (
              <a href="#DevOps" className="fs-14">
                DevOps tools
              </a>
            ) : null}
            <div className="row middle gap-12">
              {at && at !== 'add' && one ? <AppIcon of={[`tool-${one.id}`, one.key]} name={one.name} size={44} /> : null}
              <h1 className="h1">{title}</h1>
            </div>
          </div>
          {err ? (
            <p role="alert" style={ALERT}>
              {err}
            </p>
          ) : null}
          {!all || (at && at !== 'add' && !one) ? (
            err ? null : (
              <p className="muted">Reading…</p>
            )
          ) : !at ? (
            <List all={all} onDone={() => void this.load(true)} />
          ) : at === 'add' || at === 'edit' ? (
            all.manage ? (
              <Form key={one?.id || 'new'} all={all} was={at === 'edit' ? one : null} />
            ) : (
              <p className="muted">Your groups see the DevOps tools, and do not manage them.</p>
            )
          ) : one ? (
            <One t={one} manage={all.manage} kind={all.kinds.find((k) => k.key === one.key)} put={(x) => this.setState({ one: x })} />
          ) : null}
        </div>
      </Shell>
    );
  }
}

// ---------- the list (sample 1)

const clock = (at: string): string => (new Date(at).toDateString() === new Date().toDateString() ? new Date(at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : day(at));

function State({ t }: { t: DevTool }) {
  if (t.st === 'link') return <span style={BLUE}>Link only</span>;
  if (!t.on) return <span style={BLUE}>Not read</span>;
  if (t.st === 'todo') return <span style={BLUE}>Not read yet</span>;
  if (t.st === 'down') return <span style={RED}>No answer{t.since ? ` since ${clock(t.since)}` : ''}</span>;
  return t.st === 'warn' ? <span style={AMBER}>Look at it</span> : <span style={GREEN}>Up</span>;
}

const ends = (t: DevTool): string =>
  t.cert.days === undefined || t.cert.days > 30 ? '' : t.cert.days < 0 ? 'Its certificate has ended' : `Its certificate ends in ${t.cert.days} day${t.cert.days === 1 ? '' : 's'}`;

/** The one line under a tile: what is wrong first, then what is worth knowing. */
const line = (t: DevTool): string =>
  t.why ||
  ends(t) ||
  (t.last
    ? `${t.templates} job template${t.templates === 1 ? '' : 's'}, last job ${JOB[t.last.st]?.[0].toLowerCase() || t.last.st} at ${clock(t.last.at)}`
    : t.facts.map(([k, x]) => `${k}: ${x}`).join(', '));

function List({ all, onDone }: { all: DevTools; onDone: () => void }) {
  const [q, setQ] = useState(''),
    [g, setG] = useState('all');
  const text = q.trim().toLowerCase(),
    kind = (t: DevTool) => all.kinds.find((k) => k.key === t.key),
    fits = (...x: string[]) => !text || text.split(/\s+/).every((w) => x.join(' ').toLowerCase().includes(w));
  const byLabel = (a: { label: string }, b: { label: string }) => a.label.localeCompare(b.label),
    tools = all.tools.filter((t) => fits(t.name, t.url, t.ver, t.about, t.env, kind(t)?.label || '')),
    cli = all.cli.filter((c) => fits(c.label, c.ver, c.about, 'command line')).sort(byLabel),
    groups = Object.entries(all.groups).filter(([k]) => all.tools.some((t) => kind(t)?.group === k)),
    shown = [...groups, ...(all.cli.length ? [['cli', 'Command line'] as [string, string]] : [])];
  return (
    <>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        The tools of your team: is it up, its version, its certificate, who opens it, and how. IT Factory only reads them, every {all.every} minutes.
      </p>
      <div className="row wrap middle gap-12">
        <input
          aria-label="Search"
          placeholder="Search a tool or a version"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="field"
          style={{ flex: '1 1 280px', width: 'auto' }}
          data-lpignore="true"
        />
        {all.manage ? (
          <>
            <a href="#DevOps/add" className="btn main">
              Add a tool
            </a>
            <a href="#IconAdmin" className="btn">
              Icons
            </a>
          </>
        ) : null}
      </div>
      {shown.length > 1 ? (
        <div role="group" aria-label="Show" style={SEG}>
          {[['all', 'All'], ...shown].map(([k, l]) => (
            <button key={k} type="button" aria-pressed={g === k} onClick={() => setG(k)} style={SEGB(g === k)}>
              {l}
            </button>
          ))}
        </div>
      ) : null}
      {!all.tools.length ? <p className="muted m-0">{all.manage ? 'No tool yet. Add the first one: its address is enough.' : 'No tool is given to your groups yet.'}</p> : null}
      {text && !tools.length && !cli.length ? <p className="muted m-0">Nothing has this name or this version.</p> : null}
      {groups
        .filter(([k]) => g === 'all' || g === k)
        .map(([k, l]) => {
          const mine = tools.filter((t) => kind(t)?.group === k);
          return mine.length ? (
            <section key={k} aria-label={l} className="col gap-10">
              <h2 className="h2">{l}</h2>
              <div style={GRID}>
                {mine.map((t) => (
                  <a key={t.id} href={'#DevOps/' + t.id} className="card" style={TILE}>
                    <span className="row gap-12 middle">
                      <AppIcon of={[`tool-${t.id}`, t.key]} name={t.name} />
                      <span className="grow min-0">
                        <b className="block" style={{ fontSize: 17, wordBreak: 'break-word' }}>
                          {t.name}
                        </b>
                        <State t={t} />
                      </span>
                    </span>
                    <span className="muted fs-14" style={{ wordBreak: 'break-word' }}>
                      {[t.name.toLowerCase().startsWith((kind(t)?.label || '').toLowerCase()) ? '' : kind(t)?.label, host(t.url), t.ver, t.env].filter(Boolean).join(', ')}
                    </span>
                    {line(t) ? (
                      <span className="fs-14" style={t.st === 'down' || t.st === 'warn' || ends(t) ? { color: '#7a0f15' } : undefined}>
                        {line(t)}
                      </span>
                    ) : null}
                  </a>
                ))}
              </div>
            </section>
          ) : null;
        })}
      {cli.length && (g === 'all' || g === 'cli') ? (
        <section aria-label="Command line" className="col gap-10">
          <h2 className="h2">Command line</h2>
          <p className="muted m-0 fs-14">Programs to run on a PC or a server: their files are in the Software library.</p>
          <div style={GRID}>
            {cli.map((c) => (
              <a key={c.key} href={'#Library/' + c.key} className="card" style={TILE}>
                <span className="row gap-12 middle">
                  <AppIcon of={c.key} name={c.label} />
                  <span className="grow min-0">
                    <b className="block" style={{ fontSize: 17 }}>
                      {c.label}
                    </b>
                    {c.files ? <span style={GREEN}>{c.ver}</span> : <span style={BLUE}>No file yet</span>}
                  </span>
                </span>
                <span className="muted fs-14">{c.about}</span>
              </a>
            ))}
          </div>
        </section>
      ) : null}
      {S.role === 'Admin' && all.tools.length ? <Every every={all.every} onDone={onDone} /> : null}
    </>
  );
}
const GRID = { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 14 },
  TILE = { gap: 8, padding: '16px 18px', textDecoration: 'none', color: 'inherit' };

function Every({ every, onDone }: { every: number; onDone: () => void }) {
  const [n, setN] = useState(every),
    [err, setErr] = useState('');
  const save = async () => {
    setErr('');
    try {
      await call('PUT', '/api/devops-every', { every: n });
      onDone();
    } catch (e) {
      setErr(why(e));
    }
  };
  return (
    <div className="row wrap middle gap-10">
      <label className="row wrap middle gap-10">
        Read every
        <input type="number" className="field" min={1} max={120} value={n} style={{ width: 90 }} onChange={(e) => setN(Math.min(120, Math.max(1, Number(e.target.value) || 1)))} />
        minutes
      </label>
      {n !== every ? (
        <button type="button" className="btn" onClick={() => void save()}>
          Save
        </button>
      ) : null}
      {err ? <span role="alert">{err}</span> : null}
    </div>
  );
}

// ---------- one tool (sample 2)

const JOB: Record<string, [says: string, how: typeof GREEN]> = {
  successful: ['Good', GREEN],
  failed: ['Failed', RED],
  error: ['Failed', RED],
  canceled: ['Stopped', AMBER],
  running: ['Running', BLUE],
  pending: ['Waits', BLUE],
  waiting: ['Waits', BLUE],
  new: ['Waits', BLUE],
  'never updated': ['Never', BLUE],
};
const Job = ({ st }: { st: string }) => <span style={JOB[st]?.[1] || BLUE}>{JOB[st]?.[0] || st || 'Never'}</span>;

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="card" style={{ gap: 4, padding: '14px 16px' }}>
      <span className="muted fs-14">{label}</span>
      <span className="w-600" style={{ wordBreak: 'break-word' }}>
        {children}
      </span>
    </div>
  );
}

function One({ t, kind, manage, put }: { t: DevOne; kind?: DevKind; manage: boolean; put: (x: DevOne) => void }) {
  const [busy, setBusy] = useState(false),
    [err, setErr] = useState(''),
    [sure, setSure] = useState(false);
  const acc = S.accounts.find((a) => a.id === t.account?.id),
    env = acc ? (acc.has.includes(t.env) ? t.env : acc.has.includes('') ? '' : acc.has[0] || '') : '';
  const read = async () => {
    setBusy(true);
    setErr('');
    try {
      put(await call('POST', `/api/devops/${t.id}/read`));
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
  };
  const remove = async () => {
    try {
      await call('DELETE', `/api/devops/${t.id}`);
      location.hash = '#DevOps';
    } catch (e) {
      setErr(why(e));
    }
  };
  const templates = t.lists.templates || [],
    jobs = t.lists.jobs || [];
  return (
    <>
      {t.about ? <p className="muted m-0">{t.about}</p> : null}
      <div className="row wrap gap-12">
        <a href={t.url} target="_blank" rel="noreferrer noopener" className="btn main">
          Open {kind?.key === 'other' || !kind ? 'it' : kind.label}
        </a>
        {acc && acc.has.length ? (
          <button type="button" className="btn" onClick={() => void copyPassword(acc, env)}>
            Copy password
          </button>
        ) : null}
        {acc ? (
          <button type="button" className="btn" onClick={() => copyText(acc.name, 'User name')}>
            Copy user name
          </button>
        ) : null}
        {t.st !== 'link' ? (
          <button type="button" className="btn" disabled={busy} onClick={() => void read()}>
            {busy ? 'Reading…' : 'Read now'}
          </button>
        ) : null}
        {manage ? (
          <a href={'#DevOps/edit/' + t.id} className="btn">
            Change
          </a>
        ) : null}
      </div>
      <p className="m-0 fs-14">
        {t.sso
          ? 'Opens by itself: this tool signs people in with your directory or your sign-in page.'
          : `Asks for a sign-in: ${acc ? 'copy the password, open the tool, and paste it there.' : 'use your own account of this tool.'}`}
        {t.account?.ask ? ' Its password needs an approval first.' : ''}
      </p>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {t.why ? <p style={t.st === 'down' ? ALERT : LOOK}>{t.why}</p> : null}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(215px, 1fr))', gap: 12 }}>
        <Fact label="State">
          <State t={t} /> {t.at && t.st !== 'link' ? <span className="w-400 fs-14">read at {clock(t.at)}</span> : null}
        </Fact>
        <Fact label="Address">{host(t.url)}</Fact>
        {t.st !== 'link' ? <Fact label="Version">{t.ver || 'Not said without an account'}</Fact> : null}
        {t.cert.until ? (
          <Fact label="Its certificate">
            {t.cert.issuer ? `${t.cert.issuer}, ends ` : 'Ends '}
            {new Date(t.cert.until).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}
            {ends(t) ? <small className="block">{ends(t)}</small> : null}
          </Fact>
        ) : null}
        {t.account ? <Fact label="Its account">{acc ? accName(acc) : t.account.label}</Fact> : null}
        {t.env ? <Fact label="Environment">{t.env}</Fact> : null}
        {t.comp ? <Fact label="Its component">{t.comp.name}</Fact> : null}
        {t.facts.map(([k, x]) => (
          <Fact key={k} label={k}>
            {x}
          </Fact>
        ))}
      </div>
      {templates.length ? (
        <section aria-label="Job templates" className="col gap-10">
          <h2 className="h2">Job templates</h2>
          <Table
            label="Job templates"
            head={['Name', 'Inventory', 'Last job']}
            rows={templates.map((x) => [
              x.id,
              <>
                <b className="w-600">{x.name}</b>
                {x.desc ? <small className="block muted">{x.desc}</small> : null}
              </>,
              x.on || '—',
              <>
                <Job st={x.at ? x.st : 'never updated'} /> {x.at ? clock(x.at) : ''}
              </>,
            ])}
          />
        </section>
      ) : null}
      {jobs.length ? (
        <section aria-label="Last jobs" className="col gap-10">
          <h2 className="h2">Last jobs</h2>
          <Table
            label="Last jobs"
            head={['Job', 'Result', 'Ended', 'Took', 'Started by']}
            rows={jobs.map((x) => [x.id, <b className="w-600">{x.name}</b>, <Job st={x.st} />, x.at ? clock(x.at) : '—', x.s ? time(Math.round(x.s)) : '—', x.by || 'By itself'])}
          />
        </section>
      ) : null}
      {t.reader === null && kind?.adds ? (
        <p className="muted m-0 fs-14">
          {kind.adds}: choose a read-only account in <a href={'#DevOps/edit/' + t.id}>Change</a>.
        </p>
      ) : null}
      {manage ? (
        <div className="row wrap middle gap-10">
          {sure ? (
            <>
              <span>Out of this list only: the tool, its accounts and its component stay.</span>
              <button type="button" className="btn danger" onClick={() => void remove()}>
                Take it out
              </button>
              <button type="button" className="btn" onClick={() => setSure(false)}>
                Keep it
              </button>
            </>
          ) : (
            <button type="button" className="btn" onClick={() => setSure(true)}>
              Take it out of the list
            </button>
          )}
        </div>
      ) : null}
    </>
  );
}

function Table({ label, head, rows }: { label: string; head: string[]; rows: [id: number, ...cells: React.ReactNode[]][] }) {
  return (
    <div style={{ overflowX: 'auto', border: '1px solid var(--line)', borderRadius: 16 }}>
      <table aria-label={label} style={{ ...TABLE, minWidth: head.length > 3 ? 640 : 460 }}>
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h} scope="col" className="muted w-500" style={TH}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([id, ...cells]) => (
            <tr key={id} style={{ borderTop: '1px solid var(--line)' }}>
              {cells.map((c, i) => (
                <td key={head[i]} style={TD}>
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------- the form

type Edit = { key: string; name: string; url: string; about: string; env: string; reader: string; acc: string; el: string; sso: boolean; on: boolean; groups: string[] };

function Form({ all, was }: { all: DevTools; was: DevOne | null }) {
  const [f, setF] = useState<Edit>(
      was
        ? {
            key: was.key,
            name: was.name,
            url: was.url,
            about: was.about,
            env: was.env,
            reader: was.reader?.id || '',
            acc: was.account?.id || '',
            el: was.comp?.id || '',
            sso: was.sso,
            on: was.on,
            groups: was.groups || [],
          }
        : { key: 'awx', name: '', url: '', about: '', env: '', reader: '', acc: '', el: '', sso: false, on: true, groups: ['*'] },
    ),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  const kind = all.kinds.find((k) => k.key === f.key),
    put = (x: Partial<Edit>) => setF({ ...f, ...x });
  useEffect(() => {
    // the component whose name is in the address, and its environment
    const h = host(f.url).split(/[/:]/)[0].toLowerCase(),
      e = h ? S.elements.find((x) => x.fqdns.some((n) => n.toLowerCase() === h) || x.ips.includes(h)) : undefined;
    if (e && !f.el) setF((x) => ({ ...x, el: e.id }));
  }, [f.url, f.el]);
  const save = async () => {
    setBusy(true);
    setErr('');
    try {
      const x = was ? await call('PUT', `/api/devops/${was.id}`, { form: f }) : await call('POST', '/api/devops', { form: f });
      location.hash = '#DevOps/' + x.id;
    } catch (e) {
      setErr(why(e));
      setBusy(false);
    }
  };
  // an account an admin chose, and that this person does not see, stays in the list by its words
  const accounts = (now: string, label?: string) => [
    ...(now && !S.accounts.some((a) => a.id === now) ? [{ id: now, t: label || 'An account you do not see' }] : []),
    ...S.accounts.map((a) => ({ id: a.id, t: accName(a) + (a.approval ? ' (approval)' : '') })).sort((a, b) => a.t.localeCompare(b.t)),
  ];
  return (
    <form
      className="col gap-18"
      style={{ maxWidth: 860 }}
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <section className="card" aria-label="The tool">
        <div className="row wrap gap-14">
          <F label="What it is" note={kind?.about}>
            <select className="field" value={f.key} onChange={(e) => put({ key: e.target.value })}>
              {Object.entries(all.groups).map(([g, l]) => (
                <optgroup key={g} label={l}>
                  {all.kinds
                    .filter((k) => k.group === g)
                    .sort((a, b) => a.label.localeCompare(b.label))
                    .map((k) => (
                      <option key={k.key} value={k.key}>
                        {k.label}
                      </option>
                    ))}
                </optgroup>
              ))}
            </select>
          </F>
          <F label="Name" note="As your team calls it">
            <input className="field" value={f.name} placeholder={kind?.label} maxLength={80} onChange={(e) => put({ name: e.target.value })} data-lpignore="true" />
          </F>
          <F label="Address" note="HTTPS, with a certificate this server trusts (Administration, Certificates)" wide>
            <input
              className="field mono"
              value={f.url}
              placeholder={`https://${f.key === 'other' ? 'tool' : f.key}.lab.example`}
              required
              onChange={(e) => put({ url: e.target.value })}
              data-lpignore="true"
            />
          </F>
          <F label="Environment">
            <select className="field" value={f.env} onChange={(e) => put({ env: e.target.value })}>
              <option value="">None</option>
              {S.envNames.map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </F>
          <F label="Its component (if it is in the list)">
            <select className="field" value={f.el} onChange={(e) => put({ el: e.target.value })}>
              <option value="">None</option>
              {S.elements
                .filter((x) => !x.part)
                .map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.name}
                  </option>
                ))}
            </select>
          </F>
          <F label="What it is for (one line)" wide>
            <input className="field" value={f.about} maxLength={300} onChange={(e) => put({ about: e.target.value })} data-lpignore="true" />
          </F>
        </div>
      </section>
      <section className="card" aria-label="How people open it">
        <h2 className="h2">How people open it</h2>
        <label className="option" style={{ padding: '8px 14px' }}>
          <input type="checkbox" className="check fixed-size" checked={f.sso} onChange={(e) => put({ sso: e.target.checked })} />
          <span>It signs people in by itself, with your directory or your sign-in page</span>
        </label>
        <div className="row wrap gap-14">
          <F label="The account to open it with" note="Copy password shows on its page, only for who may see this account">
            <select className="field" value={f.acc} onChange={(e) => put({ acc: e.target.value })}>
              <option value="">None: people use their own</option>
              {accounts(f.acc, was?.account?.label).map((a) => (
                <option key={a.id} value={a.id}>
                  {a.t}
                </option>
              ))}
            </select>
          </F>
        </div>
        <Groups label={f.name || kind?.label || 'This tool'} on={f.groups} put={(groups) => put({ groups })} devops />
      </section>
      {kind?.reads ? (
        <section className="card" aria-label="How IT Factory reads it">
          <h2 className="h2">How IT Factory reads it</h2>
          <label className="option" style={{ padding: '8px 14px' }}>
            <input type="checkbox" className="check fixed-size" checked={f.on} onChange={(e) => put({ on: e.target.checked })} />
            <span>Read it every {all.every} minutes. It only asks, it never changes anything there</span>
          </label>
          {kind.adds ? (
            <div className="row wrap gap-14">
              <F label="With this account (optional)" note={`${kind.adds}. Give it read-only rights in ${kind.label}, and no approval`}>
                <select className="field" value={f.reader} onChange={(e) => put({ reader: e.target.value })}>
                  <option value="">None: only what it says without one</option>
                  {accounts(f.reader, was?.reader?.label).map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.t}
                    </option>
                  ))}
                </select>
              </F>
            </div>
          ) : null}
        </section>
      ) : (
        <p className="muted m-0">It is outside the lab: IT Factory shows the link and never calls it.</p>
      )}
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <div className="row wrap gap-12">
        <button type="submit" className="btn main" disabled={busy}>
          {busy ? (kind?.reads ? 'Saving and reading it…' : 'Saving…') : was ? 'Save' : 'Add it'}
        </button>
        <a href={was ? '#DevOps/' + was.id : '#DevOps'} className="btn">
          Cancel
        </a>
      </div>
    </form>
  );
}
