// 2.5f: Maintenance, Deployment and recovery, the failover drill: the server whose database takes changes is stopped on purpose, as if its VM
// were lost, and the other one takes over. The server measures how long, and whether a change was lost (scripts/ha.sh drill).
import React from 'react';

const C = { ink: '#10201f', grey: '#4f6563', line: '#d5e4e2', okBg: '#e6f6ee', ok: '#07452f', amberBg: '#fff1d6', amber: '#5c3b00', red: '#9b1219' };

export function DrillCard({ v, busy, start }: { v: any; busy: boolean; start: any }) {
  const [typed, setTyped] = React.useState('');
  const follows = v.servers.filter((x: any) => !x.alone && ['replica', 'sync', 'primary'].includes(x.role));
  if (v.scenario === 4 || follows.length < 2) return null;
  const pri = follows.find((x: any) => x.role === 'primary') || follows[0],
    d = v.drill && v.drill.at ? v.drill : null,
    good = d && d.gone === 0 && !d.note;
  const off = busy || typed.trim().toLowerCase() !== 'drill';
  return (
    <section
      aria-label="Failover drill"
      style={{
        flex: '1 1 100%',
        boxSizing: 'border-box',
        display: 'flex',
        flexDirection: 'column',
        gap: 14,
        padding: 22,
        border: '1px solid ' + C.line,
        borderRadius: 16,
        background: '#fff',
      }}
    >
      <h2 style={{ margin: 0, fontSize: 20 }}>Failover drill</h2>
      <p style={{ margin: 0 }}>
        {pri.name +
          ' stops at once, as if its VM were lost, and ' +
          (v.scenario === 3 ? 'another server' : 'the other server') +
          ' takes over. IT Factory does not answer for about half a minute, then everyone goes on where they were. The drill says how long it took, and whether a change was lost. Then ' +
          pri.name +
          ' comes back as a replica.'}
      </p>
      {d ? (
        <p style={{ margin: 0, padding: '12px 16px', borderRadius: 12, background: good ? C.okBg : C.amberBg, color: good ? C.ok : C.amber }}>
          <strong>{'Last drill, ' + new Date(d.at).toLocaleString([], { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) + ': '}</strong>
          {d.words}
        </p>
      ) : (
        <p style={{ margin: 0, color: C.grey }}>No drill yet. Do one at a quiet time, then once or twice a year.</p>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!off) start(typed, () => setTyped(''));
        }}
        style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}
      >
        <input
          aria-label="Type drill to confirm"
          placeholder="Type drill"
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          autoComplete="off"
          style={{
            minHeight: 46,
            width: 180,
            boxSizing: 'border-box',
            padding: '0 14px',
            font: 'inherit',
            color: C.ink,
            background: '#fff',
            border: '1px solid #7c9a97',
            borderRadius: 12,
          }}
        />
        <button
          type="submit"
          disabled={off}
          style={{
            minHeight: 46,
            padding: '0 20px',
            borderRadius: 12,
            border: 0,
            background: C.red,
            color: '#fff',
            font: 'inherit',
            fontWeight: 600,
            cursor: off ? 'default' : 'pointer',
            opacity: off ? 0.55 : 1,
          }}
        >
          {'Stop ' + pri.name + ' now'}
        </button>
      </form>
    </section>
  );
}
