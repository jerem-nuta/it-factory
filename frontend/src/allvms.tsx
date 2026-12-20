// 2.6a: Network, VMs, All clusters: every VM this person sees, 200 a page. The server searches, sorts and cuts (GET /api/vms):
// with 10,000 VMs the browser gets one page of them, never all.
import React from 'react';
import { call } from './core/api';
import { errorText } from './core/words';

const { useState, useEffect } = React;

interface Row {
  g: string;
  cl: string;
  clName: string;
  id: string;
  n: string;
  p: string;
  os: string;
  ips: string[];
  subs: string[];
  cpu: number;
  mem: number;
  o: string;
  pj: string;
}
interface Group {
  name: string;
  n: number;
  on: number;
  cidr: string;
}
interface Page {
  every: number;
  found: number;
  on: number;
  rows: number;
  page: number;
  pages: number;
  size: number;
  clusters: number;
  sources: string[];
  oldest: string;
  groups: Group[];
  vms: Row[];
}

const num = (n: number) => n.toLocaleString('en');
const vms = (n: number) => num(n) + (n === 1 ? ' VM' : ' VMs');
const POWER: Record<string, string> = { ON: 'On', OFF: 'Off' };
const BY: Record<string, string> = { subnet: 'subnet', system: 'system', project: 'project', owner: 'owner' };
const left = { textAlign: 'left' } as const;

// what is above the list: how many, on how many clusters, from where, and how old the oldest reading is
export function said(d: Page, q: string, moment: (iso: string) => string) {
  if (!d.every) return 'No VM was read yet. Set a Prism Central or a vCenter to be read (Components).';
  const from = d.sources.length === 1 ? d.sources[0] : num(d.sources.length) + ' Prism Centrals and vCenters';
  return (
    vms(d.every) +
    ' on ' +
    num(d.clusters) +
    (d.clusters === 1 ? ' cluster' : ' clusters') +
    '. Read from ' +
    from +
    ', the oldest reading ' +
    moment(d.oldest) +
    '.' +
    (q ? ' ' + num(d.found) + (d.found === 1 ? ' matches' : ' match') + ', ' + num(d.on) + ' powered on.' : ' ' + num(d.on) + ' powered on.')
  );
}

function Pager({ d, turn, busy, by }: { d: Page; turn: (page: number) => void; busy: boolean; by: string }) {
  const first = (d.page - 1) * d.size + 1,
    last = Math.min(d.rows, d.page * d.size);
  return (
    <div className="row wrap middle" style={{ gap: '8px 12px', padding: '10px 16px', background: '#f6f8fd', borderBottom: '1px solid #dce1ee' }}>
      <b className="w-650">{num(first) + ' to ' + num(last) + ' of ' + num(d.rows)}</b>
      <span className="fs-14 muted" style={{ marginRight: 'auto' }}>
        {by ? 'By ' + BY[by] + ', then by name' : 'Sorted by name'}
      </span>
      {d.pages > 1 ? (
        <>
          <button type="button" className="btn" disabled={busy || d.page <= 1} onClick={() => turn(d.page - 1)} style={{ textDecoration: 'none' }}>
            Previous
          </button>
          <span className="fs-15">{'Page ' + num(d.page) + ' of ' + num(d.pages)}</span>
          <button type="button" className="btn" disabled={busy || d.page >= d.pages} onClick={() => turn(d.page + 1)} style={{ textDecoration: 'none' }}>
            Next
          </button>
        </>
      ) : null}
    </div>
  );
}

export function AllVms({ q, by, open, size, moment }: { q: string; by: string; open: (cl: string, id: string) => void; size: (bytes: number) => string; moment: (iso: string) => string }) {
  const [ask, setAsk] = useState({ q, by, page: 1 }),
    [got, setGot] = useState<{ d: Page; q: string; by: string } | null>(null), // the last answer, with what it answers
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(true);
  // what is typed is looked for a quarter of a second after the last letter, from the first page
  useEffect(() => {
    const t = setTimeout(() => setAsk((x) => (x.q === q && x.by === by ? x : { q, by, page: 1 })), q === ask.q ? 0 : 250);
    return () => clearTimeout(t);
  }, [q, by]);
  useEffect(() => {
    let here = true;
    setBusy(true);
    call('GET', '/api/vms?q=' + encodeURIComponent(ask.q.trim()) + '&by=' + ask.by + '&page=' + ask.page).then(
      (x) => {
        if (!here) return; // an answer that comes after a newer question is left
        setGot({ d: x as Page, q: ask.q.trim(), by: ask.by });
        setErr('');
        setBusy(false);
      },
      (e) => {
        if (!here) return;
        setErr(errorText(e));
        setBusy(false);
      },
    );
    return () => {
      here = false;
    };
  }, [ask]);
  if (!got) return <p role={err ? 'alert' : 'status'}>{err || 'Reading the VMs of every cluster…'}</p>;
  const d = got.d;
  const turn = (page: number) => {
    setAsk({ ...ask, page });
    document.getElementById('all-vms')?.scrollIntoView({ block: 'start' });
  };
  const heads = new Map(d.groups.map((g) => [g.name, g])),
    cell = 'td break';
  return (
    <div id="all-vms" className="col gap-14 min-0">
      <p role="status" className="m-0 muted">
        {said(d, got.q, moment)}
      </p>
      {err ? (
        <p role="alert" className="m-0" style={{ color: '#8c0f16' }}>
          {err}
        </p>
      ) : null}
      {d.vms.length ? (
        <section aria-label="VMs of all clusters" aria-busy={busy} style={{ border: '1px solid #dce1ee', borderRadius: '14px', overflow: 'clip', background: '#ffffff' }}>
          <Pager d={d} turn={turn} busy={busy} by={got.by} />
          <div className="scroll-x">
            <table className="t left" style={{ width: '100%', minWidth: '1080px' }}>
              <thead>
                <tr>
                  {[
                    ['VM', 17],
                    ['Power', 7],
                    ['Cluster', 12],
                    ['Subnet', 17],
                    ['IP addresses', 13],
                    ['vCPU, memory', 12],
                    ['Owner', 12],
                    ['Project', 10],
                  ].map(([t, w]) => (
                    <th key={t} scope="col" className="th" style={{ width: w + '%' }}>
                      {t}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {d.vms.map((r, i) => {
                  const g = heads.get(r.g),
                    head = !!got.by && (i === 0 || d.vms[i - 1].g !== r.g) && g;
                  return (
                    <React.Fragment key={r.g + '|' + r.cl + '|' + r.id}>
                      {head ? (
                        <tr>
                          <th colSpan={8} scope="colgroup" style={{ ...left, padding: '10px 12px', background: '#f6f8fd', borderBottom: '1px solid #dce1ee' }}>
                            <span className="w-650">{head.name}</span>
                            <span className="fs-14 muted w-400">{'  ' + [head.cidr, vms(head.n), num(head.on) + ' on'].filter(Boolean).join(' · ')}</span>
                          </th>
                        </tr>
                      ) : null}
                      <tr>
                        <th scope="row" className="td w-600 break">
                          <button
                            type="button"
                            onClick={() => open(r.cl, r.id)}
                            className="accent left"
                            style={{ border: '0', background: 'transparent', padding: '0', textDecoration: 'underline', textUnderlineOffset: '3px' }}
                          >
                            {r.n}
                          </button>
                          {r.os ? (
                            <div className="w-400 muted" style={{ fontSize: '13px' }}>
                              {r.os}
                            </div>
                          ) : null}
                        </th>
                        <td className="td">{POWER[r.p] || (r.p ? r.p.charAt(0) + r.p.slice(1).toLowerCase() : 'Unknown')}</td>
                        <td className={cell}>{r.clName}</td>
                        <td className={cell}>{r.subs.join(', ') || '—'}</td>
                        <td className="mono fs-14 break" style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                          {r.ips.join(', ') || 'No address'}
                        </td>
                        <td className="td nowrap">{r.cpu + ' vCPU · ' + size(r.mem)}</td>
                        <td className={cell}>{r.o || '—'}</td>
                        <td className={cell}>{r.pj || '—'}</td>
                      </tr>
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
          {d.pages > 1 ? <Pager d={d} turn={turn} busy={busy} by={got.by} /> : null}
        </section>
      ) : d.every ? (
        <p className="m-0 muted">No VM matches this search.</p>
      ) : null}
    </div>
  );
}
