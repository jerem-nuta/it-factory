import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act } from '../core/api';
import { clock, howLong, isoText, sinceWhen } from '../core/dates';
import { Base } from '../core/page';
import { S, me, readOnly, roToast } from '../core/state';
import { linkName, whoAnswers } from '../core/teams';
import type { AccountsDone, AccountsGone, ProjectAsk } from '../core/answers';

export interface ApprovalsState {
  no: null | string;
  why: string;
}

// ---------- approvals: passwords that need someone's agreement, and requests for projects
export class Approvals extends Base<ApprovalsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: ApprovalsState = { no: null, why: '' };
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      guard = (f: (() => void) | (() => Promise<AccountsGone | null>) | (() => Promise<AccountsDone | null>)) => () => (readOnly() ? roToast() : f());
    const plural = (n: number, w: string) => n + ' ' + w + (n === 1 ? '' : 's'),
      docs = (r: ProjectAsk) => {
        const u = (r.urls || []).length,
          f = (r.files || []).length;
        return u || f ? ' With ' + [u ? plural(u, 'link') : '', f ? plural(f, 'file') : ''].filter(Boolean).join(' and ') + '.' : '';
      };
    const span = (r: ProjectAsk) => 'From ' + isoText(r.start) + ' to ' + isoText(r.due) + '.' + (r.links.length ? ' Touches ' + r.links.map(linkName).join(', ') + '.' : '') + docs(r);
    const refusing = (id: string, path: string) => ({
      calm: s.no !== id,
      refusing: s.no === id,
      fid: 'no-' + id,
      no: guard(() => this.setState({ no: id, why: '' })),
      back: () => this.setState({ no: null }),
      sure: async () => {
        if (await act('POST', path + '/refuse', { note: s.why.trim() }, 'Request refused')) this.setState({ no: null });
      },
    });
    const todo = S.asks
      .filter((x) => x.status === 'wait' && x.canAnswer)
      .map((x) => ({
        title: x.whoName + ' asks for ' + x.acc,
        why: x.why,
        sub: 'For ' + howLong(x.hours) + '. Asked ' + sinceWhen(x.at) + '.',
        yl: 'Approve ' + x.whoName + ', ' + x.acc,
        nl: 'Refuse ' + x.whoName + ', ' + x.acc,
        yes: guard(() => act('POST', `/api/asks/${x.id}/approve`, undefined, 'Open until ' + clock(Date.now() + x.hours * 36e5))),
        ...refusing(x.id, `/api/asks/${x.id}`),
      }))
      .concat(
        admin
          ? S.preqs
              .filter((r) => r.status === 'wait' && r.who !== me())
              .map((r) => ({
                title: r.whoName + ' asks for a new project: ' + r.title,
                why: r.why,
                obj: r.objective || '',
                sub: span(r) + ' Asked ' + sinceWhen(r.at) + '.',
                yl: 'Approve ' + r.whoName + ', ' + r.title,
                nl: 'Refuse ' + r.whoName + ', ' + r.title,
                yes: guard(() => act('POST', `/api/project-requests/${r.id}/approve`, undefined, 'Project created')),
                ...refusing(r.id, `/api/project-requests/${r.id}`),
              }))
          : [],
      )
      .concat(
        S.manager
          ? S.dreqs
              .filter((r) => r.status === 'wait' && r.who !== me())
              .map((r) => ({
                title: r.whoName + ' asks to move the due date of ' + r.title,
                why: r.why,
                obj: '',
                sub: 'Critical project. From ' + isoText(r.old) + ' to ' + isoText(r.new) + '. Asked ' + sinceWhen(r.at) + '. Who answers: Managers.',
                yl: 'Approve ' + r.whoName + ', due date of ' + r.title,
                nl: 'Refuse ' + r.whoName + ', due date of ' + r.title,
                yes: guard(() => act('POST', `/api/due-requests/${r.id}/approve`, undefined, 'Due date moved to ' + isoText(r.new))),
                ...refusing(r.id, `/api/due-requests/${r.id}`),
              }))
          : [],
      );
    const wait = S.asks
      .filter((x) => x.status === 'wait' && x.mine)
      .map((x) => {
        const a = S.accounts.find((v) => v.id === x.account) || {};
        return {
          title: x.acc,
          why: x.why,
          sub: 'For ' + howLong(x.hours) + '. Asked ' + sinceWhen(x.at) + '. Who answers: ' + whoAnswers(a as any) + '.',
          cancel: guard(() => act('POST', `/api/asks/${x.id}/cancel`, undefined, 'Request cancelled')),
        };
      })
      .concat(
        S.preqs
          .filter((r) => r.status === 'wait' && r.who === me())
          .map((r) => ({
            title: 'New project: ' + r.title,
            why: r.why,
            obj: r.objective || '',
            sub: span(r) + ' Asked ' + sinceWhen(r.at) + '. Who answers: Admins.',
            cancel: guard(() => act('POST', `/api/project-requests/${r.id}/cancel`, undefined, 'Request cancelled')),
          })),
      )
      .concat(
        S.dreqs
          .filter((r) => r.status === 'wait' && r.who === me())
          .map((r) => ({
            title: 'Due date of ' + r.title,
            why: r.why,
            obj: '',
            sub: 'From ' + isoText(r.old) + ' to ' + isoText(r.new) + '. Asked ' + sinceWhen(r.at) + '. Who answers: Managers.',
            cancel: guard(() => act('POST', `/api/due-requests/${r.id}/cancel`, undefined, 'Request cancelled')),
          })),
      );
    const open = S.asks
      .filter((x) => x.status === 'open' && x.until! > Date.now())
      .map((x) => ({
        title: x.mine ? x.acc : x.whoName + ' uses ' + x.acc,
        why: x.why,
        sub: 'Until ' + clock(x.until as any) + '. Approved by ' + x.byName + '.',
        mine: x.mine && x.seeable,
        use: () => {
          S.sel = x.account;
        },
        cl: 'Close ' + x.acc + ' for ' + x.whoName,
        close: guard(() => act('POST', `/api/asks/${x.id}/close`, undefined, 'Access closed')),
      }));
    const past = S.asks
      .filter((x) => !['wait', 'open'].includes(x.status) || (x.status === 'open' && x.until! <= Date.now()))
      .map((x) => ({
        at: x.at,
        when: clock(x.at),
        acc: x.acc,
        person: x.whoName,
        why: x.why,
        res:
          x.status === 'cancelled'
            ? 'Cancelled'
            : x.status === 'refused'
              ? 'Refused by ' + x.byName + (x.note ? ': ' + x.note : '')
              : 'Approved by ' + x.byName + ', ' + (x.how || 'it closed by itself'),
      }))
      .concat(
        S.preqs
          .filter((r) => r.status !== 'wait')
          .map((r) => ({
            at: r.at,
            when: clock(r.at),
            acc: 'New project: ' + r.title,
            person: r.whoName,
            why: r.why,
            res: r.status === 'cancelled' ? 'Cancelled' : r.status === 'refused' ? 'Refused by ' + r.byName + (r.note ? ': ' + r.note : '') : 'Approved by ' + r.byName + ', project created',
          })),
      )
      .concat(
        S.dreqs
          .filter((r) => r.status !== 'wait')
          .map((r) => ({
            at: r.at,
            when: clock(r.at),
            acc: 'Due date of ' + r.title + ': ' + isoText(r.new),
            person: r.whoName,
            why: r.why,
            res: r.status === 'cancelled' ? 'Cancelled' + (r.note ? ': ' + r.note : '') : r.status === 'refused' ? 'Refused by ' + r.byName + (r.note ? ': ' + r.note : '') : 'Approved by ' + r.byName,
          })),
      )
      .sort((a, b) => b.at - a.at)
      .slice(0, 30);
    return {
      todo,
      wait,
      open,
      past,
      hasTodo: todo.length > 0,
      hasWait: wait.length > 0,
      hasOpen: open.length > 0,
      hasPast: past.length > 0,
      nothing: !todo.length && !wait.length && !open.length,
      why: s.why,
      onWhy: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ why: e.target.value }),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Approvals['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Approvals" v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">Approvals</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            Some passwords open only after someone else agrees, and new projects start once an admin agrees.
          </p>
        </div>
        {v.nothing ? <p className="m-0 muted">Nothing is waiting, and nothing is open.</p> : null}
        {v.hasTodo ? (
          <section className="col gap-16 min-0">
            <h2 className="h2">To answer</h2>
            <div className="col gap-8">
              {v.todo?.map((r: any, i) => (
                <div key={i} className="row wrap middle" style={{ gap: '14px 24px', padding: '18px 20px', borderRadius: '16px', background: '#eef1f8' }}>
                  <div className="min-0" style={{ flex: '1 1 340px' }}>
                    <div className="w-600 break" style={{ fontSize: '17px' }}>
                      {r?.title}
                    </div>
                    <div className="break">{r?.why}</div>
                    {r?.obj ? (
                      <div className="break ink" style={{ marginTop: '4px', whiteSpace: 'pre-wrap' }}>
                        {r?.obj}
                      </div>
                    ) : null}
                    <div className="fs-15 muted">{r?.sub}</div>
                  </div>
                  {r?.calm ? (
                    <div className="row wrap gap-8">
                      <button type="button" onClick={r?.yes} aria-label={r?.yl} className="btn main" style={{ textDecoration: 'none' }}>
                        Approve
                      </button>
                      <button type="button" onClick={r?.no} aria-label={r?.nl} className="btn" style={{ textDecoration: 'none' }}>
                        Refuse
                      </button>
                    </div>
                  ) : null}
                  {r?.refusing ? (
                    <div className="row wrap bottom gap-8" style={{ flex: '1 1 100%' }}>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 260px' }}>
                        <label htmlFor={r?.fid} className="w-500">
                          Reason
                        </label>
                        <input id={r?.fid} type="text" autoComplete="off" autoFocus={v.yes} value={v.why} onChange={v.onWhy} className="field" />
                      </div>
                      <button type="button" onClick={r?.sure} className="btn main" style={{ textDecoration: 'none' }}>
                        Refuse this request
                      </button>
                      <button type="button" onClick={r?.back} className="btn" style={{ textDecoration: 'none' }}>
                        Cancel
                      </button>
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          </section>
        ) : null}
        {v.hasWait ? (
          <section className="col gap-16 min-0">
            <h2 className="h2">You asked</h2>
            <div className="col gap-8">
              {v.wait?.map((r: any, i) => (
                <div key={i} className="row wrap middle" style={{ gap: '14px 24px', padding: '18px 20px', borderRadius: '16px', background: '#eef1f8' }}>
                  <div className="min-0" style={{ flex: '1 1 340px' }}>
                    <div className="w-600 break" style={{ fontSize: '17px' }}>
                      {r?.title}
                    </div>
                    <div className="break">{r?.why}</div>
                    {r?.obj ? (
                      <div className="break ink" style={{ marginTop: '4px', whiteSpace: 'pre-wrap' }}>
                        {r?.obj}
                      </div>
                    ) : null}
                    <div className="fs-15 muted">{r?.sub}</div>
                  </div>
                  <button type="button" onClick={r?.cancel} className="btn" style={{ textDecoration: 'none' }}>
                    Cancel the request
                  </button>
                </div>
              ))}
            </div>
          </section>
        ) : null}
        {v.hasOpen ? (
          <section className="col gap-16 min-0">
            <h2 className="h2">Open now</h2>
            <div className="col gap-8">
              {v.open?.map((r: any, i) => (
                <div key={i} className="row wrap middle" style={{ gap: '14px 24px', padding: '18px 20px', borderRadius: '16px', background: '#eef1f8' }}>
                  <div className="min-0" style={{ flex: '1 1 340px' }}>
                    <div className="w-600 break" style={{ fontSize: '17px' }}>
                      {r?.title}
                    </div>
                    <div className="break">{r?.why}</div>
                    {r?.obj ? (
                      <div className="break ink" style={{ marginTop: '4px', whiteSpace: 'pre-wrap' }}>
                        {r?.obj}
                      </div>
                    ) : null}
                    <div className="fs-15 muted">{r?.sub}</div>
                  </div>
                  <div className="row wrap gap-8">
                    {r?.mine ? (
                      <a onClick={r?.use} href="#Main" className="btn main">
                        Open in the vault
                      </a>
                    ) : null}
                    <button type="button" onClick={r?.close} aria-label={r?.cl} className="btn" style={{ textDecoration: 'none' }}>
                      Close now
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        ) : null}
        {v.hasPast ? (
          <section className="col gap-16 min-0">
            <h2 className="h2">History</h2>
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '760px' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th" style={{ width: '18%' }}>
                      When
                    </th>
                    <th scope="col" className="th" style={{ width: '18%' }}>
                      About
                    </th>
                    <th scope="col" className="th" style={{ width: '16%' }}>
                      Person
                    </th>
                    <th scope="col" className="th" style={{ width: '24%' }}>
                      Why
                    </th>
                    <th scope="col" className="th" style={{ width: '24%' }}>
                      Result
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.past?.map((r, i) => (
                    <tr key={i}>
                      <td className="td">{r?.when}</td>
                      <td className="td">
                        <span className="w-600">{r?.acc}</span>
                      </td>
                      <td className="td">{r?.person}</td>
                      <td className="td break">{r?.why}</td>
                      <td className="td break">{r?.res}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ) : null}
      </div>
    </Shell>
  );
}
