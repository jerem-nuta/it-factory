import { accName } from './accounts';
import { errorText } from './words';
import { call } from './api';
import { copyLater, copyText, download } from './browser';
import { S, set, toast } from './state';
import type { Comp } from './answers';
import type { MouseEvent } from 'react';
export type WayKind = 'web' | 'ssh' | 'scp' | 'rdp' | 'vnc' | 'telnet' | 'other';
export interface Way {
  kind: string;
  label?: string;
  host?: string;
  port?: string | number | null;
  extra?: string;
  url?: string;
  user?: string;
}

// ---------- how to access it (1.2, ways in before 1.6): how to open a component
// The usual ways into Nutanix (2.0b): a CVM by its address, SSH as admin or nutanix; a cluster: Prism Element on its name or virtual IP,
// and SSH on its virtual IP as admin or nutanix (it lands on the Prism leader CVM); a Prism Central: Prism on its name and on its address,
// SSH as admin or nutanix. Who signs in to Prism: admin, a local account, or user@domain of the directory. The same as prism_import.py.
export const PRISM_USER = 'admin, a local account or user@domain';

export const NX_KINDS = ['AHV cluster', 'Nutanix ESXi cluster', 'Nutanix Hyper-V cluster'];

export const WAYS: Record<string, [name: string, port: number | string, extra: string, example: string]> = {
  web: ['Web page', 443, 'Path, optional', '/'],
  ssh: ['SSH', 22, 'User', 'root'],
  scp: ['SCP', 22, 'User', 'nutanix'],
  rdp: ['RDP', 3389, 'User', 'MYHOMELAB\\admin'],
  vnc: ['VNC', 5900, '', ''],
  telnet: ['Telnet', 23, '', ''],
  other: ['Other link', '', '', ''],
};

// what the usual open ports of a scan are
export const PORT_WAYS: Record<number, [WayKind, string]> = {
  443: ['web', ''],
  8443: ['web', ''],
  80: ['web', ''],
  8080: ['web', ''],
  9440: ['web', 'Prism'],
  8006: ['web', 'Proxmox'],
  5480: ['web', 'Appliance'],
  22: ['ssh', ''],
  3389: ['rdp', ''],
  5900: ['vnc', ''],
  5901: ['vnc', ''],
  23: ['telnet', ''],
};

export const wayPort = (w: Way): number => (w.port === '' || w.port == null ? (WAYS[w.kind][1] as any) : +w.port);

export const bracket = (h_: string): string => (h_.includes(':') ? '[' + h_ + ']' : h_);

export function wayLink(w: Way): string {
  const host = bracket((w.host || '').trim()),
    port = wayPort(w),
    x = (w.extra || '').trim();
  if (w.kind === 'other') return /^[a-z][a-z0-9+.-]*:\/\//i.test((w.url || '').trim()) ? w.url!.trim() : '';
  if (!host) return '';
  if (w.kind === 'web') return (port === 80 || port === 8080 ? 'http' : 'https') + '://' + host + ([80, 443].includes(port) ? '' : ':' + port) + (x ? (x.startsWith('/') ? x : '/' + x) : '/');
  if (w.kind === 'ssh') return 'ssh://' + (x ? encodeURIComponent(x) + '@' : '') + host + (port === 22 ? '' : ':' + port);
  if (w.kind === 'scp') return 'scp://' + (x ? encodeURIComponent(x) + '@' : '') + host + (port === 22 ? '' : ':' + port) + '/';
  if (w.kind === 'vnc') return 'vnc://' + host + ':' + port;
  if (w.kind === 'telnet') return 'telnet://' + host + (port === 23 ? '' : ':' + port);
  return 'rdp://full%20address=s:' + host + ':' + port;
}

export function wayCmd(w: Way): string {
  const host = bracket((w.host || '').trim()),
    port = wayPort(w),
    x = (w.extra || '').trim();
  if (!host || w.kind === 'web' || w.kind === 'other') return '';
  if (w.kind === 'ssh') return 'ssh ' + (port === 22 ? '' : '-p ' + port + ' ') + (x ? x + '@' : '') + host;
  if (w.kind === 'scp') return 'scp ' + (port === 22 ? '' : '-P ' + port + ' ') + 'FILE ' + (x ? x + '@' : '') + host + ':';
  if (w.kind === 'rdp') return 'mstsc /v:' + host + (port === 3389 ? '' : ':' + port);
  if (w.kind === 'vnc') return 'vncviewer ' + host + '::' + port;
  return 'telnet ' + host + (port === 23 ? '' : ' ' + port);
}

export const wayName = (w: Way): string => (w.label || '').trim() || WAYS[w.kind][0];

// the buttons of a component: a link that opens the program, and the command to copy. RDP is a small .rdp file, which every Remote Desktop opens.
export const wayButtons = (c: Comp) =>
  (c.access || [])
    .filter((w) => wayLink(w))
    .map((w, k) => {
      const href = wayLink(w),
        cmd = wayCmd(w),
        name = wayName(w),
        web = w.kind === 'web' || (w.kind === 'other' && /^https?:/i.test(href));
      const rdp =
        w.kind === 'rdp'
          ? 'full address:s:' + bracket(w.host!.trim()) + ':' + wayPort(w) + '\r\n' + ((w.extra || '').trim() ? 'username:s:' + w.extra!.trim() + '\r\n' : '') + 'prompt for credentials:i:1\r\n'
          : '';
      return {
        name,
        sub: (w.kind === 'web' || w.kind === 'other' ? href.replace(/^https?:\/\//, '') : cmd) + (w.kind === 'web' && (w.user || '').trim() ? '  ·  user ' + w.user!.trim() : ''),
        href,
        target: web ? '_blank' : '_self',
        al: 'Open ' + c.name + ' with ' + name + (web ? ', in a new tab' : ''),
        go: rdp
          ? (e: React.MouseEvent<HTMLAnchorElement, MouseEvent>) => {
              e.preventDefault();
              download(((w.host || '').trim().split('.')[0] || c.name).replace(/[^A-Za-z0-9._-]+/g, '-') + '.rdp', rdp);
            }
          : () => {},
        cmd,
        copy: () => copyText(cmd, 'Command'),
        cl: 'Copy the command ' + cmd,
        ...signIn(c, w, k),
      };
    });

// 2.1: next to Open, the user name and the password of a vault account that signs in there: an account linked to its row in
// Environments, that this person may see. The password comes through the vault, with its rules (approval) and in Activity; it is
// cleared from the clipboard after 30 seconds. A browser cannot fill another site's sign-in form: this is the safe way.
let clearing: ReturnType<typeof setTimeout>;
export async function copyPassword(a: { id: string; name: string }, env: string): Promise<void> {
  const got = await copyLater(async () => {
    try {
      return (await call('POST', `/api/accounts/${a.id}/reveal`, { env, how: 'copy' })).value;
    } catch (e) {
      toast(errorText(e));
      return null;
    }
  }, 'Password of ' + a.name);
  if (!got) return;
  clearTimeout(clearing);
  clearing = setTimeout(() => {
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText('').catch(() => {});
  }, 30000);
  setTimeout(() => toast('Password of ' + a.name + ' copied. It leaves the clipboard in 30 seconds.'), 50);
}
/** 2.7a: open a component with one account: SSH with its user name, else Remote Desktop, else its web page. */
export function openAs(c: Comp, name: string): { t: string; al: string; href: string; target: string; go?: (e: { preventDefault: () => void }) => void } | null {
  const w = ['ssh', 'rdp', 'web'].map((k) => (c.access || []).find((x) => x.kind === k && wayLink(x))).find(Boolean);
  if (!w) return null;
  const al = 'Open ' + c.name + ' as ' + name;
  if (w.kind === 'web') return { t: 'Open the page', al: 'Open the page of ' + c.name + ', in a new tab', href: wayLink(w), target: '_blank' };
  if (w.kind === 'ssh') return { t: 'Open SSH', al: al + ', with SSH', href: wayLink({ ...w, extra: name }), target: '_self' };
  return {
    t: 'Open RDP',
    al: al + ', with Remote Desktop',
    href: wayLink(w),
    target: '_self',
    go: (e) => {
      e.preventDefault();
      const host = w.host!.trim();
      download(
        (host.split('.')[0] || c.name).replace(/[^A-Za-z0-9._-]+/g, '-') + '.rdp',
        'full address:s:' + bracket(host) + ':' + wayPort(w) + '\r\nusername:s:' + name + '\r\nprompt for credentials:i:1\r\n',
      );
    },
  };
}
export function signIn(c: Comp, w: Way, k: number) {
  if (!['web', 'ssh', 'rdp'].includes(w.kind)) return { sign: false };
  const names = new Set([...(c.fqdns || []), ...(c.ips || []), (w.host || '').trim()].map((x) => String(x).toLowerCase()).filter(Boolean));
  const rows = S.servers.filter(
    (x) =>
      names.has(x.f.toLowerCase()) ||
      String(x.ip || '')
        .split(/[\s,;]+/)
        .some((ip) => names.has(ip.toLowerCase())),
  );
  const accs = S.accounts.filter((a) => a.has.length && a.srv.some((id) => rows.some((x) => x.id === id)));
  if (!accs.length) return { sign: false };
  const key = c.id + '#' + k,
    a = accs.find((x) => x.id === S.signAs?.[key]) || accs[0],
    row = rows.find((x) => a.srv.includes(x.id)),
    env = row && a.has.includes(row.env) ? row.env : a.has.includes('') ? '' : a.has[0];
  return {
    sign: true,
    many: accs.length > 1,
    acc: a.id,
    accs: accs.map((x) => ({ v: x.id, t: accName(x) + (x.ask ? ' (approval)' : '') })),
    onAcc: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => set({ signAs: { ...(S.signAs || {}), [key]: e.target.value } }),
    selAl: 'The account to sign in to ' + c.name + ' with ' + wayName(w),
    copyUser: () => copyText(a.name, 'User name'),
    cuAl: 'Copy the user name ' + accName(a),
    copyPw: () => copyPassword(a, env),
    cpAl: 'Copy the password of ' + a.name + (env ? ', ' + env : '') + (a.ask ? '. It needs an approval first' : ''),
  };
}

// what the last scans found open on its addresses, and is not a way to access it yet
export const foundWays = (c: Comp): Way[] => {
  const out: { kind: WayKind; label: string; host: string; port: string; extra: string; url: string }[] = [],
    have = (w: { kind: WayKind; label: string; host: string; port: string; extra: string; url: string }) =>
      (c.access || []).some((a) => a.kind === w.kind && (a.host || '').trim() === w.host && wayPort(a) === wayPort(w));
  c.ips.forEach((ip) =>
    S.subnets.forEach((x) =>
      (x.scan?.results || [])
        .filter((r) => r.ip === ip)
        .forEach((r) =>
          r.ports.forEach((port) => {
            const m = PORT_WAYS[port];
            if (!m) return;
            const w = { kind: m[0], label: m[1] ? m[1] : '', host: c.fqdns[0] || ip, port: String(port), extra: m[0] === 'ssh' ? '' : '', url: '' };
            if (WAYS[m[0]][1] === port) w.port = '';
            if (!have(w) && !out.some((o) => o.kind === w.kind && wayPort(o) === wayPort(w))) out.push(w);
          }),
        ),
    ),
  );
  return out;
};

// what the server keeps: a port is a number, or none for the usual one
export const toAccess = (list?: Way[] | null) =>
  (list || []).map((w) => ({
    kind: w.kind,
    label: (w.label || '').trim(),
    host: (w.host || '').trim(),
    port: w.port === '' || w.port == null ? null : +w.port,
    extra: (w.extra || '').trim(),
    url: (w.url || '').trim(),
    user: w.kind === 'web' ? (w.user || '').trim() : '',
  }));
