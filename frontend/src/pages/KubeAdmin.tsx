import { useCallback, useEffect, useState } from 'react';
import { Shell, type ShellVals } from '../app/Shell';
import { Behind, Card, Tick, TWO } from '../checks';
import { call } from '../core/api';
import { copyText } from '../core/browser';
import type { KubeAdminView, KubeRight } from '../core/kube';
import { ALERT, AMBER, GREEN, LOOK, SEG, SEGB, TABLE, TD, TH, day, why } from '../core/library';
import { Base } from '../core/page';
import { toast } from '../core/state';
import { Machines, Usual } from '../nkpboxes';
import { F } from './Library';
import { Groups } from './LibraryAdmin';

// 2.7b (sample 7 of demo-2.7): what each directory group may do on the clusters of a management cluster, the two accounts, the approval by environment.
export class KubeAdmin extends Base<Record<string, never>> {
  state = {};
  renderVals() {
    return {};
  }
  render() {
    return (
      <Shell area="admin" page="KubeAdmin" banner v={this.common() as unknown as ShellVals}>
        <div className="grow border-box col gap-20 min-0" style={{ padding: '36px' }}>
          <div className="col gap-8">
            <h1 className="h1">Kubernetes</h1>
            <p className="m-0 muted" style={{ maxWidth: '80ch' }}>
              What each directory group may do on the clusters of NKP. An admin may do everything. The menu itself is given in Menus and groups.
            </p>
          </div>
          <All />
        </div>
      </Shell>
    );
  }
}

function All() {
  const [v, setV] = useState<KubeAdminView | null>(null),
    [err, setErr] = useState(''),
    [at, setAt] = useState('');
  const load = useCallback(async () => {
    try {
      setV(await call('GET', '/api/admin/kubernetes'));
      setErr('');
    } catch (e) {
      setErr(why(e));
    }
  }, []);
  useEffect(() => void load(), [load]);
  if (err)
    return (
      <p role="alert" style={ALERT}>
        {err}
      </p>
    );
  if (!v) return <p className="muted">Reading…</p>;
  const b = v.bosses.find((x) => x.id === at) || v.bosses[0];
  return (
    <>
      <Machines />
      <Usual />
      {b ? null : (
        <p className="m-0" style={LOOK}>
          No management cluster of NKP is read yet. Add yours in <a href="#Security">Security</a>, Sources, or <a href="#Kubernetes/first">make the first one</a>.
        </p>
      )}
      {v.bosses.length > 1 ? (
        <div role="group" aria-label="Management cluster" style={SEG}>
          {v.bosses.map((x) => (
            <button key={x.id} type="button" aria-pressed={x === b} onClick={() => setAt(x.id)} style={SEGB(x === b)}>
              {x.name}
            </button>
          ))}
        </div>
      ) : null}
      {b ? <Rights key={b.id} v={v} b={b} load={load} /> : null}
      {b ? <Accounts key={'a' + b.id} v={v} b={b} load={load} /> : null}
      <Approve v={v} load={load} />
    </>
  );
}
type Boss = KubeAdminView['bosses'][number];

function Rights({ v, b, load }: { v: KubeAdminView; b: Boss; load: () => Promise<void> }) {
  const [rows, setRows] = useState<KubeRight[]>(b.rows),
    [cl, setCl] = useState(''),
    [err, setErr] = useState('');
  const here = rows.filter((r) => r.cluster === cl);
  const turn = (g: string, m: string, on: boolean) => setRows(rows.map((r) => (r.group === g && r.cluster === cl ? { ...r, may: on ? [...r.may, m] : r.may.filter((x) => x !== m) } : r)));
  const save = async () => {
    try {
      await call('PUT', '/api/admin/kubernetes', { rows: { [b.id]: rows }, approve: v.approve });
      toast('RBAC settings saved');
      setErr('');
      await load();
    } catch (e) {
      setErr(why(e));
    }
  };
  return (
    <Card title={`RBAC settings, ${b.name}`}>
      <div role="group" aria-label="Clusters" style={{ ...SEG, flexWrap: 'wrap', maxWidth: '100%' }}>
        {['', ...b.clusters].map((c) => (
          <button key={c} type="button" aria-pressed={cl === c} onClick={() => setCl(c)} style={SEGB(cl === c)}>
            {c || 'All its clusters'}
          </button>
        ))}
      </div>
      {here.length ? (
        <div style={{ overflowX: 'auto', border: '1px solid var(--line)', borderRadius: 16 }}>
          <table aria-label="RBAC settings" style={{ ...TABLE, minWidth: 720 }}>
            <thead>
              <tr>
                {['Directory group', ...Object.values(v.may), ''].map((h) => (
                  <th key={h || 'do'} scope="col" className="muted w-500" style={TH}>
                    {h || <span className="sr-only">Remove</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {here.map((r) => (
                <tr key={r.group} style={{ borderTop: '1px solid var(--line)' }}>
                  <td style={TD}>
                    <b className="break">{r.group}</b>
                  </td>
                  {Object.entries(v.may).map(([m, l]) => (
                    <td key={m} style={TD}>
                      <input
                        type="checkbox"
                        className="check"
                        aria-label={`${r.group}: ${l}`}
                        checked={m === 'sees' || r.may.includes(m)}
                        disabled={m === 'sees'}
                        onChange={(e) => turn(r.group, m, e.target.checked)}
                      />
                    </td>
                  ))}
                  <td style={TD}>
                    <button type="button" className="btn" aria-label={`Remove ${r.group}`} onClick={() => setRows(rows.filter((x) => x !== r))}>
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="muted m-0">{cl ? `No group has a right on ${cl} alone. Those of All its clusters count here too.` : 'No group yet: only admins.'}</p>
      )}
      <div style={{ maxWidth: 520 }}>
        <Groups
          label="Kubernetes"
          on={[]}
          only
          put={(g) => g[0] && !here.some((r) => r.group.toLowerCase() === g[0].toLowerCase()) && setRows([...rows, { group: g[0], cluster: cl, may: ['sees'] }])}
        />
      </div>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <div className="row wrap middle gap-12">
        <button type="button" className="btn main" disabled={JSON.stringify(rows) === JSON.stringify(b.rows)} onClick={() => void save()}>
          Save
        </button>
        <span className="muted fs-14">Nobody approves their own change.</span>
      </div>
    </Card>
  );
}

function Accounts({ v, b, load }: { v: KubeAdminView; b: Boss; load: () => Promise<void> }) {
  const [token, setToken] = useState(''),
    [err, setErr] = useState(''),
    [busy, setBusy] = useState(false);
  const save = async (t: string) => {
    setBusy(true);
    setErr('');
    try {
      await call('PUT', `/api/admin/kubernetes/${b.id}/writer`, { token: t });
      toast(t ? 'The account that writes is kept in the vault' : 'IT Factory only reads now');
      setToken('');
      await load();
    } catch (e) {
      setErr(why(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div style={TWO}>
      <Card title="Read only account of IT Factory">
        <div>
          <span style={GREEN}>{b.readAt ? `Read ${day(b.readAt)}` : 'Kept'}</span>
        </div>
        <span className="muted">Nodes, pods, versions. It cannot read a Secret. It is the one of Security, Sources.</span>
      </Card>
      <Card title="Read and write account of IT Factory">
        <div className="row wrap middle gap-10">
          <span style={b.has ? GREEN : AMBER}>{b.has ? `Tested ${b.writerAt ? day(b.writerAt) : ''}` : 'None: reading only'}</span>
          {b.has ? <span className="muted fs-14 break">{b.writer.split(':').pop()}</span> : null}
        </div>
        <span className="muted">On {b.name} only: the nodes, an upgrade, a new cluster. It cannot read a Secret, and cannot delete.</span>
        {b.ok ? null : (
          <p className="m-0" style={LOOK}>
            {b.name} runs NKP {b.nkp || '?'}: IT Factory writes from 2.19.
          </p>
        )}
        {b.has ? null : (
          <>
            <span>1. Copy the file, save it as itfactory-nkp-write.yaml, and apply it on {b.name}: kubectl apply -f itfactory-nkp-write.yaml</span>
            <Behind label="See the file" what="The file" text={v.yaml} />
            <span>2. Copy its token with this command, and paste it here.</span>
            <div>
              <button type="button" className="btn" onClick={() => copyText(v.cmd, 'The command')}>
                Copy the command
              </button>
            </div>
            <F label="Token" wide>
              <input className="field" type="password" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="new-password" data-lpignore="true" />
            </F>
          </>
        )}
        {err ? (
          <p role="alert" style={ALERT}>
            {err}
          </p>
        ) : null}
        <div>
          {b.has ? (
            <button type="button" className="btn" disabled={busy} onClick={() => window.confirm('Take this account away? IT Factory then only reads.') && void save('')}>
              Take it away
            </button>
          ) : (
            <button type="button" className="btn main" disabled={busy || !token.trim()} onClick={() => void save(token)}>
              {busy ? 'Testing…' : 'Test and save'}
            </button>
          )}
        </div>
      </Card>
    </div>
  );
}

function Approve({ v, load }: { v: KubeAdminView; load: () => Promise<void> }) {
  const [on, setOn] = useState(v.approve),
    [err, setErr] = useState('');
  const save = async () => {
    try {
      await call('PUT', '/api/admin/kubernetes', { rows: {}, approve: on });
      toast('Approvals saved');
      setErr('');
      await load();
    } catch (e) {
      setErr(why(e));
    }
  };
  return (
    <Card title="Approval by another person">
      <span className="muted">In these environments, a change of a cluster waits until another person approves it: an admin, or a group with the right Approves.</span>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 14 }}>
        {Object.keys(on).map((e) => (
          <Tick key={e} t={e} on={on[e]} set={(x) => setOn({ ...on, [e]: x })} />
        ))}
      </div>
      {err ? (
        <p role="alert" style={ALERT}>
          {err}
        </p>
      ) : null}
      <div>
        <button type="button" className="btn main" disabled={JSON.stringify(on) === JSON.stringify(v.approve)} onClick={() => void save()}>
          Save the approvals
        </button>
      </div>
    </Card>
  );
}
