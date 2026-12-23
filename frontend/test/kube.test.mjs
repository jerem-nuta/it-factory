// 2.7b: the words of the changes of NKP and of the container images.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { load } from './load.mjs';

const kube = await load('../src/core/kube.ts');
const images = await load('../src/core/images.ts');

test('the step a change is at', () => {
  assert.equal(kube.stepOf([{ st: 'ok' }, { st: 'run' }, { st: '' }]), 'Step 2 of 3');
  assert.equal(kube.stepOf([{ st: 'ok' }, { st: 'ok' }]), 'Step 2 of 2');
});
test('how long a step took', () => {
  assert.equal(kube.lasted('2026-12-23T10:00:00Z', '2026-12-23T10:12:20Z'), '12 min');
  assert.equal(kube.lasted('2026-12-23T10:00:00Z', undefined, Date.parse('2026-12-23T10:00:40Z')), '40 s');
  assert.equal(kube.lasted(undefined), '');
  assert.equal(images.took(null), '');
  assert.equal(images.took(660), '11 min');
});
test('the commands to send an image go to the folder of the team', () => {
  const t = images.pushLines('it-factory.lab.example:5443', 'shop', 'team-shop');
  assert.ok(t.includes('docker login it-factory.lab.example:5443 --username team-shop') && t.endsWith('docker push it-factory.lab.example:5443/shop/web:1.0'));
});
