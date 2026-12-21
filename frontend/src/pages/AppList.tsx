import { Shell, type ShellVals, myApps } from '../app/Shell';
import { call } from '../core/api';
import { Base } from '../core/page';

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
  nkp?: boolean;
  manages?: string[];
}
const KIND: Record<string, [kind: string, title: string, lead: string]> = {
  Databases: ['databases', 'Databases', 'The databases of NDB that you or your team own, and those typed in Components.'],
  Kubernetes: ['kubernetes', 'Kubernetes', 'The Kubernetes clusters, NKP ones included, with what each management cluster deployed. Read only.'],
  ObjectStores: ['objects', 'Object storage', 'Nutanix Objects: the versions each Prism Central and cluster runs, and the object stores typed in Components.'],
  FileServers: ['files', 'Files', 'Nutanix Files: the versions each Prism Central and cluster runs, and the file servers typed in Components.'],
  AiServices: ['ai', 'AI', 'Nutanix Enterprise AI: the versions each Prism Central and cluster runs, and what is typed in Components.'],
  BizApps: ['business', 'Business applications', 'The applications, from the category AppType and the Business view: open one for what it needs and its start order.'],
};
interface Made {
  id: string;
  name: string;
  tag: string;
  owner: string;
  by: string;
  state: string;
  why: string;
  at: string;
  ha: boolean;
  shared: Record<string, string>;
}
type St = { rows: Row[] | null; until: string; err: string; n: Record<string, number>; made: Made[] };

export class AppList extends Base<St> {
  state: St = { rows: null, until: '', err: '', n: {}, made: [] };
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
        const made = this.props.page === 'Databases' ? ((await call('GET', '/api/databases/made')).rows as Made[]) : [];
        this.setState({ rows: r.rows as Row[], until: r.until, err: '', made });
      } else {
        const got = await Promise.all(myApps().map(async ([p]) => [p, ((await call('GET', `/api/apps/${KIND[p][0]}`)).rows as Row[]).length] as const));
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
          {page === 'Databases' ? <Made made={s.made} /> : null}
          {s.rows === null ? <p className="muted">Reading…</p> : k ? <Rows rows={s.rows} page={page} until={s.until} /> : <Tiles n={s.n} />}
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
    <div style={{ overflowX: 'auto', border: '1px solid var(--rule)', borderRadius: '16px' }}>
      <table aria-label="List" style={{ width: '100%', borderCollapse: 'collapse', minWidth: '720px' }}>
        <thead>
          <tr>
            {[product ? 'What' : 'Name', product ? 'On' : 'Runs on', 'Version', 'Environment', page === 'Kubernetes' ? 'Manages' : 'Team'].map((h) => (
              <th key={h} scope="col" className="muted w-500" style={{ ...TH, fontSize: 13 }}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id + i} style={{ borderTop: '1px solid var(--rule)' }}>
              <td style={TD}>
                <b>{product ? r.product : r.name}</b>
                {page === 'Kubernetes' && r.nkp ? (
                  <span className="w-600" style={{ fontSize: 12, marginLeft: 8, padding: '2px 8px', borderRadius: 7, background: 'var(--soft)' }}>
                    NKP
                  </span>
                ) : null}
                {r.desc ? <small className="block muted">{r.desc}</small> : null}
              </td>
              <td style={TD}>{r.on || '—'}</td>
              <td style={TD}>{r.version || '—'}</td>
              <td style={TD}>{r.env || '—'}</td>
              <td style={TD}>{page === 'Kubernetes' ? (r.manages || []).join(', ') || '—' : r.team || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// 2.6e: the databases asked to NDB from IT Factory, and the button that asks one
const STATE: Record<string, [string, string]> = { asked: ['Asked', '#55607f'], 'being made': ['Being made', '#2346e8'], made: ['Made', '#0b6b4a'], failed: ['Not made', '#9b1219'] };

function Made({ made }: { made: Made[] }) {
  return (
    <div className="col gap-12">
      <div className="row wrap middle between gap-12">
        <h2 className="h2">Asked from IT Factory</h2>
        <a href="#NewDatabase" className="btn main" style={{ textDecoration: 'none' }}>
          New database
        </a>
      </div>
      {made.length ? (
        <div className="col gap-8">
          {made.map((m) => {
            const [word, colour] = STATE[m.state] || [m.state, '#55607f'];
            return (
              <div key={m.id} className="row wrap middle gap-12" style={{ padding: '12px 14px', border: '1px solid var(--rule)', borderRadius: 14 }}>
                <b>{m.name}</b>
                <span className="muted fs-14">
                  {m.tag} · {m.ha ? 'high availability' : 'single VM'} · owner {m.owner}
                  {Object.keys(m.shared || {}).length ? ` · shared: ${Object.entries(m.shared).map(([w, l]) => `${w} ${l}`).join(', ')}` : ''}
                </span>
                <span className="w-600 fs-14" style={{ marginLeft: 'auto', color: colour }}>
                  {word}
                </span>
                {m.why ? <small className="block muted" style={{ flex: '1 1 100%' }}>{m.why}</small> : null}
              </div>
            );
          })}
        </div>
      ) : (
        <p className="muted m-0">None yet: New database asks NDB for a PostgreSQL database, single VM or high availability.</p>
      )}
    </div>
  );
}
