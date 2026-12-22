import { useRef, useState } from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { call } from '../core/api';
import { AppIcon, shrink, type Small } from '../core/appicon';
import type { DevIcon } from '../core/devops';
import { guess } from '../core/icon';
import { ALERT, AMBER, SEG, SEGB, why } from '../core/library';
import { Base } from '../core/page';
import { S, set } from '../core/state';

// 2.6j (Jerem, 22 December 2026, 18:43): the icons of the tools, the databases and the products. A picture of any size: this page makes it small.
type St = { icons: DevIcon[] | null; err: string };
type Pick = { file: string; key: string; small?: Small; err?: string; done?: boolean };

export class IconAdmin extends Base<St> {
  state: St = { icons: null, err: '' };
  renderVals() {
    return {};
  }
  componentDidMount() {
    void this.load();
  }
  load = async () => {
    try {
      const icons = (await call('GET', '/api/icons')).icons.sort((a, b) => a.label.localeCompare(b.label)); // by alphabet, in each part
      this.setState({ icons, err: '' });
      set({ icons: Object.fromEntries(icons.filter((x) => x.hash).map((x) => [x.key, x.hash])) }); // every page shows them at once
    } catch (e) {
      this.setState({ err: why(e) });
    }
  };
  render() {
    const v = this.common() as unknown as ShellVals,
      { icons, err } = this.state;
    return (
      <Shell area="admin" page="IconAdmin" banner v={v}>
        <div className="grow border-box col gap-20 min-0" style={{ padding: '36px' }}>
          <div className="col gap-8">
            <h1 className="h1">Application icons</h1>
            <p className="m-0 muted" style={{ maxWidth: '80ch' }}>
              Choose a PNG or a JPEG of any size: its empty border goes, and it is resized here, in your browser. The same icon shows in DevOps tools, in the Software library and in Databases. Without
              one, the initials show. IT Factory comes with no logo: check that you may use the ones you choose.
            </p>
          </div>
          {err ? (
            <p role="alert" style={ALERT}>
              {err}
            </p>
          ) : null}
          {icons ? <Icons icons={icons} onDone={this.load} /> : err ? null : <p className="muted">Reading…</p>}
        </div>
      </Shell>
    );
  }
}

function Icons({ icons, onDone }: { icons: DevIcon[]; onDone: () => Promise<void> }) {
  const [picks, setPicks] = useState<Pick[]>([]),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false),
    [q, setQ] = useState(''),
    [g, setG] = useState('all');
  const many = useRef<HTMLInputElement>(null),
    text = q.trim().toLowerCase(),
    groups = ['DevOps tools', 'One tool', 'Databases', 'Command line tools', 'Software library'].filter((x) => icons.some((y) => y.group === x));
  const choose = async (files: FileList | null, key = '') => {
    setErr('');
    const got = await Promise.all(
      [...(files || [])].slice(0, 60).map(async (f): Promise<Pick> => {
        const k = key || guess(f.name, icons);
        try {
          return { file: f.name, key: k, small: await shrink(f) };
        } catch (e) {
          return { file: f.name, key: k, err: why(e) };
        }
      }),
    );
    setPicks([...picks.filter((p) => !p.done && !(key && p.key === key)), ...got]);
  };
  const save = async () => {
    setBusy(true);
    const left: Pick[] = [];
    for (const p of picks) {
      if (!p.small || !p.key) {
        left.push(p);
        continue;
      }
      const d = new FormData();
      d.append('file', p.small.png, p.file);
      try {
        await call('POST', `/api/icon/${p.key}`, d);
      } catch (e) {
        left.push({ ...p, err: why(e) });
      }
    }
    setPicks(left);
    await onDone();
    setBusy(false);
  };
  const drop = async (key: string) => {
    try {
      await call('DELETE', `/api/icon/${key}`);
      await onDone();
    } catch (e) {
      setErr(why(e));
    }
  };
  const ready = picks.filter((p) => p.small && p.key).length;
  return (
    <>
      <div className="row wrap middle gap-12">
        <input
          aria-label="Search"
          placeholder="Search a tool or a product"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="field"
          style={{ flex: '1 1 260px', width: 'auto' }}
          data-lpignore="true"
        />
        <input
          ref={many}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          multiple
          aria-label="Several pictures"
          className="off"
          tabIndex={-1}
          onChange={(e) => {
            void choose(e.target.files);
            e.target.value = '';
          }}
        />
        <button type="button" className="btn main" onClick={() => many.current?.click()}>
          Choose several pictures
        </button>
      </div>
      <p className="muted m-0 fs-14">Several at once: awx.png goes to AWX, postgresql.jpg to PostgreSQL. You see each one before it is kept.</p>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {picks.length ? (
        <section className="card" aria-label="Before they are kept">
          <h2 className="h2">Before they are kept</h2>
          {picks.map((p, i) => (
            <div key={p.file + i} className="row wrap middle gap-14" style={{ borderTop: i ? '1px solid var(--line)' : undefined, paddingTop: i ? 12 : 0 }}>
              {p.small ? (
                <span className="row middle gap-10 fixed-size">
                  <img src={p.small.url} alt={`${p.file}, as it will show`} width={64} height={64} />
                  <img src={p.small.url} alt="" width={40} height={40} />
                  <img src={p.small.url} alt="" width={24} height={24} />
                </span>
              ) : null}
              <span className="grow min-0" style={{ flexBasis: 200 }}>
                <b style={{ wordBreak: 'break-word' }}>{p.file}</b>
                {p.small ? (
                  <small className="block muted">
                    {p.small.was} → 128 × 128, {Math.max(1, Math.round(p.small.png.size / 1024))} KB
                  </small>
                ) : null}
                {p.small?.note ? <span style={AMBER}>{p.small.note}</span> : null}
                {p.err ? (
                  <span className="block fs-14" style={{ color: '#7a0f15' }}>
                    {p.err}
                  </span>
                ) : null}
              </span>
              {p.small ? (
                <select
                  className="field"
                  aria-label={`${p.file} is the icon of`}
                  style={{ width: 'auto', flex: '0 1 240px' }}
                  value={p.key}
                  onChange={(e) => setPicks(picks.map((x, j) => (j === i ? { ...x, key: e.target.value } : x)))}
                >
                  <option value="">Choose what it is for</option>
                  {groups.map((x) => (
                    <optgroup key={x} label={x}>
                      {icons
                        .filter((y) => y.group === x)
                        .map((y) => (
                          <option key={y.key} value={y.key}>
                            {y.label}
                          </option>
                        ))}
                    </optgroup>
                  ))}
                </select>
              ) : null}
              <button type="button" className="btn" aria-label={`Leave ${p.file} out`} onClick={() => setPicks(picks.filter((_, j) => j !== i))}>
                Leave it out
              </button>
            </div>
          ))}
          <div className="row wrap gap-12">
            <button type="button" className="btn main" disabled={!ready || busy} onClick={() => void save()}>
              {busy ? 'Keeping…' : ready === 1 ? 'Keep this icon' : `Keep ${ready} icons`}
            </button>
            <button type="button" className="btn" disabled={busy} onClick={() => setPicks([])}>
              Cancel
            </button>
          </div>
        </section>
      ) : null}
      <div role="group" aria-label="Show" style={SEG}>
        {['all', ...groups].map((k) => (
          <button key={k} type="button" aria-pressed={g === k} onClick={() => setG(k)} style={SEGB(g === k)}>
            {k === 'all' ? 'All' : k}
          </button>
        ))}
      </div>
      {groups
        .filter((x) => g === 'all' || g === x)
        .map((x) => {
          const mine = icons.filter((y) => y.group === x && (!text || y.label.toLowerCase().includes(text)));
          return mine.length ? (
            <section key={x} aria-label={x} className="col gap-10">
              <h2 className="h2">{x}</h2>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 12 }}>
                {mine.map((y) => (
                  <div key={y.key} className="card row middle gap-12" style={{ flexDirection: 'row', flexWrap: 'wrap', padding: '12px 14px' }}>
                    <AppIcon of={y.key} name={y.label} size={44} />
                    <span className="min-0" style={{ flex: '1 1 110px' }}>
                      <b className="block">{y.label}</b>
                      {y.hash ? (
                        <small className="block muted" style={{ wordBreak: 'break-word' }}>
                          {y.file}
                        </small>
                      ) : null}
                    </span>
                    {S.icons[y.key] ? (
                      <button type="button" className="btn" aria-label={`Remove the icon of ${y.label}`} onClick={() => void drop(y.key)}>
                        Remove
                      </button>
                    ) : null}
                    <label className="btn" style={{ cursor: 'pointer' }}>
                      {y.hash ? 'Change' : 'Choose'}
                      <input
                        type="file"
                        accept="image/png,image/jpeg,image/webp"
                        className="off"
                        aria-label={`A picture for ${y.label}`}
                        onChange={(e) => {
                          void choose(e.target.files, y.key);
                          e.target.value = '';
                        }}
                      />
                    </label>
                  </div>
                ))}
              </div>
            </section>
          ) : null;
        })}
    </>
  );
}
