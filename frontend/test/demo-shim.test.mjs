// The demo answers in the browser. These run the real shim with a pretend window, as it opens from a server, from a
// folder on Linux or macOS, and from a folder on Windows, where /api/state becomes file:///C:/api/state.
import { load } from './load.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';

const rec = { _recorded: new Date().toISOString(), 'GET /api/state': { status: 200, body: { me: { name: 'Sample admin' } } }, 'GET /api/pitr': { status: 200, body: { cfg: { hasSecret: true } } } };
const element = () => ({ style: {}, setAttribute() {}, appendChild() {}, querySelectorAll: () => [] });
let n = 0;

async function open(href) {
  let network = 0;
  globalThis.location = new URL(href);
  globalThis.window = globalThis;
  globalThis.fetch = async () => {
    network += 1;
    throw new Error('the network was called');
  };
  globalThis.IT_FACTORY_DEMO = { user: rec, admin: rec };
  globalThis.document = { readyState: 'complete', body: { append() {}, appendChild() {} }, createElement: element, getElementById: () => null, addEventListener() {} };
  await load('../src/demo-shim.ts', n++);
  return { fetch: globalThis.fetch, network: () => network };
}

for (const href of [
  'file:///C:/Users/jerem/Downloads/it-factory-2.2/sources/samples/it-factory-demo.html',
  'file:///home/jerem/it-factory/sources/samples/it-factory-demo.html',
  'https://it-factory.myhomelab.local/demo#Main',
]) {
  test('the demo answers by itself from ' + href.split('/').slice(0, 4).join('/'), async () => {
    const w = await open(href);
    const r = await w.fetch('/api/state');
    assert.equal(r.status, 200);
    assert.equal((await r.json()).me.name, 'Sample admin');
    const c = await w.fetch('/api/accounts', { method: 'POST', body: '{}' });
    assert.equal(c.status, 200);
    assert.equal((await c.json()).ok, true);
    assert.equal((await w.fetch('/api/nothing-recorded')).status, 404);
    const v = await (await w.fetch('/api/pitr/backup', { method: 'POST', body: '{}' })).json();
    assert.equal(v.cfg.hasSecret, true, 'a page that draws the answer of its change gets its view');
    assert.equal(w.network(), 0, 'nothing may leave the window');
  });
}
