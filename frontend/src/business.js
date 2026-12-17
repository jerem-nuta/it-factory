// 2.3c: the Business view (Jerem, 16 December 13:55): the applications and projects, read-only, and Ask for a new business use case,
// which an admin approves in Approvals before it becomes a project. For the members of a group with the Business right.
import React from 'react';

const h = React.createElement;
const C = { navy: '#101a3a', blue: '#5b21b6', line: '#e4def2', soft: '#f3effb', grey: '#5a5470', red: '#9b1219', green: '#14532d', greenBg: '#dff3e4', amber: '#7a4d00', amberBg: '#fff4d6' };
const pill = (ok, t) =>
  h(
    'span',
    {
      style: {
        display: 'inline-flex',
        minHeight: 26,
        alignItems: 'center',
        padding: '0 10px',
        borderRadius: 999,
        fontSize: 13,
        fontWeight: 650,
        color: ok ? C.green : C.amber,
        background: ok ? C.greenBg : C.amberBg,
      },
    },
    t,
  );
const input = (o) => ({ minHeight: 44, padding: '0 12px', borderRadius: 10, border: '1px solid #8f86ad', font: 'inherit', background: '#fff', color: C.navy, ...o });
const field = (label, el) => h('label', { style: { display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, color: C.grey, minWidth: 0 } }, label, el);
const DR = { all: [true, 'Starts on the other site'], some: [false, 'Partly on the other site'], none: [false, 'Does not start on the other site'] };
const ST = { wait: 'Waiting for an admin', approved: 'Approved: now a project', refused: 'Refused', cancelled: 'Cancelled' };

export function BusinessView({ call, toast, envs }) {
  const [d, setD] = React.useState(null);
  const [tab, setTab] = React.useState('apps');
  const [f, setF] = React.useState({ what: '', who: '', rto: '4 hours', rpo: '1 hour', envs: ['Production'], needed: '', why: '' });
  const [q, setQ] = React.useState('');
  React.useEffect(() => {
    call('GET', '/api/business').then(setD, (e) => setD({ err: e.message }));
  }, []);
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading the applications…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  const send = async () => {
    try {
      const r = await call('POST', '/api/business/requests', f);
      setD(r.business);
      setTab('mine');
      toast('Sent. An admin looks at it; you see the answer here.');
    } catch (e) {
      toast(e.message);
    }
  };
  const apps = d.apps.filter((a) => !q || (a.name + ' ' + a.what + ' ' + a.owner.join(' ')).toLowerCase().includes(q.toLowerCase()));
  const tabs = [
    ['apps', 'Applications (' + d.apps.length + ')'],
    ['projects', 'Projects (' + d.projects.length + ')'],
    ['ask', 'Ask for a new business use case'],
    ['mine', 'My use cases (' + d.asks.length + ')'],
  ];
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 18, color: C.navy } },
    h(
      'div',
      { role: 'tablist', 'aria-label': 'Business view', style: { display: 'flex', flexWrap: 'wrap', gap: 4, padding: 4, borderRadius: 14, background: C.soft, alignSelf: 'flex-start' } },
      tabs.map(([id, n]) =>
        h(
          'button',
          {
            key: id,
            type: 'button',
            role: 'tab',
            'aria-selected': tab === id,
            onClick: () => setTab(id),
            style: {
              minHeight: 44,
              padding: '0 16px',
              border: 0,
              borderRadius: 10,
              background: tab === id ? '#fff' : 'transparent',
              color: C.navy,
              fontWeight: tab === id ? 650 : 500,
              font: 'inherit',
              cursor: 'pointer',
            },
          },
          n,
        ),
      ),
    ),
    tab === 'apps'
      ? h(
          'div',
          { style: { display: 'flex', flexDirection: 'column', gap: 12 } },
          h('input', {
            type: 'search',
            value: q,
            onChange: (e) => setQ(e.target.value),
            placeholder: 'Find an application, its purpose or its owner',
            'aria-label': 'Find an application',
            style: input({ maxWidth: 480 }),
          }),
          h(
            'div',
            { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 14 } },
            apps.map((a) =>
              h(
                'section',
                { key: a.name, 'aria-label': a.name, style: { border: '1px solid ' + C.line, borderRadius: 16, padding: 16, display: 'flex', flexDirection: 'column', gap: 8 } },
                h('h2', { style: { margin: 0, fontSize: 19 } }, a.name),
                a.what ? h('p', { style: { margin: 0 } }, a.what) : null,
                h(
                  'dl',
                  { style: { margin: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '4px 12px', fontSize: 15 } },
                  [
                    ['Owner', a.owner.join(', ') || 'not known'],
                    ['Runs on', a.where.join(', ') || '–'],
                    ['Size', a.vms + ' VM' + (a.vms === 1 ? '' : 's') + (a.env.length ? ', ' + a.env.join(', ') : '')],
                    ['Databases', a.dbs.join(', ') || 'none known'],
                    ['Last test', a.test || 'not read yet'],
                  ].flatMap(([k, v]) => [h('dt', { key: k, style: { color: C.grey } }, k), h('dd', { key: k + 'v', style: { margin: 0 } }, v)]),
                ),
                h('div', null, pill(...DR[a.dr]), a.plans.length ? h('span', { style: { color: C.grey, fontSize: 14, marginLeft: 8 } }, a.plans.join(', ')) : null),
              ),
            ),
          ),
          !apps.length ? h('p', { style: { margin: 0, color: C.grey } }, 'No application matches.') : null,
        )
      : null,
    tab === 'projects'
      ? h(
          'ul',
          { style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 } },
          d.projects.map((p, i) =>
            h(
              'li',
              { key: i, style: { border: '1px solid ' + C.line, borderRadius: 14, padding: 14 } },
              h('strong', null, p.title),
              p.critical ? pill(false, 'Critical') : null,
              h('div', { style: { color: C.grey, fontSize: 14 } }, 'Due ' + p.due + ' · ' + { todo: 'To do', doing: 'In progress', wait: 'Waiting', done: 'Done' }[p.status]),
              p.why ? h('p', { style: { margin: '6px 0 0' } }, p.why) : null,
            ),
          ),
          !d.projects.length ? h('li', { style: { color: C.grey } }, 'No project yet.') : null,
        )
      : null,
    tab === 'ask'
      ? h(
          'section',
          { 'aria-label': 'Ask for a new business use case', style: { display: 'flex', flexDirection: 'column', gap: 14, maxWidth: 760 } },
          field('What it is for', h('input', { value: f.what, maxLength: 80, onChange: (e) => setF({ ...f, what: e.target.value }), style: input() })),
          field(
            'Who uses it',
            h('input', { value: f.who, maxLength: 300, placeholder: 'A team, a department, customers, how many people', onChange: (e) => setF({ ...f, who: e.target.value }), style: input() }),
          ),
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 14 } },
            field(
              'How long it may stop',
              h(
                'select',
                { value: f.rto, onChange: (e) => setF({ ...f, rto: e.target.value }), style: input({ minWidth: 200 }) },
                d.rto.map((x) => h('option', { key: x, value: x }, x)),
              ),
            ),
            field(
              'How much recent work may be lost',
              h(
                'select',
                { value: f.rpo, onChange: (e) => setF({ ...f, rpo: e.target.value }), style: input({ minWidth: 200 }) },
                d.rpo.map((x) => h('option', { key: x, value: x }, x)),
              ),
            ),
            field('Needed by', h('input', { type: 'date', value: f.needed, onChange: (e) => setF({ ...f, needed: e.target.value }), style: input() })),
          ),
          h(
            'fieldset',
            { style: { border: 0, margin: 0, padding: 0, display: 'flex', flexWrap: 'wrap', gap: 14 } },
            h('legend', { style: { color: C.grey, fontSize: 14, marginBottom: 6 } }, 'Environments'),
            (envs || ['Production', 'Test', 'Development']).map((x) =>
              h(
                'label',
                { key: x, style: { display: 'flex', alignItems: 'center', gap: 6 } },
                h('input', { type: 'checkbox', checked: f.envs.includes(x), onChange: (e) => setF({ ...f, envs: e.target.checked ? f.envs.concat(x) : f.envs.filter((y) => y !== x) }) }),
                x,
              ),
            ),
          ),
          field(
            'Why, for the business: what it brings, what it costs not to have it',
            h('textarea', { rows: 4, value: f.why, maxLength: 300, onChange: (e) => setF({ ...f, why: e.target.value }), style: { ...input({ padding: 10 }), minHeight: 110 } }),
          ),
          h(
            'div',
            null,
            h(
              'button',
              {
                type: 'button',
                onClick: send,
                style: { minHeight: 46, padding: '0 22px', borderRadius: 12, border: 0, background: C.blue, color: '#fff', fontWeight: 650, font: 'inherit', cursor: 'pointer' },
              },
              'Send for approval',
            ),
          ),
          h('p', { style: { margin: 0, color: C.grey } }, 'An admin looks at it in Approvals; once approved, it becomes a project and IT plans its environments, its copies and its recovery.'),
        )
      : null,
    tab === 'mine'
      ? h(
          'ul',
          { style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 } },
          d.asks.map((a) =>
            h(
              'li',
              { key: a.id, style: { border: '1px solid ' + C.line, borderRadius: 14, padding: 14, display: 'flex', flexDirection: 'column', gap: 6 } },
              h('div', null, h('strong', null, a.title), ' ', pill(a.status === 'approved', ST[a.status] || a.status)),
              h('span', { style: { color: C.grey, fontSize: 14 } }, 'For ' + a.use.who + ' · may stop ' + a.use.rto + ' · may lose ' + a.use.rpo.toLowerCase() + ' · needed by ' + a.use.needed),
              a.note ? h('span', null, 'Answer: ' + a.note) : null,
            ),
          ),
          !d.asks.length ? h('li', { style: { color: C.grey } }, 'No use case asked yet.') : null,
        )
      : null,
  );
}
