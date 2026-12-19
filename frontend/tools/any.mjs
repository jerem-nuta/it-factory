// How much of the interface is not typed yet: every "any" and every "!" (a value said to be there), counted in the code itself.
//   node tools/any.mjs            fails when there are more than in any-budget.json: new code is typed
//   node tools/any.mjs --write    after typing some: the budget goes down to what is left (never up)
import fs from 'fs';
import path from 'path';
import ts from 'typescript';

const SRC = new URL('../src/', import.meta.url).pathname,
  BUDGET = new URL('../any-budget.json', import.meta.url).pathname;
const files = [];
const walk = (d) => {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p);
    else if (/\.tsx?$/.test(e.name) && e.name !== 'answers.ts') files.push(p); // answers.ts is generated: its "any" are answers no test has seen
  }
};
walk(SRC);
const now = { any: 0, sure: 0, files: {} };
for (const f of files.sort()) {
  const sf = ts.createSourceFile(f, fs.readFileSync(f, 'utf8'), ts.ScriptTarget.ES2022, false, f.endsWith('x') ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  let any = 0,
    sure = 0;
  const look = (n) => {
    if (n.kind === ts.SyntaxKind.AnyKeyword) any++;
    if (ts.isNonNullExpression(n)) sure++;
    ts.forEachChild(n, look);
  };
  look(sf);
  now.any += any;
  now.sure += sure;
  if (any + sure) now.files[path.relative(SRC, f)] = [any, sure];
}
const had = fs.existsSync(BUDGET) ? JSON.parse(fs.readFileSync(BUDGET, 'utf8')) : null;
if (process.argv.includes('--write')) {
  if (had && (now.any > had.any || now.sure > had.sure)) {
    console.error(`More than before: any ${had.any} -> ${now.any}, "!" ${had.sure} -> ${now.sure}. The budget only goes down.`);
    process.exit(1);
  }
  fs.writeFileSync(BUDGET, JSON.stringify(now, null, 1) + '\n');
  console.log(`any: ${now.any}, "!": ${now.sure}, in ${Object.keys(now.files).length} of ${files.length} files. Written.`);
} else if (!had) {
  console.error('No any-budget.json: node tools/any.mjs --write');
  process.exit(1);
} else {
  const worse = Object.entries(now.files).filter(([f, [a, s]]) => a > (had.files[f]?.[0] ?? 0) || s > (had.files[f]?.[1] ?? 0));
  console.log(`any: ${now.any} (budget ${had.any}), "!": ${now.sure} (budget ${had.sure})`);
  if (now.any > had.any || now.sure > had.sure) {
    for (const [f, [a, s]] of worse) console.error(`  ${f}: any ${had.files[f]?.[0] ?? 0} -> ${a}, "!" ${had.files[f]?.[1] ?? 0} -> ${s}`);
    console.error('New code is typed: give these their types (or, after typing something else: node tools/any.mjs --write).');
    process.exit(1);
  }
}
