// 2.7a: the menus on the left: every page is there once, by alphabet in its group; a person sees no group for one page.
import assert from 'node:assert/strict';
import test from 'node:test';
import fs from 'node:fs';
import { load } from './load.mjs';

const { USER, ADMIN, MAINT, APPS, mine, waiting } = await load('../src/core/nav.ts');
const pages = (m) => m.flatMap((x) => (x.group ? x.entries.map((i) => i.page) : [x.page]));

test('seven lines, seven, three, and each page once', () => {
  assert.deepEqual([USER.length, ADMIN.length, MAINT.length], [7, 7, 3]);
  const all = [...pages(USER), ...pages(ADMIN), ...pages(MAINT)];
  assert.equal(new Set(all).size, all.length);
  const shown = fs.readFileSync(new URL('../src/app/pages.tsx', import.meta.url), 'utf8');
  for (const p of all) assert.match(shown, new RegExp(`\\b${p}: \\(\\) => import`), p + ' is a page');
  assert.equal(all.length, 19 + 8 + 28 + 12); // 2.7e added Passwords of Prism to Administration, and this count was not moved: corrected in 2.8
});

test('by alphabet in a group', () => {
  for (const g of [...USER, ...ADMIN, ...MAINT].filter((x) => x.group)) {
    const names = g.entries.map((x) => x.label).filter((x) => x !== 'Overview');
    assert.deepEqual(
      names,
      [...names].sort((a, b) => a.localeCompare(b)),
      g.group,
    );
    assert.ok(g.entries.length <= 9, g.group + ' is not too long');
  }
});

test('a group of one page is that page', () => {
  const sees =
    (...p) =>
    (x) =>
      p.includes(x);
  assert.deepEqual(
    mine(USER, sees('Main', 'Projects', 'Network')).map((x) => x.group || x.page),
    ['Main', 'Projects', 'Network'],
  );
  assert.deepEqual(
    mine(USER, sees('Main', 'Databases', 'Applications')).map((x) => x.group || x.page),
    ['Main', 'Databases'],
  ); // no overview of one thing
  const two = mine(USER, sees('Databases', 'Kubernetes', 'Applications'));
  assert.deepEqual(
    two[0].entries.map((x) => x.label),
    ['Overview', 'Databases', 'Kubernetes'],
  );
  assert.equal(mine(USER, () => true).find((x) => x.group === 'Applications').entries.length, APPS.length + 1);
  assert.deepEqual(
    mine(ADMIN, sees('Places', 'NetAdmin', 'Dns')).map((x) => x.group || x.page),
    ['Places', 'Network'],
  ); // someone whose group manages two menus
});

test('a closed group says what waits inside', () => {
  const g = USER.find((x) => x.group === 'Requests');
  assert.deepEqual(waiting(g, { toAnswer: 2, demBadge: 1 }), { n: 3, says: 'Approvals: 2 to answer, IT demands: 1 to answer' });
  assert.deepEqual(waiting(g, { toAnswer: '', demBadge: '' }), { n: 0, says: '' });
});
