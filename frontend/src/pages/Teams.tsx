import { accName } from '../core/accounts';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, allGroups, groupOpts } from '../core/api';
import { byName } from '../core/comps';
import { gName } from '../core/nets';
import { Base } from '../core/page';
import { S } from '../core/state';

export interface TeamsState {
  d: null | { id: string; name: string; groups: string[] };
  del: boolean;
  add: any;
  aq: string;
  busy: boolean;
}

// ---------- teams (admins): one or more directory groups
export class Teams extends Base<TeamsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: TeamsState = { d: null, del: false, add: null, aq: '', busy: false };
  componentDidMount() {
    allGroups();
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      up = (o: { name: string }) => this.setState({ d: { ...d, ...o } as any, del: false });
    const taken = d && S.teams.some((x) => x.id !== d.id && x.name.toLowerCase() === d.name.trim().toLowerCase());
    return {
      listing: !d,
      editing: !!d,
      title: !d ? 'Teams' : d.id ? 'Edit ' + (S.teams.find((x) => x.id === d.id) || d).name : 'New team',
      subtitle: d ? '' : 'A team sees the accounts you give it. Its people come from your directory, and can sign in as users.',
      has: S.teams.length > 0,
      none: !S.teams.length,
      add: () => this.setState({ d: { id: '', name: '', groups: [] }, del: false, add: null, aq: '' }),
      rows: S.teams
        .slice()
        .sort(byName)
        .map((x) => ({
          name: x.name,
          el: 'Edit ' + x.name,
          groups: x.groups.map(gName).join('\n'),
          accounts:
            S.accounts
              .filter((a) => (a.teams || []).includes(x.id))
              .map(accName)
              .join(', ') || 'None yet',
          edit: () => this.setState({ d: { ...x }, del: false, add: null, aq: '' }),
        })),
      name: d ? d.name : '',
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ name: e.target.value.slice(0, 40) }),
      taken: taken ? 'Another team already has this name.' : '',
      groups: d ? d.groups.map((g: any) => ({ name: gName(g), label: 'Remove group ' + gName(g), remove: () => up({ groups: d.groups.filter((z: any) => z !== g) } as any) })) : [],
      cg: this.combo(
        'cg',
        groupOpts().filter((g) => !d || !d.groups.includes(g.id)),
        (id) => up({ groups: d!.groups.concat(id) } as any),
        null,
        'Groups come from the directories in Directories.',
      ),
      cantSave: !d || !d.name.trim() || taken || !d.groups.length || s.busy,
      cancel: () => this.setState({ d: null }),
      save: async () => {
        this.setState({ busy: true });
        const r = await act(d!.id ? 'PUT' : 'POST', `/api/teams${d!.id ? '/' + d!.id : ''}`, { name: d!.name.trim(), groups: d!.groups }, 'Team saved');
        this.setState((r ? { d: null, busy: false } : { busy: false }) as any);
      },
      canDel: !!d && !!d.id,
      delLabel: s.del ? 'Click again to delete' : 'Delete team',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', `/api/teams/${d!.id}`, undefined, 'Team deleted')) this.setState({ d: null });
        else this.setState({ del: false });
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Teams['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Teams" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
          {v.listing ? (
            <button type="button" onClick={v.add} className="btn dark" style={{ textDecoration: 'none' }}>
              <Icon name="plus" />
              Add a team
            </button>
          ) : null}
        </div>
        {v.listing ? (
          <>
            {v.has ? (
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '820px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th" style={{ width: '18%' }}>
                        Team
                      </th>
                      <th scope="col" className="th" style={{ width: '28%' }}>
                        Groups of your directory
                      </th>
                      <th scope="col" className="th" style={{ width: '42%' }}>
                        Accounts it can see
                      </th>
                      <th scope="col" className="th" style={{ width: '12%' }}>
                        <br />
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.rows?.map((r, i) => (
                      <tr key={i}>
                        <th scope="row" className="w-600" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                          {r?.name}
                        </th>
                        <td className="td pre-line break">{r?.groups}</td>
                        <td className="td break">{r?.accounts}</td>
                        <td className="td">
                          <button type="button" onClick={r?.edit} aria-label={r?.el} className="btn" style={{ textDecoration: 'none' }}>
                            Edit
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            {v.none ? <p className="m-0 muted">No team yet. Add one, then choose it in an account.</p> : null}
          </>
        ) : null}
        {v.editing ? (
          <div className="col gap-24" style={{ maxWidth: '620px' }}>
            <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
              <label htmlFor="tn" className="w-500">
                Name
              </label>
              <input id="tn" type="text" autoComplete="off" value={v.name} onChange={v.onName} className="field" />
            </div>
            {v.taken ? (
              <p role="alert" className="m-0 bad fs-15">
                {v.taken}
              </p>
            ) : null}
            <div className="col gap-8">
              <span className="w-500">Groups of your directory</span>
              <div className="row wrap gap-8">
                {v.groups?.map((x: any, i: number) => (
                  <button
                    key={i}
                    type="button"
                    onClick={x?.remove}
                    aria-label={x?.label}
                    className="inline-row middle gap-8 border-box ink fs-15"
                    style={{ minHeight: '44px', padding: '0 12px', border: '0', borderRadius: '10px', background: '#fde8e6' }}
                  >
                    {x?.name}
                    <Icon name="close" size={16} />
                  </button>
                ))}
                <button type="button" aria-label="Add a group" aria-expanded={v.cg?.open} onClick={v.cg?.toggle} className="icon-btn dark">
                  <Icon name="plus" />
                </button>
              </div>
              {v.cg?.open ? (
                <div className="panel">
                  <label htmlFor="cg-q" className="w-500 fs-15">
                    Find a group
                  </label>
                  <input id="cg-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                  <div role="group" aria-label="Suggestions" className="col gap-2">
                    {v.cg?.opts?.map((o, i) => (
                      <button key={i} type="button" onClick={o?.pick} className="suggestion">
                        <span className="accent row">
                          <Icon name="plus" size={18} />
                        </span>
                        <span className="min-0">
                          <span className="block w-600 break">{o?.name}</span>
                          <span className="block fs-14 muted">{o?.sub}</span>
                        </span>
                      </button>
                    ))}
                    {v.cg?.none ? (
                      <p className="m-0 muted fs-15">
                        {'Nothing matches. '}
                        {v.cg?.hint}
                      </p>
                    ) : null}
                  </div>
                </div>
              ) : null}
              <span className="fs-14 muted">Everyone in one of these groups is in the team, and can sign in as a user.</span>
            </div>
            <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #ecd9d7', paddingTop: '24px' }}>
              <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
                Save team
              </button>
              <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
                Cancel
              </button>
              <span className="grow" />
              {v.canDel ? (
                <button type="button" onClick={v.del} className="btn danger" style={{ textDecoration: 'none' }}>
                  {v.delLabel}
                </button>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>
    </Shell>
  );
}
