// 2.5g: Clean up by owner, the side of the owners (Jerem, 19 December 10:04; the sample validated at 10:36).
// At the top of IT demands: the questions of Clean up that this person answers, as the owner or one of the owner's team.
import React from 'react';
import { call } from './core/api';
import { toast } from './core/state';
import { errorText } from './core/words';

const { useState, useEffect } = React;
const WHAT: Record<string, string> = {
  subnet: 'Subnet',
  container: 'Storage container',
  policy: 'Security policy',
  protect: 'Protection policy',
  plan: 'Recovery plan',
  category: 'Category',
  vg: 'Volume group',
  group: 'Port group',
};

interface Item {
  key: string;
  what: string;
  name: string;
  on: string;
  why: string;
  answer: string;
  note: string;
  byName: string;
}
interface Ask {
  id: string;
  num: string;
  owner: string;
  who: string;
  at: string;
  due: string;
  late: boolean;
  team: boolean;
  items: Item[];
}

function One({ a, after }: { a: Ask; after: () => void }) {
  const [ans, setAns] = useState<Record<string, { answer: string; note: string }>>(Object.fromEntries(a.items.map((it) => [it.key, { answer: it.answer, note: it.note }]))),
    [busy, setBusy] = useState(false);
  const set = (k: string, x: Partial<{ answer: string; note: string }>) => setAns({ ...ans, [k]: { ...ans[k], ...x } });
  const goes = a.items.filter((it) => ans[it.key].answer === 'go').length,
    kept = a.items.filter((it) => ans[it.key].answer === 'keep').length;
  const send = async () => {
    setBusy(true);
    try {
      await call('PUT', `/api/cleanup/asks/${a.id}`, { answers: a.items.filter((it) => ans[it.key].answer).map((it) => ({ key: it.key, ...ans[it.key] })) });
      toast('Thank you: your answers are saved. Nothing is deleted until an admin does it.');
      after();
    } catch (e) {
      toast(errorText(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="card" aria-label={a.num} style={{ marginTop: 16 }}>
      <h2 className="h2" style={{ margin: 0 }}>
        {'Clean up: ' + a.items.length + (a.items.length === 1 ? ' thing' : ' things') + ' of ' + (a.team ? a.owner : 'yours') + ' look' + (a.items.length === 1 ? 's' : '') + ' unused'}
      </h2>
      <p className="muted" style={{ margin: '6px 0 12px' }}>
        {a.num + ', from ' + a.who + ' on ' + a.at + '. Nothing uses them any more on the Prism Centrals. Say for each one whether it can go. '}
        <b>Nothing is deleted when you answer</b>
        {': an admin deletes later, and IT Factory looks again just before. Answer by ' + a.due + (a.late ? ' (past)' : '') + '.'}
      </p>
      <table className="t" style={{ width: '100%' }}>
        <thead>
          <tr>
            <th>Name</th>
            <th>What</th>
            <th>Where</th>
            <th>Why it looks unused</th>
            <th style={{ width: 320 }}>Your answer</th>
          </tr>
        </thead>
        <tbody>
          {a.items.map((it) => (
            <tr key={it.key}>
              <td>
                <b>{it.name}</b>
              </td>
              <td>{WHAT[it.what] || it.what}</td>
              <td>{it.on}</td>
              <td>{it.why}</td>
              <td>
                <div role="radiogroup" aria-label={'Your answer for ' + it.name} className="row gap-8">
                  {[
                    ['go', 'Delete it'],
                    ['keep', 'Keep it'],
                  ].map(([k, t]) => (
                    <button
                      key={k}
                      type="button"
                      role="radio"
                      aria-checked={ans[it.key].answer === k}
                      className={ans[it.key].answer === k ? 'btn main' : 'btn'}
                      onClick={() => set(it.key, { answer: k })}
                    >
                      {t}
                    </button>
                  ))}
                </div>
                {ans[it.key].answer === 'keep' ? (
                  <>
                    <input
                      className="field"
                      style={{ marginTop: 8, width: '100%' }}
                      aria-label={'Why you keep ' + it.name}
                      placeholder="Why you keep it"
                      maxLength={300}
                      value={ans[it.key].note}
                      onChange={(e) => set(it.key, { note: e.target.value })}
                    />
                    <div className="muted" style={{ fontSize: 13, marginTop: 4 }}>
                      The admins see why. It is not asked again for 90 days.
                    </div>
                  </>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="row wrap gap-12" style={{ marginTop: 12, alignItems: 'center' }}>
        <span className="muted" style={{ flex: '1 1 300px' }}>
          {goes + ' can go, ' + kept + ' kept. You can change your answers until an admin deletes.'}
        </span>
        <button type="button" className="btn main" disabled={busy || !(goes + kept) || a.items.some((it) => ans[it.key].answer === 'keep' && !ans[it.key].note.trim())} onClick={send}>
          Send my answers
        </button>
      </div>
    </section>
  );
}

export function CleanAsks() {
  const [asks, setAsks] = useState<Ask[]>([]),
    [n, setN] = useState(0);
  useEffect(() => {
    call('GET', '/api/cleanup/asks', undefined, true)
      .then((x: any) => setAsks(x.asks || []))
      .catch(() => setAsks([]));
  }, [n]);
  return (
    <>
      {asks.map((a) => (
        <One key={a.id + ':' + n} a={a} after={() => setN(n + 1)} />
      ))}
    </>
  );
}
