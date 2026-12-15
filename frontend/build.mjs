// npm run build: writes the finished interface in ../itfactory/static
import fs from 'fs';
import crypto from 'crypto';
import * as esbuild from 'esbuild';
import './compile.mjs';
const OUT = '../itfactory/static/';
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const r = await esbuild.build({
  entryPoints: ['src/app.js'],
  bundle: true,
  minify: true,
  write: false,
  define: { 'process.env.NODE_ENV': '"production"' },
  target: 'es2020',
  charset: 'utf8',
  legalComments: 'none',
});
const js = r.outputFiles[0].text,
  css = fs.readFileSync('src/app.css', 'utf8');
fs.copyFileSync('node_modules/@fontsource-variable/onest/files/onest-latin-wght-normal.woff2', OUT + 'onest.woff2');
fs.copyFileSync('node_modules/@fontsource-variable/jetbrains-mono/files/jetbrains-mono-latin-wght-normal.woff2', OUT + 'jetbrains-mono.woff2');
for (const w of ['400', '700']) fs.copyFileSync('node_modules/@fontsource/atkinson-hyperlegible/files/atkinson-hyperlegible-latin-' + w + '-normal.woff2', OUT + 'atkinson-' + w + '.woff2');
fs.writeFileSync(OUT + 'app.js', js);
fs.writeFileSync(OUT + 'app.css', css);
const v = (t) => crypto.createHash('sha256').update(t).digest('hex').slice(0, 10);
fs.writeFileSync(
  OUT + 'index.html',
  `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Sign in</title>
<link rel="icon" href="/static/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/static/app.css?v=${v(css)}">
</head>
<body><div id="app"></div><noscript>This application needs JavaScript.</noscript><script src="/static/app.js?v=${v(js)}"></script></body>
</html>
`,
);
fs.writeFileSync(
  OUT + 'icon.svg',
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#2346e8"/><path d="M11 15v-3a5 5 0 0 1 10 0v3" fill="none" stroke="#fff" stroke-width="2.4"/><rect x="8.5" y="15" width="15" height="10" rx="2.4" fill="#fff"/></svg>\n',
);
console.log('app.js ' + (js.length / 1024).toFixed(0) + ' KB');
