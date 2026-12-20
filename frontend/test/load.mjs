// 2.5g: the screens are TypeScript. A test takes a module as the browser gets it: built by esbuild, the same tool as `npm run build`.
import { build } from 'esbuild';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'itf-test-'));
let n = 0;

export async function load(file) {
  const out = path.join(dir, `m${n++}.mjs`);
  await build({
    entryPoints: [new URL(file, import.meta.url).pathname],
    bundle: true,
    format: 'esm',
    platform: 'neutral',
    jsx: 'automatic',
    outfile: out,
    logLevel: 'silent',
    mainFields: ['module', 'main'],
  });
  return import(out);
}
