// npm run build: writes the finished interface in ../itfactory/static
import fs from 'fs';
import crypto from 'crypto';
import * as esbuild from 'esbuild';
const OUT = '../itfactory/static/';
const SAME = { bundle: true, minify: true, jsx: 'automatic', target: 'es2022', charset: 'utf8', legalComments: 'none', define: { 'process.env.NODE_ENV': '"production"' }, logLevel: 'warning' };
const hash = (t) => crypto.createHash('sha256').update(t).digest('hex').slice(0, 10);
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });

const FONTS = {
  'onest.woff2': 'node_modules/@fontsource-variable/onest/files/onest-latin-wght-normal.woff2',
  'jetbrains-mono.woff2': 'node_modules/@fontsource-variable/jetbrains-mono/files/jetbrains-mono-latin-wght-normal.woff2',
  'atkinson-400.woff2': 'node_modules/@fontsource/atkinson-hyperlegible/files/atkinson-hyperlegible-latin-400-normal.woff2',
  'atkinson-700.woff2': 'node_modules/@fontsource/atkinson-hyperlegible/files/atkinson-hyperlegible-latin-700-normal.woff2',
};
for (const [name, from] of Object.entries(FONTS)) fs.copyFileSync(from, OUT + name);
const css = (await esbuild.transform(fs.readFileSync('src/app.css', 'utf8') + '\n' + fs.readFileSync('src/ui.css', 'utf8'), { loader: 'css', minify: true, target: 'es2022' })).code;
fs.writeFileSync(OUT + 'app.css', css);

// The interface: one file to start, then one for each page, read when it is opened. Their names say what they hold, so a browser keeps them for good.
const app = await esbuild.build({ ...SAME, entryPoints: ['src/main.tsx'], splitting: true, format: 'esm', outdir: OUT, entryNames: 'app-[hash]', chunkNames: 'p-[name]-[hash]', metafile: true });
const start = Object.entries(app.metafile.outputs)
  .find(([, x]) => x.entryPoint === 'src/main.tsx')[0]
  .split('/')
  .pop();
// The demo (Open the demo, in the menu): the same interface, answered in the browser from the recordings of a sample lab, in one file.
const demo = (await esbuild.build({ ...SAME, entryPoints: ['src/demo.tsx'], format: 'iife', write: false })).outputFiles[0].text;
fs.writeFileSync(OUT + 'demo.js', demo);

const page = (title, script) => `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>${title}</title>
<link rel="icon" href="/static/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/static/app.css?v=${hash(css)}">
</head>
<body><div id="app"></div><noscript>This application needs JavaScript.</noscript>${script}</body>
</html>
`;
fs.writeFileSync(OUT + 'index.html', page('Sign in', `<script type="module" src="/static/${start}"></script>`));
fs.writeFileSync(OUT + 'demo.html', page('Demo', `<script src="/static/demo.js?v=${hash(demo)}"></script>`));
// the same demo in one file that opens with no server: samples/it-factory-demo.html (fonts, styles, code and data inside)
const rec = (role) => JSON.parse(fs.readFileSync('../itfactory/demo/' + role + '.json', 'utf8'));
const inline = (s) => s.replace(/<\/(script)/gi, '<\\/$1').replace(/<!--/g, '<\\!--');
const data = inline(JSON.stringify({ admin: rec('admin'), user: rec('user'), maint: rec('maint') }));
const css1 = css.replace(/url\(\/static\/([a-z0-9-]+\.woff2)\)/g, (m, f) => 'url(data:font/woff2;base64,' + fs.readFileSync(FONTS[f]).toString('base64') + ')');
fs.writeFileSync(
  '../samples/it-factory-demo.html',
  `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IT Factory demo</title>
<style>${css1}</style>
</head>
<body><div id="app"></div><noscript>This demo needs JavaScript.</noscript>
<script>window.IT_FACTORY_DEMO=${data};</script>
<script>${inline(demo)}</script>
</body>
</html>
`,
);
fs.writeFileSync(
  OUT + 'icon.svg',
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#2346e8"/><path d="M11 15v-3a5 5 0 0 1 10 0v3" fill="none" stroke="#fff" stroke-width="2.4"/><rect x="8.5" y="15" width="15" height="10" rx="2.4" fill="#fff"/></svg>\n',
);
const kb = (n) => (n / 1024).toFixed(0) + ' KB';
const size = (f) => app.metafile.outputs[Object.keys(app.metafile.outputs).find((x) => x.endsWith('/' + f))].bytes;
console.log(`${Object.keys(app.metafile.outputs).length} files, ${start} ${kb(size(start))}; demo.js ${kb(demo.length)}; app.css ${kb(css.length)}`);
