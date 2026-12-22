import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call, load } from '../core/api';
import { PLATS, defDomain, firstNet, freePort, swPair } from '../core/clusters';
import { elOf, isCvm } from '../core/comps';
import { moment_ } from '../core/dates';
import { RNAME, cidrOf, freeInfo, gib, ip2n, isFqdn, isName, isV4, n2ip, rightOn, scan, usage } from '../core/nets';
import { Base } from '../core/page';
import { AllVms } from '../allvms';
import { S, me, nOf, readOnly, roToast, set, short, toast, uniq } from '../core/state';
import { CatMenu, lowKind } from '../core/tags';
import { persons, whoText } from '../core/teams';
import { NX_KINDS } from '../core/ways';
import { Values } from '../values';
import { PortGroupsView } from '../vcenter';
import { DnsRecords, FromAd } from '../dnsrecords';
import type { Comp, StateResult, StateVlan, Subnet } from '../core/answers';
import type { ChangeEvent, MouseEvent } from 'react';

export interface VmState {
  by: string;
  q?: string;
  n?: number;
  cl?: string;
  byAll?: string; // 2.6a: the groups of All clusters
}
interface NetworkState {
  as?: null | { ip: string; f: string; noDns: boolean; env: string; cats: string[]; take: boolean; found: string };
  mk?: { plat: string; q: string; pick: Record<string, never> } | null;
  q?: string;
  view?: string;
  blk?: number;
  typed?: string;
  f?: null | { fqdn: string; host: string; fn: string; owner: string; touched: boolean; net: boolean };
  rel?: boolean;
  scPing?: boolean;
  scOff?: any;
  scPorts?: any;
  job?: any;
  pr?: any;
  fl?: any;
  vm?: VmState;
  full?: boolean; // 2.6k: a DNS change takes the whole page
}

export const rrNames = (cl: Comp) => uniq((cl.fqdns || []).concat([cl.name]).map((x) => x.toLowerCase()));

// the cluster whose FQDN is this DNS name, when the address is one of its CVMs; else null
export const rrCluster = (ip: string, name: string) => {
  const n = String(name || '')
    .toLowerCase()
    .replace(/\.$/, '');
  if (!n) return null;
  const el = S.elements.find((e) => isCvm(e) && e.part && (e.ips || []).includes(ip)),
    cl = el && elOf(el.part);
  if (!cl) return null;
  return rrNames(cl).some((f) => f === n || (!f.includes('.') && n.split('.')[0] === f)) ? cl : null;
};

// 2.1: VPC traffic in Network: for admins, and for users unless admins hide it; users see it only when there is a VPC
export const vpcFlowsShown = () => !!S.vpcFlows && (S.role === 'Admin' || S.vpcFlows.list.length > 0);

// 2.1: Network by VLAN. Each VLAN groups its subnets (one range, or several on two sites) and the VLANs Prism has without addresses
export function vlanGroups(subs: Subnet[], only: StateVlan[]) {
  const by = new Map(),
    add = (v: string, row: { sub?: Subnet; only?: StateVlan }) => (by.has(v) ? by.get(v).push(row) : by.set(v, [row]));
  subs.forEach((k) => add(k.vlan || '', { sub: k }));
  only.forEach((v) => add(v.vlan, { only: v }));
  return [...by.keys()]
    .sort((a: any, b: any) => ((a === '') as any) - ((b === '') as any) || +a - +b)
    .map((v: any) => {
      const rows = by.get(v),
        ss = rows.filter((r: any) => r.sub).map((r: any) => r.sub),
        names = uniq(rows.flatMap((r: any) => (r.sub ? [r.sub.name, ...(r.sub.aliases || []).map((a: any) => a.name)] : r.only.names.map((a: any) => a.name)))),
        cls = uniq(
          rows
            .flatMap((r: any) =>
              r.sub
                ? [
                    ...(r.sub.aliases || []).map((a: any) => a.clname),
                    ...r.sub.els
                      .map(elOf)
                      .filter(Boolean)
                      .map((e: any) => e.name),
                  ]
                : r.only.names.map((a: any) => a.clname),
            )
            .filter(Boolean),
        );
      return {
        key: 'v' + v,
        vlan: v,
        id: v === '' ? 'No VLAN' : v === '0' ? 'VLAN 0' : 'VLAN ' + v,
        names: names.join(', '),
        line: [ss.map((k: any) => k.cidr + (k.gw ? ' gw ' + k.gw : '')).join('; ') || 'No IP range yet', cls.join(', ')].filter(Boolean).join(' · '),
        warn: ss.length > 1 ? ss.length + ' ranges on this VLAN' : !ss.length ? 'No IP range yet' : '',
        rows,
      };
    });
}

export function subnetRow(k: any, open: any) {
  const admin = S.role === 'Admin',
    seen = new Set((k.aliases || []).map((a: any) => a.cl).filter(Boolean));
  const cls = (k.aliases || [])
    .map((a: any, i: number) => ({
      t: (a.clname || '') + (a.name !== k.name ? (a.clname ? ' (as ' + a.name + ')' : 'as ' + a.name) : ''),
      can: admin,
      no: !admin,
      al: 'Remove the name ' + a.name + (a.clname ? ' on ' + a.clname : ''),
      rm: () => act('DELETE', `/api/subnets/${k.id}/aliases/${i}`, undefined, 'Name ' + a.name + ' removed'),
    }))
    .concat(
      k.els
        .filter((id: string) => !seen.has(id))
        .map(elOf)
        .filter(Boolean)
        .map((e: any) => ({ t: e.name, can: false, no: true })),
    );
  return {
    can: true,
    only: false,
    name: k.name,
    cidr: k.cidr,
    gw: k.gw || '—',
    cls,
    noCl: !cls.length,
    who: whoText(k),
    ...freeInfo(k),
    bar: true,
    canForget: false,
    open: () => open(k),
  };
}

export function vlanOnlyRow(v: any) {
  const admin = S.role === 'Admin';
  return {
    can: false,
    only: true,
    name: uniq(v.names.map((a: any) => a.name)).join(', '),
    cidr: '—',
    gw: '—',
    cls: v.names.map((a: any) => ({ t: (a.clname || '?') + ' (as ' + a.name + ')', can: false, no: true })),
    noCl: !v.names.length,
    who: '—',
    free: 'No range yet',
    bar: false,
    canForget: admin,
    forget: () => act('DELETE', `/api/vlans/${v.vlan}`, undefined, 'VLAN ' + v.vlan + ' forgotten'),
  };
}

export const COL: any = {
  free: ['#ffffff', '#c3cbe0', 'Free'],
  mine: ['#2346e8', '#2346e8', 'Yours'],
  taken: ['#7d88a8', '#7d88a8', 'Taken'],
  seen: ['#ffd9b0', '#e07b00', 'In use, found by scan'],
  reserved: ['#ffc680', '#ffc680', 'Reserved'],
  dhcp: ['#8fd3b4', '#8fd3b4', 'DHCP'],
  ipam: ['#c3a6f0', '#c3a6f0', 'IPAM'],
  sys: ['#101a3a', '#101a3a', 'Not usable'],
};

export const recName = (i: any) => i.fqdn || i.host || (i.fn ? i.fn + ' (no name)' : '');

// 2.0b: addresses of the network team, which need no host name; the kind fills the Function
export const NET_KINDS = [
  'Gateway (VRRP, HSRP)',
  'Switch administration',
  'Router or firewall interface',
  'BGP peering',
  'Load balancer VIP',
  'Anycast or service address',
  'Out-of-band (console server)',
  'Other network service',
];

export const portName = (p: any) => (S.portNames[p] ? p + ' ' + S.portNames[p] : String(p));

export const foundText = (r: StateResult) => [r.ping ? 'Ping' : '', ...r.ports.map(portName)].filter(Boolean).join(', ') || 'Something';

export class Network extends Base<NetworkState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  // the form that adds an address found by a scan to Environments
  addServer(x: Subnet) {
    const a: any = this.state.as;
    if (!a) return { open: false };
    const up = (o: { busy: boolean } | { f: string } | { env: string } | { catOpen: boolean } | { take: boolean }) => this.setState({ as: { ...a, ...o } }),
      f = a.f.trim().toLowerCase(),
      dup = S.servers.find((v) => v.f === f);
    const fErr = f && !isFqdn(f) ? 'Enter the full name, such as nas01.myhomelab.local.' : dup ? f + ' is already in Environments, with ' + dup.ip + '.' : '',
      close = () => this.setState({ as: null });
    const save = async () => {
      if (readOnly()) return roToast();
      if (!f || fErr || a.busy) return;
      const cats = a.cats.length ? a.cats : ['Other'];
      up({ busy: true });
      const r = await act('POST', '/api/servers', { f, ip: a.ip, env: a.env, cats }, a.take ? '' : f + ' added to Environments');
      if (!r) return this.setState((st: any) => ({ as: st.as && { ...st.as, busy: false } }));
      if (
        a.take &&
        (await act(
          'PUT',
          `/api/subnets/${x.id}/ips`,
          { ip: a.ip, fqdn: f, host: f.split('.')[0], fn: cats.join(', '), owner: '', was: false },
          f + ' added to Environments, and ' + a.ip + ' taken',
        )) === null
      )
        toast(f + ' was added to Environments, but ' + a.ip + ' could not be taken.');
      close();
    };
    return {
      open: true,
      ip: a.ip,
      f: a.f,
      onF: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ f: e.target.value }),
      fErr,
      noDns: a.noDns,
      env: a.env,
      envs: S.envNames,
      onEnv: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ env: e.target.value }),
      found: a.found,
      cats: a.cats.map((name: string) => ({ name, label: 'Remove the category ' + name, remove: () => up({ cats: a.cats.filter((c: any) => c !== name) } as any) })),
      catOpen: !!a.catOpen,
      toggleCat: () => up({ catOpen: !a.catOpen }),
      menu: a.catOpen ? (
        <CatMenu id="as-cm" taken={a.cats} pick={(c: any) => up({ cats: uniq(a.cats.concat(c)), catOpen: false } as any)} create={() => {}} done={() => up({ catOpen: false })} />
      ) : null,
      guessed: a.cats.length ? 'Guessed from the ports that answered. Change them if needed.' : 'Nothing to guess from: choose at least one, or it is filed under Other.',
      take: a.take,
      onTake: () => up({ take: !a.take }),
      subnet: x.name,
      cant: !f || !!fErr || !!a.busy,
      save,
      cancel: close,
      outside: (e: React.MouseEvent<HTMLDivElement, MouseEvent>) => {
        if (e.target === e.currentTarget) close();
      },
      key: (e: React.KeyboardEvent<HTMLDivElement>) => {
        if (e.key === 'Escape') close();
        if (e.key === 'Enter' && (e.target as any).tagName === 'INPUT' && (e.target as any).type === 'text' && f && !fErr) save();
      },
    };
  }
  makeCluster(
    x: Subnet,
    rows: { n: number; ip: string; name: string; dnsNote: string; found: string; inSb: string; color: string; can: boolean; label: string; al: string; note: string; go: () => void }[],
  ) {
    const s = this.state,
      m: any = s.mk,
      can = S.role === 'Admin' && rows.length > 0;
    if (!m)
      return {
        can,
        on: false,
        label: 'Make a cluster from this scan',
        hint: 'Pick its virtual IP, its nodes and their CVMs among what answered.',
        toggle: () => this.setState({ mk: { plat: 'nutanix', q: '', pick: {} } }),
      };
    const MP = PLATS.find((p) => p.id === m.plat),
      K = !!MP!.k8s,
      up = (o: { plat: string; pick: Record<string, never> } | { q: string } | { showUsed: boolean } | { pick: Record<string, never> }) => this.setState({ mk: { ...m, ...o } });
    const onComp = new Map();
    S.elements.forEach((e) => e.ips.forEach((ip) => onComp.set(ip, e.name)));
    const usedRows = rows.filter((r) => onComp.has(r.ip)),
      free = rows.filter((r) => !onComp.has(r.ip));
    const oobRole = MP!.roles.find((r) => /IPMI|iDRAC|iLO|BMC/.test(r));
    const opts = [{ v: '', t: 'Not in it' }].concat(
      MP!.clRoles.concat(MP!.extra).map((r) => ({ v: 'cl:' + r, t: r })),
      K
        ? [
            { v: 'n:cp', t: 'Control-plane node' },
            { v: 'n:w', t: 'Worker' },
          ]
        : [{ v: 'n', t: MP!.node }],
      oobRole ? [{ v: 'o', t: oobRole + ' of a ' + lowKind(MP!.word) }] : [],
      MP!.ctl ? [{ v: 'c', t: MP!.ctl.word }] : [],
    );
    // the filter: a name, or addresses written 192.168.1.110-130 or 192.168.1.110-192.168.1.130
    const q = m.q.trim().toLowerCase(),
      rg = /^(\d+\.\d+\.\d+)\.(\d+)\s*-\s*((?:\d+\.\d+\.\d+\.)?)(\d+)$/.exec(q);
    const span = rg ? [ip2n(rg[1] + '.' + rg[2]), ip2n((rg[3] || rg[1] + '.') + rg[4])] : null;
    const R = !!m.replace,
      inQ = (r: any) => (m.showUsed || R || !onComp.has(r.ip)) && (!q ? true : span ? r.n >= span[0] && r.n <= span[1] : (r.ip + ' ' + r.name).toLowerCase().includes(q));
    const nameOf = new Map(rows.map((r) => [r.ip, r.name === 'No DNS name' ? '' : r.name])),
      short = (ip: string) => (nameOf.get(ip) || '').split('.')[0].toLowerCase();
    const picked = Object.entries(m.pick)
      .filter(([ip, v]) => v && (R || !onComp.has(ip)))
      .sort((a, b) => ip2n(a[0]) - ip2n(b[0]));
    const cl = picked.filter(([, v]) => (v as any).startsWith('cl:')),
      cps = picked.filter(([, v]) => v === 'n:cp'),
      ws = picked.filter(([, v]) => v === 'n:w' || (!K && v === 'n')),
      cvms = picked.filter(([, v]) => v === 'c'),
      oobs = picked.filter(([, v]) => v === 'o');
    const nodes = K ? cps.concat(ws) : ws,
      prefix = (names: string[]) => {
        if (!names.length) return '';
        let p = names[0];
        names.forEach((n) => {
          while (p && !n.startsWith(p)) p = p.slice(0, -1);
        });
        return p.replace(/[-.]+[a-z]*$/, '').replace(/-+$/, '');
      };
    // the cluster is named after its own name in the DNS (a virtual IP, a cluster name), else after what its nodes share; a vCenter or a SCAN is not the cluster
    const own = !['vmware', 'oracle'].includes(MP!.id) && cl.find(([, v]) => v === 'cl:' + MP!.clRoles[0]),
      base = (own && short(own[0])) || prefix(nodes.map(([ip]) => short(ip)).filter(Boolean)) || '';
    const say = [
      cl.map(([ip, v]) => (v as any).slice(3) + ' ' + ip).join(', '),
      K ? (cps.length ? nOf(cps.length, 'control-plane node', 'control-plane nodes') : '') : '',
      nodes.length && !K ? nOf(nodes.length, lowKind(MP!.node), lowKind(MP!.node) + 's') : '',
      K && ws.length ? nOf(ws.length, 'worker', 'workers') : '',
      MP!.ctl && cvms.length ? nOf(cvms.length, MP!.ctl.word, MP!.ctl.word + 's') : '',
      oobs.length ? nOf(oobs.length, oobRole + ' address', oobRole + ' addresses') : '',
    ].filter(Boolean);
    const problem =
      MP!.ctl && cvms.length && cvms.length !== nodes.length
        ? nOf(nodes.length, 'node', 'nodes') + ' and ' + nOf(cvms.length, MP!.ctl.word, MP!.ctl.word + 's') + ': each node has one ' + MP!.ctl.word + '. New cluster keeps one per node.'
        : K && cps.length && ![1, 3, 5].includes(cps.length)
          ? 'Kubernetes needs 1, 3 or 5 control-plane nodes: you picked ' + cps.length + '.'
          : '';
    const repl = R ? S.elements.filter((e) => picked.some(([ip]) => e.ips.includes(ip))) : [];
    const guess = () => {
      // the cluster's own name is the shortest one the others start with, such as ahv-dr for ahv-dr-n1 and ahv-dr-cvm1; out-of-band cards (IPMI, iLO) are left out
      const oob = /(^|-)(ipmi|ilo|idrac|bmc|oob)\d*($|-)/,
        shown = rows.filter(inQ).filter((r) => nameOf.get(r.ip) && (R || !onComp.has(r.ip))),
        names = shown.map((r) => short(r.ip)).filter((x) => !oob.test(x)),
        pick: any = { ...m.pick };
      let n = 0;
      const own = names.filter((x) => names.some((o) => o !== x && o.startsWith(x + '-'))).sort((a, b) => a.length - b.length)[0];
      // 2.0b: on Nutanix the cluster FQDN is often a DNS round-robin on the CVMs: several addresses carry the cluster's name
      const rr = !!MP!.ctl && !!own && shown.filter((r) => short(r.ip) === own).length > 1;
      shown.forEach((r) => {
        const sh = short(r.ip);
        const v = oob.test(sh)
          ? oobRole
            ? 'o'
            : ''
          : MP!.ctl && /cvm/.test(sh)
            ? 'c'
            : sh === own
              ? rr
                ? 'c'
                : 'cl:' + MP!.clRoles[0]
              : m.plat === 'vmware' && /vcenter|vcsa/.test(sh)
                ? 'cl:vCenter'
                : K
                  ? /(^|-)(cp|master|control|m)\d*$/.test(sh)
                    ? 'n:cp'
                    : 'n:w'
                  : 'n';
        if (pick[r.ip] !== v) n++;
        pick[r.ip] = v;
      });
      up({ pick });
      toast(
        (n ? nOf(shown.length, 'address', 'addresses') + ' sorted from their names. Check each one.' : 'Nothing to change.') +
          (rr ? ' Several addresses carry the name ' + own + ' (DNS round-robin): sorted as ' + MP!.ctl.word + 's; pick the virtual IP among them if it is one.' : ''),
      );
    };
    const open = () => {
      const MPn = MP!.roles[0],
        left = oobs.map(([ip]) => ip),
        mine = (ip: string) => {
          const sh = short(ip),
            k = sh ? left.findIndex((o) => short(o).startsWith(sh + '-')) : -1;
          return k >= 0 ? left.splice(k, 1)[0] : '';
        };
      const named = nodes.map(([ip]) => mine(ip)),
        oobOf = named.map((o) => o || left.shift() || '');
      const node = (list: any[]) =>
        Object.fromEntries(list.map(([ip]: any, i: number) => [i, { ...(short(ip) ? { name: short(ip) } : {}), ips: { [MPn]: ip, ...(oobRole && oobOf[i] ? { [oobRole]: oobOf[i] } : {}) } }]));
      const roles = cl.map(([ip, v]) => ({ role: (v as any).slice(3), v: ip })),
        clRows = MP!.clRoles.map((role) => roles.find((r) => r.role === role) || { role, v: '' }).concat(roles.filter((r) => !MP!.clRoles.includes(r.role)));
      const dom = [...cl, ...nodes, ...cvms].map(([ip]) => (nameOf.get(ip) || '').split('.').slice(1).join('.')).find(Boolean) || defDomain();
      S.clusterDraft = {
        replace: repl.map((e) => e.id),
        rpTyped: '',
        plat: MP!.id,
        name: base,
        dom,
        env: (x.envs || []).find((e) => S.envNames.includes(e)) || S.envNames[0],
        nodes: node(nodes),
        ctls: MP!.ctl ? Object.fromEntries(cvms.slice(0, nodes.length).map(([ip], i) => [i, { ...(short(ip) ? { name: short(ip) } : {}), ips: { [MP!.ctl.roles[0]]: ip } }])) : {},
        ...(K ? { cp: String(cps.length), w: String(ws.length) } : { n: String(nodes.length) }),
        cl: clRows,
        need: null,
        wNeed: null,
        vss: firstNet(MP!.id, freePort(swPair().filter(Boolean), nodes.length, new Set())),
        step: 2,
        imp: {
          text: 'Filled from the scan of ' + x.name + ': ' + say.join(', ') + '. Complete the other addresses and the network of each node, then create.',
          ignored: [],
          notes: problem ? [problem] : [],
        },
      };
      location.hash = 'ClusterNew';
    };
    return {
      can,
      on: true,
      label: 'Stop making a cluster',
      hint: '',
      toggle: () => this.setState({ mk: null }),
      cancel: () => this.setState({ mk: null }),
      plat: m.plat,
      plats: PLATS.map((p) => ({ v: p.id, t: p.label })),
      onPlat: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ plat: e.target.value, pick: {} }),
      q: m.q,
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ q: e.target.value }),
      inQ,
      opts,
      shown: (() => {
        const n = rows.filter(inQ).length,
          base_ = m.showUsed ? rows.length : free.length;
        return (
          (q ? n + ' of ' + base_ + ' addresses shown. ' : 'Clusters often share a subnet: type a name or a range to see only one. ') +
          (usedRows.length && !m.showUsed ? nOf(usedRows.length, 'address', 'addresses') + ' already on a component ' + (usedRows.length === 1 ? 'is' : 'are') + ' not shown.' : '')
        );
      })(),
      hasUsed: usedRows.length > 0,
      showUsed: !!m.showUsed,
      onShowUsed: () => up({ showUsed: !m.showUsed }),
      usedLabel: 'Show the ' + nOf(usedRows.length, 'address', 'addresses') + ' already on a component',
      help:
        'For each address, choose what it is in the cluster: one of its own addresses (' +
        MP!.clRoles.join(', ') +
        '), ' +
        (K ? 'a control-plane node or a worker' : (/^[aeiou]/i.test(MP!.node) ? 'an ' : 'a ') + lowKind(MP!.node)) +
        (MP!.ctl ? ', or a ' + MP!.ctl.word : '') +
        '.',
      guess,
      clear: () => up({ pick: {} }),
      none: !picked.length,
      summary: picked.length ? (base ? base + ': ' : '') + say.join(', ') : 'Nothing picked yet.',
      problem,
      cant: !nodes.length,
      open,
      replace: R,
      replaceLabel: 'Replace the components already on these addresses',
      onReplace: () => up({ replace: !R, pick: R ? Object.fromEntries(Object.entries(m.pick).filter(([ip]) => !onComp.has(ip))) : m.pick } as any),
      replaceNote: !R
        ? ''
        : repl.length
          ? 'Replaces ' +
            nOf(repl.length, 'component', 'components') +
            ': ' +
            repl.map((e) => e.name).join(', ') +
            '. They are deleted when you create the cluster: their addresses stay taken and go to the new ones, their links on the map move to the new ones. New cluster asks you to type a name first.'
          : 'Now you can also pick addresses that are already on a component: that component will be replaced by the new one.',
      row: (r: { n: number; ip: string; name: string; dnsNote: string; found: string; inSb: string; color: string; can: boolean; label: string; al: string; note: string; go: () => void }) =>
        onComp.has(r.ip) && !R
          ? {
              mk: '',
              mkOff: true,
              onMk: () => {},
              mkAl: r.ip + ' is already on ' + onComp.get(r.ip),
              mkBg: '#eef1f8',
              inSb: 'On ' + onComp.get(r.ip),
              color: '#55607f',
              can: false,
              note: '',
            }
          : {
              mk: (m.pick as any)[r.ip] || '',
              mkOff: false,
              onMk: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ pick: { ...m.pick, [r.ip]: e.target.value } }),
              mkAl: 'What ' + r.ip + ' is in the cluster',
              mkBg: (m.pick as any)[r.ip] ? (onComp.has(r.ip) ? '#fde8e6' : '#e3e9ff') : '#ffffff',
              ...(onComp.has(r.ip)
                ? {
                    inSb: (m.pick as any)[r.ip] ? 'Replaces ' + onComp.get(r.ip) : 'On ' + onComp.get(r.ip) + ', replaced if picked',
                    color: (m.pick as any)[r.ip] ? '#9b1219' : '#55607f',
                  }
                : {}),
            },
    };
  }
  constructor(p: any) {
    super(p);
    this.state = { q: '', view: 'used', blk: 0, typed: '', f: null, rel: false, scPing: true, scOff: {}, scPorts: {}, job: null };
    const x = this.sub();
    if (x && S.netIp) Object.assign(this.state, this.load(x, S.netIp));
    else if (!x) S.netIp = '';
  }
  sub() {
    const x = S.subnets.find((k) => k.id === S.netOpen);
    return x && rightOn(x) ? x : null;
  }
  componentDidMount() {
    const x = this.sub();
    if (x) this.watchScan(x.id, true);
  }
  componentWillUnmount() {
    clearInterval((this as any).pollT);
  }
  async watchScan(id: string, quiet: boolean) {
    clearInterval((this as any).pollT);
    let first = true;
    const tick = async () => {
      let j;
      try {
        j = await call('GET', `/api/subnets/${id}/scan`);
      } catch (e) {
        clearInterval((this as any).pollT);
        return;
      }
      if (j.running) {
        this.setState({ job: j });
      } else {
        clearInterval((this as any).pollT);
        if (!(quiet && first) || this.state.job) {
          await load();
          toast('Scan finished: ' + j.found + ' answered');
        } else if (quiet && first) await load();
        this.setState({ job: null });
      }
      first = false;
      return j.running;
    };
    if (await tick()) (this as any).pollT = setInterval(tick, 1000);
  }
  load(x: Subnet, ip: string) {
    const i = x.ips.find((k: any) => k.ip === ip),
      c = cidrOf(x.cidr);
    return {
      typed: ip,
      rel: false,
      blk: Math.floor((ip2n(ip) - c!.lo) / 256),
      f: { fqdn: i ? i.fqdn : '', host: i ? i.host : '', fn: i ? i.fn : '', owner: i ? i.owner : me(), touched: !!i, net: !!i && !i.fqdn && !i.host },
    };
  }
  open(x: Subnet, ip?: string) {
    S.netOpen = x.id;
    S.netIp = ip || '';
    this.watchScan(x.id, true);
    this.setState({ q: '', view: 'used', blk: 0, typed: '', f: null, rel: false, ...(ip ? this.load(x, ip) : {}) });
    window.scrollTo(0, 0);
  }
  pick(x: Subnet, ip: string) {
    S.netIp = ip;
    this.setState(this.load(x, ip));
  }
  // 2.1: the subnets the Prism Centrals have, compared with Network; nothing changes until an admin ticks and adds
  async prismLoad() {
    this.setState((st: any) => ({ pr: { ...(st.pr || {}), open: true, busy: true } }));
    try {
      const d = await call('GET', '/api/prism-subnets');
      this.setState((st: any) => ({ pr: { ...st.pr, rows: d.rows, busy: false, off: {} } }));
    } catch (e) {
      toast(errorText(e));
      this.setState((st: any) => ({ pr: { ...st.pr, busy: false } }));
    }
  }
  full = (on: boolean) => {
    if (!!this.state.full !== on) this.setState({ full: on });
  };
  fromPrism() {
    const p = this.state.pr || {},
      can = S.role === 'Admin' && S.elements.some((e) => e.kind === 'Prism Central');
    if (!can) return { can: false };
    const rows = p.rows || [],
      shown = rows.filter((r: any) => r.state !== 'same'),
      todo = shown.filter((r: any) => r.state !== 'clash'),
      ticked = todo.filter((r: any) => !p.off?.[r.key]),
      same = rows.length - shown.length;
    const TAG = {
      new: ['New', '#dff3e6', '#1f5a33'],
      alias: ['Adds a name', '#e3e9ff', '#1730b0'],
      vlan: ['VLAN only', '#fff1cc', '#5a3d00'],
      clash: ['Check first', '#ffe0de', '#8a1c14'],
    };
    const at = rows
      .map((r: any) => r.at)
      .sort()
      .pop();
    const add = async () => {
      if (!ticked.length || p.busy) return;
      this.setState({ pr: { ...p, busy: true } });
      const r = await act('POST', '/api/prism-subnets/add', { keys: ticked.map((x: any) => x.key) });
      if (r) toast(nOf(r.added, 'change', 'changes') + ' made in Network');
      await this.prismLoad();
    };
    return {
      can,
      open: !!p.open,
      btn: p.open ? 'Close' : p.rows ? 'Open' : 'Compare with Prism',
      toggle: () => (p.open ? this.setState({ pr: { ...p, open: false } }) : p.rows ? this.setState({ pr: { ...p, open: true } }) : this.prismLoad()),
      title: !p.rows ? 'From Prism Central' : todo.length ? 'From Prism: ' + nOf(todo.length, 'subnet', 'subnets') + ' to add' : 'From Prism: nothing to add',
      note: p.busy
        ? 'Comparing…'
        : !p.rows
          ? 'The VLAN subnets your Prism Centrals have, compared with Network. They are read with each Prism Central, with its read-only account.'
          : (at ? 'Read ' + moment_(at) + '. ' : '') + (same ? nOf(same, 'subnet is', 'subnets are') + ' already in Network. ' : '') + 'Nothing changes until you tick and add.',
      rows: shown.map((r: any, i: number) => {
        const tg = (TAG as any)[r.state],
          off = r.state === 'clash';
        return {
          id: 'pr' + i,
          name: r.name,
          where: (r.vlan && r.vlan !== '0' ? 'VLAN ' + r.vlan : 'no VLAN') + ' · on ' + (r.clname || 'a cluster not in Components') + ' · ' + r.pc,
          net: r.cidr ? r.cidr + (r.gw ? ' · gw ' + r.gw : '') + (r.pool.length ? ' · IPAM pool ' + r.pool.map((x: any) => x[0] + '–' + x[1]).join(', ') : '') : 'No IP range in Prism',
          tag: tg[0],
          tagBg: tg[1],
          tagFg: tg[2],
          said: r.said,
          on: !off && !p.off?.[r.key],
          off,
          tick: () => this.setState({ pr: { ...p, off: { ...(p.off || {}), [r.key]: !p.off?.[r.key] } } }),
        };
      }),
      empty: p.rows && !shown.length ? 'Every VLAN subnet of your Prism Centrals is in Network.' : '',
      add,
      cant: !ticked.length || !!p.busy,
      addLabel: ticked.length ? 'Add ' + nOf(ticked.length, 'line', 'lines') : 'Add',
      reload: () => this.prismLoad(),
      hint: 'A new subnet keeps its VLAN, gateway and IPAM pool. A network already in Network only gets the name it has on that cluster.',
    };
  }
  // 2.1: how traffic goes through one VPC, north-south and east-west, drawn from what Administration, VPCs and overlay holds
  flowView() {
    const F = S.vpcFlows,
      list = F!.list,
      admin = S.role === 'Admin',
      st = this.state.fl || { flow: 'out' },
      up = (o: any) => this.setState({ fl: { ...st, ...o } });
    const base = {
      admin,
      users: !!F!.users,
      onUsers: () => act('PUT', '/api/vpc-flows', { users: !F!.users }, F!.users ? 'Users no longer see VPC traffic' : 'Users now see VPC traffic in Network'),
    };
    if (!list.length)
      return {
        ...base,
        has: false,
        none: 'No VPC is described yet.' + (admin ? ' Describe them in Administration, VPCs and overlay: their subnets, their external network, NAT or BGP.' : ''),
      };
    const v = list.find((x) => x.name === st.vpc) || list[0],
      flow = st.flow || 'out',
      nat = v.mode === 'nat',
      nsx = v.plat === 'nsx',
      router = nsx ? 'Tier-1 gateway' : 'VPC router';
    const at = (cidr: string, k: number, dflt: string) => {
      if (!cidr) return dflt;
      const c = cidrOf(cidr);
      return c!.hi - c!.lo > k + 1 ? n2ip(c!.lo + k) : n2ip(c!.lo + 1);
    };
    const sub = v.subnets[0] || { name: '', cidr: '', gw: '' },
      fipA = v.fips.find((f) => cidrOf(sub.cidr || '0.0.0.0/32')!.lo <= ip2n(f.int) && ip2n(f.int) <= cidrOf(sub.cidr || '0.0.0.0/32')!.hi) || v.fips[0];
    const a = fipA ? fipA.int : at(sub.cidr, 21, 'VM A'),
      b = at(sub.cidr, 22, 'VM B'),
      fip = fipA ? fipA.ext : '',
      ext = v.ext,
      extName = ext ? ext.name : 'the external network',
      extLine = ext ? [ext.vlan ? 'VLAN ' + ext.vlan : '', ext.cidr].filter(Boolean).join(' · ') : 'not chosen yet';
    const other = list.find((o) => o !== v && o.ext && ext && o.ext.name === ext.name) || list.find((o) => o !== v),
      oSub = other && other.subnets[0],
      oFip = other && other.fips[0] ? other.fips[0] : null,
      c = oFip ? oFip.int : oSub ? at(oSub.cidr, 31, 'VM C') : 'VM C',
      cFip = oFip ? oFip.ext : '',
      otherName = other ? other.name : 'another VPC';
    const gws = v.bgp.gws!.map((g) => g.ip).filter(Boolean),
      peers = v.bgp.peers!.map((g) => g.name || g.ip).filter(Boolean),
      ranges = v.subnets.map((x) => x.cidr).filter(Boolean),
      vt = F!.tep ? [at(F!.tep, 11, ''), at(F!.tep, 12, '')] : ['', ''];
    const fipW = fip || 'its floating IP',
      snat = 'the SNAT address of ' + v.name;
    const D = {
      out: {
        lead: 'North-south, out: VM A opens a connection to a server on the Internet, 1.1.1.1.',
        order: ['hostA', 'router', 'mid', 'ext', 'up'],
        lines: ['l1', 'l2', 'l3', 'l4'],
        N: {
          note: 'Outside, nobody sees ' + a + '. Two NAT VPCs may use the same range.',
          steps: [
            ['VM A sends to its gateway: the ' + router + ', which runs on its own host.', a + ' → 1.1.1.1'],
            ['The ' + router + ' sends it toward ' + extName + '.'],
            ['Source NAT: the source becomes ' + snat + '.', 'SNAT → 1.1.1.1'],
            ['It leaves on ' + extName + (ext && ext.vlan ? ', VLAN ' + ext.vlan : '') + (nsx ? ', from the NSX Edge.' : ', from the host that holds the SNAT address.')],
            ['The upstream router takes it out. The answer comes back to the SNAT address and is changed back for VM A.', '1.1.1.1 → SNAT → ' + a],
          ],
        },
        R: {
          note: 'The VM is known by its own address everywhere: its range must be unique, and IT Factory refuses an overlap.',
          steps: [
            ['VM A sends to its gateway: the ' + router + ', which runs on its own host.', a + ' → 1.1.1.1'],
            ['The ' + router + ' sends it toward ' + extName + '.'],
            [
              'No NAT: the source stays the VM’s own address. ' + (gws.length ? 'The BGP gateways ' + gws.join(' and ') : 'BGP') + ' announce ' + (ranges.join(', ') || 'its range') + '.',
              a + ' → 1.1.1.1',
            ],
            ['It leaves on ' + extName + (ext && ext.vlan ? ', VLAN ' + ext.vlan : '') + '.'],
            ['The upstream router learned the range by BGP, so the answer finds its way back. The firewall makes the NAT for the Internet.', '1.1.1.1 → ' + a],
          ],
        },
      },
      in: {
        lead: 'North-south, in: a client of the company network opens a connection to VM A.',
        order: ['up', 'ext', 'mid', 'router', 'hostA'],
        lines: ['l1', 'l2', 'l3', 'l4'],
        N: {
          note: 'Without a floating IP, nobody outside can open a connection to a VM of a NAT VPC.',
          steps: [
            ['The client sends to ' + (fip ? 'the floating IP of VM A.' : 'a floating IP of VM A (none is recorded yet).'), 'client → ' + fipW],
            ['The upstream router sends it on ' + extName + '. The host that answers ARP for the floating IP takes it.'],
            ['Destination NAT: the floating IP becomes VM A’s address.', 'client → ' + a],
            ['The ' + router + ' sends it to VM A’s host, in Geneve when it is another host.'],
            ['VM A answers; on the way out its address becomes the floating IP again.', fipW + ' → client'],
          ],
        },
        R: {
          note: 'No floating IP needed: protect the VMs with security policies instead.',
          steps: [
            ['The client sends to VM A’s own address.', 'client → ' + a],
            ['The upstream router has the route from BGP and sends it on ' + extName + '.'],
            ['No NAT: nothing changes. Security policies decide what may pass.'],
            ['The ' + router + ' sends it to VM A’s host, in Geneve when it is another host.'],
            ['VM A answers with its own address.', a + ' → client'],
          ],
        },
      },
      vm: {
        lead: 'East-west, same VPC: VM A on host 1 talks to VM B on host 2.',
        order: ['hostA', 'router', 'hostB'],
        lines: ['l1', 'lg'],
        X: {
          note: 'Inside one VPC, NAT or not, the traffic never leaves the overlay: no NAT, no external network.',
          steps: [
            ['VM A sends to VM B.', a + ' → ' + b],
            ['The ' + router + ' on host 1 finds VM B on host 2 and wraps the packet in Geneve.', (vt[0] ? 'VTEP ' + vt[0] + ' → ' + vt[1] : 'VTEP → VTEP') + ', UDP 6081'],
            ['Host 2 unwraps it and hands it to VM B. On the same host, it does not even leave the host.'],
          ],
        },
      },
      vpc: {
        lead: 'East-west, between VPCs: VM A talks to VM C, in ' + otherName + '.',
        order: ['hostA', 'router', 'mid', 'ext', 'other'],
        lines: ['l1', 'l2', 'l3', 'lx'],
        N: {
          note: 'Each VPC only sees the other’s NAT addresses, so both may use the same range. Without a floating IP, VM C cannot be reached.',
          steps: [
            ['VM A sends to ' + (cFip ? 'the floating IP of VM C' : 'a floating IP of VM C') + ': its own address means nothing outside ' + otherName + '.', a + ' → ' + (cFip || 'floating IP')],
            ['The ' + router + ' sends it toward ' + extName + '.'],
            ['Source NAT: the source becomes ' + snat + '.', 'SNAT → ' + (cFip || 'floating IP')],
            ['On ' + extName + ', the host that holds the floating IP takes it. With another external network, the upstream router routes it there.'],
            [otherName + ' changes its floating IP into VM C’s address and hands it over.', 'SNAT → ' + c],
          ],
        },
        R: {
          note: 'The addresses are kept from end to end: both ranges must be unique, and security policies on both sides decide what passes.',
          steps: [
            ['VM A sends to VM C’s own address.', a + ' → ' + c],
            ['The ' + router + ' sends it toward ' + extName + '.'],
            ['No NAT: nothing changes.'],
            ['On ' + extName + ', it goes to ' + otherName + (oSub ? ', whose range ' + oSub.cidr + ' is announced' : '') + '. With another external network, the upstream router routes it there.'],
            [otherName + ' hands it to VM C.', a + ' → ' + c],
          ],
        },
      },
    };
    const d = (D as any)[flow],
      txt = d.X || (nat ? d.N : d.R),
      NUM = ['① ', '② ', '③ ', '④ ', '⑤ ', '⑥ '];
    const cardText = {
      up: [
        peers.length && !nat ? peers.join(', ') : 'Upstream router and firewall',
        (nat ? '' : 'BGP' + (v.bgp.peers![0] && v.bgp.peers![0].asn ? ' AS ' + v.bgp.peers![0].asn : '') + ' · ') + 'Internet 1.1.1.1 · clients of the company network',
      ],
      ext: [extName, extLine],
      mid: nat
        ? ['NAT', 'SNAT address on ' + extName + (fip ? ' · floating IP ' + fip + ' → VM A' : ' · ' + nOf(v.fips.length, 'floating IP', 'floating IPs'))]
        : ['No NAT · BGP', (gws.length ? 'gateways ' + gws.join(', ') + ' announce ' : 'announces ') + (ranges.slice(0, 2).join(', ') || 'its ranges')],
      router: [router + ', on every host', sub.gw ? 'gateway ' + sub.gw : sub.cidr],
      hostA: ['Host 1', 'VM A ' + a + (vt[0] ? ' · VTEP ' + vt[0] : '')],
      hostB: ['Host 2', 'VM B ' + b + (vt[1] ? ' · VTEP ' + vt[1] : '')],
      other: [otherName + (other ? (other.mode === 'nat' ? ', NAT' : ', No NAT') : ''), 'VM C ' + c + (cFip ? ' · floating IP ' + cFip : '')],
    };
    const cc: Record<string, { k: string; f: string; n: string; t: string; s: string }> = {},
      ll: Record<string, { k: string; w: number }> = {};
    Object.entries(cardText).forEach(([k, [title, s]]) => {
      const i = d.order.indexOf(k);
      cc[k] = { k: i >= 0 ? '#2346e8' : '#dce1ee', f: i >= 0 ? '#e3e9ff' : '#ffffff', n: i >= 0 ? NUM[i] : '', t: title, s };
    });
    ['l1', 'l2', 'l3', 'l4', 'lg', 'lx'].forEach((l) => {
      const on = d.lines.includes(l);
      ll[l] = { k: on ? '#2346e8' : '#c9d1ea', w: on ? 3 : 2 };
    });
    const btn = ([id, name]: any) => ({
      name,
      on: flow === id,
      fw: flow === id ? 650 : 500,
      bg: flow === id ? '#ffffff' : 'transparent',
      pick: () => up({ flow: id }),
    });
    return {
      ...base,
      has: true,
      none: '',
      many: list.length > 1,
      vpc: v.name,
      vpcs: list.map((x) => ({ v: x.name, t: x.name + ' · ' + (x.mode === 'nat' ? 'NAT' : 'No NAT') })),
      onVpc: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ vpc: e.target.value }),
      ns: [
        ['out', 'VM to outside'],
        ['in', 'Outside to a VM'],
      ].map(btn),
      ew: [
        ['vm', 'VM to VM, same VPC'],
        ['vpc', 'VPC to VPC'],
      ].map(btn),
      lead: d.lead,
      name: v.name,
      tag: nat ? 'NAT' : 'No NAT, BGP',
      tagBg: nat ? '#fff1cc' : '#dff3e6',
      tagFg: nat ? '#4a2f00' : '#1f5a33',
      sub: [
        (nsx ? 'NSX Tier-1 gateway' : 'Nutanix VPC') + ' · overlay ' + (ranges.join(', ') || 'no subnet yet'),
        'external ' + extName + (ext && ext.vlan ? ', VLAN ' + ext.vlan : ''),
        nat ? nOf(v.fips.length, 'floating IP', 'floating IPs') : gws.length ? 'BGP gateways ' + gws.join(', ') + (v.bgp.asn ? ', AS ' + v.bgp.asn : '') : 'no BGP gateway recorded',
      ].join(' · '),
      c: cc,
      l: ll,
      side:
        'All in software. The ' +
        router +
        (nsx ? '’s distributed part runs on every ESXi host; NAT and the uplink run on the NSX Edge.' : ' runs in the virtual switch of every AHV host, next to its VMs.') +
        (nat ? '' : ' Nothing is translated.'),
      steps: txt.steps.map((x: any, i: number) => ({ n: i + 1, t: x[0], p: x[1] || '' })),
      note: txt.note,
      diff: [
        ['What outside sees', 'The SNAT address of the VPC, never the VM', 'The VM’s own address'],
        ['Reaching a VM from outside', 'Only through a floating IP', 'Directly, as the security policies allow'],
        ['Between two VPCs', 'Through the external network, SNAT to a floating IP; both may use the same range', 'Through the external network, addresses kept; every range must be unique'],
        ['Inside one VPC', 'The overlay, between the hosts', 'The overlay, between the hosts'],
        ['What the upstream router needs', 'A route to the external network', 'BGP sessions with the gateways, which announce each range'],
      ].map(([x, y, z]) => ({ a: x, b: y, c: z })),
    };
  }
  async vmLoad(id: string) {
    try {
      const d = await call('GET', `/api/clusters/${id}/vms`);
      S.vmCache = { ...(S.vmCache || {}), [id]: d };
    } catch (e) {
      S.vmCache = { ...(S.vmCache || {}), [id]: { vms: [], err: errorText(e) } };
    }
    (this as any).vmBusy = '';
    this.setState({});
  }
  vmView() {
    const st: VmState = this.state.vm || { by: 'subnet', q: '', n: 200 },
      up = (o: Partial<VmState>) => this.setState({ vm: { ...st, ...o } });
    const cls = S.elements
      .filter((e) => NX_KINDS.includes(e.kind) || (e.kind === 'VMware cluster' && (e.meta as any).cap?.vms != null)) // 2.5d: those of a vCenter too
      .sort((a, b) => (((b.meta as any).cap?.vms != null) as any) - (((a.meta as any).cap?.vms != null) as any) || a.name.localeCompare(b.name));
    if (!cls.length) return { cls: [], none: 'No Nutanix cluster in Components yet.', sections: [], status: '' };
    const read = cls.filter((e) => (e.meta as any).cap?.vms != null),
      every = read.length > 1 ? read.reduce((n, e) => n + (e.meta as any).cap.vms, 0) : 0,
      chosen = st.cl || S.vmCl || (every ? '*' : ''); // 2.6a: every cluster at first, when there are several
    const onCl = (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
        S.vmCl = e.target.value;
        up({ cl: e.target.value, n: 200 });
      },
      options = (every ? [{ v: '*', t: 'All clusters · ' + every.toLocaleString('en') + ' VMs' }] : []).concat(
        cls.map((e) => ({ v: e.id, t: e.name + ((e.meta as any).cap?.vms != null ? ' · ' + nOf((e.meta as any).cap.vms, 'VM', 'VMs') : ' · not read yet') })),
      ),
      find = { q: st.q || '', onQ: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ q: e.target.value, n: 200 }) },
      ways = (now: string, set_: (id: string) => void, none: boolean) =>
        [...(none ? [['', 'None']] : []), ['subnet', 'Subnet'], ['system', 'System'], ['project', 'Project'], ['owner', 'Owner']].map(([id, name]) => ({
          name,
          on: now === id,
          bg: now === id ? '#ffffff' : 'transparent',
          fw: now === id ? 650 : 500,
          pick: () => set_(id),
        }));
    if (every && chosen === '*') {
      const by = st.byAll || '';
      return {
        cl: '*',
        cls: options,
        onCl,
        groups: ways(by, (id) => up({ byAll: id }), true),
        ...find,
        status: '',
        sections: [],
        all: <AllVms q={st.q || ''} by={by} size={gib} moment={moment_} open={(cl, id) => set({ over: { k: 'vm', cl, id } })} />,
      };
    }
    const cl = cls.find((e) => e.id === chosen) || cls[0],
      cache = S.vmCache?.[cl.id];
    if (!cache && (this as any).vmBusy !== cl.id) {
      (this as any).vmBusy = cl.id;
      Promise.resolve().then(() => this.vmLoad(cl.id));
    }
    const q = (st.q || '').trim().toLowerCase(),
      all = (cache && cache.vms) || [],
      subOf = (x: any) => x.name + (x.vlan ? ' (VLAN ' + x.vlan + ')' : ''),
      vms = all.filter((v: any) => !q || [v.n, ...v.ips, v.o, v.pj, ...(v.ost || []), ...v.subs.map((x: any) => x.name + ' ' + x.cidr)].join(' ').toLowerCase().includes(q));
    const key = (
      {
        subnet: (v: any) => (v.subs.length ? v.subs.map((x: any) => subOf(x)) : ['No subnet']),
        project: (v: any) => [v.pj || 'No project'],
        owner: (v: any) => [v.o || 'No owner'],
        system: (v: any) => [(v.ost || []).slice(-1)[0] || 'No system read'],
      } as any
    )[st.by];
    const groups = new Map();
    vms.forEach((v: any) => [...new Set(key(v))].forEach((k) => (groups.has(k) ? groups.get(k).push(v) : groups.set(k, [v]))));
    const order = [...groups.keys()].sort((a: any, b: any) => (/^No /.test(a) as any) - (/^No /.test(b) as any) || a.localeCompare(b));
    let left = st.n || 200,
      hidden = 0;
    const sections: any[] = [];
    order.forEach((k: any) => {
      const list = groups.get(k),
        sub = st.by === 'subnet' ? list[0].subs.find((x: any) => subOf(x) === k)?.cidr || '' : '';
      const take = list.slice(0, Math.max(0, left));
      hidden += list.length - take.length;
      left -= take.length;
      if (!take.length) return;
      const on = list.filter((v: any) => v.p === 'ON').length;
      sections.push({
        title: k,
        sub: [sub, nOf(list.length, 'VM', 'VMs'), on + ' on'].filter(Boolean).join(' · '),
        col: st.by === 'subnet' ? 'Other subnets' : 'Subnets',
        rows: take.map((v: any) => ({
          name: v.n,
          sys: (v.ost || []).slice(-1)[0] || '',
          open: () => set({ over: { k: 'vm', cl: cl.id, id: v.id || v.n } }),
          power: v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p ? v.p.charAt(0) + v.p.slice(1).toLowerCase() : 'Unknown',
          dot: v.p === 'ON' ? '#2f9e5b' : '#9aa3b8',
          where: (st.by === 'subnet' ? v.subs.filter((x: any) => subOf(x) !== k) : v.subs).map(subOf).join(', ') || '—',
          ip: v.ips.join(', ') || 'No address',
          size: v.cpu + ' vCPU · ' + gib(v.mem),
          owner: v.o || '—',
          project: v.pj || '—',
        })),
      });
    });
    return {
      cl: cl.id,
      cls: options,
      onCl,
      groups: ways(st.by, (id) => up({ by: id, n: 200 }), false),
      ...find,
      status: !cache
        ? 'Reading the VMs of ' + cl.name + '…'
        : cache.err
          ? cache.err
          : !cache.at
            ? cl.name + ': not read from Prism Central yet. Set its Prism Central to be read (Components, the Prism Central, Read from Prism).'
            : nOf(all.length, 'VM', 'VMs') +
              ' on ' +
              cl.name +
              ', ' +
              all.filter((v: any) => v.p === 'ON').length +
              ' powered on. Read from ' +
              cache.pc +
              ', ' +
              moment_(cache.at) +
              '.' +
              (q ? ' ' + vms.length + ' match.' : ''),
      sections,
      none: cache && cache.at && !vms.length ? (q ? 'No VM matches this search on ' + cl.name + '.' : 'Prism Central has no VM on ' + cl.name + '.') : '',
      more: hidden ? 'Show 200 more (' + hidden + ' not shown)' : '',
      showMore: () => up({ n: (st.n || 200) + 200 }),
    };
  }
  renderVals() {
    const s = this.state,
      x = this.sub();
    if (!x) {
      const q = s.q!.trim().toLowerCase(),
        all = S.subnets.filter(rightOn);
      const subs = all.filter(
        (k) =>
          !q ||
          [
            k.name,
            k.cidr,
            'vlan ' + k.vlan,
            whoText(k),
            ...k.els
              .map(elOf)
              .filter(Boolean)
              .flatMap((e) => [e!.name, e!.kind]),
          ]
            .join(' ')
            .toLowerCase()
            .includes(q) ||
          (isV4(q) && ip2n(q) >= cidrOf(k.cidr)!.lo && ip2n(q) <= cidrOf(k.cidr)!.hi),
      );
      const hits = q
        ? all.flatMap((k) =>
            k.ips
              .filter((i) => [i.ip, i.fqdn, i.host, i.fn, i.owner].join(' ').toLowerCase().includes(q))
              .map((i) => ({ ip: i.ip, name: recName(i), fn: i.fn, owner: i.owner === me() ? 'You' : short(i.owner), open: () => this.open(k, i.ip) })),
          )
        : [];
      const nview = S.netView || 'vlan',
        only = (S.vlans || []).filter((v) => !q || ('vlan ' + v.vlan + ' ' + v.names.map((a) => a.name + ' ' + a.clname).join(' ')).toLowerCase().includes(q)),
        groups = vlanGroups(subs, only),
        isOpen = (id: string) => !!q || (S.netVlOpen ? (S.netVlOpen as any).includes(id) : groups.length <= 6),
        setOpen = (ids: string[]) => {
          S.netVlOpen = ids as any;
          this.setState({});
        };
      return {
        listing: true,
        detail: false,
        q: s.q,
        onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ q: e.target.value }),
        nviews: [
          ['vlan', 'Subnets by VLAN'],
          ['vms', 'VMs'],
          ['flows', 'VPC traffic'],
          ['pgs', 'Port groups'], // 2.4a: from vCenter, admins only
          ['dns', 'DNS records'], // 2.6k: of Active Directory, admins only
        ]
          .filter(([id]) => (id !== 'flows' || vpcFlowsShown()) && ((id !== 'pgs' && id !== 'dns') || S.role === 'Admin'))
          .map(([id, name]) => ({
            name,
            on: nview === id,
            bg: nview === id ? '#ffffff' : 'transparent',
            fw: nview === id ? 650 : 500,
            pick: () => {
              S.netView = id;
              this.setState({});
            },
          })),
        vlView: nview === 'vlan',
        vmView: nview === 'vms',
        flowView: nview === 'flows' && vpcFlowsShown(),
        pgView: nview === 'pgs' && S.role === 'Admin',
        full: nview === 'dns' && !!this.state.full,
        dnsBox: nview === 'dns' && S.role === 'Admin' ? <DnsRecords key="dns" full={this.full} /> : null,
        adBox: S.role === 'Admin' ? <FromAd key="fad" /> : null,
        pgBox: nview === 'pgs' && S.role === 'Admin' ? <PortGroupsView key="pgs" call={call} /> : null,
        vsum:
          nOf(groups.filter((g) => g.vlan).length, 'VLAN', 'VLANs') +
          ', ' +
          nOf(subs.length, 'subnet', 'subnets') +
          (only.length ? ', ' + nOf(only.length, 'VLAN', 'VLANs') + ' without addresses' : ''),
        openAll: () => setOpen(groups.map((g) => g.key)),
        closeAll: () => setOpen([]),
        vlans: groups.map((g) => {
          const o = isOpen(g.key);
          return {
            ...g,
            open: o,
            rot: o ? 'rotate(90deg)' : 'none',
            bg: o ? '#eef2ff' : '#ffffff',
            toggle: () => setOpen(o ? ((S.netVlOpen || groups.filter((x) => isOpen(x.key)).map((x) => x.key)) as any).filter((k: any) => k !== g.key) : ((S.netVlOpen || []) as any).concat(g.key)),
            rows: g.rows.map((r: any) => (r.sub ? subnetRow(r.sub, (k: any) => this.open(k)) : vlanOnlyRow(r.only))),
          };
        }),
        pr: this.fromPrism(),
        vm: nview === 'vms' ? this.vmView() : {},
        flows: nview === 'flows' && vpcFlowsShown() ? this.flowView() : {},
        hasHits: hits.length > 0,
        hits: hits.slice(0, 100),
        moreHits: hits.length > 100 ? 'The first 100 of ' + hits.length.toLocaleString('en') + ' addresses. Type more of the name to see the others.' : '',
        nothing: !subs.length && !hits.length && !only.length,
      };
    }
    const right = rightOn(x),
      manage = right === 'manage',
      { c, at } = scan(x),
      k = usage(x),
      ip = S.netIp,
      f = s.f;
    const start = c!.lo + s.blk! * 256,
      cells = [];
    for (let n = start; n <= Math.min(start + 255, c!.hi); n++) {
      const st = at(n),
        col = COL[st.t],
        a = n2ip(n);
      cells.push({
        bg: col[0],
        bd: col[1],
        ol: a === ip ? '3px solid #ff9d3c' : 'none',
        label:
          a +
          ', ' +
          (st.i
            ? recName(st.i) + (st.t === 'mine' ? ', yours' : ', ' + short(st.i.owner))
            : st.why || (st.t === 'ipam' ? 'IPAM for ' + (elOf(st.r!.el)?.name || 'a cluster') : COL[st.t][2].toLowerCase())),
        pick: () => this.pick(x, a),
      });
    }
    const blocks = [];
    for (let b = 0; b * 256 < c!.size; b++) blocks.push({ id: String(b), name: n2ip(c!.lo + b * 256) + ' to ' + n2ip(Math.min(c!.lo + b * 256 + 255, c!.hi)) });
    const nexts: string[] = [];
    for (let n = c!.lo; n <= c!.hi && nexts.length < 20; n++) if (at(n).t === 'free') nexts.push(n2ip(n));
    const recs = x.ips.slice().sort((a, b) => ip2n(a.ip) - ip2n(b.ip)),
      list = s.view === 'free' ? nexts.map((a) => ({ ip: a })) : recs.filter((i) => s.view === 'used' || i.owner === me());
    const st = ip ? at(ip2n(ip)) : null,
      t = st && st.t,
      exists = !!(st && st.i),
      canEdit = exists && (t === 'mine' || manage),
      canTake = t === 'free' || t === 'seen' || (manage && (t === 'reserved' || (t === 'sys' && st!.why === 'Gateway')));
    const form = !!f && (canEdit || canTake),
      fq = f ? f.fqdn.trim().toLowerCase() : '',
      ho = f ? f.host.trim().toLowerCase() : '',
      fqErr = fq && !isFqdn(fq) ? 'Enter the full name, such as web01.myhomelab.local.' : '',
      hoErr = ho && (!isName(ho) || ho.includes('.')) ? 'Use letters, digits and hyphens only.' : '';
    const other = fq && x.ips.find((i) => i.fqdn === fq && i.ip !== ip),
      up = (o: { host?: string | undefined; fqdn: string } | { host: string; touched: boolean } | { fn: string } | { owner: string } | { net: boolean }) =>
        this.setState({ f: { ...f, ...o } as any, rel: false }),
      at_ = `/api/subnets/${x.id}/ips`;
    const say = {
      seen: st && st.s ? 'In use: ' + foundText(st.s) + '. Nobody took it in ' + S.app + ' yet: taking it records it.' : '',
      free: 'Free',
      mine: 'Yours',
      sys: st && st.why,
      dhcp: 'Given out by DHCP. It cannot be taken.',
      ipam: st && st.r ? 'Handled by IPAM for ' + (elOf(st.r.el)?.name || 'a cluster') + '. It cannot be taken.' : '',
      reserved: st && st.r ? 'Reserved' + (st.r.note ? ' for ' + st.r.note.toLowerCase() : '') + (manage ? '. You can still use it because you manage this subnet.' : '. It cannot be taken.') : '',
      taken: st && st.i ? (manage ? 'Taken by ' + short(st.i.owner) : 'Taken by ' + short(st.i.owner) + '. Only they or an admin can change it.') : '',
    };
    // the scan of this subnet
    const admin = S.role === 'Admin',
      sv = x.scan,
      job = s.job,
      fams = S.scanFamilies || [];
    const answered = (sv ? sv.results : []).map((r) => {
      const rr = rrCluster(r.ip, r.name),
        i = x.ips.find((v) => v.ip === r.ip),
        srv = S.servers.find((v) => v.ip.split(/[\s,;]+/).includes(r.ip) || (!rr && r.name && v.f === r.name));
      const known = srv ? srv.f : i ? i.fqdn || '' : '',
        same = !!r.name && (r.name === known || !!rr);
      // the DNS has no name, or another name than the one IT Factory knows; the cluster FQDN on a CVM is a round-robin, not a disagreement
      const dnsNote = rr
        ? 'The DNS says ' + r.name + ': the cluster FQDN of ' + rr.name + ', a DNS round-robin on its CVMs'
        : !r.name && known
          ? 'No reverse DNS (PTR) record for this address'
          : r.name && known && !same
            ? 'The DNS says ' + r.name
            : '';
      return {
        n: ip2n(r.ip),
        ip: r.ip,
        name: (rr && known) || r.name || known || 'No DNS name',
        dnsNote,
        found: foundText(r),
        inSb: i ? 'Taken by ' + (i.owner === me() ? 'you' : short(i.owner)) : srv ? 'Server ' + srv.f + ', ' + srv.env : 'Not known',
        color: i || srv ? '#07452f' : '#6b4100',
        can: !i && !srv && admin,
        label: 'Add to Environments',
        al: 'Add ' + r.ip + (r.name ? ', ' + r.name + ',' : '') + ' to Environments',
        note: !(i || srv) ? '' : rr ? 'Matches: cluster FQDN, DNS round-robin' : same || !known ? 'Matches' : r.name ? 'Check the DNS' : 'Matches by IP',
        go: () =>
          readOnly()
            ? roToast()
            : this.setState({
                as: {
                  ip: r.ip,
                  f: r.name || '',
                  noDns: !r.name,
                  env: (x.envs || []).find((e) => S.envNames.includes(e)) || S.envNames[0],
                  cats: uniq(fams.filter((f) => r.ports.some((p) => f.ports.includes(p))).map((f) => f.name)),
                  take: true,
                  found: foundText(r),
                },
              }),
      };
    });
    const silent = sv
      ? x.ips
          .filter((i) => !sv.results.some((r) => r.ip === i.ip))
          .map((i) => ({
            n: ip2n(i.ip),
            ip: i.ip,
            name: recName(i) || '',
            found: 'Nothing answered',
            inSb: 'Taken by ' + (i.owner === me() ? 'you' : short(i.owner)),
            color: '#9b1219',
            can: false,
            note: 'Check it',
          }))
      : [];
    const all_ = answered.concat(silent as any).sort((a, b) => a.n - b.n),
      running = !!(job && job.running),
      on = fams.filter((f) => !s.scOff[f.name]);
    const mk = this.makeCluster(x, all_),
      results = mk.on ? all_.filter(mk.inQ as any).map((r) => ({ ...r, ...(mk.row as any)(r) })) : all_;
    const sc = {
      canScan: manage,
      editPorts: manage && admin,
      showPorts: manage && !admin,
      ping: s.scPing,
      onPing: () => this.setState({ scPing: !s.scPing }),
      running,
      label: running ? 'Scanning' : 'Scan now',
      cant: running || (!s.scPing && !on.length),
      last: running
        ? 'Scanning…'
        : sv
          ? 'Last scan ' +
            moment_(sv.at) +
            ' by ' +
            sv.by +
            ', in ' +
            sv.secs +
            ' s: ' +
            sv.results.length +
            ' answered, ' +
            (sv.total! - sv.results.length) +
            ' silent. A silent address may be behind a firewall.'
          : 'Never scanned. A scan pings every address and tries the usual ports, to find what is already in use.',
      families: fams.map((f, n) => ({
        fid: 'scf-' + n,
        name: f.name,
        on: !s.scOff[f.name],
        flip: () => this.setState({ scOff: { ...s.scOff, [f.name]: !s.scOff[f.name] } }),
        ports: (
          <Values
            id={'scp-' + n}
            one={'Port of ' + f.name}
            many={'Ports of ' + f.name}
            add={'Add a port to ' + f.name}
            list={s.scPorts[f.name] || f.ports.map(String)}
            onList={(l: any) => this.setState({ scPorts: { ...s.scPorts, [f.name]: l } })}
            clean={(x: any) => x.replace(/\D/g, '').slice(0, 5)}
            most={60}
            width={84}
            small
            look="user"
            wrong={(x: any) => (+x >= 1 && +x <= 65535 ? '' : x + ' is not a port.')}
          />
        ),
        names: f.ports.map(portName).join(' · '),
      })),
      samePorts: !Object.keys(s.scPorts).length,
      savePorts: async () => {
        if (await act('PUT', '/api/scan-families', { families: fams.map((f) => ({ name: f.name, ports: s.scPorts[f.name] ? s.scPorts[f.name].map(Number) : f.ports })) }, 'Ports saved'))
          this.setState({ scPorts: {}, mk: null });
      },
      go: async () => {
        if (readOnly()) return roToast();
        try {
          await call('POST', `/api/subnets/${x.id}/scan`, { ping: s.scPing, families: on.map((f) => f.name) });
          toast('Scan started');
          this.watchScan(x.id, false);
        } catch (e) {
          toast(errorText(e));
        }
      },
      pct: job && job.total ? Math.round((job.done / job.total) * 100) + '%' : '0%',
      progress: job ? job.done + ' of ' + job.total + ' addresses' : '',
      noPing: !!(sv && sv.noPing),
      hasResults: results.length > 0,
      results,
      empty: sv && !results.length ? 'Nothing answered in the last scan.' : '',
    };
    return {
      as: this.addServer(x),
      mk,
      sc,
      listing: false,
      detail: true,
      name: x.name,
      cidr: x.cidr,
      manage,
      rights: manage ? (S.role === 'Admin' ? 'As an admin, you can change every address.' : 'You manage this whole subnet.') : 'You can take free addresses and change your own.',
      back: () => {
        S.netOpen = null;
        S.netIp = '';
        this.setState({ f: null });
      },
      edit: () => {
        S.netEdit = x.id;
      },
      editHref: S.role === 'Admin' ? '#SubnetEdit' : '#MySubnet',
      bigNet: c!.size > 256,
      blk: String(s.blk),
      onBlk: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ blk: Number(e.target.value) }),
      blocks,
      cells,
      legend: ['mine', 'taken', 'seen', 'free', 'reserved', 'dhcp', 'ipam', 'sys'].filter((y) => k[y]).map((y) => ({ bg: COL[y][0], bd: COL[y][1], t: COL[y][2] + ', ' + k[y] })),
      views: [
        ['used', 'Taken'],
        ['mine', 'Yours'],
        ['free', 'Free'],
      ].map(([id, name]) => ({
        name,
        on: s.view === id,
        bg: s.view === id ? '#ffffff' : 'transparent',
        fw: s.view === id ? 600 : 500,
        pick: () => this.setState({ view: id }),
      })),
      rows: list.map((i: any) => ({
        ip: i.ip,
        name: i.host ? recName(i) : i.fqdn || (i.fn ? 'No name' : ''),
        fn: i.fn || '',
        owner: i.owner ? (i.owner === me() ? 'You' : short(i.owner)) : /^VM, from /.test(i.fn || '') ? 'Prism Central' : 'Free',
        // 2.2: an address recorded from Prism Central opens the page of its VM; closing it comes back here
        vm: /^VM, from /.test(i.fn || ''),
        vmAria: 'Open the page of the VM ' + (i.host || i.ip),
        openVm: async () => {
          const r = await call('GET', `/api/vms/find?q=${encodeURIComponent(i.ip)}`).catch(() => ({ vms: [] })),
            v = r.vms.find((x) => x.ips.includes(i.ip)) || r.vms.find((x) => x.n === i.host);
          if (v) set({ over: { k: 'vm', cl: v.cl, id: v.id } });
          else toast('This VM is not in the last reading of its Prism Central any more.');
        },
        on: i.ip === ip,
        bg: i.ip === ip ? '#e3e9ff' : '#ffffff',
        pick: () => this.pick(x, i.ip),
      })),
      hasRows: list.length > 0,
      noRows: list.length === 0,
      emptyText: s.view === 'mine' ? 'You have no address here yet.' : s.view === 'free' ? 'This subnet is full.' : 'No address is taken yet.',
      typed: s.typed,
      onTyped: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        const v = e.target.value.trim();
        if (isV4(v) && ip2n(v) >= c!.lo && ip2n(v) <= c!.hi) this.pick(x, v);
        else {
          S.netIp = '';
          this.setState({ typed: v, f: null });
        }
      },
      typedErr: s.typed && !ip ? (isV4(s.typed) ? 'This address is not in ' + x.cidr + '.' : s.typed.split('.').length === 4 && !/\.$/.test(s.typed) ? 'Not an IP address.' : '') : '',
      nextFree: () => (nexts.length ? this.pick(x, nexts[0]) : toast('This subnet is full')),
      picked: !!ip,
      ip,
      state: t ? (say as any)[t] + (other && form ? ' This FQDN is also on ' + other.ip + '.' : '') : '',
      form,
      exists: canEdit,
      fqdn: f ? f.fqdn : '',
      host: f ? f.host : '',
      fn: f ? f.fn : '',
      owner: f ? f.owner : '',
      people: persons((f && f.owner) as any),
      pickOwner: S.role === 'Admin',
      onFq: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ fqdn: e.target.value, ...(f!.touched ? {} : { host: e.target.value.trim().split('.')[0] }) }),
      onHo: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ host: e.target.value, touched: true }),
      onFn: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ fn: e.target.value.slice(0, 60) }),
      onOw: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ owner: e.target.value }),
      fqErr,
      hoErr,
      isHost: !(f && f.net),
      isNet: !!(f && f.net),
      pickHost: () => up({ net: false }),
      pickNet: () => up({ net: true, fn: f!.fn.trim() ? f!.fn : NET_KINDS[0] }),
      netKind: f && NET_KINDS.includes(f.fn) ? f.fn : '',
      netKinds: [{ v: '', t: 'Choose, or write the function below' }].concat(NET_KINDS.map((k) => ({ v: k, t: k }))),
      onNetKind: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => e.target.value && up({ fn: e.target.value }),
      nameOpt: f && f.net ? ' (optional)' : '',
      fnHelp: f && f.net ? 'Such as Gateway VRRP vlan 175, or Switch administration sw-leaf-a.' : 'What it does, such as web server or database.',
      cantSave: !!fqErr || !!hoErr || (!fq && !ho && !(f && f.net)) || !(f && f.fn.trim()),
      saveLabel: exists ? 'Save changes' : 'Take this address',
      save: async () => {
        if (readOnly()) return roToast();
        const host = ho || fq.split('.')[0],
          r = await act(
            'PUT',
            at_,
            { ip, fqdn: fq, host, fn: f!.fn.trim(), owner: S.role === 'Admin' ? f!.owner : '', was: exists, net: !!f!.net },
            exists ? 'Changes saved' : ip + ' is now taken by ' + (f!.owner === me() ? 'you' : short(f!.owner)),
          );
        if (r) this.setState({ f: { ...f, host, touched: true } as any });
        else load();
      },
      relLabel: s.rel ? 'Click again to release' : 'Release',
      release: () => {
        if (readOnly()) return roToast();
        if (!s.rel) return this.setState({ rel: true });
        act('DELETE', at_ + '/' + ip, undefined, ip + ' is free again').then((r: any) => {
          if (r) this.setState({ rel: false, f: { fqdn: '', host: '', fn: '', owner: me(), touched: false, net: false } });
        });
      },
      facts: exists && !canEdit,
      factList: exists
        ? [
            ['FQDN', st.i.fqdn],
            ['Hostname', st.i.host],
            ['Function', st.i.fn],
          ]
            .filter((y) => y[1])
            .map(([a, v]) => ({ t: a, v }))
        : [],
      about: [
        ['Gateway', x.gw],
        ['VLAN', x.vlan],
        ['Environments', (x.envs || []).join(', ')],
        ['For', whoText(x)],
        [
          'Used on',
          x.els
            .map(elOf)
            .filter(Boolean)
            .map((e) => e!.name + ', ' + e!.kind)
            .join('\n'),
        ],
        [
          'Ranges',
          x.ranges
            .map((r) => RNAME[r.type] + (r.type === 'ipam' ? ' for ' + (elOf(r.el)?.name || 'a cluster') : r.note ? ', ' + r.note.toLowerCase() : '') + '\n' + r.from + ' to ' + r.to)
            .join('\n\n'),
        ],
      ]
        .filter((y) => y[1])
        .map(([a, v]) => ({ t: a, v })),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Network['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Network" v={v as any}>
      <div className="grow border-box row wrap" style={{ alignItems: 'stretch' }}>
        {v.listing ? (
          <section aria-label="Subnets" className="min-0 border-box col gap-24" style={{ flex: '1 1 520px', padding: '36px' }}>
            {v.full ? null : <h1 className="h1">Network</h1>}
            <div
              role="group"
              aria-label="Network views"
              className="row wrap gap-4"
              hidden={v.full}
              style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start', ...(v.full ? { display: 'none' } : {}) }}
            >
              {v.nviews?.map((e, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={e?.pick}
                  aria-pressed={e?.on}
                  style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#101a3a', background: e?.bg, fontWeight: e?.fw }}
                >
                  {e?.name}
                </button>
              ))}
            </div>
            {v.vlView ? (
              <>
                <div style={{ position: 'relative' }}>
                  <label htmlFor="nq" className="muted" style={{ position: 'absolute', left: '18px', top: '17px' }}>
                    <Icon name="search" size={22} />
                  </label>
                  <input
                    id="nq"
                    type="search"
                    aria-label="Find a subnet or an address"
                    value={v.q}
                    onChange={v.onQ}
                    placeholder="Subnet, IP address, FQDN, function or cluster"
                    className="border-box same-font ink"
                    style={{
                      width: '100%',
                      height: '56px',
                      padding: '0 18px 0 52px',
                      fontSize: '18px',
                      background: '#eef1f8',
                      border: '1px solid transparent',
                      borderRadius: '16px',
                    }}
                  />
                </div>
                {v.pr?.can ? (
                  <section aria-labelledby="pr-t" className="col gap-12" style={{ padding: '18px 20px', borderRadius: '16px', border: '1px solid #c9d1ea', background: '#f6f8fd' }}>
                    <div className="row wrap middle gap-12">
                      <h2 id="pr-t" className="m-0 w-650" style={{ fontSize: '19px', flex: '1 1 320px' }}>
                        {v.pr?.title}
                      </h2>
                      <button type="button" onClick={v.pr?.toggle} aria-expanded={v.pr?.open} className="btn" style={{ textDecoration: 'none' }}>
                        {v.pr?.btn}
                      </button>
                    </div>
                    <p className="m-0 muted fs-15">{v.pr?.note}</p>
                    {v.pr?.open ? (
                      <div className="col gap-8">
                        {v.pr?.rows?.map((f: any, i: number) => (
                          <div key={i} className="row wrap middle" style={{ gap: '6px 12px', padding: '10px 14px', borderRadius: '12px', background: '#ffffff', border: '1px solid #dce1ee' }}>
                            <input id={f?.id} type="checkbox" checked={f?.on} disabled={f?.off} onChange={f?.tick} className="check" />
                            <label htmlFor={f?.id} className="min-0 col" style={{ flex: '1 1 320px' }}>
                              <span>
                                <span className="w-600">{f?.name}</span>{' '}
                                <span className="w-500 muted">
                                  {'· '}
                                  {f?.where}
                                </span>
                              </span>
                              <span className="mono break" style={{ fontSize: '13px', color: '#3b4766' }}>
                                {f?.net}
                              </span>
                            </label>
                            <span style={{ padding: '3px 10px', borderRadius: '8px', fontSize: '14px', fontWeight: '600', background: f?.tagBg, color: f?.tagFg }}>{f?.tag}</span>
                            <span className="fs-14 muted" style={{ flex: '1 1 100%', paddingLeft: '32px' }}>
                              {f?.said}
                            </span>
                          </div>
                        ))}
                        {v.pr?.empty ? <p className="m-0 muted">{v.pr?.empty}</p> : null}
                        <div className="row wrap middle" style={{ gap: '8px 12px' }}>
                          <button type="button" onClick={v.pr?.add} disabled={v.pr?.cant} className="btn main" style={{ textDecoration: 'none' }}>
                            {v.pr?.addLabel}
                          </button>
                          <button type="button" onClick={v.pr?.reload} className="btn" style={{ textDecoration: 'none' }}>
                            Compare again
                          </button>
                          <span className="fs-14 muted">{v.pr?.hint}</span>
                        </div>
                      </div>
                    ) : null}
                  </section>
                ) : null}
                {v.adBox}
                <div className="row wrap middle" style={{ gap: '8px 12px' }}>
                  <button type="button" onClick={v.openAll} className="btn" style={{ textDecoration: 'none' }}>
                    Open all
                  </button>
                  <button type="button" onClick={v.closeAll} className="btn" style={{ textDecoration: 'none' }}>
                    Close all
                  </button>
                  <span role="status" className="muted">
                    {v.vsum}
                  </span>
                </div>
                <div className="col gap-10">
                  {v.vlans?.map((v_, i) =>
                    ((v) => (
                      <section key={i} aria-label={v?.id} style={{ border: '1px solid #dce1ee', borderRadius: '14px', overflow: 'clip', background: '#ffffff' }}>
                        <button
                          type="button"
                          onClick={v?.toggle}
                          aria-expanded={v?.open}
                          style={{
                            width: '100%',
                            minHeight: '56px',
                            boxSizing: 'border-box',
                            padding: '8px 16px',
                            display: 'flex',
                            flexWrap: 'wrap',
                            alignItems: 'center',
                            gap: '4px 16px',
                            border: '0',
                            background: v?.bg,
                            font: 'inherit',
                            color: '#101a3a',
                            textAlign: 'left',
                          }}
                        >
                          <svg
                            aria-hidden="true"
                            width="18"
                            height="18"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            style={{ flex: 'none', transform: v?.rot }}
                          >
                            <path d="M9 6l6 6-6 6" />
                          </svg>
                          <span className="fixed-size mono w-600" style={{ minWidth: '104px', fontSize: '17px' }}>
                            {v?.id}
                          </span>
                          <span className="min-0 col" style={{ flex: '1 1 340px' }}>
                            <span className="w-600 break">{v?.names}</span>
                            <span className="fs-14 muted break">{v?.line}</span>
                          </span>
                          {v?.warn ? (
                            <span className="fs-14 w-600" style={{ padding: '3px 10px', borderRadius: '8px', background: '#fff1cc', color: '#5a3d00' }}>
                              {v?.warn}
                            </span>
                          ) : null}
                        </button>
                        {v?.open ? (
                          <div className="scroll-x" style={{ borderTop: '1px solid #dce1ee' }}>
                            <table className="t left" style={{ width: '100%', minWidth: '900px' }}>
                              <thead>
                                <tr>
                                  <th scope="col" className="th" style={{ width: '22%' }}>
                                    Subnet
                                  </th>
                                  <th scope="col" className="th" style={{ width: '15%' }}>
                                    CIDR
                                  </th>
                                  <th scope="col" className="th" style={{ width: '12%' }}>
                                    Gateway
                                  </th>
                                  <th scope="col" className="th" style={{ width: '27%' }}>
                                    Clusters, and its name there
                                  </th>
                                  <th scope="col" className="th" style={{ width: '12%' }}>
                                    For
                                  </th>
                                  <th scope="col" className="th" style={{ width: '12%' }}>
                                    Free
                                  </th>
                                </tr>
                              </thead>
                              <tbody>
                                {v?.rows?.map((r: any, i: number) => (
                                  <tr key={i}>
                                    <th scope="row" className="w-400" style={{ padding: '4px 12px', borderBottom: '1px solid #dce1ee' }}>
                                      {r?.can ? (
                                        <button type="button" onClick={r?.open} className="accent w-600 left break" style={{ minHeight: '48px', padding: '0', border: '0', background: 'transparent' }}>
                                          {r?.name}
                                        </button>
                                      ) : null}
                                      {r?.only ? (
                                        <span className="w-600" style={{ display: 'inline-block', padding: '12px 0' }}>
                                          {r?.name}
                                        </span>
                                      ) : null}
                                    </th>
                                    <td className="td mono">{r?.cidr}</td>
                                    <td className="td mono">{r?.gw}</td>
                                    <td className="td">
                                      <div className="row wrap gap-6">
                                        {r?.cls?.map((c: any, i: number) => (
                                          <span key={i} className="inline-row middle gap-4 fs-14" style={{ padding: '2px 4px 2px 10px', borderRadius: '8px', background: '#eef1f8' }}>
                                            {c?.t}
                                            {c?.can ? (
                                              <button
                                                type="button"
                                                onClick={c?.rm}
                                                aria-label={c?.al}
                                                title={c?.al}
                                                className="muted"
                                                style={{
                                                  minWidth: '28px',
                                                  minHeight: '28px',
                                                  padding: '0',
                                                  border: '0',
                                                  borderRadius: '6px',
                                                  background: 'transparent',
                                                  fontSize: '17px',
                                                  lineHeight: '1',
                                                }}
                                              >
                                                ×
                                              </button>
                                            ) : null}
                                            {c?.no ? <span style={{ width: '6px' }} /> : null}
                                          </span>
                                        ))}
                                        {r?.noCl ? <span className="muted">—</span> : null}
                                      </div>
                                    </td>
                                    <td className="td">{r?.who}</td>
                                    <td className="td">
                                      {r?.free}
                                      {r?.bar ? (
                                        <div style={{ height: '6px', marginTop: '6px', borderRadius: '3px', background: '#dce1ee' }}>
                                          <div style={{ height: '6px', borderRadius: '3px', background: '#7d88a8', width: r?.pct }} />
                                        </div>
                                      ) : null}
                                      {r?.canForget ? (
                                        <button
                                          type="button"
                                          onClick={r?.forget}
                                          className="block ink fs-14 w-600"
                                          style={{
                                            marginTop: '6px',
                                            minHeight: '36px',
                                            padding: '0 10px',
                                            border: '1px solid #dce1ee',
                                            borderRadius: '10px',
                                            background: '#ffffff',
                                          }}
                                        >
                                          Forget this VLAN
                                        </button>
                                      ) : null}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        ) : null}
                      </section>
                    ))({ ...v, ...v_ }),
                  )}
                </div>
                {v.hasHits ? (
                  <>
                    <h2 className="h2">Addresses</h2>
                    <div className="scroll-x">
                      <table className="t left" style={{ width: '100%', minWidth: '760px' }}>
                        <thead>
                          <tr>
                            <th scope="col" className="th" style={{ width: '20%' }}>
                              IP address
                            </th>
                            <th scope="col" className="th" style={{ width: '32%' }}>
                              Name
                            </th>
                            <th scope="col" className="th" style={{ width: '26%' }}>
                              Function
                            </th>
                            <th scope="col" className="th" style={{ width: '22%' }}>
                              Taken by
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {v.hits?.map((r, i) => (
                            <tr key={i}>
                              <th scope="row" className="w-400" style={{ padding: '4px 12px', borderBottom: '1px solid #dce1ee' }}>
                                <button
                                  type="button"
                                  onClick={r?.open}
                                  className="accent mono fs-15 left"
                                  style={{ minHeight: '48px', padding: '0', border: '0', borderRadius: '8px', background: 'transparent' }}
                                >
                                  {r?.ip}
                                </button>
                              </th>
                              <td className="td break">{r?.name}</td>
                              <td className="td">{r?.fn}</td>
                              <td className="td">{r?.owner}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {v.moreHits ? (
                      <p role="status" className="m-0 muted fs-15">
                        {v.moreHits}
                      </p>
                    ) : null}
                  </>
                ) : null}
                {v.nothing ? <p className="m-0 muted">Nothing matches this search, or you do not have access to it.</p> : null}
              </>
            ) : null}
            {v.vmView ? (
              <>
                <div className="row wrap bottom" style={{ gap: '12px 24px' }}>
                  <div className="min-0 col gap-6" style={{ flex: '0 1 260px' }}>
                    <label htmlFor="vm-cl" className="w-500">
                      Cluster
                    </label>
                    <select id="vm-cl" value={(v.vm as any)?.cl} onChange={(v.vm as any)?.onCl} className="field">
                      {(v.vm as any)?.cls?.map((o: any, i: number) => (
                        <option key={i} value={o?.v}>
                          {o?.t}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="col gap-6">
                    <span id="vm-gb" className="w-500">
                      Group by
                    </span>
                    <div role="group" aria-labelledby="vm-gb" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
                      {(v.vm as any)?.groups?.map((g: any, i: number) => (
                        <button
                          key={i}
                          type="button"
                          onClick={g?.pick}
                          aria-pressed={g?.on}
                          style={{
                            minHeight: '44px',
                            padding: '0 16px',
                            border: '0',
                            borderRadius: '10px',
                            color: '#101a3a',
                            background: g?.bg,
                            fontWeight: g?.fw,
                          }}
                        >
                          {g?.name}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="min-0 col gap-6" style={{ flex: '1 1 260px' }}>
                    <label htmlFor="vm-q" className="w-500">
                      Find
                    </label>
                    <input id="vm-q" type="search" value={(v.vm as any)?.q} onChange={(v.vm as any)?.onQ} placeholder="VM, IP address, owner or project" className="field" />
                  </div>
                </div>
                {(v.vm as any)?.all}
                {(v.vm as any)?.status ? (
                  <p role="status" className="m-0 muted">
                    {(v.vm as any)?.status}
                  </p>
                ) : null}
                {(v.vm as any)?.sections?.map((g: any, i: number) => (
                  <section key={i} aria-label={g?.title} style={{ border: '1px solid #dce1ee', borderRadius: '14px', overflow: 'clip', background: '#ffffff' }}>
                    <div className="row wrap baseline" style={{ gap: '4px 12px', padding: '12px 16px', background: '#f6f8fd', borderBottom: '1px solid #dce1ee' }}>
                      <h2 className="m-0 w-650 break" style={{ fontSize: '17px' }}>
                        {g?.title}
                      </h2>
                      <span className="fs-14 muted">{g?.sub}</span>
                    </div>
                    <div className="scroll-x">
                      <table className="t left" style={{ width: '100%', minWidth: '980px' }}>
                        <thead>
                          <tr>
                            <th scope="col" className="th" style={{ width: '16%' }}>
                              VM
                            </th>
                            <th scope="col" className="th" style={{ width: '8%' }}>
                              Power
                            </th>
                            <th scope="col" className="th" style={{ width: '17%' }}>
                              {g?.col}
                            </th>
                            <th scope="col" className="th" style={{ width: '16%' }}>
                              IP addresses
                            </th>
                            <th scope="col" className="th" style={{ width: '13%' }}>
                              vCPU, memory
                            </th>
                            <th scope="col" className="th" style={{ width: '17%' }}>
                              Owner
                            </th>
                            <th scope="col" className="th" style={{ width: '13%' }}>
                              Project
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {g?.rows?.map((r: any, i: number) => (
                            <tr key={i}>
                              <th scope="row" className="td w-600 break">
                                <button
                                  type="button"
                                  onClick={r?.open}
                                  className="accent left"
                                  style={{ border: '0', background: 'transparent', padding: '0', textDecoration: 'underline', textUnderlineOffset: '3px' }}
                                >
                                  {r?.name}
                                </button>
                                {r?.sys ? (
                                  <div className="w-400 muted" style={{ fontSize: '13px' }}>
                                    {r?.sys}
                                  </div>
                                ) : null}
                              </th>
                              <td className="td">
                                <span className="inline-row middle gap-6">
                                  <span aria-hidden="true" style={{ width: '9px', height: '9px', borderRadius: '50%', background: r?.dot }} />
                                  {r?.power}
                                </span>
                              </td>
                              <td className="td break">{r?.where}</td>
                              <td className="mono fs-14 break" style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                                {r?.ip}
                              </td>
                              <td className="td nowrap">{r?.size}</td>
                              <td className="td" style={{ overflowWrap: 'break-word' }}>
                                {r?.owner}
                              </td>
                              <td className="td" style={{ overflowWrap: 'break-word' }}>
                                {r?.project}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>
                ))}
                {(v.vm as any)?.none ? <p className="m-0 muted">{(v.vm as any)?.none}</p> : null}
                {(v.vm as any)?.more ? (
                  <button type="button" onClick={(v.vm as any)?.showMore} className="btn" style={{ textDecoration: 'none', alignSelf: 'flex-start' }}>
                    {(v.vm as any)?.more}
                  </button>
                ) : null}
              </>
            ) : null}
            {v.pgView ? <div className="min-0">{v.pgBox}</div> : null}
            {v.dnsBox}
            {v.flowView ? (
              <>
                {(v.flows as any)?.none ? <p className="m-0 muted">{(v.flows as any)?.none}</p> : null}
                {(v.flows as any)?.has ? (
                  <>
                    <div className="row wrap bottom" style={{ gap: '12px 28px' }}>
                      {(v.flows as any)?.many ? (
                        <div className="min-0 col gap-6" style={{ flex: '0 1 280px' }}>
                          <label htmlFor="fl-v" className="w-500">
                            VPC
                          </label>
                          <select id="fl-v" value={(v.flows as any)?.vpc} onChange={(v.flows as any)?.onVpc} className="field">
                            {(v.flows as any)?.vpcs?.map((o: any, i: number) => (
                              <option key={i} value={o?.v}>
                                {o?.t}
                              </option>
                            ))}
                          </select>
                        </div>
                      ) : null}
                      <div role="group" aria-labelledby="fl-ns" className="row wrap middle gap-10">
                        <span id="fl-ns" className="w-650">
                          North-south
                        </span>
                        <div className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8' }}>
                          {(v.flows as any)?.ns?.map((f: any, i: number) => (
                            <button
                              key={i}
                              type="button"
                              onClick={f?.pick}
                              aria-pressed={f?.on}
                              style={{
                                minHeight: '44px',
                                padding: '0 16px',
                                border: '0',
                                borderRadius: '10px',
                                color: '#101a3a',
                                background: f?.bg,
                                fontWeight: f?.fw,
                              }}
                            >
                              {f?.name}
                            </button>
                          ))}
                        </div>
                      </div>
                      <div role="group" aria-labelledby="fl-ew" className="row wrap middle gap-10">
                        <span id="fl-ew" className="w-650">
                          East-west
                        </span>
                        <div className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8' }}>
                          {(v.flows as any)?.ew?.map((f: any, i: number) => (
                            <button
                              key={i}
                              type="button"
                              onClick={f?.pick}
                              aria-pressed={f?.on}
                              style={{
                                minHeight: '44px',
                                padding: '0 16px',
                                border: '0',
                                borderRadius: '10px',
                                color: '#101a3a',
                                background: f?.bg,
                                fontWeight: f?.fw,
                              }}
                            >
                              {f?.name}
                            </button>
                          ))}
                        </div>
                      </div>
                    </div>
                    <p role="status" className="m-0 w-500">
                      {(v.flows as any)?.lead}
                    </p>
                    <section aria-label={(v.flows as any)?.name} className="border-box row wrap" style={{ padding: '20px', border: '1px solid #dce1ee', borderRadius: '18px', gap: '20px 32px' }}>
                      <div className="min-0 col gap-12" style={{ flex: '0 1 580px' }}>
                        <div className="row wrap middle gap-10">
                          <h2 className="m-0 w-700" style={{ fontSize: '22px' }}>
                            {(v.flows as any)?.name}
                          </h2>
                          <span
                            style={{
                              padding: '3px 10px',
                              borderRadius: '8px',
                              background: (v.flows as any)?.tagBg,
                              color: (v.flows as any)?.tagFg,
                              fontSize: '14px',
                              fontWeight: '600',
                            }}
                          >
                            {(v.flows as any)?.tag}
                          </span>
                        </div>
                        <div className="fs-14 muted break">{(v.flows as any)?.sub}</div>
                        <div className="scroll-x">
                          <div style={{ position: 'relative', width: '580px', height: '620px' }}>
                            <svg
                              role="img"
                              aria-label="From the upstream router to the external network"
                              width="8"
                              height="48"
                              viewBox="0 0 8 48"
                              preserveAspectRatio="none"
                              style={{
                                position: 'absolute',
                                left: '142px',
                                top: '92px',
                                width: '8px',
                                height: '48px',
                                overflow: 'visible',
                                fill: 'none',
                                stroke: (v.flows as any)?.l?.l4?.k,
                                strokeWidth: (v.flows as any)?.l?.l4?.w,
                                strokeLinecap: 'round',
                              }}
                            >
                              <path d="M 4 0 L 4 48" />
                            </svg>
                            <svg
                              role="img"
                              aria-label="From the external network to NAT or the BGP gateways"
                              width="8"
                              height="48"
                              viewBox="0 0 8 48"
                              preserveAspectRatio="none"
                              style={{
                                position: 'absolute',
                                left: '142px',
                                top: '208px',
                                width: '8px',
                                height: '48px',
                                overflow: 'visible',
                                fill: 'none',
                                stroke: (v.flows as any)?.l?.l3?.k,
                                strokeWidth: (v.flows as any)?.l?.l3?.w,
                                strokeLinecap: 'round',
                              }}
                            >
                              <path d="M 4 0 L 4 48" />
                            </svg>
                            <svg
                              role="img"
                              aria-label="To the VPC router"
                              width="8"
                              height="48"
                              viewBox="0 0 8 48"
                              preserveAspectRatio="none"
                              style={{
                                position: 'absolute',
                                left: '142px',
                                top: '344px',
                                width: '8px',
                                height: '48px',
                                overflow: 'visible',
                                fill: 'none',
                                stroke: (v.flows as any)?.l?.l2?.k,
                                strokeWidth: (v.flows as any)?.l?.l2?.w,
                                strokeLinecap: 'round',
                              }}
                            >
                              <path d="M 4 0 L 4 48" />
                            </svg>
                            <svg
                              role="img"
                              aria-label="From the VPC router to host 1"
                              width="8"
                              height="48"
                              viewBox="0 0 8 48"
                              preserveAspectRatio="none"
                              style={{
                                position: 'absolute',
                                left: '142px',
                                top: '460px',
                                width: '8px',
                                height: '48px',
                                overflow: 'visible',
                                fill: 'none',
                                stroke: (v.flows as any)?.l?.l1?.k,
                                strokeWidth: (v.flows as any)?.l?.l1?.w,
                                strokeLinecap: 'round',
                              }}
                            >
                              <path d="M 4 0 L 4 48" />
                            </svg>
                            <svg
                              role="img"
                              aria-label="Geneve tunnel between host 1 and host 2"
                              width="64"
                              height="8"
                              viewBox="0 0 64 8"
                              preserveAspectRatio="none"
                              style={{
                                position: 'absolute',
                                left: '276px',
                                top: '548px',
                                width: '64px',
                                height: '8px',
                                overflow: 'visible',
                                fill: 'none',
                                stroke: (v.flows as any)?.l?.lg?.k,
                                strokeWidth: (v.flows as any)?.l?.lg?.w,
                                strokeLinecap: 'round',
                              }}
                            >
                              <path d="M 0 4 L 64 4" />
                            </svg>
                            <svg
                              role="img"
                              aria-label="From the external network toward the other VPC"
                              width="176"
                              height="8"
                              viewBox="0 0 176 8"
                              preserveAspectRatio="none"
                              style={{
                                position: 'absolute',
                                left: '276px',
                                top: '170px',
                                width: '176px',
                                height: '8px',
                                overflow: 'visible',
                                fill: 'none',
                                stroke: (v.flows as any)?.l?.lx?.k,
                                strokeWidth: (v.flows as any)?.l?.lx?.w,
                                strokeLinecap: 'round',
                              }}
                            >
                              <path d="M 0 4 L 176 4" />
                            </svg>
                            <svg
                              role="img"
                              aria-label="Down to the other VPC"
                              width="8"
                              height="82"
                              viewBox="0 0 8 82"
                              preserveAspectRatio="none"
                              style={{
                                position: 'absolute',
                                left: '448px',
                                top: '174px',
                                width: '8px',
                                height: '82px',
                                overflow: 'visible',
                                fill: 'none',
                                stroke: (v.flows as any)?.l?.lx?.k,
                                strokeWidth: (v.flows as any)?.l?.lx?.w,
                                strokeLinecap: 'round',
                              }}
                            >
                              <path d="M 4 0 L 4 82" />
                            </svg>
                            <div
                              style={{
                                position: 'absolute',
                                left: '16px',
                                top: '24px',
                                width: '548px',
                                height: '68px',
                                boxSizing: 'border-box',
                                padding: '6px 12px',
                                display: 'flex',
                                alignItems: 'center',
                                fontSize: '14px',
                                lineHeight: '19px',
                                borderRadius: '12px',
                                border: `2px solid ${(v.flows as any)?.c?.up?.k ?? ''}`,
                                background: (v.flows as any)?.c?.up?.f,
                                overflow: 'hidden',
                              }}
                            >
                              <span className="min-0 break">
                                <span className="w-650">
                                  {(v.flows as any)?.c?.up?.n}
                                  {(v.flows as any)?.c?.up?.t}
                                </span>
                                <br />
                                {(v.flows as any)?.c?.up?.s}
                              </span>
                            </div>
                            <div
                              style={{
                                position: 'absolute',
                                left: '16px',
                                top: '140px',
                                width: '260px',
                                height: '68px',
                                boxSizing: 'border-box',
                                padding: '6px 10px',
                                display: 'flex',
                                alignItems: 'center',
                                fontSize: '14px',
                                lineHeight: '19px',
                                borderRadius: '12px',
                                border: `2px solid ${(v.flows as any)?.c?.ext?.k ?? ''}`,
                                background: (v.flows as any)?.c?.ext?.f,
                                overflow: 'hidden',
                              }}
                            >
                              <span className="min-0 break">
                                <span className="w-650">
                                  {(v.flows as any)?.c?.ext?.n}
                                  {(v.flows as any)?.c?.ext?.t}
                                </span>
                                <br />
                                {(v.flows as any)?.c?.ext?.s}
                              </span>
                            </div>
                            <div
                              style={{
                                position: 'absolute',
                                left: '16px',
                                top: '256px',
                                width: '260px',
                                height: '88px',
                                boxSizing: 'border-box',
                                padding: '6px 10px',
                                display: 'flex',
                                alignItems: 'center',
                                fontSize: '14px',
                                lineHeight: '19px',
                                borderRadius: '12px',
                                border: `2px solid ${(v.flows as any)?.c?.mid?.k ?? ''}`,
                                background: (v.flows as any)?.c?.mid?.f,
                                overflow: 'hidden',
                              }}
                            >
                              <span className="min-0 break">
                                <span className="w-650">
                                  {(v.flows as any)?.c?.mid?.n}
                                  {(v.flows as any)?.c?.mid?.t}
                                </span>
                                <br />
                                {(v.flows as any)?.c?.mid?.s}
                              </span>
                            </div>
                            <div
                              style={{
                                position: 'absolute',
                                left: '16px',
                                top: '392px',
                                width: '260px',
                                height: '68px',
                                boxSizing: 'border-box',
                                padding: '6px 10px',
                                display: 'flex',
                                alignItems: 'center',
                                fontSize: '14px',
                                lineHeight: '19px',
                                borderRadius: '12px',
                                border: `2px solid ${(v.flows as any)?.c?.router?.k ?? ''}`,
                                background: (v.flows as any)?.c?.router?.f,
                                overflow: 'hidden',
                              }}
                            >
                              <span className="min-0 break">
                                <span className="w-650">
                                  {(v.flows as any)?.c?.router?.n}
                                  {(v.flows as any)?.c?.router?.t}
                                </span>
                                <br />
                                {(v.flows as any)?.c?.router?.s}
                              </span>
                            </div>
                            <div
                              style={{
                                position: 'absolute',
                                left: '16px',
                                top: '508px',
                                width: '260px',
                                height: '88px',
                                boxSizing: 'border-box',
                                padding: '6px 10px',
                                display: 'flex',
                                alignItems: 'center',
                                fontSize: '14px',
                                lineHeight: '19px',
                                borderRadius: '12px',
                                border: `2px solid ${(v.flows as any)?.c?.hostA?.k ?? ''}`,
                                background: (v.flows as any)?.c?.hostA?.f,
                                overflow: 'hidden',
                              }}
                            >
                              <span className="min-0 break">
                                <span className="w-650">
                                  {(v.flows as any)?.c?.hostA?.n}
                                  {(v.flows as any)?.c?.hostA?.t}
                                </span>
                                <br />
                                {(v.flows as any)?.c?.hostA?.s}
                              </span>
                            </div>
                            <div
                              style={{
                                position: 'absolute',
                                left: '340px',
                                top: '508px',
                                width: '224px',
                                height: '88px',
                                boxSizing: 'border-box',
                                padding: '6px 10px',
                                display: 'flex',
                                alignItems: 'center',
                                fontSize: '14px',
                                lineHeight: '19px',
                                borderRadius: '12px',
                                border: `2px solid ${(v.flows as any)?.c?.hostB?.k ?? ''}`,
                                background: (v.flows as any)?.c?.hostB?.f,
                                overflow: 'hidden',
                              }}
                            >
                              <span className="min-0 break">
                                <span className="w-650">
                                  {(v.flows as any)?.c?.hostB?.n}
                                  {(v.flows as any)?.c?.hostB?.t}
                                </span>
                                <br />
                                {(v.flows as any)?.c?.hostB?.s}
                              </span>
                            </div>
                            <div
                              style={{
                                position: 'absolute',
                                left: '340px',
                                top: '256px',
                                width: '224px',
                                height: '88px',
                                boxSizing: 'border-box',
                                padding: '6px 10px',
                                display: 'flex',
                                alignItems: 'center',
                                fontSize: '14px',
                                lineHeight: '19px',
                                borderRadius: '12px',
                                border: `2px solid ${(v.flows as any)?.c?.other?.k ?? ''}`,
                                background: (v.flows as any)?.c?.other?.f,
                                overflow: 'hidden',
                              }}
                            >
                              <span className="min-0 break">
                                <span className="w-650">
                                  {(v.flows as any)?.c?.other?.n}
                                  {(v.flows as any)?.c?.other?.t}
                                </span>
                                <br />
                                {(v.flows as any)?.c?.other?.s}
                              </span>
                            </div>
                            <div
                              className="muted"
                              style={{
                                position: 'absolute',
                                left: '276px',
                                top: '528px',
                                width: '64px',
                                textAlign: 'center',
                                fontSize: '13px',
                                lineHeight: '16px',
                              }}
                            >
                              Geneve
                            </div>
                            <p className="m-0 fs-14 muted" style={{ position: 'absolute', left: '340px', top: '368px', width: '224px', lineHeight: '20px' }}>
                              {(v.flows as any)?.side}
                            </p>
                          </div>
                        </div>
                      </div>
                      <div className="min-0 col gap-14" style={{ flex: '1 1 320px' }}>
                        <ol className="m-0 col gap-12" style={{ listStyle: 'none', padding: '0' }}>
                          {(v.flows as any)?.steps?.map((s: any, i: number) => (
                            <li key={i} className="row gap-12 top">
                              <span className="fixed-size row middle centered w-700 fs-14" style={{ width: '28px', height: '28px', borderRadius: '999px', background: '#2346e8', color: '#ffffff' }}>
                                {s?.n}
                              </span>
                              <div className="min-0 col gap-4">
                                <span>{s?.t}</span>
                                {s?.p ? (
                                  <span className="mono break" style={{ alignSelf: 'flex-start', padding: '2px 8px', borderRadius: '6px', background: '#eef1f8', fontSize: '13px' }}>
                                    {s?.p}
                                  </span>
                                ) : null}
                              </div>
                            </li>
                          ))}
                        </ol>
                        <p className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#eef1f8' }}>
                          {(v.flows as any)?.note}
                        </p>
                      </div>
                    </section>
                    <section aria-labelledby="fl-diff" className="col gap-10">
                      <h2 id="fl-diff" className="m-0 w-650" style={{ fontSize: '19px' }}>
                        NAT or No NAT: the difference
                      </h2>
                      <div className="scroll-x">
                        <table className="t left" style={{ width: '100%', minWidth: '760px', border: '1px solid #dce1ee', borderRadius: '14px' }}>
                          <thead>
                            <tr>
                              <th scope="col" className="fs-14 w-600 muted" style={{ width: '24%', padding: '12px 14px', background: '#f6f8fd', borderBottom: '1px solid #dce1ee' }}>
                                <br />
                              </th>
                              <th scope="col" className="fs-14 w-600 muted" style={{ width: '38%', padding: '12px 14px', background: '#f6f8fd', borderBottom: '1px solid #dce1ee' }}>
                                NAT
                              </th>
                              <th scope="col" className="fs-14 w-600 muted" style={{ width: '38%', padding: '12px 14px', background: '#f6f8fd', borderBottom: '1px solid #dce1ee' }}>
                                No NAT, with BGP
                              </th>
                            </tr>
                          </thead>
                          <tbody>
                            {(v.flows as any)?.diff?.map((d: any, i: number) => (
                              <tr key={i}>
                                <th scope="row" className="fs-15 w-600" style={{ padding: '12px 14px', borderBottom: '1px solid #dce1ee' }}>
                                  {d?.a}
                                </th>
                                <td className="fs-15" style={{ padding: '12px 14px', borderBottom: '1px solid #dce1ee' }}>
                                  {d?.b}
                                </td>
                                <td className="fs-15" style={{ padding: '12px 14px', borderBottom: '1px solid #dce1ee' }}>
                                  {d?.c}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  </>
                ) : null}
                {(v.flows as any)?.admin ? (
                  <label className="option" style={{ alignSelf: 'flex-start' }}>
                    <input type="checkbox" checked={(v.flows as any)?.users} onChange={(v.flows as any)?.onUsers} className="check" />
                    Users see VPC traffic in Network (read only)
                  </label>
                ) : null}
              </>
            ) : null}
          </section>
        ) : null}
        {v.detail ? (
          <>
            <section aria-label="Subnet" className="min-0 border-box col gap-20" style={{ flex: '999 1 520px', padding: '24px 28px 36px' }}>
              <div className="row wrap middle gap-8">
                <button
                  type="button"
                  onClick={v.back}
                  className="row middle gap-8 accent w-600"
                  style={{ minHeight: '44px', padding: '0 12px 0 0', border: '0', borderRadius: '10px', background: 'transparent' }}
                >
                  <Icon name="arrow-left" />
                  All subnets
                </button>
                <span className="grow" />
                {v.manage ? (
                  <a onClick={v.edit} href={v.editHref} className="btn">
                    Edit this subnet
                  </a>
                ) : null}
              </div>
              <div>
                <h1 className="h1">{v.name}</h1>
                <div className="mono" style={{ fontSize: '17px', marginTop: '4px' }}>
                  {v.cidr}
                </div>
                <p className="m-0 muted" style={{ marginTop: '4px' }}>
                  {v.rights}
                </p>
              </div>
              {v.bigNet ? (
                <div className="col gap-6" style={{ maxWidth: '360px' }}>
                  <label htmlFor="blk" className="w-500">
                    Part of the subnet
                  </label>
                  <select id="blk" value={v.blk} onChange={v.onBlk} className="field">
                    {v.blocks?.map((b, i) => (
                      <option key={i} value={b?.id}>
                        {b?.name}
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}
              <div className="scroll-x" style={{ padding: '3px' }}>
                <div role="group" aria-label="Address map" style={{ display: 'grid', gridTemplateColumns: 'repeat(32, minmax(0, 1fr))', gap: '3px', minWidth: '480px' }}>
                  {v.cells?.map((c, i) => (
                    <button
                      key={i}
                      type="button"
                      tabIndex={'-1' as any}
                      onClick={c?.pick}
                      aria-label={c?.label}
                      title={c?.label}
                      style={{
                        transition: 'none',
                        height: '22px',
                        padding: '0',
                        boxSizing: 'border-box',
                        border: `1px solid ${c?.bd ?? ''}`,
                        borderRadius: '4px',
                        background: c?.bg,
                        outline: c?.ol,
                        outlineOffset: '1px',
                      }}
                    />
                  ))}
                </div>
              </div>
              <div className="row wrap fs-15" style={{ gap: '8px 20px' }}>
                {v.legend?.map((l, i) => (
                  <span key={i} className="row middle gap-8">
                    <span
                      aria-hidden="true"
                      style={{
                        width: '16px',
                        height: '16px',
                        boxSizing: 'border-box',
                        borderRadius: '4px',
                        border: `1px solid ${l?.bd ?? ''}`,
                        background: l?.bg,
                      }}
                    />
                    {l?.t}
                  </span>
                ))}
              </div>
              <section aria-label="Scan" className="col gap-14" style={{ borderTop: '1px solid #dce1ee', borderBottom: '1px solid #dce1ee', padding: '24px 0' }}>
                <div className="row wrap middle gap-12">
                  <div style={{ flex: '1 1 260px' }}>
                    <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                      Scan
                    </h3>
                    <p className="m-0 muted fs-15">{v.sc?.last}</p>
                  </div>
                  {v.sc?.canScan ? (
                    <button type="button" onClick={v.sc?.go} disabled={v.sc?.cant} className="btn main" style={{ textDecoration: 'none' }}>
                      {v.sc?.label}
                    </button>
                  ) : null}
                </div>
                {v.sc?.canScan ? (
                  <div role="group" aria-label="What to look for" className="col gap-4">
                    <label htmlFor="scping" className="option">
                      <input id="scping" type="checkbox" checked={v.sc?.ping} onChange={v.sc?.onPing} className="check" />
                      Ping (ICMP)
                    </label>
                    {v.sc?.families?.map((f, i) => (
                      <div key={i} className="row wrap middle" style={{ gap: '8px 12px' }}>
                        <label htmlFor={f?.fid} className="row middle gap-10 w-500" style={{ minHeight: '40px', minWidth: '150px' }}>
                          <input id={f?.fid} type="checkbox" checked={f?.on} onChange={f?.flip} className="check" />
                          {f?.name}
                        </label>
                        {v.sc?.editPorts ? (
                          <div className="min-0" style={{ flex: '1 1 300px' }}>
                            {f?.ports}
                          </div>
                        ) : null}
                        {v.sc?.showPorts ? (
                          <span className="mono muted break" style={{ fontSize: '13px' }}>
                            {f?.names}
                          </span>
                        ) : null}
                      </div>
                    ))}
                    {v.sc?.editPorts ? (
                      <div className="row wrap middle" style={{ gap: '8px 12px' }}>
                        <span className="fs-14 muted">One port in each box. They are the same for every subnet.</span>
                        <button type="button" onClick={v.sc?.savePorts} disabled={v.sc?.samePorts} className="btn" style={{ textDecoration: 'none' }}>
                          Save the ports
                        </button>
                      </div>
                    ) : null}
                  </div>
                ) : null}
                {v.sc?.noPing ? (
                  <div className="row gap-12" style={{ padding: '12px 16px', borderRadius: '12px', background: '#fff1cc', color: '#6b4100' }}>
                    <Icon name="warning" />
                    <div className="min-0 break">Ping is not allowed on this server, so only the ports were tried. See the guide, step 1.2.</div>
                  </div>
                ) : null}
                {v.sc?.running ? (
                  <div role="status" className="col gap-6">
                    <div style={{ height: '8px', borderRadius: '4px', background: '#eef1f8' }}>
                      <div style={{ height: '8px', borderRadius: '4px', width: v.sc?.pct, background: '#2346e8' }} />
                    </div>
                    <span className="fs-14 muted">{v.sc?.progress}</span>
                  </div>
                ) : null}
                {v.mk?.can ? (
                  <div className="row wrap gap-8 middle">
                    <button type="button" onClick={v.mk?.toggle} aria-expanded={v.mk?.on} className="btn" style={{ textDecoration: 'none' }}>
                      <Icon name="cluster" />
                      {v.mk?.label}
                    </button>
                    <span className="fs-14 muted">{v.mk?.hint}</span>
                  </div>
                ) : null}
                {v.mk?.on ? (
                  <div role="group" aria-label="Make a cluster" className="col gap-14" style={{ padding: '16px', borderRadius: '14px', background: '#eef1f8' }}>
                    <div className="row wrap gap-12">
                      <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                        <label htmlFor="mk-p" className="w-500">
                          Platform
                        </label>
                        <select id="mk-p" value={v.mk?.plat} onChange={v.mk?.onPlat} className="field">
                          {v.mk?.plats?.map((o, i) => (
                            <option key={i} value={o?.v}>
                              {o?.t}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '2 1 280px' }}>
                        <label htmlFor="mk-q" className="w-500">
                          Show only
                        </label>
                        <input
                          id="mk-q"
                          type="search"
                          autoComplete="off"
                          value={v.mk?.q}
                          onChange={v.mk?.onQ}
                          placeholder="A name, such as ahv-dr, or addresses, such as 192.168.1.110-130"
                          aria-describedby="mk-qh"
                          className="field"
                        />
                        <span id="mk-qh" className="fs-14 muted">
                          {v.mk?.shown}
                        </span>
                      </div>
                    </div>
                    {v.mk?.hasUsed ? (
                      <label className="row gap-10 middle" style={{ minHeight: '32px' }}>
                        <input type="checkbox" checked={v.mk?.showUsed} onChange={v.mk?.onShowUsed} style={{ width: '18px', height: '18px', accentColor: '#2346e8' }} />
                        {v.mk?.usedLabel}
                      </label>
                    ) : null}
                    {v.mk?.hasUsed ? (
                      <label className="row gap-10 middle" style={{ minHeight: '32px' }}>
                        <input type="checkbox" checked={v.mk?.replace} onChange={v.mk?.onReplace} style={{ width: '18px', height: '18px', accentColor: '#2346e8' }} />
                        {v.mk?.replaceLabel}
                      </label>
                    ) : null}
                    {v.mk?.replaceNote ? (
                      <p role="status" className="m-0 fs-15" style={{ padding: '10px 14px', borderRadius: '12px', background: '#fff1cc', color: '#4a2f00' }}>
                        {v.mk?.replaceNote}
                      </p>
                    ) : null}
                    <p className="m-0 fs-15 ink">{v.mk?.help}</p>
                    <div className="row wrap gap-8 middle">
                      <button type="button" onClick={v.mk?.guess} className="btn" style={{ textDecoration: 'none' }}>
                        Guess from the names
                      </button>
                      <button type="button" onClick={v.mk?.clear} disabled={v.mk?.none} className="btn" style={{ textDecoration: 'none' }}>
                        Clear
                      </button>
                    </div>
                    <div role="status" className="row wrap gap-12 middle" style={{ padding: '12px 14px', borderRadius: '12px', background: '#ffffff', border: '1px solid #dce1ee' }}>
                      <span className="w-600" style={{ flex: '1 1 260px' }}>
                        {v.mk?.summary}
                      </span>
                      <button type="button" onClick={v.mk?.cancel} className="btn" style={{ textDecoration: 'none' }}>
                        Cancel
                      </button>
                      <button type="button" onClick={v.mk?.open} disabled={v.mk?.cant} className="btn main" style={{ textDecoration: 'none' }}>
                        Open in New cluster
                      </button>
                    </div>
                    {v.mk?.problem ? <p className="m-0 bad fs-15">{v.mk?.problem}</p> : null}
                  </div>
                ) : null}
                {v.sc?.hasResults ? (
                  <div className="scroll-x">
                    <table className="t left" style={{ width: '100%', minWidth: '640px' }}>
                      <thead>
                        <tr>
                          <th scope="col" className="th" style={{ width: '24%' }}>
                            Address
                          </th>
                          <th scope="col" className="th" style={{ width: '30%' }}>
                            Found
                          </th>
                          <th scope="col" className="th" style={{ width: '28%' }}>
                            In IT Factory
                          </th>
                          {v.mk?.on ? (
                            <th scope="col" className="th">
                              In the cluster
                            </th>
                          ) : null}
                          <th scope="col" className="th" style={{ width: '18%' }}>
                            <br />
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {v.sc?.results?.map((r: any, i) => (
                          <tr key={i}>
                            <td className="td">
                              <div className="mono">{r?.ip}</div>
                              <div className="muted break" style={{ fontSize: '13px' }}>
                                {r?.name}
                              </div>
                              {r?.dnsNote ? (
                                <div className="break" style={{ fontSize: '13px', color: '#8a4b00' }}>
                                  {r?.dnsNote}
                                </div>
                              ) : null}
                            </td>
                            <td className="td break">{r?.found}</td>
                            <td className="td break">
                              <span style={{ color: r?.color, fontWeight: '500' }}>{r?.inSb}</span>
                            </td>
                            {v.mk?.on ? (
                              <td className="td">
                                <select
                                  value={r?.mk}
                                  onChange={r?.onMk}
                                  disabled={r?.mkOff}
                                  aria-label={r?.mkAl}
                                  style={{
                                    width: '100%',
                                    minHeight: '46px',
                                    boxSizing: 'border-box',
                                    padding: '0 14px',
                                    font: 'inherit',
                                    color: '#101a3a',
                                    border: '1px solid #8a94b3',
                                    borderRadius: '12px',
                                    minWidth: '170px',
                                    background: r?.mkBg,
                                  }}
                                >
                                  {v.mk?.opts?.map((o, i) => (
                                    <option key={i} value={o?.v}>
                                      {o?.t}
                                    </option>
                                  ))}
                                </select>
                              </td>
                            ) : null}
                            <td className="td right">
                              {r?.can ? (
                                <button type="button" onClick={r?.go} aria-label={r?.al} className="btn" style={{ textDecoration: 'none' }}>
                                  {r?.label}
                                </button>
                              ) : null}
                              {r?.note ? <span className="fs-14 muted">{r?.note}</span> : null}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : null}
                {v.sc?.empty ? <p className="m-0 muted">{v.sc?.empty}</p> : null}
              </section>
              <div role="group" aria-label="Show" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
                {v.views?.map((e, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={e?.pick}
                    aria-pressed={e?.on}
                    style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#101a3a', background: e?.bg, fontWeight: e?.fw }}
                  >
                    {e?.name}
                  </button>
                ))}
              </div>
              {v.hasRows ? (
                <div className="scroll-x">
                  <table className="t left" style={{ width: '100%', minWidth: '600px' }}>
                    <thead>
                      <tr>
                        <th scope="col" className="th" style={{ width: '24%' }}>
                          IP address
                        </th>
                        <th scope="col" className="th" style={{ width: '34%' }}>
                          Name
                        </th>
                        <th scope="col" className="th" style={{ width: '22%' }}>
                          Function
                        </th>
                        <th scope="col" className="th" style={{ width: '20%' }}>
                          Taken by
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {v.rows?.map((r, i) => (
                        <tr key={i}>
                          <th scope="row" style={{ padding: '2px 12px', fontWeight: '400', borderBottom: '1px solid #dce1ee', background: r?.bg }}>
                            <button
                              type="button"
                              onClick={r?.pick}
                              aria-pressed={r?.on}
                              className="accent mono fs-15 left"
                              style={{ width: '100%', minHeight: '46px', padding: '0', border: '0', borderRadius: '8px', background: 'transparent' }}
                            >
                              {r?.ip}
                            </button>
                          </th>
                          <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '15px', overflowWrap: 'anywhere', background: r?.bg }}>{r?.name}</td>
                          <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '15px', background: r?.bg }}>
                            {r?.fn}
                            {r?.vm ? (
                              <>
                                {' '}
                                <button
                                  type="button"
                                  onClick={r?.openVm}
                                  aria-label={r?.vmAria}
                                  aria-haspopup="dialog"
                                  className="accent w-600"
                                  style={{
                                    marginLeft: '6px',
                                    minHeight: '32px',
                                    padding: '0 10px',
                                    border: '1px solid #2346e8',
                                    borderRadius: '10px',
                                    background: '#ffffff',
                                  }}
                                >
                                  VM page
                                </button>
                              </>
                            ) : null}
                          </td>
                          <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee', fontSize: '15px', background: r?.bg }}>{r?.owner}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
              {v.noRows ? <p className="m-0 muted">{v.emptyText}</p> : null}
            </section>
            <aside aria-label="Address" className="min-0 border-box col gap-24" style={{ flex: '1 1 400px', background: '#f7f9fe', borderLeft: '1px solid #dce1ee', padding: '36px 28px' }}>
              <div className="row wrap bottom gap-8">
                <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                  <label htmlFor="nip" className="w-500">
                    IP address
                  </label>
                  <input id="nip" type="text" value={v.typed} onChange={v.onTyped} className="field fs-14 mono" />
                </div>
                <button type="button" onClick={v.nextFree} className="btn" style={{ textDecoration: 'none' }}>
                  Next free
                </button>
              </div>
              {v.typedErr ? (
                <p role="alert" className="m-0 bad-user fs-15">
                  {v.typedErr}
                </p>
              ) : null}
              {v.picked ? (
                <div>
                  <h2 className="m-0 mono" style={{ fontSize: '24px', lineHeight: '1.2', letterSpacing: '-0.03em' }}>
                    {v.ip}
                  </h2>
                  <p className="m-0 muted" style={{ marginTop: '4px' }}>
                    {v.state}
                  </p>
                </div>
              ) : null}
              {v.form ? (
                <>
                  <fieldset className="group col gap-6">
                    <legend className="w-600" style={{ marginBottom: '6px' }}>
                      What is this address?
                    </legend>
                    <label htmlFor="akh" className="row middle gap-10">
                      <input id="akh" type="radio" name="akind" checked={v.isHost} onChange={v.pickHost} className="check" />A host: a server, a VM, an appliance
                    </label>
                    <label htmlFor="akn" className="row middle gap-10">
                      <input id="akn" type="radio" name="akind" checked={v.isNet} onChange={v.pickNet} className="check" />A network address: a gateway, switch administration, BGP… (no name needed)
                    </label>
                  </fieldset>
                  {v.isNet ? (
                    <div className="col gap-6">
                      <label htmlFor="ank" className="w-500">
                        Kind
                      </label>
                      <select id="ank" value={v.netKind} onChange={v.onNetKind} className="field">
                        {v.netKinds?.map((o, i) => (
                          <option key={i} value={o?.v}>
                            {o?.t}
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : null}
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="afq" className="w-500">
                      FQDN{v.nameOpt}
                    </label>
                    <input id="afq" type="text" value={v.fqdn} onChange={v.onFq} className="field fs-14 mono" />
                  </div>
                  {v.fqErr ? (
                    <p role="alert" className="m-0 bad-user fs-15">
                      {v.fqErr}
                    </p>
                  ) : null}
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="aho" className="w-500">
                      Hostname{v.nameOpt}
                    </label>
                    <input id="aho" type="text" value={v.host} onChange={v.onHo} className="field fs-14 mono" />
                  </div>
                  {v.hoErr ? (
                    <p role="alert" className="m-0 bad-user fs-15">
                      {v.hoErr}
                    </p>
                  ) : null}
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="afn" className="w-500">
                      Function
                    </label>
                    <input id="afn" type="text" value={v.fn} onChange={v.onFn} className="field" />
                    <span className="fs-14 muted">{v.fnHelp}</span>
                  </div>
                  {v.pickOwner ? (
                    <div className="col gap-6">
                      <label htmlFor="aow" className="w-500">
                        Belongs to
                      </label>
                      <select id="aow" value={v.owner} onChange={v.onOw} className="field">
                        {v.people?.map((p, i) => (
                          <option key={i} value={p}>
                            {p}
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : null}
                  <div className="row wrap middle gap-8">
                    <button type="button" onClick={v.save} disabled={v.cantSave} className="btn main" style={{ textDecoration: 'none' }}>
                      {v.saveLabel}
                    </button>
                    {v.exists ? (
                      <button
                        type="button"
                        onClick={v.release}
                        className="inline-row middle centered gap-8 w-600 border-box bad-user"
                        style={{
                          minHeight: '46px',
                          padding: '0 20px',
                          borderRadius: '12px',
                          textDecoration: 'none',
                          border: '1px solid #e6bdb9',
                          background: '#ffffff',
                        }}
                      >
                        {v.relLabel}
                      </button>
                    ) : null}
                  </div>
                </>
              ) : null}
              {v.facts ? (
                <>
                  {v.factList?.map((f, i) => (
                    <div key={i}>
                      <div className="w-500">{f?.t}</div>
                      <div className="break">{f?.v}</div>
                    </div>
                  ))}
                </>
              ) : null}
              <div className="col gap-14" style={{ borderTop: '1px solid #dce1ee', paddingTop: '24px' }}>
                <h3 className="m-0 w-600" style={{ fontSize: '16px' }}>
                  About this subnet
                </h3>
                {v.about?.map((f, i) => (
                  <div key={i}>
                    <div className="fs-14 muted">{f?.t}</div>
                    <div className="pre-line break">{f?.v}</div>
                  </div>
                ))}
              </div>
            </aside>
          </>
        ) : null}
      </div>
      {v.as?.open ? (
        <div onClick={v.as?.outside as any} className="row middle centered" style={{ position: 'fixed', inset: '0', zIndex: '20', padding: '16px', background: 'rgba(16, 26, 58, 0.45)' }}>
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="as-t"
            onKeyDown={v.as?.key}
            className="border-box ink col gap-16"
            style={{
              width: 'min(560px, 100%)',
              maxHeight: 'calc(100vh - 32px)',
              overflow: 'auto',
              padding: '24px',
              borderRadius: '20px',
              background: '#ffffff',
              boxShadow: '0 20px 60px rgba(16, 26, 58, 0.35)',
            }}
          >
            <h2 id="as-t" className="m-0 w-700" style={{ fontSize: '22px', lineHeight: '1.25' }}>
              {'Add '}
              {v.as?.ip}
              {' to Environments'}
            </h2>
            <p className="m-0 muted fs-15">
              {'The scan found: '}
              {v.as?.found}.
            </p>
            <div className="col gap-6 min-0">
              <label htmlFor="as-f" className="w-500">
                Full name (FQDN)
              </label>
              <input
                id="as-f"
                type="text"
                autoFocus
                value={v.as?.f}
                onChange={v.as?.onF}
                placeholder="nas01.myhomelab.local"
                className="border-box same-font ink"
                style={{ width: '100%', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #8f9bbd', borderRadius: '12px' }}
              />
              {v.as?.fErr ? (
                <span role="alert" className="bad fs-15">
                  {v.as?.fErr}
                </span>
              ) : null}
              {v.as?.noDns ? <span className="fs-14 muted">The DNS has no name for this address. Type the name you want, and add it to the DNS too.</span> : null}
            </div>
            <div className="row wrap gap-12">
              <div className="col gap-6 min-0" style={{ flex: '1 1 160px' }}>
                <label htmlFor="as-ip" className="w-500">
                  IP address
                </label>
                <input
                  id="as-ip"
                  type="text"
                  value={v.as?.ip}
                  readOnly
                  className="border-box same-font ink mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 14px', border: '1px solid #8f9bbd', borderRadius: '12px', background: '#eef1f8' }}
                />
              </div>
              <div className="col gap-6 min-0" style={{ flex: '1 1 160px' }}>
                <label htmlFor="as-env" className="w-500">
                  Environment
                </label>
                <select
                  id="as-env"
                  value={v.as?.env}
                  onChange={v.as?.onEnv}
                  className="border-box same-font ink"
                  style={{ width: '100%', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #8f9bbd', borderRadius: '12px' }}
                >
                  {v.as?.envs?.map((o, i) => (
                    <option key={i} value={o}>
                      {o}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="col gap-6 min-0">
              <span id="as-cl" className="w-500">
                Categories
              </span>
              <div role="group" aria-labelledby="as-cl" className="row wrap gap-8">
                {v.as?.cats?.map((c: any, i: number) => (
                  <span key={i} className="inline-row middle gap-4 w-600" style={{ minHeight: '40px', padding: '0 4px 0 14px', borderRadius: '12px', background: '#e3e9ff' }}>
                    {c?.name}
                    <button
                      type="button"
                      aria-label={c?.label}
                      onClick={c?.remove}
                      className="accent"
                      style={{ width: '36px', height: '36px', border: '0', borderRadius: '10px', background: 'transparent', fontSize: '20px' }}
                    >
                      ×
                    </button>
                  </span>
                ))}
                <button
                  type="button"
                  aria-expanded={v.as?.catOpen}
                  onClick={v.as?.toggleCat}
                  className="inline-row middle gap-8 w-600 border-box accent"
                  style={{ minHeight: '40px', padding: '0 14px', borderRadius: '12px', border: '1px dashed #2346e8', background: '#ffffff' }}
                >
                  <Icon name="plus" size={18} />
                  Add a category
                </button>
              </div>
              {v.as?.catOpen ? <>{v.as?.menu}</> : null}
              {v.as?.guessed ? <span className="fs-14 muted">{v.as?.guessed}</span> : null}
            </div>
            <label htmlFor="as-take" className="row top gap-12" style={{ padding: '12px 14px', borderRadius: '12px', background: '#eef1f8' }}>
              <input
                id="as-take"
                type="checkbox"
                checked={v.as?.take}
                onChange={v.as?.onTake}
                className="fixed-size"
                style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2346e8' }}
              />
              <span>
                {'Also take '}
                {v.as?.ip}
                {' in '}
                {v.as?.subnet}, so nobody else gets it<span className="block fs-14 muted">Taken by you, with its categories as the function.</span>
              </span>
            </label>
            <div className="row wrap gap-8" style={{ justifyContent: 'flex-end' }}>
              <button type="button" onClick={v.as?.cancel} className="btn">
                Cancel
              </button>
              <button type="button" onClick={v.as?.save} disabled={v.as?.cant} className="btn main">
                Add to Environments
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </Shell>
  );
}
