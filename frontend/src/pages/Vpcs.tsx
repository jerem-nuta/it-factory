import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import React from 'react';
import { act, call } from '../core/api';
import { cidrOf, ip2n, isV4, split } from '../core/nets';
import { Base } from '../core/page';
import { S, nOf, toast } from '../core/state';
import { LintNote } from '../lint';
import { Values } from '../values';
import type { StateSubnet2, Vpc } from '../core/answers';
import type { ChangeEvent } from 'react';

export interface VpcsState {
  tab: string;
  d: any;
  isNew: boolean;
  del: boolean;
  busy: boolean;
  u: any;
  unNote: string;
  imSrc: string;
  imText: string;
  imRead: any[];
  imErr: string;
  x: null | { id: string; name: string; cidr: string; vlan: string; nat: boolean };
  xDel: boolean;
}
export interface OutVals2 {
  title: string;
  subtitle: string;
  tabs: { name: string; on: boolean; bg: string; fw: number; pick: () => void }[];
  tList: boolean;
  fromPrism: null | React.JSX.Element;
  tEdit: boolean;
  tUnder: boolean;
  tChecks: boolean;
  tImport: boolean;
  addVpc: () => void;
  vpcs: any[];
  checks: any[];
  edTitle?: string;
  name?: any;
  onName?: any;
  plat?: any;
  onPlat?: any;
  isNsx?: boolean;
  t0?: any;
  onT0?: any;
  isNat?: boolean;
  isNoNat?: boolean;
  setNat?: () => void;
  setNoNat?: () => void;
  ext?: any;
  onExt?: any;
  exts?: { id: string; name: string }[];
  extHelp?: string;
  noExts?: boolean;
  noExtsText?: string;
  nets?: any;
  addNet?: () => void;
  asn?: any;
  onAsn?: any;
  gwHelp?: string;
  gws?: any;
  addGw?: () => void;
  addGwLabel?: string;
  peers?: any;
  addPeer?: () => void;
  fips?: any;
  addFip?: () => void;
  path?: any[];
  edErr?: string;
  cantSave?: boolean;
  save?: () => Promise<void>;
  back?: () => void;
  canDel?: boolean;
  delLabel?: string;
  del?: () => Promise<void>;
  tep?: string;
  onTep?: any;
  mtu?: string;
  onMtu?: any;
  hosts?: string;
  onHosts?: any;
  uasn?: string;
  onUasn?: any;
  switches?: { id: string; name: string }[];
  torA?: string;
  torB?: string;
  onTorA?: any;
  onTorB?: any;
  excl?: React.JSX.Element;
  extRows?: { name: string; cidr: string; vlan: string; kind: string; used: string }[] | { name: string; cidr: string; vlan: string; kind: string; used: string; el: string; edit: () => void }[];
  cantUnder?: boolean;
  unNote?: string;
  saveUnder?: () => Promise<void>;
  hasExt?: boolean;
  noExt?: boolean;
  exOpen?: boolean;
  exClosed?: boolean;
  exTitle?: string;
  exName?: any;
  onExName?: any;
  exCidr?: any;
  onExCidr?: any;
  exVlan?: any;
  onExVlan?: any;
  exNat?: any;
  onExNat?: () => void;
  exErr?: string;
  exCant?: boolean;
  exAdd?: () => void;
  exClose?: () => void;
  exCanDel?: boolean;
  exDelLabel?: string;
  exSave?: () => Promise<void>;
  exDel?: () => void;
  imSrc?: string;
  onImSrc?: any;
  imText?: string;
  onImText?: any;
  imLint?: React.JSX.Element;
  imHelp?: string;
  imSample?: () => void;
  imRead?: () => void;
  imCant?: boolean;
  imErr?: string;
  imHas?: boolean;
  imTitle?: string;
  imList?: string[];
  imDoLabel?: string;
  imDo?: () => Promise<void>;
}

// ---------- VPCs and overlay: each VPC or Tier-1 gateway is an address space of its own; Network is the underlay
export const VPC_PLAT: any = { nutanix: 'Nutanix Flow (VPC)', nsx: 'VMware NSX (Tier-1)' };

export const vOver = (a: string, b: string) => {
  const x = cidrOf(a),
    y = cidrOf(b);
  return !!(x && y && x.lo <= y.hi && y.lo <= x.hi);
};

export const vIn = (ip: string, c: string) => {
  const x = cidrOf(c);
  return !!(x && isV4(ip) && ip2n(ip) >= x.lo && ip2n(ip) <= x.hi);
};

export const vExt = (id: string) => S.vpc!.externals.find((x) => x.id === id) || { name: 'None', cidr: '', vlan: '', nat: true };

export const vMode = (v: Vpc | null) => (v!.mode === 'nonat' ? 'No-NAT, BGP' : 'NAT');

export const VPC_SAMPLE = {
  pc: {
    vpcs: [{ name: 'qa-vpc', vpcType: 'REGULAR', externalSubnets: [{ name: 'ext-nat' }], externallyRoutablePrefixes: [] }],
    subnets: [
      {
        name: 'qa-app',
        vpcName: 'qa-vpc',
        ipConfig: [{ ipv4: { ipSubnet: { ip: { value: '10.0.2.0' }, prefixLength: 24 }, defaultGatewayIp: { value: '10.0.2.1' } } }],
      },
      {
        name: 'qa-db',
        vpcName: 'qa-vpc',
        ipConfig: [{ ipv4: { ipSubnet: { ip: { value: '10.0.3.0' }, prefixLength: 24 }, defaultGatewayIp: { value: '10.0.3.1' } } }],
      },
    ],
    floatingIps: [{ vpcName: 'qa-vpc', floatingIp: { ipv4: { value: '192.168.50.40' } }, privateIp: '10.0.2.10', vmName: 'qa-web01' }],
  },
  nsx: {
    tier1s: {
      results: [{ resource_type: 'Tier1', id: 't1-qa', display_name: 't1-qa', tier0_path: '/infra/tier-0s/t0-edge', route_advertisement_types: ['TIER1_CONNECTED'] }],
    },
    segments: {
      results: [
        { display_name: 'qa-web', connectivity_path: '/infra/tier-1s/t1-qa', subnets: [{ gateway_address: '10.100.50.1/24' }] },
        { display_name: 'qa-api', connectivity_path: '/infra/tier-1s/t1-qa', subnets: [{ gateway_address: '10.100.51.1/24' }] },
      ],
    },
  },
};

// every check, for the whole overlay; each line names the VPC it is about
export function vpcChecks() {
  const V = S.vpc,
    u = V!.under,
    out: any[] = [],
    add = (lvl: string, t: string, d: string, vpc?: string[] | string) => out.push({ lvl, t, d, vpcs: [].concat((vpc || []) as any) }),
    mtu = +u.mtu || 0;
  if (mtu < 1600)
    add(
      'bad',
      'Underlay MTU ' + (u.mtu || 'not set'),
      'Geneve and VXLAN add 50 to 100 bytes to each packet: with this MTU, large packets are dropped. Use 9000, or at least 1600, on every switch port and host.',
    );
  else if (mtu < 9000) add('warn', 'Underlay MTU ' + mtu, 'It works. 9000 (jumbo frames) leaves room for the overlay and for storage traffic.');
  else add('ok', 'Underlay MTU ' + mtu, 'Room for the overlay headers.');
  const tep = cidrOf(u.tep),
    nsx = V!.list.some((v) => v.plat === 'nsx'),
    need = (+u.hosts || 0) * (nsx ? 2 : 1) + 2;
  if (!tep) add('bad', 'TEP pool', 'Give the range of the TEP (VTEP) addresses, such as 10.50.0.0/24.');
  else if (tep.size - 2 < need)
    add('bad', 'TEP pool ' + u.tep, tep.size - 2 + ' addresses for ' + u.hosts + ' hosts' + (nsx ? ', two TEPs each with NSX' : '') + ': ' + need + ' are needed with the gateway.');
  else add('ok', 'TEP pool ' + u.tep, tep.size - 2 + ' addresses for ' + u.hosts + ' hosts.');
  const excl = (u.excl || '').split(/[\s,;]+/).filter(Boolean),
    all: { v: Vpc; n: StateSubnet2 }[] = [];
  V!.list.forEach((v) => v.subnets.forEach((n) => all.push({ v, n })));
  for (let i = 0; i < all.length; i++)
    for (let j = i + 1; j < all.length; j++) {
      const a = all[i],
        b = all[j];
      if (a.v === b.v || !vOver(a.n.cidr, b.n.cidr)) continue;
      if (a.v.mode === 'nonat' && b.v.mode === 'nonat')
        add(
          'bad',
          'Same range announced twice',
          a.v.name +
            ' ' +
            a.n.name +
            ' ' +
            a.n.cidr +
            ' and ' +
            b.v.name +
            ' ' +
            b.n.name +
            ' ' +
            b.n.cidr +
            ' are both routed through BGP: the switches cannot know which one to reach. Change one range, or put one VPC behind NAT.',
          [a.v.name, b.v.name],
        );
      else
        add(
          'ok',
          'Same range, behind NAT',
          a.v.name +
            ' and ' +
            b.v.name +
            ' both use ' +
            (a.n.cidr === b.n.cidr ? a.n.cidr : a.n.cidr + ' and ' + b.n.cidr) +
            ': allowed, ' +
            (a.v.mode === 'nat' && b.v.mode === 'nat' ? 'both are' : 'one is') +
            ' behind NAT.',
          a.v.name,
        );
    }
  const under = S.subnets
    .map((x) => ({ name: x.name, cidr: x.cidr }))
    .concat(
      V!.externals.map((x) => ({ name: x.name, cidr: x.cidr })),
      tep ? [{ name: 'TEP pool', cidr: u.tep }] : [],
    );
  all
    .filter((a) => a.v.mode === 'nonat')
    .forEach((a) =>
      under
        .filter((x) => vOver(x.cidr, a.n.cidr))
        .forEach((x) =>
          add('bad', 'Overlay on top of the underlay', a.v.name + ' ' + a.n.name + ' ' + a.n.cidr + ' overlaps ' + x.name + ' ' + x.cidr + ' of the physical network, and is routed.', a.v.name),
        ),
    );
  all
    .filter((a) => a.n.stretch)
    .forEach((a) => {
      const kept = excl.some((e) => cidrOf(e) && cidrOf(a.n.cidr) && cidrOf(e)!.lo <= cidrOf(a.n.cidr)!.lo && cidrOf(a.n.cidr)!.hi <= cidrOf(e)!.hi);
      if (a.v.mode === 'nonat' && !kept)
        add(
          'bad',
          'Stretched subnet announced',
          a.v.name + ' ' + a.n.name + ' ' + a.n.cidr + ' is stretched to the other site, and not in the prefixes kept out of BGP: both sites announce it. Add it in Underlay.',
          a.v.name,
        );
      else add('ok', 'Stretched subnet', a.v.name + ' ' + a.n.name + ' ' + a.n.cidr + (kept ? ' is kept out of BGP.' : ' is behind NAT.'), a.v.name);
    });
  const seen: Record<string, string> = {};
  V!.list.forEach((v) => {
    const x = vExt(v.ext);
    v.fips.forEach((f) => {
      if (!vIn(f.ext, x.cidr)) add('bad', 'Floating IP outside its network', v.name + ': ' + f.ext + ' is not in ' + x.name + ' ' + x.cidr + '.', v.name);
      if (seen[f.ext]) add('bad', 'Floating IP used twice', f.ext + ': ' + seen[f.ext] + ' and ' + v.name + '.', v.name);
      seen[f.ext] = v.name;
      if (!v.subnets.some((n) => vIn(f.int, n.cidr))) add('bad', 'Floating IP to nowhere', v.name + ': ' + f.int + ' is in none of its subnets.', v.name);
    });
    if (v.mode === 'nonat') {
      const b = v.bgp || { gws: [], peers: [] };
      if (!b.gws!.length || !b.peers!.length)
        add('bad', 'No BGP for a routed VPC', v.name + ' is No-NAT: it needs at least one gateway VM and one peer, or nothing outside reaches its subnets.', v.name);
      else if (b.gws!.length < 2) add('warn', 'One BGP gateway', v.name + ' has a single gateway VM: when it stops, the VPC is cut off. Two are usual.', v.name);
      b.gws!.concat(b.peers as any)
        .filter((g) => !vIn(g.ip, x.cidr))
        .forEach((g) => add('bad', 'BGP address outside the external network', v.name + ': ' + (g.name || g.ip) + ' ' + g.ip + ' is not in ' + x.name + ' ' + x.cidr + '.', v.name));
      if (b.asn && b.asn === u.asn) add('warn', 'Same AS number', v.name + ' uses AS ' + b.asn + ', like the switches: eBGP needs two different numbers.', v.name);
    }
  });
  return out;
}

// what the server keeps of a VPC
export const vpcBody = (v: any) => ({
  name: v.name,
  plat: v.plat,
  mode: v.mode,
  ext: v.ext || '',
  t0: v.plat === 'nsx' ? v.t0 || '' : '',
  subnets: v.subnets.map((n: any) => ({ name: n.name.trim(), cidr: n.cidr, gw: n.gw, stretch: !!n.stretch })),
  fips: v.fips.map((f: any) => ({ ext: f.ext, int: f.int, vm: f.vm || '' })),
  bgp:
    v.mode === 'nonat'
      ? {
          asn: v.bgp.asn || '',
          gws: v.bgp.gws.map((g: any) => ({ name: g.name || '', ip: g.ip })),
          peers: v.bgp.peers.map((g: any) => ({ name: g.name || '', ip: g.ip, asn: g.asn || '' })),
        }
      : { asn: v.bgp.asn || '', gws: [], peers: [] },
});

export const VPC_LVL: any = { bad: ['Problem', '#fde8e6', '#7a0f15'], warn: ['Look at it', '#fff4d6', '#4a2f00'], ok: ['OK', '#e6f6ee', '#07452f'] };

// 2.2: VPCs and overlay, From Prism: the overlay subnets read from each Prism Central, ticked to add
export function FromPrism() {
  const [d, setD] = React.useState<any>(null);
  const [off, setOff] = React.useState<any>({});
  const [busy, setBusy] = React.useState(false);
  const [no, setNo] = React.useState<string[]>([]);
  const load = () => call('GET', '/api/vpcs/prism').then(setD, (e: any) => setD({ err: e.message, rows: [], read: [] }));
  React.useEffect(() => {
    load();
  }, []);
  const R = { line: '#ecd9d7', grey: '#6b5552', red: '#b3161f', dark: '#9b1219', pale: '#f8f0ef' };
  if (!d) return null;
  // 2.5a: the floating IPs too. One that goes somewhere else now is not ticked: it changes what is here
  const from = d.nsx ? 'From Prism and NSX' : 'From Prism', // 2.5e: the segments of an NSX Manager too
    rows = d.rows
      .map((r: any) => ({
        ...r,
        line: r.cidr + (r.plat === 'nsx' ? ' · Tier-1 ' : ' · VPC ') + r.vpc + ' · ' + (r.mode === 'nonat' ? 'No-NAT' : 'NAT') + ' · ' + r.pc,
      }))
      .concat((d.fips || []).map((x: any) => ({ ...x, fip: true, name: x.ext, line: 'floating IP · VPC ' + x.vpc + ' · ' + x.pc }))),
    ticked = (r: any) => !r.bad && !(r.key in off ? off[r.key] : r.old),
    on = rows.filter(ticked),
    count = (l: Record<string, never>[]) => {
      const n = l.filter((r: any) => !r.fip).length,
        m = l.length - n;
      return [n || !m ? nOf(n, 'overlay subnet', 'overlay subnets') : '', m ? nOf(m, 'floating IP', 'floating IPs') : ''].filter(Boolean).join(' and ');
    },
    when = d.read.length
      ? 'Read from ' + d.read.map((r: any) => r.pc + ' on ' + new Date(r.at).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })).join(', ')
      : '';
  return (
    <section aria-labelledby="vp-prism" style={{ padding: 20, border: '1px solid ' + R.line, borderRadius: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '4px 14px' }}>
        <h2 id="vp-prism" style={{ margin: 0, fontSize: 19, fontWeight: 650 }}>
          {from + (rows.length ? ': ' + count(rows) + ' to add' : ': nothing to add')}
        </h2>
        <span style={{ fontSize: 14, color: R.grey }}>
          {d.err || when || 'No Prism Central and no NSX Manager read yet: add one in Components, with a read-only account (a Prism Central in First start too).'}
        </span>
      </div>
      {rows.map((r: any) => (
        <label key={r.key} style={{ display: 'flex', gap: 10, alignItems: 'flex-start', padding: '10px 12px', borderRadius: 12, background: R.pale }}>
          <input
            type="checkbox"
            disabled={!!r.bad}
            checked={ticked(r)}
            onChange={(e) => setOff({ ...off, [r.key]: !e.target.checked })}
            style={{ width: 20, height: 20, margin: '2px 0 0', accentColor: R.red, flex: 'none' }}
          />
          <span style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            <span>
              <b>{r.name}</b> <span style={{ color: R.grey }}>{'· ' + r.line}</span>
              {r.bad ? <b style={{ marginLeft: 8, color: R.dark }}>Refused</b> : r.warn ? <b style={{ marginLeft: 8, color: '#7a4b00' }}>To check</b> : null}
            </span>
            <span style={{ fontSize: 14, color: r.bad ? R.dark : R.grey }}>{r.bad || r.what + (r.warn ? ' ' + r.warn : '')}</span>
          </span>
        </label>
      ))}
      {rows.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
          <button
            type="button"
            disabled={!on.length || busy}
            onClick={async () => {
              setBusy(true);
              const r = await act('POST', '/api/vpcs/prism/add', { keys: on.map((x: any) => x.key) });
              setBusy(false);
              if (r && r.added) {
                toast(count(r.added.map(() => ({})).concat((r.fips || []).map(() => ({ fip: true })))) + ' added');
                setNo(r.refused || []);
                setOff({});
                load();
              }
            }}
            style={{ minHeight: 46, padding: '0 22px', border: 0, borderRadius: 12, background: R.red, color: '#ffffff', fontWeight: 600 }}
          >
            {'Add ' + count(on)}
          </button>
          <span style={{ fontSize: 14, color: R.grey }}>{'Nothing changes until you add. Nothing is changed in Prism' + (d.nsx ? ' or in NSX.' : '.')}</span>
        </div>
      )}
      {no.length > 0 && (
        <div role="alert" style={{ color: R.dark, fontSize: 15 }}>
          {'Not added: '}
          {no.join('; ')}.
        </div>
      )}
    </section>
  );
}

export class Vpcs extends Base<VpcsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: VpcsState = {
    tab: 'list',
    d: null,
    isNew: false,
    del: false,
    busy: false,
    u: null,
    unNote: '',
    imSrc: 'nsx',
    imText: '',
    imRead: null as any,
    imErr: '',
    x: null,
    xDel: false,
  };
  edit(v: null | Vpc) {
    this.setState({
      tab: 'edit',
      isNew: !v,
      del: false,
      d: JSON.parse(
        JSON.stringify(
          v || {
            id: 'v' + Date.now(),
            name: '',
            plat: 'nutanix',
            mode: 'nat',
            ext: (S.vpc!.externals.find((x) => x.nat) || S.vpc!.externals[0])?.id || '',
            t0: '',
            bgp: { asn: '', gws: [], peers: [] },
            subnets: [{ name: '', cidr: '', gw: '', stretch: false }],
            fips: [],
          },
        ),
      ),
    });
  }
  renderVals() {
    const s = this.state,
      V = S.vpc,
      checks = vpcChecks();
    const tabs = [
      ['list', 'VPCs'],
      ['under', 'Underlay'],
      ['checks', 'Checks'],
      ['import', 'Import'],
    ].map(([k, name]) => {
      const on = s.tab === k || (k === 'list' && s.tab === 'edit'),
        n = k === 'checks' ? checks.filter((c: any) => c.lvl === 'bad').length : 0;
      return {
        name: name + (n ? ' (' + n + ')' : ''),
        on,
        bg: on ? '#ffffff' : 'transparent',
        fw: on ? 700 : 500,
        pick: () => this.setState({ tab: k, d: null }),
      };
    });
    const sum = (name: string) => {
      const b = checks.filter((c: any) => c.vpcs.includes(name) && c.lvl === 'bad').length,
        w = checks.filter((c: any) => c.vpcs.includes(name) && c.lvl === 'warn').length;
      return b ? [nOf(b, 'problem', 'problems'), '#fde8e6', '#7a0f15'] : w ? ['Look at ' + w, '#fff4d6', '#4a2f00'] : ['OK', '#e6f6ee', '#07452f'];
    };
    const out: OutVals2 = {
      title: 'VPCs and overlay',
      subtitle: 'Virtual networks over the physical one: Nutanix Flow Virtual Networking and VMware NSX, down to the switches.',
      tabs,
      tList: s.tab === 'list',
      fromPrism: s.tab === 'list' ? <FromPrism /> : null, // 2.2: overlay subnets read from Prism Central
      tEdit: s.tab === 'edit' && !!s.d,
      tUnder: s.tab === 'under',
      tChecks: s.tab === 'checks',
      tImport: s.tab === 'import',
      addVpc: () => this.edit(null),
      vpcs: V!.list.map((v) => {
        const [ck, ckBg, ckFg] = sum(v.name);
        return {
          name: v.name,
          plat: VPC_PLAT[v.plat],
          mode: vMode(v),
          ext: vExt(v.ext).name,
          nets: v.subnets.map((n) => n.cidr).join(', '),
          fips: v.fips.length || 'None',
          ck,
          ckBg,
          ckFg,
          open: () => this.edit(v),
        };
      }),
      checks: checks
        .slice()
        .sort((a: any, b: any) => ['bad', 'warn', 'ok'].indexOf(a.lvl) - ['bad', 'warn', 'ok'].indexOf(b.lvl))
        .map((c: any) => ({ st: VPC_LVL[c.lvl][0], bg: VPC_LVL[c.lvl][1], fg: VPC_LVL[c.lvl][2], t: c.t, d: c.d })),
    };
    if (s.tab === 'edit' && s.d) Object.assign(out, this.editVals());
    if (s.tab === 'under') Object.assign(out, this.underVals(), this.extVals());
    if (s.tab === 'import') Object.assign(out, this.importVals());
    return out;
  }
  editVals() {
    const s = this.state,
      d = s.d,
      V = S.vpc,
      up = (o: any) => this.setState({ d: { ...d, ...o }, del: false }),
      nonat = d.mode === 'nonat',
      x = vExt(d.ext);
    const setL = (k: string, i: any, o: { stretch: boolean }) => up({ [k]: d[k].map((r: any, j: number) => (j === i ? { ...r, ...o } : r)) }),
      setB = (k: string, i: any, o: any) => up({ bgp: { ...d.bgp, [k]: d.bgp[k].map((r: any, j: number) => (j === i ? { ...r, ...o } : r)) } });
    const others = V!.list.filter((v) => v.id !== d.id),
      bad: string[] = [];
    const nets = d.subnets.map((n: any, i: number) => {
      const c = cidrOf(n.cidr),
        lbl = n.name.trim() || 'subnet ' + (i + 1);
      let msg = '',
        red = true;
      if (n.cidr.trim() && (!c || !c.ok)) msg = c ? 'Write the start of the range: ' + c.text + '.' : 'Not a range, such as 10.100.20.0/24 (from /16 to /30).';
      else if (n.gw.trim() && !vIn(n.gw.trim(), n.cidr)) msg = 'The gateway is not in ' + n.cidr + '.';
      else if (c) {
        const mine = d.subnets.find((o: any, j: number) => j !== i && vOver(o.cidr, n.cidr)),
          other = others.flatMap((v) => v.subnets.filter((o) => vOver(o.cidr, n.cidr)).map((o) => ({ v, o })))[0];
        const phys = S.subnets.concat(V!.externals as any).find((o) => vOver(o.cidr, n.cidr));
        if (mine) msg = 'Overlaps ' + (mine.name || 'another subnet') + ' of this VPC.';
        else if (other && nonat && other.v.mode === 'nonat') msg = 'Also routed in ' + other.v.name + ' (' + other.o.cidr + '): both would be announced through BGP.';
        else if (phys && nonat) msg = 'Overlaps ' + phys.name + ' ' + phys.cidr + ' of the physical network, and this VPC is routed.';
        else if (other) {
          msg = 'Also used in ' + other.v.name + ': allowed, behind NAT.';
          red = false;
        }
      }
      if (msg && red) bad.push(msg);
      return {
        i: i + 1,
        lbl,
        gl: 'Subnet ' + (i + 1) + (n.name.trim() ? ', ' + n.name.trim() : ''),
        nid: 'vn' + i,
        cid: 'vc' + i,
        gid: 'vg' + i,
        sid: 'vs' + i,
        name: n.name,
        cidr: n.cidr,
        gw: n.gw,
        stretch: !!n.stretch,
        onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setL('subnets', i, { name: e.target.value.slice(0, 40) } as any),
        onCidr: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setL('subnets', i, { cidr: e.target.value.trim() } as any),
        onGw: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setL('subnets', i, { gw: e.target.value.trim() } as any),
        onStretch: () => setL('subnets', i, { stretch: !n.stretch }),
        del: () => up({ subnets: d.subnets.filter((_: any, j: number) => j !== i) }),
        dl: 'Remove subnet ' + lbl,
        msg,
        msgBg: red ? '#fde8e6' : '#eef1f8',
        msgFg: red ? '#7a0f15' : '#10237a',
      };
    });
    const row = (k: string, r: any, i: any, extra?: any) => {
      const ipBad = r.ip.trim() && !vIn(r.ip.trim(), x.cidr) ? r.ip.trim() + ' is not in ' + x.name + ' ' + x.cidr + '.' : '';
      if (ipBad) bad.push(ipBad);
      return {
        i: i + 1,
        nid: k + 'n' + i,
        iid: k + 'i' + i,
        aid: k + 'a' + i,
        name: r.name || '',
        ip: r.ip,
        asn: r.asn || '',
        msg: ipBad,
        gl: (k === 'g' ? 'Gateway VM ' : 'BGP peer ') + (i + 1),
        onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setB(k === 'g' ? 'gws' : 'peers', i, { name: e.target.value.slice(0, 40) }),
        onIp: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setB(k === 'g' ? 'gws' : 'peers', i, { ip: e.target.value.trim() }),
        onAsn: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setB('peers', i, { asn: e.target.value.replace(/\D/g, '').slice(0, 10) }),
        del: () => up({ bgp: { ...d.bgp, [k === 'g' ? 'gws' : 'peers']: d.bgp[k === 'g' ? 'gws' : 'peers'].filter((_: any, j: number) => j !== i) } }),
        dl: 'Remove ' + (k === 'g' ? 'gateway VM ' : 'BGP peer ') + (r.name || r.ip || i + 1),
        ...extra,
      };
    };
    const fips = d.fips.map((f: any, i: number) => {
      let msg = '';
      if (f.ext.trim() && !vIn(f.ext.trim(), x.cidr)) msg = f.ext + ' is not in ' + x.name + ' ' + x.cidr + '.';
      else if (f.int.trim() && !d.subnets.some((n: any) => vIn(f.int.trim(), n.cidr))) msg = f.int + ' is in none of the subnets above.';
      else if (f.ext.trim() && others.some((v) => v.fips.some((o) => o.ext === f.ext.trim())))
        msg = f.ext + ' is already a floating IP of ' + others.find((v) => v.fips.some((o) => o.ext === f.ext.trim()))!.name + '.';
      if (msg) bad.push(msg);
      return {
        i: i + 1,
        eid: 'fe' + i,
        iid: 'fi' + i,
        vid: 'fv' + i,
        gl: 'Floating IP ' + (i + 1),
        ext: f.ext,
        int: f.int,
        vm: f.vm,
        msg,
        onExt: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setL('fips', i, { ext: e.target.value.trim() } as any),
        onInt: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setL('fips', i, { int: e.target.value.trim() } as any),
        onVm: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setL('fips', i, { vm: e.target.value.slice(0, 60) } as any),
        del: () => up({ fips: d.fips.filter((_: any, j: number) => j !== i) }),
        dl: 'Remove floating IP ' + (f.ext || i + 1),
      };
    });
    const gws = nonat ? d.bgp.gws.map((g: any, i: number) => row('g', g, i)) : [],
      peers = nonat ? d.bgp.peers.map((p: any, i: number) => row('p', p, i)) : [];
    const name = d.name.trim(),
      taken = others.some((v) => v.name.toLowerCase() === name.toLowerCase());
    const sws = S.elements.filter((e) => [S.vpc!.under.torA, S.vpc!.under.torB].includes(e.id)).map((e) => e.name);
    const path = [
      {
        t: nOf(d.subnets.length, 'subnet', 'subnets'),
        s:
          d.subnets
            .map((n: any) => n.cidr)
            .filter(Boolean)
            .join(', ') || 'None yet',
      },
      { t: name || 'This VPC', s: VPC_PLAT[d.plat] + ', ' + vMode(d) },
    ]
      .concat(
        d.plat === 'nsx' ? [{ t: d.t0 || 'Tier-0', s: 'Tier-0 gateway, on the Edge nodes' }] : [],
        [{ t: x.name, s: x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') }],
        nonat
          ? [
              {
                t: nOf(d.bgp.gws.length, 'BGP gateway', 'BGP gateways'),
                s: 'AS ' + (d.bgp.asn || '?') + ' to ' + (d.bgp.peers.map((p: any) => p.name || p.ip).join(', ') || 'no peer'),
              },
            ]
          : [{ t: 'NAT', s: nOf(d.fips.length, 'floating IP', 'floating IPs') }],
        [
          { t: sws.join(' + ') || 'Top-of-rack switches', s: 'AS ' + (S.vpc!.under.asn || '?') },
          { t: 'Underlay', s: 'TEP ' + (S.vpc!.under.tep || '?') + ', MTU ' + (S.vpc!.under.mtu || '?') },
        ],
      )
      .map((p, i, a) => ({ ...p, more: i < a.length - 1, bg: i === 1 ? '#2a1210' : '#f8f0ef', fg: i === 1 ? '#ffffff' : '#2a1210' }));
    const edErr = !name
      ? 'Give it a name.'
      : taken
        ? 'Another VPC already has this name.'
        : !d.subnets.length
          ? 'Add at least one subnet.'
          : d.subnets.some((n: any) => !n.cidr.trim() || !n.name.trim())
            ? 'Give each subnet a name and a range.'
            : bad[0] || '';
    return {
      edTitle: s.isNew ? 'New VPC' : d.plat === 'nsx' ? 'Tier-1 gateway ' + d.name : 'VPC ' + d.name,
      name: d.name,
      onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ name: e.target.value.replace(/\s/g, '-').slice(0, 63) }),
      plat: d.plat,
      onPlat: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ plat: e.target.value }),
      isNsx: d.plat === 'nsx',
      t0: d.t0 || '',
      onT0: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ t0: e.target.value.slice(0, 63) }),
      isNat: !nonat,
      isNoNat: nonat,
      setNat: () => up({ mode: 'nat', ext: ((V!.externals.find((e) => e.nat) || x) as any).id }),
      setNoNat: () => up({ mode: 'nonat', ext: ((V!.externals.find((e) => !e.nat) || x) as any).id }),
      ext: d.ext,
      onExt: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ ext: e.target.value }),
      exts: V!.externals.filter((e) => e.nat === !nonat).map((e) => ({ id: e.id, name: e.name + ', ' + e.cidr + ', VLAN ' + e.vlan })),
      extHelp: nonat ? 'Its subnets are announced to the switches through this network.' : 'Its floating IPs come from this network.',
      noExts: !V!.externals.some((e) => e.nat === !nonat),
      noExtsText: 'No ' + (nonat ? 'routed' : 'NAT') + ' external network yet: add one in Underlay first.',
      nets,
      addNet: () => up({ subnets: d.subnets.concat({ name: '', cidr: '', gw: '', stretch: false }) }),
      asn: d.bgp.asn || '',
      onAsn: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ bgp: { ...d.bgp, asn: e.target.value.replace(/\D/g, '').slice(0, 10) } }),
      gwHelp:
        d.plat === 'nsx'
          ? 'With NSX, the Tier-0 on the Edge nodes speaks BGP: list its uplink addresses as gateways.'
          : 'The BGP gateway VMs of the VPC, on the external network: two, for when one stops.',
      gws,
      addGw: () => up({ bgp: { ...d.bgp, gws: d.bgp.gws.concat({ name: '', ip: '' }) } }),
      addGwLabel: d.plat === 'nsx' ? 'Add an uplink' : 'Add a gateway VM',
      peers,
      addPeer: () => up({ bgp: { ...d.bgp, peers: d.bgp.peers.concat({ name: '', ip: '', asn: V!.under.asn }) } }),
      fips,
      addFip: () => up({ fips: d.fips.concat({ ext: '', int: '', vm: '' }) }),
      path,
      edErr,
      cantSave: !!edErr || s.busy,
      save: async () => {
        this.setState({ busy: true });
        const r = await act(s.isNew ? 'POST' : 'PUT', `/api/vpcs${s.isNew ? '' : '/' + d.id}`, vpcBody({ ...d, name }), (d.plat === 'nsx' ? 'Tier-1 gateway ' : 'VPC ') + name + ' saved');
        this.setState((r ? { tab: 'list', d: null, busy: false } : { busy: false }) as any);
      },
      back: () => this.setState({ tab: 'list', d: null }),
      canDel: !s.isNew,
      delLabel: s.del ? 'Click again to delete' : 'Delete',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', `/api/vpcs/${d.id}`, undefined, d.name + ' deleted')) this.setState({ tab: 'list', d: null });
      },
    };
  }
  // external networks of the underlay: behind NAT for floating IPs, or routed with BGP
  extVals() {
    const s = this.state,
      V = S.vpc,
      x = s.x,
      up = (o: { nat: boolean }) => this.setState({ x: { ...x, ...o } as any, xDel: false });
    const c = x && cidrOf(x.cidr),
      other = x && V!.externals.find((e) => e.id !== x.id && e.name.toLowerCase() === x.name.trim().toLowerCase());
    const over = x && c && c.ok && V!.externals.find((e) => e.id !== x.id && vOver(e.cidr, x.cidr)),
      users = x && x.id ? V!.list.filter((v) => v.ext === x.id) : [];
    const clash = users.filter((v) => (v.mode === 'nat') !== x!.nat),
      err = !x
        ? ''
        : !x.name.trim()
          ? 'Give it a name.'
          : other
            ? 'Another external network is already called ' + other.name + '.'
            : !x.cidr.trim()
              ? 'Give its range, such as 172.16.100.0/24.'
              : !c || !c.ok
                ? c
                  ? 'Write the start of the range: ' + c.text + '.'
                  : 'Not a range, such as 172.16.100.0/24 (from /16 to /30).'
                : over
                  ? 'Overlaps ' + over.name + ' ' + over.cidr + '.'
                  : x.vlan && (+x.vlan < 1 || +x.vlan > 4094)
                    ? 'A VLAN goes from 1 to 4094.'
                    : clash.length
                      ? clash.map((v) => v.name).join(', ') +
                        ' use' +
                        (clash.length === 1 ? 's' : '') +
                        ' it ' +
                        (x.nat ? 'routed' : 'behind NAT') +
                        ': change ' +
                        (clash.length === 1 ? 'it' : 'them') +
                        ' first.'
                      : '';
    return {
      hasExt: V!.externals.length > 0,
      noExt: !V!.externals.length,
      extRows: V!.externals.map((e) => ({
        name: e.name,
        cidr: e.cidr,
        vlan: e.vlan || 'None',
        kind: e.nat ? 'NAT: floating IPs' : 'No-NAT: routed, BGP',
        used:
          V!.list
            .filter((v) => v.ext === e.id)
            .map((v) => v.name)
            .join(', ') || 'None',
        el: 'Edit ' + e.name,
        edit: () => this.setState({ x: { ...e }, xDel: false }),
      })),
      exOpen: !!x,
      exClosed: !x,
      exTitle: x && x.id ? 'Edit ' + (V!.externals.find((e) => e.id === x.id) || x).name : 'New external network',
      exName: x ? x.name : '',
      onExName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ name: e.target.value.replace(/\s/g, '-').slice(0, 63) } as any),
      exCidr: x ? x.cidr : '',
      onExCidr: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ cidr: e.target.value.trim() } as any),
      exVlan: x ? x.vlan : '',
      onExVlan: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ vlan: e.target.value.replace(/\D/g, '').slice(0, 4) } as any),
      exNat: x ? x.nat : true,
      onExNat: () => up({ nat: !x!.nat }),
      exErr: err,
      exCant: !!err,
      exAdd: () => this.setState({ x: { id: '', name: '', cidr: '', vlan: '', nat: true }, xDel: false }),
      exClose: () => this.setState({ x: null, xDel: false }),
      exCanDel: !!(x && x.id),
      exDelLabel: s.xDel ? 'Click again to delete' : 'Delete',
      exSave: () => this.saveExt({ name: x!.name.trim(), cidr: c!.text, vlan: x!.vlan, nat: x!.nat }),
      exDel: () => {
        if (users.length) return toast('Used by ' + users.map((v) => v.name).join(', ') + '. Change ' + (users.length === 1 ? 'it' : 'them') + ' first.');
        if (!s.xDel) return this.setState({ xDel: true });
        this.delExt();
      },
    };
  }
  async saveExt(e: any) {
    const x = this.state.x;
    if (await act(x!.id ? 'PUT' : 'POST', `/api/vpc-externals${x!.id ? '/' + x!.id : ''}`, e, 'External network ' + e.name + ' saved')) this.setState({ x: null });
  }
  async delExt() {
    const x = this.state.x;
    if (await act('DELETE', `/api/vpc-externals/${x!.id}`, undefined, x!.name + ' deleted')) this.setState({ x: null, xDel: false });
  }
  underVals() {
    const s = this.state,
      V = S.vpc,
      u = s.u || V!.under,
      up = (o: any) => this.setState({ u: { ...u, ...o }, unNote: 'Changes not saved yet' }),
      num = (k: string) => (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ [k]: e.target.value.replace(/\D/g, '').slice(0, 6) });
    const sw = S.elements.filter((e) => /switch/i.test(e.kind)).map((e) => ({ id: e.id, name: e.name }));
    return {
      tep: u.tep,
      onTep: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ tep: e.target.value.trim() }),
      mtu: u.mtu,
      onMtu: num('mtu'),
      hosts: u.hosts,
      onHosts: num('hosts'),
      uasn: u.asn,
      onUasn: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ asn: e.target.value.replace(/\D/g, '').slice(0, 10) }),
      switches: [{ id: '', name: 'None' }].concat(sw),
      torA: u.torA || '',
      torB: u.torB || '',
      onTorA: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ torA: e.target.value }),
      onTorB: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ torB: e.target.value }),
      excl: (
        <Values
          id="un-excl"
          one="Prefix kept out of BGP"
          many="Prefixes kept out of BGP"
          add="Add a prefix"
          list={split(u.excl || '')}
          onList={(l: any) => up({ excl: l.join(', ') })}
          most={30}
          ph="10.100.10.0/24"
          wrong={(x: any) => (cidrOf(x) ? '' : x + ' is not a prefix.')}
        />
      ),
      extRows: V!.externals.map((x) => ({
        name: x.name,
        cidr: x.cidr,
        vlan: x.vlan,
        kind: x.nat ? 'NAT: floating IPs' : 'No-NAT: routed, BGP',
        used:
          V!.list
            .filter((v) => v.ext === x.id)
            .map((v) => v.name)
            .join(', ') || 'None',
      })),
      cantUnder: !s.u || !cidrOf(u.tep) || s.busy,
      unNote: s.unNote,
      saveUnder: async () => {
        this.setState({ busy: true });
        const r = await act('PUT', '/api/underlay', u, 'Underlay saved');
        this.setState((r ? { u: null, unNote: 'Saved', busy: false } : { busy: false }) as any);
      },
    };
  }
  importVals() {
    const s = this.state,
      V = S.vpc,
      sample = () => this.setState({ imText: JSON.stringify((VPC_SAMPLE as any)[s.imSrc], null, 2), imRead: null as any, imErr: '' });
    const read = () => {
      let j;
      try {
        j = JSON.parse(s.imText);
      } catch (e) {
        return this.setState({ imErr: 'This is not JSON: ' + errorText(e), imRead: null as any });
      }
      const cid = (ip: string, len: any) => ip + '/' + len,
        out: any[] = [];
      try {
        if (s.imSrc === 'pc')
          (j.vpcs || []).forEach((v: any) => {
            const ext = (V!.externals.find((x) => (v.externalSubnets || []).some((e: any) => e.name === x.name)) || V!.externals.find((x) => x.nat))?.id;
            out.push({
              id: 'v' + Date.now() + out.length,
              name: v.name,
              plat: 'nutanix',
              mode: (v.externallyRoutablePrefixes || []).length ? 'nonat' : 'nat',
              ext,
              t0: '',
              bgp: { asn: '', gws: [], peers: [] },
              subnets: (j.subnets || [])
                .filter((n: any) => n.vpcName === v.name)
                .map((n: any) => {
                  const c = n.ipConfig[0].ipv4;
                  return { name: n.name, cidr: cid(c.ipSubnet.ip.value, c.ipSubnet.prefixLength), gw: c.defaultGatewayIp?.value || '', stretch: false };
                }),
              fips: (j.floatingIps || []).filter((f: any) => f.vpcName === v.name).map((f: any) => ({ ext: f.floatingIp.ipv4.value, int: f.privateIp, vm: f.vmName || '' })),
            });
          });
        else
          (j.tier1s?.results || []).forEach((t: any) => {
            const segs = (j.segments?.results || []).filter((g: any) => g.connectivity_path === '/infra/tier-1s/' + t.id);
            out.push({
              id: 'v' + Date.now() + out.length,
              name: String(t.display_name).replace(/\s+/g, '-'),
              plat: 'nsx',
              mode: 'nonat',
              ext: V!.externals.find((x) => !x.nat)?.id,
              t0: (t.tier0_path || '').split('/').pop(),
              bgp: { asn: '', gws: [], peers: [] },
              subnets: segs.map((g: any) => {
                const [gw, len] = g.subnets[0].gateway_address.split('/'),
                  c = cidrOf(gw + '/' + len);
                return { name: g.display_name, cidr: c ? c.text : '', gw, stretch: false };
              }),
              fips: [],
            });
          });
      } catch (e) {
        return this.setState({ imErr: 'Some fields are missing: is it the answer of ' + (s.imSrc === 'pc' ? 'Prism Central' : 'NSX') + '?', imRead: null as any });
      }
      this.setState({ imRead: out, imErr: out.length ? '' : 'Nothing to import in it.' });
    };
    const rd = s.imRead || [],
      fresh = rd.filter((v) => !V!.list.some((o) => o.name === v.name));
    return {
      imSrc: s.imSrc,
      onImSrc: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ imSrc: e.target.value, imRead: null as any, imErr: '' }),
      imText: s.imText,
      onImText: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => this.setState({ imText: e.target.value, imRead: null as any }),
      imLint: <LintNote key="iml" call={call} kind="json" text={s.imText} what="The answer" />, // 2.3c: checked as typed
      imHelp:
        s.imSrc === 'pc'
          ? 'GET /api/networking/v4.0/config/vpcs, /subnets and /floating-ips of Prism Central, together.'
          : 'GET /policy/api/v1/infra/tier-1s and /infra/segments of NSX Manager, together.',
      imSample: sample,
      imRead: read,
      imCant: !s.imText.trim(),
      imErr: s.imErr,
      imHas: rd.length > 0,
      imTitle: 'Found ' + nOf(rd.length, 'VPC', 'VPCs') + (rd.length - fresh.length ? ', ' + (rd.length - fresh.length) + ' already here, kept as they are' : ''),
      imList: rd.map(
        (v) =>
          v.name +
          ': ' +
          vMode(v) +
          ', ' +
          v.subnets.map((n: any) => n.name + ' ' + n.cidr).join(', ') +
          (v.fips.length ? ', ' + nOf(v.fips.length, 'floating IP', 'floating IPs') : '') +
          (V!.list.some((o) => o.name === v.name) ? ' (already here)' : ''),
      ),
      imDoLabel: fresh.length ? 'Import ' + nOf(fresh.length, 'VPC', 'VPCs') : 'Nothing new',
      imDo: async () => {
        if (!fresh.length) return;
        const r = await act('POST', '/api/vpcs/import', { vpcs: fresh.map(vpcBody) });
        if (r) {
          this.setState({ imRead: null as any, imText: '', tab: 'list' });
          toast(nOf(r.added.length, 'VPC', 'VPCs') + ' imported. Check them in Checks.');
        }
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Vpcs['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Vpcs" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="col gap-24" style={{ maxWidth: '1040px' }}>
          <div role="group" aria-label="Part" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#f8f0ef', alignSelf: 'flex-start' }}>
            {v.tabs?.map((tb, i) => (
              <button
                key={i}
                type="button"
                onClick={tb?.pick}
                aria-pressed={tb?.on}
                style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#2a1210', background: tb?.bg, fontWeight: tb?.fw }}
              >
                {tb?.name}
              </button>
            ))}
          </div>
          {v.tList ? <>{v.fromPrism}</> : null}
          {v.tList ? (
            <section aria-labelledby="vp-list" className="card">
              <div className="row wrap middle between gap-12">
                <h2 id="vp-list" className="m-0 w-700" style={{ fontSize: '20px' }}>
                  VPCs and Tier-1 gateways
                </h2>
                <button type="button" onClick={v.addVpc} className="btn dark" style={{ textDecoration: 'none' }}>
                  Add a VPC
                </button>
              </div>
              <p className="m-0 muted">Each one is an address space of its own: the same range may be used in two of them. The subnets of Network are the underlay.</p>
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '900px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th">
                        Name
                      </th>
                      <th scope="col" className="th">
                        Platform
                      </th>
                      <th scope="col" className="th">
                        Routing
                      </th>
                      <th scope="col" className="th">
                        External network
                      </th>
                      <th scope="col" className="th">
                        Subnets
                      </th>
                      <th scope="col" className="th">
                        Floating IPs
                      </th>
                      <th scope="col" className="th">
                        Checks
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.vpcs?.map((v_, i) =>
                      ((v) => (
                        <tr key={i}>
                          <th scope="row" className="td w-400">
                            <button
                              type="button"
                              onClick={v?.open}
                              className="bad-user w-700 left"
                              style={{ minHeight: '44px', padding: '0', border: '0', background: 'transparent', textDecoration: 'underline' }}
                            >
                              {v?.name}
                            </button>
                          </th>
                          <td className="td">{v?.plat}</td>
                          <td className="td">{v?.mode}</td>
                          <td className="td">{v?.ext}</td>
                          <td className="mono fs-14" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                            {v?.nets}
                          </td>
                          <td className="td">{v?.fips}</td>
                          <td className="td">
                            <span
                              style={{
                                whiteSpace: 'nowrap',
                                padding: '1px 10px',
                                borderRadius: '8px',
                                fontWeight: '600',
                                fontSize: '14px',
                                background: v?.ckBg,
                                color: v?.ckFg,
                              }}
                            >
                              {v?.ck}
                            </span>
                          </td>
                        </tr>
                      ))({ ...v, ...v_ }),
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}
          {v.tEdit ? (
            <section aria-labelledby="vp-ed" className="card">
              <div className="row wrap middle between gap-12">
                <h2 id="vp-ed" className="m-0 w-700" style={{ fontSize: '20px' }}>
                  {v.edTitle}
                </h2>
                <button
                  type="button"
                  onClick={v.back}
                  className="inline-row middle centered w-600 fs-15 border-box ink"
                  style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Back to the list
                </button>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 200px' }}>
                  <label htmlFor="vp-name" className="w-500 fs-15">
                    Name
                  </label>
                  <input
                    id="vp-name"
                    type="text"
                    value={v.name}
                    onChange={v.onName}
                    placeholder="prod-vpc"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
                <div className="min-0 col gap-4" style={{ flex: '1 1 220px' }}>
                  <label htmlFor="vp-plat" className="w-500 fs-15">
                    Platform
                  </label>
                  <select
                    id="vp-plat"
                    value={v.plat}
                    onChange={v.onPlat}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  >
                    <option value="nutanix">Nutanix Flow Virtual Networking (VPC)</option>
                    <option value="nsx">VMware NSX (Tier-1 gateway)</option>
                  </select>
                </div>
                {v.isNsx ? (
                  <div className="min-0 col gap-4" style={{ flex: '1 1 200px' }}>
                    <label htmlFor="vp-t0" className="w-500 fs-15">
                      Tier-0 gateway
                    </label>
                    <input
                      id="vp-t0"
                      type="text"
                      value={v.t0}
                      onChange={v.onT0}
                      placeholder="t0-edge"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                ) : null}
              </div>
              <fieldset className="group col gap-6">
                <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                  Routing to the outside
                </legend>
                <div className="row wrap gap-8">
                  <label htmlFor="vp-nat" className="row middle gap-10" style={{ minHeight: '44px', padding: '0 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                    <input id="vp-nat" type="radio" name="vp-mode" checked={v.isNat} onChange={v.setNat} className="check" />
                    NAT: the subnets stay private, floating IPs reach them
                  </label>
                  <label htmlFor="vp-nonat" className="row middle gap-10" style={{ minHeight: '44px', padding: '0 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                    <input id="vp-nonat" type="radio" name="vp-mode" checked={v.isNoNat} onChange={v.setNoNat} className="check" />
                    No-NAT: the subnets are routed, announced through BGP
                  </label>
                </div>
              </fieldset>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 260px' }}>
                  <label htmlFor="vp-ext" className="w-500 fs-15">
                    External network
                  </label>
                  <select
                    id="vp-ext"
                    value={v.ext}
                    onChange={v.onExt}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  >
                    {v.exts?.map((x: any, i: number) => (
                      <option key={i} value={x?.id}>
                        {x?.name}
                      </option>
                    ))}
                  </select>
                  <span className="fs-14 muted">{v.extHelp}</span>
                  {v.noExts ? (
                    <span role="alert" className="fs-14" style={{ color: '#7a0f15' }}>
                      {v.noExtsText}
                    </span>
                  ) : null}
                </div>
              </div>
              <h3 className="m-0 w-700" style={{ fontSize: '17px' }}>
                Overlay subnets
              </h3>
              {v.nets?.map((n: any, i: number) => (
                <div key={i} role="group" aria-label={n?.gl} className="row wrap bottom gap-10" style={{ padding: '12px', borderRadius: '12px', background: '#fbf6f5' }}>
                  <div className="min-0 col gap-4" style={{ flex: '1 1 140px' }}>
                    <label htmlFor={n?.nid} className="w-500 fs-15">
                      {'Name of subnet '}
                      {n?.i}
                    </label>
                    <input
                      id={n?.nid}
                      type="text"
                      value={n?.name}
                      onChange={n?.onName}
                      placeholder="app"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                  <div className="min-0 col gap-4" style={{ flex: '1 1 170px' }}>
                    <label htmlFor={n?.cid} className="w-500 fs-15">
                      {'Range of '}
                      {n?.lbl}
                    </label>
                    <input
                      id={n?.cid}
                      type="text"
                      value={n?.cidr}
                      onChange={n?.onCidr}
                      placeholder="10.100.20.0/24"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink mono fs-14"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                  <div className="min-0 col gap-4" style={{ flex: '1 1 150px' }}>
                    <label htmlFor={n?.gid} className="w-500 fs-15">
                      {'Gateway of '}
                      {n?.lbl}
                    </label>
                    <input
                      id={n?.gid}
                      type="text"
                      value={n?.gw}
                      onChange={n?.onGw}
                      placeholder="10.100.20.1"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink mono fs-14"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                  <label htmlFor={n?.sid} className="row middle gap-10" style={{ minHeight: '44px', padding: '0 12px', borderRadius: '12px', background: '#ffffff', border: '1px solid #ecd9d7' }}>
                    <input id={n?.sid} type="checkbox" checked={n?.stretch} onChange={n?.onStretch} className="check" />
                    Stretched to the other site (VTEP)
                  </label>
                  <button
                    type="button"
                    onClick={n?.del}
                    aria-label={n?.dl}
                    className="inline-row middle centered w-600 fs-15 border-box bad-user"
                    style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e6bdb9', background: '#ffffff' }}
                  >
                    Remove
                  </button>
                  {n?.msg ? (
                    <p
                      style={{
                        flex: '1 0 100%',
                        margin: '0',
                        padding: '12px 14px',
                        borderRadius: '12px',
                        fontSize: '15px',
                        background: n?.msgBg,
                        color: n?.msgFg,
                      }}
                    >
                      {n?.msg}
                    </p>
                  ) : null}
                </div>
              ))}
              <div>
                <button
                  type="button"
                  onClick={v.addNet}
                  className="inline-row middle centered w-600 fs-15 border-box ink"
                  style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Add a subnet
                </button>
              </div>
              {v.isNoNat ? (
                <>
                  <h3 className="m-0 w-700" style={{ fontSize: '17px' }}>
                    BGP
                  </h3>
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-4" style={{ flex: '0 1 200px' }}>
                      <label htmlFor="vp-asn" className="w-500 fs-15">
                        AS number of the VPC
                      </label>
                      <input
                        id="vp-asn"
                        type="text"
                        value={v.asn}
                        onChange={v.onAsn}
                        placeholder="65101"
                        autoComplete="off"
                        spellCheck="false"
                        className="border-box same-font ink mono fs-14"
                        style={{
                          width: '100%',
                          minHeight: '44px',
                          padding: '0 12px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                        }}
                      />
                    </div>
                  </div>
                  <p className="m-0 muted fs-15">{v.gwHelp}</p>
                  {v.gws?.map((g: any, i: number) => (
                    <div key={i} role="group" aria-label={g?.gl} className="row wrap bottom gap-10" style={{ padding: '12px', borderRadius: '12px', background: '#fbf6f5' }}>
                      <div className="min-0 col gap-4" style={{ flex: '1 1 160px' }}>
                        <label htmlFor={g?.nid} className="w-500 fs-15">
                          {'Gateway VM '}
                          {g?.i}
                        </label>
                        <input
                          id={g?.nid}
                          type="text"
                          value={g?.name}
                          onChange={g?.onName}
                          placeholder="bgp-gw-a"
                          autoComplete="off"
                          spellCheck="false"
                          className="border-box same-font ink"
                          style={{
                            width: '100%',
                            minHeight: '44px',
                            padding: '0 12px',
                            background: '#ffffff',
                            border: '1px solid #a0827f',
                            borderRadius: '12px',
                          }}
                        />
                      </div>
                      <div className="min-0 col gap-4" style={{ flex: '1 1 200px' }}>
                        <label htmlFor={g?.iid} className="w-500 fs-15">
                          Its address, on the external network
                        </label>
                        <input
                          id={g?.iid}
                          type="text"
                          value={g?.ip}
                          onChange={g?.onIp}
                          placeholder="172.16.100.11"
                          autoComplete="off"
                          spellCheck="false"
                          className="border-box same-font ink mono fs-14"
                          style={{
                            width: '100%',
                            minHeight: '44px',
                            padding: '0 12px',
                            background: '#ffffff',
                            border: '1px solid #a0827f',
                            borderRadius: '12px',
                          }}
                        />
                      </div>
                      <button
                        type="button"
                        onClick={g?.del}
                        aria-label={g?.dl}
                        className="inline-row middle centered w-600 fs-15 border-box bad-user"
                        style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e6bdb9', background: '#ffffff' }}
                      >
                        Remove
                      </button>
                      {g?.msg ? (
                        <p className="m-0 fs-15" style={{ flex: '1 0 100%', padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                          {g?.msg}
                        </p>
                      ) : null}
                    </div>
                  ))}
                  <div>
                    <button
                      type="button"
                      onClick={v.addGw}
                      className="inline-row middle centered w-600 fs-15 border-box ink"
                      style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                    >
                      {v.addGwLabel}
                    </button>
                  </div>
                  {v.peers?.map((pe: any, i: number) => (
                    <div key={i} role="group" aria-label={pe?.gl} className="row wrap bottom gap-10" style={{ padding: '12px', borderRadius: '12px', background: '#fbf6f5' }}>
                      <div className="min-0 col gap-4" style={{ flex: '1 1 150px' }}>
                        <label htmlFor={pe?.nid} className="w-500 fs-15">
                          {'Peer '}
                          {pe?.i}
                        </label>
                        <input
                          id={pe?.nid}
                          type="text"
                          value={pe?.name}
                          onChange={pe?.onName}
                          placeholder="sw-leaf-a"
                          autoComplete="off"
                          spellCheck="false"
                          className="border-box same-font ink"
                          style={{
                            width: '100%',
                            minHeight: '44px',
                            padding: '0 12px',
                            background: '#ffffff',
                            border: '1px solid #a0827f',
                            borderRadius: '12px',
                          }}
                        />
                      </div>
                      <div className="min-0 col gap-4" style={{ flex: '1 1 170px' }}>
                        <label htmlFor={pe?.iid} className="w-500 fs-15">
                          {'Address of peer '}
                          {pe?.i}
                        </label>
                        <input
                          id={pe?.iid}
                          type="text"
                          value={pe?.ip}
                          onChange={pe?.onIp}
                          placeholder="172.16.100.2"
                          autoComplete="off"
                          spellCheck="false"
                          className="border-box same-font ink mono fs-14"
                          style={{
                            width: '100%',
                            minHeight: '44px',
                            padding: '0 12px',
                            background: '#ffffff',
                            border: '1px solid #a0827f',
                            borderRadius: '12px',
                          }}
                        />
                      </div>
                      <div className="min-0 col gap-4" style={{ flex: '0 1 160px' }}>
                        <label htmlFor={pe?.aid} className="w-500 fs-15">
                          {'AS number of peer '}
                          {pe?.i}
                        </label>
                        <input
                          id={pe?.aid}
                          type="text"
                          value={pe?.asn}
                          onChange={pe?.onAsn}
                          placeholder="65001"
                          autoComplete="off"
                          spellCheck="false"
                          className="border-box same-font ink mono fs-14"
                          style={{
                            width: '100%',
                            minHeight: '44px',
                            padding: '0 12px',
                            background: '#ffffff',
                            border: '1px solid #a0827f',
                            borderRadius: '12px',
                          }}
                        />
                      </div>
                      <button
                        type="button"
                        onClick={pe?.del}
                        aria-label={pe?.dl}
                        className="inline-row middle centered w-600 fs-15 border-box bad-user"
                        style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e6bdb9', background: '#ffffff' }}
                      >
                        Remove
                      </button>
                      {pe?.msg ? (
                        <p className="m-0 fs-15" style={{ flex: '1 0 100%', padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                          {pe?.msg}
                        </p>
                      ) : null}
                    </div>
                  ))}
                  <div>
                    <button
                      type="button"
                      onClick={v.addPeer}
                      className="inline-row middle centered w-600 fs-15 border-box ink"
                      style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                    >
                      Add a BGP peer
                    </button>
                  </div>
                </>
              ) : null}
              <h3 className="m-0 w-700" style={{ fontSize: '17px' }}>
                Floating IPs
              </h3>
              <p className="m-0 muted fs-15">An address of the external network that reaches one address inside, such as a load balancer.</p>
              {v.fips?.map((fp: any, i: number) => (
                <div key={i} role="group" aria-label={fp?.gl} className="row wrap bottom gap-10" style={{ padding: '12px', borderRadius: '12px', background: '#fbf6f5' }}>
                  <div className="min-0 col gap-4" style={{ flex: '1 1 170px' }}>
                    <label htmlFor={fp?.eid} className="w-500 fs-15">
                      {'External address '}
                      {fp?.i}
                    </label>
                    <input
                      id={fp?.eid}
                      type="text"
                      value={fp?.ext}
                      onChange={fp?.onExt}
                      placeholder="192.168.50.20"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink mono fs-14"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                  <div className="min-0 col gap-4" style={{ flex: '1 1 150px' }}>
                    <label htmlFor={fp?.iid} className="w-500 fs-15">
                      Address inside
                    </label>
                    <input
                      id={fp?.iid}
                      type="text"
                      value={fp?.int}
                      onChange={fp?.onInt}
                      placeholder="10.0.0.15"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink mono fs-14"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                  <div className="min-0 col gap-4" style={{ flex: '1 1 150px' }}>
                    <label htmlFor={fp?.vid} className="w-500 fs-15">
                      For
                    </label>
                    <input
                      id={fp?.vid}
                      type="text"
                      value={fp?.vm}
                      onChange={fp?.onVm}
                      placeholder="dev-web01"
                      autoComplete="off"
                      spellCheck="false"
                      className="border-box same-font ink"
                      style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                    />
                  </div>
                  <button
                    type="button"
                    onClick={fp?.del}
                    aria-label={fp?.dl}
                    className="inline-row middle centered w-600 fs-15 border-box bad-user"
                    style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #e6bdb9', background: '#ffffff' }}
                  >
                    Remove
                  </button>
                  {fp?.msg ? (
                    <p className="m-0 fs-15" style={{ flex: '1 0 100%', padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                      {fp?.msg}
                    </p>
                  ) : null}
                </div>
              ))}
              <div>
                <button
                  type="button"
                  onClick={v.addFip}
                  className="inline-row middle centered w-600 fs-15 border-box ink"
                  style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Add a floating IP
                </button>
              </div>
              <h3 className="m-0 w-700" style={{ fontSize: '17px' }}>
                Path to the switches
              </h3>
              <ol aria-label="Path to the switches" className="m-0 row wrap middle gap-6" style={{ padding: '0', listStyle: 'none' }}>
                {v.path?.map((pa: any, i: number) => (
                  <li key={i} className="row middle gap-6">
                    <span style={{ padding: '8px 12px', borderRadius: '12px', background: pa?.bg, color: pa?.fg, fontSize: '14px' }}>
                      <span className="block w-700">{pa?.t}</span>
                      <span className="block">{pa?.s}</span>
                    </span>
                    {pa?.more ? (
                      <span aria-hidden="true" className="w-700" style={{ color: '#a0827f' }}>
                        →
                      </span>
                    ) : null}
                  </li>
                ))}
              </ol>
              {v.edErr ? (
                <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                  {v.edErr}
                </p>
              ) : null}
              <div className="row wrap gap-8">
                <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
                  Save
                </button>
                <button type="button" onClick={v.back} className="btn" style={{ textDecoration: 'none' }}>
                  Cancel
                </button>
                {v.canDel ? (
                  <button
                    type="button"
                    onClick={v.del}
                    className="inline-row middle centered gap-8 w-600 border-box bad-user"
                    style={{
                      minHeight: '46px',
                      padding: '0 20px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      border: '1px solid #ecd9d7',
                      background: '#ffffff',
                      borderColor: '#e6bdb9',
                    }}
                  >
                    {v.delLabel}
                  </button>
                ) : null}
              </div>
            </section>
          ) : null}
          {v.tUnder ? (
            <section aria-labelledby="vp-un" className="card">
              <h2 id="vp-un" className="m-0 w-700" style={{ fontSize: '20px' }}>
                Underlay
              </h2>
              <p className="m-0 muted">The physical network under the VPCs: the TEP (VTEP) addresses of the hosts, the MTU, the top-of-rack pair and its AS number.</p>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 220px' }}>
                  <label htmlFor="un-tep" className="w-500 fs-15">
                    TEP pool (VTEP addresses of the hosts)
                  </label>
                  <input
                    id="un-tep"
                    type="text"
                    value={v.tep}
                    onChange={v.onTep}
                    placeholder="10.50.0.0/24"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink mono fs-14"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
                <div className="min-0 col gap-4" style={{ flex: '0 1 160px' }}>
                  <label htmlFor="un-mtu" className="w-500 fs-15">
                    MTU of the underlay
                  </label>
                  <input
                    id="un-mtu"
                    type="text"
                    value={v.mtu}
                    onChange={v.onMtu}
                    placeholder="9000"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink mono fs-14"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
                <div className="min-0 col gap-4" style={{ flex: '0 1 160px' }}>
                  <label htmlFor="un-hosts" className="w-500 fs-15">
                    Hosts with a TEP
                  </label>
                  <input
                    id="un-hosts"
                    type="text"
                    value={v.hosts}
                    onChange={v.onHosts}
                    placeholder="8"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink mono fs-14"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
                <div className="min-0 col gap-4" style={{ flex: '0 1 180px' }}>
                  <label htmlFor="un-asn" className="w-500 fs-15">
                    AS number of the switches
                  </label>
                  <input
                    id="un-asn"
                    type="text"
                    value={v.uasn}
                    onChange={v.onUasn}
                    placeholder="65001"
                    autoComplete="off"
                    spellCheck="false"
                    className="border-box same-font ink mono fs-14"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  />
                </div>
              </div>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 220px' }}>
                  <label htmlFor="un-tora" className="w-500 fs-15">
                    Top-of-rack switch A
                  </label>
                  <select
                    id="un-tora"
                    value={v.torA}
                    onChange={v.onTorA}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  >
                    {v.switches?.map((sw: any, i: number) => (
                      <option key={i} value={sw?.id}>
                        {sw?.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="min-0 col gap-4" style={{ flex: '1 1 220px' }}>
                  <label htmlFor="un-torb" className="w-500 fs-15">
                    Top-of-rack switch B
                  </label>
                  <select
                    id="un-torb"
                    value={v.torB}
                    onChange={v.onTorB}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  >
                    {v.switches?.map((sw: any, i: number) => (
                      <option key={i} value={sw?.id}>
                        {sw?.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="col gap-4">
                <label htmlFor="un-excl" className="w-500 fs-15">
                  Prefixes kept out of BGP
                </label>
                {v.excl}
                <span className="fs-14 muted">One prefix in each box. A subnet stretched to the other site must be here, or both sites announce it.</span>
              </div>
              <div className="row wrap gap-8">
                <button type="button" onClick={v.saveUnder} disabled={v.cantUnder} className="btn dark" style={{ textDecoration: 'none' }}>
                  Save the underlay
                </button>
                <span aria-live="polite" className="fs-14 muted" style={{ alignSelf: 'center' }}>
                  {v.unNote}
                </span>
              </div>
              <h3 className="m-0 w-700" style={{ fontSize: '17px' }}>
                External networks
              </h3>
              <p className="m-0 muted">The networks of the underlay that VPCs reach the outside through: behind NAT, for floating IPs, or routed with BGP.</p>
              {v.hasExt ? (
                <div className="scroll-x">
                  <table className="t left" style={{ width: '100%', minWidth: '640px' }}>
                    <thead>
                      <tr>
                        <th scope="col" className="th">
                          Name
                        </th>
                        <th scope="col" className="th">
                          Range
                        </th>
                        <th scope="col" className="th">
                          VLAN
                        </th>
                        <th scope="col" className="th">
                          Used for
                        </th>
                        <th scope="col" className="th">
                          VPCs
                        </th>
                        <th scope="col" className="th">
                          <span style={{ position: 'absolute', width: '1px', height: '1px', overflow: 'hidden', clip: 'rect(0 0 0 0)' }}>Change</span>
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {v.extRows?.map((x: any, i: number) => (
                        <tr key={i}>
                          <th scope="row" className="td">
                            {x?.name}
                          </th>
                          <td className="mono fs-14" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                            {x?.cidr}
                          </td>
                          <td className="td">{x?.vlan}</td>
                          <td className="td">{x?.kind}</td>
                          <td className="td">{x?.used}</td>
                          <td className="td right">
                            <button
                              type="button"
                              onClick={x?.edit}
                              aria-label={x?.el}
                              className="inline-row middle centered w-600 fs-15 border-box ink"
                              style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                            >
                              Edit
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
              {v.noExt ? <p className="m-0 muted">No external network yet. Add the one your VPCs use.</p> : null}
              {v.exOpen ? (
                <div role="group" aria-label={v.exTitle} className="col wrap gap-10" style={{ padding: '12px', borderRadius: '12px', background: '#fbf6f5', alignItems: 'stretch' }}>
                  <span className="w-700">{v.exTitle}</span>
                  <div className="row wrap gap-10">
                    <div className="min-0 col gap-4" style={{ flex: '1 1 180px' }}>
                      <label htmlFor="ex-name" className="w-500 fs-15">
                        Name
                      </label>
                      <input
                        id="ex-name"
                        type="text"
                        value={v.exName}
                        onChange={v.onExName}
                        placeholder="ext-routed"
                        autoComplete="off"
                        spellCheck="false"
                        className="border-box same-font ink"
                        style={{
                          width: '100%',
                          minHeight: '44px',
                          padding: '0 12px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                        }}
                      />
                    </div>
                    <div className="min-0 col gap-4" style={{ flex: '1 1 180px' }}>
                      <label htmlFor="ex-cidr" className="w-500 fs-15">
                        Range
                      </label>
                      <input
                        id="ex-cidr"
                        type="text"
                        value={v.exCidr}
                        onChange={v.onExCidr}
                        placeholder="172.16.100.0/24"
                        autoComplete="off"
                        spellCheck="false"
                        className="border-box same-font ink mono fs-14"
                        style={{
                          width: '100%',
                          minHeight: '44px',
                          padding: '0 12px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                        }}
                      />
                    </div>
                    <div className="min-0 col gap-4" style={{ flex: '0 1 120px' }}>
                      <label htmlFor="ex-vlan" className="w-500 fs-15">
                        VLAN
                      </label>
                      <input
                        id="ex-vlan"
                        type="text"
                        value={v.exVlan}
                        onChange={v.onExVlan}
                        inputMode="numeric"
                        maxLength={'4' as any}
                        placeholder="1 to 4094"
                        autoComplete="off"
                        spellCheck="false"
                        className="border-box same-font ink mono fs-14"
                        style={{
                          width: '100%',
                          minHeight: '44px',
                          padding: '0 12px',
                          background: '#ffffff',
                          border: '1px solid #a0827f',
                          borderRadius: '12px',
                        }}
                      />
                    </div>
                  </div>
                  <label htmlFor="ex-nat" className="row middle gap-10" style={{ minHeight: '44px', padding: '0 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                    <input id="ex-nat" type="checkbox" checked={v.exNat} onChange={v.onExNat} className="check" />
                    Behind NAT, for floating IPs. Untick for a routed network, with BGP.
                  </label>
                  {v.exErr ? (
                    <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                      {v.exErr}
                    </p>
                  ) : null}
                  <div className="row wrap gap-8">
                    <button type="button" onClick={v.exSave} disabled={v.exCant} className="btn dark" style={{ textDecoration: 'none' }}>
                      Save the network
                    </button>
                    <button type="button" onClick={v.exClose} className="btn" style={{ textDecoration: 'none' }}>
                      Cancel
                    </button>
                    {v.exCanDel ? (
                      <button
                        type="button"
                        onClick={v.exDel}
                        className="inline-row middle centered gap-8 w-600 border-box bad-user"
                        style={{
                          minHeight: '46px',
                          padding: '0 20px',
                          borderRadius: '12px',
                          textDecoration: 'none',
                          border: '1px solid #ecd9d7',
                          background: '#ffffff',
                          borderColor: '#e6bdb9',
                        }}
                      >
                        {v.exDelLabel}
                      </button>
                    ) : null}
                  </div>
                </div>
              ) : null}
              {v.exClosed ? (
                <div>
                  <button type="button" onClick={v.exAdd} className="btn" style={{ textDecoration: 'none' }}>
                    Add an external network
                  </button>
                </div>
              ) : null}
            </section>
          ) : null}
          {v.tChecks ? (
            <section aria-labelledby="vp-ck" className="card">
              <h2 id="vp-ck" className="m-0 w-700" style={{ fontSize: '20px' }}>
                Checks
              </h2>
              <p className="m-0 muted">What often breaks an overlay, checked against everything above.</p>
              <ul aria-label="Checks" className="m-0 col gap-8" style={{ padding: '0', listStyle: 'none' }}>
                {v.checks?.map((c, i) => (
                  <li
                    key={i}
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: '12px',
                      padding: '12px 14px',
                      borderRadius: '12px',
                      background: c?.bg,
                      color: c?.fg,
                    }}
                  >
                    <span
                      style={{
                        whiteSpace: 'nowrap',
                        padding: '1px 10px',
                        borderRadius: '8px',
                        fontWeight: '600',
                        fontSize: '14px',
                        background: '#ffffff',
                        color: c?.fg,
                      }}
                    >
                      {c?.st}
                    </span>
                    <span>
                      <span className="block w-700">{c?.t}</span>
                      <span className="block fs-15">{c?.d}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          {v.tImport ? (
            <section aria-labelledby="vp-im" className="card">
              <h2 id="vp-im" className="m-0 w-700" style={{ fontSize: '20px' }}>
                Import
              </h2>
              <p className="m-0 muted">
                {'Nothing to import for a Prism Central or an NSX Manager that '}
                {v.app}
                {
                  ' reads: the VPCs or the Tier-1 gateways, their subnets, the floating IPs of Prism Central and the external networks come by themselves. Add it in Components, with a read-only account. Import is for one that '
                }
                {v.app}
                {' cannot reach: paste the JSON answer of its API here.'}
              </p>
              <div className="row wrap gap-12">
                <div className="min-0 col gap-4" style={{ flex: '1 1 260px' }}>
                  <label htmlFor="im-src" className="w-500 fs-15">
                    From
                  </label>
                  <select
                    id="im-src"
                    value={v.imSrc}
                    onChange={v.onImSrc}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '44px', padding: '0 12px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
                  >
                    <option value="nsx">An NSX Manager that cannot be reached, Policy API</option>
                    <option value="pc">A Prism Central that cannot be reached, networking API v4</option>
                  </select>
                </div>
              </div>
              <div className="col gap-4">
                <label htmlFor="im-json" className="w-500 fs-15">
                  Their answer, as JSON
                </label>
                <textarea
                  id="im-json"
                  value={v.imText}
                  onChange={v.onImText}
                  rows={'8' as any}
                  spellCheck="false"
                  className="border-box same-font ink mono fs-14"
                  style={{ width: '100%', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px', padding: '10px 12px', minHeight: '160px' }}
                />
                {v.imLint}
                <span className="fs-14 muted">{v.imHelp}</span>
              </div>
              <div className="row wrap gap-8">
                <button type="button" onClick={v.imSample} className="btn" style={{ textDecoration: 'none' }}>
                  Use a sample
                </button>
                <button type="button" onClick={v.imRead} disabled={v.imCant} className="btn dark" style={{ textDecoration: 'none' }}>
                  Read it
                </button>
              </div>
              {v.imErr ? (
                <p role="alert" className="m-0 fs-15" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                  {v.imErr}
                </p>
              ) : null}
              {v.imHas ? (
                <div className="col gap-8">
                  <span className="w-600">{v.imTitle}</span>
                  <ul aria-label="To import" className="m-0 col gap-4 fs-15" style={{ paddingLeft: '20px' }}>
                    {v.imList?.map((il: any, i: number) => (
                      <li key={i}>{il}</li>
                    ))}
                  </ul>
                  <div className="row wrap gap-8">
                    <button type="button" onClick={v.imDo} className="btn dark" style={{ textDecoration: 'none' }}>
                      {v.imDoLabel}
                    </button>
                  </div>
                </div>
              ) : null}
            </section>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
