import { Shell, type ShellVals, myApps } from '../app/Shell';
import { call } from '../core/api';
import { AppIcon } from '../core/appicon';
import { ENGINES } from '../core/devops';
import { Base } from '../core/page';
import { S, me } from '../core/state';
import { Buckets, Shares } from '../nasviews';
import { type Made, MadeDbs } from './MadeDbs';

// 2.6e (Jerem, 21 December 2026, 18:32 and 19:45): the menus of Applications. One page for the six lists; the overview lists the ones the person sees.
interface Row {
  id: string;
  name: string;
  kind: string;
  env: string;
  team: string;
  desc: string;
  on?: string;
  version?: string;
  product?: string;
  icon?: string; // 2.6j: the engine of a database
}
const KIND: Record<string, [kind: string, title: string, lead: string]> = {
  Databases: ['databases', 'Databases', 'The databases of NDB that you or your team own, and those typed in Components.'],
  Kubernetes: ['kubernetes', 'Kubernetes', 'The Kubernetes clusters, those of NKP first: their versions, their node pools, the state of their nodes.'],
  ObjectStores: ['objects', 'Object storage', 'Nutanix Objects: the object stores and their buckets, as each Prism Central gives them. IT Factory only reads.'], // 2.7e
  FileServers: ['files', 'Files', 'Nutanix Files: the file servers, their shares and who may open them, as each Prism Central gives them. IT Factory only reads.'], // 2.7e
  AiServices: ['ai', 'AI', 'Nutanix Enterprise AI: the versions each Prism Central and cluster runs, and what is typed in Components.'],
  DevOps: ['devops', 'DevOps tools', 'The tools of your team: is it up, its version, its certificate, and how to open it.'], // 2.6j, its own page
  Library: ['library', 'Software library', 'Vendor files, sources, ISOs and disk images, and what golden images are built from.'], // 2.6g, its own page
  BizApps: ['business', 'Business applications', 'The applications, from the category AppType and the Business view: open one for what it needs and its start order.'],
};
type St = { rows: Row[] | null; until: string; err: string; n: Record<string, number>; made: Made[]; boss: boolean };

export class AppList extends Base<St> {
  state: St = { rows: null, until: '', err: '', n: {}, made: [], boss: false };
  renderVals() {
    return {};
  }
  componentDidMount() {
    void this.load();
  }
  componentDidUpdate(prev: { page: string }) {
    if (prev.page !== this.props.page) void this.load();
  }
  async load() {
    const k = KIND[this.props.page];
    try {
      if (k) {
        const r = await call('GET', `/api/apps/${k[0]}`);
        const got = this.props.page === 'Databases' ? ((await call('GET', '/api/databases/made')) as { rows: Made[]; boss: boolean }) : { rows: [], boss: false };
        this.setState({ rows: r.rows as Row[], until: r.until, err: '', made: got.rows, boss: got.boss });
      } else {
        const count = async (p: string) => {
          if (p === 'Library') return (await call('GET', '/api/library')).files.filter((f) => f.state === 'kept').length;
          if (p === 'DevOps') return (await call('GET', '/api/devops')).tools.length;
          return ((await call('GET', `/api/apps/${KIND[p][0]}`)).rows as Row[]).length;
        };
        const got = await Promise.all(myApps().map(async ([p]) => [p, await count(p)] as const));
        this.setState({ n: Object.fromEntries(got), rows: [], err: '' });
      }
    } catch (e) {
      this.setState({ err: e instanceof Error ? e.message : String(e), rows: [] });
    }
  }
  render() {
    const page = this.props.page,
      k = KIND[page],
      v = this.common() as unknown as ShellVals,
      s = this.state;
    return (
      <Shell area="user" page={page} v={v}>
        <div className="grow border-box col gap-18" style={{ padding: '28px' }}>
          <div>
            <h1 className="h1">{k ? k[1] : 'Applications'}</h1>
            <p className="muted" style={{ margin: '6px 0 0', maxWidth: '80ch' }}>
              {k ? k[2] : 'What your groups see under Applications. An admin gives each one in Menus and groups.'}
            </p>
          </div>
          {s.err ? (
            <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
              {s.err}
            </p>
          ) : null}
          {page === 'Databases' ? <MadeDbs made={s.made} boss={s.boss} me={me()} admin={S.role === 'Admin'} onDone={() => void this.load()} /> : null}
          {page === 'FileServers' ? <Shares /> : page === 'ObjectStores' ? <Buckets /> : null}
          {(page === 'FileServers' || page === 'ObjectStores') && s.rows?.length ? <h2 className="h2 m-0">Versions, and what is typed in Components</h2> : null}
          {s.rows === null ? (
            <p className="muted">Reading…</p>
          ) : k ? (
            page === 'FileServers' || page === 'ObjectStores' ? (
              s.rows.length ? (
                <Rows rows={s.rows} page={page} until={s.until} />
              ) : null
            ) : (
              <Rows rows={s.rows} page={page} until={s.until} />
            )
          ) : (
            <Tiles n={s.n} />
          )}
        </div>
      </Shell>
    );
  }
}

function Tiles({ n }: { n: Record<string, number> }) {
  const mine = myApps();
  if (!mine.length) return <p className="muted">No menu of Applications is given to your groups.</p>;
  return (
    <div className="row wrap gap-14">
      {mine.map(([p, label]) => (
        <a key={p} href={'#' + p} className="card col gap-6" style={{ flex: '1 1 260px', textDecoration: 'none', color: 'inherit', padding: '16px 18px' }}>
          <span className="row between">
            <b style={{ fontSize: 17 }}>{label}</b>
            <b style={{ fontSize: 20 }}>{n[p] ?? '…'}</b>
          </span>
          <span className="muted fs-14">{KIND[p][2]}</span>
        </a>
      ))}
    </div>
  );
}

const TH = { textAlign: 'left' as const, padding: '10px 14px' },
  TD = { padding: '10px 14px', verticalAlign: 'top' as const };

function Rows({ rows, page, until }: { rows: Row[]; page: string; until: string }) {
  if (!rows.length)
    return <p className="muted">{until ? `Nothing read yet. The full reading comes in ${until}; until then, what LCM gives and what is typed in Components.` : 'Nothing here for you yet.'}</p>;
  const product = page === 'ObjectStores' || page === 'FileServers' || page === 'AiServices';
  return (
    <div style={{ overflowX: 'auto', border: '1px solid var(--line)', borderRadius: '16px' }}>
      <table aria-label="List" style={{ width: '100%', borderCollapse: 'collapse', minWidth: '720px' }}>
        <thead>
          <tr>
            {[product ? 'What' : 'Name', product ? 'On' : 'Runs on', 'Version', 'Environment', 'Team'].map((h) => (
              <th key={h} scope="col" className="muted w-500" style={{ ...TH, fontSize: 13 }}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id + i} style={{ borderTop: '1px solid var(--line)' }}>
              <td style={TD}>
                {page === 'Databases' ? (
                  <span className="row middle gap-10">
                    <AppIcon of={r.icon || ''} name={r.icon ? ENGINES[r.icon] : r.kind || r.name} size={28} />
                    <b>{r.name}</b>
                  </span>
                ) : (
                  <b>{product ? r.product : r.name}</b>
                )}
                {r.desc ? <small className="block muted">{r.desc}</small> : null}
              </td>
              <td style={TD}>{r.on || '—'}</td>
              <td style={TD}>{r.version || '—'}</td>
              <td style={TD}>{r.env || '—'}</td>
              <td style={TD}>{r.team || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
