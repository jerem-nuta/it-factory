import { Fragment } from 'react';
// The dependency map: its rules, its layout and its drawing.
// A component is { id, name, kind, fqdns, ips, desc, env, restricted, all, part, deps, net }.
//   deps: what it needs. { id, k }: k = 'stop' (it stops without it) or 'limit' (it still works, with limits).
//         { ids, need, k }: a group. It needs at least `need` of them, like a cluster and its CVMs.
//   part: '' or the id of the component it belongs to, like a node in a cluster. Its box folds into one with the others.
//   net:  its network, like a node: [{ name: 'vs0', use, bond, mode, stop, nics: [{ nic: 'eth0', sw: switch id, port: 'Ethernet1/1' }] }].
//         A vswitch works while one of its NICs reaches a working switch. stop: the component stops without it, else works with limits.
//   all: '' or 'stop' or 'limit'. Not empty when every other component depends on it, such as DNS.
import React from 'react';
import { layout as dagre, Graph } from '@dagrejs/dagre';
import type { Comp, CompMeta, StateAccess, StateDep, StateNet, StateRange } from './core/answers';
import type { ChangeEvent, KeyboardEvent, MouseEvent } from 'react';

export interface LinksOfListRow {
  deps: StateDep[];
  id: string;
  name: string;
  kind: string;
  desc: string;
  env: string;
  fqdns: string[];
  ips: string[];
  restricted: boolean;
  all: string;
  part: string;
  net: StateNet[];
  roles: Record<string, string>;
  ranges: StateRange[];
  nets: { cidr: string; role: string }[];
  meta: CompMeta;
  access: StateAccess[];
  team: string;
  place?: string;
  u?: number;
  uh?: number;
}
export interface WayVals {
  link: any;
  up: any;
  p: any;
  q: any;
  mids: any;
  from: string;
  to: string;
  x1?: any;
  x2?: any;
}
export interface WayVals2 {
  link: any;
  p: any;
  q: any;
  between: any;
  x1?: any;
  x2?: any;
}
export interface MapViewState {
  z: number;
  w: number;
  hh: number;
  full: boolean;
}
export interface MapViewListRow {
  all: string;
  id: string;
  name: string;
  kind: string;
  desc: string;
  env: string;
  fqdns: string[];
  ips: string[];
  restricted: boolean;
  part: string;
  net: StateNet[];
  deps: StateDep[];
  roles: Record<string, string>;
  ranges: StateRange[];
  nets: { cidr: string; role: string }[];
  meta: CompMeta;
  access: StateAccess[];
  team: string;
  place?: string;
  u?: number;
  uh?: number;
}
export interface MapViewProps {
  list: any[];
  links: any[];
  impactOf?: any;
  hidden?: any;
  sel: string;
  also?: any[];
  onAlso?: any;
  actions?: any;
  onDouble?: any;
  match?: any;
  q?: string;
  onQ?: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => void;
  onSel: (id: string) => void;
  onFocus?: any;
  tabHref?: any;
  onOpen: any;
  plain?: boolean;
  allLinks?: any;
}

// ---------- rules

// Every component that can be reached from these ones by following the links.
function below(links: any[], ids: string[]) {
  const seen = new Set(ids),
    todo = [...ids];
  while (todo.length) {
    const x = todo.pop();
    links.forEach((l: any) => {
      if (l.a === x && !seen.has(l.b)) {
        seen.add(l.b);
        todo.push(l.b);
      }
    });
  }
  return seen;
}

// All the links, as { a, b, k, all }: a needs b.
export function linksOf(list: Comp[] | LinksOfListRow[]) {
  const ids = new Set(list.map((c: any) => c.id)),
    own: any[] = [],
    extra: any[] = [];
  list.forEach((c: any) => {
    (c.deps || []).forEach((d: any, i: number) => {
      if (d.ids) {
        const m = [...new Set(d.ids)].filter((x) => ids.has(x) && x !== c.id);
        m.forEach((b) =>
          own.push({
            a: c.id,
            b,
            k: d.k === 'limit' ? 'limit' : 'stop',
            g: c.id + '#' + i,
            need: Math.max(1, Math.min(d.need || 1, m.length)),
            size: m.length,
          }),
        );
      } else if (ids.has(d.id) && d.id !== c.id) own.push({ a: c.id, b: d.id, k: d.k === 'limit' ? 'limit' : 'stop' });
    });
    // a vswitch needs one of the switches its NICs go to
    (c.net || []).forEach((v: any) => {
      const sw = [...new Set(v.nics.map((n: any) => n.sw))].filter((x) => ids.has(x) && x !== c.id);
      sw.forEach((b) =>
        own.push({
          a: c.id,
          b,
          k: v.stop ? 'stop' : 'limit',
          g: c.id + '@' + v.name,
          need: 1,
          size: sw.length,
          vs: v.name,
          via: v.nics.filter((n: any) => n.sw === b).map((n: any) => n.nic + ' to ' + (n.port || 'a port')),
        }),
      );
    });
  });
  const has = new Set(own.map((l: any) => l.a + ' ' + l.b));
  // What everything depends on. Not what it needs itself: the network does not need the DNS that runs on it.
  list
    .filter((c: any) => c.all)
    .forEach((s: any) => {
      const under = below(own, [s.id]);
      list.forEach((c: any) => {
        if (!c.all && !under.has(c.id) && !has.has(c.id + ' ' + s.id)) extra.push({ a: c.id, b: s.id, k: s.all === 'limit' ? 'limit' : 'stop', all: true });
      });
    });
  return own.concat(extra);
}

// What happens if these fail (one id or several). Stop: what needs them, directly or through others.
// A group stops its component when fewer than `need` of its members are left. Limit: what still works, but with less.
export function impact(links: any[], which: string) {
  const ids = [].concat(which as any),
    stop: any = new Set(ids) as any,
    limit = new Set(),
    groups = new Map();
  let n;
  links.forEach((l: any) => {
    if (!l.g) return;
    let g = groups.get(l.g);
    if (!g) groups.set(l.g, (g = { a: l.a, need: l.need, k: l.k, m: new Set() }));
    g.m.add(l.b);
  });
  const short = (g: any) => [...g.m].filter((x: any) => !stop.has(x)).length < g.need;
  do {
    n = stop.size;
    links.forEach((l: any) => {
      if (!l.g && l.k === 'stop' && stop.has(l.b as any)) stop.add(l.a as any);
    });
    groups.forEach((g: any) => {
      if (g.k === 'stop' && !stop.has(g.a as any) && short(g)) stop.add(g.a as any);
    });
  } while (stop.size > n);
  links.forEach((l: any) => {
    if (!l.g && l.k === 'limit' && stop.has(l.b as any) && !stop.has(l.a as any)) limit.add(l.a);
  });
  groups.forEach((g: any) => {
    if (!stop.has(g.a as any) && [...g.m].some((x: any) => stop.has(x as any))) limit.add(g.a);
  });
  ids.forEach((i) => {
    stop.delete(i);
    limit.delete(i);
  });
  return { stop, limit };
}

// What is around one component, up to lv levels each way (0 = no limit). Shared links (like DNS) are left out.
export function around(links: any[], id: string, lv: number) {
  const own = links.filter((l: any) => !l.all),
    keep = new Set([id]);
  [
    ['a', 'b'],
    ['b', 'a'],
  ].forEach(([from, to]) => {
    let edge = [id],
      n = 0;
    const seen = new Set([id]);
    while (edge.length && (!lv || n < lv)) {
      n++;
      const next: any[] = [];
      own.forEach((l: any) => {
        if (edge.includes(l[from]) && !seen.has(l[to])) {
          seen.add(l[to]);
          next.push(l[to]);
          keep.add(l[to]);
        }
      });
      edge = next;
    }
  });
  return keep;
}

// For each shown component, how many of its direct neighbours are not shown.
export function hiddenNear(links: any[], shown: Set<string>) {
  const out = new Map();
  links
    .filter((l: any) => !l.all)
    .forEach((l: any) => {
      if (shown.has(l.a) && !shown.has(l.b)) out.set(l.a, (out.get(l.a) || 0) + 1);
      if (shown.has(l.b) && !shown.has(l.a)) out.set(l.b, (out.get(l.b) || 0) + 1);
    });
  return out;
}

// Groups of components that need each other: none of them can start first.
export function loopsOf(list: Comp[] | LinksOfListRow[], links: any[]) {
  const hard = links.filter((l: any) => l.k === 'stop'),
    reach = new Map(list.map((c: any) => [c.id, below(hard, [c.id])])),
    done = new Set(),
    out: any[] = [];
  list.forEach((c: any) => {
    if (done.has(c.id)) return;
    const group = list.filter((o: any) => reach.get(c.id)!.has(o.id) && reach.get(o.id)!.has(c.id)).map((o: any) => o.id);
    group.forEach((id: string) => done.add(id));
    if (group.length > 1) out.push(group);
  });
  return out;
}

// The order to start everything after a power cut: steps of component ids.
export function startOrder(list: any, links: any) {
  const loops = loopsOf(list, links),
    head = new Map(list.map((c: any) => [c.id, c.id]));
  loops.forEach((g: any) => g.forEach((id: string) => head.set(id, g[0])));
  const need = new Map(list.map((c: any) => [head.get(c.id), new Set()])),
    notes: any[] = [];
  const goes: any = (from: any, to: any, seen = new Set()) => from === to || [...(need.get(from) as any)].some((x: any): any => !seen.has(x) && seen.add(x) && goes(x, to, seen));
  const add = (l: any) => {
    const a = head.get(l.a),
      b = head.get(l.b);
    if (a === b) return true;
    if (goes(b, a)) return false;
    (need.get(a) as any).add(b);
    return true;
  };
  links.filter((l: any) => l.k === 'stop').forEach(add);
  links
    .filter((l: any) => l.k === 'limit')
    .sort((x: any, y: any) => (x.all ? 1 : 0) - (y.all ? 1 : 0))
    .forEach((l: any) => {
      if (!add(l) && !l.all) notes.push(l);
    });
  const level = new Map(),
    rank = (x: any) => {
      if (!level.has(x)) {
        level.set(x, 0);
        level.set(x, Math.max(-1, ...[...(need.get(x) as any)].map(rank)) + 1);
      }
      return level.get(x);
    };
  const steps: any[] = [];
  list.forEach((c: any) => {
    const n = rank(head.get(c.id));
    (steps[n] = steps[n] || []).push(c.id);
  });
  return { steps: steps.filter(Boolean), loops, notes };
}

// ---------- layout
export const BW = 204,
  BH = 94;
const GX = 20,
  GY = 58,
  PAD = 20;

// The row of each component, counted from the bottom. What a component needs is always lower, as far as possible.
function rowsOf(list: any, links: any) {
  const ids = list.map((c: any) => c.id),
    hard = links.filter((l: any) => l.k === 'stop'),
    leaned = new Set(hard.map((l: any) => l.b));
  const down = new Map(ids.map((id: string) => [id, new Set()]));
  const goes: any = (from: any, to: any, seen = new Set()) => from === to || [...(down.get(from) as any)].some((x: any): any => !seen.has(x) && seen.add(x) && goes(x, to, seen));
  // "works with limits" counts too, unless other things run on this component: a cluster stays under what runs on it
  hard.concat(links.filter((l: any) => l.k === 'limit' && !leaned.has(l.a))).forEach((l: any) => {
    if (!goes(l.b, l.a)) (down.get(l.a) as any).add(l.b);
  });
  const row = new Map(),
    rank = (x: any) => {
      if (!row.has(x)) {
        row.set(x, 0);
        row.set(x, Math.max(-1, ...[...(down.get(x) as any)].map(rank)) + 1);
      }
      return row.get(x);
    };
  ids.forEach(rank);
  const up = new Map(ids.map((id: string) => [id, []]));
  down.forEach((set, a) => (set as any).forEach((b: any) => (up.get(b) as any).push(a)));
  const top = Math.max(0, ...row.values());
  // 2.0b: a switch, a network or a firewall stays at the bottom, also when nothing shown is linked to it
  const kindOf = new Map(list.map((c: any) => [c.id, c.kind])),
    low = (id: string) => ['net', 'shield'].includes(shapeOf(kindOf.get(id) as any) as any);
  ids.forEach((id: string) => {
    if (!(down.get(id) as any).size)
      row.set(id, (up.get(id) as any).length ? Math.min(...(up.get(id) as any).map((a: any) => row.get(a))) - 1 : links.some((l: any) => l.a === id || l.b === id) || low(id) ? row.get(id) : top);
  });
  // no row gets too wide: what nothing depends on moves up (not the switches)
  const most = Math.max(5, Math.ceil(Math.sqrt(list.length) * 1.2));
  for (let r = 0; r < 200; r++) {
    const here = ids.filter((id: string) => row.get(id) === r),
      free = here.filter((id: string) => !(up.get(id) as any).length && !low(id));
    if (!here.length && r > Math.max(...row.values())) break;
    free.slice(0, Math.max(0, here.length - most)).forEach((id: string) => row.set(id, r + 1));
  }
  return row;
}

// Moves everything sideways, row by row, so that linked boxes come as close as their neighbours allow. Returns the width.
function place(rows: any[], ways: any[]) {
  const near = new Map(),
    ups = new Map(),
    downs = new Map(),
    tie = (a: any, b: any, w: number) => {
      [
        [a, b],
        [b, a],
      ].forEach(([x, y]: any) => {
        if (!near.has(x)) near.set(x, []);
        near.get(x).push([y, w]);
      });
    };
  ways.forEach(({ way }: { way: any }) => {
    const a = way[0],
      b = way[way.length - 1];
    downs.set(a, (downs.get(a) || 0) + 1);
    ups.set(b, (ups.get(b) || 0) + 1);
  });
  ways.forEach(({ way, k }: { way: any; k: any }) =>
    way.slice(1).forEach((b: any, i: number) => {
      const a = way[i];
      tie(a, b, ((k === 'stop' ? 4 : 0.6) * (a.lane && b.lane ? 2 : 1)) / Math.sqrt((downs.get(way[0]) || 1) * (ups.get(way[way.length - 1]) || 1)));
    }),
  );
  const gap = (a: any, b: any) => (a.lane && b.lane ? 14 : a.lane || b.lane ? BW / 2 + 16 : BW + GX);
  rows.forEach((r: any) => {
    let x = 0;
    r.forEach((p: any, i: number) => {
      x += i ? gap(r[i - 1], p) : 0;
      p.x = x;
    });
    r.forEach((p: any) => {
      p.x -= x / 2;
    });
  });
  const settle = (r: any) => {
    // the best position of each box of a row, in this order and with these gaps
    let off = 0;
    const blocks: any[] = [];
    r.forEach((p: any, i: number) => {
      off += i ? gap(r[i - 1], p) : 0;
      let w = 0.6,
        s = 0;
      (near.get(p) || []).forEach(([o, k]: any) => {
        w += k;
        s += k * o.x;
      });
      blocks.push({ w, s: s - off * w, from: i, off: [off] });
      for (let n = blocks.length; n > 1 && blocks[n - 2].s / blocks[n - 2].w > blocks[n - 1].s / blocks[n - 1].w; n--) {
        const b = blocks.pop(),
          a = blocks[n - 2];
        a.w += b.w;
        a.s += b.s;
        a.off.push(...b.off);
      }
    });
    blocks.forEach((b: any) =>
      b.off.forEach((o: any, i: number) => {
        r[b.from + i].x = b.s / b.w + o;
      }),
    );
  };
  for (let n = 0; n < 80; n++) {
    rows.forEach(settle);
    rows.slice().reverse().forEach(settle);
  }
  const all = rows.flat(),
    left = Math.min(...all.map((p: any) => p.x - (p.lane ? 8 : BW / 2))),
    right = Math.max(...all.map((p: any) => p.x + (p.lane ? 8 : BW / 2)));
  all.forEach((p: any) => {
    p.x += PAD - left;
  });
  return right - left + 2 * PAD;
}

// Positions of the boxes, and the shape of each line.
export function layout(list: any, links: any) {
  const twice = new Set();
  links = links.filter((l: any) => {
    const key = l.a + ' ' + l.b;
    if (twice.has(key)) return false;
    twice.add(key);
    return true;
  });
  const shared = list.filter((c: any) => c.all),
    main = list.filter((c: any) => !c.all),
    inMain = new Set(main.map((c: any) => c.id));
  const own = links.filter((l: any) => !l.all),
    lines = own.filter((l: any) => inMain.has(l.a) && inMain.has(l.b));
  const at = new Map(),
    out: any[] = [];
  let w = 0,
    hh = 0;
  if (main.length) {
    const row = rowsOf(main, lines),
      top = Math.max(...row.values()),
      g = new Graph({ multigraph: true });
    g.setGraph({
      rankdir: 'TB',
      nodesep: GX,
      edgesep: 16,
      ranksep: GY,
      marginx: PAD,
      marginy: PAD,
      ranker: (x: any) =>
        x.nodes().forEach((v: any) => {
          x.node(v).rank = row.has(v) ? (top - row.get(v)) * 2 : -2;
        }),
    });
    main.forEach((c: any) => g.setNode(c.id, { width: BW, height: BH }));
    const flat: any[] = [];
    lines.forEach((l: any, i: number) => {
      const a = row.get(l.a),
        b = row.get(l.b);
      if (a === b) return flat.push(l);
      g.setEdge(a > b ? l.a : l.b, a > b ? l.b : l.a, { weight: l.k === 'stop' ? 3 : 1, labelpos: 'c', width: 0, height: 0, link: l, up: a < b }, String(i));
    });
    dagre(g); // which box is left of which, without too many crossings. Then place() brings them closer.
    main.forEach((c: any) => {
      const n = g.node(c.id);
      at.set(c.id, { x: n.x, y: n.y });
    });
    const rowY = [...new Set([...at.values()].map((p: any) => Math.round(p.y)))].sort((x, y) => x - y),
      lanes = new Map();
    g.edges().forEach((e) => {
      const { points } = g.edge(e),
        p = at.get(e.v),
        q = at.get(e.w);
      lanes.set(
        e.name,
        rowY
          .filter((y) => y > p.y + 1 && y < q.y - 1)
          .map((y) => {
            const best = points.slice(1, -1).reduce((m: any, s: any) => (Math.abs(s.y - y) < Math.abs(m.y - y) ? s : m), { x: (p.x + q.x) / 2, y: 1e9 });
            return { x: best.x, y, lane: true };
          }),
      );
    });
    w = place(
      rowY.map((y) =>
        [...at.values()]
          .filter((p: any) => Math.abs(p.y - y) < 1)
          .concat([...lanes.values()].flat().filter((m: any) => m.y === y))
          .sort((a: any, b: any) => a.x - b.x),
      ),
      g.edges().map((e) => ({ way: [at.get(e.v), ...lanes.get(e.name), at.get(e.w)], k: g.edge(e).link.k })),
    );
    hh = g.graph().height;
    // where each line leaves and reaches a box: spread along its side
    const sides = new Map(),
      side = (id: string, s: string, key: string, put: any) => {
        const k = id + ' ' + s;
        if (!sides.has(k)) sides.set(k, []);
        sides.get(k).push({ key, put, x: at.get(id).x });
      };
    const ways = g.edges().map((e) => {
      const { link, up } = g.edge(e),
        p = at.get(e.v),
        q = at.get(e.w),
        mids = lanes.get(e.name),
        way: WayVals = { link, up, p, q, mids, from: e.v + ' b', to: e.w + ' t' };
      side(e.v, 'b', mids.length ? mids[0].x : q.x, (x: any) => {
        way.x1 = x;
      });
      side(e.w, 't', mids.length ? mids[mids.length - 1].x : p.x, (x: any) => {
        way.x2 = x;
      });
      return way;
    });
    const arcs = flat.map((l: any) => {
      const p = at.get(l.a),
        q = at.get(l.b),
        between = main.some((c: any) => {
          const t = at.get(c.id);
          return c.id !== l.a && c.id !== l.b && Math.abs(t.y - p.y) < 1 && t.x > Math.min(p.x, q.x) && t.x < Math.max(p.x, q.x);
        }),
        way: WayVals2 = { link: l, p, q, between };
      if (between) {
        side(l.a, 'b', q.x, (x: any) => {
          way.x1 = x;
        });
        side(l.b, 'b', p.x, (x: any) => {
          way.x2 = x;
        });
      }
      return way;
    });
    sides.forEach((ends: any) => {
      ends.sort((x: any, y: any) => x.key - y.key);
      const gap = ends.length > 1 ? Math.min(26, (BW - 60) / (ends.length - 1)) : 0;
      ends.forEach((e: any, i: number) => e.put(e.x + (i - (ends.length - 1) / 2) * gap));
    });
    ways.forEach((way) => {
      if (!way.mids.length && Math.abs(way.p.x - way.q.x) < BW * 0.6 && sides.get(way.from).length === 1 && sides.get(way.to).length === 1) way.x1 = way.x2 = (way.p.x + way.q.x) / 2;
    });
    ways.forEach((({ link, up, p, q, mids, x1, x2 }: { link: any; up: any; p: any; q: any; mids: any; x1: any; x2: any }) => {
      const pts = [[x1, p.y + BH / 2]];
      mids.forEach((m: any) => pts.push([m.x, m.y - BH / 2 - 8], [m.x, m.y + BH / 2 + 8]));
      pts.push([x2, q.y - BH / 2]);
      if (up) pts.reverse();
      const last = pts.length - 1;
      pts[last] = [pts[last][0], pts[last][1] + (up ? 3 : -3)];
      out.push({ ...link, d: curve(pts) });
    }) as any);
    arcs.forEach((({ link, p, q, between, x1, x2 }: { link: any; p: any; q: any; between: any; x1: any; x2: any }) => {
      const s = q.x > p.x ? 1 : -1,
        y = p.y + BH / 2;
      out.push({
        ...link,
        d: between ? `M${x1} ${y}C${x1} ${y + 44} ${x2} ${y + 44} ${x2} ${y + 3}` : `M${p.x + (s * BW) / 2} ${p.y}L${q.x - s * (BW / 2 + 3)} ${q.y}`,
      });
    }) as any);
  }
  let frame: { x: number; y: number; w: number; h: number } | null = null;
  if (shared.length) {
    const { steps } = startOrder(
        shared,
        own.filter((l: any) => shared.some((c: any) => c.id === l.a) && shared.some((c: any) => c.id === l.b)),
      ),
      ids = steps.flat().reverse();
    const x = w + (w ? 16 : PAD),
      step = BH + 40;
    frame = { x, y: PAD, w: BW + 32, h: 56 + ids.length * step - 40 + 16 };
    ids.forEach((id: string, i) => at.set(id, { x: x + 16 + BW / 2, y: PAD + 56 + i * step + BH / 2 }));
    w = x + frame.w + PAD;
    hh = Math.max(hh, frame.y + frame.h + PAD);
    own.forEach((l: any) => {
      if (inMain.has(l.a) && inMain.has(l.b)) return;
      const p = at.get(l.a),
        q = at.get(l.b),
        col = !inMain.has(l.a) && !inMain.has(l.b);
      if (col && Math.abs(ids.indexOf(l.a) - ids.indexOf(l.b)) === 1) {
        const s = q.y > p.y ? 1 : -1;
        return out.push({ ...l, d: `M${p.x} ${p.y + (s * BH) / 2}L${q.x} ${q.y - s * (BH / 2 + 3)}` });
      }
      if (col) {
        const x1 = p.x - BW / 2,
          x2 = q.x - BW / 2 - 3;
        return out.push({ ...l, d: `M${x1} ${p.y}C${x1 - 14} ${p.y} ${x2 - 14} ${q.y} ${x2} ${q.y}` });
      }
      const lane = frame!.x - 14,
        fromMain = inMain.has(l.a),
        m = fromMain ? p : q,
        s = fromMain ? q : p,
        over = m.y - BH / 2 - GY / 2 + 6,
        pts = [
          [s.x - BW / 2 - (fromMain ? 3 : 0), s.y],
          [lane, s.y],
          [lane, over],
          [m.x + BW / 4, over],
          [m.x + BW / 4, m.y - BH / 2 - (fromMain ? 0 : 3)],
        ];
      out.push({ ...l, quiet: true, d: corners(fromMain ? pts.reverse() : pts) });
    });
  }
  return { w: Math.ceil(w), h: Math.ceil(hh), at, lines: out, frame };
}

// A line that leaves and arrives straight, and goes straight between the boxes of the rows it crosses.
function curve(pts: any[]) {
  const r = (n: number) => Math.round(n * 10) / 10;
  let d = `M${r(pts[0][0])} ${r(pts[0][1])}`;
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1],
      [x, y] = pts[i],
      m = (y0 + y) / 2;
    d += i % 2 ? (Math.abs(x - x0) < 0.5 ? `L${r(x)} ${r(y)}` : `C${r(x0)} ${r(m)} ${r(x)} ${r(m)} ${r(x)} ${r(y)}`) : `L${r(x)} ${r(y)}`;
  }
  return d;
}

// A line made of straight parts, with round corners.
function corners(pts: any[]) {
  let d = `M${pts[0][0]} ${pts[0][1]}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const [a, b, c] = [pts[i - 1], pts[i], pts[i + 1]],
      len = (p: any, q: any) => Math.hypot(q[0] - p[0], q[1] - p[1]),
      r = Math.min(12, len(a, b) / 2, len(b, c) / 2),
      to = (p: any) => {
        const n = len(b, p) || 1;
        return (b[0] + ((p[0] - b[0]) * r) / n).toFixed(1) + ' ' + (b[1] + ((p[1] - b[1]) * r) / n).toFixed(1);
      };
    d += `L${to(a)}Q${b[0]} ${b[1]} ${to(c)}`;
  }
  return d + `L${pts[pts.length - 1][0]} ${pts[pts.length - 1][1]}`;
}

// ---------- icons
const SHAPES: any = {
  net: '<rect x="9" y="3" width="6" height="5" rx="1.2"/><rect x="3" y="16" width="6" height="5" rx="1.2"/><rect x="15" y="16" width="6" height="5" rx="1.2"/><path d="M12 8v4M6 16v-4h12v4"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
  bolt: '<path d="M13 3L5 13.5h6L10 21l8-10.5h-6z"/>',
  cube: '<path d="M12 2.8l8.2 4.7v9L12 21.2l-8.2-4.7v-9z"/><path d="M12 12l8.2-4.5M12 12v9.2M12 12L3.8 7.5"/>',
  hub: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/>',
  globe: '<circle cx="12" cy="12" r="8.8"/><path d="M3.2 12h17.6M12 3.2c3.4 3.2 3.4 14.4 0 17.6M12 3.2c-3.4 3.2-3.4 14.4 0 17.6"/>',
  group: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-4 2.8-6 6.5-6s6.5 2 6.5 6M16 4.8a3.5 3.5 0 0 1 0 6.4M18 14.5c2.2.8 3.5 2.6 3.5 5.5"/>',
  db: '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  disk: '<path d="M4 13.5L6.4 5.6A2 2 0 0 1 8.3 4.2h7.4a2 2 0 0 1 1.9 1.4L20 13.5"/><rect x="3" y="13.5" width="18" height="6.5" rx="2"/><path d="M16.8 16.8h.01"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01"/>',
  layers: '<path d="M12 3l9 4.6-9 4.6-9-4.6z"/><path d="M3 12l9 4.6 9-4.6M3 16.4L12 21l9-4.6"/>',
  app: '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M3 9h18M6.5 6.5h.01M9.5 6.5h.01"/>',
  box: '<rect x="4" y="4" width="16" height="16" rx="3"/>',
  // 2.5e: NDB (it deploys databases, it is not one), a CVM, a VM, and the wheel of Kubernetes
  ndb: '<ellipse cx="11" cy="6" rx="7" ry="2.8"/><path d="M4 6v9c0 1.5 3 2.8 7 2.8M18 6v4"/><circle cx="17.5" cy="16.5" r="3.6"/><path d="M17.5 14.8v1.9l1.3.8"/>',
  cvm: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8.5 12.2l2.4 2.4 4.6-5"/>',
  vm: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  wheel: '<path d="M12 2.8l7.8 3.8 1.9 8.4-5.4 6.2H7.7L2.3 15l1.9-8.4z"/><circle cx="12" cy="12.4" r="2.4"/><path d="M12 6.6V10M12 14.8v3.4M6.6 10.6l3.2 1.1M17.4 10.6l-3.2 1.1"/>',
};
const KINDS = [
  [/^vm$|virtual machine/, 'vm'],
  [/database service|\bndb\b/, 'ndb'],
  [/^namespace$/, 'wheel'],
  [/switch|network|router|vlan|fabric/, 'net'],
  [/\b(power|ups|pdu|generator)\b/, 'bolt'],
  [/firewall|security/, 'shield'],
  [/kubernetes|k8s|nkp|openshift|rancher/, 'wheel'],
  [/\bcvm|controller vm/, 'cvm'],
  [/central|vcenter|\bnsx\b/, 'hub'],
  [/dns|internet/, 'globe'],
  [/directory|ldap|identity|sso|sign-in/, 'group'],
  [/database|sql|postgres|oracle|mariadb|mongo/, 'db'],
  [/storage|object|nas\b|nfs|backup|files/, 'disk'],
  [/node|server|host|machine/, 'server'],
  [/cluster|hypervisor|ahv|vmware|vsphere|proxmox/, 'layers'],
  [/app|service|registry/, 'app'],
];
export const TYPES = [
  'Power',
  'Network',
  'Switch fabric',
  'Switch',
  'Firewall',
  'Node',
  'CVM',
  'Nodes',
  'Server',
  'AHV cluster',
  'Nutanix ESXi cluster',
  'Nutanix Hyper-V cluster',
  'VMware cluster',
  'Proxmox cluster',
  'Kubernetes',
  'Prism Central',
  'Nutanix Central',
  'vCenter',
  'NSX Manager',
  'DNS service',
  'Directory',
  'Database service',
  'Storage',
  'Object storage',
  'Backup',
  'Application',
  'Other',
];
// The icon an admin chose for a type wins; otherwise it is guessed from the type's name
let chosenIcon = () => '';
export const setIconOf = (f: any) => {
  chosenIcon = f;
};
export const ICONS = Object.keys(SHAPES);
export const shapeOf = (kind: string) => {
  const c = (chosenIcon as any)(kind);
  if (c && SHAPES[c]) return c;
  const k = (kind || '').toLowerCase(),
    hit = KINDS.find(([re]) => (re as any).test(k));
  return hit ? hit[1] : 'box';
};
export function icon(kind: string, size = 20, shape?: string) {
  return (
    <svg
      aria-hidden
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      style={{ flex: 'none', display: 'block' }}
      dangerouslySetInnerHTML={{ __html: SHAPES[(shape || shapeOf(kind)) as any] }}
    />
  );
}

// ---------- drawing
const INK = '#101a3a',
  MUT = '#55607f',
  LINE = '#dce1ee',
  BLUE = '#2346e8',
  MONO = "'JetBrains Mono', Consolas, monospace";
const TONE: any = { none: '#8f9bbd', need: BLUE, stop: '#c4342c', limit: '#c98500' };
const BTN = {
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  minWidth: 44,
  minHeight: 44,
  padding: '0 14px',
  border: '1px solid ' + LINE,
  borderRadius: 12,
  background: '#ffffff',
  color: INK,
  fontWeight: 600,
  textDecoration: 'none',
  boxSizing: 'border-box',
};
const chip = (k: string, text: string) => (
  <span
    style={{
      display: 'inline-block',
      padding: '2px 10px',
      borderRadius: 8,
      fontWeight: 600,
      background: k === 'stop' ? '#fde0dd' : '#ffe2a3',
      color: k === 'stop' ? '#8c0f16' : '#4a2f00',
    }}
  >
    {text}
  </span>
);
const cut = { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' };
const sample = (dash: boolean) => (
  <svg aria-hidden width={34} height={10} style={{ flex: 'none' }}>
    <path d="M1 5H33" stroke="#6d7898" strokeWidth={2} strokeDasharray={dash ? '5 4' : undefined} />
  </svg>
);

// Properties: list, links, sel, onSel(id or null), onOpen(id), match (ids found by the search, or null), q, onQ.
// plain: only a picture, where a click opens the page of a component.
// allLinks: the links of the whole map, for the impact when only a part is shown. hidden: Map id -> neighbours not shown.
// onFocus(id): show only it and what is around it. tabHref(id): the address of its page, to open in a new tab.
// also: more ids that fail with sel (Shift+click adds or removes one, with onAlso(ids)). impactOf(ids): the impact to show, else worked out here.
// actions(id): more buttons for the selected one, as [label, act]. onDouble(id): double-click, else onOpen. A component may have a note, shown after its type.
export class MapView extends React.Component<MapViewProps, MapViewState> {
  state: MapViewState = { z: 0, w: 0, hh: 0, full: false };
  box = React.createRef();
  pane = React.createRef();
  uid = 'map' + Math.random().toString(36).slice(2, 8);
  componentDidMount() {
    const el = this.pane.current;
    this.measure();
    (this as any).ro = window.ResizeObserver && new ResizeObserver(() => this.measure());
    if ((this as any).ro) (this as any).ro.observe(el);
    (el as any).addEventListener('wheel', this.wheel, { passive: false });
    document.addEventListener('fullscreenchange', this.left);
    window.addEventListener('keydown', this.key as any);
    window.addEventListener('resize', this.measure);
    const at = this.props.sel && (this.box.current as any).querySelector('[data-c="' + CSS.escape(this.props.sel) + '"]');
    if (at) at.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
  componentWillUnmount() {
    if ((this as any).ro) (this as any).ro.disconnect();
    document.removeEventListener('fullscreenchange', this.left);
    window.removeEventListener('keydown', this.key as any);
    window.removeEventListener('resize', this.measure);
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  }
  measure = () => {
    const el: any = this.pane.current;
    if (!el) return;
    const w = el.clientWidth,
      hh = this.state.full ? el.clientHeight : window.innerHeight;
    if (Math.abs(w - this.state.w) > 1 || hh !== this.state.hh) this.setState({ w, hh });
  };
  left = () => {
    if (!document.fullscreenElement && this.state.full) this.setState({ full: false, z: 0 });
  };
  key = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape' && this.state.full && !document.fullscreenElement) this.setState({ full: false, z: 0 });
  };
  toggle = () => {
    const full = !this.state.full;
    this.setState({ full, z: 0 });
    if (full && (this.box.current as any).requestFullscreen) (this.box.current as any).requestFullscreen().catch(() => {});
    if (!full && document.fullscreenElement) document.exitFullscreen().catch(() => {});
  };
  plan() {
    // the same map is only laid out once
    const { list, links } = this.props,
      key = list.map((c: any) => c.id + c.all).join() + '|' + links.map((l: any) => l.a + l.k + l.b).join();
    if (key !== (this as any).planKey) {
      (this as any).planKey = key;
      (this as any).planned = layout(list, links);
    }
    return (this as any).planned;
  }
  wide(L: any) {
    const { w, hh, full } = this.state;
    if (!w) return 0.8;
    return full ? Math.min(1.35, w / L.w, (hh - 2) / L.h) : Math.max(0.5, Math.min(1, w / L.w));
  }
  zoom(to: number, cx?: number, cy?: number) {
    const el: any = this.pane.current,
      L = this.plan(),
      was = this.state.z || this.wide(L),
      z = Math.min(2, Math.max(0.25, to));
    if (cx === undefined) {
      cx = el.clientWidth / 2;
      cy = el.clientHeight / 2;
    }
    const x = (el.scrollLeft + cx) / was,
      y = (el.scrollTop + cy) / was;
    this.setState({ z }, () => {
      el.scrollLeft = x * z - cx;
      el.scrollTop = y * z - cy!;
    });
  }
  wheel = (e: MouseEvent<HTMLElement>) => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    const r = (this.pane.current as any).getBoundingClientRect();
    this.zoom((this.state.z || this.wide(this.plan())) * Math.exp(-(e as any).deltaY / 300), e.clientX - r.left, e.clientY - r.top);
  };
  grab = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button || e.pointerType === 'touch' || (e.target as any).closest('button')) return;
    const el: any = this.pane.current;
    (this as any).drag = { x: e.clientX, y: e.clientY, l: el.scrollLeft, t: el.scrollTop, moved: false };
    el.setPointerCapture(e.pointerId);
  };
  pull = (e: React.PointerEvent<HTMLDivElement>) => {
    const d = (this as any).drag;
    if (!d) return;
    const el: any = this.pane.current,
      dx = e.clientX - d.x,
      dy = e.clientY - d.y;
    if (Math.abs(dx) + Math.abs(dy) > 4) d.moved = true;
    el.scrollLeft = d.l - dx;
    el.scrollTop = d.t - dy;
  };
  drop = () => {
    const d = (this as any).drag;
    (this as any).drag = null;
    if (d && !d.moved && this.props.sel) (this.props.onSel as any)(null);
  };
  render() {
    const { list, links, sel, onSel, onOpen, match, q, onQ, plain, allLinks, hidden, onFocus, tabHref, onAlso, impactOf, actions, onDouble } = this.props,
      also = (this.props.also || []).filter((x: any) => x !== sel && list.some((c: any) => c.id === x)),
      { full } = this.state,
      L = this.plan(),
      z = this.state.z || this.wide(L);
    const cur = plain ? null : list.find((c: any) => c.id === sel),
      sels = cur ? [sel, ...also] : [],
      picked = new Set(sels),
      hit = cur ? (impactOf ? impactOf(sels) : impact(allLinks || links, sels as any)) : null,
      needs = new Set(cur ? links.filter((l: any) => l.a === sel).map((l: any) => l.b) : []),
      nStop = hit ? (hit.nStop ?? hit.stop.size) : 0,
      nLimit = hit ? (hit.nLimit ?? hit.limit.size) : 0;
    const down = (x: any) => picked.has(x) || hit.stop.has(x),
      toneOf = (l: any) => (!cur ? 'none' : l.a === sel && !also.length ? 'need' : hit.stop.has(l.a) && down(l.b) ? 'stop' : hit.limit.has(l.a) && down(l.b) ? 'limit' : 'none');
    const lines = L.lines
      .map((l: any) => ({ ...l, tone: toneOf(l) }))
      .filter((l: any) => !l.quiet || picked.has(l.a) || picked.has(l.b))
      .sort((x: any, y: any) => (x.tone === 'none' ? 0 : 1) - (y.tone === 'none' ? 0 : 1));
    const scrolls = full || z > this.wide(L) + 0.001;
    const strip = plain ? null : (
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px 16px', minHeight: 48 }}>
        {full && (
          <input
            type="search"
            aria-label="Find a component"
            placeholder="Find a component"
            value={q}
            onChange={onQ}
            style={{
              flex: '0 1 240px',
              minWidth: 0,
              minHeight: 44,
              padding: '0 14px',
              font: 'inherit',
              color: INK,
              background: '#eef1f8',
              border: '1px solid transparent',
              borderRadius: 12,
              boxSizing: 'border-box',
            }}
          />
        )}
        <div style={{ flex: '1 1 420px', minWidth: 0, display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px 16px' }}>
          <div role="status" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px 10px', color: cur ? INK : MUT }}>
            {cur ? (
              <>
                <span>
                  {'If '}
                  {sels.map((id: string, i) => (
                    <Fragment key={id}>
                      {i ? (i === sels.length - 1 ? ' and ' : ', ') : ''}
                      <strong style={{ fontWeight: 650 }}>{list.find((c: any) => c.id === id)!.name}</strong>
                    </Fragment>
                  ))}
                  {sels.length > 1 || (cur as any).many ? ' fail:' : ' fails:'}
                </span>
                {nStop > 0 && chip('stop', nStop + (nStop === 1 ? ' stops' : ' stop'))}
                {nLimit > 0 && chip('limit', nLimit + (nLimit === 1 ? ' works with limits' : ' work with limits'))}
                {!nStop && !nLimit && 'nothing else is affected.'}
                {onAlso && <span style={{ fontSize: 14, color: MUT }}>Shift+click adds another failure.</span>}
              </>
            ) : (
              'Click a component to see what stops if it fails.'
            )}
          </div>
          {cur ? (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {onFocus && (
                <button type="button" style={{ ...BTN, border: 0, background: BLUE, color: '#ffffff' } as any} onClick={() => onFocus(sel)}>
                  Focus
                </button>
              )}
              {(actions ? (actions as any)(sel) : []).map(([label, act]: any) => (
                <button key={label} type="button" style={BTN as any} onClick={act}>
                  {label}
                </button>
              ))}
              <button type="button" style={(onFocus ? BTN : { ...BTN, border: 0, background: BLUE, color: '#ffffff' }) as any} onClick={() => onOpen(sel)}>
                Open its page
              </button>
              {tabHref && (
                <a href={tabHref(sel)} target="_blank" rel="noopener" style={BTN as any}>
                  Open in a new tab
                </a>
              )}
              <button
                type="button"
                style={BTN as any}
                onClick={() => {
                  (onSel as any)(null);
                  if (onAlso) onAlso([]);
                }}
              >
                Clear
              </button>
            </div>
          ) : (
            <>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: 15 }}>{sample(false)}Stops without it</span>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: 15 }}>{sample(true)}Works with limits</span>
            </>
          )}
        </div>
        <div role="group" aria-label="Zoom" style={{ display: 'flex', gap: 6 }}>
          <button type="button" style={BTN as any} aria-label="Zoom out" onClick={() => this.zoom(z / 1.2)}>
            −
          </button>
          <button type="button" style={BTN as any} aria-label="Zoom in" onClick={() => this.zoom(z * 1.2)}>
            +
          </button>
          <button
            type="button"
            style={BTN as any}
            onClick={() =>
              this.setState({
                z: full ? 0 : Math.min(1, this.state.w / L.w, Math.max(300, window.innerHeight - Math.max(0, (this.pane.current as any).getBoundingClientRect().top) - 16) / L.h),
              })
            }
          >
            Fit
          </button>
          <button type="button" style={BTN as any} onClick={this.toggle}>
            {full ? 'Exit full screen' : 'Full screen'}
          </button>
        </div>
      </div>
    );
    const marker = (t: any) => (
      <marker key={t} id={this.uid + t} viewBox="0 0 10 10" refX={9} refY={5} markerWidth={9} markerHeight={9} markerUnits="userSpaceOnUse" orient="auto">
        <path d="M1 1.2L9 5L1 8.8z" fill={TONE[t]} />
      </marker>
    );
    const card = (c: any) => {
      const p = L.at.get(c.id),
        me = picked.has(c.id),
        k = !cur || me ? '' : hit.stop.has(c.id) ? 'stop' : hit.limit.has(c.id) ? 'limit' : '',
        lost = (match && !match.has(c.id)) || (cur && !me && !k && !needs.has(c.id));
      const ips = c.ips || [],
        fq = c.fqdns || [],
        more = (a: any) => (a.length > 1 ? ' +' + (a.length - 1) : '');
      const row = (a: any) => (
        <span style={{ display: 'flex', gap: 6, font: '500 11.5px/1.4 ' + MONO, color: k ? INK : MUT }}>
          <span style={cut}>{a[0]}</span>
          {more(a) && <span style={{ flex: 'none' }}>{more(a)}</span>}
        </span>
      );
      return (
        <button
          key={c.id}
          data-c={c.id}
          type="button"
          aria-pressed={plain ? undefined : me}
          aria-current={plain && me ? 'true' : undefined}
          title={[c.name + ', ' + c.kind, ...fq, ...ips].join('\n')}
          aria-label={
            c.name + ', ' + c.kind + (k === 'stop' ? ', stops' : k === 'limit' ? ', works with limits' : '') + (hidden && hidden.get(c.id) ? ', ' + hidden.get(c.id) + ' more not shown' : '')
          }
          onClick={(e) =>
            tabHref && (e.ctrlKey || e.metaKey)
              ? window.open(tabHref(c.id), '_blank', 'noopener')
              : plain
                ? onOpen(c.id)
                : e.shiftKey && onAlso && cur && c.id !== sel
                  ? onAlso(also.includes(c.id) ? also.filter((x: any) => x !== c.id) : also.concat(c.id))
                  : (onSel as any)(c.id === sel && !also.length ? null : c.id)
          }
          onMouseDown={(e) => {
            if (tabHref && e.button === 1) e.preventDefault();
          }}
          onAuxClick={(e) => {
            if (tabHref && e.button === 1) {
              e.preventDefault();
              window.open(tabHref(c.id), '_blank', 'noopener');
            }
          }}
          onDoubleClick={plain ? undefined : () => (onDouble || onOpen)(c.id)}
          style={{
            position: 'absolute',
            left: p.x - BW / 2,
            top: p.y - BH / 2,
            width: BW,
            height: BH,
            boxSizing: 'border-box',
            padding: me || k ? '5px 11px' : '6px 12px',
            textAlign: 'left',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
            gap: 5,
            color: INK,
            borderRadius: 14,
            opacity: lost ? 0.42 : 1,
            border: (me || k ? '2px ' : '1px ') + 'solid ' + (me ? BLUE : k ? TONE[k] : match && match.has(c.id) ? BLUE : needs.has(c.id) ? BLUE : '#c3cbe0'),
            background: me ? '#e3e9ff' : k === 'stop' ? '#fdeceb' : k === 'limit' ? '#fff4d6' : '#ffffff',
            boxShadow: c.fold ? '5px 5px 0 -1px #ffffff, 5px 5px 0 0 #c3cbe0, 10px 10px 0 -1px #ffffff, 10px 10px 0 0 #c3cbe0' : undefined,
          }}
        >
          <span style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
            <span
              style={{
                flex: 'none',
                width: 30,
                height: 30,
                borderRadius: 9,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                background: k ? '#ffffff' : '#e3e9ff',
                color: k ? TONE[k] : BLUE,
              }}
            >
              {icon(c.kind, 18)}
            </span>
            <span style={{ minWidth: 0, flex: 1, lineHeight: 1.25 }}>
              <span style={{ display: 'block', fontWeight: 600, fontSize: 15, ...cut }}>{c.name}</span>
              <span style={{ display: 'block', fontSize: 13, color: k ? INK : MUT, ...cut }}>{c.kind + (c.note ? ' · ' + c.note : '')}</span>
            </span>
          </span>
          {(fq.length > 0 || ips.length > 0) && (
            <span style={{ display: 'block', minWidth: 0 }}>
              {fq.length > 0 && row(fq)}
              {ips.length > 0 && row(ips)}
            </span>
          )}
          {hidden && hidden.get(c.id) > 0 && (
            <span
              title={hidden.get(c.id) + ' linked components are not shown. Focus on it to see them.'}
              style={{
                position: 'absolute',
                bottom: -11,
                right: 12,
                padding: '1px 9px',
                borderRadius: 7,
                fontWeight: 600,
                fontSize: 12.5,
                lineHeight: 1.5,
                background: '#101a3a',
                color: '#ffffff',
              }}
            >
              {'+' + hidden.get(c.id) + ' more'}
            </span>
          )}
          {k && (
            <span
              style={{
                position: 'absolute',
                top: -11,
                right: 12,
                padding: '1px 9px',
                borderRadius: 7,
                fontWeight: 600,
                fontSize: 12.5,
                lineHeight: 1.5,
                background: TONE[k],
                color: k === 'stop' ? '#ffffff' : '#2a1a00',
              }}
            >
              {k === 'stop' ? 'Stops' : 'Limited'}
            </span>
          )}
        </button>
      );
    };
    return (
      <div
        ref={this.box as any}
        className="mapbox"
        style={
          full
            ? {
                position: 'fixed',
                inset: 0,
                zIndex: 9,
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
                padding: 12,
                background: '#ffffff',
                color: INK,
                font: "400 16px/1.5 'Onest', 'Segoe UI', sans-serif",
              }
            : { display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 }
        }
      >
        {strip}
        <div
          ref={this.pane as any}
          onPointerDown={this.grab}
          onPointerMove={this.pull}
          onPointerUp={this.drop}
          onPointerCancel={this.drop}
          role="group"
          aria-label="Map"
          style={{
            position: 'relative',
            overflow: scrolls ? 'auto' : 'auto hidden',
            background: '#f7f9fe',
            border: '1px solid ' + LINE,
            borderRadius: 16,
            cursor: 'grab',
            ...(full ? { flex: 1, minHeight: 0 } : { height: scrolls ? Math.min(L.h * z + 2, Math.max(420, window.innerHeight * 0.78)) : L.h * z + 2 }),
          }}
        >
          <div
            style={{
              position: 'relative',
              width: L.w * z,
              height: L.h * z,
              margin: full && L.h * z < this.state.hh ? (this.state.hh - L.h * z) / 2 + 'px auto 0' : '0 auto',
              overflow: 'hidden',
            }}
          >
            <div style={{ position: 'absolute', left: 0, top: 0, width: L.w, height: L.h, transform: 'scale(' + z + ')', transformOrigin: '0 0' }}>
              {L.frame && (
                <div
                  style={{
                    position: 'absolute',
                    left: L.frame.x,
                    top: L.frame.y,
                    width: L.frame.w,
                    height: L.frame.h,
                    boxSizing: 'border-box',
                    border: '2px dashed #c3cbe0',
                    borderRadius: 18,
                  }}
                >
                  <div style={{ padding: '14px 16px 0', fontSize: 15, fontWeight: 600, lineHeight: 1.2 }}>Used by everything</div>
                </div>
              )}
              <svg aria-hidden width={L.w} height={L.h} style={{ position: 'absolute', left: 0, top: 0, pointerEvents: 'none' }}>
                <defs>{Object.keys(TONE).map(marker)}</defs>
                {lines.map((l: any, i: number) => (
                  <path
                    key={i}
                    d={l.d}
                    fill="none"
                    stroke={TONE[l.tone]}
                    strokeWidth={l.tone === 'none' ? 1.7 : 2.5}
                    strokeDasharray={l.k === 'limit' ? '6 5' : undefined}
                    opacity={cur && l.tone === 'none' ? 0.3 : 1}
                    markerEnd={'url(#' + this.uid + l.tone + ')'}
                  />
                ))}
              </svg>
              {list.map(card)}
            </div>
          </div>
        </div>
      </div>
    );
  }
}
