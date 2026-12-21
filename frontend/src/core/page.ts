import React from 'react';
import { MENU_ADMIN, managed } from './menus';
import { signOut } from './api';
import { picVals } from './browser';
import { CFG, DEMO, S, me, openDemo } from './state';
import type { CertAsk, Server } from './answers';
import type { Cert } from './answers';

// 2.6d: Esc closes the list that is open, on every page that uses combo()
let lastOpen: { state: unknown; setState: (x: object) => void } | null = null;
if (typeof document !== 'undefined')
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && lastOpen && (lastOpen.state as { add?: string | null }).add) lastOpen.setState({ add: null, aq: '' });
  });
export interface Colours {
  ink: string;
  soft: string;
  line: string;
  accent: string;
  muted: string;
  pick: string;
  rule: string;
}
export interface Choice {
  id: string;
  name: string;
  sub: string;
}
export interface PageProps {
  page: string;
}

export const color = (p?: string | null): { c: string; k: string }[] => Array.from(p || '').map((c) => ({ c, k: /[0-9]/.test(c) ? '#2346e8' : /[A-Za-z]/.test(c) ? '#101a3a' : '#a34700' }));

export const stepList = (steps: { t: string; s: string; ok?: boolean | null }[]): { t: string; s: string; k: string }[] =>
  steps.map((x) => ({ t: x.t, s: x.s, k: x.ok === true ? '#0b6b4a' : x.ok === false ? '#9b1219' : '#6b5552' }));

export const BLUE = { ink: '#101a3a', soft: '#eef1f8', line: '#8a94b3', accent: '#2346e8', muted: '#55607f', pick: '#e3e9ff', rule: '#dce1ee' },
  RED_T = { ink: '#2a1210', soft: '#f8f0ef', line: '#a0827f', accent: '#b3161f', muted: '#6b5552', pick: '#fde8e6', rule: '#ecd9d7' };

export abstract class Base<S = any> extends React.Component<{ page: string }, S> {
  abstract renderVals(): object;
  common() {
    const n = S.reqs.filter((r) => r.status === 'Waiting').length;
    return {
      ...picVals(),
      yes: true,
      toAnswer:
        S.asks.filter((x) => x.status === 'wait' && x.canAnswer).length +
          (S.role === 'Admin' ? S.preqs.filter((r) => r.status === 'wait' && r.who !== me()).length : 0) +
          (S.manager ? S.dreqs.filter((r) => r.status === 'wait' && r.who !== me()).length : 0) || '',
      app: S.app,
      isAdmin: S.role === 'Admin',
      codeMenu: !!S.code && S.code.rule !== 'no' && S.code.here,
      adMenu: !!(S.adpw && S.adpw.mine),
      roleLabel: S.me.emergency ? 'Admin, emergency account' : S.me.local ? 'Admin, local account' : S.role,
      mvOn: !!(S.mv && S.mv.on), // 2.3: the link to the Maintenance view
      bizOn: !!S.biz && S.role !== 'Business', // 2.3c: the link to the Business view
      bgChanged: (S.mv && S.mv.on && S.bgChanged) || 0, // 2.3c: the break-glass file is out of date
      backToApp: S.role !== 'Business',
      bizOnly: S.role === 'Business', // 2.3c: someone with only the Business right: their own pages lead back to the Business view
      adminHome: adminHome(), // 2.6d: Administration, for a group that manages a menu
      redMember: !!(S.red && S.red.member), // 2.6d: the Red button
      userName: S.me.name,
      version: S.pub.version ? 'Version ' + S.pub.version : '',
      waiting: (S.role === 'Admin' && n) || '',
      opsN: (S.role === 'Admin' && S.opsN) || '', // 2.5a: changes of Prism Central this admin can approve
      drN: (S.role === 'Admin' && S.drN) || '', // 2.5c: requests of Disaster recovery that wait for an admin
      demBadge: S.dem.list.filter((d) => d.canApprove || (d.canWork && d.st === 'todo' && (d.myTeam || !d.team))).length || '',
      signOut,
      demoMenu: !DEMO,
      openDemo,
      envNames: S.envNames,
      aq: (this.state as { aq?: string } | null)?.aq,
      onAq: (e: { target: { value: string } }) => (this as Base<any>).setState({ aq: e.target.value }),
    };
  }
  catNames() {
    return CFG.cat.all();
  }
  combo(id: string, all: Choice[], pick: (id: string) => void, create?: ((text: string) => void) | null, hint?: string, verb = 'Create') {
    const s = this.state as unknown as { add?: string | null; aq: string },
      me = this as Base<any>,
      open = s.add === id,
      q = open ? s.aq.trim().toLowerCase() : '';
    const hit = all.filter((o) => !q || (o.name + ' ' + o.sub).toLowerCase().includes(q)).slice(0, 5);
    const canCreate = open && !!create && !!q && !all.some((o) => o.name.toLowerCase() === q);
    return {
      open,
      hint: hint || '',
      canCreate,
      createLabel: verb + ' “' + s.aq.trim() + '”',
      none: hit.length === 0 && !canCreate && all.length > 0,
      toggle: () => {
        lastOpen = open ? null : me;
        me.setState({ add: open ? null : id, aq: '' });
      },
      done: () => me.setState({ add: null, aq: '' }),
      opts: hit.map((o) => ({
        ...o,
        pick: () => {
          pick(o.id);
          // 2.6d: the list closes after a pick (Jerem, 21 December 2026, 07:46: "the list still opens"); 2.2: it stays while the words
          // typed still find others ("pc" with several Prism Centrals). Done, or Esc, closes it then.
          if (!q || hit.length <= 1) me.setState({ add: null, aq: '' });
        },
      })),
      create: () => {
        (create as any)(s.aq.trim());
        me.setState({ aq: '' });
      },
    };
  }
}

export const catOpt = (n: string): Choice => ({ id: n, name: n, sub: '' });

export const srvOpt = (x: Server): Choice => ({ id: x.id, name: x.f, sub: x.ip + ', ' + x.env + ', ' + x.cats.join(', ') });

/** 2.6d: what a search finds among the ones already there, so that "Nothing matches" does not hide them ("prism" with every Prism Central added). */
export const here = (all: Choice[], typed: string): string => {
  const q = typed.trim().toLowerCase();
  const hit = q ? all.filter((o) => (o.name + ' ' + o.sub).toLowerCase().includes(q)).map((o) => o.name) : [];
  return hit.length ? 'Already here: ' + hit.slice(0, 5).join(', ') + (hit.length > 5 ? ' and ' + (hit.length - 5) + ' more.' : '.') : '';
};

// ---------- certificates
export const KIND = { CA: 'Everyone', Windows: 'Windows', Linux: 'Linux', Other: 'Other' },
  USE = { Linux: 'Linux', Windows: 'Windows', Other: 'Other equipment' };

export const facts = (r: Cert | CertAsk) =>
  [{ t: (r as any).type === 'app' ? 'Application' : 'FQDN', v: r.name }].concat(
    (r.aliases || []).length ? { t: r.aliases.length === 1 ? 'Alias' : 'Aliases', v: r.aliases.join('\n') } : [],
    (r.ips || []).length ? { t: r.ips.length === 1 ? 'IP address' : 'IP addresses', v: r.ips.join('\n') } : [],
  );

// ---------- directories
export const STATUS: Record<string, { ok?: boolean; text: string; at?: string } | undefined> = {};

// 2.6d: the first page of Administration for someone who is not admin but whose group manages a menu, else ''
function adminHome(): string {
  const k = managed()[0];
  return k ? MENU_ADMIN[k][0] : '';
}
