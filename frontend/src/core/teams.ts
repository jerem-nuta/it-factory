import { accName } from './accounts';
import { gName } from './nets';
import { S, me, short, uniq } from './state';
import type { Account, Subnet } from './answers';

export const teamName = (id?: string | null): string => S.teams.find((x) => x.id === id)?.name as any;

export const whoAnswers = (a: Account): string => (a.approval && a.approval.by && teamName(a.approval.by)) || 'Admins';

export const linkName = (k: string): string => {
  const [kind, id] = [k.slice(0, 1), k.slice(2)];
  return kind === 'a' ? accName(S.accounts.find((a) => a.id === id) || { name: 'A hidden account' }) : (S.servers.find((v) => v.id === id) || { f: id }).f;
};

// ---------- network
export const persons = (...more: string[]): string[] => uniq([...S.people, ...more, me()].filter(Boolean)).sort();

export const whoText = (x: Subnet): string =>
  x.who === 'all' ? 'Everyone' : x.who === 'user' ? (x.user === me() && x.right === 'manage' ? 'You manage it' : short(x.user)) : x.groups.map(gName).join(', ') || 'Admins only';
// stretched: two production sites, and up to two more (a witness site, a cloud...)
// "A and B", "A, B and C": the sites of a stretched subnet, read as a sentence
export const andList = (xs: string[]): string => (xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1]);
