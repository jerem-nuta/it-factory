import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { call } from '../core/api';
import { copyText } from '../core/browser';
import { dateText } from '../core/dates';
import { Base } from '../core/page';
import { toast } from '../core/state';
import type { LocalAccountsDone, LocalAccountsGone, MaintAdminsSaved } from '../core/answers';

export interface MaintAdminsState {
  v: null | LocalAccountsGone | MaintAdminsSaved | LocalAccountsDone;
  dir: string;
  name: string;
  newName: string;
  shown: string;
  shownName: string;
  busy: boolean;
  open: boolean;
  found: null | { n: string; ou: string }[];
  fErr: string;
}

// ---------- Administration, Updates: the updater service of the server checks, installs and goes back; this page asks and watches
// 2.3: Maintenance, Maintenance admins: the directory group of the Maintenance view, and the named local accounts
export class MaintAdmins extends Base<MaintAdminsState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: MaintAdminsState = { v: null, dir: '', name: '', newName: '', shown: '', shownName: '', busy: false, open: false, found: null, fErr: '' };
  componentDidMount() {
    this.load();
  }
  componentWillUnmount() {
    (this as any).gone = true;
    clearTimeout((this as any).timer);
  }
  // 2.5c: the groups of the directory, while the name is typed
  find(name: string, dir: string) {
    clearTimeout((this as any).timer);
    (this as any).timer = setTimeout(async () => {
      try {
        const r = await call('GET', `/api/maint-admins/groups?dir=${encodeURIComponent(dir)}&q=${encodeURIComponent(name.trim())}`);
        if (!(this as any).gone && name === this.state.name && dir === this.state.dir) this.setState({ found: r.groups, fErr: '' });
      } catch (e) {
        if (!(this as any).gone && name === this.state.name && dir === this.state.dir) this.setState({ found: [], fErr: errorText(e) });
      }
    }, 250);
  }
  async load() {
    try {
      const v = await call('GET', '/api/maint-admins');
      if (!(this as any).gone) this.setState({ v, dir: (v.group && v.group.dir) || (v.dirs[0] && v.dirs[0].id) || '', name: (v.group && v.group.name) || '' });
    } catch (e) {
      toast(errorText(e));
    }
  }
  renderVals() {
    const s = this.state,
      v: any = s.v || { dirs: [], locals: [], group: {}, me: '' },
      d: any = v.dirs.find((x: any) => x.id === s.dir) || {},
      found = s.found || [];
    const g: any = v.group || {};
    const changed = s.name.trim() && (s.name.trim() !== g.name || s.dir !== g.dir);
    const locals = [
      {
        name: 'emergency@local',
        note: 'The emergency account: no phone code, by design',
        code: 'never',
        last: v.emergencyLast ? dateText(new Date(v.emergencyLast).getTime()) : 'never',
        canRemove: false,
      },
    ].concat(
      v.locals.map((a: any) => ({
        name: a.name,
        note: 'Named local account, added by ' + (a.by || '?'),
        code: a.code ? 'set' : 'at its first sign-in',
        last: a.last ? dateText(new Date(a.last).getTime()) : 'never',
        canRemove: a.name !== v.me,
        removeAria: 'Remove ' + a.name,
        remove: async () => {
          if (!window.confirm('Remove ' + a.name + '? Its sessions end and its phone code goes.')) return;
          try {
            const nv = await call('DELETE', `/api/local-accounts/${encodeURIComponent(a.name)}`);
            this.setState({ v: nv });
            toast(a.name + ' removed');
          } catch (e) {
            toast(errorText(e));
          }
        },
      })),
    );
    return {
      groupNow: g.name ? 'Today: ' + g.name + ' in ' + (v.dirs.find((x: any) => x.id === g.dir)?.name || '?') + '.' : 'No group yet: only the local accounts are maintenance admins.',
      dirs: v.dirs,
      dir: s.dir,
      onDir: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ dir: e.target.value, found: null, open: false }),
      name: s.name,
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        this.setState({ name: e.target.value, open: true });
        this.find(e.target.value, s.dir);
      },
      onFind: () => {
        if (s.open || !s.dir) return;
        this.setState({ open: true });
        this.find(s.name, s.dir);
      },
      finding: s.open && !!s.dir,
      noFind: () => this.setState({ open: false }),
      found: found.map((x) => ({ name: x.n, ou: x.ou ? 'In ' + x.ou : '', pick: () => this.setState({ name: x.n, open: false }) })),
      fSays:
        s.fErr ||
        (!s.found
          ? 'Looking in ' + (d.name || 'the directory') + '…'
          : found.length
            ? found.length < 20
              ? ''
              : 'The first 20. Type more letters to find another.'
            : 'No group of ' + d.name + ' has this in its name.'),
      cantSave: !changed || s.busy,
      saveGroup: async () => {
        this.setState({ busy: true });
        try {
          const nv = await call('PUT', '/api/maint-admins', { dir: s.dir, name: s.name.trim() });
          this.setState({ v: nv, name: nv.group.name, busy: false, open: false });
          toast(nv.unread ? 'Saved. ' + nv.unread : 'Saved: ' + nv.group.name + ' sees the Maintenance view');
        } catch (e) {
          this.setState({ busy: false });
          toast(errorText(e));
        }
      },
      locals,
      newName: s.newName,
      onNew: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ newName: e.target.value.toLowerCase() }),
      cantAdd: !/^[a-z][a-z0-9.-]{1,30}(@local)?$/.test(s.newName.trim()) || s.busy,
      addLocal: async () => {
        try {
          const r = await call('POST', '/api/local-accounts', { name: s.newName.trim() });
          this.setState({ v: r, newName: '', shown: r.password, shownName: r.name });
        } catch (e) {
          toast(errorText(e));
        }
      },
      shown: s.shown,
      shownName: s.shownName,
      copyShown: () => copyText(s.shown, 'The password'),
      hideShown: () => this.setState({ shown: '', shownName: '' }),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<MaintAdmins['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="maint" page="MaintAdmins" banner v={v as any}>
      <div className="body">
        <div className="row wrap top gap-16">
          <div style={{ flex: '1 1 380px' }}>
            <h1 className="h1">Maintenance admins</h1>
            <p className="m-0" style={{ color: '#4f6664', marginTop: '6px' }}>
              Who sees the Maintenance view. Only maintenance admins change this page; Groups and rights does not offer this right.
            </p>
          </div>
        </div>
        <div className="col gap-24" style={{ maxWidth: '860px' }}>
          <section aria-labelledby="ma-g" className="col gap-16" style={{ padding: '24px', border: '1px solid #d3e6e4', borderRadius: '16px' }}>
            <h2 id="ma-g" className="m-0 w-700" style={{ fontSize: '20px' }}>
              Directory group
            </h2>
            <p className="m-0" style={{ color: '#4f6664' }}>
              {'Its members see the Maintenance view and give a phone code at each sign-in, whatever General settings say. '}
              {v.groupNow}
            </p>
            <div className="row wrap gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 220px' }}>
                <label htmlFor="ma-dir" className="w-500">
                  Directory
                </label>
                <select
                  id="ma-dir"
                  value={v.dir}
                  onChange={v.onDir}
                  className="border-box same-font"
                  style={{
                    width: '100%',
                    minHeight: '46px',
                    padding: '0 14px',
                    color: '#0d2a29',
                    background: '#ffffff',
                    border: '1px solid #8aa5a3',
                    borderRadius: '12px',
                  }}
                >
                  {v.dirs?.map((d: any, i: any) => (
                    <option key={i} value={d?.id}>
                      {d?.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="min-0 col gap-6" style={{ flex: '2 1 280px' }}>
                <label htmlFor="ma-name" className="w-500">
                  Group
                </label>
                <input
                  id="ma-name"
                  type="text"
                  autoComplete="off"
                  spellCheck="false"
                  value={v.name}
                  onChange={v.onName}
                  onFocus={v.onFind}
                  maxLength={'256' as any}
                  aria-describedby="ma-hint"
                  className="border-box same-font"
                  style={{
                    width: '100%',
                    minHeight: '46px',
                    padding: '0 14px',
                    color: '#0d2a29',
                    background: '#ffffff',
                    border: '1px solid #8aa5a3',
                    borderRadius: '12px',
                  }}
                />
                <span id="ma-hint" className="fs-14" style={{ color: '#4f6664' }}>
                  Type a part of its name, then choose it in the list.
                </span>
                {v.finding ? (
                  <div role="group" aria-label="Groups found" className="col gap-2" style={{ padding: '8px', borderRadius: '14px', background: '#eaf5f4', maxHeight: '300px', overflow: 'auto' }}>
                    {v.found?.map((g, i) => (
                      <button
                        key={i}
                        type="button"
                        onClick={g?.pick}
                        className="fixed-size col centered left"
                        style={{
                          minHeight: '46px',
                          padding: '4px 12px',
                          border: '0',
                          borderRadius: '10px',
                          background: '#ffffff',
                          color: '#0d2a29',
                          lineHeight: '1.3',
                        }}
                      >
                        <span className="w-600 break">{g?.name}</span>
                        <span className="fs-14" style={{ color: '#4f6664' }}>
                          {g?.ou}
                        </span>
                      </button>
                    ))}
                    {v.fSays ? (
                      <p role="status" className="m-0 fs-15" style={{ padding: '6px 12px', color: '#4f6664' }}>
                        {v.fSays}
                      </p>
                    ) : null}
                    <button
                      type="button"
                      onClick={v.noFind}
                      className="w-600"
                      style={{
                        alignSelf: 'flex-start',
                        minHeight: '38px',
                        padding: '0 12px',
                        border: '0',
                        borderRadius: '10px',
                        background: 'transparent',
                        color: '#0f3d3b',
                        textDecoration: 'underline',
                      }}
                    >
                      Close the list
                    </button>
                  </div>
                ) : null}
              </div>
            </div>
            <div className="row wrap middle gap-12">
              <button
                type="button"
                onClick={v.saveGroup}
                disabled={v.cantSave}
                className="inline-row middle centered gap-8 w-600 border-box"
                style={{
                  minHeight: '46px',
                  padding: '0 20px',
                  borderRadius: '12px',
                  textDecoration: 'none',
                  border: '0',
                  background: '#0f3d3b',
                  color: '#ffffff',
                }}
              >
                Save
              </button>
              <span className="fs-14" style={{ color: '#4f6664' }}>
                You must stay a maintenance admin after the change, or keep a named local account.
              </span>
            </div>
          </section>
          <section aria-labelledby="ma-l" className="col gap-16" style={{ padding: '24px', border: '1px solid #d3e6e4', borderRadius: '16px' }}>
            <h2 id="ma-l" className="m-0 w-700" style={{ fontSize: '20px' }}>
              Local accounts
            </h2>
            <p className="m-0" style={{ color: '#4f6664' }}>
              For when the directory is down. They sign in with the directory Local. Each named account gives a phone code; the emergency account never does, and each of its sign-ins is in Activity.
            </p>
            <div className="scroll-x" style={{ border: '1px solid #d3e6e4', borderRadius: '14px' }}>
              <table className="t fs-15" style={{ width: '100%' }}>
                <thead>
                  <tr>
                    <th className="left w-500" style={{ padding: '10px 12px', color: '#4f6664', borderBottom: '1px solid #d3e6e4' }}>
                      Account
                    </th>
                    <th className="left w-500" style={{ padding: '10px 12px', color: '#4f6664', borderBottom: '1px solid #d3e6e4' }}>
                      Phone code
                    </th>
                    <th className="left w-500" style={{ padding: '10px 12px', color: '#4f6664', borderBottom: '1px solid #d3e6e4' }}>
                      Last sign-in
                    </th>
                    <th style={{ borderBottom: '1px solid #d3e6e4' }} />
                  </tr>
                </thead>
                <tbody>
                  {v.locals?.map((a: any, i) => (
                    <tr key={i}>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid #d3e6e4' }}>
                        <span className="w-600">{a?.name}</span>
                        <div className="fs-14" style={{ color: '#4f6664' }}>
                          {a?.note}
                        </div>
                      </td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid #d3e6e4' }}>{a?.code}</td>
                      <td style={{ padding: '10px 12px', borderBottom: '1px solid #d3e6e4' }}>{a?.last}</td>
                      <td className="right" style={{ padding: '10px 12px', borderBottom: '1px solid #d3e6e4' }}>
                        {a?.canRemove ? (
                          <button
                            type="button"
                            onClick={a?.remove}
                            aria-label={a?.removeAria}
                            className="inline-row middle centered gap-8 w-600 border-box bad"
                            style={{
                              borderRadius: '12px',
                              textDecoration: 'none',
                              minHeight: '38px',
                              padding: '0 14px',
                              border: '1px solid #e0a19b',
                              background: '#ffffff',
                            }}
                          >
                            Remove
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="row wrap bottom gap-12">
              <div className="min-0 col gap-6" style={{ flex: '1 1 260px' }}>
                <label htmlFor="ma-new" className="w-500">
                  New named local account
                </label>
                <input
                  id="ma-new"
                  type="text"
                  autoComplete="off"
                  value={v.newName}
                  onChange={v.onNew}
                  maxLength={'40' as any}
                  placeholder="jeremie"
                  className="border-box same-font"
                  style={{
                    width: '100%',
                    minHeight: '46px',
                    padding: '0 14px',
                    color: '#0d2a29',
                    background: '#ffffff',
                    border: '1px solid #8aa5a3',
                    borderRadius: '12px',
                  }}
                />
              </div>
              <button
                type="button"
                onClick={v.addLocal}
                disabled={v.cantAdd}
                className="inline-row middle centered gap-8 w-600 border-box"
                style={{
                  minHeight: '46px',
                  padding: '0 20px',
                  borderRadius: '12px',
                  textDecoration: 'none',
                  border: '1px solid #d3e6e4',
                  background: '#ffffff',
                  color: '#0d2a29',
                }}
              >
                Add it
              </button>
            </div>
            {v.shown ? (
              <div role="status" className="col gap-8" style={{ padding: '14px 16px', borderRadius: '12px', background: '#fff4d6', color: '#4a2f00' }}>
                <span className="w-600">{v.shownName}: its password, shown once</span>
                <code className="block break" style={{ padding: '10px 12px', borderRadius: '8px', background: '#ffffff', color: '#0d2a29', fontSize: '16px' }}>
                  {v.shown}
                </code>
                <span className="fs-14">Give it to its owner by hand. A phone code is set at its first sign-in.</span>
                <div className="row gap-8">
                  <button
                    type="button"
                    onClick={v.copyShown}
                    className="inline-row middle centered gap-8 w-600 border-box"
                    style={{
                      padding: '0 20px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      minHeight: '38px',
                      border: '1px solid #d3e6e4',
                      background: '#ffffff',
                      color: '#0d2a29',
                    }}
                  >
                    Copy
                  </button>
                  <button
                    type="button"
                    onClick={v.hideShown}
                    className="inline-row middle centered gap-8 w-600 border-box"
                    style={{
                      padding: '0 20px',
                      borderRadius: '12px',
                      textDecoration: 'none',
                      minHeight: '38px',
                      border: '1px solid #d3e6e4',
                      background: '#ffffff',
                      color: '#0d2a29',
                    }}
                  >
                    Done
                  </button>
                </div>
              </div>
            ) : null}
          </section>
        </div>
      </div>
    </Shell>
  );
}
