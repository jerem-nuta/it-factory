import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, allGroups, call, groupOpts } from '../core/api';
import { elOf } from '../core/comps';
import { RNAME, cidrOf, gName, ip2n, isV4, netKinds, rightOn } from '../core/nets';
import { Base, catOpt } from '../core/page';
import { go } from '../core/router';
import { S, readOnly, roToast, toast, uniq } from '../core/state';
import { persons } from '../core/teams';
import type { ChangeEvent } from 'react';
import type { Ip, StateAliase, StateCheck, StateGiven, StateNdb, StateScan, StateStretch } from '../core/answers';

export interface SubnetEditD {
  ranges: { el: string; id?: string; to: string; from: string; note?: string; type: string }[];
  free?: boolean;
  freeAt?: string;
  room?: number;
  stretch?: StateStretch;
  given?: StateGiven;
  checks?: StateCheck[];
  ndb?: StateNdb[];
  id?: string;
  name?: string;
  cidr?: string;
  gw?: string;
  vlan?: string;
  cloud?: string;
  who?: string;
  groups?: string[];
  user?: string;
  right?: string;
  my?: string;
  envs?: string[];
  els?: string[];
  ips?: Ip[];
  scan?: StateScan;
  aliases?: StateAliase[];
}
export interface SubnetEditState {
  scanNow?: boolean;
  add?: any;
  aq?: string;
  ekind?: string;
  busy?: boolean;
  d?: SubnetEditD;
}

export class SubnetEdit extends Base<SubnetEditState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return this.props.page === 'MySubnet' ? MySubnetView(v) : SubnetEditView(v);
  }
  constructor(p: any) {
    super(p);
    const x = S.subnets.find((k) => k.id === S.netEdit),
      ok = x && rightOn(x) === 'manage';
    (this as any).adm = p.page === 'SubnetEdit';
    (this as any).old = ok ? x : null;
    if (!ok && !(this as any).adm) setTimeout(() => go('Network'));
    allGroups();
    this.state = {
      scanNow: true,
      add: null,
      aq: '',
      ekind: 'VMware cluster',
      busy: false,
      d: ((this as any).old
        ? { ...x, ranges: x!.ranges.map((r) => ({ ...r })) }
        : { name: '', cidr: '', gw: '', vlan: '', who: 'all', groups: [], user: '', right: 'take', envs: [], els: [], ranges: [], ips: [] }) as any,
    };
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      c = cidrOf(d!.cidr),
      up = (o: any) => this.setState((z: any) => ({ d: { ...z.d, ...o } })),
      num = (e: ChangeEvent<HTMLInputElement, HTMLInputElement>) => e.target.value.replace(/\D/g, '').slice(0, 4);
    const inside = (n: number) => c && n >= c.lo && n <= c.hi,
      outIps = c ? d!.ips!.filter((i: any) => !inside(ip2n(i.ip))).length : 0,
      lap = c && S.subnets.find((x) => (!(this as any).old || x.id !== (this as any).old.id) && cidrOf(x.cidr)!.lo <= c.hi && cidrOf(x.cidr)!.hi >= c.lo);
    const cidrErr = !d!.cidr!.trim()
      ? ''
      : !c
        ? 'Enter a CIDR from /16 to /30, such as 192.168.10.0/24.'
        : !c.ok
          ? 'This subnet starts at ' + c.text + '.'
          : outIps
            ? outIps + (outIps === 1 ? ' taken address' : ' taken addresses') + ' would be outside this subnet. Release ' + (outIps === 1 ? 'it' : 'them') + ' first.'
            : '';
    const gwErr =
      d!.gw!.trim() && c && (!isV4(d!.gw!.trim()) || !inside(ip2n(d!.gw!.trim())) || [c.lo, c.hi].includes(ip2n(d!.gw!.trim())))
        ? 'The gateway must be an address inside the subnet.'
        : d!.vlan && (+d!.vlan < 1 || +d!.vlan > 4094)
          ? 'The VLAN must be from 1 to 4094.'
          : '';
    const whoErr =
      d!.who === 'group' && !d!.groups!.length
        ? (this as any).old && (this as any).old.who === 'group' && !(this as any).old.groups.length
          ? '' // 2.5a: created in IT operations for the admins only
          : 'Add at least one group.'
        : d!.who === 'user' && !/^[^@\s]+@[^@\s]+$/.test(d!.user!.trim())
          ? 'Enter the person, such as claire.martin@myhomelab.local.'
          : '';
    const span = (r: any) => (isV4(r.from.trim()) && isV4(r.to.trim()) ? [ip2n(r.from.trim()), ip2n(r.to.trim())] : null);
    const rErr = (r: any, i: any) => {
      const p = span(r);
      if (!r.from.trim() || !r.to.trim()) return '';
      if (!p) return 'Enter two IP addresses.';
      if (!c) return 'Enter the CIDR of the subnet first.';
      if (p[0] > p[1]) return 'The first address must come before the last.';
      if (!inside(p[0]) || !inside(p[1])) return 'This range is not inside ' + c.text + '.';
      const o = d!.ranges.findIndex((z: any, j: number) => j !== i && span(z) && span(z)![0] <= p[1] && span(z)![1] >= p[0]);
      return o >= 0 ? 'This range overlaps ' + RNAME[d!.ranges[o].type] + ' ' + d!.ranges[o].from + ' to ' + d!.ranges[o].to + '.' : '';
    };
    const todo = (r: any) => !r.from.trim() || !r.to.trim() || (r.type === 'ipam' && !d!.els!.includes(r.el)),
      setR = (i: any, o: any) => up({ ranges: d!.ranges.map((r: any, j: number) => (j === i ? { ...r, ...o } : r)) }),
      addR = (type: string) => () => up({ ranges: d!.ranges.concat({ id: 'r' + Date.now(), type, from: '', to: '', note: '', el: '' }) });
    const addEl = (id: string) => up({ els: uniq(d!.els!.concat(id)) }),
      allG = groupOpts();
    const done = () => {
      if ((this as any).adm) go('NetAdmin');
      else {
        S.netOpen = (this as any).old.id;
        go('Network');
      }
    };
    return {
      adm: (this as any).adm,
      title: (this as any).old ? ((this as any).adm ? 'Edit ' : '') + (this as any).old.name : 'New subnet',
      subtitle: (this as any).adm ? '' : (this as any).old ? (this as any).old.cidr + '. An admin sets its size and who can use it.' : '',
      name: d!.name,
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ name: e.target.value.slice(0, 40) }),
      cidr: d!.cidr,
      onCidr: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ cidr: e.target.value }),
      cidrErr,
      cidrWarn: !cidrErr && lap ? 'Overlaps ' + lap.name + ', ' + lap.cidr + '. Save only if the two networks are separate.' : '',
      gw: d!.gw,
      onGw: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ gw: e.target.value }),
      vlan: d!.vlan,
      onVlan: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ vlan: num(e) }),
      gwErr,
      wAll: d!.who === 'all',
      wGroup: d!.who === 'group',
      wUser: d!.who === 'user',
      wSome: d!.who !== 'all',
      setAll: () => up({ who: 'all', right: 'take' }),
      setGroup: () => up({ who: 'group', right: 'take' }),
      setUser: () => up({ who: 'user', right: 'manage' }),
      whoErr,
      whoAdm: d!.who === 'group' && !d!.groups!.length && !whoErr,
      groups: d!.groups!.map((g: any) => ({ name: gName(g), label: 'Remove group ' + gName(g), remove: () => up({ groups: d!.groups!.filter((z: any) => z !== g) }) })),
      cg: this.combo(
        'cg',
        allG.filter((g) => !d!.groups!.includes(g.id)),
        (id) => up({ groups: d!.groups!.concat(id) }),
      ),
      user: d!.user,
      onUser: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ user: e.target.value }),
      people: persons(),
      rTake: d!.right === 'take',
      rManage: d!.right === 'manage',
      setTake: () => up({ right: 'take' }),
      setManage: () => up({ right: 'manage' }),
      els: d!
        .els!.map(elOf)
        .filter(Boolean)
        .map((e: any) => ({ name: e.name + ', ' + e.kind, label: 'Remove ' + e.name, remove: () => up({ els: d!.els!.filter((z: any) => z !== e.id) }) })),
      senvs: (d!.envs || []).map((name: string) => ({ name, label: 'Remove ' + name, remove: () => up({ envs: d!.envs!.filter((z: any) => z !== name) }) })),
      cen: this.combo('cen', S.envNames.filter((n) => !(d!.envs || []).includes(n)).map(catOpt), (n) => up({ envs: (d!.envs || []).concat(n) })),
      ekind: netKinds().includes(s.ekind as any) ? s.ekind : netKinds()[0],
      netKinds: netKinds(),
      onKind: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ ekind: e.target.value }),
      ce: this.combo(
        'ce',
        S.elements.filter((e) => !d!.els!.includes(e.id)).map((e) => ({ id: e.id, name: e.name, sub: e.kind })),
        addEl,
        (this as any).adm &&
          (async (n) => {
            const r = await act('POST', '/api/elements', { name: n, kind: (netKinds().includes(s.ekind as any) ? s.ekind : netKinds()[0]) as any });
            if (r) addEl(r.id);
          }),
        '',
        'Add',
      ),
      ranges: d!.ranges.map((r: any, i: number) => {
        const p = span(r),
          er = rErr(r, i),
          n = p && !er && r.type !== 'reserved' ? d!.ips!.filter((z: any) => ip2n(z.ip) >= p[0] && ip2n(z.ip) <= p[1]).length : 0;
        return {
          title: RNAME[r.type] + ' range',
          rl: 'Remove ' + RNAME[r.type] + ' range ' + (i + 1),
          fid: 'rf' + i,
          tid: 'rt' + i,
          cid: 'rc' + i,
          nid: 'rn' + i,
          from: r.from,
          to: r.to,
          note: r.note,
          el: d!.els!.includes(r.el) ? r.el : '',
          els: d!.els!.map(elOf).filter(Boolean),
          ipam: r.type === 'ipam',
          reserved: r.type === 'reserved',
          onFrom: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setR(i, { from: e.target.value }),
          onTo: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setR(i, { to: e.target.value }),
          onEl: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setR(i, { el: e.target.value }),
          onNote: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setR(i, { note: e.target.value }),
          remove: () => up({ ranges: d!.ranges.filter((_: any, j: number) => j !== i) }),
          err: er,
          warn: n ? n + (n === 1 ? ' address' : ' addresses') + ' already taken in this range.' : r.type === 'ipam' && !d!.els!.length ? 'Add the cluster under “Used on” first.' : '',
        };
      }),
      addRes: addR('reserved'),
      addDhcp: addR('dhcp'),
      addIpam: addR('ipam'),
      cantSave: s.busy || !d!.name!.trim() || !c || !!cidrErr || !!gwErr || !!whoErr || d!.ranges.some((r: any, i: number) => todo(r) || rErr(r, i)),
      save: async () => {
        if (readOnly()) return roToast();
        this.setState({ busy: true });
        const { name, gw, vlan, who, groups, user, right, envs, els } = d as any,
          r = await act(
            (this as any).old ? 'PUT' : 'POST',
            `/api/subnets${(this as any).old ? '/' + (this as any).old.id : ''}`,
            {
              name: name.trim(),
              cidr: c!.text,
              gw: gw.trim(),
              vlan,
              who,
              groups,
              user: user.trim(),
              right,
              envs: envs || [],
              els,
              ranges: d!.ranges.map((z: any) => ({ type: z.type, from: z.from.trim(), to: z.to.trim(), note: z.note || '', el: z.el || '' })),
            },
            'Subnet saved',
          );
        if (!r) return this.setState({ busy: false });
        if (!(this as any).old && s.scanNow && c!.size <= 1024) {
          try {
            await call('POST', `/api/subnets/${r.id}/scan`, { ping: true, families: (S.scanFamilies || []).map((f) => f.name) });
            S.netOpen = r.id;
            S.netIp = '';
            toast('Subnet saved. The scan has started.');
            go('Network');
            return;
          } catch (e) {
            toast(errorText(e));
          }
        }
        done();
      },
      cancel: done,
      isNew: !(this as any).old,
      scanNow: s.scanNow,
      onScanNow: () => this.setState({ scanNow: !s.scanNow }),
      canDel: (this as any).adm && !!(this as any).old,
      delLabel: 'Delete subnet',
      del: () => {
        location.hash = 'Operations/nets/' + (this as any).old.id; // 2.5d: what uses it, and where to delete it
      },
    };
  }
}

// ---------- what SubnetEdit shows
type Vals = Shown<ReturnType<SubnetEdit['vals']>>;
function SubnetEditView(v: Vals) {
  return (
    <Shell area="admin" page="NetAdmin" banner v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">{v.title}</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            {v.subtitle}
          </p>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          {v.adm ? (
            <div className="col gap-36 min-0">
              {v.adm ? (
                <>
                  <section className="col gap-16 min-0">
                    <h2 className="h2">Subnet</h2>
                    <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                      <label htmlFor="sn" className="w-500">
                        Name
                      </label>
                      <input id="sn" type="text" value={v.name} onChange={v.onName} className="field" />
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                      <label htmlFor="sc" className="w-500">
                        CIDR
                      </label>
                      <input id="sc" type="text" value={v.cidr} onChange={v.onCidr} className="field fs-14 mono" />
                      <span className="fs-14 muted">Such as 192.168.10.0/24.</span>
                    </div>
                    {v.cidrErr ? (
                      <p role="alert" className="m-0 bad fs-15">
                        {v.cidrErr}
                      </p>
                    ) : null}
                    {v.cidrWarn ? (
                      <p className="m-0 fs-15" style={{ color: '#8a4b00' }}>
                        {v.cidrWarn}
                      </p>
                    ) : null}
                    <div className="row wrap gap-12">
                      <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                        <label htmlFor="sg" className="w-500">
                          Gateway
                        </label>
                        <input id="sg" type="text" value={v.gw} onChange={v.onGw} className="field fs-14 mono" />
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 100px' }}>
                        <label htmlFor="sv" className="w-500">
                          VLAN
                        </label>
                        <input id="sv" type="text" value={v.vlan} onChange={v.onVlan} inputMode="numeric" maxLength={'4' as any} placeholder="1 to 4094" className="field fs-14 mono" />
                      </div>
                    </div>
                    {v.gwErr ? (
                      <p role="alert" className="m-0 bad fs-15">
                        {v.gwErr}
                      </p>
                    ) : null}
                  </section>
                  <section className="col gap-16 min-0">
                    <h2 className="h2">Who can use it</h2>
                    <fieldset className="group">
                      <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                        People
                      </legend>
                      <div className="col gap-6">
                        <label htmlFor="wh8908" className="option">
                          <input id="wh8908" type="radio" name="wh" checked={v.wAll} onChange={v.setAll} className="check" />
                          Everyone
                        </label>
                        <label htmlFor="wh1206" className="option">
                          <input id="wh1206" type="radio" name="wh" checked={v.wGroup} onChange={v.setGroup} className="check" />
                          Groups
                        </label>
                        <label htmlFor="wh6057" className="option">
                          <input id="wh6057" type="radio" name="wh" checked={v.wUser} onChange={v.setUser} className="check" />
                          One person
                        </label>
                      </div>
                    </fieldset>
                    {v.wGroup ? (
                      <div className="col gap-8">
                        <span className="w-500">Groups</span>
                        <div className="row wrap gap-8">
                          {v.groups?.map((x: any, i: number) => (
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
                          <button type="button" aria-label="Add a group" aria-expanded={v.cg?.open} onClick={v.cg?.toggle} className="icon-btn dark">
                            <Icon name="plus" />
                          </button>
                        </div>
                        {v.cg?.open ? (
                          <div className="panel">
                            <label htmlFor="cg-q" className="w-500 fs-15">
                              Find a group in your directories
                            </label>
                            <input id="cg-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                            <div role="group" aria-label="Suggestions" className="col gap-2">
                              {v.cg?.opts?.map((o, i) => (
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
                              {v.cg?.none ? (
                                <p className="m-0 muted fs-15">
                                  {'Nothing matches. '}
                                  {v.cg?.hint}
                                </p>
                              ) : null}
                              {v.cg?.canCreate ? (
                                <button
                                  type="button"
                                  onClick={v.cg?.create}
                                  className="accent w-600 left break"
                                  style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #b3161f', borderRadius: '10px', background: '#ffffff' }}
                                >
                                  {v.cg?.createLabel}
                                </button>
                              ) : null}
                            </div>
                          </div>
                        ) : null}
                      </div>
                    ) : null}
                    {v.wUser ? (
                      <>
                        <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                          <label htmlFor="su" className="w-500">
                            Person
                          </label>
                          <input id="su" type="text" value={v.user} onChange={v.onUser} list="people" className="field fs-14 mono" />
                          <span className="fs-14 muted">Their sign-in name with the directory, such as claire.martin@myhomelab.local.</span>
                        </div>
                        <datalist id="people">
                          {v.people?.map((p, i) => (
                            <option key={i} value={p} />
                          ))}
                        </datalist>
                      </>
                    ) : null}
                    {v.wSome ? (
                      <fieldset className="group">
                        <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                          What they can do
                        </legend>
                        <div className="col gap-6">
                          <label htmlFor="rt8351" className="option">
                            <input id="rt8351" type="radio" name="rt" checked={v.rTake} onChange={v.setTake} className="check" />
                            Take free addresses and edit their own
                          </label>
                          <label htmlFor="rt1273" className="option">
                            <input id="rt1273" type="radio" name="rt" checked={v.rManage} onChange={v.setManage} className="check" />
                            Manage the whole subnet
                          </label>
                        </div>
                      </fieldset>
                    ) : null}
                    {v.whoAdm ? <p className="m-0 muted fs-15">No group: only the admins see it. Add a group to open it.</p> : null}
                    {v.whoErr ? (
                      <p role="alert" className="m-0 bad fs-15">
                        {v.whoErr}
                      </p>
                    ) : null}
                  </section>
                </>
              ) : null}
            </div>
          ) : null}
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">Used on</h2>
              <p className="m-0 muted fs-15">Clusters and applications that use this subnet.</p>
              <div className="row wrap gap-8">
                {v.els?.map((x: any, i: number) => (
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
                <button type="button" aria-label="Add a cluster or application" aria-expanded={v.ce?.open} onClick={v.ce?.toggle} className="icon-btn dark">
                  <Icon name="plus" />
                </button>
              </div>
              {v.ce?.open ? (
                <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                  <label htmlFor="ek" className="w-500">
                    Type, for a new one
                  </label>
                  <select id="ek" value={v.ekind} onChange={v.onKind} className="field">
                    {v.netKinds?.map((nk, i) => (
                      <option key={i}>{nk}</option>
                    ))}
                  </select>
                </div>
              ) : null}
              {v.ce?.open ? (
                <div className="panel">
                  <label htmlFor="ce-q" className="w-500 fs-15">
                    Find one, or type a new name
                  </label>
                  <input id="ce-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                  <div role="group" aria-label="Suggestions" className="col gap-2">
                    {v.ce?.opts?.map((o, i) => (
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
                    {v.ce?.none ? (
                      <p className="m-0 muted fs-15">
                        {'Nothing matches. '}
                        {v.ce?.hint}
                      </p>
                    ) : null}
                    {v.ce?.canCreate ? (
                      <button
                        type="button"
                        onClick={v.ce?.create}
                        className="accent w-600 left break"
                        style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #b3161f', borderRadius: '10px', background: '#ffffff' }}
                      >
                        {v.ce?.createLabel}
                      </button>
                    ) : null}
                  </div>
                </div>
              ) : null}
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Environments</h2>
              <div className="row wrap gap-8">
                {v.senvs?.map((x: any, i: number) => (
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
                <button type="button" aria-label="Add an environment" aria-expanded={v.cen?.open} onClick={v.cen?.toggle} className="icon-btn dark">
                  <Icon name="plus" />
                </button>
              </div>
              {v.cen?.open ? (
                <div className="panel">
                  <label htmlFor="cen-q" className="w-500 fs-15">
                    Find an environment
                  </label>
                  <input id="cen-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                  <div role="group" aria-label="Suggestions" className="col gap-2">
                    {v.cen?.opts?.map((o, i) => (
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
                    {v.cen?.none ? (
                      <p className="m-0 muted fs-15">
                        {'Nothing matches. '}
                        {v.cen?.hint}
                      </p>
                    ) : null}
                    {v.cen?.canCreate ? (
                      <button
                        type="button"
                        onClick={v.cen?.create}
                        className="accent w-600 left break"
                        style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #b3161f', borderRadius: '10px', background: '#ffffff' }}
                      >
                        {v.cen?.createLabel}
                      </button>
                    ) : null}
                  </div>
                </div>
              ) : null}
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Ranges</h2>
              <p className="m-0 muted fs-15">People cannot take addresses inside a range.</p>
              {v.ranges?.map((r: any, i: number) => (
                <div key={i} className="col gap-12" style={{ padding: '16px', borderRadius: '16px', background: '#f8f0ef' }}>
                  <div className="row wrap middle gap-12">
                    <strong className="grow w-600">{r?.title}</strong>
                    <button
                      type="button"
                      onClick={r?.remove}
                      aria-label={r?.rl}
                      className="inline-row middle centered bad"
                      style={{ width: '44px', height: '44px', padding: '0', border: '0', borderRadius: '12px', background: 'transparent' }}
                    >
                      <Icon name="close" />
                    </button>
                  </div>
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-6" style={{ flex: '1 1 150px' }}>
                      <label htmlFor={r?.fid} className="w-500">
                        From
                      </label>
                      <input id={r?.fid} type="text" value={r?.from} onChange={r?.onFrom} className="field fs-14 mono" />
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '1 1 150px' }}>
                      <label htmlFor={r?.tid} className="w-500">
                        To
                      </label>
                      <input id={r?.tid} type="text" value={r?.to} onChange={r?.onTo} className="field fs-14 mono" />
                    </div>
                  </div>
                  {r?.ipam ? (
                    <div className="col gap-6">
                      <label htmlFor={r?.cid} className="w-500">
                        For the cluster
                      </label>
                      <select id={r?.cid} value={r?.el} onChange={r?.onEl} className="field">
                        <option value="">Choose</option>
                        {r?.els?.map((o: any, i: number) => (
                          <option key={i} value={o?.id}>
                            {o?.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : null}
                  {r?.reserved ? (
                    <div className="col gap-6">
                      <label htmlFor={r?.nid} className="w-500">
                        Reserved for
                      </label>
                      <input id={r?.nid} type="text" value={r?.note} onChange={r?.onNote} className="field" />
                    </div>
                  ) : null}
                  {r?.err ? (
                    <p role="alert" className="m-0 bad fs-15">
                      {r?.err}
                    </p>
                  ) : null}
                  {r?.warn ? (
                    <p className="m-0 fs-15" style={{ color: '#8a4b00' }}>
                      {r?.warn}
                    </p>
                  ) : null}
                </div>
              ))}
              <div className="row wrap middle gap-8">
                <button type="button" onClick={v.addRes} className="btn" style={{ textDecoration: 'none' }}>
                  <Icon name="plus" />
                  Reserved
                </button>
                <button type="button" onClick={v.addDhcp} className="btn" style={{ textDecoration: 'none' }}>
                  <Icon name="plus" />
                  DHCP
                </button>
                <button type="button" onClick={v.addIpam} className="btn" style={{ textDecoration: 'none' }}>
                  <Icon name="plus" />
                  IPAM
                </button>
              </div>
            </section>
          </div>
        </div>
        {v.isNew ? (
          <label htmlFor="scannow" className="option">
            <input id="scannow" type="checkbox" checked={v.scanNow} onChange={v.onScanNow} className="check" />
            Scan it now: find the addresses already in use
          </label>
        ) : null}
        <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #ecd9d7', paddingTop: '24px' }}>
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn dark" style={{ textDecoration: 'none' }}>
            Save subnet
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

// ---------- what MySubnet shows
function MySubnetView(v: Vals) {
  return (
    <Shell area="user" page="Network" v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">{v.title}</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            {v.subtitle}
          </p>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          {v.adm ? (
            <div className="col gap-36 min-0">
              {v.adm ? (
                <>
                  <section className="col gap-16 min-0">
                    <h2 className="h2">Subnet</h2>
                    <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                      <label htmlFor="sn" className="w-500">
                        Name
                      </label>
                      <input id="sn" type="text" value={v.name} onChange={v.onName} className="field" />
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                      <label htmlFor="sc" className="w-500">
                        CIDR
                      </label>
                      <input id="sc" type="text" value={v.cidr} onChange={v.onCidr} className="field fs-14 mono" />
                      <span className="fs-14 muted">Such as 192.168.10.0/24.</span>
                    </div>
                    {v.cidrErr ? (
                      <p role="alert" className="m-0 bad-user fs-15">
                        {v.cidrErr}
                      </p>
                    ) : null}
                    {v.cidrWarn ? (
                      <p className="m-0 fs-15" style={{ color: '#8a4b00' }}>
                        {v.cidrWarn}
                      </p>
                    ) : null}
                    <div className="row wrap gap-12">
                      <div className="min-0 col gap-6" style={{ flex: '1 1 180px' }}>
                        <label htmlFor="sg" className="w-500">
                          Gateway
                        </label>
                        <input id="sg" type="text" value={v.gw} onChange={v.onGw} className="field fs-14 mono" />
                      </div>
                      <div className="min-0 col gap-6" style={{ flex: '1 1 100px' }}>
                        <label htmlFor="sv" className="w-500">
                          VLAN
                        </label>
                        <input id="sv" type="text" value={v.vlan} onChange={v.onVlan} inputMode="numeric" maxLength={'4' as any} placeholder="1 to 4094" className="field fs-14 mono" />
                      </div>
                    </div>
                    {v.gwErr ? (
                      <p role="alert" className="m-0 bad-user fs-15">
                        {v.gwErr}
                      </p>
                    ) : null}
                  </section>
                  <section className="col gap-16 min-0">
                    <h2 className="h2">Who can use it</h2>
                    <fieldset className="group">
                      <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                        People
                      </legend>
                      <div className="col gap-6">
                        <label htmlFor="wh8908" className="option">
                          <input id="wh8908" type="radio" name="wh" checked={v.wAll} onChange={v.setAll} className="check" />
                          Everyone
                        </label>
                        <label htmlFor="wh1206" className="option">
                          <input id="wh1206" type="radio" name="wh" checked={v.wGroup} onChange={v.setGroup} className="check" />
                          Groups
                        </label>
                        <label htmlFor="wh6057" className="option">
                          <input id="wh6057" type="radio" name="wh" checked={v.wUser} onChange={v.setUser} className="check" />
                          One person
                        </label>
                      </div>
                    </fieldset>
                    {v.wGroup ? (
                      <div className="col gap-8">
                        <span className="w-500">Groups</span>
                        <div className="row wrap gap-8">
                          {v.groups?.map((x: any, i: number) => (
                            <button
                              key={i}
                              type="button"
                              onClick={x?.remove}
                              aria-label={x?.label}
                              className="inline-row middle gap-8 border-box ink fs-15"
                              style={{ padding: '0 12px', borderRadius: '10px', background: '#e3e9ff', minHeight: '44px', border: '0' }}
                            >
                              {x?.name}
                              <Icon name="close" size={16} />
                            </button>
                          ))}
                          <button type="button" aria-label="Add a group" aria-expanded={v.cg?.open} onClick={v.cg?.toggle} className="icon-btn">
                            <Icon name="plus" />
                          </button>
                        </div>
                        {v.cg?.open ? (
                          <div className="panel">
                            <label htmlFor="cg-q" className="w-500 fs-15">
                              Find a group in your directories
                            </label>
                            <input id="cg-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                            <div role="group" aria-label="Suggestions" className="col gap-2">
                              {v.cg?.opts?.map((o, i) => (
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
                              {v.cg?.none ? (
                                <p className="m-0 muted fs-15">
                                  {'Nothing matches. '}
                                  {v.cg?.hint}
                                </p>
                              ) : null}
                              {v.cg?.canCreate ? (
                                <button
                                  type="button"
                                  onClick={v.cg?.create}
                                  className="accent w-600 left break"
                                  style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                                >
                                  {v.cg?.createLabel}
                                </button>
                              ) : null}
                            </div>
                          </div>
                        ) : null}
                      </div>
                    ) : null}
                    {v.wUser ? (
                      <>
                        <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                          <label htmlFor="su" className="w-500">
                            Person
                          </label>
                          <input id="su" type="text" value={v.user} onChange={v.onUser} list="people" className="field fs-14 mono" />
                          <span className="fs-14 muted">Their sign-in name with the directory, such as claire.martin@myhomelab.local.</span>
                        </div>
                        <datalist id="people">
                          {v.people?.map((p, i) => (
                            <option key={i} value={p} />
                          ))}
                        </datalist>
                      </>
                    ) : null}
                    {v.wSome ? (
                      <fieldset className="group">
                        <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                          What they can do
                        </legend>
                        <div className="col gap-6">
                          <label htmlFor="rt8351" className="option">
                            <input id="rt8351" type="radio" name="rt" checked={v.rTake} onChange={v.setTake} className="check" />
                            Take free addresses and edit their own
                          </label>
                          <label htmlFor="rt1273" className="option">
                            <input id="rt1273" type="radio" name="rt" checked={v.rManage} onChange={v.setManage} className="check" />
                            Manage the whole subnet
                          </label>
                        </div>
                      </fieldset>
                    ) : null}
                    {v.whoErr ? (
                      <p role="alert" className="m-0 bad-user fs-15">
                        {v.whoErr}
                      </p>
                    ) : null}
                  </section>
                </>
              ) : null}
            </div>
          ) : null}
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">Used on</h2>
              <p className="m-0 muted fs-15">Clusters and applications that use this subnet.</p>
              <div className="row wrap gap-8">
                {v.els?.map((x: any, i: number) => (
                  <button
                    key={i}
                    type="button"
                    onClick={x?.remove}
                    aria-label={x?.label}
                    className="inline-row middle gap-8 border-box ink fs-15"
                    style={{ padding: '0 12px', borderRadius: '10px', background: '#e3e9ff', minHeight: '44px', border: '0' }}
                  >
                    {x?.name}
                    <Icon name="close" size={16} />
                  </button>
                ))}
                <button type="button" aria-label="Add a cluster or application" aria-expanded={v.ce?.open} onClick={v.ce?.toggle} className="icon-btn">
                  <Icon name="plus" />
                </button>
              </div>
              {v.ce?.open ? (
                <div className="panel">
                  <label htmlFor="ce-q" className="w-500 fs-15">
                    Find one. Not in the list? Ask an admin to add it.
                  </label>
                  <input id="ce-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                  <div role="group" aria-label="Suggestions" className="col gap-2">
                    {v.ce?.opts?.map((o, i) => (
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
                    {v.ce?.none ? (
                      <p className="m-0 muted fs-15">
                        {'Nothing matches. '}
                        {v.ce?.hint}
                      </p>
                    ) : null}
                    {v.ce?.canCreate ? (
                      <button
                        type="button"
                        onClick={v.ce?.create}
                        className="accent w-600 left break"
                        style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                      >
                        {v.ce?.createLabel}
                      </button>
                    ) : null}
                  </div>
                </div>
              ) : null}
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Environments</h2>
              <div className="row wrap gap-8">
                {v.senvs?.map((x: any, i: number) => (
                  <button
                    key={i}
                    type="button"
                    onClick={x?.remove}
                    aria-label={x?.label}
                    className="inline-row middle gap-8 border-box ink fs-15"
                    style={{ padding: '0 12px', borderRadius: '10px', background: '#e3e9ff', minHeight: '44px', border: '0' }}
                  >
                    {x?.name}
                    <Icon name="close" size={16} />
                  </button>
                ))}
                <button type="button" aria-label="Add an environment" aria-expanded={v.cen?.open} onClick={v.cen?.toggle} className="icon-btn">
                  <Icon name="plus" />
                </button>
              </div>
              {v.cen?.open ? (
                <div className="panel">
                  <label htmlFor="cen-q" className="w-500 fs-15">
                    Find an environment
                  </label>
                  <input id="cen-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                  <div role="group" aria-label="Suggestions" className="col gap-2">
                    {v.cen?.opts?.map((o, i) => (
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
                    {v.cen?.none ? (
                      <p className="m-0 muted fs-15">
                        {'Nothing matches. '}
                        {v.cen?.hint}
                      </p>
                    ) : null}
                    {v.cen?.canCreate ? (
                      <button
                        type="button"
                        onClick={v.cen?.create}
                        className="accent w-600 left break"
                        style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                      >
                        {v.cen?.createLabel}
                      </button>
                    ) : null}
                  </div>
                </div>
              ) : null}
            </section>
            <section className="col gap-16 min-0">
              <h2 className="h2">Ranges</h2>
              <p className="m-0 muted fs-15">People cannot take addresses inside a range.</p>
              {v.ranges?.map((r: any, i: number) => (
                <div key={i} className="col gap-12" style={{ padding: '16px', borderRadius: '16px', background: '#eef1f8' }}>
                  <div className="row wrap middle gap-12">
                    <strong className="grow w-600">{r?.title}</strong>
                    <button
                      type="button"
                      onClick={r?.remove}
                      aria-label={r?.rl}
                      className="inline-row middle centered bad-user"
                      style={{ width: '44px', height: '44px', padding: '0', border: '0', borderRadius: '12px', background: 'transparent' }}
                    >
                      <Icon name="close" />
                    </button>
                  </div>
                  <div className="row wrap gap-12">
                    <div className="min-0 col gap-6" style={{ flex: '1 1 150px' }}>
                      <label htmlFor={r?.fid} className="w-500">
                        From
                      </label>
                      <input id={r?.fid} type="text" value={r?.from} onChange={r?.onFrom} className="field fs-14 mono" />
                    </div>
                    <div className="min-0 col gap-6" style={{ flex: '1 1 150px' }}>
                      <label htmlFor={r?.tid} className="w-500">
                        To
                      </label>
                      <input id={r?.tid} type="text" value={r?.to} onChange={r?.onTo} className="field fs-14 mono" />
                    </div>
                  </div>
                  {r?.ipam ? (
                    <div className="col gap-6">
                      <label htmlFor={r?.cid} className="w-500">
                        For the cluster
                      </label>
                      <select id={r?.cid} value={r?.el} onChange={r?.onEl} className="field">
                        <option value="">Choose</option>
                        {r?.els?.map((o: any, i: number) => (
                          <option key={i} value={o?.id}>
                            {o?.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  ) : null}
                  {r?.reserved ? (
                    <div className="col gap-6">
                      <label htmlFor={r?.nid} className="w-500">
                        Reserved for
                      </label>
                      <input id={r?.nid} type="text" value={r?.note} onChange={r?.onNote} className="field" />
                    </div>
                  ) : null}
                  {r?.err ? (
                    <p role="alert" className="m-0 bad-user fs-15">
                      {r?.err}
                    </p>
                  ) : null}
                  {r?.warn ? (
                    <p className="m-0 fs-15" style={{ color: '#8a4b00' }}>
                      {r?.warn}
                    </p>
                  ) : null}
                </div>
              ))}
              <div className="row wrap middle gap-8">
                <button type="button" onClick={v.addRes} className="btn" style={{ textDecoration: 'none' }}>
                  <Icon name="plus" />
                  Reserved
                </button>
                <button type="button" onClick={v.addDhcp} className="btn" style={{ textDecoration: 'none' }}>
                  <Icon name="plus" />
                  DHCP
                </button>
                <button type="button" onClick={v.addIpam} className="btn" style={{ textDecoration: 'none' }}>
                  <Icon name="plus" />
                  IPAM
                </button>
              </div>
            </section>
          </div>
        </div>
        <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #dce1ee', paddingTop: '24px' }}>
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn main" style={{ textDecoration: 'none' }}>
            Save subnet
          </button>
          <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
            Cancel
          </button>
          <span className="grow" />
          {v.canDel ? (
            <button
              type="button"
              onClick={v.del}
              className="inline-row middle centered gap-8 w-600 border-box bad-user"
              style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', textDecoration: 'none', border: '1px solid #e6bdb9', background: '#ffffff' }}
            >
              {v.delLabel}
            </button>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
