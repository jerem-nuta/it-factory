// Turns pages/*.html into src/templates.js.
// A page is plain HTML with {{value}}, <sc-if value="{{x}}"> and <sc-for list="{{xs}}" as="x">.
import fs from 'fs';
const VOID = new Set(['input', 'br', 'img', 'hr']);
const ATTR = {
  for: 'htmlFor',
  class: 'className',
  'stroke-width': 'strokeWidth',
  'stroke-linecap': 'strokeLinecap',
  'stroke-linejoin': 'strokeLinejoin',
  viewbox: 'viewBox',
  'vector-effect': 'vectorEffect',
};
const ent = (s) =>
  s
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, '&');
function parse(src, name) {
  const re = /<!--[\s\S]*?-->|<\/([a-z0-9-]+)\s*>|<([a-z0-9-]+)((?:\s+[^\s=>/]+(?:="[^"]*")?)*)\s*(\/?)>/gi;
  const root = { tag: '#', kids: [] },
    st = [root];
  let last = 0,
    m;
  const text = (t) => {
    if (!t || /^\s*\n\s*$/.test(t)) return;
    st.at(-1).kids.push({ text: ent(t.replace(/\s*\n\s*/g, ' ')) });
  };
  while ((m = re.exec(src))) {
    text(src.slice(last, m.index));
    last = re.lastIndex;
    if (m[0].startsWith('<!--')) continue;
    if (m[1]) {
      const top = st.pop();
      if (top.tag !== m[1]) throw Error(`${name}: </${m[1]}> closes <${top.tag}> near ${src.slice(Math.max(0, m.index - 120), m.index + 20)}`);
    } else {
      const attrs = {};
      for (const a of m[3].matchAll(/([^\s=]+)(?:="([^"]*)")?/g)) attrs[a[1]] = a[2] ?? true;
      const n = { tag: m[2], attrs, kids: [] };
      st.at(-1).kids.push(n);
      if (!m[4] && !VOID.has(m[2])) st.push(n);
    }
  }
  text(src.slice(last));
  if (st.length !== 1) throw Error(name + ': unclosed ' + st.at(-1).tag);
  return root;
}
const path = (p, scope) => {
  p = p.trim();
  if (/^(true|false|\d+)$/.test(p)) return p;
  const [a, ...r] = p.split('.'),
    b = scope.includes(a) ? '_' + a : 'v.' + a;
  return b + r.map((x) => '?.' + x).join('');
};
function interp(s, scope) {
  const w = s.match(/^\{\{([^}]*)\}\}$/);
  if (w) return path(w[1], scope);
  return (
    s
      .split(/(\{\{[^}]*\}\})/)
      .filter(Boolean)
      .map((x) => (x.startsWith('{{') ? `(${path(x.slice(2, -2), scope)}??'')` : JSON.stringify(ent(x))))
      .join('+') || '""'
  );
}
function css(s) {
  const o = {};
  for (const d of s.split(';')) {
    const i = d.indexOf(':');
    if (i < 0) continue;
    o[
      d
        .slice(0, i)
        .trim()
        .replace(/-([a-z])/g, (_, c) => c.toUpperCase())
    ] = d.slice(i + 1).trim();
  }
  return o;
}
function gen(n, scope) {
  if (n.text !== undefined)
    return n.text
      .split(/(\{\{[^}]*\}\})/)
      .filter(Boolean)
      .map((x) => (x.startsWith('{{') ? path(x.slice(2, -2), scope) : JSON.stringify(x)))
      .join(',');
  if (n.tag === 'sc-if') return `(${interp(n.attrs.value, scope)})?h(F,null,${kids(n, scope)}):null`;
  if (n.tag === 'sc-for') {
    const a = n.attrs.as;
    return `(${interp(n.attrs.list, scope)}||[]).map((_${a},_i)=>h(F,{key:_i},${kids(n, [...scope, a])}))`;
  }
  const p = [];
  for (const [k, val] of Object.entries(n.attrs)) {
    if (val === true) {
      p.push(`${JSON.stringify(k)}:true`);
      continue;
    }
    if (k === 'style') {
      p.push(
        `style:{${Object.entries(css(val))
          .map(([a, b]) => JSON.stringify(a) + ':' + (b.includes('{{') ? interp(b, scope) : JSON.stringify(b)))
          .join(',')}}`,
      );
      continue;
    }
    const key = ATTR[k.toLowerCase()] || k;
    if (key === 'href' && /^[A-Z][A-Za-z]+$/.test(val)) {
      p.push(`href:${JSON.stringify('#' + val)}`);
      continue;
    } // another page
    p.push(`${JSON.stringify(key)}:${val.includes('{{') ? interp(val, scope) : JSON.stringify(ent(val))}`);
  }
  const k = kids(n, scope);
  return `h(${JSON.stringify(n.tag)},{${p.join(',')}}${k ? ',' + k : ''})`;
}
const kids = (n, scope) => n.kids.map((k) => gen(k, scope)).join(',');
let out = "// Made by compile.mjs from pages/*.html. Do not edit.\nimport React from 'react';const h=React.createElement,F=React.Fragment;\n";
for (const f of fs
  .readdirSync('pages')
  .filter((x) => x.endsWith('.html'))
  .sort()) {
  const name = f.replace('.html', '');
  out += `export const ${name}=(v)=>${gen(parse(fs.readFileSync('pages/' + f, 'utf8'), name).kids[0], [])};\n`;
}
fs.writeFileSync('src/templates.js', out);
