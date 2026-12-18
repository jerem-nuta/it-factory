// 2.3c: NDB read into the map and the subnets. The form of an NDB server in the component's page (Edit): its address, a vault
// account that may read it (read only, no approval), read again at each automatic scan or not; Save and read now, Read now.
import React from 'react';

const h = React.createElement;
const C = { navy: '#101a3a', blue: '#2346e8', grey: '#55607f', red: '#9b1219', soft: '#eef1f8', line: '#dce1ee' };
const input = (o) => ({ minHeight: 44, padding: '0 12px', borderRadius: 10, border: '1px solid #8a94b3', font: 'inherit', background: '#fff', color: C.navy, ...o });
const btn = (label, onClick, o = {}) =>
  h(
    'button',
    {
      type: 'button',
      onClick,
      disabled: o.disabled,
      style: {
        minHeight: 44,
        padding: '0 18px',
        borderRadius: 12,
        border: o.primary ? 0 : '1px solid ' + C.blue,
        background: o.primary ? C.blue : '#fff',
        color: o.primary ? '#fff' : C.blue,
        fontWeight: 600,
        font: 'inherit',
        cursor: 'pointer',
        opacity: o.disabled ? 0.5 : 1,
      },
    },
    label,
  );

// draft: an NDB server that is not saved yet (2.5a, New component)
export function NdbSetup({ comp, accounts, act, draft }) {
  const cfg = (comp.meta || {}).ndb || {};
  const [f, setF] = React.useState({ url: cfg.url || '', acc: cfg.acc || '', on: cfg.on !== false });
  const [busy, setBusy] = React.useState(false);
  const [res, setRes] = React.useState(null);
  const accs = accounts.filter((a) => !a.approval && (a.has || []).length);
  const at = (comp.fqdns || [])[0] || (comp.ips || [])[0],
    url = f.url || (draft && at ? 'https://' + at : '');
  React.useEffect(() => {
    if (draft) draft({ url: url.trim(), acc: f.acc, on: f.on });
  }, [url, f.acc, f.on]);
  const run = async (method, path, body) => {
    setBusy(true);
    const r = await act(method, path, body);
    setBusy(false);
    setRes(r);
  };
  return h(
    'section',
    { 'aria-labelledby': 'ndb-t', style: { display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 } },
    h('h2', { id: 'ndb-t', style: { margin: 0, fontSize: 19, fontWeight: 650 } }, 'NDB (Nutanix Database Service)'),
    h(
      'p',
      { style: { margin: 0, color: C.grey, maxWidth: '80ch' } },
      'IT Factory reads its databases, DB servers, time machines and networks with a read-only account (GET only). They show on the map, on the pages of the DB server VMs and of the subnets, and its IP pools count as used.',
    ),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' } },
      h(
        'label',
        { style: { display: 'flex', flexDirection: 'column', gap: 4, color: C.grey, fontSize: 14 } },
        'Address of NDB',
        h('input', { value: url, placeholder: 'https://ndb.emeagso2026.local', onChange: (e) => setF({ ...f, url: e.target.value }), style: input({ width: 320 }) }),
      ),
      h(
        'label',
        { style: { display: 'flex', flexDirection: 'column', gap: 4, color: C.grey, fontSize: 14 } },
        'Read-only account',
        h(
          'select',
          { value: f.acc, onChange: (e) => setF({ ...f, acc: e.target.value }), style: input({ minWidth: 240 }) },
          [h('option', { key: '', value: '' }, accs.length ? 'Choose an account' : 'No account without approval')].concat(accs.map((a) => h('option', { key: a.id, value: a.id }, a.name))),
        ),
      ),
      h(
        'label',
        { style: { display: 'flex', alignItems: 'center', gap: 8, minHeight: 44 } },
        h('input', { type: 'checkbox', checked: f.on, onChange: (e) => setF({ ...f, on: e.target.checked }) }),
        'Read at each automatic scan',
      ),
    ),
    draft
      ? h(
          'p',
          { style: { margin: 0, fontWeight: 600 } },
          f.acc ? 'It is read when you press Save component.' : 'Choose an account, and it is read when you press Save component. Or leave it, and come back here later.',
        )
      : h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 10 } },
          btn('Save and read now', () => run('PUT', '/api/components/' + comp.id + '/ndb', { url: f.url.trim(), acc: f.acc, on: f.on }), {
            primary: true,
            disabled: busy || !/^https:\/\//.test(f.url.trim()) || !f.acc,
          }),
          cfg.url ? btn('Read now', () => run('POST', '/api/components/' + comp.id + '/ndb/read'), { disabled: busy }) : null,
          cfg.url ? btn('Stop reading NDB', () => run('DELETE', '/api/components/' + comp.id + '/ndb'), { disabled: busy }) : null,
        ),
    busy ? h('p', { role: 'status', style: { margin: 0, color: C.grey } }, 'Reading NDB…') : null,
    res && res.error ? h('p', { role: 'alert', style: { margin: 0, color: C.red } }, res.error) : null,
    cfg.at ? h('p', { style: { margin: 0, color: cfg.err ? C.red : C.grey } }, cfg.err ? 'Last try: ' + cfg.err : 'Last read: ' + (cfg.seen || 'nothing')) : null,
  );
}
