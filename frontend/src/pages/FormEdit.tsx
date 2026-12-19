import { errorText } from '../core/words';
import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { Icon } from '../core/icons';
import { act, call } from '../core/api';
import { apiList, badValue, inputs, modelOf, needOps, opsOf, optsOf, owns } from '../core/apiforms';
import { Base } from '../core/page';
import { go } from '../core/router';
import { S, me, readOnly, toast } from '../core/state';
import { lintFirst } from '../lint';
import { SAMPLES, closure, findOps, modelLink, parseModel, under } from '../models';
import type { ChangeEvent } from 'react';

export interface FormEditState {
  add?: any;
  aq?: string;
  q?: string;
  model?: string;
  op?: null | string;
  fields?: { id: string; mode: string; label: string; value: string }[];
  name?: string;
  shared?: boolean;
  vals?: any;
  mName?: string;
  mErr?: string;
  mRead?: any;
  mTo?: string;
  link?: string;
  reading?: boolean;
  busy?: boolean;
  named?: boolean;
}

export class FormEdit extends Base<FormEditState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  constructor(p: any) {
    super(p);
    const f = S.forms.find((x) => x.id === S.formId && owns(x));
    (this as any).old = f || null;
    this.state = {
      add: null,
      aq: '',
      q: '',
      model: f ? f.model : S.models[0]?.id || (S.role === 'Admin' ? '+' : ''),
      op: f ? f.op : null,
      fields: f ? f.fields.map((x) => ({ ...x })) : [],
      name: f ? f.name : '',
      shared: f ? f.shared : S.role === 'Admin',
      vals: {},
      mName: '',
      mErr: '',
      mRead: null,
      mTo: '',
      link: '',
      reading: false,
      busy: false,
      named: !!f,
    };
  }
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      m = modelOf(s.model as any),
      ops = opsOf(s.model as any),
      op = ops && ops.find((o: any) => o.id === s.op),
      found = ops ? findOps(ops, s.q as any) : [],
      fld = (id: string) => op.fields.find((y: any) => y.id === id);
    const pick = (o: any) =>
      this.setState({
        op: o.id,
        fields: o.fields.filter((f: any) => f.required).map((f: any) => ({ id: f.id, label: f.label, mode: 'ask', value: '' })),
        vals: {},
        add: null,
        ...(s.named ? {} : { name: o.title + ', ' + m!.name }),
      });
    const bring = (list: any, ids: string[]) => {
      const all = closure(op, list.map((x: any) => x.id).concat(ids)),
        pos = (f: any) => {
          const k = list.findIndex((z: any) => z.id === f.id);
          return k < 0 ? 999 : k;
        };
      return op.fields
        .filter((f: any) => all.includes(f.id))
        .sort((x: any, y: any) => pos(x) - pos(y))
        .map((f: any) => list.find((z: any) => z.id === f.id) || { id: f.id, label: f.label, mode: 'ask', value: '' });
    };
    const setVal = (x: any, v: any) => {
      const f = fld(x.id),
        list = s.fields!.map((y: any) => (y.id === x.id ? { ...y, value: v } : y));
      if (!/\$objectType$/.test(f.key)) return this.setState({ fields: list });
      const keep = list.filter((y: any) => {
          const g = fld(y.id);
          return !(g && g.when && g.when.id === f.id && g.when.is !== v);
        }),
        need = op.fields.filter((g: any) => g.when && g.when.id === f.id && g.when.is === v && !g.own).map((g: any) => g.id);
      this.setState({
        fields: keep.concat(need.filter((id: string) => !keep.some((y: any) => y.id === id)).map((id: string) => ({ id, label: fld(id).label, mode: 'ask', value: '' }))),
      });
    };
    const drop = (x: any) => {
      const f = fld(x.id);
      this.setState({
        fields: s.fields!.filter((y: any) => {
          const g = fld(y.id);
          return !g || (y.id !== x.id && !(f.nf && under(g.key, f.nf)) && !(g.when && g.when.id === f.id));
        }),
      });
    };
    const upd = (id: string, o: any) => this.setState((z: any) => ({ fields: z.fields.map((f: any) => (f.id === id ? { ...f, ...o } : f)) }));
    const rest = op
        ? op.fields.filter((f: any) => !s.fields!.some((x: any) => x.id === f.id) && (!f.when || s.fields!.some((x: any) => x.id === f.when.id && (x.mode === 'ask' || x.value === f.when.is))))
        : [],
      taken = S.forms.some((f) => f !== (this as any).old && f.owner === me() && f.name.toLowerCase() === s.name!.trim().toLowerCase()),
      fixErr = (x: any) => {
        const f = fld(x.id);
        return x.mode !== 'fixed' ? '' : !String(x.value).trim() ? 'Enter the value.' : badValue(f, x.value);
      };
    if (m && !ops) setTimeout(() => needOps(s.model as any));
    const read = (t: string, more?: { reading: boolean }) => {
      try {
        const r = parseModel(t);
        this.setState({
          mRead: r,
          mErr: '',
          mName: this.state.mName || r.name.slice(0, 40),
          mTo: (/nutanix/i.test(r.name) && S.models.find((x) => /nutanix/i.test(x.name))?.id) || this.state.mTo,
          ...more,
        });
      } catch (x) {
        this.setState({ mErr: errorText(x), mRead: null, ...more });
        // 2.3c: where it goes wrong, in plain words (Check what people paste)
        lintFirst(call, /^\s*[{[]/.test(t) ? 'json' : 'yaml', t).then((w) => w && this.state.mErr === errorText(x) && this.setState({ mErr: errorText(x) + ' ' + w }));
      }
    };
    return {
      canModel: admin,
      noModel: !admin && !S.models.length,
      canStarter: admin && !S.models.length,
      addStarter: async () => {
        for (const x of SAMPLES) if (!(await act('POST', '/api/models', { name: x.name as any, ops: x.ops }))) return;
        this.setState({ model: S.models[0].id });
        toast('API models added');
      },
      title: (this as any).old ? 'Edit ' + (this as any).old.name : 'New form',
      models: S.models,
      model: s.model,
      onModel: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ model: e.target.value, op: null, fields: [], q: '', mErr: '', mRead: null }),
      adding: admin && s.model === '+',
      hasModel: !!m,
      link: s.link,
      onLink: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ link: e.target.value, mErr: '' }),
      linkCant: !modelLink(s.link) || s.reading,
      readLink: async () => {
        this.setState({ reading: true, mErr: '', mRead: null });
        try {
          read((await call('POST', '/api/models/read-link', { url: modelLink(s.link) })).text, { reading: false });
        } catch (e) {
          this.setState({ mErr: errorText(e), reading: false });
        }
      },
      mTo: s.mTo,
      onMTo: (e: React.ChangeEvent<HTMLSelectElement, HTMLSelectElement>) => this.setState({ mTo: e.target.value }),
      mNew: !s.mTo,
      mName: s.mName,
      onMName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ mName: e.target.value }),
      mErr: s.mErr,
      mOk: s.mRead ? s.mRead.ops.length + (s.mRead.ops.length === 1 ? ' action found.' : ' actions found.') : '',
      mCant: !s.mRead || (!s.mTo && !s.mName!.trim()) || readOnly(),
      onMFile: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => {
        const f = e.target.files![0];
        if (!f) return;
        if (f.size > 20e6) return this.setState({ mErr: 'This file is too large.', mRead: null });
        f.text().then((t) => read(t));
      },
      addModel: async () => {
        const r = await act('POST', '/api/models', { id: s.mTo, name: s.mName!.trim(), ops: s.mRead.ops }, 'API model added');
        if (r) this.setState({ model: r.id, mRead: null, mName: '', link: '', q: '' });
      },
      q: s.q,
      onQ: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ q: e.target.value }),
      ops: found.slice(0, 6).map((o: any) => ({
        title: o.title,
        area: o.area,
        path: o.path,
        on: s.op === o.id,
        bd: s.op === o.id ? '#2346e8' : '#dce1ee',
        bg: s.op === o.id ? '#e3e9ff' : '#ffffff',
        pick: () => pick(o),
      })),
      moreOps: found.length > 6 ? found.length - 6 + ' more. Type a word to narrow the list.' : '',
      noOps: !!ops && !found.length,
      op,
      noOp: !op,
      fields: op
        ? s
            .fields!.filter((x: any) => fld(x.id))
            .map((x: any) => {
              const f = fld(x.id),
                ch = f.enum || f.type === 'bool' ? optsOf(f) : null,
                wf = f.when && op.fields.find((y: any) => y.id === f.when.id);
              return {
                key: f.key.replace(/\[0\]/g, ''),
                req: f.required,
                only: wf ? 'Only for ' + wf.names[wf.enum.indexOf(f.when.is)].toLowerCase() : '',
                canRemove: !f.required,
                rl: 'Remove ' + x.label,
                remove: () => drop(x),
                label: x.label,
                ll: 'Label for ' + f.key.replace(/\[0\]/g, ''),
                ml: 'How to fill ' + x.label,
                vl: 'Value of ' + x.label,
                onLabel: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upd(x.id, { label: e.target.value.slice(0, 60) }),
                mode: x.mode,
                onMode: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => upd(x.id, { mode: e.target.value }),
                fixed: x.mode === 'fixed',
                choices: ch,
                free: !ch && f.type !== 'list',
                listBox: f.type === 'list' ? apiList('fv-' + f.id.replace(/[^a-z0-9]/gi, '-'), x.label, x.value, (t: any) => setVal(x, t)) : null,
                value: x.value,
                onValue: (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setVal(x, e.target.value),
                err: x.mode === 'fixed' && String(x.value).trim() ? fixErr(x) : '',
              };
            })
        : [],
      hasMore: rest.length > 0,
      moreText: rest.length + (rest.length === 1 ? ' optional field' : ' optional fields'),
      cfld: op
        ? this.combo(
            'cfld',
            rest.map((f: any) => ({ id: f.id, name: f.label, sub: f.key.replace(/\[0\]/g, '') })),
            (id) => this.setState({ fields: bring(s.fields, [id]) }),
          )
        : { opts: [] },
      name: s.name,
      onName: (e: React.ChangeEvent<HTMLInputElement, HTMLInputElement>) => this.setState({ name: e.target.value.slice(0, 60), named: true }),
      taken,
      shAll: s.shared,
      shMe: !s.shared,
      setAll: () => this.setState({ shared: true }),
      setMe: () => this.setState({ shared: false }),
      notAdmin: !admin,
      previewTitle: s.name!.trim() || 'Preview',
      preview: op ? inputs(s.fields, op, s.vals, (id: string, v: any) => this.setState({ vals: { ...s.vals, [id]: v } }), 'pv-') : [],
      cantSave: !op || !s.name!.trim() || taken || s.fields!.some((x: any) => fld(x.id) && fixErr(x)) || s.busy || readOnly(),
      save: async () => {
        this.setState({ busy: true });
        const r = await act(
          (this as any).old ? 'PUT' : 'POST',
          `/api/forms${(this as any).old ? '/' + (this as any).old.id : ''}`,
          {
            name: s.name!.trim(),
            model: s.model,
            op: s.op,
            shared: s.shared,
            fields: s.fields!.filter((x: any) => fld(x.id)).map(({ id, label, mode, value }: { id: any; label: any; mode: any; value: any }) => ({ id, label, mode, value })),
          },
          'Form saved',
        );
        if (!r) return this.setState({ busy: false });
        S.apiTab = 'forms';
        go('ApiForms');
      },
      cancel: () => go('ApiForms'),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<FormEdit['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="ApiForms" v={v as any}>
      <div className="body">
        <h1 className="h1">{v.title}</h1>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(440px, 100%), 1fr))', gap: '40px', alignItems: 'start' }}>
          <div className="col gap-36 min-0">
            <section className="col gap-16 min-0">
              <h2 className="h2">System</h2>
              <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                <label htmlFor="fm" className="w-500">
                  API model
                </label>
                <select id="fm" value={v.model} onChange={v.onModel} className="field">
                  {v.models?.map((o, i) => (
                    <option key={i} value={o?.id}>
                      {o?.name}
                    </option>
                  ))}
                  {v.canModel ? <option value="+">Add an API model</option> : null}
                </select>
              </div>
              {v.noModel ? <p className="m-0 muted">No API model yet. An admin must add one first.</p> : null}
              {v.adding ? (
                <div className="col gap-16" style={{ padding: '20px', borderRadius: '16px', background: '#eef1f8' }}>
                  {v.canStarter ? (
                    <div className="col gap-10">
                      <p className="m-0 muted">
                        {v.app}
                        {' comes with short models for Nutanix, Proxmox and Harbor.'}
                      </p>
                      <div>
                        <button type="button" onClick={v.addStarter} className="btn" style={{ textDecoration: 'none' }}>
                          Add these models
                        </button>
                      </div>
                    </div>
                  ) : null}
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="ml" className="w-500">
                      Link to the API documentation or model
                    </label>
                    <input id="ml" type="text" value={v.link} onChange={v.onLink} className="field" />
                    <span className="fs-14 muted">Nutanix documentation links work as they are.</span>
                  </div>
                  <div>
                    <button type="button" onClick={v.readLink} disabled={v.linkCant} className="btn" style={{ textDecoration: 'none' }}>
                      Read this link
                    </button>
                  </div>
                  <div className="col gap-6">
                    <label htmlFor="mf" className="w-500">
                      Or an API model file
                    </label>
                    <input
                      id="mf"
                      type="file"
                      accept=".json,.yaml,.yml"
                      onChange={v.onMFile}
                      className="border-box same-font ink"
                      style={{
                        width: '100%',
                        minHeight: '46px',
                        background: '#ffffff',
                        border: '1px solid #8a94b3',
                        borderRadius: '12px',
                        padding: '9px 14px',
                      }}
                    />
                    <span className="fs-14 muted">OpenAPI or Swagger.</span>
                  </div>
                  {v.mErr ? (
                    <p role="alert" className="m-0 bad-user fs-15">
                      {v.mErr}
                    </p>
                  ) : null}
                  {v.mOk ? (
                    <>
                      <p className="m-0" style={{ color: '#07452f' }}>
                        {v.mOk}
                      </p>
                      <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                        <label htmlFor="mt" className="w-500">
                          Add it to
                        </label>
                        <select id="mt" value={v.mTo} onChange={v.onMTo} className="field">
                          {v.models?.map((o, i) => (
                            <option key={i} value={o?.id}>
                              {o?.name}
                            </option>
                          ))}
                          <option value="">A new system</option>
                        </select>
                      </div>
                      {v.mNew ? (
                        <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                          <label htmlFor="mn" className="w-500">
                            Name of the system
                          </label>
                          <input id="mn" type="text" value={v.mName} onChange={v.onMName} className="field" />
                        </div>
                      ) : null}
                      <div>
                        <button type="button" onClick={v.addModel} disabled={v.mCant} className="btn main" style={{ textDecoration: 'none' }}>
                          Add this model
                        </button>
                      </div>
                    </>
                  ) : null}
                </div>
              ) : null}
            </section>
            {v.hasModel ? (
              <section className="col gap-16 min-0">
                <h2 className="h2">What do you want to create?</h2>
                <div style={{ position: 'relative' }}>
                  <label htmlFor="fq" className="muted" style={{ position: 'absolute', left: '16px', top: '14px' }}>
                    <Icon name="search" />
                  </label>
                  <input
                    id="fq"
                    type="search"
                    aria-label="What do you want to create"
                    value={v.q}
                    onChange={v.onQ}
                    placeholder="Such as network or storage"
                    className="field"
                    style={{ paddingLeft: '46px' }}
                  />
                </div>
                <div role="group" aria-label="Actions" className="col gap-6">
                  {v.ops?.map((k: any, i: number) => (
                    <button
                      key={i}
                      type="button"
                      onClick={k?.pick}
                      aria-pressed={k?.on}
                      style={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'flex-start',
                        minHeight: '52px',
                        padding: '8px 14px',
                        border: `2px solid ${k?.bd ?? ''}`,
                        borderRadius: '12px',
                        background: k?.bg,
                        color: '#101a3a',
                        textAlign: 'left',
                        lineHeight: '1.35',
                      }}
                    >
                      <span className="w-600">{k?.title}</span>
                      <span className="fs-14">{k?.area}</span>
                      <span className="mono muted break" style={{ fontSize: '12px' }}>
                        {'POST '}
                        {k?.path}
                      </span>
                    </button>
                  ))}
                </div>
                {v.moreOps ? <p className="m-0 muted fs-15">{v.moreOps}</p> : null}
                {v.noOps ? <p className="m-0 muted">Nothing in this model matches. Try another word.</p> : null}
              </section>
            ) : null}
            {v.op ? (
              <>
                <section className="col gap-16 min-0">
                  <h2 className="h2">Fields</h2>
                  <p className="m-0 muted fs-15">Choose what people fill in. Fixed fields are sent without being shown.</p>
                  {v.fields?.map((f: any, i: number) => (
                    <div key={i} className="col gap-10" style={{ padding: '14px 16px', borderRadius: '16px', background: '#eef1f8' }}>
                      <div className="row middle gap-12">
                        <div className="grow min-0">
                          <span className="mono muted break" style={{ fontSize: '13px' }}>
                            {f?.key}
                          </span>
                          {f?.req ? (
                            <>
                              {' '}
                              <span className="fs-14 w-600">Required</span>
                            </>
                          ) : null}
                          {f?.only ? (
                            <>
                              {' '}
                              <span className="fs-14 muted">{f?.only}</span>
                            </>
                          ) : null}
                        </div>
                        {f?.canRemove ? (
                          <button
                            type="button"
                            onClick={f?.remove}
                            aria-label={f?.rl}
                            className="inline-row middle centered bad-user"
                            style={{ width: '44px', height: '44px', padding: '0', border: '0', borderRadius: '12px', background: 'transparent' }}
                          >
                            <Icon name="close" />
                          </button>
                        ) : null}
                      </div>
                      <div className="row wrap gap-10">
                        <div className="min-0" style={{ flex: '2 1 170px' }}>
                          <input type="text" aria-label={f?.ll} value={f?.label} onChange={f?.onLabel} className="field" />
                        </div>
                        <div className="min-0" style={{ flex: '1 1 150px' }}>
                          <select aria-label={f?.ml} value={f?.mode} onChange={f?.onMode} className="field">
                            <option value="ask">Ask</option>
                            <option value="fixed">Fixed value</option>
                          </select>
                        </div>
                      </div>
                      {f?.fixed ? (
                        <>
                          {f?.choices ? (
                            <select aria-label={f?.vl} value={f?.value} onChange={f?.onValue} className="field">
                              <option value="">Choose</option>
                              {f?.choices?.map((o: any, i: number) => (
                                <option key={i} value={o?.v}>
                                  {o?.t}
                                </option>
                              ))}
                            </select>
                          ) : null}
                          {f?.listBox ? <>{f?.listBox}</> : null}
                          {f?.free ? <input type="text" aria-label={f?.vl} value={f?.value} onChange={f?.onValue} placeholder="Value" className="field" /> : null}
                        </>
                      ) : null}
                      {f?.err ? (
                        <p role="alert" className="m-0 bad-user fs-15">
                          {f?.err}
                        </p>
                      ) : null}
                    </div>
                  ))}
                  {v.hasMore ? (
                    <div className="col gap-8">
                      <div className="row middle gap-12">
                        <span className="grow w-500">{v.moreText}</span>
                        <button type="button" aria-label="Add a field" aria-expanded={(v.cfld as any)?.open} onClick={(v.cfld as any)?.toggle} className="icon-btn">
                          <Icon name="plus" />
                        </button>
                      </div>
                      {(v.cfld as any)?.open ? (
                        <div className="panel">
                          <label htmlFor="cfld-q" className="w-500 fs-15">
                            Find a field in the model
                          </label>
                          <input id="cfld-q" type="text" autoComplete="off" autoFocus={v.yes} value={v.aq} onChange={v.onAq} className="field" />
                          <div role="group" aria-label="Suggestions" className="col gap-2">
                            {v.cfld?.opts?.map((o, i) => (
                              <button key={i} type="button" onClick={o?.pick} className="suggestion">
                                <span className="accent row">
                                  <Icon name="plus" size={18} />
                                </span>
                                <span className="min-0">
                                  <span className="block w-600 break">{o?.name}</span>
                                  <span className="block fs-14 muted">{o?.sub}</span>
                                </span>
                              </button>
                            ))}
                            {(v.cfld as any)?.none ? (
                              <p className="m-0 muted fs-15">
                                {'Nothing matches. '}
                                {(v.cfld as any)?.hint}
                              </p>
                            ) : null}
                            {(v.cfld as any)?.canCreate ? (
                              <button
                                type="button"
                                onClick={(v.cfld as any)?.create}
                                className="accent w-600 left break"
                                style={{ minHeight: '46px', padding: '4px 12px', border: '1px dashed #2346e8', borderRadius: '10px', background: '#ffffff' }}
                              >
                                {(v.cfld as any)?.createLabel}
                              </button>
                            ) : null}
                          </div>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </section>
                <section className="col gap-16 min-0">
                  <h2 className="h2">Save as</h2>
                  <div className="min-0 col gap-6" style={{ flex: '0 0 auto' }}>
                    <label htmlFor="fname" className="w-500">
                      Form name
                    </label>
                    <input id="fname" type="text" value={v.name} onChange={v.onName} className="field" />
                  </div>
                  {v.taken ? (
                    <p role="alert" className="m-0 bad-user fs-15">
                      You already have a form with this name.
                    </p>
                  ) : null}
                  {v.isAdmin ? (
                    <fieldset className="group">
                      <legend className="w-500" style={{ padding: '0', marginBottom: '6px' }}>
                        Who can use it
                      </legend>
                      <div className="col gap-6">
                        <label htmlFor="fw8908" className="option">
                          <input id="fw8908" type="radio" name="fw" checked={v.shAll} onChange={v.setAll} className="check" />
                          Everyone
                        </label>
                        <label htmlFor="fw268" className="option">
                          <input id="fw268" type="radio" name="fw" checked={v.shMe} onChange={v.setMe} className="check" />
                          Only me
                        </label>
                      </div>
                    </fieldset>
                  ) : null}
                  {v.notAdmin ? <p className="m-0 muted fs-15">Only you will see it. An admin can share it with everyone.</p> : null}
                </section>
              </>
            ) : null}
          </div>
          <div className="min-0">
            <section aria-label="Preview" className="col gap-18" style={{ padding: '24px', border: '1px solid #dce1ee', borderRadius: '20px' }}>
              <h2 className="h2">{v.previewTitle}</h2>
              {v.op ? (
                <>
                  {v.preview?.map((f: any, i: number) => (
                    <div key={i} className="col gap-6">
                      {f?.isBool ? (
                        <label htmlFor={f?.hid} className="row middle gap-12" style={{ minHeight: '46px' }}>
                          <input id={f?.hid} type="checkbox" checked={f?.val} onChange={f?.onCheck} className="check" />
                          {f?.label}
                        </label>
                      ) : null}
                      {f?.isBox ? (
                        <label htmlFor={f?.hid} className="w-500">
                          {f?.label}
                          {f?.star}
                        </label>
                      ) : null}
                      {f?.isEnum ? (
                        <select id={f?.hid} value={f?.val} onChange={f?.on} className="field">
                          <option value="">Choose</option>
                          {f?.enums?.map((o: any, i: number) => (
                            <option key={i} value={o?.v}>
                              {o?.t}
                            </option>
                          ))}
                        </select>
                      ) : null}
                      {f?.listBox ? <>{f?.listBox}</> : null}
                      {f?.isText ? <input id={f?.hid} type={f?.itype} value={f?.val} onChange={f?.on} autoComplete="off" className="field" /> : null}
                      {f?.err ? (
                        <p role="alert" className="m-0 bad-user fs-15">
                          {f?.err}
                        </p>
                      ) : null}
                      {f?.desc ? <span className="fs-14 muted break">{f?.desc}</span> : null}
                    </div>
                  ))}
                </>
              ) : null}
              {v.noOp ? <p className="m-0 muted">The form appears here once you choose what to create.</p> : null}
            </section>
          </div>
        </div>
        <div className="row wrap middle gap-8" style={{ borderTop: '1px solid #dce1ee', paddingTop: '24px' }}>
          <button type="button" onClick={v.save} disabled={v.cantSave} className="btn main" style={{ textDecoration: 'none' }}>
            Save form
          </button>
          <button type="button" onClick={v.cancel} className="btn" style={{ textDecoration: 'none' }}>
            Cancel
          </button>
        </div>
      </div>
    </Shell>
  );
}
