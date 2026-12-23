import assert from 'node:assert/strict';
import test from 'node:test';
import { load } from './load.mjs';

const { range, split, vm, scaler, forWhom, totals, poolName } = await load('../src/core/nkp.ts');

test('a range of addresses says once what its two ends share', () => {
  assert.equal(range(['192.0.2.121', '192.0.2.130']), '192.0.2.121 to .130');
  assert.equal(range(['192.0.2.121', '192.0.2.121']), '192.0.2.121');
  assert.equal(range(['192.0.2.250', '192.0.3.5']), '192.0.2.250 to 192.0.3.5');
  assert.equal(range(['2001:db8::1', '2001:db8::9']), '2001:db8::1 to 2001:db8::9');
});

test('nodes and pools in words', () => {
  assert.equal(split([9, 9, 3]), '3 control, 6 workers');
  assert.equal(split([4, 4, 3]), '3 control, 1 worker');
  assert.equal(split([0, 0, 0]), '');
  const G = 1024 ** 3,
    p = { name: 'batch', cp: false, want: null, min: 1, max: 5, taints: ['workload=batch'], cpu: 16, mem: 64 * G, disk: 200 * G };
  assert.equal(vm(p), '16 vCPU, 64 GB, 200 GB disk');
  assert.equal(scaler(p), 'On, 1 to 5 nodes');
  assert.equal(scaler({ ...p, min: null, max: null }), 'Off');
  assert.equal(scaler({ ...p, cp: true }), 'Never');
  assert.equal(forWhom(p), 'Only pods that ask for it: workload=batch');
  assert.equal(poolName({ cp: true, name: '' }), 'Control plane');
});

test('what the list adds up to', () => {
  const r = (nodes, newer, lv, boss) => ({ nodes, newer, st: [lv, ''], boss });
  const t = totals([r([7, 7, 3], '', 'ok', true), r([9, 8, 3], '2.19.0', 'bad', false), r([6, 6, 3], '2.19.0', 'info', false)]);
  assert.deepEqual([t.all, t.ready, t.bosses, t.old, t.newest, t.bad.length], [22, 21, 1, 2, '2.19.0', 1]);
});
