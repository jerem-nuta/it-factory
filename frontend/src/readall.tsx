import { errorText } from './core/words';
// 2.5c: the Prisms and the vCenters set before 2.5a do not add what they find (Jerem, 18 December 17:24: "prism central didn't bring all by
// default"). Administration, Components says which ones, and turns it on for all of them in one press (itfactory/routes/readings.py).
import React, { useState } from 'react';
import { ADMIN, kit, words, n_of } from './kit';
import type { Comp } from './core/answers';
import type { ApiAnswer, ApiBody, Method } from './core/api';
import type { Store } from './core/store';

const { btn, row } = kit(ADMIN);

// The sources that are read and whose form was never saved with 2.5a: no "nets" for a Prism, no "add" for a vCenter.
export const before25a = (elements: Comp[]) =>
  (elements || []).filter((c) => {
    const m: any = c.meta || {};
    return c.kind === 'vCenter' ? !!(m.vc && m.vc.url && !('add' in m.vc)) : !!(m.prism && m.prism.url && !('nets' in m.prism));
  });

export function ReadAll({
  elements,
  call,
  set,
  toast,
}: {
  elements: Comp[];
  call: <M extends Method, P extends string>(method: M, path: P, body?: ApiBody<M, P> | FormData, background?: boolean) => Promise<ApiAnswer<M, P>>;
  set: (o: Partial<Store>) => void;
  toast: (t: string) => void;
}) {
  const [busy, setBusy] = useState(false),
    [err, setErr] = useState('');
  const list = before25a(elements);
  if (!list.length) return null;
  const names = list.map((c) => c.name),
    one = list.length === 1;
  const send = async (on: boolean) => {
    setBusy(true);
    setErr('');
    try {
      const d = await call('POST', '/api/readings/add-all', { on });
      if (d.state) set(d.state);
      toast(
        !on
          ? 'Left as ' + (one ? 'it is' : 'they are') + '. To change one later: Edit, then "Add what the readings find".'
          : (d.reading ? 'Reading ' + n_of(d.reading, 'source') + ' now: the Running tasks panel shows it. ' : '') +
              'What is added is said in Activity.' +
              (d.busy && d.busy.length ? ' ' + words(d.busy) + ': being read already, it adds at its next reading.' : ''),
      );
    } catch (e) {
      setErr(errorText(e));
    }
    setBusy(false);
  };
  return (
    <section
      aria-labelledby="ra-t"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
        padding: '16px 18px',
        borderRadius: 14,
        border: '1px solid ' + ADMIN.amberLine,
        background: ADMIN.amberBg,
        color: ADMIN.amber,
      }}
    >
      <h2 id="ra-t" style={{ margin: 0, fontSize: 18 }}>
        {one ? names[0] + ' does not add what it finds' : 'These sources do not add what they find'}
      </h2>
      <p style={{ margin: 0, maxWidth: '80ch', overflowWrap: 'anywhere' }}>
        {words(names) +
          (one ? ' was' : ' were') +
          ' set before version 2.5a. Turn it on, and ' +
          (one ? 'its' : 'their') +
          ' readings add the clusters, nodes, CVMs, hosts, switches, subnets and VPCs that are not here yet.'}
      </p>
      <p style={{ margin: 0, maxWidth: '80ch' }}>The new subnets come in Network, where every user sees them. Nothing is changed and nothing is removed.</p>
      {row(
        10,
        btn(busy ? 'Starting…' : 'Turn it on and read now', () => send(true), { look: 'primary', off: busy }),
        btn('Leave ' + (one ? 'it as it is' : 'them as they are'), () => send(false), { off: busy }),
      )}
      {err ? (
        <p role="alert" style={{ margin: 0, color: ADMIN.red, fontWeight: 600 }}>
          {err}
        </p>
      ) : null}
    </section>
  );
}
