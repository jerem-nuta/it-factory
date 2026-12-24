import { useCallback, useEffect, useRef, useState } from 'react';
import { Behind, Card, Checked, Pick, Says, Tick, TWO, Where, Will } from './checks';
import { call } from './core/api';
import { copyText, saveFrom } from './core/browser';
import { FRESH, type KubeChange, type KubeChangeOne, type KubeChoices, type KubeForm, type KubeFound, type KubeLike, type KubeLook, type KubeSt, type Kind, ST, lasted, stepOf } from './core/kube';
import { ALERT, AMBER, BLUE, CODE, GREEN, LOOK, RED, SEG, SEGB, day, why } from './core/library';
import { type KubeOne, gb, many, poolName } from './core/nkp';
import { S, toast } from './core/state';
import { F } from './pages/Library';

// 2.7b: what IT Factory changes in NKP. Samples 3 to 7 and 12 to 14 of demo-2.7, 5 and 6 of demo-2.7b.
const go = (to: string) => (location.hash = to);
const page = (ref: string) => `#Kubernetes/${encodeURIComponent(ref)}`;

/** What a form would do, checked by the server a moment after the last key. Nothing is written. */
function useLook(kind: Kind, form: KubeForm, ready: boolean) {
  const [v, setV] = useState<KubeLook | null>(null),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false),
    n = useRef(0),
    key = JSON.stringify(form);
  const run = useCallback(async () => {
    const mine = ++n.current;
    setBusy(true);
    try {
      const r = await call('POST', '/api/kubernetes/look', { kind, form: JSON.parse(key) as KubeForm });
      if (mine !== n.current) return;
      setV(r);
      setErr('');
    } catch (e) {
      if (mine !== n.current) return;
      setV(null);
      setErr(why(e));
    } finally {
      if (mine === n.current) setBusy(false);
    }
  }, [kind, key]);
  useEffect(() => {
    if (!ready) return;
    const t = setTimeout(() => void run(), 600);
    return () => clearTimeout(t);
  }, [run, ready]);
  return { v, err, busy, run };
}

const Num = ({ label, v, set, min = 1, max = 4096, note }: { label: string; v: KubeForm[string]; set: (n: number | '') => void; min?: number; max?: number; note?: string }) => (
  <F label={label} note={note}>
    <input type="number" className="field" min={min} max={max} value={String(v ?? '')} onChange={(e) => set(e.target.value === '' ? '' : Number(e.target.value))} />
  </F>
);

/** Why, the checks, the steps, and the last button: the same for every change. */
function Finish({ kind, form, look, back, press }: { kind: Kind; form: KubeForm; look: ReturnType<typeof useLook>; back: string; press: string }) {
  const { v, err, busy, run } = look,
    [text, setText] = useState(''),
    [said, setSaid] = useState(''),
    [sent, setSent] = useState(false),
    [sure, setSure] = useState(false);
  const ask = async () => {
    setSent(true);
    setSaid('');
    try {
      const r = await call('POST', '/api/kubernetes/changes', { kind, form, why: text });
      go('#Kubernetes/change/' + r.id);
    } catch (e) {
      setSaid(why(e));
      setSent(false);
    }
  };
  const main = v?.gate ? 'Ask for the approval' : press;
  return (
    <>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {v ? (
        <>
          <div style={TWO}>
            <Checked lines={v.lines} />
            <Will steps={v.steps} title={kind === 'nodes' || kind === 'pool' || kind === 'cluster' ? 'What will be written' : 'What will happen'} />
          </div>
          {v.allow ? (
            <Card title="Once, on this server">
              <span>
                To make a first cluster, the program nkp works with the Docker of this server: it is as strong as root. So only root says which one may run. Compare the first SHA-256 with the one of
                the Nutanix portal, paste this line on the server, then Check again.
              </span>
              <pre tabIndex={0} aria-label="The line to paste" style={{ ...CODE, whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>
                {v.allow}
              </pre>
              <div>
                <button type="button" className="btn" onClick={() => copyText(v.allow || '', 'The line')}>
                  Copy the line
                </button>
              </div>
            </Card>
          ) : null}
          {v.gate ? (
            <F label="Why" note={`${v.env || 'No environment'}: another person approves before anything is written.`} wide>
              <input className="field" value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} data-lpignore="true" />
            </F>
          ) : null}
          {v.cmd || v.objects ? (
            <div className="row wrap gap-10">
              {v.cmd ? <Behind label="See the command" what="The command" text={v.cmd} /> : null}
              {v.objects ? <Behind label="See the objects" what="The objects" text={v.objects} /> : null}
            </div>
          ) : null}
        </>
      ) : busy ? (
        <p className="muted">Checking…</p>
      ) : null}
      {said ? (
        <p role="alert" style={ALERT}>
          {said}
        </p>
      ) : null}
      {sure && v ? (
        <div className="row wrap middle gap-10" style={LOOK}>
          <span className="grow">
            <b>{v.title}.</b> {v.undo || 'NKP begins at once.'}
          </span>
          <button type="button" className="btn main" disabled={sent} onClick={() => void ask()}>
            {sent ? 'Writing…' : 'Yes'}
          </button>
          <button type="button" className="btn" disabled={sent} onClick={() => setSure(false)}>
            No
          </button>
        </div>
      ) : (
        <div className="row wrap middle gap-12">
          <button type="button" className="btn main" disabled={busy || !v?.ok || (v.gate && text.trim().length < 5)} onClick={() => (v?.gate ? void ask() : setSure(true))}>
            {main}
          </button>
          <button type="button" className="btn" disabled={busy} onClick={() => void run()}>
            {busy ? 'Checking…' : 'Check again'}
          </button>
          <a href={back} className="btn">
            Cancel
          </a>
          {v?.undo ? <span className="muted fs-14">{v.undo}</span> : null}
        </div>
      )}
    </>
  );
}

// ---------- the nodes of a pool (sample 3), and a new pool

export function Nodes({ x, pool }: { x: KubeOne; pool: string }) {
  const p = x.pools.find((y) => (pool === 'control' ? y.cp : !y.cp && y.name === pool)),
    was = p ? (p.want ?? p.n) : 1,
    [n, setN] = useState<number | ''>(was),
    [auto, setAuto] = useState(p ? p.min !== null : false),
    [min, setMin] = useState<number | ''>(p?.min ?? was),
    [max, setMax] = useState<number | ''>(p?.max ?? was + 2);
  const form: KubeForm = auto ? { ref: x.id, pool: p?.cp ? '' : pool, auto, min, max } : { ref: x.id, pool: p?.cp ? '' : pool, n };
  const same = auto ? p?.min === min && p?.max === max : p?.want === n;
  const look = useLook('nodes', form, !!p && !same && n !== '' && min !== '' && max !== '');
  if (!p) return <p className="muted">This pool is not in the cluster any more.</p>;
  return (
    <>
      <Card title="What you want">
        <div className="row wrap gap-14">
          {auto ? (
            <>
              <Num label="At least" v={min} set={setMin} max={200} />
              <Num label="At most" v={max} set={setMax} max={200} />
            </>
          ) : (
            <Num label="Number of nodes" v={n} set={setN} min={p.cp ? 1 : 0} max={p.cp ? 5 : 200} note={`${was} today${p.cp ? '. 1, 3 or 5' : ''}`} />
          )}
        </div>
        {p.cp ? null : <Tick t="Let the autoscaler choose, between two numbers" on={auto} set={setAuto} />}
      </Card>
      {same ? (
        <p className="muted m-0">Change the number: IT Factory then asks NKP whether it can be done, before anything is written.</p>
      ) : (
        <Finish kind="nodes" form={form} look={look} back={page(x.id)} press="Change it" />
      )}
    </>
  );
}

export function NewPool({ x }: { x: KubeOne }) {
  const pools = x.pools.filter((p) => !p.cp),
    [f, setF] = useState<KubeForm>(() => {
      const p = pools[0];
      return {
        ref: x.id,
        name: '',
        like: p?.name,
        n: 2,
        cpu: p?.cpu || 8,
        mem: Math.round((p?.mem || 32 * 1024 ** 3) / 1024 ** 3),
        disk: Math.round((p?.disk || 80 * 1024 ** 3) / 1024 ** 3),
        only: '',
      };
    }),
    put = (y: KubeForm) => setF({ ...f, ...y }),
    look = useLook('pool', f, !!f.name);
  return (
    <>
      <Card title="What you want">
        <div className="row wrap gap-14">
          <F label="Name of the pool" note="Small letters, digits and dashes">
            <input className="field" value={String(f.name)} onChange={(e) => put({ name: e.target.value })} data-lpignore="true" />
          </F>
          <F label="Same as" note="Its image, its network and its project are copied">
            <select className="field" value={String(f.like)} onChange={(e) => put({ like: e.target.value })}>
              {pools.map((p) => (
                <option key={p.name}>{p.name}</option>
              ))}
            </select>
          </F>
          <Num label="Number of nodes" v={f.n} set={(n) => put({ n })} max={200} />
        </div>
        <div className="row wrap gap-14">
          <Num label="vCPU of each node" v={f.cpu} set={(cpu) => put({ cpu })} min={2} max={128} />
          <Num label="Memory, in GB" v={f.mem} set={(mem) => put({ mem })} min={4} />
          <Num label="Disk, in GB" v={f.disk} set={(disk) => put({ disk })} min={40} />
        </div>
        <F label="Only for the pods that ask for it" note="Written key=value, such as workload=batch. Empty: any pod" wide>
          <input className="field" value={String(f.only)} onChange={(e) => put({ only: e.target.value.trim() })} data-lpignore="true" />
        </F>
      </Card>
      {f.name ? <Finish kind="pool" form={f} look={look} back={page(x.id)} press="Make the pool" /> : null}
    </>
  );
}

// ---------- an upgrade (sample 4)

export function GoUp({ x }: { x: KubeOne }) {
  const [c, setC] = useState<KubeChoices | null>(null),
    [err, setErr] = useState(''),
    [image, setImage] = useState(''),
    [later, setLater] = useState(false),
    [at, setAt] = useState('');
  useEffect(() => {
    call('GET', `/api/kubernetes/choices?kind=upgrade&ref=${encodeURIComponent(x.id)}`).then(
      (r) => {
        setC(r);
        setImage((r.images || []).find((i) => r.k8s && i.includes(r.k8s)) || '');
      },
      (e) => setErr(why(e)),
    );
  }, [x.id]);
  const when = later && at ? new Date(at).toISOString() : '',
    form: KubeForm = { ref: x.id, image, ...(when ? { when } : {}) },
    look = useLook('upgrade', form, !!c && !!image);
  if (err)
    return (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    );
  if (!c) return <p className="muted">Reading Prism Central…</p>;
  return (
    <>
      <Card title="To which version">
        <p className="m-0">
          <b>
            NKP {c.to}, with Kubernetes {c.k8s}
          </b>
          <span className="block muted fs-15">
            From {x.nkp}, with Kubernetes {x.k8s}. The version of {x.bossName}: NKP upgrades that one first.
          </span>
        </p>
        <div className="row wrap gap-14">
          <F label="Image of the nodes" note={c.why || 'The images of Prism Central. Its name says the version of Kubernetes'}>
            {c.images?.length ? (
              <select className="field" value={image} onChange={(e) => setImage(e.target.value)}>
                <option value="">Choose it</option>
                {c.images.map((i) => (
                  <option key={i}>{i}</option>
                ))}
              </select>
            ) : (
              <input className="field" value={image} onChange={(e) => setImage(e.target.value)} data-lpignore="true" />
            )}
          </F>
        </div>
        <div className="row wrap middle gap-12">
          <div role="group" aria-label="When" style={SEG}>
            <button type="button" aria-pressed={!later} onClick={() => setLater(false)} style={SEGB(!later)}>
              Now, or when it is approved
            </button>
            <button type="button" aria-pressed={later} onClick={() => setLater(true)} style={SEGB(later)}>
              At a time I choose
            </button>
          </div>
          {later ? <input type="datetime-local" className="field" style={{ width: 'auto' }} aria-label="Day and time" value={at} onChange={(e) => setAt(e.target.value)} /> : null}
        </div>
        <span className="muted fs-15">A node that is replaced takes a new address and a new name. The address of the API stays.</span>
      </Card>
      {image ? <Finish kind="upgrade" form={form} look={look} back={page(x.id)} press={when ? 'Plan the upgrade' : 'Upgrade it'} /> : null}
    </>
  );
}

// ---------- a new cluster (samples 5, 6 and 12)

const TABS = ['Where', 'The cluster', 'Its nodes', 'Images', 'Check and start'];
const SAVE = 'itf-new-cluster';

export function NewCluster({ first }: { first: boolean }) {
  const [c, setC] = useState<KubeChoices | null>(null),
    [err, setErr] = useState(''),
    [tab, setTab] = useState(0),
    [f, setF] = useState<KubeForm>(() => {
      try {
        return { ...FRESH, ...(JSON.parse(sessionStorage.getItem(SAVE) || '{}') as KubeForm) };
      } catch {
        return { ...FRESH };
      }
    });
  const put = (y: KubeForm) => {
    const n = { ...f, ...y };
    setF(n);
    try {
      sessionStorage.setItem(SAVE, JSON.stringify(n));
    } catch {} // a browser that keeps nothing: the form is lost when the page is left
  };
  useEffect(() => {
    call('GET', '/api/kubernetes/choices?kind=cluster').then(setC, (e) => setErr(why(e)));
  }, []);
  const boss = c?.bosses?.find((b) => b.id === f.boss) || c?.bosses?.[0],
    pc = c?.pcs?.find((p) => p.id === f.pc) || c?.pcs?.[0],
    pe = pc?.clusters.find((k) => k.name === f.pe) || pc?.clusters[0],
    ver = first ? String(f.version || c?.programs?.[0] || '') : boss?.nkp || '';
  const form: KubeForm = {
    ...f,
    pc: pc?.id,
    pe: pe?.name,
    subnet: f.subnet || pe?.subnets[0],
    ctr: f.ctr || pe?.boxes[0],
    ...(first ? { version: ver } : { boss: boss?.id, ws: f.ws || boss?.ws[0] }),
  };
  // 2.7d: what IT Factory finds by itself for this Prism Central and this cluster: the node images, a subnet with a pool, free addresses beside it
  const [got, setGot] = useState<KubeFound | null>(null),
    [again, setAgain] = useState(0);
  const ask =
    c && pc && pe
      ? `kind=${first ? 'first' : 'cluster'}&pc=${pc.id}&pe=${encodeURIComponent(pe.name)}&boss=${first ? '' : boss?.id || ''}&version=${ver}&subnet=${encodeURIComponent(String(f.subnet || ''))}`
      : '';
  useEffect(() => {
    if (!ask) return;
    let live = true;
    call('GET', `/api/kubernetes/found?${ask}`).then(
      (x) => live && setGot(x),
      () => live && setGot(null),
    );
    return () => {
      live = false;
    };
  }, [ask, again]);
  const net = got?.net;
  const usual: KubeForm = {
    subnet: f.subnet || net?.subnet || pe?.subnets[0],
    ctr: f.ctr || (net?.ctr && pe?.boxes.includes(net.ctr) ? net.ctr : pe?.boxes[0]),
    project: f.project || (net?.project && pe?.projects.includes(net.project) ? net.project : undefined),
    image: f.image || got?.pick || undefined,
    ...(f.api || f.lbFrom || f.lbTo || !net?.api ? {} : { api: net.api, lbFrom: net.lbFrom, lbTo: net.lbTo }),
  };
  Object.assign(form, usual);
  const full = !!(form.name && form.api && form.lbFrom && form.lbTo && form.acc && form.image && form.subnet && form.ctr);
  const look = useLook(first ? 'first' : 'cluster', form, tab === 4 && full && !!c);
  if (err)
    return (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    );
  if (!c) return <p className="muted">Reading…</p>;
  if (!first && !boss)
    return <p className="m-0">No management cluster yet, so the first cluster comes first. {c.first ? <a href="#Kubernetes/first">Make the first cluster</a> : 'An admin makes it.'}</p>;
  const like = (l: KubeLike) =>
    put({
      pe: l.pe,
      subnet: l.subnet,
      image: l.image,
      project: l.project,
      ctr: l.ctr,
      ws: l.ws,
      cp: l.cp,
      cpCpu: l.cpCpu,
      cpMem: l.cpMem,
      cpDisk: l.cpDisk,
      workers: l.workers,
      wCpu: l.wCpu,
      wMem: l.wMem,
      wDisk: l.wDisk,
      pc: c.pcs?.find((p) => p.clusters.some((k) => k.name === l.pe))?.id,
    });
  const text = (label: string, k: string, ph = '', note = '') => (
    <F label={label} note={note}>
      <input className="field" placeholder={ph} value={String(f[k] ?? '')} onChange={(e) => put({ [k]: e.target.value })} data-lpignore="true" />
    </F>
  );
  const list = (label: string, k: string, now: string | undefined, of: { v: string; t: string }[], note = '', none = '') => (
    <F label={label} note={note}>
      <select className="field" value={now || ''} onChange={(e) => put({ [k]: e.target.value })}>
        {none ? <option value="">{none}</option> : null}
        {now && !of.some((o) => o.v === now) ? <option value={now}>{now}</option> : null}
        {of.map((o) => (
          <option key={o.v} value={o.v}>
            {o.t}
          </option>
        ))}
      </select>
    </F>
  );
  const same = (xs?: string[]) => (xs || []).map((v) => ({ v, t: v }));
  return (
    <>
      <p className="muted m-0" style={{ maxWidth: '80ch' }}>
        {first
          ? 'No management cluster yet, or another one beside it. It makes and manages the next ones. It is made from a machine for nkp, in about one hour.'
          : `Made and managed by ${boss?.name}. Start from a cluster that works: its sizes, its image and its networks are copied, and you change what you want.`}
      </p>
      <nav aria-label="Steps" style={{ ...SEG, flexWrap: 'wrap', maxWidth: '100%' }}>
        {TABS.map((t, i) => (
          <button key={t} type="button" aria-current={tab === i ? 'step' : undefined} onClick={() => setTab(i)} style={SEGB(tab === i)}>
            {i + 1} {t}
          </button>
        ))}
      </nav>
      {tab === 0 ? (
        <Card title={first ? 'Where it goes' : 'Where'}>
          {first ? (
            c.programs?.length ? (
              <div className="row wrap gap-14">{list('Version of NKP', 'version', ver, same(c.programs), 'From the Software library')}</div>
            ) : (
              <p className="m-0" style={LOOK}>
                No NKP 2.19 or later in the Software library: <a href="#Library/upload">upload its bundle without internet</a>, then <a href="#Library/images/load">load it</a>.
              </p>
            )
          ) : (
            <div className="row wrap gap-14">
              {list(
                'Managed by',
                'boss',
                boss?.id,
                (c.bosses || []).map((b) => ({ v: b.id, t: b.name })),
                `NKP ${boss?.nkp || '?'}`,
              )}
              {list('Workspace', 'ws', String(form.ws || ''), same(boss?.ws))}
              <F label="Same as" note="Copies its sizes, its image and its networks">
                <select className="field" value="" onChange={(e) => boss?.like.filter((l) => l.name === e.target.value).forEach(like)}>
                  <option value="">Choose a cluster to copy</option>
                  {boss?.like.map((l) => (
                    <option key={l.name}>{l.name}</option>
                  ))}
                </select>
              </F>
            </div>
          )}
          <div className="row wrap gap-14">
            {list(
              'Prism Central',
              'pc',
              pc?.id,
              (c.pcs || []).map((p) => ({ v: p.id, t: p.name })),
            )}
            {list(
              'Cluster',
              'pe',
              pe?.name,
              (pc?.clusters || []).map((k) => ({ v: k.name, t: k.name })),
            )}
            {list(
              'Subnet of the nodes',
              'subnet',
              String(form.subnet || ''),
              same(pe?.subnets),
              net && net.subnet === form.subnet && net.of
                ? `${net.why ? net.why + '. ' : ''}Its pool has ${net.free} free addresses of ${net.of}`
                : 'Its addresses are given by Prism Central or a DHCP',
            )}
          </div>
          <div className="row wrap gap-14">
            {list('Prism Central project', 'project', String(form.project || ''), same(pe?.projects), 'For all its nodes', 'None')}
            {list('Container for the pods', 'ctr', String(form.ctr || ''), same(pe?.boxes))}
            {list(
              'Account of Prism Central',
              'acc',
              String(f.acc || ''),
              (c.accounts || []).map((a) => ({ v: a.id, t: a.name })),
              'From the vault. NKP keeps it to make and remove nodes: give it its own account',
              'Choose it',
            )}
          </div>
          <Tick
            t="Do not check the certificate of Prism Central"
            more="Only when its CA is not published in Certificates. Better: publish it"
            on={!!f.insecure}
            set={(insecure) => put({ insecure })}
          />
        </Card>
      ) : tab === 1 ? (
        <Card title="The cluster">
          <div className="row wrap gap-14">
            {text('Name', 'name', 'nkp-shop', 'Small letters, digits and dashes')}
            {list('Environment', 'env', String(f.env || ''), same(c.envs), '', 'None')}
            {first ? text('Name of the dashboard', 'host', 'nkp.lab.example', 'Optional. You make it in the DNS after') : null}
          </div>
          <b className="fs-15">Its addresses, taken in Network when you press. Outside the ranges that Prism Central or a DHCP gives</b>
          <div className="row wrap gap-14">
            <F label="API" note="One fixed address">
              <input className="field" placeholder="192.0.2.140" value={String(form.api || '')} onChange={(e) => put({ api: e.target.value, lbFrom: form.lbFrom, lbTo: form.lbTo })} />
            </F>
            <F label="Load balancer, first" note="Usually taken by the web entry">
              <input className="field" placeholder="192.0.2.141" value={String(form.lbFrom || '')} onChange={(e) => put({ lbFrom: e.target.value, api: form.api, lbTo: form.lbTo })} />
            </F>
            <F label="Load balancer, last">
              <input className="field" placeholder="192.0.2.150" value={String(form.lbTo || '')} onChange={(e) => put({ lbTo: e.target.value, api: form.api, lbFrom: form.lbFrom })} />
            </F>
          </div>
          {net?.none ? (
            <p className="m-0" style={LOOK}>
              {net.none}
            </p>
          ) : net?.api ? (
            <div className="row wrap gap-10 middle">
              <span className="muted fs-14">
                {form.api === net.api && form.lbFrom === net.lbFrom && form.lbTo === net.lbTo ? 'Proposed by IT Factory' : `IT Factory proposes ${net.api}, then ${net.lbFrom} to ${net.lbTo}`}
                {net.kept ? ', from the addresses your admins keep for NKP' : `, in ${net.subnet}, outside its pool`}. Free in Network and on no VM; the check also looks if something answers there.
              </span>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  put({ api: net.api, lbFrom: net.lbFrom, lbTo: net.lbTo });
                  setAgain(again + 1);
                }}
              >
                Take the proposed ones
              </button>
            </div>
          ) : null}
          <div className="row wrap gap-14">
            {text('Network of the pods', 'pods', '192.168.0.0/16', 'Inside the cluster only. It must cross none of yours')}
            {text('Network of the services', 'services', '10.96.0.0/12', 'The same')}
          </div>
          {text('SSH key of the nodes', 'ssh', 'ssh-ed25519 …', 'Optional, a public key: to sign in on a node as nkp')}
        </Card>
      ) : tab === 2 ? (
        <Card title="Its nodes">
          {got?.images.length
            ? list(
                'Image of the nodes',
                'image',
                String(form.image || ''),
                [
                  ...got.images.map((x) => ({
                    v: x.name,
                    t: `${x.name}${x.nkp ? `, for NKP ${x.nkp}` : x.k8s ? `, Kubernetes ${x.k8s}` : ''}${x.here ? '' : `, not on ${pe?.name}`}${x.fits ? '' : ', another version'}`,
                  })),
                  ...(form.image && !got.images.some((x) => x.name === form.image) ? [{ v: String(form.image), t: `${String(form.image)}, typed` }] : []),
                ],
                `Found in ${pc?.name} by itself: by its category NKPImage, then by its name. A plain Rocky or Ubuntu image has no Kubernetes in it`,
                'Choose',
              )
            : text('Image of the nodes', 'image', 'nkp-rocky-9.8-release-cis-1.36.2….qcow2', got?.why ? `Not read from ${pc?.name}: ${got.why}` : 'Its name in Prism Central')}
          {(() => {
            const img = got?.images.find((x) => x.name === form.image);
            return img && !img.nkp && ver && c.first ? (
              <div className="row wrap gap-10 middle">
                <span className="muted fs-14">Known by its name, which says the Kubernetes only. A category says the exact version of NKP, and stays when the image is renamed.</span>
                <button
                  type="button"
                  className="btn"
                  onClick={() =>
                    window.confirm(`Put the category NKPImage: ${ver} on ${img.name} in ${pc?.name}? Nothing else changes on the image.`) &&
                    void call('POST', '/api/library/prism/category', { form: { pc: pc?.id, image: img.name, version: ver } }).then(
                      () => {
                        toast(`${img.name} is marked for NKP ${ver}`);
                        setAgain(again + 1);
                      },
                      (e) => toast(why(e)),
                    )
                  }
                >
                  Put the category NKPImage: {ver} on it
                </button>
              </div>
            ) : null;
          })()}
          {got && !got.images.some((x) => x.fits && x.here) ? (
            <p className="m-0" style={LOOK}>
              {pc?.name} has no node image for {ver ? `NKP ${ver}` : 'this version'} on {pe?.name}.{' '}
              {got.library.length ? (
                <>
                  The Software library has {got.library.map((x) => x.name).join(', ')}: send it from <a href="#Library">Software library</a>, Add to Prism Central.
                </>
              ) : (
                <>Download it from the Nutanix portal, then add it in the Software library.</>
              )}
            </p>
          ) : null}
          <div className="row wrap gap-14">
            <Num label="Control plane, nodes" v={f.cp} set={(cp) => put({ cp })} max={5} note="1, 3 or 5" />
            <Num label="vCPU" v={f.cpCpu} set={(cpCpu) => put({ cpCpu })} min={2} max={64} />
            <Num label="Memory, in GB" v={f.cpMem} set={(cpMem) => put({ cpMem })} min={8} max={1024} />
            <Num label="Disk, in GB" v={f.cpDisk} set={(cpDisk) => put({ cpDisk })} min={80} />
          </div>
          <div className="row wrap gap-14">
            <Num label="Workers" v={f.workers} set={(workers) => put({ workers })} max={200} note={first ? '4 for the platform applications' : ''} />
            <Num label="vCPU" v={f.wCpu} set={(wCpu) => put({ wCpu })} min={2} max={128} />
            <Num label="Memory, in GB" v={f.wMem} set={(wMem) => put({ wMem })} min={8} />
            <Num label="Disk, in GB" v={f.wDisk} set={(wDisk) => put({ wDisk })} min={80} />
          </div>
        </Card>
      ) : tab === 3 ? (
        <From c={c} f={f} ver={ver} put={put} />
      ) : (
        <>
          <Card title="The cluster">
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: 14 }}>
              {[
                ['Name', String(f.name || 'Not given'), String(f.env || 'No environment')],
                ['Goes to', String(form.pe || ''), [f.project ? `project ${f.project}` : 'no project', `container ${form.ctr || ''}`].join(', ')],
                ['Nodes', `${f.cp} control, ${many(Number(f.workers), 'worker')}`, `${f.cpCpu} vCPU ${f.cpMem} GB, ${f.wCpu} vCPU ${f.wMem} GB`],
                ['API', String(f.api || 'Not given'), ''],
                ['Load balancer', f.lbFrom ? `${f.lbFrom} to ${f.lbTo}` : 'Not given', ''],
                ['NKP', ver, first ? (c.machines?.length ? 'Made from a machine for nkp' : 'Made from this server') : `By ${boss?.name}`],
              ].map(([k, t, more]) => (
                <div key={k} className="card col" style={{ padding: '14px 18px', gap: 4, minWidth: 0 }}>
                  <span className="muted fs-14">{k}</span>
                  <b className="break">{t}</b>
                  {more ? <span className="muted fs-14 break">{more}</span> : null}
                </div>
              ))}
            </div>
          </Card>
          {c.machines?.length ? (
            <Card title="Where nkp runs">
              <div className="row wrap gap-14">
                {list(
                  'Machine for nkp',
                  'box',
                  String(f.box || ''),
                  c.machines.filter((m) => !m.pcs.length || m.pcs.includes(String(pc?.id))).map((m) => ({ v: m.id, t: m.busy ? `${m.name}, busy now` : m.name })),
                  first ? 'It makes the cluster, in about one hour. One job at a time on a machine' : 'It tries the cluster before anything is written',
                  'IT Factory chooses',
                )}
              </div>
            </Card>
          ) : first ? (
            <p className="m-0" style={LOOK}>
              No machine for nkp is ready: the first cluster is made from the server of IT Factory, as before 2.7d. <a href="#KubeAdmin">Add a machine</a> to keep nkp away from your vault.
            </p>
          ) : null}
          {full ? (
            <Finish kind={first ? 'first' : 'cluster'} form={form} look={look} back="#Kubernetes" press={first ? 'Start' : 'Make the cluster'} />
          ) : (
            <p className="m-0" style={LOOK}>
              Still to give:{' '}
              {(
                [
                  ['acc', 'the account of Prism Central'],
                  ['subnet', 'the subnet'],
                  ['ctr', 'the container'],
                  ['name', 'the name'],
                  ['api', 'the address of the API'],
                  ['lbFrom', 'the addresses of the load balancer'],
                  ['image', 'the image of the nodes'],
                ] as const
              )
                .filter(([k]) => !form[k])
                .map(([, t]) => t)
                .join(', ')}
              .
            </p>
          )}
          {first && !c.machines?.length ? (
            <p className="muted m-0 fs-14">
              No update of IT Factory can start during it.{' '}
              <button
                type="button"
                className="btn"
                onClick={() =>
                  void call('POST', '/api/admin/kubernetes/server').then(
                    () => toast('The updater looks at this server. Check again in a few seconds'),
                    (e) => toast(why(e)),
                  )
                }
              >
                Look at this server again
              </button>
            </p>
          ) : null}
        </>
      )}
      {tab < 4 ? (
        <div className="row wrap gap-10">
          <button type="button" className="btn main" onClick={() => setTab(tab + 1)}>
            Next: {TABS[tab + 1].toLowerCase()}
          </button>
          {tab ? (
            <button type="button" className="btn" onClick={() => setTab(tab - 1)}>
              Back
            </button>
          ) : null}
        </div>
      ) : null}
    </>
  );
}

function From({ c, f, ver, put }: { c: KubeChoices; f: KubeForm; ver: string; put: (y: KubeForm) => void }) {
  const at = String(f.from || 'own'),
    state = (v?: Record<string, boolean>) => (!v || !(ver in v) ? `NKP ${ver} is not there yet` : v[ver] ? `NKP ${ver} is complete there. Works without internet` : `NKP ${ver} is not complete there`),
    chip = (ok: boolean) => <span style={ok ? GREEN : AMBER}>{ok ? 'Ready' : 'Load it first'}</span>;
  return (
    <div style={TWO}>
      <Card title="The nodes take their images from">
        <Pick
          name="from"
          on={at === 'own'}
          off={!c.registry?.on}
          t="The registry of IT Factory"
          more={c.registry?.on ? state(c.registry.versions) : 'It is off: Administration, Software library'}
          right={c.registry?.on ? chip(!!c.registry.versions[ver]) : null}
          set={() => put({ from: 'own' })}
        />
        {(c.others || []).map((o) => (
          <Pick key={o.id} name="from" on={at === o.id} t={o.name} more={state(o.versions)} right={chip(!!o.versions[ver])} set={() => put({ from: o.id })} />
        ))}
        <Pick
          name="from"
          on={at === 'hub'}
          off={!c.hub}
          t="The internet, with your Docker Hub account"
          more={c.hub ? 'The nodes need a way out to the internet. For a quick test' : 'No account given to the clusters: Administration, Software library'}
          set={() => put({ from: 'hub' })}
        />
        <a href="#Library/images/load">Load an NKP version</a>
      </Card>
      <Card title="Good to know">
        <span className="muted">The registry must answer each time a node is added or upgraded. If it does not, the nodes that run go on, but a new one waits.</span>
        <span className="muted">The nodes get an account that only reads, and the CA of the registry.</span>
      </Card>
    </div>
  );
}

// ---------- one change: where it is

const CHIP: Record<KubeSt, typeof GREEN> = { wait: AMBER, planned: BLUE, running: BLUE, done: GREEN, failed: RED, refused: RED, cancelled: AMBER };

export function Change({ id }: { id: string }) {
  const [x, setX] = useState<KubeChangeOne | null>(null),
    [err, setErr] = useState(''),
    [no, setNo] = useState<string | null>(null);
  const read = useCallback(
    async (quiet = false) => {
      try {
        setX(await call('GET', `/api/kubernetes/changes/${id}`, undefined, quiet));
        setErr('');
      } catch (e) {
        if (!quiet) setErr(why(e));
      }
    },
    [id],
  );
  useEffect(() => void read(), [read]);
  const live = !!x && ['wait', 'planned', 'running'].includes(x.st);
  useEffect(() => {
    if (!live) return;
    const t = window.setInterval(() => document.visibilityState === 'visible' && void read(true), 10000);
    return () => clearInterval(t);
  }, [live, read]);
  const act = async (what: string, reason = '') => {
    try {
      await call('POST', `/api/kubernetes/changes/${id}/${what}`, { reason });
      setNo(null);
      await read();
    } catch (e) {
      setErr(why(e));
    }
  };
  return (
    <>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {!x ? (
        err ? null : (
          <p className="muted">Reading…</p>
        )
      ) : (
        <>
          <h2 className="h2">{x.title}</h2>
          <div className="row wrap middle gap-12">
            <span style={CHIP[x.st]}>{x.st === 'running' ? stepOf(x.steps) : ST[x.st]}</span>
            <span className="muted fs-15">
              {x.num}, asked {day(x.at)} by {x.who}
              {x.by ? `, ${x.st === 'refused' ? 'refused' : 'approved'} by ${x.by}` : ''}
              {x.start && x.st === 'planned' ? `, begins ${day(x.start)}` : ''}
              {x.done ? `, ended ${day(x.done)}` : ''}
            </span>
            {x.back ? (
              <button type="button" className="btn" onClick={() => void act('cancel')}>
                Take it back
              </button>
            ) : null}
          </div>
          {x.why ? (
            <p className="m-0">
              <b>Why:</b> {x.why}
            </p>
          ) : null}
          {x.reason ? (
            <p className="m-0" style={ALERT}>
              {x.reason}
            </p>
          ) : null}
          {x.answer ? (
            <div className="col gap-10" style={LOOK}>
              <b>Nothing is written before you approve.</b>
              {no !== null ? <input className="field" aria-label="Why not" placeholder="Why not" value={no} onChange={(e) => setNo(e.target.value)} data-lpignore="true" /> : null}
              <span className="row wrap gap-10">
                {no === null ? (
                  <button type="button" className="btn main" onClick={() => void act('approve')}>
                    Approve
                  </button>
                ) : null}
                <button type="button" className="btn" disabled={no !== null && no.trim().length < 3} onClick={() => (no === null ? setNo('') : void act('refuse', no))}>
                  Refuse
                </button>
                {no !== null ? (
                  <button type="button" className="btn" onClick={() => setNo(null)}>
                    Back
                  </button>
                ) : null}
              </span>
            </div>
          ) : null}
          <Card title={live ? 'Where it is' : 'What was done'}>
            <Where steps={x.steps.map((s) => ({ t: s.t, more: s.say || s.more, st: s.st, right: lasted(s.from, s.to) }))} />
          </Card>
          {x.lines.length ? <Says lines={x.lines} /> : null}
          {x.made.todo?.length ? (
            <Card title="Still to do, by hand">
              <ul className="m-0 col gap-6" style={{ paddingLeft: 20 }}>
                {x.made.todo.map((t) => (
                  <li key={t} className="break">
                    {t}
                  </li>
                ))}
              </ul>
            </Card>
          ) : null}
          {x.kind === 'first' && x.st === 'failed' ? (
            <Card title="It stopped">
              <span className="muted">
                What it made in Prism Central is still there: its VMs begin with {x.cluster}. Look at them before you start again, and delete them in Prism Central. Clean up removes the small cluster
                and the files from this server, and gives the addresses back in Network.
              </span>
              {x.clean && S.role === 'Admin' ? (
                <div>
                  <button type="button" className="btn" onClick={() => void act('clean')}>
                    Clean up this server
                  </button>
                </div>
              ) : null}
            </Card>
          ) : null}
          {x.undo ? <p className="muted m-0 fs-15">{x.undo}</p> : null}
          <div className="row wrap gap-10">
            {x.cmd ? <Behind label="See the command" what="The command" text={x.cmd} /> : null}
            {x.kind === 'first' ? (
              <button type="button" className="btn" onClick={() => void saveFrom('GET', `/api/kubernetes/changes/${id}/runbook`)}>
                Download the runbook
              </button>
            ) : null}
            {x.made.url ? (
              <a href={x.made.url} target="_blank" rel="noreferrer" className="btn">
                Open the dashboard of NKP
              </a>
            ) : null}
            {x.made.id ? (
              <a href={page(x.made.id)} className="btn main">
                Open {x.cluster}
              </a>
            ) : null}
          </div>
        </>
      )}
    </>
  );
}

/** The last changes, under the list of the clusters. */
export function Changes({ rows }: { rows: KubeChange[] }) {
  if (!rows.length) return null;
  return (
    <Card title="Last changes">
      <ul className="col gap-10" style={{ margin: 0, padding: 0 }}>
        {rows.map((x) => (
          <li key={x.id} className="row wrap middle gap-10" style={{ listStyle: 'none', borderTop: '1px solid var(--line)', paddingTop: 10 }}>
            <a href={'#Kubernetes/change/' + x.id} className="ink w-600 grow min-0 break" style={{ textUnderlineOffset: 3 }}>
              {x.title}
            </a>
            <span className="muted fs-14">
              {x.num}, {x.who}, {day(x.at)}
            </span>
            <span style={CHIP[x.st]}>{x.answer ? 'Waits for you' : ST[x.st]}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
export const poolTitle = (x: KubeOne, pool: string): string => {
  const p = x.pools.find((y) => (pool === 'control' ? y.cp : y.name === pool));
  return p ? `${poolName(p)}${p.mem ? `, ${p.cpu} vCPU and ${gb(p.mem)} each` : ''}` : pool;
};
