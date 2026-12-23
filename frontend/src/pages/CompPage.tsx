import { accName } from '../core/accounts';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import React, { Fragment } from 'react';
import { AccessCard } from '../accesscard';
import { AppPage } from '../apppage';
import { act, call } from '../core/api';
import { copyText } from '../core/browser';
import { brOf, clusterDraftOf, isNx, nxMode } from '../core/clusters';
import { byName, elOf, isClusterRoot, isCvm, isFabric, treeActs, treeFolders } from '../core/comps';
import { demWhen } from '../core/dates';
import { seesPage } from '../core/menus';
import { LOOK, keep, kept, lookAgain } from '../core/kept';
import { cidrOf, gib, ip2n, isV4, plainNum, split } from '../core/nets';
import { BLUE, Base, RED_T } from '../core/page';
import { RED, TITLES, compHref, go, mapHref, openComp } from '../core/router';
import { S, nOf, set, tagsOf, uniq, versOf } from '../core/state';
import { CatMenu, tagStyle, viewName } from '../core/tags';
import { teamName } from '../core/teams';
import { foundWays, toAccess, wayButtons, wayName } from '../core/ways';
import { MapView, icon, impact, linksOf } from '../map';
import { NdbPage, ndbChips } from '../ndbpage';
import { NsxPage } from '../nsxpage';
import { StateChip, viewOf } from '../twoviews';
import { ReadLists, VolumeGroups } from '../volumes';
import type { Comp } from '../core/answers';
import type { ComponentsViewsEls, ComponentsViewsNs } from '../core/answers';

export interface CompPageState {
  info: null | { els: Record<string, ComponentsViewsEls>; ns: ComponentsViewsNs[] };
  ndbForm?: any;
}

export interface CompTagsState {
  open: boolean;
}
export interface CompTagsProps {
  c: Comp;
}

// versions compared part by part: 7.0.1 is newer than 7.0, pc.2024.3.1 newer than pc.2024.3, 8.0 U3d newer than 8.0 U3
export const verParts = (v: any) => v.toLowerCase().match(/\d+|[a-z]+/g) || [];

export const verCmp = (a: string, b: string) => {
  const x = verParts(a),
    y = verParts(b);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const p = x[i],
      q = y[i];
    if (p === undefined) return -1;
    if (q === undefined) return 1;
    const n = /^\d/.test(p),
      m = /^\d/.test(q);
    if (n && m && +p !== +q) return +p - +q;
    if (n !== m) return n ? 1 : -1;
    if (!n && p !== q) return p < q ? -1 : 1;
  }
  return 0;
};

export class CompTags extends React.Component<CompTagsProps, CompTagsState> {
  state: CompTagsState = { open: false };
  put(tags: string[], said: string) {
    return act('PUT', `/api/components/${this.props.c.id}/tags`, { tags }, said);
  }
  render() {
    const c = this.props.c,
      mine = tagsOf(c),
      can = S.role === 'Admin',
      t = fromAdmin() ? RED_T : BLUE,
      open = this.state.open,
      path = (d: string) => (
        <svg aria-hidden width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" style={{ flex: 'none' }}>
          <path d={d} />
        </svg>
      );
    if (!mine.length && !can) return null;
    const add = (x: any) => {
      this.setState({ open: false });
      this.put(uniq(mine.concat(x)), x + ' added to ' + c.name);
    };
    return (
      <div role="group" aria-label="Categories" style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 10, alignItems: 'flex-start' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
          {mine.map((x) =>
            can ? (
              <button
                key={x}
                type="button"
                aria-label={'Remove the category ' + x}
                onClick={() =>
                  this.put(
                    mine.filter((y) => y !== x),
                    x + ' removed from ' + c.name,
                  )
                }
                style={tagStyle(t, { minHeight: 36, padding: '0 10px 0 12px', border: 0, font: 'inherit', fontSize: 15, fontWeight: 600, cursor: 'pointer' }) as any}
              >
                {x}
                {path('M7 7l10 10M17 7L7 17')}
              </button>
            ) : (
              <span key={x} style={tagStyle(t, { minHeight: 32, padding: '0 12px', fontSize: 15, fontWeight: 600 }) as any}>
                {x}
              </span>
            ),
          )}
          {can ? (
            <button
              type="button"
              aria-expanded={open}
              onClick={() => this.setState({ open: !open })}
              style={
                tagStyle(t, {
                  minHeight: 36,
                  padding: '0 12px',
                  border: '1px dashed ' + t.accent,
                  background: '#ffffff',
                  color: t.accent,
                  font: 'inherit',
                  fontSize: 15,
                  fontWeight: 600,
                  cursor: 'pointer',
                }) as any
              }
            >
              {path(open ? 'M7 7l10 10M17 7L7 17' : 'M12 5v14M5 12h14')}
              {open ? 'Close' : 'Add a category'}
            </button>
          ) : null}
        </div>
        {open ? (
          <div style={{ width: 'min(640px, 100%)' }}>
            <CatMenu id="ct" taken={mine} pick={add} create={add as any} done={() => this.setState({ open: false })} />
          </div>
        ) : null}
      </div>
    );
  }
}

export const cvmsOf = (cl: Comp) => S.elements.filter((e) => e.part === cl.id && isCvm(e));

export function netOf(c: Comp, list: Comp[], by: Map<string, Comp>) {
  const ref = (id: string) => ({ name: by.get(id)!.name, href: compHref(id), open: () => {} }),
    say = (n: number) => ['None', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight'][n] || String(n);
  const groups = (c.deps || [])
    .filter((d) => d.ids && d.ids.some((x) => by.has(x)))
    .map((d) => {
      const m = d.ids!.filter((x) => by.has(x)),
        need = Math.min(d.need as any, m.length),
        spare = m.length - need,
        bad = d.k === 'stop' ? 'stops' : 'works with limits';
      return {
        text: 'Keeps working while at least ' + need + ' of these ' + m.length + ' work.',
        what: spare ? say(spare) + ' down: works with limits. ' + say(spare + 1) + ' down: ' + bad + '.' : 'Any one down: ' + bad + '.',
        members: m.map(ref),
      };
    });
  const parts = list
      .filter((x) => x.part === c.id)
      .sort(byName)
      .map((x) => ({ ...ref(x.id), kind: x.kind })),
    host = c.part && by.has(c.part) ? ref(c.part) : null;
  const nx = isNx((c.part && by.get(c.part)) as any);
  const vs = (c.net || []).map((v) => {
    const sw = [...new Set(v.nics.map((n) => n.sw))].filter((x) => by.has(x)),
      one = v.nics.length === 1;
    return {
      name: v.name + (nx ? ' (OVS bridge ' + brOf(v.name) + ')' : '') + (v.use ? ', ' + v.use : ''),
      bond: nx ? (v.bond || brOf(v.name) + '-up') + ', ' + nxMode(v.mode) : v.mode === 'No bond' || !v.bond ? v.mode || 'No bond' : v.bond + ', ' + v.mode,
      without: v.stop ? 'It stops without it' : 'It works with limits without it',
      nics: v.nics.map((n) => ({
        nic: n.nic,
        sw: by.has(n.sw) ? by.get(n.sw)!.name : 'Unknown switch',
        href: by.has(n.sw) ? compHref(n.sw) : '#DepMap',
        open: () => {},
        port: n.port || 'Port not set',
      })),
      risk: !sw.length
        ? 'No NIC yet.'
        : one
          ? 'One NIC: if ' + by.get(sw[0])!.name + ', its port or the cable fails, this vswitch is down.'
          : sw.length === 1
            ? 'All its NICs go to ' + by.get(sw[0])!.name + ': that switch is a single point of failure.'
            : 'It survives the loss of one switch.',
      ok: sw.length > 1 && !one,
      bg: sw.length > 1 && !one ? '#e2f4e8' : '#ffe2a3',
      fg: sw.length > 1 && !one ? '#0f4d27' : '#4a2f00',
    };
  });
  const plugged = list
    .flatMap((x) =>
      (x.net || []).flatMap((v) =>
        v.nics
          .filter((n) => n.sw === c.id)
          .map((n) => ({
            port: n.port || 'Port not set',
            name: x.name,
            href: compHref(x.id),
            open: () => {},
            how: n.nic + ', ' + v.name + (v.mode && v.mode !== 'No bond' ? ', ' + v.mode : ''),
          })),
      ),
    )
    .sort((a, b) => plainNum(a.port, b.port));
  return {
    hasGroups: groups.length > 0,
    groups,
    hasParts: parts.length > 0,
    parts,
    partsTitle: 'Made of ' + parts.length,
    hasHost: !!host,
    host: host || {},
    hasVs: vs.length > 0,
    vs,
    hasPlugged: plugged.length > 0,
    plugged,
    pluggedTitle: 'Plugged into it, ' + plugged.length + (plugged.length === 1 ? ' port' : ' ports'),
  };
}

// 2.1: what Prism Central said of a Nutanix cluster: CPU, memory and storage, its VMs, its containers and volume groups
export function capacityOf(c: Comp) {
  const cap = (c.meta as any)?.cap || {},
    sto = (c.meta as any)?.sto || {};
  if (!cap.at && !sto.at) return { hasCap: false };
  const pc = (a: any, b: any) => (a != null && b ? Math.min(100, Math.round((100 * a) / b)) : null),
    col = (p: number) => (p >= 85 ? '#c62828' : p >= 70 ? '#c98a00' : 'var(--accent, #2346e8)'),
    tile = (label: string, value: string, sub: string, p: null | number) => ({ label, value, sub, bar: p != null, pct: (p || 0) + '%', col: col(p || 0), al: label + ': ' + p + '% used' });
  const tiles = [];
  if (cap.cores || cap.hz || cap.cpuPct != null)
    tiles.push(
      tile(
        'CPU',
        cap.cpuPct != null ? cap.cpuPct + '% used' : nOf(cap.cores || 0, 'core', 'cores'),
        [cap.cores ? nOf(cap.cores, 'core', 'cores') + (cap.threads ? ', ' + cap.threads + ' threads' : '') : '', cap.hz ? (cap.hz / 1e9).toFixed(0) + ' GHz' : '', cap.model || '']
          .filter(Boolean)
          .join(' · '),
        cap.cpuPct != null ? Math.round(cap.cpuPct) : null,
      ),
    );
  if (cap.mem)
    tiles.push(
      tile(
        'Memory',
        cap.memUsed != null ? gib(cap.memUsed) + ' of ' + gib(cap.mem) : gib(cap.mem),
        cap.memUsed != null ? pc(cap.memUsed, cap.mem) + '% used' : 'in the nodes',
        pc(cap.memUsed, cap.mem),
      ),
    );
  if (cap.sto)
    tiles.push(
      tile(
        'Storage',
        cap.stoUsed != null ? gib(cap.stoUsed) + ' of ' + gib(cap.sto) : gib(cap.sto),
        [cap.stoUsed != null ? pc(cap.stoUsed, cap.sto) + '% used' : '', cap.stoFree != null ? gib(cap.stoFree) + ' free' : '', cap.logical ? gib(cap.logical) + ' written by the VMs' : '']
          .filter(Boolean)
          .join(' · '),
        pc(cap.stoUsed, cap.sto),
      ),
    );
  if (cap.vms != null)
    tiles.push(
      tile(
        'VMs',
        nOf(cap.vms, 'VM', 'VMs'),
        [
          (cap.vmsOn || 0) + ' on',
          cap.vcpu ? cap.vcpu + ' vCPU given' + (cap.threads ? ' (' + (cap.vcpu / cap.threads).toFixed(1) + ' per thread)' : '') : '',
          cap.vmem ? gib(cap.vmem) + ' memory given' + (cap.mem ? ' (' + pc(cap.vmem, cap.mem) + '%)' : '') : '',
        ]
          .filter(Boolean)
          .join(' · '),
        null,
      ),
    );
  const conts = (sto.containers || [])
    .slice()
    .sort((a: any, b: any) => a.internal - b.internal || a.name.localeCompare(b.name))
    .map((x: any) => ({
      name: x.name,
      sys: !!x.internal,
      max: x.max ? gib(x.max) : '—',
      used: x.used != null ? gib(x.used) : '—',
      rf: x.rf ? 'RF' + x.rf : '—',
      save: [x.comp ? 'compression' : '', x.dedup && x.dedup !== 'NONE' ? 'deduplication' : '', x.ec && x.ec !== 'OFF' ? 'erasure coding' : ''].filter(Boolean).join(', ') || 'none',
    }));
  const when = [cap.at, sto.at].filter(Boolean).sort().pop(),
    vc = cap.vc || null, // 2.7c: on ESXi its own vCenter gives the numbers
    live = seesPage('Live') && (vc || cap.statsAt || cap.cpuPct != null);
  return {
    hasCap: true,
    capNote:
      (vc
        ? 'CPU, memory and storage read from vCenter, ' + demWhen(Date.parse(vc.at)) + (sto.at ? '. Containers and volume groups from Prism Central, ' + demWhen(Date.parse(sto.at)) : '') + '.'
        : '') ||
      'Read from Prism Central, ' + demWhen(Date.parse(when)) + (cap.statsAt ? '. Usage: the last hour.' : cap.cpuPct == null && cap.at ? '. Prism gave no usage: only what the nodes have.' : '.'),
    live: live ? '#Live/cluster/' + encodeURIComponent(c.id) : '',
    capTiles: tiles,
    hasConts: conts.length > 0,
    conts,
    hasVgs: sto.vgn > 0, // 2.5d: with who uses each one
    vgBox: sto.vgn > 0 ? <VolumeGroups key={'vg' + c.id} call={call} cl={c.id} title="Volume groups" openVm={(cl: any, id: string) => set({ over: { k: 'vm', cl, id } })} /> : null,
    hasVmLink: cap.vms != null,
    vmLink: 'See its ' + nOf(cap.vms || 0, 'VM', 'VMs') + ' in Network',
    openVms: () => {
      S.netView = 'vms';
      S.vmCl = c.id;
      S.netOpen = '';
    },
  };
}

// 2.6b (Jerem, 20 December 2026, 20:42: "Navigation is not really fine"): the page of a component is in the area it was opened from: the menu and the
// colours of Administration when it comes from there, and the way back to the page before
const cameFrom = () => {
  const at = kept('comp.from', '') || 'DepMap';
  return { at, page: at.split('/')[0] };
};
const fromAdmin = () => S.role === 'Admin' && RED.includes(cameFrom().page);

// 2.5e: where a component is in Components: the view, then its folder; a click on one opens the page there
export const compCrumbs = (c: Comp) => {
  const side = viewOf(S.tree, c.kind),
    folders = treeFolders(),
    f = folders.find((x) => (x.types || []).some((k) => k.toLowerCase() === (c.kind || '').toLowerCase())),
    to = (more?: string[]) => () => {
      keep('comp.side', side);
      keep('comp.view', 'tree');
      keep('comp.q', '');
      if (more) keep('comp.open2', uniq((kept('comp.open2', null) || []).concat(more as any)));
    };
  return [
    { name: 'Components', href: '#CompAdmin', go: () => {} },
    { name: viewName(side), href: '#CompAdmin', go: to() },
  ].concat(f ? [{ name: f.name, href: '#CompAdmin', go: to(['f:' + f.id].concat(f.parent ? ['f:' + f.parent] : [])) }] : []);
};

export class CompPage extends Base<CompPageState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: CompPageState = { info: LOOK.info };
  componentDidMount() {
    this.look();
  }
  componentDidUpdate() {
    this.look();
  }
  componentWillUnmount() {
    (this as any).gone = true;
  }
  look() {
    lookAgain(this, (info) => !(this as any).gone && this.setState({ info }));
  }
  constructor(p: any) {
    super(p);
    if (!S.elements.some((c) => c.id === S.compId)) setTimeout(() => go('DepMap'));
  }
  renderVals() {
    const list = S.elements,
      c = list.find((x) => x.id === S.compId);
    if (!c) return { has: false };
    const links = linksOf(list),
      by = new Map(list.map((x) => [x.id, x])),
      isNdb = S.role === 'Admin' && !!(c.meta as any)?.ndb,
      isNsx = S.role === 'Admin' && c.kind === 'NSX Manager',
      isApp = viewOf(S.tree, c.kind) === 'application',
      said = S.role === 'Admin' && this.state.info ? this.state.info.els?.[c.id] : null,
      hit = impact(links, c.id),
      refs = (ids: string[]) =>
        [...ids]
          .map((id: string) => by.get(id))
          .sort(byName as any)
          .map((x) => ({ name: x!.name, open: (openComp as any)(x!.id), href: compHref(x!.id) }));
    const own = links.filter((l: any) => !l.all),
      near = new Set([c.id]);
    own.forEach((l: any) => {
      if (l.a === c.id) near.add(l.b);
      if (l.b === c.id) near.add(l.a);
    });
    const mine = links.filter((l: any) => l.a === c.id && !l.vs),
      host = (u: string) => {
        try {
          return new URL(u).hostname;
        } catch (e) {
          return '';
        }
      };
    const where = (ip: string) => {
      const x = isV4(ip) && S.subnets.find((k) => ip2n(ip) >= cidrOf(k.cidr)!.lo && ip2n(ip) <= cidrOf(k.cidr)!.hi);
      return x ? 'IP address, in ' + x.name + (x.vlan ? ', VLAN ' + x.vlan : '') : 'IP address';
    };
    const servers = S.servers.filter((x) => c.fqdns.includes(x.f) || split(x.ip).some((i) => c.ips.includes(i))).map((x) => x.id);
    const also = S.accounts
      .filter((a) => a.srv.some((id) => servers.includes(id)))
      .map((a) => ({
        t: 'Service account',
        v: accName(a),
        href: '#Main',
        open: () => {
          S.sel = a.id;
        },
      }))
      .concat(
        S.certs
          .filter((k) => k.kind !== 'CA' && [k.name, ...k.aliases].some((n) => c.fqdns.includes(n)))
          .map((k) => ({ t: 'Certificate, expires ' + k.exp, v: k.name, href: '#Certificates', open: () => {} })),
      )
      .concat(
        S.subnets
          .filter((x) => x.els.includes(c.id))
          .map((x) => ({
            t: 'Subnet, ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : ''),
            v: x.name,
            href: '#Network',
            open: () => {
              S.netOpen = x.id;
              S.netIp = '';
            },
          })),
      )
      .concat(
        S.apiEnvs
          .filter((e) => c.fqdns.includes(host(e.url)) || c.ips.includes(host(e.url)))
          .map((e) => ({
            t: 'API forms can act on it',
            v: e.name,
            href: '#ApiForms',
            open: () => {
              S.apiTab = 'forms';
            },
          })),
      );
    const ways = wayButtons(c),
      found = S.role === 'Admin' ? foundWays(c) : [],
      portList = found.map((w) => wayName(w) + (w.port ? ' (' + w.port + ')' : '')).join(', ');
    const wayVals = {
      hasWays: ways.length > 0,
      ways,
      waysHint: !ways.length && found.length ? 'The last scan found ' + portList + ' open.' : '',
      canAddFound: found.length > 0,
      addFoundLabel: found.length === 1 ? 'Add it as a way to access it' : 'Add them as ways to access it',
      addFound: () =>
        act('PUT', `/api/components/${c.id}/access`, { access: toAccess((c.access || []).concat(found as any)) }, nOf(found.length, 'way to access it', 'ways to access it') + ' added to ' + c.name),
    };
    const netNodes = S.elements.filter((x) => x.part === c.id && (x.net || []).length);
    // Its versions, and how they compare with the same product elsewhere
    const verRows = versOf(c).map((x) => {
      const vs = uniq(
        S.elements.flatMap((o) =>
          versOf(o)
            .filter((y) => y.p === x.p)
            .map((y) => y.v),
        ),
      ).sort((a, b) => verCmp(b, a));
      const m: any = c.meta || {},
        from = m.vsrc?.[x.p],
        upd = m.upd?.[x.p]; // Read from Prism, and the update LCM offers
      return {
        p: x.p,
        v: x.v,
        note: [
          vs.length > 1 && verCmp(x.v, vs[0]) < 0 ? 'Behind ' + vs[0] + ', the newest here' : vs.length > 1 ? 'The newest here' : '',
          upd ? upd + ' available in LCM' : '',
          from ? 'from ' + (m.vby?.[x.p] || 'Prism') + ', ' + demWhen(Date.parse(from)) : '',
        ]
          .filter(Boolean)
          .join(' · '),
        fg: (vs.length > 1 && verCmp(x.v, vs[0]) < 0) || upd ? '#7a4a00' : 'var(--muted)',
      };
    });
    const fwRows = ((c.meta as any)?.fw || []).map((f: any) => ({
      p: f.model,
      v: f.version,
      note: f.avail ? f.avail + ' available in LCM' : '',
      fg: f.avail ? '#7a4a00' : 'var(--muted)',
    }));
    return {
      hasVers: verRows.length > 0,
      verRows,
      hasFw: fwRows.length > 0,
      fwRows,
      ...capacityOf(c),
      canNet: S.role === 'Admin' && netNodes.length > 0,
      editNet: () => {
        S.netOf = c.id;
      },
      canAll: S.role === 'Admin' && isClusterRoot(c),
      editMain: isFabric(c) ? '#CompAdmin' : isClusterRoot(c) ? '#ClusterNew' : '#CompEdit',
      ...(() => {
        const l = (c.meta as any)?.vnics || [],
          sub = (id: string) => S.subnets.find((k) => k.id === id),
          cvmInt = c.kind === 'CVM' && isNx(S.elements.find((x) => x.id === c.part));
        return {
          hasCards: l.length > 0 || cvmInt,
          cvmInt,
          cards: l.map((x: any) => {
            const n = sub(x.subnet),
              tg = (x.tagged || []).map(sub).filter(Boolean);
            return {
              nic: x.nic,
              trunk:
                x.vmode === 'trunk'
                  ? 'Trunk, also tagged: ' +
                    tg
                      .map((k: any) => k.name + (k.vlan ? ' (VLAN ' + k.vlan + ')' : ''))
                      .concat((x.vlans || []).map((v: any) => 'VLAN ' + v))
                      .join(', ')
                  : '',
              sub: n ? n.name + ' ' + n.cidr + (n.vlan ? ', VLAN ' + n.vlan : '') : 'In none of the subnets',
              ip: x.ip ? x.ip + (x.role ? ' (' + x.role + ')' : '') : 'No address of its own',
              vs: x.vs ? 'through ' + x.vs + ' of its node' : '',
              href: n ? '#Network' : '',
              open: () => {
                if (n) {
                  S.netOpen = n.id;
                  S.netIp = x.ip || '';
                }
              },
            };
          }),
        };
      })(),
      editAll: () => {
        S.compEdit = c.id;
        S.compBack = 'CompPage';
      },
      ...wayVals,
      has: true,
      tagsView: <CompTags key={c.id} c={c} />, // 2.5c
      ...((l: any) => ({ hasRead: S.role === 'Admin' && !!(l.lists || []).length, readBox: <ReadLists lists={l.lists} at={l.at} did={l.did} /> }))((c.meta as any)?.prism || {}), // 2.5d: what each list of its last reading gave
      // 2.5e: how an NDB is built and what it deployed; 2.5d: its DB servers, the VM of each, its databases with every name
      ndbOn: isNdb,
      ndbView: isNdb ? (
        <NdbPage
          key={'ndb' + c.id}
          comp={c}
          call={call}
          act={act}
          openVm={(cl: any, id: string) => set({ over: { k: 'vm', cl, id } })}
          href={compHref}
          seeAll={() => {
            keep('comp.side', 'application');
            keep('comp.view', 'tree');
            keep('comp.q', c.name);
            go('CompAdmin');
          }}
          tell={(form: any) => this.setState({ ndbForm: { id: c.id, form } })}
        />
      ) : null,
      ndbUrl: isNdb ? (c.meta as any).ndb.url : '',
      nsxOn: isNsx,
      nsxView: isNsx ? <NsxPage key={'nsx' + c.id} comp={c} call={call} go={go} /> : null, // 2.5e: its gateways, its segments, its VLANs
      chips: isNdb ? (
        this.state.ndbForm && this.state.ndbForm.id === c.id ? (
          ndbChips(this.state.ndbForm.form)
        ) : null
      ) : said && said.st ? (
        <StateChip st={said.st} t={fromAdmin() ? RED_T : BLUE} />
      ) : null,
      // 2.5e: the words of the tree: Manages anna and angharad; AOS 7.3, 4 CVMs
      said: !isNdb && !isApp && said ? [said.a, said.b].filter(Boolean).join(' · ') : '',
      access: <AccessCard key={'acc' + c.id} kind="c" id={c.id} comp={c} />, // 2.7a
      appOn: isApp,
      appView: isApp ? (
        <AppPage
          key={'app' + c.id}
          comp={c}
          call={call}
          admin={S.role === 'Admin'}
          openVm={(cl: any, id: string) => set({ over: { k: 'vm', cl, id } })}
          href={compHref}
          openNs={treeActs(fromAdmin() ? RED_T : BLUE).openNs}
        />
      ) : null,
      // 2.5e: an admin sees where it is in Components; the others go back to the map
      hasCrumbs: fromAdmin() && cameFrom().page === 'CompAdmin',
      noCrumbs: !fromAdmin() || cameFrom().page !== 'CompAdmin',
      crumbs: compCrumbs(c),
      backHref: '#' + cameFrom().at,
      backText: TITLES[cameFrom().page] || 'Dependency map',
      red: fromAdmin(),
      menuAt: cameFrom().page,
      copies: c.kind === 'Prism Central' && S.role === 'Admin' ? list.filter((x) => x.part === c.id && ['Node', 'CVM'].includes(x.kind)) : [],
      dropCopies: () => act('POST', `/api/components/${c.id}/copies/remove`, {}, 'The copies are removed: each cluster keeps its own nodes'),
      name: c.name,
      hasIcon: !isNdb,
      icon: icon(c.kind, 28),
      editBorder: isNdb ? '1px solid var(--line)' : '0',
      editBg: isNdb ? '#ffffff' : 'var(--accent)',
      editFg: isNdb ? 'var(--ink)' : '#ffffff',
      sub: isNdb
        ? ['NDB', versOf(c).find((x) => x.p === 'NDB')?.v].filter(Boolean).join(' ') +
          ' · it deploys, copies and patches databases. It is in Management; what it deploys is in Application.' +
          (c.env ? ' ' + c.env + '.' : '')
        : [said && said.as && !isApp ? said.as : c.kind, c.env, teamName(c.team) && 'team ' + teamName(c.team), c.restricted ? 'admins only' : ''].filter(Boolean).join(', '),
      desc: c.desc,
      see: () => {},
      seeHref: mapHref(c.id),
      edit: () => {
        if (isFabric(c)) S.fabEdit = c.id;
        else if (isClusterRoot(c)) S.clusterDraft = clusterDraftOf(c);
        else {
          S.compEdit = c.id;
          S.compBack = 'CompPage';
        }
      },
      hasAround: near.size > 1 && !isApp,
      around: (
        <MapView
          key={c.id}
          plain
          list={list.filter((x) => near.has(x.id)).map((x) => ({ ...x, all: '' })) as any}
          links={own.filter((l: any) => l.a === c.id || l.b === c.id)}
          sel={c.id}
          onSel={() => {}}
          onOpen={(id: string) => go(compHref(id))}
        />
      ),
      hasNeeds: mine.length > 0,
      noNeeds: !mine.length && !(c.net || []).length,
      needs: mine.map((l: any) => ({
        name: by.get(l.b)!.name,
        kind: by.get(l.b)!.kind + (l.all ? ', everything depends on it' : ''),
        how: l.g && l.size > l.need ? 'Works with limits without it, needs ' + l.need + ' of ' + l.size : l.k === 'stop' ? 'Stops without it' : 'Works with limits',
        open: (openComp as any)(l.b),
        href: compHref(l.b),
      })),
      stops: refs(hit.stop as any),
      limits: refs(hit.limit as any),
      hasStops: (hit.stop as any).size > 0,
      hasLimits: hit.limit.size > 0,
      safe: !(hit.stop as any).size && !hit.limit.size,
      failOn: !(isNdb && !(hit.stop as any).size && !hit.limit.size), // the page of an NDB says what stops with it
      ...netOf(c, list, by),
      addrs: c.fqdns
        .map((v, k) => ({
          v,
          t: 'FQDN' + (!k && cvmsOf(c).length ? ', also a DNS round-robin on its ' + nOf(cvmsOf(c).length, 'CVM', 'CVMs') : ''),
          cl: 'Copy ' + v,
          copy: () => copyText(v, 'FQDN'),
        }))
        .concat(
          isCvm(c) && c.part && elOf(c.part) && (elOf(c.part)!.fqdns || [])[0]
            ? [
                {
                  v: elOf(c.part)!.fqdns[0],
                  t: 'Cluster FQDN of ' + elOf(c.part)!.name + ', DNS round-robin on its CVMs',
                  cl: 'Copy ' + elOf(c.part)!.fqdns[0],
                  copy: () => copyText(elOf(c.part)!.fqdns[0], 'FQDN'),
                },
              ]
            : [],
          c.ips.map((v) => ({ v, t: (c.roles?.[v] ? c.roles[v] + ' · ' : '') + where(v), cl: 'Copy ' + v, copy: () => copyText(v, 'IP address') })),
          (c.ranges || []).map((r) => ({
            v: r.from + ' – ' + r.to,
            t: r.role + ' · ' + where(r.from).replace('IP address', 'Range'),
            cl: 'Copy ' + r.from + ' to ' + r.to,
            copy: () => copyText(r.from + '-' + r.to, 'Range'),
          })),
          (c.nets || []).map((x) => ({
            v: x.cidr,
            t: x.role + (/^pod/i.test(x.role) && (c.meta as any)?.cni ? ' · ' + (c.meta as any).cni : '') + ' · inside the cluster',
            cl: 'Copy ' + x.cidr,
            copy: () => copyText(x.cidr, 'Network'),
          })),
        ),
      hasAddrs: c.fqdns.length + c.ips.length + (c.ranges || []).length + (c.nets || []).length > 0,
      noAddrs: c.fqdns.length + c.ips.length + (c.ranges || []).length + (c.nets || []).length === 0,
      hasAlso: also.length > 0,
      also,
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<CompPage['vals']>>;
function View(v: Vals) {
  return (
    <Shell area={v.red ? 'admin' : 'user'} page={v.menuAt || 'DepMap'} banner={!!v.red} v={v as any}>
      <div className="grow border-box col gap-28" style={{ padding: '24px 36px 36px' }}>
        {v.has ? (
          <div className="col gap-28">
            {v.noCrumbs ? (
              <div className="row">
                <a href={v.backHref} className="row middle gap-8 accent w-600" style={{ minHeight: '44px', padding: '0 12px 0 0', borderRadius: '10px', textDecoration: 'none' }}>
                  <Icon name="arrow-left" />
                  {v.backText}
                </a>
              </div>
            ) : null}
            {v.hasCrumbs ? (
              <nav aria-label="Where you are" className="row wrap middle fs-15" style={{ gap: '4px 10px', minHeight: '44px' }}>
                {v.crumbs?.map((k, i) => (
                  <Fragment key={i}>
                    <a href={k?.href} onClick={k?.go} className="accent w-500" style={{ textUnderlineOffset: '3px', padding: '6px 0' }}>
                      {k?.name}
                    </a>
                    <span aria-hidden="true" className="muted">
                      ›
                    </span>
                  </Fragment>
                ))}
                <strong aria-current="page" className="w-650 break">
                  {v.name}
                </strong>
              </nav>
            ) : null}
            <div className="row wrap top gap-16" style={{ marginTop: '-12px' }}>
              <div className="min-0 row top gap-16" style={{ flex: '1 1 420px' }}>
                {v.hasIcon ? (
                  <span className="fixed-size row middle centered accent" style={{ width: '56px', height: '56px', borderRadius: '16px', background: 'var(--pick)' }}>
                    {v.icon}
                  </span>
                ) : null}
                <div className="min-0">
                  <div className="row wrap middle" style={{ gap: '8px 12px' }}>
                    <h1 className="h1 break">{v.name}</h1>
                    {v.chips}
                  </div>
                  <p className="m-0 muted" style={{ marginTop: '4px', maxWidth: '80ch' }}>
                    {v.sub}
                  </p>
                  {v.said ? <p style={{ margin: '4px 0 0' }}>{v.said}</p> : null}
                  {v.desc ? <p style={{ margin: '8px 0 0' }}>{v.desc}</p> : null}
                  {v.tagsView}{' '}
                </div>
              </div>
              <div className="row wrap gap-8">
                {v.ndbUrl ? (
                  <a href={v.ndbUrl} target="_blank" rel="noopener noreferrer" className="btn main">
                    Open NDB
                  </a>
                ) : null}
                <a onClick={v.see} href={v.seeHref} className="btn">
                  See it on the map
                </a>
                {v.canAll ? (
                  <a onClick={v.editAll} href="#CompEdit" className="btn">
                    Edit the cluster alone
                  </a>
                ) : null}
                {v.canNet ? (
                  <a onClick={v.editNet} href="#ClusterNet" className="btn">
                    Network of the nodes
                  </a>
                ) : null}
                {v.isAdmin ? (
                  <a
                    onClick={v.edit}
                    href={v.editMain}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: '8px',
                      minHeight: '46px',
                      padding: '0 20px',
                      borderRadius: '12px',
                      fontWeight: '600',
                      textDecoration: 'none',
                      boxSizing: 'border-box',
                      border: v.editBorder,
                      background: v.editBg,
                      color: v.editFg,
                    }}
                  >
                    Edit
                  </a>
                ) : null}
              </div>
            </div>
            {v.ndbOn ? <>{v.ndbView}</> : null}
            {v.nsxOn ? <>{v.nsxView}</> : null}
            {v.appOn ? <>{v.appView}</> : null}
            {v.copies?.length ? (
              <section className="col gap-12" style={{ padding: '18px 20px', borderRadius: '16px', border: '1px solid #f0c36d', background: '#fff8e6' }}>
                <h2 className="m-0 w-600" style={{ fontSize: '20px' }}>
                  {nOf(v.copies.length, 'copy', 'copies')} of nodes to remove
                </h2>
                <p className="m-0" style={{ maxWidth: '90ch' }}>
                  A Prism Central has no node of its own. A reading put the nodes and the CVMs of its clusters here once more, while it did not answer (before 2.6b). Each cluster keeps its own: only
                  these copies go, and nothing changes in Prism Central.
                </p>
                <p className="m-0 fs-15 muted" style={{ overflowWrap: 'anywhere' }}>
                  {v.copies.map((x) => x?.name).join(', ')}
                </p>
                <div>
                  <button type="button" onClick={v.dropCopies} className="btn dark">
                    Remove these copies
                  </button>
                </div>
              </section>
            ) : null}
            {v.hasRead ? <div className="min-0">{v.readBox}</div> : null}
            {v.hasWays ? (
              <section aria-label="How to access it" className="col gap-8">
                <div role="list" aria-label="How to access it" className="row wrap gap-8">
                  {v.ways?.map((w, i) => (
                    <div
                      key={i}
                      role="listitem"
                      className="inline-row"
                      style={{ alignItems: 'stretch', border: '1px solid var(--line)', borderRadius: '12px', background: '#ffffff', overflow: 'hidden' }}
                    >
                      <a
                        href={w?.href}
                        onClick={w?.go as any}
                        target={w?.target}
                        rel="noopener noreferrer"
                        aria-label={w?.al}
                        className="inline-row middle gap-8 ink"
                        style={{ minHeight: '44px', padding: '4px 14px', textDecoration: 'none' }}
                      >
                        <svg
                          aria-hidden="true"
                          width="18"
                          height="18"
                          viewBox="0 0 24 24"
                          fill="none"
                          style={{ stroke: 'var(--accent)' }}
                          strokeWidth="1.8"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          className="fixed-size"
                        >
                          <path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
                        </svg>
                        <span className="col" style={{ lineHeight: '1.25' }}>
                          <span className="w-600">{w?.name}</span>
                          <span className="muted mono break" style={{ fontSize: '13px' }}>
                            {w?.sub}
                          </span>
                        </span>
                      </a>
                      {w?.cmd ? (
                        <button
                          type="button"
                          onClick={w?.copy}
                          aria-label={w?.cl}
                          className="ink w-600 fs-14"
                          style={{ border: '0', borderLeft: '1px solid var(--line)', background: 'var(--soft)', padding: '0 12px' }}
                        >
                          Copy
                        </button>
                      ) : null}
                      {w?.sign ? (
                        <>
                          {w?.many ? (
                            <select
                              value={w?.acc}
                              onChange={w?.onAcc}
                              aria-label={w?.selAl}
                              className="ink same-font fs-14"
                              style={{ border: '0', borderLeft: '1px solid var(--line)', background: '#ffffff', padding: '0 8px', maxWidth: '180px' }}
                            >
                              {w?.accs?.map((o, i) => (
                                <option key={i} value={o?.v}>
                                  {o?.t}
                                </option>
                              ))}
                            </select>
                          ) : null}
                          <button
                            type="button"
                            onClick={w?.copyUser}
                            aria-label={w?.cuAl}
                            title={w?.cuAl}
                            className="ink w-600 fs-14"
                            style={{ border: '0', borderLeft: '1px solid var(--line)', background: 'var(--soft)', padding: '0 12px' }}
                          >
                            User name
                          </button>
                          <button
                            type="button"
                            onClick={w?.copyPw}
                            aria-label={w?.cpAl}
                            title={w?.cpAl}
                            className="ink w-600 fs-14"
                            style={{ border: '0', borderLeft: '1px solid var(--line)', background: 'var(--soft)', padding: '0 12px' }}
                          >
                            Password
                          </button>
                        </>
                      ) : null}
                    </div>
                  ))}
                </div>
              </section>
            ) : null}
            {v.waysHint ? (
              <p className="m-0 muted fs-15">
                {v.waysHint}
                {v.canAddFound ? (
                  <>
                    {' '}
                    <button
                      type="button"
                      onClick={v.addFound}
                      className="inline-row middle centered gap-8 w-600 border-box ink"
                      style={{
                        borderRadius: '12px',
                        textDecoration: 'none',
                        border: '1px solid var(--line)',
                        background: '#ffffff',
                        minHeight: '36px',
                        padding: '0 12px',
                      }}
                    >
                      {v.addFoundLabel}
                    </button>
                  </>
                ) : null}
              </p>
            ) : null}
            {v.access}
            {v.hasAround ? <div className="min-0">{v.around}</div> : null}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
              <div className="col gap-36 min-0">
                <section className="col gap-16 min-0">
                  <h2 className="h2">Depends on</h2>
                  {v.hasNeeds ? (
                    <div className="col gap-6">
                      {v.needs?.map((r, i) => (
                        <a
                          key={i}
                          onClick={r?.open}
                          href={r?.href}
                          className="row wrap middle border-box ink"
                          style={{
                            gap: '2px 12px',
                            minHeight: '60px',
                            padding: '6px 14px',
                            borderRadius: '12px',
                            background: 'var(--soft)',
                            textDecoration: 'none',
                          }}
                        >
                          <span className="row" style={{ color: '#0b6b4a' }}>
                            <Icon name="tick" />
                          </span>
                          <span className="min-0" style={{ flex: '1 1 160px', lineHeight: '1.3' }}>
                            <span className="block w-600 break">{r?.name}</span>
                            <span className="block fs-14 muted">{r?.kind}</span>
                          </span>
                          <span className="fs-15">{r?.how}</span>
                        </a>
                      ))}
                    </div>
                  ) : null}
                  {v.noNeeds ? <p className="m-0 muted">Nothing.</p> : null}
                </section>
                {v.failOn ? (
                  <section className="col gap-16 min-0">
                    <h2 className="h2">If it fails</h2>
                    {v.hasStops ? (
                      <div className="col gap-8">
                        <span className="w-500">These stop</span>
                        <div className="row wrap gap-8">
                          {v.stops?.map((r, i) => (
                            <a
                              key={i}
                              onClick={r?.open}
                              href={r?.href}
                              className="inline-row middle gap-8 border-box fs-15"
                              style={{
                                padding: '0 12px',
                                borderRadius: '10px',
                                minHeight: '44px',
                                background: '#fde0dd',
                                color: '#8c0f16',
                                textDecoration: 'none',
                              }}
                            >
                              {r?.name}
                            </a>
                          ))}
                        </div>
                      </div>
                    ) : null}
                    {v.hasLimits ? (
                      <div className="col gap-8">
                        <span className="w-500">These work with limits</span>
                        <div className="row wrap gap-8">
                          {v.limits?.map((r, i) => (
                            <a
                              key={i}
                              onClick={r?.open}
                              href={r?.href}
                              className="inline-row middle gap-8 border-box fs-15"
                              style={{
                                padding: '0 12px',
                                borderRadius: '10px',
                                minHeight: '44px',
                                background: '#ffe2a3',
                                color: '#4a2f00',
                                textDecoration: 'none',
                              }}
                            >
                              {r?.name}
                            </a>
                          ))}
                        </div>
                      </div>
                    ) : null}
                    {v.safe ? <p className="m-0 muted">Nothing else is affected.</p> : null}
                  </section>
                ) : null}
              </div>
              <div className="col gap-36 min-0">
                {v.hasHost ? (
                  <p className="m-0">
                    {'Part of '}
                    <a href={(v.host as any)?.href} className="accent w-600" style={{ textDecoration: 'none' }}>
                      {(v.host as any)?.name}
                    </a>
                    . On the map, it folds into one box with the other parts.
                  </p>
                ) : null}
                {v.hasGroups ? (
                  <section className="col gap-16 min-0">
                    <h2 className="h2">Redundancy</h2>
                    {v.groups?.map((g, i) => (
                      <div key={i} className="col gap-8" style={{ padding: '14px 18px', borderRadius: '16px', background: 'var(--soft)' }}>
                        <p className="m-0">
                          <strong className="w-650">{g?.text}</strong> {g?.what}
                        </p>
                        <div className="row wrap gap-8">
                          {g?.members?.map((r, i) => (
                            <a
                              key={i}
                              href={r?.href}
                              className="inline-row middle accent w-600"
                              style={{ minHeight: '40px', padding: '0 14px', borderRadius: '12px', textDecoration: 'none', background: '#ffffff' }}
                            >
                              {r?.name}
                            </a>
                          ))}
                        </div>
                      </div>
                    ))}
                  </section>
                ) : null}
                {v.hasParts ? (
                  <section className="col gap-16 min-0">
                    <h2 className="h2">{v.partsTitle}</h2>
                    <div className="row wrap gap-8">
                      {v.parts?.map((r, i) => (
                        <a
                          key={i}
                          href={r?.href}
                          className="inline-row middle accent w-600 gap-8"
                          style={{ minHeight: '40px', padding: '0 14px', borderRadius: '12px', background: 'var(--soft)', textDecoration: 'none' }}
                        >
                          {r?.name}
                          <span className="w-400 muted fs-14">{r?.kind}</span>
                        </a>
                      ))}
                    </div>
                  </section>
                ) : null}
                {v.hasCards ? (
                  <section className="col gap-16 min-0">
                    <h2 className="h2">Network cards</h2>
                    <div className="col gap-6">
                      {v.cards?.map((k: any, i: number) => (
                        <div key={i} className="row wrap baseline fs-15" style={{ gap: '4px 12px', padding: '10px 14px', borderRadius: '12px', border: '1px solid var(--line)' }}>
                          <span className="mono" style={{ fontSize: '13px', minWidth: '52px' }}>
                            {k?.nic}
                          </span>
                          <span aria-hidden="true">→</span>
                          <a onClick={k?.open} href="#Network" className="accent w-600" style={{ textDecoration: 'none' }}>
                            {k?.sub}
                          </a>
                          <span className="mono" style={{ fontSize: '13px' }}>
                            {k?.ip}
                          </span>
                          <span className="muted">{k?.vs}</span>
                          {k?.trunk ? (
                            <span className="muted fs-14" style={{ flexBasis: '100%' }}>
                              {k?.trunk}
                            </span>
                          ) : null}
                        </div>
                      ))}
                      {v.cvmInt ? (
                        <div className="row wrap baseline fs-15" style={{ gap: '4px 12px', padding: '10px 14px', borderRadius: '12px', border: '1px dashed var(--line)', background: '#f6f7fb' }}>
                          <span className="mono" style={{ fontSize: '13px', minWidth: '52px' }}>
                            eth1
                          </span>
                          <span aria-hidden="true">→</span>
                          <strong className="w-600">Nutanix internal 192.168.5.0/24, on virbr0</strong>
                          <span className="mono" style={{ fontSize: '13px' }}>
                            192.168.5.2, 192.168.5.254
                          </span>
                          <span className="muted fs-14" style={{ flexBasis: '100%' }}>
                            Always there, only between this CVM and its own host (192.168.5.1). Never on your network, never a conflict.
                          </span>
                        </div>
                      ) : null}
                    </div>
                  </section>
                ) : null}
                {v.hasVs ? (
                  <section className="col gap-16 min-0">
                    <h2 className="h2">Network</h2>
                    {v.vs?.map((v_, i) =>
                      ((v) => (
                        <div key={i} className="col gap-10" style={{ padding: '14px 18px', borderRadius: '16px', border: '1px solid var(--line)' }}>
                          <div className="row wrap between" style={{ gap: '4px 16px' }}>
                            <strong className="w-650">{v?.name}</strong>
                            <span className="muted fs-15">{v?.without}</span>
                          </div>
                          <div className="fs-15">
                            {'Bond: '}
                            {v?.bond}
                          </div>
                          <div className="col gap-6">
                            {v?.nics?.map((n, i) => (
                              <div key={i} className="row wrap middle fs-15" style={{ gap: '4px 10px' }}>
                                <span className="mono" style={{ fontSize: '13px', minWidth: '52px' }}>
                                  {n?.nic}
                                </span>
                                <span aria-hidden="true">→</span>
                                <a href={n?.href} className="accent w-600" style={{ textDecoration: 'none' }}>
                                  {n?.sw}
                                </a>
                                <span className="mono" style={{ fontSize: '13px' }}>
                                  {n?.port}
                                </span>
                              </div>
                            ))}
                          </div>
                          <p style={{ margin: '0', padding: '6px 12px', borderRadius: '10px', fontSize: '15px', background: v?.bg, color: v?.fg }}>{v?.risk}</p>
                        </div>
                      ))({ ...v, ...v_ }),
                    )}
                  </section>
                ) : null}
                {v.hasPlugged ? (
                  <section className="col gap-16 min-0">
                    <h2 className="h2">{v.pluggedTitle}</h2>
                    <div className="col">
                      {v.plugged?.map((r, i) => (
                        <div key={i} className="row wrap middle" style={{ gap: '4px 14px', minHeight: '44px', borderBottom: '1px solid var(--line)' }}>
                          <span className="mono" style={{ fontSize: '13px', minWidth: '110px' }}>
                            {r?.port}
                          </span>
                          <a href={r?.href} className="accent w-600" style={{ textDecoration: 'none' }}>
                            {r?.name}
                          </a>
                          <span className="muted fs-15">{r?.how}</span>
                        </div>
                      ))}
                    </div>
                  </section>
                ) : null}
                <section className="col gap-16 min-0">
                  <h2 className="h2">Addresses</h2>
                  {v.hasAddrs ? (
                    <div className="col gap-6">
                      {v.addrs?.map((r, i) => (
                        <div key={i} className="row middle gap-12" style={{ padding: '6px 6px 6px 14px', borderRadius: '12px', background: 'var(--soft)' }}>
                          <div className="grow min-0" style={{ lineHeight: '1.4' }}>
                            <div className="mono fs-15 break">{r?.v}</div>
                            <div className="fs-14 muted">{r?.t}</div>
                          </div>
                          <button
                            type="button"
                            onClick={r?.copy}
                            aria-label={r?.cl}
                            className="inline-row middle centered gap-8 w-600 border-box ink fixed-size"
                            style={{
                              borderRadius: '12px',
                              textDecoration: 'none',
                              border: '1px solid var(--line)',
                              background: '#ffffff',
                              minHeight: '44px',
                              padding: '0 14px',
                            }}
                          >
                            Copy
                          </button>
                        </div>
                      ))}
                    </div>
                  ) : null}
                  {v.noAddrs ? <p className="m-0 muted">No address yet.</p> : null}
                </section>
                {v.hasVers ? (
                  <section className="col gap-16 min-0">
                    <h2 className="h2">Versions</h2>
                    <div className="col gap-6">
                      {v.verRows?.map((r, i) => (
                        <div key={i} className="row baseline wrap" style={{ gap: '4px 12px', padding: '10px 14px', borderRadius: '12px', background: 'var(--soft)' }}>
                          <span className="w-600" style={{ minWidth: '140px' }}>
                            {r?.p}
                          </span>
                          <span className="mono fs-15">{r?.v}</span>
                          <span style={{ fontSize: '14px', color: r?.fg }}>{r?.note}</span>
                        </div>
                      ))}
                      {v.hasFw ? (
                        <>
                          <h3 className="w-650" style={{ margin: '8px 0 0', fontSize: '16px' }}>
                            Firmware, from LCM
                          </h3>
                          {v.fwRows?.map((r: any, i: number) => (
                            <div key={i} className="row baseline wrap" style={{ gap: '4px 12px', padding: '10px 14px', borderRadius: '12px', background: 'var(--soft)' }}>
                              <span className="w-600" style={{ minWidth: '140px' }}>
                                {r?.p}
                              </span>
                              <span className="mono fs-15">{r?.v}</span>
                              <span style={{ fontSize: '14px', color: r?.fg }}>{r?.note}</span>
                            </div>
                          ))}
                        </>
                      ) : null}
                    </div>
                  </section>
                ) : null}
                {v.hasAlso ? (
                  <section className="col gap-16 min-0">
                    <h2 className="h2">
                      {'Also in '}
                      {v.app}
                    </h2>
                    <div className="col gap-6">
                      {v.also?.map((r, i) => (
                        <a
                          key={i}
                          onClick={r?.open}
                          href={r?.href}
                          className="row middle gap-12 border-box ink"
                          style={{ minHeight: '56px', padding: '6px 14px', borderRadius: '12px', background: 'var(--soft)', textDecoration: 'none' }}
                        >
                          <span className="min-0" style={{ lineHeight: '1.35' }}>
                            <span className="block w-600 break">{r?.v}</span>
                            <span className="block fs-14 muted">{r?.t}</span>
                          </span>
                        </a>
                      ))}
                    </div>
                  </section>
                ) : null}
              </div>
            </div>
            {v.hasCap ? (
              <section aria-labelledby="cap-t" className="col gap-14 min-0">
                <h2 id="cap-t" className="h2">
                  Capacity and storage
                </h2>
                <p className="m-0 fs-14 muted">{v.capNote}</p>
                <div className="gap-10" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
                  {v.capTiles?.map((k, i) => (
                    <div key={i} className="col gap-4 min-0" style={{ padding: '12px 14px', borderRadius: '12px', background: 'var(--soft)' }}>
                      <span className="fs-14 muted">{k?.label}</span>
                      <span className="w-650" style={{ fontSize: '20px', lineHeight: '1.25' }}>
                        {k?.value}
                      </span>
                      <span className="fs-14 muted break">{k?.sub}</span>
                      {k?.bar ? (
                        <div role="img" aria-label={k?.al} style={{ height: '8px', marginTop: '4px', borderRadius: '4px', background: 'var(--line)' }}>
                          <div style={{ height: '8px', borderRadius: '4px', background: k?.col, width: k?.pct }} />
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
                {v.hasConts ? (
                  <>
                    <h3 className="w-650" style={{ margin: '4px 0 0', fontSize: '16px' }}>
                      Storage containers
                    </h3>
                    <div className="scroll-x">
                      <table className="t left" style={{ width: '100%', minWidth: '560px' }}>
                        <thead>
                          <tr>
                            <th scope="col" className="w-500 fs-14 muted" style={{ width: '34%', padding: '8px 12px', borderBottom: '1px solid var(--line)' }}>
                              Container
                            </th>
                            <th scope="col" className="w-500 fs-14 muted" style={{ width: '16%', padding: '8px 12px', borderBottom: '1px solid var(--line)' }}>
                              Size
                            </th>
                            <th scope="col" className="w-500 fs-14 muted" style={{ width: '16%', padding: '8px 12px', borderBottom: '1px solid var(--line)' }}>
                              Used
                            </th>
                            <th scope="col" className="w-500 fs-14 muted" style={{ width: '12%', padding: '8px 12px', borderBottom: '1px solid var(--line)' }}>
                              Copies
                            </th>
                            <th scope="col" className="w-500 fs-14 muted" style={{ width: '22%', padding: '8px 12px', borderBottom: '1px solid var(--line)' }}>
                              Space saving
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {v.conts?.map((r: any, i: number) => (
                            <tr key={i}>
                              <th scope="row" className="fs-15 w-600 break" style={{ padding: '10px 12px', borderBottom: '1px solid var(--line)' }}>
                                {r?.name}
                                {r?.sys ? (
                                  <span className="w-500 muted" style={{ marginLeft: '8px', fontSize: '13px' }}>
                                    system
                                  </span>
                                ) : null}
                              </th>
                              <td className="fs-15" style={{ padding: '10px 12px', borderBottom: '1px solid var(--line)' }}>
                                {r?.max}
                              </td>
                              <td className="fs-15" style={{ padding: '10px 12px', borderBottom: '1px solid var(--line)' }}>
                                {r?.used}
                              </td>
                              <td className="fs-15" style={{ padding: '10px 12px', borderBottom: '1px solid var(--line)' }}>
                                {r?.rf}
                              </td>
                              <td className="fs-15" style={{ padding: '10px 12px', borderBottom: '1px solid var(--line)' }}>
                                {r?.save}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </>
                ) : null}
                {v.hasVgs ? <div className="min-0">{v.vgBox}</div> : null}
                {v.hasVmLink ? (
                  <a href="#Network" onClick={v.openVms} className="w-600" style={{ alignSelf: 'flex-start' }}>
                    {v.vmLink}
                  </a>
                ) : null}
                {v.live ? (
                  <a href={v.live} className="w-600" style={{ alignSelf: 'flex-start' }}>
                    See it in Live monitoring
                  </a>
                ) : null}
              </section>
            ) : null}
          </div>
        ) : null}
      </div>
    </Shell>
  );
}
