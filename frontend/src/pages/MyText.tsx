import { Shell } from '../app/Shell';
import type { Shown } from '../core/shown';
import { act } from '../core/api';
import { Base } from '../core/page';
import { S, readOnly, roToast } from '../core/state';
import { TEXT, TEXT_FONTS, TEXT_SIZES, applyText, textOf } from '../core/text';

export interface MyTextState {
  t: null | { font: string; size: number };
  busy: boolean;
}

export class MyText extends Base<MyTextState> {
  vals() {
    return { ...this.common(), ...this.renderVals() };
  }
  render() {
    const v = this.vals();
    return View(v);
  }
  state: MyTextState = { t: null, busy: false };
  componentWillUnmount() {
    TEXT.tried = null;
    applyText();
  }
  renderVals() {
    const mine = S.prefs?.text,
      def = textOf(S.textDef),
      now = textOf(mine || S.textDef),
      t = this.state.t || now;
    const pick = (o: { font?: string; size?: number }) => {
      const n = { ...t, ...o };
      TEXT.tried = n;
      this.setState({ t: n });
      applyText();
    };
    const word = (x: { font: string; size: number }) => TEXT_FONTS.find((f) => f[0] === x.font)![1] + ', ' + x.size + ' %';
    const changed = t.font !== now.font || t.size !== now.size;
    return {
      fonts: TEXT_FONTS.map(([id, label, , desc]) => ({
        label: label + (id === def.font ? ' (default)' : ''),
        desc,
        on: t.font === id,
        border: t.font === id ? '2px solid #2346e8' : '1px solid #dce1ee',
        bg: t.font === id ? '#eef1f8' : '#ffffff',
        pick: () => pick({ font: id }),
      })),
      sizes: TEXT_SIZES.map((z) => ({
        label: z + ' %' + (z === def.size ? ' (default)' : ''),
        on: t.size === z,
        border: t.size === z ? '2px solid #2346e8' : '1px solid #dce1ee',
        bg: t.size === z ? '#eef1f8' : '#ffffff',
        pick: () => pick({ size: z }),
      })),
      note: changed
        ? 'Shown on this page, not saved yet. Leaving the page without saving puts back ' + word(now) + '.'
        : mine
          ? 'Saved for you: ' + word(now) + '.'
          : 'You use the default: ' + word(def) + '.',
      cantSave: !changed || this.state.busy,
      canReset: !!mine,
      save: async () => {
        if (readOnly()) return roToast();
        this.setState({ busy: true });
        const r = await act('PUT', '/api/me/prefs', { text: t }, 'Saved: ' + word(t));
        TEXT.tried = null;
        this.setState({ busy: false, t: r ? null : t });
        applyText();
      },
      reset: async () => {
        const r = await act('PUT', '/api/me/prefs', { text: null }, 'Back to the default: ' + word(def));
        if (r) {
          TEXT.tried = null;
          this.setState({ t: null });
          applyText();
        }
      },
      isAdmin: S.role === 'Admin',
      defText: word(def),
      cantDef: t.font === def.font && t.size === def.size,
      defLabel: 'Make ' + word(t) + ' the default for everyone',
      setDef: () => act('PUT', '/api/text-default', t, 'Default for everyone: ' + word(t)),
    };
  }
}

// ---------- what the page shows
type Vals = Shown<ReturnType<MyText['vals']>>;
function View(v: Vals) {
  return (
    <Shell area="user" page="MyText" v={v as any}>
      <div className="body">
        <div>
          <h1 className="h1">Text size and font</h1>
          <p className="m-0 muted" style={{ marginTop: '6px' }}>
            {'How '}
            {v.app}
            {' looks for you, on every PC where you sign in. Others are not changed. You see each choice at once, on this whole page.'}
          </p>
        </div>
        <div className="col gap-20" style={{ maxWidth: '760px' }}>
          <fieldset className="group min-0 col gap-8">
            <legend className="w-600" style={{ fontSize: '19px', marginBottom: '8px' }}>
              Font
            </legend>
            {v.fonts?.map((f, i) => (
              <label
                key={i}
                style={{
                  display: 'flex',
                  gap: '12px',
                  alignItems: 'flex-start',
                  padding: '14px',
                  borderRadius: '12px',
                  border: f?.border,
                  background: f?.bg,
                  cursor: 'pointer',
                }}
              >
                <input type="radio" name="tx-font" checked={f?.on} onChange={f?.pick} style={{ width: '20px', height: '20px', margin: '2px 0 0', accentColor: '#2346e8' }} />
                <span className="min-0">
                  <span className="block w-600">{f?.label}</span>
                  <span className="block fs-15 muted">{f?.desc}</span>
                </span>
              </label>
            ))}
          </fieldset>
          <fieldset className="group min-0 col gap-8">
            <legend className="w-600" style={{ fontSize: '19px', marginBottom: '8px' }}>
              Size
            </legend>
            <div className="row wrap gap-8">
              {v.sizes?.map((z, i) => (
                <label
                  key={i}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '10px',
                    minHeight: '46px',
                    padding: '0 16px',
                    borderRadius: '12px',
                    border: z?.border,
                    background: z?.bg,
                    cursor: 'pointer',
                    fontWeight: '500',
                  }}
                >
                  <input type="radio" name="tx-size" checked={z?.on} onChange={z?.pick} className="check" />
                  {z?.label}
                </label>
              ))}
            </div>
            <span className="fs-15 muted">Text, fields and buttons grow together, so nothing overlaps. Your browser's own zoom (Ctrl + and Ctrl −) still works on top of it.</span>
          </fieldset>
          <section aria-label="Sample" className="col gap-12" style={{ padding: '20px 22px', border: '1px solid #dce1ee', borderRadius: '16px' }}>
            <h2 className="m-0 w-650" style={{ fontSize: '19px' }}>
              Sample
            </h2>
            <p className="m-0">The service account svc-backup runs the nightly copy of ahv-prod. Its password changes every 90 days: 0, O, 1, l and I must stay easy to tell apart.</p>
            <div className="scroll-x">
              <table className="t left" style={{ width: '100%', minWidth: '520px', borderCollapse: 'collapse' }}>
                <thead>
                  <tr>
                    <th scope="col" className="w-500 fs-14 muted" style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>
                      Component
                    </th>
                    <th scope="col" className="w-500 fs-14 muted" style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>
                      Address
                    </th>
                    <th scope="col" className="w-500 fs-14 muted" style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>
                      Version
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <th scope="row" className="w-600" style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>
                      ahv-prod
                    </th>
                    <td style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>10.68.6.70</td>
                    <td style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>AOS 7.0.1</td>
                  </tr>
                  <tr>
                    <th scope="row" className="w-600" style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>
                      vcenter-lab
                    </th>
                    <td style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>192.168.1.51</td>
                    <td style={{ padding: '8px 10px', borderBottom: '1px solid #dce1ee' }}>8.0 U3d</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="m-0 fs-15 muted">
              {'Addresses and commands written in a fixed-width font, such as '}
              <span className="mono">ssh nutanix@10.68.6.71</span>, keep that font.
            </p>
          </section>
          <p role="status" className="m-0 fs-15">
            {v.note}
          </p>
          <div className="row wrap gap-8 middle">
            <button type="button" onClick={v.save} disabled={v.cantSave} className="btn main">
              Save
            </button>
            {v.canReset ? (
              <button type="button" onClick={v.reset} className="btn">
                Go back to the default
              </button>
            ) : null}
          </div>
          {v.isAdmin ? (
            <section aria-labelledby="tx-def" className="col gap-10" style={{ padding: '20px 22px', borderRadius: '16px', background: '#eef1f8' }}>
              <h2 id="tx-def" className="m-0 w-650" style={{ fontSize: '19px' }}>
                Default for everyone
              </h2>
              <p className="m-0 fs-15">
                {'Now: '}
                {v.defText}. People who chose their own keep it.
              </p>
              <div>
                <button type="button" onClick={v.setDef} disabled={v.cantDef} className="btn">
                  {v.defLabel}
                </button>
              </div>
            </section>
          ) : null}
        </div>
      </div>
    </Shell>
  );
}
