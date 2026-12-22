import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { accName } from './core/accounts';
import { STATE, type AdDnsAnswer, type AdDnsChange, type AdDnsCheck, type AdDnsFill, type AdDnsLook, type AdDnsRow, type AdDnsStep } from './core/addns';
import { act, call } from './core/api';
import { copyText } from './core/browser';
import { moment_ } from './core/dates';
import { ALERT, AMBER, BLUE, CHIP, CODE, GREEN, LOOK, RED, SEG, SEGB, TABLE, TD, why } from './core/library';
import { S, nOf, readOnly, roToast, toast } from './core/state';

// 2.6k (Jerem, 22 December 2026, 21:52): "possible to update / remove hostname and ips on active directory or scan add to fill our network reference".
// Samples demo-2.6k/sample-1 to 4. Admins only.
const TAGS = { whiteSpace: 'nowrap' as const };
const dates = (t: string) =>
  t.replace(/(\d{4})-(\d\d)-(\d\d)/, (d) =>
    new Date(d + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', ...(d.slice(0, 4) === String(new Date().getFullYear()) ? {} : { year: 'numeric' }) }),
  );
const SMALL = { minHeight: 38, padding: '0 12px', fontSize: 14 };
const LINE = { borderBottom: '1px solid var(--line)' };
const Head = ({ xs }: { xs: string[] }) => (
  <thead>
    <tr>
      {xs.map((x, i) => (
        <th key={i} className="th left">
          {x}
        </th>
      ))}
    </tr>
  </thead>
);
const Crumb = ({ go }: { go: () => void }) => (
  <button type="button" onClick={go} className="accent w-600" style={{ alignSelf: 'flex-start', minHeight: 40, padding: 0, border: 0, background: 'transparent' }}>
    Network, DNS records
  </button>
);
function Steps({ xs }: { xs: AdDnsStep[] }) {
  return (
    <ol className="col gap-14 m-0" style={{ padding: 0, listStyle: 'none' }}>
      {xs.map((x, i) => (
        <li key={i} className="row gap-12" style={{ alignItems: 'flex-start' }}>
          <span aria-hidden="true" className="inline-row middle centered fs-14 w-700" style={{ flex: 'none', width: 28, height: 28, borderRadius: '50%', background: 'var(--soft)' }}>
            {i + 1}
          </span>
          <span className="min-0 break">
            <b className="w-600">{x.what}</b>
            <span className="block muted fs-14">{x.detail}</span>
          </span>
        </li>
      ))}
    </ol>
  );
}
const Tick = ({ on, set, id, children }: { on: boolean; set: (v: boolean) => void; id: string; children: ReactNode }) => (
  <label htmlFor={id} className="row middle gap-10">
    <input id={id} type="checkbox" className="check" checked={on} onChange={(e) => set(e.target.checked)} />
    <span>{children}</span>
  </label>
);
const FINE = { ...LOOK, background: '#e0f3e8', color: '#14532d' };
const mark = (x: { st?: string; say: string }) => (x.st === 'good' ? GREEN : x.st === 'other' || x.st === 'none' || x.st === 'nozone' || x.st === 'missing' ? AMBER : undefined);

// ---------- a change: New record, Change, Remove

interface Ask {
  kind: 'add' | 'change' | 'remove';
  rows: AdDnsRow[];
}
function Write({ dir, ask, back, done, setup }: { dir: AdDnsAnswer['dirs'][number]; ask: Ask; back: () => void; done: (x: AdDnsChange) => void; setup: () => void }) {
  const r0 = ask.rows[0],
    zone = dir.zones.find((z) => !z.rev)?.n || '';
  const [f, setF] = useState({ fqdn: r0 ? `${r0.n}.${r0.z}` : '', ip: r0?.ip || '', back: true, net: true, why: '' }),
    [on, setOn] = useState<Set<string> | null>(ask.kind === 'remove' ? null : new Set(ask.rows.map((r) => r.id))),
    [p, setP] = useState<{ d: AdDnsLook | null; err: string; busy: boolean }>({ d: null, err: '', busy: false }),
    [sending, setSending] = useState(false),
    proof = useRef<AdDnsLook['proof']>([]);
  const up = (o: Partial<typeof f>) => setF((x) => ({ ...x, ...o })),
    remove = ask.kind === 'remove',
    ids = on ? ask.rows.filter((r) => on.has(r.id)).map((r) => r.id) : ask.rows.map((r) => r.id);
  const fqdn = f.fqdn.trim().toLowerCase().replace(/\.$/, ''),
    full = fqdn && !fqdn.includes('.') && zone ? `${fqdn}.${zone}` : fqdn,
    ip = f.ip.trim(),
    moved = ask.kind !== 'change' || !r0 || `${r0.n}.${r0.z}` !== full || r0.ip !== ip,
    ready = remove ? ids.length > 0 : /^\d+\.\d+\.\d+\.\d+$/.test(ip) && full.includes('.') && moved;
  const form = JSON.stringify({ dir: dir.id, kind: ask.kind, rows: ids, ...(remove ? {} : { fqdn: full, ip }), back: f.back, net: f.net });
  useEffect(() => {
    if (!ready) {
      setP({ d: null, err: '', busy: false });
      return;
    }
    let live = true;
    setP((x) => ({ ...x, busy: true }));
    const t = setTimeout(
      () =>
        call('POST', '/api/addns/look', { form: JSON.parse(form) }).then(
          (d) => {
            if (!live) return;
            if (remove && !proof.current.length) {
              proof.current = d.proof;
              if (d.proof.some((x) => x.up))
                setOn(new Set(d.proof.filter((x) => !x.up).map((x) => x.id))); // what still answers is not ticked
              else setOn(new Set(d.proof.map((x) => x.id)));
            }
            setP({ d, err: '', busy: false });
          },
          (e) => live && setP({ d: null, err: why(e), busy: false }),
        ),
      remove ? 0 : 600,
    );
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [form, ready, remove]);
  const n = ids.length,
    d = ready ? p.d : null;
  const send = async () => {
    if (readOnly()) return roToast();
    setSending(true);
    try {
      done(await call('POST', '/api/addns/changes', { form: { ...JSON.parse(form), why: f.why.trim() } }));
    } catch (e) {
      setP((x) => ({ ...x, err: why(e) }));
    }
    setSending(false);
  };
  const names = (k: number) => nOf(k, 'host name', 'host names');
  return (
    <>
      <Crumb go={back} />
      <h1 className="h1 break">{ask.kind === 'add' ? 'New record' : remove ? (ask.rows.length === 1 ? `Remove ${r0.n}` : `Remove ${names(ask.rows.length)}`) : `Change ${r0.n}`}</h1>
      <p className="m-0 muted" style={{ maxWidth: '80ch' }}>
        {remove
          ? 'What IT Factory knows of each one, before you decide. A name that still answers is not ticked.'
          : ask.kind === 'change'
            ? `Today ${r0.n}.${r0.z} is ${r0.ip}. Nothing is written before you have seen the steps.`
            : `A host name and its address, in the DNS of ${dir.name}. Nothing is written before you have seen the steps.`}
      </p>
      {remove ? (
        <div className="card scroll-x" style={{ padding: '6px 8px' }}>
          {proof.current.length ? (
            <table style={TABLE}>
              <Head xs={['', 'Host name', 'Address', 'Last answer', 'Its VM', 'Its computer in Active Directory']} />
              <tbody>
                {proof.current.map((x) => (
                  <tr key={x.id} style={LINE}>
                    <td style={TD}>
                      <input
                        type="checkbox"
                        className="check"
                        aria-label={`Remove ${x.fqdn}, ${x.ip}`}
                        checked={!!on?.has(x.id)}
                        onChange={() =>
                          setOn((s) => {
                            const c = new Set(s);
                            if (!c.delete(x.id)) c.add(x.id);
                            return c;
                          })
                        }
                      />
                    </td>
                    <td style={{ ...TD, minWidth: 150 }} className="w-600 break">
                      {x.fqdn}
                    </td>
                    <td style={TD} className="mono">
                      {x.ip}
                    </td>
                    <td style={TD}>{x.up ? <span style={{ ...AMBER, ...TAGS }}>Answers now</span> : dates(x.last) || 'Never seen'}</td>
                    <td style={TD}>{x.vm || 'None in Prism Central'}</td>
                    <td style={TD}>{dates(x.computer) || 'None'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="m-0 muted" style={{ padding: 14 }}>
              {p.err ? 'Nothing to show.' : 'Looking at each name…'}
            </p>
          )}
        </div>
      ) : (
        <div className="card" style={{ padding: 18, gap: 14 }}>
          <div className="row wrap gap-12">
            <label className="col gap-6 w-500 min-0" style={{ flex: '2 1 280px' }}>
              Host name
              <input className="field" autoComplete="off" spellCheck={false} placeholder={`web01.${zone || 'lab.example'}`} value={f.fqdn} onChange={(e) => up({ fqdn: e.target.value })} />
              {full !== fqdn && fqdn ? <small className="muted w-400">Written as {full}</small> : null}
            </label>
            <label className="col gap-6 w-500 min-0" style={{ flex: '1 1 180px' }}>
              Address
              <input className="field mono" autoComplete="off" inputMode="decimal" placeholder="192.0.2.40" value={f.ip} onChange={(e) => up({ ip: e.target.value })} />
            </label>
          </div>
          <Tick id="dw-b" on={f.back} set={(v) => up({ back: v })}>
            Its reverse record too
          </Tick>
          <Tick id="dw-n" on={f.net} set={(v) => up({ net: v })}>
            Its address in Network too
          </Tick>
        </div>
      )}
      {remove ? (
        <div className="row wrap" style={{ gap: '10px 24px' }}>
          <Tick id="dw-b" on={f.back} set={(v) => up({ back: v })}>
            Their reverse records too
          </Tick>
          <Tick id="dw-n" on={f.net} set={(v) => up({ net: v })}>
            Their addresses in Network are free again
          </Tick>
        </div>
      ) : null}
      <label className="col gap-6 w-500" style={{ maxWidth: 640 }}>
        Why
        <input className="field" maxLength={200} placeholder={remove ? 'The VM was deleted' : 'Moved to the new range'} value={f.why} onChange={(e) => up({ why: e.target.value })} />
      </label>
      {p.err ? (
        <p role="alert" style={ALERT}>
          {p.err}
        </p>
      ) : null}
      {d ? (
        <section className="card" style={{ opacity: p.busy ? 0.6 : 1 }} aria-label="What will be written">
          <h2 className="h2">{remove ? `What will be written, for the ${names(n)} ticked` : 'What will be written'}</h2>
          <Steps xs={d.steps} />
          {d.bad.map((x) => (
            <p key={x} style={ALERT}>
              {x}
            </p>
          ))}
          {d.warn.map((x) => (
            <p key={x} style={x.startsWith('Nothing answers') ? FINE : LOOK}>
              {x}
            </p>
          ))}
          {d.on.length ? (
            <p style={LOOK}>
              In {d.on.join(' and ')}, another admin approves first. {d.others.length ? '' : 'There is no other admin yet: it cannot be sent.'}
            </p>
          ) : null}
          <p className="m-0 muted fs-14">
            Written on one domain controller; the others show it within some minutes{d.servers > 1 ? `, and IT Factory asks the ${d.servers} of them` : ''}. What was there is kept: Undo writes it
            again.
          </p>
        </section>
      ) : ready && p.busy ? (
        <p className="m-0 muted" role="status">
          Looking in the directory…
        </p>
      ) : null}
      {d && !d.acc ? (
        <div className="row wrap middle gap-12" style={LOOK}>
          <span style={{ flex: '1 1 300px' }}>No account that writes is chosen for {dir.name}: IT Factory only reads its records.</span>
          <button type="button" className="btn" onClick={setup}>
            Choose the account
          </button>
        </div>
      ) : null}
      <div className="row wrap middle gap-12">
        <button
          type="button"
          className={`btn ${remove ? 'danger' : 'main'}`}
          disabled={!d || p.busy || sending || !!d.bad.length || !d.acc || !f.why.trim() || (d.on.length > 0 && !d.others.length)}
          onClick={() => void send()}
        >
          {sending ? 'Writing…' : d?.on.length ? 'Send for approval' : remove ? `Remove ${nOf(n, 'name', 'names')}` : 'Write in Active Directory'}
        </button>
        <button type="button" className="btn" onClick={back}>
          Cancel
        </button>
        {d && d.acc && !f.why.trim() ? <span className="muted fs-14">Say why first.</span> : null}
      </div>
    </>
  );
}

// ---------- one change, written or waiting

function One({ first, back, open }: { first: AdDnsChange; back: () => void; open: (x: AdDnsChange) => void }) {
  const [x, setX] = useState(first),
    [sure, setSure] = useState(false),
    [err, setErr] = useState(''),
    [no, setNo] = useState<string | null>(null),
    [busy, setBusy] = useState(false),
    tries = useRef(0);
  const live = x.state === 'written' && !(x.ask.length && x.ask.every((a) => a.ok));
  useEffect(() => {
    if (!live || tries.current > 40) return;
    const t = setTimeout(
      () => {
        tries.current += 1;
        call('GET', `/api/addns/changes/${x.id}`, undefined, true).then(setX, () => {});
      },
      x.ask.length ? 8000 : 300,
    );
    return () => clearTimeout(t);
  }, [x, live]);
  const answer = async (what: string, body = {}) => {
    if (readOnly()) return roToast();
    setBusy(true);
    setErr('');
    try {
      const r = await call('POST', `/api/addns/changes/${x.id}/${what}`, body);
      if (r.id === x.id) {
        tries.current = 0;
        setX(r);
      } else open(r);
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
    setSure(false);
  };
  const [st, bg, fg] = STATE[x.state];
  return (
    <>
      <Crumb go={back} />
      <div className="row wrap middle gap-12">
        <h1 className="h1 break" style={{ flex: '1 1 320px' }}>
          {x.title}
        </h1>
        <span style={CHIP(bg, fg)}>{st}</span>
      </div>
      <p className="m-0 muted">
        {x.num}, {x.by}, {moment_(x.at)}. {x.why}
        {x.answered ? `. ${x.state === 'refused' ? 'Refused' : 'Approved'} by ${x.answered}` : ''}
        {x.note ? `: ${x.note}` : ''}
      </p>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <section className="card">
        <h2 className="h2">{x.state === 'written' || x.state === 'undone' ? 'What was written' : 'What will be written'}</h2>
        <Steps xs={x.steps} />
      </section>
      {x.ask.length ? (
        <section className="card" aria-live="polite">
          <h2 className="h2">What the DNS servers answer</h2>
          <ul className="col gap-8 m-0" style={{ padding: 0, listStyle: 'none' }}>
            {x.ask.map((a) => (
              <li key={a.n} className="row wrap middle gap-10">
                <b className="w-600">{a.n}</b>
                <span style={a.ok ? GREEN : AMBER}>{a.say}</span>
              </li>
            ))}
          </ul>
          {live ? <p className="m-0 muted fs-14">A domain controller shows a change of the directory after some minutes. This page asks again by itself.</p> : null}
        </section>
      ) : null}
      {x.canAnswer ? (
        <div className="row wrap middle gap-12">
          <button type="button" className="btn main" disabled={busy} onClick={() => void answer('approve')}>
            Approve, and write it
          </button>
          {no === null ? (
            <button type="button" className="btn" onClick={() => setNo('')}>
              Refuse
            </button>
          ) : (
            <>
              <input
                className="field"
                style={{ flex: '1 1 220px' }}
                aria-label="Why it is refused"
                placeholder="Why it is refused"
                maxLength={300}
                value={no}
                onChange={(e) => setNo(e.target.value)}
              />
              <button type="button" className="btn danger" disabled={busy || !no.trim()} onClick={() => void answer('refuse', { reason: no.trim() })}>
                Refuse it
              </button>
            </>
          )}
        </div>
      ) : null}
      {x.canUndo ? (
        <div className="row wrap middle gap-12">
          <button type="button" className="btn" disabled={busy} onClick={() => (sure ? void answer('undo') : setSure(true))}>
            {busy ? 'Writing…' : sure ? 'Press again to undo it' : 'Undo'}
          </button>
          <span className="muted fs-14">Writes again what was there before. Refused if somebody changed it since.</span>
        </div>
      ) : null}
    </>
  );
}

// ---------- the account that writes

function Setup({ dir, reload }: { dir: AdDnsAnswer['dirs'][number]; reload: () => void }) {
  const [acc, setAcc] = useState(dir.acc),
    [r, setR] = useState<AdDnsCheck | null>(null),
    [busy, setBusy] = useState(false);
  const save = async (v: string) => {
    if (readOnly()) return roToast();
    setAcc(v);
    setR(null);
    if (await act('PUT', `/api/addns/${dir.id}`, { form: { acc: v, auto: dir.auto } }, v ? 'This account writes the records' : 'IT Factory only reads the records')) reload();
    else setAcc(dir.acc);
  };
  const test = async () => {
    setBusy(true);
    try {
      setR(await call('POST', `/api/addns/${dir.id}/check`));
    } catch (e) {
      setR({ ok: false, say: why(e), zones: [] });
    }
    setBusy(false);
  };
  return (
    <section id="dns-acc" className="card" aria-label="The account that writes">
      <h2 className="h2">The account that writes</h2>
      <p className="m-0 muted" style={{ maxWidth: '80ch' }}>
        The records are read with the account of the directory. To change them, choose another account of the vault, with rights on the DNS zones only: never a domain administrator.
      </p>
      <div className="row wrap middle gap-12">
        <select className="field" style={{ flex: '1 1 260px', maxWidth: 460 }} aria-label="The account that writes" value={acc} onChange={(e) => void save(e.target.value)}>
          <option value="">None: read only</option>
          {S.accounts
            .filter((a) => !a.approval)
            .map((a) => (
              <option key={a.id} value={a.id}>
                {accName(a)}
              </option>
            ))}
        </select>
        <button type="button" className="btn" disabled={!acc || busy} onClick={() => void test()}>
          {busy ? 'Testing…' : 'Test its rights'}
        </button>
      </div>
      {r ? (
        <div role="status" className="col gap-10">
          <p style={r.ok ? FINE : ALERT}>{r.say}</p>
          {r.zones.map((z) => (
            <div key={z.zone} className="col gap-6">
              <span className="row wrap middle gap-10">
                <b className="w-600">{z.zone}</b>
                <span style={z.ok ? GREEN : RED}>{z.say}</span>
              </span>
            </div>
          ))}
          {r.zones.some((z) => z.cmd.length) ? (
            <>
              <p className="m-0">Run this on a domain controller, in PowerShell as an administrator of the domain, then test again:</p>
              <pre style={CODE}>{r.zones.flatMap((z) => z.cmd).join('\n')}</pre>
              <div>
                <button type="button" className="btn" onClick={() => copyText(r.zones.flatMap((z) => z.cmd).join('\n'), 'Commands')}>
                  Copy the commands
                </button>
              </div>
            </>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

// ---------- the list

type Show = 'all' | 'look' | 'net';
export function DnsRecords({ full }: { full: (on: boolean) => void }) {
  const [d, setD] = useState<AdDnsAnswer | null>(null),
    [q, setQ] = useState(''),
    [show, setShow] = useState<Show>('all'),
    [dir, setDir] = useState(''),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false),
    [tick, setTick] = useState<Record<string, AdDnsRow>>({}),
    [ask, setAsk] = useState<Ask | null>(null),
    [one, setOne] = useState<AdDnsChange | null>(null);
  const load = useCallback(
    async (at = 0) => {
      try {
        const r = await call('GET', `/api/addns?${new URLSearchParams({ dir, q: q.trim(), show, at: String(at) })}` as '/api/addns');
        setD((x) => (at && x ? { ...r, rows: [...x.rows, ...r.rows] } : r));
        setErr('');
      } catch (e) {
        setErr(why(e));
      }
    },
    [dir, q, show],
  );
  useEffect(() => {
    const t = setTimeout(() => void load(), 250);
    return () => clearTimeout(t);
  }, [load]);
  const page = !!ask || !!one;
  useEffect(() => {
    full(page);
    window.scrollTo(0, 0);
    return () => full(false);
  }, [page]);
  const me = d?.dirs.find((x) => x.id === d.dir);
  const read = async () => {
    if (!me) return;
    setBusy(true);
    try {
      setD(await call('POST', `/api/addns/${me.id}/read`));
      setErr('');
      setTick({});
    } catch (e) {
      setErr(why(e));
    }
    setBusy(false);
    setQ('');
    setShow('all');
  };
  const home = () => {
    setAsk(null);
    setOne(null);
    setTick({});
    void load();
  };
  if (one) return <One key={one.id} first={one} back={home} open={setOne} />;
  if (ask && me)
    return (
      <Write
        dir={me}
        ask={ask}
        back={home}
        done={(x) => {
          toast(x.state === 'wait' ? 'Sent to the other admins' : 'Written in Active Directory');
          setAsk(null);
          setOne(x);
        }}
        setup={() => {
          home();
          setTimeout(() => document.getElementById('dns-acc')?.scrollIntoView({ behavior: 'smooth' }), 400);
        }}
      />
    );
  if (!d) return <p className="m-0 muted">{err || 'Loading…'}</p>;
  if (!me) return <p className="m-0 muted">No Active Directory is connected. Add one in Administration, Directories: its DNS records then come here.</p>;
  const picked = Object.values(tick),
    zones = me.zones.map((z) => z.n);
  return (
    <div className="col gap-18 min-0">
      <p className="m-0 muted" style={{ maxWidth: '80ch' }}>
        The host names and addresses in the DNS of your Active Directory. Read every night with the account that reads the directory today, and compared with Network.
      </p>
      {d.dirs.length > 1 ? (
        <div role="group" aria-label="Directory" style={SEG}>
          {d.dirs.map((x) => (
            <button key={x.id} type="button" aria-pressed={x.id === me.id} style={SEGB(x.id === me.id)} onClick={() => setDir(x.id)}>
              {x.name}
            </button>
          ))}
        </div>
      ) : null}
      {me.err || err ? (
        <p role="alert" style={ALERT}>
          {err || me.err}
        </p>
      ) : null}
      {!me.at ? (
        <section className="card">
          <h2 className="h2">{me.name} was not read yet</h2>
          <p className="m-0 muted">Reading changes nothing in the directory. After this first time, it is read again every night.</p>
          <div>
            <button type="button" className="btn main" disabled={busy} onClick={() => void read()}>
              {busy ? 'Reading…' : 'Read the records'}
            </button>
          </div>
        </section>
      ) : (
        <>
          <div className="row wrap gap-12">
            <input
              className="field"
              type="search"
              style={{ flex: '1 1 260px' }}
              aria-label="Search a name or an address"
              placeholder="Search a name or an address"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
            <button type="button" className="btn main" onClick={() => setAsk({ kind: 'add', rows: [] })}>
              New record
            </button>
            <button type="button" className="btn" disabled={busy} onClick={() => void read()}>
              {busy ? 'Reading…' : 'Read now'}
            </button>
          </div>
          <div className="row wrap middle gap-12">
            <div role="group" aria-label="Show" style={SEG}>
              {(
                [
                  ['all', `All, ${d.n.all}`],
                  ['look', `To look at, ${d.n.look}`],
                  ['net', `Differs from Network, ${d.n.net}`],
                ] as [Show, string][]
              ).map(([k, t]) => (
                <button key={k} type="button" aria-pressed={show === k} style={SEGB(show === k)} onClick={() => setShow(k)}>
                  {t}
                </button>
              ))}
            </div>
            <span className="muted fs-14">
              {zones.length > 3 ? nOf(zones.length, 'zone', 'zones') : `${zones.length === 1 ? 'Zone' : 'Zones'} ${zones.join(', ')}`}, read {moment_(me.at)}
            </span>
          </div>
          {picked.length ? (
            <div className="row wrap middle gap-12">
              <button type="button" className="btn danger" onClick={() => setAsk({ kind: 'remove', rows: picked })}>
                Remove {nOf(picked.length, 'name', 'names')}
              </button>
              <button type="button" className="btn" onClick={() => setTick({})}>
                Untick all
              </button>
            </div>
          ) : null}
          <div className="card scroll-x" style={{ padding: '6px 8px', gap: 10 }}>
            {d.rows.length ? (
              <table style={TABLE}>
                <Head xs={['', 'Host name', 'Address', 'Reverse record', 'In Network', 'Answers', '']} />
                <tbody>
                  {d.rows.map((r) => (
                    <tr key={r.id} style={LINE}>
                      <td style={{ ...TD, paddingRight: 0 }}>
                        {r.dc ? null : (
                          <input
                            type="checkbox"
                            className="check"
                            aria-label={`Tick ${r.n}.${r.z}, ${r.ip}`}
                            checked={!!tick[r.id]}
                            onChange={() => setTick(({ [r.id]: had, ...rest }) => (had ? rest : { ...rest, [r.id]: r }))}
                          />
                        )}
                      </td>
                      <td style={TD}>
                        <b className="w-600 break">{r.n}</b>
                        <span className="block muted fs-14">{[r.z, ...r.more].join(', ')}</span>
                      </td>
                      <td style={TD} className="mono fs-14">
                        {r.ip}
                      </td>
                      <td style={TD}>
                        <span style={{ ...(mark(r.back) || AMBER), ...TAGS }}>{r.back.say}</span>
                      </td>
                      <td style={TD}>{r.net.st === 'nosub' ? <span style={{ ...AMBER, ...TAGS }}>{r.net.say}</span> : r.net.say}</td>
                      <td style={TD}>{r.ans.old ? <span style={{ ...RED, ...TAGS }}>{r.ans.say}</span> : r.ans.say}</td>
                      <td style={{ ...TD, whiteSpace: 'nowrap' }}>
                        {r.dc ? (
                          <span className="muted fs-14">
                            Domain controller:
                            <br />
                            never changed here
                          </span>
                        ) : (
                          <span className="inline-row gap-6">
                            <button type="button" className="btn" style={SMALL} aria-label={`Change ${r.n}, ${r.ip}`} onClick={() => setAsk({ kind: 'change', rows: [r] })}>
                              Change
                            </button>
                            <button type="button" className="btn" style={SMALL} aria-label={`Remove ${r.n}, ${r.ip}`} onClick={() => setAsk({ kind: 'remove', rows: [r] })}>
                              Remove
                            </button>
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="m-0 muted" style={{ padding: 14 }}>
                {q.trim() ? 'No name and no address matches.' : show === 'all' ? 'No host name with an address in these zones.' : 'Nothing here: all good.'}
              </p>
            )}
            {d.more ? (
              <div style={{ padding: '0 8px 8px' }}>
                <button type="button" className="btn" onClick={() => void load(d.rows.length)}>
                  Show more, {(d.found || 0) - d.rows.length} left
                </button>
              </div>
            ) : null}
          </div>
          {d.changes.length ? (
            <section className="col gap-10">
              <h2 className="h2">Last changes</h2>
              <ul className="m-0" style={{ padding: 0, listStyle: 'none' }}>
                {d.changes.map((x) => (
                  <li key={x.id} className="row wrap middle" style={{ gap: '6px 14px', padding: '10px 0', ...LINE }}>
                    <span className="min-0 break" style={{ flex: '1 1 300px' }}>
                      {x.title}
                      <span className="block muted fs-14">
                        {x.num}, {x.by}, {moment_(x.at)}. {x.why}
                      </span>
                    </span>
                    <span style={CHIP(STATE[x.state][1], STATE[x.state][2])}>{STATE[x.state][0]}</span>
                    <button type="button" className="btn" style={SMALL} aria-label={`Open ${x.num}`} onClick={() => setOne(x)}>
                      Open
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          <Setup key={me.id + me.acc} dir={me} reload={() => void load()} />
        </>
      )}
    </div>
  );
}

// ---------- Network, Subnets by VLAN: From Active Directory

const FILL: Record<string, [string, typeof GREEN]> = { new: ['New', GREEN], name: ['Adds a name', BLUE] };
export function FromAd() {
  const [open, setOpen] = useState(false),
    [d, setD] = useState<AdDnsAnswer | null>(null),
    [dir, setDir] = useState(''),
    [f, setF] = useState<AdDnsFill | null>(null),
    [tab, setTab] = useState<'ips' | 'nets'>('ips'),
    [off, setOff] = useState<Set<string>>(new Set()),
    [on, setOn] = useState<Set<string>>(new Set()),
    [most, setMost] = useState(100),
    [busy, setBusy] = useState(''),
    [err, setErr] = useState('');
  const look = async (read: boolean, want = dir) => {
    setBusy(read ? 'Reading…' : 'Comparing…');
    setErr('');
    try {
      let a = await call('GET', `/api/addns?${new URLSearchParams({ dir: want })}` as '/api/addns');
      if (a.dir && (read || !a.dirs.find((x) => x.id === a.dir)?.at)) a = await call('POST', `/api/addns/${a.dir}/read`);
      setD(a);
      setF(a.dir ? await call('GET', `/api/addns/${a.dir}/network`) : null);
      setOff(new Set());
    } catch (e) {
      setErr(why(e));
    }
    setBusy('');
  };
  const me = d?.dirs.find((x) => x.id === d.dir),
    dirs = d?.dirs || [],
    ips = f?.ips || [],
    nets = f?.nets || [],
    can = ips.filter((x) => x.can),
    canNets = nets.filter((x) => x.can),
    keys = can.filter((x) => !off.has(x.key)).map((x) => x.key),
    cidrs = canNets.filter((x) => on.has(x.key)).map((x) => x.key),
    rows = tab === 'ips' ? ips : [];
  const flip = (set: (f: (s: Set<string>) => Set<string>) => void, k: string) =>
    set((s) => {
      const c = new Set(s);
      if (!c.delete(k)) c.add(k);
      return c;
    });
  const add = async () => {
    if (readOnly() || !me) return roToast();
    setBusy('Adding…');
    const r = await act('POST', `/api/addns/${me.id}/network`, tab === 'ips' ? { keys, cidrs: [] } : { keys: [], cidrs });
    if (r) toast(tab === 'ips' ? `${nOf(r.ips, 'address', 'addresses')} added to Network` : `${nOf(r.nets, 'subnet', 'subnets')} added to Network`);
    setOn(new Set());
    await look(false);
  };
  const auto = async (v: boolean) => {
    if (readOnly() || !me) return roToast();
    if (await act('PUT', `/api/addns/${me.id}`, { form: { acc: me.acc, auto: v } }, v ? 'New addresses come by themselves every night' : 'Nothing comes by itself any more')) await look(false);
  };
  const toggle = () => {
    setOpen(!open);
    if (!open && !f) void look(false);
  };
  const lines = can.length + canNets.length;
  return (
    <section aria-labelledby="fad-t" className="col gap-12" style={{ padding: '18px 20px', borderRadius: 16, border: '1px solid #c9d1ea', background: '#f6f8fd' }}>
      <div className="row wrap middle gap-12">
        <h2 id="fad-t" className="m-0 w-650" style={{ fontSize: 19, flex: '1 1 320px' }}>
          {!f ? 'From Active Directory' : lines ? `From Active Directory: ${nOf(lines, 'line', 'lines')} to add` : 'From Active Directory: nothing to add'}
        </h2>
        {open && f ? (
          <button type="button" className="btn" disabled={!!busy} onClick={() => void look(true)}>
            Read again
          </button>
        ) : null}
        <button type="button" className="btn" aria-expanded={open} onClick={toggle}>
          {open ? 'Close' : f ? 'Open' : 'Compare with Active Directory'}
        </button>
      </div>
      <p className="m-0 muted fs-15" role="status">
        {busy ||
          (!f
            ? 'The host names, addresses and subnets your Active Directory has, compared with Network. Read with the account that reads the directory.'
            : `Read ${moment_(f.at)}. ${nOf(f.same, 'address is', 'addresses are')} in Network already, with the same name. Nothing changes until you tick and add.`)}
      </p>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      {open && d && !me ? <p className="m-0 muted">No Active Directory is connected. Add one in Administration, Directories.</p> : null}
      {open && f && me ? (
        <>
          {dirs.length > 1 ? (
            <div role="group" aria-label="Directory" style={SEG}>
              {dirs.map((x) => (
                <button
                  key={x.id}
                  type="button"
                  aria-pressed={x.id === me.id}
                  style={SEGB(x.id === me.id)}
                  onClick={() => {
                    setDir(x.id);
                    void look(false, x.id);
                  }}
                >
                  {x.name}
                </button>
              ))}
            </div>
          ) : null}
          <div role="group" aria-label="What to add" style={SEG}>
            <button type="button" aria-pressed={tab === 'ips'} style={SEGB(tab === 'ips')} onClick={() => setTab('ips')}>
              Addresses, {ips.length}
            </button>
            <button type="button" aria-pressed={tab === 'nets'} style={SEGB(tab === 'nets')} onClick={() => setTab('nets')}>
              Subnets, {nets.length}
            </button>
          </div>
          <div className="card scroll-x" style={{ padding: '6px 8px', gap: 8, background: '#ffffff' }}>
            {tab === 'ips' ? (
              rows.length ? (
                <table style={TABLE}>
                  <Head xs={['', 'Address', 'Host name', 'Subnet', 'State', 'What happens']} />
                  <tbody>
                    {rows.slice(0, most).map((x) => (
                      <tr key={x.key} style={LINE}>
                        <td style={TD}>
                          <input type="checkbox" className="check" aria-label={`Add ${x.ip}, ${x.fqdn}`} disabled={!x.can} checked={x.can && !off.has(x.key)} onChange={() => flip(setOff, x.key)} />
                        </td>
                        <td style={TD} className="mono fs-14">
                          {x.ip}
                        </td>
                        <td style={{ ...TD, minWidth: 150 }} className="w-600 break">
                          {x.n}
                        </td>
                        <td style={TD}>{x.sub || 'None'}</td>
                        <td style={TD}>
                          <span style={(FILL[x.st] || ['', x.st === 'pool' || x.st === 'gateway' || x.st === 'free' ? BLUE : RED])[1]}>
                            {FILL[x.st]?.[0] || (x.st === 'pool' || x.st === 'gateway' || x.st === 'free' ? 'Left alone' : 'Check first')}
                          </span>
                        </td>
                        <td style={TD}>{x.st === 'name' ? `Taken without a name today: gets ${x.n}` : x.say}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="m-0 muted" style={{ padding: 14 }}>
                  Every address of the directory is in Network.
                </p>
              )
            ) : nets.length ? (
              <table style={TABLE}>
                <Head xs={['', 'Subnet', 'Name', 'Site', 'What happens']} />
                <tbody>
                  {nets.map((x) => (
                    <tr key={x.key} style={LINE}>
                      <td style={TD}>
                        <input type="checkbox" className="check" aria-label={`Add ${x.cidr}`} disabled={!x.can} checked={x.can && on.has(x.key)} onChange={() => flip(setOn, x.key)} />
                      </td>
                      <td style={TD} className="mono fs-14">
                        {x.cidr}
                      </td>
                      <td style={{ ...TD, minWidth: 150 }} className="w-600 break">
                        {x.name}
                      </td>
                      <td style={TD}>{x.site || 'None'}</td>
                      <td style={TD}>{x.say}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="m-0 muted" style={{ padding: 14 }}>
                Every subnet of Active Directory Sites and Services is in Network, or there is none.
              </p>
            )}
            {tab === 'ips' && rows.length > most ? (
              <div style={{ padding: '0 8px 8px' }}>
                <button type="button" className="btn" onClick={() => setMost(most + 200)}>
                  Show more, {rows.length - most} left
                </button>
              </div>
            ) : null}
          </div>
          <div style={{ padding: '12px 14px', borderRadius: 12, background: 'var(--soft)' }}>
            <Tick id="fad-auto" on={me.auto} set={(v) => void auto(v)}>
              Add new addresses by itself every night
            </Tick>
          </div>
          <div className="row wrap middle gap-12">
            <button type="button" className="btn main" disabled={!!busy || !(tab === 'ips' ? keys.length : cidrs.length)} onClick={() => void add()}>
              {tab === 'ips' ? `Add ${nOf(keys.length, 'address', 'addresses')}` : `Add ${nOf(cidrs.length, 'subnet', 'subnets')}`}
            </button>
            <span className="muted fs-14">What a person typed in Network is never replaced.</span>
          </div>
        </>
      ) : null}
    </section>
  );
}
