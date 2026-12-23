// 2.7a: the card Access (accesscard.tsx): what the server answers, and what is worked out from it. Tested in test/accessto.test.mjs.
export interface AccessRow {
  id: string;
  name: string;
  use: string;
  desc: string;
  where: string; // where it comes from; "": linked to this very thing
  env: string; // which of its passwords
  has: boolean;
  key: boolean;
  st: 'ok' | 'ask' | 'wait' | 'open';
  until: number | null;
  max: number;
  by: string;
}
export interface AccessAnswer {
  of: string;
  n: number;
  groups: { title: string; rows: AccessRow[] }[];
}
export type AccessKind = 'c' | 'v' | 's' | 'e';

/** Under the name: what the account is for, then where it comes from. */
export const under = (r: AccessRow): string => [r.use, r.desc, r.where].filter(Boolean).join(' · ');

/** The word and the colours of its state. */
export const state = (r: AccessRow, clock: (ms: number) => string): { t: string; bg: string; fg: string } =>
  r.st === 'ask'
    ? { t: 'Needs an approval', bg: '#fff0bf', fg: '#5a3d00' }
    : r.st === 'wait'
      ? { t: 'Waiting for ' + r.by, bg: '#e6eaf3', fg: '#2b3757' }
      : r.st === 'open'
        ? { t: r.until ? 'Open until ' + clock(r.until) : 'Open for you', bg: '#e3e9ff', fg: '#1c3bb8' }
        : { t: 'Authorized', bg: '#e0f3e8', fg: '#14532d' };

/** The call that takes an account off this thing, when it was linked to it itself. */
export const offCall = (
  kind: AccessKind,
  id: string,
  a: { id: string; els?: string[]; envs?: string[]; srv: string[] } | undefined,
): { method: 'POST' | 'DELETE'; path: string; body?: { element?: string; env?: string } } | null =>
  !a
    ? null
    : kind === 'c' && a.els?.includes(id)
      ? { method: 'POST', path: `/api/accounts/${a.id}/remove`, body: { element: id } }
      : kind === 'e' && a.envs?.includes(id)
        ? { method: 'POST', path: `/api/accounts/${a.id}/remove`, body: { env: id } }
        : kind === 's' && a.srv.includes(id)
          ? { method: 'DELETE', path: `/api/accounts/${a.id}/servers/${id}` }
          : null;

/** What links an account to this thing; a VM of a reading has nothing to link to: its row in Environments, or its application. */
export const onBody = (kind: AccessKind, id: string): { element?: string; env?: string; server?: string } | null =>
  kind === 'c' ? { element: id } : kind === 'e' ? { env: id } : kind === 's' ? { server: id } : null;

// ---------- RBAC settings of an account (sample 11): who, and what they may do; kept as teams, restricted and approval, as before
export type May = 'copy' | 'ask';
export interface Rbac {
  rows: { team: string; may: May }[];
  others: 'no' | May;
}
export interface Kept {
  restricted: boolean;
  teams: string[];
  approval: { by: string; max: number; free?: string[] } | null;
}

/** The table, from what is kept. */
export const rbacOf = (a: Kept): Rbac => {
  const free = a.approval?.free || [];
  if (a.restricted) return { rows: [], others: 'no' };
  if (a.teams.length) return { rows: a.teams.map((team) => ({ team, may: a.approval && !free.includes(team) ? 'ask' : 'copy' })), others: 'no' };
  return { rows: free.map((team) => ({ team, may: 'copy' })), others: a.approval ? 'ask' : 'copy' };
};

/** What to keep, from the table; by and max: who answers, and for how long at most. */
export const keptOf = (r: Rbac, by: string, max: number): Kept => {
  const asks = r.others === 'ask' || (r.others === 'no' && r.rows.some((x) => x.may === 'ask')),
    free = r.rows.filter((x) => x.may === 'copy').map((x) => x.team);
  return {
    restricted: r.others === 'no' && !r.rows.length,
    teams: r.others === 'no' ? r.rows.map((x) => x.team) : [],
    approval: asks ? { by, max, ...(free.length ? { free } : {}) } : null,
  };
};
