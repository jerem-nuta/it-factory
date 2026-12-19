import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call, load } from '../core/api';
import { notIp } from '../core/nets';
import { Base } from '../core/page';
import { toast } from '../core/state';
import { inEnvs } from '../core/tags';
import { Values } from '../values';
import type { DnsSaved } from '../core/answers';

export interface DnsState {
  d: null | Dns | DnsSaved;
  list: { key: string; domain: string; id: string; name: string; servers: string[]; subnets: string[] }[];
  note: string;
  busy: boolean;
  tests: any;
  sure: string;
}

export class Dns extends Base<DnsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: DnsState = { d: null, list: [], note: '', busy: false, tests: {}, sure: '' };
  componentDidMount() {
    this.read();
  }
  async read() {
    try {
      const d = await call('GET', '/api/dns');
      this.setState({ d: d as any, list: d.namespaces.map((n, k) => ({ ...n, key: 'k' + k })), note: '' });
    } catch (e) {
      toast(errorText(e));
    }
  }
  renderVals() {
    const st = this.state,
      d: any = st.d || { subnets: [], server: '' },
      list = st.list;
    const set = (key: string, o: { name: string } | { domain: string }) => this.setState({ list: list.map((n) => (n.key === key ? { ...n, ...o } : n)), note: 'Changes not saved yet' });
    const used = new Set(list.flatMap((n) => n.subnets)),
      byId = Object.fromEntries(d.subnets.map((x: any) => [x.id, x])),
      free = d.subnets.filter((x: any) => !used.has(x.id));
    return {
      title: 'DNS',
      subtitle: 'Namespaces: the domain and DNS servers each subnet uses for its scans and for Create in Prism. A new DNS server also comes in Environments.',
      none: !!st.d && !list.length,
      spaces: list.map((n) => {
        const tr = st.tests[n.key];
        return {
          aria: 'Namespace ' + (n.name || 'without a name'),
          idName: 'dn-n-' + n.key,
          idDomain: 'dn-d-' + n.key,
          idServers: 'dn-s-' + n.key,
          idAdd: 'dn-a-' + n.key,
          name: n.name,
          onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => set(n.key, { name: e.target.value.slice(0, 40) }),
          domain: n.domain,
          onDomain: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => set(n.key, { domain: e.target.value.replace(/\s/g, '').toLowerCase().slice(0, 200) }),
          servers: (
            <Values id={'dn-s-' + n.key} one="DNS server" many="DNS servers" add="Add a DNS server" list={n.servers} onList={(l: any) => set(n.key, { servers: l } as any)} most={4} wrong={notIp} />
          ),
          cantTest: st.busy || !n.domain || !n.servers.length,
          testNote: tr ? 'Asked from ' + tr.server + ', ' + tr.at : 'Asks each server for the domain, from this IT Factory server.',
          hasResults: !!(tr && tr.results.length),
          results: tr ? tr.results.map((r: any) => ({ server: r.server, says: r.says, bg: r.ok ? '#e6f6ee' : '#fde8e6', fg: r.ok ? '#07452f' : '#7a0f15' })) : [],
          test: async () => {
            this.setState({ busy: true });
            try {
              const r = await call('POST', '/api/dns/test', { domain: n.domain, servers: n.servers });
              this.setState((z: any) => ({
                tests: { ...z.tests, [n.key]: { ...r, at: new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) } },
              }));
            } catch (e) {
              toast(errorText(e));
            }
            this.setState({ busy: false });
          },
          noSubnets: !n.subnets.length,
          subnets: n.subnets
            .filter((id: string) => byId[id])
            .map((id: string) => ({
              name: byId[id].name,
              cidr: byId[id].cidr,
              dropLabel: 'Take ' + byId[id].name + ' out of ' + (n.name || 'this namespace'),
              drop: () => set(n.key, { subnets: n.subnets.filter((x: any) => x !== id) } as any),
            })),
          free: free.map((x: any) => ({ id: x.id, label: x.name + ' · ' + x.cidr })),
          noFree: !free.length,
          onAdd: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => e.target.value && set(n.key, { subnets: [...n.subnets, e.target.value] } as any),
          addAll: () => set(n.key, { subnets: [...n.subnets, ...free.map((x: any) => x.id)] } as any),
          removeText: st.sure === n.key ? 'Click again to remove it' : 'Remove this namespace',
          remove: () => {
            if (st.sure !== n.key) return this.setState({ sure: n.key });
            this.setState({ sure: '', list: list.filter((x) => x.key !== n.key), note: 'Changes not saved yet' });
          },
        };
      }),
      full: list.length >= 40,
      add: () => this.setState({ list: [...list, { key: 'n' + Date.now(), id: '', name: '', domain: '', servers: [], subnets: [] }], note: 'Changes not saved yet' }),
      cantSave: st.busy || !st.d,
      note: st.note,
      save: async () => {
        this.setState({ busy: true });
        try {
          const d2 = await call('PUT', '/api/dns', {
            namespaces: list.map((n) => ({ id: n.id || '', name: n.name, domain: n.domain, servers: n.servers, subnets: n.subnets })),
          });
          if ((d2.added || []).length) {
            toast('DNS saved' + inEnvs(d2.added));
            load();
          }
          this.setState({
            d: d2,
            list: d2.namespaces.map((n, k) => ({ ...n, key: 'k' + k })),
            note: 'Saved. The next scans of these subnets ask these servers.',
            tests: {},
          });
        } catch (e) {
          this.setState({ note: errorText(e) });
        }
        this.setState({ busy: false });
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<Dns['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="admin" page="Dns" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">{v.title}</h1>
            <p className="m-0 muted" style={{ marginTop: '6px' }}>
              {v.subtitle}
            </p>
          </div>
        </div>
        <div className="col gap-24" style={{ maxWidth: '960px' }}>
          <p className="m-0" style={{ padding: '14px 18px', borderRadius: '14px', background: '#f8f0ef' }}>
            A namespace is a domain and the DNS servers that know it. The scans of its subnets ask these servers for the names of the addresses that answer, and Create in Prism gives them, with the
            domain, to the AHV IPAM of the new subnet. A subnet in no namespace keeps the resolver of the IT Factory server. Only servers of the lab: a public resolver is refused.
          </p>
          {v.none ? (
            <p className="m-0">
              {'No namespace yet. Such as '}
              <span className="mono">emeagso2026.local</span>
              {' with adds01 and adds02, or a home lab with 192.168.1.0/24 known by its router and 10.10.10.0/24 by FreeIPA.'}
            </p>
          ) : null}
          {v.spaces?.map((n, i) => (
            <section key={i} aria-label={n?.aria} className="card">
              <div className="row wrap gap-12">
                <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                  <label htmlFor={n?.idName} className="w-500">
                    Name
                  </label>
                  <input id={n?.idName} type="text" autoComplete="off" value={n?.name} onChange={n?.onName} className="field" />
                </div>
                <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                  <label htmlFor={n?.idDomain} className="w-500">
                    Domain
                  </label>
                  <input id={n?.idDomain} type="text" autoComplete="off" value={n?.domain} onChange={n?.onDomain} className="field mono" />
                </div>
              </div>
              <div className="col gap-6">
                <label htmlFor={n?.idServers} className="w-500">
                  DNS servers
                </label>
                {n?.servers}
                <span className="fs-14 muted">One address in each box, 4 at most, asked in this order.</span>
              </div>
              <div className="row wrap middle gap-10">
                <button
                  type="button"
                  onClick={n?.test}
                  disabled={n?.cantTest}
                  className="ink w-600"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  Test it
                </button>
                <span className="fs-14 muted">{n?.testNote}</span>
              </div>
              {n?.hasResults ? (
                <ul className="m-0 col gap-6" style={{ padding: '0', listStyle: 'none' }}>
                  {n?.results?.map((r: any, i: number) => (
                    <li key={i} style={{ display: 'flex', flexWrap: 'wrap', gap: '6px 12px', padding: '8px 12px', borderRadius: '10px', background: r?.bg, color: r?.fg }}>
                      <span className="w-600 mono">{r?.server}</span>
                      <span>{r?.says}</span>
                    </li>
                  ))}
                </ul>
              ) : null}
              <div className="col gap-8">
                <span className="w-500">Subnets that use it</span>
                {n?.noSubnets ? <span className="fs-14 muted">None yet.</span> : null}
                <div className="row wrap gap-8">
                  {n?.subnets?.map((b: any, i: number) => (
                    <span key={i} className="inline-row middle gap-6" style={{ minHeight: '36px', padding: '0 6px 0 12px', borderRadius: '999px', background: '#f8f0ef' }}>
                      <span className="w-600">{b?.name}</span>
                      <span className="muted mono" style={{ fontSize: '13px' }}>
                        {b?.cidr}
                      </span>
                      <button
                        type="button"
                        onClick={b?.drop}
                        aria-label={b?.dropLabel}
                        className="ink"
                        style={{
                          minWidth: '28px',
                          minHeight: '28px',
                          border: '0',
                          borderRadius: '50%',
                          background: '#ffffff',
                          fontSize: '16px',
                          lineHeight: '1',
                        }}
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
                <div className="row wrap gap-10 middle">
                  <label htmlFor={n?.idAdd} className="sr">
                    {'Add a subnet to '}
                    {n?.name}
                  </label>
                  <select
                    id={n?.idAdd}
                    value=""
                    onChange={n?.onAdd}
                    className="border-box same-font ink"
                    style={{
                      minHeight: '46px',
                      padding: '0 14px',
                      background: '#ffffff',
                      border: '1px solid #a0827f',
                      borderRadius: '12px',
                      width: 'auto',
                      minWidth: '260px',
                      maxWidth: '100%',
                    }}
                  >
                    <option value="">Add a subnet…</option>
                    {n?.free?.map((o: any, i: any) => (
                      <option key={i} value={o?.id}>
                        {o?.label}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={n?.addAll}
                    disabled={n?.noFree}
                    className="ink w-600"
                    style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                  >
                    Add every subnet in no namespace
                  </button>
                </div>
              </div>
              <div className="row" style={{ justifyContent: 'flex-end' }}>
                <button
                  type="button"
                  onClick={n?.remove}
                  className="w-600 bad"
                  style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
                >
                  {n?.removeText}
                </button>
              </div>
            </section>
          ))}
          <div className="row wrap middle gap-12">
            <button
              type="button"
              onClick={v.add}
              disabled={v.full}
              className="ink w-600"
              style={{ minHeight: '44px', padding: '0 18px', borderRadius: '12px', border: '1px solid #ecd9d7', background: '#ffffff' }}
            >
              New namespace
            </button>
          </div>
          <div className="row wrap middle gap-14" style={{ paddingTop: '8px', borderTop: '1px solid #ecd9d7' }}>
            <button
              type="button"
              onClick={v.save}
              disabled={v.cantSave}
              className="w-600"
              style={{ minHeight: '46px', padding: '0 22px', borderRadius: '12px', border: '0', background: '#b3161f', color: '#ffffff' }}
            >
              Save
            </button>
            <span role="status" className="fs-14 muted">
              {v.note}
            </span>
          </div>
        </div>
      </div>
    </Shell>
  );
}
