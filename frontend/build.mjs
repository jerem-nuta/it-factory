// npm run build: writes the finished interface in ../itfactory/static
import fs from 'fs';
import crypto from 'crypto';
import * as esbuild from 'esbuild';
import './compile.mjs';
const OUT = '../itfactory/static/';
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const bundle = async (entry) =>
  (
    await esbuild.build({
      entryPoints: [entry],
      bundle: true,
      minify: true,
      write: false,
      define: { 'process.env.NODE_ENV': '"production"' },
      target: 'es2020',
      charset: 'utf8',
      legalComments: 'none',
    })
  ).outputFiles[0].text;
const js = await bundle('src/app.js'),
  demo = await bundle('src/demo.js'),
  css = fs.readFileSync('src/app.css', 'utf8');
const FONTS = {
  'onest.woff2': 'node_modules/@fontsource-variable/onest/files/onest-latin-wght-normal.woff2',
  'jetbrains-mono.woff2': 'node_modules/@fontsource-variable/jetbrains-mono/files/jetbrains-mono-latin-wght-normal.woff2',
  'atkinson-400.woff2': 'node_modules/@fontsource/atkinson-hyperlegible/files/atkinson-hyperlegible-latin-400-normal.woff2',
  'atkinson-700.woff2': 'node_modules/@fontsource/atkinson-hyperlegible/files/atkinson-hyperlegible-latin-700-normal.woff2',
};
for (const [name, from] of Object.entries(FONTS)) fs.copyFileSync(from, OUT + name);
fs.writeFileSync(OUT + 'app.js', js);
fs.writeFileSync(OUT + 'demo.js', demo);
fs.writeFileSync(OUT + 'app.css', css);
const v = (t) => crypto.createHash('sha256').update(t).digest('hex').slice(0, 10);
const page = (title, script) => `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>${title}</title>
<link rel="icon" href="/static/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/static/app.css?v=${v(css)}">
</head>
<body><div id="app"></div><noscript>This application needs JavaScript.</noscript><script src="/static/${script}?v=${v(script === 'app.js' ? js : demo)}"></script></body>
</html>
`;
fs.writeFileSync(OUT + 'index.html', page('Sign in', 'app.js'));
// the demo (Open the demo, in the menu): the same interface, answered in the browser from the recordings of a sample lab
fs.writeFileSync(OUT + 'demo.html', page('Demo', 'demo.js'));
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
console.log('app.js ' + (js.length / 1024).toFixed(0) + ' KB, demo.js ' + (demo.length / 1024).toFixed(0) + ' KB');
