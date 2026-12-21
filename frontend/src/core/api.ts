// Talking to the server. call() knows each route: what it takes and what it answers (answers.ts).
import type { Answers, Dir, Takes } from './answers';
import { forgetKept, look } from './kept';
import { gName } from './nets';
import { go } from './router';
import { GROUPS, NOBODY, S, set, toast } from './state';
import type { Choice } from './page';
import { Refused, errorText } from './words';

export type Method = 'GET' | 'POST' | 'PUT' | 'DELETE';
// `/api/clusters/${id}/vms?x=1` is the route "/api/clusters/{}/vms" of answers.ts
type Step<S extends string> = string extends S ? '{}' : S;
type Steps<P extends string> = P extends `${infer A}/${infer B}` ? `${Step<A>}/${Steps<B>}` : Step<P>;
type Route<M extends Method, P extends string> = `${M} ${P extends `${infer A}?${string}` ? Steps<A> : Steps<P>}`;
export type ApiAnswer<M extends Method, P extends string> = Route<M, P> extends keyof Answers ? Answers[Route<M, P>] : any;
export type ApiBody<M extends Method, P extends string> = Route<M, P> extends keyof Takes ? Takes[Route<M, P>] : unknown;

export async function call<M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean): Promise<ApiAnswer<M, P>> {
  const headers: Record<string, string> = {},
    o: RequestInit = { method, headers, credentials: 'same-origin' };
  let r: Response;
  if (method !== 'GET') headers['X-It-Factory'] = '1';
  if (background) headers['X-It-Factory-Background'] = '1'; // 2.3: a read by itself does not keep the session open
  if (body instanceof FormData) o.body = body;
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    o.body = JSON.stringify(body);
  }
  try {
    r = await fetch(path, o);
  } catch (e) {
    throw Error(S.app + ' does not answer. Check your connection.', { cause: e });
  }
  if (r.ok && !/json/.test(r.headers.get('content-type') || '')) {
    const file = { blob: await r.blob(), name: (/filename="([^"]+)"/.exec(r.headers.get('content-disposition') || '') || [])[1] };
    return file as ApiAnswer<M, P>;
  }
  let d: Record<string, any>;
  try {
    d = await r.json();
  } catch (e) {
    d = { error: 'The server answered ' + r.status + '.' };
  }
  if (r.ok) return d as ApiAnswer<M, P>;
  if (r.status === 401 && path !== '/api/login') {
    if (S.ready) {
      signedOut();
      S.loginMsg = 'You were signed out. Sign in again.';
    }
    throw Error(d.error);
  }
  if (d.closed) set({ closed: d.closed, ready: true, role: 'User' });
  if (d.red && d.red.on && !(S.red && S.red.member)) set({ redShut: d.red, ready: true }); // 2.6d: closed by the red team
  throw new Refused(d.error || 'Something went wrong.', r.status, d); // 2.3c: the status, for a confirmation (409)
}

// a change: the server answers with the fresh content of every page
export async function act<M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, ok?: string): Promise<ApiAnswer<M, P> | null> {
  try {
    const d: any = await call(method, path, body);
    if (d.state) set(d.state);
    if (ok) toast(ok);
    return d;
  } catch (e) {
    toast(errorText(e));
    return null;
  }
}

export async function load() {
  try {
    const d = await call('GET', '/api/state');
    set({ ...d, ready: true, closed: null, redShut: null });
    return true;
  } catch (e) {
    return false;
  }
}

export function signedOut() {
  forgetKept();
  const { app, pub, started } = S;
  for (const k of Object.keys(S)) delete (S as unknown as Record<string, unknown>)[k];
  Object.assign(S, NOBODY(), { app, pub, started, loginMsg: '' });
  go('Login');
  set({});
}

export async function signOut(e?: { preventDefault(): void }) {
  if (e) e.preventDefault();
  try {
    await call('POST', '/api/logout');
  } catch (x) {}
  await look();
  signedOut();
}

export async function readGroups(id: string, q = '') {
  const d = await call('GET', `/api/dirs/${id}/groups?q=${encodeURIComponent(q)}`);
  if (!q) GROUPS[id] = d.groups;
  return d;
}

export const isLdap = (d: Pick<Dir, 'type'>) => !/SAML|OpenID/.test(d.type);

// read again each time a page needs them: a group just created in the directory shows up without reloading the page
export async function allGroups() {
  if (S.role !== 'Admin') return;
  await Promise.all(
    S.dirs
      .filter((d) => d.on && isLdap(d))
      .map((d) =>
        readGroups(d.id).catch(() => {
          if (!GROUPS[d.id]) GROUPS[d.id] = [];
        }),
      ),
  );
  set({});
}

export const groupOpts = (): Choice[] => {
  const dn = (id: string) => (S.dirs.find((d) => d.id === id) || { name: '' }).name,
    all = new Map<string, Choice>();
  Object.keys(S.map).forEach((k) => all.set(k, { id: k, name: gName(k), sub: dn(k.split('|')[0]) }));
  Object.entries(GROUPS).forEach(([id, l]) => l.forEach((g) => all.set(id + '|' + g.n, { id: id + '|' + g.n, name: g.n, sub: dn(id) })));
  return [...all.values()].sort((a, b) => a.name.localeCompare(b.name));
};

// 2.4f: the first server of a directory whose certificate IT Factory does not trust, as address:port, for "Look at its
// certificates". StartTLS starts on the LDAP port: its certificates are read on 636, where a domain controller sends the same.
export const untrustedAt = (text?: string | null, d?: { servers?: string[]; enc?: string } | null) => {
  const m = /([A-Za-z0-9._-]+): its certificate is not signed by a trusted CA/.exec(text || '');
  if (!m) return '';
  const at = ((d && d.servers) || []).map((x) => String(x).trim()).find((x) => x.split(':')[0].toLowerCase() === m[1].toLowerCase());
  return at && at.includes(':') && d?.enc !== 'StartTLS' ? at : m[1] + ':636';
};

// why a sign-in through a provider such as Authentik did not work
export function cookieMessage() {
  const m = /(?:^|; )itfactory_message="?([^;"]*)/.exec(document.cookie);
  if (!m) return '';
  document.cookie = 'itfactory_message=; max-age=0; path=/';
  try {
    return decodeURIComponent(m[1]);
  } catch (e) {
    return '';
  }
}
