import { useRef, useState } from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { act, call } from '../core/api';
import { ALERT, GREEN, LOOK, SEG, SEGB, TABLE, TD, TH, size, why, type LibRules } from '../core/library';
import { Base } from '../core/page';
import { RegistryAdmin } from '../registryadmin';
import { F } from './Library';

// 2.6g (sample 6): the folder of the library and its room, who sees which product, the project sites and their proxy, how long links and updates are kept.
type St = { v: LibRules | null; r: LibRules | null; err: string; busy: boolean; images: boolean };
const onImages = () => location.hash.startsWith('#LibraryAdmin/images'); // 2.7b: the registry has a tab of its own
const GROUP: Record<string, string> = {
  vendor: 'Vendor files',
  source: 'Database sources',
  part: 'Extensions and high availability',
  os: 'Operating systems and disk images',
  cli: 'Command line tools',
};

export class LibraryAdmin extends Base<St> {
  state: St = { v: null, r: null, err: '', busy: false, images: onImages() };
  moved = () => this.setState({ images: onImages() });
  renderVals() {
    return {};
  }
  componentDidMount() {
    window.addEventListener('hashchange', this.moved);
    void this.load();
  }
  componentWillUnmount() {
    window.removeEventListener('hashchange', this.moved);
  }
  async load() {
    try {
      const v = await call('GET', '/api/admin/library');
      this.setState({ v, r: structuredClone(v), err: '' });
    } catch (e) {
      this.setState({ err: why(e) });
    }
  }
  put(x: Partial<LibRules>) {
    if (this.state.r) this.setState({ r: { ...this.state.r, ...x } });
  }
  product(key: string, x: { groups?: string[]; note?: string }) {
    const r = this.state.r;
    if (r) this.put({ products: r.products.map((p) => (p.key === key ? { ...p, ...x } : p)) });
  }
  async save() {
    const r = this.state.r;
    if (!r) return;
    this.setState({ busy: true });
    const body = { hours: r.hours, keep: r.keep, warn: r.warn, proxy: r.proxy, products: Object.fromEntries(r.products.map((p) => [p.key, { groups: p.groups, note: p.note }])) };
    if (await act('PUT', '/api/admin/library', body, 'Software library saved')) await this.load();
    this.setState({ busy: false });
  }
  render() {
    const v = this.common() as unknown as ShellVals,
      { v: was, r, err, busy } = this.state,
      changed = !!was && !!r && JSON.stringify(was) !== JSON.stringify(r);
    const num = (label: string, key: 'hours' | 'keep' | 'warn', min: number, max: number, note: string) =>
      r ? (
        <F label={label} note={note}>
          <input type="number" className="field" min={min} max={max} value={r[key]} onChange={(e) => this.put({ [key]: Math.min(max, Math.max(min, Number(e.target.value) || min)) })} />
        </F>
      ) : null;
    return (
      <Shell area="admin" page="LibraryAdmin" banner v={v}>
        <div className="grow border-box col gap-20 min-0" style={{ padding: '36px' }}>
          <div className="col gap-8">
            <h1 className="h1">Software library</h1>
            <p className="m-0 muted" style={{ maxWidth: '80ch' }}>
              Where its files are, who sees what, and where sources and images come from. The menu itself is given in Menus and groups: Sees it, or Manages (uploads, builds, retires).
            </p>
          </div>
          {err ? (
            <p role="alert" style={ALERT}>
              {err}
            </p>
          ) : null}
          <div role="group" aria-label="Software library" style={SEG}>
            {(
              [
                ['#LibraryAdmin', 'Files', !this.state.images],
                ['#LibraryAdmin/images', 'Container images', this.state.images],
              ] as const
            ).map(([to, l, on]) => (
              <a key={to} href={to} aria-current={on ? 'true' : undefined} className="row middle ink" style={{ ...SEGB(on), textDecoration: 'none' }}>
                {l}
              </a>
            ))}
          </div>
          {this.state.images ? (
            <RegistryAdmin />
          ) : !r || !was ? (
            err ? null : (
              <p className="muted">Reading…</p>
            )
          ) : (
            <>
              <section className="card" aria-label="Where the files are">
                <h2 className="h2">Where the files are</h2>
                {was.disk.ok ? (
                  <p className="m-0">
                    <b className="mono">{was.folder}</b> on this server: {size(was.disk.used)} used of {size(was.disk.total)}, {size(was.disk.free)} free.
                  </p>
                ) : (
                  <p style={ALERT}>{was.disk.why}</p>
                )}
                <p style={LOOK}>
                  Give it a disk of its own: <code className="mono">LIBRARY_DIR</code> in <code className="mono">.env</code> (guide, step 57). The backup of the database holds the list and the SHA-256
                  of every file, not the files. With two servers, a file is on the one that took it.
                </p>
                <div className="row wrap gap-14">{num('Warn when the disk is full at (%)', 'warn', 50, 95, 'On the library page, and a metric for Grafana')}</div>
              </section>
              <section className="card" aria-label="RBAC settings">
                <h2 className="h2">RBAC settings</h2>
                <p className="muted m-0 fs-14">Who manages the library sees everything. The note is shown before each download.</p>
                <div style={{ overflowX: 'auto' }}>
                  <table aria-label="RBAC settings" style={{ ...TABLE, minWidth: 760 }}>
                    <thead>
                      <tr>
                        {['Product', 'AD groups that see it', 'Shown before each download'].map((h) => (
                          <th key={h} scope="col" className="muted w-500" style={TH}>
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {r.products.map((p) => (
                        <tr key={p.key} style={{ borderTop: '1px solid var(--line)' }}>
                          <td style={{ ...TD, width: '22%' }}>
                            <b>{p.label}</b>
                            <small className="block muted">{GROUP[p.group]}</small>
                          </td>
                          <td style={{ ...TD, width: '42%' }}>
                            <Groups label={p.label} on={p.groups} put={(groups) => this.product(p.key, { groups })} />
                          </td>
                          <td style={TD}>
                            <input
                              aria-label={`${p.label}: shown before each download`}
                              className="field"
                              value={p.note}
                              onChange={(e) => this.product(p.key, { note: e.target.value })}
                              data-lpignore="true"
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
              <section className="card" aria-label="Project sites">
                <h2 className="h2">Project sites</h2>
                <div className="row wrap gap-14">
                  <F label="Through this proxy" note="http://name:port, without a user or a password. Empty: straight from this server. Also proposed to the build VMs.">
                    <input className="field" value={r.proxy} onChange={(e) => this.put({ proxy: e.target.value })} data-lpignore="true" />
                  </F>
                </div>
                <p className="m-0">Only these names are called, and only when a person presses Fetch:</p>
                <ul className="m-0" style={{ paddingLeft: 20, columns: '280px 3' }}>
                  {r.sites.map((x) => (
                    <li key={x.host}>
                      <span className="mono fs-14">{x.host}</span> <small className="muted">{x.for}</small>
                    </li>
                  ))}
                </ul>
              </section>
              <section className="card" aria-label="Links and keeping">
                <h2 className="h2">Links and keeping</h2>
                <div className="row wrap gap-14">
                  {num('A link is valid (hours)', 'hours', 1, 168, 'For one file only')}
                  {num('Updates kept of each version', 'keep', 1, 50, 'Release updates and cumulative updates. Older ones are retired, not deleted')}
                </div>
                <p className="muted m-0 fs-14">A file is deleted only when it is retired, nothing uses it, and a second person approves. What NDB lists: NDB {r.ndb}, from its release notes.</p>
              </section>
              <div className="row wrap middle gap-12">
                <button type="button" className="btn main" disabled={!changed || busy} onClick={() => void this.save()}>
                  {busy ? 'Saving…' : 'Save'}
                </button>
                <button type="button" className="btn" disabled={!changed || busy} onClick={() => this.setState({ r: structuredClone(was) })}>
                  Undo
                </button>
              </div>
            </>
          )}
        </div>
      </Shell>
    );
  }
}

// 2.6j: also for who sees one DevOps tool
export function Groups({ label, on, put, devops, only }: { label: string; on: string[]; put: (g: string[]) => void; devops?: boolean; only?: boolean }) {
  const [q, setQ] = useState(''),
    [list, setList] = useState<{ n: string; ou: string }[] | null>(null),
    [said, setSaid] = useState('');
  const last = useRef('');
  const everyone = on.includes('*');
  const find = async (x: string) => {
    setQ(x);
    last.current = x;
    if (!x.trim()) return setList(null);
    try {
      const r = devops ? await call('GET', `/api/devops-groups?q=${encodeURIComponent(x)}`) : await call('GET', `/api/admin/library/groups?q=${encodeURIComponent(x)}`);
      if (last.current === x) {
        setList(r.groups);
        setSaid(r.why || '');
      }
    } catch (e) {
      setList([]);
      setSaid(why(e));
    }
  };
  const add = (g: string) => {
    put([...on.filter((x) => x !== '*' && x.toLowerCase() !== g.toLowerCase()), g]);
    setQ('');
    setList(null);
  };
  return (
    <div className="col gap-8">
      <div className="row wrap middle gap-8">
        {only ? null : (
          <label className="row middle gap-8" style={{ minHeight: 36 }}>
            <input type="checkbox" className="check" checked={everyone} aria-label={`${label}: everyone with the menu`} onChange={(e) => put(e.target.checked ? ['*'] : [])} />
            Everyone with the menu
          </label>
        )}
        {on
          .filter((g) => g !== '*')
          .map((g) => (
            <span key={g} style={GREEN}>
              {g}{' '}
              <button
                type="button"
                aria-label={`${g} does not see ${label} any more`}
                onClick={() => put(on.filter((x) => x !== g))}
                style={{ border: 0, background: 'none', color: 'inherit', font: 'inherit', padding: '0 4px', minHeight: 28 }}
              >
                ×
              </button>
            </span>
          ))}
      </div>
      {everyone ? null : (
        <div style={{ position: 'relative' }}>
          <input
            aria-label={`${label}: add an AD group`}
            className="field"
            style={{ minHeight: 40 }}
            placeholder="Add an AD group: type a part of its name"
            value={q}
            autoComplete="off"
            data-lpignore="true"
            onChange={(e) => void find(e.target.value)}
            onKeyDown={(e) => e.key === 'Escape' && setList(null)}
          />
          {list ? (
            <div role="listbox" aria-label="AD groups" className="card" style={{ position: 'absolute', zIndex: 5, left: 0, right: 0, top: 44, background: '#ffffff', padding: 6, gap: 2 }}>
              {list.slice(0, 8).map((g) => (
                <button key={g.n} type="button" role="option" aria-selected={false} className="suggestion" onClick={() => add(g.n)}>
                  <span>
                    {g.n} <small className="muted">{g.ou}</small>
                  </span>
                </button>
              ))}
              {list.length ? null : (
                <p className="muted m-0" style={{ padding: '8px 10px', fontSize: 13 }}>
                  {said || 'No group of AD holds these letters'}
                </p>
              )}
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
