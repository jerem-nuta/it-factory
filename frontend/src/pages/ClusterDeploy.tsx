import { accName } from '../core/accounts';
import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act, call } from '../core/api';
import { BK, CD_ST, cdDefs, cdLines } from '../core/clusters';
import { isoText } from '../core/dates';
import { ip2n, isIp, isName, n2ip, notIp } from '../core/nets';
import { Base } from '../core/page';
import { S, set, toast } from '../core/state';
import { Values } from '../values';
import type { StateDef } from '../core/answers';
import type { ChangeEvent } from 'react';
import type { BookingsDeployCheckLine, StateNode } from '../core/answers';

export interface ClusterDeployF {
  subnet: string | undefined;
  ipmiPer: string[];
  ipmiNew: string[];
  dns: string[];
  ntp: string[];
  err: string;
  id: string;
  name: string;
  where: string;
  model: string;
  n: number;
  rf: number;
  aos: string;
  ahv: string;
  vip: string;
  dsip: string;
  nodes: StateNode[];
  vlan: string;
  st: string;
  booking: string;
  kept: boolean;
  meth: string;
  serial: string;
  subnetId?: string;
  host0: string;
  cvm0: string;
  ipmi0: string;
  aosFile: string;
  ahvFile: string;
  ipmiUser: string;
  ipmiMode: string;
  ipmiAcc: string;
  ipmiRotate: boolean;
  adm: string;
  admAcc: string;
  pc: string;
  domain: string;
  pins?: number;
}
export interface ClusterDeployState {
  m: any;
  chk: null | BookingsDeployCheckLine[] | { k: string; ok: boolean; t: string }[];
  busy: boolean;
  f: null | ClusterDeployF;
  del: string;
}

export const CD_HINT = {
  fnd: 'The cluster only; register it to its Prism Central by hand. The nodes are imaged through their IPMI.',
  fc: 'The cluster only, through Foundation Central: its nodes must be known to it. Register it by hand.',
  ztf: 'The cluster through Foundation Central, then registered to its Prism Central when Methods says so.',
};

export const CD_KEYS = [
  'name',
  'where',
  'model',
  'n',
  'aos',
  'ahv',
  'aosFile',
  'ahvFile',
  'meth',
  'serial',
  'subnet',
  'host0',
  'cvm0',
  'ipmi0',
  'vip',
  'dsip',
  'ipmiUser',
  'ipmiMode',
  'ipmiAcc',
  'ipmiPer',
  'ipmiNew',
  'ipmiRotate',
  'adm',
  'admAcc',
  'pc',
  'dns',
  'ntp',
  'domain',
];

export const ipPlus = (ip: string, k: number) => (/^(\d{1,3}\.){3}\d{1,3}$/.test(String(ip || '').trim()) ? n2ip(ip2n(String(ip).trim()) + k) : '');

export class ClusterDeploy extends Base<ClusterDeployState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: ClusterDeployState = { m: null, chk: null, busy: false, f: null, del: '' };
  base() {
    const c: any = cdDefs().cfg || {};
    return { fvm: c.fvm || '', fc: c.fc || '', fcAcc: c.fcAcc || '', img: c.img || '', reg: !!c.reg };
  }
  blank() {
    return {
      id: '',
      name: '',
      where: '',
      model: '',
      n: 3,
      aos: '',
      ahv: '',
      aosFile: '',
      ahvFile: '',
      meth: 'fnd',
      serial: '',
      subnet: '',
      host0: '',
      cvm0: '',
      ipmi0: '',
      vip: '',
      dsip: '',
      ipmiUser: 'ADMIN',
      ipmiMode: 'same',
      ipmiAcc: '',
      ipmiPer: ['', '', '', ''],
      ipmiNew: ['', '', '', ''],
      ipmiRotate: false,
      adm: 'gen',
      admAcc: '',
      pc: '',
      dns: [],
      ntp: [],
      domain: '',
      err: '',
    };
  }
  fromDef(d: StateDef) {
    return {
      ...this.blank(),
      ...d,
      subnet: d.subnetId,
      ipmiPer: (d.ipmiPer || []).concat(['', '', '', '']).slice(0, 4),
      ipmiNew: ['', '', '', ''],
      dns: d.dns || [],
      ntp: d.ntp || [],
      err: '',
    };
  }
  async saveDef() {
    const f = this.state.f,
      n = +f!.n,
      body = Object.fromEntries(CD_KEYS.map((k) => [k, (f! as any)[k]]));
    Object.assign(body, {
      n,
      dns: f!.dns,
      ntp: f!.ntp,
      ipmiPer: f!.ipmiPer.slice(0, n),
      ipmiNew: f!.ipmiNew.slice(0, n).map((x: any, k: number) => (f!.ipmiPer[k] === 'new' ? x : '')),
    });
    this.setState({ busy: true });
    try {
      const d = await call(f!.id ? 'PUT' : 'POST', `/api/cluster-defs${f!.id ? '/' + f!.id : ''}`, body);
      if (d.state) set(d.state);
      toast(f!.id ? f!.name + ' saved' : f!.name + ' added: its addresses are held in Network');
      this.setState({ f: null, busy: false });
    } catch (e) {
      this.setState({ busy: false, f: { ...this.state.f, err: errorText(e) } as any });
    }
  }
  async check() {
    this.setState({ busy: true, chk: null });
    try {
      const r = await call('POST', '/api/deploy-settings/check');
      this.setState({ busy: false, chk: r.lines });
    } catch (e) {
      this.setState({ busy: false, chk: [{ k: 'Check', ok: false, t: errorText(e) }] });
    }
  }
  renderVals() {
    const s = this.state,
      dv = cdDefs(),
      m = s.m || this.base(),
      saved = JSON.stringify(m) === JSON.stringify(this.base()),
      upM = (o: { fvm?: string; fc?: string; fcAcc?: string; img?: string; reg?: boolean }) => this.setState({ m: { ...m, ...o }, chk: null }),
      pcs = S.elements.filter((e) => e.kind === 'Prism Central').map((e) => ({ id: e.id, name: e.name })),
      accs = S.accounts.filter((a) => !a.approval).map((a) => ({ id: a.id, name: accName(a) })),
      used = (k: string) =>
        dv.defs
          .filter((d) => d.meth === k)
          .map((d) => d.name)
          .join(', ') || 'no cluster yet';
    return {
      pcs,
      accs,
      busy: s.busy,
      m: {
        fvm: m.fvm,
        onFvm: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => upM({ fvm: e.target.value.trim() }),
        fc: m.fc,
        onFc: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => upM({ fc: e.target.value }),
        pcs,
        fcAcc: m.fcAcc,
        onFcAcc: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => upM({ fcAcc: e.target.value }),
        accs,
        img: m.img,
        onImg: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => upM({ img: e.target.value.trim() }),
        reg: m.reg,
        onReg: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => upM({ reg: e.target.checked }),
        usedFnd: used('fnd'),
        usedFc: used('fc') + (used('ztf') !== 'no cluster yet' ? '; with ZTF: ' + used('ztf') : ''),
        usedZtf: used('ztf'),
        check: () => this.check(),
        cantCheck: !saved || s.busy,
        save: async () => {
          if (await act('PUT', '/api/deploy-settings', m, 'Methods saved')) this.setState({ m: null });
        },
        cantSave: saved || s.busy,
        hasChk: !!s.chk,
        chk: cdLines(s.chk),
      },
      add: () => this.setState({ f: this.blank() as any, del: '' }),
      hasDefs: dv.defs.length > 0,
      noDefs: !dv.defs.length,
      defs: dv.defs.map((d) => {
        const [st, bg, fg] = (CD_ST as any)[d.st] || CD_ST.free,
          b = d.booking ? BK().list.find((x) => x.id === d.booking) : null,
          n = d.nodes,
          z = n[n.length - 1],
          end = (a: string, k: string) => a + '–' + (z as any)[k].split('.').pop(),
          confirm = s.del === d.id;
        return {
          name: d.name,
          where: d.where || '',
          nodes: d.n + ' × ' + (d.model || 'node') + ', block ' + d.serial,
          vers: 'AOS ' + d.aos + ', AHV ' + d.ahv + ', RF' + d.rf,
          vip: d.vip,
          parts: 'hosts ' + end(n[0].host, 'host') + ' · CVMs ' + end(n[0].cvm, 'cvm') + ' · IPMI ' + end(n[0].ipmi, 'ipmi') + ' · DSIP ' + d.dsip + ' · VLAN ' + (d.vlan || '?'),
          meth: (dv.meth as any)[d.meth as any] || d.meth,
          st,
          stBg: bg,
          stFg: fg,
          who: b ? b.whoName + ', ' + isoText(b.start) + ' to ' + isoText(b.end) : '',
          canEdit: d.st === 'free',
          edit: () => {
            this.setState({ f: this.fromDef(d), del: '' });
            window.scrollTo(0, document.body.scrollHeight);
          },
          canDelete: d.st === 'free' || d.st === 'kept',
          delLabel: confirm ? 'Click again to delete' : 'Delete',
          delAria: (confirm ? 'Confirm: delete ' : 'Delete ') + d.name,
          del: async () => {
            if (!confirm) return this.setState({ del: d.id });
            await act('DELETE', `/api/cluster-defs/${d.id}`, undefined, d.name + ' deleted');
            this.setState({ del: '' });
          },
          busy: d.st === 'free' || d.st === 'kept' ? '' : 'Booked: change it once its booking is over',
        };
      }),
      f: s.f ? this.formVals(s.f) : { on: false },
    };
  }
  formVals(f: any) {
    const up = (o: { n: number } | { meth: string } | { adm: string } | { ipmiMode: string }) => this.setState({ f: { ...this.state.f, ...o, err: '' } as any }),
      val = (k: string) => (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ [k]: e.target.value } as any),
      ip = (k: string) => (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ [k]: e.target.value.replace(/[^\d.]/g, '').slice(0, 15) } as any),
      n = +f.n,
      nm = f.name || 'name',
      rows = [];
    for (let k = 0; k < n; k++) {
      const node = nm + '-' + (k + 1);
      rows.push({
        name: node,
        pos: 'ABCD'[k],
        ipmi: ipPlus(f.ipmi0, k) || '?',
        host: ipPlus(f.host0, k) || '?',
        cvm: ipPlus(f.cvm0, k) || '?',
        acc: f.ipmiPer[k] || '',
        typing: f.ipmiPer[k] === 'new',
        pw: f.ipmiNew[k] || '',
        accAria: 'IPMI account of ' + node,
        pwAria: 'IPMI password of ' + node + ', typed once',
        onAcc: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
          const p = [...this.state.f!.ipmiPer];
          p[k] = e.target.value;
          up({ ipmiPer: p } as any);
        },
        onPw: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
          const p = [...this.state.f!.ipmiNew];
          p[k] = e.target.value;
          up({ ipmiNew: p } as any);
        },
      });
    }
    const subs = S.subnets.filter((x) => x.gw).map((x) => ({ id: x.id, name: x.name + ' · ' + x.cidr + (x.vlan ? ' · VLAN ' + x.vlan : '') })),
      need = [f.name, f.aosFile, f.ahvFile, f.serial, f.subnet, f.host0, f.cvm0, f.ipmi0, f.vip, f.dsip, f.dns, f.ntp].every((x: any) => String(x || '').trim());
    return {
      on: true,
      title: f.id ? 'Edit ' + f.name : 'Add a cluster that can be booked',
      name: f.name,
      onName: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
        up({
          name: e.target.value
            .toLowerCase()
            .replace(/[^a-z0-9-]/g, '')
            .slice(0, 40),
        } as any),
      name1: nm + '-1',
      cvm1: nm + '-1-cvm',
      where: f.where,
      onWhere: val('where'),
      model: f.model,
      onModel: val('model'),
      n: String(n),
      onN: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ n: +e.target.value }),
      serial: f.serial,
      onSerial: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ serial: e.target.value.replace(/[^A-Za-z0-9_-]/g, '').slice(0, 40) } as any),
      aos: f.aos,
      onAos: val('aos'),
      aosFile: f.aosFile,
      onAosFile: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ aosFile: e.target.value.trim() } as any),
      ahv: f.ahv,
      onAhv: val('ahv'),
      ahvFile: f.ahvFile,
      onAhvFile: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ ahvFile: e.target.value.trim() } as any),
      meths: ['fnd', 'fc', 'ztf'].map((k) => ({ name: (cdDefs().meth as any)[k] || k, hint: (CD_HINT as any)[k], on: f.meth === k, pick: () => up({ meth: k }) })),
      subnet: f.subnet,
      onSubnet: val('subnet'),
      subs,
      host0: f.host0,
      onHost0: ip('host0'),
      cvm0: f.cvm0,
      onCvm0: ip('cvm0'),
      ipmi0: f.ipmi0,
      onIpmi0: ip('ipmi0'),
      vip: f.vip,
      onVip: ip('vip'),
      dsip: f.dsip,
      onDsip: ip('dsip'),
      admGen: f.adm === 'gen',
      admAcc: f.adm === 'acc',
      onAdmGen: () => up({ adm: 'gen' }),
      onAdmAcc: () => up({ adm: 'acc' }),
      admAccId: f.admAcc,
      onAdmAccId: val('admAcc'),
      ipmiUser: f.ipmiUser,
      onIpmiUser: val('ipmiUser'),
      same: f.ipmiMode === 'same',
      perNode: f.ipmiMode === 'node',
      onSame: () => up({ ipmiMode: 'same' }),
      onPerNode: () => up({ ipmiMode: 'node' }),
      ipmiAcc: f.ipmiAcc,
      onIpmiAcc: val('ipmiAcc'),
      rotate: f.ipmiRotate,
      onRotate: (e: ChangeEvent<HTMLInputElement>) => up({ ipmiRotate: e.target.checked } as any),
      rows,
      dns: <Values id="cd-dns" one="DNS server" many="DNS servers" add="Add a DNS server" list={f.dns} onList={(l: any) => up({ dns: l } as any)} most={3} width={160} wrong={notIp} />,
      ntp: (
        <Values
          id="cd-ntp"
          one="NTP server"
          many="NTP servers"
          add="Add an NTP server"
          list={f.ntp}
          onList={(l: any) => up({ ntp: l } as any)}
          most={3}
          width={160}
          wrong={(x: any) => (isIp(x) || isName(x) ? '' : x + ' is not an address or a name.')}
        />
      ),
      domain: f.domain,
      onDomain: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => up({ domain: e.target.value.trim().toLowerCase() } as any),
      pc: f.pc,
      onPc: val('pc'),
      err: f.err || '',
      cantSave: !need || this.state.busy,
      saveLabel: this.state.busy ? 'Saving' : f.id ? 'Save' : 'Add it',
      save: () => this.saveDef(),
      cancel: () => this.setState({ f: null }),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<ClusterDeploy['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="ClusterDeploy" v={v as any}>
      <div aria-hidden="true" style={{ height: '10px', background: 'repeating-linear-gradient(135deg, #f5b301 0 14px, #2a1210 14px 28px)' }} />
      <div className="w-500" style={{ padding: '10px 36px', background: '#ffe2a3', color: '#4a2f00' }}>
        Admin area. Changes here apply to everyone.
      </div>
      <div className="grow border-box col" style={{ padding: '32px 36px 36px', gap: '22px' }}>
        <div>
          <h1 className="h1">Cluster deployment</h1>
          <p className="muted" style={{ margin: '6px 0 0', maxWidth: '820px' }}>
            Clusters people book, then an admin deploys: their nodes, addresses and passwords, and how each is deployed. A booking ends with the cluster kept, destroyed or re-imaged.
          </p>
        </div>
        <section aria-labelledby="cd-m" className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <h2 id="cd-m" className="m-0 w-650" style={{ fontSize: '19px' }}>
            Methods
          </h2>
          <p className="m-0 fs-14 muted">Each cluster that can be booked uses one of the three: choose it in the cluster's Edit, below.</p>
          <div className="row wrap gap-12">
            <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
              <label htmlFor="cd-fvm" className="w-500">
                Foundation VM
              </label>
              <input
                id="cd-fvm"
                type="text"
                autoComplete="off"
                value={v.m?.fvm}
                onChange={v.m?.onFvm}
                placeholder="http://foundation01.emeagso2026.local:8000"
                className="border-box same-font mono"
                style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
              />
              <span className="fs-14 muted">
                {'Foundation 5.x answers in http on port 8000: the IPMI passwords then cross the lab network in clear. Used by: '}
                {v.m?.usedFnd}.
              </span>
            </div>
          </div>
          <div className="row wrap gap-12">
            <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
              <label htmlFor="cd-fc" className="w-500">
                Foundation Central on
              </label>
              <select
                id="cd-fc"
                value={v.m?.fc}
                onChange={v.m?.onFc}
                className="border-box same-font"
                style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
              >
                <option value="">None</option>
                {v.m?.pcs?.map((o, i) => (
                  <option key={i} value={o?.id}>
                    {o?.name}
                  </option>
                ))}
              </select>
              <span className="fs-14 muted">
                {'A Prism Central with Foundation Central on. ZTF goes through it too. Used by: '}
                {v.m?.usedFc}.
              </span>
            </div>
            <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
              <label htmlFor="cd-fca" className="w-500">
                As
              </label>
              <select
                id="cd-fca"
                value={v.m?.fcAcc}
                onChange={v.m?.onFcAcc}
                className="border-box same-font"
                style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
              >
                <option value="">Choose</option>
                {v.m?.accs?.map((o, i) => (
                  <option key={i} value={o?.id}>
                    {o?.name}
                  </option>
                ))}
              </select>
              <span className="fs-14 muted">A vault account that opens without approval; its password is sent with each call, never kept.</span>
            </div>
          </div>
          <div className="row wrap gap-12">
            <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
              <label htmlFor="cd-img" className="w-500">
                Images from
              </label>
              <input
                id="cd-img"
                type="text"
                autoComplete="off"
                value={v.m?.img}
                onChange={v.m?.onImg}
                placeholder="https://naboo.emeagso2026.local/nutanix/"
                className="border-box same-font mono"
                style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
              />
              <span className="fs-14 muted">The AOS and AHV files on a web server of the lab, each with a .sha256 file next to it: nothing is fetched from outside.</span>
            </div>
          </div>
          <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
            <input type="checkbox" checked={v.m?.reg} onChange={v.m?.onReg} className="fixed-size" style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }} />
            <span>
              <span className="w-600">ZTF registers each cluster it deploys to its Prism Central</span>
              <span className="block fs-14 muted">
                {'Zero Touch Framework, in the container it-factory-ztf. A Foundation VM and the Foundation Central API create the cluster only: register it by hand. Used by: '}
                {v.m?.usedZtf}.
              </span>
            </span>
          </label>
          <div className="row wrap gap-12">
            <button
              type="button"
              onClick={v.m?.check}
              disabled={v.m?.cantCheck}
              className="bad w-600"
              style={{ minHeight: '46px', padding: '0 18px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff' }}
            >
              Check before running
            </button>
            <button
              type="button"
              onClick={v.m?.save}
              disabled={v.m?.cantSave}
              className="w-600"
              style={{ minHeight: '46px', padding: '0 22px', border: '0', borderRadius: '12px', background: '#b3161f', color: '#ffffff' }}
            >
              Save
            </button>
          </div>
          {v.m?.hasChk ? (
            <div role="status" className="col gap-6" style={{ padding: '12px 14px', borderRadius: '12px', background: '#f8f0ef' }}>
              {v.m?.chk?.map((l: any, i: number) => (
                <div key={i} className="row gap-10 baseline">
                  <span aria-hidden="true" style={{ flex: '0 0 18px', fontWeight: '700', color: l?.c }}>
                    {l?.m}
                  </span>
                  <span className="break">
                    <span className="w-600">{l?.k}</span> <span className="sr">{l?.word}</span>
                    {l?.t}
                  </span>
                </div>
              ))}
            </div>
          ) : null}
        </section>
        <section aria-labelledby="cd-l" className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px' }}>
          <div className="row wrap middle gap-12">
            <h2 id="cd-l" className="m-0 w-650" style={{ fontSize: '19px', flex: '1 1 260px' }}>
              Clusters that can be booked
            </h2>
            <button type="button" onClick={v.add} className="w-600" style={{ minHeight: '46px', padding: '0 22px', border: '0', borderRadius: '12px', background: '#b3161f', color: '#ffffff' }}>
              Add a cluster
            </button>
          </div>
          <p className="m-0 fs-14 muted">
            Their addresses are held in Network under the names of their parts, so nobody takes them. People book them in Cluster booking, Clusters to deploy; an admin deploys each booking from there.
          </p>
          {v.hasDefs ? (
            <div className="scroll-x">
              <table style={{ width: '100%', minWidth: '860px', borderCollapse: 'collapse' }}>
                <thead>
                  <tr>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Cluster
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Nodes
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Addresses
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Method
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      State
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      <span className="sr">Actions</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {v.defs?.map((x, i) => (
                    <tr key={i}>
                      <th scope="row" className="v-top left" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        <span className="w-600 nowrap">{x?.name}</span>
                        <span className="block fs-14 muted">{x?.where}</span>
                      </th>
                      <td className="v-top" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {x?.nodes}
                        <span className="block fs-14 muted">{x?.vers}</span>
                      </td>
                      <td className="v-top mono fs-14" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {x?.vip}
                        <span className="block fs-14 muted">{x?.parts}</span>
                      </td>
                      <td className="v-top" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {x?.meth}
                      </td>
                      <td className="v-top" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            minHeight: '26px',
                            padding: '0 10px',
                            borderRadius: '999px',
                            fontSize: '14px',
                            fontWeight: '600',
                            whiteSpace: 'nowrap',
                            background: x?.stBg,
                            color: x?.stFg,
                          }}
                        >
                          {x?.st}
                        </span>
                        {x?.who ? <span className="block fs-14 muted">{x?.who}</span> : null}
                      </td>
                      <td className="v-top" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        <div className="row wrap gap-6">
                          {x?.canEdit ? (
                            <button
                              type="button"
                              onClick={x?.edit}
                              aria-label={`Edit ${x?.name ?? ''}`}
                              className="bad w-600"
                              style={{ padding: '0 18px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff', minHeight: '40px' }}
                            >
                              Edit
                            </button>
                          ) : null}
                          {x?.canDelete ? (
                            <button
                              type="button"
                              onClick={x?.del}
                              aria-label={x?.delAria}
                              className="bad w-600"
                              style={{ padding: '0 18px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff', minHeight: '40px' }}
                            >
                              {x?.delLabel}
                            </button>
                          ) : null}
                          {x?.busy ? <span className="block fs-14 muted">{x?.busy}</span> : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {v.noDefs ? <p className="m-0">No cluster can be booked yet. Add one: its nodes, addresses and passwords.</p> : null}
        </section>
        {v.f?.on ? (
          <section aria-labelledby="cd-f" className="col gap-14" style={{ padding: '20px', border: '1px solid #ecd9d7', borderRadius: '16px', borderColor: '#b3161f' }}>
            <h2 id="cd-f" className="m-0 w-650" style={{ fontSize: '19px' }}>
              {(v.f as any)?.title}
            </h2>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-name" className="w-500">
                  Name
                </label>
                <input
                  id="cd-name"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.name}
                  onChange={(v.f as any)?.onName}
                  maxLength={'40' as any}
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">
                  {'Small letters, digits and dashes. Its parts are named after it: '}
                  {(v.f as any)?.name1}
                  {', '}
                  {(v.f as any)?.cvm1}.
                </span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-where" className="w-500">
                  Site
                </label>
                <input
                  id="cd-where"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.where}
                  onChange={(v.f as any)?.onWhere}
                  maxLength={'80' as any}
                  className="border-box same-font"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">Such as Paris · DC1</span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-model" className="w-500">
                  Model
                </label>
                <input
                  id="cd-model"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.model}
                  onChange={(v.f as any)?.onModel}
                  maxLength={'40' as any}
                  className="border-box same-font"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">Such as NX-3060-G8</span>
              </div>
            </div>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '0 1 140px' }}>
                <label htmlFor="cd-n" className="w-500">
                  Nodes
                </label>
                <select
                  id="cd-n"
                  value={(v.f as any)?.n}
                  onChange={(v.f as any)?.onN}
                  className="border-box same-font"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                >
                  <option value="3">3</option>
                  <option value="4">4</option>
                </select>
                <span className="fs-14 muted">RF2</span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-serial" className="w-500">
                  Block serial
                </label>
                <input
                  id="cd-serial"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.serial}
                  onChange={(v.f as any)?.onSerial}
                  maxLength={'40' as any}
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">Positions A to D in this block</span>
              </div>
            </div>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-aos" className="w-500">
                  AOS version
                </label>
                <input
                  id="cd-aos"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.aos}
                  onChange={(v.f as any)?.onAos}
                  maxLength={'30' as any}
                  className="border-box same-font"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">As shown</span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-aosf" className="w-500">
                  AOS package
                </label>
                <input
                  id="cd-aosf"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.aosFile}
                  onChange={(v.f as any)?.onAosFile}
                  maxLength={'200' as any}
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">Its file name, without folder</span>
              </div>
            </div>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-ahv" className="w-500">
                  AHV version
                </label>
                <input
                  id="cd-ahv"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.ahv}
                  onChange={(v.f as any)?.onAhv}
                  maxLength={'30' as any}
                  className="border-box same-font"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">As shown</span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-ahvf" className="w-500">
                  AHV ISO
                </label>
                <input
                  id="cd-ahvf"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.ahvFile}
                  onChange={(v.f as any)?.onAhvFile}
                  maxLength={'200' as any}
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">Its file name, without folder</span>
              </div>
            </div>
            <fieldset className="group col gap-8">
              <legend className="w-600" style={{ marginBottom: '6px' }}>
                How it is deployed
              </legend>
              {(v.f as any)?.meths?.map((r: any, i: number) => (
                <label key={i} className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                  <input type="radio" name="cd-meth" checked={r?.on} onChange={r?.pick} className="fixed-size" style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }} />
                  <span>
                    <span className="w-600">{r?.name}</span>
                    <span className="block fs-14 muted">{r?.hint}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            <h3 className="w-650" style={{ margin: '6px 0 0', fontSize: '16px' }}>
              Addresses
            </h3>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-sub" className="w-500">
                  Subnet of the hosts and CVMs
                </label>
                <select
                  id="cd-sub"
                  value={(v.f as any)?.subnet}
                  onChange={(v.f as any)?.onSubnet}
                  className="border-box same-font"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                >
                  <option value="">Choose</option>
                  {(v.f as any)?.subs?.map((o: any, i: number) => (
                    <option key={i} value={o?.id}>
                      {o?.name}
                    </option>
                  ))}
                </select>
                <span className="fs-14 muted">In Network, with its gateway and VLAN; the nodes' ports carry it untagged.</span>
              </div>
            </div>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-h0" className="w-500">
                  Hosts from
                </label>
                <input
                  id="cd-h0"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.host0}
                  onChange={(v.f as any)?.onHost0}
                  maxLength={'15' as any}
                  inputMode="decimal"
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-c0" className="w-500">
                  CVMs from
                </label>
                <input
                  id="cd-c0"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.cvm0}
                  onChange={(v.f as any)?.onCvm0}
                  maxLength={'15' as any}
                  inputMode="decimal"
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-i0" className="w-500">
                  IPMI from
                </label>
                <input
                  id="cd-i0"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.ipmi0}
                  onChange={(v.f as any)?.onIpmi0}
                  maxLength={'15' as any}
                  inputMode="decimal"
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">In any subnet of Network</span>
              </div>
            </div>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-vip" className="w-500">
                  Virtual IP (VIP)
                </label>
                <input
                  id="cd-vip"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.vip}
                  onChange={(v.f as any)?.onVip}
                  maxLength={'15' as any}
                  inputMode="decimal"
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">Prism Element</span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-dsip" className="w-500">
                  Data services IP (DSIP)
                </label>
                <input
                  id="cd-dsip"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.dsip}
                  onChange={(v.f as any)?.onDsip}
                  maxLength={'15' as any}
                  inputMode="decimal"
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">Volumes, iSCSI and the CSI driver of Kubernetes</span>
              </div>
            </div>
            <h3 className="w-650" style={{ margin: '6px 0 0', fontSize: '16px' }}>
              Prism Element
            </h3>
            <fieldset className="group col gap-8">
              <legend className="w-600" style={{ marginBottom: '6px' }}>
                Password of admin
              </legend>
              <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                <input
                  type="radio"
                  name="cd-adm"
                  value="gen"
                  checked={(v.f as any)?.admGen}
                  onChange={(v.f as any)?.onAdmGen}
                  className="fixed-size"
                  style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
                />
                <span className="grow min-0">
                  <span className="w-600">A new one at each deployment</span>
                  <span className="block fs-14 muted">
                    {'Recommended. Saved in the vault as '}
                    admin · Prism Element {(v.f as any)?.name}, admins only, and in My secrets of who booked it; changed again when the booking ends.
                  </span>
                </span>
              </label>
              <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                <input
                  type="radio"
                  name="cd-adm"
                  value="acc"
                  checked={(v.f as any)?.admAcc}
                  onChange={(v.f as any)?.onAdmAcc}
                  className="fixed-size"
                  style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
                />
                <span className="grow min-0">
                  <span className="w-600">Always this vault account</span>
                  <span className="block fs-14 muted">The lab's usual password of admin, the same at each deployment.</span>
                  {(v.f as any)?.admAcc ? (
                    <select
                      aria-label="Vault account of admin"
                      value={(v.f as any)?.admAccId}
                      onChange={(v.f as any)?.onAdmAccId}
                      className="border-box same-font"
                      style={{
                        width: '100%',
                        minHeight: '46px',
                        padding: '0 12px',
                        border: '1px solid #a0827f',
                        borderRadius: '12px',
                        background: '#ffffff',
                        marginTop: '8px',
                      }}
                    >
                      <option value="">Choose</option>
                      {v.accs?.map((o, i) => (
                        <option key={i} value={o?.id}>
                          {o?.name}
                        </option>
                      ))}
                    </select>
                  ) : null}
                </span>
              </label>
            </fieldset>
            <h3 className="w-650" style={{ margin: '6px 0 0', fontSize: '16px' }}>
              IPMI
            </h3>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-iu" className="w-500">
                  User
                </label>
                <input
                  id="cd-iu"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.ipmiUser}
                  onChange={(v.f as any)?.onIpmiUser}
                  maxLength={'32' as any}
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
              </div>
            </div>
            <fieldset className="group col gap-8">
              <legend className="w-600" style={{ marginBottom: '6px' }}>
                Password
              </legend>
              <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                <input
                  type="radio"
                  name="cd-im"
                  value="same"
                  checked={(v.f as any)?.same}
                  onChange={(v.f as any)?.onSame}
                  className="fixed-size"
                  style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
                />
                <span className="grow min-0">
                  <span className="w-600">The same on every node</span>
                  <span className="block fs-14 muted">One vault account.</span>
                  {(v.f as any)?.same ? (
                    <select
                      aria-label="Vault account for every node"
                      value={(v.f as any)?.ipmiAcc}
                      onChange={(v.f as any)?.onIpmiAcc}
                      className="border-box same-font"
                      style={{
                        width: '100%',
                        minHeight: '46px',
                        padding: '0 12px',
                        border: '1px solid #a0827f',
                        borderRadius: '12px',
                        background: '#ffffff',
                        marginTop: '8px',
                      }}
                    >
                      <option value="">Choose</option>
                      {v.accs?.map((o, i) => (
                        <option key={i} value={o?.id}>
                          {o?.name}
                        </option>
                      ))}
                    </select>
                  ) : null}
                </span>
              </label>
              <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
                <input
                  type="radio"
                  name="cd-im"
                  value="node"
                  checked={(v.f as any)?.perNode}
                  onChange={(v.f as any)?.onPerNode}
                  className="fixed-size"
                  style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
                />
                <span className="grow min-0">
                  <span className="w-600">One per node</span>
                  <span className="block fs-14 muted">
                    Choose each node's vault account in the table below, or type its password once: it is saved in the vault, sealed, and never shown here again.
                  </span>
                </span>
              </label>
            </fieldset>
            <label className="row top gap-10" style={{ padding: '10px 12px', borderRadius: '12px', background: '#f8f0ef' }}>
              <input
                type="checkbox"
                checked={(v.f as any)?.rotate}
                onChange={(v.f as any)?.onRotate}
                className="fixed-size"
                style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#b3161f' }}
              />
              <span>
                <span className="w-600">After deployment, give each node a new IPMI password</span>
                <span className="block fs-14 muted">{'Through Redfish; kept in the vault for IPMI of each node, admins only.'}</span>
              </span>
            </label>
            <div className="scroll-x">
              <table style={{ width: '100%', minWidth: '640px', borderCollapse: 'collapse' }}>
                <caption className="left fs-14 muted" style={{ paddingBottom: '6px' }}>
                  The addresses each node takes, held in Network
                </caption>
                <thead>
                  <tr>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Node
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      IPMI
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      Host
                    </th>
                    <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                      CVM
                    </th>
                    {(v.f as any)?.perNode ? (
                      <th scope="col" className="w-500 fs-14 muted left" style={{ padding: '8px 10px', borderBottom: '1px solid #ecd9d7' }}>
                        IPMI account
                      </th>
                    ) : null}
                  </tr>
                </thead>
                <tbody>
                  {(v.f as any)?.rows?.map((r: any, i: number) => (
                    <tr key={i}>
                      <th scope="row" className="v-top left" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.name}{' '}
                        <span className="muted">
                          {'· '}
                          {r?.pos}
                        </span>
                      </th>
                      <td className="v-top mono" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.ipmi}
                      </td>
                      <td className="v-top mono" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.host}
                      </td>
                      <td className="v-top mono" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                        {r?.cvm}
                      </td>
                      {(v.f as any)?.perNode ? (
                        <td className="v-top" style={{ padding: '10px', borderBottom: '1px solid #ecd9d7' }}>
                          <select
                            aria-label={r?.accAria}
                            value={r?.acc}
                            onChange={r?.onAcc}
                            className="border-box same-font"
                            style={{
                              width: '100%',
                              minHeight: '46px',
                              padding: '0 12px',
                              border: '1px solid #a0827f',
                              borderRadius: '12px',
                              background: '#ffffff',
                            }}
                          >
                            <option value="">Choose</option>
                            {v.accs?.map((o, i) => (
                              <option key={i} value={o?.id}>
                                {o?.name}
                              </option>
                            ))}
                            <option value="new">New: type it once</option>
                          </select>
                          {r?.typing ? (
                            <input
                              type="password"
                              aria-label={r?.pwAria}
                              autoComplete="new-password"
                              value={r?.pw}
                              onChange={r?.onPw}
                              className="border-box same-font"
                              style={{
                                width: '100%',
                                minHeight: '46px',
                                padding: '0 12px',
                                border: '1px solid #a0827f',
                                borderRadius: '12px',
                                background: '#ffffff',
                                marginTop: '6px',
                              }}
                            />
                          ) : null}
                        </td>
                      ) : null}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <h3 className="w-650" style={{ margin: '6px 0 0', fontSize: '16px' }}>
              Services
            </h3>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-dns" className="w-500">
                  DNS servers
                </label>
                {(v.f as any)?.dns}
                <span className="fs-14 muted">One to three addresses, one in each box</span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-ntp" className="w-500">
                  NTP servers
                </label>
                {(v.f as any)?.ntp}
                <span className="fs-14 muted">One to three addresses or names, one in each box</span>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-dom" className="w-500">
                  Domain
                </label>
                <input
                  id="cd-dom"
                  type="text"
                  autoComplete="off"
                  value={(v.f as any)?.domain}
                  onChange={(v.f as any)?.onDomain}
                  className="border-box same-font mono"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                />
                <span className="fs-14 muted">Such as emeagso2026.local, for the names in Components</span>
              </div>
            </div>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="cd-pc" className="w-500">
                  Its Prism Central
                </label>
                <select
                  id="cd-pc"
                  value={(v.f as any)?.pc}
                  onChange={(v.f as any)?.onPc}
                  className="border-box same-font"
                  style={{ width: '100%', minHeight: '46px', padding: '0 12px', border: '1px solid #a0827f', borderRadius: '12px', background: '#ffffff' }}
                >
                  <option value="">None</option>
                  {v.pcs?.map((o, i) => (
                    <option key={i} value={o?.id}>
                      {o?.name}
                    </option>
                  ))}
                </select>
                <span className="fs-14 muted">ZTF registers it there when Methods says so; otherwise register it by hand.</span>
              </div>
            </div>
            {(v.f as any)?.err ? (
              <p role="alert" className="m-0" style={{ padding: '10px 14px', borderRadius: '12px', background: '#fde8e6', color: '#7a0f15' }}>
                {(v.f as any)?.err}
              </p>
            ) : null}
            <div className="row wrap gap-12">
              <button
                type="button"
                onClick={(v.f as any)?.save}
                disabled={(v.f as any)?.cantSave}
                className="w-600"
                style={{ minHeight: '46px', padding: '0 22px', border: '0', borderRadius: '12px', background: '#b3161f', color: '#ffffff' }}
              >
                {(v.f as any)?.saveLabel}
              </button>
              <button
                type="button"
                onClick={(v.f as any)?.cancel}
                className="bad w-600"
                style={{ minHeight: '46px', padding: '0 18px', border: '1px solid #b3161f', borderRadius: '12px', background: '#ffffff' }}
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
