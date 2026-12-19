// 2.5e, the Application view of the map (the picture Jerem validated on 18 December at 21:52): everything that runs for people, to choose from; then
// one database or one application: what it runs on, its DB servers or its VMs, the thing itself, and who needs it. What manages it is apart, in a
// dashed frame: it goes on when they stop. The regions, the sites and the racks are in the Management view, as before.
import React from 'react';
import { dbNames } from './ndb';
import { Box, Side, Wires, iconOf, keyOf, mapIcon, size } from './world';

const FIND = 24; // more boxes than this: a field to find one
const cells = (min: number) => ({ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(' + min + 'px, 100%), 1fr))', gap: 10 });
const line = (...a: any) => a.filter(Boolean).join(' · ');
const says = (b: any) => line(b.kind, b.env, b.by && 'deployed by ' + b.by, b.team && 'team ' + b.team);
const count = (rows: any) => rows.reduce((a: any, b: any) => a + (b.count || 1), 0);

// Everything of the Application view: the databases by engine, the applications, the namespaces of Kubernetes
export function AppsLevel({ d, go }: { d: any; go: any }) {
  const [q, setQ] = React.useState('');
  const word = q.trim().toLowerCase(),
    ok = (b: any) => !word || [b.name, b.kind, b.env, b.by, b.team, b.a].filter(Boolean).join(' ').toLowerCase().includes(word),
    total = d.dbs.reduce((a: any, g: any) => a + g.rows.length, 0) + d.apps.length + d.ns.length,
    boxes = (rows: any) => (
      <div style={cells(240)}>
        {rows.map((b: any, i: number) => (
          <Box key={(b.ref || b.kind + b.team) + i} b={b} say={b.locked ? null : says(b)} open={() => go({ lv: 'focus', ref: b.ref })} />
        ))}
      </div>
    ),
    part = (title: string, n: any, ...kids: any) =>
      n ? (
        <section key={title} aria-label={title} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <h3 className="wm-h">{title + ' (' + n + ')'}</h3>
          {kids}
        </section>
      ) : null;
  const dbs = d.dbs.map((g: any) => ({ ...g, rows: g.rows.filter(ok) })).filter((g: any) => g.rows.length),
    apps = d.apps.filter(ok),
    ns = d.ns.filter(ok);
  if (!total)
    return (
      <p className="wm-muted" style={{ margin: 0, maxWidth: '80ch' }}>
        {d.admin
          ? 'Nothing yet. The databases come with the reading of an NDB, the applications with the category AppType of the VMs, and the namespaces with each Kubernetes cluster that Security reads.'
          : 'Nothing of your teams yet.'}
      </p>
    );
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 26 }}>
      {total > FIND ? (
        <input
          type="search"
          aria-label="Find a database, an application or a namespace"
          placeholder="Name, engine, NDB, environment or team"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="wm-btn"
          style={{ font: 'inherit', fontWeight: 400, width: '100%', maxWidth: 420, boxSizing: 'border-box', cursor: 'text' }}
        />
      ) : null}
      {part(
        'Databases',
        dbs.reduce((a: any, g: any) => a + count(g.rows), 0),
        dbs.map((g: any) => (
          <div key={g.name} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <span className="wm-bn">
              {g.name + ' '}
              <span className="wm-muted">{count(g.rows)}</span>
            </span>
            {boxes(g.rows)}
          </div>
        )),
      )}
      {part('Applications', count(apps), boxes(apps))}
      {part(
        'Kubernetes applications',
        ns.length,
        <div style={cells(240)}>
          {ns.map((n: any) => (
            <Box
              key={n.key}
              b={{ ref: n.key, name: n.name, kind: 'Namespace' }}
              say={line(n.as, n.a, n.team && 'team ' + n.team)}
              open={() => go({ lv: 'k8s', id: n.k8s.sid, view: 'ns', ns: n.k8s.ns })}
            />
          ))}
        </div>,
      )}
      {word && !dbs.length && !apps.length && !ns.length ? (
        <p className="wm-muted" role="status" style={{ margin: 0 }}>
          Nothing matches.
        </p>
      ) : null}
    </div>
  );
}

// What manages the thing in the middle: apart, because it goes on without them
export function ManagedBy({ d, go, app }: { d: any; go: any; app?: boolean }) {
  const rows = d.over || [];
  return rows.length ? (
    <section aria-label="Managed by" className="wm-over">
      <h3 className="wm-bn" style={{ margin: 0, fontSize: 16 }}>
        Managed by
      </h3>
      <p className="wm-muted" style={{ margin: 0 }}>
        {d.center.name + (rows.length > 1 ? ' goes on when they stop.' : ' goes on when it stops.') + (app ? ' A click opens the Management view on ' + (rows.length > 1 ? 'them.' : 'it.') : '')}
      </p>
      <div style={{ ...cells(240), gridTemplateColumns: 'repeat(auto-fit, minmax(min(240px, 100%), 1fr))' }}>
        {rows.map((b: any, i: number) => (
          <Box
            key={(b.ref || '') + i}
            b={b}
            say={b.locked ? null : (b.kind === 'Database service' ? 'NDB' : b.kind) + ' · ' + b.why.replace('deployed it', 'deployed ' + d.center.name)}
            open={() => go({ lv: 'focus', ref: b.ref })}
          />
        ))}
      </div>
    </section>
  ) : null;
}

// The VMs an NDB runs on, by what each does (admins)
export const Built = ({ d, go }: { d: any; go: any }) => (
  <section aria-label="Its VMs" className="wm-card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
    <h3 className="wm-bn" style={{ margin: 0, fontSize: 16 }}>
      Its VMs
    </h3>
    {d.built.map((r: any) => (
      <div key={r.name} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        <span className="wm-bs">{r.name}</span>
        <div style={cells(190)}>
          {r.boxes.map((b: any) => (
            <Box key={b.ref} b={b} say={line('on ' + b.on, b.power === 'OFF' && 'off')} open={() => go({ lv: 'focus', ref: b.ref })} />
          ))}
        </div>
      </div>
    ))}
  </section>
);

const vmSay = (b: any) => (b.kind === 'VM' ? line('VM' + (b.on ? ' on ' + b.on : ''), b.cpu && b.mem && b.cpu + ' vCPU, ' + size(b.mem), b.power === 'OFF' && 'off') : undefined);

export function AppFocus({ d, go, by: chosen, onlyMe, openComp }: { d: any; go: any; by: any; onlyMe: any; openComp: any }) {
  const root = React.useRef(null),
    [sel, setSel] = React.useState('');
  const c = d.center,
    a = d.app,
    on = a.on,
    by = chosen === 'auto' ? 'on' : chosen, // its VMs have one AppType: many of them are put together by cluster
    of = (p: any) => 'p:' + (p.ref || p.name),
    folded = (p: any) => 'p:grp:' + keyOf(p, by),
    seen = new Set(),
    edges: { a: string; b: string; mode: string }[] = [];
  const wire = (x: string, y: string) => {
    if (!seen.has(x + ' ' + y)) {
      seen.add(x + ' ' + y);
      edges.push({ a: x, b: y, mode: 'h' });
    }
  };
  // a cluster to the VMs it runs, these to the thing in the middle (a group of VMs has one line), and it to who needs it
  a.parts.forEach((p: any) => {
    on.filter((x: any) => x.name === p.on).forEach((x: any) => [of(p), folded(p)].forEach((k) => wire('r:' + x.name, k)));
    [of(p), folded(p)].forEach((k) => wire(k, 'center'));
  });
  on.filter((x: any) => x.name && !a.parts.some((p: any) => p.on === x.name)).forEach((x: any) => wire('r:' + x.name, 'center'));
  [...Array(40).keys()].forEach((i) => wire('center', 'u' + i));
  const side = { by: chosen, go, onlyMe, sel, setSel },
    names = a.db && line(dbNames(a.db), a.db.tm && 'time machine ' + a.db.tm, a.db.sla && 'SLA ' + a.db.sla);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div ref={root} className="wm-fours" style={{ position: 'relative' }}>
        <Wires root={root} edges={edges} dep={JSON.stringify([c.ref, on.length, a.parts.length, a.users.length, by, onlyMe])} moving />
        <div className="wm-layer wm-four">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20, minWidth: 0 }}>
            <Side {...side} title="Runs on" boxes={on} prefix="r" wireOf={(b: any) => 'r:' + b.name} none="Not known yet." />
            {a.needs.length ? <Side {...side} title="It needs too" boxes={a.needs} prefix="n" /> : null}
          </div>
          <Side {...side} by={by} title={a.partsName} boxes={a.parts} prefix="p" wireOf={(b: any) => 'p:' + (b.ref || b.name)} vms say={vmSay} none="None in the last readings." />
          <section aria-label="In the middle" style={{ minWidth: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
            <h3 className="wm-h">In the middle</h3>
            <div
              data-wire="center"
              className="wm-card"
              style={{
                borderColor: 'var(--m-sel)',
                boxShadow: '0 0 0 4px var(--m-glow)',
                display: 'flex',
                alignItems: 'flex-start',
                gap: 12,
                padding: '16px 14px',
              }}
            >
              <span style={{ color: 'var(--m-sel)', display: 'flex', paddingTop: 2 }}>{mapIcon(iconOf(c), 26)}</span>
              <span style={{ minWidth: 0 }}>
                <span className="wm-bn" style={{ fontSize: 18 }}>
                  {c.name}
                </span>
                <span className="wm-bs">{a.db ? a.db.form : c.kind}</span>
                <span className="wm-bs">{line(c.env, c.team && 'Team ' + c.team) || 'No environment, no team'}</span>
                {names ? (
                  <span className="wm-bs" style={{ marginTop: 6 }}>
                    {names}
                  </span>
                ) : null}
                {openComp ? (
                  <button type="button" className="wm-btn" style={{ marginTop: 10 }} onClick={() => openComp(c.ref.slice(2))}>
                    Open its page
                  </button>
                ) : null}
              </span>
            </div>
          </section>
          <Side {...side} title="Needs it" boxes={a.users} prefix="u" none="Nobody yet, as far as IT Factory knows." />
        </div>
      </div>
      {(a.ns || []).length ? (
        <section aria-label="Namespaces" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h3 className="wm-h">{'Its namespaces (' + a.ns.length + ')'}</h3>
          <div style={cells(240)}>
            {a.ns.map((n: any) => (
              <Box key={n.key} b={{ ref: n.key, name: n.name, kind: 'Namespace' }} say={line(n.as, n.a)} open={() => go({ lv: 'k8s', id: n.k8s.sid, view: 'ns', ns: n.k8s.ns })} />
            ))}
          </div>
        </section>
      ) : null}
      <ManagedBy d={d} go={go} app />
      <p className="wm-muted" style={{ margin: 0 }}>
        {'Needs it: what depends on it in Components, and who talked to it in the last ' + (d.hours || 24) + ' hours (Flow logs). Locked boxes belong to other teams.'}
      </p>
    </div>
  );
}

// Under the map: what each view is for (the two cards of the picture)
export const TwoCards = () => (
  <div className="noprint" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(360px, 100%), 1fr))', gap: 18, marginTop: 20 }}>
    {[
      ['Application', 'What a database or an application needs to work, and who needs it. Its managers are shown apart: they are not needed to work.'],
      ['Management', 'Each Prism Central, vCenter, NDB and Kubernetes management cluster, with what it manages. The regions, the sites and the racks are there too.'],
    ].map(([name, what]) => (
      <section key={name} aria-label={name} style={{ padding: '18px 22px', border: '1px solid #c9d3f5', borderRadius: 16, background: '#f6f8ff' }}>
        <h2 style={{ margin: '0 0 8px', fontSize: 19, fontWeight: 650 }}>{name}</h2>
        <p style={{ margin: 0, lineHeight: 1.5 }}>{what}</p>
      </section>
    ))}
  </div>
);
