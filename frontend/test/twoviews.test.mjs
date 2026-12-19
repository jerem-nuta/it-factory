// 2.5e: the two views of Components (src/twoviews.js): what is under what, the folders, the search, and what is open at first.
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './load.mjs';
const { everyKey, firstOpen, stateWords, viewFolders, viewRows } = await load('../src/twoviews.tsx');

const el = (id, kind, more = {}) => ({ id, name: id, kind, part: '', env: '', fqdns: [], ips: [], deps: [], meta: {}, ...more });
const tree = {
  views: { Application: 'application', 'Oracle RAC': 'application', PostgreSQL: 'application' },
  folders: [
    { id: 'pc', name: 'Prism Central', parent: '', types: ['Prism Central', 'AHV cluster', 'Nutanix ESXi cluster'] },
    { id: 'vc', name: 'vCenter', parent: '', types: ['vCenter', 'VMware cluster'] },
    { id: 'network', name: 'Network', parent: '', types: ['Switch', 'Firewall'] },
    { id: 'db', name: 'Databases', parent: '', types: ['Database'] },
    { id: 'db-oracle', name: 'Oracle', parent: 'db', types: ['Oracle RAC', 'Oracle database'] },
    { id: 'db-pg', name: 'PostgreSQL', parent: 'db', types: ['PostgreSQL'] },
    { id: 'apps', name: 'Applications', parent: '', types: ['Application'] },
    { id: 'k8sapps', name: 'Kubernetes applications', parent: '', types: [] },
  ],
};
const list = [
  el('pc-anna', 'Prism Central', { ips: ['10.68.40.40'] }),
  el('anna', 'AHV cluster', { ips: ['10.68.40.50'] }),
  el('anna-1-cvm', 'CVM', { part: 'anna' }),
  el('anna-10-cvm', 'CVM', { part: 'anna' }),
  el('anna-2-cvm', 'CVM', { part: 'anna' }),
  el('anna-1', 'Node', { part: 'anna' }),
  el('anna-2', 'Node', { part: 'anna' }),
  el('tor-b', 'Switch'),
  el('tor-a', 'Switch'),
  el('fw', 'Firewall'),
  el('hrdb', 'Oracle RAC', { env: 'Production' }),
  el('shopdb', 'PostgreSQL'),
  el('HR portal', 'Application'),
];
const info = {
  els: {
    'pc-anna': { up: '', as: 'Prism Central · pc.7.6', a: 'Manages anna', st: ['ok', 'Read', new Date().toISOString()] },
    anna: { up: 'pc-anna', as: 'AHV cluster · 2 nodes', a: 'AOS 7.3 · 3 CVMs' },
    'anna-1-cvm': { up: 'anna' },
    'anna-1': { up: 'anna-1-cvm', as: 'The host it runs on', m: '10.68.40.11 · IPMI 10.68.41.11' },
    hrdb: {
      up: '',
      as: 'Oracle, RAC · 2 servers',
      a: 'Deployed by',
      by: { id: 'ndb', name: 'ndb-prod' },
      b: 'Used by HR portal',
      rows: [
        { key: 'v:anna:1', name: 'ora01', as: 'DB server · VM', a: 'On anna', m: '10.68.43.31', st: ['ok', 'Running'], vm: { cl: 'anna', id: '1' } },
        { key: 'v:vortirgen:2', name: 'ora02', as: 'DB server · VM', a: 'On vortirgen', vm: { cl: 'vortirgen', id: '2' } },
      ],
    },
    'HR portal': { up: '', as: '1 database, 1 namespace', els: ['hrdb'], ns: ['k:1:hr'] },
  },
  ns: [{ key: 'k:1:hr', name: 'hr', as: 'Namespace · 2 workloads', a: 'On nkp-prod', k8s: { sid: '1', ns: 'hr' }, rows: [{ key: 'k:1:hr:d:web', name: 'web', as: 'Deployment' }] }],
};
const text = (c) => [c.name, c.kind, c.env, ...c.ips].join(' ').toLowerCase();
const of = (view, l = list, i = info, t = tree) => viewFolders({ list: l, info: i, tree: t, view, text });
const said = (rows) => rows.map((r) => ' '.repeat(r.depth) + (r.t === 'folder' ? '[' + r.name + ' ' + r.n + ']' : r.t === 'more' ? '+' + r.n : r.x.name));

test('a cluster is under its Prism Central, a CVM under its cluster, a host under its CVM', () => {
  const { folders, n } = of('management');
  assert.equal(n, 10);
  assert.deepEqual(
    folders.map((f) => [f.name, f.n, f.says]),
    [
      ['Prism Central', 1, ''],
      ['Network', 3, 'Switches, firewalls'],
    ],
  );
  const { rows } = viewRows(folders, '', (k) => ['f:pc', 'c:pc-anna', 'c:anna', 'c:anna-1-cvm'].includes(k));
  // the CVMs in the order of their numbers, then the host that no CVM is known to run on
  assert.deepEqual(said(rows), ['[Prism Central 1]', ' pc-anna', '  anna', '   anna-1-cvm', '    anna-1', '   anna-2-cvm', '   anna-10-cvm', '   anna-2', '[Network 3]']);
});

test('databases by engine, applications, namespaces', () => {
  const { folders, n } = of('application');
  assert.equal(n, 4);
  assert.deepEqual(
    folders.map((f) => [f.name, f.n, f.says]),
    [
      ['Databases', 2, 'Oracle, PostgreSQL'],
      ['Applications', 1, ''],
      ['Kubernetes applications', 1, ''],
    ],
  );
  const all = viewRows(folders, '', () => true).rows;
  assert.deepEqual(said(all), [
    '[Databases 2]',
    ' [Oracle 1]',
    '  hrdb',
    '   ora01',
    '   ora02',
    ' [PostgreSQL 1]',
    '  shopdb',
    '[Applications 1]',
    ' HR portal',
    '  hrdb',
    '  hr',
    '[Kubernetes applications 1]',
    ' hr',
    '  web',
  ]);
  assert.equal(new Set(all.map((r) => r.key)).size, all.length); // hrdb is twice in the tree, each line with its own key
  assert.deepEqual(firstOpen(folders), ['f:db', 'f:db-oracle', 'f:db-pg', 'f:apps', 'f:k8sapps']);
  assert.ok(everyKey(folders).includes('c:hrdb') && !everyKey(folders).includes('c:shopdb'));
});

test('a search shows what matches and what holds it', () => {
  const { folders } = of('application');
  let r = viewRows(folders, 'ora02', () => false);
  assert.deepEqual(said(r.rows), ['[Databases 1]', ' [Oracle 1]', '  hrdb', '   ora02']);
  assert.deepEqual(r.seen, { comps: 0, vms: 1 });
  r = viewRows(folders, 'ndb-prod production', () => false); // by the NDB that deployed it, and by the environment
  assert.deepEqual(said(r.rows).slice(0, 3), ['[Databases 1]', ' [Oracle 1]', '  hrdb']);
  assert.equal(r.seen.comps, 1);
  // what matches can be opened on everything that is under it
  r = viewRows(folders, 'hrdb', (k) => k === 'c:hrdb');
  assert.ok(said(r.rows).includes('   ora01') && said(r.rows).includes('   ora02'));
  assert.deepEqual(viewRows(folders, 'nothing like this', () => true).rows, []);
});

test('before the answer of the server, and for a person who is no admin', () => {
  const { folders } = of('management', list, null);
  const { rows } = viewRows(folders, '', () => true);
  assert.deepEqual(said(rows).slice(0, 4), ['[Prism Central 2]', ' anna', '  anna-1-cvm', '  anna-2-cvm']);
  assert.equal(rows[1].x.as, 'AHV cluster');
  assert.equal(rows[1].x.m, '10.68.40.50');
});

test('two that sit under each other, and a type in no folder, are never lost', () => {
  const two = [el('a', 'Kubernetes'), el('b', 'Kubernetes'), el('x', 'Load balancer')],
    { folders, n } = of('management', two, { els: { a: { up: 'b' }, b: { up: 'a' } }, ns: [] });
  assert.equal(n, 3);
  assert.deepEqual(said(viewRows(folders, '', () => true).rows), ['[Not in a folder 3]', ' a', ' b', ' x']);
});

test('a long list is cut, and says how many are left', () => {
  const rows = [...Array(130).keys()].map((i) => ({ key: 'v:c:' + i, name: 'vm-' + i, as: 'VM', vm: { cl: 'c', id: '' + i } })),
    { folders } = of('application', [el('Web', 'Application')], { els: { Web: { up: '', rows } }, ns: [] }),
    r = viewRows(folders, '', () => true).rows;
  assert.equal(r.length, 2 + 50 + 1);
  assert.equal(r[r.length - 1].n, 80);
  assert.equal(viewRows(folders, 'vm-77', () => false).rows.length, 3); // the search still finds the others
});

test('a state says its day once its reading is old', () => {
  const at = new Date();
  at.setHours(9, 5);
  assert.equal(stateWords(['ok', 'Running']), 'Running');
  assert.equal(stateWords(['ok', 'Read', at.toISOString()]), 'Read at 09:05');
  assert.equal(stateWords(['grey', 'Running', '2026-01-04T12:00:00+00:00']), 'Running on 4 Jan');
});
