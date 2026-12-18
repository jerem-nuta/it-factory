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

const h = React.createElement;

// ---------- rules

// Every component that can be reached from these ones by following the links.
function below(links, ids) {
  const seen = new Set(ids),
    todo = [...ids];
  while (todo.length) {
    const x = todo.pop();
    links.forEach((l) => {
      if (l.a === x && !seen.has(l.b)) {
        seen.add(l.b);
        todo.push(l.b);
      }
    });
  }
  return seen;
}

// All the links, as { a, b, k, all }: a needs b.
export function linksOf(list) {
  const ids = new Set(list.map((c) => c.id)),
    own = [],
    extra = [];
  list.forEach((c) => {
    (c.deps || []).forEach((d, i) => {
      if (d.ids) {
        const m = [...new Set(d.ids)].filter((x) => ids.has(x) && x !== c.id);
        m.forEach((b) => own.push({ a: c.id, b, k: d.k === 'limit' ? 'limit' : 'stop', g: c.id + '#' + i, need: Math.max(1, Math.min(d.need || 1, m.length)), size: m.length }));
      } else if (ids.has(d.id) && d.id !== c.id) own.push({ a: c.id, b: d.id, k: d.k === 'limit' ? 'limit' : 'stop' });
    });
    // a vswitch needs one of the switches its NICs go to
    (c.net || []).forEach((v) => {
      const sw = [...new Set(v.nics.map((n) => n.sw))].filter((x) => ids.has(x) && x !== c.id);
      sw.forEach((b) =>
        own.push({
          a: c.id,
          b,
          k: v.stop ? 'stop' : 'limit',
          g: c.id + '@' + v.name,
          need: 1,
          size: sw.length,
          vs: v.name,
          via: v.nics.filter((n) => n.sw === b).map((n) => n.nic + ' to ' + (n.port || 'a port')),
        }),
      );
    });
  });
  const has = new Set(own.map((l) => l.a + ' ' + l.b));
  // What everything depends on. Not what it needs itself: the network does not need the DNS that runs on it.
  list
    .filter((c) => c.all)
    .forEach((s) => {
      const under = below(own, [s.id]);
      list.forEach((c) => {
        if (!c.all && !under.has(c.id) && !has.has(c.id + ' ' + s.id)) extra.push({ a: c.id, b: s.id, k: s.all === 'limit' ? 'limit' : 'stop', all: true });
      });
    });
  return own.concat(extra);
}

// What happens if these fail (one id or several). Stop: what needs them, directly or through others.
// A group stops its component when fewer than `need` of its members are left. Limit: what still works, but with less.
export function impact(links, which) {
  const ids = [].concat(which),
    stop = new Set(ids),
    limit = new Set(),
    groups = new Map();
  let n;
  links.forEach((l) => {
    if (!l.g) return;
    let g = groups.get(l.g);
    if (!g) groups.set(l.g, (g = { a: l.a, need: l.need, k: l.k, m: new Set() }));
    g.m.add(l.b);
  });
  const short = (g) => [...g.m].filter((x) => !stop.has(x)).length < g.need;
  do {
    n = stop.size;
    links.forEach((l) => {
      if (!l.g && l.k === 'stop' && stop.has(l.b)) stop.add(l.a);
    });
    groups.forEach((g) => {
      if (g.k === 'stop' && !stop.has(g.a) && short(g)) stop.add(g.a);
    });
  } while (stop.size > n);
  links.forEach((l) => {
    if (!l.g && l.k === 'limit' && stop.has(l.b) && !stop.has(l.a)) limit.add(l.a);
  });
  groups.forEach((g) => {
    if (!stop.has(g.a) && [...g.m].some((x) => stop.has(x))) limit.add(g.a);
  });
  ids.forEach((i) => {
    stop.delete(i);
    limit.delete(i);
  });
  return { stop, limit };
}

// What is around one component, up to lv levels each way (0 = no limit). Shared links (like DNS) are left out.
export function around(links, id, lv) {
  const own = links.filter((l) => !l.all),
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
      const next = [];
      own.forEach((l) => {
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
export function hiddenNear(links, shown) {
  const out = new Map();
  links
    .filter((l) => !l.all)
    .forEach((l) => {
      if (shown.has(l.a) && !shown.has(l.b)) out.set(l.a, (out.get(l.a) || 0) + 1);
      if (shown.has(l.b) && !shown.has(l.a)) out.set(l.b, (out.get(l.b) || 0) + 1);
    });
  return out;
}

// Groups of components that need each other: none of them can start first.
export function loopsOf(list, links) {
  const hard = links.filter((l) => l.k === 'stop'),
    reach = new Map(list.map((c) => [c.id, below(hard, [c.id])])),
    done = new Set(),
    out = [];
  list.forEach((c) => {
    if (done.has(c.id)) return;
    const group = list.filter((o) => reach.get(c.id).has(o.id) && reach.get(o.id).has(c.id)).map((o) => o.id);
    group.forEach((id) => done.add(id));
    if (group.length > 1) out.push(group);
  });
  return out;
}

// The order to start everything after a power cut: steps of component ids.
export function startOrder(list, links) {
  const loops = loopsOf(list, links),
    head = new Map(list.map((c) => [c.id, c.id]));
  loops.forEach((g) => g.forEach((id) => head.set(id, g[0])));
  const need = new Map(list.map((c) => [head.get(c.id), new Set()])),
    notes = [];
  const goes = (from, to, seen = new Set()) => from === to || [...need.get(from)].some((x) => !seen.has(x) && seen.add(x) && goes(x, to, seen));
  const add = (l) => {
    const a = head.get(l.a),
      b = head.get(l.b);
    if (a === b) return true;
    if (goes(b, a)) return false;
    need.get(a).add(b);
    return true;
  };
  links.filter((l) => l.k === 'stop').forEach(add);
  links
    .filter((l) => l.k === 'limit')
    .sort((x, y) => (x.all ? 1 : 0) - (y.all ? 1 : 0))
    .forEach((l) => {
      if (!add(l) && !l.all) notes.push(l);
    });
  const level = new Map(),
    rank = (x) => {
      if (!level.has(x)) {
        level.set(x, 0);
        level.set(x, Math.max(-1, ...[...need.get(x)].map(rank)) + 1);
      }
      return level.get(x);
    };
  const steps = [];
  list.forEach((c) => {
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
function rowsOf(list, links) {
  const ids = list.map((c) => c.id),
    hard = links.filter((l) => l.k === 'stop'),
    leaned = new Set(hard.map((l) => l.b));
  const down = new Map(ids.map((id) => [id, new Set()]));
  const goes = (from, to, seen = new Set()) => from === to || [...down.get(from)].some((x) => !seen.has(x) && seen.add(x) && goes(x, to, seen));
  // "works with limits" counts too, unless other things run on this component: a cluster stays under what runs on it
  hard.concat(links.filter((l) => l.k === 'limit' && !leaned.has(l.a))).forEach((l) => {
    if (!goes(l.b, l.a)) down.get(l.a).add(l.b);
  });
  const row = new Map(),
    rank = (x) => {
      if (!row.has(x)) {
        row.set(x, 0);
        row.set(x, Math.max(-1, ...[...down.get(x)].map(rank)) + 1);
      }
      return row.get(x);
    };
  ids.forEach(rank);
  const up = new Map(ids.map((id) => [id, []]));
  down.forEach((set, a) => set.forEach((b) => up.get(b).push(a)));
  const top = Math.max(0, ...row.values());
  // 2.0b: a switch, a network or a firewall stays at the bottom, also when nothing shown is linked to it
  const kindOf = new Map(list.map((c) => [c.id, c.kind])),
    low = (id) => ['net', 'shield'].includes(shapeOf(kindOf.get(id)));
  ids.forEach((id) => {
    if (!down.get(id).size) row.set(id, up.get(id).length ? Math.min(...up.get(id).map((a) => row.get(a))) - 1 : links.some((l) => l.a === id || l.b === id) || low(id) ? row.get(id) : top);
  });
  // no row gets too wide: what nothing depends on moves up (not the switches)
  const most = Math.max(5, Math.ceil(Math.sqrt(list.length) * 1.2));
  for (let r = 0; r < 200; r++) {
    const here = ids.filter((id) => row.get(id) === r),
      free = here.filter((id) => !up.get(id).length && !low(id));
    if (!here.length && r > Math.max(...row.values())) break;
    free.slice(0, Math.max(0, here.length - most)).forEach((id) => row.set(id, r + 1));
  }
  return row;
}

// Moves everything sideways, row by row, so that linked boxes come as close as their neighbours allow. Returns the width.
function place(rows, ways) {
  const near = new Map(),
    ups = new Map(),
    downs = new Map(),
    tie = (a, b, w) => {
      [
        [a, b],
        [b, a],
      ].forEach(([x, y]) => {
        if (!near.has(x)) near.set(x, []);
        near.get(x).push([y, w]);
      });
    };
  ways.forEach(({ way }) => {
    const a = way[0],
      b = way[way.length - 1];
    downs.set(a, (downs.get(a) || 0) + 1);
    ups.set(b, (ups.get(b) || 0) + 1);
  });
  ways.forEach(({ way, k }) =>
    way.slice(1).forEach((b, i) => {
      const a = way[i];
      tie(a, b, ((k === 'stop' ? 4 : 0.6) * (a.lane && b.lane ? 2 : 1)) / Math.sqrt((downs.get(way[0]) || 1) * (ups.get(way[way.length - 1]) || 1)));
    }),
  );
  const gap = (a, b) => (a.lane && b.lane ? 14 : a.lane || b.lane ? BW / 2 + 16 : BW + GX);
  rows.forEach((r) => {
    let x = 0;
    r.forEach((p, i) => {
      x += i ? gap(r[i - 1], p) : 0;
      p.x = x;
    });
    r.forEach((p) => {
      p.x -= x / 2;
    });
  });
  const settle = (r) => {
    // the best position of each box of a row, in this order and with these gaps
    let off = 0;
    const blocks = [];
    r.forEach((p, i) => {
      off += i ? gap(r[i - 1], p) : 0;
      let w = 0.6,
        s = 0;
      (near.get(p) || []).forEach(([o, k]) => {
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
    blocks.forEach((b) =>
      b.off.forEach((o, i) => {
        r[b.from + i].x = b.s / b.w + o;
      }),
    );
  };
  for (let n = 0; n < 80; n++) {
    rows.forEach(settle);
    rows.slice().reverse().forEach(settle);
  }
  const all = rows.flat(),
    left = Math.min(...all.map((p) => p.x - (p.lane ? 8 : BW / 2))),
    right = Math.max(...all.map((p) => p.x + (p.lane ? 8 : BW / 2)));
  all.forEach((p) => {
    p.x += PAD - left;
  });
  return right - left + 2 * PAD;
}

// Positions of the boxes, and the shape of each line.
export function layout(list, links) {
  const twice = new Set();
  links = links.filter((l) => {
    const key = l.a + ' ' + l.b;
    if (twice.has(key)) return false;
    twice.add(key);
    return true;
  });
  const shared = list.filter((c) => c.all),
    main = list.filter((c) => !c.all),
    inMain = new Set(main.map((c) => c.id));
  const own = links.filter((l) => !l.all),
    lines = own.filter((l) => inMain.has(l.a) && inMain.has(l.b));
  const at = new Map(),
    out = [];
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
      ranker: (x) =>
        x.nodes().forEach((v) => {
          x.node(v).rank = row.has(v) ? (top - row.get(v)) * 2 : -2;
        }),
    });
    main.forEach((c) => g.setNode(c.id, { width: BW, height: BH }));
    const flat = [];
    lines.forEach((l, i) => {
      const a = row.get(l.a),
        b = row.get(l.b);
      if (a === b) return flat.push(l);
      g.setEdge(a > b ? l.a : l.b, a > b ? l.b : l.a, { weight: l.k === 'stop' ? 3 : 1, labelpos: 'c', width: 0, height: 0, link: l, up: a < b }, String(i));
    });
    dagre(g); // which box is left of which, without too many crossings. Then place() brings them closer.
    main.forEach((c) => {
      const n = g.node(c.id);
      at.set(c.id, { x: n.x, y: n.y });
    });
    const rowY = [...new Set([...at.values()].map((p) => Math.round(p.y)))].sort((x, y) => x - y),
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
            const best = points.slice(1, -1).reduce((m, s) => (Math.abs(s.y - y) < Math.abs(m.y - y) ? s : m), { x: (p.x + q.x) / 2, y: 1e9 });
            return { x: best.x, y, lane: true };
          }),
      );
    });
    w = place(
      rowY.map((y) =>
        [...at.values()]
          .filter((p) => Math.abs(p.y - y) < 1)
          .concat([...lanes.values()].flat().filter((m) => m.y === y))
          .sort((a, b) => a.x - b.x),
      ),
      g.edges().map((e) => ({ way: [at.get(e.v), ...lanes.get(e.name), at.get(e.w)], k: g.edge(e).link.k })),
    );
    hh = g.graph().height;
    // where each line leaves and reaches a box: spread along its side
    const sides = new Map(),
      side = (id, s, key, put) => {
        const k = id + ' ' + s;
        if (!sides.has(k)) sides.set(k, []);
        sides.get(k).push({ key, put, x: at.get(id).x });
      };
    const ways = g.edges().map((e) => {
      const { link, up } = g.edge(e),
        p = at.get(e.v),
        q = at.get(e.w),
        mids = lanes.get(e.name),
        way = { link, up, p, q, mids, from: e.v + ' b', to: e.w + ' t' };
      side(e.v, 'b', mids.length ? mids[0].x : q.x, (x) => {
        way.x1 = x;
      });
      side(e.w, 't', mids.length ? mids[mids.length - 1].x : p.x, (x) => {
        way.x2 = x;
      });
      return way;
    });
    const arcs = flat.map((l) => {
      const p = at.get(l.a),
        q = at.get(l.b),
        between = main.some((c) => {
          const t = at.get(c.id);
          return c.id !== l.a && c.id !== l.b && Math.abs(t.y - p.y) < 1 && t.x > Math.min(p.x, q.x) && t.x < Math.max(p.x, q.x);
        }),
        way = { link: l, p, q, between };
      if (between) {
        side(l.a, 'b', q.x, (x) => {
          way.x1 = x;
        });
        side(l.b, 'b', p.x, (x) => {
          way.x2 = x;
        });
      }
      return way;
    });
    sides.forEach((ends) => {
      ends.sort((x, y) => x.key - y.key);
      const gap = ends.length > 1 ? Math.min(26, (BW - 60) / (ends.length - 1)) : 0;
      ends.forEach((e, i) => e.put(e.x + (i - (ends.length - 1) / 2) * gap));
    });
    ways.forEach((way) => {
      if (!way.mids.length && Math.abs(way.p.x - way.q.x) < BW * 0.6 && sides.get(way.from).length === 1 && sides.get(way.to).length === 1) way.x1 = way.x2 = (way.p.x + way.q.x) / 2;
    });
    ways.forEach(({ link, up, p, q, mids, x1, x2 }) => {
      let pts = [[x1, p.y + BH / 2]];
      mids.forEach((m) => pts.push([m.x, m.y - BH / 2 - 8], [m.x, m.y + BH / 2 + 8]));
      pts.push([x2, q.y - BH / 2]);
      if (up) pts.reverse();
      const last = pts.length - 1;
      pts[last] = [pts[last][0], pts[last][1] + (up ? 3 : -3)];
      out.push({ ...link, d: curve(pts) });
    });
    arcs.forEach(({ link, p, q, between, x1, x2 }) => {
      const s = q.x > p.x ? 1 : -1,
        y = p.y + BH / 2;
      out.push({ ...link, d: between ? `M${x1} ${y}C${x1} ${y + 44} ${x2} ${y + 44} ${x2} ${y + 3}` : `M${p.x + (s * BW) / 2} ${p.y}L${q.x - s * (BW / 2 + 3)} ${q.y}` });
    });
  }
  let frame = null;
  if (shared.length) {
    const { steps } = startOrder(
        shared,
        own.filter((l) => shared.some((c) => c.id === l.a) && shared.some((c) => c.id === l.b)),
      ),
      ids = steps.flat().reverse();
    const x = w + (w ? 16 : PAD),
      step = BH + 40;
    frame = { x, y: PAD, w: BW + 32, h: 56 + ids.length * step - 40 + 16 };
    ids.forEach((id, i) => at.set(id, { x: x + 16 + BW / 2, y: PAD + 56 + i * step + BH / 2 }));
    w = x + frame.w + PAD;
    hh = Math.max(hh, frame.y + frame.h + PAD);
    own.forEach((l) => {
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
      const lane = frame.x - 14,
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
function curve(pts) {
  const r = (n) => Math.round(n * 10) / 10;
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
function corners(pts) {
  let d = `M${pts[0][0]} ${pts[0][1]}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const [a, b, c] = [pts[i - 1], pts[i], pts[i + 1]],
      len = (p, q) => Math.hypot(q[0] - p[0], q[1] - p[1]),
      r = Math.min(12, len(a, b) / 2, len(b, c) / 2),
      to = (p) => {
        const n = len(b, p) || 1;
        return (b[0] + ((p[0] - b[0]) * r) / n).toFixed(1) + ' ' + (b[1] + ((p[1] - b[1]) * r) / n).toFixed(1);
      };
    d += `L${to(a)}Q${b[0]} ${b[1]} ${to(c)}`;
  }
  return d + `L${pts[pts.length - 1][0]} ${pts[pts.length - 1][1]}`;
}

// ---------- icons
const SHAPES = {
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
export const setIconOf = (f) => {
  chosenIcon = f;
};
export const ICONS = Object.keys(SHAPES);
export const shapeOf = (kind) => {
  const c = chosenIcon(kind);
  if (c && SHAPES[c]) return c;
  const k = (kind || '').toLowerCase(),
    hit = KINDS.find(([re]) => re.test(k));
  return hit ? hit[1] : 'box';
};
export function icon(kind, size = 20, shape) {
  return h('svg', {
    'aria-hidden': true,
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.8,
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
    style: { flex: 'none', display: 'block' },
    dangerouslySetInnerHTML: { __html: SHAPES[shape || shapeOf(kind)] },
  });
}

// ---------- drawing
const INK = '#101a3a',
  MUT = '#55607f',
  LINE = '#dce1ee',
  BLUE = '#2346e8',
  MONO = "'JetBrains Mono', Consolas, monospace";
const TONE = { none: '#8f9bbd', need: BLUE, stop: '#c4342c', limit: '#c98500' };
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
const chip = (k, text) =>
  h(
    'span',
    { style: { display: 'inline-block', padding: '2px 10px', borderRadius: 8, fontWeight: 600, background: k === 'stop' ? '#fde0dd' : '#ffe2a3', color: k === 'stop' ? '#8c0f16' : '#4a2f00' } },
    text,
  );
const cut = { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' };
const sample = (dash) =>
  h('svg', { 'aria-hidden': true, width: 34, height: 10, style: { flex: 'none' } }, h('path', { d: 'M1 5H33', stroke: '#6d7898', strokeWidth: 2, strokeDasharray: dash ? '5 4' : undefined }));

// Properties: list, links, sel, onSel(id or null), onOpen(id), match (ids found by the search, or null), q, onQ.
// plain: only a picture, where a click opens the page of a component.
// allLinks: the links of the whole map, for the impact when only a part is shown. hidden: Map id -> neighbours not shown.
// onFocus(id): show only it and what is around it. tabHref(id): the address of its page, to open in a new tab.
// also: more ids that fail with sel (Shift+click adds or removes one, with onAlso(ids)). impactOf(ids): the impact to show, else worked out here.
// actions(id): more buttons for the selected one, as [label, act]. onDouble(id): double-click, else onOpen. A component may have a note, shown after its type.
export class MapView extends React.Component {
  state = { z: 0, w: 0, hh: 0, full: false };
  box = React.createRef();
  pane = React.createRef();
  uid = 'map' + Math.random().toString(36).slice(2, 8);
  componentDidMount() {
    const el = this.pane.current;
    this.measure();
    this.ro = window.ResizeObserver && new ResizeObserver(() => this.measure());
    if (this.ro) this.ro.observe(el);
    el.addEventListener('wheel', this.wheel, { passive: false });
    document.addEventListener('fullscreenchange', this.left);
    window.addEventListener('keydown', this.key);
    window.addEventListener('resize', this.measure);
    const at = this.props.sel && this.box.current.querySelector('[data-c="' + CSS.escape(this.props.sel) + '"]');
    if (at) at.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
  componentWillUnmount() {
    if (this.ro) this.ro.disconnect();
    document.removeEventListener('fullscreenchange', this.left);
    window.removeEventListener('keydown', this.key);
    window.removeEventListener('resize', this.measure);
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  }
  measure = () => {
    const el = this.pane.current;
    if (!el) return;
    const w = el.clientWidth,
      hh = this.state.full ? el.clientHeight : window.innerHeight;
    if (Math.abs(w - this.state.w) > 1 || hh !== this.state.hh) this.setState({ w, hh });
  };
  left = () => {
    if (!document.fullscreenElement && this.state.full) this.setState({ full: false, z: 0 });
  };
  key = (e) => {
    if (e.key === 'Escape' && this.state.full && !document.fullscreenElement) this.setState({ full: false, z: 0 });
  };
  toggle = () => {
    const full = !this.state.full;
    this.setState({ full, z: 0 });
    if (full && this.box.current.requestFullscreen) this.box.current.requestFullscreen().catch(() => {});
    if (!full && document.fullscreenElement) document.exitFullscreen().catch(() => {});
  };
  plan() {
    // the same map is only laid out once
    const { list, links } = this.props,
      key = list.map((c) => c.id + c.all).join() + '|' + links.map((l) => l.a + l.k + l.b).join();
    if (key !== this.planKey) {
      this.planKey = key;
      this.planned = layout(list, links);
    }
    return this.planned;
  }
  wide(L) {
    const { w, hh, full } = this.state;
    if (!w) return 0.8;
    return full ? Math.min(1.35, w / L.w, (hh - 2) / L.h) : Math.max(0.5, Math.min(1, w / L.w));
  }
  zoom(to, cx, cy) {
    const el = this.pane.current,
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
      el.scrollTop = y * z - cy;
    });
  }
  wheel = (e) => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    const r = this.pane.current.getBoundingClientRect();
    this.zoom((this.state.z || this.wide(this.plan())) * Math.exp(-e.deltaY / 300), e.clientX - r.left, e.clientY - r.top);
  };
  grab = (e) => {
    if (e.button || e.pointerType === 'touch' || e.target.closest('button')) return;
    const el = this.pane.current;
    this.drag = { x: e.clientX, y: e.clientY, l: el.scrollLeft, t: el.scrollTop, moved: false };
    el.setPointerCapture(e.pointerId);
  };
  pull = (e) => {
    const d = this.drag;
    if (!d) return;
    const el = this.pane.current,
      dx = e.clientX - d.x,
      dy = e.clientY - d.y;
    if (Math.abs(dx) + Math.abs(dy) > 4) d.moved = true;
    el.scrollLeft = d.l - dx;
    el.scrollTop = d.t - dy;
  };
  drop = () => {
    const d = this.drag;
    this.drag = null;
    if (d && !d.moved && this.props.sel) this.props.onSel(null);
  };
  render() {
    const { list, links, sel, onSel, onOpen, match, q, onQ, plain, allLinks, hidden, onFocus, tabHref, onAlso, impactOf, actions, onDouble } = this.props,
      also = (this.props.also || []).filter((x) => x !== sel && list.some((c) => c.id === x)),
      { full } = this.state,
      L = this.plan(),
      z = this.state.z || this.wide(L);
    const cur = plain ? null : list.find((c) => c.id === sel),
      sels = cur ? [sel, ...also] : [],
      picked = new Set(sels),
      hit = cur ? (impactOf ? impactOf(sels) : impact(allLinks || links, sels)) : null,
      needs = new Set(cur ? links.filter((l) => l.a === sel).map((l) => l.b) : []),
      nStop = hit ? (hit.nStop ?? hit.stop.size) : 0,
      nLimit = hit ? (hit.nLimit ?? hit.limit.size) : 0;
    const down = (x) => picked.has(x) || hit.stop.has(x),
      toneOf = (l) => (!cur ? 'none' : l.a === sel && !also.length ? 'need' : hit.stop.has(l.a) && down(l.b) ? 'stop' : hit.limit.has(l.a) && down(l.b) ? 'limit' : 'none');
    const lines = L.lines
      .map((l) => ({ ...l, tone: toneOf(l) }))
      .filter((l) => !l.quiet || picked.has(l.a) || picked.has(l.b))
      .sort((x, y) => (x.tone === 'none' ? 0 : 1) - (y.tone === 'none' ? 0 : 1));
    const scrolls = full || z > this.wide(L) + 0.001;
    const strip = plain
      ? null
      : h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px 16px', minHeight: 48 } },
          full &&
            h('input', {
              type: 'search',
              'aria-label': 'Find a component',
              placeholder: 'Find a component',
              value: q,
              onChange: onQ,
              style: {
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
              },
            }),
          h(
            'div',
            { style: { flex: '1 1 420px', minWidth: 0, display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px 16px' } },
            h(
              'div',
              { role: 'status', style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px 10px', color: cur ? INK : MUT } },
              cur
                ? h(
                    React.Fragment,
                    null,
                    h(
                      'span',
                      null,
                      'If ',
                      ...sels.map((id, i) =>
                        h(React.Fragment, { key: id }, i ? (i === sels.length - 1 ? ' and ' : ', ') : '', h('strong', { style: { fontWeight: 650 } }, list.find((c) => c.id === id).name)),
                      ),
                      sels.length > 1 || cur.many ? ' fail:' : ' fails:',
                    ),
                    nStop > 0 && chip('stop', nStop + (nStop === 1 ? ' stops' : ' stop')),
                    nLimit > 0 && chip('limit', nLimit + (nLimit === 1 ? ' works with limits' : ' work with limits')),
                    !nStop && !nLimit && 'nothing else is affected.',
                    onAlso && h('span', { style: { fontSize: 14, color: MUT } }, 'Shift+click adds another failure.'),
                  )
                : 'Click a component to see what stops if it fails.',
            ),
            cur
              ? h(
                  'div',
                  { style: { display: 'flex', flexWrap: 'wrap', gap: 8 } },
                  onFocus && h('button', { type: 'button', style: { ...BTN, border: 0, background: BLUE, color: '#ffffff' }, onClick: () => onFocus(sel) }, 'Focus'),
                  ...(actions ? actions(sel) : []).map(([label, act]) => h('button', { key: label, type: 'button', style: BTN, onClick: act }, label)),
                  h('button', { type: 'button', style: onFocus ? BTN : { ...BTN, border: 0, background: BLUE, color: '#ffffff' }, onClick: () => onOpen(sel) }, 'Open its page'),
                  tabHref && h('a', { href: tabHref(sel), target: '_blank', rel: 'noopener', style: BTN }, 'Open in a new tab'),
                  h(
                    'button',
                    {
                      type: 'button',
                      style: BTN,
                      onClick: () => {
                        onSel(null);
                        if (onAlso) onAlso([]);
                      },
                    },
                    'Clear',
                  ),
                )
              : h(
                  React.Fragment,
                  null,
                  h('span', { style: { display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: 15 } }, sample(false), 'Stops without it'),
                  h('span', { style: { display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: 15 } }, sample(true), 'Works with limits'),
                ),
          ),
          h(
            'div',
            { role: 'group', 'aria-label': 'Zoom', style: { display: 'flex', gap: 6 } },
            h('button', { type: 'button', style: BTN, 'aria-label': 'Zoom out', onClick: () => this.zoom(z / 1.2) }, '−'),
            h('button', { type: 'button', style: BTN, 'aria-label': 'Zoom in', onClick: () => this.zoom(z * 1.2) }, '+'),
            h(
              'button',
              {
                type: 'button',
                style: BTN,
                onClick: () =>
                  this.setState({ z: full ? 0 : Math.min(1, this.state.w / L.w, Math.max(300, window.innerHeight - Math.max(0, this.pane.current.getBoundingClientRect().top) - 16) / L.h) }),
              },
              'Fit',
            ),
            h('button', { type: 'button', style: BTN, onClick: this.toggle }, full ? 'Exit full screen' : 'Full screen'),
          ),
        );
    const marker = (t) =>
      h(
        'marker',
        { key: t, id: this.uid + t, viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 9, markerHeight: 9, markerUnits: 'userSpaceOnUse', orient: 'auto' },
        h('path', { d: 'M1 1.2L9 5L1 8.8z', fill: TONE[t] }),
      );
    const card = (c) => {
      const p = L.at.get(c.id),
        me = picked.has(c.id),
        k = !cur || me ? '' : hit.stop.has(c.id) ? 'stop' : hit.limit.has(c.id) ? 'limit' : '',
        lost = (match && !match.has(c.id)) || (cur && !me && !k && !needs.has(c.id));
      const ips = c.ips || [],
        fq = c.fqdns || [],
        more = (a) => (a.length > 1 ? ' +' + (a.length - 1) : '');
      const row = (a) =>
        h(
          'span',
          { style: { display: 'flex', gap: 6, font: '500 11.5px/1.4 ' + MONO, color: k ? INK : MUT } },
          h('span', { style: cut }, a[0]),
          more(a) && h('span', { style: { flex: 'none' } }, more(a)),
        );
      return h(
        'button',
        {
          key: c.id,
          'data-c': c.id,
          type: 'button',
          'aria-pressed': plain ? undefined : me,
          'aria-current': plain && me ? 'true' : undefined,
          title: [c.name + ', ' + c.kind, ...fq, ...ips].join('\n'),
          'aria-label':
            c.name + ', ' + c.kind + (k === 'stop' ? ', stops' : k === 'limit' ? ', works with limits' : '') + (hidden && hidden.get(c.id) ? ', ' + hidden.get(c.id) + ' more not shown' : ''),
          onClick: (e) =>
            tabHref && (e.ctrlKey || e.metaKey)
              ? window.open(tabHref(c.id), '_blank', 'noopener')
              : plain
                ? onOpen(c.id)
                : e.shiftKey && onAlso && cur && c.id !== sel
                  ? onAlso(also.includes(c.id) ? also.filter((x) => x !== c.id) : also.concat(c.id))
                  : onSel(c.id === sel && !also.length ? null : c.id),
          onMouseDown: (e) => {
            if (tabHref && e.button === 1) e.preventDefault();
          },
          onAuxClick: (e) => {
            if (tabHref && e.button === 1) {
              e.preventDefault();
              window.open(tabHref(c.id), '_blank', 'noopener');
            }
          },
          onDoubleClick: plain ? undefined : () => (onDouble || onOpen)(c.id),
          style: {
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
          },
        },
        h(
          'span',
          { style: { display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 } },
          h(
            'span',
            {
              style: {
                flex: 'none',
                width: 30,
                height: 30,
                borderRadius: 9,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                background: k ? '#ffffff' : '#e3e9ff',
                color: k ? TONE[k] : BLUE,
              },
            },
            icon(c.kind, 18),
          ),
          h(
            'span',
            { style: { minWidth: 0, flex: 1, lineHeight: 1.25 } },
            h('span', { style: { display: 'block', fontWeight: 600, fontSize: 15, ...cut } }, c.name),
            h('span', { style: { display: 'block', fontSize: 13, color: k ? INK : MUT, ...cut } }, c.kind + (c.note ? ' · ' + c.note : '')),
          ),
        ),
        (fq.length > 0 || ips.length > 0) && h('span', { style: { display: 'block', minWidth: 0 } }, fq.length > 0 && row(fq), ips.length > 0 && row(ips)),
        hidden &&
          hidden.get(c.id) > 0 &&
          h(
            'span',
            {
              title: hidden.get(c.id) + ' linked components are not shown. Focus on it to see them.',
              style: { position: 'absolute', bottom: -11, right: 12, padding: '1px 9px', borderRadius: 7, fontWeight: 600, fontSize: 12.5, lineHeight: 1.5, background: '#101a3a', color: '#ffffff' },
            },
            '+' + hidden.get(c.id) + ' more',
          ),
        k &&
          h(
            'span',
            {
              style: {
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
              },
            },
            k === 'stop' ? 'Stops' : 'Limited',
          ),
      );
    };
    return h(
      'div',
      {
        ref: this.box,
        className: 'mapbox',
        style: full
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
          : { display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 },
      },
      strip,
      h(
        'div',
        {
          ref: this.pane,
          onPointerDown: this.grab,
          onPointerMove: this.pull,
          onPointerUp: this.drop,
          onPointerCancel: this.drop,
          role: 'group',
          'aria-label': 'Map',
          style: {
            position: 'relative',
            overflow: scrolls ? 'auto' : 'auto hidden',
            background: '#f7f9fe',
            border: '1px solid ' + LINE,
            borderRadius: 16,
            cursor: 'grab',
            ...(full ? { flex: 1, minHeight: 0 } : { height: scrolls ? Math.min(L.h * z + 2, Math.max(420, window.innerHeight * 0.78)) : L.h * z + 2 }),
          },
        },
        h(
          'div',
          { style: { position: 'relative', width: L.w * z, height: L.h * z, margin: full && L.h * z < this.state.hh ? (this.state.hh - L.h * z) / 2 + 'px auto 0' : '0 auto', overflow: 'hidden' } },
          h(
            'div',
            { style: { position: 'absolute', left: 0, top: 0, width: L.w, height: L.h, transform: 'scale(' + z + ')', transformOrigin: '0 0' } },
            L.frame &&
              h(
                'div',
                { style: { position: 'absolute', left: L.frame.x, top: L.frame.y, width: L.frame.w, height: L.frame.h, boxSizing: 'border-box', border: '2px dashed #c3cbe0', borderRadius: 18 } },
                h('div', { style: { padding: '14px 16px 0', fontSize: 15, fontWeight: 600, lineHeight: 1.2 } }, 'Used by everything'),
              ),
            h(
              'svg',
              { 'aria-hidden': true, width: L.w, height: L.h, style: { position: 'absolute', left: 0, top: 0, pointerEvents: 'none' } },
              h('defs', null, Object.keys(TONE).map(marker)),
              lines.map((l, i) =>
                h('path', {
                  key: i,
                  d: l.d,
                  fill: 'none',
                  stroke: TONE[l.tone],
                  strokeWidth: l.tone === 'none' ? 1.7 : 2.5,
                  strokeDasharray: l.k === 'limit' ? '6 5' : undefined,
                  opacity: cur && l.tone === 'none' ? 0.3 : 1,
                  markerEnd: 'url(#' + this.uid + l.tone + ')',
                }),
              ),
            ),
            list.map(card),
          ),
        ),
      ),
    );
  }
}
