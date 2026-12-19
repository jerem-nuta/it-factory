import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act } from '../core/api';
import { download, pickFile } from '../core/browser';
import { cidrOf, ip2n, isV4, netKinds, parseCsv } from '../core/nets';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S, readOnly, roToast, toast, uniq } from '../core/state';

export interface SubnetImportState {
  file: string;
  text: string;
  sep: string;
  res: null | { err: string; rows?: undefined; extra?: undefined; more?: undefined };
  err: string;
  exist: string;
  kind: string;
  scan: boolean;
  busy: boolean;
}

// ---------- import subnets from a CSV file. The page reads the file and shows each line; the server checks every line again.
export const SAMPLE_CSV =
  'name,cidr,gateway,vlan,environments,clusters\nManagement,192.168.10.0/24,192.168.10.1,10,Production,ahv-mgmt|pve-lab\nKubernetes prod,10.20.4.0/22,10.20.4.1,24,Production,k8s-prod\nKubernetes dev,10.20.8.0/24,10.20.8.1,28,Staging|Lab,k8s-dev\nStorage,10.40.0.0/24,10.40.0.1,40,Production,ahv-prod\nBackup,10.50.0.0/24,10.50.0.1,50,Production,backup-cluster\nDMZ web,172.16.10.0/24,172.16.10.254,110,Production,\n';

export const CSV_COLS = {
  name: ['name', 'subnet name'],
  cidr: ['cidr', 'subnet', 'network'],
  gw: ['gateway', 'gw'],
  vlan: ['vlan', 'vlan id'],
  envs: ['environments', 'environment', 'env'],
  els: ['clusters', 'cluster', 'used on'],
};

export const ENVS = ['Production', 'Staging', 'Lab'];

export function checkCsv(parsed: any) {
  const names = parsed.rows[0].cells.map((h: any) => h.trim().toLowerCase()),
    at: Record<string, any> = {};
  Object.entries(CSV_COLS).forEach(([k, al]) => {
    const i = names.findIndex((n: any) => al.includes(n));
    if (i >= 0) at[k] = i;
  });
  if (at.cidr === undefined || at.name === undefined) return { err: 'The first line must name the columns, with at least name and cidr. Download the sample to see one.' };
  const extra = names.filter((n: any, i: number) => n && !Object.values(at).includes(i)),
    body = parsed.rows.slice(1),
    taken: any[] = [];
  const rows = body.slice(0, 500).map(({ cells, line }: { cells: any; line: any }) => {
    const v = (key: string) => (at[key] === undefined ? '' : (cells[at[key]] || '').trim()),
      list = (key: string) =>
        uniq(
          v(key)
            .split('|')
            .map((x: any) => x.trim())
            .filter(Boolean),
        );
    const name = v('name').slice(0, 40),
      c = cidrOf(v('cidr')),
      gw = v('gw'),
      vlan = v('vlan'),
      els = list('els'),
      envs = uniq(list('envs').map((e) => ENVS.find((k) => k.toLowerCase() === (e as any).toLowerCase()) || e));
    let err = !name
      ? 'The name is empty.'
      : !v('cidr')
        ? 'The cidr is empty.'
        : !c
          ? 'Not a CIDR from /16 to /30.'
          : !c.ok
            ? 'This subnet starts at ' + c.text + '.'
            : gw && (!isV4(gw) || ip2n(gw) <= c.lo || ip2n(gw) >= c.hi)
              ? 'The gateway is not an address inside the subnet.'
              : vlan && !(/^\d+$/.test(vlan) && +vlan >= 1 && +vlan <= 4094)
                ? 'The VLAN must be from 1 to 4094.'
                : '';
    const badEnv = envs.find((e) => !ENVS.includes(e as any)),
      long = els.find((e) => (e as any).length > 80);
    if (!err && badEnv) err = 'Unknown environment ' + badEnv + '. Use Production, Staging or Lab.';
    else if (!err && long) err = 'The cluster name ' + (long as any).slice(0, 20) + '… is longer than 80 characters.';
    const same = !err ? S.subnets.find((x) => x.cidr === c!.text) : null,
      lap =
        !err && !same
          ? S.subnets.find((x) => {
              const o = cidrOf(x.cidr);
              return o!.lo <= c!.hi && o!.hi >= c!.lo;
            })
          : null,
      twice = !err ? taken.find((o: any) => o.lo <= c!.hi && o.hi >= c!.lo) : null;
    const dup = !err ? S.subnets.filter((x) => x.cidr === c!.text).length : 0;
    if (dup > 1) err = dup + ' subnets in ' + S.app + ' have this CIDR. Change them by hand.';
    else if (lap) err = 'Overlaps ' + lap.name + ', ' + lap.cidr + '. Add it by hand if the two networks are separate.';
    else if (twice) err = 'Overlaps line ' + twice.line + ' of the file.';
    if (!err) taken.push({ lo: c!.lo, hi: c!.hi, line });
    return {
      line,
      name,
      cidr: v('cidr'),
      c,
      gw,
      vlan,
      envs,
      els,
      newEls: els.filter((n) => !S.elements.some((e) => e.name.toLowerCase() === (n as any).toLowerCase())),
      err,
      same: err ? null : same,
    };
  });
  return { rows, extra, more: Math.max(0, body.length - 500) };
}

export class SubnetImport extends Base<SubnetImportState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: SubnetImportState = { file: '', text: '', sep: ',', res: null, err: '', exist: 'skip', kind: 'AHV cluster', scan: true, busy: false };
  load(name: string, text: string) {
    if (text.length > 1048576) return this.setState({ file: '', text: '', res: null, err: 'This file is larger than 1 MB.' });
    const p = parseCsv(text);
    if (!p.rows.length) return this.setState({ file: name, text: '', res: null, err: 'This file is empty.' });
    const r = checkCsv(p);
    if (r.err) return this.setState({ file: name, text: '', res: null, err: r.err });
    if (!r.rows.length) return this.setState({ file: name, text: '', res: null, err: 'This file has no subnet under its first line.' });
    this.setState({ file: name, text, sep: p.sep, res: r as any, err: '' });
  }
  renderVals() {
    // checked again at each render, against what IT Factory holds now
    const s = this.state,
      res = s.text ? checkCsv(parseCsv(s.text)) : null,
      rows = res ? res.rows : [],
      good = rows.filter((r: any) => !r.err),
      nNew = good.filter((r: any) => !r.same).length,
      nSame = good.length - nNew,
      nUpd = s.exist === 'upd' ? nSame : 0,
      nErr = rows.length - good.length,
      total = nNew + nUpd;
    return {
      pick: async () => {
        const f = await pickFile('.csv,.txt');
        if (!f) return;
        if (f.size > 1048576) return this.setState({ file: '', text: '', res: null, err: 'This file is larger than 1 MB.' });
        this.load(f.name, await f.text());
      },
      useSample: () => this.load('it-factory-subnets-sample.csv', SAMPLE_CSV),
      getSample: () => download('it-factory-subnets-sample.csv', new Blob([SAMPLE_CSV], { type: 'text/csv' })),
      fileLine: res
        ? s.file +
          ': ' +
          rows.length +
          (rows.length === 1 ? ' line' : ' lines') +
          ', separated by ' +
          (s.sep === ';' ? 'semicolons' : 'commas') +
          '.' +
          (res.extra.length ? ' Ignored: ' + res.extra.join(', ') + '.' : '') +
          (res.more ? ' Only the first 500 lines are read.' : '')
        : '',
      fileErr: s.err ? (s.file ? s.file + ': ' : '') + s.err : '',
      hasRows: rows.length > 0,
      summary:
        [nNew + ' new', nSame ? nSame + ' already in ' + S.app : '', nErr ? nErr + (nErr === 1 ? ' with an error' : ' with errors') : ''].filter(Boolean).join(', ') +
        '.' +
        (nErr ? ' Lines with an error are not imported: fix them in the file and choose it again.' : ''),
      rows: rows.map((r: any) => ({
        line: r.line,
        name: r.name || 'No name',
        cidr: r.cidr || 'No cidr',
        gw: r.gw || 'No gateway',
        vlan: r.vlan ? 'VLAN ' + r.vlan : 'No VLAN',
        envs: r.envs.join(', ') || 'None',
        els: r.els.join(', ') || 'Nothing',
        newEls: !r.err && r.newEls.length ? 'Added to ' + S.app + ': ' + r.newEls.join(', ') : '',
        result: r.err ? 'Error' : r.same ? (s.exist === 'upd' ? 'Updated' : 'Left as it is') : 'New',
        color: r.err ? '#9b1219' : r.same ? '#6b4100' : '#07452f',
        why: r.err || (r.same ? 'Already in ' + S.app + ' as ' + r.same.name : ''),
      })),
      skip: s.exist === 'skip',
      upd: s.exist === 'upd',
      onSkip: () => this.setState({ exist: 'skip' }),
      onUpd: () => this.setState({ exist: 'upd' }),
      kind: netKinds().includes(s.kind) ? s.kind : netKinds()[0],
      netKinds: netKinds(),
      onKind: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ kind: e.target.value }),
      scan: s.scan,
      onScan: () => this.setState({ scan: !s.scan }),
      goLabel: s.busy ? 'Importing…' : total ? 'Import ' + total + (total === 1 ? ' subnet' : ' subnets') : 'Nothing to import',
      cant: !total || s.busy,
      cancel: () => go('NetAdmin'),
      go: async () => {
        if (readOnly()) return roToast();
        const send = good.filter((r: any) => !r.same || s.exist === 'upd');
        this.setState({ busy: true });
        const d = await act('POST', '/api/subnets/import', {
          lines: rows.map((r: any) => ({ line: r.line, name: r.name, cidr: r.cidr, gw: r.gw, vlan: r.vlan, envs: r.envs, els: r.els })),
          expect: send.map((r: any) => r.line),
          exist: s.exist,
          kind: netKinds().includes(s.kind) ? s.kind : netKinds()[0],
          scan: s.scan,
        });
        this.setState({ busy: false });
        if (!d) return;
        toast(
          d.added +
            (d.added === 1 ? ' subnet added' : ' subnets added') +
            (d.updated ? ', ' + d.updated + ' updated' : '') +
            (d.scans ? '. ' + (d.scans === 1 ? 'The scan has' : d.scans + ' scans have') + ' started, one after another.' : '.'),
        );
        go('NetAdmin');
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<SubnetImport['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="NetAdmin" banner v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">Import subnets</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            Add many subnets at once from a CSV file. Nothing is saved until you press Import.
          </p>
        </div>
        <div className="col gap-28" style={{ maxWidth: '1000px' }}>
          <section className="col gap-16 min-0">
            <h2 className="h2">Your file</h2>
            <p className="m-0 muted">One line per subnet, with these columns on the first line. Only name and cidr are needed. Commas or semicolons both work, so an Excel export is fine.</p>
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '560px' }}>
                <thead>
                  <tr>
                    <th scope="col" className="th" style={{ width: '22%' }}>
                      Column
                    </th>
                    <th scope="col" className="th" style={{ width: '50%' }}>
                      What it holds
                    </th>
                    <th scope="col" className="th" style={{ width: '28%' }}>
                      Example
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td className="td">
                      <code className="mono fs-14">name</code>
                    </td>
                    <td className="td">Name of the subnet</td>
                    <td className="td muted">Servers</td>
                  </tr>
                  <tr>
                    <td className="td">
                      <code className="mono fs-14">cidr</code>
                    </td>
                    <td className="td">Network and size, from /16 to /30</td>
                    <td className="td muted">192.168.1.0/24</td>
                  </tr>
                  <tr>
                    <td className="td">
                      <code className="mono fs-14">gateway</code>
                    </td>
                    <td className="td">An address inside the subnet. May be empty</td>
                    <td className="td muted">192.168.1.1</td>
                  </tr>
                  <tr>
                    <td className="td">
                      <code className="mono fs-14">vlan</code>
                    </td>
                    <td className="td">From 1 to 4094. May be empty</td>
                    <td className="td muted">10</td>
                  </tr>
                  <tr>
                    <td className="td">
                      <code className="mono fs-14">environments</code>
                    </td>
                    <td className="td">Production, Staging or Lab. Several: separate them with |</td>
                    <td className="td muted">Production|Staging</td>
                  </tr>
                  <tr>
                    <td className="td">
                      <code className="mono fs-14">clusters</code>
                    </td>
                    <td className="td">What uses this subnet. A name not yet in IT Factory is added. Several: separate them with |</td>
                    <td className="td muted">ahv-prod|k8s-prod</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div className="row wrap gap-12">
              <button type="button" onClick={v.pick} className="btn dark" style={{ textDecoration: 'none' }}>
                <Icon name="upload" />
                Choose a CSV file
              </button>
              <button type="button" onClick={v.useSample} className="btn" style={{ textDecoration: 'none' }}>
                Try with the sample
              </button>
              <button type="button" onClick={v.getSample} className="btn" style={{ textDecoration: 'none' }}>
                <Icon name="tray" />
                Download the sample
              </button>
            </div>
            {v.fileLine ? <p className="m-0 w-500 break">{v.fileLine}</p> : null}
            {v.fileErr ? (
              <p role="alert" className="m-0 bad fs-15">
                {v.fileErr}
              </p>
            ) : null}
          </section>
          {v.hasRows ? (
            <section className="col gap-16 min-0">
              <h2 className="h2">Check the lines</h2>
              <p className="m-0 muted">{v.summary}</p>
              <div className="scroll-x">
                <table className="t left" style={{ width: '100%', minWidth: '860px' }}>
                  <thead>
                    <tr>
                      <th scope="col" className="th" style={{ width: '7%' }}>
                        Line
                      </th>
                      <th scope="col" className="th" style={{ width: '21%' }}>
                        Subnet
                      </th>
                      <th scope="col" className="th" style={{ width: '15%' }}>
                        Gateway, VLAN
                      </th>
                      <th scope="col" className="th" style={{ width: '15%' }}>
                        Environments
                      </th>
                      <th scope="col" className="th" style={{ width: '18%' }}>
                        Used on
                      </th>
                      <th scope="col" className="th" style={{ width: '24%' }}>
                        Result
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.rows?.map((r: any, i: number) => (
                      <tr key={i}>
                        <td className="td muted">{r?.line}</td>
                        <td className="td">
                          <div className="w-600 break">{r?.name}</div>
                          <div className="mono fs-14">{r?.cidr}</div>
                        </td>
                        <td className="td">
                          <div className="mono fs-14">{r?.gw}</div>
                          <div className="fs-14 muted">{r?.vlan}</div>
                        </td>
                        <td className="td break">{r?.envs}</td>
                        <td className="td">
                          <div className="break">{r?.els}</div>
                          {r?.newEls ? <div className="fs-14 muted break">{r?.newEls}</div> : null}
                        </td>
                        <td className="td">
                          <div style={{ fontWeight: '600', color: r?.color }}>{r?.result}</div>
                          {r?.why ? <div className="fs-14 muted break">{r?.why}</div> : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div role="radiogroup" aria-label="When a subnet is already in IT Factory" className="col gap-8">
                <span className="w-500">When the same subnet is already in IT Factory</span>
                <label htmlFor="exskip" className="option">
                  <input id="exskip" type="radio" name="exist" checked={v.skip} onChange={v.onSkip} className="check" />
                  Leave it as it is
                </label>
                <label htmlFor="exupd" className="option">
                  <input id="exupd" type="radio" name="exist" checked={v.upd} onChange={v.onUpd} className="check" />
                  Update its name, gateway, VLAN, environments and clusters. Taken addresses and ranges stay
                </label>
              </div>
              <div className="row wrap gap-16">
                <div className="min-0 col gap-6" style={{ flex: '0 1 320px' }}>
                  <label htmlFor="ikind" className="w-500">
                    Kind of the new clusters
                  </label>
                  <select id="ikind" value={v.kind} onChange={v.onKind} className="field">
                    {v.netKinds?.map((nk, i) => (
                      <option key={i}>{nk}</option>
                    ))}
                  </select>
                </div>
              </div>
              <label htmlFor="iscan" className="option">
                <input id="iscan" type="checkbox" checked={v.scan} onChange={v.onScan} className="check" />
                Scan the new subnets after the import (up to a /22)
              </label>
              <div className="row gap-12" style={{ padding: '12px 16px', borderRadius: '12px', background: '#eef1f8', color: '#101a3a' }}>
                <Icon name="info-small" />
                <div className="min-0 break">New subnets are open to everyone for taking addresses, as in the form. To limit one, edit it after the import.</div>
              </div>
              <div className="row wrap gap-12">
                <button type="button" onClick={v.go} disabled={v.cant} className="btn dark" style={{ textDecoration: 'none' }}>
                  {v.goLabel}
                </button>
                <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
                  Cancel
                </button>
              </div>
            </section>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
