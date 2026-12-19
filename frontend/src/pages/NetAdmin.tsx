import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call, load } from '../core/api';
import { elOf } from '../core/comps';
import { agoText, dateText } from '../core/dates';
import { cidrOf, freeInfo } from '../core/nets';
import { Base } from '../core/page';
import { S, nOf, readOnly, roToast, set, toast } from '../core/state';
import { whoText } from '../core/teams';
import type { StateAutoscan, Subnet } from '../core/answers';

export interface NetAdminA4 {
  on: boolean;
  every: string | number;
  at: string;
  which: string;
  ids: string[];
  report: boolean;
  last: string;
  next: string;
}
export interface NetAdminState {
  a: null | NetAdminA4;
  q: string;
  on: any;
  idle: any[];
  onlyIdle: boolean;
}

export interface NetAdminA3 {
  on: boolean;
  every: string | number;
  at: string;
  which: string;
  ids: string[];
  report: boolean;
  last: string;
  next: string;
}

export interface NetAdminA2 {
  on: boolean;
  every: string | number;
  at: string;
  which: string;
  ids: string[];
  report: boolean;
  last: string;
  next: string;
}

export interface NetAdminA {
  on: boolean;
  every: string | number;
  at: string;
  which: string;
  ids: string[];
  report: boolean;
  last: string;
  next: string;
}

export const usedText = (x: Subnet) =>
  x.els
    .map(elOf)
    .filter(Boolean)
    .map((e) => e!.name)
    .join(', ') || 'Nothing yet';

// ---------- scans of every subnet, now or by themselves every few hours
export const AUTO0 = { on: false, every: 6, at: '02', which: 'all', ids: [], report: true, last: '', next: '' };

export const AUTO = () => S.autoscan || AUTO0;

export const scannable = (x: Subnet) => cidrOf(x.cidr) && cidrOf(x.cidr)!.size <= 1024;

export const whenText = (d: Date) =>
  (d.toDateString() === new Date().toDateString() ? 'today ' : 'on ' + dateText(d.getTime()) + ' ') + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');

export let ALL = null;
// "Scan all": the subnets queued on the server and their progress
export async function scanAll() {
  let d;
  try {
    d = await call('POST', '/api/scans');
  } catch (e) {
    return toast(errorText(e));
  }
  ALL = { ids: d.ids, jobs: {} } as any;
  set({});
  toast('Scan of ' + nOf(d.ids.length, 'subnet', 'subnets') + ' started');
  const tm = setInterval(async () => {
    try {
      (ALL! as any).jobs = (await call('GET', '/api/scans')).jobs;
    } catch (e) {
      clearInterval(tm);
      ALL = null;
      return set({});
    }
    if ((ALL! as any).ids.some((i: any) => (ALL! as any).jobs[i] && (ALL! as any).jobs[i].running)) return set({});
    clearInterval(tm);
    const f = (ALL! as any).ids.reduce((n: any, i: any) => n + ((ALL! as any).jobs[i]?.found || 0), 0),
      n = (ALL! as any).ids.length;
    ALL = null;
    await load();
    toast(nOf(n, 'subnet', 'subnets') + ' scanned: ' + nOf(f, 'address answers', 'addresses answer'));
  }, 1000);
}

export class NetAdmin extends Base<NetAdminState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: NetAdminState = { a: null, q: '', on: {}, idle: [], onlyIdle: false };
  componentDidMount() {
    super.componentDidMount && super.componentDidMount();
    // 2.5d: what nothing uses is marked, from the last readings
    call('GET', '/api/itops/unused')
      .then((d) => this.setState({ idle: d.nets }))
      .catch(() => null);
  }
  renderVals() {
    const s = this.state,
      a = s.a || AUTO(),
      up = (o: { on?: boolean; every?: string; at?: string; which?: string; ids?: string[]; report?: boolean }) => this.setState({ a: { ...a, ...o } }),
      ok = S.subnets.filter(scannable),
      big = S.subnets.filter((x) => !scannable(x));
    const busy = !!ALL,
      js = busy ? (ALL! as any).ids.map((i: any) => (ALL! as any).jobs[i]).filter(Boolean) : [],
      done = js.filter((j: any) => !j.running).length,
      cur = busy ? S.subnets.find((k) => (ALL! as any).jobs[k.id] && (ALL! as any).jobs[k.id].running) : null;
    const pct = busy ? Math.round((js.reduce((n: any, j: any) => n + (j.total ? j.done / j.total : 1), 0) / (ALL! as any).ids.length) * 100) : 0;
    const chosen = a.which === 'all' ? ok : ok.filter((x) => a.ids.includes(x.id)),
      every = Math.max(1, Math.min(168, +a.every || 0));
    const err = a.on && !(+a.every >= 1 && +a.every <= 168) ? 'Every: a number of hours from 1 to 168.' : a.on && !chosen.length ? 'Tick at least one subnet.' : '';
    const next = (() => {
      const d = new Date();
      d.setMinutes(0, 0, 0);
      const base = new Date(d);
      base.setHours(+a.at);
      while (base > d) base.setTime(base.getTime() - every * 36e5);
      while (base <= new Date()) base.setTime(base.getTime() + every * 36e5);
      return base;
    })();
    const keys = ['on', 'every', 'at', 'which', 'ids', 'report'],
      pick = (o: StateAutoscan) => JSON.stringify(keys.map((k) => (k === 'every' ? String(o[k]) : (o as any)[k]))),
      changed = pick(a as any) !== pick(AUTO());
    const nFree = S.subnets.filter((x) => x.free).length;
    const w = s.q.trim().toLowerCase(),
      shown = S.subnets.filter((x) => (!s.onlyIdle || s.idle.includes(x.id)) && (!w || [x.name, x.cidr, 'vlan ' + x.vlan, x.gw].join(' ').toLowerCase().includes(w))),
      ticked = S.subnets.filter((x) => s.on[x.id]);
    return {
      // 2.5d (Jerem, 18 December 19:32): tick one or more, Delete, and choose where: IT Factory, and each cluster of each Prism Central
      any: S.subnets.length > 0,
      q: s.q,
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ q: e.target.value }),
      idleN: S.subnets.filter((x) => s.idle.includes(x.id)).length,
      onlyIdle: s.onlyIdle,
      onIdle: () => this.setState({ onlyIdle: !s.onlyIdle }),
      nothing: S.subnets.length > 0 && !shown.length,
      every_: shown.length > 0 && shown.every((x) => s.on[x.id]),
      tickAll: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ on: { ...s.on, ...Object.fromEntries(shown.map((x) => [x.id, e.target.checked])) } }),
      noTick: !ticked.length,
      delWord: ticked.length > 1 ? 'Delete ' + ticked.length + ' subnets' : 'Delete',
      remove: () => {
        location.hash = 'Operations/nets/' + ticked.map((x) => x.id).join(',');
      },
      freeCount: nFree ? ' (' + nFree + ')' : '',
      add: () => {
        S.netEdit = null;
      },
      none: S.subnets.length === 0,
      rows: shown.map((x) => {
        const j: any = busy && (ALL! as any).jobs[x.id];
        return {
          ...x,
          ...freeInfo(x),
          on: !!s.on[x.id],
          tick: () => this.setState({ on: { ...s.on, [x.id]: !s.on[x.id] } }),
          tl: 'Tick ' + x.name,
          vl: x.vlan ? 'VLAN ' + x.vlan : '',
          idle: s.idle.includes(x.id),
          used: usedText(x),
          who: whoText(x) + (x.who !== 'all' && x.right === 'manage' ? ', full control' : ''),
          el: 'Edit ' + x.name,
          ol: 'Addresses in ' + x.name,
          edit: () => {
            S.netEdit = x.id;
          },
          open: () => {
            S.netOpen = x.id;
            S.netIp = '';
          },
          scanned:
            j && j.running
              ? 'Scanning, ' + Math.round((j.done / Math.max(1, j.total)) * 100) + '%'
              : !scannable(x)
                ? 'Too large to scan'
                : x.scan
                  ? 'Scanned ' + agoText(x.scan.at).toLowerCase() + (x.scan.by === 'Automatic scan' ? ', automatically' : '')
                  : 'Never scanned',
        };
      }),
      scanAll: () => (readOnly() ? roToast() : ok.length ? scanAll() : toast('No subnet to scan')),
      scanBusy: busy,
      scanAllLabel: busy ? 'Scanning…' : 'Scan all the subnets now',
      scanState: busy
        ? nOf(done, 'subnet', 'subnets') + ' of ' + (ALL! as any).ids.length + ' done' + (cur ? ', now ' + cur.name + ' ' + cur.cidr : '') + '. You can leave this page: the scan goes on.'
        : nOf(ok.length, 'subnet', 'subnets') + ' can be scanned, one after another. Each takes from a few seconds to a few minutes.',
      scanPct: pct + '%',
      tooBig: big.length ? 'Not scanned, larger than /22: ' + big.map((x) => x.name + ' ' + x.cidr).join(', ') + '.' : '',
      autoOn: a.on,
      onAuto: () => up({ on: !a.on }),
      every: String(a.every),
      onEvery: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => up({ every: e.target.value.replace(/\D/g, '').slice(0, 3) }),
      at: a.at,
      onAt: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => up({ at: e.target.value }),
      atOpts: Array.from({ length: 24 }, (_, h) => ({ v: String(h).padStart(2, '0'), t: String(h).padStart(2, '0') + ':00' })),
      whichAll: a.which === 'all',
      whichSome: a.which === 'some',
      onAll: () => up({ which: 'all' }),
      onSome: () => up({ which: 'some' }),
      picks: S.subnets.map((x) => ({
        id: 'na-s-' + x.id,
        name: x.name,
        cidr: x.cidr + (scannable(x) ? '' : ', too large'),
        on: a.ids.includes(x.id) && scannable(x),
        off: !scannable(x),
        toggle: () => up({ ids: a.ids.includes(x.id) ? a.ids.filter((i) => i !== x.id) : a.ids.concat(x.id) }),
      })),
      report: a.report,
      onReport: () => up({ report: !a.report }),
      nextText: err
        ? ''
        : 'Next automatic scan: ' +
          whenText(next) +
          ', ' +
          nOf(chosen.length, 'subnet', 'subnets') +
          ', then every ' +
          nOf(every, 'hour', 'hours') +
          '. Two scans of the same subnet never run at the same time.',
      autoErr: err,
      cantSaveAuto: !!err || !changed,
      saveAuto: async () => {
        if (readOnly()) return roToast();
        if (err) return;
        const r = await act(
          'PUT',
          '/api/autoscan',
          { on: a.on, every, at: a.at, which: a.which, ids: a.ids.filter((i) => ok.some((x) => x.id === i)), report: a.report },
          a.on ? 'Automatic scans saved: every ' + nOf(every, 'hour', 'hours') : 'Automatic scans turned off',
        );
        if (r) this.setState({ a: null });
      },
      lastAuto: AUTO().last ? 'Last automatic scan: ' + whenText(new Date(AUTO().last)) : AUTO().on ? 'No automatic scan yet.' : '',
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<NetAdmin['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="NetAdmin" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">Network</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              The subnets people can use, and who can use them.
            </p>
          </div>
          <div className="row wrap gap-12">
            <a href="#FreeSubnets" className="btn">
              Free subnets{v.freeCount}
            </a>
            <a href="#SubnetImport" className="btn">
              <Icon name="upload" />
              Import from CSV
            </a>
            <a onClick={v.add} href="#SubnetEdit" className="btn dark">
              <Icon name="plus" />
              Add subnet
            </a>
          </div>
        </div>
        <section aria-labelledby="na-scans" className="col gap-14" style={{ padding: '20px 22px', marginBottom: '24px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <div className="row wrap top between gap-12">
            <div style={{ flex: '1 1 360px' }}>
              <h2 id="na-scans" className="m-0 w-650" style={{ fontSize: '20px' }}>
                Scans
              </h2>
              <p className="muted" style={{ margin: '4px 0 0' }}>
                Ping and the usual ports, inside each subnet only. A scan never frees or changes an address: what it finds shows in orange in the subnet.
              </p>
            </div>
            <button type="button" onClick={v.scanAll} disabled={v.scanBusy} className="btn dark">
              {v.scanAllLabel}
            </button>
          </div>
          <p role="status" className="m-0 fs-15">
            {v.scanState}
          </p>
          {v.scanBusy ? (
            <div aria-hidden="true" style={{ height: '8px', borderRadius: '4px', background: '#ecd9d7' }}>
              <div style={{ height: '8px', borderRadius: '4px', background: '#2a1210', width: v.scanPct }} />
            </div>
          ) : null}
          {v.tooBig ? <p className="m-0 fs-14 muted">{v.tooBig}</p> : null}
          <h3 className="w-650" style={{ margin: '8px 0 0', fontSize: '17px' }}>
            Automatic scans
          </h3>
          <label htmlFor="na-auto" className="option">
            <input id="na-auto" type="checkbox" checked={v.autoOn} onChange={v.onAuto} className="check dark" />
            Scan the subnets by themselves
          </label>
          {v.autoOn ? (
            <>
              <div className="row wrap gap-16">
                <div className="col gap-6" style={{ flex: '0 1 220px' }}>
                  <label htmlFor="na-every" className="w-500">
                    Every, in hours
                  </label>
                  <input
                    id="na-every"
                    type="text"
                    inputMode="numeric"
                    maxLength={'3' as any}
                    value={v.every}
                    onChange={v.onEvery}
                    aria-describedby="na-every-h"
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #8a7370', borderRadius: '12px' }}
                  />
                  <span id="na-every-h" className="fs-14 muted">
                    From 1 to 168. 24 is once a day.
                  </span>
                </div>
                <div className="col gap-6" style={{ flex: '0 1 220px' }}>
                  <label htmlFor="na-at" className="w-500">
                    Starting at
                  </label>
                  <select
                    id="na-at"
                    value={v.at}
                    onChange={v.onAt}
                    className="border-box same-font ink"
                    style={{ width: '100%', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #8a7370', borderRadius: '12px' }}
                  >
                    {v.atOpts?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                  <span className="fs-14 muted">Server time</span>
                </div>
              </div>
              <fieldset className="group col gap-8">
                <legend className="w-500" style={{ padding: '0', marginBottom: '8px' }}>
                  Which subnets
                </legend>
                <div className="row wrap gap-8">
                  <label htmlFor="na-w-all" className="option">
                    <input id="na-w-all" type="radio" name="na-which" checked={v.whichAll} onChange={v.onAll} className="check dark" />
                    All the subnets up to /22
                  </label>
                  <label htmlFor="na-w-some" className="option">
                    <input id="na-w-some" type="radio" name="na-which" checked={v.whichSome} onChange={v.onSome} className="check dark" />
                    Only those I tick
                  </label>
                </div>
                {v.whichSome ? (
                  <div role="group" aria-label="Subnets scanned by themselves" className="row wrap gap-8">
                    {v.picks?.map((p, i) => (
                      <label key={i} htmlFor={p?.id} className="option">
                        <input id={p?.id} type="checkbox" checked={p?.on as any} disabled={p?.off} onChange={p?.toggle} className="check dark" />
                        <span>
                          <span className="block w-600">{p?.name}</span>
                          <span className="block fs-14 muted mono">{p?.cidr}</span>
                        </span>
                      </label>
                    ))}
                  </div>
                ) : null}
              </fieldset>
              <label htmlFor="na-rep" className="option">
                <input id="na-rep" type="checkbox" checked={v.report} onChange={v.onReport} className="check dark" />
                Write in Activity, and send to syslog, what answers for the first time or stops answering
              </label>
              <p className="m-0 fs-15">{v.nextText}</p>
            </>
          ) : null}
          {v.autoErr ? (
            <p role="alert" className="m-0 bad fs-15">
              {v.autoErr}
            </p>
          ) : null}
          <div className="row wrap gap-8 middle">
            <button type="button" onClick={v.saveAuto} disabled={v.cantSaveAuto} className="btn dark">
              Save automatic scans
            </button>
            <span className="fs-14 muted">{v.lastAuto}</span>
          </div>
        </section>
        {v.any ? (
          <div className="row wrap middle gap-12">
            <input
              type="search"
              value={v.q}
              onChange={v.onQ}
              aria-label="Find a subnet"
              placeholder="Name, range or VLAN"
              className="min-0 border-box same-font ink"
              style={{ flex: '1 1 240px', minHeight: '46px', padding: '0 14px', background: '#ffffff', border: '1px solid #8a7370', borderRadius: '12px' }}
            />
            {v.idleN ? (
              <label htmlFor="na-idle" className="option">
                <input id="na-idle" type="checkbox" checked={v.onlyIdle} onChange={v.onIdle} className="check dark" />
                Only not used ({v.idleN})
              </label>
            ) : null}
            <button type="button" onClick={v.remove} disabled={v.noTick} className="btn danger">
              <Icon name="bin" />
              {v.delWord}
            </button>
          </div>
        ) : null}
        <div className="scroll-x">
          <table aria-label="Subnets" className="t left" style={{ width: '100%', minWidth: '900px' }}>
            <thead>
              <tr>
                <th scope="col" className="th" style={{ width: '44px' }}>
                  <input type="checkbox" checked={v.every_} onChange={v.tickAll} aria-label="Tick all the subnets shown" className="check dark" />
                </th>
                <th scope="col" className="th" style={{ width: '21%' }}>
                  Subnet
                </th>
                <th scope="col" className="th" style={{ width: '21%' }}>
                  Used on
                </th>
                <th scope="col" className="th" style={{ width: '22%' }}>
                  For
                </th>
                <th scope="col" className="th" style={{ width: '14%' }}>
                  Free
                </th>
                <th scope="col" className="th" style={{ width: '24%' }}>
                  <br />
                </th>
              </tr>
            </thead>
            <tbody>
              {v.rows?.map((r, i) => (
                <tr key={i}>
                  <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                    <input type="checkbox" checked={r?.on} onChange={r?.tick} aria-label={r?.tl} className="check dark" />
                  </td>
                  <th scope="row" className="w-400" style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                    <div className="w-600">{r?.name}</div>
                    <div className="mono fs-14 muted">{r?.cidr}</div>
                    <div className="fs-14 muted">{r?.vl}</div>
                    <div className="fs-14 muted">{r?.scanned}</div>
                  </th>
                  <td className="td">
                    {r?.used}
                    {r?.idle ? (
                      <div style={{ marginTop: '4px' }}>
                        <span
                          title="No VM, no component and no address taken in it"
                          className="inline-row middle fs-14 w-600"
                          style={{ minHeight: '26px', padding: '0 10px', borderRadius: '999px', background: '#f8f0ef' }}
                        >
                          Not used
                        </span>
                      </div>
                    ) : null}
                  </td>
                  <td className="td">{r?.who}</td>
                  <td className="td">
                    {r?.free}
                    <div style={{ height: '6px', marginTop: '6px', borderRadius: '3px', background: '#ecd9d7' }}>
                      <div style={{ height: '6px', borderRadius: '3px', background: '#7d88a8', width: r?.pct }} />
                    </div>
                  </td>
                  <td style={{ padding: '12px', borderBottom: '1px solid #ecd9d7' }}>
                    <div className="row wrap gap-8">
                      <a onClick={r?.edit} href="#SubnetEdit" aria-label={r?.el} className="btn">
                        Edit
                      </a>
                      <a onClick={r?.open} href="#Network" aria-label={r?.ol} className="btn">
                        Addresses
                      </a>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {v.none ? <p className="m-0 muted">No subnet yet. Add one so people can take addresses.</p> : null}
        {v.nothing ? <p className="m-0 muted">Nothing found.</p> : null}
      </div>
    </Shell>
  );
}
