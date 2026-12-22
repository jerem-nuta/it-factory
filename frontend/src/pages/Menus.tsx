import { Shell, type ShellVals } from '../app/Shell';
import type { Shown } from '../core/shown';
import type { MenuLevel } from '../core/answers';
import { act } from '../core/api';
import { Base } from '../core/page';
import { S } from '../core/state';

// 2.6d: Administration, People, Menus and groups (Jerem, 20 December 2026, 07:35; sample 1 approved on 21 December 2026)
const WORD: Record<MenuLevel, string> = { hidden: 'Hidden', sees: 'Sees it', manages: 'Manages' };
const NEXT: Record<MenuLevel, MenuLevel> = { hidden: 'sees', sees: 'manages', manages: 'hidden' };
const LOOK: Record<MenuLevel, { bg: string; fg: string }> = {
  hidden: { bg: '#f1e7e5', fg: '#7a625e' },
  sees: { bg: '#e3ebff', fg: '#1d3aa8' },
  manages: { bg: '#dcf3e3', fg: '#14532d' },
};

interface MenusState {
  lines: Record<string, Record<string, MenuLevel>>;
  said: Record<string, string>;
  busy: boolean;
}
export class Menus extends Base<MenusState> {
  state: MenusState = { lines: {}, said: {}, busy: false };
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    return View(this.vals());
  }
  renderVals() {
    const m = S.menus,
      st = this.state,
      defs = m.menus || [],
      changed = Object.keys(st.lines).length > 0;
    const level = (g: string, k: string, was: MenuLevel): MenuLevel => (st.lines[g] && st.lines[g][k]) || was;
    return {
      defs: defs.map((d) => ({ key: d.key, label: d.label, later: d.later ? 'from ' + d.later : '', note: d.note })),
      admins: (m.admins || []).join(', ') || 'none',
      noGroups: !(m.groups || []).length,
      groups: (m.groups || []).map((g) => ({
        key: g.key,
        name: g.name,
        sub: g.right + (g.dir ? ' · ' + g.dir : ''),
        cells: defs.map((d) => {
          const lv = level(g.key, d.key, g.line[d.key] || 'sees');
          const nx = d.manage ? NEXT[lv] : lv === 'hidden' ? 'sees' : 'hidden';
          return {
            key: d.key,
            word: WORD[lv],
            look: LOOK[lv],
            aria: g.name + ', ' + d.label + ': ' + WORD[lv] + '. Change to ' + WORD[nx],
            turn: () => this.setState({ lines: { ...st.lines, [g.key]: { ...(st.lines[g.key] || {}), [d.key]: nx } } }),
          };
        }),
      })),
      changed,
      cantSave: !changed || st.busy,
      save: async () => {
        this.setState({ busy: true });
        const r = await act('PUT', '/api/menus', { lines: st.lines }, 'Saved');
        this.setState({ busy: false, lines: r ? {} : st.lines });
      },
      undo: () => this.setState({ lines: {} }),
      asks: (m.asks || []).map((a) => ({
        id: a.id,
        who: a.name,
        menu: (m.labels || {})[a.menu] || a.menu,
        why: a.why || 'No reason given',
        at: a.at.slice(0, 16).replace('T', ' '),
        groups: a.groups.join(', ') || 'no group',
        said: st.said[a.id] || '',
        onSaid: (e: React.ChangeEvent<HTMLInputElement>) => this.setState({ said: { ...st.said, [a.id]: e.target.value } }),
        close: async () => {
          await act('POST', `/api/menus/asks/${a.id}/answer`, { said: st.said[a.id] || '' }, 'Answered');
        },
      })),
      hasAsks: (m.asks || []).length > 0,
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Menus['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Menus" banner v={v as unknown as ShellVals}>
      <div className="grow border-box col gap-20" style={{ padding: '36px' }}>
        <div className="col gap-8">
          <h1 className="h1">Menus and groups</h1>
          <p className="m-0 muted" style={{ maxWidth: '860px' }}>
            Each directory group sees the menus given to it, and only those: no page by its address, no call of the menu, no result in Go to. Someone in several groups gets the widest one. Admins see
            everything ({v.admins}).
          </p>
          <p className="m-0 fs-15">
            <b>Hidden:</b> not in the menu. <b>Sees it:</b> its pages, for what the person or their team owns. <b>Manages:</b> also its part of Administration and its approvals. Press a cell to change
            it.
          </p>
        </div>
        {v.noGroups ? (
          <p className="m-0">No group has a right yet, other than Admin. Give rights in Groups and rights first.</p>
        ) : (
          <div style={{ overflowX: 'auto', border: '1px solid var(--line)', borderRadius: '16px' }}>
            <table aria-label="Menus of each group" style={{ width: '100%', borderCollapse: 'collapse', minWidth: '980px' }}>
              <thead>
                <tr>
                  <th scope="col" className="fs-13 muted w-500" style={{ textAlign: 'left', padding: '10px 14px', width: '170px' }}>
                    Directory group
                  </th>
                  {v.defs.map((d) => (
                    <th key={d.key} scope="col" title={d.note} className="fs-13 muted w-500" style={{ padding: '10px 4px', verticalAlign: 'bottom' }}>
                      {d.label}
                      {d.later ? <span className="block fs-12">{d.later}</span> : null}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {v.groups.map((g) => (
                  <tr key={g.key} style={{ borderTop: '1px solid var(--line)' }}>
                    <th scope="row" style={{ textAlign: 'left', padding: '10px 14px' }}>
                      <span className="block w-600">{g.name}</span>
                      <span className="block fs-12 muted w-400">{g.sub}</span>
                    </th>
                    {g.cells.map((c) => (
                      <td key={c.key} style={{ textAlign: 'center', padding: '6px 3px' }}>
                        <button
                          type="button"
                          onClick={c.turn}
                          aria-label={c.aria}
                          className="w-600 fs-12"
                          style={{ minWidth: '74px', minHeight: '34px', borderRadius: '8px', border: 0, background: c.look.bg, color: c.look.fg, cursor: 'pointer' }}
                        >
                          {c.word}
                        </button>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="row wrap middle gap-12" style={{ padding: '16px 20px', border: '1px solid var(--line)', borderRadius: '16px', background: 'var(--soft)' }}>
          <p className="m-0 grow" style={{ flex: '1 1 380px' }}>
            <b>Always there for everyone:</b> Vault, Approvals, Projects, IT demands, API forms, Check a file, Certificates. A group with no line here sees every menu, as before 2.6d.
          </p>
          <button type="button" onClick={v.undo} disabled={!v.changed} className="btn">
            Undo
          </button>
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark">
            Save
          </button>
        </div>
        {v.hasAsks ? (
          <section className="col gap-12" aria-label="Asked for a menu">
            <h2 className="m-0" style={{ fontSize: '20px' }}>
              Asked for a menu
            </h2>
            {v.asks.map((a) => (
              <div key={a.id} className="row wrap middle gap-12" style={{ padding: '14px 16px', border: '1px solid var(--line)', borderRadius: '14px' }}>
                <div className="grow min-0" style={{ flex: '1 1 320px' }}>
                  <b>{a.who}</b> asks for <b>{a.menu}</b>, {a.at}
                  <span className="block fs-14 muted break">
                    {a.why} · in {a.groups}
                  </span>
                </div>
                <input value={a.said} onChange={a.onSaid} aria-label={'Your answer to ' + a.who} placeholder="Your answer, for them" className="field" style={{ flex: '1 1 240px' }} />
                <button type="button" onClick={a.close} className="btn">
                  Answer and close
                </button>
              </div>
            ))}
          </section>
        ) : null}
      </div>
    </Shell>
  );
}
