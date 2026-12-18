// 2.4a: reading a vCenter (itfactory/vcenter.py), as a Prism Central is read. In the component's form (Edit), for a vCenter: its
// address, a vault account that opens without approval (the vCenter role Read-only), read at each automatic scan or not; Save and
// read now, Read now, Stop reading; then Look for clusters, and Add the ticked clusters with their ESXi hosts. In Network, Port groups:
// every port group of every vCenter read, matched to Network by its VLAN. Admins only. Nothing is ever written to vCenter.
import React from 'react';
import { certLink } from './kit.js';

const h = React.createElement;
const C = { navy: '#101a3a', blue: '#2346e8', grey: '#55607f', red: '#9b1219', redBg: '#fde8e6', soft: '#eef1f8', line: '#dce1ee', amber: '#5c3b00', amberBg: '#fff1d6' };
const MONO = "'JetBrains Mono', Consolas, monospace";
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
const chip = (t, warn) =>
  h(
    'span',
    {
      style: {
        display: 'inline-flex',
        alignItems: 'center',
        minHeight: 24,
        padding: '0 9px',
        borderRadius: 999,
        fontSize: 13,
        fontWeight: 650,
        background: warn ? C.amberBg : C.soft,
        color: warn ? C.amber : C.navy,
        whiteSpace: 'nowrap',
      },
    },
    t,
  );
const speed = (mb) => (!mb ? '' : mb >= 1000 ? mb / 1000 + ' Gbit/s' : mb + ' Mbit/s');

function Clusters({ comp, call, act }) {
  const [res, setRes] = React.useState(null);
  const [pick, setPick] = React.useState([]);
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState('');
  const look = async () => {
    setBusy(true);
    setErr('');
    try {
      const d = await call('POST', '/api/components/' + comp.id + '/vcenter/clusters');
      setRes(d.clusters);
      setPick(d.clusters.filter((x) => ['new', 'changes'].includes(x.state) && !x.problem).map((x) => x.key));
    } catch (e) {
      setErr(e.message);
    }
    setBusy(false);
  };
  const add = async () => {
    setBusy(true);
    const r = await act('POST', '/api/components/' + comp.id + '/vcenter/clusters/add', { keys: pick });
    setBusy(false);
    if (r) {
      setRes(r.clusters);
      setPick([]);
    }
  };
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 12 } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 10 } },
      btn(busy ? 'Looking…' : 'Look for clusters', look, { disabled: busy }),
      res && pick.length ? btn('Add the ' + pick.length + ' ticked cluster' + (pick.length > 1 ? 's' : ''), add, { primary: true, disabled: busy }) : null,
    ),
    err ? h('p', { role: 'alert', style: { margin: 0, color: C.red } }, err) : null,
    res
      ? res.map((r) =>
          h(
            'section',
            { key: r.key, 'aria-label': r.name, style: { border: '1px solid ' + C.line, borderRadius: 14, padding: 14, display: 'flex', flexDirection: 'column', gap: 8 } },
            h(
              'div',
              { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
              ['new', 'changes'].includes(r.state) && !r.problem && !r.done
                ? h(
                    'label',
                    { style: { display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 650, fontSize: 17 } },
                    h('input', {
                      type: 'checkbox',
                      checked: pick.includes(r.key),
                      onChange: () => setPick(pick.includes(r.key) ? pick.filter((k) => k !== r.key) : pick.concat(r.key)),
                      style: { width: 20, height: 20 },
                    }),
                    r.name,
                  )
                : h('span', { style: { fontWeight: 650, fontSize: 17 } }, r.name),
              r.done
                ? chip(r.state === 'changes' ? 'Changed' : 'Added as ' + r.as)
                : r.state === 'changes'
                  ? chip('In Components: ' + r.as + ', hosts to add', true)
                  : r.state === 'there'
                    ? chip('In Components: ' + r.as)
                    : r.state === 'nutanix'
                      ? chip('Nutanix: from Prism Central')
                      : chip('New'),
              r.storage ? chip('Storage: ' + r.storage) : chip('Storage not read', true),
              chip((r.ha ? 'HA' : 'No HA') + ' · ' + (r.drs ? 'DRS' : 'no DRS')),
              chip(r.vms + ' VM' + (r.vms === 1 ? '' : 's')),
            ),
            r.problem ? h('p', { role: 'alert', style: { margin: 0, padding: '8px 10px', borderRadius: 10, background: C.redBg, color: C.red } }, r.problem) : null,
            (r.changes || []).map((n, i) => h('p', { key: 'c' + i, style: { margin: 0, fontWeight: 600 } }, n)),
            (r.notes || []).map((n, i) => h('p', { key: i, style: { margin: 0, color: C.amber } }, n)),
            h(
              'div',
              { style: { overflowX: 'auto' } },
              h(
                'table',
                { style: { width: '100%', minWidth: 720, borderCollapse: 'collapse', fontSize: 14 } },
                h(
                  'thead',
                  null,
                  h(
                    'tr',
                    null,
                    ['ESXi host', 'Version', 'Model', 'Management', 'Uplinks (CDP or LLDP)'].map((t) =>
                      h('th', { key: t, scope: 'col', style: { textAlign: 'left', padding: '6px 8px', color: C.grey, fontWeight: 500, borderBottom: '1px solid ' + C.line } }, t),
                    ),
                  ),
                ),
                h(
                  'tbody',
                  null,
                  r.hosts.map((x) =>
                    h(
                      'tr',
                      { key: x.name },
                      h('th', { scope: 'row', style: { textAlign: 'left', padding: 8, borderBottom: '1px solid ' + C.line } }, x.name, x.maint ? h('div', null, chip('Maintenance mode', true)) : null),
                      h('td', { style: { padding: 8, borderBottom: '1px solid ' + C.line } }, x.version || '–'),
                      h('td', { style: { padding: 8, borderBottom: '1px solid ' + C.line } }, x.model || '–'),
                      h('td', { style: { padding: 8, borderBottom: '1px solid ' + C.line, fontFamily: MONO } }, x.mgmt || '–'),
                      h(
                        'td',
                        { style: { padding: 8, borderBottom: '1px solid ' + C.line } },
                        x.uplinks.map((u) =>
                          h(
                            'div',
                            { key: u.dev },
                            h('span', { style: { fontFamily: MONO } }, u.dev),
                            ' ' + [speed(u.speed), u.sw ? u.sw + ' ' + u.port + ' (' + u.via + ')' : 'no neighbour'].filter(Boolean).join(' · '),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        )
      : h(
          'p',
          { style: { margin: 0, color: C.grey } },
          'Look for clusters lists what the last reading found, new or already in Components; the ones ticked are added with their ESXi hosts, or get the hosts they miss. Nothing is removed.',
        ),
  );
}

const byName = (comp) => 'https://' + ((comp.fqdns || [])[0] || (comp.ips || [])[0] || 'vcenter');
// draft: a vCenter that is not saved yet (2.5a, New component): the form only, sent by the page once the component exists
export function VcenterSetup({ comp, accounts, act, call, draft }) {
  const cfg = (comp.meta || {}).vc || {};
  const [f, setF] = React.useState({
    url: cfg.url || (draft ? '' : byName(comp)),
    acc: cfg.acc || '',
    env: cfg.env || '',
    on: cfg.on !== false,
    add: cfg.url ? !!cfg.add : true,
  });
  const [busy, setBusy] = React.useState(false);
  const [res, setRes] = React.useState(null);
  const accs = accounts.filter((a) => !a.approval && (a.has || []).length),
    a = accs.find((x) => x.id === f.acc);
  const url = f.url || (draft ? byName(comp) : '');
  React.useEffect(() => {
    if (draft) draft({ url: url.trim(), acc: f.acc, env: f.env, on: f.on, add: f.add });
  }, [url, f.acc, f.env, f.on, f.add]);
  const run = async (method, path, body) => {
    setBusy(true);
    const r = await act(method, path, body);
    setBusy(false);
    setRes(r);
  };
  return h(
    'section',
    { 'aria-labelledby': 'vc-t', style: { display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0, padding: 16, borderRadius: 14, background: '#f8f0ef' } },
    h('h2', { id: 'vc-t', style: { margin: 0, fontSize: 19, fontWeight: 650 } }, 'Read this vCenter'),
    h(
      'p',
      { style: { margin: 0, color: C.grey, maxWidth: '80ch' } },
      'Its clusters and their storage (Nutanix, vSAN, external or local), its ESXi hosts with their cards and the switch port each one reaches, its switches and port groups with their VLANs, and its VMs. Only reading: give the account the vCenter role Read-only, at the top of the inventory, propagated.',
    ),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' } },
      h(
        'label',
        { style: { display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, fontWeight: 500, flex: '1 1 240px', minWidth: 0, maxWidth: 360 } },
        'Address of vCenter',
        h('input', {
          value: url,
          placeholder: 'https://vcenter.emeagso2026.local',
          onChange: (e) => setF({ ...f, url: e.target.value }),
          style: input({ width: '100%', minWidth: 0, boxSizing: 'border-box', fontFamily: MONO }),
        }),
      ),
      h(
        'label',
        { style: { display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, fontWeight: 500, flex: '1 1 240px', minWidth: 0, maxWidth: 480 } },
        'Account of the vault',
        h(
          'select',
          {
            value: f.acc,
            onChange: (e) => {
              const x = accs.find((y) => y.id === e.target.value);
              setF({ ...f, acc: e.target.value, env: x ? x.has[0] : '' });
            },
            style: input({ width: '100%', minWidth: 0, boxSizing: 'border-box' }),
          },
          [h('option', { key: '', value: '' }, accs.length ? 'Choose an account' : 'No account without approval has a password')].concat(
            accs.map((x) => h('option', { key: x.id, value: x.id }, x.name + (x.desc ? ', ' + x.desc : ''))),
          ),
        ),
      ),
      a && a.has.length > 1
        ? h(
            'label',
            { style: { display: 'flex', flexDirection: 'column', gap: 4, fontSize: 14, fontWeight: 500 } },
            'Its password for',
            h(
              'select',
              { value: f.env, onChange: (e) => setF({ ...f, env: e.target.value }), style: input({ minWidth: 180 }) },
              a.has.map((e) => h('option', { key: e, value: e }, e || 'The same in every environment')),
            ),
          )
        : null,
      h(
        'label',
        { style: { display: 'flex', alignItems: 'center', gap: 8, minHeight: 44 } },
        h('input', { type: 'checkbox', checked: f.on, onChange: (e) => setF({ ...f, on: e.target.checked }), style: { width: 20, height: 20 } }),
        'Read again at each automatic scan',
      ),
    ),
    h(
      'label',
      { style: { display: 'flex', alignItems: 'flex-start', gap: 10 } },
      h('input', { type: 'checkbox', checked: f.add, onChange: (e) => setF({ ...f, add: e.target.checked }), style: { width: 20, height: 20, margin: '2px 0 0', flex: 'none' } }),
      h(
        'span',
        null,
        h('span', { style: { fontWeight: 600 } }, 'Add what the readings find'),
        h(
          'span',
          { style: { display: 'block', fontSize: 14, color: C.grey, maxWidth: '80ch' } },
          'At each reading: its new clusters with their ESXi hosts, the switches they are plugged into, and the subnets whose range it knows (every user sees them in Network); the other port groups keep the name of their VLAN. Nothing is changed or removed, and what you delete here is not added again.',
        ),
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
          btn('Save and read now', () => run('PUT', '/api/components/' + comp.id + '/vcenter', { url: f.url.trim(), acc: f.acc, env: f.env, on: f.on, add: f.add }), {
            primary: true,
            disabled: busy || !/^https:\/\//.test(f.url.trim()) || !f.acc,
          }),
          cfg.url ? btn('Read now', () => run('POST', '/api/components/' + comp.id + '/vcenter/read'), { disabled: busy }) : null,
          cfg.url ? btn('Stop reading', () => run('DELETE', '/api/components/' + comp.id + '/vcenter'), { disabled: busy }) : null,
        ),
    busy ? h('p', { role: 'status', style: { margin: 0, color: C.grey } }, 'Reading vCenter…') : null,
    res && res.ok === false ? h('p', { role: 'alert', style: { margin: 0, padding: '10px 12px', borderRadius: 10, background: C.redBg, color: C.red } }, res.error, certLink(res.error, f.url)) : null,
    res && res.ok
      ? h(
          'ul',
          { 'aria-label': 'What it found', style: { margin: 0, paddingLeft: 20 } },
          res.lines.map((l, i) => h('li', { key: i }, l)),
        )
      : null,
    !res && cfg.at
      ? h('p', { role: 'status', style: { margin: 0 } }, 'Last read ' + cfg.at.replace('T', ' ') + ': ' + (cfg.seen || '') + (cfg.took ? ' (' + cfg.took + ' s, ' + cfg.calls + ' calls)' : '') + '.')
      : null,
    !res && cfg.err ? h('p', { role: 'alert', style: { margin: 0, color: C.red } }, 'Last try: ' + cfg.err, certLink(cfg.err, cfg.url)) : null,
    cfg.url ? h(Clusters, { comp, call, act }) : null,
  );
}

export function PortGroupsView({ call }) {
  const [d, setD] = React.useState(null);
  const [q, setQ] = React.useState('');
  React.useEffect(() => {
    call('GET', '/api/vcenter/portgroups').then(setD, (e) => setD({ err: e.message }));
  }, []);
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading the port groups…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  if (!d.vcenters.length) return h('p', { style: { margin: 0, color: C.grey } }, 'No vCenter read yet. In Administration, Components, open a vCenter, Edit, Read this vCenter.');
  const ql = q.trim().toLowerCase();
  const rows = d.rows.filter((r) => !ql || (r.name + ' ' + r.sw + ' ' + r.how + ' ' + r.subnets.map((x) => x.cidr).join(' ')).toLowerCase().includes(ql));
  const missing = d.rows.filter((r) => r.missing).length;
  const cell = { padding: 10, borderBottom: '1px solid ' + C.line, verticalAlign: 'top', textAlign: 'left' };
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 14 } },
    h(
      'p',
      { style: { margin: 0, color: C.grey, maxWidth: '80ch' } },
      'Every port group of ' +
        d.vcenters.map((v) => v.name).join(', ') +
        ', matched to Network by its VLAN. ' +
        (missing ? missing + ' port group' + (missing > 1 ? 's carry VLANs' : ' carries a VLAN') + ' that Network does not have.' : 'Every VLAN is in Network.'),
    ),
    d.vcenters.filter((v) => v.wsErr).map((v) => h('p', { key: v.id, role: 'alert', style: { margin: 0, color: C.amber } }, v.name + ': ' + v.wsErr)),
    h('input', {
      type: 'search',
      value: q,
      onChange: (e) => setQ(e.target.value),
      'aria-label': 'Find a port group, a switch, a VLAN or a subnet',
      placeholder: 'Port group, switch, VLAN or subnet',
      style: input({ maxWidth: 420, background: C.soft, border: '1px solid transparent' }),
    }),
    h(
      'div',
      { style: { overflowX: 'auto' } },
      h(
        'table',
        { style: { width: '100%', minWidth: 860, borderCollapse: 'collapse' } },
        h(
          'thead',
          null,
          h(
            'tr',
            null,
            [
              ['Port group', '22%'],
              ['Switch', '20%'],
              ['VLAN', '16%'],
              ['Subnet in Network', '24%'],
              ['Hosts', '8%'],
              ['vCenter', '10%'],
            ].map(([t, w]) =>
              h('th', { key: t, scope: 'col', style: { width: w, padding: '8px 10px', textAlign: 'left', fontWeight: 500, fontSize: 14, color: C.grey, borderBottom: '1px solid ' + C.line } }, t),
            ),
          ),
        ),
        h(
          'tbody',
          null,
          rows.map((r, i) =>
            h(
              'tr',
              { key: i },
              h('th', { scope: 'row', style: { ...cell, fontWeight: 600 } }, r.name),
              h('td', { style: cell }, r.sw, h('div', { style: { color: C.grey, fontSize: 13 } }, r.kind === 'distributed' ? 'Distributed switch' : 'Standard switch')),
              h('td', { style: { ...cell, fontFamily: MONO } }, r.how),
              h(
                'td',
                { style: cell },
                r.subnets.length ? r.subnets.map((x) => h('div', { key: x.id }, x.name + ' · ', h('span', { style: { fontFamily: MONO } }, x.cidr))) : r.missing ? chip('Not in Network', true) : '–',
              ),
              h('td', { style: cell }, String(r.hosts)),
              h('td', { style: cell }, r.vc),
            ),
          ),
        ),
      ),
    ),
  );
}
