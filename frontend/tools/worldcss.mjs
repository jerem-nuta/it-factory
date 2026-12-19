// 2.3c: writes the look of the map of the whole company (src/world.js) into src/app.css, between its markers.
// node tools/worldcss.mjs (from the frontend folder), then npm run build. The pages allow no inline style element.
import fs from 'fs';
const MONO = "'JetBrains Mono', Consolas, monospace";
const VARS = JSON.parse(fs.readFileSync(new URL('./worldvars.json', import.meta.url)));
const CSS =
  '.wm{' +
  Object.entries(VARS)
    .map(([k, v]) => '--m-' + k + ':' + v[0])
    .join(';') +
  '}.wm[data-map="day"]{' +
  Object.entries(VARS)
    .map(([k, v]) => '--m-' + k + ':' + v[1])
    .join(';') +
  '}' +
  '.wm{background:var(--m-bg);color:var(--m-ink);border-radius:18px;display:flex;flex-direction:column;min-height:640px;overflow:hidden;font-size:15px;line-height:1.45}' +
  '.wm *{box-sizing:border-box}.wm{color-scheme:dark}.wm[data-map="day"]{color-scheme:light}.wm select option{background:var(--m-card);color:var(--m-ink)}.wm button{font:inherit;color:inherit;cursor:pointer}.wm button:disabled{cursor:default;opacity:.45}' +
  '.wm :focus-visible{outline:2px solid var(--m-sel);outline-offset:2px}' +
  '.wm-top{display:flex;flex-direction:column;gap:8px;padding:14px 16px;border-bottom:1px solid var(--m-line)}' +
  '.wm-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px}' +
  '.wm-seg{display:inline-flex;gap:2px;padding:3px;border-radius:12px;background:var(--m-card);border:1px solid var(--m-line)}' +
  '.wm-seg button{min-height:34px;padding:0 12px;border:0;border-radius:9px;background:transparent;font-size:14px;font-weight:500}' +
  '.wm-seg button[aria-pressed="true"]{background:var(--m-sel);color:var(--m-bg);font-weight:650}' +
  '.wm-btn{display:inline-flex;align-items:center;gap:8px;min-height:36px;padding:0 12px;border-radius:10px;border:1px solid var(--m-line);background:var(--m-card);font-size:14px;font-weight:600}' +
  '.wm-crumb{border:0;background:transparent;padding:4px 6px;border-radius:8px;font-weight:600;color:var(--m-sel)}' +
  '.wm-crumb[aria-current="page"]{color:var(--m-ink);cursor:default}' +
  '.wm-body{flex:1;display:flex;min-height:0}' +
  '.wm-canvas{flex:1;min-width:0;position:relative;padding:18px;overflow:auto;animation:wm-in .22s ease-out}' +
  '@keyframes wm-in{from{opacity:0;transform:scale(.985)}to{opacity:1;transform:none}}' +
  '@media (prefers-reduced-motion:reduce){.wm-canvas{animation:none}.wm-dot{display:none}}' +
  '.wm-side{width:340px;flex:none;border-left:1px solid var(--m-line);padding:16px;overflow:auto;display:flex;flex-direction:column;gap:12px}' +
  '@media (max-width:1100px){.wm-body{flex-direction:column}.wm-side{width:auto;border-left:0;border-top:1px solid var(--m-line)}}' +
  '.wm-wires{position:absolute;left:0;top:0;pointer-events:none;overflow:visible;z-index:0}' +
  '.wm-layer{position:relative;z-index:1}' +
  '.wm-box{display:flex;align-items:center;gap:10px;width:100%;min-height:58px;padding:8px 12px;border-radius:12px;border:1px solid var(--m-line);background:var(--m-card);text-align:left}' +
  '.wm-box:hover{border-color:var(--m-sel)}.wm-box.sel{border-color:var(--m-sel);box-shadow:0 0 0 4px var(--m-glow)}' +
  '.wm-box.locked{background:var(--m-locked);border-style:dashed;border-color:var(--m-locked-line);cursor:default}' +
  '.wm-box.group{background:var(--m-group)}.wm-box.dim{opacity:.38}' +
  '.wm-bn{display:block;font-weight:650;overflow-wrap:anywhere;line-height:1.25}.wm-bs{display:block;font-size:13px;color:var(--m-muted);overflow-wrap:anywhere}' +
  '.wm-dotk{width:9px;height:9px;border-radius:50%;flex:none;margin-left:auto}' +
  '.wm-card{border:1px solid var(--m-line);background:var(--m-card);border-radius:14px;padding:12px 14px}' +
  '.wm-band{border:1px dashed var(--m-band-line);background:var(--m-band);border-radius:16px;padding:12px}' +
  '.wm-alien{border:1.5px dashed var(--m-sel);background-image:radial-gradient(circle at 23px 31px,var(--m-line) 1.2px,transparent 1.7px),radial-gradient(circle at 97px 148px,var(--m-line) 1px,transparent 1.5px),radial-gradient(circle at 171px 12px,var(--m-line) 0.9px,transparent 1.4px),radial-gradient(circle at 214px 203px,var(--m-line) 1.4px,transparent 1.9px),radial-gradient(circle at 289px 87px,var(--m-line) 1.1px,transparent 1.6px),radial-gradient(circle at 331px 241px,var(--m-line) 0.9px,transparent 1.4px),radial-gradient(circle at 58px 262px,var(--m-line) 1.3px,transparent 1.8px),radial-gradient(circle at 262px 166px,var(--m-line) 0.8px,transparent 1.3px),radial-gradient(circle at 141px 226px,var(--m-line) 1px,transparent 1.5px);background-size:347px 283px}' +
  // 2.5d: Prism Central, then vCenter, then the clusters they manage: each level one step to the right, with a line down from its manager
  '.wm-tree{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}' +
  '.wm-tree .wm-tree{margin:8px 0 0 20px;padding-left:16px;border-left:2px solid var(--m-line)}' +
  '.wm-tree .wm-tree>li{position:relative}.wm-tree .wm-tree>li:before{content:"";position:absolute;left:-16px;top:29px;width:16px;border-top:2px solid var(--m-line)}' +
  '.wm-tree.wide{gap:18px}.wm-tree.wide>li>:first-child{max-width:420px}' +
  '.wm-tree.wide>li>.wm-tree{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px 14px;align-items:start}' +
  '.wm-tree.wide>li>.wm-tree>li:before{display:none}' + // side by side: a line between two of them would say that one manages the other
  '.wm-h{margin:0;font-size:13px;font-weight:650;letter-spacing:.04em;text-transform:uppercase;color:var(--m-muted)}' +
  '.wm-muted{color:var(--m-muted);font-size:14px}' +
  '.wm-chip{display:inline-flex;align-items:center;gap:6px;min-height:24px;padding:0 9px;border-radius:999px;font-size:12.5px;font-weight:600;background:var(--m-group);white-space:nowrap}' +
  '.wm-warn{background:var(--m-warn-bg);color:var(--m-warn-ink)}' +
  '.wm-bar{display:block;height:6px;border-radius:3px;background:var(--m-track);overflow:hidden}.wm-bar>span{display:block;height:100%;border-radius:3px}' +
  '.wm table{border-collapse:collapse;width:100%}.wm th,.wm td{padding:8px 10px;border-bottom:1px solid var(--m-line);text-align:left;vertical-align:top;font-size:14px}' +
  '.wm th{font-weight:600;color:var(--m-muted)}' +
  '.wm-acc{border:1px solid var(--m-line);border-radius:12px;background:var(--m-card);overflow:hidden}' +
  '.wm-acc>button{display:flex;align-items:center;gap:10px;width:100%;min-height:46px;padding:0 12px;border:0;background:transparent;text-align:left;font-weight:600}' +
  '.wm-acc>div{padding:4px 12px 12px;font-size:14px}' +
  '.wm-rack{width:260px;border:2px solid var(--m-line);border-radius:10px;background:var(--m-rack);padding:6px}' +
  '.wm-u{display:flex;align-items:center;gap:8px;font-family:' +
  MONO.replace(/'/g, '"') +
  ';font-size:11px;color:var(--m-muted)}' +
  '.wm-goto{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.45);display:flex;align-items:flex-start;justify-content:center;padding-top:10vh}' +
  '.wm-goto>div{width:min(640px,92vw);border-radius:16px;background:var(--m-card);border:1px solid var(--m-line);box-shadow:0 20px 60px rgba(0,0,0,.35);overflow:hidden}' +
  '.wm-goto input{width:100%;height:56px;border:0;border-bottom:1px solid var(--m-line);padding:0 18px;font:inherit;font-size:17px;background:transparent;color:var(--m-ink)}' +
  '.wm-hit{display:flex;align-items:center;gap:10px;width:100%;min-height:48px;padding:6px 16px;border:0;background:transparent;text-align:left}' +
  '.wm-hit[aria-selected="true"]{background:var(--m-glow)}';

const file = new URL('../src/app.css', import.meta.url);
const A = '/* map of the whole company: start */',
  B = '/* map of the whole company: end */';
let t = fs.readFileSync(file, 'utf8');
const i = t.indexOf(A),
  j = t.indexOf(B);
t = (i >= 0 ? t.slice(0, i) + t.slice(j + B.length) : t).trimEnd() + '\n' + A + '\n' + CSS.replace(/}/g, '}\n') + B + '\n';
fs.writeFileSync(file, t);
console.log('app.css: ' + CSS.length + ' characters of the map');
