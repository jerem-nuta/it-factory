import { accName } from '../core/accounts';
import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import { act, call } from '../core/api';
import { isoText } from '../core/dates';
import { DEM, SA_SITES } from '../core/demands';
import { notIp } from '../core/nets';
import { Base } from '../core/page';
import { S, nOf, readOnly, roToast, set, toast, uniq } from '../core/state';
import { andList, whoText } from '../core/teams';
import { Values } from '../values';
import type { StateSubnetAsk, Subnet } from '../core/answers';
import type { ChangeEvent } from 'react';
import type { FreeSubnetsSuggestList } from '../core/answers';

export interface FreeSubnetsState {
  ask: any;
  f: string;
  chk: any;
  ed: null | { id: string; st: boolean; how: string; n: number; r: string[]; on: { [k: string]: boolean }[] };
  edErr: string;
  sug: null | { list: FreeSubnetsSuggestList[]; unscanned: number };
}

export interface KeysAskO {
  on: boolean;
  approve: boolean;
  team: string;
  time: string;
  prismAcc: string;
  dns: string[];
  domain: string;
}

// 2.2: Free subnets (Administration, Network). Subnets marked free are the only ones Ask for a subnet hands out.
export const FS_KIND = (x: Subnet) => (x.stretch && x.stretch.on ? 'Stretched' : 'One site');

export const FS_PREFIX = (x: any) => +x.cidr.split('/')[1];

export class FreeSubnets extends Base<FreeSubnetsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: FreeSubnetsState = { ask: null, f: 'All', chk: {}, ed: null, edErr: '', sug: null };
  componentDidMount() {
    this.loadSug();
  }
  async loadSug() {
    try {
      this.setState({ sug: await call('GET', '/api/free-subnets/suggest') });
    } catch (e) {
      this.setState({ sug: { list: [], unscanned: 0, err: errorText(e) } as any });
    }
  }
  async mark(ids: string[], free: boolean) {
    if (readOnly()) return roToast();
    const r = await act('PUT', '/api/free-subnets', { ids, free }, nOf(ids.length, 'subnet', 'subnets') + (free ? ' marked free' : ' not free any more'));
    if (r) {
      this.setState({ chk: {} });
      this.loadSug();
    }
  }
  renderVals() {
    const s = this.state,
      A = DEM().subnetAsk || { on: false, approve: true, team: '', time: '', regions: [] },
      ask = s.ask || { on: A.on, approve: A.approve, team: A.team, time: A.time, prismAcc: A.prismAcc || '', dns: A.dns || [], domain: A.domain || '' },
      upAsk = (o: { on: boolean } | { approve: boolean } | { team: string } | { time: string } | { prismAcc: string } | { domain: string }) => this.setState({ ask: { ...ask, ...o } }),
      keysAsk = (o: KeysAskO | StateSubnetAsk) => JSON.stringify([o.on, o.approve, o.team, o.time, o.prismAcc || '', (o.dns || []).join(', '), o.domain || '']),
      changedAsk = keysAsk(ask) !== keysAsk(A);
    const R = A.regions,
      clName = (id: string) => (R.flatMap((g) => g.clusters).find((c) => (c as any).id === id) as any)?.name,
      els = (x: Subnet) => uniq(x.els.map((i: any) => clName(i) || S.elements.find((e) => e.id === i)?.name).filter(Boolean));
    // what is left, by environment and kind, and by size
    const free = S.subnets.filter((x) => x.free && !(x.given && x.given.num));
    const sizes = uniq(free.map(FS_PREFIX)).sort((a, b) => b - a);
    const groups: Record<string, any> = {};
    free.forEach((x) => (x.envs.length ? x.envs : ['Any environment']).forEach((env) => (groups[env + '|' + FS_KIND(x)] = groups[env + '|' + FS_KIND(x)] || []).push(x)));
    const stock = Object.keys(groups)
      .sort()
      .map((k) => {
        const [env, kind] = k.split('|'),
          xs = groups[k];
        return {
          env,
          kind,
          cells: sizes.map((p) => String(xs.filter((x: any) => FS_PREFIX(x) === p).length)),
          left: xs.length,
          warn: xs.length <= 3 ? 'Few left' : 'Enough',
          warnBg: xs.length <= 3 ? '#ffe2a3' : '#dff3e4',
        };
      });
    const state = (x: Subnet) => (x.free ? 'Free' : x.given && x.given.num ? 'Given' : 'In use');
    const pass = (x: any) => s.f === 'All' || (s.f === 'Stretched' ? x.stretch.on : state(x) === s.f);
    const list = S.subnets.filter(pass);
    const checked = Object.keys(s.chk).filter((k) => s.chk[k] && S.subnets.some((x) => x.id === k));
    // the editor of where a subnet works
    const edX = s.ed && S.subnets.find((x) => x.id === s.ed!.id);
    let ed: Record<string, any> = {};
    if (edX) {
      const e = s.ed,
        names = R.map((g) => g.name),
        count = Math.min(SA_SITES, Math.max(2, e!.n || 2), Math.max(2, names.length)),
        regs: any[] = [];
      for (let k = 0; k < count; k++) regs.push(names.includes(e!.r[k]) && !regs.includes(e!.r[k]) ? e!.r[k] : names.find((x) => !regs.includes(x)) || '');
      const regionAt = (i: number) => regs[i] || '';
      const upEd = (o: { st: boolean } | { n: number } | { how: string }) => this.setState({ ed: { ...e, ...o } as any, edErr: '' });
      const edSites = e!.st
        ? [0, 1, 2, 3].slice(0, count).map((i) => {
            const reg = R.find((g) => g.name === regionAt(i)) || { clusters: [] };
            return {
              title: 'Site ' + (i + 1),
              selId: 'fs-r' + i,
              region: regionAt(i),
              regions: names.filter((x) => !regs.slice(0, i).includes(x)).map((x) => ({ v: x, t: x })),
              canRemove: i >= 2,
              removeAria: 'Remove site ' + (i + 1),
              remove: () => upEd({ n: count - 1, r: e!.r.filter((_: any, k: number) => k !== i).concat(''), on: e!.on.filter((_: any, k: number) => k !== i).concat({}) } as any),
              onRegion: (ev: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
                const r = [0, 1, 2, 3].map((k) => regionAt(k)),
                  on = e!.on.slice();
                r[i] = ev.target.value;
                on[i] = {};
                upEd({ r, on } as any);
              },
              clusters: reg.clusters.map((c: any) => ({
                domId: 'fs-c' + i + '-' + c.id,
                name: c.name,
                on: !!e!.on[i][c.id],
                toggle: () => {
                  const on = e!.on.slice();
                  on[i] = { ...on[i], [c.id]: !e!.on[i][c.id] };
                  upEd({ on } as any);
                },
              })),
            };
          })
        : [];
      ed = {
        ed: true,
        edTitle: 'Where ' + edX.name + ' works · ' + edX.cidr + (edX.vlan ? ' · VLAN ' + edX.vlan : ''),
        edSt: e!.st,
        toggleEdSt: () => upEd({ st: !e!.st }),
        edOne: e!.st ? '' : 'On one site: it works on the clusters of Used on (' + (els(edX).join(', ') || 'none yet') + '). Change them in Edit, in Network.',
        edSites,
        edCanAdd: e!.st && count < Math.min(SA_SITES, names.length),
        edAdd: () => upEd({ n: count + 1 }),
        edFvn: e!.how !== 'fabric',
        edFab: e!.how === 'fabric',
        pickFvn: () => upEd({ how: 'fvn' }),
        pickFab: () => upEd({ how: 'fabric' }),
        edChecks: e!.st && edX.stretch.on ? edX.checks.map((k: any) => ({ text: k.text, mark: k.ok ? '✓' : '!', fg: k.ok ? '#14532d' : '#7a1712' })) : [],
        edErr: s.edErr,
        closeEd: () => this.setState({ ed: null, edErr: '' }),
        saveEd: async () => {
          if (readOnly()) return roToast();
          const body = e!.st
            ? {
                on: true,
                how: e!.how,
                sites: [0, 1, 2, 3].slice(0, count).map((i) => ({
                  region: regionAt(i),
                  cls: (R.find((g) => g.name === regionAt(i))?.clusters || []).filter((c) => e!.on[i][(c as any).id]).map((c) => (c as any).id),
                })),
              }
            : { on: false };
          try {
            const d = await call('PUT', `/api/subnets/${edX.id}/stretch`, body);
            if (d.state) set(d.state);
            toast(e!.st ? edX.name + ' is stretched' : edX.name + ' works on one site');
            this.setState({ ed: null, edErr: '' });
          } catch (x) {
            this.setState({ edErr: errorText(x) });
          }
        },
      };
    }
    const openEd = (x: Subnet) => {
      const st = x.stretch.on,
        sites = st ? x.stretch.sites : [];
      this.setState({
        edErr: '',
        ed: {
          id: x.id,
          st,
          how: x.stretch.how || 'fvn',
          n: Math.max(2, sites!.length),
          r: [0, 1, 2, 3].map((i) => sites![i]?.region || ''),
          on: [0, 1, 2, 3].map((i) => Object.fromEntries((sites![i]?.cls || []).map((c) => [c, true]))),
        },
      });
    };
    const sug = s.sug;
    return {
      askOn: ask.on,
      onAskOn: () => upAsk({ on: !ask.on }),
      askApprove: ask.approve,
      onAskApprove: () => upAsk({ approve: !ask.approve }),
      askTeam: ask.team,
      onAskTeam: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => upAsk({ team: e.target.value }),
      teamOpts: [{ v: '', t: 'The admins' }].concat(S.teams.map((t) => ({ v: t.id, t: t.name }))),
      askTime: ask.time,
      onAskTime: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => upAsk({ time: e.target.value }),
      askAcc: ask.prismAcc,
      onAskAcc: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => upAsk({ prismAcc: e.target.value }),
      accOpts: [{ v: '', t: 'None: give without creating in Prism' }].concat(S.accounts.filter((a) => !a.approval).map((a) => ({ v: a.id, t: accName(a) }))),
      askDns: <Values id="fs-dns" one="DNS server" many="DNS servers" add="Add a DNS server" list={ask.dns} onList={(l: any) => upAsk({ dns: l } as any)} most={6} ph="10.68.40.11" wrong={notIp} />,
      askDomain: ask.domain,
      onAskDomain: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => upAsk({ domain: e.target.value }),
      cantSaveAsk: !changedAsk,
      askNote: A.on ? 'Offered now. People find it in IT demands, Forms, Network.' : 'Not offered yet.',
      saveAsk: async () => {
        if (readOnly()) return roToast();
        if (await act('PUT', '/api/subnet-ask', ask, ask.on ? 'Ask for a subnet is offered' : 'Ask for a subnet is not offered')) this.setState({ ask: null });
      },
      hasStock: stock.length > 0,
      noStock: stock.length ? '' : 'No free subnet yet. Mark some free below, or among those that look free.',
      stockHead: ['Environment', 'Kind'].concat(
        sizes.map((p) => '/' + p),
        ['Left'],
      ),
      stock,
      sugLoading: !sug,
      sug: ((sug && sug.list) || []).map((x) => ({ ...x, cidr: x.cidr + (x.vlan ? ' · VLAN ' + x.vlan : ''), mark: () => this.mark([x.id], true) })),
      sugNone: !sug
        ? ''
        : ((sug as any).err || (sug.list.length ? '' : 'None now.')) + (sug.unscanned ? ' ' + nOf(sug.unscanned, 'subnet was', 'subnets were') + ' never scanned: scan them in Network to know.' : ''),
      chips: ['All', 'Free', 'Given', 'In use', 'Stretched'].map((name) => ({
        name,
        on: s.f === name,
        bg: s.f === name ? '#2a1210' : '#ffffff',
        fg: s.f === name ? '#ffffff' : '#2a1210',
        pick: () => this.setState({ f: name }),
      })),
      anyChecked: checked.length > 0,
      nChecked: nOf(checked.length, 'subnet chosen', 'subnets chosen'),
      markFree: () => this.mark(checked, true),
      markNotFree: () => this.mark(checked, false),
      listHead: ['State', 'Subnet', 'Where it works', 'Owner', ''],
      rows: list.map((x) => {
        const st = state(x),
          given = x.given && x.given.num;
        return {
          chk: !!s.chk[x.id],
          chkAria: 'Choose ' + x.name,
          toggle: () => this.setState({ chk: { ...s.chk, [x.id]: !s.chk[x.id] } }),
          state: st,
          stBg: st === 'Free' ? '#dff3e4' : st === 'Given' ? '#e3e9ff' : '#f8f0ef',
          rowBg: s.ed && s.ed.id === x.id ? '#fdf6f5' : '#ffffff',
          name: x.name,
          net: x.cidr + (x.vlan ? ' · VLAN ' + x.vlan : '') + ' · ' + nOf(x.room, 'address', 'addresses'),
          where: x.stretch.on ? 'Stretched: ' + andList(x.stretch.sites!.map((t) => t.region)) : 'One site',
          reach: x.stretch.on
            ? x.stretch.sites!.map((t) => t.names.join(', ')).join(' · ') + (x.stretch.howText ? ' · ' + x.stretch.howText : '')
            : els(x).length
              ? 'Used on ' + els(x).join(', ')
              : 'Not used on a cluster yet',
          owner: given ? 'Given to ' + x.given.to + ' by ' + x.given.num : x.free ? 'Free' + (x.freeAt ? ' since ' + isoText(x.freeAt) : '') : whoText(x),
          note: given ? 'On ' + isoText(x.given.at) + ', by ' + x.given.by : x.envs.join(', '),
          edit: () => openEd(x),
          editAria: 'Where ' + x.name + ' works',
          canRelease: !!given,
          releaseLabel: 'Release',
          release: async () => {
            if (readOnly()) return roToast();
            if (await act('POST', `/api/subnets/${x.id}/release`, undefined, x.name + ' is free again')) this.loadSug();
          },
        };
      }),
      noRows: list.length ? '' : S.subnets.length ? 'None here.' : 'No subnet yet. Add them in Network.',
      ed: false,
      ...ed,
    };
  }
}

// ---------- what the page shows
function View(v: any) {
  return (
    <Shell area="admin" page="NetAdmin" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <div className="fs-14 muted">Network › Free subnets</div>
            <h1 className="w-700" style={{ margin: '4px 0 0', fontSize: '32px', lineHeight: '1.15', letterSpacing: '-0.02em' }}>
              Free subnets
            </h1>
            <p className="muted" style={{ margin: '6px 0 0', maxWidth: '820px' }}>
              Subnets already on the switches, ready to give through Ask for a subnet. IT Factory never computes a new range or VLAN: it hands out only the subnets marked free here. A stretched one
              goes only to a stretched demand.
            </p>
          </div>
          <a
            href="#NetAdmin"
            className="inline-row middle centered w-600 border-box ink"
            style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', textDecoration: 'none', border: '1px solid #ecd9d7', background: '#ffffff' }}
          >
            Back to Network
          </a>
        </div>
        <section aria-labelledby="fs-ask" className="col gap-14" style={{ padding: '20px 22px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <h2 id="fs-ask" className="m-0 w-650" style={{ fontSize: '20px' }}>
            Ask for a subnet, in IT demands
          </h2>
          <label htmlFor="fs-on" className="option">
            <input id="fs-on" type="checkbox" checked={v.askOn} onChange={v.onAskOn} className="check" />
            Offer it to everyone in IT demands, under Network
          </label>
          <label htmlFor="fs-ap" className="option">
            <input id="fs-ap" type="checkbox" checked={v.askApprove} onChange={v.onAskApprove} className="check" />A manager approves first (never their own demand)
          </label>
          <div className="row wrap gap-16">
            <div className="min-0 col gap-6" style={{ flex: '1 1 260px' }}>
              <label htmlFor="fs-team" className="w-500">
                Answered by
              </label>
              <select id="fs-team" value={v.askTeam} onChange={v.onAskTeam} className="field">
                {v.teamOpts?.map((o: any, i: any) => (
                  <option key={i} value={o?.v}>
                    {o?.t}
                  </option>
                ))}
              </select>
            </div>
            <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
              <label htmlFor="fs-time" className="w-500">
                Usual time
              </label>
              <input id="fs-time" type="text" value={v.askTime} onChange={v.onAskTime} maxLength={'40' as any} className="field" />
            </div>
          </div>
          <h3 className="w-650" style={{ margin: '8px 0 0', fontSize: '17px' }}>
            Give it and create it in Prism
          </h3>
          <p className="m-0 muted">
            The vault account that creates the subnets, in the Prism Central of each cluster: it opens without approval and has a role that may create subnets (such as Network Infra Admin). The DNS
            servers and the domain go with the pool of each subnet created.
          </p>
          <div className="row wrap gap-16">
            <div className="min-0 col gap-6" style={{ flex: '1 1 260px' }}>
              <label htmlFor="fs-acc" className="w-500">
                Account
              </label>
              <select id="fs-acc" value={v.askAcc} onChange={v.onAskAcc} className="field">
                {v.accOpts?.map((o: any, i: any) => (
                  <option key={i} value={o?.v}>
                    {o?.t}
                  </option>
                ))}
              </select>
            </div>
            <div className="min-0 col gap-6" style={{ flex: '1 1 260px' }}>
              <label htmlFor="fs-dns" className="w-500">
                DNS servers<span className="w-400 muted">{' (optional)'}</span>
              </label>
              {v.askDns}
            </div>
            <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
              <label htmlFor="fs-dom" className="w-500">
                Domain<span className="w-400 muted">{' (optional)'}</span>
              </label>
              <input id="fs-dom" type="text" value={v.askDomain} onChange={v.onAskDomain} maxLength={'200' as any} placeholder="emeagso2026.local" className="field" />
            </div>
          </div>
          <div className="row wrap middle gap-12">
            <button
              type="button"
              onClick={v.saveAsk}
              disabled={v.cantSaveAsk}
              className="inline-row middle centered w-600 border-box"
              style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '0', background: '#2a1210', color: '#ffffff' }}
            >
              Save
            </button>
            <span className="muted">{v.askNote}</span>
          </div>
        </section>
        <section aria-labelledby="fs-left" className="col gap-10">
          <h2 id="fs-left" className="m-0 w-650" style={{ fontSize: '20px' }}>
            Free subnets left
          </h2>
          {v.noStock ? <p className="m-0 muted">{v.noStock}</p> : null}
          {v.hasStock ? (
            <>
              <div className="scroll-x">
                <table className="left fs-15" style={{ width: '100%', minWidth: '640px', borderCollapse: 'collapse' }}>
                  <thead>
                    <tr>
                      {v.stockHead?.map((t: any, i: any) => (
                        <th key={i} scope="col" className="w-500 fs-14 muted" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                          {t}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {v.stock?.map((r: any, i: any) => (
                      <tr key={i}>
                        <td className="w-600" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                          {r?.env}
                        </td>
                        <td style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>{r?.kind}</td>
                        {r?.cells?.map((c: any, i: any) => (
                          <td key={i} className="mono" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                            {c}
                          </td>
                        ))}
                        <td style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                          <span className="w-650">{r?.left}</span>{' '}
                          <span
                            style={{
                              padding: '1px 8px',
                              borderRadius: '8px',
                              background: r?.warnBg,
                              fontSize: '13px',
                              fontWeight: '600',
                              whiteSpace: 'nowrap',
                            }}
                          >
                            {r?.warn}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="m-0 fs-14 muted">A warning shows at 3 or fewer. Stretched and one-site subnets are counted apart: a stretched one is never proposed for a one-site demand.</p>
            </>
          ) : null}
        </section>
        <section aria-labelledby="fs-sug" className="col gap-10">
          <h2 id="fs-sug" className="m-0 w-650" style={{ fontSize: '20px' }}>
            Look free
          </h2>
          <p className="m-0 muted">Not free yet, no address taken, no VM in Prism, and nothing answered their last scan. Check them, then mark them free.</p>
          {v.sugLoading ? (
            <p role="status" className="m-0 muted">
              Looking…
            </p>
          ) : null}
          <ul className="m-0 col gap-8" style={{ padding: '0', listStyle: 'none' }}>
            {v.sug?.map((x: any, i: any) => (
              <li key={i} className="row wrap middle" style={{ gap: '8px 16px', padding: '12px 16px', border: '1px solid #ecd9d7', borderRadius: '14px' }}>
                <div className="min-0" style={{ flex: '1 1 320px' }}>
                  <span className="w-650">{x?.name}</span> <span className="mono fs-14">{x?.cidr}</span>
                  <span className="block fs-14 muted">{x?.why}</span>
                </div>
                <button
                  type="button"
                  onClick={x?.mark}
                  className="ink w-600 nowrap"
                  style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Mark as free
                </button>
              </li>
            ))}
          </ul>
          {v.sugNone ? <p className="m-0 muted">{v.sugNone}</p> : null}
        </section>
        <section aria-labelledby="fs-list" className="col gap-12">
          <div className="row wrap middle gap-8">
            <h2 id="fs-list" className="w-650" style={{ margin: '0 12px 0 0', fontSize: '20px' }}>
              Subnets
            </h2>
            <div role="group" aria-label="Show" className="inline-row wrap gap-6">
              {v.chips?.map((c: any, i: any) => (
                <button
                  key={i}
                  type="button"
                  aria-pressed={c?.on}
                  onClick={c?.pick}
                  style={{
                    minHeight: '40px',
                    padding: '0 14px',
                    borderRadius: '10px',
                    border: '1px solid #ecd9d7',
                    background: c?.bg,
                    color: c?.fg,
                    font: 'inherit',
                    fontWeight: '600',
                  }}
                >
                  {c?.name}
                </button>
              ))}
            </div>
          </div>
          {v.anyChecked ? (
            <div className="row wrap middle gap-10" style={{ padding: '10px 14px', borderRadius: '12px', background: '#f8f0ef' }}>
              <span className="w-600">{v.nChecked}</span>
              <button type="button" onClick={v.markFree} className="w-600" style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '0', background: '#2a1210', color: '#ffffff' }}>
                Mark as free
              </button>
              <button
                type="button"
                onClick={v.markNotFree}
                className="ink w-600"
                style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
              >
                Not free any more
              </button>
            </div>
          ) : null}
          <div className="scroll-x">
            <table className="left fs-15" style={{ width: '100%', minWidth: '860px', borderCollapse: 'collapse' }}>
              <thead>
                <tr>
                  <th scope="col" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7', width: '36px' }}>
                    <span className="off">Choose</span>
                  </th>
                  {v.listHead?.map((t: any, i: any) => (
                    <th key={i} scope="col" className="w-500 fs-14 muted" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      {t}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {v.rows?.map((r: any, i: any) => (
                  <tr key={i} style={{ background: r?.rowBg }}>
                    <td style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                      <input type="checkbox" aria-label={r?.chkAria} checked={r?.chk} onChange={r?.toggle} className="check" />
                    </td>
                    <td style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                      <span style={{ padding: '2px 8px', borderRadius: '8px', background: r?.stBg, fontSize: '13px', fontWeight: '600', whiteSpace: 'nowrap' }}>{r?.state}</span>
                    </td>
                    <td style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                      <span className="w-650">{r?.name}</span>
                      <span className="block mono fs-14">{r?.net}</span>
                    </td>
                    <td style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                      {r?.where}
                      <span className="block fs-14 muted">{r?.reach}</span>
                    </td>
                    <td style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                      {r?.owner}
                      <span className="block fs-14 muted">{r?.note}</span>
                    </td>
                    <td className="nowrap" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                      <button
                        type="button"
                        onClick={r?.edit}
                        aria-label={r?.editAria}
                        className="ink w-600"
                        style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                      >
                        Where it works
                      </button>{' '}
                      {r?.canRelease ? (
                        <button
                          type="button"
                          onClick={r?.release}
                          className="ink w-600"
                          style={{ minHeight: '40px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                        >
                          {r?.releaseLabel}
                        </button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {v.noRows ? <p className="m-0 muted">{v.noRows}</p> : null}
        </section>
        {v.ed ? (
          <section aria-labelledby="fs-ed" className="col gap-14" style={{ padding: '20px 22px', border: '2px solid #b3161f', borderRadius: '16px', maxWidth: '820px' }}>
            <h2 id="fs-ed" className="m-0 w-650" style={{ fontSize: '20px' }}>
              {v.edTitle}
            </h2>
            <label htmlFor="fs-st" className="option">
              <input id="fs-st" type="checkbox" checked={v.edSt} onChange={v.toggleEdSt} className="check" />
              Stretched across sites (two to four)
            </label>
            {v.edOne ? <p className="m-0 muted">{v.edOne}</p> : null}
            {v.edSites?.map((si: any, i: number) => (
              <fieldset key={i} className="m-0 col gap-12 min-0" style={{ border: '1px solid #ecd9d7', borderRadius: '14px', padding: '16px 18px' }}>
                <legend className="w-650" style={{ padding: '0 6px' }}>
                  {si?.title}
                </legend>
                {si?.canRemove ? (
                  <div>
                    <button
                      type="button"
                      onClick={si?.remove}
                      aria-label={si?.removeAria}
                      className="bad"
                      style={{ padding: '0', border: '0', background: 'transparent', textDecoration: 'underline', minHeight: '32px' }}
                    >
                      Remove this site
                    </button>
                  </div>
                ) : null}
                <div className="col gap-6">
                  <label htmlFor={si?.selId} className="w-500">
                    Region
                  </label>
                  <select id={si?.selId} value={si?.region} onChange={si?.onRegion} className="field" style={{ maxWidth: '320px' }}>
                    {si?.regions?.map((o: any, i: number) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="col gap-8">
                  <span className="w-500">Clusters it reaches there</span>
                  <div className="row wrap gap-8">
                    {si?.clusters?.map((c: any, i: number) => (
                      <label key={i} htmlFor={c?.domId} className="inline-row middle gap-10" style={{ minHeight: '44px', padding: '0 14px', borderRadius: '12px', background: '#f8f0ef' }}>
                        <input id={c?.domId} type="checkbox" checked={c?.on} onChange={c?.toggle} className="check" />
                        {c?.name}
                      </label>
                    ))}
                  </div>
                </div>
              </fieldset>
            ))}
            {v.edCanAdd ? (
              <div>
                <button
                  type="button"
                  onClick={v.edAdd}
                  className="inline-row middle w-600 border-box ink"
                  style={{ minHeight: '44px', padding: '0 16px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Add a site
                </button>{' '}
                <span className="fs-14 muted">A third or fourth site: a witness site, a cloud.</span>
              </div>
            ) : null}
            {v.edSt ? (
              <fieldset className="group col gap-6">
                <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                  How it is stretched
                </legend>
                <label htmlFor="fs-fvn" className="row middle gap-10" style={{ minHeight: '40px' }}>
                  <input id="fs-fvn" type="radio" name="fs-how" checked={v.edFvn} onChange={v.pickFvn} className="check" />
                  Flow Virtual Networking layer-2 stretch
                </label>
                <label htmlFor="fs-fab" className="row middle gap-10" style={{ minHeight: '40px' }}>
                  <input id="fs-fab" type="radio" name="fs-how" checked={v.edFab} onChange={v.pickFab} className="check" />
                  The VLAN on both fabrics
                </label>
              </fieldset>
            ) : null}
            {v.edChecks ? (
              <ul className="m-0 col gap-4" style={{ padding: '12px 16px', listStyle: 'none', borderRadius: '12px', background: '#f8f0ef' }}>
                {v.edChecks?.map((k: any, i: number) => (
                  <li key={i} style={{ color: k?.fg }}>
                    {k?.mark} {k?.text}
                  </li>
                ))}
              </ul>
            ) : null}
            {v.edErr ? (
              <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde2e1', color: '#7a1712' }}>
                {v.edErr}
              </p>
            ) : null}
            <div className="row wrap gap-12">
              <button
                type="button"
                onClick={v.saveEd}
                className="inline-row middle centered w-600 border-box"
                style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '0', background: '#2a1210', color: '#ffffff' }}
              >
                Save
              </button>
              <button
                type="button"
                onClick={v.closeEd}
                className="inline-row middle centered w-600 border-box ink"
                style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
              >
                Cancel
              </button>
            </div>
          </section>
        ) : null}
      </div>
    </Shell>
  );
}
