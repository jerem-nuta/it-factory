// 2.7a: the RBAC settings of an account keep what they show, and the card Access says the right thing
import assert from 'node:assert/strict';
import test from 'node:test';
import { load } from './load.mjs';

const { rbacOf, keptOf, offCall, onBody, state, under } = await load('../src/core/accessto.ts');
const kept = (restricted, teams, approval) => ({ restricted, teams, approval });

test('what is kept comes back the same through the table', () => {
  for (const k of [
    kept(false, [], null),
    kept(true, [], null),
    kept(false, ['a', 'b'], null),
    kept(false, [], { by: 't', max: 8 }),
    kept(false, ['a', 'b'], { by: '', max: 4 }),
    kept(false, ['a', 'b'], { by: '', max: 4, free: ['b'] }),
    kept(false, [], { by: '', max: 4, free: ['a'] }),
  ])
    assert.deepEqual(keptOf(rbacOf(k), k.approval?.by ?? '', k.approval?.max ?? 4), k);
});

test('the table says who copies it and who asks', () => {
  assert.deepEqual(rbacOf(kept(false, ['a', 'b'], { by: '', max: 4, free: ['b'] })), {
    rows: [
      { team: 'a', may: 'ask' },
      { team: 'b', may: 'copy' },
    ],
    others: 'no',
  });
  assert.deepEqual(rbacOf(kept(true, [], null)), { rows: [], others: 'no' });
  assert.deepEqual(keptOf({ rows: [{ team: 'a', may: 'ask' }], others: 'copy' }, '', 4), kept(false, [], null)); // everyone copies it: nobody asks
});

test('an account is taken off only where it was linked', () => {
  const a = { id: 'x', els: ['app'], envs: ['Production'], srv: ['s1'] };
  assert.deepEqual(offCall('c', 'app', a), { method: 'POST', path: '/api/accounts/x/remove', body: { element: 'app' } });
  assert.deepEqual(offCall('e', 'Production', a), { method: 'POST', path: '/api/accounts/x/remove', body: { env: 'Production' } });
  assert.deepEqual(offCall('s', 's1', a), { method: 'DELETE', path: '/api/accounts/x/servers/s1' });
  assert.equal(offCall('s', 's2', a), null);
  assert.equal(offCall('v', 'app', a), null);
  assert.equal(offCall('c', 'app', undefined), null);
  assert.equal(onBody('v', 'x'), null);
  assert.deepEqual(onBody('s', 's1'), { server: 's1' });
});

test('its words', () => {
  const r = { use: 'Linux', desc: '', where: 'For this server', st: 'wait', by: 'Platform', until: null };
  assert.equal(under(r), 'Linux · For this server');
  assert.equal(state(r, String).t, 'Waiting for Platform');
  assert.equal(state({ ...r, st: 'open', until: 5 }, (ms) => 'at ' + ms).t, 'Open until at 5');
});
