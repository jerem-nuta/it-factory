// 2.4c: Administration, Clouds (admins), My clouds (everyone), kubeconfigs in My secrets, and the cloud accounts of a site on the map,
// as screens 14 to 16 of the 2.4 sample. Typed and kept: IT Factory calls no cloud API in 2.4c, and never uses a person's kubeconfig.
import React from 'react';
import { Values, COMMAS } from './values.js';

const h = React.createElement;
const C = {
  ink: '#10201f',
  grey: '#55607f',
  line: '#dce1ee',
  soft: '#eef1f8',
  btn: '#2346e8',
  amberBg: '#fff1d6',
  amber: '#5c3b00',
  okBg: '#e6f6ee',
  ok: '#07452f',
  red: '#9b1219',
  tealBg: '#e3f1ef',
  teal: '#0f3d3b',
};
const MONO = "'JetBrains Mono', Consolas, monospace";
const card = (label, ...kids) =>
  h('section', { 'aria-label': label, style: { display: 'flex', flexDirection: 'column', gap: 14, padding: 22, border: '1px solid ' + C.line, borderRadius: 16, background: '#fff' } }, ...kids);
const h2 = (t) => h('h2', { style: { margin: 0, fontSize: 20 } }, t);
const muted = (t) => h('p', { style: { margin: 0, fontSize: 15, color: C.grey, maxWidth: '90ch' } }, t);
const chip = (t, kind) => {
  const k = { ok: [C.okBg, C.ok], warn: [C.amberBg, C.amber], grey: ['#eef0f4', '#3d4459'], info: ['#e3e9ff', '#10237a'], teal: [C.tealBg, C.teal] }[kind || 'grey'];
  return h(
    'span',
    {
      style: { display: 'inline-flex', alignItems: 'center', minHeight: 26, padding: '0 10px', borderRadius: 999, fontSize: 14, fontWeight: 600, background: k[0], color: k[1], whiteSpace: 'nowrap' },
    },
    t,
  );
};
const btn = (t, f, main, off) =>
  h(
    'button',
    {
      type: 'button',
      onClick: f,
      disabled: !!off,
      style: {
        minHeight: 44,
        padding: '0 18px',
        borderRadius: 12,
        border: main ? 0 : '1px solid #c9d1e4',
        background: main ? C.btn : '#fff',
        color: main ? '#fff' : C.ink,
        font: 'inherit',
        fontWeight: 600,
        cursor: 'pointer',
      },
    },
    t,
  );
const field = { minHeight: 46, boxSizing: 'border-box', padding: '0 14px', font: 'inherit', color: C.ink, background: '#fff', border: '1px solid #8a94b3', borderRadius: 12, width: '100%' };
const label = (text, el, hint) =>
  h(
    'label',
    { style: { display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 240px', fontWeight: 600, minWidth: 0 } },
    text,
    el,
    hint ? h('span', { style: { fontSize: 14, color: C.grey, fontWeight: 400 } }, hint) : null,
  );
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const hm = (t) => String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0');
// as Security writes them: Today 19:00, Yesterday 08:12, 16 Dec 10:12; a date: 6 Jan 2027
const when = (iso) => {
  const t = new Date(iso || '');
  if (!iso || isNaN(t)) return '';
  const now = new Date(),
    y = new Date(now.getTime() - 86400000);
  if (t.toDateString() === now.toDateString()) return 'Today ' + hm(t);
  if (t.toDateString() === y.toDateString()) return 'Yesterday ' + hm(t);
  return t.getDate() + ' ' + MONTHS[t.getMonth()] + ' ' + hm(t);
};
const day = (iso) => {
  const t = new Date(iso || '');
  return !iso || isNaN(t) ? '' : t.getDate() + ' ' + MONTHS[t.getMonth()] + ' ' + t.getFullYear();
};
const NAMES = { aws: 'AWS', azure: 'Microsoft Azure', gcp: 'Google Cloud', ovh: 'OVHcloud', scaleway: 'Scaleway', nc2: 'Nutanix NC2' };
const pname = (d, id) => ((d.providers || []).find((p) => p.id === id) || { name: NAMES[id] || id }).name;
const ids = (x, short) =>
  Object.entries(x || {})
    .map(([k, v]) => (k === 'account' ? '' : k + ' ') + (short && v.length > 16 ? v.slice(0, 4) + '…' + v.slice(-4) : v))
    .join(' · ');
const SEEN = { all: 'everyone', team: 'its team', admins: 'admins only', me: 'only me' };
const table = (cols, rows, keyOf) =>
  h(
    'div',
    { style: { overflowX: 'auto' } },
    h(
      'table',
      { style: { width: '100%', borderCollapse: 'collapse', fontSize: 15, minWidth: 760 } },
      h(
        'thead',
        null,
        h(
          'tr',
          { style: { textAlign: 'left', color: C.grey } },
          cols.map(([t]) => h('th', { key: t, style: { padding: '10px', fontWeight: 600, borderBottom: '1px solid ' + C.line } }, t)),
        ),
      ),
      h(
        'tbody',
        null,
        rows.map((r) =>
          h(
            'tr',
            { key: keyOf(r), style: { borderBottom: '1px solid #eef1f6', verticalAlign: 'top' } },
            cols.map(([t, f]) => h('td', { key: t, style: { padding: '10px' } }, f(r))),
          ),
        ),
      ),
    ),
  );

function AccountForm({ d, x, mine, save, cancel }) {
  const [f, setF] = React.useState(() => ({
    provider: (x && x.provider) || (d.providers.find((p) => p.on !== false) || {}).id || 'aws',
    name: (x && x.name) || '',
    account: (x && (x.ids.account || '')) || '',
    tenant: (x && (x.ids.tenant || '')) || '',
    subscription: (x && (x.ids.subscription || '')) || '',
    project: (x && (x.ids.project || '')) || '',
    regions: ((x && x.regions) || []).join(', '),
    envs: (x && x.envs) || [],
    team: (x && x.team) || '',
    seen: (x && x.seen) || 'all',
    console: (x && x.console) || '',
    vault: ((x && x.vault) || []).map((v) => v.id),
    secrets: (x && x.secrets) || [],
    place: (x && x.place) || '',
    purpose: (x && x.purpose) || '',
  }));
  const [err, setErr] = React.useState('');
  const up = (o) => setF({ ...f, ...o });
  const azure = f.provider === 'azure',
    gcp = f.provider === 'gcp' || f.provider === 'ovh' || f.provider === 'scaleway';
  const go = async () => {
    setErr('');
    const ids_ = azure ? { tenant: f.tenant, subscription: f.subscription } : gcp ? { project: f.project } : { account: f.account };
    try {
      await save({
        provider: f.provider,
        name: f.name,
        ids: ids_,
        regions: f.regions
          .split(',')
          .map((r) => r.trim())
          .filter(Boolean),
        envs: f.envs,
        team: f.team,
        seen: f.seen,
        console: f.console,
        vault: f.vault,
        secrets: f.secrets,
        place: f.place,
        purpose: f.purpose,
      });
    } catch (e) {
      setErr(e.message);
    }
  };
  const sel = (value, on, opts) =>
    h(
      'select',
      { value, onChange: (e) => on(e.target.value), style: { ...field, padding: '0 12px' } },
      opts.map(([v, t, off]) => h('option', { key: v, value: v, disabled: !!off }, t)),
    );
  const multi = (values, on, opts, labelText) =>
    h(
      'fieldset',
      { style: { border: '1px solid ' + C.line, borderRadius: 12, padding: '8px 12px', margin: 0, flex: '1 1 260px', minWidth: 0 } },
      h('legend', { style: { fontWeight: 600, padding: '0 4px' } }, labelText),
      opts.length
        ? opts.map(([v, t]) =>
            h(
              'label',
              { key: v, style: { display: 'flex', alignItems: 'center', gap: 8, minHeight: 32 } },
              h('input', { type: 'checkbox', checked: values.includes(v), onChange: (e) => on(e.target.checked ? values.concat([v]) : values.filter((y) => y !== v)) }),
              t,
            ),
          )
        : h('span', { style: { color: C.grey, fontSize: 14 } }, 'None yet'),
    );
  return card(
    x ? 'Change ' + x.name : 'Add a cloud account',
    h2(x ? 'Change ' + x.name : 'Add a cloud account'),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
      label(
        'Provider',
        sel(
          f.provider,
          (v) => up({ provider: v }),
          d.providers.map((p) => [p.id, p.name + (p.on === false ? ' (turned off by the admins)' : ''), mine && p.on === false]),
        ),
      ),
      label('Name', h('input', { type: 'text', value: f.name, placeholder: mine ? 'carol-gpu-tests' : 'aws-prod', onChange: (e) => up({ name: e.target.value.slice(0, 80) }), style: field })),
      azure
        ? [
            label('Tenant', h('input', { key: 't', type: 'text', value: f.tenant, onChange: (e) => up({ tenant: e.target.value }), style: { ...field, fontFamily: MONO } })),
            label('Subscription', h('input', { key: 's', type: 'text', value: f.subscription, onChange: (e) => up({ subscription: e.target.value }), style: { ...field, fontFamily: MONO } })),
          ]
        : gcp
          ? label('Project', h('input', { type: 'text', value: f.project, onChange: (e) => up({ project: e.target.value }), style: { ...field, fontFamily: MONO } }))
          : label('Account id', h('input', { type: 'text', value: f.account, placeholder: '123456789012', onChange: (e) => up({ account: e.target.value }), style: { ...field, fontFamily: MONO } })),
    ),
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
      h(
        'div',
        { style: { display: 'flex', flexDirection: 'column', gap: 6, flex: '1 1 240px', minWidth: 0 } },
        h('label', { htmlFor: 'cl-reg', style: { fontWeight: 600 } }, 'Regions'),
        h(Values, {
          id: 'cl-reg',
          one: 'Region',
          many: 'Regions',
          add: 'Add a region',
          list: f.regions.split(','),
          onList: (l) => up({ regions: l.join(', ') }),
          cut: COMMAS,
          look: 'user',
          plain: true,
          width: 160,
          ph: azure ? 'westeurope' : gcp ? 'europe-west9' : 'eu-west-3',
        }),
      ),
      label('What it is for', h('input', { type: 'text', value: f.purpose, onChange: (e) => up({ purpose: e.target.value.slice(0, 200) }), style: field })),
      mine
        ? multi(
            f.secrets,
            (v) => up({ secrets: v }),
            (d.keys || []).map((k) => [k.id, k.name + ' (' + k.type + ')']),
            'Keys, in My secrets',
          )
        : label(
            'Console',
            h('input', { type: 'text', value: f.console, placeholder: 'https://…', onChange: (e) => up({ console: e.target.value }), style: field }),
            'A link for people: IT Factory calls nothing',
          ),
    ),
    mine
      ? null
      : h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
          multi(
            f.envs,
            (v) => up({ envs: v }),
            (d.envNames || []).map((e) => [e, e]),
            'Environments',
          ),
          label(
            'Owner team',
            sel(f.team, (v) => up({ team: v }), [['', 'No team']].concat(d.teams.map((t) => [t.id, t.name]))),
          ),
          label(
            'Who sees it',
            sel(f.seen, (v) => up({ seen: v }), [
              ['all', 'Everyone'],
              ['team', 'Its team'],
              ['admins', 'Admins only'],
            ]),
          ),
          label(
            'On the map',
            sel(f.place, (v) => up({ place: v }), [['', 'Not on the map']].concat(d.places.map((p) => [p.id, p.name + (p.region ? ', in ' + p.region : '') + (p.cloud ? ' (cloud site)' : '')]))),
            'A site of Places and links, a cloud site in its region',
          ),
          multi(
            f.vault,
            (v) => up({ vault: v }),
            d.vault.map((a) => [a.id, a.name]),
            'Vault accounts that hold its keys',
          ),
        ),
    muted(
      mine
        ? 'Keys stay sealed in My secrets and are used only for your own readings, from 2.6. In 2.4c IT Factory calls no cloud API.'
        : 'Typed and kept: IT Factory calls no cloud API in 2.4c. Reading AWS, Azure and Google Cloud comes in 2.6.',
    ),
    err ? h('p', { role: 'alert', style: { margin: 0, color: C.red, fontWeight: 600 } }, err) : null,
    h('div', { style: { display: 'flex', gap: 12 } }, btn(x ? 'Save' : 'Add it', go, true), btn('Cancel', cancel)),
  );
}

// ---------- Administration, Clouds

export function CloudsView({ call, toast, envNames }) {
  const [d, setD] = React.useState(null);
  const [edit, setEdit] = React.useState(null);
  const [pick, setPick] = React.useState('');
  const [add, setAdd] = React.useState('');
  const load = () => call('GET', '/api/clouds').then(setD, (e) => setD({ err: e.message }));
  React.useEffect(() => {
    load();
  }, []);
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading the clouds…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  const dd = { ...d, envNames };
  const counts = (p) => d.accounts.filter((a) => a.provider === p.id).length;
  const flip = async (p) => {
    try {
      setD(await call('PUT', '/api/clouds/providers', { on: { [p.id]: !p.on } }));
    } catch (e) {
      toast(e.message);
    }
  };
  const save = (x) => async (body) => {
    setD(await call(x ? 'PUT' : 'POST', '/api/clouds/accounts' + (x ? '/' + x.id : ''), body));
    setEdit(null);
    toast(x ? 'Saved.' : 'Added.');
  };
  const one = d.accounts.find((a) => a.id === pick);
  const asked = d.personal.filter((x) => x.state === 'asked');
  const linkSubnet = async (id, on) => {
    try {
      setD(await call('PUT', '/api/clouds/accounts/' + one.id + '/subnets', { subnet: id, on }));
    } catch (e) {
      toast(e.message);
    }
  };
  const answer = async (x, how) => {
    try {
      setD(await call('POST', '/api/clouds/accounts/' + x.id + '/' + how));
      toast(how === 'approve' ? 'It is a company cloud now, seen by admins only until you set it.' : "It stays its owner's own.");
    } catch (e) {
      toast(e.message);
    }
  };
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 20, color: C.ink } },
    h(
      'div',
      null,
      btn('Add a cloud account', () => setEdit({}), true),
    ),
    edit ? h(AccountForm, { d: dd, x: edit.id ? edit : null, mine: false, save: save(edit.id ? edit : null), cancel: () => setEdit(null) }) : null,
    card(
      'Providers',
      h2('Providers'),
      h(
        'div',
        { role: 'list', 'aria-label': 'Providers', style: { display: 'flex', flexWrap: 'wrap', gap: 12 } },
        d.providers.map((p) =>
          h(
            'div',
            {
              key: p.id,
              role: 'listitem',
              style: {
                flex: '1 1 128px',
                boxSizing: 'border-box',
                padding: 14,
                borderRadius: 14,
                border: '1px solid ' + C.line,
                display: 'flex',
                flexDirection: 'column',
                gap: 6,
                background: p.on ? '#fff' : C.soft,
              },
            },
            h('b', { style: { fontSize: 15 } }, p.name),
            h(
              'label',
              { style: { display: 'flex', alignItems: 'center', gap: 8, fontSize: 14 } },
              h('input', { type: 'checkbox', role: 'switch', checked: !!p.on, onChange: () => flip(p), 'aria-label': p.name + ' used by the company' }),
              p.on ? 'Used' : 'Off',
            ),
            h('span', { style: { fontSize: 14 } }, counts(p) ? counts(p) + ' account' + (counts(p) > 1 ? 's' : '') : 'No company account'),
            h('span', { style: { fontSize: 13, color: C.grey } }, p.on ? p.how : 'Turned off by the admins'),
          ),
        ),
        h(
          'div',
          { role: 'listitem', style: { flex: '1 1 160px', display: 'flex', flexDirection: 'column', gap: 6, padding: 14, borderRadius: 14, border: '1px dashed ' + C.line } },
          h('input', { type: 'text', value: add, placeholder: 'Another provider', onChange: (e) => setAdd(e.target.value.slice(0, 40)), style: { ...field, minHeight: 40 } }),
          btn(
            'Add a provider',
            async () => {
              try {
                setD(await call('PUT', '/api/clouds/providers', { add }));
                setAdd('');
              } catch (e) {
                toast(e.message);
              }
            },
            false,
            !add.trim(),
          ),
        ),
      ),
    ),
    asked.length
      ? card(
          'Asked to make it a company cloud',
          h2('Asked to make it a company cloud'),
          asked.map((x) =>
            h(
              'div',
              { key: x.id, style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } },
              h('span', null, h('b', null, x.owner), ' asks to make their ' + pname(d, x.provider) + ' account ', h('span', { style: { fontFamily: MONO } }, x.account), ' a company cloud'),
              btn('Make it a company cloud', () => answer(x, 'approve'), true),
              btn('Leave it theirs', () => answer(x, 'refuse')),
            ),
          ),
        )
      : null,
    card(
      'Accounts',
      h2('Accounts (' + d.accounts.length + ')'),
      d.accounts.length
        ? table(
            [
              [
                'Account',
                (x) =>
                  h(
                    'button',
                    {
                      type: 'button',
                      onClick: () => setPick(x.id === pick ? '' : x.id),
                      'aria-pressed': x.id === pick,
                      style: { border: 0, background: 'none', padding: 0, font: 'inherit', fontWeight: 700, color: C.btn, cursor: 'pointer', textAlign: 'left', whiteSpace: 'nowrap' },
                    },
                    x.name,
                  ),
              ],
              ['Provider', (x) => pname(d, x.provider)],
              ['Ids', (x) => h('span', { title: ids(x.ids), style: { fontFamily: MONO, fontSize: 14 } }, ids(x.ids, true))],
              ['Regions', (x) => x.regions.join(', ')],
              ['Environments', (x) => x.envs.join(', ')],
              ['Owner · who sees it', (x) => [(d.teams.find((t) => t.id === x.team) || { name: 'No team' }).name, h('div', { key: 's', style: { color: C.grey, fontSize: 13 } }, SEEN[x.seen])]],
              ['Vault accounts', (x) => x.vault.map((v) => v.name).join(', ') || '–'],
              ['On the map', (x) => x.placeName || '–'],
            ],
            d.accounts,
            (x) => x.id,
          )
        : muted('None yet: Add a cloud account.'),
    ),
    one
      ? card(
          one.name,
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
            h2(one.name),
            chip('Typed'),
            ['aws', 'azure', 'gcp'].includes(one.provider) ? chip('Read from 2.6', 'info') : null,
            h(
              'span',
              { style: { marginLeft: 'auto', display: 'flex', gap: 10 } },
              btn('Edit', () => setEdit(one)),
              btn('Remove', async () => {
                try {
                  setD(await call('DELETE', '/api/clouds/accounts/' + one.id));
                  setPick('');
                } catch (e) {
                  toast(e.message);
                }
              }),
            ),
          ),
          h(
            'dl',
            { style: { margin: 0, display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '8px 18px', fontSize: 15 } },
            h('dt', { style: { color: C.grey } }, 'Ids'),
            h('dd', { style: { margin: 0, fontFamily: MONO, fontSize: 14, overflowWrap: 'anywhere' } }, ids(one.ids)),
            h('dt', { style: { color: C.grey } }, 'Console'),
            h(
              'dd',
              { style: { margin: 0 } },
              one.console ? h('a', { href: one.console, target: '_blank', rel: 'noopener noreferrer' }, one.console) : '–',
              h('div', { style: { color: C.grey, fontSize: 13 } }, 'A link for people: IT Factory calls nothing'),
            ),
            h('dt', { style: { color: C.grey } }, 'Its subnets in Network'),
            h(
              'dd',
              { style: { margin: 0 } },
              one.subnets.length
                ? one.subnets.map((n) =>
                    h(
                      'div',
                      { key: n.id, style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
                      h('span', null, h('span', { style: { fontFamily: MONO } }, n.cidr), ' · ' + n.name),
                      h(
                        'button',
                        {
                          type: 'button',
                          onClick: () => linkSubnet(n.id, false),
                          style: { border: 0, background: 'none', padding: 0, font: 'inherit', fontSize: 14, color: C.btn, cursor: 'pointer' },
                        },
                        'Take it out',
                      ),
                    ),
                  )
                : 'None yet',
              h(SubnetPick, { one, free: d.free, link: (id) => linkSubnet(id, true) }),
            ),
            h('dt', { style: { color: C.grey } }, 'On the map'),
            h('dd', { style: { margin: 0 } }, one.placeName ? 'A cloud account on ' + one.placeName + ', with its subnets inside' : 'Not on the map: Edit, On the map'),
            h('dt', { style: { color: C.grey } }, 'Last change'),
            h('dd', { style: { margin: 0 } }, when(one.changed) + ' · ' + (one.by || '') + ' (Activity)'),
          ),
        )
      : null,
    d.personal.length
      ? card(
          'My clouds of people',
          h2("People's own accounts"),
          table(
            [
              ['Provider', (x) => pname(d, x.provider)],
              ['Account', (x) => h('span', { style: { fontFamily: MONO } }, x.account)],
              ['Owner', (x) => x.owner],
              ['Last change', (x) => when(x.changed)],
            ],
            d.personal,
            (x) => x.id,
          ),
          muted('Only that they exist: not their subnets, their keys or what they hold.'),
        )
      : null,
  );
}

function SubnetPick({ one, free, link }) {
  const [v, setV] = React.useState('');
  if (!(free || []).length) return null;
  return h(
    'div',
    { style: { display: 'flex', gap: 8, marginTop: 8, flexWrap: 'wrap' } },
    h(
      'select',
      { value: v, onChange: (e) => setV(e.target.value), 'aria-label': 'A subnet of Network', style: { ...field, width: 'auto', minHeight: 40 } },
      h('option', { value: '' }, 'A subnet of Network…'),
      free.map((n) => h('option', { key: n.id, value: n.id }, n.cidr + ' · ' + n.name)),
    ),
    btn(
      'Put it in ' + one.name,
      () => {
        link(v);
        setV('');
      },
      false,
      !v,
    ),
  );
}

// ---------- My clouds

export function MyCloudsView({ call, toast }) {
  const [d, setD] = React.useState(null);
  const [edit, setEdit] = React.useState(null);
  const load = () => call('GET', '/api/my-clouds').then(setD, (e) => setD({ err: e.message }));
  React.useEffect(() => {
    load();
  }, []);
  if (!d) return h('p', { role: 'status', style: { color: C.grey } }, 'Reading your clouds…');
  if (d.err) return h('p', { role: 'alert' }, d.err);
  const act = (x, path, body, said) => async () => {
    try {
      setD(await call('POST', '/api/my-clouds/' + x.id + '/' + path, body));
      toast(said);
    } catch (e) {
      toast(e.message);
    }
  };
  const keyName = (id) => (d.keys.find((k) => k.id === id) || { name: 'a secret removed' }).name;
  const save = (x) => async (body) => {
    setD(await call(x ? 'PUT' : 'POST', '/api/my-clouds' + (x ? '/' + x.id : ''), body));
    setEdit(null);
    toast(x ? 'Saved.' : 'Added. Only you see it.');
  };
  const link = (t, f) =>
    h('button', { type: 'button', onClick: f, style: { border: 0, background: 'none', padding: 0, font: 'inherit', fontSize: 14, color: C.btn, cursor: 'pointer', textAlign: 'left' } }, t);
  return h(
    'div',
    { style: { display: 'flex', flexDirection: 'column', gap: 20, color: C.ink } },
    h(
      'div',
      null,
      btn('Add a cloud account', () => setEdit({}), true),
    ),
    edit ? h(AccountForm, { d: { ...d, places: [], teams: d.teams, vault: [] }, x: edit.id ? edit : null, mine: true, save: save(edit.id ? edit : null), cancel: () => setEdit(null) }) : null,
    d.mine.length
      ? table(
          [
            ['Name', (x) => [h('b', { key: 'n' }, x.name), x.purpose ? h('div', { key: 'p', style: { color: C.grey, fontSize: 13 } }, x.purpose) : null]],
            ['Provider', (x) => pname(d, x.provider)],
            ['Account', (x) => h('span', { title: ids(x.ids), style: { fontFamily: MONO, fontSize: 14 } }, ids(x.ids, true))],
            ['Region', (x) => x.regions.join(', ')],
            ['Keys', (x) => (x.secrets.length ? x.secrets.map(keyName).join(', ') : h('span', { style: { color: C.grey } }, 'None yet'))],
            ['Who sees it', (x) => (x.seen === 'team' ? 'Me and ' + ((d.teams.find((t) => t.id === x.team) || {}).name || 'my team') : 'Only me')],
            [
              'What you can do',
              (x) =>
                x.state === 'asked'
                  ? [chip('Asked to make it a company cloud', 'info'), h('div', { key: 'w', style: { color: C.grey, fontSize: 13 } }, 'Waiting for an admin')]
                  : h(
                      'div',
                      { style: { display: 'flex', flexDirection: 'column', gap: 4 } },
                      link('Change', () => setEdit(x)),
                      x.seen === 'team'
                        ? link('Stop sharing', act(x, 'share', { team: '' }, 'Only you see it again.'))
                        : d.teams.length
                          ? link('Share with my team', act(x, 'share', { team: d.teams[0].id }, 'Your team sees it now, never your keys.'))
                          : null,
                      link('Ask to make it a company cloud', act(x, 'ask', undefined, 'Asked: an admin answers in Administration, Clouds.')),
                      link('Remove', async () => {
                        try {
                          setD(await call('DELETE', '/api/my-clouds/' + x.id));
                        } catch (e) {
                          toast(e.message);
                        }
                      }),
                    ),
            ],
          ],
          d.mine,
          (x) => x.id,
        )
      : muted('None yet. A sandbox, a subscription of your own: only you see what it holds.'),
    d.shared.length
      ? card(
          'Shared with your team',
          h2('Shared with your team'),
          d.shared.map((x) => h('div', { key: x.id }, h('b', null, x.name), ' · ' + pname(d, x.provider) + ' · ' + ids(x.ids, true) + ' · ' + x.owner)),
        )
      : null,
    d.company.length
      ? card(
          "The company's clouds",
          h2("The company's clouds you may see"),
          d.company.map((x) =>
            h(
              'div',
              { key: x.id },
              h('b', null, x.name),
              ' · ' + pname(d, x.provider) + (x.regions.length ? ' · ' + x.regions.join(', ') : '') + (x.purpose ? ' · ' + x.purpose : '') + (x.console ? ' · ' : ''),
              x.console ? h('a', { href: x.console, target: '_blank', rel: 'noopener noreferrer' }, 'Its console') : null,
            ),
          ),
        )
      : null,
    card(
      'What the admins see',
      h2('What the admins see'),
      muted('Only that your accounts exist: the provider, the account id, you, the last change. Not their subnets, their keys or what they hold. A shared one is seen by the team too.'),
    ),
  );
}

// ---------- kubeconfigs in My secrets, as screen 16 of the sample: seen by their owner only, never run, never used by IT Factory

const KHOW = { certificate: 'Client certificate', token: 'A token', command: 'A command', provider: 'An auth provider', basic: 'A user name and password', none: 'Nothing' };
const soon = (iso) => !!iso && new Date(iso) - Date.now() < 30 * 86400000;
const endsFirst = (k) => (k.users.some((u) => u.until && u.until === k.expires) ? 'its certificate' : "its cluster's CA");
const clip = { t: 0 };
export const kubeOf = (x) => {
  try {
    const p = JSON.parse(x.pub || '{}');
    return { clusters: [], users: [], contexts: [], current: '', ...p };
  } catch (e) {
    return { clusters: [], users: [], contexts: [], current: '' };
  }
};

export function KubeconfigsView({ call, toast, secrets, done, download, copyLater, readOnly, roToast, first, addSignal }) {
  const list = (secrets || []).filter((x) => x.type === 'kubeconfig');
  const [pick, setPick] = React.useState(first || '');
  const [view, setView] = React.useState(null);
  const [add, setAdd] = React.useState(null);
  const [ctx, setCtx] = React.useState('');
  const [del, setDel] = React.useState('');
  const [busy, setBusy] = React.useState(false);
  const [again, setAgain] = React.useState(0);
  const get = async (x, how, context) => {
    try {
      return await call('POST', '/api/secrets/' + x.id + '/kubeconfig/get', { how, context: context || '' });
    } catch (e) {
      toast(e.message);
      return null;
    }
  };
  const one = list.find((x) => x.id === pick);
  React.useEffect(() => {
    setView(null);
    setCtx('');
    setDel('');
    if (!one) return;
    get(one, 'hidden').then((r) => r && setView({ id: one.id, text: r.text, full: false }));
  }, [pick, again]);
  React.useEffect(() => {
    if (addSignal) setAdd({ name: '', purpose: '', text: '' });
  }, [addSignal]);
  const p1 = one ? kubeOf(one) : null;
  const dl = async (x, how, context) => {
    const r = await get(x, how, context);
    if (r) download(r.name, r.text);
  };
  const copy = async (x) => {
    const got = await copyLater(() => get(x, 'copy').then((r) => (r ? r.text : null)), 'The kubeconfig');
    if (!got) return;
    clearTimeout(clip.t); // as the passwords of the vault: out of the clipboard after 30 seconds
    clip.t = setTimeout(() => navigator.clipboard && navigator.clipboard.writeText && navigator.clipboard.writeText('').catch(() => {}), 30000);
    setTimeout(() => toast('The kubeconfig ' + x.name + ' copied. It leaves the clipboard in 30 seconds.'), 50);
  };
  const save = async () => {
    if (readOnly) return roToast();
    setBusy(true);
    try {
      const r = await call(add.id ? 'PUT' : 'POST', '/api/secrets/' + (add.id ? add.id + '/kubeconfig' : 'kubeconfig'), { name: add.name, purpose: add.purpose, text: add.text });
      if (r.state) done(r.state);
      setAdd(null);
      if (r.id) setPick(r.id);
      else setAgain(again + 1);
      toast(add.id ? 'Replaced, sealed.' : 'Kept, sealed. Only you see it.');
    } catch (e) {
      toast(e.message);
    }
    setBusy(false);
  };
  const remove = async () => {
    if (readOnly) return roToast();
    if (del !== one.id) return setDel(one.id);
    try {
      const r = await call('DELETE', '/api/secrets/' + one.id);
      if (r.state) done(r.state);
      setPick('');
      toast(one.name + ' deleted.');
    } catch (e) {
      toast(e.message);
    }
  };
  const drop = (e) => {
    e.preventDefault();
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    if (f.size > 262144) return toast('A kubeconfig of 256 KB at most.');
    f.text().then((text) => setAdd((a) => ({ ...a, text, name: a.name || f.name.replace(/\.(ya?ml|json|conf|config)$/i, '') })));
  };
  const link = (t, f) =>
    h('button', { type: 'button', onClick: f, style: { border: 0, background: 'none', padding: 0, font: 'inherit', fontSize: 14, color: C.btn, cursor: 'pointer', textAlign: 'left' } }, t);
  const kv = (k, val, key) =>
    h(
      'div',
      { key: key || k, style: { display: 'flex', flexWrap: 'wrap', gap: '2px 16px', padding: '9px 0', borderTop: '1px solid ' + C.line, fontSize: 15 } },
      h('span', { style: { flex: '0 0 120px', color: C.grey } }, k),
      h('span', { style: { flex: '1 1 260px', minWidth: 0, overflowWrap: 'anywhere' } }, val),
    );
  const sub = (t) => h('div', { style: { color: C.grey, fontSize: 13 } }, t);
  const master = p1 && p1.users.find((u) => u.masters);
  return h(
    'section',
    { 'aria-label': 'Kubeconfigs', style: { display: 'flex', flexDirection: 'column', gap: 16 } },
    list.length
      ? table(
          [
            [
              'Name',
              (x) => [
                h(
                  'button',
                  {
                    key: 'n',
                    type: 'button',
                    'aria-pressed': x.id === pick,
                    onClick: () => setPick(x.id === pick ? '' : x.id),
                    style: { border: 0, background: 'none', padding: 0, font: 'inherit', fontWeight: 700, color: C.btn, cursor: 'pointer', textAlign: 'left' },
                  },
                  x.name,
                ),
                h('div', { key: 'a', style: { color: C.grey, fontSize: 13 } }, 'added ' + x.added),
              ],
            ],
            [
              'Clusters',
              (x) => kubeOf(x).clusters.map((c) => h('div', { key: c.name }, c.name, h('div', { style: { color: C.grey, fontSize: 13, fontFamily: MONO, overflowWrap: 'anywhere' } }, c.server))),
            ],
            [
              'Contexts',
              (x) => {
                const k = kubeOf(x);
                return [k.current || (k.contexts[0] || {}).name || '–', sub(k.contexts.length > 1 ? 'current, and ' + (k.contexts.length - 1) + ' more' : 'current')];
              },
            ],
            [
              'Signs in with',
              (x) => kubeOf(x).users.map((u) => h('div', { key: u.name }, u.words || KHOW[u.how] || u.how, u.masters ? h('div', { style: { marginTop: 6 } }, chip('system:masters', 'warn')) : null)),
            ],
            [
              'Expires',
              (x) =>
                x.expires
                  ? [h('span', { key: 'd', style: soon(x.expires) ? { color: C.red, fontWeight: 600 } : {} }, day(x.expires)), sub(endsFirst(kubeOf(x)))]
                  : h('span', { style: { color: C.grey } }, 'Nothing to expire'),
            ],
            [
              'What you can do',
              (x) =>
                h(
                  'div',
                  { style: { display: 'flex', flexDirection: 'column', gap: 4 } },
                  link('Download', () => dl(x, 'download')),
                  link('Copy', () => copy(x)),
                ),
            ],
          ],
          list,
          (x) => x.id,
        )
      : muted('None yet. Add the kubeconfigs you use: kept sealed, seen by you only.'),
    one
      ? card(
          one.name,
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
            h2(one.name),
            chip('Seen by you only', 'teal'),
            h(
              'span',
              { style: { marginLeft: 'auto', display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
              btn(view && view.full ? 'Hide the key' : 'Show the key', async () => {
                const r = await get(one, view && view.full ? 'hidden' : 'show');
                if (r) setView({ id: one.id, text: r.text, full: !(view && view.full) });
              }),
              btn('Download', () => dl(one, 'download'), true),
              p1.contexts.length > 1
                ? h(
                    'select',
                    { value: ctx, onChange: (e) => setCtx(e.target.value), 'aria-label': 'One context', style: { ...field, width: 'auto', minHeight: 44 } },
                    h('option', { value: '' }, 'Download one context…'),
                    p1.contexts.map((c) => h('option', { key: c.name, value: c.name }, c.name)),
                  )
                : null,
              p1.contexts.length > 1 ? btn('Download it', () => dl(one, 'context', ctx), false, !ctx) : null,
              btn('Copy', () => copy(one)),
              btn('Replace', () => (readOnly ? roToast() : setAdd({ id: one.id, name: one.name, purpose: p1.purpose || '', text: '' }))),
              h(
                'button',
                {
                  type: 'button',
                  onClick: remove,
                  style: { minHeight: 44, padding: '0 18px', borderRadius: 12, border: '1px solid #e6bdb9', background: '#fff', color: '#a3211a', font: 'inherit', fontWeight: 600, cursor: 'pointer' },
                },
                del === one.id ? 'Click again' : 'Delete',
              ),
            ),
          ),
          master
            ? h(
                'p',
                { role: 'note', style: { margin: 0, padding: '12px 16px', borderRadius: 12, background: C.amberBg, color: C.amber, lineHeight: 1.45 } },
                master.name +
                  ' is in system:masters: full control of ' +
                  ((p1.clusters[0] || {}).name || 'the cluster') +
                  ', which RBAC cannot limit, and no one can take it back' +
                  (master.until ? ' before ' + day(master.until) : '') +
                  ' except with a new cluster CA. Keep it for the day nothing else works; for every day, an OIDC login (kubelogin) or a token of your own.',
              )
            : null,
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 20 } },
            h(
              'div',
              { style: { flex: '1 1 380px', minWidth: 0 } },
              p1.clusters.map((c) =>
                kv(
                  'Cluster',
                  [
                    c.name + ' · ',
                    h('span', { key: 's', style: { fontFamily: MONO } }, c.server),
                    c.caUntil ? sub('its CA until ' + day(c.caUntil)) : null,
                    c.insecure ? sub('TLS not checked (insecure-skip-tls-verify)') : null,
                  ],
                  'c' + c.name,
                ),
              ),
              p1.users.map((u) =>
                kv(
                  'User',
                  [
                    u.name + ', ' + (u.words || KHOW[u.how]) + (u.until ? ' until ' + day(u.until) : ''),
                    u.cmd ? h('div', { key: 'x', style: { fontFamily: MONO, fontSize: 13, color: C.grey } }, u.cmd) : null,
                  ],
                  'u' + u.name,
                ),
              ),
              kv(
                'Context',
                (p1.current || '–') +
                  (p1.current ? ', the current one' : '') +
                  (p1.contexts.length > 1
                    ? '; and ' +
                      p1.contexts
                        .filter((c) => !c.current)
                        .map((c) => c.name)
                        .join(', ')
                    : ''),
              ),
              p1.purpose ? kv('What it is for', p1.purpose) : null,
              kv('Checked', 'YAML, kind Config; each context finds its cluster and its user'),
              kv('Kept', 'Sealed whole with the vault key, like your other secrets. A command it holds is never run.'),
            ),
            h(
              'pre',
              {
                tabIndex: 0,
                'aria-label': one.name + (view && view.full ? '' : ', the keys hidden'),
                style: {
                  flex: '1 1 520px',
                  minWidth: 0,
                  margin: 0,
                  overflow: 'auto',
                  maxHeight: 420,
                  padding: '14px 16px',
                  background: '#0f1720',
                  color: '#dbe7f3',
                  fontFamily: MONO,
                  fontSize: 13,
                  lineHeight: '19px',
                  borderRadius: 12,
                },
              },
              view && view.id === one.id ? view.text : 'Opening…',
            ),
          ),
        )
      : null,
    add
      ? card(
          'Add a kubeconfig',
          h2(add.id ? 'Replace ' + add.name : 'Add a kubeconfig'),
          h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 18 } },
            h(
              'label',
              { style: { display: 'flex', flexDirection: 'column', gap: 6, flex: '2 1 460px', fontWeight: 600 } },
              'The file: drop it here, or paste it',
              h('textarea', {
                rows: 8,
                value: add.text,
                placeholder: 'apiVersion: v1\nkind: Config\nclusters: …',
                onChange: (e) => setAdd({ ...add, text: e.target.value }),
                onDragOver: (e) => e.preventDefault(),
                onDrop: drop,
                spellCheck: false,
                autoComplete: 'off',
                style: {
                  fontFamily: MONO,
                  fontSize: 14,
                  fontWeight: 400,
                  lineHeight: 1.5,
                  padding: '12px 14px',
                  border: '1px dashed #8a94b3',
                  borderRadius: 12,
                  background: C.soft,
                  color: C.ink,
                  resize: 'vertical',
                },
              }),
            ),
            h(
              'div',
              { style: { flex: '1 1 280px', display: 'flex', flexWrap: 'wrap', alignContent: 'flex-start', gap: 18 } },
              label('Name', h('input', { type: 'text', value: add.name, placeholder: 'nkp-prod-readonly', onChange: (e) => setAdd({ ...add, name: e.target.value.slice(0, 120) }), style: field })),
              label(
                'What it is for',
                h('input', { type: 'text', value: add.purpose, placeholder: 'Looking at prod, read only', onChange: (e) => setAdd({ ...add, purpose: e.target.value.slice(0, 200) }), style: field }),
              ),
            ),
          ),
          muted(
            'Checked first: YAML or JSON, kind Config, each context with its cluster and user, 256 KB at most. A command it holds (kubelogin, a cloud CLI) is kept as text: IT Factory never runs it.',
          ),
          h(
            'div',
            { style: { display: 'flex', gap: 12 } },
            btn(busy ? 'Checking…' : add.id ? 'Replace it' : 'Add it', save, true, busy || !add.text.trim()),
            btn('Cancel', () => setAdd(null)),
          ),
        )
      : null,
    muted('IT Factory never reads a cluster with your kubeconfig: Security reads with its own read-only account.'),
  );
}

export function kubeBanner(secrets) {
  const soon = (secrets || []).filter((x) => x.type === 'kubeconfig' && x.expires && new Date(x.expires) - Date.now() < 30 * 86400000);
  if (!soon.length) return null;
  const x = soon.sort((a, b) => new Date(a.expires) - new Date(b.expires))[0],
    what = endsFirst(kubeOf(x));
  return 'Your kubeconfig ' + x.name + ': ' + what + (new Date(x.expires) < Date.now() ? ' has ended' : ' ends on ' + day(x.expires)) + '. Get a new one, then Replace it in My secrets.';
}

// ---------- the map: the company cloud accounts of a site

export function CloudsOnSite({ list }) {
  if (!list || !list.length) return null;
  return h(
    'section',
    { 'aria-label': 'Cloud accounts', className: 'wm-band' },
    h('h3', { className: 'wm-h', style: { marginBottom: 8 } }, 'Cloud accounts'),
    h(
      'div',
      { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 12 } },
      list.map((x) =>
        h(
          'div',
          { key: x.id, className: 'wm-box', style: { flexDirection: 'column', alignItems: 'stretch', gap: 4 } },
          h('span', { className: 'wm-bn' }, x.name),
          h('span', { className: 'wm-bs' }, [x.providerName || x.provider, x.regions.join(', '), x.envs.join(', ')].filter(Boolean).join(' · ')),
          x.subnets.map((n) => h('span', { key: n.cidr, className: 'wm-bs', style: { fontFamily: MONO } }, n.cidr + ' · ' + n.name)),
        ),
      ),
    ),
  );
}
