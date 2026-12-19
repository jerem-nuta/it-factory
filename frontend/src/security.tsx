import { errorText } from './core/words';
// 2.4a: Security (Jerem, 17 December 13:40: "a security menu focus map based on protection"; 14:06: "limited to nutanix flow
// security"). Map, Protections, Sources and changes, as in the sample approved at 16:12 (Design canvas, screens 1 to 3). Every
// answer comes from /api/security, already cut by the server for the person (itfactory/security.py): admins and the Security right
// see everything; a user sees the rules that touch their own VMs, the far end outside their team as a locked box.
// The map looks like the map of the whole company (.wm in app.css, tools/worldvars.json), Dark or Day, the same choice for both.
import React from 'react';
import { NotUsed, useUnused } from './kit';
import { Wires, mapIcon, theme0 } from './world';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { KeyboardEvent } from 'react';

const h = React.createElement;
const MONO = "'JetBrains Mono', Consolas, monospace";
const C = {
  navy: '#101a3a',
  blue: '#2346e8',
  line: '#dce1ee',
  soft: '#eef1f8',
  grey: '#55607f',
  red: '#8c0f16',
  redBg: '#fde0dd',
  redLine: '#e6a8a2',
  amber: '#5c3b00',
  amberBg: '#fff1d6',
  amberLine: '#e8b44a',
  green: '#14532d',
  greenBg: '#dff3e4',
};
const nf = (n: any) => Number(n || 0).toLocaleString('en-US');
const plural = (n: any, one: string, many?: string) => nf(n) + ' ' + (n === 1 ? one : many || one + 's');
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function when(iso: string) {
  const t = new Date(iso || '');
  if (!iso || isNaN(t as any)) return '';
  const now = new Date(),
    hm = String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0'),
    day = (d: Date) => d.getFullYear() * 400 + d.getMonth() * 32 + d.getDate(),
    y = new Date(now.getTime() - 86400000);
  if (day(t) === day(now)) return 'Today ' + hm;
  if (day(t) === day(y)) return 'Yesterday ' + hm;
  return t.getDate() + ' ' + MONTHS[t.getMonth()] + ' ' + hm;
}
const MODE: any = { enforced: 'Enforced', monitor: 'Monitor', saved: 'Saved, not applied' };
const KIND = { application: 'Application', isolation: 'Isolation', quarantine: 'Quarantine' };
const keep = (k: string, v?: any) => {
  try {
    if (v === undefined) return JSON.parse(sessionStorage.getItem('itfactory.security.' + k) || 'null');
    sessionStorage.setItem('itfactory.security.' + k, JSON.stringify(v));
  } catch (e) {
    return null;
  }
  return null;
};

// ---------- lines

// how a line is drawn: [its word, its colour, its dash]
const STATE = {
  allowed: ['allowed', 'var(--m-ok)', undefined],
  open: ['open to anything', 'var(--m-warn)', undefined],
  monitor: ['written, not enforced', 'var(--m-warn)', '7 5'],
  blocked: ['blocked by the rule', 'var(--m-muted)', '2 6'],
  'blocked-default': ['blocked', 'var(--m-muted)', '2 6'],
  'seen-blocked': ['seen and blocked', 'var(--m-bad)', '6 6'],
  'seen-open': ['seen, no rule names it', 'var(--m-warn)', undefined],
};
function look(x: any, days: any) {
  const [word, color, dash] = (STATE as any)[x.state] || STATE.allowed;
  if ((x.state === 'blocked' || x.state === 'blocked-default') && x.blocked) return { word: 'seen and blocked', color: 'var(--m-bad)', dash: '6 6' };
  if (x.unused) return { word: word + ', not used for ' + (days || 14) + ' days', color, dash: '1 6' };
  return { word, color, dash };
}
const needsMe = (x: any) => ['open', 'monitor', 'seen-blocked', 'seen-open'].includes(x.state) || x.unused || x.blocked > 0;
const boxName = (b: any) => (b.locked ? b.kind + (b.count > 1 ? ' × ' + b.count : '') : b.name || b.kind || '');
function boxSub(b: any, x: any) {
  if (x.else) return x.note || '';
  if (x.within) return 'Its own VMs, one to another';
  if (b.locked) return 'Team: ' + (b.team || 'another team');
  if (b.kind === 'VM') return ['VM', b.via || (b.app ? 'AppType: ' + b.app : ''), b.on ? 'on ' + b.on : ''].filter(Boolean).join(' · ');
  if (b.kind === 'Category') return 'Category · ' + plural(b.count, 'VM');
  if (b.kind === 'Address group') return ['Address group', (b.who && b.who.length ? b.who : b.items || []).slice(0, 3).join(', ')].filter(Boolean).join(' · ');
  if (b.kind === 'Address') return b.note || 'Not in IT Factory';
  if (b.kind === 'Anything') return 'Any address';
  if (b.kind === 'Every namespace') return 'namespaceSelector: {}';
  if (b.k8s) return [b.kind === 'Pod' ? 'Pod' : 'Pods', b.ns, b.cluster && 'on ' + b.cluster].filter(Boolean).join(' · '); // 2.4c
  return b.kind || '';
}
const iconOf = (b: any) =>
  b.locked
    ? 'lock'
    : b.kind === 'VM' || b.k8s
      ? 'vm'
      : b.any || b.kind === 'Anything' || b.kind === 'Address'
        ? 'globe'
        : b.kind === 'Category' || b.kind === 'Application' || b.kind === 'Every namespace'
          ? 'group'
          : 'net';

function LineCard({ x, wire, sel, pick, seen, days }: { x: any; wire: any; sel: boolean; pick: any; seen: any; days: any }) {
  const b = x.box || {},
    lk = look(x, days);
  const traffic = !seen || (x.else && !x.seen) ? '' : x.seen ? (x.blocked ? nf(x.blocked) + ' blocked in 24 h' : nf(x.seen) + ' in 24 h') : x.unused ? 'nothing for ' + (days || 14) + ' days' : '';
  return (
    <button
      type="button"
      data-wire={wire}
      className={'wm-box' + (b.locked ? ' locked' : '') + (sel ? ' sel' : '')}
      aria-pressed={sel}
      onClick={pick}
      style={Object.assign({ cursor: 'pointer' }, x.else ? { borderStyle: 'dashed' } : {})}
    >
      <span style={{ color: b.locked ? 'var(--m-muted)' : lk.color, display: 'flex' }}>{mapIcon(x.else ? 'group' : iconOf(b), 20)}</span>
      <span style={{ minWidth: 0, flex: 1 }}>
        <span className="wm-bn">{x.else ? 'Anything else' : boxName(b)}</span>
        <span className="wm-bs">{boxSub(b, x)}</span>
        {x.else ? null : (
          <span className="wm-bs">
            <span style={{ fontFamily: MONO }}>{(x.ports || []).join(', ') || 'any'}</span>
            {' · '}
            <span style={{ color: lk.color, fontWeight: 650 }}>{lk.word}</span>
          </span>
        )}
        {traffic ? (
          <span className="wm-bs" style={x.blocked ? { color: 'var(--m-bad)' } : undefined}>
            {traffic}
          </span>
        ) : null}
      </span>
    </button>
  );
}

function Side({
  title,
  lines,
  prefix,
  sel,
  setSel,
  seen,
  more,
  days,
}: {
  title: any;
  lines: any[];
  prefix: any;
  sel: string;
  setSel: React.Dispatch<React.SetStateAction<string>>;
  seen: boolean;
  more: any;
  days: any;
}) {
  return (
    <section aria-label={title} style={{ display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0 }}>
      <h3 className="wm-h">{title + ' (' + lines.length + ')'}</h3>
      {lines.map((x: any, i: number) => (
        <LineCard key={prefix + i} x={x} wire={prefix + i} sel={sel === prefix + i} pick={() => setSel(sel === prefix + i ? '' : prefix + i)} seen={seen} days={days} />
      ))}
      {more ? (
        <p className="wm-muted" style={{ margin: 0 }}>
          {'+' + more + ' more lines: see Protections.'}
        </p>
      ) : null}
      {!lines.length ? (
        <p className="wm-muted" style={{ margin: 0 }}>
          Nothing.
        </p>
      ) : null}
    </section>
  );
}

function centerSub(c: any) {
  if (c.k8s && c.kind !== 'Namespace' && c.kind !== 'Label') return [c.kind + ' · ' + plural(c.pods, 'pod'), c.ns, c.cluster && 'on ' + c.cluster].filter(Boolean).join(' · ');
  if (c.k8s) return [c.kind, plural(c.count, 'workload'), c.source].filter(Boolean).join(' · ');
  if (c.kind === 'VM') return ['VM', c.cluster && 'on ' + c.cluster, c.source].filter(Boolean).join(' · ');
  if (c.kind === 'Subnet') return ['Subnet', c.label, c.vlan && 'VLAN ' + c.vlan].filter(Boolean).join(' · ');
  return [c.kind, plural(c.count, 'VM'), c.source].filter(Boolean).join(' · ');
}

function Center({ c }: { c: any }) {
  const labels = (c.labels || []).filter((l: any) => !(c.k8s && (l.startsWith('namespace: ') || l.startsWith('ns ')))).slice(0, 8);
  return (
    <div data-wire="center" className="wm-card" style={{ borderColor: 'var(--m-sel)', boxShadow: '0 0 0 4px var(--m-glow)', display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div className="wm-row" style={{ gap: 10, flexWrap: 'nowrap' }}>
        <span style={{ color: 'var(--m-sel)', display: 'flex' }}>{mapIcon(c.kind === 'VM' ? 'vm' : c.kind === 'Subnet' ? 'net' : 'group', 26)}</span>
        <span style={{ minWidth: 0 }}>
          <span className="wm-bn" style={{ fontSize: 18 }}>
            {c.name}
          </span>
          <span className="wm-bs">{centerSub(c)}</span>
        </span>
      </div>
      {labels.length ? (
        <div className="wm-row" style={{ gap: 6 }}>
          {labels.map((l: any) => (
            <span key={l} className="wm-chip">
              {l}
            </span>
          ))}
        </div>
      ) : null}
      {(c.addrs || []).length ? (
        <span className="wm-bs" style={{ fontFamily: MONO }}>
          {c.addrs.join(', ')}
        </span>
      ) : null}
      {(c.vms || []).length && c.kind !== 'VM' ? <span className="wm-bs">{c.vms.join(', ') + (c.count > c.vms.length ? ' and more' : '')}</span> : null}
      {(c.policies || []).map((p: any) => (
        <span key={p.id} className="wm-bs">
          {'Policy '}
          <b style={{ color: 'var(--m-ink)' }}>{p.name}</b>
          {' · ' + (MODE[p.mode] || p.mode) + ' · ' + plural(p.rules, 'rule') + ', ' + p.touch + (c.kind === 'VM' ? ' touch it' : ' touch them')}
        </span>
      ))}
      <div className="wm-row" style={{ gap: 6 }}>
        {c.noPolicy && c.kind !== 'Subnet' ? <span className="wm-chip wm-warn">In no policy</span> : null}
        {c.inAll ? <span className="wm-chip wm-warn">Inbound: Allow all</span> : null}
        {c.outAll ? <span className="wm-chip wm-warn">Outbound: Allow all</span> : null}
      </div>
    </div>
  );
}

function Inspector({ x, c, go, openPolicy, days }: { x: any; c: any; go: any; openPolicy: any; days: any }) {
  const k8s = !!(c && c.k8s); // 2.4c: a cluster's rules change with kubectl, and Flow logs see no pod
  const note = (
    <p className="wm-muted" style={{ margin: 0, fontSize: 13 }}>
      {k8s ? 'Reading only: rules change in the cluster (kubectl apply), then show here at the next reading.' : 'Reading only: rules change in Prism Central, then show here at the next reading.'}
    </p>
  );
  if (!x)
    return (
      <aside className="wm-side" aria-label="Selected line">
        <h3 className="wm-h">Selected line</h3>
        <p className="wm-muted" style={{ margin: 0 }}>
          {k8s ? 'Choose a line to see its NetworkPolicy and its ports. Pods have no traffic seen: Flow logs see VMs only.' : 'Choose a line to see its rule, its ports and what Flow logs saw on it.'}
        </p>
        {note}
      </aside>
    );
  const b = x.box || {},
    lk = look(x, days),
    far = x.else ? 'Anything else' : boxName(b);
  const row = (k: string, v: string) =>
    v ? (
      <div
        key={k}
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          gap: 10,
          padding: '7px 0',
          borderTop: '1px solid var(--m-line)',
          fontSize: 13.5,
          lineHeight: 1.4,
        }}
      >
        <span style={{ color: 'var(--m-muted)' }}>{k}</span>
        <span style={{ textAlign: 'right', fontWeight: 500, overflowWrap: 'anywhere' }}>{v}</span>
      </div>
    ) : null;
  return (
    <aside className="wm-side" aria-label="Selected line">
      <h3 className="wm-h">Selected line</h3>
      <h2 style={{ margin: 0, fontSize: 19, lineHeight: 1.3 }}>{x.dir === 'in' ? far + ' to ' + c.name : c.name + ' to ' + far}</h2>
      <div>
        {row('Policy', x.policy ? x.policy + (x.mode ? ' · ' + (MODE[x.mode] || x.mode) : '') : x.else ? '' : 'None: no rule names it')}
        {row('Rule', x.rule ? [x.kind, x.rule].filter(Boolean).join(', ') : '')}
        {row('Also', (x.also || []).map((y: any) => y.policy + ' (' + (MODE[y.mode] || y.mode) + '), ' + [y.kind, y.rule].filter(Boolean).join(' ')).join('; '))}
        {row('What happens', x.else ? x.note : lk.word)}
        {row('From', x.else ? '' : x.from || (x.dir === 'in' ? far : c.name))}
        {row('To', x.else ? '' : x.to || (x.dir === 'in' ? c.name : far))}
        {row('Service', (x.ports || []).join(', ') || 'any')}
        {row('Addresses', (b.items || b.addrs || []).slice(0, 6).join(', '))}
        {row('Seen', x.seen ? nf(x.seen) + ' flows in 24 h' + (x.blocked ? ', ' + nf(x.blocked) + ' blocked' : '') : x.unused ? 'Nothing for ' + (days || 14) + ' days' : 'Nothing in 24 h')}
        {row('Read', [c.source, when(c.read)].filter(Boolean).join(', '))}
      </div>
      {x.pid ? (
        <button type="button" className="wm-btn" style={{ justifyContent: 'center', minHeight: 44 }} onClick={() => openPolicy(x.pid)}>
          {'See the rules of ' + x.policy}
        </button>
      ) : null}
      {b.ref && !b.locked ? (
        <button type="button" className="wm-btn" style={{ justifyContent: 'center', minHeight: 44 }} onClick={() => go(b.ref)}>
          {'Put ' + far + ' in the middle'}
        </button>
      ) : null}
      {note}
    </aside>
  );
}

function GoTo({ call, close, pick }: { call: any; close: () => void; pick: any }) {
  const [q, setQ] = React.useState('');
  const [hits, setHits] = React.useState<any>(null);
  const [at, setAt] = React.useState(0);
  const timer = React.useRef(0),
    input = React.useRef(null);
  React.useEffect(() => {
    if (input.current) (input.current as any).focus();
    const esc = (e: KeyboardEvent<HTMLInputElement>) => e.key === 'Escape' && close();
    window.addEventListener('keydown', esc as any);
    return () => window.removeEventListener('keydown', esc as any);
  }, []);
  const ask = (v: string) => {
    setQ(v);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      if (!v.trim()) return setHits(null);
      call('GET', `/api/security/find?q=${encodeURIComponent(v)}`).then(
        (r: any) => {
          setHits(r);
          setAt(0);
        },
        () => setHits({ items: [], more: 0 }),
      );
    }, 180);
  };
  const list = hits ? hits.items : [];
  return (
    <div className="wm-goto" onClick={(e) => e.target === e.currentTarget && close()}>
      <div role="dialog" aria-modal aria-label="Go to">
        <input
          ref={input}
          type="search"
          role="combobox"
          aria-expanded={list.length > 0}
          aria-controls="sec-hits"
          aria-activedescendant={list.length ? 'sec-hit-' + at : undefined}
          placeholder="VM name or address, application, category, subnet, namespace, workload"
          value={q}
          onChange={(e) => ask(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') {
              e.preventDefault();
              setAt(Math.min(list.length - 1, at + 1));
            } else if (e.key === 'ArrowUp') {
              e.preventDefault();
              setAt(Math.max(0, at - 1));
            } else if (e.key === 'Enter' && list[at]) pick(list[at].ref);
          }}
        />
        <div id="sec-hits" role="listbox" style={{ maxHeight: '55vh', overflow: 'auto', padding: '6px 0' }}>
          {hits && !list.length ? (
            <p className="wm-muted" style={{ margin: '10px 16px' }}>
              Nothing found that you may open.
            </p>
          ) : null}
          {list.map((x: any, i: number) => (
            <button key={x.ref} id={'sec-hit-' + i} role="option" type="button" className="wm-hit" aria-selected={i === at} onClick={() => pick(x.ref)} onMouseEnter={() => setAt(i)}>
              <span style={{ color: 'var(--m-sel)', display: 'flex' }}>{mapIcon(x.kind === 'VM' ? 'vm' : x.kind === 'Subnet' ? 'net' : 'group')}</span>
              <span style={{ flex: 1, minWidth: 0 }}>
                <span className="wm-bn">{x.name}</span>
                <span className="wm-bs">{[x.kind, x.detail].filter(Boolean).join(' · ')}</span>
              </span>
            </button>
          ))}
          {hits && hits.more ? (
            <p className="wm-muted" style={{ margin: '6px 16px' }}>
              {hits.more + ' more: type more of the name.'}
            </p>
          ) : null}
        </div>
      </div>
    </div>
  );
}

function Start({ d, go }: { d: any; go: any }) {
  if (!d.read)
    return (
      <div className="wm-card" style={{ maxWidth: 640 }}>
        <h3 className="wm-h" style={{ marginBottom: 6 }}>
          Nothing read yet
        </h3>
        <p style={{ margin: 0 }}>
          {d.full
            ? 'Security shows the Flow rules of each Prism Central IT Factory reads. In Administration, Components, open a Prism Central and choose how to read it; its rules come with its next reading.'
            : 'Security shows the Flow rules that protect your VMs once an admin has IT Factory read their Prism Central.'}
        </p>
      </div>
    );
  const item = (ref: string, name: string, sub: string, warn?: any) => (
    <button key={ref} type="button" className="wm-box" onClick={() => go(ref)} style={{ cursor: 'pointer' }}>
      <span style={{ color: warn ? 'var(--m-warn)' : 'var(--m-sel)', display: 'flex' }}>{mapIcon(ref.startsWith('wl:') ? 'vm' : 'group', 20)}</span>
      <span style={{ minWidth: 0, flex: 1 }}>
        <span className="wm-bn">{name}</span>
        <span className="wm-bs" style={warn ? { color: 'var(--m-warn)' } : undefined}>
          {sub}
        </span>
      </span>
    </button>
  );
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 18, alignItems: 'start' }}>
      <section aria-label="VMs" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <h3 className="wm-h">{d.full ? 'VMs, those in no policy first' : 'Your VMs'}</h3>
        {d.vms.length ? (
          d.vms.map((v: any) => item(v.ref, v.name, v.noPolicy ? 'In no policy · ' + v.source : v.source, v.noPolicy))
        ) : (
          <p className="wm-muted" style={{ margin: 0 }}>
            None.
          </p>
        )}
      </section>
      <section aria-label="Applications" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <h3 className="wm-h">Applications</h3>
        {d.apps.length ? (
          d.apps.map((a: any) => item(a.ref, a.name, plural(a.count, 'VM')))
        ) : (
          <p className="wm-muted" style={{ margin: 0 }}>
            None: no VM has an AppType yet.
          </p>
        )}
      </section>
      {(d.k8s || []).length ? (
        <section aria-label="Kubernetes" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h3 className="wm-h">Kubernetes, workloads in no policy first</h3>
          {d.k8s.map((v: any) => item(v.ref, v.name, [v.kind, v.ns, v.noPolicy ? 'in no policy' : '', v.source].filter(Boolean).join(' · '), v.noPolicy))}
        </section>
      ) : null}
      <p className="wm-muted" style={{ margin: 0, gridColumn: '1 / -1' }}>
        {(d.noPolicy ? plural(d.noPolicy, 'VM') + ' in no policy. ' : '') +
          (d.k8sNoPolicy ? plural(d.k8sNoPolicy, 'Kubernetes workload') + ' in no policy. ' : '') +
          'Go to (Ctrl K) finds any VM, application, category, subnet, Kubernetes namespace or workload you may open.'}
      </p>
    </div>
  );
}

function MapTab({
  call,
  ref0,
  go,
  back,
  fwd,
  canBack,
  canFwd,
  openPolicy,
  theme,
  setTheme,
  rev,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  ref0: any;
  go: any;
  back: () => void;
  fwd: () => void;
  canBack: boolean;
  canFwd: boolean;
  openPolicy: any;
  theme: string;
  setTheme: any;
  rev: number;
}) {
  const [d, setD] = React.useState<any>(null);
  const [sel, setSel] = React.useState('');
  const [seen, setSeen] = React.useState(true);
  const [only, setOnly] = React.useState(false);
  const [goto, setGoto] = React.useState(false);
  const root = React.useRef(null);
  React.useEffect(() => {
    let on = true;
    setD(null);
    setSel('');
    call('GET', `/api/security/map?ref=${encodeURIComponent(ref0 || '')}`).then(
      (r: any) => on && setD(r),
      (e: any) => on && setD({ err: e.message }),
    );
    return () => {
      on = false;
    };
  }, [ref0, rev]);
  React.useEffect(() => {
    const k = (e: KeyboardEvent<HTMLInputElement>) => {
      if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
        e.preventDefault();
        setGoto(true);
      }
    };
    window.addEventListener('keydown', k as any);
    return () => window.removeEventListener('keydown', k as any);
  }, []);
  const c = d && d.center;
  let ins = (d && d.in) || [],
    outs = (d && d.out) || [];
  if (!seen) {
    ins = ins.filter((x: any) => !String(x.state).startsWith('seen-'));
    outs = outs.filter((x: any) => !String(x.state).startsWith('seen-'));
  }
  if (only) {
    ins = ins.filter(needsMe);
    outs = outs.filter(needsMe);
  }
  const days = d && d.unusedDays;
  const edge = (x: any, a: string, b: string, id: string) => {
    const lk = look(x, days);
    return { a, b, mode: 'h', color: lk.color, dash: lk.dash, still: !seen || !(x.seen > (x.blocked || 0)), width: sel === id ? 3.2 : 1.8 };
  };
  const edges = ins.map((x: any, i: any) => edge(x, 'in' + i, 'center', 'in' + i)).concat(outs.map((x: any, i: any) => edge(x, 'center', 'out' + i, 'out' + i)));
  const line = sel.startsWith('in') ? ins[+sel.slice(2)] : sel.startsWith('out') ? outs[+sel.slice(3)] : null;
  const crumbs = [['Security', '']];
  if (c && c.kind === 'VM' && c.app && c.sid) crumbs.push([c.app, 'cat:' + c.sid + ':' + c.app]);
  if (c) crumbs.push([c.name, null]);
  const pressed = (on: boolean, t: string, f: () => void) => (
    <button type="button" aria-pressed={on} onClick={f}>
      {t}
    </button>
  );
  return (
    <div className="wm" data-map={theme}>
      <div className="wm-top">
        <div className="wm-row">
          <button type="button" className="wm-btn" aria-label="Back" disabled={!canBack} onClick={back}>
            {mapIcon('back', 18)}
          </button>
          <button type="button" className="wm-btn" aria-label="Forward" disabled={!canFwd} onClick={fwd}>
            {mapIcon('fwd', 18)}
          </button>
          <nav aria-label="Where you are" className="wm-row" style={{ flex: '1 1 300px', gap: 2 }}>
            {crumbs.map(([t, r], i) => [
              i ? (
                <span key={'s' + i} aria-hidden className="wm-muted">
                  ›
                </span>
              ) : null,
              <button key={'c' + i} type="button" className="wm-crumb" aria-current={r === null ? 'page' : undefined} onClick={r === null ? undefined : () => go(r)}>
                {t}
              </button>,
            ])}
          </nav>
          <button type="button" className="wm-btn" onClick={() => setGoto(true)}>
            {mapIcon('search', 16)}Go to
            <span style={{ fontFamily: MONO, fontSize: 12, border: '1px solid var(--m-line)', borderRadius: 6, padding: '0 6px' }}>Ctrl K</span>
          </button>
          <div className="wm-seg" role="group" aria-label="Map colours">
            {pressed(theme === 'dark', 'Dark', () => setTheme('dark'))}
            {pressed(theme === 'day', 'Day', () => setTheme('day'))}
          </div>
        </div>
        {c ? (
          <div className="wm-row">
            <div className="wm-seg" role="group" aria-label="What to show">
              {pressed(seen, 'Seen traffic', () => setSeen(!seen))}
              {pressed(only, 'Only what needs me', () => setOnly(!only))}
            </div>
          </div>
        ) : null}
      </div>
      {!d ? (
        <p role="status" className="wm-muted" style={{ margin: 18 }}>
          Reading the rules…
        </p>
      ) : d.err ? (
        <p role="alert" style={{ margin: 18 }}>
          {d.err}
        </p>
      ) : d.missing ? (
        <div style={{ margin: 18, display: 'flex', flexDirection: 'column', gap: 10, alignItems: 'flex-start' }}>
          <p style={{ margin: 0 }}>This is not there any more, or it is not yours to see.</p>
          <button type="button" className="wm-btn" onClick={() => go('')}>
            Start again
          </button>
        </div>
      ) : d.start ? (
        <div className="wm-canvas">
          <Start d={d} go={go} />
        </div>
      ) : (
        <div className="wm-body">
          <div className="wm-canvas">
            <div ref={root} style={{ position: 'relative' }}>
              <Wires root={root} edges={edges} dep={JSON.stringify([ref0, ins.length, outs.length, seen, only, sel, theme])} moving />
              <div className="wm-layer" style={{ display: 'grid', gridTemplateColumns: 'minmax(190px, 1fr) minmax(220px, 290px) minmax(190px, 1fr)', gap: 56, alignItems: 'center' }}>
                <Side title="Comes in" lines={ins} prefix="in" sel={sel} setSel={setSel} seen={seen} more={d.moreIn} days={days} />
                <Center c={c} />
                <Side title="Goes out" lines={outs} prefix="out" sel={sel} setSel={setSel} seen={seen} more={d.moreOut} days={days} />
              </div>
            </div>
          </div>
          <Inspector x={line} c={c} go={go} openPolicy={openPolicy} days={days} />
        </div>
      )}
      {goto ? <GoTo call={call} close={() => setGoto(false)} pick={(r: any) => (setGoto(false), go(r))} /> : null}
    </div>
  );
}

function Legend() {
  const line = (color: string, dash?: string) => (
    <svg aria-hidden width={48} height={20} viewBox="0 0 48 20" style={{ flex: 'none' }}>
      <path d="M 2 10 L 46 10" stroke={color} strokeWidth={2.5} strokeLinecap="round" strokeDasharray={dash} fill="none" />
    </svg>
  );
  const items = [
    [line('#1f9d68'), 'Allowed'],
    [line('#d64545', '6 6'), 'Blocked, and traffic seen'],
    [line('#4d5d5b', '2 6'), 'Blocked, nothing seen'],
    [line('#b7791f'), 'Open to anything'],
    [line('#b7791f', '7 5'), 'Written, not enforced (Monitor)'],
    [line('#1f9d68', '1 6'), 'Allowed, not used for 14 days'],
  ];
  return (
    <div role="list" aria-label="Legend" style={{ display: 'flex', flexWrap: 'wrap', gap: '10px 22px', fontSize: 14, color: C.navy }}>
      {items.map(([svg, t]) => (
        <span key={t as any} role="listitem" style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
          {svg}
          {t}
        </span>
      ))}
    </div>
  );
}

// ---------- Protections

const chip = (lv: string, t: string) => {
  const [fg, bg] = lv === 'bad' ? [C.red, C.redBg] : lv === 'warn' ? [C.amber, C.amberBg] : lv === 'ok' ? [C.green, C.greenBg] : [C.navy, C.soft];
  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        minHeight: 26,
        padding: '0 10px',
        borderRadius: 999,
        fontSize: 13,
        fontWeight: 650,
        color: fg,
        background: bg,
        whiteSpace: 'nowrap',
      }}
    >
      {t}
    </span>
  );
};
const h2 = (t: string) => <h2 style={{ margin: 0, fontSize: 20, fontWeight: 650 }}>{t}</h2>;
const muted = (t: string) => <p style={{ margin: 0, color: C.grey, maxWidth: '80ch' }}>{t}</p>;
const card = (label: string, ...kids: any) => (
  <section aria-label={label} style={{ border: '1px solid ' + C.line, borderRadius: 16, padding: 18, display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 }}>
    {kids}
  </section>
);
const linkBtn = (t: any, f: any) => (
  <button type="button" onClick={f} style={{ border: 0, background: 'transparent', padding: 0, font: 'inherit', fontWeight: 650, color: C.blue, cursor: 'pointer', textAlign: 'left' }}>
    {t}
  </button>
);
const btn = (t: string, f: (() => void) | (() => Promise<void>), busy?: boolean) => (
  <button
    type="button"
    onClick={f}
    disabled={busy}
    style={{
      minHeight: 40,
      padding: '0 16px',
      borderRadius: 12,
      border: 0,
      background: C.blue,
      color: '#ffffff',
      font: 'inherit',
      fontWeight: 650,
      cursor: busy ? 'default' : 'pointer',
      opacity: busy ? 0.6 : 1,
    }}
  >
    {t}
  </button>
);

function Table({ cols, rows, min, keyOf }: { cols: any[]; rows: any; min: number; keyOf?: any }) {
  return (
    <div style={{ overflowX: 'auto' }}>
      <table style={{ width: '100%', minWidth: min || 720, borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            {cols.map(([t, w]: any, i: number) => (
              <th key={i} scope="col" style={{ width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line }}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r: any, k: number) => (
            <tr key={keyOf ? keyOf(r) : k}>
              {cols.map(([, , cell]: any, i: number) =>
                h(
                  i ? 'td' : 'th',
                  {
                    key: i,
                    scope: i ? undefined : 'row',
                    style: { padding: 10, borderBottom: '1px solid ' + C.line, verticalAlign: 'top', textAlign: 'left', fontWeight: i ? 400 : 600 },
                  },
                  cell(r),
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Needs({ needs, openRef, openPolicy }: { needs: any; openRef: any; openPolicy: any }) {
  if (!needs.length) return muted('Nothing needs you: every VM you see is in a policy, and no rule is open to any address.');
  return (
    <div role="list" aria-label="What needs you" style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
      {needs.map((n: any) => {
        const [fg, bg, ln] = n.level === 'bad' ? [C.red, C.redBg, C.redLine] : n.level === 'warn' ? [C.amber, C.amberBg, C.amberLine] : [C.navy, C.soft, C.line];
        return (
          <div key={n.key} role="listitem" style={{ flex: '1 1 240px', boxSizing: 'border-box', padding: '14px 16px', borderRadius: 14, background: bg, border: '1px solid ' + ln, color: fg }}>
            <div style={{ fontWeight: 700 }}>{n.pid ? linkBtn(n.title, () => openPolicy(n.pid)) : n.title}</div>
            <div style={{ fontSize: 14, lineHeight: 1.45 }}>{n.text}</div>
            {(n.refs || []).length ? (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 12px', marginTop: 6, fontSize: 14 }}>
                {n.refs.slice(0, 8).map((r: any) => (
                  <span key={r.ref}>{linkBtn(r.name, () => openRef(r.ref))}</span>
                ))}
                {n.refs.length > 8 ? <span>{'and ' + (n.refs.length - 8) + ' more'}</span> : null}
              </div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}

function ends(list: any, openRef: any) {
  return list.map((e: any, i: number) => (
    <div key={i}>
      {e.locked ? (
        <span style={{ color: C.grey }}>Another team’s VMs</span>
      ) : e.ref ? (
        linkBtn(e.text, () => openRef(e.ref))
      ) : (
        <span style={{ fontWeight: e.k === 'any' ? 650 : 500 }}>{e.k === 'addr' ? 'Address group: ' + e.text : e.text}</span>
      )}
      {(e.items || []).length ? <div style={{ color: C.grey, fontSize: 13, fontFamily: MONO }}>{e.items.join(', ')}</div> : null}
    </div>
  ));
}

function PolicyRules({ one, openRef }: { one: any; openRef: any }) {
  if (one === '…')
    return (
      <p role="status" style={{ color: C.grey }}>
        Reading its rules…
      </p>
    );
  if (one.err) return <p role="alert">{one.err}</p>;
  const tiers = (one.rules || [])
    .filter((r: any) => r.kind !== 'Isolation')
    .flatMap((r: any) => (r.dir === 'in' ? r.to : r.from).map((x: any) => x.text))
    .filter((v: any, i: number, a: any) => a.indexOf(v) === i);
  return card(
    'The rules of ' + one.name,
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
      {h2(one.name + ': its rules')}
      {chip(one.mode === 'enforced' ? 'ok' : 'warn', MODE[one.mode] || one.mode)}
      <span style={{ color: C.grey, fontSize: 15 }}>
        {[one.secures.length ? 'secures ' + one.secures.join(', ') : '', tiers.length > 1 ? 'tiers ' + tiers.join(', ') : '', one.source + ', read ' + when(one.read).toLowerCase()]
          .filter(Boolean)
          .join(' · ')}
      </span>
    </div>,
    one.own ? null : muted('This policy belongs to another team: only its rules that name your VMs are shown (' + one.rules.length + ' of ' + one.all + ').'),
    <Table
      min={860}
      rows={one.rules}
      keyOf={(r: any) => r.id}
      cols={[
        ['Direction', '12%', (r: any) => r.kind],
        ['From', '23%', (r: any) => ends(r.from, openRef)],
        ['To', '23%', (r: any) => ends(r.to, openRef)],
        [
          'Service',
          '14%',
          (r: any) => [
            <span key="p" style={{ fontFamily: MONO }}>
              {(r.ports || []).join(', ')}
            </span>,
            (r.svc || []).length ? (
              <div key="s" style={{ color: C.grey, fontSize: 13 }}>
                {r.svc.join(', ')}
              </div>
            ) : null,
          ],
        ],
        [
          'Action',
          '12%',
          (r: any) =>
            r.action === 'deny' ? chip('bad', r.dir === 'isolation' ? 'Isolate' : 'Block') : r.level === 'bad' ? chip('bad', 'Allow from Any') : chip(r.level === 'warn' ? 'warn' : 'ok', 'Allow'),
        ],
        ['Seen in 24 h', '16%', (r: any) => (r.seen === null || r.seen === undefined ? '–' : nf(r.seen))],
      ]}
    />,
    muted('Seen in 24 h comes from Flow logs, for the VMs ' + (one.own ? 'it secures' : 'of yours') + '. A rule open to any address on SSH, RDP, WinRM or Prism is marked in red.'),
  );
}

function ProtTab({
  call,
  openRef,
  pick,
  setPick,
  rev,
  admin,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  openRef: any;
  pick: any;
  setPick: any;
  rev: number;
  admin: boolean;
}) {
  const [d, setD] = React.useState<any>(null);
  const idle = useUnused(call, admin);
  const [q, setQ] = React.useState('');
  const [only, setOnly] = React.useState(false);
  const [src, setSrc] = React.useState('');
  const [one, setOne] = React.useState<null | string>(null);
  React.useEffect(() => {
    call('GET', '/api/security/protections').then(setD, (e: any) => setD({ err: e.message }));
  }, [rev]);
  React.useEffect(() => {
    if (!pick) return setOne(null);
    setOne('…');
    call('GET', `/api/security/policies/${pick}`).then(setOne, (e: any) => setOne({ err: e.message } as any));
    return undefined;
  }, [pick, rev]);
  if (!d)
    return (
      <p role="status" style={{ color: C.grey }}>
        Reading the policies…
      </p>
    );
  if (d.err) return <p role="alert">{d.err}</p>;
  const flagged = new Set(d.needs.map((n: any) => n.pid).filter(Boolean));
  const ql = q.trim().toLowerCase();
  const rows = d.policies.filter((p: any) => (!src || p.sid === src) && (!only || flagged.has(p.id)) && (!ql || (p.name + ' ' + p.secures.join(' ') + ' ' + p.source).toLowerCase().includes(ql)));
  const seg = (on: boolean, t: string, f: () => void) => (
    <button
      type="button"
      aria-pressed={on}
      onClick={f}
      style={{
        minHeight: 40,
        padding: '0 14px',
        borderRadius: 10,
        border: 0,
        font: 'inherit',
        fontWeight: on ? 650 : 500,
        background: on ? C.blue : 'transparent',
        color: on ? '#ffffff' : C.navy,
        cursor: 'pointer',
      }}
    >
      {t}
    </button>
  );
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          aria-label="Find a policy, a category or a Prism Central"
          placeholder="Policy, category or Prism Central"
          style={{
            flex: '1 1 320px',
            height: 46,
            boxSizing: 'border-box',
            padding: '0 14px',
            font: 'inherit',
            color: C.navy,
            background: C.soft,
            border: '1px solid transparent',
            borderRadius: 12,
          }}
        />
        <div role="group" aria-label="Which policies" style={{ display: 'inline-flex', gap: 2, padding: 3, borderRadius: 12, background: C.soft }}>
          {seg(!only, 'All (' + d.policies.length + ')', () => setOnly(false))}
          {seg(only, 'Only what needs me (' + d.needs.length + ')', () => setOnly(true))}
        </div>
        {d.sources.length > 1 ? (
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            {'Prism Central '}
            <select
              value={src}
              onChange={(e) => setSrc(e.target.value)}
              style={{
                font: 'inherit',
                minHeight: 44,
                padding: '0 10px',
                borderRadius: 12,
                border: '1px solid ' + C.line,
                background: '#ffffff',
                color: C.navy,
              }}
            >
              <option value="">All</option>
              {d.sources.map((s: any) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
      <Needs needs={d.needs} openRef={openRef} openPolicy={setPick} />
      {card(
        'Policies',
        h2(d.full ? 'Flow policies' + (d.sources.length > 1 ? ', every Prism Central' : '') : 'The Flow policies that touch your VMs'),
        rows.length ? (
          <Table
            min={900}
            rows={rows}
            keyOf={(p: any) => p.id}
            cols={[
              [
                'Policy',
                '17%',
                (p: any) => (
                  <>
                    {linkBtn(p.name, () => setPick(p.id))}
                    <NotUsed rows={idle} what="policy" is={(x: any) => x.ref === p.id} />
                  </>
                ),
              ],
              ['Type', '10%', (p: any) => (KIND as any)[p.kind] || p.kind],
              [
                'Mode',
                '15%',
                (p: any) =>
                  chip(
                    p.mode === 'enforced' ? 'ok' : p.catchAll || p.mode !== 'monitor' ? '' : 'warn',
                    (MODE[p.mode] || p.mode) + (p.mode === 'monitor' && p.days && !p.catchAll ? ', ' + plural(p.days, 'day') : ''),
                  ),
              ],
              ['Secures', '20%', (p: any) => p.secures.join(', ') || '–'],
              ['Rules', '7%', (p: any) => nf(p.rules)],
              ['VMs', '7%', (p: any) => nf(p.vms)],
              ['Prism Central', '12%', (p: any) => p.source],
              ['Changed', '12%', (p: any) => when(p.changed)],
            ]}
          />
        ) : (
          muted(d.policies.length ? 'No policy matches.' : 'No policy read yet.')
        ),
      )}
      {pick && one ? <PolicyRules one={one} openRef={openRef} /> : null}
    </div>
  );
}

// ---------- Sources and changes

function SourcesTab({
  call,
  toast,
  rev,
  bump,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  rev: number;
  bump: () => void;
}) {
  const [d, setD] = React.useState<any>(null);
  const [busy, setBusy] = React.useState('');
  React.useEffect(() => {
    call('GET', '/api/security/sources').then(setD, (e: any) => setD({ err: e.message }));
  }, [rev]);
  if (!d)
    return (
      <p role="status" style={{ color: C.grey }}>
        Reading the sources…
      </p>
    );
  if (d.err) return <p role="alert">{d.err}</p>;
  const read = (x: any) => {
    setBusy(x.id);
    call('POST', `/api/security/sources/${x.id}/read`).then(
      (r: any) => {
        setBusy('');
        toast(r.ok ? x.name + ' read' + ((r.lines || []).length ? ': ' + r.lines.join('; ') : '.') : r.error);
        bump();
      },
      (e: any) => {
        setBusy('');
        toast(e.message);
      },
    );
  };
  const later = (name: string, how: string, ver: string, what: string) => ({ later: true, name, how, ver, what });
  const rows = d.sources.concat([later('NSX, AWS, Azure, Google Cloud', 'Their own read-only accounts', 'In 2.6', 'The same model, more sources')]);
  const remove = (x: any) =>
    call('DELETE', `/api/security/k8s/${x.id}`).then(
      () => {
        toast(x.name + ' is not read any more. Its vault account stays: an admin removes it in the vault.');
        bump();
      },
      (e: any) => toast(e.message),
    );
  const kfound = (f: any) => {
    const ex = f.extras || {};
    const more = [
      ex.calico ? plural(ex.calico, 'Calico policy', 'Calico policies') : '',
      ex.cilium ? plural(ex.cilium, 'Cilium policy', 'Cilium policies') : '',
      ex.anp ? plural(ex.anp, 'AdminNetworkPolicy', 'AdminNetworkPolicies') : '',
    ]
      .filter(Boolean)
      .join(', ');
    return [
      [plural(f.namespaces, 'namespace'), plural(f.pods, 'pod'), plural(f.policies, 'NetworkPolicy', 'NetworkPolicies')].join(', ') + (more ? '; ' + more + ' (counted, drawn later)' : ''),
      (f.bare || []).length ? (
        <div key="b" style={{ color: C.amber, fontSize: 13 }}>
          {plural(f.bare.length, 'namespace') + ' with no policy'}
        </div>
      ) : null,
    ];
  };
  const found = (f: any) =>
    [
      plural(f.policies, 'policy', 'policies'),
      plural(f.rules, 'rule'),
      f.agroups ? plural(f.agroups, 'address group') : '',
      f.sgroups ? plural(f.sgroups, 'service group') : '',
      plural(f.workloads, 'VM'),
    ]
      .filter(Boolean)
      .join(', ');
  const sub = (t: string) => <div style={{ color: C.grey, fontSize: 13, fontWeight: 400 }}>{t}</div>;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {card(
        'Where IT Factory reads',
        h2('Where IT Factory reads'),
        <Table
          min={900}
          rows={rows}
          keyOf={(x: any) => x.id || x.name}
          cols={[
            [
              'Source',
              '26%',
              (x: any) =>
                x.later ? (
                  <span style={{ color: C.grey }}>{x.name}</span>
                ) : x.kind === 'k8s' ? (
                  [x.name, sub('Kubernetes · ' + x.url.replace(/^https:\/\//, ''))]
                ) : (
                  [x.url ? x.url.replace(/^https:\/\//, '').replace(/[:/].*$/, '') : x.name, sub(['Prism Central', x.version, 'Flow'].filter(Boolean).join(' · '))]
                ),
            ],
            [
              'Read with',
              '16%',
              (x: any) => (x.later ? <span style={{ color: C.grey }}>{x.how}</span> : [x.account || '–', sub(x.kind === 'k8s' ? 'vault, read-only ServiceAccount' : 'vault, read-only')]),
            ],
            [
              'Last reading',
              '16%',
              (x: any) =>
                x.later
                  ? chip('', x.ver)
                  : [
                      when(x.at) || 'Not yet',
                      sub([x.took !== null && x.took !== undefined ? x.took + ' s' : '', x.calls ? plural(x.calls, 'call') : ''].filter(Boolean).join(', ')),
                      x.error ? (
                        <div key="e" style={{ color: C.red, fontSize: 13 }}>
                          {x.error}
                        </div>
                      ) : null,
                    ],
            ],
            ['What it found', '28%', (x: any) => (x.later ? <span style={{ color: C.grey }}>{x.what}</span> : x.kind === 'k8s' ? kfound(x.found || {}) : found(x.found || {}))],
            [
              'Read',
              '14%',
              (x: any) =>
                x.later ? null : (
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                    {btn(busy === x.id ? 'Reading…' : 'Read now', () => read(x), !!busy)}
                    {x.kind === 'k8s' ? btn('Remove', () => remove(x), !!busy) : null}
                  </div>
                ),
            ],
          ]}
        />,
        muted("At each automatic scan (Network, Scans) or with Read now. GET only, over HTTPS checked with the published CAs or the cluster's own CA. A source that fails never stops the others."),
      )}
      <K8sAdd call={call} toast={toast} d={d} bump={bump} />
      {card(
        'Changes between readings',
        h2('Changes between readings'),
        d.changes.length ? (
          <Table
            min={720}
            rows={d.changes}
            cols={[
              ['When', '16%', (x: any) => when(x.at)],
              ['Source', '16%', (x: any) => x.source],
              [
                'What changed',
                '68%',
                (x: any) => [
                  <span key="t">{x.policy + ': ' + x.what + ' '}</span>,
                  x.level === 'bad' ? chip('bad', 'Open to any address on an admin port') : x.level === 'warn' ? chip('warn', 'Look at it') : null,
                ],
              ],
            ]}
          />
        ) : (
          muted('Nothing changed since the first reading.')
        ),
        muted('Each change is also in Activity: Security rules changed, with the policy and the rule.'),
      )}
    </div>
  );
}

// ---------- 2.4c: Add a Kubernetes cluster (admins and the Security right), as screen 13 of the sample

function K8sAdd({
  call,
  toast,
  d,
  bump,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  d: any;
  bump: () => void;
}) {
  const [f, setF] = React.useState({ name: '', url: '', caMode: 'own', ca: '', token: '' });
  const [t, setT] = React.useState<any>(null);
  const [err, setErr] = React.useState('');
  const [busy, setBusy] = React.useState('');
  const [open, setOpen] = React.useState(false);
  const up = (o: { name?: string; url?: string; caMode?: string; token?: string; ca?: string }) => {
    setF({ ...f, ...o });
    setT(null);
    setErr('');
  };
  const body = () => ({ name: f.name.trim(), url: f.url.trim(), ca: f.caMode === 'own' ? f.ca : '', token: f.token.trim() });
  const test = async () => {
    setBusy('test');
    setErr('');
    try {
      setT(await call('POST', '/api/security/k8s/test', body()));
    } catch (e) {
      setErr(errorText(e));
    }
    setBusy('');
  };
  const add = async () => {
    setBusy('add');
    setErr('');
    try {
      const r = await call('POST', '/api/security/k8s', body());
      toast(f.name + ' is read' + ((r.lines || []).length ? ': ' + r.lines.join('; ') : '.'));
      setF({ name: '', url: '', caMode: 'own', ca: '', token: '' });
      setT(null);
      setOpen(false);
      bump();
    } catch (e) {
      setErr(errorText(e));
    }
    setBusy('');
  };
  const copy = (text: string) =>
    navigator.clipboard.writeText(text).then(
      () => toast('Copied.'),
      () => toast('The browser did not let IT Factory copy: select it and copy.'),
    );
  const dark = { background: '#0f1720', color: '#dbe7f3', fontFamily: MONO, fontSize: 13, lineHeight: '19px', borderRadius: 12 };
  const input = { minHeight: 46, padding: '0 14px', borderRadius: 12, border: '1px solid #8a94b3', font: 'inherit', boxSizing: 'border-box', width: '100%' };
  const label = (text: string, el: React.JSX.Element, hint?: string) => (
    <label style={{ display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 300px', fontWeight: 600 }}>
      {text}
      {el}
      {hint ? <span style={{ fontSize: 14, color: C.grey, fontWeight: 400 }}>{hint}</span> : null}
    </label>
  );
  const step = (n: number, title: string, kid: React.JSX.Element | null) => (
    <div style={{ display: 'flex', gap: 14 }}>
      <span
        style={{
          flex: 'none',
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
          width: 30,
          height: 30,
          borderRadius: 999,
          background: '#eef2f8',
          fontWeight: 700,
        }}
      >
        {n}
      </span>
      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
        <div style={{ fontWeight: 600, lineHeight: '30px' }}>{title}</div>
        {kid}
      </div>
    </div>
  );
  const k = d.k8s || { yaml: '', cmd: '' };
  if (!open)
    return card(
      'Add a Kubernetes cluster',
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
        {h2('Kubernetes clusters')}
        {chip('', 'Admins and the Security right')}
      </div>,
      muted('Security reads a cluster with its own read-only ServiceAccount: namespaces, pods, services and NetworkPolicies, GET only. Calico, Cilium and AdminNetworkPolicies are counted.'),
      <div>{btn('Add a Kubernetes cluster', () => setOpen(true))}</div>,
    );
  const res = (text: string, ok: boolean) => (
    <div key={text} style={{ display: 'flex', gap: 10, fontSize: 15, lineHeight: 1.45 }}>
      <span aria-hidden style={{ color: ok ? '#07452f' : '#9b1219', fontWeight: 700 }}>
        {ok ? '✓' : '✗'}
      </span>
      <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>{text}</span>
    </div>
  );
  const found = t && t.found ? ['calico', 'cilium', 'anp'].filter((x) => t.found[x]).map((x) => ({ calico: 'Calico', cilium: 'Cilium', anp: 'AdminNetworkPolicy' })[x]) : [];
  return card(
    'Add a Kubernetes cluster',
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
      {h2('Add a Kubernetes cluster')}
      {chip('', 'Admins and the Security right')}
    </div>,
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24 }}>
      <div style={{ flex: '1 1 560px', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 18 }}>
          {label('Name', <input type="text" value={f.name} placeholder="cka-lab" onChange={(e) => up({ name: e.target.value.toLowerCase().slice(0, 42) })} style={input as any} />)}
          {label(
            'API address',
            <input type="text" value={f.url} placeholder="https://cka-lab-api.emeagso2026.local:6443" onChange={(e) => up({ url: e.target.value })} style={{ ...input, fontFamily: MONO } as any} />,
            'Reached from every IT Factory server',
          )}
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 18 }}>
          {label(
            'Its CA',
            <select value={f.caMode} onChange={(e) => up({ caMode: e.target.value })} style={input as any}>
              <option value="own">Its own CA, pasted</option>
              <option value="published">A published CA</option>
            </select>,
            f.caMode === 'own' ? 'From its kubeconfig: certificate-authority-data, as received' : 'One of Certificates, published',
          )}
          {label(
            'Token',
            <input type="password" autoComplete="off" value={f.token} onChange={(e) => up({ token: e.target.value })} style={input as any} />,
            'Kept as the vault account k8s-' + (f.name || 'name') + '-read, sealed',
          )}
        </div>
        {f.caMode === 'own'
          ? label('The CA, pasted', <textarea rows={3} value={f.ca} onChange={(e) => up({ ca: e.target.value })} style={{ ...input, padding: 12, fontFamily: MONO, fontSize: 13 } as any} />)
          : null}
        {step(
          1,
          'Apply this YAML on ' + (f.name || 'the cluster') + ', once',
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <pre tabIndex={0} aria-label="The YAML to apply" style={{ margin: 0, maxHeight: 320, overflow: 'auto', padding: '14px 16px', ...dark }}>
              {k.yaml}
            </pre>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
              {btn('Copy the YAML', () => copy(k.yaml))}
              {muted('get, list and watch only. No Secrets, ConfigMaps or exec. Nodes, volumes, storage classes and metrics are for the Dependency map.')}
            </div>
          </div>,
        )}
        {step(
          2,
          'Copy the token it makes',
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <code style={{ flex: 1, minWidth: 0, overflowX: 'auto', whiteSpace: 'nowrap', padding: '10px 14px', ...dark }}>{k.cmd}</code>
            {btn('Copy', () => copy(k.cmd))}
          </div>,
        )}
        {step(3, 'Paste it in Token, then Test it', null)}
      </div>
      <section
        aria-label="Test it"
        style={{
          flex: '1 1 320px',
          alignSelf: 'flex-start',
          boxSizing: 'border-box',
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
          padding: 18,
          borderRadius: 14,
          background: t && t.ok ? '#effaf4' : '#f6f8fb',
          border: '1px solid ' + (t && t.ok ? '#bfe6d1' : '#d9e0ea'),
        }}
      >
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
          {(h2 as any)('Test it', 19)}
          {t ? (t.ok ? chip('ok', 'Read-only: good') : chip('bad', 'Refused')) : null}
        </div>
        {t
          ? [
              res(t.user ? 'Signed in as ' + t.user : 'Signed in', true),
              res('Lists namespaces, pods, services and NetworkPolicies', Object.values(t.lists || {}).every(Boolean)),
              ...(t.problems || []).map((x: any) => res(x, false)),
              t.ok ? res('Cannot read Secrets or ConfigMaps', true) : null,
              t.ok ? res('Cannot create, change or delete anything', true) : null,
              <div key="f" style={{ fontSize: 15 }}>
                {found.length ? 'Found ' + found.join(', ') + ': counted, drawn later.' : 'No Calico, Cilium or AdminNetworkPolicy found.'}
              </div>,
              // 2.4d: what the Dependency map shows inside the cluster; it does without any of them
              t.more ? (
                <div key="m" style={{ fontSize: 15 }}>
                  {'For the Dependency map: ' +
                    [
                      ['nodes', 'nodes'],
                      ['pvs', 'volumes'],
                      ['classes', 'storage classes'],
                      ['node_metrics', 'CPU and memory (metrics-server)'],
                    ]
                      .map(([k_, n]) => n + (t.more[k_] ? ' read' : ' not read'))
                      .join(', ') +
                    '.'}
                </div>
              ) : null,
            ]
          : muted('Asked of the cluster itself (SelfSubjectRulesReview). An account that can do more than read is refused.')}
        {err ? (
          <p role="alert" style={{ margin: 0, color: C.red, fontWeight: 600 }}>
            {err}
          </p>
        ) : null}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
          {btn(busy === 'test' ? 'Testing…' : 'Test it', test, !!busy || !f.url || !f.token)}
          {btn(busy === 'add' ? 'Adding…' : 'Add it', add, !!busy || !(t && t.ok) || !f.name)}
          {btn('Cancel', () => setOpen(false))}
        </div>
      </section>
    </div>,
  );
}

// ---------- the page

export function SecurityView({
  call,
  toast,
  admin,
}: {
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  toast: (t: string) => void;
  admin: boolean;
}) {
  const k0 = keep('nav') || {};
  const [tab, setTab] = React.useState(k0.tab || 'map');
  const [hist, setHist] = React.useState({ list: [k0.ref || ''], at: 0 });
  const [pick, setPick] = React.useState(k0.pick || '');
  const [head, setHead] = React.useState<any>(null);
  const [theme, setTheme0] = React.useState(theme0());
  const [rev, setRev] = React.useState(0);
  const [busy, setBusy] = React.useState(false);
  const ref0 = hist.list[hist.at];
  React.useEffect(() => {
    call('GET', '/api/security/protections').then(setHead, () => setHead({ sources: [], full: false }));
  }, [rev]);
  React.useEffect(() => {
    keep('nav', { tab, ref: ref0, pick });
  }, [tab, ref0, pick]);
  const go = (r: any) => {
    setHist({ list: hist.list.slice(0, hist.at + 1).concat(r), at: hist.at + 1 });
    setTab('map');
  };
  const setTheme = (t: any) => {
    setTheme0(t);
    try {
      localStorage.setItem('itf-map-theme', t);
    } catch (e) {
      // the choice lasts for this page only
    }
  };
  const openPolicy = (pid: any) => {
    setPick(pid);
    setTab('prot');
  };
  const readAll = async () => {
    setBusy(true);
    const said = [];
    for (const s of head.sources) {
      try {
        const r = await call('POST', `/api/security/sources/${s.id}/read`);
        said.push(s.name + (r.ok ? ' read' : ': ' + r.error));
      } catch (e) {
        said.push(s.name + ': ' + errorText(e));
      }
    }
    setBusy(false);
    toast(said.join('; ') + '.');
    setRev(rev + 1);
  };
  const tabs = [
    ['map', 'Map'],
    ['prot', 'Protections'],
  ].concat(head && head.full ? [['src', 'Sources and changes']] : []);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
        <div role="tablist" aria-label="Security" style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 2, padding: 3, borderRadius: 12, background: C.soft }}>
          {tabs.map(([k, t]) => (
            <button
              key={k}
              type="button"
              role="tab"
              aria-selected={tab === k}
              onClick={() => setTab(k)}
              style={{
                minHeight: 40,
                padding: '0 16px',
                borderRadius: 10,
                border: 0,
                font: 'inherit',
                fontWeight: tab === k ? 650 : 500,
                background: tab === k ? '#ffffff' : 'transparent',
                color: C.navy,
                boxShadow: tab === k ? '0 1px 3px rgba(16,26,58,0.15)' : 'none',
                cursor: 'pointer',
              }}
            >
              {t}
            </button>
          ))}
        </div>
        {head && head.sources.length ? (
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
            <span style={{ fontSize: 14, color: C.grey }}>{head.sources.map((s: any) => s.name + (s.at ? ' read ' + when(s.at).replace(/^Today /, '') : ' not read yet')).join(' · ')}</span>
            {head.full ? btn(busy ? 'Reading…' : 'Read now', readAll, busy) : null}
          </div>
        ) : null}
      </div>
      {tab === 'map' ? (
        [
          <MapTab
            key="map"
            call={call}
            ref0={ref0}
            go={go}
            back={() => setHist({ ...hist, at: Math.max(0, hist.at - 1) })}
            fwd={() => setHist({ ...hist, at: Math.min(hist.list.length - 1, hist.at + 1) })}
            canBack={hist.at > 0}
            canFwd={hist.at < hist.list.length - 1}
            openPolicy={openPolicy}
            theme={theme}
            setTheme={setTheme}
            rev={rev}
          />,
          <Legend key="legend" />,
          <p key="note" style={{ margin: 0, color: C.grey, maxWidth: '90ch' }}>
            Traffic comes from Flow logs, the last 24 hours, when Prism Central sends its hit logs to IT Factory. Locked boxes belong to other teams: what they are and their team, never their name or
            address.
          </p>,
        ]
      ) : tab === 'prot' ? (
        <ProtTab call={call} openRef={go} pick={pick} setPick={setPick} rev={rev} admin={admin} />
      ) : (
        <SourcesTab call={call} toast={toast} rev={rev} bump={() => setRev(rev + 1)} />
      )}
    </div>
  );
}
