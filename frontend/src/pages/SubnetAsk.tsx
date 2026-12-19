import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { call } from '../core/api';
import { DEM, SA_SITES } from '../core/demands';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S, nOf, readOnly, roToast, set, toast } from '../core/state';
import type { ChangeEvent } from 'react';

export interface SubnetAskState {
  env: string;
  st: boolean;
  ns: number;
  r: string[];
  on: Record<string, never>[];
  what: string;
  n: string;
  ip: string;
  fw: any[];
  why: string;
  needed: string;
  err: string;
  busy: boolean;
}

// 2.2: Ask for a subnet. People never type a VLAN or a range: the team gives a free subnet, already on the switches.
// A region first (the region of a Prism Central), then the clusters of that region; two sites when stretched.
export const SA_ROOM = (n: number) => Math.ceil(Math.max(1, n) * (DEM().subnetAsk?.grow || 1.2));

export const SA_SIZE = (need: number) => [30, 29, 28, 27, 26, 25, 24, 23, 22, 21, 20].find((p) => 2 ** (32 - p) - 3 >= need) || 20;

export class SubnetAsk extends Base<SubnetAskState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: SubnetAskState = {
    env: '',
    st: false,
    ns: 2,
    r: ['', '', '', ''],
    on: [{}, {}, {}, {}],
    what: '',
    n: '',
    ip: 'pool',
    fw: [],
    why: '',
    needed: '',
    err: '',
    busy: false,
  };
  renderVals() {
    const s = this.state,
      A = DEM().subnetAsk || { on: false, regions: [], free: [], envs: [] },
      R = A.regions,
      names = R.map((x) => x.name);
    const back = () => go('Demands');
    if (!A.on) return { off: true, on: false, back };
    const env = s.env || A.envs[0] || '',
      count = s.st ? Math.min(SA_SITES, Math.max(2, s.ns), Math.max(2, names.length)) : 1;
    // each site in a region of its own: a region taken by an earlier site is not offered again
    const regs: string[] = [];
    for (let k = 0; k < count; k++) regs.push(names.includes(s.r[k]) && !regs.includes(s.r[k]) ? s.r[k] : names.find((x) => !regs.includes(x)) || '');
    const regionAt = (i: number) => regs[i] || '';
    const picked: any[] = [];
    const sites = [0, 1, 2, 3].slice(0, count).map((i) => {
      const region = regionAt(i),
        reg = R.find((x) => x.name === region) || { clusters: [] };
      const clusters = reg.clusters.map((c: any) => {
        const on = !!(s.on[i] as any)[c.id];
        if (on) picked.push(c.id);
        return {
          domId: 'sa-c' + i + '-' + c.id,
          name: c.name,
          pc: c.pc ? '· ' + c.pc : '',
          on,
          bg: on ? '#e8edff' : '#ffffff',
          line: on ? '#2346e8' : '#dce1ee',
          toggle: () => {
            const o = s.on.slice();
            o[i] = { ...o[i], [c.id]: !on };
            this.setState({ on: o, err: '' });
          },
        };
      });
      return {
        title: s.st ? 'Site ' + (i + 1) : 'Site',
        selId: 'sa-r' + i,
        region,
        regions: names.filter((x) => !regs.slice(0, i).includes(x)).map((x) => ({ v: x, t: x })),
        canRemove: s.st && i >= 2,
        removeAria: 'Remove site ' + (i + 1),
        remove: () =>
          this.setState({
            ns: count - 1,
            r: s.r.filter((_, k) => k !== i).concat(''),
            on: s.on.filter((_, k) => k !== i).concat({}),
          }),
        clLabel: 'Clusters to apply it to, in ' + region,
        clusters,
        none: reg.clusters.length ? '' : 'No cluster in this region.',
        onRegion: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => {
          const r = [0, 1, 2, 3].map((k) => regionAt(k)),
            o = s.on.slice();
          r[i] = e.target.value;
          o[i] = {};
          this.setState({ r, on: o, err: '' });
        },
      };
    });
    const sitesOut = [0, 1, 2, 3]
      .slice(0, count)
      .map((i) => ({ region: regionAt(i), cls: (R.find((g) => g.name === regionAt(i))?.clusters || []).filter((c) => (s.on[i] as any)[(c as any).id]).map((c) => (c as any).id) }));
    const n = +s.n || 0,
      need = SA_ROOM(n || 1),
      fits = A.free.filter((f) => f.st === s.st && (!f.envs.length || f.envs.includes(env)) && f.room >= need && picked.every((id: string) => f.reach.includes(id))).length;
    const kind = s.st ? 'stretched ' : 'one-site ';
    const none = !picked.length,
      nofit = !none && !fits;
    const fwRow = (r: any, i: any) => {
      const up = (k: string) => (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
        this.setState({ fw: s.fw.map((x, j) => (j === i ? { ...x, [k]: k === 'port' ? e.target.value.replace(/\D/g, '').slice(0, 5) : e.target.value } : x)) });
      return {
        ...r,
        onTo: up('to'),
        onPort: up('port'),
        onProto: up('proto'),
        toAria: 'Row ' + (i + 1) + ', to',
        portAria: 'Row ' + (i + 1) + ', port',
        protoAria: 'Row ' + (i + 1) + ', protocol',
        rmAria: 'Remove row ' + (i + 1),
        remove: () => this.setState({ fw: s.fw.filter((_, j) => j !== i) }),
      };
    };
    const send = async (e: React.SubmitEvent<HTMLFormElement>) => {
      if (e) e.preventDefault();
      if (readOnly()) return roToast();
      const missing = sites.some((x) => !x.clusters.some((c) => c.on))
        ? s.st
          ? 'Tick at least one cluster on each site.'
          : 'Tick at least one cluster.'
        : !s.what.trim()
          ? 'Say what it is for.'
          : !(n >= 1)
            ? 'About how many machines: a number, such as 40.'
            : s.why.trim().length < 10
              ? 'Why: a sentence, ten characters or more.'
              : '';
      if (missing) return this.setState({ err: missing });
      this.setState({ busy: true, err: '' });
      try {
        const d = await call('POST', '/api/subnet-requests', {
          env,
          st: s.st,
          sites: sitesOut,
          ip: s.ip,
          needed: s.needed || null,
          answers: {
            what: s.what.trim(),
            n,
            why: s.why.trim(),
            fw: s.fw.filter((r) => r.to.trim() || r.port).map((r) => ({ to: r.to.trim(), port: r.port, proto: r.proto })),
          },
        });
        if (d.state) set(d.state);
        toast((d.num || 'The demand') + ' sent: ' + (A.approve ? 'a manager approves first' : 'the team takes it from here'));
        S.demOpen = d.id;
        go('Demands');
      } catch (x) {
        this.setState({ err: errorText(x), busy: false });
      }
    };
    return {
      on: true,
      off: false,
      back,
      submit: send,
      env,
      envOpts: A.envs.map((x) => ({ v: x, t: x })),
      onEnv: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ env: e.target.value }),
      oneOn: !s.st,
      stOn: s.st,
      oneBg: s.st ? 'transparent' : '#ffffff',
      stBg: s.st ? '#ffffff' : 'transparent',
      oneFw: s.st ? 500 : 650,
      stFw: s.st ? 650 : 500,
      toOne: () => this.setState({ st: false, err: '' }),
      toSt: () => this.setState({ st: true, err: '' }),
      whereHelp: s.st
        ? 'Your VMs keep the same addresses on every site: the two production sites, and a third or fourth if needed (a witness site, a cloud). For each site, pick a region, then its clusters.'
        : 'Pick the region, then the clusters where your VMs run.',
      canAdd: s.st && count < Math.min(SA_SITES, names.length),
      addSite: () => this.setState({ ns: count + 1 }),
      addHelp: 'Up to ' + SA_SITES + ' sites, each in a region of its own.',
      sites,
      what: s.what,
      onWhat: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ what: e.target.value }),
      n: s.n,
      onN: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ n: e.target.value.replace(/\D/g, '').slice(0, 4) }),
      sizeLine: n
        ? 'Room for about ' + need + ' addresses (your machines and a fifth more to grow): a /' + SA_SIZE(need) + ' or larger.'
        : 'The team gives a subnet with room for them, and a fifth more to grow.',
      ipPool: s.ip === 'pool',
      ipFixed: s.ip === 'fixed',
      pickPool: () => this.setState({ ip: 'pool' }),
      pickFixed: () => this.setState({ ip: 'fixed' }),
      fw: s.fw.map(fwRow),
      addRow: () => this.setState({ fw: s.fw.concat({ to: '', port: '', proto: 'TCP' }) }),
      full: s.fw.length >= 20,
      why: s.why,
      onWhy: (e: React.ChangeEvent<HTMLTextAreaElement, HTMLTextAreaElement>) => this.setState({ why: e.target.value }),
      needed: s.needed,
      onNeeded: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ needed: e.target.value }),
      err: s.err,
      busy: s.busy,
      after: 'Answered by ' + (A.teamName || 'the admins') + (A.approve ? ', after a manager approves' : '') + (A.time ? ' · usually ' + A.time : ''),
      fitBg: nofit ? '#fff4d6' : '#eef1f8',
      fitLine: none ? 'Tick at least one cluster.' : nofit ? 'No free ' + kind + 'subnet fits yet.' : nOf(fits, 'free ' + kind + 'subnet fits', 'free ' + kind + 'subnets fit') + ' what you ticked.',
      fitHelp: nofit
        ? 'Send it anyway: the team adds one, or tells you why not.'
        : s.st
          ? 'Stretched subnets go only to stretched demands. The team picks one after approval.'
          : 'The team picks one after approval.',
      nextSteps: (A.approve ? ['A manager approves.'] : []).concat([
        (A.teamName || 'The admins') + ' give' + (A.teamName ? 's' : '') + ' you a free subnet that reaches every cluster you ticked.',
        'You get its VLAN, its range and its gateway, in My demands.',
      ]),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<SubnetAsk['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="Demands" v={v as any}>
      <div className="body">
        {v.off ? (
          <section className="col gap-16">
            <h1 className="h1">Ask for a subnet</h1>
            <p className="m-0 muted">The admins do not offer this form yet. They turn it on in Administration, Network, Free subnets.</p>
            <div>
              <button
                type="button"
                onClick={v.back}
                className="inline-row middle centered w-600 border-box ink"
                style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '1px solid #dce1ee', background: '#ffffff' }}
              >
                Back to IT demands
              </button>
            </div>
          </section>
        ) : null}
        {v.on ? (
          <>
            <div className="row wrap top gap-16">
              <div style={{ flex: '1 1 360px' }}>
                <div className="fs-14 muted">IT demands › Forms › Network</div>
                <h1 className="w-700" style={{ margin: '4px 0 0', fontSize: '32px', lineHeight: '1.15', letterSpacing: '-0.02em' }}>
                  Ask for a subnet
                </h1>
                <p className="muted" style={{ margin: '6px 0 0', maxWidth: '760px' }}>
                  A subnet that is already on the switches, ready for your VMs. Say where and for how many machines: the team gives you a free one. You never type a VLAN or a range.
                </p>
              </div>
              <button
                type="button"
                onClick={v.back}
                className="inline-row middle centered w-600 border-box ink"
                style={{ minHeight: '46px', padding: '0 20px', borderRadius: '12px', border: '1px solid #dce1ee', background: '#ffffff' }}
              >
                Back to the forms
              </button>
            </div>
            <div className="row wrap gap-28 top">
              <form onSubmit={v.submit} className="min-0 col m-0" style={{ flex: '1 1 560px', maxWidth: '760px', gap: '22px' }}>
                <div className="col gap-6">
                  <label htmlFor="sa-env" className="w-500">
                    Environment
                  </label>
                  <select id="sa-env" value={v.env} onChange={v.onEnv} className="field" style={{ maxWidth: '320px' }}>
                    {v.envOpts?.map((o, i) => (
                      <option key={i} value={o?.v}>
                        {o?.t}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="col gap-8">
                  <span id="sa-where" className="w-500">
                    Where it must work
                  </span>
                  <div role="group" aria-labelledby="sa-where" className="inline-row wrap gap-4" style={{ padding: '4px', borderRadius: '14px', background: '#eef1f8', alignSelf: 'flex-start' }}>
                    <button
                      type="button"
                      aria-pressed={v.oneOn}
                      onClick={v.toOne}
                      style={{
                        minHeight: '44px',
                        padding: '0 16px',
                        border: '0',
                        borderRadius: '10px',
                        background: v.oneBg,
                        color: '#101a3a',
                        font: 'inherit',
                        fontWeight: v.oneFw,
                      }}
                    >
                      On one site
                    </button>
                    <button
                      type="button"
                      aria-pressed={v.stOn}
                      onClick={v.toSt}
                      style={{
                        minHeight: '44px',
                        padding: '0 16px',
                        border: '0',
                        borderRadius: '10px',
                        background: v.stBg,
                        color: '#101a3a',
                        font: 'inherit',
                        fontWeight: v.stFw,
                      }}
                    >
                      Stretched across sites
                    </button>
                  </div>
                  <span className="fs-14 muted">{v.whereHelp}</span>
                </div>
                {v.sites?.map((si, i) => (
                  <fieldset key={i} className="m-0 col gap-14 min-0" style={{ border: '1px solid #dce1ee', borderRadius: '16px', padding: '18px 20px' }}>
                    <legend className="w-650" style={{ padding: '0 6px' }}>
                      {si?.title}
                    </legend>
                    {si?.canRemove ? (
                      <div>
                        <button
                          type="button"
                          onClick={si?.remove}
                          aria-label={si?.removeAria}
                          className="accent"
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
                        {si?.regions?.map((o, i) => (
                          <option key={i} value={o?.v}>
                            {o?.t}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="col gap-8">
                      <span className="w-500">{si?.clLabel}</span>
                      <div className="row wrap gap-10">
                        {si?.clusters?.map((c, i) => (
                          <label
                            key={i}
                            htmlFor={c?.domId}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '10px',
                              minHeight: '46px',
                              padding: '0 16px',
                              borderRadius: '12px',
                              background: c?.bg,
                              border: `1px solid ${c?.line ?? ''}`,
                            }}
                          >
                            <input id={c?.domId} type="checkbox" checked={c?.on} onChange={c?.toggle} className="check" />
                            <span>
                              <span className="w-600">{c?.name}</span> <span className="muted fs-14">{c?.pc}</span>
                            </span>
                          </label>
                        ))}
                      </div>
                      {si?.none ? <span className="muted">{si?.none}</span> : null}
                    </div>
                  </fieldset>
                ))}
                {v.canAdd ? (
                  <div className="row wrap middle gap-12">
                    <button
                      type="button"
                      onClick={v.addSite}
                      className="inline-row middle gap-8 w-600 border-box ink"
                      style={{ minHeight: '44px', padding: '0 16px', borderRadius: '12px', border: '1px solid #dce1ee', background: '#ffffff' }}
                    >
                      <Icon name="plus" size={18} />
                      Add a site
                    </button>
                    <span className="fs-14 muted">{v.addHelp}</span>
                  </div>
                ) : null}
                <div className="row wrap gap-16">
                  <div className="min-0 col gap-6" style={{ flex: '2 1 260px' }}>
                    <label htmlFor="sa-what" className="w-500">
                      What it is for
                    </label>
                    <input id="sa-what" type="text" value={v.what} onChange={v.onWhat} maxLength={'80' as any} placeholder="Such as Billing, front end" className="field" />
                  </div>
                  <div className="min-0 col gap-6" style={{ flex: '1 1 200px' }}>
                    <label htmlFor="sa-n" className="w-500">
                      About how many machines
                    </label>
                    <input id="sa-n" type="text" inputMode="numeric" value={v.n} onChange={v.onN} aria-describedby="sa-size" className="field" />
                  </div>
                </div>
                <p id="sa-size" className="fs-14 muted" style={{ margin: '-10px 0 0' }}>
                  {v.sizeLine}
                </p>
                <fieldset className="group min-0 col gap-8">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                    Addresses of the VMs
                  </legend>
                  <label htmlFor="sa-pool" className="option">
                    <input id="sa-pool" type="radio" name="sa-ip" checked={v.ipPool} onChange={v.pickPool} className="check" />
                    From the cluster pool (IPAM): each VM gets one by itself
                  </label>
                  <label htmlFor="sa-fixed" className="option">
                    <input id="sa-fixed" type="radio" name="sa-ip" checked={v.ipFixed} onChange={v.pickFixed} className="check" />
                    Fixed: we set the address of each VM
                  </label>
                </fieldset>
                <fieldset className="group min-0 col gap-8">
                  <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                    Firewall openings<span className="w-400 muted">{' (optional)'}</span>
                  </legend>
                  <div className="scroll-x">
                    <table className="left" style={{ width: '100%', minWidth: '520px', borderCollapse: 'collapse' }}>
                      <thead>
                        <tr>
                          <th scope="col" className="fs-14 w-500 muted" style={{ padding: '6px', borderBottom: '1px solid #dce1ee' }}>
                            To
                          </th>
                          <th scope="col" className="fs-14 w-500 muted" style={{ padding: '6px', borderBottom: '1px solid #dce1ee' }}>
                            Port
                          </th>
                          <th scope="col" className="fs-14 w-500 muted" style={{ padding: '6px', borderBottom: '1px solid #dce1ee' }}>
                            Protocol
                          </th>
                          <th scope="col" style={{ padding: '6px', borderBottom: '1px solid #dce1ee' }}>
                            <span className="off">Remove</span>
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {v.fw?.map((r: any, i) => (
                          <tr key={i}>
                            <td style={{ padding: '6px', borderBottom: '1px solid #dce1ee' }}>
                              <input
                                type="text"
                                aria-label={r?.toAria}
                                value={r?.to}
                                onChange={r?.onTo}
                                maxLength={'200' as any}
                                className="border-box same-font ink"
                                style={{
                                  width: '100%',
                                  minHeight: '40px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #8a94b3',
                                  borderRadius: '12px',
                                }}
                              />
                            </td>
                            <td style={{ padding: '6px', borderBottom: '1px solid #dce1ee', width: '120px' }}>
                              <input
                                type="text"
                                inputMode="numeric"
                                aria-label={r?.portAria}
                                value={r?.port}
                                onChange={r?.onPort}
                                maxLength={'5' as any}
                                className="border-box same-font ink"
                                style={{
                                  width: '100%',
                                  minHeight: '40px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #8a94b3',
                                  borderRadius: '12px',
                                }}
                              />
                            </td>
                            <td style={{ padding: '6px', borderBottom: '1px solid #dce1ee', width: '120px' }}>
                              <select
                                aria-label={r?.protoAria}
                                value={r?.proto}
                                onChange={r?.onProto}
                                className="border-box same-font ink"
                                style={{
                                  width: '100%',
                                  minHeight: '40px',
                                  padding: '0 12px',
                                  background: '#ffffff',
                                  border: '1px solid #8a94b3',
                                  borderRadius: '12px',
                                }}
                              >
                                <option value="TCP">TCP</option>
                                <option value="UDP">UDP</option>
                              </select>
                            </td>
                            <td style={{ padding: '6px', borderBottom: '1px solid #dce1ee', width: '44px' }}>
                              <button
                                type="button"
                                onClick={r?.remove}
                                aria-label={r?.rmAria}
                                className="muted"
                                style={{ width: '40px', height: '40px', padding: '0', border: '0', borderRadius: '10px', background: 'transparent' }}
                              >
                                <Icon name="close" size={18} />
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <div>
                    <button
                      type="button"
                      onClick={v.addRow}
                      disabled={v.full}
                      className="inline-row middle centered gap-8 w-600 border-box ink"
                      style={{ minHeight: '40px', padding: '0 14px', borderRadius: '12px', border: '1px solid #dce1ee', background: '#ffffff' }}
                    >
                      <Icon name="plus" size={18} />
                      Add a row
                    </button>
                  </div>
                </fieldset>
                <div className="col gap-6">
                  <label htmlFor="sa-why" className="w-500">
                    Why
                  </label>
                  <textarea
                    id="sa-why"
                    rows={'3' as any}
                    value={v.why}
                    onChange={v.onWhy}
                    maxLength={'4000' as any}
                    className="border-box same-font ink"
                    style={{
                      width: '100%',
                      padding: '10px 14px',
                      lineHeight: '1.5',
                      background: '#ffffff',
                      border: '1px solid #8a94b3',
                      borderRadius: '12px',
                      resize: 'vertical',
                    }}
                  />
                </div>
                <div className="col gap-6" style={{ flex: '0 1 240px', maxWidth: '240px' }}>
                  <label htmlFor="sa-needed" className="w-500">
                    Needed by<span className="w-400 muted">{' (optional)'}</span>
                  </label>
                  <input id="sa-needed" type="date" value={v.needed} onChange={v.onNeeded} className="field" />
                </div>
                {v.err ? (
                  <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde2e1', color: '#7a1712' }}>
                    {v.err}
                  </p>
                ) : null}
                <div className="row wrap middle gap-12">
                  <button
                    type="submit"
                    disabled={v.busy}
                    className="inline-row middle centered w-600 border-box"
                    style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#2346e8', color: '#ffffff' }}
                  >
                    Send the demand
                  </button>
                  <span className="muted">{v.after}</span>
                </div>
              </form>
              <aside className="min-0 col gap-16" style={{ flex: '1 1 300px', maxWidth: '440px' }}>
                <div role="status" style={{ padding: '20px', borderRadius: '16px', background: v.fitBg, display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  <span className="w-650">Today</span>
                  <span>{v.fitLine}</span>
                  <span className="fs-14 muted">{v.fitHelp}</span>
                </div>
                <div className="col gap-10" style={{ padding: '20px', borderRadius: '16px', background: '#eef1f8' }}>
                  <span className="w-650">What happens next</span>
                  <ol className="m-0 col gap-8" style={{ paddingLeft: '20px' }}>
                    {v.nextSteps?.map((t, i) => (
                      <li key={i}>{t}</li>
                    ))}
                  </ol>
                </div>
              </aside>
            </div>
          </>
        ) : null}
      </div>
    </Shell>
  );
}
