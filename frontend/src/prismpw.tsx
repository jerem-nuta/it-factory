import { useEffect, useState } from 'react';
import { call } from './core/api';
import { isoText } from './core/dates';
import { ALERT, AMBER, GREEN, LOOK, why } from './core/library';

// 2.7e (Jerem, 24 December 2026, 11:46: "rotate admin password automaticaly and update on vault for pc and pe"): the first part, reading only.
// What each Prism Central says of its system users: when each password was changed, when it ends, whether it is still the one Nutanix
// ships, and the vault account kept for it. No password is read and none is changed here.
interface Row {
  user: string;
  type: string;
  what: string;
  where: string;
  host: string;
  says: string;
  bad: boolean;
  changed: string;
  ends: string;
  left: number | null;
  vault: string;
  admin: boolean;
}
interface View {
  pcs: { pc: string; at: string; v: string; read: boolean; rows: Row[] }[];
  n: { all: number; default: number; soon: number; novault: number };
  soon: number;
}
const RED = { ...GREEN, background: '#fde8e6', color: '#7a0f15' };
const Tile = ({ t, n, note }: { t: string; n: number; note: string }) => (
  <div className="card col gap-4" style={{ flex: '1 1 180px', padding: '14px 18px' }}>
    <small className="muted">{t}</small>
    <b style={{ fontSize: 22 }}>{n}</b>
    <small className="muted">{note}</small>
  </div>
);
const ends = (r: Row, soon: number) =>
  r.left === null ? null : (
    <span style={r.left < 0 ? RED : r.left <= soon ? AMBER : GREEN}>{r.left < 0 ? 'Ended' : r.left === 0 ? 'Ends today' : `Ends in ${r.left} day${r.left === 1 ? '' : 's'}`}</span>
  );

export function PrismPasswords() {
  const [v, setV] = useState<View | null>(null),
    [err, setErr] = useState('');
  useEffect(() => {
    call('GET', '/api/admin/prism-passwords').then(setV, (e) => setErr(why(e)));
  }, []);
  if (err)
    return (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    );
  if (!v) return <p className="m-0 muted">Reading…</p>;
  return (
    <div className="col gap-18">
      <div className="row wrap gap-12">
        <Tile t="System users" n={v.n.all} note="As Prism Central lists them" />
        <Tile t="Password of Nutanix" n={v.n.default} note="Still the one it ships with" />
        <Tile t="Ending soon" n={v.n.soon} note={`Within ${v.soon} days, or ended`} />
        <Tile t="Admin not in the vault" n={v.n.novault} note="Of a Prism Central or a cluster" />
      </div>
      <p style={LOOK}>
        Reading only. IT Factory changes none of these passwords yet: the change of the admin passwords, by hand then on a schedule, comes after this reading has run on your Prism Central.
      </p>
      {v.pcs.map((p) => (
        <section key={p.pc} className="card col gap-10" aria-label={p.pc}>
          <h2 className="h2">{p.pc}</h2>
          {!p.read ? (
            <p className="m-0 muted">
              This Prism Central did not give its system users at its last reading: its API has no such list (clustermgmt, system-user-passwords), or the account that reads may not see it. Components,
              Read now asks again.
            </p>
          ) : !p.rows.length ? (
            <p className="m-0 muted">It lists no system user.</p>
          ) : (
            <ul className="col m-0" style={{ listStyle: 'none', padding: 0 }}>
              {p.rows.map((r, i) => (
                <li key={i} className="row wrap gap-12" style={{ padding: '12px 0', borderTop: i ? '1px solid var(--line)' : undefined, alignItems: 'flex-start' }}>
                  <div className="col gap-2" style={{ flex: '1 1 200px', minWidth: 0 }}>
                    <b style={{ overflowWrap: 'anywhere' }}>{r.user}</b>
                    <small className="muted" style={{ overflowWrap: 'anywhere' }}>
                      {r.what}
                      {r.where ? `, ${r.where}` : ''}
                      {r.host && r.host !== r.where ? `, ${r.host}` : ''}
                    </small>
                  </div>
                  <div className="col gap-4" style={{ flex: '1 1 170px' }}>
                    <span>
                      <span style={r.bad ? RED : GREEN}>{r.says || 'Not said'}</span>
                    </span>
                    <small className="muted">{r.changed ? `Changed on ${isoText(r.changed.slice(0, 10))}` : 'Never changed, or not said'}</small>
                  </div>
                  <div style={{ flex: '0 1 150px' }}>{ends(r, v.soon)}</div>
                  <div style={{ flex: '1 1 180px', minWidth: 0 }}>
                    {r.vault ? (
                      <small style={{ overflowWrap: 'anywhere' }}>In the vault: {r.vault}</small>
                    ) : r.admin ? (
                      <span style={AMBER}>Not in the vault</span>
                    ) : (
                      <small className="muted">Not kept in the vault</small>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
          {p.at ? <small className="muted">Read on {isoText(p.at.slice(0, 10))}, with the reading of this Prism Central.</small> : null}
        </section>
      ))}
      {v.pcs.length ? null : <p style={LOOK}>No Prism Central in Components yet.</p>}
    </div>
  );
}
