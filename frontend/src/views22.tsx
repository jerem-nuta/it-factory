// 2.2, the Dependency map in three views: Where it runs (Prism Centrals, their clusters, the switch fabrics), What it needs (one
// service in the middle, what it needs on the left, what uses it on the right) and VM traffic (the same, from Flow logs, with the
// ports on the arrows). A cluster and a VM each have a page that opens on top of any page: ClusterPage and VmPage, in Over.
import React from 'react';
import { AccessCard } from './accesscard';
import { model } from './levels';
import { linksOf, impact } from './map';
import { dbFacts, dbNames } from './ndb';
import { VolumeGroups } from './volumes';
import type { JSX } from 'react';
import type { Comp, Subnet, Traffic } from './core/answers';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { KeyboardEvent, ReactNode } from 'react';

const h = React.createElement;
const C = {
  navy: '#101a3a',
  blue: '#2346e8',
  line: '#dce1ee',
  pale: '#f3f5fb',
  soft: '#eef1f8',
  grey: '#55607f',
  red: '#9b1219',
  redBg: '#fde8e6',
  amber: '#fff4d6',
  green: '#14532d',
  greenBg: '#dff3e4',
};
const MONO = "'JetBrains Mono', Consolas, monospace";
export const NX = ['AHV cluster', 'Nutanix ESXi cluster', 'Nutanix Hyper-V cluster'];
// what runs things, not a service: a tag on the services, never a box in What it needs
const PHYS = new Set(['Nutanix Central', 'Prism Central', 'vCenter', 'Switch fabric', 'Switch', 'Node', 'CVM', ...NX]);
const nOf = (n: number, one: string, many: string) => n + ' ' + (n === 1 ? one : many);
const nat = (a: any, b: any) => a.name.localeCompare(b.name, undefined, { numeric: true });
const size = (b: any) => {
  if (b === null || b === undefined) return '–';
  const t = b / 1099511627776;
  return t >= 1 ? (Math.round(t * 10) / 10).toLocaleString('en-US') + ' TiB' : Math.round(b / 1073741824).toLocaleString('en-US') + ' GiB';
};
const pct = (u: any, t: any) => (u !== null && u !== undefined && t ? Math.round((100 * u) / t) : null);
const num = (n: number) => Number(n || 0).toLocaleString('en-US');
const when = (iso: string) => {
  const d = new Date(iso || '');
  return isNaN(d as any) ? '' : d.toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
};
const appOf = (v: any) => ((v.cats || []).find((x: any) => x.startsWith('AppType: ')) || '').slice(9);

// ---------- small parts
const btn = ((label: string, onClick: (() => void) | (() => Promise<void>) | (() => Window | null), o: any = {}) => (
  <button
    key={o.key}
    type="button"
    onClick={onClick}
    aria-label={o.aria}
    aria-pressed={o.pressed}
    disabled={o.disabled}
    style={{
      minHeight: o.small ? 38 : 44,
      padding: o.small ? '0 12px' : '0 16px',
      borderRadius: 12,
      border: o.primary ? 0 : '1px solid ' + C.blue,
      background: o.primary ? C.blue : o.pressed ? C.navy : '#ffffff',
      color: o.primary || o.pressed ? '#ffffff' : C.blue,
      fontWeight: 600,
      font: 'inherit',
      cursor: 'pointer',
      ...(o.style || {}),
    }}
  >
    {label}
  </button>
)) as any;
const chip = (t: string, warn?: boolean, key?: string) => (
  <span
    key={key}
    style={{
      display: 'inline-flex',
      alignItems: 'center',
      minHeight: 26,
      padding: '0 10px',
      borderRadius: 999,
      fontSize: 13,
      fontWeight: 600,
      background: warn ? C.redBg : C.soft,
      color: warn ? C.red : C.navy,
      whiteSpace: 'nowrap',
    }}
  >
    {t}
  </span>
);
const hint = (t: string, key?: string) => (
  <span key={key} style={{ fontSize: 14, color: C.grey }}>
    {t}
  </span>
);
const bar = (p: null | number) => (
  <span aria-hidden style={{ display: 'block', height: 6, borderRadius: 3, background: C.soft, overflow: 'hidden' }}>
    <span style={{ display: 'block', height: '100%', width: Math.min(100, p || 0) + '%', background: p! >= 85 ? '#b3161f' : p! >= 70 ? '#d97706' : C.blue }} />
  </span>
);
const th = (t: any, key: string) => (
  <th key={key} scope="col" style={{ padding: '8px 10px', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line, textAlign: 'left' }}>
    {t}
  </th>
);
const td = (t: any, key: string, o: { mono?: boolean } = {}) => (
  <td
    key={key}
    style={{
      padding: '8px 10px',
      borderBottom: '1px solid ' + C.line,
      verticalAlign: 'top',
      fontFamily: o.mono ? MONO : undefined,
      fontSize: o.mono ? 14 : undefined,
    }}
  >
    {t}
  </td>
);
const table = (label: string, heads: string[], rows: any, min = 560) => (
  <div style={{ overflowX: 'auto' }}>
    <table aria-label={label} style={{ width: '100%', minWidth: min, borderCollapse: 'collapse' }}>
      <thead>
        <tr>{heads.map(th as any)}</tr>
      </thead>
      <tbody>
        {rows.map((r: any, i: number) => (
          <tr key={i}>
            {r.map((x: any, k: number) =>
              k === 0 ? (
                <th key={k} scope="row" style={{ padding: '8px 10px', borderBottom: '1px solid ' + C.line, textAlign: 'left', verticalAlign: 'top', fontWeight: 600 }}>
                  {x}
                </th>
              ) : (
                td(x, k as any, { mono: false })
              ),
            )}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);

// CPU, memory and storage used, from the last reading of its Prism Central
export function capLines(c: Comp) {
  const k = (c.meta as any)?.cap || {};
  const out = [];
  if (k.cpuPct !== null && k.cpuPct !== undefined) out.push({ k: 'CPU', t: k.cpuPct + ' %', p: k.cpuPct });
  if (k.mem) out.push({ k: 'Memory', t: size(k.memUsed) + ' of ' + size(k.mem), p: pct(k.memUsed, k.mem) });
  if (k.sto) out.push({ k: 'Storage', t: size(k.stoUsed) + ' of ' + size(k.sto), p: pct(k.stoUsed, k.sto) });
  return out;
}
function Cap({ c }: { c: any }) {
  const ls = capLines(c);
  if (!ls.length) return hint('Capacity: not read yet');
  return (
    <span style={{ display: 'flex', flexDirection: 'column', gap: 6, width: '100%' }}>
      {ls.map((l) => (
        <span key={l.k} style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <span style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 13 }}>
            <span style={{ color: C.grey }}>{l.k}</span>
            <span>{l.t}</span>
          </span>
          {bar(l.p)}
        </span>
      ))}
    </span>
  );
}
const versText = (c: any) =>
  (c.meta?.vers || [])
    .filter((x: any) => ['AOS', 'AHV', 'ESXi', 'Hyper-V', 'Prism Central'].includes(x.product))
    .map((x: any) => x.product + ' ' + x.version)
    .join(' · ');
const protOf = (c: any) => {
  const p = c.meta?.prot || {};
  const read = !!(p.pdsAt || p.ppsAt),
    n = (p.pds || []).length + (p.pps || []).filter((x: any) => x.vms > 0).length;
  return { read, n, pds: p.pds || [], pps: p.pps || [], at: p.ppsAt || p.pdsAt || '' };
};
const subnetsOn = (subnets: any, id: string) => subnets.filter((s: any) => (s.els || []).includes(id) || (s.ranges || []).some((r: any) => r.el === id));

// ---------- Where it runs
export function RunView({ list, subnets, openCl, findVm, openVm }: { list: Comp[]; subnets: Subnet[]; openCl: any; findVm: any; openVm: any }) {
  const [fab, setFab] = React.useState('');
  const [q, setQ] = React.useState('');
  const [hits, setHits] = React.useState<any>(null);
  const timer = React.useRef(0);
  const M = model(list),
    cls = M.cls,
    groups = M.pcs
      .map((pc: any) => ({ pc, cls: cls.filter((c: any) => M.pcOf(c) === pc) }))
      .concat([{ pc: null, cls: cls.filter((c: any) => !M.pcOf(c)) }])
      .filter((g: any) => g.pc || g.cls.length),
    fabs = M.fabrics,
    lit = fab ? new Set(cls.filter((c: any) => M.fabricsOf(c).some((f) => f.id === fab)).map((c: any) => c.id)) : null;
  const onQ = (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
    const v = e.target.value;
    setQ(v);
    clearTimeout(timer.current);
    if (!v.trim()) return setHits(null);
    timer.current = setTimeout(async () => setHits(await findVm(v.trim())), 250);
  };
  const card = (c: any) => {
    const sto = c.meta?.sto || {},
      cap = c.meta?.cap || {},
      pr = protOf(c),
      nets = subnetsOn(subnets, c.id).length,
      fb = M.fabricsOf(c),
      on = lit && lit.has(c.id);
    const chips = [
      cap.vms !== undefined ? chip(nOf(cap.vms, 'VM', 'VMs'), false, 'v') : null,
      sto.containers ? chip(nOf(sto.containers.filter((x: any) => !x.internal).length, 'container', 'containers'), false, 'c') : null,
      sto.vgn !== undefined ? chip(nOf(sto.vgn, 'volume group', 'volume groups'), false, 'g') : null,
      chip(nOf(nets, 'subnet', 'subnets'), false, 's'),
      pr.read ? (pr.n ? chip(pr.n + ' protection', false, 'p') : chip('Not protected', true, 'p')) : null,
    ].filter(Boolean);
    return (
      <button
        key={c.id}
        type="button"
        onClick={() => openCl(c.id)}
        aria-haspopup="dialog"
        style={{
          all: 'unset',
          boxSizing: 'border-box',
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
          padding: '12px 14px',
          border: on ? '2px solid ' + C.blue : '1px solid #c9d1ea',
          borderRadius: 12,
          background: on ? '#eef3ff' : '#ffffff',
          cursor: 'pointer',
          minWidth: 0,
        }}
      >
        <b style={{ fontSize: 16 }}>{c.name}</b>
        <span style={{ fontSize: 14, color: C.grey }}>
          {[cap.nodes ? nOf(cap.nodes, 'node', 'nodes') : M.nodesOf(c).length ? nOf(M.nodesOf(c).length, 'node', 'nodes') : '', versText(c)].filter(Boolean).join(' · ') || c.kind}
        </span>
        <Cap c={c} />
        <span style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>{chips}</span>
        {hint(fb.length ? 'Cabled to ' + fb.map((f) => f.name).join(', ') : 'Not cabled to a known switch')}
      </button>
    );
  };
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
        <label htmlFor="vm-find" style={{ fontWeight: 500 }}>
          Open a VM
        </label>
        <input
          id="vm-find"
          type="search"
          value={q}
          onChange={onQ}
          placeholder="Its name or address"
          autoComplete="off"
          style={{
            flex: '0 1 320px',
            minHeight: 44,
            boxSizing: 'border-box',
            padding: '0 12px',
            font: 'inherit',
            border: '1px solid #8a94b3',
            borderRadius: 12,
          }}
        />
        {hits && (
          <div role="status" style={{ display: 'flex', flexWrap: 'wrap', gap: 6, flexBasis: '100%' }}>
            {hits.vms.length
              ? hits.vms.map((v: any) => btn(v.n + ' · ' + (v.ips[0] || v.clName), () => openVm(v.cl, v.id), { small: true, key: v.cl + v.id } as any))
              : hint('No VM matches, in the clusters read from Prism Central.')}
            {hits.more ? hint('and ' + hits.more + ' more: type more of the name') : null}
          </div>
        )}
      </div>
      {!cls.length && <p style={{ margin: 0 }}>No Nutanix cluster yet. Add a Prism Central in Components, then read it: its clusters come with it.</p>}
      {groups.map((g: any) => (
        <section
          key={g.pc ? g.pc.id : '-'}
          aria-label={g.pc ? g.pc.name : 'Without a Prism Central'}
          style={{ border: '1px solid ' + C.line, borderRadius: 16, padding: 14, display: 'flex', flexDirection: 'column', gap: 12, background: C.pale }}
        >
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '4px 12px' }}>
            <b style={{ fontSize: 17 }}>{g.pc ? g.pc.name : 'Without a Prism Central'}</b>
            {hint(g.pc ? [g.pc.meta?.region || '', versText(g.pc), (g.pc.ips || [])[0] || (g.pc.fqdns || [])[0] || ''].filter(Boolean).join(' · ') : 'Prism Element alone')}
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: 12 }}>{g.cls.length ? g.cls.sort(nat).map(card) : hint('No cluster yet')}</div>
        </section>
      ))}
      {fabs.length > 0 && (
        <section aria-label="Switch fabrics" style={{ border: '1px solid ' + C.line, borderRadius: 16, padding: 14, display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '4px 12px' }}>
            <b style={{ fontSize: 17 }}>Switch fabrics</b>
            {hint('Click one: the clusters cabled to it light up')}
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {fabs.map((f: any) =>
              btn(f.name + ' · ' + nOf(cls.filter((c: any) => M.fabricsOf(c).some((x) => x.id === f.id)).length, 'cluster', 'clusters'), () => setFab(fab === f.id ? '' : f.id), {
                pressed: fab === f.id,
                key: f.id,
                small: true,
              } as any),
            )}
          </div>
        </section>
      )}
    </div>
  );
}

// ---------- the boxes of What it needs and VM traffic: a centre, one or two columns each side, arrows with labels
function Columns({
  cols,
  center,
  heads,
  edges,
  onPick,
  extra,
  under,
}: {
  cols: any[];
  center: any;
  heads: { 0: string; 1: string; 3: string; 4: string } | { 1: string; 3: string };
  edges: any[];
  onPick: any;
  extra?: any;
  under?: { text: string; node: JSX.Element }[];
}) {
  const CW = 196,
    BH = 86,
    GY = 14,
    used = cols.map((c: any, i: number) => [c, i]).filter(([c]: any) => c.length),
    GX = edges.some((e: any) => e.label) ? 128 : 76;
  // 2.3a: under the middle box, its network cards or subnets (a dashed box), as drawn in the 2.2 demo
  const UH = under && under.length ? 18 + under.length * 22 : 0;
  const H = Math.max(Math.max(...used.map(([c]: any) => c.length)) * (BH + GY) - GY + 48, 40 + BH + (UH ? UH + 26 : 0));
  const pos = new Map();
  used.forEach(([c, i]: any, k: number) => {
    const hh = c.length * (BH + GY) - GY,
      y0 = 40 + (H - 40 - hh) / 2;
    c.forEach((b: any, j: number) => pos.set(b.id + '@' + i, { x: 12 + k * (CW + GX), y: y0 + j * (BH + GY), col: i, b }));
  });
  const W = 24 + used.length * CW + (used.length - 1) * GX;
  const at = (id: string, col: number) => pos.get(id + '@' + col);
  const lines: React.JSX.Element[] = [],
    labels: React.JSX.Element[] = [];
  edges.forEach((e: any, n: number) => {
    const a = at(e.a, e.ca),
      b = at(e.b, e.cb);
    if (!a || !b) return;
    const x1 = a.x + CW,
      y1 = a.y + BH / 2,
      x2 = b.x,
      y2 = b.y + BH / 2,
      mx = (x1 + x2) / 2;
    lines.push(
      <path key={n} d={`M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2 - 6} ${y2}`} fill="none" stroke="#8a94b3" strokeWidth={1.6} strokeDasharray={e.dash ? '6 5' : undefined} markerEnd="url(#v22arr)" />,
    );
    if (e.label)
      labels.push(
        <span
          key={n}
          style={{
            position: 'absolute',
            left: mx,
            top: (y1 + y2) / 2,
            transform: 'translate(-50%, -50%)',
            maxWidth: GX - 10,
            padding: '1px 6px',
            borderRadius: 8,
            background: '#ffffff',
            border: '1px solid ' + C.line,
            fontSize: 12,
            lineHeight: '15px',
            textAlign: 'center',
            fontFamily: MONO,
          }}
        >
          {e.label}
        </span>,
      );
  });
  const box = ([k, p]: any) => {
    const b = p.b,
      mid = b.id === center && p.col === 2;
    return (
      <div
        key={k}
        style={{
          position: 'absolute',
          left: p.x,
          top: p.y,
          width: CW,
          height: BH,
          boxSizing: 'border-box',
          border: mid ? '2px solid ' + C.blue : '1px solid #c9d1ea',
          borderRadius: 12,
          background: mid ? '#eef3ff' : '#ffffff',
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        <button
          type="button"
          disabled={!b.onClick && (mid || !onPick || b.fixed)}
          onClick={() => (b.onClick ? b.onClick() : onPick(b.id))}
          aria-label={b.aria || b.name + (mid ? '' : ': put it in the middle')}
          aria-expanded={b.onClick && b.open !== undefined ? b.open : undefined}
          style={{
            all: 'unset',
            flex: 1,
            padding: '8px 10px',
            display: 'flex',
            flexDirection: 'column',
            gap: 2,
            cursor: b.onClick || !(mid || b.fixed) ? 'pointer' : 'default',
            minWidth: 0,
          }}
        >
          <b title={b.name} style={{ fontSize: 15, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {b.name}
          </b>
          <span style={{ fontSize: 13, color: C.grey, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{b.sub || ''}</span>
          {b.tag ? <span style={{ fontSize: 12, color: C.blue, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{b.tag}</span> : null}
        </button>
        {b.more ? (
          <div style={{ position: 'absolute', right: 6, bottom: -14 }}>
            {btn(b.more.label, b.more.go, { small: true, aria: b.more.aria, style: { minHeight: 28, padding: '0 8px', fontSize: 13 } } as any)}
          </div>
        ) : null}
      </div>
    );
  };
  return (
    <div style={{ overflowX: 'auto', border: '1px solid ' + C.line, borderRadius: 16, background: C.pale }}>
      <div style={{ position: 'relative', width: W, height: H + 16, margin: '0 auto' }}>
        <svg width={W} height={H + 16} aria-hidden style={{ position: 'absolute', left: 0, top: 0 }}>
          <defs>
            <marker id="v22arr" viewBox="0 0 10 10" refX={9} refY={5} markerWidth={7} markerHeight={7} orient="auto-start-reverse">
              <path d="M0 0L10 5L0 10z" fill="#8a94b3" />
            </marker>
          </defs>
          {lines}
        </svg>
        {used.map(([, i]: any, k: number) =>
          (heads as any)[i] ? (
            <span key={'h' + i} style={{ position: 'absolute', left: 12 + k * (CW + GX), top: 10, fontSize: 13, fontWeight: 600, color: C.grey }}>
              {(heads as any)[i]}
            </span>
          ) : null,
        )}
        {labels}
        {[...pos].map(box)}
        {UH && at(center, 2) ? (
          <div
            key="under"
            style={{
              position: 'absolute',
              left: at(center, 2).x - 34,
              top: at(center, 2).y + BH + 18,
              width: CW + 68,
              boxSizing: 'border-box',
              padding: '6px 10px',
              border: '1px dashed #8a94b3',
              borderRadius: 10,
              background: '#ffffff',
              fontSize: 13,
              lineHeight: '22px',
            }}
          >
            {under!.map((l: any, k: number) => (
              <div key={k} style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={l.text}>
                {l.node || l.text}
              </div>
            ))}
          </div>
        ) : null}
        {UH && at(center, 2) ? (
          <span key="tick" aria-hidden style={{ position: 'absolute', left: at(center, 2).x + CW / 2, top: at(center, 2).y + BH + 2, height: 16, borderLeft: '2px dotted ' + C.blue }} />
        ) : null}
        {extra}
      </div>
    </div>
  );
}

// ---------- What it needs: the services, not what they run on
export function NeedView({ list, center, setCenter, back, canBack, openCl }: { list: Comp[]; center: any; setCenter: any; back: () => void; canBack: boolean; openCl: any }) {
  const [open, setOpen] = React.useState<any>({});
  const links = React.useMemo(() => linksOf(list), [list]);
  const by = new Map(list.map((c: any) => [c.id, c])),
    M = model(list),
    svc = list.filter((c: any) => !PHYS.has(c.kind) && !(c.part && by.has(c.part))).sort(nat);
  if (!svc.length) return <p style={{ margin: 0 }}>No service yet: add the applications and services in Components, with what each one needs.</p>;
  const isSvc = (id: string) => by.has(id) && !PHYS.has(by.get(id).kind) && !(by.get(id).part && by.has(by.get(id).part));
  const cen =
    center && isSvc(center)
      ? center
      : svc.slice().sort((a: any, b: any) => links.filter((l: any) => l.a === b.id || l.b === b.id).length - links.filter((l: any) => l.a === a.id || l.b === a.id).length)[0].id;
  const needs = (id: string) => [...new Set(links.filter((l: any) => l.a === id && !l.all && isSvc(l.b)).map((l: any) => l.b))],
    users = (id: string) => [...new Set(links.filter((l: any) => l.b === id && !l.all && isSvc(l.a)).map((l: any) => l.a))];
  // where it runs: a tag, never a line
  const onTag = (id: string) => {
    const runs = links
      .filter((l: any) => l.a === id && by.has(l.b) && NX.includes(by.get(l.b).kind))
      .map((l: any) => by.get(l.b))
      .map((cl) => cl.name + (M.pcOf(cl) ? ' · ' + M.pcOf(cl).name : ''));
    return runs.length ? 'on ' + [...new Set(runs)].join(', ') : '';
  };
  const boxOf = (id: string, side?: string) => {
    const c = by.get(id),
      more = side ? (side === 'l' ? needs(id) : users(id)).filter((x: any) => x !== cen) : [];
    return {
      id,
      name: c.name,
      sub: c.kind + (c.env ? ' · ' + c.env : ''),
      tag: onTag(id),
      more:
        side && (open[id] || more.length)
          ? open[id]
            ? { label: 'Fold', aria: 'Fold ' + c.name, go: () => setOpen({ ...open, [id]: false }) }
            : { label: '+' + more.length + ' more', aria: c.name + ': ' + more.length + ' more, show them', go: () => setOpen({ ...open, [id]: true }) }
          : null,
    };
  };
  const cols: any[] = [[], [], [], [], []],
    edges: any[] = [];
  const L = needs(cen),
    R = users(cen);
  cols[1] = L.map((x: any) => boxOf(x, 'l'));
  cols[3] = R.map((x: any) => boxOf(x, 'r')) as any;
  cols[2] = [{ ...boxOf(cen), fixed: true } as any];
  L.forEach((x: any) => {
    edges.push({ a: x, ca: 1, b: cen, cb: 2 });
    if (open[x])
      needs(x)
        .filter((y: any) => y !== cen && !L.includes(y))
        .forEach((y: any) => {
          if (!cols[0].some((b: any) => (b as any).id === y)) cols[0].push(boxOf(y) as any);
          edges.push({ a: y, ca: 0, b: x, cb: 1 });
        });
  });
  R.forEach((x: any) => {
    edges.push({ a: cen, ca: 2, b: x, cb: 3 });
    if (open[x])
      users(x)
        .filter((y: any) => y !== cen && !R.includes(y))
        .forEach((y: any) => {
          if (!cols[4].some((b: any) => (b as any).id === y)) cols[4].push(boxOf(y) as any);
          edges.push({ a: x, ca: 3, b: y, cb: 4 });
        });
  });
  // each arrow goes from what is needed to what needs it: dashed when it works with limits without it
  edges.forEach((e: any) => {
    const l = links.find((k: any) => k.a === e.b && k.b === e.a);
    e.dash = !!l && l.k === 'limit';
  });
  const imp = impact(links, cen),
    stops = [...imp.stop].filter(isSvc).map((x) => by.get(x).name),
    limits = [...imp.limit].filter(isSvc as any).map((x) => by.get(x).name),
    shared = list.filter((c: any) => c.all && c.id !== cen).map((c: any) => c.name),
    runs = links.filter((l: any) => l.a === cen && by.has(l.b) && NX.includes(by.get(l.b).kind)).map((l: any) => by.get(l.b));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
        <label htmlFor="need-pick" style={{ fontWeight: 500 }}>
          In the middle
        </label>
        <select
          id="need-pick"
          value={cen}
          onChange={(e) => {
            setOpen({});
            setCenter(e.target.value, cen);
          }}
          style={{ minHeight: 44, padding: '0 10px', borderRadius: 12, border: '1px solid #8a94b3', font: 'inherit', maxWidth: '100%' }}
        >
          {svc.map((c: any) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        {canBack && btn('Back', back, { small: true })}
        {hint('A box: put it in the middle. Dashed: works with limits without it.')}
      </div>
      <Columns
        cols={cols}
        center={cen}
        heads={{ 0: 'They need', 1: 'It needs', 3: 'Used by', 4: 'Those use it' }}
        edges={edges}
        onPick={(id: string) => {
          setOpen({});
          setCenter(id, cen);
        }}
      />
      <div role="status" style={{ display: 'flex', flexDirection: 'column', gap: 6, padding: '12px 14px', borderRadius: 12, background: stops.length ? C.redBg : C.soft }}>
        <b>{'If ' + by.get(cen).name + ' stops'}</b>
        <span>{stops.length ? 'Stops with it: ' + stops.join(', ') + '.' : 'No other service stops with it.'}</span>
        {limits.length ? <span>{'Works with limits: ' + limits.join(', ') + '.'}</span> : null}
        {runs.length ? (
          <span style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
            {hint('It runs on')}
            {runs.map((cl) => btn(cl.name, () => openCl(cl.id), { small: true, key: cl.id, aria: 'Open the page of ' + cl.name } as any))}
            {hint(': if that stops, it stops too.')}
          </span>
        ) : null}
        {shared.length ? hint('Like everything, it also uses ' + shared.join(', ') + '.') : null}
      </div>
    </div>
  );
}

// ---------- VM traffic: the groups of Flow logs (an AppType, a component, an address)
export function TalkView({
  load,
  center,
  setCenter,
  back,
  canBack,
  openVm,
  openComp,
}: {
  load: () => Promise<Traffic>;
  center: any;
  setCenter: any;
  back: () => void;
  canBack: boolean;
  openVm: any;
  openComp: any;
}) {
  const [data, setData] = React.useState<any>(null);
  const [open, setOpen] = React.useState(true);
  React.useEffect(() => {
    load().then(setData, (e: any) => setData({ err: e.message }));
  }, []);
  if (!data) return hint('Reading the traffic of the last 24 hours…');
  if (data.err)
    return (
      <p role="alert" style={{ margin: 0 }}>
        {data.err}
      </p>
    );
  if (!data.flows.length)
    return (
      <p style={{ margin: 0 }}>
        {data.on
          ? 'No traffic received in the last 24 hours: check, in each Prism Central, its syslog server and the policy hit logs (Administration, Add-ons, Flow logs).'
          : 'Flow logs are not on yet: an admin turns them on in Administration, Add-ons. VM traffic comes from the hit logs of Flow Network Security that each Prism Central sends.'}
      </p>
    );
  const by = new Map(data.groups.map((g: any) => [g.id, g])),
    weight = (id: string) => data.flows.filter((f: any) => f.f === id || f.t === id).reduce((a: any, f: any) => a + f.n, 0),
    cen = center && by.has(center) ? center : data.groups.slice().sort((a: any, b: any) => weight(b.id) - weight(a.id))[0].id;
  // 2.3a: as drawn in the 2.2 demo: what each box is, how many VMs, where it runs
  const sub = (g: any) =>
    g.kind === 'app'
      ? 'AppType: ' + g.name + ' · ' + nOf((g.vms || []).length || g.n, 'VM', 'VMs')
      : g.kind === 'component'
        ? g.what || 'Component'
        : g.kind === 'vm'
          ? 'VM'
          : 'Not a VM or a component known';
  const where = (g: any) => ((g.cls || []).length ? 'on ' + g.cls.join(', ') + ((g.pcs || []).length ? ' · ' + g.pcs.join(', ') : '') : '');
  const box = (id: string) => ({ id, name: (by.get(id) as any).name, sub: sub(by.get(id)), tag: where(by.get(id)) });
  const ins = data.flows.filter((f: any) => f.t === cen && f.f !== cen),
    outs = data.flows.filter((f: any) => f.f === cen && f.t !== cen),
    self = data.flows.find((f: any) => f.f === cen && f.t === cen),
    ports = (f: any) => f.p.slice(0, 3).join(', ') + (f.p.length > 3 ? ' +' + (f.p.length - 3) : '');
  const c0: any = by.get(cen),
    vms = c0.vms || [],
    mid =
      c0.kind === 'app' && vms.length
        ? {
            ...box(cen),
            tag: open ? 'Click: hide the details' : 'Click: disks, protection',
            onClick: () => setOpen(!open),
            open,
            aria: c0.name + ': ' + (open ? 'hide its VMs' : 'show its VMs, disks and protection'),
          }
        : { ...box(cen), fixed: true };
  const cols = [[], ins.map((f: any) => box(f.f)), [mid], outs.map((f: any) => box(f.t)), []];
  // its subnets, under it: each subnet of its VMs with how many VMs have a card there
  const nets = new Map();
  vms.forEach((v: any) =>
    v.nics.forEach((n: any) => {
      const k = n.sub + '|' + n.vlan,
        o = nets.get(k) || { sub: n.sub, vlan: n.vlan, vms: new Set() };
      o.vms.add(v.n);
      nets.set(k, o);
    }),
  );
  const under = [...nets.values()].slice(0, 6).map((o: any) => ({
    text: o.sub + ' · VLAN ' + (o.vlan || '–') + ' · ' + nOf(o.vms.size, 'VM', 'VMs'),
    node: (
      <>
        <b>{o.sub || 'no subnet'}</b>
        {' · VLAN ' + (o.vlan || '–') + ' · ' + nOf(o.vms.size, 'VM', 'VMs')}
      </>
    ),
  }));
  const prot = vms.filter((v: any) => v.prot).length,
    totalDisks = vms.reduce((a: any, v: any) => a + v.disks, 0),
    totalCap = vms.reduce((a: any, v: any) => a + v.cap, 0);
  const details =
    c0.kind === 'app' && vms.length
      ? card(
          <b style={{ fontSize: 16 }}>{c0.name}</b>,
          <span style={{ fontSize: 15, color: C.grey }}>
            {nOf(vms.length, 'VM', 'VMs') + (where(c0) ? ' · ' + where(c0) : '') + ' · '}
            <b style={{ color: prot < vms.length ? C.red : C.green }}>{prot + ' of ' + vms.length + ' protected'}</b>
          </span>,
          <div style={{ overflowX: 'auto' }}>
            {mini(
              'VMs of ' + c0.name,
              ['VM', { t: 'Disks', r: true }, { t: 'Capacity', r: true }, 'Interface, subnet', 'Protected'],
              vms.map((v: any) => [
                <button type="button" onClick={() => openVm(v.cl, v.id)} style={{ all: 'unset', cursor: 'pointer', color: C.blue, fontWeight: 600 }}>
                  {v.n}
                </button>,
                String(v.disks),
                size(v.cap),
                <span>
                  {v.nics.map((n: any, k: number) => (
                    <span key={k} style={{ display: 'block' }}>
                      {n.nic + ' ' + (n.sub || '–')}
                    </span>
                  ))}
                </span>,
                v.prot ? 'Yes' : <b style={{ color: C.red }}>No</b>,
              ]),
              ['Total', String(totalDisks), size(totalCap), '', ''],
            )}
          </div>,
          vms.length >= 200 ? hint('The first 200 VMs.') : null,
        )
      : null;
  const edges = ins
    .map((f: any) => ({ a: f.f, ca: 1, b: cen, cb: 2, label: ports(f), dash: !f.act.includes('ALLOW') && !f.act.includes('ALLOWED') }))
    .concat(outs.map((f: any) => ({ a: cen, ca: 2, b: f.t, cb: 3, label: ports(f) })));
  const c: any = c0;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
        <label htmlFor="talk-pick" style={{ fontWeight: 500 }}>
          In the middle
        </label>
        <select
          id="talk-pick"
          value={cen}
          onChange={(e) => setCenter(e.target.value, cen)}
          style={{ minHeight: 44, padding: '0 10px', borderRadius: 12, border: '1px solid #8a94b3', font: 'inherit', maxWidth: '100%' }}
        >
          {data.groups.map((g: any) => (
            <option key={g.id} value={g.id}>
              {g.name + (g.kind === 'app' ? ' (AppType)' : '')}
            </option>
          ))}
        </select>
        {canBack && btn('Back', back, { small: true })}
        {c.kind === 'vm' && btn('Open the page of ' + c.name, () => openVm(c.el, c.vm), { small: true })}
        {c.kind === 'component' && btn('Open the page of ' + c.name, () => openComp(c.el), { small: true })}
        {hint('The last ' + data.hours + ' hours. Ports on the arrows; dashed: dropped.')}
      </div>
      <Columns cols={cols} center={cen} heads={{ 1: 'Talks to it', 3: 'It talks to' }} edges={edges} onPick={(id: string) => setCenter(id, cen)} under={under} />
      {open ? details : null}
      {self ? hint('Between its own VMs: ' + self.p.join(', ') + ', ' + num(self.n) + ' connections.') : null}
      {table(
        'Every flow of the last ' + data.hours + ' hours',
        ['From', 'To', 'Ports', 'Connections', 'Action', 'Policies'],
        data.flows
          .filter((f: any) => f.f === cen || f.t === cen)
          .concat(data.flows.filter((f: any) => f.f !== cen && f.t !== cen))
          .slice(0, 300)
          .map((f: any) => [
            (by.get(f.f) as any).name,
            (by.get(f.t) as any).name,
            <span style={{ fontFamily: MONO, fontSize: 14 }}>{f.p.join(', ')}</span>,
            num(f.n),
            f.act.join(', '),
            f.pol.join(', ') || '–',
          ]),
        760,
      )}
      {data.flows.length > 300 ? hint('The 300 largest of ' + data.flows.length + ' flows, those of the middle first.') : null}
    </div>
  );
}

// ---------- the page of a cluster, on top
const TABS = [
  ['ov', 'Overview'],
  ['sto', 'Storage'],
  ['vg', 'Volume groups'],
  ['net', 'Networks'],
  ['pro', 'Protection'],
  ['vm', 'VMs'],
];
function Dialog({ title, sub, onClose, children, label }: { title: any; sub?: string; onClose: any; children?: ReactNode; label: string }) {
  const ref = React.useRef(null),
    closeRef = React.useRef(onClose);
  closeRef.current = onClose;
  React.useEffect(() => {
    const prev: any = document.activeElement;
    if (ref.current) (ref.current as any).focus();
    // Escape closes it wherever the focus is, also when the button pressed last became disabled
    const key = (e: KeyboardEvent<HTMLInputElement>) => e.key === 'Escape' && closeRef.current();
    document.addEventListener('keydown', key as any);
    return () => {
      document.removeEventListener('keydown', key as any);
      if (prev && prev.focus) prev.focus();
    };
  }, []);
  return (
    <div
      onClick={(e) => e.target === e.currentTarget && onClose()}
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 60,
        display: 'flex',
        alignItems: 'flex-start',
        justifyContent: 'center',
        padding: '3vh 12px',
        overflowY: 'auto',
        background: 'rgba(16,22,46,0.55)',
        fontFamily: "'Onest', 'Segoe UI', sans-serif",
        fontSize: 16,
        lineHeight: 1.45,
      }}
    >
      <div
        role="dialog"
        aria-modal
        aria-label={label}
        tabIndex={-1}
        ref={ref}
        style={{
          width: 'min(980px, 100%)',
          boxSizing: 'border-box',
          padding: '22px 24px',
          borderRadius: 20,
          background: '#ffffff',
          color: C.navy,
          display: 'flex',
          flexDirection: 'column',
          gap: 14,
          outline: 'none',
        }}
      >
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px 14px' }}>
          <h2 style={{ margin: 0, fontSize: 24, flex: '1 1 260px' }}>{title}</h2>
          {sub ? hint(sub) : null}
          {btn('Close', onClose, { small: true })}
        </div>
        {children}
      </div>
    </div>
  );
}

export function ClusterPage({
  c,
  list,
  subnets,
  tab: asked,
  setTab,
  close,
  openVm,
  loadVms,
  go,
  admin,
  makeComps,
  call,
}: {
  c: Comp;
  list: Comp[];
  subnets: Subnet[];
  tab: any;
  setTab: any;
  close: () => void;
  openVm: any;
  loadVms: any;
  go: any;
  admin: boolean;
  makeComps: any;
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
}) {
  const tab = TABS.some(([k]) => k === asked) ? asked : 'ov'; // 2.5d: Overview, unless a tab was asked; never an empty page
  const [vms, setVms] = React.useState<any>(null);
  const [tick, setTick] = React.useState<any[]>([]);
  const [busy, setBusy] = React.useState(false);
  const [cat, setCat] = React.useState('');
  const [q, setQ] = React.useState('');
  const [more, setMore] = React.useState(200);
  React.useEffect(() => {
    if (tab === 'vm' && !vms) loadVms(c.id).then(setVms, (e: any) => setVms({ vms: [], err: e.message }));
  }, [tab]);
  const M = model(list),
    pc = M.pcOf(c),
    meta: any = c.meta || {},
    sto = meta.sto || {},
    pr = protOf(c),
    links = linksOf(list),
    by = M.by;
  let body = null;
  if (tab === 'ov') {
    const imp = impact(links, c.id),
      mine = new Set(list.filter((x: any) => x.part === c.id).map((x: any) => x.id)),
      stops = [...imp.stop].filter((x) => !mine.has(x)).map((x) => (by.get(x) as any).name),
      limits = [...imp.limit].filter((x) => !mine.has(x)).map((x) => (by.get(x) as any).name);
    const role = (x: any, re: RegExp) => Object.entries(x.roles || {}).find(([, r]) => re.test(typeof r === 'string' ? r : (r && (r as any).role) || ''));
    body = (
      <>
        <span>
          {[
            pc ? 'Managed by ' + pc.name : 'No Prism Central',
            versText(c),
            M.fabricsOf(c).length
              ? 'cabled to ' +
                M.fabricsOf(c)
                  .map((f) => f.name)
                  .join(', ')
              : '',
          ]
            .filter(Boolean)
            .join(' · ')}
        </span>
        <div style={{ maxWidth: 420 }}>
          <Cap c={c} />
        </div>
        {table(
          'Nodes of ' + c.name,
          ['Node', 'Host', 'CVM', 'IPMI'],
          M.nodesOf(c).map((n: any) => {
            const cvm = M.cvmsOf(c).find((x: any) => M.nodeOf(x) === n),
              host = role(n, /host/i),
              ipmi = role(n, /ipmi/i);
            return [
              n.name,
              <span style={{ fontFamily: MONO, fontSize: 14 }}>{host ? host[0] : (n.ips || [])[0] || '–'}</span>,
              cvm ? cvm.name + ' · ' + ((cvm.ips || [])[0] || '') : '–',
              <span style={{ fontFamily: MONO, fontSize: 14 }}>{ipmi ? ipmi[0] : '–'}</span>,
            ];
          }),
        )}
        <div role="status" style={{ display: 'flex', flexDirection: 'column', gap: 4, padding: '12px 14px', borderRadius: 12, background: stops.length ? C.redBg : C.soft }}>
          <b>{'If ' + c.name + ' stops'}</b>
          <span>{stops.length ? 'Stops: ' + stops.join(', ') + '.' : 'Nothing on the map stops with it.'}</span>
          {limits.length ? <span>{'Works with limits (also elsewhere): ' + limits.join(', ') + '.'}</span> : null}
        </div>
      </>
    );
  }
  if (tab === 'sto') {
    const cs = (sto.containers || []).filter((x: any) => !x.internal);
    body = cs.length ? (
      <>
        {table(
          'Storage containers of ' + c.name,
          ['Storage container', 'RF', 'Used', 'Compression', 'Deduplication', 'Erasure coding'],
          cs.map((x: any) => [
            x.name,
            x.rf || '–',
            <span style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 160 }}>
              {x.max ? size(x.used) + ' of ' + size(x.max) : size(x.used)}
              {x.max ? bar(pct(x.used, x.max)) : null}
            </span>,
            x.comp ? 'On' : 'Off',
            x.dedup && x.dedup !== 'NONE' ? x.dedup : 'Off',
            x.ec && x.ec !== 'OFF' ? x.ec : 'Off',
          ]),
        )}
        {hint('Read from ' + (pc ? pc.name : 'its Prism') + (sto.at ? ' on ' + when(sto.at) : '') + '. Its internal containers are not listed.')}
      </>
    ) : (
      hint(sto.at ? 'No storage container besides its internal ones.' : 'Not read yet: read its Prism Central (Components, its page).')
    );
  }
  if (tab === 'vg')
    body = sto.vgn ? (
      <VolumeGroups key={'vg' + c.id} call={call} cl={c.id} openVm={openVm} />
    ) : (
      hint(sto.at ? 'No volume group on this cluster.' : 'Not read yet: read its Prism Central (Components, its page).')
    );
  if (tab === 'net') {
    const ns = subnetsOn(subnets, c.id);
    body = ns.length
      ? table(
          'Subnets of ' + c.name,
          ['Subnet', 'VLAN', 'Network', 'AHV IPAM pool'],
          ns.map((s: any) => {
            const alias = (s.aliases || []).find((a: any) => a.el === c.id || a.cl === c.id),
              pools = (s.ranges || []).filter((r: any) => r.type === 'ipam' && r.el === c.id);
            return [
              <span>
                <button type="button" onClick={() => go.subnet(s.id)} style={{ all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline', fontWeight: 600 }}>
                  {s.name}
                </button>
                {alias ? hint(' · on ' + c.name + ': ' + alias.name) : null}
              </span>,
              s.vlan || '–',
              <span style={{ fontFamily: MONO, fontSize: 14 }}>{s.cidr}</span>,
              pools.length ? pools.map((r: any) => r.from + ' – ' + r.to).join(', ') : 'None: static addresses',
            ];
          }),
        )
      : hint('No subnet of Network is on this cluster yet.');
  }
  if (tab === 'pro') {
    body = !pr.read ? (
      hint('Not read yet: read its Prism Central (Components, its page). Its protection domains are read through Prism Central.')
    ) : !pr.pds.length && !pr.pps.length ? (
      <p role="status" style={{ margin: 0, padding: '12px 14px', borderRadius: 12, background: C.redBg, color: C.red, fontWeight: 600 }}>
        {'Nothing on ' + c.name + ' is protected: no protection domain, no protection policy.'}
      </p>
    ) : (
      <>
        {pr.pds.length ? (
          <>
            <h3 style={{ margin: 0, fontSize: 16 }}>Protection domains, of Prism Element</h3>
            {table(
              'Protection domains',
              ['Name', 'VMs', 'Schedule', 'Replicated to', 'State'],
              pr.pds.map((d: any) => [
                d.name,
                d.vms.length ? nOf(d.vms.length, 'VM', 'VMs') : 'None',
                d.every || 'No schedule',
                d.to.join(', ') || 'Nowhere: local snapshots only',
                d.on ? 'Active' : 'Inactive',
              ]),
            )}
          </>
        ) : null}
        {pr.pps.length ? (
          <>
            <h3 style={{ margin: 0, fontSize: 16 }}>Protection policies, of Prism Central, by category</h3>
            {table(
              'Protection policies',
              ['Name', 'Categories', 'RPO', 'Its VMs here', 'Replicated to'],
              pr.pps.map((p: any) => [
                p.name,
                p.cats.join(', ') || '–',
                p.rpo === null || p.rpo === undefined ? '–' : p.rpo === 0 ? 'Synchronous' : p.rpo >= 3600 ? p.rpo / 3600 + ' h' : Math.round(p.rpo / 60) + ' min',
                String(p.vms),
                p.to.join(', ') || '–',
              ]),
            )}
          </>
        ) : null}
        {hint('Read ' + when(pr.at) + '.')}
      </>
    );
  }
  if (tab === 'vm') {
    if (!vms) body = hint('Reading…');
    else if (vms.err)
      body = (
        <p role="alert" style={{ margin: 0 }}>
          {vms.err}
        </p>
      );
    else if (!vms.vms.length) body = hint(vms.at ? 'No VM on this cluster.' : 'Not read yet: read its Prism Central (Components, its page).');
    else {
      const groups = new Map();
      vms.vms.forEach((v: any) => {
        const k = appOf(v) || 'No AppType';
        groups.set(k, (groups.get(k) || []).concat(v));
      });
      const want = q.trim().toLowerCase(),
        shown = vms.vms.filter((v: any) => (!cat || (appOf(v) || 'No AppType') === cat) && (!want || [v.n, ...(v.ips || []), v.o || ''].join(' ').toLowerCase().includes(want)));
      body = (
        <>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {btn('All · ' + vms.vms.length, () => setCat(''), { small: true, pressed: !cat })}
            {[...groups.entries()]
              .sort((a, b) => b[1].length - a[1].length)
              .map(([k, xs]: any) => btn(k + ' · ' + xs.length, () => setCat(cat === k ? '' : k), { small: true, pressed: cat === k, key: k } as any))}
          </div>
          {hint('By AppType, a category of Prism Central.')}
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
            <label htmlFor="cl-vq" style={{ fontWeight: 500 }}>
              Find a VM
            </label>
            <input
              id="cl-vq"
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="A name, an address or an owner"
              style={{
                flex: '0 1 320px',
                minHeight: 44,
                boxSizing: 'border-box',
                padding: '0 12px',
                font: 'inherit',
                border: '1px solid #8a94b3',
                borderRadius: 12,
              }}
            />
            <span role="status" style={{ fontSize: 14, color: C.grey }}>
              {nOf(shown.length, 'VM', 'VMs')}
            </span>
          </div>
          {/* 2.2: an admin makes the VMs ticked components; one already a component opens its page */}
          {admin && (
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
              {btn(
                tick.length ? 'Make the ' + nOf(tick.length, 'VM', 'VMs') + ' ticked components' : 'Tick VMs to make them components',
                async () => {
                  setBusy(true);
                  const ok = await makeComps(c.id, tick);
                  setBusy(false);
                  if (ok) setTick([]);
                },
                { small: true, primary: tick.length > 0, disabled: !tick.length || busy },
              )}
              {hint('A component of type VM, needing ' + c.name + ', on the map and in What it needs. Its addresses follow the VM.')}
            </div>
          )}
          {table(
            'VMs of ' + c.name,
            (admin ? ['Component'] : []).concat(['VM', 'Address', 'Power', 'vCPU', 'Memory', 'Owner']),
            shown.slice(0, more).map((v: any) => {
              const id = v.id || v.n,
                made = list.find((x: any) => x.kind === 'VM' && x.meta?.vm?.id === id);
              const pick = made ? (
                <button
                  type="button"
                  onClick={() => go.page(made.id)}
                  aria-label={'Open the component ' + made.name}
                  style={{ all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline', fontSize: 14 }}
                >
                  Its page
                </button>
              ) : (
                <input
                  type="checkbox"
                  aria-label={'Make ' + v.n + ' a component'}
                  checked={tick.includes(id)}
                  onChange={(e) => setTick(e.target.checked ? tick.concat(id) : tick.filter((x) => x !== id))}
                  style={{ width: 20, height: 20, accentColor: C.blue }}
                />
              );
              return (admin ? [pick] : []).concat([
                <button type="button" onClick={() => openVm(c.id, id)} style={{ all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline', fontWeight: 600 }}>
                  {v.n}
                </button>,
                <span style={{ fontFamily: MONO, fontSize: 14 }}>{(v.ips || []).slice(0, 2).join(', ') || '–'}</span>,
                v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p || '–',
                String(v.cpu || '–'),
                size(v.mem),
                v.o || '–',
              ]);
            }),
            720,
          )}
          {shown.length > more ? btn('Show 200 more', () => setMore(more + 200), { small: true }) : null}
          {hint('Read from ' + (vms.pc || 'its Prism Central') + (vms.at ? ' on ' + when(vms.at) : '') + '.')}
        </>
      );
    }
  }
  return (
    <Dialog title={c.name} sub={[c.kind, (meta.cap?.nodes || M.nodesOf(c).length) + ' nodes'].join(' · ')} onClose={close} label={'Cluster ' + c.name}>
      <div role="tablist" aria-label={'About ' + c.name} style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 4, padding: 4, borderRadius: 12, background: C.soft, alignSelf: 'flex-start' }}>
        {TABS.map(([k, t]) => (
          <button
            key={k}
            type="button"
            role="tab"
            aria-selected={tab === k}
            onClick={() => setTab(k)}
            style={{
              minHeight: 40,
              padding: '0 14px',
              border: 0,
              borderRadius: 9,
              background: tab === k ? '#ffffff' : 'transparent',
              fontWeight: tab === k ? 650 : 500,
              font: 'inherit',
              cursor: 'pointer',
              color: C.navy,
            }}
          >
            {t}
          </button>
        ))}
      </div>
      <div role="tabpanel" style={{ display: 'flex', flexDirection: 'column', gap: 10, minHeight: 200 }}>
        {body}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>{go.page ? btn('Open its component page', () => go.page(c.id), { small: true }) : null}</div>
    </Dialog>
  );
}

// ---------- the page of a VM, on top
// 2.3a: the small tables of the card under a VM or a service, as drawn in the 2.2 demo
const mini = (label: string, heads: (string | { t: string; r: boolean })[] | (string | { t: string; mono: boolean })[] | string[], rows: any, foot?: string[] | null) => (
  <table aria-label={label} style={{ borderCollapse: 'collapse', fontSize: 14, minWidth: 0 }}>
    <thead>
      <tr>
        {heads.map((x: any, k) => (
          <th key={k} scope="col" style={{ padding: '4px 10px 4px 0', fontWeight: 500, color: C.grey, textAlign: x.r ? 'right' : 'left', borderBottom: '1px solid ' + C.line }}>
            {x.t || x}
          </th>
        ))}
      </tr>
    </thead>
    <tbody>
      {rows.concat(foot ? [foot] : []).map((r: any, i: number) => (
        <tr key={i}>
          {r.map((x: any, k: number) =>
            h(
              k ? 'td' : 'th',
              {
                key: k,
                scope: k ? undefined : 'row',
                style: {
                  padding: '6px 10px 6px 0',
                  textAlign: (heads[k] as any).r ? 'right' : 'left',
                  fontWeight: k && !(foot && i === rows.length) ? 400 : 600,
                  borderBottom: '1px solid ' + C.line,
                  verticalAlign: 'top',
                  fontFamily: (heads[k] as any).mono ? MONO : undefined,
                },
              },
              x,
            ),
          )}
        </tr>
      ))}
    </tbody>
  </table>
);
const card = (...kids: any) => (
  <div
    style={{
      border: '1px solid ' + C.line,
      borderRadius: 16,
      boxShadow: '0 6px 24px rgba(16,26,58,.12)',
      padding: '14px 16px',
      display: 'flex',
      flexDirection: 'column',
      gap: 10,
      background: '#ffffff',
      maxWidth: 760,
    }}
  >
    {kids}
  </div>
);
const perDay = (n: any, hours: any) => num(Math.round((n * 24) / (hours || 24))) + ' a day';
// the peers of a VM, one box per application: "web-01, web-02, web-03 and 4 more"
function peers(fs: any, hours: any) {
  const m = new Map();
  fs.forEach((f: any) => {
    const k = f.kind === 'vm' && f.app ? 'app:' + f.app : f.name || f.ip,
      o = m.get(k) || {
        id: k,
        names: [],
        sub: f.kind === 'vm' ? f.app || 'VM' : f.kind === 'component' ? f.app || 'Component' : 'An address',
        ports: [],
        n: 0,
        drop: true,
        f,
      };
    const nm = f.name || f.ip;
    if (!o.names.includes(nm)) o.names.push(nm);
    if (!o.ports.includes(f.p)) o.ports.push(f.p);
    o.n += f.n;
    o.drop = o.drop && !/ALLOW/.test(f.act);
    m.set(k, o);
  });
  return [...m.values()].map((o: any) => ({
    ...o,
    name: o.names.slice(0, 3).join(', ') + (o.names.length > 3 ? ' and ' + (o.names.length - 3) + ' more' : ''),
    tag: perDay(o.n, hours),
  }));
}

export function VmPage({ cl, id, close, back, backLabel, load, go }: { cl: any; id: string; close: () => void; back: null | (() => void); backLabel: string; load: any; go: any }) {
  const [d, setD] = React.useState<any>(null);
  const [open, setOpen] = React.useState(true);
  React.useEffect(() => {
    load(cl, id).then(setD, (e: any) => setD({ err: e.message }));
  }, [cl, id]);
  if (!d)
    return (
      <Dialog title="VM" onClose={close} label="VM">
        {hint('Reading…')}
      </Dialog>
    );
  if (d.err)
    return (
      <Dialog title="VM" onClose={close} label="VM">
        <p role="alert" style={{ margin: 0 }}>
          {d.err}
        </p>
        {back ? btn(backLabel, back, { small: true }) : null}
      </Dialog>
    );
  const v = d.vm,
    L = peers(
      d.flows.filter((f: any) => f.dir === 'in'),
      d.hours,
    ),
    R = peers(
      d.flows.filter((f: any) => f.dir === 'out'),
      d.hours,
    );
  const me = {
    id: '__vm',
    name: v.n,
    sub: appOf(v) ? 'AppType: ' + appOf(v) : 'No AppType',
    tag: open ? 'Click: hide the details' : 'Click: disks, protection',
    onClick: () => setOpen(!open),
    open,
    aria: v.n + ': ' + (open ? 'hide its disks and protection' : 'show its disks and protection'),
  };
  const edges = L.map((x: any) => ({ a: x.id, ca: 1, b: '__vm', cb: 2, label: x.ports.slice(0, 3).join(', '), dash: x.drop })).concat(
    R.map((x: any) => ({ a: '__vm', ca: 2, b: x.id, cb: 3, label: x.ports.slice(0, 3).join(', '), dash: x.drop })),
  );
  const disks = (v.d || []).filter((x: any) => !x[3]),
    ctrs = [...new Set(disks.map((x: any) => x[2]).filter(Boolean))],
    total = disks.reduce((a: any, x: any) => a + (+x[1] || 0), 0);
  const nicLine = (s: any) => ({
    text: [s.nic, s.as || (s.subnet && s.subnet.name) || '', s.vlan ? 'VLAN ' + s.vlan : '', s.ip || ''].filter(Boolean).join(' · '),
    node: (
      <>
        {s.nic + ' · '}
        <b>{s.as || (s.subnet && s.subnet.name) || 'no subnet'}</b>
        {(s.vlan ? ' · VLAN ' + s.vlan : '') + (s.ip ? ' · ' + s.ip : '')}
      </>
    ),
  });
  const subLink = (s: any) =>
    s.subnet ? (
      <button type="button" onClick={() => go.subnet(s.subnet.id)} style={{ all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline' }}>
        {s.as || s.subnet.name}
      </button>
    ) : (
      s.as || '–'
    );
  const prot = !d.protRead ? (
    hint('Not read yet: read its Prism Central.')
  ) : d.prot.length ? (
    <span>{d.prot.map((p: any) => p.kind + ' ' + p.name + (p.how ? ': ' + p.how : '')).join('; ')}</span>
  ) : (
    <span style={{ color: C.red, fontWeight: 600 }}>Not protected: no protection domain or policy covers it.</span>
  );
  const details = card(
    <b style={{ fontSize: 16 }}>{v.n}</b>,
    hint([v.cpu ? v.cpu + ' vCPU' : '', v.mem ? size(v.mem) + ' memory' : '', v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p, v.host ? 'on ' + v.host : ''].filter(Boolean).join(' · ')),
    v.os ? hint('System: ' + v.os.replace(/^(windows|linux):\d*:/i, '') + ' (' + (v.osby === 'declared' ? 'declared in vCenter, VMware Tools do not say' : v.osby) + ')') : null,
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px 24px', alignItems: 'flex-start' }}>
      {disks.length
        ? mini(
            'Disks of ' + v.n,
            ['Disk', { t: 'Capacity', r: true }],
            disks.map((x: any) => [x[0], size(x[1])]),
            disks.length > 0 ? ['Total', size(total)] : null,
          )
        : hint('No disk read.')}
      {d.subnets.length
        ? mini(
            'Network cards of ' + v.n,
            ['Interface', 'Subnet', 'VLAN', { t: 'Address', mono: true }],
            d.subnets.map((s: any) => [s.nic, subLink(s), s.vlan || '–', s.ip || 'none seen']),
          )
        : hint('No network card read.')}
    </div>,
    ctrs.length ? <span style={{ fontSize: 15 }}>{'Disks in ' + ctrs.join(', ')}</span> : null,
    (d.dbservers || []).length ? ( // 2.5d: what NDB runs on it, with every name
      <div role="group" aria-label={'Databases of ' + v.n} style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 15 }}>
        {d.dbservers.map((x: any) => (
          <span key={x.ndbId + x.name}>
            <span style={{ color: C.grey }}>{'NDB '}</span>
            <b style={{ fontWeight: 600 }}>{x.ndb}</b>
            {': DB server ' + x.name + (x.status ? ', ' + x.status : '')}
            <span style={{ color: C.grey }}>{' (found by ' + x.how + ')'}</span>
          </span>
        ))}
        {d.databases.length
          ? mini(
              'Databases of ' + v.n,
              ['Database', 'Other names', 'State'],
              d.databases.map((x: any) => [<b style={{ fontWeight: 600 }}>{x.name}</b>, dbNames(x) || '–', dbFacts(x)]),
            )
          : hint('No database on it yet.')}
      </div>
    ) : null,
    (d.vgs || []).length ? (
      <span style={{ fontSize: 15 }}>
        <span style={{ color: C.grey }}>{'Volume groups '}</span>
        {d.vgs.map((g: any) => g.name + (g.size ? ' (' + size(g.size) + ', ' + nOf(g.disks, 'disk', 'disks') + ')' : '')).join('; ')}
      </span>
    ) : null,
    <div style={{ display: 'flex', gap: 12, fontSize: 15 }}>
      <span style={{ color: C.grey, flex: 'none' }}>Protection</span>
      {prot}
    </div>,
  );
  return (
    <Dialog
      title={v.n}
      sub={[v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p, v.o ? 'owner ' + v.o : '', v.pj && v.pj !== '_internal' ? 'project ' + v.pj : ''].filter(Boolean).join(' · ')}
      onClose={close}
      label={'VM ' + v.n}
    >
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
        {chip('VM', false, 'Given to every VM')}
        {/* 2.6c: the category VM, given to every VM */}
        {(v.ost || []).map((x: any) => chip(x, false, 'System, as ' + (v.osby === 'declared' ? 'declared in vCenter' : v.osby + ' says') + ': ' + v.os))}
        {/* 2.5d: given by the reading */}
        {(v.cats || []).map((x: any) => chip(x, false, x))}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
        {chip(d.pc ? 'Prism Central ' + d.pc.name : 'No Prism Central')}
        <span aria-hidden>›</span>
        {btn('Cluster ' + d.cluster.name, () => go.cluster(d.cluster.id), { small: true, aria: 'Open the page of the cluster ' + d.cluster.name })}
        <span aria-hidden>›</span>
        {chip(v.host ? 'Host ' + v.host : 'Host not read')}
        {ctrs.length ? <span aria-hidden>›</span> : null}
        {ctrs.length ? chip('Storage ' + ctrs.join(', ')) : null}
      </div>
      <AccessCard kind="v" id={`${cl}:${id}`} /> {/* 2.7a */}
      <section style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <h3 style={{ margin: 0, fontSize: 17 }}>{'Its traffic, the last ' + d.hours + ' hours'}</h3>
        <Columns cols={[[], L, [me], R, []]} center="__vm" heads={{ 1: 'Sends to it', 3: 'It sends to' }} edges={edges} onPick={null} under={d.subnets.map(nicLine)} />
        {open ? details : null}
        {d.flows.length
          ? null
          : hint(
              d.noLogs
                ? 'This VM is in a project of Prism Central 7.6, which has hit logs outside projects only: its traffic cannot be seen here.'
                : d.flowsOn
                  ? 'No traffic seen in the last ' + d.hours + ' hours.'
                  : 'Flow logs are not on: a maintenance admin turns them on in Maintenance, Add-ons.',
            )}
        {d.flows.length
          ? table(
              'Traffic of ' + v.n,
              ['With', 'Way', 'Port', 'Connections', 'Action', 'Policy'],
              d.flows.map((f: any) => [
                f.vm ? (
                  <button type="button" onClick={() => go.vm(f.cl, f.vm)} style={{ all: 'unset', cursor: 'pointer', color: C.blue, textDecoration: 'underline', fontWeight: 600 }}>
                    {f.name}
                  </button>
                ) : (
                  f.name || f.ip
                ),
                f.dir === 'in' ? 'To it' : 'From it',
                <span style={{ fontFamily: MONO, fontSize: 14 }}>{f.p}</span>,
                num(f.n),
                f.act,
                f.pol || '–',
              ]),
              700,
            )
          : null}
      </section>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
        {back ? btn(backLabel, back, { small: true }) : null}
        {d.pc && go.prism(d.pc.id) ? btn('Open in Prism Central', () => window.open(go.prism(d.pc.id), '_blank', 'noopener'), { small: true }) : null}
        {go.live ? btn('Live monitoring', () => go.live(cl, id), { small: true }) : null}
        {hint('Read from ' + (d.pc ? d.pc.name : 'its Prism') + (d.at ? ' on ' + when(d.at) : '') + '.')}
      </div>
    </Dialog>
  );
}
