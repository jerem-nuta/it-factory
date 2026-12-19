import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call } from '../core/api';
import { agoText } from '../core/dates';
import { Base } from '../core/page';
import { short, toast } from '../core/state';
import { Values } from '../values';
import type { AddonsDone } from '../core/answers';
import type { ChangeEvent } from 'react';

export interface AddonsState {
  v: null | Addons | AddonsDone;
  err: string;
  f: any;
  fErr: string;
  busy: boolean;
}

// ---------- Administration, Add-ons (2.2): Flow logs and ZTF turned on or off through the updater; the setting of Flow logs
export const AO_PILL = {
  on: ['On', '#dff3e4', '#14532d'],
  quiet: ['On, not reporting', '#fff4d6', '#4a2f00'],
  down: ['On, not answering', '#fde8e6', '#7a0f15'],
  off: ['Off', '#eef1f8', '#55607f'],
  busy: ['Being changed', '#e3e9ff', '#10237a'],
};

export const AO_NAME: any = { flows: 'Flow logs', ztf: 'ZTF' };

export const aoNum = (n: any) => Number(n || 0).toLocaleString('en-US');

export const aoIp = (x: any) => /^(\d{1,3}\.){3}\d{1,3}$/.test(x) || /^[0-9a-f:]+$/i.test(x);

// a time of the updater (UTC, ISO), in the words of this browser: "at 08:28", or "on 16 December at 08:28"
export const aoWhen = (iso: string, old: any) => {
  const d = new Date(iso || '');
  if (isNaN(d as any)) return old ? 'at ' + old : '';
  const t = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === new Date().toDateString() ? 'at ' + t : 'on ' + d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' }) + ' at ' + t;
};

export const aoSize = (b: any) => (b >= 1073741824 ? Math.round(b / 107374182.4) / 10 + ' GB' : b >= 1048576 ? Math.round(b / 104857.6) / 10 + ' MB' : Math.round(b / 1024) + ' kB');

export class Addons extends Base<AddonsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: AddonsState = { v: null, err: '', f: null, fErr: '', busy: false };
  componentDidMount() {
    this.load();
  }
  componentWillUnmount() {
    clearTimeout((this as any).timer);
    (this as any).gone = true;
  }
  async load() {
    try {
      const v = await call('GET', '/api/addons');
      if ((this as any).gone) return;
      this.setState({ v: v as any, err: '' });
      if (v.busy && (v.jobs as any)[v.busy]) this.watch((v.jobs as any)[v.busy].id);
    } catch (e) {
      if (!(this as any).gone) this.setState({ err: errorText(e) });
    }
  }
  // the job of the updater, every 2 seconds until it ends; then the whole page again
  watch(id: string) {
    clearTimeout((this as any).timer);
    const tick = async () => {
      if ((this as any).gone) return;
      try {
        const st = await call('GET', `/api/addons/jobs/${id}`);
        const v = this.state.v;
        if (v && st.addon) this.setState({ v: { ...v, jobs: { ...(v as any).jobs, [st.addon]: st } } as any });
        if (st.state === 'running' || (st.state === 'waiting' && !(st as any).late)) (this as any).timer = setTimeout(tick, 2000);
        else this.load();
      } catch (e) {
        (this as any).timer = setTimeout(tick, 4000);
      }
    };
    tick();
  }
  async turn(name: string, how: string) {
    this.setState({ busy: true });
    const r = await act('POST', `/api/addons/${name}`, { turn: how }, AO_NAME[name] + ': turning ' + how + ' asked');
    if ((this as any).gone) return;
    const real = !!(r && r.flows); // the demo answers a change with a note, not with the page
    this.setState({ busy: false, ...(real ? { v: r } : {}) } as any);
    if (real) this.watch(r.id);
  }
  // the form of Flow logs, from the saved setting: Prism Centrals ticked when all their addresses are taken
  base() {
    const v: any = this.state.v,
      c = v!.flows.cfg,
      allow = c.allow || [],
      mine = new Set(v!.flows.pcs.flatMap((p: any) => p.ips));
    return {
      on: !!c.on,
      tcp: !!c.tcp,
      udp: !!c.udp,
      pcs: Object.fromEntries(v!.flows.pcs.map((p: any) => [p.id, p.ips.length > 0 && p.ips.every((ip: string) => allow.includes(ip))])),
      others: allow.filter((ip: string) => !mine.has(ip) || !v!.flows.pcs.some((p: any) => p.ips.includes(ip) && p.ips.every((x: any) => allow.includes(x)))),
      keep: !!c.keep,
      fw: !!c.fw,
      vm: String(c.vm),
      day: String(c.day),
    };
  }
  async saveFlows(f: any) {
    const v = this.state.v,
      others = f.others,
      bad = others.filter((x: any) => !aoIp(x)),
      n = (x: any) => (/^\d+$/.test(x) ? +x : NaN);
    if (bad.length) return this.setState({ fErr: bad.join(', ') + (bad.length > 1 ? ' are not addresses.' : ' is not an address.') });
    if (!f.tcp && !f.udp) return this.setState({ fErr: 'Tick TCP, UDP or both.' });
    if (!(n(f.vm) >= 1 && n(f.vm) <= 31)) return this.setState({ fErr: 'Detail per VM: 1 to 31 days.' });
    if (!(n(f.day) >= 7 && n(f.day) <= 400)) return this.setState({ fErr: 'Totals per day: 7 to 400 days.' });
    const allow = [...new Set([...(v! as any).flows.pcs.filter((p: any) => f.pcs[p.id]).flatMap((p: any) => p.ips), ...others])];
    this.setState({ busy: true, fErr: '' });
    try {
      const r = await call('PUT', '/api/flows-settings', { on: f.on, tcp: f.tcp, udp: f.udp, allow, vm: n(f.vm), day: n(f.day), keep: !!f.keep, fw: !!f.fw });
      if (r && r.flows) toast('Flow logs saved: the receiver takes them within a minute');
      this.setState({ ...(r && r.flows ? { v: r } : {}), f: null, busy: false } as any);
    } catch (e) {
      this.setState({ busy: false, fErr: errorText(e) });
    }
  }
  job(k: string) {
    const st = (this.state.v! as any).jobs?.[k];
    if (!st) return { has: false };
    const what = 'Turning ' + AO_NAME[k] + ' ' + st.turn,
      lines = (st.lines || []).slice(-40).join('\n'),
      running = st.state === 'running',
      waiting = st.state === 'waiting',
      ok = st.state === 'done';
    return {
      has: true,
      title: waiting
        ? what + (st.late ? ': the updater has not picked it up in 2 minutes' : ': waiting for the updater')
        : running
          ? what + ': running since ' + aoWhen(st.startedAt, st.started).replace(/^at |^on /, '')
          : ok
            ? AO_NAME[k] + ' turned ' + st.turn + ' ' + aoWhen(st.endedAt, st.ended) + (st.by ? ', asked by ' + short(st.by) : '')
            : what + ' failed ' + aoWhen(st.endedAt, st.ended) + '. ' + (st.error || 'What the script printed says why.'),
      hint:
        waiting && st.late
          ? 'Is its service on? On the server:'
          : running
            ? k === 'ztf' && st.turn === 'on'
              ? 'The first build takes 10 to 20 minutes. You can leave this page.'
              : 'The last lines of the script, as they come.'
            : '',
      late: waiting && !!st.late,
      bg: ok ? '#eef7f0' : st.state === 'failed' ? '#fde8e6' : '#f8f0ef',
      open: (running || st.state === 'failed') && !!lines,
      closed: ok && !!lines,
      lines,
      aria: 'What the script printed',
    };
  }
  renderVals() {
    const s = this.state,
      v: any = s.v;
    if (!v) return { cantAsk: false, err: s.err, fl: { pcs: [], stats: [], rows: [], job: {} }, zt: { job: {} }, mon: {}, reload: () => this.load() };
    const app = v.app || '/opt/it-factory',
      fv = v.flows,
      zv = v.ztf,
      f = s.f || this.base(),
      up = (o: { pcs: Record<string, never> }) => this.setState({ f: { ...f, ...o }, fErr: '' }),
      changed = !!s.f && JSON.stringify(s.f) !== JSON.stringify(this.base()),
      st = fv.status,
      names = Object.fromEntries(fv.pcs.flatMap((p: any) => p.ips.map((ip: string) => [ip, p.name]))),
      allow = fv.cfg.allow || [],
      ago = (sec: any) => (sec < 90 ? Math.round(sec) + ' seconds ago' : sec < 5400 ? Math.round(sec / 60) + ' minutes ago' : Math.round(sec / 3600) + ' hours ago'),
      busyNow = !!v.busy || s.busy,
      turnOf = (k: string, on: any) => ({
        name: AO_NAME[k],
        showOn: v.can && !on,
        showOff: v.can && on,
        turnOn: () => this.turn(k, 'on'),
        turnOff: () => this.turn(k, 'off'),
        cantTurn: busyNow,
      }),
      pillOf = (k: string) => {
        const [pill, pillBg, pillFg] = (AO_PILL as any)[k];
        return { pill, pillBg, pillFg };
      },
      flState = v.busy === 'flows' ? 'busy' : !fv.on ? 'off' : fv.reporting ? 'on' : 'quiet',
      ztState = v.busy === 'ztf' ? 'busy' : !zv.on ? 'off' : zv.health ? 'on' : 'down',
      transport = [fv.cfg.tcp && 'TCP', fv.cfg.udp && 'UDP'].filter(Boolean).join(' and ') || 'none',
      refusedNow = Object.entries((st && st.refused) || {}).filter(([ip]) => !allow.includes(ip)), // allowed since: gone at once
      rows = [...new Set([...allow, ...Object.keys((st && st.senders) || {})])].map((ip: string) => {
        const x = (st && st.senders)?.[ip];
        return {
          name: names[ip] || 'Another address',
          ip,
          last: x ? agoText(x.last) : st ? 'Nothing received' : '–',
          hint: !x && st ? 'Set its syslog server: the steps are below.' : '',
          n: x ? aoNum(x.n) : '–',
          bad: x ? aoNum(x.bad) : '–',
        };
      });
    return {
      cantAsk: !v.can,
      why: v.why,
      install: 'cd ' + app + '\nsudo bash scripts/install-updater.sh',
      err: s.err,
      reload: () => this.load(),
      fl: {
        ...pillOf(flState),
        ...turnOf('flows', fv.on),
        job: this.job('flows'),
        listen: fv.on ? 'The container listens on ' + (fv.address || 'the address of the server') + ', port ' + fv.port + ', TCP and UDP. It takes lines by ' + transport + '.' : '',
        rcv: f.on,
        onRcv: (e: ChangeEvent<HTMLInputElement>) => up({ on: e.target.checked } as any),
        tcp: f.tcp,
        onTcp: (e: ChangeEvent<HTMLInputElement>) => up({ tcp: e.target.checked } as any),
        udp: f.udp,
        onUdp: (e: ChangeEvent<HTMLInputElement>) => up({ udp: e.target.checked } as any),
        // 2.3: Keep in step with Components, the firewall, the refused senders
        keep: !!f.keep,
        onKeep: (e: ChangeEvent<HTMLInputElement>) => up({ keep: e.target.checked } as any),
        fw: !!f.fw,
        onFw: (e: ChangeEvent<HTMLInputElement>) => up({ fw: e.target.checked } as any),
        hasRefused: refusedNow.length > 0,
        refused: refusedNow
          .sort((a, b) => (b as any)[1].n - (a as any)[1].n)
          .slice(0, 30)
          .map(([ip, x]) => ({
            ip,
            name: names[ip] ? names[ip] + ' (Prism Central in Components)' : 'Not in Components',
            n: aoNum((x as any).n),
            last: agoText((x as any).last),
            cant: s.busy || !!f.keep,
            aria: 'Allow ' + ip,
            allow: () => {
              const pc = fv.pcs.find((p: any) => p.ips.includes(ip));
              this.saveFlows(pc ? { ...f, pcs: { ...f.pcs, [pc.id]: true } } : { ...f, others: f.others.concat(ip) });
            },
          })),
        pcs: fv.pcs.map((p: any) => ({
          name: p.name,
          ips: p.ips.length ? p.ips.join(', ') : 'No address in Components: give it under Other addresses.',
          on: f.keep ? p.ips.length > 0 : !!f.pcs[p.id],
          cant: !p.ips.length || !!f.keep,
          pick: (e: ChangeEvent<HTMLInputElement>) => up({ pcs: { ...f.pcs, [p.id]: e.target.checked } }),
        })),
        noPcs: !fv.pcs.length,
        others: (
          <Values
            id="ao-oth"
            one="Other address"
            many="Other addresses"
            add="Add an address"
            list={f.others}
            onList={(l: any) => up({ others: l } as any)}
            most={60}
            wrong={(x: any) => (aoIp(x) ? '' : x + ' is not an address.')}
          />
        ),
        vm: f.vm,
        onVm: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ vm: e.target.value.trim() } as any),
        day: f.day,
        onDay: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ day: e.target.value.trim() } as any),
        size: 'Kept now: ' + aoSize(fv.size || 0) + '. At 10,000 VMs, about 250 MB with 14 and 90 days.',
        err: s.fErr,
        save: () => this.saveFlows(f),
        cantSave: !changed || s.busy,
        changed,
        undo: () => this.setState({ f: null, fErr: '' }),
        report: !st
          ? fv.on
            ? 'The receiver has not reported yet: it does once a minute, once it reads the database.'
            : 'Nothing received yet: turn Flow logs on.'
          : 'Last report ' +
            ago(fv.age) +
            (fv.reporting ? '.' : ': the receiver has stopped reporting. Is the container on?') +
            ' Counted since ' +
            new Date(st.since).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) +
            '.',
        hasStats: !!st,
        stats: st
          ? [
              {
                k: 'Lines a second',
                v: String(st.rate),
                hint: 'Peak ' + st.peak + (st.peakAt ? ' at ' + new Date(st.peakAt).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : ''),
              },
              { k: 'Lines read', v: aoNum(st.lines), hint: 'Each read, counted and forgotten' },
              { k: 'Not understood', v: aoNum(st.bad), hint: 'The last ones are below' },
              { k: 'From other addresses', v: aoNum(st.others), hint: st.lastOther ? 'Last from ' + st.lastOther : 'Dropped and counted' },
              { k: 'Dropped while off', v: aoNum(st.off), hint: 'Receive off, or its transport unticked' },
            ].concat(st.folded ? [{ k: 'Folded', v: aoNum(st.folded), hint: 'Past 100,000 totals in a minute' }] : [])
          : [],
        hasRows: rows.length > 0,
        rows,
        hasSamples: !!(st && st.samples && st.samples.length),
        samples: st && st.samples ? st.samples.join('\n') : '',
        address: fv.address || 'the address of this server',
        port: fv.port,
        transport: fv.cfg.tcp ? 'TCP' : 'UDP',
        hand: 'cd ' + app + '\nsudo bash scripts/setup-flows.sh\n# or, to turn it off:\nsudo bash scripts/setup-flows.sh off',
      },
      zt: {
        ...pillOf(ztState),
        ...turnOf('ztf', zv.on),
        job: this.job('ztf'),
        health: zv.health
          ? 'ZTF answers: ' + (zv.health.ztf || 'version not shown') + '. ' + (zv.health.running ? zv.health.running + ' job' + (zv.health.running > 1 ? 's' : '') + ' running.' : 'No job running.')
          : zv.on
            ? 'ZTF does not answer: ' + zv.why
            : 'Off: clusters deployed with ZTF cannot be deployed or ended.',
        warn: zv.on && !zv.token ? 'The token IT Factory gives ZTF is missing on this server: turn ZTF on again.' : '',
        source: zv.base ? 'Built from ' + zv.base + ', kept in your registry (ZTF_BASE_IMAGE in .env).' : zv.image ? 'Image ' + zv.image + ', built from GitHub.' : '',
        github: !zv.base && !zv.on,
        used: zv.used.length ? 'Clusters deployed with ZTF: ' + zv.used.join(', ') + '.' : 'No cluster that can be booked is deployed with ZTF yet (Administration, Cluster deployment).',
        hand: 'cd ' + app + '\nsudo bash scripts/setup-ztf.sh\n# or, to turn it off:\nsudo bash scripts/setup-ztf.sh off',
      },
      mon: {
        ...pillOf(v.monitoring ? 'on' : 'off'),
        hand: 'cd ' + app + '\nsudo bash scripts/setup-monitoring.sh',
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Addons['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="Addons" v={v as any}>
      <div aria-hidden="true" style={{ height: '10px', background: 'repeating-linear-gradient(135deg, #f5b301 0 14px, #2a1210 14px 28px)' }} />
      <div className="w-500" style={{ padding: '10px 36px', background: '#ffe2a3', color: '#4a2f00' }}>
        Maintenance area. Changes here apply to every server of IT Factory.
      </div>
      <div className="grow border-box col" style={{ padding: '32px 36px 36px', gap: '22px' }}>
        <div>
          <h1 className="h1">Add-ons</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '820px' }}>
            Parts of IT Factory that run next to it, each in its own container, only when turned on. Turning one on or off runs its setup script on the server, through the updater: nothing else is
            run.
          </p>
        </div>
        {v.cantAsk ? (
          <section aria-labelledby="ao-u" className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px', borderColor: '#d98f00', background: '#fffaf0' }}>
            <h2 id="ao-u" className="m-0 w-650" style={{ fontSize: '19px' }}>
              The updater cannot do it yet
            </h2>
            <p className="m-0">
              {v.why}
              {' It is the root service of the server that installs updates: it runs only the setup scripts of the add-ons, never a command typed here.'}
            </p>
            <pre
              className="m-0 scroll-x break"
              style={{
                padding: '12px 14px',
                borderRadius: '12px',
                background: '#2a1514',
                color: '#fbeceb',
                font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                whiteSpace: 'pre-wrap',
              }}
            >
              {v.install}
            </pre>
            <p className="m-0 fs-14 muted">Until then, each add-on can be turned on or off on the server: open "On the server instead" below.</p>
          </section>
        ) : null}
        {v.err ? (
          <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
            {v.err}
          </p>
        ) : null}
        <section aria-labelledby="ao-f" className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <div className="row wrap middle" style={{ gap: '10px 14px' }}>
            <h2 id="ao-f" className="m-0 w-650" style={{ fontSize: '19px', flex: '1 1 240px' }}>
              Flow logs
            </h2>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                minHeight: '28px',
                padding: '0 12px',
                borderRadius: '999px',
                fontSize: '14px',
                fontWeight: '600',
                whiteSpace: 'nowrap',
                background: (v.fl as any)?.pillBg,
                color: (v.fl as any)?.pillFg,
              }}
            >
              {(v.fl as any)?.pill}
            </span>
            {(v.fl as any)?.showOn ? (
              <button
                type="button"
                onClick={(v.fl as any)?.turnOn}
                disabled={(v.fl as any)?.cantTurn}
                aria-label={`Turn ${(v.fl as any)?.name ?? ''} on`}
                className="w-600"
                style={{ minHeight: '46px', padding: '0 22px', border: '0', borderRadius: '12px', background: '#b3161f', color: '#ffffff' }}
              >
                Turn on
              </button>
            ) : null}
            {(v.fl as any)?.showOff ? (
              <button
                type="button"
                onClick={(v.fl as any)?.turnOff}
                disabled={(v.fl as any)?.cantTurn}
                aria-label={`Turn ${(v.fl as any)?.name ?? ''} off`}
                className="bad w-600"
                style={{ minHeight: '46px', padding: '0 18px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff' }}
              >
                Turn off
              </button>
            ) : null}
          </div>
          <p className="m-0 fs-14 muted">
            The hit logs of Flow Network Security, sent by each Prism Central over syslog to the container it-factory-flows. IT Factory keeps totals per VM, port and policy for VM traffic on the
            Dependency map and on each VM's page. Each line is read, counted and forgotten.
          </p>
          {(v.fl?.job as any)?.has ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '14px', borderRadius: '12px', background: (v.fl?.job as any)?.bg }}>
              <p role="status" className="m-0 w-600">
                {(v.fl?.job as any)?.title}
              </p>
              {(v.fl?.job as any)?.hint ? <p className="m-0 fs-14 muted">{(v.fl?.job as any)?.hint}</p> : null}
              {(v.fl?.job as any)?.late ? (
                <pre
                  className="m-0 scroll-x break"
                  style={{
                    padding: '12px 14px',
                    borderRadius: '12px',
                    background: '#2a1514',
                    color: '#fbeceb',
                    font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  sudo systemctl status it-factory-updater.path sudo journalctl -u it-factory-updater -n 50
                </pre>
              ) : null}
              {(v.fl?.job as any)?.open ? (
                <pre
                  aria-label={(v.fl?.job as any)?.aria}
                  className="m-0 scroll-x break"
                  style={{
                    padding: '12px 14px',
                    borderRadius: '12px',
                    background: '#2a1514',
                    color: '#fbeceb',
                    font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                    whiteSpace: 'pre-wrap',
                    maxHeight: '360px',
                    overflowY: 'auto',
                  }}
                >
                  {(v.fl?.job as any)?.lines}
                </pre>
              ) : null}
              {(v.fl?.job as any)?.closed ? (
                <details>
                  <summary className="w-600" style={{ cursor: 'pointer', minHeight: '32px' }}>
                    What the script printed
                  </summary>
                  <pre
                    className="m-0 scroll-x break"
                    style={{
                      padding: '12px 14px',
                      borderRadius: '12px',
                      background: '#2a1514',
                      color: '#fbeceb',
                      font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                      whiteSpace: 'pre-wrap',
                      marginTop: '8px',
                      maxHeight: '360px',
                      overflowY: 'auto',
                    }}
                  >
                    {(v.fl?.job as any)?.lines}
                  </pre>
                </details>
              ) : null}
            </div>
          ) : null}
          {(v.fl as any)?.listen ? <p className="m-0">{(v.fl as any)?.listen}</p> : null}
          <h3 className="w-650" style={{ margin: '6px 0 0', fontSize: '16px' }}>
            Receiver
          </h3>
          <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
            <input
              type="checkbox"
              checked={(v.fl as any)?.rcv}
              onChange={(v.fl as any)?.onRcv}
              className="fixed-size"
              style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
            />
            <span>
              <span className="w-600">Receive the hit logs</span>
              <span className="block fs-14 muted">Off: the container stays, and drops and counts what comes.</span>
            </span>
          </label>
          <fieldset className="group col gap-8">
            <legend className="w-600" style={{ marginBottom: '6px' }}>
              Transport
            </legend>
            <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
              <input
                type="checkbox"
                checked={(v.fl as any)?.tcp}
                onChange={(v.fl as any)?.onTcp}
                className="fixed-size"
                style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
              />
              <span>
                <span className="w-600">TCP</span>
                <span className="block fs-14 muted">Recommended: no line is lost on the way.</span>
              </span>
            </label>
            <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
              <input
                type="checkbox"
                checked={(v.fl as any)?.udp}
                onChange={(v.fl as any)?.onUdp}
                className="fixed-size"
                style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
              />
              <span>
                <span className="w-600">UDP</span>
                <span className="block fs-14 muted">A line lost on the way is never known. Neither has TLS: the lines stay inside the lab.</span>
              </span>
            </label>
          </fieldset>
          <fieldset className="group col gap-8">
            <legend className="w-600" style={{ marginBottom: '6px' }}>
              Take lines only from
            </legend>
            <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
              <input
                type="checkbox"
                checked={(v.fl as any)?.keep}
                onChange={(v.fl as any)?.onKeep}
                className="fixed-size"
                style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
              />
              <span>
                <span className="w-600">Keep in step with Components</span>
                <span className="block fs-14 muted">
                  Off: a Prism Central an admin adds in Components is not read until you tick it here. On: every Prism Central of Components, and only those, checked each minute.
                </span>
              </span>
            </label>
            {v.fl?.pcs?.map((p: any, i: number) => (
              <label key={i} className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                <input
                  type="checkbox"
                  checked={p?.on}
                  onChange={p?.pick}
                  disabled={p?.cant}
                  className="fixed-size"
                  style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
                />
                <span>
                  <span className="w-600">{p?.name}</span>
                  <span className="block fs-14 muted">{p?.ips}</span>
                </span>
              </label>
            ))}
            {(v.fl as any)?.noPcs ? <p className="m-0">No Prism Central in Components yet: give its addresses below, or add it in Components.</p> : null}
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="ao-oth" className="w-500">
                  Other addresses
                </label>
                {(v.fl as any)?.others}
                <span className="fs-14 muted">One address in each box. Such as each VM of a Prism Central with three VMs, when Components has only its virtual IP.</span>
              </div>
            </div>
            <p className="m-0 fs-14 muted">Docker publishes the port past firewalld, so this list is the check: lines from any other address are dropped and counted.</p>
            <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
              <input
                type="checkbox"
                checked={(v.fl as any)?.fw}
                onChange={(v.fl as any)?.onFw}
                className="fixed-size"
                style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
              />
              <span>
                <span className="w-600">Also drop them in the firewall of each server</span>
                <span className="block fs-14 muted">
                  In DOCKER-USER, where Docker looks first, on every IT Factory server whose Flow logs are on. Then a refused sender never reaches the receiver, so it is no longer listed below: turn
                  it on once the list is right.
                </span>
              </span>
            </label>
          </fieldset>
          {(v.fl as any)?.hasRefused ? (
            <div className="col gap-8">
              <h3 className="w-650" style={{ margin: '6px 0 0', fontSize: '16px' }}>
                Refused senders
              </h3>
              <p className="m-0 fs-14 muted">Lines from these addresses were dropped and counted: a Prism Central set up but not allowed shows here. Allow saves at once.</p>
              <div className="scroll-x" style={{ border: '1px solid #ecd9d7', borderRadius: '14px' }}>
                <table className="t fs-15" style={{ width: '100%' }}>
                  <thead>
                    <tr>
                      <th className="left w-500 muted" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                        Address
                      </th>
                      <th className="left w-500 muted" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                        What it is
                      </th>
                      <th className="right w-500 muted" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                        Lines refused
                      </th>
                      <th className="left w-500 muted" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                        Last
                      </th>
                      <th style={{ borderBottom: '1px solid #ecd9d7' }} />
                    </tr>
                  </thead>
                  <tbody>
                    {(v.fl as any)?.refused?.map((r: any, i: number) => (
                      <tr key={i}>
                        <td className="mono" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                          {r?.ip}
                        </td>
                        <td style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>{r?.name}</td>
                        <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                          {r?.n}
                        </td>
                        <td style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>{r?.last}</td>
                        <td className="right" style={{ padding: '8px 12px', borderBottom: '1px solid #ecd9d7' }}>
                          <button
                            type="button"
                            onClick={r?.allow}
                            disabled={r?.cant}
                            aria-label={r?.aria}
                            className="w-600"
                            style={{ minHeight: '38px', padding: '0 14px', borderRadius: '10px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                          >
                            Allow
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}
          <h3 className="w-650" style={{ margin: '6px 0 0', fontSize: '16px' }}>
            What is kept
          </h3>
          <div className="row wrap gap-12">
            <div className="min-0 col gap-6" style={{ flex: '0 1 220px' }}>
              <label htmlFor="ao-vm" className="w-500">
                Detail per VM, kept
              </label>
              <input
                id="ao-vm"
                type="text"
                inputMode="numeric"
                autoComplete="off"
                value={(v.fl as any)?.vm}
                onChange={(v.fl as any)?.onVm}
                className="border-box same-font mono"
                style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
              />
              <span className="fs-14 muted">Days, 1 to 31. Totals per hour.</span>
            </div>
            <div className="min-0 col gap-6" style={{ flex: '0 1 220px' }}>
              <label htmlFor="ao-day" className="w-500">
                Totals per day, kept
              </label>
              <input
                id="ao-day"
                type="text"
                inputMode="numeric"
                autoComplete="off"
                value={(v.fl as any)?.day}
                onChange={(v.fl as any)?.onDay}
                className="border-box same-font mono"
                style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
              />
              <span className="fs-14 muted">Days, 7 to 400.</span>
            </div>
          </div>
          <p className="m-0 fs-14 muted">{(v.fl as any)?.size}</p>
          {(v.fl as any)?.err ? (
            <p role="alert" className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
              {(v.fl as any)?.err}
            </p>
          ) : null}
          <div className="row wrap gap-12">
            <button
              type="button"
              onClick={(v.fl as any)?.save}
              disabled={(v.fl as any)?.cantSave}
              className="w-600"
              style={{ minHeight: '46px', padding: '0 22px', border: '0', borderRadius: '12px', background: '#b3161f', color: '#ffffff' }}
            >
              Save
            </button>
            {(v.fl as any)?.changed ? (
              <button
                type="button"
                onClick={(v.fl as any)?.undo}
                className="bad w-600"
                style={{ minHeight: '46px', padding: '0 18px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff' }}
              >
                Cancel
              </button>
            ) : null}
          </div>
          <p className="m-0 fs-14 muted">The receiver reads this again each minute: no restart.</p>
          <div className="row wrap middle" style={{ gap: '10px 14px', marginTop: '6px' }}>
            <h3 className="w-650 m-0" style={{ fontSize: '16px', flex: '1 1 240px' }}>
              Health
            </h3>
            <button type="button" onClick={v.reload} className="bad w-600" style={{ padding: '0 18px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff', minHeight: '40px' }}>
              Read again
            </button>
          </div>
          <p className="m-0">{(v.fl as any)?.report}</p>
          {(v.fl as any)?.hasStats ? (
            <div className="row wrap gap-12">
              {v.fl?.stats?.map((x, i) => (
                <div key={i} className="min-0 col gap-2" style={{ flex: '1 1 170px', padding: '12px 14px', border: '1px solid #ecd9d7', borderRadius: '12px' }}>
                  <span className="fs-14 muted">{x?.k}</span>
                  <span className="w-700" style={{ fontSize: '22px' }}>
                    {x?.v}
                  </span>
                  <span className="fs-14 muted">{x?.hint}</span>
                </div>
              ))}
            </div>
          ) : null}
          {(v.fl as any)?.hasRows ? (
            <div className="scroll-x">
              <table style={{ width: '100%', minWidth: '620px', borderCollapse: 'collapse' }}>
                <caption className="left fs-14 muted" style={{ paddingBottom: '6px' }}>
                  Each address it takes lines from
                </caption>
                <thead>
                  <tr>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Prism Central
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Last line
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Lines
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Not understood
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.fl?.rows?.map((r, i) => (
                    <tr key={i}>
                      <th scope="row" className="v-top left" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        <span className="w-600">{r?.name}</span>
                        <span className="block fs-14 muted mono">{r?.ip}</span>
                      </th>
                      <td className="v-top" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.last}
                        {r?.hint ? <span className="block fs-14 muted">{r?.hint}</span> : null}
                      </td>
                      <td className="v-top" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.n}
                      </td>
                      <td className="v-top" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.bad}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {(v.fl as any)?.hasSamples ? (
            <details>
              <summary className="w-600" style={{ cursor: 'pointer', minHeight: '32px' }}>
                The last lines not understood
              </summary>
              <p className="fs-14 muted" style={{ margin: '6px 0' }}>
                The last five, cut to 300 characters, replaced each minute and kept for nothing else: show them so that the reader can be fixed.
              </p>
              <pre
                className="m-0 scroll-x break"
                style={{
                  padding: '12px 14px',
                  borderRadius: '12px',
                  background: '#2a1514',
                  color: '#fbeceb',
                  font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                  whiteSpace: 'pre-wrap',
                }}
              >
                {(v.fl as any)?.samples}
              </pre>
            </details>
          ) : null}
          <h3 className="w-650" style={{ margin: '6px 0 0', fontSize: '16px' }}>
            In each Prism Central, as an admin
          </h3>
          <ol className="m-0 col gap-4" style={{ paddingLeft: '22px' }}>
            <li>
              {'Prism Central Settings, '}
              <b>Syslog Server</b>
              {', '}
              <b>+ Configure Syslog Server</b>.
            </li>
            <li>
              {'Server name '}
              <b>it-factory-flows</b>
              {', IP address '}
              <b>{(v.fl as any)?.address}</b>
              {', port '}
              <b>{(v.fl as any)?.port}</b>
              {', transport '}
              <b>{(v.fl as any)?.transport}</b>. Configure.
            </li>
            <li>
              <b>Data Sources</b>
              {', Edit: tick '}
              <b>Security Policy Hitlogs</b>, level Informational. Save.
            </li>
            <li>
              {'In each security policy, turn its '}
              <b>policy hit logs</b>
              {' on.'}
            </li>
          </ol>
          <p className="m-0 fs-14 muted">These stay by hand: IT Factory only reads Prism Central.</p>
          <details>
            <summary className="w-600" style={{ cursor: 'pointer', minHeight: '32px' }}>
              On the server instead
            </summary>
            <pre
              className="m-0 scroll-x break"
              style={{
                padding: '12px 14px',
                borderRadius: '12px',
                background: '#2a1514',
                color: '#fbeceb',
                font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                whiteSpace: 'pre-wrap',
                marginTop: '8px',
              }}
            >
              {(v.fl as any)?.hand}
            </pre>
          </details>
        </section>
        <section aria-labelledby="ao-z" className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <div className="row wrap middle" style={{ gap: '10px 14px' }}>
            <h2 id="ao-z" className="m-0 w-650" style={{ fontSize: '19px', flex: '1 1 240px' }}>
              ZTF, for cluster deployment
            </h2>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                minHeight: '28px',
                padding: '0 12px',
                borderRadius: '999px',
                fontSize: '14px',
                fontWeight: '600',
                whiteSpace: 'nowrap',
                background: (v.zt as any)?.pillBg,
                color: (v.zt as any)?.pillFg,
              }}
            >
              {(v.zt as any)?.pill}
            </span>
            {(v.zt as any)?.showOn ? (
              <button
                type="button"
                onClick={(v.zt as any)?.turnOn}
                disabled={(v.zt as any)?.cantTurn}
                aria-label={`Turn ${(v.zt as any)?.name ?? ''} on`}
                className="w-600"
                style={{ minHeight: '46px', padding: '0 22px', border: '0', borderRadius: '12px', background: '#b3161f', color: '#ffffff' }}
              >
                Turn on
              </button>
            ) : null}
            {(v.zt as any)?.showOff ? (
              <button
                type="button"
                onClick={(v.zt as any)?.turnOff}
                disabled={(v.zt as any)?.cantTurn}
                aria-label={`Turn ${(v.zt as any)?.name ?? ''} off`}
                className="bad w-600"
                style={{ minHeight: '46px', padding: '0 18px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff' }}
              >
                Turn off
              </button>
            ) : null}
          </div>
          <p className="m-0 fs-14 muted">
            Zero Touch Framework 2.1.1 in the container it-factory-ztf, for the clusters deployed with ZTF in Cluster deployment. It gets no Docker socket, no published port and no master key: IT
            Factory gives it each job, with the passwords of that run only.
          </p>
          {(v.zt?.job as any)?.has ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '14px', borderRadius: '12px', background: (v.zt?.job as any)?.bg }}>
              <p role="status" className="m-0 w-600">
                {(v.zt?.job as any)?.title}
              </p>
              {(v.zt?.job as any)?.hint ? <p className="m-0 fs-14 muted">{(v.zt?.job as any)?.hint}</p> : null}
              {(v.zt?.job as any)?.late ? (
                <pre
                  className="m-0 scroll-x break"
                  style={{
                    padding: '12px 14px',
                    borderRadius: '12px',
                    background: '#2a1514',
                    color: '#fbeceb',
                    font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  sudo systemctl status it-factory-updater.path sudo journalctl -u it-factory-updater -n 50
                </pre>
              ) : null}
              {(v.zt?.job as any)?.open ? (
                <pre
                  aria-label={(v.zt?.job as any)?.aria}
                  className="m-0 scroll-x break"
                  style={{
                    padding: '12px 14px',
                    borderRadius: '12px',
                    background: '#2a1514',
                    color: '#fbeceb',
                    font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                    whiteSpace: 'pre-wrap',
                    maxHeight: '360px',
                    overflowY: 'auto',
                  }}
                >
                  {(v.zt?.job as any)?.lines}
                </pre>
              ) : null}
              {(v.zt?.job as any)?.closed ? (
                <details>
                  <summary className="w-600" style={{ cursor: 'pointer', minHeight: '32px' }}>
                    What the script printed
                  </summary>
                  <pre
                    className="m-0 scroll-x break"
                    style={{
                      padding: '12px 14px',
                      borderRadius: '12px',
                      background: '#2a1514',
                      color: '#fbeceb',
                      font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                      whiteSpace: 'pre-wrap',
                      marginTop: '8px',
                      maxHeight: '360px',
                      overflowY: 'auto',
                    }}
                  >
                    {(v.zt?.job as any)?.lines}
                  </pre>
                </details>
              ) : null}
            </div>
          ) : null}
          <p className="m-0">{(v.zt as any)?.health}</p>
          {(v.zt as any)?.warn ? (
            <p className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff3d6', color: '#5c3a00' }}>
              {(v.zt as any)?.warn}
            </p>
          ) : null}
          <p className="m-0">{(v.zt as any)?.source}</p>
          {(v.zt as any)?.github ? (
            <p className="m-0" style={{ padding: '12px 14px', borderRadius: '12px', background: '#fff3d6', color: '#5c3a00' }}>
              Turning it on builds ZTF 2.1.1 from github.com/nutanixdev/zerotouch-framework: the server must reach GitHub once, the first time. Without Internet, keep a copy of the ZTF image in Harbor
              and set ZTF_BASE_IMAGE in .env first (DEPLOYMENT.md, step 29).
            </p>
          ) : null}
          <p className="m-0">{(v.zt as any)?.used}</p>
          <p className="m-0 fs-14 muted">
            The first time, the build takes 10 to 20 minutes: you can leave this page. Turned off, its state stays: the clusters it made can be destroyed after turning it on again.
          </p>
          <details>
            <summary className="w-600" style={{ cursor: 'pointer', minHeight: '32px' }}>
              On the server instead
            </summary>
            <pre
              className="m-0 scroll-x break"
              style={{
                padding: '12px 14px',
                borderRadius: '12px',
                background: '#2a1514',
                color: '#fbeceb',
                font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
                whiteSpace: 'pre-wrap',
                marginTop: '8px',
              }}
            >
              {(v.zt as any)?.hand}
            </pre>
          </details>
        </section>
        <section aria-labelledby="ao-m" className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <div className="row wrap middle" style={{ gap: '10px 14px' }}>
            <h2 id="ao-m" className="m-0 w-650" style={{ fontSize: '19px', flex: '1 1 240px' }}>
              Prometheus and Grafana
            </h2>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                minHeight: '28px',
                padding: '0 12px',
                borderRadius: '999px',
                fontSize: '14px',
                fontWeight: '600',
                whiteSpace: 'nowrap',
                background: (v.mon as any)?.pillBg,
                color: (v.mon as any)?.pillFg,
              }}
            >
              {(v.mon as any)?.pill}
            </span>
          </div>
          <p className="m-0 fs-14 muted">
            Next to IT Factory, for Logs and monitoring. They are set up on the server only, because the script asks for the token made in Administration, Logs and monitoring. Run it again to give a
            new token.
          </p>
          <pre
            className="m-0 scroll-x break"
            style={{
              padding: '12px 14px',
              borderRadius: '12px',
              background: '#2a1514',
              color: '#fbeceb',
              font: "13px/1.5 'JetBrains Mono', Consolas, monospace",
              whiteSpace: 'pre-wrap',
            }}
          >
            {(v.mon as any)?.hand}
          </pre>
        </section>
      </div>
    </Shell>
  );
}
