import { accName } from '../core/accounts';
import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import React from 'react';
import { act, call } from '../core/api';
import { MODES, NX_MODES, brOf, isNx, nxMode } from '../core/clusters';
import { byName, compText } from '../core/comps';
import { demWhen } from '../core/dates';
import { cidrOf, ip2n, isFqdn, isIp, isV4, split } from '../core/nets';
import { Base, RED_T, srvOpt } from '../core/page';
import { compHref, go } from '../core/router';
import { CFG, S, mainIn, nOf, set, toast, uniq, versOf } from '../core/state';
import { CatMenu } from '../core/tags';
import { teamName } from '../core/teams';
import { NX_KINDS, PRISM_USER, WAYS, foundWays, toAccess, wayCmd, wayLink, wayName, wayPort } from '../core/ways';
import { icon, linksOf, loopsOf } from '../map';
import { NdbSetup } from '../ndb';
import { Values } from '../values';
import { VcenterSetup } from '../vcenter';
import { ReadLists } from '../volumes';
import type { Comp } from '../core/answers';
import type { ChangeEvent } from 'react';
import type { StateAccess } from '../core/answers';

export interface PrismFoundState {
  busy: boolean;
  res: any;
  done: any;
  pick: any[];
  err: string;
}
export interface PrismFoundProps {
  id: any;
}
export interface CompEditState {
  pr?: any;
  prBusy?: boolean;
  prRes?: any;
  paT?: any;
  del?: boolean;
  d?: any;
  groups?: any[];
  cards?: any;
  netMode?: string | null;
  needs?: any;
  used?: { [k: string]: string };
  tab?: string;
  lq?: string;
  add?: any;
  aq?: string;
  fqErr?: string;
  ipErr?: string;
  busy?: boolean;
  wide?: any;
  kindOpen?: boolean;
  envRow?: boolean;
  showParts?: boolean;
}

// Versions, what each component runs
export const VER_HINT: any = {
  AOS: '7.0.1',
  AHV: '10.0.1',
  'Prism Central': 'pc.2024.3.1',
  'Nutanix Central': '1.3',
  NCC: '5.1.1',
  NDB: '2.7',
  ESXi: '8.0 U3d',
  vCenter: '8.0 U3d',
  'Oracle Database': '19.25',
  'Oracle Grid Infrastructure': '19.25',
  Kubernetes: '1.31.4',
  NKP: '2.13.1',
  'Proxmox VE': '8.3.2',
};

export const VER_PRODUCTS = [
  'AOS',
  'AHV',
  'Prism Central',
  'Nutanix Central',
  'NCC',
  'Foundation',
  'Objects',
  'Files',
  'NKP',
  'NDB',
  'ESXi',
  'vCenter',
  'NSX',
  'Hyper-V',
  'Proxmox VE',
  'Oracle Database',
  'Oracle Grid Infrastructure',
  'SQL Server',
  'PostgreSQL',
  'MySQL',
  'MariaDB',
  'MongoDB',
  'Kubernetes',
  'Operating system',
  'Other',
];

export const VER_OF_TYPE: any = {
  'AHV cluster': ['AOS', 'AHV'],
  'Nutanix ESXi cluster': ['AOS', 'ESXi'],
  'Nutanix Hyper-V cluster': ['AOS', 'Hyper-V'],
  Node: ['AHV'],
  CVM: ['AOS'],
  'Prism Central': ['Prism Central'],
  'Nutanix Central': ['Nutanix Central'],
  'Database service': ['NDB'],
  'Object storage': ['Objects'],
  'VMware cluster': ['ESXi'],
  'ESXi host': ['ESXi'],
  vCenter: ['vCenter'],
  'NSX Manager': ['NSX'], // 2.5e
  'Windows failover cluster': ['Hyper-V'],
  'Proxmox cluster': ['Proxmox VE'],
  'Oracle RAC': ['Oracle Database', 'Oracle Grid Infrastructure'],
  'Oracle database': ['Oracle Database'], // 2.5e
  'SQL Server': ['SQL Server'],
  PostgreSQL: ['PostgreSQL'],
  MySQL: ['MySQL'],
  MariaDB: ['MariaDB'],
  MongoDB: ['MongoDB'],
  Kubernetes: ['Kubernetes'],
};

export const verBad = (v: any) => !/^[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,39}$/.test(v.trim());

// The versions of a component, kept in meta.vers as product and version
// the usual products of a component: a node runs what its cluster is (AHV, Kubernetes, Proxmox VE...)
export const verUsual = (c: any) => {
  if (c.kind !== 'Node') return VER_OF_TYPE[c.kind] || ({ 'Hyper-V host': ['Hyper-V'], 'RAC node': ['Oracle Database', 'Oracle Grid Infrastructure'] } as any)[c.kind] || [];
  const cl = S.elements.find((x) => x.id === c.part);
  return !cl ? [] : isNx(cl) ? ['AHV'] : { 'Nutanix ESXi cluster': ['ESXi'], 'Nutanix Hyper-V cluster': ['Hyper-V'] }[cl.kind] || VER_OF_TYPE[cl.kind] || [];
};
// 2.0d: a Nutanix cluster on AHV, ESXi or Hyper-V
export const usualWaysOf = (kind: string, fq: any, ip: string) => {
  const w = (k: string, host: string, label = '', port = '', extra = '', user = '') => ({ kind: k, label, host, port, extra, user, url: '' }),
    both = (host: string, label: string) => ['admin', 'nutanix'].map((u) => w('ssh', host, label, '', u));
  const out = NX_KINDS.includes(kind)
    ? [w('web', fq || ip, 'Prism Element', '9440', '', PRISM_USER)].concat(ip ? both(ip, 'Prism leader') : [])
    : kind === 'CVM'
      ? ip
        ? both(ip, '')
        : []
      : kind === 'Prism Central'
        ? uniq([fq, ip].filter(Boolean))
            .map((x: any) => w('web', x, 'Prism Central', '9440', '', PRISM_USER))
            .concat(fq || ip ? both(fq || ip, '') : [])
        : [];
  return out.filter((x) => x.host);
};

export const WAY_KINDS = Object.entries(WAYS).map(([v, w]) => ({ v, t: w[0] }));

// ---------- Look for clusters, nodes and CVMs (2.0b): what Prism has, compared with Components, then the clusters ticked are added or changed
// The server runs every change and undoes it to show it, so what is listed is what would happen, problems included (prism_import.py).
export class PrismFound extends React.Component<PrismFoundProps, PrismFoundState> {
  state: PrismFoundState = { busy: false, res: null, done: null, pick: [], err: '' };
  async look() {
    this.setState({ busy: true, err: '', done: null });
    try {
      const d = await call('POST', `/api/components/${this.props.id}/prism/clusters`);
      this.setState({ busy: false, res: d, pick: d.clusters.filter((x: any) => (x.state === 'new' || x.state === 'changes') && !x.problem).map((x: any) => x.key) });
    } catch (e) {
      this.setState({ busy: false, err: errorText(e) });
    }
  }
  async add() {
    this.setState({ busy: true, err: '' });
    try {
      const d = await call('POST', `/api/components/${this.props.id}/prism/clusters/add`, { keys: this.state.pick });
      if (d.state) set(d.state);
      const ok = d.clusters.filter((x: any) => x.done).length;
      toast(ok ? nOf(ok, 'cluster', 'clusters') + ' added or changed from Prism' : 'Nothing changed');
      this.setState({ busy: false, done: d.clusters, res: null, pick: [] });
    } catch (e) {
      this.setState({ busy: false, err: errorText(e) });
    }
  }
  render() {
    const t = RED_T,
      { busy, res, done, pick, err } = this.state,
      btn = {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 8,
        minHeight: 46,
        padding: '0 20px',
        borderRadius: 12,
        border: '1px solid ' + t.rule,
        background: '#ffffff',
        color: t.ink,
        font: 'inherit',
        fontWeight: 600,
        cursor: 'pointer',
      },
      tag = (x: any) =>
        x.problem
          ? ['Cannot be added', '#fde0dd', '#8c0f16']
          : x.state === 'new'
            ? ['New', '#dff3e6', '#1f5a33']
            : x.state === 'changes'
              ? [nOf(x.changes.length, 'change', 'changes'), '#fff1cc', '#4a2f00']
              : ['The same as in Components', t.soft, t.muted],
      list = (items: any, color: string) =>
        items.length ? (
          <ul style={{ margin: 0, paddingLeft: 22, color, fontSize: 15, display: 'flex', flexDirection: 'column', gap: 2 }}>
            {items.map((x: any, i: number) => (
              <li key={i} style={{ overflowWrap: 'anywhere' }}>
                {x}
              </li>
            ))}
          </ul>
        ) : null;
    const card = (x: any) => {
      const [tt, bg, fg] = tag(x),
        can = (x.state === 'new' || x.state === 'changes') && !x.problem,
        id = 'pf-' + x.key.replace(/[^a-zA-Z0-9-]/g, '');
      return (
        <li key={x.key} style={{ padding: 14, borderRadius: 14, border: '1px solid ' + t.rule, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
            {can ? (
              <input
                id={id}
                type="checkbox"
                checked={pick.includes(x.key)}
                onChange={() => this.setState({ pick: pick.includes(x.key) ? pick.filter((k) => k !== x.key) : pick.concat(x.key) })}
                style={{ width: 22, height: 22, margin: 0, accentColor: t.accent }}
              />
            ) : null}
            <label htmlFor={can ? id : undefined} style={{ fontWeight: 650, fontSize: 18 }}>
              {x.as && x.as !== x.name ? x.as + ' (' + x.name + ' in Prism)' : x.name}
            </label>
            <span style={{ padding: '3px 10px', borderRadius: 8, fontSize: 14, fontWeight: 600, background: bg, color: fg }}>{tt}</span>
          </div>
          {x.problem ? (
            <p role="alert" style={{ margin: 0, color: '#9b1219', fontWeight: 600 }}>
              {x.problem}
            </p>
          ) : null}
          {list(x.changes, t.ink)}
          {list(x.notes, t.muted)}
        </li>
      );
    };
    const shown = done || (res && res.clusters) || [];
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12, paddingTop: 8, borderTop: '1px solid ' + t.rule }}>
        <h3 style={{ margin: 0, fontSize: 19, fontWeight: 650 }}>Clusters, nodes and CVMs in Prism</h3>
        <p style={{ margin: 0, color: t.muted, maxWidth: '80ch' }}>
          IT Factory reads the AHV clusters, their nodes and CVMs, their addresses and the network of the nodes (virtual switches, bond mode, and the switch port of each card when LLDP is on), then
          compares them with Components. Nothing changes until you tick a cluster and add it. Nothing is ever removed.
        </p>
        <div>
          <button type="button" onClick={() => this.look()} disabled={busy} style={btn}>
            {busy && !res ? 'Reading Prism…' : done || res ? 'Look again' : 'Look for clusters, nodes and CVMs'}
          </button>
        </div>
        {err ? (
          <p role="alert" style={{ margin: 0, color: '#9b1219', fontWeight: 600 }}>
            {err}
          </p>
        ) : null}
        {done ? (
          <p role="status" style={{ margin: 0 }}>
            {nOf(done.filter((x: any) => x.done).length, 'cluster was', 'clusters were') + ' added or changed.' + (done.some((x: any) => x.problem) ? ' The ones with a problem were not.' : '')}
          </p>
        ) : null}
        {res && !res.clusters.length ? (
          <p role="status" style={{ margin: 0 }}>
            Prism has no AHV cluster.
          </p>
        ) : null}
        {shown.length ? (
          <ul aria-label="Clusters in Prism" style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
            {shown.map(card)}
          </ul>
        ) : null}
        {res && res.clusters.length ? (
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
            <button type="button" onClick={() => this.add()} disabled={busy || !pick.length} style={{ ...btn, border: 0, background: pick.length ? t.ink : '#b8a9a7', color: '#ffffff' }}>
              {busy ? 'Adding…' : 'Add or change the ' + nOf(pick.length, 'cluster', 'clusters') + ' ticked'}
            </button>
            <span style={{ color: t.muted, fontSize: 15 }}>Prism is read again first: what it says then is what is kept.</span>
          </div>
        ) : null}
      </div>
    );
  }
}

// How a component reaches the network. A physical server: NICs on switch ports. A virtual machine or an appliance (Prism Central,
// vCenter, NDB, a CVM...): network cards, each in a subnet, with its address there. Chosen by its type, and the admin can change it.
export const PHYSICAL = /^(node|esxi host|hyper-v host|rac node|server|physical server|bare metal|switch|router|firewall|storage|nas|san)/i;

export const subOfIp = (ip: string) =>
  S.subnets.find((x) => {
    const q = cidrOf(x.cidr);
    return q && isV4(ip) && ip2n(ip) >= q.lo && ip2n(ip) <= q.hi;
  });

// VLAN numbers typed for a trunk ("100, 200-205"): a list, or null when one is not a VLAN
export const vlanList = (t: any) => {
  const out: number[] = [];
  for (const p of String(t || '')
    .split(/[\s,]+/)
    .filter(Boolean)) {
    const m = p.match(/^(\d{1,4})(?:-(\d{1,4}))?$/);
    if (!m) return null;
    const a = +m[1],
      b = m[2] ? +m[2] : a;
    if (a < 1 || b > 4094 || b < a || b - a > 59) return null;
    for (let v = a; v <= b; v++) if (!out.includes(v)) out.push(v);
  }
  return out.length > 60 ? null : out.sort((x, y) => x - y);
};

export const cardsFrom = (ips: string[], roles: any) => ips.filter(isV4).map((ip: string, i: number) => ({ nic: 'eth' + i, role: roles?.[ip] || '', ip, subnet: subOfIp(ip)?.id || '', vs: '' }));

export class CompEdit extends Base<CompEditState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  // How to access the parts of a cluster. It is the same for every part of a kind (every node: SSH and IPMI over HTTPS; every CVM:
  // Prism over HTTPS, SSH, SCP if wanted): set once per kind, and each part gets it with its own address (its name, or its address for a role).
  // Read the versions from Prism (a Prism Central, or the Prism Element of an AHV cluster) with a read-only account of the vault.
  // The server reads at once when this is saved, and again at each automatic scan if asked.
  envRowHas() {
    const d = this.state.d,
      names = [(d.fqdns || [])[0], d.name].filter(Boolean).map((x: any) => x.trim().toLowerCase());
    return S.servers.some((x) => names.includes(x.f.toLowerCase()));
  }
  envRowOn() {
    return this.envRowHas() ? false : (this.state.envRow ?? !(this as any).old);
  }
  // 2.5a: a new Prism Central, cluster, vCenter or NDB server with an account is read at once; then its page shows its versions and what came
  async readNew(id: string) {
    const kind = this.state.d.kind.trim(),
      [path, body] =
        kind === 'vCenter'
          ? ['vcenter', (this as any).vcDraft]
          : kind === 'Database service'
            ? ['ndb', (this as any).ndbDraft]
            : kind === 'NSX Manager'
              ? ['nsx', (this as any).nsxDraft]
              : kind === 'Prism Central' || NX_KINDS.includes(kind)
                ? ['prism', (this as any).prDraft]
                : ['', null];
    if (!body || !body.acc || !/^https:\/\//.test(body.url)) return false;
    toast('Reading ' + this.state.d.name.trim() + '. It can take a few minutes: Running tasks shows how far it is');
    const x = await act('PUT', `/api/components/${id}/${path}`, body);
    if (x) toast(x.ok === false ? 'Saved, but the reading failed: ' + x.error : 'Saved and read. ' + (x.lines || []).slice(0, 3).join('. '));
    S.compId = id;
    go(compHref(id));
    return true;
  }
  prismVals() {
    const d = this.state.d,
      kind = d.kind || '';
    if (!['Prism Central'].concat(NX_KINDS).includes(kind)) return { on: false };
    const help =
      'IT Factory reads AOS, AHV, NCC, Prism Central and what LCM found, then fills in the versions of ' +
      (kind === 'Prism Central' ? 'this Prism Central, its AHV clusters, their nodes and CVMs' : 'this cluster, its nodes and CVMs') +
      '. Only reading: an account with the Viewer role is enough. IT Factory never starts an inventory or an upgrade.';
    // 2.5a: a new one too, read as soon as it is saved (Jerem, 18 December 14:55: "is not added automaticaly when we add it")
    const isNew = !(this as any).old,
      at = (this as any).old || { fqdns: d.fqdns, ips: d.ips, meta: {} };
    const now_ = ((this as any).old && S.elements.find((x) => x.id === (this as any).old.id)) || at,
      cfg = now_.meta?.prism || {},
      p = {
        url: cfg.url || 'https://' + ((at.fqdns || [])[0] || (at.ips || [])[0] || 'prism') + ':9440',
        acc: cfg.acc || '',
        env: cfg.env || '',
        auto: cfg.on !== false,
        calls: cfg.atOnce || 4, // 2.6a
        add: cfg.url ? !!cfg.add : true, // on at first
        ...(this.state.pr || {}),
      };
    const up = (o: { url?: string; acc?: string; env?: string; auto?: boolean; add?: boolean; calls?: number }) => this.setState({ pr: { ...(this.state.pr || {}), ...o } });
    (this as any).prDraft = { url: p.url.trim(), acc: p.acc, env: p.env, on: p.auto, add: p.add, atOnce: p.calls };
    const accs = S.accounts.filter((a) => !a.approval && a.has.length),
      a = accs.find((x) => x.id === p.acc);
    const envs = a ? a.has.map((e) => ({ v: e, t: e || 'The same in every environment' })) : [];
    const res = this.state.prRes,
      when = (iso: string) => (iso ? demWhen(Date.parse(iso)) : '');
    return {
      on: true,
      help,
      isNew,
      newSay: p.acc ? 'It is read when you press Save component.' : 'Choose an account, and it is read when you press Save component. Or leave it, and come back here later.',
      isOld: !isNew,
      can: true,
      url: p.url,
      onUrl: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ url: e.target.value }),
      acc: p.acc,
      onAcc: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => {
        const x = accs.find((y) => y.id === e.target.value);
        up({ acc: e.target.value, env: x ? x.has[0] : '' });
      },
      accs: [{ v: '', t: accs.length ? 'Choose an account' : 'No account without approval has a password' }].concat(accs.map((x) => ({ v: x.id, t: accName(x) + (x.desc ? ', ' + x.desc : '') }))),
      env: p.env,
      envs,
      hasEnvs: envs.length > 1,
      onEnv: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ env: e.target.value }),
      auto: p.auto,
      toggleAuto: () => up({ auto: !p.auto }),
      calls: [1, 2, 4, 6, 8].map((n) => ({ n, on: p.calls === n, pick: () => up({ calls: n }) })),
      add: p.add,
      toggleAdd: () => up({ add: !p.add }),
      addHelp:
        (kind === 'Prism Central'
          ? 'At each reading: its new clusters with their nodes and CVMs, the switches they are plugged into, its subnets (every user sees them in Network) and its VPCs.'
          : 'At each reading: its new nodes and CVMs.') + ' Nothing is changed or removed, and what you delete here is not added again.',
      addOld: cfg.add && !cfg.nets && kind === 'Prism Central' && p.add ? 'Set before 2.5a: it adds clusters, nodes and CVMs only. Save and read now adds its subnets and its VPCs too.' : '',
      found: cfg.url ? <PrismFound id={(this as any).old.id} /> : null,
      has: !!cfg.url,
      cant: !a || !/^https:\/\//.test(p.url.trim()) || this.state.prBusy,
      status: cfg.at
        ? 'Last read ' + when(cfg.at) + ': ' + (cfg.seen || '') + (cfg.stale ? '. The last LCM inventory failed in Prism: some versions may be old.' : '.')
        : cfg.url
          ? 'Not read yet.'
          : '',
      err: res && !res.ok ? res.error : cfg.err ? 'Last try ' + when(cfg.tried) + ': ' + cfg.err : '',
      lists: cfg.at && cfg.lists ? <ReadLists lists={cfg.lists} did={cfg.did} admin /> : null,
      certErr: /certificate|trusted CA/i.test((res && !res.ok ? res.error : cfg.err) || ''),
      lookCerts: () => {
        S.trustAddr = p.url.trim();
        go('CertAdmin');
      },
      lines: res && res.ok ? (res.lines.length ? res.lines : ['Nothing changed.']) : [],
      save: async () => {
        this.setState({ prBusy: true, prRes: null });
        const r = await act('PUT', `/api/components/${(this as any).old.id}/prism`, { url: p.url.trim(), acc: p.acc, env: p.env, on: p.auto, add: p.add, atOnce: p.calls });
        this.setState({ prBusy: false, prRes: r, pr: null });
        if (r) toast(r.ok ? 'Versions read from Prism' : 'Saved, but Prism could not be read');
      },
      readNow: async () => {
        this.setState({ prBusy: true, prRes: null });
        const r = await act('POST', `/api/components/${(this as any).old.id}/prism/read`);
        this.setState({ prBusy: false, prRes: r });
      },
      forget: async () => {
        if (await act('DELETE', `/api/components/${(this as any).old.id}/prism`, undefined, 'Prism is no longer read. The versions stay.')) this.setState({ pr: null, prRes: null });
      },
    };
  }
  partsAccess() {
    const s = this.state,
      parts = (this as any).old ? S.elements.filter((x) => x.part === (this as any).id).sort(byName) : [];
    if (!parts.length) {
      (this as any).paBad = false;
      (this as any).paSave = null;
      return { on: false };
    }
    const kindsOf = uniq(parts.map((x) => x.kind)),
      of = (k: string) => parts.filter((x) => x.kind === k),
      nameOf = (x: Comp) => (x.fqdns || [])[0] || x.ips[0] || '';
    const viaOf = (x: Comp, host: string) =>
      (host && host === nameOf(x)) || host === x.name ? 'name' : x.roles?.[host] || (host.includes(x.name) ? 'pat:' + host.split(x.name).join('{name}') : host ? 'fix:' + host : 'name');
    const hostOf = (x: Comp, via: any) =>
      via === 'name'
        ? nameOf(x)
        : via.startsWith('pat:')
          ? via.slice(4).split('{name}').join(x.name)
          : via.startsWith('fix:')
            ? via.slice(4)
            : Object.keys(x.roles || {}).find((ip) => x.roles[ip] === via) || '';
    const first = (k: string) =>
      (of(k)[0].access || [])
        .filter((w) => w.kind !== 'other')
        .map((w) => ({
          kind: w.kind,
          label: w.label || '',
          via: viaOf(of(k)[0], (w.host || '').trim()),
          port: w.port == null ? '' : String(w.port),
          extra: w.extra || '',
          user: w.user || '',
        }));
    const T = s.paT || Object.fromEntries(kindsOf.map((k) => [k, first(k)])),
      setT = (k: string, f: any) => this.setState((z: any) => ({ paT: { ...(z.paT || T), [k]: f((z.paT || T)[k].map((r: any) => ({ ...r }))) }, del: false }));
    const res = (x: Comp, r: any) => ({
      kind: r.kind,
      label: r.label,
      host: hostOf(x, r.via),
      port: r.port,
      extra: r.extra,
      user: r.kind === 'web' ? (r.user || '').trim() : '',
      url: '',
    });
    const norm = (l: StateAccess[]) =>
      JSON.stringify(
        (l || [])
          .filter((w: any) => w.kind !== 'other')
          .map((w: any) => [w.kind, (w.label || '').trim(), (w.host || '').trim(), String(w.port == null ? '' : w.port), (w.extra || '').trim(), (w.user || '').trim()]),
      );
    let bad = false;
    const PRE = {
      Node: [
        ['SSH as root', { kind: 'ssh', label: '', via: 'name', port: '', extra: 'root' }],
        ['IPMI over HTTPS', { kind: 'web', label: 'IPMI', via: '*oob', port: '', extra: '', user: 'ADMIN' }],
      ],
      CVM: [
        ['SSH as admin', { kind: 'ssh', label: '', via: 'CVM', port: '', extra: 'admin' }],
        ['SSH as nutanix', { kind: 'ssh', label: '', via: 'CVM', port: '', extra: 'nutanix' }],
        ['Prism over HTTPS', { kind: 'web', label: 'Prism Element', via: 'name', port: '9440', extra: '', user: PRISM_USER }],
        ['SCP as nutanix', { kind: 'scp', label: '', via: 'CVM', port: '', extra: 'nutanix' }],
      ],
    };
    const groups = kindsOf.map((k) => {
      const xs = of(k),
        roles = uniq(xs.flatMap((x) => Object.values(x.roles || {}))),
        oob = roles.find((r) => /IPMI|iDRAC|iLO|BMC/i.test(r));
      const vias = [{ v: 'name', t: 'Its name' }].concat(
        roles.map((r) => ({ v: r, t: 'Its ' + r + ' address' })),
        uniq(T[k].map((r: any) => r.via).filter((v: any) => /^(pat|fix):/.test(v))).map((v: any) => ({
          v,
          t: v.startsWith('pat:') ? v.slice(4).replace('{name}', '<name>') : v.slice(4) + ' (the same for all)',
        })) as any,
      );
      const rows = T[k].map((r: any, i: number) => {
        const pb = r.port !== '' && !(+r.port >= 1 && +r.port <= 65535),
          miss = xs.filter((x) => !hostOf(x, r.via)).map((x) => x.name);
        if (pb) bad = true;
        const ex =
          xs
            .slice(0, 2)
            .map((x) => {
              const w = res(x, r);
              return x.name + ': ' + (wayCmd(w) || wayLink(w) || 'no address') + (w.user ? ' as ' + w.user : '');
            })
            .join('   ·   ') + (xs.length > 2 ? '   ·   …' : '');
        return {
          al: 'Every ' + k + ', ' + wayName(r),
          kind: r.kind,
          onKind: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setT(k, (l: any) => {
              l[i] = { ...l[i], kind: e.target.value, port: '', extra: WAYS[e.target.value][3] || '' };
              return l;
            }),
          label: r.label,
          labelPh: WAYS[r.kind][0],
          onLabel: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setT(k, (l: any) => {
              l[i].label = e.target.value.slice(0, 40);
              return l;
            }),
          via: r.via,
          onVia: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setT(k, (l: any) => {
              l[i].via = e.target.value;
              return l;
            }),
          port: r.port,
          portPh: String(WAYS[r.kind][1] || ''),
          onPort: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setT(k, (l: any) => {
              l[i].port = e.target.value.replace(/\D/g, '').slice(0, 5);
              return l;
            }),
          extra: r.extra,
          extraPh: WAYS[r.kind][3] || '',
          extraLabel: WAYS[r.kind][2] || 'nothing else',
          extraHead: WAYS[r.kind][2] || 'Nothing else',
          onExtra: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setT(k, (l: any) => {
              l[i].extra = e.target.value.slice(0, 120);
              return l;
            }),
          hasUser: r.kind === 'web',
          user: r.user || '',
          onUser: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setT(k, (l: any) => {
              l[i].user = e.target.value.slice(0, 120);
              return l;
            }),
          del: () => setT(k, (l: any) => l.filter((_: any, j: number) => j !== i)),
          preview: pb ? 'The port is from 1 to 65535.' : ex + (miss.length ? '. No address for ' + miss.join(', ') + ': left out for ' + (miss.length === 1 ? 'it' : 'them') + '.' : ''),
          fg: pb ? '#9b1219' : '#2a1210',
        };
      });
      const pre = ((PRE as any)[k] || [['SSH as root', { kind: 'ssh', label: '', via: 'name', port: '', extra: 'root' }]]).map(([label, r]: any) => {
        const rr = { ...r, via: r.via === '*oob' ? oob || 'name' : r.via },
          has = T[k].some((x: any) => x.kind === rr.kind && x.via === rr.via && String(x.port) === String(rr.port));
        return { label: 'Add ' + label, has, add: () => setT(k, (l: any) => l.concat(rr)) };
      });
      const differ = xs.filter((x) => norm(x.access) !== norm(T[k].map((r: any) => res(x, r)))).map((x) => x.name);
      return {
        kind: k,
        title: 'Every ' + k + ' (' + xs.length + ')',
        vias,
        rows,
        none: rows.length ? '' : 'None yet.',
        pre,
        add: () => setT(k, (l: any) => l.concat({ kind: 'ssh', label: '', via: 'name', port: '', extra: 'root' })),
        diff:
          s.paT && differ.length
            ? 'Saving gives ' + (differ.length === xs.length ? 'all of them' : differ.join(', ')) + ' exactly these. A link of another kind, set in a part itself, is kept.'
            : !s.paT && differ.length > 1 && differ.length < xs.length
              ? 'Today ' + differ.join(', ') + ' differ from ' + xs[0].name + ', shown here.'
              : '',
      };
    });
    (this as any).paBad = bad;
    (this as any).paSave = s.paT
      ? () =>
          Object.fromEntries(
            parts.map((x) => [
              x.id,
              T[x.kind]
                .map((r: any) => res(x, r))
                .filter((w: any) => w.host)
                .concat((x.access || []).filter((w) => w.kind === 'other')),
            ]),
          )
      : null;
    return {
      on: true,
      types: WAY_KINDS.filter((o) => o.v !== 'other'),
      groups,
      help: 'The same for every part of a kind: set it once. Each part gets it with its own address: its name, or its address for a role such as IPMI. Saved with the cluster.',
    };
  }
  // The versions it runs: the usual products of its type first
  vers() {
    const d = this.state.d,
      list = d.vers || [],
      setV = (f: any) => this.setState((z: any) => ({ d: { ...z.d, vers: f((z.d.vers || []).map((x: any) => ({ ...x }))) }, del: false }));
    const usual = verUsual(d),
      used = list.map((x: any) => x.p),
      opts = VER_PRODUCTS.map((p) => ({ v: p, t: p }));
    (this as any).verBad = list.some((x: any) => !x.v.trim() || verBad(x.v)) || uniq(used).length < used.length;
    return {
      vrows: list.map((x: any, i: number) => ({
        id: 'ver' + i,
        p: x.p,
        onP: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setV((l: any) => {
            l[i].p = e.target.value;
            return l;
          }),
        v: x.v,
        onV: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setV((l: any) => {
            l[i].v = e.target.value.slice(0, 40);
            return l;
          }),
        pl: 'Product ' + (i + 1),
        vl: 'Version of ' + x.p,
        err: !x.v.trim()
          ? 'Type the version, such as ' + (VER_HINT[x.p] || '7.0.1')
          : verBad(x.v)
            ? 'Letters, digits, dots, spaces and - _ + ( ) only'
            : used.indexOf(x.p) !== i
              ? x.p + ' is already above'
              : '',
        ph: VER_HINT[x.p] || '',
        del: () => setV((l: any) => l.filter((_: any, j: number) => j !== i)),
        dl: 'Remove ' + x.p,
      })),
      vopts: opts,
      vnone: !list.length,
      vquick: usual.filter((p: any) => !used.includes(p)).map((p: any) => ({ label: 'Add ' + p, add: () => setV((l: any) => l.concat({ p, v: '' })) })),
      vadd: () => setV((l: any) => l.concat({ p: VER_PRODUCTS.find((p) => !used.includes(p)) || 'Other', v: '' })),
      vhelp: usual.length ? 'For ' + (d.kind || 'this type') + ': ' + usual.join(' and ') + '.' : 'Choose the product, then type its version.',
      vaddLabel: list.length ? 'Add another version' : 'Add a version',
    };
  }
  // How to access it: web page, SSH, SCP, RDP, VNC, Telnet, or any other link
  ways() {
    const d = this.state.d,
      list = d.access || [],
      setW = (f: any) => this.setState((z: any) => ({ d: { ...z.d, access: f(z.d.access || []) }, del: false }));
    const at = (i: any, o: any) => setW((l: any) => l.map((w: any, j: number) => (j === i ? { ...w, ...o } : w))),
      hosts = uniq((d.fqdns || []).concat(d.ips || []));
    const found = foundWays({ ...d, access: list, ips: d.ips || [], fqdns: d.fqdns || [] }),
      roleIp = (r: string) => Object.keys(d.roles || {}).find((ip) => d.roles[ip] === r && (d.ips || []).includes(ip)),
      same = (a: any, b: any) => a.kind === b.kind && (a.host || '').trim() === b.host && wayPort(a) === wayPort(b) && (a.extra || '').trim() === b.extra,
      usual = usualWaysOf(d.kind, (d.fqdns || [])[0] || '', roleIp(d.kind === 'CVM' ? 'CVM' : 'Cluster virtual IP') || (d.ips || [])[0] || '').filter((w) => !list.some((a: any) => same(a, w)));
    return {
      kinds: WAY_KINDS,
      hosts,
      ways: list.map((w: any, i: number) => {
        const link = wayLink(w),
          cmd = wayCmd(w),
          bad = w.port !== '' && w.port != null && !(+w.port >= 1 && +w.port <= 65535);
        return {
          hid: 'way' + i,
          gl: 'Access ' + (i + 1) + ', ' + wayName(w),
          kind: w.kind,
          onKind: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => at(i, { kind: e.target.value, port: '', extra: '' }),
          label: w.label || '',
          labelPh: WAYS[w.kind][0],
          onLabel: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => at(i, { label: e.target.value.slice(0, 40) }),
          isUrl: w.kind === 'other',
          notUrl: w.kind !== 'other',
          url: w.url || '',
          onUrl: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => at(i, { url: e.target.value.trim().slice(0, 300) }),
          host: w.host || '',
          onHost: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => at(i, { host: e.target.value.trim() }),
          port: w.port === '' || w.port == null ? '' : String(w.port),
          onPort: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => at(i, { port: e.target.value.replace(/\D/g, '').slice(0, 5) }),
          extraLabel: WAYS[w.kind][2] || 'Nothing else',
          extra: w.extra || '',
          extraPh: WAYS[w.kind][3] || '',
          onExtra: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => at(i, { extra: e.target.value.slice(0, 120) }),
          hasUser: w.kind === 'web',
          user: w.user || '',
          onUser: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => at(i, { user: e.target.value.slice(0, 120) }),
          preview: bad
            ? 'The port is from 1 to 65535.'
            : link
              ? cmd
                ? cmd
                : link
              : w.kind === 'other'
                ? 'A link that starts with its kind, such as spice:// or https://.'
                : 'Give the address to open.',
          fg: link && !bad ? '#2a1210' : '#9b1219',
          del: () => setW((l: any) => l.filter((_: any, j: number) => j !== i)),
          delAl: 'Remove the access ' + wayName(w),
        };
      }),
      addWay: () => {
        setW((l: any) => l.concat({ kind: list.length ? 'ssh' : 'web', label: '', host: hosts[0] || '', port: '', extra: '', url: '' }));
        setTimeout(() => {
          const f = document.getElementById('way' + list.length + '-k');
          if (f) f.focus();
        });
      },
      found: found.length + usual.length > 0,
      foundText: usual.length ? 'Usual for ' + d.kind + (found.length ? ', then open at the last scan:' : ':') : 'The last scan found these open on its addresses:',
      foundWays: usual
        .map((w) => ({
          name: wayName(w) + (w.kind === 'ssh' ? ' ' + w.extra + '@' : ' ') + w.host + (w.port ? ':' + w.port : ''),
          add: () => setW((l: any) => l.concat(w)),
        }))
        .concat(found.map((w) => ({ name: wayName(w) + (w.port ? ' ' + w.port : ''), add: () => setW((l: any) => l.concat(w)) }))),
      waysBad: list.some((w: any) => !wayLink(w) || (w.port !== '' && w.port != null && !(+w.port >= 1 && +w.port <= 65535))),
    };
  }
  groups() {
    return this.state.groups!.filter((g: any) => g.ids.length).map((g: any) => ({ ids: g.ids, need: Math.max(1, Math.min(g.need, g.ids.length)), k: g.k }));
  }
  net() {
    const nx = isNx(S.elements.find((x) => x.id === this.state.d.part));
    return this.state.d.net.map((v: any) => ({ ...v, name: v.name.trim(), mode: nx ? nxMode(v.mode) : v.mode, nics: v.nics.filter((n: any) => n.sw) }));
  }
  // Redundancy groups, what it is part of, and its network
  extra(others: Comp[]) {
    const s = this.state,
      d = s.d,
      nm = (id: string) => S.elements.find((x) => x.id === id)?.name || 'Unknown';
    const setG = (i: any, o: { need: number }) => this.setState((z: any) => ({ groups: z.groups.map((g: any, j: number) => (j === i ? { ...g, ...o } : g)), del: false }));
    const setNet = (f: any) => this.setState((z: any) => ({ d: { ...z.d, net: f(z.d.net) }, del: false })),
      setV = (i: any, o: { stop: boolean }) => setNet((n: any) => n.map((v: any, j: number) => (j === i ? { ...v, ...o } : v))),
      setN = (i: any, k: any, o: any) => setNet((n: any) => n.map((v: any, j: number) => (j === i ? { ...v, nics: v.nics.map((x: any, m: number) => (m === k ? { ...x, ...o } : x)) } : v)));
    const switches = others.filter((x) => /switch|network|router|fabric/i.test(x.kind)).sort(byName);
    // A port used by another component, or twice in this form, is refused here too, as in New cluster and by the server
    const busy = new Map();
    others.forEach((x) => (x.net || []).forEach((v) => v.nics.forEach((n) => n.sw && n.port && busy.set(n.sw + '|' + n.port.trim().toLowerCase(), x.name + ' (' + n.nic + ')'))));
    const here: Record<string, any> = {};
    d.net.forEach((v: any) =>
      v.nics.forEach((n: any) => {
        if (n.sw && n.port.trim()) {
          const key = n.sw + '|' + n.port.trim().toLowerCase();
          here[key] = (here[key] || 0) + 1;
        }
      }),
    );
    const portErrOf = (n: any) => {
      if (!n.sw || !n.port.trim()) return '';
      const key = n.sw + '|' + n.port.trim().toLowerCase();
      return here[key] > 1 ? n.port.trim() + ' is used twice in this form' : busy.has(key) ? n.port.trim() + ' on ' + nm(n.sw) + ' is already used by ' + busy.get(key) : '';
    };
    (this as any).portBad = d.net.some((v: any) => v.nics.some((n: any) => portErrOf(n)));
    return {
      partOpts: others
        .filter((x) => !x.part)
        .sort(byName)
        .map((x) => ({ id: x.id, name: x.name + ', ' + x.kind })),
      part: d.part,
      onPart: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState((z: any) => ({ d: { ...z.d, part: e.target.value }, del: false })),
      groups: s.groups!.map((g: any, i: number) => ({
        hid: 'g' + i,
        title: 'Group ' + (i + 1),
        need: String(Math.min(g.need, Math.max(1, g.ids.length))),
        needs: Array.from({ length: Math.max(1, g.ids.length) }, (_, n) => String(n + 1)),
        onNeed: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setG(i, { need: +e.target.value }),
        size: 'of these ' + g.ids.length,
        members: g.ids.map((id: string) => ({
          name: nm(id),
          label: 'Remove ' + nm(id) + ' from group ' + (i + 1),
          remove: () => setG(i, { ids: g.ids.filter((x: any) => x !== id) } as any),
        })),
        hasMembers: g.ids.length > 0,
        ...this.adds(g, i, others, setG),
        k: g.k,
        onK: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setG(i, { k: e.target.value } as any),
        say: g.ids.length
          ? g.ids.length - Math.min(g.need, g.ids.length)
            ? 'With ' + (g.ids.length - Math.min(g.need, g.ids.length)) + ' down it works with limits. With more down it ' + (g.k === 'stop' ? 'stops.' : 'still works, with limits.')
            : 'With any one down it ' + (g.k === 'stop' ? 'stops.' : 'works with limits.')
          : 'Add the members, such as the CVMs of a cluster.',
        rl: 'Remove group ' + (i + 1),
        remove: () => this.setState((z: any) => ({ groups: z.groups.filter((_: any, j: number) => j !== i) })),
      })),
      addGroup: () => this.setState((z: any) => ({ groups: z.groups.concat({ ids: [], need: 1, k: 'stop' }) })),
      vs: d.net.map((v: any, i: number) => {
        const sw = [...new Set(v.nics.map((n: any) => n.sw).filter(Boolean))],
          nxNode = isNx(S.elements.find((x) => x.id === d.part));
        return {
          hid: 'v' + i,
          name: v.name,
          onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setV(i, { name: e.target.value.slice(0, 30) } as any),
          use: v.use,
          onUse: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setV(i, { use: e.target.value.slice(0, 60) } as any),
          bond: v.bond,
          onBond: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setV(i, { bond: e.target.value.slice(0, 30) } as any),
          mode: nxNode ? nxMode(v.mode) : v.mode,
          modes: nxNode ? NX_MODES.map(([m, t]) => ({ v: m, t })) : MODES.map((m) => ({ v: m, t: m })),
          ovs: nxNode ? 'OVS bridge ' + brOf(v.name) + ', its uplink bond ' + (v.bond || brOf(v.name) + '-up') : '',
          onMode: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setV(i, { mode: e.target.value } as any),
          k: v.stop ? 'stop' : 'limit',
          onK: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setV(i, { stop: e.target.value === 'stop' }),
          nics: v.nics.map((n: any, k: number) => ({
            portErr: portErrOf(n),
            hid: 'v' + i + 'n' + k,
            nic: n.nic,
            onNic: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setN(i, k, { nic: e.target.value.slice(0, 20) }),
            sw: n.sw,
            onSw: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setN(i, k, { sw: e.target.value }),
            port: n.port,
            onPort: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setN(i, k, { port: e.target.value.slice(0, 60) }),
            nl: 'NIC ' + (k + 1) + ' of ' + (v.name || 'this vswitch'),
            rl: 'Remove NIC ' + (k + 1) + ' of ' + (v.name || 'this vswitch'),
            remove: () => setV(i, { nics: v.nics.filter((_: any, m: number) => m !== k) } as any),
          })),
          switches: switches.map((x) => ({ id: x.id, name: x.name })),
          addNic: () => setV(i, { nics: v.nics.concat({ nic: 'eth' + v.nics.length, sw: '', port: '' }) } as any),
          rl: 'Remove vswitch ' + (v.name || i + 1),
          remove: () => setNet((n: any) => n.filter((_: any, j: number) => j !== i)),
          risk: !sw.length
            ? 'Choose the switch of each NIC.'
            : v.nics.length === 1
              ? 'One NIC: this vswitch is down if ' + nm(sw[0] as any) + ' or its port fails.'
              : sw.length === 1
                ? 'All NICs go to ' + nm(sw[0] as any) + ': that switch is a single point of failure.'
                : 'It survives the loss of one switch.',
          bg: sw.length > 1 && v.nics.length > 1 ? '#e2f4e8' : '#ffe2a3',
          fg: sw.length > 1 && v.nics.length > 1 ? '#0f4d27' : '#4a2f00',
        };
      }),
      noSwitch: !switches.length ? 'Add your switches as components first, with the type Switch.' : '',
      ...this.cards(),
      addVs: () =>
        setNet((n: any) =>
          n.concat({
            name: 'vs' + n.length,
            use: '',
            bond: 'br' + n.length + '-up',
            mode: isNx(S.elements.find((x) => x.id === d.part)) ? 'active-backup' : 'Active-backup',
            stop: !n.length,
            nics: [
              { nic: 'eth' + 2 * n.length, sw: '', port: '' },
              { nic: 'eth' + (2 * n.length + 1), sw: '', port: '' },
            ],
          }),
        ),
    };
  }
  netMode() {
    const s = this.state,
      d = s.d;
    return s.netMode || ((d.net || []).length ? 'ports' : s.cards !== null && s.cards.length ? 'cards' : PHYSICAL.test(d.kind || '') ? 'ports' : 'cards');
  }
  cardList() {
    const s = this.state,
      d = s.d;
    return s.cards !== null ? s.cards : cardsFrom(d.ips, d.roles);
  }
  cards() {
    const s = this.state,
      d = s.d,
      mode = this.netMode(),
      list = this.cardList(),
      setC = (f: any) => this.setState({ cards: f(list.map((x: any) => ({ ...x }))), del: false });
    const subName = (id: string) => {
      const x = S.subnets.find((k) => k.id === id);
      return x ? x.name + ' ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') : '';
    };
    const nics = list.map((x: any) => x.nic.trim().toLowerCase());
    const errOf = (x: any, i: any) =>
      !x.nic.trim()
        ? 'Give the card a name, such as eth0'
        : nics.indexOf(x.nic.trim().toLowerCase()) !== i
          ? x.nic.trim() + ' is there twice'
          : x.ip && !d.ips.includes(x.ip)
            ? x.ip + ' is no longer one of its addresses'
            : x.ip && x.subnet && subOfIp(x.ip)?.id !== x.subnet
              ? x.ip + ' is not in ' + subName(x.subnet)
              : x.vmode === 'trunk' && vlanList(x.vtext != null ? x.vtext : (x.vlans || []).join(',')) === null
                ? 'A VLAN is a number from 1 to 4094, such as 100, 200-205'
                : x.vmode === 'trunk' && !(x.tagged || []).filter((t: any) => t !== x.subnet).length && !(vlanList(x.vtext != null ? x.vtext : (x.vlans || []).join(',')) || []).length
                  ? 'A trunk carries at least one other subnet: tick it, or type its VLAN'
                  : '';
    // a cluster has no network of its own: the network of its nodes, edited on Network of the nodes
    const nodes = S.elements.filter((x) => x.part === (this as any).id && (x.net || []).length).sort(byName),
      isCl = S.elements.some((x) => x.part === (this as any).id) && !(d.net || []).length;
    const swName = (id: string) => S.elements.find((x) => x.id === id)?.name || 'unknown switch';
    const clNet = !nodes.length
      ? []
      : nodes[0].net.map((v) => ({
          name: v.name + (v.use ? ', ' + v.use : ''),
          how: (v.mode || 'No bond') + (v.bond ? ', bond ' + v.bond : ''),
          nics: v.nics.map(
            (k) =>
              k.nic +
              ' → ' +
              swName(k.sw) +
              ': ' +
              nodes
                .map((x) => {
                  const w = (x.net || []).find((y) => y.name === v.name),
                    n = w && w.nics.find((z) => z.nic === k.nic);
                  return (n && n.port) || '—';
                })
                .join(', '),
          ),
        }));
    (this as any).cardBad = !isCl && mode === 'cards' && list.some((x: any, i: number) => errOf(x, i));
    return {
      isCl,
      notCl: !isCl,
      clNet,
      clNone: isCl && !nodes.length,
      clNetHelp: nodes.length ? 'The same on its ' + nOf(nodes.length, 'node', 'nodes') + ' (' + nodes.map((x) => x.name).join(', ') + '); the ports are listed node by node, in that order.' : '',
      editNodesNet: () => {
        S.netOf = (this as any).id;
      },
      netCards: mode === 'cards',
      netPorts: mode === 'ports',
      pickCards: () => this.setState({ netMode: 'cards' }),
      pickPorts: () => this.setState({ netMode: 'ports' }),
      cardsHelp: 'A virtual machine or an appliance, such as Prism Central, vCenter, NDB or a CVM: each network card is in a subnet, with its address there.',
      portsHelp: 'A physical server, such as a node or a host: each vswitch, its bond, and the switch port of each NIC.',
      crows: list.map((x: any, i: number) => ({
        hid: 'card' + i,
        nic: x.nic,
        onNic: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setC((l: any) => {
            l[i].nic = e.target.value.trim().slice(0, 20);
            return l;
          }),
        nl: 'Name of network card ' + (i + 1),
        sub: x.subnet,
        onSub: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setC((l: any) => {
            l[i].subnet = e.target.value;
            if (l[i].ip && subOfIp(l[i].ip)?.id !== e.target.value) l[i].ip = d.ips.find((ip: string) => subOfIp(ip)?.id === e.target.value) || '';
            return l;
          }),
        sl: 'Subnet of ' + (x.nic || 'card ' + (i + 1)),
        ip: x.ip,
        onIp: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setC((l: any) => {
            l[i].ip = e.target.value;
            if (e.target.value) l[i].subnet = subOfIp(e.target.value)?.id || l[i].subnet;
            return l;
          }),
        il: 'Address of ' + (x.nic || 'card ' + (i + 1)),
        ips: [{ v: '', t: 'No address of its own here' }].concat(d.ips.filter(isV4).map((ip: string) => ({ v: ip, t: ip + (d.roles?.[ip] ? ', ' + d.roles[ip] : '') }))),
        vmode: x.vmode || 'access',
        onVmode: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setC((l: any) => {
            l[i].vmode = e.target.value;
            if (e.target.value === 'trunk') {
              l[i].tagged = l[i].tagged || [];
              l[i].vtext = l[i].vtext || '';
            }
            return l;
          }),
        trunk: x.vmode === 'trunk',
        tlist: S.subnets
          .filter((k) => k.id !== x.subnet)
          .sort((a, b) => ((a.vlan || 9999) as any) - ((b.vlan || 9999) as any) || byName(a, b))
          .map((k) => ({
            t: k.name + ' ' + k.cidr + (k.vlan ? ', VLAN ' + k.vlan : ''),
            on: (x.tagged || []).includes(k.id),
            flip: () =>
              setC((l: any) => {
                const t = l[i].tagged || [];
                l[i].tagged = t.includes(k.id) ? t.filter((z: any) => z !== k.id) : t.concat(k.id);
                return l;
              }),
          })),
        tnone: S.subnets.filter((k) => k.id !== x.subnet).length === 0,
        vtext: (
          <Values
            id={'cr-v-' + i}
            one={'Other VLAN of ' + (x.nic || 'card ' + (i + 1))}
            many={'Other VLANs of ' + (x.nic || 'card ' + (i + 1))}
            add="Add a VLAN"
            list={split(x.vtext != null ? x.vtext : (x.vlans || []).join(','))}
            onList={(v: any) =>
              setC((l: any) => {
                l[i].vtext = v.join(', ');
                return l;
              })
            }
            clean={(v: any) => v.replace(/[^0-9-]/g, '').slice(0, 9)}
            most={30}
            width={110}
            small
            ph="200-205"
            wrong={(v: any) => (vlanList(v) ? '' : v + ' is not a VLAN.')}
          />
        ),
        native: (() => {
          const n = S.subnets.find((k) => k.id === x.subnet);
          return n ? n.name + (n.vlan ? ' (VLAN ' + n.vlan + ')' : '') + ' untagged' : 'no untagged subnet';
        })(),
        tagText: (() => {
          const t = S.subnets.filter((k) => (x.tagged || []).includes(k.id)),
            v = vlanList(x.vtext != null ? x.vtext : (x.vlans || []).join(','));
          return t.length || (v && v.length)
            ? t
                .map((k) => k.name + (k.vlan ? ' (VLAN ' + k.vlan + ')' : ''))
                .concat((v || []).map((n) => 'VLAN ' + n))
                .join(', ') + ' tagged'
            : 'no tagged subnet yet';
        })(),
        err: errOf(x, i),
        del: () => setC((l: any) => l.filter((_: any, j: number) => j !== i)),
        dl: 'Remove ' + (x.nic || 'network card ' + (i + 1)),
      })),
      csubs: [{ v: '', t: 'In none of the subnets of ' + S.app }].concat(S.subnets.map((x) => ({ v: x.id, t: x.name + ' ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') }))),
      cnone: !list.length,
      addCard: () =>
        setC((l: any) => {
          let k = 0;
          while (l.some((x: any) => x.nic === 'eth' + k)) k++;
          return l.concat({ nic: 'eth' + k, role: '', ip: '', subnet: '', vs: '' });
        }),
      fillCards: () => this.setState({ cards: cardsFrom(d.ips, d.roles) }),
      canFill: d.ips.some(isV4),
    };
  }
  constructor(p: any) {
    super(p);
    const c = S.elements.find((x) => x.id === S.compEdit);
    (this as any).old = c || null;
    (this as any).id = c ? c.id : 'new component';
    const uses = (x: Comp) => x.deps.find((d) => d.id === (this as any).id),
      needs = Object.fromEntries((c ? c.deps : []).filter((d) => d.id).map((d) => [d.id, d.k])),
      used = Object.fromEntries(S.elements.filter((x) => c && uses(x)).map((x) => [x.id, uses(x)!.k]));
    (this as any).first = { needs: { ...needs }, used: { ...used } };
    this.state = {
      d: c
        ? {
            ...c,
            net: (c.net || []).map((v) => ({ ...v, nics: v.nics.map((n) => ({ ...n })) })),
            part: c.part || '',
            vers: versOf(c),
            region: (c.meta as any)?.region || '',
            lvPc: (c.meta as any)?.pc || '',
            lvVc: (c.meta as any)?.vc || '',
            lvMg: (c.meta as any)?.mgmt || '',
            team: c.team || '',
          }
        : {
            name: '',
            kind: '',
            desc: '',
            env: '',
            fqdns: [],
            ips: [],
            restricted: false,
            all: '',
            deps: [],
            net: [],
            part: '',
            vers: [],
            region: '',
            lvPc: '',
            lvVc: '',
            lvMg: '',
            team: '',
          },
      groups: c ? c.deps.filter((d) => d.ids).map((d) => ({ ...d, ids: [...(d.ids as any)] })) : [],
      needs,
      used,
      tab: 'needs',
      lq: '',
      add: null,
      aq: '',
      fqErr: '',
      ipErr: '',
      del: false,
      busy: false,
      netMode: null,
      cards: c && (c.meta as any)?.vnics ? (c.meta as any).vnics.map((x: any) => ({ ...x })) : null,
    };
  }
  // every component as it would be once saved
  // Who can be a member. An AHV cluster (Prism Element) keeps its nodes and CVMs in its own subnets; a vSphere cluster may stretch
  // over two sites (vSphere Metro Storage Cluster), so other subnets are listed too, marked. Parts of another component are left out.
  adds(g: any, i: any, others: Comp[], setG: any) {
    const s = this.state,
      d = s.d,
      subOf = (ip: string) =>
        S.subnets.find((x) => {
          const c = cidrOf(x.cidr);
          return c && isV4(ip) && ip2n(ip) >= c.lo && ip2n(ip) <= c.hi;
        });
    const mine = new Set(
      d.ips
        .concat(...g.ids.map((id: string) => (S.elements.find((x) => x.id === id) || { ips: [] }).ips))
        .map(subOf)
        .filter(Boolean)
        .map((x: any) => x.id),
    );
    const inMine = (x: Comp) =>
        x.ips.some((ip) => {
          const n = subOf(ip);
          return n && mine.has(n.id);
        }),
      ahv = d.kind === 'AHV cluster',
      vmw = d.kind === 'VMware cluster',
      wide = s.wide?.[i];
    // a cluster is never a member of another cluster's group
    const base = others.filter((x) => !g.ids.includes(x.id) && (!x.part || x.part === (this as any).id) && !((ahv || vmw) && mainIn(CFG.type, x.kind) === 'Clusters'));
    const list = ahv && mine.size && !wide ? base.filter(inMine) : base,
      names = S.subnets
        .filter((x) => mine.has(x.id))
        .map((x) => x.name + ' ' + x.cidr)
        .join(', ');
    const hidden = base.length - list.length;
    return {
      adds: list
        .sort((a, b) => (vmw ? (inMine(b) ? 1 : 0) - (inMine(a) ? 1 : 0) : 0) || byName(a, b))
        .map((x) => ({ id: x.id, name: x.name + ', ' + x.kind + (vmw && mine.size && !inMine(x) ? ', other subnet (Metro)' : '') })),
      onAdd: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => e.target.value && setG(i, { ids: g.ids.concat(e.target.value) }),
      addNote: ahv
        ? !mine.size
          ? 'Give the cluster its address first: then only the components in its subnets are listed.'
          : wide
            ? 'All components are listed, also outside ' + names + '.'
            : 'Only the components in the subnets of this cluster: ' +
              names +
              '. An AHV cluster keeps its nodes and CVMs together.' +
              (hidden ? ' ' + nOf(hidden, 'other component is', 'other components are') + ' not listed.' : '')
        : vmw && mine.size
          ? 'Components of other subnets are listed too, marked “other subnet (Metro)”: a vSphere Metro Storage Cluster stretches over two sites.'
          : '',
      canWiden: ahv && mine.size > 0,
      widenLabel: wide ? 'Only its subnets' : 'Show all components',
      widen: () => this.setState((z: any) => ({ wide: { ...(z.wide || {}), [i]: !wide } })),
    };
  }
  draft() {
    const s = this.state,
      mine = {
        ...s.d,
        id: (this as any).id,
        deps: Object.entries(s.needs)
          .map(([id, k]) => ({ id, k }))
          .concat(this.groups() as any),
        net: this.net(),
      },
      rest = S.elements
        .filter((x) => x.id !== (this as any).id)
        .map((x) => ({ ...x, deps: x.deps.filter((d) => d.id !== (this as any).id).concat(s.used![x.id] ? { id: (this as any).id, k: s.used![x.id] } : []) }));
    return rest.concat(mine);
  }
  renderVals() {
    const s: any = this.state,
      d = s.d,
      up = (o: { name: string } | { env: string } | { team: string } | { desc: string } | { restricted: boolean } | { all: string }) =>
        this.setState((z: any) => ({ d: { ...z.d, ...o }, del: false })),
      draft = this.draft(),
      links = linksOf(draft),
      side: any = s.tab,
      put = (o: { [x: string]: string }) => this.setState((z: any) => ({ [side]: { ...z[side], ...o } as any, del: false })),
      off = (id: string) =>
        this.setState((z: any) => {
          const n = { ...z[side] };
          delete n[id];
          return { [side]: n as any, del: false };
        });
    const all = (id: string) => (side === 'needs' ? links.find((l: any) => l.all && l.a === (this as any).id && l.b === id) : links.find((l: any) => l.all && l.b === (this as any).id && l.a === id)),
      others = S.elements.filter((x) => x.id !== (this as any).id),
      lq = s.lq!.trim().toLowerCase();
    const usedF = new Set(others.flatMap((x) => (x.fqdns || []).map((f) => f.toLowerCase()))),
      usedI = new Set(others.flatMap((x) => x.ips || []));
    const taken = others.some((x) => x.name.toLowerCase() === d.name.trim().toLowerCase()),
      loop = loopsOf(draft, links).find((g: any) => g.includes((this as any).id)),
      label = (id: string) => (id === (this as any).id ? d.name.trim() || 'this component' : draft.find((x) => x.id === id)?.name),
      count = (k: string) => Object.keys(s[k]).length;
    const addFq = (t: any) => {
      const l = split(t),
        bad = l.filter((x) => !isFqdn(x));
      up({ fqdns: uniq(d.fqdns.concat(l.filter(isFqdn).map((x) => x.toLowerCase()))) } as any);
      this.setState({
        fqErr: bad.length ? (bad.some(isIp) ? bad.find(isIp) + ' is an IP address. Add it below.' : 'Enter the full name, such as web01.myhomelab.local.') : '',
      });
    };
    const addIp = (t: any) => {
      const l = split(t),
        bad = l.filter((x) => !isIp(x));
      up({ ips: uniq(d.ips.concat(l.filter(isIp).map((x) => x.toLowerCase()))) } as any);
      this.setState({ ipErr: bad.length ? 'Not an IP address: ' + bad.join(', ') : '' });
    };
    const chipsOf = (k: string) => d[k].map((name: string) => ({ name, label: 'Remove ' + name, remove: () => up({ [k]: d[k].filter((x: any) => x !== name) } as any) })),
      done = () => go(S.compBack === 'CompPage' && !S.elements.some((x) => x.id === S.compId) ? 'CompAdmin' : S.compBack);
    const rows = others
      .slice()
      .sort((x, y) => ((this as any).first[side][y.id] ? 1 : 0) - ((this as any).first[side][x.id] ? 1 : 0) || byName(x, y))
      .filter((x) => !lq || compText(x).includes(lq) || s[side][x.id])
      // The parts of a component (nodes, CVMs, workers) are reached through it: hidden unless asked for, ticked or searched
      .filter((x) => !x.part || s.showParts || !!lq || s[side][x.id] || all(x.id))
      .map((x) => {
        const own = s[side][x.id],
          l = !own && all(x.id),
          on = !!own || !!l;
        return {
          hid: 'l-' + x.id,
          name: x.name,
          sub: x.kind + (l ? (side === 'needs' ? '. Everything depends on it' : '. It depends on this one, like everything') : ''),
          on,
          locked: !!l,
          bg: on ? '#fde8e6' : '#f8f0ef',
          k: own || (l ? l.k : 'stop'),
          sl: side === 'needs' ? 'Without ' + x.name : x.name + ' without this one',
          flip: () => (own ? off(x.id) : put({ [x.id]: 'stop' })),
          onK: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => put({ [x.id]: e.target.value }),
        };
      });
    const was: Comp | undefined = (this as any).old;
    return {
      title: was ? 'Edit ' + was.name : 'New component',
      // 2.6c (Jerem, 20 December 2026, 21:55: "if we select pc on admin view it should open the settings of the pc in admin view"): its page, one link away
      itsPage: was ? compHref(was.id) : '',
      envGiven: d.kind === 'Prism Central' ? 'Given to its clusters, unless they have one.' : '',
      name: d.name,
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ name: e.target.value.slice(0, 80) }),
      taken: taken ? 'Another component already has this name.' : '',
      kind: d.kind,
      kindText: d.kind || 'Choose a type',
      kindIcon: d.kind ? icon(d.kind, 20) : null,
      kindOpen: !!this.state.kindOpen,
      toggleKind: () => this.setState({ kindOpen: !this.state.kindOpen }),
      kindMenu: this.state.kindOpen ? (
        <CatMenu
          id="ck-m"
          cfg={CFG.type}
          t={RED_T}
          taken={d.kind ? [d.kind] : []}
          pick={(k: any) => {
            up({ kind: k } as any);
            this.setState({ kindOpen: false });
            setTimeout(() => {
              const b = document.getElementById('ck');
              b && b.focus();
            });
          }}
          create={() => {}}
          done={() => this.setState({ kindOpen: false })}
        />
      ) : null,
      env: d.env,
      onEnv: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ env: e.target.value }),
      team: d.team || '',
      onTeam: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ team: e.target.value }),
      teamOpts: [{ v: '', t: 'No team' }].concat(S.teams.map((t) => ({ v: t.id, t: t.name }))),
      hasTeams: S.teams.length > 0,
      teamHelp: (this as any).old?.meta?.src ? 'Its team and the admins see it.' : 'It owns it: on the map, the other teams see it locked.',
      // Environments lists the servers the accounts of the vault open; a component is listed there when asked
      envRowShow: !this.envRowHas(),
      envRow: this.envRowOn(),
      toggleEnvRow: () => this.setState({ envRow: !this.envRowOn() }),
      envRowHelp: this.envRowHas()
        ? ''
        : (d.fqdns || [])[0] || d.name.trim()
          ? 'As ' + ((d.fqdns || [])[0] || d.name.trim()) + ((d.ips || [])[0] ? ', ' + d.ips[0] : '') + ', in ' + (d.env || S.envNames[0] || 'the first environment')
          : '',
      desc: d.desc,
      onDesc: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ desc: e.target.value.slice(0, 300) }),
      fqdns: chipsOf('fqdns'),
      ips: chipsOf('ips'),
      fqErr: s.fqErr,
      ipErr: s.ipErr,
      // 2.0b: a server already on another component is not offered again
      cfqdn: this.combo(
        'cfqdn',
        S.servers.filter((x) => !d.fqdns.includes(x.f) && !usedF.has(x.f.toLowerCase()) && !split(x.ip).some((i) => usedI.has(i))).map(srvOpt),
        (id) => {
          const x = S.servers.find((v) => v.id === id);
          up({ fqdns: uniq(d.fqdns.concat(x!.f)), ips: uniq(d.ips.concat(split(x!.ip).filter(isIp))) } as any);
          this.setState({ fqErr: '' });
        },
        addFq,
        '',
        'Add',
      ),
      cip: this.combo(
        'cip',
        S.servers
          .flatMap((x) =>
            split(x.ip)
              .filter(isIp)
              .map((i) => ({ id: i, name: i, sub: x.f })),
          )
          .filter((x) => !d.ips.includes(x.id) && !usedI.has(x.id) && !usedF.has(x.sub.toLowerCase())),
        addIp,
        addIp,
        '',
        'Add',
      ),
      visAll: !d.restricted,
      visAllText: (this as any).old && (this as any).old.meta?.src ? (d.team && teamName(d.team) ? 'The team ' + teamName(d.team) : 'Its team, once it has one') + ', and the admins' : 'Everyone', // 2.5e: what a reading added
      visAdm: d.restricted,
      setAll: () => up({ restricted: false }),
      setAdm: () => up({ restricted: true }),
      tabs: [
        ['needs', 'It depends on'],
        ['used', 'It is used by'],
      ].map(([id, n]) => ({
        name: n + (count(id) ? ', ' + count(id) : ''),
        on: side === id,
        bg: side === id ? '#ffffff' : 'transparent',
        fw: side === id ? 600 : 500,
        pick: () => this.setState({ tab: id, lq: '' }),
      })),
      tabHelp: side === 'needs' ? 'Tick what it needs to work.' : 'Tick what needs it to work.',
      many: others.length > 8,
      lq: s.lq,
      onLq: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ lq: e.target.value }),
      links: rows,
      noLinks: others.length ? (rows.length ? '' : 'Nothing matches.') : 'Add other components first.',
      ...(() => {
        const n = others.filter((x) => x.part && !s[side][x.id] && !all(x.id)).length;
        return {
          hasParts: n > 0,
          showParts: !!s.showParts,
          onShowParts: () => this.setState({ showParts: !s.showParts }),
          partsLabel: 'Show the parts of clusters too (' + nOf(n, 'node, CVM or worker', 'nodes, CVMs and workers') + ')',
        };
      })(),
      loop: loop ? loop.map(label).join(' and ') + ' need each other, so none of them can start first. Choose “Works with limits” for one of them if that is true.' : '',
      isAll: !!d.all,
      onAll: () => up({ all: d.all ? '' : 'limit' }),
      aStop: d.all === 'stop',
      aLimit: d.all === 'limit',
      setAStop: () => up({ all: 'stop' }),
      setALimit: () => up({ all: 'limit' }),
      ...this.extra(others),
      ...this.ways(),
      ...this.vers(),
      pa: this.partsAccess(),
      pr: this.prismVals(),
      // 2.3c; 2.5a: an NDB server only (or one read already), not every component: NDB is no part of a Prism Central or of a cluster
      ndbBox:
        S.role === 'Admin' && (d.kind.trim() === 'Database service' || (this as any).old?.meta?.ndb) ? (
          (this as any).old ? (
            <NdbSetup key={'ndb-' + (this as any).old.id} comp={(this as any).old} accounts={S.accounts || []} act={act} />
          ) : (
            <NdbSetup key="ndb-new" comp={{ fqdns: d.fqdns, ips: d.ips }} accounts={S.accounts || []} act={act} draft={(x: any) => ((this as any).ndbDraft = x)} />
          )
        ) : null,
      // 2.5e: reading an NSX Manager; the same form
      nsxBox:
        S.role === 'Admin' && ((this as any).old ? (this as any).old.kind : d.kind.trim()) === 'NSX Manager' ? (
          (this as any).old ? (
            <NdbSetup key={'nsx-' + (this as any).old.id} source="nsx" comp={S.elements.find((x) => x.id === (this as any).old.id) || (this as any).old} accounts={S.accounts || []} act={act} />
          ) : (
            <NdbSetup key="nsx-new" source="nsx" comp={{ fqdns: d.fqdns, ips: d.ips }} accounts={S.accounts || []} act={act} draft={(x: any) => ((this as any).nsxDraft = x)} />
          )
        ) : null,
      // 2.4a: reading a vCenter, and its clusters ticked into Components
      vcBox:
        S.role === 'Admin' && ((this as any).old ? (this as any).old.kind : d.kind.trim()) === 'vCenter' ? (
          (this as any).old ? (
            <VcenterSetup key={'vc-' + (this as any).old.id} comp={S.elements.find((x) => x.id === (this as any).old.id) || (this as any).old} accounts={S.accounts || []} act={act} call={call} />
          ) : (
            <VcenterSetup key="vc-new" comp={{ fqdns: d.fqdns, ips: d.ips }} accounts={S.accounts || []} act={act} call={call} draft={(x: any) => ((this as any).vcDraft = x)} />
          )
        ) : null,
      lvl: (() => {
        // 2.1: where it sits on the map by levels
        const k = d.kind.trim(),
          up2 = (o: { lvMg?: string; region?: string; lvPc?: string; lvVc?: string }) => this.setState((z: any) => ({ d: { ...z.d, ...o } }));
        const isPc = k === 'Prism Central',
          isCl = NX_KINDS.includes(k),
          isK8s = k === 'Kubernetes'; // 2.5e: its management cluster
        return {
          on: isPc || isCl || isK8s,
          title: isK8s ? 'Management' : 'On the map by levels',
          isK8s,
          mg: d.lvMg || '',
          onMg: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up2({ lvMg: e.target.value }),
          mgs: [{ v: '', t: 'None' }].concat(S.elements.filter((x) => x.kind === 'Kubernetes' && x.id !== (this as any).id).map((x) => ({ v: x.id, t: x.name }))),
          isPc,
          isCl,
          region: d.region || '',
          onRegion: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up2({ region: e.target.value }),
          regions: uniq(S.elements.map((x) => (x.kind === 'Prism Central' && x.id !== (this as any).id ? ((x.meta as any)?.region || '').trim() : '')).filter(Boolean)).sort(),
          pc: d.lvPc || '',
          onPc: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up2({ lvPc: e.target.value }),
          pcs: [{ v: '', t: 'None' }].concat(S.elements.filter((x) => x.kind === 'Prism Central').map((x) => ({ v: x.id, t: x.name }))),
          vc: d.lvVc || '',
          onVc: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up2({ lvVc: e.target.value }),
          vcs: [{ v: '', t: 'None' }].concat(S.elements.filter((x) => x.kind === 'vCenter').map((x) => ({ v: x.id, t: x.name }))),
          hasVc: k !== 'AHV cluster' || !!d.lvVc,
          pcNote:
            ((this as any).old && (this as any).old.meta?.pc) === d.lvPc && d.lvPc ? 'Set by the last reading of that Prism Central.' : 'Reading a Prism Central sets it for each of its clusters.',
        };
      })(),
      cantSave:
        !d.name.trim() || taken || s.busy || this.ways().waysBad || (this.netMode() === 'ports' && (this as any).portBad) || (this as any).cardBad || (this as any).paBad || (this as any).verBad,
      cancel: done,
      save: async () => {
        this.setState({ busy: true });
        const list = (k: string) => Object.entries(s[k]).map(([id, v]) => ({ id, k: v })),
          r = await act(
            (this as any).old ? 'PUT' : 'POST',
            `/api/components${(this as any).old ? '/' + (this as any).id : ''}`,
            {
              access: toAccess(d.access),
              name: d.name.trim(),
              kind: d.kind.trim(),
              desc: d.desc.trim(),
              env: d.env,
              team: d.team || '',
              envRow: this.envRowOn(),
              fqdns: d.fqdns,
              ips: d.ips,
              restricted: d.restricted,
              all: d.all,
              vers: (d.vers || []).map((x: any) => ({ product: x.p, version: x.v.trim() })),
              ...(d.kind.trim() === 'Prism Central' ? { region: d.region.trim() } : {}),
              ...(NX_KINDS.includes(d.kind.trim()) ? { pc: d.lvPc, vc: d.lvVc } : {}),
              ...(d.kind.trim() === 'Kubernetes' && (d.lvMg || '') !== ((this as any).old?.meta?.mgmt || '') ? { mgmt: d.lvMg || '' } : {}),
              needs: list('needs'),
              used: list('used'),
              part: d.part,
              groups: this.groups(),
              net: S.elements.some((x) => x.part === (this as any).id) && !(d.net || []).length ? [] : this.netMode() === 'ports' ? this.net() : [],
              vnics:
                S.elements.some((x) => x.part === (this as any).id) && !(d.net || []).length
                  ? null
                  : this.netMode() === 'cards'
                    ? s.cards === null && !s.netMode && S.elements.some((x) => x.part === (this as any).id)
                      ? null
                      : this.cardList().map((x: any) => ({
                          nic: x.nic.trim(),
                          role: x.role || '',
                          ip: x.ip || '',
                          subnet: x.subnet || '',
                          vs: x.vs || '',
                          ...(x.vmode === 'trunk'
                            ? {
                                vmode: 'trunk',
                                tagged: (x.tagged || []).filter((t: any) => t !== x.subnet && S.subnets.some((k) => k.id === t)),
                                vlans: vlanList(x.vtext != null ? x.vtext : (x.vlans || []).join(',')) || [],
                              }
                            : {}),
                        }))
                    : [],
            },
            'Component saved',
          );
        if (!r) return this.setState({ busy: false });
        const pw = (this as any).paSave ? (this as any).paSave() : null;
        if (pw && !(await act('PUT', `/api/clusters/${r.id}/access`, { parts: Object.fromEntries(Object.entries(pw).map(([k, l]) => [k, toAccess(l as any)])) })))
          return this.setState({ busy: false });
        S.compId = r.id;
        if (S.compBack === 'DepMap') S.mapSel = r.id;
        if (!(this as any).old && (await this.readNew(r.id))) return;
        done();
      },
      canDel: !!(this as any).old,
      delErr: '',
      delLabel: s.del ? 'Click again to delete' + (count('used') ? ', ' + count('used') + (count('used') === 1 ? ' component uses it' : ' components use it') : '') : 'Delete component',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', `/api/components/${(this as any).id}`, undefined, 'Component deleted')) {
          S.mapSel = null;
          done();
        } else this.setState({ del: false });
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<CompEdit['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="CompEdit" banner v={v as any}>
      <div className="body">
        <h1 className="h1">{v.title}</h1>
        {v.itsPage ? (
          <p className="m-0 muted" style={{ marginTop: '-8px' }}>
            <a href={v.itsPage} className="accent w-600">
              Its page
            </a>
            {' shows what it manages and what the last reading gave.'}
          </p>
        ) : null}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">Component</h2>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="cn" className="w-500">
                  Name
                </label>
                <input id="cn" type="text" value={v.name} onChange={v.onName} className="field" />
              </div>
              {v.taken ? (
                <p role="alert" className="m-0 bad fs-15">
                  {v.taken}
                </p>
              ) : null}
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="ck" className="w-500">
                    Type
                  </label>
                  <button
                    id="ck"
                    type="button"
                    aria-expanded={v.kindOpen}
                    onClick={v.toggleKind}
                    className="border-box row middle gap-10 ink left"
                    style={{ width: '100%', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  >
                    <span className="accent row">{v.kindIcon}</span>
                    <span className="grow break">{v.kindText}</span>
                    <Icon name="chevron-down" size={18} />
                  </button>
                </div>
                {v.kindOpen ? (
                  <div className="min-0" style={{ flex: '1 1 100%' }}>
                    {v.kindMenu}
                  </div>
                ) : null}
                <div className="min-0 col gap-6" style={{ flex: '1 1 160px' }}>
                  <label htmlFor="cv" className="w-500">
                    Environment
                  </label>
                  <select id="cv" value={v.env} onChange={v.onEnv} className="field">
                    <option value="">Not set</option>
                    <option>Production</option>
                    <option>Staging</option>
                    <option>Lab</option>
                  </select>
                  {v.envGiven ? <span className="fs-14 muted">{v.envGiven}</span> : null}
                </div>
                {v.hasTeams ? (
                  <div className="min-0 col gap-6" style={{ flex: '1 1 160px' }}>
                    <label htmlFor="ct" className="w-500">
                      Team
                    </label>
                    <select id="ct" value={v.team} onChange={v.onTeam} aria-describedby="ct-h" className="field">
                      {v.teamOpts?.map((o, i) => (
                        <option key={i} value={o?.v}>
                          {o?.t}
                        </option>
                      ))}
                    </select>
                    <span id="ct-h" className="fs-14 muted">
                      {v.teamHelp}
                    </span>
                  </div>
                ) : null}
                {v.envRowShow ? (
                  <label htmlFor="ce-envrow" className="row top gap-10" style={{ flex: '1 1 100%' }}>
                    <input id="ce-envrow" type="checkbox" checked={v.envRow} onChange={v.toggleEnvRow} style={{ width: '20px', height: '20px', margin: '3px 0 0', accentColor: '#2a1210' }} />
                    <span>List it in Environments too, to keep its accounts there{v.envRowHelp ? <span className="block fs-14 muted">{v.envRowHelp}</span> : null}</span>
                  </label>
                ) : null}
              </div>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="cd" className="w-500">
                  Description
                </label>
                <input id="cd" type="text" value={v.desc} onChange={v.onDesc} className="field" />
              </div>
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Addresses</h2>
              <div className="col gap-8">
                <span className="w-500">FQDN</span>
                <div className="row wrap gap-8">
                  {v.fqdns?.map((x: any, i: number) => (
                    <button
                      key={i}
                      type="button"
                      onClick={x?.remove}
                      aria-label={x?.label}
                      className="inline-row middle gap-8 border-box ink fs-15"
                      style={{ padding: '0 12px', borderRadius: '10px', background: '#fde8e6', minHeight: '44px', border: '0' }}
                    >
                      {x?.name}
                      <Icon name="close" size={16} />
                    </button>
                  ))}
                  <button type="button" aria-label="Add an FQDN" aria-expanded={v.cfqdn?.open} onClick={v.cfqdn?.toggle} className="icon-btn dark">
                    <Icon name="plus" />
                  </button>
                </div>
                {v.cfqdn?.open ? (
                  <div className="panel">
                    <label htmlFor="cfqdn-q" className="w-500 fs-15">
                      Find a server, or type a full name
                    </label>
                    <input id="cfqdn-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                    <div role="group" aria-label="Suggestions" className="col gap-2">
                      {v.cfqdn?.opts?.map((o, i) => (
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
                      {v.cfqdn?.none ? (
                        <p className="m-0 muted fs-15">
                          {'Nothing matches. '}
                          {v.cfqdn?.hint}
                        </p>
                      ) : null}
                      {v.cfqdn?.canCreate ? (
                        <button
                          type="button"
                          onClick={v.cfqdn?.create}
                          className="accent w-600 left break"
                          style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #b3161f', borderRadius: '10px', background: '#ffffff' }}
                        >
                          {v.cfqdn?.createLabel}
                        </button>
                      ) : null}
                    </div>
                  </div>
                ) : null}
                {v.fqErr ? (
                  <p role="alert" className="m-0 bad fs-15">
                    {v.fqErr}
                  </p>
                ) : null}
                <span className="fs-14 muted">Several are fine, such as the nodes of a cluster.</span>
              </div>
              <div className="col gap-8">
                <span className="w-500">IP addresses</span>
                <div className="row wrap gap-8">
                  {v.ips?.map((x: any, i: number) => (
                    <button
                      key={i}
                      type="button"
                      onClick={x?.remove}
                      aria-label={x?.label}
                      className="inline-row middle gap-8 border-box ink fs-15"
                      style={{ padding: '0 12px', borderRadius: '10px', background: '#fde8e6', minHeight: '44px', border: '0' }}
                    >
                      {x?.name}
                      <Icon name="close" size={16} />
                    </button>
                  ))}
                  <button type="button" aria-label="Add an IP address" aria-expanded={v.cip?.open} onClick={v.cip?.toggle} className="icon-btn dark">
                    <Icon name="plus" />
                  </button>
                </div>
                {v.cip?.open ? (
                  <div className="panel">
                    <label htmlFor="cip-q" className="w-500 fs-15">
                      Find a server, or type an address
                    </label>
                    <input id="cip-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                    <div role="group" aria-label="Suggestions" className="col gap-2">
                      {v.cip?.opts?.map((o, i) => (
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
                      {v.cip?.none ? (
                        <p className="m-0 muted fs-15">
                          {'Nothing matches. '}
                          {v.cip?.hint}
                        </p>
                      ) : null}
                      {v.cip?.canCreate ? (
                        <button
                          type="button"
                          onClick={v.cip?.create}
                          className="accent w-600 left break"
                          style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #b3161f', borderRadius: '10px', background: '#ffffff' }}
                        >
                          {v.cip?.createLabel}
                        </button>
                      ) : null}
                    </div>
                  </div>
                ) : null}
                {v.ipErr ? (
                  <p role="alert" className="m-0 bad fs-15">
                    {v.ipErr}
                  </p>
                ) : null}
                <span className="fs-14 muted" />
              </div>
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">How to access it</h2>
              <p className="m-0 muted fs-15">
                How to open it: its web page, SSH, SCP, RDP, VNC, Telnet, or any other link. Everyone who sees the component gets the buttons. No password is kept here: they stay in the vault.
              </p>
              {v.ways?.map((w: any, i: number) => (
                <div key={i} role="group" aria-label={w?.gl} className="col gap-10" style={{ padding: '14px', borderRadius: '14px', background: '#f8f0ef' }}>
                  <div className="row wrap gap-10">
                    <div className="min-0 col gap-6" style={{ flex: '1 1 130px' }}>
                      <label htmlFor={`${w?.hid ?? ''}-k`} className="w-500">
                        Type
                      </label>
                      <select id={`${w?.hid ?? ''}-k`} value={w?.kind} onChange={w?.onKind} className="field">
                        {v.kinds?.map((o, i) => (
                          <option key={i} value={o?.v}>
                            {o?.t}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '2 1 200px' }}>
                      <label htmlFor={`${w?.hid ?? ''}-l`} className="w-500">
                        Name
                      </label>
                      <input id={`${w?.hid ?? ''}-l`} type="text" value={w?.label} onChange={w?.onLabel} placeholder={w?.labelPh} className="field" />
                    </div>
                  </div>
                  {w?.isUrl ? (
                    <div className="col gap-6">
                      <label htmlFor={`${w?.hid ?? ''}-url`} className="w-500">
                        Link
                      </label>
                      <input id={`${w?.hid ?? ''}-url`} type="text" value={w?.url} onChange={w?.onUrl} placeholder="ipmi://, spice://, https://…" autoComplete="off" className="field mono" />
                    </div>
                  ) : null}
                  {w?.notUrl ? (
                    <div className="row wrap gap-10">
                      <div className="min-0 col gap-6" style={{ flex: '2 1 220px' }}>
                        <label htmlFor={`${w?.hid ?? ''}-h`} className="w-500">
                          Address
                        </label>
                        <input id={`${w?.hid ?? ''}-h`} type="text" list={`${w?.hid ?? ''}-hl`} value={w?.host} onChange={w?.onHost} autoComplete="off" className="field" />
                        <datalist id={`${w?.hid ?? ''}-hl`}>
                          {v.hosts?.map((x, i) => (
                            <option key={i} value={x as any} />
                          ))}
                        </datalist>
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 90px' }}>
                        <label htmlFor={`${w?.hid ?? ''}-p`} className="w-500">
                          Port
                        </label>
                        <input id={`${w?.hid ?? ''}-p`} type="text" inputMode="numeric" value={w?.port} onChange={w?.onPort} className="field" />
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                        <label htmlFor={`${w?.hid ?? ''}-x`} className="w-500">
                          {w?.extraLabel}
                        </label>
                        <input id={`${w?.hid ?? ''}-x`} type="text" value={w?.extra} onChange={w?.onExtra} placeholder={w?.extraPh} autoComplete="off" className="field" />
                      </div>
                      {w?.hasUser ? (
                        <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                          <label htmlFor={`${w?.hid ?? ''}-u`} className="w-500">
                            User
                          </label>
                          <input id={`${w?.hid ?? ''}-u`} type="text" value={w?.user} onChange={w?.onUser} placeholder="admin" autoComplete="off" className="field" />
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                  <div className="row wrap middle gap-10">
                    <span
                      style={{
                        flex: '1 1 240px',
                        minWidth: '0',
                        fontSize: '14px',
                        color: w?.fg,
                        fontFamily: "'JetBrains Mono', Consolas, monospace",
                        overflowWrap: 'anywhere',
                      }}
                    >
                      {w?.preview}
                    </span>
                    <button
                      type="button"
                      onClick={w?.del}
                      aria-label={w?.delAl}
                      className="inline-row middle centered gap-8 w-600 border-box bad"
                      style={{
                        minHeight: '44px',
                        padding: '0 16px',
                        borderRadius: '12px',
                        textDecoration: 'none',
                        border: '1px solid #e0a19b',
                        background: '#ffffff',
                      }}
                    >
                      Remove
                    </button>
                  </div>
                </div>
              ))}
              {v.found ? (
                <div className="row wrap middle gap-8" style={{ padding: '12px 14px', borderRadius: '12px', border: '1px dashed #a0827f' }}>
                  <span className="fs-15" style={{ flex: '1 1 260px' }}>
                    {v.foundText}
                  </span>
                  {v.foundWays?.map((f, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={f?.add}
                      className="inline-row middle centered gap-8 w-600 border-box ink"
                      style={{
                        minHeight: '44px',
                        padding: '0 16px',
                        borderRadius: '12px',
                        textDecoration: 'none',
                        border: '1px solid #ecd9d7',
                        background: '#ffffff',
                      }}
                    >
                      {'Add '}
                      {f?.name}
                    </button>
                  ))}
                </div>
              ) : null}
              <div>
                <button
                  type="button"
                  onClick={v.addWay}
                  className="inline-row middle centered gap-8 w-600 border-box ink"
                  style={{
                    minHeight: '44px',
                    padding: '0 16px',
                    borderRadius: '12px',
                    textDecoration: 'none',
                    border: '1px solid #ecd9d7',
                    background: '#ffffff',
                  }}
                >
                  Add a way to access it
                </button>
              </div>
            </section>
            <section aria-labelledby="ver-t" className="col gap-16 min-0">
              <h2 id="ver-t" className="h2">
                Versions
              </h2>
              <p className="m-0 fs-15 muted">
                {'What it runs, as the product shows it. '}
                {v.vhelp}
              </p>
              {v.vnone ? <p className="m-0 muted">No version yet.</p> : null}
              {v.vrows?.map((vr: any, i: number) => (
                <div key={i} role="group" aria-label={vr?.pl} className="col gap-4">
                  <div className="row wrap gap-8 middle">
                    <select
                      aria-label={vr?.pl}
                      value={vr?.p}
                      onChange={vr?.onP}
                      className="border-box same-font ink"
                      style={{
                        flex: '1 1 200px',
                        minHeight: '46px',
                        padding: '0 14px',
                        background: '#ffffff',
                        border: '1px solid #a0827f',
                        borderRadius: '12px',
                      }}
                    >
                      {v.vopts?.map((o, i) => (
                        <option key={i} value={o?.v}>
                          {o?.t}
                        </option>
                      ))}
                    </select>
                    <input
                      id={vr?.id}
                      type="text"
                      aria-label={vr?.vl}
                      value={vr?.v}
                      onChange={vr?.onV}
                      placeholder={vr?.ph}
                      maxLength={'40' as any}
                      className="border-box same-font ink"
                      style={{
                        flex: '1 1 160px',
                        minHeight: '46px',
                        padding: '0 14px',
                        background: '#ffffff',
                        border: '1px solid #a0827f',
                        borderRadius: '12px',
                      }}
                    />
                    <button
                      type="button"
                      onClick={vr?.del}
                      aria-label={vr?.dl}
                      className="inline-row middle centered gap-6 fs-15 w-600 border-box bad"
                      style={{
                        minHeight: '42px',
                        padding: '0 14px',
                        borderRadius: '10px',
                        border: '1px solid #ecd9d7',
                        background: '#ffffff',
                        borderColor: '#e0a19b',
                      }}
                    >
                      Remove
                    </button>
                  </div>
                  {vr?.err ? (
                    <p role="alert" className="m-0 fs-14 bad">
                      {vr?.err}
                    </p>
                  ) : null}
                </div>
              ))}
              <div className="row wrap gap-8">
                {v.vquick?.map((q: any, i: number) => (
                  <button
                    key={i}
                    type="button"
                    onClick={q?.add}
                    className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                    style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                  >
                    {q?.label}
                  </button>
                ))}
                <button
                  type="button"
                  onClick={v.vadd}
                  className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                  style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  {v.vaddLabel}
                </button>
              </div>
            </section>
            {v.lvl?.on ? (
              <section aria-labelledby="lv-t" className="col gap-12 min-0">
                <h2 id="lv-t" className="h2">
                  {v.lvl?.title}
                </h2>
                {v.lvl?.isPc ? (
                  <div className="col gap-6" style={{ maxWidth: '420px' }}>
                    <label htmlFor="lv-rg" className="w-500">
                      Region
                    </label>
                    <input
                      id="lv-rg"
                      type="text"
                      list="lv-rgs"
                      autoComplete="off"
                      value={v.lvl?.region}
                      onChange={v.lvl?.onRegion}
                      placeholder="Such as Paris · DC1"
                      aria-describedby="lv-rgh"
                      className="field"
                    />
                    <datalist id="lv-rgs">
                      {v.lvl?.regions?.map((r: any, i) => (
                        <option key={i} value={r} />
                      ))}
                    </datalist>
                    <span id="lv-rgh" className="fs-14 muted">
                      Prism Centrals of the same region are framed together on the map. A data centre, a site or a country. Given to what it manages, and to its NDB.
                    </span>
                  </div>
                ) : null}
                {v.lvl?.isCl ? (
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-6" style={{ flex: '1 1 240px' }}>
                      <label htmlFor="lv-pc" className="w-500">
                        Managed by the Prism Central
                      </label>
                      <select id="lv-pc" value={v.lvl?.pc} onChange={v.lvl?.onPc} aria-describedby="lv-pch" className="field">
                        {v.lvl?.pcs?.map((o, i) => (
                          <option key={i} value={o?.v}>
                            {o?.t}
                          </option>
                        ))}
                      </select>
                      <span id="lv-pch" className="fs-14 muted">
                        {v.lvl?.pcNote}
                      </span>
                    </div>
                    {v.lvl?.hasVc ? (
                      <div className="min-0 col gap-6" style={{ flex: '1 1 240px' }}>
                        <label htmlFor="lv-vc" className="w-500">
                          Its hosts managed by the vCenter
                        </label>
                        <select id="lv-vc" value={v.lvl?.vc} onChange={v.lvl?.onVc} className="field">
                          {v.lvl?.vcs?.map((o, i) => (
                            <option key={i} value={o?.v}>
                              {o?.t}
                            </option>
                          ))}
                        </select>
                      </div>
                    ) : null}
                  </div>
                ) : null}
                {v.lvl?.isK8s ? (
                  <div className="col gap-6" style={{ maxWidth: '420px' }}>
                    <label htmlFor="lv-mg" className="w-500">
                      Managed by the Kubernetes cluster
                    </label>
                    <select id="lv-mg" value={v.lvl?.mg} onChange={v.lvl?.onMg} aria-describedby="lv-mgh" className="field">
                      {v.lvl?.mgs?.map((o, i) => (
                        <option key={i} value={o?.v}>
                          {o?.t}
                        </option>
                      ))}
                    </select>
                    <span id="lv-mgh" className="fs-14 muted">
                      Its management cluster, such as the one of NKP. The reading of that cluster in Security sets it for those it deployed.
                    </span>
                  </div>
                ) : null}
              </section>
            ) : null}
            {v.pr?.on ? (
              <section aria-labelledby="pr-t" className="col gap-12 min-0" style={{ padding: '16px', borderRadius: '14px', background: '#f8f0ef' }}>
                <h2 id="pr-t" className="h2">
                  Versions from Prism
                </h2>
                <p className="m-0 fs-15 muted">{v.pr?.help}</p>
                {v.pr?.can ? (
                  <>
                    <div className="row wrap gap-10">
                      <div className="min-0 col gap-6" style={{ flex: '2 1 260px' }}>
                        <label htmlFor="pr-url" className="w-500">
                          Address of Prism
                        </label>
                        <input id="pr-url" type="text" value={v.pr?.url} onChange={v.pr?.onUrl} placeholder="https://prism.emeagso2026.local:9440" autoComplete="off" className="field mono" />
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                        <label htmlFor="pr-acc" className="w-500">
                          Account of the vault
                        </label>
                        <select id="pr-acc" value={v.pr?.acc} onChange={v.pr?.onAcc} className="field">
                          {v.pr?.accs?.map((o, i) => (
                            <option key={i} value={o?.v}>
                              {o?.t}
                            </option>
                          ))}
                        </select>
                      </div>
                      {v.pr?.hasEnvs ? (
                        <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                          <label htmlFor="pr-env" className="w-500">
                            Its password for
                          </label>
                          <select id="pr-env" value={v.pr?.env} onChange={v.pr?.onEnv} className="field">
                            {v.pr?.envs?.map((o, i) => (
                              <option key={i} value={o?.v}>
                                {o?.t}
                              </option>
                            ))}
                          </select>
                        </div>
                      ) : null}
                    </div>
                    <label htmlFor="pr-on" className="row middle gap-10">
                      <input id="pr-on" type="checkbox" checked={v.pr?.auto} onChange={v.pr?.toggleAuto} className="check dark" />
                      Read again at each automatic scan (Network, Scans)
                    </label>
                    <label htmlFor="pr-add" className="row top gap-10">
                      <input
                        id="pr-add"
                        type="checkbox"
                        checked={v.pr?.add}
                        onChange={v.pr?.toggleAdd}
                        className="fixed-size"
                        style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2a1210' }}
                      />
                      <span>
                        <span className="w-600">Add what the readings find</span>
                        <span className="block fs-14 muted">{v.pr?.addHelp}</span>
                      </span>
                    </label>
                    <div className="col gap-6">
                      <span id="pr-calls" className="w-600">
                        Calls at a time
                      </span>
                      <div
                        role="group"
                        aria-labelledby="pr-calls"
                        aria-describedby="pr-callsh"
                        className="row gap-4"
                        style={{ padding: '4px', borderRadius: '12px', background: '#ffffff', border: '1px solid #ecd9d7', alignSelf: 'flex-start' }}
                      >
                        {v.pr?.calls?.map((o) => (
                          <button
                            key={o.n}
                            type="button"
                            onClick={o.pick}
                            aria-pressed={o.on}
                            aria-label={o.n + (o.n === 1 ? ' call' : ' calls') + ' at a time'}
                            className="w-600"
                            style={{ minWidth: '46px', minHeight: '42px', border: '0', borderRadius: '9px', background: o.on ? '#2a1210' : 'transparent', color: o.on ? '#ffffff' : '#2a1210' }}
                          >
                            {o.n}
                          </button>
                        ))}
                      </div>
                      <span id="pr-callsh" className="fs-14 muted">
                        How many questions IT Factory asks this Prism at once. More is faster, and more work for it. When it says it is busy, IT Factory asks half as many, then goes back up by itself.
                      </span>
                    </div>
                    {v.pr?.addOld ? (
                      <p className="m-0 fs-15" style={{ padding: '10px 12px', borderRadius: '10px', background: '#fff1d6', color: '#5c3b00' }}>
                        {v.pr?.addOld}
                      </p>
                    ) : null}
                    <p className="m-0 fs-14 muted">Only accounts that open without approval are offered: IT Factory reads Prism by itself. The password stays in the vault and is never shown here.</p>
                    {v.pr?.isNew ? <p className="m-0 w-600">{v.pr?.newSay}</p> : null}
                    {v.pr?.isOld ? (
                      <div className="row wrap gap-8">
                        <button
                          type="button"
                          onClick={v.pr?.save}
                          disabled={v.pr?.cant}
                          className="inline-row middle centered gap-6 fs-15 w-600 border-box"
                          style={{ minHeight: '42px', padding: '0 16px', borderRadius: '10px', border: '0', background: '#2a1210', color: '#ffffff' }}
                        >
                          Save and read now
                        </button>
                        {v.pr?.has ? (
                          <>
                            <button
                              type="button"
                              onClick={v.pr?.readNow}
                              className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                              style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                            >
                              Read now
                            </button>
                            <button
                              type="button"
                              onClick={v.pr?.forget}
                              className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                              style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                            >
                              Stop reading
                            </button>
                          </>
                        ) : null}
                      </div>
                    ) : null}
                    {v.pr?.status ? (
                      <p role="status" className="m-0 fs-15">
                        {v.pr?.status}
                      </p>
                    ) : null}
                    {v.pr?.lists ? (
                      <div className="min-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#ffffff' }}>
                        {v.pr?.lists}
                      </div>
                    ) : null}
                    {v.pr?.err ? (
                      <p role="alert" className="m-0 fs-15" style={{ padding: '10px 12px', borderRadius: '10px', background: '#fde8e6', color: '#7a1712' }}>
                        {v.pr?.err}
                      </p>
                    ) : null}
                    {v.pr?.certErr ? (
                      <div>
                        <button
                          type="button"
                          onClick={v.pr?.lookCerts}
                          className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                          style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                        >
                          Look at its certificates
                        </button>
                      </div>
                    ) : null}
                    {v.pr?.lines ? (
                      <ul aria-label="What changed" className="m-0 fs-15" style={{ paddingLeft: '20px' }}>
                        {v.pr?.lines?.map((l: any, i: number) => (
                          <li key={i}>{l}</li>
                        ))}
                      </ul>
                    ) : null}
                  </>
                ) : null}
                {v.pr?.has ? <div className="min-0">{v.pr?.found}</div> : null}
              </section>
            ) : null}
            <div className="min-0">{v.ndbBox}</div>
            <div className="min-0">{v.nsxBox}</div>
            <div className="min-0">{v.vcBox}</div>
            {v.pa?.on ? (
              <section aria-labelledby="pa-t" className="col gap-14 min-0">
                <h2 id="pa-t" className="m-0 w-650" style={{ fontSize: '19px' }}>
                  How to access its parts
                </h2>
                <p className="m-0 muted fs-15">{v.pa?.help}</p>
                {v.pa?.groups?.map((g, i) => (
                  <div key={i} role="group" aria-label={g?.title} className="col gap-10" style={{ padding: '14px 16px', borderRadius: '14px', background: '#f8f0ef' }}>
                    <h3 className="m-0 w-650" style={{ fontSize: '17px' }}>
                      {g?.title}
                    </h3>
                    {g?.rows?.map((r: any, i: number) => (
                      <div key={i} className="col gap-8" style={{ padding: '12px', borderRadius: '12px', background: '#ffffff' }}>
                        <div className="row wrap gap-8 bottom">
                          <label className="col gap-4 fs-14 w-500" style={{ flex: '1 1 130px' }}>
                            Type
                            <select
                              value={r?.kind}
                              onChange={r?.onKind}
                              className="border-box same-font fs-15 ink min-0"
                              style={{
                                minHeight: '42px',
                                padding: '0 10px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                                width: '100%',
                              }}
                            >
                              {v.pa?.types?.map((o, i) => (
                                <option key={i} value={o?.v}>
                                  {o?.t}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="col gap-4 fs-14 w-500" style={{ flex: '1 1 140px' }}>
                            Name
                            <input
                              type="text"
                              value={r?.label}
                              placeholder={r?.labelPh}
                              onChange={r?.onLabel}
                              className="border-box same-font fs-15 ink min-0"
                              style={{
                                minHeight: '42px',
                                padding: '0 10px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                                width: '100%',
                              }}
                            />
                          </label>
                          <label className="col gap-4 fs-14 w-500" style={{ flex: '2 1 220px' }}>
                            Address
                            <select
                              value={r?.via}
                              onChange={r?.onVia}
                              className="border-box same-font fs-15 ink min-0"
                              style={{
                                minHeight: '42px',
                                padding: '0 10px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                                width: '100%',
                              }}
                            >
                              {g?.vias?.map((o, i) => (
                                <option key={i} value={o?.v}>
                                  {o?.t}
                                </option>
                              ))}
                            </select>
                          </label>
                          <label className="col gap-4 fs-14 w-500" style={{ flex: '0 1 90px' }}>
                            Port
                            <input
                              type="text"
                              inputMode="numeric"
                              value={r?.port}
                              placeholder={r?.portPh}
                              onChange={r?.onPort}
                              className="border-box same-font fs-15 ink min-0"
                              style={{
                                minHeight: '42px',
                                padding: '0 10px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                                width: '100%',
                              }}
                            />
                          </label>
                          <label className="col gap-4 fs-14 w-500" style={{ flex: '1 1 130px' }}>
                            {r?.extraHead}
                            <input
                              type="text"
                              value={r?.extra}
                              placeholder={r?.extraPh}
                              onChange={r?.onExtra}
                              className="border-box same-font fs-15 ink min-0"
                              style={{
                                minHeight: '42px',
                                padding: '0 10px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '10px',
                                width: '100%',
                              }}
                            />
                          </label>
                          {r?.hasUser ? (
                            <label className="col gap-4 fs-14 w-500" style={{ flex: '1 1 130px' }}>
                              User
                              <input
                                type="text"
                                value={r?.user}
                                placeholder="admin"
                                onChange={r?.onUser}
                                className="border-box same-font fs-15 ink min-0"
                                style={{
                                  minHeight: '42px',
                                  padding: '0 10px',
                                  background: '#ffffff',
                                  border: '1px solid #a0827f',
                                  borderRadius: '10px',
                                  width: '100%',
                                }}
                              />
                            </label>
                          ) : null}
                          <button
                            type="button"
                            aria-label={`Remove ${r?.al ?? ''}`}
                            onClick={r?.del}
                            className="inline-row middle centered fs-15 w-600 border-box bad"
                            style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e0a19b', background: '#ffffff' }}
                          >
                            Remove
                          </button>
                        </div>
                        <span style={{ fontSize: '14px', color: r?.fg, fontFamily: "'JetBrains Mono', Consolas, monospace", overflowWrap: 'anywhere' }}>{r?.preview}</span>
                      </div>
                    ))}
                    {g?.none ? <p className="m-0 fs-15">{g?.none}</p> : null}
                    <div className="row wrap gap-8">
                      {g?.pre?.map((q: any, i: number) => (
                        <button
                          key={i}
                          type="button"
                          onClick={q?.add}
                          disabled={q?.has}
                          className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                          style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                        >
                          {q?.label}
                        </button>
                      ))}
                      <button
                        type="button"
                        onClick={g?.add}
                        className="inline-row middle centered gap-6 fs-15 w-600 border-box ink"
                        style={{ minHeight: '42px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                      >
                        Add another way
                      </button>
                    </div>
                    {g?.diff ? (
                      <p role="status" className="m-0 fs-14" style={{ color: '#4a2f00' }}>
                        {g?.diff}
                      </p>
                    ) : null}
                  </div>
                ))}
              </section>
            ) : null}
            <section className="col gap-16 min-0">
              <h2 className="h2">Who can see it</h2>
              <fieldset className="group">
                <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                  People
                </legend>
                <div className="col gap-6">
                  <label htmlFor="cw8866" className="option">
                    <input id="cw8866" type="radio" name="cw" checked={v.visAll} onChange={v.setAll} className="check" />
                    {v.visAllText}
                  </label>
                  <label htmlFor="cw7726" className="option">
                    <input id="cw7726" type="radio" name="cw" checked={v.visAdm} onChange={v.setAdm} className="check" />
                    Admins only
                  </label>
                </div>
              </fieldset>
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Part of</h2>
              <p className="m-0 muted fs-15">A node or a CVM belongs to its cluster. On the map, the parts of a cluster fold into one box.</p>
              <div className="col gap-6">
                <label htmlFor="cpart" className="w-500">
                  It is part of
                </label>
                <select id="cpart" value={v.part} onChange={v.onPart} className="field">
                  <option value="">Nothing</option>
                  {v.partOpts?.map((o, i) => (
                    <option key={i} value={o?.id}>
                      {o?.name}
                    </option>
                  ))}
                </select>
              </div>
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Redundancy</h2>
              <p className="m-0 muted fs-15">It needs some of a group, not all. For example, a cluster needs 2 of its 3 CVMs.</p>
              {v.groups?.map((g: any, i: number) => (
                <div key={i} role="group" aria-label={g?.title} className="col gap-12" style={{ padding: '16px', borderRadius: '16px', background: '#f8f0ef' }}>
                  <div className="row wrap middle" style={{ gap: '8px 12px' }}>
                    <label htmlFor={g?.hid} className="w-500">
                      It needs at least
                    </label>
                    <select
                      id={g?.hid}
                      value={g?.need}
                      onChange={g?.onNeed}
                      className="border-box same-font ink"
                      style={{ minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', width: 'auto' }}
                    >
                      {g?.needs?.map((o: any, i: number) => (
                        <option key={i} value={o}>
                          {o}
                        </option>
                      ))}
                    </select>
                    <span>{g?.size}</span>
                    <span className="grow" />
                    <button
                      type="button"
                      aria-label={g?.rl}
                      onClick={g?.remove}
                      className="inline-row middle centered w-600 bad"
                      style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', border: '1px solid #e0a19b', background: '#ffffff' }}
                    >
                      Remove
                    </button>
                  </div>
                  {g?.hasMembers ? (
                    <div className="row wrap gap-8">
                      {g?.members?.map((x: any, i: number) => (
                        <span key={i} className="inline-row middle gap-4 w-600" style={{ padding: '0 4px 0 14px', minHeight: '40px', borderRadius: '12px', background: '#ffffff' }}>
                          {x?.name}
                          <button
                            type="button"
                            aria-label={x?.label}
                            onClick={x?.remove}
                            className="bad"
                            style={{ width: '36px', height: '36px', border: '0', borderRadius: '10px', background: 'transparent', fontSize: '20px' }}
                          >
                            ×
                          </button>
                        </span>
                      ))}
                    </div>
                  ) : null}
                  <select aria-label={`Add a member to ${g?.title ?? ''}`} value="" onChange={g?.onAdd} className="field">
                    <option value="">Add a member</option>
                    {g?.adds?.map((o: any, i: number) => (
                      <option key={i} value={o?.id}>
                        {o?.name}
                      </option>
                    ))}
                  </select>
                  {g?.addNote ? (
                    <div className="row wrap middle fs-14 muted" style={{ gap: '8px 12px' }}>
                      <span style={{ flex: '1 1 320px' }}>{g?.addNote}</span>
                      {g?.canWiden ? (
                        <button
                          type="button"
                          onClick={g?.widen}
                          className="fs-14 w-600 ink"
                          style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                        >
                          {g?.widenLabel}
                        </button>
                      ) : null}
                    </div>
                  ) : null}
                  <select aria-label={`When fewer are left, for ${g?.title ?? ''}`} value={g?.k} onChange={g?.onK} className="field">
                    <option value="stop">With fewer left, it stops</option>
                    <option value="limit">With fewer left, it works with limits</option>
                  </select>
                  <p role="status" className="m-0 muted fs-15">
                    {g?.say}
                  </p>
                </div>
              ))}
              <button type="button" onClick={v.addGroup} className="btn" style={{ alignSelf: 'flex-start' }}>
                Add a group
              </button>
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Network</h2>
              {v.isCl ? (
                <div className="col gap-10">
                  <p className="m-0 fs-15 muted">
                    {'A cluster has no network card of its own: this is the network of its nodes. '}
                    {v.clNetHelp}
                  </p>
                  {v.clNone ? <p className="m-0">Its nodes have no network yet.</p> : null}
                  {v.clNet?.map((v_, i) =>
                    ((v) => (
                      <div key={i} className="col gap-4" style={{ padding: '12px 14px', borderRadius: '12px', background: '#f8f0ef' }}>
                        <span className="w-600">{v?.name}</span>
                        <span className="fs-15">{v?.how}</span>
                        {v?.nics?.map((n, i) => (
                          <span key={i} className="mono break" style={{ fontSize: '13px' }}>
                            {n}
                          </span>
                        ))}
                      </div>
                    ))({ ...v, ...v_ }),
                  )}
                  <div>
                    <a href="#ClusterNet" onClick={v.editNodesNet} className="btn">
                      Network of the nodes
                    </a>
                  </div>
                </div>
              ) : null}
              {v.notCl ? (
                <>
                  <fieldset className="group min-0 col gap-8">
                    <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                      How it is connected
                    </legend>
                    <label className="row gap-12 top" style={{ padding: '12px 14px', borderRadius: '12px', background: '#f8f0ef', cursor: 'pointer' }}>
                      <input type="radio" name="net-mode" checked={v.netCards} onChange={v.pickCards} style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2a1210' }} />
                      <span>
                        <span className="block w-600">Network cards in subnets</span>
                        <span className="block fs-15 muted">{v.cardsHelp}</span>
                      </span>
                    </label>
                    <label className="row gap-12 top" style={{ padding: '12px 14px', borderRadius: '12px', background: '#f8f0ef', cursor: 'pointer' }}>
                      <input type="radio" name="net-mode" checked={v.netPorts} onChange={v.pickPorts} style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2a1210' }} />
                      <span>
                        <span className="block w-600">NICs on switch ports</span>
                        <span className="block fs-15 muted">{v.portsHelp}</span>
                      </span>
                    </label>
                  </fieldset>
                  {v.netCards ? (
                    <div className="col gap-10">
                      {v.cnone ? <p className="m-0 muted">No network card yet.</p> : null}
                      {v.crows?.map((cr: any, i: number) => (
                        <div key={i} role="group" aria-label={cr?.nl} className="col gap-4" style={{ padding: '12px', borderRadius: '12px', background: '#f8f0ef' }}>
                          <div className="row wrap gap-8 bottom">
                            <label className="col gap-4 fs-14 w-500" style={{ flex: '0 1 110px' }}>
                              Card
                              <input type="text" value={cr?.nic} onChange={cr?.onNic} aria-label={cr?.nl} className="field" />
                            </label>
                            <label className="col gap-4 min-0 fs-14 w-500" style={{ flex: '2 1 220px' }}>
                              Subnet (Nutanix) or port group (VMware)
                              <select value={cr?.sub} onChange={cr?.onSub} aria-label={cr?.sl} className="field">
                                {v.csubs?.map((o, i) => (
                                  <option key={i} value={o?.v}>
                                    {o?.t}
                                  </option>
                                ))}
                              </select>
                            </label>
                            <label className="col gap-4 min-0 fs-14 w-500" style={{ flex: '1 1 180px' }}>
                              Its address there
                              <select value={cr?.ip} onChange={cr?.onIp} aria-label={cr?.il} className="field">
                                {cr?.ips?.map((o: any, i: number) => (
                                  <option key={i} value={o?.v}>
                                    {o?.t}
                                  </option>
                                ))}
                              </select>
                            </label>
                            <label className="col gap-4 fs-14 w-500" style={{ flex: '0 1 140px' }}>
                              VLANs
                              <select value={cr?.vmode} onChange={cr?.onVmode} className="field">
                                <option value="access">Access</option>
                                <option value="trunk">Trunk</option>
                              </select>
                            </label>
                            <button
                              type="button"
                              onClick={cr?.del}
                              aria-label={cr?.dl}
                              className="inline-row middle centered gap-8 w-600 border-box bad"
                              style={{
                                minHeight: '46px',
                                padding: '0 20px',
                                borderRadius: '12px',
                                border: '1px solid #ecd9d7',
                                background: '#ffffff',
                                borderColor: '#e0a19b',
                              }}
                            >
                              Remove
                            </button>
                          </div>
                          {cr?.trunk ? (
                            <div className="col gap-8" style={{ padding: '12px', borderRadius: '12px', background: '#ffffff', border: '1px solid #ecd9d7' }}>
                              <p className="m-0 fs-14 w-500">Other subnets it carries, tagged</p>
                              {cr?.tnone ? <p className="m-0 fs-14 muted">There is no other subnet in Network yet.</p> : null}
                              <div role="group" aria-label={`Other subnets of ${cr?.nl ?? ''}`} className="col gap-2" style={{ maxHeight: '200px', overflow: 'auto' }}>
                                {cr?.tlist?.map((t: any, i: number) => (
                                  <label key={i} className="row gap-10 middle fs-14" style={{ minHeight: '34px' }}>
                                    <input type="checkbox" checked={t?.on} onChange={t?.flip} style={{ width: '18px', height: '18px', accentColor: '#2a1210' }} />
                                    {t?.t}
                                  </label>
                                ))}
                              </div>
                              <div className="col gap-4 fs-14">
                                <span className="w-500">VLANs that are not in Network, optional: one VLAN, or one range such as 200-205, in each box</span>
                                {cr?.vtext}
                              </div>
                              <p className="m-0 fs-14 muted">
                                {'Trunk: '}
                                {cr?.native}
                                {'; '}
                                {cr?.tagText}
                                {'. Their VLANs come from Network. As with '}
                                <span className="mono">vm.nic_create … vlan_mode=kTrunked trunked_networks=…</span>.
                              </p>
                            </div>
                          ) : null}
                          {cr?.err ? (
                            <p role="alert" className="m-0 fs-14 bad">
                              {cr?.err}
                            </p>
                          ) : null}
                        </div>
                      ))}
                      <div className="row wrap gap-8">
                        <button type="button" onClick={v.addCard} className="btn">
                          Add a network card
                        </button>
                        {v.canFill ? (
                          <button type="button" onClick={v.fillCards} className="btn">
                            One card for each of its addresses
                          </button>
                        ) : null}
                      </div>
                    </div>
                  ) : null}
                  {v.netPorts ? (
                    <>
                      <p className="m-0 muted fs-15">For a node: each vswitch, its bond and where each NIC is plugged. A vswitch works while one of its NICs reaches a working switch.</p>
                      {v.noSwitch ? <p className="m-0 muted fs-15">{v.noSwitch}</p> : null}
                      {v.vs?.map((v: any, i: number) => (
                        <div key={i} role="group" aria-label={`vswitch ${v?.name ?? ''}`} className="col gap-12" style={{ padding: '16px', borderRadius: '16px', background: '#f8f0ef' }}>
                          <div className="row wrap gap-12">
                            <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                              <label htmlFor={`${v?.hid ?? ''}-n`} className="w-500">
                                vswitch
                              </label>
                              <input id={`${v?.hid ?? ''}-n`} type="text" value={v?.name} onChange={v?.onName} className="field" />
                            </div>
                            <div className="min-0 col gap-6" style={{ flex: '1 1 140px', flexBasis: '220px' }}>
                              <label htmlFor={`${v?.hid ?? ''}-u`} className="w-500">
                                Used for
                              </label>
                              <input id={`${v?.hid ?? ''}-u`} type="text" value={v?.use} onChange={v?.onUse} placeholder="Management and CVM" className="field" />
                            </div>
                          </div>
                          <div className="row wrap gap-12">
                            <div className="min-0 col gap-6" style={{ flex: '1 1 140px' }}>
                              <label htmlFor={`${v?.hid ?? ''}-b`} className="w-500">
                                Bond
                              </label>
                              <input id={`${v?.hid ?? ''}-b`} type="text" value={v?.bond} onChange={v?.onBond} placeholder="br0-up" className="field" />
                            </div>
                            <div className="min-0 col gap-6" style={{ flex: '1 1 140px', flexBasis: '220px' }}>
                              <label htmlFor={`${v?.hid ?? ''}-m`} className="w-500">
                                Bond mode
                              </label>
                              <select id={`${v?.hid ?? ''}-m`} value={v?.mode} onChange={v?.onMode} className="field">
                                {v?.modes?.map((m: any, i: number) => (
                                  <option key={i} value={m?.v}>
                                    {m?.t}
                                  </option>
                                ))}
                              </select>
                              {v?.ovs ? <span className="fs-14 muted">{v?.ovs}</span> : null}
                            </div>
                          </div>
                          <div className="col gap-8">
                            <span className="w-500">NICs</span>
                            {v?.nics?.map((n: any, i: number) => (
                              <div key={i} role="group" aria-label={n?.nl} className="row wrap middle gap-8">
                                <input
                                  aria-label={`NIC name, ${n?.nl ?? ''}`}
                                  type="text"
                                  value={n?.nic}
                                  onChange={n?.onNic}
                                  className="border-box same-font ink"
                                  style={{
                                    minHeight: '46px',
                                    padding: '0 14px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '12px',
                                    flex: '0 1 90px',
                                    width: '90px',
                                  }}
                                />
                                <span aria-hidden="true">→</span>
                                <select
                                  aria-label={`Switch, ${n?.nl ?? ''}`}
                                  value={n?.sw}
                                  onChange={n?.onSw}
                                  className="border-box same-font ink"
                                  style={{
                                    minHeight: '46px',
                                    padding: '0 14px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '12px',
                                    flex: '1 1 150px',
                                    width: 'auto',
                                  }}
                                >
                                  <option value="">Choose a switch</option>
                                  {v?.switches?.map((o: any, i: number) => (
                                    <option key={i} value={o?.id}>
                                      {o?.name}
                                    </option>
                                  ))}
                                </select>
                                <input
                                  aria-label={`Port, ${n?.nl ?? ''}`}
                                  type="text"
                                  value={n?.port}
                                  onChange={n?.onPort}
                                  placeholder="Ethernet1/1"
                                  className="border-box same-font ink"
                                  style={{
                                    minHeight: '46px',
                                    padding: '0 14px',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '12px',
                                    flex: '1 1 130px',
                                    width: 'auto',
                                  }}
                                />
                                <button
                                  type="button"
                                  aria-label={n?.rl}
                                  onClick={n?.remove}
                                  className="inline-row middle centered w-600 bad"
                                  style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', border: '1px solid #e0a19b', background: '#ffffff' }}
                                >
                                  ×
                                </button>
                                {n?.portErr ? (
                                  <span role="alert" className="bad fs-14" style={{ flex: '1 0 100%' }}>
                                    {n?.portErr}
                                  </span>
                                ) : null}
                              </div>
                            ))}
                            <button
                              type="button"
                              onClick={v?.addNic}
                              className="inline-row middle centered gap-8 w-600 border-box ink"
                              style={{
                                padding: '0 20px',
                                borderRadius: '12px',
                                border: '1px solid #ecd9d7',
                                background: '#ffffff',
                                alignSelf: 'flex-start',
                                minHeight: '44px',
                              }}
                            >
                              Add a NIC
                            </button>
                          </div>
                          <div className="row wrap middle gap-8">
                            <select
                              aria-label={`Without vswitch ${v?.name ?? ''}`}
                              value={v?.k}
                              onChange={v?.onK}
                              className="border-box same-font ink"
                              style={{
                                minHeight: '46px',
                                padding: '0 14px',
                                background: '#ffffff',
                                border: '1px solid #a0827f',
                                borderRadius: '12px',
                                flex: '1 1 240px',
                                width: 'auto',
                              }}
                            >
                              <option value="stop">Without it, the component stops</option>
                              <option value="limit">Without it, it works with limits</option>
                            </select>
                            <button
                              type="button"
                              aria-label={v?.rl}
                              onClick={v?.remove}
                              className="inline-row middle centered w-600 bad"
                              style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', border: '1px solid #e0a19b', background: '#ffffff' }}
                            >
                              Remove vswitch
                            </button>
                          </div>
                          <p role="status" style={{ margin: '0', padding: '6px 12px', borderRadius: '10px', fontSize: '15px', background: v?.bg, color: v?.fg }}>
                            {v?.risk}
                          </p>
                        </div>
                      ))}
                      <button type="button" onClick={v.addVs} className="btn" style={{ alignSelf: 'flex-start' }}>
                        Add a vswitch
                      </button>
                    </>
                  ) : null}
                </>
              ) : null}
            </section>
          </div>
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">Dependencies</h2>
              <div role="group" aria-label="Dependencies" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#f8f0ef', alignSelf: 'flex-start' }}>
                {v.tabs?.map((e, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={e?.pick}
                    aria-pressed={e?.on}
                    style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#2a1210', background: e?.bg, fontWeight: e?.fw }}
                  >
                    {e?.name}
                  </button>
                ))}
              </div>
              <p className="m-0 muted fs-15">{v.tabHelp}</p>
              {v.many ? (
                <div style={{ position: 'relative' }}>
                  <label htmlFor="lq" className="muted" style={{ position: 'absolute', left: '16px', top: '13px' }}>
                    <Icon name="search" />
                  </label>
                  <input
                    id="lq"
                    type="search"
                    aria-label="Find a component to tick"
                    value={v.lq}
                    onChange={v.onLq}
                    placeholder="Find"
                    className="border-box same-font ink"
                    style={{
                      width: '100%',
                      minHeight: '46px',
                      background: '#ffffff',
                      border: '1px solid #a0827f',
                      borderRadius: '12px',
                      padding: '0 14px 0 46px',
                    }}
                  />
                </div>
              ) : null}
              {v.hasParts ? (
                <label className="row gap-10 middle fs-15" style={{ minHeight: '36px' }}>
                  <input type="checkbox" checked={v.showParts} onChange={v.onShowParts} style={{ width: '18px', height: '18px', accentColor: '#2a1210' }} />
                  {v.partsLabel}
                </label>
              ) : null}
              {v.loop ? (
                <div className="row gap-12" style={{ padding: '14px 18px', borderRadius: '14px', background: '#ffe2a3', color: '#4a2f00' }}>
                  <Icon name="warning" />
                  <div className="min-0">{v.loop}</div>
                </div>
              ) : null}
              <div className="col gap-4">
                {v.links?.map((r, i) => (
                  <div
                    key={i}
                    style={{
                      display: 'flex',
                      flexWrap: 'wrap',
                      alignItems: 'center',
                      gap: '0 8px',
                      padding: '2px 6px 2px 0',
                      borderRadius: '12px',
                      background: r?.bg,
                    }}
                  >
                    <label htmlFor={r?.hid} className="min-0 row middle gap-12" style={{ flex: '1 1 200px', minHeight: '50px', padding: '0 14px' }}>
                      <input id={r?.hid} type="checkbox" checked={r?.on} disabled={r?.locked} onChange={r?.flip} className="check fixed-size" />
                      <span className="min-0" style={{ lineHeight: '1.3' }}>
                        <span className="block w-600 break">{r?.name}</span>
                        <span className="block fs-14 muted">{r?.sub}</span>
                      </span>
                    </label>
                    {r?.on ? (
                      <select
                        aria-label={r?.sl}
                        value={r?.k}
                        onChange={r?.onK}
                        className="border-box same-font ink"
                        style={{
                          minHeight: '46px',
                          padding: '0 14px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                          width: 'auto',
                          maxWidth: '100%',
                        }}
                      >
                        <option value="stop">Stops without it</option>
                        <option value="limit">Works with limits</option>
                      </select>
                    ) : null}
                  </div>
                ))}
              </div>
              {v.noLinks ? <p className="m-0 muted">{v.noLinks}</p> : null}
              <div className="col gap-6">
                <label htmlFor="cal" className="option">
                  <input id="cal" type="checkbox" checked={v.isAll} onChange={v.onAll} className="check" />
                  Everything depends on it
                </label>
                <span className="fs-14 muted">For DNS, Active Directory or a time server. No need to tick them one by one.</span>
              </div>
              {v.isAll ? (
                <fieldset className="group">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                    Without it, everything else
                  </legend>
                  <div className="col gap-6">
                    <label htmlFor="ce3501" className="option">
                      <input id="ce3501" type="radio" name="ce" checked={v.aStop} onChange={v.setAStop} className="check" />
                      Stops
                    </label>
                    <label htmlFor="ce102" className="option">
                      <input id="ce102" type="radio" name="ce" checked={v.aLimit} onChange={v.setALimit} className="check" />
                      Works with limits
                    </label>
                  </div>
                </fieldset>
              ) : null}
            </section>
          </div>
        </div>
        {v.delErr ? (
          <p role="alert" className="m-0 bad fs-15">
            {v.delErr}
          </p>
        ) : null}
        <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #ecd9d7', paddingTop: '24px' }}>
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
            Save component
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
    </Shell>
  );
}
