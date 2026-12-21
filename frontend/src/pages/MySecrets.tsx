import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { KubeconfigsView } from '../clouds';
import { act, call } from '../core/api';
import { copyLater, copyText, download, genPw } from '../core/browser';
import { Base, color } from '../core/page';
import { S, me, readOnly, roToast, set, toast } from '../core/state';
import type { Secret } from '../core/answers';

export interface MySecretsState {
  len: number;
  sym: boolean;
  pw: string;
  pn: string;
  pu: string;
  uEdit: string;
  uVal: string;
  kt: string;
  kn: string;
  kc: string;
  open: any;
  del: string;
  busy: boolean;
  tab: string;
  kubePick: string;
  kubeAdd: number;
}

// ---------- my secrets
export const SECRET_TABS = [
  ['all', 'All', () => true],
  ['pw', 'Logins', (x: any) => x.type === 'Password'],
  ['ssh', 'SSH keys', (x: any) => /^SSH/.test(x.type)],
  ['kube', 'Kubeconfigs', (x: any) => x.type === 'kubeconfig'], // 2.4c
];

export class MySecrets extends Base<MySecretsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: MySecretsState = { len: 24, sym: true, pw: genPw(), pn: '', pu: '', uEdit: '', uVal: '', kt: 'ed', kn: '', kc: me(), open: {}, del: '', busy: false, tab: 'all', kubePick: '', kubeAdd: 0 };
  async get(r: Secret, how: string) {
    try {
      return (await call('POST', `/api/secrets/${r.id}/reveal`, { how })).value;
    } catch (e) {
      toast(errorText(e));
      return null;
    }
  }
  renderVals() {
    const s = this.state,
      kube = s.tab === 'kube',
      list = S.secrets.filter(SECRET_TABS.find((x) => x[0] === s.tab)![2] as any);
    const tabsView = (
      <div key="tabs" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
        <div role="tablist" aria-label="My secrets" style={{ display: 'flex', flexWrap: 'wrap', gap: 6, padding: 4, borderRadius: 14, background: '#eef1f8' }}>
          {SECRET_TABS.map(([id, label, f]) => (
            <button
              key={id as any}
              type="button"
              role="tab"
              aria-selected={s.tab === id}
              onClick={() => this.setState({ tab: id as any })}
              style={{
                minHeight: 40,
                padding: '0 16px',
                borderRadius: 10,
                border: 0,
                font: 'inherit',
                fontWeight: s.tab === id ? 600 : 500,
                cursor: 'pointer',
                background: s.tab === id ? '#ffffff' : 'transparent',
                color: '#101a3a',
                boxShadow: s.tab === id ? '0 1px 2px rgba(16,26,58,.12)' : 'none',
              }}
            >
              {label + ' (' + S.secrets.filter(f as any).length + ')'}
            </button>
          ))}
        </div>
        <span style={{ flex: 1 }} />
        {(s.tab === 'all' || kube) && (
          <button
            type="button"
            onClick={() => (readOnly() ? roToast() : this.setState({ tab: 'kube', kubeAdd: Date.now() }))}
            style={{
              minHeight: 46,
              padding: '0 20px',
              borderRadius: 12,
              border: 0,
              background: '#2346e8',
              color: '#ffffff',
              font: 'inherit',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Add a kubeconfig
          </button>
        )}
      </div>
    );
    return {
      tabsView,
      kubeView: kube ? (
        <KubeconfigsView
          key="kube"
          call={call}
          toast={toast}
          secrets={S.secrets}
          done={(st: any) => set(st)}
          download={download}
          copyLater={copyLater}
          readOnly={readOnly()}
          roToast={roToast}
          first={s.kubePick}
          addSignal={s.kubeAdd}
        />
      ) : null,
      has: !kube && list.length > 0,
      empty: !kube && list.length === 0,
      // 2.5a (Jerem, 18 December 15:42: "the same view if I select logins or ssh keys or kubeconfigs"): each tab has its own form only
      formPw: s.tab === 'all' || s.tab === 'pw',
      formKey: s.tab === 'all' || s.tab === 'ssh',
      emptyText:
        { pw: 'No password saved yet. Make one below.', ssh: 'No SSH key saved yet. Make one below.' }[s.tab] || 'Nothing saved yet. Make a password or an SSH key below, or add a kubeconfig.',
      rows: list.map((r) => {
        const ssh = /^SSH/.test(r.type),
          kc = r.type === 'kubeconfig',
          open = s.open[r.id] !== undefined;
        if (kc)
          return {
            ...r,
            type: 'Kubeconfig',
            isPw: false,
            hasUser: false,
            copyUser: () => {},
            editing: false,
            uVal: '',
            onU: () => {},
            editUser: () => {},
            userLabel: '',
            saveUser: async () => {},
            isKey: false,
            open: false,
            val: '',
            copy: () => this.setState({ tab: 'kube', kubePick: r.id }),
            showLabel: 'Open',
            show: () => this.setState({ tab: 'kube', kubePick: r.id }),
            delLabel: s.del === r.id ? 'Click again' : 'Delete',
            del: () => {
              if (readOnly()) return roToast();
              if (s.del !== r.id) return this.setState({ del: r.id });
              act('DELETE', `/api/secrets/${r.id}`, undefined, r.name + ' deleted');
            },
          };
        // 2.6d (Jerem, 21 December 2026, 09:44: "add the copy username also with the account"): the user name of a password
        const pwd = r.type === 'Password',
          editing = s.uEdit === r.id;
        return {
          ...r,
          isPw: pwd,
          hasUser: pwd && !!r.user,
          copyUser: () => copyText(r.user, 'User name'),
          editing,
          uVal: s.uVal,
          onU: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ uVal: e.target.value }),
          editUser: () => this.setState({ uEdit: editing ? '' : r.id, uVal: r.user || '' }),
          userLabel: r.user ? 'Change user name' : 'Add a user name',
          saveUser: async () => {
            if (readOnly()) return roToast();
            if (await act('PUT', `/api/secrets/${r.id}/user`, { user: s.uVal.trim() }, s.uVal.trim() ? 'User name saved' : 'User name taken off')) this.setState({ uEdit: '', uVal: '' });
          },
          isKey: /key/i.test(r.type),
          open,
          val: s.open[r.id] || '',
          copy: () => (ssh ? copyText(r.pub, 'Public key') : copyLater(() => this.get(r, 'copy'), r.type === 'Password' ? 'Password' : 'Private key')),
          showLabel: open ? 'Hide' : 'Show',
          show: async () => {
            if (open) {
              const o = { ...s.open };
              delete o[r.id];
              return this.setState({ open: o });
            }
            const v = ssh ? r.pub : await this.get(r, 'show');
            if (v !== null) this.setState((z: any) => ({ open: { ...z.open, [r.id]: v } }));
          },
          dl: async () => {
            const v = await this.get(r, 'copy');
            if (v !== null) download(r.name.replace(/[^A-Za-z0-9._-]+/g, '-') + '.key', v);
          },
          delLabel: s.del === r.id ? 'Click again' : 'Delete',
          del: () => {
            if (readOnly()) return roToast();
            if (s.del !== r.id) return this.setState({ del: r.id });
            act('DELETE', `/api/secrets/${r.id}`, undefined, r.name + ' deleted');
          },
        };
      }),
      chars: color(s.pw),
      len: s.len,
      sym: s.sym,
      pn: s.pn,
      kn: s.kn,
      kc: s.kc,
      isEd: s.kt === 'ed',
      isRsa: s.kt === 'rsa',
      noPn: !s.pn.trim() || readOnly() || s.busy,
      noKn: !s.kn.trim() || readOnly() || s.busy,
      onLen: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        const len = Number(e.target.value);
        this.setState({ len, pw: genPw(len, s.sym) });
      },
      onSym: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        const sym = e.target.checked;
        this.setState({ sym, pw: genPw(s.len, sym) });
      },
      again: () => this.setState({ pw: genPw(s.len, s.sym) }),
      onPn: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ pn: e.target.value }),
      onPu: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ pu: e.target.value }),
      pu: s.pu,
      onKn: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ kn: e.target.value }),
      onKc: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ kc: e.target.value }),
      setEd: () => this.setState({ kt: 'ed' }),
      setRsa: () => this.setState({ kt: 'rsa' }),
      savePw: async () => {
        this.setState({ busy: true });
        const r = await act('POST', '/api/secrets', { kind: 'password', name: s.pn.trim(), value: s.pw, user: s.pu.trim() }, 'Password saved');
        this.setState((r ? { busy: false, pn: '', pu: '', pw: genPw(s.len, s.sym) } : { busy: false }) as any);
      },
      saveKey: async () => {
        this.setState({ busy: true });
        const r = await act('POST', '/api/secrets', { kind: s.kt === 'ed' ? 'ed25519' : 'rsa', name: s.kn.trim(), comment: s.kc }, 'SSH key saved');
        this.setState((r ? { busy: false, kn: '' } : { busy: false }) as any);
      },
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<MySecrets['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="MySecrets" v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">My secrets</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            {'Only you can see these in '}
            {v.app}. Admins cannot open them.
          </p>
        </div>{' '}
        {v.tabsView} {v.kubeView}{' '}
        {v.has ? (
          <div className="scroll-x">
            <table className="t left" style={{ width: '100%', minWidth: '720px' }}>
              <thead>
                <tr>
                  <th scope="col" className="th" style={{ width: '30%' }}>
                    Name
                  </th>
                  <th scope="col" className="th" style={{ width: '18%' }}>
                    Type
                  </th>
                  <th scope="col" className="th" style={{ width: '20%' }}>
                    Added
                  </th>
                  <th scope="col" className="th" style={{ width: '32%' }}>
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody>
                {v.rows?.map((r, i) => (
                  <tr key={i}>
                    <th scope="row" className="w-600 break" style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                      {r?.name}
                      {r?.hasUser ? <div className="mono fs-14 w-400 muted break">{r?.user}</div> : null}
                      {r?.open ? <div className="mono fs-14 w-400 break">{r?.val}</div> : null}
                      {r?.editing ? (
                        <div className="row wrap middle gap-8 w-400" style={{ marginTop: 8 }}>
                          <label htmlFor={'u-' + r?.id} className="fs-14">
                            User name
                          </label>
                          <input id={'u-' + r?.id} type="text" value={r?.uVal} onChange={r?.onU} className="field fs-14" style={{ maxWidth: 260 }} />
                          <button type="button" onClick={r?.saveUser} className="btn main">
                            Save
                          </button>
                        </div>
                      ) : null}
                    </th>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>{r?.type}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>{r?.added}</td>
                    <td style={{ padding: '12px', borderBottom: '1px solid #dce1ee' }}>
                      <div className="row wrap gap-8">
                        <button type="button" onClick={r?.copy} className="btn" style={{ textDecoration: 'none' }}>
                          {r?.isPw ? 'Copy password' : 'Copy'}
                        </button>
                        {r?.hasUser ? (
                          <button type="button" onClick={r?.copyUser} className="btn" style={{ textDecoration: 'none' }}>
                            Copy user name
                          </button>
                        ) : null}
                        {r?.isPw ? (
                          <button type="button" onClick={r?.editUser} className="btn" style={{ textDecoration: 'none' }}>
                            {r?.userLabel}
                          </button>
                        ) : null}
                        <button type="button" onClick={r?.show} className="btn" style={{ textDecoration: 'none' }}>
                          {r?.showLabel}
                        </button>
                        {r?.isKey ? (
                          <button type="button" onClick={(r as any)?.dl} className="btn" style={{ textDecoration: 'none' }}>
                            Private key
                          </button>
                        ) : null}
                        <button
                          type="button"
                          onClick={r?.del}
                          className="inline-row middle centered gap-8 w-600 border-box bad-user"
                          style={{
                            minHeight: '46px',
                            padding: '0 20px',
                            borderRadius: '12px',
                            textDecoration: 'none',
                            border: '1px solid #e6bdb9',
                            background: '#ffffff',
                          }}
                        >
                          {r?.delLabel}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {v.empty ? <p className="m-0 muted">{v.emptyText}</p> : null}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          {v.formPw ? (
            <section className="col gap-16 min-0" style={{ maxWidth: '640px' }}>
              <h2 className="h2">New password</h2>
              <div aria-live="polite" className="mono w-600 break" style={{ padding: '18px', borderRadius: '16px', background: '#eef1f8', fontSize: '22px' }}>
                {v.chars?.map((c, i) => (
                  <span key={i} style={{ color: c?.k }}>
                    {c?.c}
                  </span>
                ))}
              </div>
              <div className="col gap-2">
                <label htmlFor="len" className="w-500">
                  {v.len}
                  {' characters'}
                </label>
                <input id="len" type="range" min="12" max="48" value={v.len} onChange={v.onLen} className="m-0" style={{ width: '100%', height: '44px', accentColor: '#2346e8' }} />
              </div>
              <label htmlFor="sym" className="row middle gap-12" style={{ minHeight: '44px' }}>
                <input id="sym" type="checkbox" checked={v.sym} onChange={v.onSym} className="check" />
                Include symbols
              </label>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="pn" className="w-500">
                  Name
                </label>
                <input id="pn" type="text" value={v.pn} onChange={v.onPn} className="field" />
              </div>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="pu" className="w-500">
                  User name <span className="muted fs-14">(optional)</span>
                </label>
                <input id="pu" type="text" autoComplete="off" value={v.pu} onChange={v.onPu} className="field" />
              </div>
              <div className="row wrap middle gap-8">
                <button type="button" onClick={v.savePw} disabled={v.noPn} className="btn main" style={{ textDecoration: 'none' }}>
                  Save password
                </button>
                <button type="button" onClick={v.again} className="btn" style={{ textDecoration: 'none' }}>
                  Generate again
                </button>
              </div>
            </section>
          ) : null}
          {v.formKey ? (
            <section className="col gap-16 min-0" style={{ maxWidth: '640px' }}>
              <h2 className="h2">New SSH key</h2>
              <fieldset className="group">
                <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                  Type
                </legend>
                <div className="col gap-6">
                  <label htmlFor="kt6158" className="option">
                    <input id="kt6158" type="radio" name="kt" checked={v.isEd} onChange={v.setEd} className="check" />
                    Ed25519, recommended
                  </label>
                  <label htmlFor="kt3572" className="option">
                    <input id="kt3572" type="radio" name="kt" checked={v.isRsa} onChange={v.setRsa} className="check" />
                    RSA 4096, for older equipment
                  </label>
                </div>
              </fieldset>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="kn" className="w-500">
                  Name
                </label>
                <input id="kn" type="text" value={v.kn} onChange={v.onKn} className="field" />
              </div>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="kc" className="w-500">
                  Comment
                </label>
                <input id="kc" type="text" value={v.kc} onChange={v.onKc} className="field fs-14 mono" />
                <span className="fs-14 muted">Appears at the end of the public key.</span>
              </div>
              <div className="row wrap middle gap-8">
                <button type="button" onClick={v.saveKey} disabled={v.noKn} className="btn main" style={{ textDecoration: 'none' }}>
                  Generate and save key
                </button>
              </div>
            </section>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
