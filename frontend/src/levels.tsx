import { Fragment } from 'react';
// 2.1: the dependency map by levels, for Nutanix. Nutanix Central (when there is one) at the top, the Prism Centrals by region under
// it, the vCenters of the ESXi clusters, then the Prism Element clusters, the other components by type, and the switch fabrics.
// Opening a Prism Central shows all its clusters; a cluster, its Prism Central, its CVMs and its fabric; a CVM, its node and how each
// virtual switch is plugged into the switches. The layout follows the width of the window: what does not fit goes under "+N more".
import React from 'react';
import { icon } from './map';
import type { Comp } from './core/answers';

export interface LevelMapState {
  w: number;
}
export interface LevelMapProps {
  list: Comp[];
  view: string | { v: string };
  setView: any;
  open: any;
  byType: any;
  match: any;
}

const BW = 136, // a box
  BH = 64,
  PW = 168, // a Prism Central or Nutanix Central box
  PH = 72,
  GAP = 12,
  RAIL = 128, // the labels of the levels, on the left
  MORE = 88;
const NX = ['AHV cluster', 'Nutanix ESXi cluster', 'Nutanix Hyper-V cluster'];
const HYP = { 'AHV cluster': 'AHV', 'Nutanix ESXi cluster': 'ESXi', 'Nutanix Hyper-V cluster': 'Hyper-V' };
const SEEN = new Set(['Nutanix Central', 'Prism Central', 'vCenter', 'Switch fabric', 'Switch', 'Node', 'CVM', ...NX]);
const nat = (a: any, b: any) => a.name.localeCompare(b.name, undefined, { numeric: true });
const uniq = (a: any[]) => [...new Set(a)];

// What the levels are made of, from the components and what each needs.
export function model(list: any) {
  const by = new Map(list.map((c: any) => [c.id, c])),
    needs = (c: any) => (c.deps || []).filter((d: any) => d.id && by.has(d.id)).map((d: any) => by.get(d.id)),
    parts = new Map();
  list.forEach((c: any) => c.part && by.has(c.part) && parts.set(c.part, (parts.get(c.part) || []).concat(c)));
  const pcs = list.filter((c: any) => c.kind === 'Prism Central').sort(nat),
    ncs = list.filter((c: any) => c.kind === 'Nutanix Central').sort(nat),
    cls = list.filter((c: any) => NX.includes(c.kind)).sort(nat);
  const pcOf = (cl: any) => {
    const m = cl.meta?.pc;
    return (m && by.get(m) && (by.get(m) as any).kind === 'Prism Central' ? by.get(m) : null) || needs(cl).find((x: any) => x.kind === 'Prism Central') || null;
  };
  const vcOf = (cl: any) => {
    const m = cl.meta?.vc;
    return (m && by.get(m) && (by.get(m) as any).kind === 'vCenter' ? by.get(m) : null) || needs(cl).find((x: any) => x.kind === 'vCenter') || null;
  };
  const nodesOf = (cl: any) => (parts.get(cl.id) || []).filter((x: any) => x.kind !== 'CVM').sort(nat),
    cvmsOf = (cl: any) => (parts.get(cl.id) || []).filter((x: any) => x.kind === 'CVM').sort(nat),
    fabOf = (sw: any) => (sw.part && by.get(sw.part) && (by.get(sw.part) as any).kind === 'Switch fabric' ? by.get(sw.part) : sw);
  const switchesOf = (nodes: any[]) =>
    uniq(nodes.flatMap((n: any) => (n.net || []).flatMap((v: any) => v.nics.map((x: any) => x.sw))))
      .filter((x) => by.has(x))
      .map((x) => by.get(x));
  const fabricsOf = (cl: any) => uniq(switchesOf(nodesOf(cl)).map(fabOf));
  const nodeOf = (cvm: any) => needs(cvm).find((x: any) => x.part === cvm.part && x.kind !== 'CVM') || null;
  const runsOn = (nc: any) => needs(nc).filter((x: any) => x.kind === 'Prism Central');
  const others = list.filter((c: any) => !SEEN.has(c.kind) && !(c.part && by.has(c.part)));
  const fabrics = list.filter((c: any) => c.kind === 'Switch fabric' || (c.kind === 'Switch' && !(c.part && by.has(c.part)))).sort(nat);
  return {
    by,
    pcs,
    ncs,
    cls,
    vcs: list.filter((c: any) => c.kind === 'vCenter').sort(nat),
    pcOf,
    vcOf,
    nodesOf,
    cvmsOf,
    fabOf,
    switchesOf,
    fabricsOf,
    nodeOf,
    runsOn,
    others,
    fabrics,
    parts,
  };
}

const short = (n: any) => n.replace(/\.[a-z0-9-]+\.[a-z]+$/i, '');
const nOf = (n: number, one: string, many: string) => n + ' ' + (n === 1 ? one : many);
const firstIp = (c: any) => (c.ips || [])[0] || (c.fqdns || [])[0] || '';

// The boxes, lines, frames and level labels of one view. width: the room the page gives.
export function layout(list: any, view: any, width: number) {
  const M = model(list),
    boxes: any[] = [],
    lines: { x1: number; y1: number; x2: number; y2: number; dash: boolean | undefined }[] = [],
    frames: { x: number; y: number; w: number; h: number; label: string }[] = [],
    rail = [],
    tags = [];
  let H = 200,
    W = width,
    status = '',
    more: any = null,
    conns = [],
    fails = '';
  const crumbs = [{ name: 'Whole map', v: { v: 'all' } }];
  const box = (o: any) => {
    const b = { w: BW, h: BH, sub: '', mono: '', rows: [], sel: false, go: null, ...o };
    boxes.push(b);
    return b;
  };
  const vl = (x: number, y1: number, y2: number, dash?: boolean) => y2 > y1 && lines.push({ x1: x, y1, x2: x, y2, dash });
  const hl = (x1: number, x2: number, y: number, dash?: boolean) => x1 !== x2 && lines.push({ x1: Math.min(x1, x2), y1: y, x2: Math.max(x1, x2), y2: y, dash });
  const bus = (from: any, tos: any[], y: number, dash: boolean) => {
    // from a box down to several boxes below: down, across, down
    if (!tos.length) return;
    const fx = from.x + from.w / 2,
      xs = tos.map((t: any) => t.x + t.w / 2);
    vl(fx, from.y + from.h, y, dash);
    hl(Math.min(fx, ...xs), Math.max(fx, ...xs), y, dash);
    tos.forEach((t: any, i: number) => vl(xs[i], y, t.y, dash));
  };
  const clSub = (cl: any) => {
    const n = M.nodesOf(cl).length;
    return ((HYP as any)[cl.kind] || cl.kind) + (n ? ' · ' + nOf(n, 'node', 'nodes') : '');
  };
  const clMono = (cl: any) => {
    const f = M.fabricsOf(cl);
    return f.length ? 'fabric ' + f.map((x) => short(x.name)).join(', ') : firstIp(cl);
  };
  const clBox = (cl: any, x: number, y: number) => box({ x, y, c: cl, name: cl.name, kind: cl.kind, sub: clSub(cl), mono: clMono(cl), go: { v: 'cluster', id: cl.id } });
  const pcBox = (pc: any, x: number, y: number, sel?: boolean) => {
    const nc = M.ncs.find((n: any) => M.runsOn(n).includes(pc));
    return box({
      x,
      y,
      w: PW,
      h: PH,
      c: pc,
      name: pc.name,
      kind: pc.kind,
      sub: 'Prism Central' + (nc ? ' · runs ' + nc.name : ''),
      mono: firstIp(pc),
      sel,
      go: sel ? null : { v: 'pc', id: pc.id },
    });
  };
  const fabBox = (f: any, x: any, y: any) => {
    const sws = f.kind === 'Switch fabric' ? (M.parts.get(f.id) || []).filter((s: any) => s.kind === 'Switch') : [];
    return box({
      x,
      y,
      w: 200,
      c: f,
      name: f.name,
      kind: f.kind,
      sub: f.kind === 'Switch fabric' ? 'Switch fabric' + (f.meta?.fabric ? ' · ' + (f.meta.fabric?.mode || '').toUpperCase() : '') : 'Switch',
      mono: sws.length ? sws.map((s: any) => short(s.name)).join(' and ') : firstIp(f),
      go: { page: f.id },
    });
  };
  const wrapRow = (items: any[], y: number, x0: number, avail: number, w: number, make: any) => {
    // items in rows that fit the width; gives the bottom
    const per = Math.max(1, Math.floor((avail + GAP) / (w + GAP)));
    items.forEach((it: any, i: number) => make(it, x0 + (i % per) * (w + GAP), y + Math.floor(i / per) * (BH + GAP)));
    return items.length ? y + Math.ceil(items.length / per) * (BH + GAP) - GAP : y;
  };
  const x0 = RAIL,
    avail = Math.max(640, width - RAIL - 20);

  if (view.v === 'all') {
    // which clusters each Prism Central shows: as many as the width allows, the rest under "+N more"
    const under = new Map(M.pcs.map((p: any) => [p.id, []])),
      alone: any[] = [];
    M.cls.forEach((cl: any) => {
      const p = M.pcOf(cl);
      ((p ? under.get(p.id) : alone) as any).push(cl);
    });
    const order = (cls: any[]) => cls.filter((c: any) => !M.vcOf(c)).concat(...uniq(cls.map(M.vcOf).filter(Boolean)).map((v) => cls.filter((c: any) => M.vcOf(c) === v)));
    const groups = M.pcs.map((p: any) => ({ pc: p, cls: order(under.get(p.id) as any) })).concat(alone.length ? [{ pc: null, cls: order(alone) }] : []);
    const regions: any[] = [];
    groups.forEach((g: any) => {
      const r = g.pc ? (g.pc.meta?.region || '').trim() : '\u0000';
      const at = regions.find((x: any) => x.r === r);
      at ? at.gs.push(g) : regions.push({ r, gs: [g] });
    });
    // the region of the Prism Central that runs Nutanix Central first, then by name; no region, then no Prism Central, last
    const home = M.ncs.flatMap(M.runsOn).map((p: any) => (p.meta?.region || '').trim());
    regions.sort(
      (a: any, b: any) =>
        ((a.r === '\u0000') as any) - ((b.r === '\u0000') as any) || home.includes(b.r) - home.includes(a.r) || ((a.r === '') as any) - ((b.r === '') as any) || a.r.localeCompare(b.r),
    );
    // As many clusters as the width allows. Each Prism Central shows at least one; then one more at a time to the one that hides
    // the most. Within a Prism Central, its AHV clusters and each vCenter take turns, so that every branch shows.
    const total = groups.reduce((n: any, g: any) => n + g.cls.length, 0);
    groups.forEach((g: any) => {
      const branches = [g.cls.filter((c: any) => !M.vcOf(c))].concat(uniq(g.cls.map(M.vcOf).filter(Boolean)).map((v) => g.cls.filter((c: any) => M.vcOf(c) === v))).filter((x: any) => x.length);
      g.pref = [];
      for (let i = 0; g.pref.length < g.cls.length; i++) branches.forEach((br: any) => br[i] && g.pref.push(br[i]));
      g.k = Math.min(1, g.cls.length);
    });
    const spanOf = (g: any, k: any) => Math.max(g.pc ? PW : BW, k * (BW + GAP) - GAP + (k < g.cls.length ? MORE + GAP : 0));
    const widthOf = () => regions.reduce((w: any, rg: any) => w + 20 + 18 + rg.gs.reduce((a: any, g: any) => a + spanOf(g, g.k) + 2 * GAP, 0) - 2 * GAP, 0) - 18;
    for (;;) {
      const next = groups.filter((g: any) => g.k < g.cls.length).sort((p: any, q: any) => q.cls.length - q.k - (p.cls.length - p.k))[0];
      if (!next) break;
      next.k++;
      if (widthOf() > avail) {
        next.k--;
        break;
      }
    }
    groups.forEach((g: any) => {
      const keep = new Set(g.pref.slice(0, g.k));
      g.show = g.cls.filter((c: any) => keep.has(c));
      g.hide = g.cls.filter((c: any) => !keep.has(c));
    });
    const anyVc = groups.some((g: any) => g.show.some((c: any) => M.vcOf(c)));
    let y = 24;
    const lv = (a: string, b: string, yy: number) => rail.push({ y: yy, a, b });
    let n = 1;
    if (M.ncs.length) {
      lv('LEVEL ' + n++, 'Nutanix Central', y + 10);
      y += PH + 80;
    }
    const yPc = y,
      yVc = yPc + PH + 46,
      yCl = anyVc ? yVc + BH + 46 : yPc + PH + 60;
    if (M.pcs.length) lv('LEVEL ' + n++, 'Prism Central, by region', yPc + 10);
    if (anyVc) lv('VCENTER', 'Only where clusters run ESXi', yVc + 6);
    if (M.cls.length) lv('LEVEL ' + n, 'Prism Element clusters', yCl + 6);
    let x = x0;
    const pcBoxes: any[] = [];
    regions.forEach((rg: any) => {
      const fx = x;
      x += 10;
      rg.gs.forEach((g: any) => {
        const leaves = g.show.length * (BW + GAP) - GAP + (g.hide.length ? MORE + GAP : 0),
          span = Math.max(g.pc ? PW : BW, leaves),
          cx = x + span / 2;
        let lx = x + (span - leaves) / 2;
        const kids = [],
          clBoxes = [];
        const vcDone = new Map();
        g.show.forEach((cl: any) => {
          const b = clBox(cl, lx, yCl);
          clBoxes.push(b);
          const v = M.vcOf(cl);
          if (v) vcDone.set(v.id, (vcDone.get(v.id) || []).concat(b));
          else kids.push(b);
          lx += BW + GAP;
        });
        vcDone.forEach((bs: any, vid: number) => {
          const v: any = M.by.get(vid),
            mx = (bs[0].x + bs[bs.length - 1].x + BW) / 2,
            vb = box({
              x: mx - BW / 2,
              y: yVc,
              c: v,
              name: v.name,
              kind: v.kind,
              sub: 'vCenter · ' + nOf(bs.length, 'ESXi cluster', 'ESXi clusters'),
              mono: firstIp(v),
              go: { page: v.id },
            });
          bus(vb, bs, yVc + BH + 22, true);
          kids.push(vb);
        });
        if (g.hide.length) {
          const mb = box({ x: lx, y: yCl, w: MORE, name: '+' + g.hide.length + ' more', sub: 'clusters', more: g.hide, go: { more: g.pc ? g.pc.id : '' } });
          kids.push(mb);
          if (view.more === (g.pc ? g.pc.id : '')) more = { x: mb.x, y: yCl + BH + 6, items: g.hide.map((c: any) => ({ name: c.name + ' · ' + clSub(c), go: { v: 'cluster', id: c.id } })) };
        }
        if (g.pc) {
          const pb = pcBox(g.pc, cx - PW / 2, yPc);
          pcBoxes.push(pb);
          bus(
            pb,
            kids.sort((a: any, b: any) => a.x - b.x),
            yPc + PH + 24,
            true,
          );
        } else if (clBoxes.length) {
          tags.push({ x: x, y: yCl - 22, t: 'No Prism Central' });
        }
        x += span + 2 * GAP;
      });
      x -= 2 * GAP;
      x += 10;
      if (rg.r !== '\u0000' && rg.gs.some((g: any) => g.pc))
        frames.push({ x: fx, y: yPc - 30, w: x - fx, h: (M.cls.length ? yCl + BH : yPc + PH) - yPc + 44, label: rg.r ? 'Region ' + rg.r : 'No region' });
      x += 18;
    });
    if (M.ncs.length) {
      const allW = x - 18 - x0;
      M.ncs.forEach((nc: any, i: number) => {
        const w = 220,
          nb = box({
            x: x0 + Math.max(0, allW / 2 - (M.ncs.length * (w + GAP)) / 2) + i * (w + GAP),
            y: 24,
            w,
            h: PH,
            c: nc,
            name: nc.name,
            kind: nc.kind,
            sub: 'Nutanix Central',
            mono: firstIp(nc),
            go: { page: nc.id },
          });
        const on = M.runsOn(nc)
            .map((p: any) => pcBoxes.find((b: any) => b.c === p))
            .filter(Boolean),
          rest = pcBoxes.filter((b: any) => !on.includes(b));
        bus(nb, on, 24 + PH + 20, false);
        bus(nb, rest, 24 + PH + 20, true);
      });
    }
    y = M.cls.length ? yCl + BH : M.pcs.length ? yPc + PH : M.ncs.length ? 24 + PH : 24;
    if (more) y = Math.max(y, more.y + more.items.length * 40 + 10);
    // the other components, by type
    const kinds = uniq(M.others.map((c: any) => c.kind)).sort();
    if (kinds.length) {
      y += 48;
      lv('OTHERS', 'By type', y + 6);
      y = wrapRow(kinds, y, x0, avail, BW, (k: any, bx: any, by_: any) => {
        const cs = M.others.filter((c: any) => c.kind === k).sort(nat);
        box({
          x: bx,
          y: by_,
          kind: k,
          name: k,
          sub: nOf(cs.length, 'component', 'components'),
          mono:
            cs
              .slice(0, 2)
              .map((c: any) => c.name)
              .join(', ') + (cs.length > 2 ? '…' : ''),
          go: { kind: k },
        });
      });
    }
    if (M.fabrics.length) {
      y += 48;
      lv('NETWORK', 'Switch fabrics', y + 6);
      y = wrapRow(M.fabrics, y, x0, avail, 200, (f: any, bx: any, by_: any) => fabBox(f, bx, by_));
    }
    W = Math.max(width, x);
    H = y + 30;
    const shown = groups.reduce((a: any, g: any) => a + g.show.length, 0);
    status =
      !M.pcs.length && !M.cls.length
        ? 'No Prism Central and no Nutanix cluster yet: the components are shown by type.'
        : (M.ncs.length ? 'Nutanix Central at level 1, its Prism Centrals at level 2, their clusters at level 3.' : 'No Nutanix Central: the Prism Centrals are level 1, their clusters level 2.') +
          (shown < total ? ' Showing ' + shown + ' of ' + total + ' clusters: widen the window, or open a Prism Central, to see more.' : '') +
          ' Click a Prism Central or a cluster to look inside.';
  }

  if (view.v === 'pc') {
    const pc: any = M.by.get(view.id);
    const cls = M.cls.filter((c: any) => M.pcOf(c) === pc);
    const ahv = cls.filter((c: any) => !M.vcOf(c)),
      vcs = uniq(cls.map(M.vcOf).filter(Boolean)),
      order = ahv.concat(...vcs.map((v) => cls.filter((c: any) => M.vcOf(c) === v)));
    crumbs.push({ name: pc.name, page: pc.id } as any);
    const region = (pc.meta?.region || '').trim();
    rail.push({ y: 40, a: 'PRISM CENTRAL', b: region || 'No region' });
    const fits = order.length * (BW + GAP) <= avail;
    const span = Math.max(PW, Math.min(avail, order.length * (BW + GAP) - GAP)),
      pb = pcBox(pc, x0 + span / 2 - PW / 2, 30, true);
    let y;
    if (fits && order.length) {
      const yVc = 150,
        yCl = vcs.length ? 280 : 170;
      if (vcs.length) rail.push({ y: yVc + 6, a: 'VCENTER', b: 'ESXi clusters only' });
      rail.push({ y: yCl + 6, a: 'CLUSTERS', b: nOf(order.length, 'managed here', 'managed here') });
      const kids: any[] = [];
      const bs = order.map((c: any, i: number) => clBox(c, x0 + i * (BW + GAP), yCl));
      ahv.forEach((c: any) => kids.push(bs[order.indexOf(c)]));
      vcs.forEach((v) => {
        const mine = bs.filter((b: any) => M.vcOf(b.c) === v),
          mx = (mine[0].x + mine[mine.length - 1].x + BW) / 2,
          vb = box({
            x: mx - BW / 2,
            y: yVc,
            c: v,
            name: v.name,
            kind: v.kind,
            sub: 'vCenter · ' + nOf(mine.length, 'ESXi cluster', 'ESXi clusters'),
            mono: firstIp(v),
            go: { page: v.id },
          });
        bus(vb, mine, yVc + BH + 22, true);
        kids.push(vb);
      });
      bus(
        pb,
        kids.sort((a: any, b: any) => a.x - b.x),
        30 + PH + 22,
        true,
      );
      y = yCl + BH;
    } else {
      rail.push({ y: 176, a: 'CLUSTERS', b: nOf(order.length, 'managed here', 'managed here') });
      if (order.length) {
        vl(pb.x + PW / 2, 30 + PH, 150, true);
        frames.push({ x: x0 - 8, y: 150, w: avail + 16, h: 0, label: '' });
        y = wrapRow(order, 170, x0, avail, BW, (c: any, bx: any, by_: any) => {
          const b = clBox(c, bx, by_);
          const v = M.vcOf(c);
          if (v) b.mono = 'vCenter ' + short(v.name);
        });
        frames[frames.length - 1].h = y - 150 + 14;
      } else {
        tags.push({ x: x0, y: 160, t: 'No cluster says this Prism Central manages it yet. Read this Prism Central, or choose it in Edit of each cluster.' });
        y = 180;
      }
    }
    const fabs = uniq(order.flatMap(M.fabricsOf));
    if (fabs.length) {
      y += 56;
      rail.push({ y: y + 6, a: 'NETWORK', b: 'Fabrics they use' });
      y = wrapRow(fabs, y, x0, avail, 200, (f: any, bx: any, by_: any) => fabBox(f, bx, by_));
    }
    H = y + 30;
    W = Math.max(width, x0 + span + 20);
    status =
      pc.name +
      (region ? ', in ' + region : '') +
      ': ' +
      (order.length ? 'all its ' + nOf(order.length, 'cluster', 'clusters') : 'no cluster yet') +
      (vcs.length ? ', its ESXi clusters under ' + vcs.map((v) => v.name).join(', ') : '') +
      '. Each box names the fabric its nodes use.';
  }

  if (view.v === 'cluster') {
    const cl: any = M.by.get(view.id),
      pc = M.pcOf(cl),
      vc = M.vcOf(cl),
      cvms = M.cvmsOf(cl),
      nodes = M.nodesOf(cl),
      row = cvms.length ? cvms : nodes;
    if (pc) crumbs.push({ name: pc.name, v: { v: 'pc', id: pc.id } as any });
    if (vc) crumbs.push({ name: vc.name, page: vc.id } as any);
    crumbs.push({ name: cl.name, page: cl.id } as any);
    const CW = 176, // a CVM or a node: its name is longer
      span = Math.max(240, Math.min(avail, row.length * (CW + GAP) - GAP)),
      cx = x0 + span / 2;
    let y = 30;
    let up = null;
    if (pc) {
      rail.push({ y: y + 10, a: 'PRISM CENTRAL', b: (pc.meta?.region || '').trim() || 'Manages it' });
      up = pcBox(pc, cx - PW / 2, y, false);
      y += PH + 40;
    }
    if (vc) {
      rail.push({ y: y + 6, a: 'VCENTER', b: 'Manages its ESXi hosts' });
      const vb = box({ x: cx - 90, y, w: 180, c: vc, name: vc.name, kind: vc.kind, sub: 'vCenter', mono: firstIp(vc), go: { page: vc.id } });
      if (up) vl(cx, up.y + up.h, vb.y, true);
      up = vb;
      y += BH + 40;
    }
    rail.push({ y: y + 10, a: 'CLUSTER', b: cl.kind });
    const groups = (cl.deps || []).filter((d: any) => d.ids),
      g = groups[0];
    const cb = box({
      x: cx - 120,
      y,
      w: 240,
      h: 76,
      c: cl,
      name: cl.name,
      kind: cl.kind,
      sub: cl.kind,
      mono: firstIp(cl) + (g ? ' · needs ' + g.need + ' of ' + g.ids.length : ''),
      sel: true,
      go: { page: cl.id },
    });
    if (up) vl(cx, up.y + up.h, cb.y, true);
    y += 76 + 44;
    const rowTop = y;
    if (row.length) {
      rail.push({ y: y + 6, a: cvms.length ? 'CVMs' : 'NODES', b: cvms.length ? 'One on each node' : 'Its nodes' });
      const placed: any[] = [];
      y = wrapRow(row, y, x0 + Math.max(0, (span - Math.min(avail, row.length * (CW + GAP) - GAP)) / 2), avail, CW, (c: any, bx: any, by_: any) => {
        const nd = c.kind === 'CVM' ? M.nodeOf(c) : c;
        placed.push(
          box({
            x: bx,
            y: by_,
            w: CW,
            c,
            name: c.name,
            kind: c.kind,
            sub: c.kind === 'CVM' ? 'CVM' + (nd ? ' on ' + nd.name : '') : c.kind,
            mono: firstIp(c),
            go: { v: 'cvm', id: c.id },
          }),
        );
      });
      const first = placed.filter((b: any) => b.y === rowTop);
      bus(cb, first, rowTop - 22, false);
    }
    const fabs = M.fabricsOf(cl);
    if (fabs.length) {
      y += 60;
      rail.push({ y: y + 6, a: 'NETWORK', b: nOf(fabs.length, 'Switch fabric', 'Switch fabrics') });
      const sws = M.switchesOf(nodes);
      let fx = x0;
      fabs.forEach((f) => {
        const mine = f.kind === 'Switch fabric' ? sws.filter((s) => M.fabOf(s) === f) : [f],
          w = mine.length * (260 + GAP) - GAP + 40;
        frames.push({ x: fx, y, w, h: BH + 28 + 44, label: f.name + (f.kind === 'Switch fabric' ? ' · Switch fabric' : ' · Switch') });
        mine.forEach((s, i) => {
          const cards = nodes.flatMap((n: any) => (n.net || []).flatMap((v: any) => v.nics.filter((x: any) => x.sw === s.id))).length;
          box({
            x: fx + 20 + i * (260 + GAP),
            y: y + 36,
            w: 260,
            c: s,
            name: s.name,
            kind: s.kind,
            sub: 'Switch · ' + nOf(cards, 'card', 'cards') + ' of ' + cl.name,
            mono: firstIp(s),
            go: { page: s.id },
          });
        });
        fx += w + 24;
      });
      if (row.length) vl(cx, y - 60 + 16, y, false);
      y += BH + 28 + 44;
      W = Math.max(width, fx);
    }
    H = y + 30;
    status =
      cl.name +
      ': ' +
      [
        pc ? 'its Prism Central' : 'no Prism Central',
        vc ? 'its vCenter' : '',
        row.length ? 'its ' + nOf(row.length, cvms.length ? 'CVM' : 'node', cvms.length ? 'CVMs' : 'nodes') : '',
        fabs.length ? 'the fabric its nodes use' : '',
      ]
        .filter(Boolean)
        .join(', ') +
      '.' +
      (row.length ? ' Click a ' + (cvms.length ? 'CVM' : 'node') + ' to see how its node is plugged in.' : '');
  }

  if (view.v === 'cvm') {
    const c: any = M.by.get(view.id),
      cl: any = c.part ? M.by.get(c.part) : null,
      nd = c.kind === 'CVM' ? M.nodeOf(c) : c,
      pc = cl ? M.pcOf(cl) : null;
    if (pc) crumbs.push({ name: pc.name, v: { v: 'pc', id: pc.id } as any });
    if (cl) crumbs.push({ name: cl.name, v: { v: 'cluster', id: cl.id } as any });
    crumbs.push({ name: c.name, page: c.id } as any);
    const vs = (nd && nd.net) || [],
      sws = nd ? M.switchesOf([nd]) : [],
      cx = x0 + Math.max(480, Math.min(avail, 740)) / 2;
    let y = 30;
    if (c !== nd) {
      rail.push({ y: y + 10, a: 'CVM', b: 'Controller VM' });
      box({
        x: cx - 110,
        y,
        w: 220,
        h: PH,
        c,
        name: c.name,
        kind: c.kind,
        sub: 'CVM' + (cl ? ' · ' + cl.name : ''),
        mono: firstIp(c),
        sel: true,
        go: { page: c.id },
      });
      vl(cx, y + PH, y + PH + 48);
      tags.push({ x: cx + 12, y: y + PH + 12, t: 'runs on' });
      y += PH + 48;
    }
    if (nd) {
      rail.push({ y: y + 10, a: 'NODE', b: nd.kind });
      const roles = nd.roles || {},
        ips = (nd.ips || []).map((ip: string) => (roles[ip] ? roles[ip] + ' ' : '') + ip).join(' · ');
      const nb = box({
        x: cx - 240,
        y,
        w: 480,
        h: 72 + Math.max(1, vs.length) * 34,
        c: nd,
        name: nd.name,
        kind: nd.kind,
        sub: ips || nd.kind,
        sel: c === nd,
        rows: vs.length
          ? vs.map((v: any) => ({ t: v.name + ' · ' + (v.mode || v.bond || 'one card') + (v.use ? ' · ' + v.use : ''), m: v.nics.map((x: any) => x.nic).join(', ') }))
          : [{ t: 'No virtual switch recorded', m: '' }],
        go: { page: nd.id },
      });
      y += nb.h;
      const fabs = uniq(sws.map(M.fabOf));
      if (sws.length) {
        y += 70;
        rail.push({ y: y + 6, a: 'NETWORK', b: nOf(fabs.length, 'Switch fabric', 'Switch fabrics') });
        const per = sws.length,
          w = Math.min(330, (Math.max(480, Math.min(avail, 740)) - (per - 1) * 40) / per);
        let fx = cx - (per * w + (per - 1) * 40) / 2;
        const top = y;
        fabs.forEach((f) => {
          const mine = sws.filter((s) => M.fabOf(s) === f),
            fw = mine.length * (w + 40) - 40 + 40;
          frames.push({ x: fx - 20, y: top - 34, w: fw, h: 0, label: f.kind === 'Switch fabric' ? f.name + ' · Switch fabric' : '' });
          mine.forEach((s: any) => {
            const rows = vs.flatMap((v: any) => v.nics.filter((x: any) => x.sw === s.id).map((x: any) => ({ t: x.port || 'port not recorded', m: '← ' + x.nic + ' · ' + v.name })));
            const sb = box({
              x: fx,
              y: top,
              w,
              h: 64 + Math.max(1, rows.length) * 34,
              c: s,
              name: s.name,
              kind: s.kind,
              sub: 'Switch · ' + firstIp(s),
              rows,
              go: { page: s.id },
            });
            const nics = rows.map((r: any) => r.m.split(' · ')[0].slice(2));
            const mx = sb.x + w / 2,
              nx = Math.min(Math.max(mx, nb.x + 30), nb.x + nb.w - 30);
            vl(nx, nb.y + nb.h, top - 46 + 12);
            hl(nx, mx, top - 46 + 12);
            vl(mx, top - 46 + 12, top);
            tags.push({ x: mx + 8, y: top - 46 - 8, t: nics.join(', ') });
            fx += w + 40;
          });
          frames[frames.length - 1].h = Math.max(...boxes.filter((b: any) => mine.includes(b.c)).map((b: any) => b.h)) + 54;
        });
        y = top + Math.max(...boxes.filter((b: any) => sws.includes(b.c)).map((b: any) => b.h)) + 20;
      }
      conns = vs.map((v: any) => ({
        head: v.name + ' · ' + (v.mode || v.bond || 'one card') + (v.use ? ' · ' + v.use : ''),
        lines: v.nics.length
          ? v.nics.map((x: any) => x.nic + ' → ' + (M.by.get(x.sw) ? (M.by.get(x.sw) as any).name : 'a switch not in Components') + (x.port ? ' ' + x.port : ''))
          : ['No card recorded'],
      }));
      // what one switch down does to this node
      const lose = sws.map((s: any) => {
        const dead = vs.filter((v: any) => v.nics.length && v.nics.every((x: any) => x.sw === s.id));
        return dead.length ? s.name + ' down: ' + dead.map((v: any) => v.name).join(', ') + ' loses every card' + (dead.some((v: any) => v.stop) ? ', and ' + nd.name + ' stops' : '') + '.' : '';
      });
      fails = sws.length
        ? lose.filter(Boolean).join(' ') ||
          'One switch down: ' +
            nd.name +
            ' works with limits, each virtual switch on its other card.' +
            (fabs.length === 1 && fabs[0].kind === 'Switch fabric' ? ' The whole fabric ' + fabs[0].name + ' down: ' + nd.name + ' stops' + (c !== nd ? ', and ' + c.name + ' with it.' : '.') : '')
        : 'No card of ' + nd.name + ' is on a known switch: Network of the nodes, in Edit, says where each card is plugged in.';
    } else tags.push({ x: x0, y: y + 10, t: 'The node this CVM runs on is not recorded.' });
    H = y + 30;
    status =
      c !== nd ? c.name + (nd ? ' runs on ' + nd.name : '') + '. ' + (sws.length ? 'Each card, and the port it is plugged into.' : '') : nd.name + ': each card, and the port it is plugged into.';
  }
  return { H, W, boxes, lines, frames, rail, tags, status, crumbs, more, conns, fails };
}

// The view itself. props: list, view {v, id, more}, setView(view), open(id) its page, byType(kind) the map of that type.
export class LevelMap extends React.Component<LevelMapProps, LevelMapState> {
  state: LevelMapState = { w: 1100 };
  pane = React.createRef();
  componentDidMount() {
    this.measure();
    (this as any).ro = window.ResizeObserver && new ResizeObserver(() => this.measure());
    if ((this as any).ro) (this as any).ro.observe(this.pane.current);
  }
  componentWillUnmount() {
    if ((this as any).ro) (this as any).ro.disconnect();
  }
  measure = () => {
    const el: any = this.pane.current;
    if (el && Math.abs(el.clientWidth - this.state.w) > 8) this.setState({ w: el.clientWidth });
  };
  act(g: any) {
    const p = this.props;
    if (!g) return;
    if (g.page) p.open(g.page);
    else if (g.kind) p.byType(g.kind);
    else if (g.more !== undefined) p.setView({ ...(p.view as object), more: (p.view as any).more === g.more ? null : g.more } as any);
    else p.setView(g);
  }
  render() {
    const p = this.props,
      v = p.view && ((p.view as any).v === 'all' || p.list.some((c: any) => c.id === (p.view as any).id)) ? p.view : { v: 'all' },
      L = layout(p.list, v, this.state.w);
    const last = L.crumbs.length - 1,
      A = '#2346e8',
      LN = '#6b7798';
    const crumbs = (
      <nav aria-label="Levels" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '4px 8px', fontSize: 15 }}>
        {L.crumbs.map((c: any, i) => (
          <Fragment key={i}>
            {i < last ? (
              <button
                type="button"
                onClick={() => this.act(c.v || { page: c.page })}
                style={{ minHeight: 40, padding: '0 6px', border: 0, background: 'transparent', color: A, fontWeight: 600, font: 'inherit' }}
              >
                {c.name}
              </button>
            ) : (
              <span aria-current="page" style={{ fontWeight: 650, padding: '0 6px' }}>
                {c.name}
              </span>
            )}
            {i < last ? (
              <span aria-hidden style={{ color: '#55607f' }}>
                ›
              </span>
            ) : null}
            {i === last && c.page ? (
              <a href={'#CompPage/' + encodeURIComponent(c.page)} style={{ marginLeft: 8, fontWeight: 600 }}>
                Open its page
              </a>
            ) : null}
          </Fragment>
        ))}
      </nav>
    );
    const svg = (
      <svg aria-hidden width={L.W} height={L.H} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible', pointerEvents: 'none' }}>
        {L.lines.map((l: any, i) => (
          <path key={i} d={'M ' + l.x1 + ' ' + l.y1 + ' L ' + l.x2 + ' ' + l.y2} fill="none" stroke={LN} strokeWidth={1.6} strokeDasharray={l.dash ? '6 5' : undefined} strokeLinecap="round" />
        ))}
      </svg>
    );
    const frames = L.frames.map((f, i) => (
      <div
        key={'f' + i}
        style={{
          position: 'absolute',
          left: f.x,
          top: f.y,
          width: f.w,
          height: f.h,
          boxSizing: 'border-box',
          border: '1px dashed #9aa6c7',
          borderRadius: 16,
          background: 'rgba(255,255,255,0.55)',
        }}
      >
        {f.label ? <span style={{ position: 'absolute', left: 12, top: -11, padding: '0 8px', background: '#f6f8fd', fontSize: 13, fontWeight: 600, color: '#3b4766' }}>{f.label}</span> : null}
      </div>
    ));
    const rail = L.rail.map((r, i) => (
      <div key={'r' + i} style={{ position: 'absolute', left: 12, top: r.y, width: RAIL - 24, display: 'flex', flexDirection: 'column', lineHeight: 1.25 }}>
        <span style={{ fontSize: 12, fontWeight: 700, letterSpacing: '0.06em', color: '#3b4766' }}>{r.a}</span>
        <span style={{ fontSize: 13, color: '#55607f' }}>{r.b}</span>
      </div>
    ));
    const tags = L.tags.map((t, i) => (
      <span key={'t' + i} style={{ position: 'absolute', left: t.x, top: t.y, fontSize: 13, color: '#55607f', whiteSpace: 'nowrap' }}>
        {t.t}
      </span>
    ));
    const boxes = L.boxes.map((b: any, i) => {
      const inner = [
        <span key="n" style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
          {b.kind ? <span style={{ flex: 'none', color: b.sel ? A : '#3b4766' }}>{icon(b.kind, 18)}</span> : null}
          <span style={{ fontWeight: 650, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{b.name}</span>
        </span>,
        <span key="s" style={{ fontSize: 13, color: '#55607f', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {b.sub}
        </span>,
        b.mono ? (
          <span
            key="m"
            style={{
              fontFamily: "'JetBrains Mono', Consolas, monospace",
              fontSize: 12,
              color: '#3b4766',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
            }}
          >
            {b.mono}
          </span>
        ) : null,
        ...b.rows.map((r: any, k: number) => (
          <span
            key={'r' + k}
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'space-between',
              gap: '0 10px',
              marginTop: k ? 2 : 6,
              padding: '5px 8px',
              borderRadius: 8,
              background: '#eef1f8',
              fontSize: 13,
            }}
          >
            <span style={{ fontWeight: 600 }}>{r.t}</span>
            <span style={{ fontFamily: "'JetBrains Mono', Consolas, monospace", fontSize: 12 }}>{r.m}</span>
          </span>
        )),
      ];
      const st = {
        position: 'absolute',
        left: b.x,
        top: b.y,
        width: b.w,
        minHeight: b.h,
        boxSizing: 'border-box',
        padding: '8px 10px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: b.rows.length ? 'flex-start' : 'center',
        textAlign: 'left',
        border: (b.sel ? 2 : 1) + 'px solid ' + (b.sel ? A : '#c9d1ea'),
        outline: p.match && b.c && p.match(b.c) ? '3px solid #ff9d3c' : 'none',
        outlineOffset: 2,
        borderRadius: 12,
        background: b.sel ? '#eef2ff' : '#ffffff',
        color: '#101a3a',
        font: 'inherit',
        fontSize: 14,
        lineHeight: 1.3,
        boxShadow: '0 1px 2px rgba(16,26,58,0.06)',
      };
      return b.go ? (
        <button
          key={i}
          type="button"
          data-c={b.c ? b.c.id : b.name}
          aria-label={(b.go.page ? 'Open the page of ' : b.go.kind ? 'Show the ' : b.go.more !== undefined ? 'Show ' : 'Look inside ') + b.name + (b.go.kind ? ' on the map' : '')}
          aria-expanded={b.go.more !== undefined ? (v as any).more === b.go.more : undefined}
          onClick={(e) => (b.go.page && (e.ctrlKey || e.metaKey) ? window.open('#CompPage/' + encodeURIComponent(b.go.page), '_blank') : this.act(b.go))}
          style={{ ...st, cursor: 'pointer' } as any}
        >
          {inner}
        </button>
      ) : (
        <div key={i} data-c={b.c ? b.c.id : b.name} style={st as any}>
          {inner}
        </div>
      );
    });
    const more = L.more ? (
      <div
        role="group"
        aria-label="More clusters"
        style={{
          position: 'absolute',
          left: (L.more as any).x,
          top: (L.more as any).y,
          zIndex: 3,
          minWidth: 260,
          padding: 6,
          borderRadius: 12,
          border: '1px solid #c9d1ea',
          background: '#ffffff',
          boxShadow: '0 8px 24px rgba(16,26,58,0.16)',
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        {(L.more as any).items.map((m: any, i: number) => (
          <button
            key={i}
            type="button"
            onClick={() => this.act(m.go)}
            style={{
              minHeight: 38,
              padding: '0 10px',
              border: 0,
              borderRadius: 8,
              background: 'transparent',
              color: '#101a3a',
              font: 'inherit',
              fontSize: 14,
              textAlign: 'left',
            }}
          >
            {m.name}
          </button>
        ))}
      </div>
    ) : null;
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {crumbs}
        <p role="status" style={{ margin: 0, color: '#55607f' }}>
          {L.status}
        </p>
        <div ref={this.pane as any} style={{ overflowX: 'auto', borderRadius: 16, background: '#f6f8fd', border: '1px solid #dce1ee' }}>
          <div style={{ position: 'relative', width: L.W, height: L.H, minWidth: '100%' }}>
            {frames}
            {svg}
            {rail}
            {tags}
            {boxes}
            {more}
          </div>
        </div>
        {L.conns.length ? (
          <section aria-label="How it is plugged in" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <h2 style={{ margin: 0, fontSize: 19, fontWeight: 650 }}>How it is plugged in</h2>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
              {L.conns.map((c: any, i: number) => (
                <div key={i} style={{ flex: '1 1 280px', padding: '12px 14px', borderRadius: 12, background: '#eef1f8' }}>
                  <div style={{ fontWeight: 650 }}>{c.head}</div>
                  {c.lines.map((l: any, k: number) => (
                    <div key={k} style={{ fontFamily: "'JetBrains Mono', Consolas, monospace", fontSize: 14 }}>
                      {l}
                    </div>
                  ))}
                </div>
              ))}
            </div>
            {L.fails ? <p style={{ margin: 0, padding: '12px 14px', borderRadius: 12, background: '#fff1cc', color: '#4a2f00' }}>{L.fails}</p> : null}
          </section>
        ) : null}
      </div>
    );
  }
}
