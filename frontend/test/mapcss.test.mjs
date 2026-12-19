// 2.5f: the lists of the map of the whole company can be read in Dark and in Day (Jerem, 19 December 09:01: the options of Group by were white on white).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const css = fs.readFileSync(new URL('../src/app.css', import.meta.url), 'utf8');

test('the options of a list on the map take the colours of the map', () => {
  assert.match(css, /\.wm select option\{background:var\(--m-card\);color:var\(--m-ink\)\}/);
  assert.match(css, /\.wm\{color-scheme:dark\}\s*\.wm\[data-map="day"\]\{color-scheme:light\}/);
});
