import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, readGroups, untrustedAt } from '../core/api';
import { gName } from '../core/nets';
import { Base } from '../core/page';
import { go } from '../core/router';
import { GROUPS, S, uniq } from '../core/state';
import type { DirsGroupsGroup } from '../core/answers';

export interface GroupsState {
  dir?: string;
  ou?: string;
  q?: string;
  sel?: string;
  note?: string;
  map?: { [x: string]: string };
  list?: { n: string; ou: string }[] | DirsGroupsGroup[];
  loading?: boolean;
  gErr?: string;
  newG?: string;
  sso?: boolean;
}

export class Groups extends Base<GroupsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const dir = S.dirs.some((d) => d.id === S.curDir) ? S.curDir : S.dirs[0]?.id || '';
    this.state = {
      dir,
      ou: 'all',
      q: '',
      sel: '',
      note: '',
      map: { ...S.map },
      list: GROUPS[dir] || [],
      loading: !GROUPS[dir],
      gErr: '',
      newG: '',
      sso: false,
    };
  }
  componentDidMount() {
    this.read();
  }
  componentWillUnmount() {
    clearTimeout((this as any).timer);
  }
  async read() {
    const id = this.state.dir,
      q = this.state.q!.trim();
    if (!id) return this.setState({ loading: false });
    this.setState({ loading: true, gErr: '' });
    try {
      const d = await readGroups(id, q);
      if (id === this.state.dir && q === this.state.q!.trim()) this.setState({ list: d.groups, sso: d.sso, loading: false });
    } catch (e) {
      if (id === this.state.dir) this.setState({ list: [], loading: false, gErr: errorText(e) });
    }
  }
  renderVals() {
    const s = this.state,
      q = s.q!.trim().toLowerCase(),
      key = (n: any) => s.dir + '|' + n,
      dn = (id: string) => S.dirs.find((x) => x.id === id)?.name || '';
    const put = (k: string, v: string) => {
      const map = { ...s.map };
      if (v) map[k] = v;
      else delete map[k];
      this.setState({ map, note: 'Changes not saved yet' });
    };
    const chip = (r: any) => (r === 'Admin' ? ['#b3161f', '#ffffff'] : r === 'Manager' ? ['#7c0d14', '#ffffff'] : ['#fde8e6', '#2a1210']),
      ous = uniq(s.list!.map((g: any) => g.ou).filter(Boolean)).sort(),
      shown = s.list!.filter((g: any) => (s.ou === 'all' || g.ou === s.ou) && (!q || g.n.toLowerCase().includes(q))),
      sel = s.list!.find((g: any) => g.n === s.sel),
      cur = sel ? s.map![key(sel.n)] || '' : '',
      certAt = untrustedAt(
        s.gErr,
        S.dirs.find((x) => x.id === s.dir),
      );
    return {
      certErr: !!certAt,
      lookCerts: () => {
        S.trustAddr = certAt;
        go('CertAdmin');
      },
      dir: s.dir,
      q: s.q,
      noAdmin: !Object.values(s.map as any).includes('Admin'),
      note: s.note,
      dirOpts: S.dirs.map((x) => ({ id: x.id, name: x.name })),
      isSso: s.sso,
      loading: s.loading && !s.list!.length,
      gErr: s.gErr,
      newG: s.newG,
      onNewG: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ newG: e.target.value }),
      noNewG: !s.newG!.trim(),
      addG: () => {
        const n = s.newG!.trim();
        this.setState({
          list: s.list!.some((g: any) => g.n === n) ? s.list : s.list!.concat({ n, ou: '', dn: 'Read from the groups the provider sends at sign-in', m: null }),
          sel: n,
          newG: '',
        });
      },
      onDir: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => {
        S.curDir = e.target.value;
        this.setState({ dir: e.target.value, ou: 'all', q: '', sel: '', list: GROUPS[e.target.value] || [], sso: false }, () => this.read());
      },
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        this.setState({ q: e.target.value });
        clearTimeout((this as any).timer);
        (this as any).timer = setTimeout(() => this.read(), 400);
      },
      save: async () => {
        if (await act('PUT', '/api/rights', { map: s.map as any })) this.setState({ note: 'Rights saved' });
      },
      ous: [{ id: 'all', name: 'All groups' }].concat(ous.map((o) => ({ id: o, name: o }))).map((o) => ({
        ...o,
        on: s.ou === o.id,
        bg: s.ou === o.id ? '#fde8e6' : 'transparent',
        pad: o.id === 'all' ? '10px' : '28px',
        pick: () => this.setState({ ou: o.id }),
      })),
      groups: shown.slice(0, 200).map((g: any) => {
        const right = s.map![key(g.n)] || '',
          c = chip(right);
        return {
          name: g.n,
          members: g.m === null ? '' : g.m + (g.m === 1 ? ' member' : ' members'),
          right,
          chip: c[0],
          chipFg: c[1],
          on: g.n === s.sel,
          bg: g.n === s.sel ? '#f8f0ef' : 'transparent',
          pick: () => this.setState({ sel: g.n }),
        };
      }),
      noGroups: !s.loading && !s.gErr && shown.length === 0,
      moreGroups: shown.length > 200 ? 'The first 200 of ' + shown.length.toLocaleString('en') + ' groups. Type a part of the name, or choose a folder, to see the others.' : '',
      noText: !S.dirs.length ? 'Add a directory first.' : s.sso ? 'Type the name of a group above.' : 'No group matches. Try another folder or directory.',
      hasSel: !!sel,
      selName: sel ? sel.n : '',
      selDn: sel ? (sel as any).dn : '',
      rights: [
        ['Admin', 'Admin', 'Sees and changes everything'],
        ['User', 'User', 'Sees accounts that are not restricted'],
        ['Manager', 'Manager', 'Signs in as a user. Marks projects critical and approves their due dates. Admins and users who are also in this group get it too'],
        ['Business', 'Business', 'The Business view: applications and projects, read-only, and a new business use case. Alone, it gives that view only; admins and users in this group get it too'],
        // 2.4a: every rule in Security without being admin (decision 10 of the 2.4 design)
        ['Security', 'Security', 'Signs in as a user. Sees every rule in Security, and its sources and changes, and reads them again. Changes nothing'],
        ['', 'No access', 'Cannot sign in through this group'],
      ].map(([v, name, desc]) => ({
        name,
        desc,
        on: cur === v,
        bd: cur === v ? '#b3161f' : '#ecd9d7',
        bg: cur === v ? '#fde8e6' : '#ffffff',
        pick: () => sel && put(key(sel.n), v),
      })),
      assigned: Object.entries(s.map as any).map(([k, right]) => ({
        name: gName(k),
        dir: dn(k.split('|')[0]),
        right,
        rl: 'Remove ' + gName(k),
        remove: () => put(k, ''),
      })),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Groups['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Groups" banner v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">Groups and rights</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            Pick a group in a directory, then make its members admins or users. Anyone outside these groups cannot sign in.
          </p>
        </div>
        <div className="row wrap" style={{ border: '1px solid #ecd9d7', borderRadius: '20px', overflow: 'clip', minHeight: '440px' }}>
          <div className="min-0 border-box col gap-16" style={{ flex: '1 1 230px', padding: '20px', background: '#fdf7f6' }}>
            <div className="col gap-6">
              <label htmlFor="dir" className="w-500">
                Directory
              </label>
              <select id="dir" value={v.dir} onChange={v.onDir} className="field">
                {v.dirOpts?.map((o, i) => (
                  <option key={i} value={o?.id}>
                    {o?.name}
                  </option>
                ))}
              </select>
            </div>
            <div role="group" aria-label="Folders" className="col gap-2">
              {v.ous?.map((o, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={o?.pick}
                  aria-pressed={o?.on}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '10px',
                    minHeight: '44px',
                    padding: `0 10px 0 ${o?.pad ?? ''}`,
                    border: '0',
                    borderRadius: '10px',
                    textAlign: 'left',
                    color: '#2a1210',
                    background: o?.bg,
                  }}
                >
                  <Icon name="folder" size={18} />
                  {o?.name}
                </button>
              ))}
            </div>
          </div>
          <div className="min-0 border-box col gap-16" style={{ flex: '2 1 300px', padding: '20px', borderLeft: '1px solid #ecd9d7' }}>
            <div className="col gap-6">
              <label htmlFor="gq" className="w-500">
                Find a group
              </label>
              <input id="gq" type="search" value={v.q} onChange={v.onQ} className="field" />
            </div>
            {v.isSso ? (
              <div className="col gap-8">
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="ng" className="w-500">
                    Add a group by its name
                  </label>
                  <input id="ng" type="text" value={v.newG} onChange={v.onNewG} className="field fs-14 mono" />
                  <span className="fs-14 muted">Exactly as the provider sends it.</span>
                </div>
                <div className="row wrap middle gap-8">
                  <button type="button" onClick={v.addG} disabled={v.noNewG} className="btn" style={{ textDecoration: 'none' }}>
                    Add
                  </button>
                </div>
              </div>
            ) : null}
            <div role="group" aria-label="Groups" className="col gap-2">
              {v.groups?.map((g: any, i: number) => (
                <button
                  key={i}
                  type="button"
                  onClick={g?.pick}
                  aria-pressed={g?.on}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '12px',
                    minHeight: '56px',
                    padding: '6px 10px',
                    border: '0',
                    borderRadius: '12px',
                    textAlign: 'left',
                    color: '#2a1210',
                    background: g?.bg,
                  }}
                >
                  <span className="grow min-0">
                    <span className="block w-600 break" style={{ lineHeight: '1.3' }}>
                      {g?.name}
                    </span>
                    <span className="block fs-14 muted">{g?.members}</span>
                  </span>
                  {g?.right ? (
                    <span
                      style={{
                        flex: 'none',
                        fontSize: '14px',
                        fontWeight: '600',
                        padding: '2px 10px',
                        borderRadius: '8px',
                        background: g?.chip,
                        color: g?.chipFg,
                      }}
                    >
                      {g?.right}
                    </span>
                  ) : null}
                </button>
              ))}
              {v.loading ? <p className="m-0 muted">Reading the directory</p> : null}
              {v.gErr ? (
                <p role="alert" className="m-0 bad break">
                  {v.gErr}
                </p>
              ) : null}
              {v.certErr ? (
                <div>
                  <button
                    type="button"
                    onClick={v.lookCerts}
                    className="inline-row middle centered gap-8 w-600 border-box ink"
                    style={{
                      minHeight: '42px',
                      padding: '0 20px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      border: '1px solid #ecd9d7',
                      background: '#ffffff',
                    }}
                  >
                    Look at its certificates
                  </button>
                </div>
              ) : null}
              {v.noGroups ? <p className="m-0 muted">{v.noText}</p> : null}
              {v.moreGroups ? (
                <p role="status" className="m-0 muted fs-15">
                  {v.moreGroups}
                </p>
              ) : null}
            </div>
          </div>
          <div className="min-0 border-box col gap-16" style={{ flex: '2 1 290px', padding: '20px', borderLeft: '1px solid #ecd9d7' }}>
            {v.hasSel ? (
              <>
                <div>
                  <h2 className="h2 break">{v.selName}</h2>
                  <div className="mono muted break" style={{ fontSize: '12px' }}>
                    {v.selDn}
                  </div>
                </div>
                <div role="group" aria-label="Right" className="col gap-8">
                  {v.rights?.map((r, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={r?.pick}
                      aria-pressed={r?.on}
                      style={{
                        minHeight: '64px',
                        padding: '8px 16px',
                        border: `2px solid ${r?.bd ?? ''}`,
                        borderRadius: '14px',
                        background: r?.bg,
                        color: '#2a1210',
                        textAlign: 'left',
                        lineHeight: '1.35',
                      }}
                    >
                      <strong className="w-600">{r?.name}</strong>
                      <br />
                      <span className="fs-14">{r?.desc}</span>
                    </button>
                  ))}
                </div>
              </>
            ) : null}
          </div>
        </div>
        <section className="col gap-12">
          <h2 className="h2">Who can sign in</h2>
          <div className="scroll-x">
            <table className="t left" style={{ width: '100%', minWidth: '600px' }}>
              <thead>
                <tr>
                  <th scope="col" className="th" style={{ width: '36%' }}>
                    Group
                  </th>
                  <th scope="col" className="th" style={{ width: '30%' }}>
                    Directory
                  </th>
                  <th scope="col" className="th" style={{ width: '16%' }}>
                    Right
                  </th>
                  <th scope="col" className="th" style={{ width: '18%' }}>
                    <br />
                  </th>
                </tr>
              </thead>
              <tbody>
                {v.assigned?.map((a, i) => (
                  <tr key={i}>
                    <th scope="row" className="w-600" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                      {a?.name}
                    </th>
                    <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>{a?.dir}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>{a?.right as React.ReactNode}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                      <button type="button" onClick={a?.remove} aria-label={a?.rl} className="btn" style={{ textDecoration: 'none' }}>
                        Remove
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        {v.noAdmin ? (
          <div role="alert" style={{ background: '#ffd9a8', color: '#5a3300', padding: '14px 18px', borderRadius: '14px' }}>
            {'Give at least one group the Admin right before saving, so someone can still manage '}
            {v.app}.
          </div>
        ) : null}
        <div className="row wrap middle gap-12">
          <button type="button" onClick={v.save} disabled={v.noAdmin} className="btn dark" style={{ textDecoration: 'none' }}>
            Save rights
          </button>
          <span aria-live="polite" className="muted">
            {v.note}
          </span>
        </div>
      </div>
    </Shell>
  );
}
