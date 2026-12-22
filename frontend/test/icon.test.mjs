// 2.6j: the icons an admin chooses (Jerem, 22 December 2026, 18:43): the border that goes, the initials without a picture, and which tool a file is for.
import assert from 'node:assert/strict';
import test from 'node:test';
import { load } from './load.mjs';

const { guess, initials, inside } = await load('../src/core/icon.ts');
const paint = (w, h, bg, x0, y0, x1, y1, c) => {
  const d = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) d.set(x >= x0 && x < x1 && y >= y0 && y < y1 ? c : bg, (y * w + x) * 4);
  return d;
};

test('a transparent or white border goes, a tile of another colour stays whole', () => {
  assert.deepEqual(inside(paint(20, 10, [0, 0, 0, 0], 5, 2, 9, 8, [200, 0, 0, 255]), 20, 10), { x: 5, y: 2, w: 4, h: 6 });
  assert.deepEqual(inside(paint(20, 10, [253, 254, 253, 255], 5, 2, 9, 8, [0, 0, 90, 255]), 20, 10), { x: 5, y: 2, w: 4, h: 6 });
  assert.deepEqual(inside(paint(20, 10, [90, 70, 220, 255], 5, 2, 9, 8, [255, 255, 255, 255]), 20, 10), { x: 0, y: 0, w: 20, h: 10 });
  assert.deepEqual(inside(paint(6, 6, [255, 255, 255, 255], 0, 0, 0, 0, [0, 0, 0, 0]), 6, 6), { x: 0, y: 0, w: 6, h: 6 }); // nothing in it: as it is
});

test('initials', () => {
  assert.deepEqual(['AWX', 'Argo CD', 'GitLab', 'Vault, OpenBao', 'kubectl', '', 'awx-1.lab'].map(initials), ['AWX', 'AC', 'Gi', 'VO', 'ku', '?', 'A1']);
});

test('a file goes to the tool of its name, the longest name first', () => {
  const all = [
    ['awx', 'AWX'],
    ['postgresql', 'PostgreSQL'],
    ['gitlab', 'GitLab'],
    ['argocd', 'Argo CD'],
    ['opentofu', 'OpenTofu'],
    ['mysql', 'MySQL'],
    ['sqlserver', 'SQL Server'],
    ['nexus', 'Nexus Repository'],
  ].map(([key, label]) => ({ key, label }));
  const to = (f) => guess(f, all);
  assert.deepEqual(
    ['awx.png', 'PostgreSQL_elephant.jpg', 'postgres.webp', 'gitlab-logo-500.png', 'Argo CD.png', 'tofu.png', 'sql server 2022.png', 'nexus3.png', 'photo.png', 'terraform.png'].map(to),
    ['awx', 'postgresql', 'postgresql', 'gitlab', 'argocd', 'opentofu', 'sqlserver', 'nexus', '', ''],
  );
});
