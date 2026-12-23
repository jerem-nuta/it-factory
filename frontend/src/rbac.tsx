import { useState } from 'react';
import type { May, Rbac } from './core/accessto';
import { HOURS } from './core/dates';
import { Icon } from './core/icons';
import { S } from './core/state';
import { teamName } from './core/teams';

// 2.7a: the RBAC settings of an account, and where it shows (sample 11 of demo-2.7). In the form of an account, in Administration colours.
const CELL = { padding: '8px 10px', borderBottom: '1px solid var(--line)', textAlign: 'left' as const };
const MAY: [May, string][] = [
  ['copy', 'Copies it'],
  ['ask', 'Copies it, after an approval'],
];

export function RbacTable({ value, by, max, put, setBy, setMax }: { value: Rbac; by: string; max: number; put: (r: Rbac) => void; setBy: (t: string) => void; setMax: (n: number) => void }) {
  const left = S.teams.filter((t) => !value.rows.some((r) => r.team === t.id)),
    asks = value.others === 'ask' || (value.others === 'no' && value.rows.some((r) => r.may === 'ask'));
  return (
    <div className="col gap-12">
      <span className="w-500" id="rbac-t">
        RBAC settings
      </span>
      <div className="scroll-x">
        <table aria-labelledby="rbac-t" style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr>
              <th scope="col" className="muted w-500 fs-14" style={CELL}>
                Who
              </th>
              <th scope="col" className="muted w-500 fs-14" style={CELL}>
                May
              </th>
              <td style={CELL} />
            </tr>
          </thead>
          <tbody>
            {value.rows.map((r) => (
              <tr key={r.team}>
                <th scope="row" className="w-600 break" style={CELL}>
                  {teamName(r.team) || 'A team that is gone'}
                </th>
                <td style={CELL}>
                  <select
                    className="field"
                    style={{ width: '100%', minWidth: 0 }}
                    aria-label={`What ${teamName(r.team)} may do`}
                    value={r.may}
                    onChange={(e) => put({ ...value, rows: value.rows.map((x) => (x.team === r.team ? { ...x, may: e.target.value as May } : x)) })}
                  >
                    {MAY.map(([v, t]) => (
                      <option key={v} value={v}>
                        {t}
                      </option>
                    ))}
                  </select>
                </td>
                <td style={{ ...CELL, width: 44 }}>
                  <button type="button" className="icon-btn" aria-label={`Remove ${teamName(r.team)}`} onClick={() => put({ ...value, rows: value.rows.filter((x) => x.team !== r.team) })}>
                    <Icon name="close" size={16} />
                  </button>
                </td>
              </tr>
            ))}
            <tr>
              <th scope="row" className="w-500" style={CELL}>
                {value.rows.length ? 'Everyone else' : 'Everyone'}
              </th>
              <td style={CELL}>
                <select
                  className="field"
                  style={{ width: '100%', minWidth: 0 }}
                  aria-label={value.rows.length ? 'What everyone else may do' : 'What everyone may do'}
                  value={value.others}
                  onChange={(e) => put({ ...value, others: e.target.value as Rbac['others'] })}
                >
                  <option value="no">Does not see it</option>
                  {MAY.map(([v, t]) => (
                    <option key={v} value={v}>
                      {t}
                    </option>
                  ))}
                </select>
              </td>
              <td style={CELL} />
            </tr>
          </tbody>
        </table>
      </div>
      {S.teams.length ? (
        left.length ? (
          <select className="field" aria-label="Add a team" value="" onChange={(e) => e.target.value && put({ others: 'no', rows: [...value.rows, { team: e.target.value, may: 'copy' }] })}>
            <option value="">Add a team…</option>
            {left.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        ) : null
      ) : (
        <p className="m-0 muted fs-15">No team yet. A team is one or more directory groups: create one in Teams.</p>
      )}
      {value.others === 'copy' && value.rows.length ? <p className="m-0 bad fs-15">Everyone copies it: the teams above change nothing.</p> : null}
      {asks ? (
        <div className="row wrap gap-12">
          <label className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
            <span className="w-500">Who answers</span>
            <select id="apby" value={by} onChange={(e) => setBy(e.target.value)} className="field">
              <option value="">Admins</option>
              {S.teams.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </label>
          <label className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
            <span className="w-500">Open for at most</span>
            <select id="apmax" value={max} onChange={(e) => setMax(+e.target.value)} className="field">
              {HOURS.map(([v, t]) => (
                <option key={v} value={v}>
                  {t}
                </option>
              ))}
            </select>
          </label>
        </div>
      ) : null}
      <span className="fs-14 muted">
        {value.others === 'no' && !value.rows.length ? 'Admins only. ' : 'Admins see it, and do not have to ask. '}
        {asks ? 'Nobody can answer their own request. ' : ''}These settings follow the account everywhere: a server, an application or an environment only shows it.
      </span>
    </div>
  );
}

/** Where an account shows, beside its servers: whole environments, applications and other components. */
export function Places({ els, envs, asks, setEls, setEnvs }: { els: string[]; envs: string[]; asks: boolean; setEls: (x: string[]) => void; setEnvs: (x: string[]) => void }) {
  const [q, setQ] = useState<string | null>(null);
  const rank = (k: string) => (k === 'Application' ? 0 : /sql|oracle|mongo|maria|database/i.test(k) ? 1 : 2),
    words = (q || '').trim().toLowerCase().split(/\s+/),
    found =
      q === null
        ? []
        : S.elements
            .filter((e) => !els.includes(e.id) && words.every((w) => (e.name + ' ' + e.kind + ' ' + e.env).toLowerCase().includes(w)))
            .sort((a, b) => rank(a.kind) - rank(b.kind) || a.name.localeCompare(b.name))
            .slice(0, 7);
  return (
    <>
      <fieldset className="group">
        <legend className="w-500" style={{ padding: 0, marginBottom: 6 }}>
          A whole environment
        </legend>
        <div className="row wrap gap-8">
          {S.envNames.map((e) => (
            <label key={e} className="option" style={{ flex: '1 1 130px' }}>
              <input type="checkbox" className="check" checked={envs.includes(e)} onChange={() => setEnvs(envs.includes(e) ? envs.filter((x) => x !== e) : [...envs, e])} />
              {e}
            </label>
          ))}
        </div>
        {envs.length ? (
          <p className="muted fs-14 m-0">
            It shows on every server of {envs.join(' and ')}, and on those that join later: one password for many servers.{asks ? '' : ' An approval is wise here.'}
          </p>
        ) : null}
      </fieldset>
      <div className="col gap-8">
        <div className="row middle gap-12">
          <span className="w-500 grow">Applications and components</span>
          <button type="button" className="icon-btn dark" aria-label="Add an application or a component" aria-expanded={q !== null} onClick={() => setQ(q === null ? '' : null)}>
            <Icon name={q === null ? 'plus' : 'close'} />
          </button>
        </div>
        {q !== null ? (
          <div className="panel">
            <label className="col gap-6">
              <span className="w-500 fs-15">Find an application, a database or another component</span>
              <input type="text" className="field" autoFocus autoComplete="off" value={q} onChange={(e) => setQ(e.target.value)} />
            </label>
            <div role="group" aria-label="Suggestions" className="col gap-2">
              {found.map((e) => (
                <button
                  key={e.id}
                  type="button"
                  className="suggestion"
                  onClick={() => {
                    setEls([...els, e.id]);
                    setQ(null);
                  }}
                >
                  <span className="accent row">
                    <Icon name="plus" size={18} />
                  </span>
                  <span className="min-0">
                    <span className="block w-600 break">{e.name}</span>
                    <span className="block fs-14 muted">{[e.kind, e.env].filter(Boolean).join(', ')}</span>
                  </span>
                </button>
              ))}
              {found.length ? null : <p className="m-0 muted fs-15">Nothing matches.</p>}
            </div>
          </div>
        ) : null}
        <div className="row wrap gap-8">
          {els.map((id) => {
            const e = S.elements.find((x) => x.id === id);
            return (
              <button
                key={id}
                type="button"
                className="inline-row middle gap-8 border-box ink fs-15"
                style={{ minHeight: 44, padding: '0 12px', border: 0, borderRadius: 10, background: '#fde8e6' }}
                aria-label={'Remove ' + (e?.name || 'this component')}
                onClick={() => setEls(els.filter((x) => x !== id))}
              >
                {e ? e.name : 'A component that is gone'}
                <Icon name="close" size={16} />
              </button>
            );
          })}
          {els.length ? null : <span className="muted fs-15">None.</span>}
        </div>
      </div>
    </>
  );
}
