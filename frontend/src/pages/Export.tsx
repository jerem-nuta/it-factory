import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { allGroups, call, groupOpts, isLdap } from '../core/api';
import { elOf, needText } from '../core/comps';
import { cidrOf, gName, ip2n, isV4, split, usage } from '../core/nets';
import { Base } from '../core/page';
import { S, me, short, tagsOf, toast, uniq } from '../core/state';
import { workbook } from '../xlsx';
import type { Subnet } from '../core/answers';
import type { ExportPeoplePeople } from '../core/answers';

export interface ExportState {
  inc: { sub: boolean; ip: boolean; env: boolean; app: boolean; usr: boolean };
  groups: string[];
  view: string;
  add: any;
  aq: string;
  people: ExportPeoplePeople[];
  busy: boolean;
  problem: string;
  sort: any;
  fq: any;
}

// ---------- export
export const XNAME = 'it-factory-export.xlsx';

export const envText = (x: Subnet) => {
  const c = cidrOf(x.cidr),
    own = S.servers.filter((v) => split(v.ip).some((k) => isV4(k) && ip2n(k) >= c!.lo && ip2n(k) <= c!.hi)).map((v) => v.env);
  return S.envNames.filter((e) => (x.envs || []).includes(e) || own.includes(e));
};

export const vlanOf = (x: Subnet) => (x.vlan ? Number(x.vlan) : '');

export function exportSheets(inc: { sub: boolean; ip: boolean; env: boolean; app: boolean; usr: boolean }, groups: string[], people: any[] = []) {
  const out = [],
    col = (h_: string, w: number) => ({ h: h_, w }),
    rg = (x: Subnet, t: string) =>
      x.ranges
        .filter((r) => r.type === t)
        .map((r) => r.from + ' to ' + r.to + (t === 'ipam' ? ', ' + (elOf(r.el)?.name || 'no cluster') : r.note ? ', ' + r.note : ''))
        .join('\n');
  const subs = S.subnets.slice().sort((p, q) => cidrOf(p.cidr)!.lo - cidrOf(q.cidr)!.lo),
    subOf = (ip: string) => subs.filter((x) => isV4(ip) && ip2n(ip) >= cidrOf(x.cidr)!.lo && ip2n(ip) <= cidrOf(x.cidr)!.hi);
  if (inc.sub)
    out.push({
      id: 'sub',
      name: 'Subnets and VLANs',
      table: 'Subnets',
      cols: [
        col('Subnet', 18),
        col('CIDR', 18),
        col('VLAN', 8),
        col('Gateway', 15),
        col('Environments', 20),
        col('Clusters and applications', 26),
        col('For', 22),
        col('Reserved', 34),
        col('DHCP', 30),
        col('IPAM', 36),
        col('Usable addresses', 19),
        col('Taken', 10),
        col('Free', 10),
      ],
      rows: subs.map((x) => {
        const k = usage(x),
          c = cidrOf(x.cidr);
        return [
          x.name,
          x.cidr,
          vlanOf(x),
          x.gw,
          envText(x).join(', '),
          x.els
            .map(elOf)
            .filter(Boolean)
            .map((e) => e!.name)
            .join(', '),
          x.who === 'all' ? 'Everyone' : x.who === 'user' ? x.user : x.groups.map(gName).join(', ') || 'Admins only',
          rg(x, 'reserved'),
          rg(x, 'dhcp'),
          rg(x, 'ipam'),
          c!.size - 2,
          x.ips.length,
          k.free,
        ];
      }),
    });
  if (inc.ip)
    out.push({
      id: 'ip',
      name: 'IP addresses',
      table: 'IPAddresses',
      cols: [col('IP address', 16), col('Subnet', 18), col('VLAN', 8), col('FQDN', 34), col('Hostname', 18), col('Function', 26), col('Taken by', 20)],
      rows: subs.flatMap((x) =>
        x.ips
          .slice()
          .sort((p, q) => ip2n(p.ip) - ip2n(q.ip))
          .map((i) => [i.ip, x.name, vlanOf(x), i.fqdn, i.host, i.fn, short(i.owner)]),
      ),
    });
  if (inc.env)
    out.push({
      id: 'env',
      name: 'Environments',
      table: 'Environments',
      cols: [col('Environment', 15), col('Server', 34), col('IP address', 16), col('Subnet', 18), col('VLAN', 8), col('Categories', 24)],
      rows: S.envNames.flatMap((e) =>
        S.servers
          .filter((v) => v.env === e)
          .sort((p, q) => p.f.localeCompare(q.f))
          .map((v) => {
            const x = subOf(split(v.ip)[0] || '')[0];
            return [v.env, v.f, v.ip, x ? x.name : '', x ? vlanOf(x) : '', v.cats.join(', ')];
          }),
      ),
    });
  if (inc.app)
    out.push({
      id: 'app',
      name: 'Applications',
      table: 'Applications',
      cols: [
        col('Name', 22),
        col('Type', 18),
        col('Categories', 18),
        col('Subnets', 30),
        col('VLANs', 16),
        col('Environments', 24),
        col('FQDN', 34),
        col('IP addresses', 18),
        col('Depends on', 30),
        col('Used by', 30),
      ],
      rows: S.elements
        .slice()
        .sort((p, q) => p.name.localeCompare(q.name))
        .map((e) => {
          const x = subs.filter((k) => k.els.includes(e.id));
          return [
            e.name,
            e.kind,
            tagsOf(e).join(', '),
            x.map((k) => k.name + ', ' + k.cidr).join('\n'),
            uniq(x.map((k) => k.vlan).filter(Boolean))
              .sort((p, q) => (p as any) - (q as any))
              .join(', '),
            uniq((e.env ? [e.env] : []).concat(x.flatMap(envText))).join(', '),
            e.fqdns.join('\n'),
            e.ips.join('\n'),
            needText(e),
            S.elements
              .filter((o) => o.deps.some((z) => z.id === e.id))
              .map((o) => o.name)
              .concat(e.all ? 'everything' : [])
              .join(', '),
          ];
        }),
    });
  if (inc.usr) {
    const dn = (id: string) => (S.dirs.find((d) => d.id === id) || { name: '' }).name,
      us = people,
      sam = (u: any) => u.sam;
    out.push({
      id: 'usr',
      name: 'Users',
      table: 'Users',
      cols: [col('Name', 26), col('Login', 36), col('sAMAccountName', 20), col('Status', 18), col('Directory', 22), col('Group membership', 34)],
      rows: us
        .slice()
        .sort((p, q) => p.name.localeCompare(q.name))
        .map((u) => [u.name, u.login, sam(u), u.status, dn(u.dir), u.groups.join('\n')]),
    });
    out.push({
      id: 'mem',
      name: 'Group members',
      table: 'GroupMembers',
      cols: [col('Group', 26), col('Directory', 22), col('Name', 26), col('Login', 36), col('sAMAccountName', 20), col('Status', 18)],
      rows: groups.flatMap((g) => {
        const [id, n] = g.split('|');
        return us.filter((u) => u.dir === id && u.of.includes(n)).map((u) => [n, dn(id), u.name, u.login, sam(u), u.status]);
      }),
    });
  }
  return out;
}

export class Export extends Base<ExportState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: ExportState = {
    inc: { sub: true, ip: false, env: true, app: true, usr: true },
    groups: Object.keys(S.map).filter((k) => S.dirs.some((d) => d.on && isLdap(d) && k.startsWith(d.id + '|'))),
    view: 'sub',
    add: null,
    aq: '',
    people: [],
    busy: false,
    problem: '',
    sort: {},
    fq: {},
  };
  componentDidMount() {
    allGroups();
    this.people(this.state.groups);
  }
  async people(groups: string[]) {
    const g = groups.join('\n');
    (this as any).want = g;
    if (!g) return this.setState({ people: [], busy: false, problem: '' });
    this.setState({ busy: true });
    try {
      const d = await call('GET', `/api/export/people?g=${encodeURIComponent(g)}`);
      if ((this as any).want === g) this.setState({ people: d.people, busy: false, problem: d.problems.join(' ') });
    } catch (e) {
      if ((this as any).want === g) this.setState({ people: [], busy: false, problem: errorText(e) });
    }
  }
  renderVals() {
    const s = this.state,
      listable = S.dirs.filter((d) => d.on && isLdap(d)),
      groups = s.groups.filter((g) => listable.some((d) => g.startsWith(d.id + '|'))),
      all = exportSheets(s.inc, groups, s.people);
    // Each table sorted by the column you click, and filtered: only the rows that match are shown, downloaded and copied
    const first = (v: any) => String(v).split('\n')[0].trim(),
      blank = (v: any) => v === '' || v === null || v === undefined;
    const cmp = (a: any, b: any) => {
      if (blank(a) || blank(b)) return blank(a) ? (blank(b) ? 0 : 1) : -1;
      const x = first(a),
        y = first(b);
      if (isV4(x) && isV4(y)) return ip2n(x) - ip2n(y);
      return x.localeCompare(y, undefined, { numeric: true, sensitivity: 'base' });
    };
    const filt = (sh: any) => {
      const f = s.fq[sh.id] || {},
        q = (f.text || '').trim().toLowerCase(),
        col = f.col === undefined ? -1 : f.col;
      return { q, col };
    };
    const shown = (sh: any) => {
      const { q, col } = filt(sh),
        so = s.sort[sh.id];
      let rows = sh.rows.filter((r: any) => !q || (col < 0 ? r : [r[col]]).some((v: any) => String(v).toLowerCase().includes(q)));
      if (so) {
        rows = rows.slice().sort((a: any, b: any) => {
          const d = cmp(a[so.k], b[so.k]);
          return blank(a[so.k]) || blank(b[so.k]) ? d : so.asc ? d : -d;
        });
      }
      return rows;
    };
    const sheets = all.map((sh) => ({ ...sh, rows: shown(sh), total: sh.rows.length })),
      cur = sheets.find((x) => x.id === s.view) || sheets[0];
    const setF = (o: { text?: string; col?: number }) => cur && this.setState({ fq: { ...s.fq, [cur.id]: { ...(s.fq[cur.id] || {}), ...o } } }),
      cf = cur ? filt(cur) : { q: '', col: -1 },
      so = cur ? s.sort[cur.id] : null;
    const filtered = sheets.filter((x) => filt(x).q);
    const flip = (k: string) => () => this.setState({ inc: { ...s.inc, [k]: !(s.inc as any)[k] } });
    return {
      iSub: s.inc.sub,
      iIp: s.inc.ip,
      iEnv: s.inc.env,
      iApp: s.inc.app,
      iUsr: s.inc.usr,
      oSub: flip('sub'),
      oIp: flip('ip'),
      oEnv: flip('env'),
      oApp: flip('app'),
      oUsr: flip('usr'),
      groups: groups.map((g) => ({
        name: gName(g),
        label: 'Remove group ' + gName(g),
        remove: () => {
          const n = s.groups.filter((z) => z !== g);
          this.setState({ groups: n });
          this.people(n);
        },
      })),
      cg: this.combo(
        'cg',
        groupOpts().filter((g) => listable.some((d) => g.id.startsWith(d.id + '|')) && !groups.includes(g.id)),
        (id) => {
          const n = s.groups.concat(id);
          this.setState({ groups: n, view: 'usr' });
          this.people(n);
        },
      ),
      busy: s.busy && s.inc.usr,
      gErr: !s.inc.usr ? '' : !groups.length ? (listable.length ? 'Add at least one group.' : 'Add a directory first, or leave people out.') : s.problem,
      has: sheets.length > 0,
      cant: !sheets.length || (s.inc.usr && (!groups.length || s.busy || !!s.problem)),
      views: sheets.map((x) => ({
        name: x.name + (filt(x).q ? ' (' + x.rows.length + ' of ' + x.total + ')' : ''),
        on: x === cur,
        bg: x === cur ? '#ffffff' : 'transparent',
        fw: x === cur ? 600 : 500,
        pick: () => this.setState({ view: x.id }),
      })),
      cols: cur
        ? cur.cols.map((c, k) => ({
            ...c,
            sort: so && so.k === k ? (so.asc ? 'ascending' : 'descending') : 'none',
            mark: so && so.k === k ? (so.asc ? ' ▲' : ' ▼') : '',
            al: 'Sort by ' + c.h,
            pick: () => this.setState({ sort: { ...s.sort, [cur.id]: !so || so.k !== k ? { k, asc: true } : so.asc ? { k, asc: false } : null } }),
          }))
        : [],
      fText: cur ? s.fq[cur.id]?.text || '' : '',
      onF: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => setF({ text: e.target.value.slice(0, 80) }),
      fCol: String(cf.col),
      onFCol: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => setF({ col: +e.target.value }),
      fCols: [{ v: '-1', t: 'Any column' }].concat(cur ? cur.cols.map((c, k) => ({ v: String(k), t: c.h })) : []),
      fClear: () => setF({ text: '' }),
      hasF: !!cf.q,
      fState: !cur
        ? ''
        : (cf.q ? cur.rows.length + ' of ' + cur.total + ' rows match. Only these are downloaded and copied.' : cur.total + ' rows.') +
          (so ? ' Sorted by ' + cur.cols[so.k].h + (so.asc ? ', A to Z.' : ', Z to A.') : ' Click a column title to sort by it.'),
      minw: cur ? Math.min(1700, cur.cols.reduce((t, c) => t + c.w, 0) * 7) + 'px' : '0',
      rows: cur ? cur.rows.map((r: any) => ({ cells: r.map((c: any) => (c === '' ? ' ' : c)) })) : [],
      empty: !!cur && !cur.rows.length,
      dl: () => {
        const now = new Date(),
          about = {
            id: 'about',
            name: 'About',
            table: 'About',
            cols: [
              { h: 'About this file', w: 28 },
              { h: 'Value', w: 60 },
            ],
            rows: [
              ['Created', now.toLocaleString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' })],
              ['Created by', me()],
              ['Source', S.app + ', ' + location.host],
              ...(s.inc.usr ? [['Groups', groups.map((g) => gName(g) + ', ' + S.dirs.find((d) => g.startsWith(d.id + '|'))?.name).join('\n')]] : []),
              ...sheets.map((x) => ['Rows in ' + x.name, x.rows.length + (filt(x).q ? ' of ' + x.total : '')]),
              ...filtered.map((x) => ['Filter on ' + x.name, '"' + s.fq[x.id]?.text.trim() + '"' + (filt(x).col >= 0 ? ' in ' + x.cols[filt(x).col].h : ' in any column')]),
              ...sheets.filter((x) => s.sort[x.id]).map((x) => ['Sorted ' + x.name, 'by ' + x.cols[s.sort[x.id].k].h + (s.sort[x.id].asc ? ', A to Z' : ', Z to A')]),
            ],
          };
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([workbook(sheets.concat(about as any), S.app)], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
        a.download = XNAME;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 4000);
        toast(XNAME + ' downloaded');
        call('POST', '/api/export/done').catch(() => {});
      },
      copy: () => {
        const esc = (t: string) => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\n/g, '<br>'),
          html =
            '<table><thead><tr>' +
            cur.cols.map((c) => '<th>' + esc(c.h) + '</th>').join('') +
            '</tr></thead><tbody>' +
            cur.rows.map((r: any) => '<tr>' + r.map((c: any) => '<td>' + esc(c) + '</td>').join('') + '</tr>').join('') +
            '</tbody></table>',
          plain = [cur.cols.map((c) => c.h)]
            .concat(cur.rows)
            .map((r) => r.map((c) => String(c).replace(/[\t\n]+/g, ', ')).join('\t'))
            .join('\n'),
          ok = () => toast(cur.name + ' copied. Paste it into your page.');
        const old = () => {
          const d = document.createElement('div');
          d.innerHTML = html;
          d.style.position = 'fixed';
          d.style.left = '-9999px';
          document.body.appendChild(d);
          const r = document.createRange();
          r.selectNodeContents(d);
          const g = getSelection();
          g!.removeAllRanges();
          g!.addRange(r);
          let done = false;
          try {
            done = document.execCommand('copy');
          } catch (e) {}
          g!.removeAllRanges();
          d.remove();
          done ? ok() : toast('Your browser blocked copying');
        };
        if (navigator.clipboard && window.ClipboardItem)
          navigator.clipboard.write([new ClipboardItem({ 'text/html': new Blob([html], { type: 'text/html' }), 'text/plain': new Blob([plain], { type: 'text/plain' }) })]).then(ok, old);
        else old();
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Export['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Export" banner v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">Export</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            An up-to-date copy for Excel or Confluence. Passwords, keys and service accounts are never included.
          </p>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          <section className="col gap-16 min-0">
            <h2 className="h2">What to include</h2>
            <div className="col gap-6">
              <label htmlFor="i1" className="option">
                <input id="i1" type="checkbox" checked={v.iSub} onChange={v.oSub} className="check" />
                Subnets and VLANs
              </label>
              <label htmlFor="i2" className="option">
                <input id="i2" type="checkbox" checked={v.iIp} onChange={v.oIp} className="check" />
                IP addresses
              </label>
              <label htmlFor="i3" className="option">
                <input id="i3" type="checkbox" checked={v.iEnv} onChange={v.oEnv} className="check" />
                Environments
              </label>
              <label htmlFor="i4" className="option">
                <input id="i4" type="checkbox" checked={v.iApp} onChange={v.oApp} className="check" />
                Applications and clusters
              </label>
              <label htmlFor="i5" className="option">
                <input id="i5" type="checkbox" checked={v.iUsr} onChange={v.oUsr} className="check" />
                Users and groups
              </label>
            </div>
            {v.iUsr ? (
              <div className="col gap-8">
                <span className="w-500">Users from these groups</span>
                <div className="row wrap gap-8">
                  {v.groups?.map((x, i) => (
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
                {v.busy ? <p className="m-0 muted">Reading the directory</p> : null}
                {v.gErr ? (
                  <p role="alert" className="m-0 bad fs-15">
                    {v.gErr}
                  </p>
                ) : null}
              </div>
            ) : null}
          </section>
          <section className="col gap-16 min-0">
            <h2 className="h2">To refresh it later</h2>
            <div>
              <div className="w-500">Excel</div>
              <p className="m-0 muted">Download again with the same boxes ticked, then replace the old file. Its name and columns never change.</p>
            </div>
            <div>
              <div className="w-500">Confluence</div>
              <p className="m-0 muted">Attach the new file to the same page. It becomes a new version of the old one.</p>
            </div>
          </section>
        </div>
        <div className="row wrap gap-8">
          <button type="button" onClick={v.dl} disabled={v.cant} className="btn dark" style={{ textDecoration: 'none' }}>
            <Icon name="download" />
            Download for Excel
          </button>
          <button type="button" onClick={v.copy} disabled={v.cant} className="btn" style={{ textDecoration: 'none' }}>
            Copy this table for Confluence
          </button>
        </div>
        {v.has ? (
          <section className="col gap-14 min-0">
            <h2 className="h2">Preview</h2>
            <div role="group" aria-label="Table" className="row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#f8f0ef', alignSelf: 'flex-start' }}>
              {v.views?.map((e, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={e?.pick}
                  aria-pressed={e?.on}
                  style={{ minHeight: '44px', padding: '0 16px', border: '0', borderRadius: '10px', color: '#2a1210', background: e?.bg, fontWeight: e?.fw }}
                >
                  {e?.name}
                </button>
              ))}
            </div>
            <div role="search" className="row wrap middle gap-10">
              <label htmlFor="ex-q" className="w-500">
                Show only the rows with
              </label>
              <input
                id="ex-q"
                type="search"
                value={v.fText}
                onChange={v.onF}
                placeholder="VLAN 114, 10.68.6, anna…"
                className="border-box same-font ink"
                style={{ flex: '0 1 280px', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
              />
              <label htmlFor="ex-c" className="w-500">
                in
              </label>
              <select
                id="ex-c"
                value={v.fCol}
                onChange={v.onFCol}
                className="border-box same-font ink"
                style={{ flex: '0 1 220px', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #a0827f', borderRadius: '12px' }}
              >
                {v.fCols?.map((o, i) => (
                  <option key={i} value={o?.v}>
                    {o?.t}
                  </option>
                ))}
              </select>
              {v.hasF ? (
                <button
                  type="button"
                  onClick={v.fClear}
                  className="w-600 ink"
                  style={{ minHeight: '46px', padding: '0 16px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Show every row
                </button>
              ) : null}
            </div>
            <p role="status" className="m-0 fs-15 muted">
              {v.fState}
            </p>
            <div className="scroll-x">
              <table className="t" style={{ width: '100%', minWidth: v.minw, textAlign: 'left' }}>
                <thead>
                  <tr>
                    {v.cols?.map((c, i) => (
                      <th
                        key={i}
                        scope="col"
                        aria-sort={c?.sort as React.AriaAttributes['aria-sort']}
                        className="w-500 fs-14 muted nowrap"
                        style={{ padding: '4px 8px', borderBottom: '1px solid #ecd9d7' }}
                      >
                        <button type="button" onClick={c?.pick} aria-label={c?.al} className="w-600 ink" style={{ minHeight: '36px', padding: '0 4px', border: '0', background: 'transparent' }}>
                          {c?.h}
                          {c?.mark}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {v.rows?.map((r: any, i: number) => (
                    <tr key={i}>
                      {r?.cells?.map((c: any, i: number) => (
                        <td key={i} className="fs-14 v-top pre-line" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                          {c}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {v.empty ? <p className="m-0 muted">Nothing to show yet.</p> : null}
          </section>
        ) : null}
      </div>
    </Shell>
  );
}
