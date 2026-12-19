import { errorText } from './core/words';
// 2.3c, Administration, Places and links: the regions, sites, rooms, rows and racks of the map of the whole company, the lines
// between regions and sites, and where each component is. Typed here, or read from CSV text pasted here; the server checks
// everything when it is saved (routes/places.py) and refuses to empty a place that holds components until it is confirmed.
import React from 'react';
import { Values, COMMAS } from './values';
import type { Comp, StatePlace, Team } from './core/answers';
import type { ApiAnswer, ApiBody, Method } from './core/api';

const C = { ink: '#2a1210', muted: '#6b5552', line: '#ecd9d7', soft: '#fbf3f2', red: '#b3161f', pale: '#fff7f6', sel: '#ffe9e6' };
const MONO = "'JetBrains Mono', Consolas, monospace";
const KIDS = { '': ['region'], region: ['site'], site: ['room', 'row', 'rack'], room: ['row', 'rack'], row: ['rack'], rack: [] };
const LABEL: any = { region: 'Region', site: 'Site', room: 'Room', row: 'Row', rack: 'Rack' };
const input = (o?: { width: number | string }) => ({
  minHeight: 40,
  padding: '0 10px',
  borderRadius: 10,
  border: '1px solid #c9b3b0',
  font: 'inherit',
  background: '#fff',
  color: C.ink,
  ...o,
});
const btn = ((label: string, onClick: (() => void) | (() => Promise<void>) | (() => false | void), o: any = {}) => (
  <button
    type="button"
    onClick={onClick}
    disabled={o.disabled}
    aria-label={o.aria}
    style={{
      minHeight: o.small ? 34 : 44,
      padding: o.small ? '0 10px' : '0 16px',
      borderRadius: 10,
      border: o.primary ? 0 : '1px solid ' + C.red,
      background: o.primary ? C.red : '#fff',
      color: o.primary ? '#fff' : C.red,
      fontWeight: 600,
      font: 'inherit',
      cursor: o.disabled ? 'default' : 'pointer',
      opacity: o.disabled ? 0.5 : 1,
    }}
  >
    {label}
  </button>
)) as any;
const field = (label: string, el: React.JSX.Element) => (
  <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, color: C.muted, minWidth: 0 }}>
    {label}
    {el}
  </label>
);
let NEXT = 0;
const fresh = () => 'new:' + Date.now().toString(36) + ':' + NEXT++;

// CSV: one line each, first line the titles; commas inside quotes kept
function csv(text: string) {
  const rows = [];
  for (const line of String(text || '').split(/\r?\n/)) {
    if (!line.trim()) continue;
    const out = [];
    let cur = '',
      q = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (q && ch === '"' && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else if (ch === '"') q = !q;
      else if (ch === ',' && !q) {
        out.push(cur.trim());
        cur = '';
      } else cur += ch;
    }
    out.push(cur.trim());
    rows.push(out);
  }
  if (!rows.length) return [];
  const head = rows[0].map((x) => x.toLowerCase());
  return rows.slice(1).map((r) => Object.fromEntries(head.map((k, i) => [k, r[i] || ''])));
}
const quote = (v: any) => (/[",\n]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : String(v ?? ''));
const toCsv = (head: string[], rows: any[]) => [head.join(','), ...rows.map((r: any) => r.map(quote).join(','))].join('\n');
const download = (name: string, text: string) => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

export function PlacesEditor({
  data,
  elements,
  teams,
  call,
  act,
  toast,
}: {
  data: undefined | StatePlace;
  elements: Comp[];
  teams: Team[];
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  act: any;
  toast: (t: string) => void;
}) {
  const [list, setList] = React.useState(() => (data ? data.places.map((p: any) => ({ ...p, meta: { ...(p.meta || {}) } })) : []));
  const [links, setLinks] = React.useState(() => (data ? data.links.map((x: any) => ({ ...x })) : []));
  const [sel, setSel] = React.useState(() => (data && data.places[0] ? data.places[0].id : ''));
  const [dirty, setDirty] = React.useState(false);
  const [ask, setAsk] = React.useState<null | string>(null); // the 409 of the server: components in places removed
  const [paste, setPaste] = React.useState({ kind: 'places', text: '' });
  const [where, setWhere] = React.useState<any>({});
  const [stands, setStands] = React.useState<any>({}); // 2.5a: what is not physical, and what it runs on (GET /api/places/stands)
  React.useEffect(() => {
    let live = true;
    call('GET', '/api/places/stands').then(
      (x: any) => live && setStands(x.rows || {}),
      () => {},
    );
    return () => {
      live = false;
    };
  }, [elements.length]);
  const [q, setQ] = React.useState('');
  const kinds = (data && data.kinds) || {},
    types = (data && data.siteTypes) || {};
  const by = new Map(list.map((p: any) => [p.id, p]));
  const pathOf = (id: string) => {
    const out = [];
    for (let k = 0, p = by.get(id); p && k < 6; k++, p = by.get(p.parent)) out.unshift(p.name);
    return out.join(' › ');
  };
  const change = (fn: () => void) => {
    fn();
    setDirty(true);
  };
  const put = (id: string, patch: any) => change(() => setList(list.map((p: any) => (p.id === id ? { ...p, ...patch, meta: { ...p.meta, ...(patch.meta || {}) } } : p))));
  const add = (kind: string, parent: string) => {
    const id = fresh(),
      siblings = list.filter((p: any) => p.parent === parent && p.kind === kind).length;
    change(() => setList(list.concat({ id, kind, name: LABEL[kind] + ' ' + (siblings + 1), parent, meta: kind === 'rack' ? { u: 42 } : kind === 'site' ? { type: 'dc' } : {} })));
    setSel(id);
  };
  const remove = (id: string) => {
    const gone = new Set([id]);
    let more = true;
    while (more) {
      more = false;
      list.forEach((p: any) => {
        if (gone.has(p.parent) && !gone.has(p.id)) {
          gone.add(p.id);
          more = true;
        }
      });
    }
    change(() => {
      setList(list.filter((p: any) => !gone.has(p.id)));
      setLinks(links.filter((x: any) => !gone.has(x.a) && !gone.has(x.b)));
    });
    setSel('');
  };
  const move = (id: string, d: number) => {
    const i = list.findIndex((p: any) => p.id === id),
      p = list[i];
    let j = i + d;
    while (j >= 0 && j < list.length && list[j].parent !== p.parent) j += d;
    if (j < 0 || j >= list.length) return;
    const next = list.slice();
    next[i] = list[j];
    next[j] = p;
    change(() => setList(next));
  };
  // the tree, parents first, in the order of the list
  const rows: any[] = [];
  const walk = (parent: string, depth: number) =>
    list
      .filter((p: any) => (p.parent || '') === parent)
      .forEach((p: any) => {
        rows.push({ p, depth });
        walk(p.id, depth + 1);
      });
  walk('', 0);
  const s = by.get(sel);
  const ends = list.filter((p: any) => p.kind === 'region' || p.kind === 'site');
  const save = async (confirm: boolean) => {
    const body = {
      places: rows.map(({ p }: { p: any }) => ({ id: p.id, kind: p.kind, name: p.name, parent: p.parent || '', meta: p.meta || {} })),
      links: links.map((x: any) => ({
        id: x.id || '',
        a: x.a,
        b: x.b,
        kind: x.kind,
        provider: x.provider || '',
        bw: +x.bw || 0,
        lat: x.lat === '' || x.lat === null || x.lat === undefined ? null : +x.lat,
        use: x.use === '' || x.use === null || x.use === undefined ? null : +x.use,
        pair: x.pair || '',
        a_dev: x.aDev || '',
        b_dev: x.bDev || '',
        note: x.note || '',
      })),
      confirm: !!confirm,
    };
    try {
      const d = await call('PUT', '/api/places', body);
      act && act.done(d);
      const p = d.state.places;
      setList(p!.places.map((x: any) => ({ ...x, meta: { ...(x.meta || {}) } })));
      setLinks(p!.links.map((x: any) => ({ ...x })));
      setSel((p!.places.find((x: any) => x.name === (s && s.name)) || p!.places[0])?.id || '');
      setDirty(false);
      setAsk(null);
      toast('Places and lines saved.');
    } catch (e) {
      if ((e as any).status === 409) setAsk(errorText(e));
      else toast(errorText(e));
    }
  };
  const fromPrism = async () => {
    try {
      const d = await call('POST', '/api/places/from-prism');
      act && act.done(d);
      setList(d.state.places!.places.map((x: any) => ({ ...x, meta: { ...(x.meta || {}) } })));
      setLinks(d.state.places!.links.map((x: any) => ({ ...x })));
      setDirty(false);
      toast(d.made + ' place(s) made, ' + d.placed + ' Prism Central(s) placed.');
    } catch (e) {
      toast(errorText(e));
    }
  };
  // CSV pasted: merged into the lists on the page, nothing saved until Save
  const read = () => {
    const rs = csv(paste.text);
    if (!rs.length) return toast('Paste the CSV text, with its first line of titles.');
    if (paste.kind === 'places') {
      const next = list.slice(),
        find = (path: string[]) => {
          let parent = '';
          for (const n of path) {
            const p = next.find((x: any) => (x.parent || '') === parent && x.name.toLowerCase() === n.toLowerCase());
            if (!p) return null;
            parent = p.id;
          }
          return parent;
        };
      let added = 0;
      for (const r of rs) {
        const kind = (r.kind || '').toLowerCase(),
          parentPath = (r.parent || '').split(/\s*[/›]\s*/).filter(Boolean),
          parent = parentPath.length ? find(parentPath) : '';
        if (!LABEL[kind] || !r.name) return toast('Each line needs kind (region, site, room, row or rack) and name.');
        if (parent === null) return toast(r.name + ': its parent ' + r.parent + ' is not on the page yet. Put the parents first.');
        if (next.some((x: any) => (x.parent || '') === parent && x.name.toLowerCase() === r.name.toLowerCase())) continue;
        const meta =
          kind === 'site'
            ? { type: (r.type || 'dc').toLowerCase(), city: r.city || '', metro: r.metro || '', provider: r.provider || '' }
            : kind === 'rack'
              ? { u: +r.units || 42 }
              : kind === 'region'
                ? { countries: (r.countries || '').split(/\s*;\s*/).filter(Boolean), owners: r.owners || '' }
                : {};
        next.push({ id: fresh(), kind, name: r.name, parent, meta });
        added++;
      }
      change(() => setList(next));
      toast(added + ' place(s) added to the page. Check them, then Save.');
    } else if (paste.kind === 'lines') {
      const named = (n: string) => ends.find((p: any) => p.name.toLowerCase() === String(n || '').toLowerCase() || pathOf(p.id).toLowerCase() === String(n || '').toLowerCase());
      const next = links.slice();
      for (const r of rs) {
        const a = named(r.from),
          b = named(r.to),
          kind = Object.keys(kinds).find((k) => k === (r.type || '').toLowerCase() || (kinds as any)[k].toLowerCase() === (r.type || '').toLowerCase());
        if (!a || !b) return toast('Line ' + r.from + ' to ' + r.to + ': each end is the name of a region or a site on the page.');
        if (!kind) return toast('Line ' + r.from + ' to ' + r.to + ': the type is one of ' + Object.values(kinds).join(', ') + '.');
        next.push({
          id: '',
          a: a.id,
          b: b.id,
          kind,
          provider: r.provider || '',
          bw: +r.mbps || 0,
          lat: r.ms === '' || r.ms === undefined ? null : +r.ms,
          use: null,
          pair: r.pair || '',
          aDev: '',
          bDev: '',
          note: r.note || '',
        });
      }
      change(() => setLinks(next));
      toast(rs.length + ' line(s) added to the page. Check them, then Save.');
    } else {
      const byName = new Map(elements.map((e: any) => [e.name.toLowerCase(), e])),
        racks = list.filter((p: any) => p.id && !String(p.id).startsWith('new:')),
        w = { ...where };
      for (const r of rs) {
        const e = byName.get((r.component || '').toLowerCase());
        if (!e) return toast((r.component || 'A line') + ': no component of that name.');
        const p = racks.find((x: any) => x.name.toLowerCase() === (r.place || '').toLowerCase() || pathOf(x.id).toLowerCase() === (r.place || '').toLowerCase());
        if (r.place && !p) return toast(e.name + ': the place ' + r.place + ' is not saved yet. Save the places first.');
        const t = (teams || []).find((x: any) => x.name.toLowerCase() === (r.team || '').toLowerCase());
        if (r.team && !t) return toast(e.name + ': no team named ' + r.team + '.');
        w[e.id] = { place: p ? p.id : '', u: r.u ? +r.u : null, uh: +r.height || 1, team: t ? t.id : '' };
      }
      setWhere(w);
      toast(rs.length + ' position(s) on the page. Check them, then Save the positions.');
    }
  };
  const exportAll = () => {
    download(
      'places.csv',
      toCsv(
        ['kind', 'name', 'parent', 'type', 'city', 'metro', 'provider', 'units', 'countries', 'owners'],
        rows.map(({ p }: { p: any }) => [
          p.kind,
          p.name,
          pathOf(p.parent),
          p.meta.type || '',
          p.meta.city || '',
          p.meta.metro || '',
          p.meta.provider || '',
          p.kind === 'rack' ? p.meta.u || 42 : '',
          (p.meta.countries || []).join(';'),
          p.meta.owners || '',
        ]),
      ),
    );
    download(
      'lines.csv',
      toCsv(
        ['from', 'to', 'type', 'provider', 'mbps', 'ms', 'pair', 'note'],
        links.map((x: any) => [pathOf(x.a), pathOf(x.b), x.kind, x.provider || '', x.bw || '', x.lat ?? '', x.pair || '', x.note || '']),
      ),
    );
    download(
      'positions.csv',
      toCsv(
        ['component', 'place', 'u', 'height', 'team'],
        elements.filter((e: any) => e.place || e.team).map((e: any) => [e.name, pathOf(e.place), e.u || '', e.uh || 1, (teams || []).find((t: any) => t.id === e.team)?.name || '']),
      ),
    );
  };
  // where components are: what the page holds, then what was changed on it
  const placeOptions = [
    <option key="" value="">
      Alien world (no place yet)
    </option>,
  ].concat(
    list
      .filter((p: any) => p.kind !== 'region' && !String(p.id).startsWith('new:'))
      .map((p: any) => (
        <option key={p.id} value={p.id}>
          {pathOf(p.id)}
        </option>
      )),
  );
  const siteOptions = [
    <option key="" value="">
      Alien world (no place yet)
    </option>,
  ].concat(
    list
      .filter((p: any) => ['site', 'room'].includes(p.kind) && !String(p.id).startsWith('new:'))
      .map((p: any) => (
        <option key={p.id} value={p.id}>
          {pathOf(p.id)}
        </option>
      )),
  );
  const cur = (e: any) => {
    const cvm = stands[e.id]?.as === 'node'; // on its node: a place it had before 2.5a goes away at the next save
    return { place: cvm ? '' : e.place || '', u: cvm ? null : (e.u ?? null), uh: e.uh || 1, team: e.team || '', ...(where[e.id] || {}) };
  };
  const setW = (e: any, patch: { u: number | null } | { uh: number } | { team: string }) => setWhere({ ...where, [e.id]: { ...cur(e), ...patch } });
  const changed = elements.filter((e: any) => where[e.id] && JSON.stringify(cur(e)) !== JSON.stringify({ place: e.place || '', u: e.u ?? null, uh: e.uh || 1, team: e.team || '' }));
  const savePositions = async () => {
    try {
      const d = await call('PUT', '/api/places/where', { rows: changed.map((e: any) => ({ id: e.id, ...cur(e), u: cur(e).u === '' ? null : cur(e).u })) });
      act && act.done(d);
      setWhere({});
      toast(d.moved + ' component(s) placed.');
    } catch (e) {
      toast(errorText(e));
    }
  };
  const shownEls = elements.filter((e: any) => !e.part && (!q || (e.name + ' ' + e.kind).toLowerCase().includes(q.toLowerCase()))).slice(0, 300);
  const th = (t: string, w: string) => (
    <th scope="col" style={{ width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.muted, borderBottom: '1px solid ' + C.line }}>
      {t}
    </th>
  );
  const td = (x: React.JSX.Element | (React.JSX.Element | null)[], o?: any) => <td style={{ padding: '6px 10px', borderBottom: '1px solid ' + C.line, verticalAlign: 'top', ...(o || {}) }}>{x}</td>;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 28, color: C.ink }}>
      {/* the tree and the place chosen */}
      <section aria-label="Places" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
          <h2 style={{ margin: 0, fontSize: 21, flex: '1 1 200px' }}>Regions, sites, rooms, rows and racks</h2>
          {btn('Add a region', () => add('region', ''))}
          {list.length ? null : btn('Make them from the Prism Central regions', fromPrism)}
        </div>
        {list.length ? (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 20, alignItems: 'flex-start' }}>
            <ul
              role="tree"
              aria-label="Places"
              style={{
                listStyle: 'none',
                margin: 0,
                padding: 8,
                border: '1px solid ' + C.line,
                borderRadius: 14,
                flex: '1 1 320px',
                maxHeight: 520,
                overflow: 'auto',
              }}
            >
              {rows.map(({ p, depth }: { p: any; depth: any }) => (
                <li key={p.id} role="treeitem" aria-selected={p.id === sel} aria-level={depth + 1}>
                  <button
                    type="button"
                    onClick={() => setSel(p.id)}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 8,
                      width: '100%',
                      minHeight: 40,
                      padding: '0 10px 0 ' + (10 + depth * 20) + 'px',
                      border: 0,
                      borderRadius: 10,
                      background: p.id === sel ? C.sel : 'transparent',
                      font: 'inherit',
                      textAlign: 'left',
                      cursor: 'pointer',
                      color: C.ink,
                    }}
                  >
                    <span style={{ fontSize: 12, color: C.muted, minWidth: 44 }}>{LABEL[p.kind]}</span>
                    <span style={{ fontWeight: p.id === sel ? 650 : 500 }}>{p.name}</span>
                    {p.kind === 'rack' ? <span style={{ marginLeft: 'auto', fontSize: 12, color: C.muted }}>{(p.meta.u || 42) + ' U'}</span> : null}
                  </button>
                </li>
              ))}
            </ul>
            {s ? (
              <div style={{ flex: '1 1 360px', display: 'flex', flexDirection: 'column', gap: 12, padding: 16, borderRadius: 14, background: C.soft }}>
                <h3 style={{ margin: 0, fontSize: 17 }}>{LABEL[s.kind] + ': ' + pathOf(s.id)}</h3>
                {field('Name', <input value={s.name} maxLength={80} onChange={(e) => put(s.id, { name: e.target.value })} style={input()} />)}
                {s.kind === 'region'
                  ? [
                      <div key={'c' + s.id} style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 0 }}>
                        <label htmlFor="pl-ctry" style={{ fontSize: 14, color: C.muted }}>
                          Countries
                        </label>
                        <Values
                          id="pl-ctry"
                          one="Country"
                          many="Countries"
                          add="Add a country"
                          list={s.meta.countries || []}
                          onList={(l: any) => put(s.id, { meta: { countries: l } })}
                          cut={COMMAS}
                          most={40}
                          plain
                          width={150}
                        />
                      </div>,
                      field('Business owners', <input key="o" value={s.meta.owners || ''} maxLength={200} onChange={(e) => put(s.id, { meta: { owners: e.target.value } })} style={input()} />),
                    ]
                  : null}
                {s.kind === 'site'
                  ? [
                      field(
                        'Type',
                        <select key="t" value={s.meta.type || 'dc'} onChange={(e) => put(s.id, { meta: { type: e.target.value } })} style={input()}>
                          {Object.entries(types as Record<string, string>).map(
                            ([k, v]) =>
                              (
                                <option key={k} value={k}>
                                  {v}
                                </option>
                              ) as any,
                          )}
                        </select>,
                      ),
                      field('City', <input key="ci" value={s.meta.city || ''} maxLength={80} onChange={(e) => put(s.id, { meta: { city: e.target.value } })} style={input()} />),
                      field(
                        'Metro group: sites close to each other share one name',
                        <input key="m" value={s.meta.metro || ''} maxLength={60} onChange={(e) => put(s.id, { meta: { metro: e.target.value } })} style={input()} />,
                      ),
                      field(
                        'Cloud provider and region, when it is a cloud',
                        <input key="p" value={s.meta.provider || ''} maxLength={80} onChange={(e) => put(s.id, { meta: { provider: e.target.value } })} style={input()} />,
                      ),
                    ]
                  : null}
                {s.kind === 'rack'
                  ? field(
                      'Height in units',
                      <input type="number" min={1} max={60} value={s.meta.u || 42} onChange={(e) => put(s.id, { meta: { u: +e.target.value } })} style={input({ width: 120 })} />,
                    )
                  : null}
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {(KIDS as any)[s.kind].map((k: any) => btn('Add a ' + k + ' in it', () => add(k, s.id), { small: true, key: k } as any))}
                  {btn('Up', () => move(s.id, -1), { small: true })}
                  {btn('Down', () => move(s.id, 1), { small: true })}
                  {btn('Remove', () => remove(s.id), { small: true })}
                </div>
              </div>
            ) : null}
          </div>
        ) : (
          <p style={{ margin: 0, color: C.muted, maxWidth: '75ch' }}>
            No place yet. Until there is one, the map draws a site for each region typed on a Prism Central (Components, Edit). Make them real with the button above, or add a region.
          </p>
        )}
      </section>
      {/* the lines */}
      <section aria-label="Lines" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
          <h2 style={{ margin: 0, fontSize: 21, flex: '1 1 200px' }}>Lines between regions and sites</h2>
          {btn(
            'Add a line',
            () =>
              ends.length >= 2 &&
              change(() =>
                setLinks(
                  links.concat({
                    id: '',
                    a: ends[0].id,
                    b: ends[1].id,
                    kind: 'dedicated',
                    provider: '',
                    bw: 1000,
                    lat: null,
                    use: null,
                    pair: '',
                    aDev: '',
                    bDev: '',
                    note: '',
                  }),
                ),
              ),
            { disabled: ends.length < 2 },
          )}
        </div>
        <p style={{ margin: 0, color: C.muted, maxWidth: '80ch' }}>
          Two lines with the same pair key back each other up: the map draws two lines. A line with no pair is drawn as a single path, with an amber mark.
        </p>
        {links.length ? (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', minWidth: 1100, borderCollapse: 'collapse' }}>
              <thead>
                <tr>
                  {th('From', '16%')}
                  {th('To', '16%')}
                  {th('Type', '13%')}
                  {th('Provider', '14%')}
                  {th('Mbit/s', '9%')}
                  {th('ms', '7%')}
                  {th('Use %', '7%')}
                  {th('Pair key', '10%')}
                  {th('', '8%')}
                </tr>
              </thead>
              <tbody>
                {links.map((x: any, i: number) => {
                  const setL = (patch: any) => change(() => setLinks(links.map((y: any, j: number) => (j === i ? { ...y, ...patch } : y))));
                  const pick = (k: string) => (
                    <select value={x[k]} onChange={(e) => setL({ [k]: e.target.value })} style={input({ width: '100%' })} aria-label={k === 'a' ? 'From' : 'To'}>
                      {ends.map((p: any) => (
                        <option key={p.id} value={p.id}>
                          {pathOf(p.id)}
                        </option>
                      ))}
                    </select>
                  );
                  return (
                    <tr key={i}>
                      {td(pick('a'))}
                      {td(pick('b'))}
                      {td(
                        <select value={x.kind} onChange={(e) => setL({ kind: e.target.value })} style={input({ width: '100%' })} aria-label="Type">
                          {Object.entries(kinds as Record<string, string>).map(
                            ([k, v]) =>
                              (
                                <option key={k} value={k}>
                                  {v}
                                </option>
                              ) as any,
                          )}
                        </select>,
                      )}
                      {td(<input value={x.provider || ''} onChange={(e) => setL({ provider: e.target.value })} style={input({ width: '100%' })} aria-label="Provider" />)}
                      {td(<input type="number" min={0} value={x.bw ?? ''} onChange={(e) => setL({ bw: e.target.value })} style={input({ width: '100%' })} aria-label="Bandwidth in Mbit/s" />)}
                      {td(<input type="number" min={0} step={0.1} value={x.lat ?? ''} onChange={(e) => setL({ lat: e.target.value })} style={input({ width: '100%' })} aria-label="Latency in ms" />)}
                      {td(<input type="number" min={0} max={100} value={x.use ?? ''} onChange={(e) => setL({ use: e.target.value })} style={input({ width: '100%' })} aria-label="Use in %" />)}
                      {td(<input value={x.pair || ''} onChange={(e) => setL({ pair: e.target.value })} style={input({ width: '100%' })} aria-label="Pair key" />)}
                      {td(btn('Remove', () => change(() => setLinks(links.filter((_: any, j: number) => j !== i))), { small: true }))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
      {/* save, or confirm */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', paddingTop: 12, borderTop: '1px solid ' + C.line }}>
        {btn('Save the places and lines', () => save(false), { primary: true, disabled: !dirty })}
        {dirty ? (
          <span role="status" style={{ color: C.muted }}>
            Not saved yet.
          </span>
        ) : null}
        {ask ? (
          <div
            role="alertdialog"
            aria-label="Confirm"
            style={{
              flexBasis: '100%',
              display: 'flex',
              flexWrap: 'wrap',
              gap: 10,
              alignItems: 'center',
              padding: 14,
              borderRadius: 12,
              background: '#ffe2a3',
              color: '#4a2f00',
            }}
          >
            <span style={{ flex: '1 1 380px' }}>{ask}</span>
            {btn('Take them out and save', () => save(true), { primary: true })}
            {btn('Cancel', () => setAsk(null))}
          </div>
        ) : null}
      </div>
      {/* CSV */}
      <section aria-label="CSV" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <h2 style={{ margin: 0, fontSize: 21 }}>From a CSV file</h2>
        <p style={{ margin: 0, color: C.muted, maxWidth: '85ch' }}>
          Paste the text of the file, first line the titles. Places: kind, name, parent (its path, such as EMEA/DC1), type, city, metro, provider, units, countries (separated by ;), owners. Lines:
          from, to, type, provider, mbps, ms, pair, note. Positions: component, place, u, height, team. What is read goes on the page first; nothing is saved until you save.
        </p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
          <select value={paste.kind} onChange={(e) => setPaste({ ...paste, kind: e.target.value })} style={input()} aria-label="What the CSV holds">
            <option value="places">Places</option>
            <option value="lines">Lines</option>
            <option value="positions">Positions of components</option>
          </select>
          {btn('Read it', read)}
          {btn('Download everything as CSV', exportAll)}
        </div>
        <textarea
          value={paste.text}
          onChange={(e) => setPaste({ ...paste, text: e.target.value })}
          rows={6}
          aria-label="CSV text"
          placeholder={'kind,name,parent,type,city,metro\nregion,EMEA,,,,\nsite,DC1,EMEA,dc,Paris,Paris metro'}
          style={{ font: '14px ' + MONO, padding: 10, borderRadius: 10, border: '1px solid #c9b3b0' }}
        />
      </section>
      {/* where components are */}
      <section aria-label="Where components are" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
          <h2 style={{ margin: 0, fontSize: 21, flex: '1 1 200px' }}>Where components are</h2>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a component" aria-label="Find a component" style={input({ width: 260 })} />
          {btn('Save the positions' + (changed.length ? ' (' + changed.length + ')' : ''), savePositions, { primary: true, disabled: !changed.length })}
        </div>
        <p style={{ margin: 0, color: C.muted, maxWidth: '85ch' }}>
          In a rack goes what is physical: nodes and hosts, switches, firewalls, storage, physical servers. A CVM is where its node is, and any other VM where its cluster is: you do not place them. A
          cluster goes in a site or a room, and its nodes in the racks. The team owns it: other teams see it locked on the map.
        </p>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', minWidth: 900, borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                {th('Component', '26%')}
                {th('Place', '34%')}
                {th('Lowest unit', '12%')}
                {th('Height', '10%')}
                {th('Team', '18%')}
              </tr>
            </thead>
            <tbody>
              {shownEls
                .flatMap((e: any) => [e].concat(elements.filter((x: any) => x.part === e.id)))
                .map((e: any) => {
                  const w = cur(e),
                    on = stands[e.id] || { as: 'device' },
                    host = on.id ? elements.find((x: any) => x.id === on.id) : null,
                    follows = on.as === 'node' || (on.as === 'vm' && e.kind !== 'Prism Central' && !w.place), // it is where its node or its cluster is
                    isRack = on.as === 'device' && by.get(w.place)?.kind === 'rack',
                    odd = on.as !== 'device' && ['rack', 'row'].includes(by.get(w.place)?.kind); // left there before 2.5a
                  return (
                    <tr key={e.id}>
                      <th scope="row" style={{ padding: '6px 10px', textAlign: 'left', fontWeight: 500, borderBottom: '1px solid ' + C.line, paddingLeft: e.part ? 30 : 10 }}>
                        {e.name}
                        <span style={{ display: 'block', fontSize: 13, color: C.muted, fontWeight: 400 }}>{e.kind}</span>
                      </th>
                      {td(
                        follows ? (
                          <span style={{ display: 'block', minHeight: 24 }}>
                            {'On '}
                            <strong style={{ fontWeight: 600 }}>{on.name}</strong>
                            {on.as === 'node' ? '' : ', its cluster'}
                            <span style={{ display: 'block', fontSize: 13, color: C.muted }}>
                              {(host && pathOf(cur(host).place || (host.part && elements.find((x: any) => x.id === host.part)?.place))) || 'not placed yet'}
                            </span>
                          </span>
                        ) : (
                          [
                            <select
                              key="s"
                              value={w.place}
                              onChange={(ev) => setW(e, { place: ev.target.value, u: by.get(ev.target.value)?.kind === 'rack' ? w.u : null } as any)}
                              style={input({ width: '100%' })}
                              aria-label={'Place of ' + e.name}
                            >
                              {on.as === 'device'
                                ? placeOptions
                                : siteOptions.concat(
                                    odd
                                      ? [
                                          <option key="odd" value={w.place}>
                                            {pathOf(w.place) + ': not for ' + (on.as === 'group' ? 'a cluster' : 'a VM')}
                                          </option>,
                                        ]
                                      : [],
                                  )}
                            </select>,
                            on.as === 'vm' ? (
                              <span key="n" style={{ display: 'block', fontSize: 13, color: C.muted }}>
                                {'A VM of ' + on.name}
                              </span>
                            ) : on.as === 'virtual' ? (
                              <span key="n" style={{ display: 'block', fontSize: 13, color: C.muted }}>
                                A virtual machine: a site or a room
                              </span>
                            ) : null,
                          ]
                        ),
                      )}
                      {td(
                        on.as !== 'device' ? (
                          <span aria-hidden style={{ color: C.muted }}>
                            –
                          </span>
                        ) : (
                          <input
                            type="number"
                            min={1}
                            max={60}
                            disabled={!isRack}
                            value={w.u ?? ''}
                            onChange={(ev) => setW(e, { u: ev.target.value === '' ? null : +ev.target.value })}
                            style={input({ width: '100%' })}
                            aria-label={'Lowest unit of ' + e.name}
                          />
                        ),
                      )}
                      {td(
                        on.as !== 'device' ? (
                          <span aria-hidden style={{ color: C.muted }}>
                            –
                          </span>
                        ) : (
                          <input
                            type="number"
                            min={1}
                            max={20}
                            disabled={!isRack}
                            value={w.uh || 1}
                            onChange={(ev) => setW(e, { uh: +ev.target.value || 1 })}
                            style={input({ width: '100%' })}
                            aria-label={'Height of ' + e.name}
                          />
                        ),
                      )}
                      {td(
                        <select value={w.team} onChange={(ev) => setW(e, { team: ev.target.value })} style={input({ width: '100%' })} aria-label={'Team of ' + e.name}>
                          {[
                            <option key="" value="">
                              No team
                            </option>,
                          ].concat(
                            (teams || []).map((t: any) => (
                              <option key={t.id} value={t.id}>
                                {t.name}
                              </option>
                            )),
                          )}
                        </select>,
                      )}
                    </tr>
                  );
                })}
            </tbody>
          </table>
        </div>
        {elements.filter((e: any) => !e.part).length > shownEls.length ? <p style={{ margin: 0, color: C.muted }}>The first 300 shown: find a component to see others.</p> : null}
      </section>
    </div>
  );
}
