import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act } from '../core/api';
import { MODES, NX_MODES, brOf, nxMode, portAt } from '../core/clusters';
import { byName } from '../core/comps';
import { cidrOf, ip2n, isV4 } from '../core/nets';
import { Base } from '../core/page';
import { compHref, go } from '../core/router';
import { S, nOf, readOnly, roToast, uniq } from '../core/state';
import type { StateNet, StateNic } from '../core/answers';
import type { ChangeEvent } from 'react';

export interface ClusterNetLayoutRow {
  name: string;
  use: string;
  mode: string;
  stop: boolean | undefined;
  bond: string;
  nics: { nic: string; sw: string }[];
}
export interface ClusterNetState {
  layout?: ClusterNetLayoutRow[];
  ports?: { [k: string]: { [k: string]: string } };
  cvl?: any;
  busy?: boolean;
}

export const NX_MODE_HELP = {
  'active-backup': 'One NIC carries everything; another takes over when it fails. Nothing to set on the switches.',
  'balance-slb': 'Each VM NIC goes out on one uplink, spread across them; a VM with several NICs uses several uplinks. Nothing to set on the switches; take care with multicast.',
  'balance-tcp with LACP': 'Each TCP session goes out on any uplink: one VM NIC can use them all. The switches need LACP on one port-channel, and two switches must run as one MLAG pair.',
};

// ---------- the network of the nodes of a cluster: one layout for every node, then the ports of each; one layout for every CVM. PC page, no phone layout.
export class ClusterNet extends Base<ClusterNetState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const c = S.elements.find((x) => x.id === S.netOf);
    (this as any).c = c || null;
    if (!c || S.role !== 'Admin') setTimeout(() => go(c ? 'CompPage' : 'CompAdmin'));
    const parts = c ? S.elements.filter((x) => x.part === c.id) : [],
      nodes = parts.filter((x) => (x.net || []).length).sort(byName),
      cvms = parts.filter((x) => x.kind === 'CVM').sort(byName);
    (this as any).nodes = nodes;
    (this as any).cvms = cvms.map((x) => ({ x, host: nodes.find((n) => (x.deps || []).some((d) => d.id === n.id)) || null }));
    const base = nodes[0] ? nodes[0].net : [],
      key = (v: StateNet, n: StateNic) => v.name + '|' + n.nic;
    const NX = !!c && (c.kind === 'AHV cluster' || (c.meta as any)?.platform === 'nutanix');
    (this as any).nx = NX;
    const layout = base.map((v) => ({
      name: v.name,
      use: v.use || '',
      mode: NX ? nxMode(v.mode) : v.mode,
      stop: v.stop,
      bond: v.bond || '',
      nics: v.nics.map((n) => ({ nic: n.nic, sw: n.sw })),
    }));
    const ports = Object.fromEntries(nodes.map((x) => [x.id, Object.fromEntries(x.net.flatMap((v) => v.nics.map((n) => [key(v, n), n.port || ''])))]));
    const subOf = (ip: string) =>
      S.subnets.find((s) => {
        const q = cidrOf(s.cidr);
        return q && isV4(ip) && ip2n(ip) >= q.lo && ip2n(ip) <= q.hi;
      });
    const c0 = (this as any).cvms[0],
      roleOf = (x: any, ip: string, i: any) => x.roles?.[ip] || (i === 0 ? 'CVM' : 'Backplane');
    const guessVs = (back: boolean) => (layout.find((v) => back && /backplane/i.test(v.use)) || layout.find((v) => /cvm|management/i.test(v.use)) || layout[0])?.name || '';
    const cvl = c0
      ? c0.x.meta?.vnics
        ? c0.x.meta.vnics.map((v: any) => ({ nic: v.nic, role: v.role, subnet: v.subnet, vs: v.vs }))
        : c0.x.ips.map((ip: string, i: number) => {
            const role = roleOf(c0.x, ip, i),
              back = /backplane/i.test(role);
            return { nic: back ? 'eth2' : 'eth' + i, role, subnet: subOf(ip)?.id || '', vs: guessVs(back) };
          })
      : [];
    // where the nodes differ today from the first one
    const sig = (net: StateNet[]) => JSON.stringify(net.map((v) => [v.name, v.mode, v.nics.map((n) => [n.nic, n.sw])]));
    (this as any).diffs = nodes
      .slice(1)
      .filter((x) => sig(x.net) !== sig(base))
      .map((x) => x.name + ' differs from ' + nodes[0].name + ': ' + x.net.map((v) => v.name + ' ' + v.mode + ' (' + v.nics.map((n) => n.nic).join(', ') + ')').join('; '));
    (this as any).first = { layout: JSON.parse(JSON.stringify(layout)), ports: JSON.parse(JSON.stringify(ports)), cvl: JSON.parse(JSON.stringify(cvl)) };
    this.state = { layout, ports, cvl };
  }
  renderVals() {
    const c = (this as any).c;
    if (!c) return { name: '', layout: [], cols: [], prows: [], modes: [], switches: [], cv: { on: false } };
    const s = this.state,
      nodes = (this as any).nodes,
      ids = new Set(nodes.map((x: any) => x.id)),
      name = (id: string) => S.elements.find((x) => x.id === id)?.name || '',
      key = (v: any, n: any) => v.name + '|' + n.nic;
    const switches = S.elements
      .filter((x) => /switch|network|router|fabric/i.test(x.kind) && !ids.has(x.id))
      .sort(byName)
      .map((x) => ({ id: x.id, name: x.name }));
    const L = s.layout,
      setL = (f: any) => this.setState((z: any) => ({ layout: f(JSON.parse(JSON.stringify(z.layout))) }));
    const layout = L!.map((v: any, j: number) => {
      const sws = uniq(v.nics.map((n: any) => n.sw).filter(Boolean));
      return {
        al: 'vswitch ' + v.name,
        name: v.name,
        onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setL((l: any) => {
            l[j].name = e.target.value.trim().slice(0, 20);
            return l;
          }),
        use: v.use,
        onUse: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setL((l: any) => {
            l[j].use = e.target.value.slice(0, 60);
            return l;
          }),
        mode: v.mode,
        onMode: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
          setL((l: any) => {
            l[j].mode = e.target.value;
            return l;
          }),
        ovs: (this as any).nx ? 'OVS bridge ' + brOf(v.name) + ', its uplink bond ' + brOf(v.name) + '-up' : '',
        modeHelp: (this as any).nx ? (NX_MODE_HELP as any)[v.mode] || '' : '',
        remove: () => setL((l: any) => l.filter((_: any, a: number) => a !== j)),
        addNic: () =>
          setL((l: any) => {
            const all = l.flatMap((w: any) => w.nics.map((n: any) => n.nic));
            let i = 0;
            while (all.includes('eth' + i)) i++;
            l[j].nics.push({ nic: 'eth' + i, sw: '' });
            return l;
          }),
        note:
          /LACP/.test(v.mode) && sws.length > 1
            ? 'LACP across ' + sws.map(name as any).join(' and ') + ': they must run as one MLAG pair (Arista MLAG, Cisco vPC), with the same port-channel on both.'
            : sws.length === 1 && v.nics.length > 1
              ? 'Every NIC goes to ' + name(sws[0] as any) + ': that switch is a single point of failure.'
              : v.nics.length === 1
                ? 'A single NIC: ' + v.name + ' stops when its port or switch fails.'
                : '',
        nics: v.nics.map((n: any, q: string) => ({
          nic: n.nic,
          nicAl: 'NIC ' + (q + 1) + ' of ' + v.name + ' on every node',
          onNic: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setL((l: any) => {
              l[j].nics[q].nic = e.target.value.trim().slice(0, 20);
              return l;
            }),
          sw: n.sw,
          swAl: 'Switch of ' + n.nic + ' on every node',
          onSw: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
            setL((l: any) => {
              l[j].nics[q].sw = e.target.value;
              return l;
            }),
          rmAl: 'Remove ' + n.nic + ' from every node',
          remove: () =>
            setL((l: any) => {
              l[j].nics.splice(q, 1);
              return l;
            }),
        })),
      };
    });
    // the ports, node by node
    const cols = L!.flatMap((v: any) => v.nics.map((n: any) => ({ k: key(v, n), nic: n.nic, sw: name(n.sw) || 'no switch', swId: n.sw, vs: v.name + ', ' + v.mode })));
    const portOf = (x: any, k: string) => s.ports![x.id]?.[k] || '',
      setP = (id: string, k: any, v: any) => this.setState((z: any) => ({ ports: { ...z.ports, [id]: { ...z.ports[id], [k]: v } } }));
    const busy = new Map();
    S.elements
      .filter((x) => !ids.has(x.id))
      .forEach((x) => (x.net || []).forEach((v) => v.nics.forEach((n) => n.sw && n.port && busy.set(n.sw + '|' + n.port.trim().toLowerCase(), x.name + ' (' + n.nic + ')'))));
    const count: Record<string, any> = {};
    nodes.forEach((x: any) =>
      cols.forEach((co: any) => {
        const p_ = portOf(x, co.k).trim();
        if (co.swId && p_) {
          const kk = co.swId + '|' + p_.toLowerCase();
          count[kk] = (count[kk] || 0) + 1;
        }
      }),
    );
    const changes = [],
      notes: string[] = [];
    const prows = nodes.map((x: any, ni: number) => ({
      node: x.name,
      cells: cols.map((co: any) => {
        const p_ = portOf(x, co.k).trim(),
          kk = co.swId + '|' + p_.toLowerCase(),
          was = (this as any).first.ports[x.id]?.[co.k],
          moved = was !== undefined && was.trim() !== p_ && !!was.trim();
        const err = !p_ ? 'Give the port' : !co.swId ? 'Choose the switch above' : count[kk] > 1 ? p_ + ' on ' + co.sw + ' is used twice here' : busy.has(kk) ? 'Already used by ' + busy.get(kk) : '';
        if (moved) changes.push(x.name + ' ' + co.nic + ': ' + was.trim() + ' → ' + p_);
        return {
          port: portOf(x, co.k),
          on: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setP(x.id, co.k, e.target.value.slice(0, 60)),
          al: 'Port of ' + co.nic + ' on ' + x.name,
          err,
          line: err ? '#9b1219' : moved ? '#2a1210' : '#a0827f',
          was: moved ? 'Was ' + was.trim() : '',
          canFill: ni === 0 && nodes.length > 1 && !!p_,
          fillAl: 'Fill down the ports of ' + co.nic,
          fill: () => this.setState((z: any) => ({ ports: Object.fromEntries(nodes.map((y: any, yi: number) => [y.id, { ...z.ports[y.id], [co.k]: portAt(p_, yi) }])) })),
        };
      }),
    }));
    // what changed in the layout, for every node
    const F = (this as any).first.layout,
      fk = new Map(F.flatMap((v: any) => v.nics.map((n: any) => [key(v, n), { v, n }])));
    L!.forEach((v: any) => {
      const o = F.find((w: any) => w.name === v.name);
      if (!o) changes.push('Every node: new ' + v.name + ', ' + v.mode);
      else if (o.mode !== v.mode) changes.push('Every node, ' + v.name + ': ' + o.mode + ' → ' + v.mode);
    });
    F.forEach((o: any) => {
      if (!L!.some((v: any) => v.name === o.name)) changes.push('Every node: ' + o.name + ' removed');
    });
    cols.forEach((co: any) => {
      const o: any = fk.get(co.k);
      if (!o) changes.push('Every node: ' + co.nic + ' added on ' + co.vs.split(',')[0] + ', to ' + co.sw);
      else if (o.n.sw !== co.swId) changes.push('Every node, ' + co.nic + ': ' + (name(o.n.sw) || 'no switch') + ' → ' + co.sw);
    });
    fk.forEach((o: any, k2) => {
      if (!cols.some((co: any) => co.k === k2)) changes.push('Every node: ' + o.n.nic + ' removed from ' + o.v.name);
    });
    if ((this as any).diffs.length) changes.push(nOf((this as any).diffs.length, 'node is', 'nodes are') + ' brought to the same layout as ' + nodes[0].name);
    // the CVMs
    const subOf = (ip: string) =>
        S.subnets.find((x) => {
          const q = cidrOf(x.cidr);
          return q && isV4(ip) && ip2n(ip) >= q.lo && ip2n(ip) <= q.hi;
        }),
      subName = (id: string) => {
        const x = S.subnets.find((k2) => k2.id === id);
        return x ? x.name + ' ' + x.cidr : 'no subnet';
      };
    const setC = (k2: any, o: any) => this.setState((z: any) => ({ cvl: z.cvl.map((v: any, a: number) => (a === k2 ? { ...v, ...o } : v)) }));
    const ipOf = (x: any, v: any, i: any) => Object.keys(x.roles || {}).find((ip) => x.roles[ip] === v.role) || x.ips[i] || '';
    s.cvl.forEach((v: any, k2: number) => {
      const o = (this as any).first.cvl[k2];
      if (o && (o.subnet !== v.subnet || o.vs !== v.vs)) changes.push('Every CVM ' + v.nic + ': ' + subName(o.subnet) + ' on ' + o.vs + ' → ' + subName(v.subnet) + ' on ' + v.vs);
    });
    s.cvl.forEach((v: any) => {
      const w = L!.find((z: any) => z.name === v.vs);
      if (w && /backplane/i.test(v.role) && w.nics.length < 2) notes.push('The backplane (' + v.nic + ') goes through ' + v.vs + ', which has a single NIC.');
    });
    const addrs = (this as any).cvms.map(({ x, host }: { x: any; host: any }) => {
      const bad = (host ? [] : [x.name + ' is linked to no node: link it to its node in its form first'])
        .concat(
          s.cvl.map((v: any, i: number) => {
            const ip = ipOf(x, v, i),
              sb = subOf(ip);
            return !ip ? v.nic + ' has no ' + v.role + ' address' : v.subnet && (!sb || sb.id !== v.subnet) ? ip + ' is not in ' + subName(v.subnet) : '';
          }),
        )
        .filter(Boolean);
      return {
        cvm: x.name,
        host: host ? host.name : 'unknown node',
        text: s.cvl.map((v: any, i: number) => v.nic + ' ' + (ipOf(x, v, i) || '?')).join(', '),
        err: bad.join('. '),
      };
    });
    const cvBad = s.cvl.some((v: any) => !v.subnet || !v.vs || !L!.some((w: any) => w.name === v.vs)) || addrs.some((a: any) => a.err);
    const bad =
      prows.reduce((n: any, r: any) => n + r.cells.filter((x: any) => x.err).length, 0) + (L!.some((v: any) => !v.name || v.nics.some((n: any) => !n.nic || !n.sw)) ? 1 : 0) + (cvBad ? 1 : 0);
    return {
      name: c.name,
      back: () => {
        S.compId = c.id;
      },
      hasNodes: nodes.length > 0,
      none: nodes.length ? '' : 'Its nodes have no network yet. Give one to a node, or make the cluster with New cluster.',
      subtitle: 'The layout is the same on every node: set it once. Then only the ports differ. The CVMs share one layout too.',
      layoutHelp: 'Its vswitches, their bond mode, and the switch of each NIC, for all ' + nOf(nodes.length, 'node', 'nodes') + ' at once.',
      layout,
      modes: (this as any).nx ? NX_MODES.map(([v, t]) => ({ v, t })) : MODES.map((m) => ({ v: m, t: m })),
      switches,
      addVs: () =>
        setL((l: any) => {
          let i = 0;
          while (l.some((w: any) => w.name === 'vs' + i)) i++;
          const all = l.flatMap((w: any) => w.nics.map((n: any) => n.nic));
          let e = 0;
          while (all.includes('eth' + e)) e++;
          l.push({
            name: 'vs' + i,
            use: '',
            mode: (this as any).nx ? 'active-backup' : 'Active-backup',
            stop: false,
            bond: 'br' + i + '-up',
            nics: [
              { nic: 'eth' + e, sw: '' },
              { nic: 'eth' + (e + 1), sw: '' },
            ],
          });
          return l;
        }),
      cols,
      prows,
      hasDiff: (this as any).diffs.length > 0,
      diffTitle: 'The nodes differ today. Saving gives them all the layout of ' + nodes[0]?.name + ', shown below:',
      diffs: (this as any).diffs,
      cv: {
        on: (this as any).cvms.length > 0,
        help: 'Each NIC of the CVMs goes to the same subnet, through the same vswitch of its node, on every CVM. Only their addresses differ.',
        rows: s.cvl.map((v: any, k2: number) => ({
          nic: v.nic,
          role: v.role,
          sub: v.subnet,
          onSub: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setC(k2, { subnet: e.target.value }),
          subAl: 'Subnet of ' + v.nic + ' on every CVM',
          vs: v.vs,
          onVs: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setC(k2, { vs: e.target.value }),
          vsAl: 'vswitch of ' + v.nic + ' on every CVM',
        })),
        hasInt: !!(this as any).nx,
        intNic: 'eth1',
        intRole: 'Internal, always there',
        intNet: '192.168.5.0/24, on virbr0',
        intWhat:
          'Every CVM: 192.168.5.2 and 192.168.5.254. Its host: 192.168.5.1. Only between a CVM and its own host, never on your network: the same on every node, never removed, never a conflict.',
        subnets: S.subnets.map((x) => ({ id: x.id, name: x.name + ' ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') })),
        vss: L!.map((w: any) => ({ v: w.name, t: w.name + ((this as any).nx ? ' (' + brOf(w.name) + ')' : '') + (w.use ? ', ' + w.use : '') + ', ' + w.mode })),
        addrs,
      },
      notes,
      hasNotes: notes.length > 0,
      changes,
      hasChanges: changes.length > 0,
      changesTitle: nOf(changes.length, 'change', 'changes') + ' to save',
      errText: bad ? 'Some fields need a fix before saving: they are in red.' : '',
      cantSave: !!bad || !changes.length,
      saveLabel: changes.length ? 'Save ' + nOf(changes.length, 'change', 'changes') : 'Nothing changed',
      busy: !!s.busy,
      save: async () => {
        if (readOnly()) return roToast();
        if (bad || !changes.length || s.busy) return;
        const net = (x: any) =>
          L!.map((v: any) => ({
            name: v.name,
            use: v.use,
            bond: v.bond || '',
            mode: v.mode,
            stop: !!v.stop,
            nics: v.nics.map((n: any) => ({ nic: n.nic, sw: n.sw, port: portOf(x, key(v, n)).trim() })),
          }));
        const body = {
          nodes: Object.fromEntries(nodes.map((x: any) => [x.id, net(x)])),
          cvms: Object.fromEntries(
            (this as any).cvms
              .filter((k2: any) => k2.host)
              .map(({ x }: { x: any }) => [x.id, s.cvl.map((v: any, i: number) => ({ nic: v.nic, role: v.role, ip: ipOf(x, v, i), subnet: v.subnet, vs: v.vs }))]),
          ),
        };
        this.setState({ busy: true });
        const d = await act('PUT', `/api/clusters/${c.id}/network`, body, nOf(changes.length, 'change', 'changes') + ' saved on ' + c.name);
        if (!d) return this.setState({ busy: false });
        S.compId = c.id;
        go(compHref(c.id));
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<ClusterNet['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="ClusterNet" banner v={v as any}>
      <div className="body">
        <div className="col" style={{ gap: '22px' }}>
          <div>
            <a onClick={v.back} href="#CompPage" className="ink w-600">
              {'← '}
              {v.name}
            </a>
            <h1 className="w-700" style={{ margin: '8px 0 0', fontSize: '32px', lineHeight: '1.15', letterSpacing: '-0.02em' }}>
              {'Network of the nodes of '}
              {v.name}
            </h1>
            <p className="muted" style={{ margin: '6px 0 0' }}>
              {v.subtitle}
            </p>
          </div>
          {v.none ? <p className="m-0">{v.none}</p> : null}
          {v.hasDiff ? (
            <div role="status" className="col gap-6" style={{ padding: '14px 16px', borderRadius: '14px', background: '#ffe2a3', color: '#4a2f00' }}>
              <span className="w-600">{v.diffTitle}</span>
              <ul className="m-0 fs-15" style={{ paddingLeft: '22px' }}>
                {v.diffs?.map((d: any, i: number) => (
                  <li key={i}>{d}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {v.hasNodes ? (
            <>
              <section aria-labelledby="cl-l" className="col gap-12">
                <h2 id="cl-l" className="m-0 w-650" style={{ fontSize: '20px' }}>
                  Same on every node
                </h2>
                <p className="m-0 muted fs-15">{v.layoutHelp}</p>
                {v.layout?.map((v: any, i: number) => (
                  <div key={i} role="group" aria-label={v?.al} className="col gap-10" style={{ padding: '14px 16px', borderRadius: '14px', background: '#f8f0ef' }}>
                    <div className="row wrap gap-10 bottom">
                      <label className="col gap-4 fs-14 w-500" style={{ flex: '0 1 120px' }}>
                        vswitch
                        <input
                          type="text"
                          value={v?.name}
                          onChange={v?.onName}
                          className="border-box same-font ink min-0 mono"
                          style={{ minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
                        />
                      </label>
                      <label className="col gap-4 fs-14 w-500" style={{ flex: '1 1 220px' }}>
                        Used for
                        <input
                          type="text"
                          value={v?.use}
                          onChange={v?.onUse}
                          className="border-box same-font ink min-0"
                          style={{ minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
                        />
                      </label>
                      <label className="col gap-4 fs-14 w-500" style={{ flex: '0 1 200px' }}>
                        Bond mode
                        <select
                          value={v?.mode}
                          onChange={v?.onMode}
                          className="border-box same-font ink min-0"
                          style={{ minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '10px' }}
                        >
                          {v.modes?.map((m: any, i: number) => (
                            <option key={i} value={m?.v}>
                              {m?.t}
                            </option>
                          ))}
                        </select>
                      </label>
                      <button
                        type="button"
                        onClick={v?.remove}
                        aria-label={`Remove ${v?.name ?? ''} from every node`}
                        className="inline-row middle centered gap-6 w-600 border-box bad"
                        style={{
                          minHeight: '44px',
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
                    {v?.ovs ? (
                      <p className="m-0 fs-14 ink">
                        <span className="mono">{v?.ovs}</span>
                      </p>
                    ) : null}
                    {v?.modeHelp ? <p className="m-0 fs-14 muted">{v?.modeHelp}</p> : null}
                    {v?.nics?.map((n: any, i: number) => (
                      <div key={i} className="row wrap gap-8 middle">
                        <input
                          aria-label={n?.nicAl}
                          type="text"
                          value={n?.nic}
                          onChange={n?.onNic}
                          className="border-box same-font ink min-0 mono"
                          style={{
                            minHeight: '44px',
                            padding: '0 12px',
                            background: '#ffffff',
                            border: '1px solid #a0827f',
                            borderRadius: '10px',
                            width: '100px',
                          }}
                        />
                        <span aria-hidden="true">→</span>
                        <select
                          aria-label={n?.swAl}
                          value={n?.sw}
                          onChange={n?.onSw}
                          className="border-box same-font ink min-0"
                          style={{
                            minHeight: '44px',
                            padding: '0 12px',
                            background: '#ffffff',
                            border: '1px solid #a0827f',
                            borderRadius: '10px',
                            flex: '1 1 200px',
                          }}
                        >
                          <option value="">Choose a switch</option>
                          {v.switches?.map((o: any, i: number) => (
                            <option key={i} value={o?.id}>
                              {o?.name}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          onClick={n?.remove}
                          aria-label={n?.rmAl}
                          className="inline-row middle centered gap-6 w-600 border-box bad"
                          style={{
                            minHeight: '44px',
                            borderRadius: '10px',
                            border: '1px solid #ecd9d7',
                            background: '#ffffff',
                            padding: '0 12px',
                            borderColor: '#e0a19b',
                          }}
                        >
                          ×
                        </button>
                      </div>
                    ))}
                    <div>
                      <button
                        type="button"
                        onClick={v?.addNic}
                        className="inline-row middle centered gap-6 w-600 border-box ink"
                        style={{ minHeight: '44px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                      >
                        {'Add a NIC to '}
                        {v?.name}
                      </button>
                    </div>
                    {v?.note ? (
                      <p className="m-0 fs-14" style={{ color: '#4a2f00' }}>
                        {v?.note}
                      </p>
                    ) : null}
                  </div>
                ))}
                <div>
                  <button
                    type="button"
                    onClick={v.addVs}
                    className="inline-row middle centered gap-6 w-600 border-box ink"
                    style={{ minHeight: '44px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                  >
                    Add a vswitch
                  </button>
                </div>
              </section>
              <section aria-labelledby="cl-p" className="col gap-10">
                <h2 id="cl-p" className="m-0 w-650" style={{ fontSize: '20px' }}>
                  Ports of each node
                </h2>
                <p className="m-0 muted fs-15">Type the ports of the first node, then Fill down: the others follow, Ethernet1/13, /14…</p>
                <div className="scroll-x">
                  <table className="t left" style={{ width: '100%', minWidth: '760px', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr>
                        <th scope="col" className="w-500 fs-14 muted" style={{ width: '16%', padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                          Node
                        </th>
                        {v.cols?.map((c: any, i: number) => (
                          <th key={i} scope="col" className="w-500 fs-14 muted" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                            <span className="mono ink">{c?.nic}</span>
                            {' → '}
                            {c?.sw}
                            <span className="block">{c?.vs}</span>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {v.prows?.map((r: any, i: number) => (
                        <tr key={i}>
                          <th scope="row" className="w-600 v-top" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                            {r?.node}
                          </th>
                          {r?.cells?.map((x: any, i: number) => (
                            <td key={i} className="v-top" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                              <div className="row wrap gap-6 middle">
                                <input
                                  aria-label={x?.al}
                                  type="text"
                                  value={x?.port}
                                  onChange={x?.on}
                                  placeholder="Ethernet1/1"
                                  style={{
                                    minHeight: '44px',
                                    boxSizing: 'border-box',
                                    padding: '0 12px',
                                    font: 'inherit',
                                    color: '#2a1210',
                                    background: '#ffffff',
                                    border: '1px solid #a0827f',
                                    borderRadius: '10px',
                                    minWidth: '0',
                                    flex: '1 1 120px',
                                    borderColor: x?.line,
                                    fontFamily: "'JetBrains Mono', Consolas, monospace",
                                  }}
                                />
                                {x?.canFill ? (
                                  <button
                                    type="button"
                                    onClick={x?.fill}
                                    aria-label={x?.fillAl}
                                    className="inline-row middle centered gap-6 w-600 border-box ink fs-14"
                                    style={{ borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff', minHeight: '40px', padding: '0 10px' }}
                                  >
                                    Fill down
                                  </button>
                                ) : null}
                                {x?.err ? (
                                  <span role="alert" className="bad fs-14" style={{ flex: '1 0 100%' }}>
                                    {x?.err}
                                  </span>
                                ) : null}
                                {x?.was ? (
                                  <span className="muted fs-14" style={{ flex: '1 0 100%' }}>
                                    {x?.was}
                                  </span>
                                ) : null}
                              </div>
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </>
          ) : null}
          {v.cv?.on ? (
            <section aria-labelledby="cl-c" className="col gap-10">
              <h2 id="cl-c" className="m-0 w-650" style={{ fontSize: '20px' }}>
                Same on every CVM
              </h2>
              <p className="m-0 muted fs-15">{v.cv?.help}</p>
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '640px', borderCollapse: 'collapse' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="w-500 fs-14 muted" style={{ width: '18%', padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        NIC
                      </th>
                      <th scope="col" className="w-500 fs-14 muted" style={{ width: '44%', padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        Subnet
                      </th>
                      <th scope="col" className="w-500 fs-14 muted" style={{ width: '38%', padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        vswitch of its node
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.cv?.hasInt ? (
                      <tr style={{ background: '#f3f5fb' }}>
                        <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                          <span className="mono">{v.cv?.intNic}</span>
                          <span className="block fs-14 muted">{v.cv?.intRole}</span>
                        </td>
                        <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                          <span className="block w-600">{v.cv?.intNet}</span>
                          <span className="block fs-14" style={{ color: '#55607f' }}>
                            {v.cv?.intWhat}
                          </span>
                        </td>
                        <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                          <span className="inline-row middle gap-6 fs-14" style={{ color: '#55607f' }}>
                            <svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                              <rect x="5" y="11" width="14" height="10" rx="2" />
                              <path d="M8 11V7a4 4 0 0 1 8 0v4" />
                            </svg>
                            virbr0, inside its node
                          </span>
                        </td>
                      </tr>
                    ) : null}
                    {v.cv?.rows?.map((r: any, i: number) => (
                      <tr key={i}>
                        <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                          <span className="mono">{r?.nic}</span>
                          <span className="block fs-14 muted">{r?.role}</span>
                        </td>
                        <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                          <select
                            aria-label={r?.subAl}
                            value={r?.sub}
                            onChange={r?.onSub}
                            className="border-box same-font ink min-0"
                            style={{
                              minHeight: '44px',
                              padding: '0 12px',
                              background: '#ffffff',
                              border: '1px solid #a0827f',
                              borderRadius: '10px',
                              width: '100%',
                            }}
                          >
                            <option value="">Choose a subnet</option>
                            {v.cv?.subnets?.map((o, i) => (
                              <option key={i} value={o?.id}>
                                {o?.name}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                          <select
                            aria-label={r?.vsAl}
                            value={r?.vs}
                            onChange={r?.onVs}
                            className="border-box same-font ink min-0"
                            style={{
                              minHeight: '44px',
                              padding: '0 12px',
                              background: '#ffffff',
                              border: '1px solid #a0827f',
                              borderRadius: '10px',
                              width: '100%',
                            }}
                          >
                            <option value="">Choose a vswitch</option>
                            {v.cv?.vss?.map((o: any, i: number) => (
                              <option key={i} value={o?.v}>
                                {o?.t}
                              </option>
                            ))}
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="w-600" style={{ margin: '4px 0 0' }}>
                Their addresses
              </p>
              <ul className="m-0 col gap-4 fs-15" style={{ paddingLeft: '22px' }}>
                {v.cv?.addrs?.map((a: any, i: number) => (
                  <li key={i}>
                    <span className="w-600">{a?.cvm}</span>
                    {', on '}
                    {a?.host}
                    {': '}
                    <span className="mono">{a?.text}</span>
                    {a?.err ? (
                      <span role="alert" className="block bad fs-14">
                        {a?.err}
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          {v.hasNotes ? (
            <div className="col gap-6" style={{ padding: '14px 16px', borderRadius: '14px', background: '#ffe2a3', color: '#4a2f00' }}>
              <span className="w-600">To check</span>
              <ul className="m-0 col gap-4 fs-15" style={{ paddingLeft: '22px' }}>
                {v.notes?.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {v.hasChanges ? (
            <section aria-labelledby="cn-ch" className="col gap-6" style={{ padding: '14px 16px', borderRadius: '14px', background: '#f8f0ef' }}>
              <h2 id="cn-ch" className="m-0 w-650" style={{ fontSize: '17px' }}>
                {v.changesTitle}
              </h2>
              <ul className="m-0 col gap-4 fs-15" style={{ paddingLeft: '22px' }}>
                {v.changes?.map((c, i) => (
                  <li key={i} className="break">
                    {c}
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          {v.errText ? (
            <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
              {v.errText}
            </p>
          ) : null}
          <div className="row wrap gap-8">
            <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark">
              {v.saveLabel}
            </button>
            <a onClick={v.back} href="#CompPage" className="btn same-font">
              Cancel
            </a>
          </div>
        </div>
      </div>
    </Shell>
  );
}
