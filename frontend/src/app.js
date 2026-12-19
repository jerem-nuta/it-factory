// The interface of IT Factory. Pages are in ../pages, this file says what they show and do.
// The server decides everything: what is hidden here is refused there too.
import React from 'react';
import { createRoot } from 'react-dom/client';
import qrcode from 'qrcode-generator';
import * as T from './templates.js';
import { parseModel, findOps, setPath, closure, under, modelLink, SAMPLES } from './models.js';
import { workbook } from './xlsx.js';
import { MapView, linksOf, impact, startOrder, loopsOf, icon, TYPES, around, hiddenNear, setIconOf, ICONS, shapeOf } from './map.js';
import { startPlan } from './startplan.js';
import { LevelMap } from './levels.js';
import { RunView, NeedView, TalkView, ClusterPage, VmPage, capLines } from './views22.js';
import { WorldMap } from './world.js';
import { TwoCards } from './worldapps.js';
import { PlacesEditor } from './places.js';
import { DrView } from './dr.js';
import { StorageView, BackupsView } from './stores.js';
import { SecurityView } from './security.js';
import { VcenterSetup, PortGroupsView } from './vcenter.js';
import { NdbSetup } from './ndb.js';
import { NdbPage, ndbChips } from './ndbpage.js';
import { NsxPage } from './nsxpage.js';
import { AppPage } from './apppage.js';
import { ReadLists, VolumeGroups } from './volumes.js';
import { BusinessView } from './business.js';
import { BreakGlassView } from './breakglass.js';
import { KeysView, ReadonlyAsks, ReadonlyServers, LockedPage, roBanner } from './keys.js';
import { PitrView } from './pitr.js';
import { DrillCard } from './drill.js';
import { CloudsView, MyCloudsView, KubeconfigsView, kubeBanner } from './clouds.js';
import { LintNote, lintFirst, filled, CheckView } from './lint.js';
import { FormFromSample } from './formsample.js';
import { ItopsView } from './itops.js';
import { OpsAskView } from './opsask.js';
import { Values, COMMAS, LINES } from './values.js';
import { ReadAll } from './readall.js';
import { StateChip, TwoViews, viewOf, VIEWS } from './twoviews.js';
import { certLink } from './kit.js';
const h = React.createElement;
// 2.3: the pages of the Maintenance view: for maintenance admins only (S.mv.on), whatever their role
const MAINT_PAGES = ['Deployment', 'MaintAdmins', 'Updates', 'Addons', 'Replication', 'Database', 'Minute', 'BreakGlass', 'Keys', 'Maintenance', 'Logs']; // 2.4b: Keys; 2.5f: Minute
const RED = [
  'FirstStart',
  'Operations', // 2.5a
  'Places',
  'Clouds', // 2.4c
  'AdPasswords',
  'ClusterDeploy',
  'DemandForms',
  'FreeSubnets',
  'ClusterNet',
  'Licences',
  'Vpcs',
  'Monitoring',
  'Dns',
  'ClusterNew',
  'Categories',
  'Types',
  'SubnetImport',
  'Teams',
  'CompAdmin',
  'CompEdit',
  'Export',
  'NetAdmin',
  'SubnetEdit',
  'General',
  'Settings',
  'Connection',
  'Groups',
  'CertAdmin',
  'EditAccount',
  'Activity',
];
const TITLES = {
  Security: 'Security',
  Operations: 'IT operations',
  Places: 'Places and links',
  Clouds: 'Clouds',
  MyClouds: 'My clouds',
  CheckFile: 'Check a file',
  BreakGlass: 'Break-glass export',
  Keys: 'Keys',
  Minute: 'Restore to any minute',
  Business: 'Business view',
  Storage: 'Storage',
  Backups: 'Backup and replication',
  Recovery: 'Disaster recovery',
  Deployment: 'Deployment and recovery',
  Logs: 'Logs',
  FirstStart: 'First start',
  MaintAdmins: 'Maintenance admins',
  MaintLocked: 'Maintenance',
  Demands: 'IT demands',
  SubnetAsk: 'Ask for a subnet',
  OpsAsk: 'IT demand',
  FreeSubnets: 'Free subnets',
  DemandForms: 'IT demand forms',
  MyText: 'Text size and font',
  MyAdPassword: 'My AD password',
  AdPasswords: 'AD passwords',
  ClusterDeploy: 'Cluster deployment',
  Addons: 'Add-ons',
  ClusterNet: 'Network of the nodes',
  Bookings: 'Cluster booking',
  Licences: 'Licences',
  Vpcs: 'VPCs and overlay',
  Monitoring: 'Logs and monitoring',
  Dns: 'DNS',
  MyCode: 'Phone code',
  Code: 'Sign in',
  Notice: 'Sign in',
  ClusterNew: 'New cluster',
  Categories: 'Categories',
  Types: 'Component types',
  Updates: 'Updates',
  Main: 'Vault',
  Environments: 'Environments',
  Certificates: 'Certificates',
  MySecrets: 'My secrets',
  Login: 'Sign in',
  Settings: 'Directories',
  Connection: 'Directory connection',
  Groups: 'Groups and rights',
  CertAdmin: 'Certificate requests',
  EditAccount: 'Edit account',
  General: 'General settings',
  Database: 'Database',
  Replication: 'Replication',
  Maintenance: 'Maintenance',
  Closed: 'Maintenance',
  Network: 'Network',
  NetAdmin: 'Network',
  SubnetEdit: 'Subnet',
  MySubnet: 'Subnet',
  Export: 'Export',
  ApiForms: 'API forms',
  FormEdit: 'Form',
  FormRun: 'Form',
  Activity: 'Activity',
  DepMap: 'Dependency map',
  CompPage: 'Component',
  CompAdmin: 'Components',
  CompEdit: 'Component',
  Approvals: 'Approvals',
  Teams: 'Teams',
  Projects: 'Projects',
  SubnetImport: 'Import subnets',
};

// ---------- what this browser knows
const NOBODY = () => ({
  book: { clusters: [], list: [], opts: [], maxDays: 30, today: '' },
  dem: { forms: [], list: [] },
  look: {},
  vpc: { list: [], externals: [], under: {} },
  ready: false,
  closed: null,
  role: '',
  me: { id: '', name: '' },
  toast: '',
  servers: [],
  accounts: [],
  secrets: [],
  certs: [],
  reqs: [],
  elements: [],
  subnets: [],
  dirs: [],
  map: {},
  people: [],
  models: [],
  apiEnvs: [],
  forms: [],
  calls: [],
  envNames: [],
  maint: { on: false },
  web: {},
  db: {},
  prevDb: null,
  totals: {},
  emergency: {},
  teams: [],
  myTeams: [],
  asks: [],
  projects: [],
  preqs: [],
  dreqs: [],
  manager: false,
  prefs: {},
  persons: [],
  scanFamilies: [],
  portNames: {},
  ops: {},
  projOpen: null,
  sel: '',
  srvSel: '',
  editId: null,
  curDir: '',
  netOpen: null,
  netIp: '',
  netEdit: null,
  formId: null,
  apiTab: 'forms',
  mapView: 'world', // 2.3c: the map of the whole company first (2.2: Where it runs)
  wmNav: null, // 2.3c: where the map of the whole company is, with Back and Forward
  over: null, // 2.2: the page of a cluster or a VM, on top of any page
  needCen: null,
  needHist: [],
  talkCen: null,
  talkHist: [],
  mapLv: null,
  mapSel: null,
  mapAlso: [],
  unfold: [],
  mapQ: '',
  mapOnly: [],
  mapEvery: false, // 2.0b: the map draws the links that other links already imply
  mapDrill: null, // 2.0b: looking inside, step by step: { steps: [{ id, kind }] }
  focus: null,
  compId: null,
  compEdit: null,
  compBack: 'CompAdmin', // where this person is in the pages
  fabEdit: null, // 2.0d: the switch fabric to open in Administration, Components
});
let S = { ...NOBODY(), app: 'IT Factory', pub: { dirs: [], maint: {}, emergency: false }, started: false, loginMsg: '' },
  root = null,
  toastTimer;
const set = (o) => {
  Object.assign(S, o);
  applyText();
  root && root.forceUpdate();
};
const toast = (t) => {
  set({ toast: t });
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => set({ toast: '' }), Math.max(3500, t.length * 70));
};
const go = (p) => {
  location.hash = p;
};
// Addresses that name what they show, so they work in a new tab, as a bookmark or sent to someone.
const compHref = (id) => '#CompPage/' + encodeURIComponent(id);
const mapHref = (id, lv) => '#DepMap/' + encodeURIComponent(id) + (lv && lv !== '1' ? '/' + lv : '');
const tabHref = (h_) => location.href.split('#')[0] + h_;
const me = () => S.me.id;
// 2.0b: what a person typed in a filter stays when they open an item, save it and come back (in this browser tab)
const KEPT = {};
const kept = (k, d) => {
  if (k in KEPT) return KEPT[k];
  try {
    const v = sessionStorage.getItem('itfactory.keep.' + k);
    if (v !== null) return (KEPT[k] = JSON.parse(v));
  } catch {
    // no storage here: kept in memory only
  }
  return d;
};
const forgetKept = () => {
  Object.keys(KEPT).forEach((k) => delete KEPT[k]);
  try {
    Object.keys(sessionStorage)
      .filter((k) => k.startsWith('itfactory.keep.'))
      .forEach((k) => sessionStorage.removeItem(k));
  } catch {
    // no storage here
  }
};
const keep = (k, v) => {
  KEPT[k] = v;
  try {
    sessionStorage.setItem('itfactory.keep.' + k, JSON.stringify(v));
  } catch {
    // no storage here: kept in memory only
  }
};
const uniq = (a) => [...new Set(a)];
// Versions, what each component runs
const VER_HINT = {
  AOS: '7.0.1',
  AHV: '10.0.1',
  'Prism Central': 'pc.2024.3.1',
  'Nutanix Central': '1.3',
  NCC: '5.1.1',
  NDB: '2.7',
  ESXi: '8.0 U3d',
  vCenter: '8.0 U3d',
  'Oracle Database': '19.25',
  'Oracle Grid Infrastructure': '19.25',
  Kubernetes: '1.31.4',
  NKP: '2.13.1',
  'Proxmox VE': '8.3.2',
};
const VER_PRODUCTS = [
  'AOS',
  'AHV',
  'Prism Central',
  'Nutanix Central',
  'NCC',
  'Foundation',
  'Objects',
  'Files',
  'NKP',
  'NDB',
  'ESXi',
  'vCenter',
  'NSX',
  'Hyper-V',
  'Proxmox VE',
  'Oracle Database',
  'Oracle Grid Infrastructure',
  'SQL Server',
  'PostgreSQL',
  'MySQL',
  'MariaDB',
  'MongoDB',
  'Kubernetes',
  'Operating system',
  'Other',
];
const VER_OF_TYPE = {
  'AHV cluster': ['AOS', 'AHV'],
  'Nutanix ESXi cluster': ['AOS', 'ESXi'],
  'Nutanix Hyper-V cluster': ['AOS', 'Hyper-V'],
  Node: ['AHV'],
  CVM: ['AOS'],
  'Prism Central': ['Prism Central'],
  'Nutanix Central': ['Nutanix Central'],
  'Database service': ['NDB'],
  'Object storage': ['Objects'],
  'VMware cluster': ['ESXi'],
  'ESXi host': ['ESXi'],
  vCenter: ['vCenter'],
  'NSX Manager': ['NSX'], // 2.5e
  'Windows failover cluster': ['Hyper-V'],
  'Proxmox cluster': ['Proxmox VE'],
  'Oracle RAC': ['Oracle Database', 'Oracle Grid Infrastructure'],
  'Oracle database': ['Oracle Database'], // 2.5e
  'SQL Server': ['SQL Server'],
  PostgreSQL: ['PostgreSQL'],
  MySQL: ['MySQL'],
  MariaDB: ['MariaDB'],
  MongoDB: ['MongoDB'],
  Kubernetes: ['Kubernetes'],
};
// versions compared part by part: 7.0.1 is newer than 7.0, pc.2024.3.1 newer than pc.2024.3, 8.0 U3d newer than 8.0 U3
const verParts = (v) => v.toLowerCase().match(/\d+|[a-z]+/g) || [];
const verCmp = (a, b) => {
  const x = verParts(a),
    y = verParts(b);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    const p = x[i],
      q = y[i];
    if (p === undefined) return -1;
    if (q === undefined) return 1;
    const n = /^\d/.test(p),
      m = /^\d/.test(q);
    if (n && m && +p !== +q) return +p - +q;
    if (n !== m) return n ? 1 : -1;
    if (!n && p !== q) return p < q ? -1 : 1;
  }
  return 0;
};
const verBad = (v) => !/^[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,39}$/.test(v.trim());
// The versions of a component, kept in meta.vers as product and version
// the usual products of a component: a node runs what its cluster is (AHV, Kubernetes, Proxmox VE...)
const verUsual = (c) => {
  if (c.kind !== 'Node') return VER_OF_TYPE[c.kind] || { 'Hyper-V host': ['Hyper-V'], 'RAC node': ['Oracle Database', 'Oracle Grid Infrastructure'] }[c.kind] || [];
  const cl = S.elements.find((x) => x.id === c.part);
  return !cl ? [] : isNx(cl) ? ['AHV'] : { 'Nutanix ESXi cluster': ['ESXi'], 'Nutanix Hyper-V cluster': ['Hyper-V'] }[cl.kind] || VER_OF_TYPE[cl.kind] || [];
};
const versOf = (c) => (((c && c.meta) || {}).vers ? c.meta.vers.map((x) => ({ p: x.product, v: x.version })) : []);
const verText = (c) =>
  versOf(c)
    .map((x) => x.p + ' ' + x.v + (((c.meta || {}).upd || {})[x.p] ? ' (' + c.meta.upd[x.p] + ' available)' : ''))
    .join('\n');
// people are known as login@directory; the directory is only shown when there are several
const short = (p) => (S.dirs.length > 1 ? p : (p || '').split('@')[0]);
const readOnly = () => S.maint.on && S.maint.mode === 'ro' && S.role === 'User';
const roToast = () => toast('Read only during maintenance');

// ---------- talking to the server
async function call(method, path, body, background) {
  const o = { method, headers: {}, credentials: 'same-origin' };
  let r;
  if (method !== 'GET') o.headers['X-It-Factory'] = '1';
  if (background) o.headers['X-It-Factory-Background'] = '1'; // 2.3: a read by itself does not keep the session open
  if (body instanceof FormData) o.body = body;
  else if (body !== undefined) {
    o.headers['Content-Type'] = 'application/json';
    o.body = JSON.stringify(body);
  }
  try {
    r = await fetch(path, o);
  } catch (e) {
    throw Error(S.app + ' does not answer. Check your connection.');
  }
  if (r.ok && !/json/.test(r.headers.get('content-type') || '')) return { blob: await r.blob(), name: (/filename="([^"]+)"/.exec(r.headers.get('content-disposition') || '') || [])[1] };
  let d = {};
  try {
    d = await r.json();
  } catch (e) {
    d = { error: 'The server answered ' + r.status + '.' };
  }
  if (r.ok) return d;
  if (r.status === 401 && path !== '/api/login') {
    if (S.ready) {
      signedOut();
      S.loginMsg = 'You were signed out. Sign in again.';
    }
    throw Error(d.error);
  }
  if (d.closed) set({ closed: d.closed, ready: true, role: 'User' });
  throw Object.assign(Error(d.error || 'Something went wrong.'), { status: r.status, data: d }); // 2.3c: the status, for a confirmation (409)
}
// a change: the server answers with the fresh content of every page
async function act(method, path, body, ok) {
  try {
    const d = await call(method, path, body);
    if (d.state) set(d.state);
    if (ok) toast(ok);
    return d;
  } catch (e) {
    toast(e.message);
    return null;
  }
}
async function load() {
  try {
    const d = await call('GET', '/api/state');
    set({ ...d, ready: true, closed: null });
    return true;
  } catch (e) {
    return false;
  }
}
function signedOut() {
  forgetKept();
  const { app, pub, started } = S;
  Object.keys(S).forEach((k) => delete S[k]);
  Object.assign(S, NOBODY(), { app, pub, started, loginMsg: '' });
  go('Login');
  set({});
}
async function signOut(e) {
  if (e) e.preventDefault();
  try {
    await call('POST', '/api/logout');
  } catch (x) {}
  await look();
  signedOut();
}
// The page asked for before signing in, such as a link to a component: kept for this tab, even through a sign-in provider.
const keepAfter = (h_) => {
  try {
    if (h_ && !/^(Login|Main|Code|Notice)?$/.test(h_)) sessionStorage.setItem('it-factory-after', h_);
  } catch (e) {}
};
// 2.3b: an admin lands on First start until it is hidden
const landing = () => (S.role === 'Admin' && S.firstStart ? 'FirstStart' : 'Main');
const takeAfter = () => {
  try {
    const h_ = sessionStorage.getItem('it-factory-after') || '';
    sessionStorage.removeItem('it-factory-after');
    return h_;
  } catch (e) {
    return '';
  }
};
async function look() {
  try {
    S.pub = await call('GET', '/api/public');
    S.app = S.pub.app;
  } catch (e) {
    S.loginMsg = e.message;
  }
}
// the groups of each directory, read once from the server
const GROUPS = {};
async function readGroups(id, q = '') {
  const d = await call('GET', '/api/dirs/' + id + '/groups?q=' + encodeURIComponent(q));
  if (!q) GROUPS[id] = d.groups;
  return d;
}
const isLdap = (d) => !/SAML|OpenID/.test(d.type);
// read again each time a page needs them: a group just created in the directory shows up without reloading the page
async function allGroups() {
  if (S.role !== 'Admin') return;
  await Promise.all(
    S.dirs
      .filter((d) => d.on && isLdap(d))
      .map((d) =>
        readGroups(d.id).catch(() => {
          if (!GROUPS[d.id]) GROUPS[d.id] = [];
        }),
      ),
  );
  set({});
}
const groupOpts = () => {
  const dn = (id) => (S.dirs.find((d) => d.id === id) || {}).name || '',
    all = new Map();
  Object.keys(S.map).forEach((k) => all.set(k, { id: k, name: gName(k), sub: dn(k.split('|')[0]) }));
  Object.entries(GROUPS).forEach(([id, l]) => l.forEach((g) => all.set(id + '|' + g.n, { id: id + '|' + g.n, name: g.n, sub: dn(id) })));
  return [...all.values()].sort((a, b) => a.name.localeCompare(b.name));
};

function copyText(text, what) {
  const ok = () => toast(what + ' copied');
  const old = () => {
    const t = document.createElement('textarea');
    t.value = text;
    t.style.position = 'fixed';
    t.style.opacity = '0';
    document.body.appendChild(t);
    t.select();
    let done = false;
    try {
      done = document.execCommand('copy');
    } catch (e) {}
    t.remove();
    done ? ok() : toast('Your browser blocked copying');
  };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(ok, old);
  else old();
}
// copy something the server has to send first. Safari only allows copying when the text is promised at once.
async function copyLater(get, what) {
  if (navigator.clipboard && window.ClipboardItem && /^((?!chrome|android).)*safari/i.test(navigator.userAgent)) {
    try {
      let got = true;
      await navigator.clipboard.write([
        new ClipboardItem({
          'text/plain': get().then((t) => {
            if (t === null) {
              got = false;
              throw Error('none');
            }
            return new Blob([t], { type: 'text/plain' });
          }),
        }),
      ]);
      if (got) toast(what + ' copied');
      return got;
    } catch (e) {
      return false;
    }
  }
  const t = await get();
  if (t === null) return false;
  copyText(t, what);
  return true;
}
function download(name, data) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(data instanceof Blob ? data : new Blob([data], { type: 'application/octet-stream' }));
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  toast(name + ' downloaded');
}
async function saveFrom(method, path, body) {
  try {
    const d = await call(method, path, body);
    download(d.name, d.blob || d.value);
    return true;
  } catch (e) {
    toast(e.message);
    return false;
  }
}
function pickFile(accept) {
  return new Promise((ok) => {
    const i = document.createElement('input');
    i.type = 'file';
    i.accept = accept;
    i.onchange = () => ok(i.files[0] || null);
    i.click();
  });
}
const form = (o) => {
  const f = new FormData();
  Object.entries(o).forEach(([k, v]) => {
    if (v !== null && v !== undefined) f.append(k, v);
  });
  return f;
};
function genPw(len = 24, sym = true) {
  const set_ = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789' + (sym ? '!#%+-=?@_' : ''),
    limit = 256 - (256 % set_.length);
  let o = '';
  while (o.length < len) {
    const b = crypto.getRandomValues(new Uint8Array(64));
    for (const x of b) if (x < limit && o.length < len) o += set_[x % set_.length];
  }
  return o;
}
const color = (p) => Array.from(p || '').map((c) => ({ c, k: /[0-9]/.test(c) ? '#2346e8' : /[A-Za-z]/.test(c) ? '#101a3a' : '#a34700' }));
const stepList = (steps) => steps.map((x) => ({ t: x.t, s: x.s, k: x.ok === true ? '#0b6b4a' : x.ok === false ? '#9b1219' : '#6b5552' }));
// 2.4f: the first server of a directory whose certificate IT Factory does not trust, as address:port, for "Look at its
// certificates". StartTLS starts on the LDAP port: its certificates are read on 636, where a domain controller sends the same.
const untrustedAt = (text, d) => {
  const m = /([A-Za-z0-9._-]+): its certificate is not signed by a trusted CA/.exec(text || '');
  if (!m) return '';
  const set = ((d && d.servers) || []).map((x) => String(x).trim()).find((x) => x.split(':')[0].toLowerCase() === m[1].toLowerCase());
  return set && set.includes(':') && d.enc !== 'StartTLS' ? set : m[1] + ':636';
};

// ---------- base
// ---------- teams, approvals, projects: the server decides, these only say it in words
const HOURS = [
  [1, '1 hour'],
  [4, '4 hours'],
  [8, '8 hours'],
  [24, '1 day'],
  [168, '1 week'],
];
const howLong = (n) => (HOURS.find((x) => x[0] === n) || [0, n + ' hours'])[1];
const teamName = (id) => (S.teams.find((x) => x.id === id) || {}).name;
const whoAnswers = (a) => (a.approval && a.approval.by && teamName(a.approval.by)) || 'Admins';
const personName = (id) => (S.persons.find((x) => x.id === id) || {}).name || short(id);
const clock = (ms) => {
  const d = new Date(ms),
    at = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === new Date().toDateString() ? at : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' }) + ', ' + at;
};
const sinceWhen = (ms) => (new Date(ms).toDateString() === new Date().toDateString() ? 'at ' : 'on ') + clock(ms);
const DAY = 864e5,
  day0 = () => {
    const d = new Date();
    d.setHours(12, 0, 0, 0);
    return d.getTime();
  },
  dayN = (n) => day0() + n * DAY;
const fromIso = (s) => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s || '')) return NaN;
  const [y, m, d] = s.split('-').map(Number);
  return new Date(y, m - 1, d, 12).getTime();
};
const isoDay = (ms) => {
  const d = new Date(ms);
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
};
const dateText = (ms) => {
  const d = new Date(ms);
  return String(d.getMonth() + 1).padStart(2, '0') + '/' + String(d.getDate()).padStart(2, '0') + '/' + d.getFullYear();
}; // MM/DD/YYYY in Projects
const isoText = (s) => dateText(fromIso(s));
const PSTATUS = {
  todo: ['To do', '#eef1f8', '#3b4566', '#8a94b3'],
  doing: ['In progress', '#e3e9ff', '#1c34b8', '#2346e8'],
  wait: ['Waiting', '#fff1cc', '#6b4100', '#d99a00'],
  done: ['Done', '#d8f3e6', '#07452f', '#1d8a5c'],
  late: ['Late', '#fde0dd', '#7c0d14', '#b3161f'],
};
const endIso = (x) => (x.critical ? x.firm : x.due); // a critical project ends at its due date, others at their estimated due date
const isLate = (x) => x.status !== 'done' && fromIso(endIso(x)) < day0() - DAY / 2;
const projEnd = (x) => (x.critical ? 'Due ' + isoText(x.firm) : 'Estimated ' + isoText(x.due));
const pClock = (ms) => {
  const at = new Date(ms).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return isoDay(ms) === isoDay(Date.now()) ? at : dateText(ms) + ', ' + at;
};
const fsize = (n) => (n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' KB' : (n / 1048576).toFixed(1) + ' MB');
// ---------- dates written MM/DD/YYYY, picked in a calendar of our own (the browser's date field follows the browser's language)
const mdy = dateText;
const fromMdy = (t) => {
  const m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec((t || '').trim());
  if (!m) return NaN;
  const d = new Date(+m[3], m[1] - 1, +m[2], 12);
  return d.getMonth() === m[1] - 1 && d.getDate() === +m[2] ? d.getTime() : NaN;
};
const WEEK = [
  ['Su', 'Sunday'],
  ['Mo', 'Monday'],
  ['Tu', 'Tuesday'],
  ['We', 'Wednesday'],
  ['Th', 'Thursday'],
  ['Fr', 'Friday'],
  ['Sa', 'Saturday'],
];
// One date field. The page keeps, in its state: cal (the field whose calendar is open), calM (a day of the month shown), typed (what was typed, by field).
function dateField(comp, key, label, iso, pick) {
  const s = comp.state,
    ms = fromIso(iso),
    open = s.cal === key,
    typed = (s.typed || {})[key],
    text = typed !== undefined ? typed : isNaN(ms) ? '' : mdy(ms);
  const err = typed !== undefined && typed.trim() && isNaN(fromMdy(typed)) ? 'Enter the date as MM/DD/YYYY, such as ' + mdy(dayN(7)) + '.' : '';
  const forget = () => {
    const o = { ...(s.typed || {}) };
    delete o[key];
    return o;
  };
  const choose = (v) => {
    pick(isoDay(v));
    comp.setState({ cal: null, typed: forget() });
  };
  const shown = new Date(open && s.calM ? s.calM : isNaN(ms) ? Date.now() : ms),
    y = shown.getFullYear(),
    m = shown.getMonth(),
    first = new Date(y, m, 1, 12),
    weeks = [];
  const move = (n) => comp.setState({ calM: new Date(y, m + n, 1, 12).getTime() });
  for (let w = 0, d = new Date(y, m, 1 - first.getDay(), 12); w === 0 || d.getMonth() === m; w++) {
    const days = [];
    for (let i = 0; i < 7; i++, d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1, 12)) {
      const v = d.getTime(),
        on = isoDay(v) === iso,
        now = isoDay(v) === isoDay(Date.now()),
        inM = d.getMonth() === m;
      days.push({
        n: d.getDate(),
        on,
        label: d.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }) + (now ? ', today' : ''),
        pick: () => choose(v),
        bg: on ? '#2346e8' : 'transparent',
        fg: on ? '#ffffff' : inM ? '#101a3a' : '#8a94b3',
        fw: on || now ? 700 : 400,
        bd: now && !on ? '2px solid #2346e8' : '0',
      });
    }
    weeks.push({ days });
  }
  return {
    id: 'dt-' + key,
    label,
    text,
    err,
    open,
    calLabel: (open ? 'Close the calendar for ' : 'Open the calendar for ') + label.toLowerCase(),
    onText: (e) => {
      const v = e.target.value.slice(0, 10),
        n = fromMdy(v);
      if (!isNaN(n)) pick(isoDay(n));
      comp.setState({ typed: { ...(s.typed || {}), [key]: v } });
    },
    toggle: () => comp.setState({ cal: open ? null : key, calM: isNaN(ms) ? Date.now() : ms }),
    key: (e) => {
      if (e.key === 'Escape') comp.setState({ cal: null });
    },
    month: first.toLocaleDateString('en-US', { month: 'long', year: 'numeric' }),
    prev: () => move(-1),
    next: () => move(1),
    today: () => choose(dayN(0)),
    heads: WEEK.map(([sh, long]) => ({ short: sh, long })),
    weeks,
  };
}
const TOOLS = [
  [/(^|\.)lucid\.app$|(^|\.)lucidchart\.com$/, 'Lucidchart'],
  [/(^|\.)atlassian\.net$|confluence/, 'Confluence'],
  [/(^|\.)sharepoint\.com$/, 'SharePoint'],
  [/(^|\.)diagrams\.net$|(^|\.)draw\.io$/, 'draw.io'],
  [/(^|\.)miro\.com$/, 'Miro'],
  [/^docs\.google\.com$/, 'Google Docs'],
];
const hostText = (url) => {
  let host = '';
  try {
    host = new URL(url).host;
  } catch (e) {
    return '';
  }
  const tool = TOOLS.find(([re]) => re.test(host));
  return tool ? tool[1] + ', ' + host : host;
};
const okUrl = (u) => /^https?:\/\/[^\s/]+\.[^\s]*$/.test(u);
const FILE_TYPES = '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.vsd,.vsdx,.drawio,.png,.jpg,.jpeg,.svg,.txt,.md,.csv';

const stOf = (x) => {
  const k = isLate(x) ? 'late' : x.status,
    v = PSTATUS[k];
  return { name: k === 'late' ? 'Late, ' + PSTATUS[x.status][0].toLowerCase() : v[0], bg: v[1], fg: v[2], bar: v[3] };
};
const ownerName = (x) => (x.owner.t ? teamName(x.owner.t) || 'A deleted team' : x.ownerName || personName(x.owner.u));
const initials = (n) =>
  n
    .split(/[\s,]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('');
const isMine = (x) => x.owner.u === me() || x.admin === me() || (x.past || []).includes(me()) || (!!x.owner.t && S.myTeams.includes(x.owner.t));
const linkName = (k) => {
  const [kind, id] = [k.slice(0, 1), k.slice(2)];
  return kind === 'a' ? (S.accounts.find((a) => a.id === id) || { name: 'A hidden account' }).name : (S.servers.find((v) => v.id === id) || { f: id }).f;
};

// ---------- names sorted under main names: categories of servers, accounts and components, types of components (Administration, Categories and Component types)
const OTHER = 'Other';
const NAMES0 = { items: [], map: {}, mains: [], icons: {} };
const CFG = {
  cat: {
    key: 'cat',
    noun: 'category',
    nouns: 'categories',
    Noun: 'Category',
    Nouns: 'Categories',
    page: 'Categories',
    L: () => (S.names && S.names.cat) || NAMES0,
    all: () =>
      uniq(
        (CFG.cat.L().items || []).concat(
          S.servers.flatMap((x) => x.cats),
          S.accounts.flatMap((a) => a.cats),
          S.elements.flatMap((c) => tagsOf(c)),
        ),
      ).sort((a, b) => a.localeCompare(b)),
    usedBy: (n) => [
      ['server', 'servers', S.servers.filter((x) => x.cats.includes(n)).map((x) => x.f)],
      ['account', 'accounts', S.accounts.filter((a) => a.cats.includes(n)).map((a) => a.name)],
      ['component', 'components', S.elements.filter((c) => tagsOf(c).includes(n)).map((c) => c.name)],
    ],
  },
  type: {
    key: 'type',
    noun: 'type',
    nouns: 'types',
    Noun: 'Type',
    Nouns: 'Types',
    page: 'Component types',
    icons: true,
    L: () => (S.names && S.names.type) || NAMES0,
    all: () => uniq((CFG.type.L().items || []).concat(S.elements.map((c) => c.kind).filter(Boolean))).sort((a, b) => a.localeCompare(b)),
    usedBy: (n) => [['component', 'components', S.elements.filter((c) => c.kind === n).map((c) => c.name)]],
  },
};
const mainIn = (cfg, x) => (cfg.L().map || {})[x] || OTHER;
const mainsIn = (cfg, names) => {
  const used = uniq(names.map((x) => mainIn(cfg, x))),
    own = cfg.L().mains || [];
  return own.filter((m) => used.includes(m)).concat(used.filter((m) => m !== OTHER && !own.includes(m)).sort(), used.includes(OTHER) ? [OTHER] : []);
};
setIconOf((kind) => (S && S.names && S.names.type && S.names.type.icons ? S.names.type.icons[kind] : ''));
const ICON_NAMES = {
  net: 'Network',
  shield: 'Shield',
  bolt: 'Power',
  cube: 'Cube',
  hub: 'Hub',
  globe: 'Globe',
  group: 'People',
  db: 'Database',
  disk: 'Disk',
  server: 'Server',
  layers: 'Layers',
  app: 'Window',
  box: 'Box',
  ndb: 'NDB',
  cvm: 'CVM',
  vm: 'VM',
  wheel: 'Wheel',
};
const BLUE = { ink: '#101a3a', soft: '#eef1f8', line: '#8a94b3', accent: '#2346e8', muted: '#55607f', pick: '#e3e9ff', rule: '#dce1ee' },
  RED_T = { ink: '#2a1210', soft: '#f8f0ef', line: '#a0827f', accent: '#b3161f', muted: '#6b5552', pick: '#fde8e6', rule: '#ecd9d7' };
// the cluster types offered in Network: the types under the main type Clusters, then Application and Other
const netKinds = () => {
  const t = CFG.type,
    all = t.all();
  return uniq(
    all
      .filter((k) => mainIn(t, k) === 'Clusters')
      .concat(
        ['Application', 'Other'].filter((k) => all.includes(k)),
        ['Other'],
      ),
  );
};
class CatMenu extends React.Component {
  state = { q: '', main: null, into: null };
  move(e) {
    const col = e.target.dataset && e.target.dataset.col;
    if (!col) return;
    const box = e.currentTarget,
      list = (c) => Array.from(box.querySelectorAll('[data-col="' + c + '"]')),
      here = list(col),
      i = here.indexOf(e.target);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const n = here[(i + (e.key === 'ArrowDown' ? 1 : here.length - 1)) % here.length];
      n && n.focus();
    } else if (e.key === 'ArrowRight' && col === 'main') {
      e.preventDefault();
      const n = list('cat')[0];
      n && n.focus();
    } else if (e.key === 'ArrowLeft' && col === 'cat') {
      e.preventDefault();
      const n = list('main').find((b) => b.getAttribute('aria-expanded') === 'true');
      n && n.focus();
    }
  }
  render() {
    const { taken = [], pick, create, t = BLUE, id = 'cm', cfg = CFG.cat } = this.props,
      mo = (x) => mainIn(cfg, x),
      s = this.state,
      q = s.q.trim(),
      ql = q.toLowerCase();
    const every = cfg.all(),
      free = every.filter((c) => !taken.includes(c)),
      mains = mainsIn(cfg, free),
      main = mains.includes(s.main) ? s.main : mains[0],
      inMain = free.filter((c) => mo(c) === main),
      lead = (c) => (cfg.icons ? h('span', { style: { color: t.accent, display: 'flex' } }, icon(c, 18)) : plus);
    const btn = (extra) => ({
      display: 'flex',
      alignItems: 'center',
      gap: 10,
      width: '100%',
      minHeight: 44,
      padding: '4px 12px',
      boxSizing: 'border-box',
      border: 0,
      borderRadius: 10,
      background: '#ffffff',
      color: t.ink,
      textAlign: 'left',
      lineHeight: 1.3,
      font: 'inherit',
      ...extra,
    });
    const chev = h(
      'svg',
      {
        'aria-hidden': true,
        width: 16,
        height: 16,
        viewBox: '0 0 24 24',
        fill: 'none',
        stroke: 'currentColor',
        strokeWidth: 1.8,
        strokeLinecap: 'round',
        strokeLinejoin: 'round',
        style: { flex: 'none', marginLeft: 'auto' },
      },
      h('path', { d: 'M9 6l6 6-6 6' }),
    );
    const plus = h(
      'svg',
      {
        'aria-hidden': true,
        width: 16,
        height: 16,
        viewBox: '0 0 24 24',
        fill: 'none',
        stroke: 'currentColor',
        strokeWidth: 1.8,
        strokeLinecap: 'round',
        strokeLinejoin: 'round',
        style: { flex: 'none', color: t.accent },
      },
      h('path', { d: 'M12 5v14M5 12h14' }),
    );
    const choose = (c) => {
      pick(c);
      this.setState({ q: '' });
    };
    const hits = ql ? free.filter((c) => c.toLowerCase().includes(ql) || mo(c).toLowerCase().includes(ql)).slice(0, 8) : [];
    const own = cfg.L().mains || [],
      exists = every.some((c) => c.toLowerCase() === ql),
      into = s.into || (s.main && s.main !== OTHER ? s.main : own[0] || OTHER);
    const make = async () => {
      if (!q || exists) return;
      if (S.role === 'Admin' && !(await act('PUT', '/api/names/' + cfg.key + '/items', { name: q, main: into }))) return;
      choose(q);
    };
    return h(
      'div',
      { onKeyDown: (e) => this.move(e), style: { padding: 14, borderRadius: 16, background: t.soft, display: 'flex', flexDirection: 'column', gap: 10 } },
      h('label', { htmlFor: id + '-q', style: { fontWeight: 500, fontSize: 15 } }, create ? 'Find or create a ' + cfg.noun : 'Find a ' + cfg.noun),
      h('input', {
        id: id + '-q',
        type: 'text',
        autoComplete: 'off',
        autoFocus: true,
        value: s.q,
        onChange: (e) => this.setState({ q: e.target.value.slice(0, 40) }),
        onKeyDown: (e) => {
          if (e.key === 'Enter' && q) {
            e.preventDefault();
            hits[0] ? choose(hits[0]) : create && make();
          }
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            const n = e.currentTarget.parentNode.querySelector('[data-col]');
            n && n.focus();
          }
        },
        style: { width: '100%', minHeight: 46, boxSizing: 'border-box', padding: '0 14px', font: 'inherit', color: t.ink, background: '#ffffff', border: '1px solid ' + t.line, borderRadius: 12 },
      }),
      ql
        ? h(
            'div',
            { role: 'group', 'aria-label': cfg.Nouns + ' found', style: { display: 'flex', flexDirection: 'column', gap: 2 } },
            hits.map((c) =>
              h(
                'button',
                { key: c, type: 'button', 'data-col': 'cat', onClick: () => choose(c), style: btn() },
                lead(c),
                h('span', null, h('span', { style: { display: 'block', fontWeight: 600 } }, c), h('span', { style: { display: 'block', fontSize: 14, color: t.muted } }, mo(c))),
              ),
            ),
            !hits.length && !(create && !exists) ? h('p', { style: { margin: 0, color: t.muted, fontSize: 15 } }, exists ? q + ' is already chosen.' : 'Nothing matches.') : null,
            create && !exists
              ? h(
                  'div',
                  { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 } },
                  h(
                    'button',
                    {
                      type: 'button',
                      'data-col': 'cat',
                      onClick: make,
                      style: btn({ width: 'auto', flex: '1 1 200px', border: '1px dashed ' + t.accent, color: t.accent, fontWeight: 600, overflowWrap: 'anywhere' }),
                    },
                    'Create “' + q + '”',
                  ),
                  S.role === 'Admin' ? h('label', { htmlFor: id + '-in', style: { fontSize: 15, color: t.muted } }, 'in') : null,
                  S.role !== 'Admin'
                    ? null
                    : h(
                        'select',
                        {
                          id: id + '-in',
                          value: into,
                          onChange: (e) => this.setState({ into: e.target.value }),
                          style: { minHeight: 44, padding: '0 10px', font: 'inherit', color: t.ink, background: '#ffffff', border: '1px solid ' + t.line, borderRadius: 10 },
                        },
                        uniq(own.concat(OTHER)).map((m) => h('option', { key: m, value: m }, m)),
                      ),
                )
              : null,
          )
        : !free.length
          ? h(
              'p',
              { style: { margin: 0, color: t.muted, fontSize: 15 } },
              every.length ? 'Every ' + cfg.noun + ' is already chosen.' : 'No ' + cfg.noun + ' yet.' + (create ? ' Type a name to create one.' : ''),
            )
          : h(
              'div',
              { style: { display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'flex-start' } },
              h(
                'div',
                { role: 'group', 'aria-label': cfg.icons ? 'Main types' : 'Main categories', style: { flex: '1 1 190px', display: 'flex', flexDirection: 'column', gap: 2 } },
                mains.map((m) => {
                  const on = m === main,
                    n = free.filter((c) => mo(c) === m).length;
                  return h(
                    'button',
                    {
                      key: m,
                      type: 'button',
                      'data-col': 'main',
                      'aria-expanded': on,
                      'aria-controls': id + '-sub',
                      onClick: () => this.setState({ main: m }),
                      onMouseEnter: () => this.setState({ main: m }),
                      onFocus: () => this.setState({ main: m }),
                      style: btn({ background: on ? t.ink : '#ffffff', color: on ? '#ffffff' : t.ink, fontWeight: on ? 600 : 500 }),
                    },
                    h('span', { style: { overflowWrap: 'anywhere' } }, m),
                    h('span', { style: { fontSize: 14, opacity: 0.75 } }, n),
                    chev,
                  );
                }),
              ),
              h(
                'div',
                {
                  id: id + '-sub',
                  role: 'group',
                  'aria-label': (cfg.icons ? 'Types in ' : 'Categories in ') + main,
                  style: { flex: '1 1 220px', display: 'flex', flexDirection: 'column', gap: 2, padding: 4, borderRadius: 12, background: '#ffffff' },
                },
                inMain.map((c) =>
                  h(
                    'button',
                    { key: c, type: 'button', 'data-col': 'cat', onClick: () => choose(c), style: btn({ background: t.pick }) },
                    lead(c),
                    h('span', { style: { fontWeight: 600, overflowWrap: 'anywhere' } }, c),
                  ),
                ),
              ),
            ),
    );
  }
}
// 2.5c: the categories of a component (Jerem, 18 December 17:22: "tag automaticaly as nutanix"). IT Factory gives Nutanix, AHV, ESXi, Hyper-V and
// VMware by itself, from the type and the cluster (itfactory/tags.py); an admin adds others, and one taken off does not come back.
const tagsOf = (c) => (c && c.meta && c.meta.tags) || [];
const tagStyle = (t, o) => ({ display: 'inline-flex', alignItems: 'center', gap: 8, borderRadius: 10, background: t.pick, color: t.ink, boxSizing: 'border-box', overflowWrap: 'anywhere', ...o });
const tagChips = (c, t = BLUE) =>
  tagsOf(c).length
    ? h(
        'span',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 4, marginTop: 4 } },
        tagsOf(c).map((x) => h('span', { key: x, style: tagStyle(t, { minHeight: 22, padding: '0 8px', borderRadius: 7, fontSize: 13, fontWeight: 600 }) }, x)),
      )
    : null;
class CompTags extends React.Component {
  state = { open: false };
  put(tags, said) {
    return act('PUT', '/api/components/' + this.props.c.id + '/tags', { tags }, said);
  }
  render() {
    const c = this.props.c,
      mine = tagsOf(c),
      can = S.role === 'Admin',
      t = BLUE,
      open = this.state.open,
      path = (d) =>
        h(
          'svg',
          { 'aria-hidden': true, width: 16, height: 16, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', style: { flex: 'none' } },
          h('path', { d }),
        );
    if (!mine.length && !can) return null;
    const add = (x) => {
      this.setState({ open: false });
      this.put(uniq(mine.concat(x)), x + ' added to ' + c.name);
    };
    return h(
      'div',
      { role: 'group', 'aria-label': 'Categories', style: { marginTop: 10, display: 'flex', flexDirection: 'column', gap: 10, alignItems: 'flex-start' } },
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' } },
        mine.map((x) =>
          can
            ? h(
                'button',
                {
                  key: x,
                  type: 'button',
                  'aria-label': 'Remove the category ' + x,
                  onClick: () =>
                    this.put(
                      mine.filter((y) => y !== x),
                      x + ' removed from ' + c.name,
                    ),
                  style: tagStyle(t, { minHeight: 36, padding: '0 10px 0 12px', border: 0, font: 'inherit', fontSize: 15, fontWeight: 600, cursor: 'pointer' }),
                },
                x,
                path('M7 7l10 10M17 7L7 17'),
              )
            : h('span', { key: x, style: tagStyle(t, { minHeight: 32, padding: '0 12px', fontSize: 15, fontWeight: 600 }) }, x),
        ),
        can
          ? h(
              'button',
              {
                type: 'button',
                'aria-expanded': open,
                onClick: () => this.setState({ open: !open }),
                style: tagStyle(t, {
                  minHeight: 36,
                  padding: '0 12px',
                  border: '1px dashed ' + t.accent,
                  background: '#ffffff',
                  color: t.accent,
                  font: 'inherit',
                  fontSize: 15,
                  fontWeight: 600,
                  cursor: 'pointer',
                }),
              },
              path(open ? 'M7 7l10 10M17 7L7 17' : 'M12 5v14M5 12h14'),
              open ? 'Close' : 'Add a category',
            )
          : null,
      ),
      open ? h('div', { style: { width: 'min(640px, 100%)' } }, h(CatMenu, { id: 'ct', taken: mine, pick: add, create: add })) : null,
    );
  }
}
// The demo: the same interface on sample data, in a window of its own (Open the demo, in the menu). Inside it, the menu
// entry is hidden.
const DEMO = !!window.IT_FACTORY_DEMO_MODE;
const openDemo = (e) => {
  e.preventDefault();
  const w = window.open('/demo#Main', 'it-factory-demo', 'popup,width=1440,height=900');
  if (!w) toast('Your browser blocked the window. Allow pop-ups for ' + location.host + ', then try again.');
};
// the left side of the sign-in pages: the admin's picture, or the usual characters
const picVals = () => {
  const l = (S.pub && S.pub.look) || {},
    on = l.side === 'mine' && !!l.pic;
  return { pic: on, noPic: !on, picCss: on ? 'url("/look/pic?v=' + l.pic + '")' : 'none' };
};
class Base extends React.Component {
  common() {
    const n = S.reqs.filter((r) => r.status === 'Waiting').length;
    return {
      ...picVals(),
      yes: true,
      toAnswer:
        S.asks.filter((x) => x.status === 'wait' && x.canAnswer).length +
          (S.role === 'Admin' ? S.preqs.filter((r) => r.status === 'wait' && r.who !== me()).length : 0) +
          (S.manager ? S.dreqs.filter((r) => r.status === 'wait' && r.who !== me()).length : 0) || '',
      app: S.app,
      isAdmin: S.role === 'Admin',
      codeMenu: !!S.code && S.code.rule !== 'no' && S.code.here,
      adMenu: !!(S.adpw && S.adpw.mine),
      roleLabel: S.me.emergency ? 'Admin, emergency account' : S.me.local ? 'Admin, local account' : S.role,
      mvOn: !!(S.mv && S.mv.on), // 2.3: the link to the Maintenance view
      bizOn: !!S.biz && S.role !== 'Business', // 2.3c: the link to the Business view
      bgChanged: (S.mv && S.mv.on && S.bgChanged) || 0, // 2.3c: the break-glass file is out of date
      backToApp: S.role !== 'Business',
      bizOnly: S.role === 'Business', // 2.3c: someone with only the Business right: their own pages lead back to the Business view
      userName: S.me.name,
      version: S.pub.version ? 'Version ' + S.pub.version : '',
      waiting: (S.role === 'Admin' && n) || '',
      opsN: (S.role === 'Admin' && S.opsN) || '', // 2.5a: changes of Prism Central this admin can approve
      drN: (S.role === 'Admin' && S.drN) || '', // 2.5c: requests of Disaster recovery that wait for an admin
      demBadge: S.dem.list.filter((d) => d.canApprove || (d.canWork && d.st === 'todo' && (d.myTeam || !d.team))).length || '',
      signOut,
      demoMenu: !DEMO,
      openDemo,
      envNames: S.envNames,
      aq: this.state && this.state.aq,
      onAq: (e) => this.setState({ aq: e.target.value }),
    };
  }
  catNames() {
    return CFG.cat.all();
  }
  combo(id, all, pick, create, hint, verb = 'Create') {
    const s = this.state,
      open = s.add === id,
      q = open ? s.aq.trim().toLowerCase() : '';
    const hit = all.filter((o) => !q || (o.name + ' ' + o.sub).toLowerCase().includes(q)).slice(0, 5);
    const canCreate = open && !!create && !!q && !all.some((o) => o.name.toLowerCase() === q);
    return {
      open,
      hint: hint || '',
      canCreate,
      createLabel: verb + ' “' + s.aq.trim() + '”',
      none: hit.length === 0 && !canCreate && all.length > 0,
      toggle: () => this.setState({ add: open ? null : id, aq: '' }),
      opts: hit.map((o) => ({
        ...o,
        pick: () => {
          // 2.2: the words typed stay after a pick, so the other matches are still there ("pc" with several Prism Centrals)
          pick(o.id);
        },
      })),
      create: () => {
        create(s.aq.trim());
        this.setState({ aq: '' });
      },
    };
  }
  render() {
    return T[this.props.page]({ ...this.common(), ...this.renderVals() });
  }
}
const catOpt = (n) => ({ id: n, name: n, sub: '' });
const srvOpt = (x) => ({ id: x.id, name: x.f, sub: x.ip + ', ' + x.env + ', ' + x.cats.join(', ') });

// ---------- vault
class Main extends Base {
  state = { q: '', env: 'All environments', fc: [], left: 0, pw: '', copied: false, add: null, aq: '', pe: '', apForm: false, apWhy: '', apTime: 1 };
  componentDidMount() {
    this.tick = setInterval(() => {
      if (S.asks.some((x) => x.mine && x.status === 'open' && x.until <= Date.now())) {
        this.hide();
        load();
      }
    }, 5000);
  }
  componentWillUnmount() {
    clearInterval(this.timer);
    clearInterval(this.tick);
  }
  hide() {
    clearInterval(this.timer);
    this.setState({ left: 0, pw: '' });
  }
  async get(how) {
    try {
      return (await call('POST', '/api/accounts/' + this.cur.id + '/reveal', { env: this.env, how })).value;
    } catch (e) {
      toast(e.message);
      return null;
    }
  }
  async show() {
    const at = this.cur.id + this.env,
      pw = await this.get('show');
    if (pw === null || at !== this.cur.id + this.env) return;
    clearInterval(this.timer);
    this.setState({ left: 30, pw });
    this.timer = setInterval(() => {
      const n = this.state.left - 1;
      if (n <= 0) this.hide();
      else this.setState({ left: n });
    }, 1000);
  }
  renderVals() {
    const s = this.state,
      all = 'All environments',
      q = s.q.trim().toLowerCase(),
      names = this.catNames();
    const go_ = (o) => {
      clearInterval(this.timer);
      this.setState({ left: 0, pw: '', copied: false, add: null, aq: '', ...o });
    };
    const found = S.accounts
      .map((a) => {
        const mine = S.servers.filter((x) => a.srv.includes(x.id)),
          hosts = mine.filter((x) => s.env === all || x.env === s.env);
        const cats = uniq(a.cats.concat(mine.flatMap((x) => x.cats))),
          hit = hosts.find((x) => x.f.toLowerCase().includes(q) || x.ip.includes(q));
        const ok =
          (hosts.length || s.env === all) && s.fc.every((c) => cats.includes(c)) && (!q || (a.name + ' ' + a.desc).toLowerCase().includes(q) || hit || cats.some((c) => c.toLowerCase().includes(q)));
        return { a, mine, hosts, hit, cats, ok };
      })
      .filter((x) => x.ok);
    const cur = found.find((x) => x.a.name === S.sel) || found[0];
    const add = (o, t) => act('POST', '/api/accounts/' + cur.a.id + '/add', o, t),
      addCat = (c) => add({ category: c }, 'Category added');
    const rows = found.map(({ a, mine, hosts, hit, cats }) => {
      const x = (q && hit) || hosts[0],
        more = hosts.length - 1,
        on = !!cur && cur.a.name === a.name;
      return {
        name: a.name,
        restricted: !!a.restricted,
        host: x ? x.f : 'No server yet',
        sub: x ? x.ip + (more ? ', plus ' + more + ' more' : '') : '',
        envText: uniq(mine.map((v) => v.env)).join(', '),
        catText: cats.join(', '),
        on,
        bg: on ? '#e3e9ff' : '#ffffff',
        pick: () => {
          S.sel = a.name;
          go_({ pe: '', apForm: false, apWhy: '' });
        },
      };
    });
    const sel = cur
      ? { ...cur.a, envs: S.envNames.filter((e) => cur.mine.some((x) => x.env === e)).map((env) => ({ env, hosts: cur.mine.filter((x) => x.env === env) })) }
      : { cats: [], srv: [], envs: [] };
    const byEnv = sel.pwMode === 'env',
      pe = byEnv ? (sel.envs.some((e) => e.env === s.pe) ? s.pe : (sel.envs[0] || {}).env) : '';
    this.cur = sel;
    this.env = byEnv ? pe || '' : '';
    const has = !!cur && sel.has.includes(this.env);
    // an account that needs approval
    const isAdmin = S.role === 'Admin',
      must = !!cur && !!sel.approval && !isAdmin,
      ask = must ? S.asks.find((x) => x.account === sel.id && x.mine) : null,
      st = ask ? ask.status : '';
    const opened = st === 'open' && ask.until > Date.now(),
      locked = must && !opened,
      max = sel.approval ? sel.approval.max : 0,
      time = Math.min(s.apTime, max);
    const ended = st === 'refused' ? ask.byName + ' refused' + (ask.note ? ': ' + ask.note : '.') + ' ' : st === 'ended' ? 'Your last access closed ' + sinceWhen(ask.until) + '. ' : '';
    return {
      seenBy: !cur || sel.restricted || !(sel.teams || []).length ? null : sel.teams.map(teamName).filter(Boolean),
      change: isAdmin && sel.seenNote,
      openNote: opened ? 'Open for you until ' + clock(ask.until) + '.' : '',
      mustAsk: isAdmin && sel.approval ? 'People must ask before they see this password. Who answers: ' + whoAnswers(sel) + '.' : '',
      locked,
      unlocked: !locked,
      apWhy: s.apWhy,
      onApWhy: (e) => this.setState({ apWhy: e.target.value }),
      apTime: time,
      onApTime: (e) => this.setState({ apTime: +e.target.value }),
      apTimes: HOURS.filter(([v]) => v <= max).map(([v, t]) => ({ v, t })),
      ap: locked
        ? {
            title: st === 'wait' ? 'Waiting for an answer' : 'Approval needed',
            text:
              st === 'wait'
                ? 'You asked ' + sinceWhen(ask.at) + ' for ' + howLong(ask.hours) + ': ' + ask.why + '. Who answers: ' + whoAnswers(sel) + '.'
                : ended + 'Someone must agree before you see this password. Who answers: ' + whoAnswers(sel) + '.',
            sent: st === 'wait',
            form: st !== 'wait' && s.apForm,
            start: st !== 'wait' && !s.apForm,
            ask: () => (readOnly() ? roToast() : this.setState({ apForm: true, apWhy: '' })),
            stop: () => this.setState({ apForm: false }),
            cant: !s.apWhy.trim(),
            send: async () => {
              if (await act('POST', '/api/asks', { account: sel.id, why: s.apWhy.trim(), hours: time }, 'Request sent')) this.setState({ apForm: false, apWhy: '' });
            },
            cancel: () => act('POST', '/api/asks/' + ask.id + '/cancel', undefined, 'Request cancelled'),
          }
        : {},
      chars: color(s.pw),
      q: s.q,
      onQ: (e) => go_({ q: e.target.value }),
      clear: () => go_({ q: '', env: all, fc: [] }),
      envs: [all, ...S.envNames].map((name) => ({ name, on: s.env === name, bg: s.env === name ? '#ffffff' : 'transparent', fw: s.env === name ? 600 : 500, pick: () => go_({ env: name }) })),
      fcats: s.fc.map((name) => ({ name, label: 'Stop searching in ' + name, remove: () => go_({ fc: s.fc.filter((c) => c !== name) }) })),
      cf: this.combo('cf', names.filter((n) => !s.fc.includes(n)).map(catOpt), (c) => go_({ fc: s.fc.concat(c) })),
      cc: { ...this.combo('cc', names.filter((n) => !sel.cats.includes(n)).map(catOpt), addCat, addCat), menu: h(CatMenu, { taken: sel.cats, pick: addCat, create: addCat }) },
      cs: this.combo('cs', S.servers.filter((x) => !sel.srv.includes(x.id)).map(srvOpt), (id) => add({ server: id }, 'Server added'), null, 'Add new servers in Environments.'),
      rows,
      hasRows: rows.length > 0,
      noRows: rows.length === 0,
      canClear: S.accounts.length > 0,
      emptyTitle: S.accounts.length ? 'Nothing matches this search' : 'No service account yet',
      emptyText: S.accounts.length ? 'Check the spelling, or search in every environment.' : S.role === 'Admin' ? 'Use the Add button to create the first one.' : 'An admin has not added any yet.',
      hasSel: !!cur,
      sel,
      hasTabs: byEnv && sel.envs.length > 0,
      pwTabs: sel.envs.map((e) => ({ name: e.env, on: e.env === pe, bg: e.env === pe ? '#ffffff' : 'transparent', pick: () => go_({ pe: e.env }) })),
      hidden: s.left === 0,
      shown: s.left > 0,
      left: s.left,
      toggle: () => (s.left > 0 ? this.hide() : has ? this.show() : toast('This account has no password yet')),
      toggleLabel: s.left > 0 ? 'Hide' : 'Show',
      copy: async () => {
        if (!has) return toast('This account has no password yet');
        if (!(await copyLater(() => this.get('copy'), 'Password'))) return;
        this.setState({ copied: true });
        setTimeout(() => this.setState({ copied: false }), 2000);
      },
      copyLabel: s.copied ? 'Copied' : 'Copy password',
      copyKey: () => copyText(sel.key, 'Public key'),
      dlKey: () => saveFrom('POST', '/api/accounts/' + sel.id + '/key'),
      goNew: () => {
        S.editId = null;
      },
      goEdit: () => {
        S.editId = sel.id;
      },
    };
  }
}

// ---------- sign in
class Login extends Base {
  constructor(p) {
    super(p);
    const l = S.pub.dirs.filter(isLdap);
    this.state = { dir: l.length ? l[0].id : 'local', em: !l.length && !S.pub.dirs.length, user: '', pass: '', error: S.loginMsg, busy: false };
    S.loginMsg = '';
  }
  async submit(e) {
    e.preventDefault();
    const s = this.state;
    if (s.busy) return;
    this.setState({ busy: true, error: '' });
    try {
      const d = await call('POST', '/api/login', { dir: s.em ? 'local' : s.dir, user: s.em && !s.user.trim() ? 'emergency' : s.user.trim(), password: s.pass });
      if (d.change) {
        // 2.2: the password is right but AD wants a new one. The typed password stays in this page only, for the next call.
        this.setState({ busy: false, newPw: d.change, n1: '', n2: '' });
        return;
      }
      await this.signedIn(d);
    } catch (x) {
      this.setState({ busy: false, pass: '', error: x.message });
    }
  }
  async signedIn(d) {
    if (d.notice) {
      // 2.5d: the notice of the sign-in page, accepted once by each person
      S.pending = d;
      this.setState({ busy: false, pass: '' });
      if (location.hash === '#Notice') root.move();
      else go('Notice');
      return;
    }
    if (d.code) {
      S.pending = d;
      S.codeSetup = null;
      this.setState({ busy: false, pass: '' });
      if (location.hash === '#Code') root.move();
      else go('Code');
      return;
    }
    await load();
    const to = takeAfter() || landing();
    if (location.hash === '#' + to) root.move();
    else go(to);
  }
  async submitNew(e) {
    e.preventDefault();
    const s = this.state;
    if (s.busy) return;
    this.setState({ busy: true, error: '' });
    try {
      const d = await call('POST', '/api/login/new-password', { dir: s.dir, user: s.user.trim(), password: s.pass, new: s.n1 });
      toast('Your AD password is changed');
      await this.signedIn(d);
    } catch (x) {
      this.setState({ busy: false, n1: '', n2: '', error: x.message });
    }
  }
  renderVals() {
    const s = this.state,
      ldap = S.pub.dirs.filter(isLdap),
      sso = S.pub.dirs.filter((d) => !isLdap(d)),
      m = S.pub.maint || {},
      hasForm = s.em ? S.pub.emergency : ldap.length > 0;
    const lk = S.pub.look || {};
    return {
      logo: lk.logo ? '/look/logo?v=' + lk.logo : '',
      welcome: lk.welcome || '',
      notice: lk.accept ? '' : lk.notice || '',
      again: lk.accept ? lk.notice : '', // asked once, after the password: here for who wants to read it again
      version: S.pub.version ? 'Version ' + S.pub.version : '',
      maintMsg: m.on ? (m.mode === 'ro' ? 'Read only. ' : 'Maintenance in progress. ') + m.msg + ' ' + endText(m.until) : '',
      sso: s.em ? [] : sso.map((d) => ({ name: d.name, url: '/sso/' + d.id + '/start' })),
      orText: !s.em && sso.length > 0 && ldap.length > 0,
      hasForm,
      isEm: s.em,
      chooseDir: !s.em && ldap.length > 1,
      dirs: ldap,
      dir: s.dir,
      onDir: (e) => this.setState({ dir: e.target.value }),
      user: s.user,
      onUser: (e) => this.setState({ user: e.target.value }),
      pass: s.pass,
      onPass: (e) => this.setState({ pass: e.target.value }),
      error: s.error,
      submit: (e) => this.submit(e),
      showForm: hasForm && !s.newPw,
      newPw: !!s.newPw,
      newTitle: s.newPw === 'must' ? 'Choose a new password' : 'Your password has expired',
      newText:
        s.newPw === 'must'
          ? 'Your directory asks for a new password at this sign-in. Choose it here: it changes your AD password everywhere (Windows, Prism, VPN).'
          : 'Choose a new one here: it changes your AD password everywhere (Windows, Prism, VPN). Your current password is not kept: this page sends it once more with the new one.',
      n1: s.n1 || '',
      n2: s.n2 || '',
      onN1: (e) => this.setState({ n1: e.target.value }),
      onN2: (e) => this.setState({ n2: e.target.value }),
      newRules: newPwRules(s.n1 || '', s.n2 || '', s.user, s.pass, null),
      cantNew: s.busy || !s.n1 || s.n1 !== s.n2 || s.n1 === s.pass,
      newLabel: s.busy ? 'Changing' : 'Change it and sign in',
      submitNew: (e) => this.submitNew(e),
      backToSignIn: () => this.setState({ newPw: '', pass: '', n1: '', n2: '', error: '' }),
      cant: s.busy || !s.user.trim() || !s.pass,
      label: s.busy ? 'Signing in' : 'Sign in',
      nothing: !hasForm && !sso.length && !s.error,
      msgOnly: !hasForm && !!s.error,
      canEm: S.pub.emergency && S.pub.dirs.length > 0 && !s.newPw,
      toEm: () => this.setState({ em: !s.em, error: '', user: '', pass: '' }),
      emLabel: s.em ? 'Sign in with your own account' : 'Use a local account', // 2.3: emergency, or a named one such as jeremie
    };
  }
}

// ---------- edit account
class EditAccount extends Base {
  constructor(p) {
    super(p);
    const a = S.accounts.find((x) => x.id === S.editId);
    this.old = a || null;
    this.state = {
      vis: a && a.restricted ? 'adm' : a && (a.teams || []).length ? 'team' : 'all',
      add: null,
      aq: '',
      showPw: {},
      imp: false,
      impText: '',
      del: false,
      busy: false,
      pw: a ? {} : { '': genPw() },
      key: { do: 'keep', text: '' },
      d: a ? { teams: [], approval: null, ...a } : { name: '', desc: '', cats: [], restricted: false, pwMode: 'one', has: [], key: '', srv: [], teams: [], approval: null },
    };
  }
  async save() {
    const s = this.state,
      d = s.d;
    this.setState({ busy: true });
    const r = await act(
      this.old ? 'PUT' : 'POST',
      '/api/accounts' + (this.old ? '/' + this.old.id : ''),
      {
        name: d.name.trim(),
        desc: d.desc,
        cats: d.cats,
        restricted: s.vis === 'adm',
        teams: s.vis === 'team' ? d.teams.filter(teamName) : [],
        approval: s.vis === 'adm' || !d.approval ? null : { by: teamName(d.approval.by) ? d.approval.by : '', max: d.approval.max },
        pwMode: d.pwMode,
        passwords: Object.fromEntries(Object.entries(s.pw).filter(([k, v]) => v && (d.pwMode === 'one') === (k === ''))),
        key: s.key,
        srv: d.srv,
      },
      'Account saved',
    );
    if (r) {
      S.sel = d.name.trim();
      go('Main');
    } else this.setState({ busy: false });
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      up = (o) => this.setState((st) => ({ d: { ...st.d, ...o } })),
      mine = S.servers.filter((x) => d.srv.includes(x.id)),
      envs = S.envNames.filter((e) => mine.some((x) => x.env === e));
    const taken = S.accounts.some((a) => a.name === d.name.trim() && a !== this.old && a.id !== (this.old || {}).id),
      addCat = (c) => up({ cats: uniq(d.cats.concat(c)) }),
      byEnv = d.pwMode === 'env';
    const put = (k, v) => this.setState((st) => ({ pw: { ...st.pw, [k]: v } }));
    const pwRow = (k, label) => ({
      id: 'pw-' + (k || 'one'),
      label,
      val: s.pw[k] || '',
      ph: d.has.includes(k) ? 'Unchanged' : '',
      type: s.showPw[k] ? 'text' : 'password',
      on: (e) => put(k, e.target.value),
      gen: () => {
        put(k, genPw());
        this.setState({ showPw: { ...s.showPw, [k]: true } });
      },
      showLabel: s.showPw[k] ? 'Hide' : 'Show',
      show: () => this.setState({ showPw: { ...s.showPw, [k]: !s.showPw[k] } }),
    });
    return {
      title: this.old ? 'Edit ' + this.old.name : 'New service account',
      exists: !!this.old,
      taken,
      name: d.name,
      onName: (e) => up({ name: e.target.value }),
      desc: d.desc,
      onDesc: (e) => up({ desc: e.target.value }),
      visAll: s.vis === 'all',
      visTeam: s.vis === 'team',
      visAdm: s.vis === 'adm',
      setAll: () => this.setState({ vis: 'all' }),
      setTeam: () => this.setState({ vis: 'team' }),
      setAdm: () => this.setState({ vis: 'adm' }),
      teams: d.teams.filter(teamName).map((id) => ({ name: teamName(id), label: 'Remove ' + teamName(id), remove: () => up({ teams: d.teams.filter((x) => x !== id) }) })),
      ct: this.combo(
        'ct',
        S.teams.filter((x) => !d.teams.includes(x.id)).map((x) => ({ id: x.id, name: x.name, sub: x.groups.map(gName).join(', ') })),
        (id) => up({ teams: d.teams.concat(id) }),
      ),
      noTeam: s.vis === 'team' && !d.teams.filter(teamName).length ? (S.teams.length ? 'Add at least one team.' : 'No team yet. Create one in Teams.') : '',
      canAsk: s.vis !== 'adm',
      apOn: !!d.approval,
      onApOn: () => up({ approval: d.approval ? null : { by: '', max: 4 } }),
      apBy: d.approval && teamName(d.approval.by) ? d.approval.by : '',
      onApBy: (e) => up({ approval: { ...d.approval, by: e.target.value } }),
      apMax: d.approval ? d.approval.max : 4,
      onApMax: (e) => up({ approval: { ...d.approval, max: +e.target.value } }),
      teamOpts: S.teams,
      maxOpts: HOURS.map(([v, t]) => ({ v, t })),
      pwOne: !byEnv,
      pwEnv: byEnv,
      setOne: () => up({ pwMode: 'one' }),
      setEnv: () => up({ pwMode: 'env' }),
      pws: byEnv ? envs.map((e) => pwRow(e, 'Password for ' + e)) : [pwRow('', 'Password')],
      noPws: byEnv && envs.length === 0,
      keepNote: d.has.length > 0,
      keyText: { new: 'A new key will be created when you save.', import: 'The key you pasted will be saved.', remove: 'The key will be removed when you save.' }[s.key.do] || d.key || 'No key yet',
      keyLabel: d.key ? 'Replace with a new key' : 'Generate a key',
      hasKey: !!d.key,
      genKey: () => this.setState({ key: { do: 'new', text: '' } }),
      dropKey: () => this.setState({ key: { do: 'remove', text: '' } }),
      imp: s.imp,
      toggleImp: () => this.setState({ imp: !s.imp }),
      impText: s.impText,
      onImp: (e) => this.setState({ impText: e.target.value }),
      useImp: () => {
        if (s.impText.trim()) this.setState({ key: { do: 'import', text: s.impText.trim() } });
        this.setState({ imp: false, impText: '' });
      },
      cats: d.cats.map((name) => ({ name, label: 'Remove category ' + name, remove: () => up({ cats: d.cats.filter((c) => c !== name) }) })),
      cc: {
        ...this.combo(
          'cc',
          uniq(this.catNames().concat(d.cats))
            .filter((n) => !d.cats.includes(n))
            .map(catOpt),
          addCat,
          addCat,
        ),
        menu: h(CatMenu, { taken: d.cats, pick: addCat, create: addCat, t: RED_T }),
      },
      cs: this.combo('cs', S.servers.filter((x) => !d.srv.includes(x.id)).map(srvOpt), (id) => up({ srv: d.srv.concat(id) }), null, 'Add new servers in Environments.'),
      envs: envs.map((env) => ({
        env,
        hosts: mine.filter((x) => x.env === env).map((x) => ({ ...x, info: [x.ip, ...x.cats].join(', '), label: 'Remove ' + x.f, remove: () => up({ srv: d.srv.filter((i) => i !== x.id) }) })),
      })),
      cantSave: !d.name.trim() || taken || s.busy || (s.vis === 'team' && !d.teams.filter(teamName).length),
      save: () => this.save(),
      delLabel: s.del ? 'Click again to delete' : 'Delete account',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', '/api/accounts/' + this.old.id, undefined, 'Account deleted')) go('Main');
      },
    };
  }
}

// ---------- environments
// A server is part of a cluster when its component is part of a cluster component that has its own server.
// The cluster gets one row; its parts are listed when it is selected.
const compOfF = (f) => S.elements.find((e) => e.fqdns.some((x) => x.toLowerCase() === (f || '').toLowerCase()));
const srvParent = (x) => {
  const c = compOfF(x.f);
  if (!c || !c.part) return null;
  const cl = S.elements.find((e) => e.id === c.part);
  return (cl && S.servers.find((y) => y.id !== x.id && cl.fqdns.some((f) => f.toLowerCase() === y.f.toLowerCase()))) || null;
};
const lowKind = (k) => (/^[A-Z][a-z]+(\s|$)/.test(k) ? k[0].toLowerCase() + k.slice(1) : k);
// 2.2: what a row of Environments is, for its tabs: a Nutanix cluster (with its nodes and CVMs under it) or a server
const isClusterRow = (x) => {
  const c = compOfF(x.f);
  return !!c && NX_KINDS.includes(c.kind);
};
class Environments extends Base {
  state = { q: '', fc: [], draft: null, add: null, aq: '', del: '', kind: 'all', env: '' };
  renderVals() {
    const s = this.state,
      q = s.q.trim().toLowerCase(),
      A = S.accounts;
    const acc = (x) => A.filter((a) => a.srv.includes(x.id)).map((a) => a.name);
    const up_ = new Map(S.servers.map((x) => [x.id, srvParent(x)])),
      top = S.servers.filter((x) => !up_.get(x.id));
    // nodes first, then what runs on them (a CVM depends on its node), then by name
    const onPart = (c) => ((c.deps || []).some((d) => d.id && S.elements.some((e) => e.id === d.id && e.part && e.part === c.part)) ? 1 : 0);
    const partsOf = (x) =>
      S.servers
        .filter((y) => (up_.get(y.id) || {}).id === x.id)
        .map((y) => ({ y, c: compOfF(y.f) || {} }))
        .sort((a, b) => onPart(a.c) - onPart(b.c) || (a.c.kind || '').localeCompare(b.c.kind || '') || a.y.f.localeCompare(b.y.f, undefined, { numeric: true }))
        .map((z) => z.y);
    const match = (x) => s.fc.every((c) => x.cats.includes(c)) && (!q || [x.f, x.ip, x.env, ...x.cats, ...acc(x)].join(' ').toLowerCase().includes(q));
    // 2.2: by kind and by environment
    const ofKind = (x, k) => k === 'all' || (k === 'cl') === (isClusterRow(x) || partsOf(x).length > 0),
      inEnv = (x) => !s.env || x.env === s.env,
      found = top.filter((x) => ofKind(x, s.kind) && inEnv(x) && (match(x) || partsOf(x).some(match)));
    const pickd = S.servers.find((x) => x.id === S.srvSel),
      pickUp = pickd && up_.get(pickd.id);
    const editing = !!s.draft,
      isNew = editing && !s.draft.id,
      sel = pickd && (found.includes(pickd) || (pickUp && found.includes(pickUp))) ? pickd : found[0] || top[0] || S.servers[0],
      cur = editing ? s.draft : sel || { f: '', ip: '', env: '', cats: [] },
      curAcc = isNew ? cur.acc : acc(cur);
    const curUp = !editing && sel && up_.get(sel.id),
      curParts = editing || !sel ? [] : partsOf(sel),
      curComp = !editing && sel && compOfF(sel.f);
    const kinds = (list) => {
      const m = new Map();
      list.forEach((y) => {
        const k = (compOfF(y.f) || {}).kind || 'Server';
        m.set(k, (m.get(k) || 0) + 1);
      });
      return [...m].map(([k, n]) => n + ' ' + lowKind(k) + (n === 1 ? '' : 's')).join(', ');
    };
    const pickSrv = (id) => {
      S.srvSel = id;
      this.setState({ draft: null, add: null, aq: '', del: '' });
    };
    const body = (x) => ({ f: x.f, ip: x.ip, env: x.env, cats: x.cats }),
      upd = (o) => this.setState((st) => ({ draft: { ...st.draft, ...o } }));
    const link = (n) => (isNew ? upd({ acc: cur.acc.concat(n) }) : act('POST', '/api/accounts/' + A.find((a) => a.name === n).id + '/add', { server: cur.id }, n + ' added to this server'));
    const names = uniq(this.catNames().concat(cur.cats)),
      addCat = (c) => (editing ? upd({ cats: uniq(cur.cats.concat(c)) }) : act('PUT', '/api/servers/' + cur.id, { ...body(cur), cats: uniq(cur.cats.concat(c)) }, 'Category added')),
      // 2.0d: an admin takes a category off the server, as it was added
      rmCat = (c) =>
        readOnly()
          ? roToast()
          : editing
            ? upd({ cats: cur.cats.filter((x) => x !== c) })
            : act('PUT', '/api/servers/' + cur.id, { ...body(cur), cats: cur.cats.filter((x) => x !== c) }, 'Category ' + c + ' removed from ' + cur.f),
      linked = A.filter((a) => curAcc.includes(a.name));
    const clComp = !editing && sel && isClusterRow(sel) ? compOfF(sel.f) : null;
    return {
      kinds: [
        ['all', 'All'],
        ['srv', 'Servers'],
        ['cl', 'Clusters'],
      ].map(([k, name]) => ({
        name,
        n: top.filter((x) => ofKind(x, k) && inEnv(x)).length,
        on: s.kind === k,
        bg: s.kind === k ? '#ffffff' : 'transparent',
        fw: s.kind === k ? 600 : 500,
        pick: () => this.setState({ kind: k }),
      })),
      envF: s.env,
      onEnvF: (e) => this.setState({ env: e.target.value }),
      isCl: !!clComp,
      clTabs: clComp
        ? [
            ['ov', 'Overview'],
            ['sto', 'Storage'],
            ['vg', 'Volume groups'],
            ['net', 'Networks'],
            ['pro', 'Protection'],
            ['vm', 'VMs'],
          ].map(([tab, name]) => ({ name, open: () => set({ over: { k: 'cl', id: clComp.id, tab } }) }))
        : [],
      q: s.q,
      onQ: (e) => this.setState({ q: e.target.value, add: null, del: '' }),
      fcats: s.fc.map((name) => ({ name, label: 'Stop searching in ' + name, remove: () => this.setState({ fc: s.fc.filter((c) => c !== name) }) })),
      cf: this.combo('cf', names.filter((n) => !s.fc.includes(n)).map(catOpt), (c) => this.setState({ fc: s.fc.concat(c), add: null })),
      cc: { ...this.combo('cc', names.filter((n) => !cur.cats.includes(n)).map(catOpt), addCat, addCat), menu: h(CatMenu, { taken: cur.cats, pick: addCat, create: addCat }) },
      catChips: (cur.cats || []).map((name) => ({ name, can: S.role === 'Admin', view: S.role !== 'Admin', label: 'Remove the category ' + name, remove: () => rmCat(name) })),
      ca: this.combo(
        'ca',
        A.filter((a) => !curAcc.includes(a.name)).map((a) => ({ id: a.name, name: a.name, sub: a.restricted ? 'Admins only' : a.desc })),
        link,
        null,
        'Add new accounts in the vault.',
      ),
      rows: found.map((x) => {
        const on = !editing && (x.id === cur.id || (curUp && curUp.id === x.id)),
          ps = partsOf(x),
          hit = !match(x) && ps.find(match),
          pa = uniq(ps.flatMap(acc));
        return {
          ...x,
          catText: x.cats.join(', '),
          accText: (acc(x).join(', ') || 'None') + (pa.length ? '; on its parts: ' + pa.join(', ') : ''),
          on,
          bg: on ? '#e3e9ff' : '#ffffff',
          partsText: ps.length ? kinds(ps) : '',
          hit: hit ? 'Found in ' + hit.f : '',
          pick: () => pickSrv(hit ? hit.id : x.id),
        };
      }),
      partOf: curUp ? { f: curUp.f, open: () => pickSrv(curUp.id) } : null,
      ...(() => {
        const ways = curComp ? wayButtons(curComp) : [];
        return { hasWays: ways.length > 0, ways };
      })(),
      kindLine: curComp ? curComp.kind + (curUp ? ' of ' + ((S.elements.find((e) => e.id === curComp.part) || {}).name || curUp.f) : curParts.length ? ', made of ' + kinds(curParts) : '') : '',
      hasParts: curParts.length > 0,
      partsTitle: 'Its ' + (curParts.length ? kinds(curParts) : ''),
      partsHelp: 'Open one to see or link the accounts that work on it.',
      parts: curParts.map((y) => {
        const n = acc(y).length;
        return { f: y.f, sub: [(compOfF(y.f) || {}).kind || 'Server', y.ip, n ? nOf(n, 'account', 'accounts') : 'No account'].join(' · '), open: () => pickSrv(y.id) };
      }),
      noRows: found.length === 0,
      cur,
      hasCur: editing || !!sel,
      linked: linked.map((a) => ({
        ...a,
        open: () => {
          S.sel = a.name;
        },
        canUnlink: S.role === 'Admin',
        ul: 'Remove ' + a.name + ' from this server',
        unlink: () =>
          readOnly()
            ? roToast()
            : isNew
              ? upd({ acc: (cur.acc || []).filter((n) => n !== a.name) })
              : act('DELETE', '/api/accounts/' + a.id + '/servers/' + cur.id, undefined, a.name + ' no longer works on ' + cur.f),
      })),
      noAcc: linked.length === 0,
      editing,
      viewing: !editing,
      formTitle: isNew ? 'New server' : 'Edit server',
      startNew: () => {
        this.setState({ draft: { f: '', ip: '', env: S.envNames[0], cats: [], acc: [] }, add: null, aq: '' });
      },
      startEdit: () => this.setState({ draft: { ...sel }, add: null, aq: '', del: '' }),
      cancelNew: () => this.setState({ draft: null, add: null }),
      onF: (e) => upd({ f: e.target.value }),
      curIps: h(Values, {
        id: 'nip',
        one: 'IP address',
        many: 'IP addresses',
        add: 'Add an IP address',
        list: split(cur.ip || ''),
        onList: (l) => upd({ ip: l.join(', ') }),
        most: 10,
        look: 'user',
        wrong: notIp,
      }),
      onEnv: (e) => upd({ env: e.target.value }),
      cantSave: !cur.f.trim() || !cur.ip.trim(),
      saveNew: async () => {
        const d = s.draft,
          r = await act(
            d.id ? 'PUT' : 'POST',
            '/api/servers' + (d.id ? '/' + d.id : ''),
            { ...body(d), acc: (d.acc || []).map((n) => (A.find((a) => a.name === n) || {}).id).filter(Boolean) },
            'Server saved',
          );
        if (r) {
          S.srvSel = d.id || r.id;
          this.setState({ draft: null, add: null, q: '', fc: [] });
        }
      },
      delLabel: s.del === cur.id && cur.id ? 'Click again to delete' : 'Delete',
      del: async () => {
        if (s.del !== cur.id) return this.setState({ del: cur.id });
        if (await act('DELETE', '/api/servers/' + cur.id, undefined, 'Server deleted')) this.setState({ del: '' });
      },
    };
  }
}

// ---------- my secrets
const SECRET_TABS = [
  ['all', 'All', () => true],
  ['pw', 'Logins', (x) => x.type === 'Password'],
  ['ssh', 'SSH keys', (x) => /^SSH/.test(x.type)],
  ['kube', 'Kubeconfigs', (x) => x.type === 'kubeconfig'], // 2.4c
];
class MySecrets extends Base {
  state = { len: 24, sym: true, pw: genPw(), pn: '', kt: 'ed', kn: '', kc: me(), open: {}, del: '', busy: false, tab: 'all', kubePick: '', kubeAdd: 0 };
  async get(r, how) {
    try {
      return (await call('POST', '/api/secrets/' + r.id + '/reveal', { how })).value;
    } catch (e) {
      toast(e.message);
      return null;
    }
  }
  renderVals() {
    const s = this.state,
      kube = s.tab === 'kube',
      list = S.secrets.filter(SECRET_TABS.find((x) => x[0] === s.tab)[2]);
    const tabsView = h(
      'div',
      { key: 'tabs', style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } },
      h(
        'div',
        { role: 'tablist', 'aria-label': 'My secrets', style: { display: 'flex', flexWrap: 'wrap', gap: 6, padding: 4, borderRadius: 14, background: '#eef1f8' } },
        SECRET_TABS.map(([id, label, f]) =>
          h(
            'button',
            {
              key: id,
              type: 'button',
              role: 'tab',
              'aria-selected': s.tab === id,
              onClick: () => this.setState({ tab: id }),
              style: {
                minHeight: 40,
                padding: '0 16px',
                borderRadius: 10,
                border: 0,
                font: 'inherit',
                fontWeight: s.tab === id ? 600 : 500,
                cursor: 'pointer',
                background: s.tab === id ? '#ffffff' : 'transparent',
                color: '#101a3a',
                boxShadow: s.tab === id ? '0 1px 2px rgba(16,26,58,.12)' : 'none',
              },
            },
            label + ' (' + S.secrets.filter(f).length + ')',
          ),
        ),
      ),
      h('span', { style: { flex: 1 } }),
      (s.tab === 'all' || kube) &&
        h(
          'button',
          {
            type: 'button',
            onClick: () => (readOnly() ? roToast() : this.setState({ tab: 'kube', kubeAdd: Date.now() })),
            style: { minHeight: 46, padding: '0 20px', borderRadius: 12, border: 0, background: '#2346e8', color: '#ffffff', font: 'inherit', fontWeight: 600, cursor: 'pointer' },
          },
          'Add a kubeconfig',
        ),
    );
    return {
      tabsView,
      kubeView: kube
        ? h(KubeconfigsView, {
            key: 'kube',
            call,
            toast,
            secrets: S.secrets,
            done: (st) => set(st),
            download,
            copyLater,
            readOnly: readOnly(),
            roToast,
            first: s.kubePick,
            addSignal: s.kubeAdd,
          })
        : null,
      has: !kube && list.length > 0,
      empty: !kube && list.length === 0,
      // 2.5a (Jerem, 18 December 15:42: "the same view if I select logins or ssh keys or kubeconfigs"): each tab has its own form only
      formPw: s.tab === 'all' || s.tab === 'pw',
      formKey: s.tab === 'all' || s.tab === 'ssh',
      emptyText:
        { pw: 'No password saved yet. Make one below.', ssh: 'No SSH key saved yet. Make one below.' }[s.tab] || 'Nothing saved yet. Make a password or an SSH key below, or add a kubeconfig.',
      rows: list.map((r) => {
        const ssh = /^SSH/.test(r.type),
          kc = r.type === 'kubeconfig',
          open = s.open[r.id] !== undefined;
        if (kc)
          return {
            ...r,
            type: 'Kubeconfig',
            isKey: false,
            open: false,
            val: '',
            copy: () => this.setState({ tab: 'kube', kubePick: r.id }),
            showLabel: 'Open',
            show: () => this.setState({ tab: 'kube', kubePick: r.id }),
            delLabel: s.del === r.id ? 'Click again' : 'Delete',
            del: () => {
              if (readOnly()) return roToast();
              if (s.del !== r.id) return this.setState({ del: r.id });
              act('DELETE', '/api/secrets/' + r.id, undefined, r.name + ' deleted');
            },
          };
        return {
          ...r,
          isKey: /key/i.test(r.type),
          open,
          val: s.open[r.id] || '',
          copy: () => (ssh ? copyText(r.pub, 'Public key') : copyLater(() => this.get(r, 'copy'), r.type === 'Password' ? 'Password' : 'Private key')),
          showLabel: open ? 'Hide' : 'Show',
          show: async () => {
            if (open) {
              const o = { ...s.open };
              delete o[r.id];
              return this.setState({ open: o });
            }
            const v = ssh ? r.pub : await this.get(r, 'show');
            if (v !== null) this.setState((z) => ({ open: { ...z.open, [r.id]: v } }));
          },
          dl: async () => {
            const v = await this.get(r, 'copy');
            if (v !== null) download(r.name.replace(/[^A-Za-z0-9._-]+/g, '-') + '.key', v);
          },
          delLabel: s.del === r.id ? 'Click again' : 'Delete',
          del: () => {
            if (readOnly()) return roToast();
            if (s.del !== r.id) return this.setState({ del: r.id });
            act('DELETE', '/api/secrets/' + r.id, undefined, r.name + ' deleted');
          },
        };
      }),
      chars: color(s.pw),
      len: s.len,
      sym: s.sym,
      pn: s.pn,
      kn: s.kn,
      kc: s.kc,
      isEd: s.kt === 'ed',
      isRsa: s.kt === 'rsa',
      noPn: !s.pn.trim() || readOnly() || s.busy,
      noKn: !s.kn.trim() || readOnly() || s.busy,
      onLen: (e) => {
        const len = Number(e.target.value);
        this.setState({ len, pw: genPw(len, s.sym) });
      },
      onSym: (e) => {
        const sym = e.target.checked;
        this.setState({ sym, pw: genPw(s.len, sym) });
      },
      again: () => this.setState({ pw: genPw(s.len, s.sym) }),
      onPn: (e) => this.setState({ pn: e.target.value }),
      onKn: (e) => this.setState({ kn: e.target.value }),
      onKc: (e) => this.setState({ kc: e.target.value }),
      setEd: () => this.setState({ kt: 'ed' }),
      setRsa: () => this.setState({ kt: 'rsa' }),
      savePw: async () => {
        this.setState({ busy: true });
        const r = await act('POST', '/api/secrets', { kind: 'password', name: s.pn.trim(), value: s.pw }, 'Password saved');
        this.setState(r ? { busy: false, pn: '', pw: genPw(s.len, s.sym) } : { busy: false });
      },
      saveKey: async () => {
        this.setState({ busy: true });
        const r = await act('POST', '/api/secrets', { kind: s.kt === 'ed' ? 'ed25519' : 'rsa', name: s.kn.trim(), comment: s.kc }, 'SSH key saved');
        this.setState(r ? { busy: false, kn: '' } : { busy: false });
      },
    };
  }
}

// ---------- certificates
const KIND = { CA: 'Everyone', Windows: 'Windows', Linux: 'Linux', Other: 'Other' },
  USE = { Linux: 'Linux', Windows: 'Windows', Other: 'Other equipment' };
const isV4 = (x) => /^\d{1,3}(\.\d{1,3}){3}$/.test(x) && x.split('.').every((n) => +n < 256 && String(+n) === n);
const isV6 = (x) => {
  try {
    return x.includes(':') && /^[0-9a-f:.]+$/i.test(x) && !!new URL('http://[' + x + ']/');
  } catch (e) {
    return false;
  }
};
const isIp = (x) => isV4(x) || isV6(x);
const notIp = (x) => (isIp(x) ? '' : x + ' is not an IP address.');
const LABEL = '[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?';
const isName = (x) => x.length < 254 && new RegExp('^' + LABEL + '(\\.' + LABEL + ')*$', 'i').test(x) && !/^[0-9.]+$/.test(x);
const isFqdn = (x) => isName(x) && /\..*[a-z]/i.test(x);
const split = (t) => t.split(/[\s,;]+/).filter(Boolean);
const facts = (r) =>
  [{ t: r.type === 'app' ? 'Application' : 'FQDN', v: r.name }].concat(
    (r.aliases || []).length ? { t: r.aliases.length === 1 ? 'Alias' : 'Aliases', v: r.aliases.join('\n') } : [],
    (r.ips || []).length ? { t: r.ips.length === 1 ? 'IP address' : 'IP addresses', v: r.ips.join('\n') } : [],
  );
const extra = (r) =>
  [
    (r.aliases || []).length ? r.aliases.length + (r.aliases.length === 1 ? ' alias' : ' aliases') : '',
    (r.ips || []).length ? r.ips.length + (r.ips.length === 1 ? ' IP address' : ' IP addresses') : '',
  ]
    .filter(Boolean)
    .join(', ');
class Certificates extends Base {
  state = {
    q: '',
    kind: 'All',
    sel: '',
    form: false,
    use: 'Linux',
    type: 'server',
    fqdn: '',
    appName: '',
    aliases: [],
    ips: [],
    aliasErr: '',
    ipErr: '',
    key: 'gen',
    csrText: '',
    why: '',
    note: '',
    req: null,
    add: null,
    aq: '',
    busy: false,
  };
  renderVals() {
    const s = this.state,
      q = s.q.trim().toLowerCase(),
      vis = S.certs;
    const found = vis.filter((c) => (s.kind === 'All' || c.kind === s.kind) && (!q || c.name.toLowerCase().includes(q))),
      cur = found.find((c) => c.id === s.sel) || found[0] || vis[0] || { name: '', kind: 'CA', exp: '' };
    const tone = { Waiting: ['#ffe2a3', '#4a2f00'], Issued: ['#d8f3e6', '#07452f'], Rejected: ['#fde0dd', '#8c0f16'] };
    const addIps = (t) => {
      const l = split(t),
        bad = l.filter((x) => !isIp(x));
      this.setState((st) => ({ ips: uniq(st.ips.concat(l.filter(isIp).map((x) => x.toLowerCase()))), ipErr: bad.length ? 'Not an IP address: ' + bad.join(', ') : '' }));
    };
    const addAlias = (t) => {
      const l = split(t),
        bad = l.filter((x) => !isName(x)),
        ip = bad.find(isIp);
      this.setState((st) => ({
        aliases: uniq(st.aliases.concat(l.filter(isName).map((x) => x.toLowerCase()))),
        aliasErr: ip ? ip + ' is an IP address. Add it below.' : bad.length ? 'Not a valid name: ' + bad.join(', ') : '',
      }));
    };
    const fq = s.fqdn.trim().toLowerCase(),
      server = s.type === 'server';
    const choice = (key, list) =>
      list.map(([id, name]) => ({ name, on: s[key] === id, bd: s[key] === id ? '#2346e8' : '#dce1ee', bg: s[key] === id ? '#e3e9ff' : '#ffffff', pick: () => this.setState({ [key]: id }) }));
    const req = s.req && S.reqs.find((r) => r.id === s.req),
      it = req || cur,
      isCaCert = !req && cur.kind === 'CA',
      base = (it.name || 'certificate').toLowerCase().replace(/[^a-z0-9.]+/g, '-'),
      fileOf = (n) =>
        (n || '')
          .toLowerCase()
          .replace(/[^a-z0-9.]+/g, '-')
          .replace(/^[-.]+|[-.]+$/g, '') || 'certificate',
      file = fileOf(it.name) + '.crt',
      cas = S.certs.filter((c) => c.kind === 'CA');
    const fl = (t, f, run) => ({ t, file: f, label: 'Download ' + t, dl: run }),
      part = (t, f, k) => fl(t, f, () => saveFrom('GET', '/api/certs/' + cur.id + '/files/' + k)),
      rid = req ? req.id : cur.reqId || undefined,
      asked = S.reqs.find((r) => r.id === rid),
      app = (asked || it).type === 'app',
      mine = !!asked && asked.who === me(),
      myKey = rid !== undefined && S.secrets.some((x) => x.keyOf === rid),
      roots = cas.filter((c) => c.root),
      rootFile = roots.length === 1 ? fileOf(roots[0].name) + '.crt' : 'root-ca.crt';
    const caFiles = { t: 'CA chain', files: [part('Root CA only', rootFile, 'root'), part('Root CA + Sub CA', rootFile.replace(/(-root-ca)?\.crt$/, '') + '-ca-chain.crt', 'chain')] };
    const saved = asked
      ? [fl('Certificate request', base + '.csr', () => saveFrom('POST', '/api/requests/' + rid + '/csr'))].concat(
          myKey ? fl('Private key', base + '.key', () => saveFrom('POST', '/api/requests/' + rid + '/key')) : [],
        )
      : [];
    const groups = isCaCert
      ? cur.root
        ? [{ t: 'This certificate', files: [part('Root CA only', file, 'root')] }]
        : [{ t: 'This certificate', files: [part('Sub CA only', file, 'cert')] }, caFiles]
      : (req
          ? []
          : [
              {
                t: app ? 'Application certificate' : 'Server certificate',
                files: [part(app ? 'Application only' : 'Server only', base + '.crt', 'cert'), part((app ? 'Application' : 'Server') + ' + Sub CA + Root CA', base + '-full-chain.crt', 'full')],
              },
              caFiles,
            ]
        ).concat(saved.length ? { t: 'Saved with the request', files: saved } : []);
    const keyNote =
      isCaCert || myKey || rid === undefined
        ? ''
        : asked && asked.key === 'From a CSR'
          ? 'The private key stayed with the person who created the CSR.'
          : mine
            ? 'The private key is no longer in My secrets.'
            : 'The private key is only available to the person who requested this certificate.';
    return {
      q: s.q,
      onQ: (e) => this.setState({ q: e.target.value }),
      note: s.note,
      kinds: ['All', 'CA', 'Linux', 'Windows', 'Other'].map((id) => ({
        name: id,
        on: s.kind === id,
        bg: s.kind === id ? '#ffffff' : 'transparent',
        fw: s.kind === id ? 600 : 500,
        pick: () => this.setState({ kind: id }),
      })),
      rows: found.map((c) => {
        const on = !s.form && !req && c.id === cur.id;
        return { ...c, kindText: KIND[c.kind], soon: c.soon || '', on, bg: on ? '#e3e9ff' : '#ffffff', pick: () => this.setState({ sel: c.id, req: null, form: false, note: '' }) };
      }),
      noRows: found.length === 0,
      hasReqs: S.reqs.some((r) => r.who === me()),
      noReqs: !S.reqs.some((r) => r.who === me()),
      reqs: S.reqs
        .filter((r) => r.who === me())
        .map((r) => ({
          ...r,
          reason: r.reason || '',
          extra: extra(r),
          pick: () => {
            const c = r.status === 'Issued' && S.certs.find((x) => x.reqId === r.id);
            this.setState(c ? { sel: c.id, req: null, kind: 'All', q: '', form: false, note: '' } : { req: r.id, form: false, note: '' });
            window.scrollTo(0, 0);
          },
          bg: tone[r.status][0],
          fg: tone[r.status][1],
        })),
      cur: {
        ...it,
        name: it.name || 'No certificate yet',
        file,
        store: cur.root ? 'Root' : 'CA',
        info: req
          ? 'Sent ' + req.sent + '. ' + (req.status === 'Waiting' ? 'An admin has not answered yet.' : req.status + '. ' + (req.reason || ''))
          : !cur.name
            ? 'Nothing is published yet.'
            : (isCaCert ? 'Certificate authority' : 'Certificate') + ', expires ' + cur.exp,
      },
      isCa: isCaCert && !!cur.name,
      csrNote: '',
      viewing: !s.form,
      form: s.form,
      groups: it.name ? groups : [],
      keyNote,
      covers: isCaCert ? [] : facts(it).slice(1),
      openForm: () =>
        readOnly()
          ? roToast()
          : this.setState({
              form: true,
              use: 'Linux',
              type: 'server',
              fqdn: '',
              appName: '',
              aliases: [],
              ips: [],
              aliasErr: '',
              ipErr: '',
              key: 'gen',
              csrText: '',
              why: '',
              note: '',
              add: null,
              aq: '',
            }),
      closeForm: () => this.setState({ form: false, add: null }),
      uses: choice('use', Object.entries(USE)),
      keys: choice('key', [
        ['gen', S.app + ' creates it and saves it in My secrets'],
        ['csr', 'I already have a certificate request (CSR)'],
      ]),
      csr: s.key === 'csr',
      csrText: s.csrText,
      onCsr: (e) => this.setState({ csrText: e.target.value }),
      why: s.why,
      onWhy: (e) => this.setState({ why: e.target.value }),
      types: choice('type', [
        ['server', 'A server, with its FQDN'],
        ['app', 'An application only'],
      ]),
      isServer: server,
      isAppOnly: !server,
      fqdn: s.fqdn,
      onFqdn: (e) => this.setState({ fqdn: e.target.value }),
      fqdnErr: fq.length > 3 && !isFqdn(fq) ? 'Enter the full name, such as web01.myhomelab.local.' : '',
      fqdnOpts:
        fq.length < 2 || S.servers.some((x) => x.f.toLowerCase() === fq)
          ? []
          : S.servers
              .filter((x) => (x.f + ' ' + x.ip).toLowerCase().includes(fq))
              .slice(0, 4)
              .map((x) => ({
                ...x,
                pick: () => {
                  this.setState({ fqdn: x.f });
                  addIps(x.ip);
                },
              })),
      appName: s.appName,
      onApp: (e) => this.setState({ appName: e.target.value.slice(0, 64) }),
      aliasErr: s.aliasErr,
      ipErr: s.ipErr,
      aliasChips: s.aliases.map((name) => ({ name, label: 'Remove alias ' + name, remove: () => this.setState({ aliases: s.aliases.filter((n) => n !== name) }) })),
      ipChips: s.ips.map((name) => ({ name, label: 'Remove IP address ' + name, remove: () => this.setState({ ips: s.ips.filter((n) => n !== name) }) })),
      cal: this.combo('cal', [], addAlias, addAlias, '', 'Add'),
      cip: this.combo(
        'cip',
        S.servers.flatMap((x) => split(x.ip).map((ip) => ({ id: ip, name: ip, sub: x.f }))).filter((x) => !s.ips.includes(x.id)),
        addIps,
        addIps,
        '',
        'Add',
      ),
      cantSend: s.busy || readOnly() || (server ? !isFqdn(fq) : !s.appName.trim()) || (s.key === 'csr' && !s.csrText.trim()),
      send: async () => {
        this.setState({ busy: true });
        const r = await act('POST', '/api/requests', {
          type: s.type,
          name: server ? fq : s.appName.trim(),
          aliases: s.aliases,
          ips: s.ips,
          kind: s.use,
          csr: s.key === 'csr' ? s.csrText : '',
          why: s.why,
        });
        this.setState(r ? { busy: false, form: false, add: null, req: r.id, note: 'Request sent to the admins.' } : { busy: false });
        if (r) window.scrollTo(0, 0);
      },
    };
  }
}
// ---------- certificates (admins)
class CertAdmin extends Base {
  state = {
    sel: null,
    rejecting: false,
    reason: '',
    note: '',
    pub: false,
    pk: 'Linux',
    pv: 'all',
    file: null,
    signed: null,
    names: {},
    wd: '',
    n: 0,
    busy: false,
    tAddr: '',
    tRes: null,
    tErr: '',
    tBusy: false,
  };
  // Coming from "Look at its certificates" (Versions from Prism): read that server at once.
  componentDidMount() {
    if (!S.trustAddr) return;
    const a = S.trustAddr;
    S.trustAddr = '';
    this.setState({ tAddr: a }, () => {
      this.trustLook();
      setTimeout(() => document.getElementById('trust')?.scrollIntoView({ block: 'start' }));
    });
  }
  // Trust the CA of a server: read what it sends. Nothing is trusted until an admin publishes a CA.
  async trustLook() {
    const a = this.state.tAddr.trim();
    if (a.length < 3 || this.state.tBusy) return;
    this.setState({ tBusy: true, tErr: '', tRes: null });
    try {
      const d = await call('POST', '/api/certificates/inspect', { address: a });
      this.setState({ tBusy: false, tRes: d });
    } catch (e) {
      this.setState({ tBusy: false, tErr: e.message });
    }
  }
  trustVals() {
    const s = this.state,
      t = s.tRes,
      at = t ? t.host + ':' + t.port : '';
    return {
      tAddr: s.tAddr,
      onTAddr: (e) => this.setState({ tAddr: e.target.value }),
      tKey: (e) => {
        if (e.key === 'Enter') this.trustLook();
      },
      tLook: () => this.trustLook(),
      tNoLook: s.tBusy || s.tAddr.trim().length < 3,
      tLookLabel: s.tBusy ? 'Reading…' : 'Look at its certificates',
      tErr: s.tErr,
      tHas: !!t,
      tSummary: !t ? '' : t.trusted ? 'IT Factory trusts ' + at + '. Calls to it will work.' : 'IT Factory does not trust ' + at + ' yet. ' + t.why,
      tBg: t && t.trusted ? '#e3f4ec' : '#fde8e6',
      tFg: t && t.trusted ? '#07452f' : '#7a1712',
      // 2.5c: a vCenter signs with a CA of its own that it does not send: IT Factory read it on the vCenter, an admin trusts it here
      tFound: t && t.found ? { ...t.found, title: t.found.name + ', valid until ' + t.found.until } : null,
      tFoundAt: at,
      tTrust: async () => {
        const d = await act('POST', '/api/certificates/trust', { pem: t.found.pem, source: t.found.at });
        if (d) {
          toast(at + ' is trusted: its certificate authority is published');
          this.trustLook();
        }
      },
      tMissing:
        t && t.missing && !t.found
          ? 'The server does not send the certificate authority that signed the last certificate below (' +
            t.missing +
            '). Publish it from your PKI with "Publish a certificate", for "Certificate authority", then look again.'
          : '',
      tOwn:
        t && t.ownSigned
          ? 'The server uses a certificate it signed itself. Better: give it one signed by your PKI (on Prism: Settings, SSL Certificate, Replace certificate), then publish your PKI certificate authority here.'
          : '',
      tCerts: t
        ? t.certs.map((x, i) => ({
            ...x,
            pos: i === 0 ? 'Its own certificate' : 'Sent with it',
            what: x.ca ? (x.selfSigned ? 'Root certificate authority' : 'Certificate authority') : x.selfSigned ? 'Server, signed by itself' : 'Server',
            namesText: x.names.join(', '),
            canPub: x.ca && !x.published,
            isPub: x.published,
            pubAl: 'Publish ' + x.name + ' as certificate authority',
            publish: async () => {
              const d = await act('POST', '/api/certificates/trust', { pem: x.pem, source: at });
              if (d) {
                toast(d.names.join(', ') + ' published as certificate authority');
                this.trustLook();
              }
            },
          }))
        : [],
    };
  }
  look(r) {
    if (r && r.id && this.state.names[r.id] === undefined) {
      this.state.names[r.id] = null;
      call('GET', '/api/requests/' + r.id + '/names').then(
        (d) => this.setState((z) => ({ names: { ...z.names, [r.id]: d } })),
        () => {},
      );
    }
  }
  renderVals() {
    const s = this.state,
      open = S.reqs.filter((r) => r.status === 'Waiting'),
      cur = open.find((r) => r.id === s.sel) || open[0] || { aliases: [], ips: [], name: '', type: 'server', who: '', kind: 'Linux', key: '', why: '' },
      dom = (S.dirs.find((d) => d.type === 'Active Directory') || {}).name || '';
    if (cur.id) setTimeout(() => this.look(cur));
    const reset = { rejecting: false, reason: '', signed: null },
      inside = s.names[cur.id],
      dns = (cur.type === 'app' ? [] : [cur.name]).concat(cur.aliases),
      inDom = dns.every((n) => !n.includes('.') || n.endsWith('.' + dom)),
      ipsOf = S.servers.flatMap((v) => split(v.ip)),
      unknownIps = cur.ips.filter((x) => !ipsOf.includes(x)),
      known = S.servers.some((x) => x.f === cur.name),
      dup = S.certs.some((c) => c.name === cur.name && c.kind === cur.kind);
    const check = (t, ok, bad) => ({ t, s: ok ? 'Yes' : bad, k: ok ? '#0b6b4a' : '#8a4b00' }),
      base =
        cur.name
          .toLowerCase()
          .replace(/[^a-z0-9.]+/g, '-')
          .replace(/^[-.]+|[-.]+$/g, '') || 'certificate';
    return {
      ...this.trustVals(),
      heading: open.length === 0 ? 'No request is waiting' : open.length === 1 ? '1 request is waiting' : open.length + ' requests are waiting',
      note: s.note,
      hasReq: open.length > 0,
      cur: {
        ...cur,
        who: short(cur.who),
        kind: (cur.type === 'app' ? 'Application only, for ' : 'Server, for ') + USE[cur.kind].toLowerCase().replace('linux', 'Linux').replace('windows', 'Windows') + ', asked by ' + short(cur.who),
      },
      facts: facts(cur),
      reqs: open.map((r) => ({
        ...r,
        who: short(r.who),
        on: r.id === cur.id,
        bg: r.id === cur.id ? '#fde8e6' : 'transparent',
        pick: () => this.setState({ sel: r.id, note: '', ...reset, n: s.n + 1 }),
      })),
      checks: [
        dom && dns.length && check('Names end in ' + dom, inDom, 'No, check before signing'),
        cur.type === 'server' && check('Server is listed in Environments', known, 'No, check before signing'),
        cur.ips.length && check('IP addresses are listed in Environments', !unknownIps.length, 'Not listed: ' + unknownIps.join(', ')),
        inside && cur.key === 'From a CSR' && check('The pasted request holds only these names', !inside.extra.length, 'No, also: ' + inside.extra.join(', ')),
        check('No certificate has this name yet', !dup, 'No, it will be replaced'),
      ].filter(Boolean),
      signCmd: 'certreq -submit -attrib "CertificateTemplate:WebServer" ' + base + '.csr ' + base + '.cer',
      onSigned: (e) => this.setState({ signed: e.target.files[0] || null }),
      noSigned: !s.signed || s.busy,
      rejecting: s.rejecting,
      deciding: !s.rejecting,
      reason: s.reason,
      noReason: !s.reason.trim(),
      onReason: (e) => this.setState({ reason: e.target.value }),
      startReject: () => this.setState({ rejecting: true }),
      stopReject: () => this.setState({ rejecting: false, reason: '' }),
      dlCsr: () => saveFrom('POST', '/api/requests/' + cur.id + '/csr'),
      approve: async () => {
        this.setState({ busy: true });
        const d = await act('POST', '/api/requests/' + cur.id + '/issue', form({ file: s.signed }));
        this.setState(
          d
            ? {
                ...reset,
                busy: false,
                note:
                  'Issued. ' +
                  short(cur.who) +
                  ' can download ' +
                  cur.name +
                  ' now.' +
                  (d.missing.length ? ' Warning: the certificate does not hold ' + d.missing.join(', ') + '.' : '') +
                  (d.cas.length ? ' Also published: ' + d.cas.join(', ') + '.' : ''),
              }
            : { busy: false },
        );
      },
      reject: async () => {
        if (await act('POST', '/api/requests/' + cur.id + '/reject', { reason: s.reason.trim() })) this.setState({ ...reset, note: 'Rejected. ' + short(cur.who) + ' can see the reason.' });
      },
      pub: s.pub,
      togglePub: () => this.setState({ pub: !s.pub, file: null }),
      pk: s.pk,
      onPk: (e) => this.setState({ pk: e.target.value }),
      pv: s.pv,
      onPv: (e) => this.setState({ pv: e.target.value }),
      onFile: (e) => this.setState({ file: e.target.files[0] || null }),
      publish: async () => {
        if (!s.file) return toast('Choose a certificate file first');
        const d = await act('POST', '/api/certs', form({ file: s.file, kind: s.pk === 'Certificate authority' ? 'CA' : s.pk, hidden: s.pv === 'admin' }));
        if (d) {
          this.setState({ pub: false, file: null });
          toast(d.names.join(', ') + ' published');
        }
      },
      pubs: S.certs.map((c) => ({
        ...c,
        kindText: KIND[c.kind] + (c.hidden ? ', admins only' : ''),
        exp: c.exp + (c.soon ? ', ' + c.soon.toLowerCase() : ''),
        replace: async () => {
          const f = await pickFile('.pem,.crt,.cer,.p7b');
          if (f) act('PUT', '/api/certs/' + c.id + '/file', form({ file: f }), c.name + ' replaced');
        },
        wl: s.wd === c.id ? 'Click again' : 'Withdraw',
        withdraw: async () => {
          if (s.wd !== c.id) return this.setState({ wd: c.id });
          await act('DELETE', '/api/certs/' + c.id, undefined, c.name + ' withdrawn');
          this.setState({ wd: '' });
        },
      })),
    };
  }
}

// ---------- directories
const STATUS = {};
class Settings extends Base {
  state = { adding: false, em: false, emPass: '' };
  componentDidMount() {
    S.dirs
      .filter((d) => d.on && isLdap(d))
      .forEach((d) => {
        call('GET', '/api/dirs/' + d.id + '/status').then(
          (r) => {
            STATUS[d.id] = r.status;
            this.setState({});
          },
          () => {},
        );
      });
  }
  renderVals() {
    const s = this.state,
      n = (id) => Object.keys(S.map).filter((k) => k.startsWith(id + '|')).length,
      add = (type) => () => {
        S.curDir = 'new:' + type;
      };
    return {
      adding: s.adding,
      addLabel: 'Add directory',
      toggleAdd: () => this.setState({ adding: !s.adding }),
      hasAd: S.dirs.some((d) => d.type === 'Active Directory'),
      addAd: add('Active Directory'),
      addLdap: add('LDAP'),
      addSaml: add('SAML'),
      addOidc: add('OpenID Connect'),
      noDirs: !S.dirs.length,
      dirs: S.dirs.map((d) => {
        const sso = !isLdap(d),
          g = n(d.id);
        return {
          ...d,
          status: !d.on ? 'Turned off' : sso ? 'Turned on' : STATUS[d.id] || 'Checking',
          enc: sso ? 'HTTPS, signed' : d.enc + ', certificate checked',
          groups: g === 0 ? 'No groups' : g === 1 ? '1 group' : g + ' groups',
          sw: 'Allow sign-in from ' + d.name,
          just: d.on ? 'flex-end' : 'flex-start',
          bg: d.on ? '#b3161f' : '#8b7a78',
          toggle: () => act('POST', '/api/dirs/' + d.id + '/switch'),
          conf: () => {
            S.curDir = d.id;
          },
          goGroups: () => {
            S.curDir = d.id;
          },
        };
      }),
      emState: S.emergency.on ? 'It is on' + (S.emergency.changed ? ', its password was changed on ' + S.emergency.changed : '') + '.' : 'It is off.',
      em: s.em,
      toggleEm: () => this.setState({ em: !s.em, emPass: '' }),
      emPass: s.emPass,
      onEmPass: (e) => this.setState({ emPass: e.target.value }),
      genEm: () => this.setState({ emPass: genPw(24, false) }),
      emCant: s.emPass.length < 16,
      saveEm: async () => {
        if (await act('PUT', '/api/emergency', { password: s.emPass }, 'Emergency password changed')) this.setState({ em: false, emPass: '' });
      },
    };
  }
}
class Connection extends Base {
  constructor(p) {
    super(p);
    const isNew = S.curDir.startsWith('new:'),
      d = S.dirs.find((x) => x.id === S.curDir);
    this.isNew = isNew || !d;
    if (!d && !isNew) setTimeout(() => go('Settings'));
    const c = (d || {}).config || {},
      type = isNew ? S.curDir.slice(4) : (d || { type: 'Active Directory' }).type,
      id = d ? d.id : [...crypto.getRandomValues(new Uint8Array(8))].map((x) => x.toString(16).padStart(2, '0')).join('');
    this.state = {
      steps: null,
      testing: false,
      del: false,
      error: '',
      busy: false,
      d: {
        id,
        type,
        name: d ? d.name : '',
        servers: c.servers && c.servers.length ? c.servers : ['', ''],
        enc: c.enc || 'LDAPS',
        user: c.user || '',
        password: '',
        base: c.base || '',
        attr: c.attr || '',
        ca: c.ca || '',
        metadata_url: c.metadata_url || '',
        metadata_xml: c.metadata_xml || '',
        issuer: c.issuer || '',
        client_id: c.client_id || '',
        group_attr: c.group_attr || '',
        user_attr: c.user_attr || '',
      },
    };
    this.hasPass = !!(d && d.hasPass);
  }
  body() {
    return { ...this.state.d, name: this.state.d.name.trim(), is_new: this.isNew };
  }
  async test() {
    this.setState({ testing: true, error: '', steps: null });
    try {
      const r = await call('POST', '/api/dirs/test', this.body());
      this.setState({ steps: r.steps, testing: false });
    } catch (e) {
      this.setState({ testing: false, error: e.message });
    }
  }
  async save() {
    this.setState({ busy: true, error: '' });
    try {
      const r = await call('POST', '/api/dirs', this.body());
      delete GROUPS[this.state.d.id];
      delete STATUS[this.state.d.id];
      set(r.state);
      toast('Directory saved' + inEnvs(r.added));
      if (this.isNew) {
        S.curDir = r.id;
        go('Groups');
      } else go('Settings');
    } catch (e) {
      this.setState({ busy: false, error: e.message });
    }
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      ad = d.type === 'Active Directory',
      sso = !isLdap(d),
      up = (o) => this.setState((z) => ({ d: { ...z.d, ...o }, steps: null })),
      f = (k) => (e) => up({ [k]: e.target.value }),
      at = location.origin + '/sso/' + d.id,
      base = d.name.includes('.')
        ? d.name
            .trim()
            .split('.')
            .map((x) => 'DC=' + x)
            .join(',')
        : 'DC=myhomelab,DC=local';
    const names = sso
      ? ['Reach the provider', 'Check its certificate', 'Read its settings']
      : ['Reach every server', 'Check their certificates', 'Sign in with the service account', 'Find users and groups'];
    const certAt = sso ? '' : untrustedAt((s.steps || []).map((x) => x.s).join('; '), d);
    return {
      title: this.isNew ? 'New directory' : d.name,
      type: d.type,
      exists: !this.isNew,
      ldap: !sso,
      sso,
      saml: d.type === 'SAML',
      oidc: d.type === 'OpenID Connect',
      name: d.name,
      onName: f('name'),
      nameHelp: ad ? 'The name of the Windows domain, such as myhomelab.local.' : 'People sign in as name@this.',
      servers: d.servers.map((val, i) => ({
        id: 'srv' + i,
        label: 'Server ' + (i + 1),
        val,
        rl: 'Remove server ' + (i + 1),
        only: d.servers.length < 2,
        on: (e) => up({ servers: d.servers.map((x, j) => (j === i ? e.target.value : x)) }),
        remove: () => up({ servers: d.servers.filter((_, j) => j !== i) }),
      })),
      addServer: () => up({ servers: d.servers.concat('') }),
      ldaps: d.enc === 'LDAPS',
      stls: d.enc !== 'LDAPS',
      setLdaps: () => up({ enc: 'LDAPS' }),
      setStls: () => up({ enc: 'StartTLS' }),
      ca: d.ca,
      onCa: f('ca'),
      onCaFile: (e) => {
        const x = e.target.files[0];
        if (x) x.text().then((t) => (t.includes('-----BEGIN') ? up({ ca: t }) : toast('This file is not in PEM format')));
      },
      bind: d.user,
      onBind: f('user'),
      bindHelp: ad ? 'Such as svc-itfactory@' + (d.name.trim() || 'myhomelab.local') + '.' : 'Such as uid=svc-itfactory,cn=users,' + (d.base || 'dc=myhomelab,dc=local') + '.',
      pass: d.password,
      onPass: f('password'),
      passHelp: this.hasPass ? 'Leave empty to keep the present one.' : '',
      base: d.base,
      onBase: f('base'),
      baseHelp: 'Leave empty for ' + base + '.',
      attr: d.attr,
      onAttr: f('attr'),
      attrHelp: 'Leave empty for ' + (ad ? 'sAMAccountName' : 'uid') + '.',
      metaUrl: d.metadata_url,
      onMetaUrl: f('metadata_url'),
      metaXml: d.metadata_xml,
      onMetaXml: f('metadata_xml'),
      issuer: d.issuer,
      onIssuer: f('issuer'),
      clientId: d.client_id,
      onClientId: f('client_id'),
      groupAttr: d.group_attr,
      onGroupAttr: f('group_attr'),
      backLabel: d.type === 'SAML' ? 'Return address, also called ACS URL' : 'Return address, also called redirect URI',
      backUrl: at + (d.type === 'SAML' ? '/acs' : '/callback'),
      spId: at,
      steps: stepList(s.steps || names.map((t) => ({ t, s: s.testing ? 'Testing' : 'Not tested', ok: null }))),
      certErr: !!certAt,
      // in a new tab: this form, its password included, stays as typed
      lookCerts: () => window.open(tabHref('#CertAdmin/' + encodeURIComponent(certAt)), '_blank', 'noopener'),
      test: () => this.test(),
      testing: s.testing,
      testLabel: s.testing ? 'Testing' : s.steps ? 'Test again' : 'Test connection',
      cantSave: !d.name.trim() || s.busy,
      error: s.error,
      save: () => this.save(),
      delLabel: s.del ? 'Click again to delete' : 'Delete directory',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', '/api/dirs/' + d.id, undefined, 'Directory deleted')) go('Settings');
      },
    };
  }
}
class Groups extends Base {
  constructor(p) {
    super(p);
    const dir = S.dirs.some((d) => d.id === S.curDir) ? S.curDir : (S.dirs[0] || {}).id || '';
    this.state = { dir, ou: 'all', q: '', sel: '', note: '', map: { ...S.map }, list: GROUPS[dir] || [], loading: !GROUPS[dir], gErr: '', newG: '', sso: false };
  }
  componentDidMount() {
    this.read();
  }
  componentWillUnmount() {
    clearTimeout(this.timer);
  }
  async read() {
    const id = this.state.dir,
      q = this.state.q.trim();
    if (!id) return this.setState({ loading: false });
    this.setState({ loading: true, gErr: '' });
    try {
      const d = await readGroups(id, q);
      if (id === this.state.dir && q === this.state.q.trim()) this.setState({ list: d.groups, sso: d.sso, loading: false });
    } catch (e) {
      if (id === this.state.dir) this.setState({ list: [], loading: false, gErr: e.message });
    }
  }
  renderVals() {
    const s = this.state,
      q = s.q.trim().toLowerCase(),
      key = (n) => s.dir + '|' + n,
      dn = (id) => (S.dirs.find((x) => x.id === id) || {}).name || '';
    const put = (k, v) => {
      const map = { ...s.map };
      if (v) map[k] = v;
      else delete map[k];
      this.setState({ map, note: 'Changes not saved yet' });
    };
    const chip = (r) => (r === 'Admin' ? ['#b3161f', '#ffffff'] : r === 'Manager' ? ['#7c0d14', '#ffffff'] : ['#fde8e6', '#2a1210']),
      ous = uniq(s.list.map((g) => g.ou).filter(Boolean)).sort(),
      shown = s.list.filter((g) => (s.ou === 'all' || g.ou === s.ou) && (!q || g.n.toLowerCase().includes(q))),
      sel = s.list.find((g) => g.n === s.sel),
      cur = sel ? s.map[key(sel.n)] || '' : '',
      certAt = untrustedAt(
        s.gErr,
        S.dirs.find((x) => x.id === s.dir),
      );
    return {
      certErr: !!certAt,
      lookCerts: () => {
        S.trustAddr = certAt;
        go('CertAdmin');
      },
      dir: s.dir,
      q: s.q,
      noAdmin: !Object.values(s.map).includes('Admin'),
      note: s.note,
      dirOpts: S.dirs.map((x) => ({ id: x.id, name: x.name })),
      isSso: s.sso,
      loading: s.loading && !s.list.length,
      gErr: s.gErr,
      newG: s.newG,
      onNewG: (e) => this.setState({ newG: e.target.value }),
      noNewG: !s.newG.trim(),
      addG: () => {
        const n = s.newG.trim();
        this.setState({ list: s.list.some((g) => g.n === n) ? s.list : s.list.concat({ n, ou: '', dn: 'Read from the groups the provider sends at sign-in', m: null }), sel: n, newG: '' });
      },
      onDir: (e) => {
        S.curDir = e.target.value;
        this.setState({ dir: e.target.value, ou: 'all', q: '', sel: '', list: GROUPS[e.target.value] || [], sso: false }, () => this.read());
      },
      onQ: (e) => {
        this.setState({ q: e.target.value });
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.read(), 400);
      },
      save: async () => {
        if (await act('PUT', '/api/rights', { map: s.map })) this.setState({ note: 'Rights saved' });
      },
      ous: [{ id: 'all', name: 'All groups' }]
        .concat(ous.map((o) => ({ id: o, name: o })))
        .map((o) => ({ ...o, on: s.ou === o.id, bg: s.ou === o.id ? '#fde8e6' : 'transparent', pad: o.id === 'all' ? '10px' : '28px', pick: () => this.setState({ ou: o.id }) })),
      groups: shown.slice(0, 200).map((g) => {
        const right = s.map[key(g.n)] || '',
          c = chip(right);
        return {
          name: g.n,
          members: g.m === null ? '' : g.m + (g.m === 1 ? ' member' : ' members'),
          right,
          chip: c[0],
          chipFg: c[1],
          on: g.n === s.sel,
          bg: g.n === s.sel ? '#f8f0ef' : 'transparent',
          pick: () => this.setState({ sel: g.n }),
        };
      }),
      noGroups: !s.loading && !s.gErr && shown.length === 0,
      moreGroups: shown.length > 200 ? 'The first 200 of ' + shown.length.toLocaleString('en') + ' groups. Type a part of the name, or choose a folder, to see the others.' : '',
      noText: !S.dirs.length ? 'Add a directory first.' : s.sso ? 'Type the name of a group above.' : 'No group matches. Try another folder or directory.',
      hasSel: !!sel,
      selName: sel ? sel.n : '',
      selDn: sel ? sel.dn : '',
      rights: [
        ['Admin', 'Admin', 'Sees and changes everything'],
        ['User', 'User', 'Sees accounts that are not restricted'],
        ['Manager', 'Manager', 'Signs in as a user. Marks projects critical and approves their due dates. Admins and users who are also in this group get it too'],
        ['Business', 'Business', 'The Business view: applications and projects, read-only, and a new business use case. Alone, it gives that view only; admins and users in this group get it too'],
        // 2.4a: every rule in Security without being admin (decision 10 of the 2.4 design)
        ['Security', 'Security', 'Signs in as a user. Sees every rule in Security, and its sources and changes, and reads them again. Changes nothing'],
        ['', 'No access', 'Cannot sign in through this group'],
      ].map(([v, name, desc]) => ({ name, desc, on: cur === v, bd: cur === v ? '#b3161f' : '#ecd9d7', bg: cur === v ? '#fde8e6' : '#ffffff', pick: () => sel && put(key(sel.n), v) })),
      assigned: Object.entries(s.map).map(([k, right]) => ({ name: gName(k), dir: dn(k.split('|')[0]), right, rl: 'Remove ' + gName(k), remove: () => put(k, '') })),
    };
  }
}
// ---------- export
const XNAME = 'it-factory-export.xlsx';
const envText = (x) => {
  const c = cidrOf(x.cidr),
    own = S.servers.filter((v) => split(v.ip).some((k) => isV4(k) && ip2n(k) >= c.lo && ip2n(k) <= c.hi)).map((v) => v.env);
  return S.envNames.filter((e) => (x.envs || []).includes(e) || own.includes(e));
};
const vlanOf = (x) => (x.vlan ? Number(x.vlan) : '');
function exportSheets(inc, groups, people = []) {
  const out = [],
    col = (h_, w) => ({ h: h_, w }),
    rg = (x, t) =>
      x.ranges
        .filter((r) => r.type === t)
        .map((r) => r.from + ' to ' + r.to + (t === 'ipam' ? ', ' + ((elOf(r.el) || {}).name || 'no cluster') : r.note ? ', ' + r.note : ''))
        .join('\n');
  const subs = S.subnets.slice().sort((p, q) => cidrOf(p.cidr).lo - cidrOf(q.cidr).lo),
    subOf = (ip) => subs.filter((x) => isV4(ip) && ip2n(ip) >= cidrOf(x.cidr).lo && ip2n(ip) <= cidrOf(x.cidr).hi);
  if (inc.sub)
    out.push({
      id: 'sub',
      name: 'Subnets and VLANs',
      table: 'Subnets',
      cols: [
        col('Subnet', 18),
        col('CIDR', 18),
        col('VLAN', 8),
        col('Gateway', 15),
        col('Environments', 20),
        col('Clusters and applications', 26),
        col('For', 22),
        col('Reserved', 34),
        col('DHCP', 30),
        col('IPAM', 36),
        col('Usable addresses', 19),
        col('Taken', 10),
        col('Free', 10),
      ],
      rows: subs.map((x) => {
        const k = usage(x),
          c = cidrOf(x.cidr);
        return [
          x.name,
          x.cidr,
          vlanOf(x),
          x.gw,
          envText(x).join(', '),
          x.els
            .map(elOf)
            .filter(Boolean)
            .map((e) => e.name)
            .join(', '),
          x.who === 'all' ? 'Everyone' : x.who === 'user' ? x.user : x.groups.map(gName).join(', ') || 'Admins only',
          rg(x, 'reserved'),
          rg(x, 'dhcp'),
          rg(x, 'ipam'),
          c.size - 2,
          x.ips.length,
          k.free,
        ];
      }),
    });
  if (inc.ip)
    out.push({
      id: 'ip',
      name: 'IP addresses',
      table: 'IPAddresses',
      cols: [col('IP address', 16), col('Subnet', 18), col('VLAN', 8), col('FQDN', 34), col('Hostname', 18), col('Function', 26), col('Taken by', 20)],
      rows: subs.flatMap((x) =>
        x.ips
          .slice()
          .sort((p, q) => ip2n(p.ip) - ip2n(q.ip))
          .map((i) => [i.ip, x.name, vlanOf(x), i.fqdn, i.host, i.fn, short(i.owner)]),
      ),
    });
  if (inc.env)
    out.push({
      id: 'env',
      name: 'Environments',
      table: 'Environments',
      cols: [col('Environment', 15), col('Server', 34), col('IP address', 16), col('Subnet', 18), col('VLAN', 8), col('Categories', 24)],
      rows: S.envNames.flatMap((e) =>
        S.servers
          .filter((v) => v.env === e)
          .sort((p, q) => p.f.localeCompare(q.f))
          .map((v) => {
            const x = subOf(split(v.ip)[0] || '')[0];
            return [v.env, v.f, v.ip, x ? x.name : '', x ? vlanOf(x) : '', v.cats.join(', ')];
          }),
      ),
    });
  if (inc.app)
    out.push({
      id: 'app',
      name: 'Applications',
      table: 'Applications',
      cols: [
        col('Name', 22),
        col('Type', 18),
        col('Categories', 18),
        col('Subnets', 30),
        col('VLANs', 16),
        col('Environments', 24),
        col('FQDN', 34),
        col('IP addresses', 18),
        col('Depends on', 30),
        col('Used by', 30),
      ],
      rows: S.elements
        .slice()
        .sort((p, q) => p.name.localeCompare(q.name))
        .map((e) => {
          const x = subs.filter((k) => k.els.includes(e.id));
          return [
            e.name,
            e.kind,
            tagsOf(e).join(', '),
            x.map((k) => k.name + ', ' + k.cidr).join('\n'),
            uniq(x.map((k) => k.vlan).filter(Boolean))
              .sort((p, q) => p - q)
              .join(', '),
            uniq((e.env ? [e.env] : []).concat(x.flatMap(envText))).join(', '),
            e.fqdns.join('\n'),
            e.ips.join('\n'),
            needText(e),
            S.elements
              .filter((o) => o.deps.some((z) => z.id === e.id))
              .map((o) => o.name)
              .concat(e.all ? 'everything' : [])
              .join(', '),
          ];
        }),
    });
  if (inc.usr) {
    const dn = (id) => (S.dirs.find((d) => d.id === id) || { name: '' }).name,
      us = people,
      sam = (u) => u.sam;
    out.push({
      id: 'usr',
      name: 'Users',
      table: 'Users',
      cols: [col('Name', 26), col('Login', 36), col('sAMAccountName', 20), col('Status', 18), col('Directory', 22), col('Group membership', 34)],
      rows: us
        .slice()
        .sort((p, q) => p.name.localeCompare(q.name))
        .map((u) => [u.name, u.login, sam(u), u.status, dn(u.dir), u.groups.join('\n')]),
    });
    out.push({
      id: 'mem',
      name: 'Group members',
      table: 'GroupMembers',
      cols: [col('Group', 26), col('Directory', 22), col('Name', 26), col('Login', 36), col('sAMAccountName', 20), col('Status', 18)],
      rows: groups.flatMap((g) => {
        const [id, n] = g.split('|');
        return us.filter((u) => u.dir === id && u.of.includes(n)).map((u) => [n, dn(id), u.name, u.login, sam(u), u.status]);
      }),
    });
  }
  return out;
}
class Export extends Base {
  state = {
    inc: { sub: true, ip: false, env: true, app: true, usr: true },
    groups: Object.keys(S.map).filter((k) => S.dirs.some((d) => d.on && isLdap(d) && k.startsWith(d.id + '|'))),
    view: 'sub',
    add: null,
    aq: '',
    people: [],
    busy: false,
    problem: '',
    sort: {},
    fq: {},
  };
  componentDidMount() {
    allGroups();
    this.people(this.state.groups);
  }
  async people(groups) {
    const g = groups.join('\n');
    this.want = g;
    if (!g) return this.setState({ people: [], busy: false, problem: '' });
    this.setState({ busy: true });
    try {
      const d = await call('GET', '/api/export/people?g=' + encodeURIComponent(g));
      if (this.want === g) this.setState({ people: d.people, busy: false, problem: d.problems.join(' ') });
    } catch (e) {
      if (this.want === g) this.setState({ people: [], busy: false, problem: e.message });
    }
  }
  renderVals() {
    const s = this.state,
      listable = S.dirs.filter((d) => d.on && isLdap(d)),
      groups = s.groups.filter((g) => listable.some((d) => g.startsWith(d.id + '|'))),
      all = exportSheets(s.inc, groups, s.people);
    // Each table sorted by the column you click, and filtered: only the rows that match are shown, downloaded and copied
    const first = (v) => String(v).split('\n')[0].trim(),
      blank = (v) => v === '' || v === null || v === undefined;
    const cmp = (a, b) => {
      if (blank(a) || blank(b)) return blank(a) ? (blank(b) ? 0 : 1) : -1;
      const x = first(a),
        y = first(b);
      if (isV4(x) && isV4(y)) return ip2n(x) - ip2n(y);
      return x.localeCompare(y, undefined, { numeric: true, sensitivity: 'base' });
    };
    const filt = (sh) => {
      const f = s.fq[sh.id] || {},
        q = (f.text || '').trim().toLowerCase(),
        col = f.col === undefined ? -1 : f.col;
      return { q, col };
    };
    const shown = (sh) => {
      const { q, col } = filt(sh),
        so = s.sort[sh.id];
      let rows = sh.rows.filter((r) => !q || (col < 0 ? r : [r[col]]).some((v) => String(v).toLowerCase().includes(q)));
      if (so) {
        rows = rows.slice().sort((a, b) => {
          const d = cmp(a[so.k], b[so.k]);
          return blank(a[so.k]) || blank(b[so.k]) ? d : so.asc ? d : -d;
        });
      }
      return rows;
    };
    const sheets = all.map((sh) => ({ ...sh, rows: shown(sh), total: sh.rows.length })),
      cur = sheets.find((x) => x.id === s.view) || sheets[0];
    const setF = (o) => cur && this.setState({ fq: { ...s.fq, [cur.id]: { ...(s.fq[cur.id] || {}), ...o } } }),
      cf = cur ? filt(cur) : { q: '', col: -1 },
      so = cur ? s.sort[cur.id] : null;
    const filtered = sheets.filter((x) => filt(x).q);
    const flip = (k) => () => this.setState({ inc: { ...s.inc, [k]: !s.inc[k] } });
    return {
      iSub: s.inc.sub,
      iIp: s.inc.ip,
      iEnv: s.inc.env,
      iApp: s.inc.app,
      iUsr: s.inc.usr,
      oSub: flip('sub'),
      oIp: flip('ip'),
      oEnv: flip('env'),
      oApp: flip('app'),
      oUsr: flip('usr'),
      groups: groups.map((g) => ({
        name: gName(g),
        label: 'Remove group ' + gName(g),
        remove: () => {
          const n = s.groups.filter((z) => z !== g);
          this.setState({ groups: n });
          this.people(n);
        },
      })),
      cg: this.combo(
        'cg',
        groupOpts().filter((g) => listable.some((d) => g.id.startsWith(d.id + '|')) && !groups.includes(g.id)),
        (id) => {
          const n = s.groups.concat(id);
          this.setState({ groups: n, view: 'usr' });
          this.people(n);
        },
      ),
      busy: s.busy && s.inc.usr,
      gErr: !s.inc.usr ? '' : !groups.length ? (listable.length ? 'Add at least one group.' : 'Add a directory first, or leave people out.') : s.problem,
      has: sheets.length > 0,
      cant: !sheets.length || (s.inc.usr && (!groups.length || s.busy || !!s.problem)),
      views: sheets.map((x) => ({
        name: x.name + (filt(x).q ? ' (' + x.rows.length + ' of ' + x.total + ')' : ''),
        on: x === cur,
        bg: x === cur ? '#ffffff' : 'transparent',
        fw: x === cur ? 600 : 500,
        pick: () => this.setState({ view: x.id }),
      })),
      cols: cur
        ? cur.cols.map((c, k) => ({
            ...c,
            sort: so && so.k === k ? (so.asc ? 'ascending' : 'descending') : 'none',
            mark: so && so.k === k ? (so.asc ? ' ▲' : ' ▼') : '',
            al: 'Sort by ' + c.h,
            pick: () => this.setState({ sort: { ...s.sort, [cur.id]: !so || so.k !== k ? { k, asc: true } : so.asc ? { k, asc: false } : null } }),
          }))
        : [],
      fText: cur ? (s.fq[cur.id] || {}).text || '' : '',
      onF: (e) => setF({ text: e.target.value.slice(0, 80) }),
      fCol: String(cf.col),
      onFCol: (e) => setF({ col: +e.target.value }),
      fCols: [{ v: '-1', t: 'Any column' }].concat(cur ? cur.cols.map((c, k) => ({ v: String(k), t: c.h })) : []),
      fClear: () => setF({ text: '' }),
      hasF: !!cf.q,
      fState: !cur
        ? ''
        : (cf.q ? cur.rows.length + ' of ' + cur.total + ' rows match. Only these are downloaded and copied.' : cur.total + ' rows.') +
          (so ? ' Sorted by ' + cur.cols[so.k].h + (so.asc ? ', A to Z.' : ', Z to A.') : ' Click a column title to sort by it.'),
      minw: cur ? Math.min(1700, cur.cols.reduce((t, c) => t + c.w, 0) * 7) + 'px' : '0',
      rows: cur ? cur.rows.map((r) => ({ cells: r.map((c) => (c === '' ? ' ' : c)) })) : [],
      empty: !!cur && !cur.rows.length,
      dl: () => {
        const now = new Date(),
          about = {
            id: 'about',
            name: 'About',
            table: 'About',
            cols: [
              { h: 'About this file', w: 28 },
              { h: 'Value', w: 60 },
            ],
            rows: [
              ['Created', now.toLocaleString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' })],
              ['Created by', me()],
              ['Source', S.app + ', ' + location.host],
              ...(s.inc.usr ? [['Groups', groups.map((g) => gName(g) + ', ' + (S.dirs.find((d) => g.startsWith(d.id + '|')) || {}).name).join('\n')]] : []),
              ...sheets.map((x) => ['Rows in ' + x.name, x.rows.length + (filt(x).q ? ' of ' + x.total : '')]),
              ...filtered.map((x) => ['Filter on ' + x.name, '"' + (s.fq[x.id] || {}).text.trim() + '"' + (filt(x).col >= 0 ? ' in ' + x.cols[filt(x).col].h : ' in any column')]),
              ...sheets.filter((x) => s.sort[x.id]).map((x) => ['Sorted ' + x.name, 'by ' + x.cols[s.sort[x.id].k].h + (s.sort[x.id].asc ? ', A to Z' : ', Z to A')]),
            ],
          };
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([workbook(sheets.concat(about), S.app)], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }));
        a.download = XNAME;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 4000);
        toast(XNAME + ' downloaded');
        call('POST', '/api/export/done').catch(() => {});
      },
      copy: () => {
        const esc = (t) => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\n/g, '<br>'),
          html =
            '<table><thead><tr>' +
            cur.cols.map((c) => '<th>' + esc(c.h) + '</th>').join('') +
            '</tr></thead><tbody>' +
            cur.rows.map((r) => '<tr>' + r.map((c) => '<td>' + esc(c) + '</td>').join('') + '</tr>').join('') +
            '</tbody></table>',
          plain = [cur.cols.map((c) => c.h)]
            .concat(cur.rows)
            .map((r) => r.map((c) => String(c).replace(/[\t\n]+/g, ', ')).join('\t'))
            .join('\n'),
          ok = () => toast(cur.name + ' copied. Paste it into your page.');
        const old = () => {
          const d = document.createElement('div');
          d.innerHTML = html;
          d.style.position = 'fixed';
          d.style.left = '-9999px';
          document.body.appendChild(d);
          const r = document.createRange();
          r.selectNodeContents(d);
          const g = getSelection();
          g.removeAllRanges();
          g.addRange(r);
          let done = false;
          try {
            done = document.execCommand('copy');
          } catch (e) {}
          g.removeAllRanges();
          d.remove();
          done ? ok() : toast('Your browser blocked copying');
        };
        if (navigator.clipboard && window.ClipboardItem)
          navigator.clipboard.write([new ClipboardItem({ 'text/html': new Blob([html], { type: 'text/html' }), 'text/plain': new Blob([plain], { type: 'text/plain' }) })]).then(ok, old);
        else old();
      },
    };
  }
}
// General settings, Sign-in page: what the admin chose, before saving
const lookForm = () => {
  const l = S.look || {};
  return { side: l.side || 'chars', welcome: l.welcome || '', notice: l.notice || '', accept: !!l.accept, pic: null, logo: null, dropPic: false, dropLogo: false };
};
const PIC_TYPES = ['image/png', 'image/jpeg', 'image/webp'],
  kbText = (n) => (n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' KB' : (n / 1048576).toFixed(1) + ' MB');
class General extends Base {
  state = {
    fq: S.web.host || '',
    fqDone: null,
    fqBusy: false,
    lk: lookForm(),
    picErr: '',
    logoErr: '',
    sec: { mfa: (S.rules || {}).mfa || 'no', idle: String((S.rules || {}).idle || 15), pause: String((S.rules || {}).pause || 30) },
    name: S.app,
    w: { mode: S.web.mode, http: S.web.http, https: S.web.https, cert: S.web.cert, certFile: null, keyFile: null },
    pfxPass: '',
    note: '',
    busy: false,
  };
  async save() {
    const s = this.state,
      w = s.w;
    this.setState({ busy: true, note: '' });
    const ru = S.rules || {},
      sec = { mfa: s.sec.mfa, idle: +s.sec.idle, pause: +s.sec.pause };
    if (sec.mfa !== ru.mfa || sec.idle !== ru.idle || sec.pause !== ru.pause) {
      if (!(await act('PUT', '/api/signin-rules', sec))) return this.setState({ busy: false });
    }
    if (this.lookChanged()) {
      const lk = s.lk,
        r = await act(
          'POST',
          '/api/look',
          form({
            side: lk.side,
            welcome: lk.welcome.trim(),
            notice: lk.notice.trim(),
            accept: lk.accept && !!lk.notice.trim(),
            drop_pic: lk.dropPic,
            drop_logo: lk.dropLogo,
            pic: lk.pic && lk.pic.file,
            logo: lk.logo && lk.logo.file,
          }),
        );
      if (!r) return this.setState({ busy: false });
      const l = S.look;
      S.pub = { ...S.pub, look: { side: l.side, welcome: l.welcome, notice: l.notice, accept: l.accept, pic: l.pic, logo: l.logo } };
      this.setState({ lk: lookForm() });
    }
    const r = await act(
      'POST',
      '/api/general',
      form({
        name: s.name.trim(),
        mode: w.mode,
        http: w.http,
        https: w.https,
        cert: w.cert,
        password: s.pfxPass,
        cert_file: w.cert === 'own' ? w.certFile : null,
        key_file: w.cert === 'own' ? w.keyFile : null,
      }),
      'Settings saved',
    );
    this.setState(
      r
        ? {
            busy: false,
            name: S.app,
            pfxPass: '',
            w: { ...w, certFile: null, keyFile: null },
            note: 'Settings saved. A new certificate, or a change between HTTP and HTTPS, applies within a few seconds.',
          }
        : { busy: false },
    );
  }
  lookChanged() {
    const lk = this.state.lk,
      o = lookForm();
    return !!(lk.pic || lk.logo || lk.dropPic || lk.dropLogo || ['side', 'welcome', 'notice', 'accept'].some((k) => (k === 'accept' ? lk.accept && !!lk.notice.trim() : lk[k]) !== o[k]));
  }
  // The picture and the logo are read here for the preview; the server checks their bytes again, and removes the photo details.
  lookVals() {
    const s = this.state,
      lk = s.lk,
      L = S.look || {},
      up = (o, e) => this.setState({ lk: { ...lk, ...o }, ...e, note: 'Changes not saved yet' });
    const read = (max, key, err) => (e) => {
      const f = e.target.files[0];
      e.target.value = '';
      if (!f) return;
      if (!PIC_TYPES.includes(f.type)) return this.setState({ [err]: f.name + ' is not a PNG, JPEG or WebP picture.' });
      if (f.size > max) return this.setState({ [err]: f.name + ' is ' + kbText(f.size) + '. The limit is ' + kbText(max) + '.' });
      const r = new FileReader();
      r.onload = () => up({ [key]: { file: f, url: r.result, name: f.name + ', ' + kbText(f.size) } }, { [err]: '' });
      r.readAsDataURL(f);
    };
    const hasPic = !!lk.pic || (!!L.pic && !lk.dropPic),
      hasLogo = !!lk.logo || (!!L.logo && !lk.dropLogo),
      mine = lk.side === 'mine';
    const picUrl = lk.pic ? lk.pic.url : hasPic ? '/look/pic?v=' + L.pic : '',
      logoUrl = lk.logo ? lk.logo.url : hasLogo ? '/look/logo?v=' + L.logo : '';
    return {
      lkChars: !mine,
      lkMine: mine,
      setChars: () => up({ side: 'chars' }),
      setMine: () => up({ side: 'mine' }),
      lkPic: mine && hasPic,
      lkPicCss: picUrl ? 'url("' + picUrl + '")' : 'none',
      lkPicName: lk.pic ? lk.pic.name + ' is ready. It is saved with the settings.' : hasPic ? L.picName + '.' : '',
      lkPicErr: s.picErr || (mine && !hasPic ? 'Choose a picture, or keep the usual characters.' : ''),
      onPic: read(2097152, 'pic', 'picErr'),
      noPic: () => up({ pic: null, dropPic: !!L.pic, side: 'chars' }),
      lkLogo: logoUrl,
      lkLogoName: lk.logo ? lk.logo.name + ' is ready. It is saved with the settings.' : hasLogo ? L.logoName + '.' : '',
      lkLogoErr: s.logoErr,
      onLogo: read(307200, 'logo', 'logoErr'),
      noLogo: () => up({ logo: null, dropLogo: !!L.logo }),
      lkWelcome: lk.welcome,
      onWelcome: (e) => up({ welcome: e.target.value.slice(0, 200) }),
      lkNotice: lk.notice,
      onNotice: (e) => up({ notice: e.target.value.slice(0, 800) }),
      // 2.5c: the texts a new IT Factory starts with
      lkFirst: () => up({ ...(S.look || {}).first }),
      lkIsFirst: !(S.look || {}).first || (lk.welcome === S.look.first.welcome && lk.notice === S.look.first.notice),
      lkNoNotice: !lk.notice.trim(),
      lkAccept: lk.accept && !!lk.notice.trim(),
      lkShown: lk.accept ? '' : lk.notice,
      lkSaid: (S.look || {}).accept && lk.notice.trim() === S.look.notice ? ' ' + nOf(S.look.said || 0, 'person has', 'people have') + ' accepted the text of today.' : '',
      onAccept: (e) => up({ accept: e.target.checked }),
      lkBad: mine && !hasPic,
    };
  }
  renderVals() {
    const s = this.state,
      w = s.w,
      up = (o) => this.setState({ w: { ...w, ...o }, note: 'Changes not saved yet' }),
      num = (e) => e.target.value.replace(/\D/g, '').slice(0, 5);
    const https = w.mode === 'https',
      bad = (p) => !p || +p < 1 || +p > 65535,
      host = S.web.host;
    const portErr = bad(w.http) || bad(w.https) ? 'Use a port from 1 to 65535.' : w.http === w.https ? 'HTTP and HTTPS need different ports.' : '';
    const url = https ? 'https://' + host + (w.https === '443' ? '' : ':' + w.https) : 'http://' + host + (w.http === '80' ? '' : ':' + w.http);
    const fn = w.certFile ? w.certFile.name : '',
      pfx = /\.(pfx|p12)$/i.test(fn),
      own = w.cert === 'own',
      kept = own && S.web.cert === 'own' && !w.certFile,
      certOk = !own || kept || (w.certFile && (pfx || w.keyFile)),
      moved = !portErr && S.web.platform === 'docker' && (w.http !== S.web.envHttp || w.https !== S.web.envHttps);
    const rule = (k) => (e) => this.setState({ sec: { ...s.sec, [k]: e.target.value }, note: 'Changes not saved yet' });
    return {
      ...s.sec,
      onMfa: rule('mfa'),
      onIdle: rule('idle'),
      onPause: rule('pause'),
      // The address people type (FQDN), changed on its own: it moves the self-signed certificate and everyone signs in again
      ...(() => {
        const fq = s.fq.trim().toLowerCase().replace(/\.$/, ''),
          now = S.web.host || '',
          ok = /^(?=.{3,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,62}$/.test(fq),
          d = s.fqDone;
        const url = (n) => 'https://' + n + (String(S.web.https) === '443' ? '' : ':' + S.web.https) + '/';
        return {
          fq: s.fq,
          onFq: (e) => this.setState({ fq: e.target.value.slice(0, 253), fqDone: null }),
          fqErr: s.fq.trim() && !ok ? 'A full name, such as it-factory.emeagso2026.local' : '',
          fqCant: !ok || fq === now || s.fqBusy,
          fqSelf: S.web.cert !== 'own',
          fqNow: now,
          changeFq: async () => {
            if (!ok || fq === now) return;
            this.setState({ fqBusy: true });
            const r = await act('PUT', '/api/general/host', { name: fq });
            this.setState({ fqBusy: false, fqDone: r ? { name: r.host, old: r.old, ownOk: r.own_ok } : null });
          },
          fqDone: !!d,
          fqUrl: d ? url(d.name) : '',
          fqDoneText: d
            ? 'IT Factory is now ' +
              d.name +
              '. ' +
              (S.web.cert === 'own'
                ? d.ownOk
                  ? 'Your certificate is valid for this name.'
                  : 'Your certificate is for ' + d.old + ': browsers warn until you install one for ' + d.name + ' (Certificates, Request a certificate, then General settings, My own certificate).'
                : 'A new self-signed certificate was made for it.')
            : '',
          fqLeft: d
            ? [
                ['DNS', 'An A record and its reverse (PTR) for ' + d.name + ', to this server. Keep ' + d.old + ' for a while: it still answers, with a certificate warning.'],
                ['Authentik or another provider', 'The return address and the audience shown in Directories now use ' + d.name + ': copy them into the provider.'],
                ['Grafana', 'If you use it: sudo bash scripts/setup-monitoring.sh on the server, for the new name.'],
                ['Everyone', 'Signs in again at ' + url(d.name) + ', and updates their bookmarks.'],
              ].map(([t, x]) => ({ t, x }))
            : [],
        };
      })(),
      name: s.name,
      onName: (e) => this.setState({ name: e.target.value.slice(0, 24), note: 'Changes not saved yet' }),
      renamed: s.name !== 'IT Factory',
      resetName: () => this.setState({ name: 'IT Factory', note: 'Changes not saved yet' }),
      https,
      http: !https,
      setHttps: () => up({ mode: 'https' }),
      setHttp: () => up({ mode: 'http' }),
      httpPort: w.http,
      httpsPort: w.https,
      onHttpPort: (e) => up({ http: num(e) }),
      onHttpsPort: (e) => up({ https: num(e) }),
      portErr,
      address: portErr ? 'Fix the ports first' : url,
      redirect: portErr
        ? ''
        : S.web.behind
          ? 'HTTPS is handled in front of ' + S.app + ', for example by the Kubernetes ingress.'
          : https
            ? 'Anyone using http on port ' + w.http + ' is sent there.'
            : '',
      portNote: moved ? 'After saving, also change the ports on the server: in /opt/it-factory/.env, then run the last line.' : '',
      portCmd: 'HTTP_PORT=' + w.http + '\nHTTPS_PORT=' + w.https + '\n\ncd /opt/it-factory && sudo docker compose up -d',
      selfS: !own,
      own,
      setSelf: () => up({ cert: 'self' }),
      setOwn: () => up({ cert: 'own' }),
      selfExp: S.web.cert === 'self' ? S.web.selfExp : 'one year after saving',
      host,
      renew: () => act('POST', '/api/general/self-signed', undefined, 'New self-signed certificate ready'),
      onCert: (e) => up({ certFile: e.target.files[0] || null }),
      onKey: (e) => up({ keyFile: e.target.files[0] || null }),
      isPfx: pfx,
      needKey: !pfx,
      pfxPass: s.pfxPass,
      onPfxPass: (e) => this.setState({ pfxPass: e.target.value }),
      certMsg: kept ? 'Your certificate is in use. It expires on ' + S.web.selfExp + '.' : own && fn ? (certOk ? fn + ' is ready to use.' : 'Add the private key too.') : '',
      ...this.lookVals(),
      cantSave: !s.name.trim() || !!portErr || !certOk || s.busy || this.lookVals().lkBad,
      note: s.note,
      save: () => this.save(),
    };
  }
}
class Database extends Base {
  state = {
    host: '',
    port: '5432',
    name: 'itfactory',
    user: 'itfactory',
    pass: '',
    enc: 'full',
    stage: 'form',
    steps: [],
    back: false,
    drop: false,
    bpass: '',
    rfile: null,
    rpass: '',
    rsure: false,
    busy: false,
  };
  componentDidMount() {
    call('GET', '/api/ha', undefined, true).then(
      (v) => this.setState({ others: v.servers.filter((x) => !x.alone).length > 1 && v.scenario !== 4 }),
      () => {},
    );
    call('GET', '/api/db/job').then(
      (j) => {
        if (j.state === 'running') {
          this.setState({ stage: 'moving', steps: j.steps });
          this.follow();
        }
      },
      () => {},
    );
  }
  componentWillUnmount() {
    this.gone = true;
  }
  target() {
    const s = this.state;
    return { host: s.host.trim(), port: Number(s.port), name: s.name.trim(), user: s.user.trim(), password: s.pass, enc: s.enc };
  }
  async check() {
    this.setState({
      stage: 'checking',
      steps: ['Reach the server', 'Check its certificate', 'Sign in to the database', 'Check the PostgreSQL version', 'Check the database is empty'].map((t) => ({ t, s: 'Testing', ok: null })),
    });
    try {
      const r = await call('POST', '/api/db/check', this.target());
      this.setState({ steps: r.steps, stage: r.steps.every((x) => x.ok) ? 'ready' : 'form' });
    } catch (e) {
      toast(e.message);
      this.setState({ stage: 'form', steps: [] });
    }
  }
  async move() {
    if (this.state.others) {
      try {
        await call('POST', '/api/ha/external', this.target());
        this.setState({ stage: 'handed' });
      } catch (e) {
        toast(e.message);
        this.setState({ stage: 'form' });
      }
      return;
    }
    try {
      await call('POST', '/api/db/move', this.target());
      this.setState({ stage: 'moving' });
      this.follow();
    } catch (e) {
      toast(e.message);
      this.setState({ stage: 'form' });
    }
  }
  async follow() {
    while (!this.gone) {
      await new Promise((r) => setTimeout(r, 700));
      let j;
      try {
        j = await call('GET', '/api/db/job');
      } catch (e) {
        if (!S.ready) {
          S.loginMsg = 'Everything has moved to the new server. Sign in again.';
          set({});
          return;
        }
        j = null;
      } // sessions stay in the old database, so being signed out means that it moved
      if (!j) continue;
      this.setState({ steps: j.steps });
      if (j.state === 'done') {
        this.setState({ stage: 'done', pass: '' });
        await new Promise((r) => setTimeout(r, 2500));
        S.loginMsg = 'Everything has moved to the new server. Sign in again.';
        const m = S.loginMsg;
        await look();
        signedOut();
        S.loginMsg = m;
        set({});
        return;
      }
      if (j.state === 'failed') {
        this.setState({ stage: 'form' });
        load();
        return;
      }
    }
  }
  async again(path, message, body) {
    this.setState({ busy: true });
    try {
      await call('POST', path, body);
      await look();
      signedOut();
      S.loginMsg = message;
      go('Login');
      this.setState({});
      set({});
    } catch (e) {
      toast(e.message);
      this.setState({ busy: false, back: false, rsure: false });
    }
  }
  renderVals() {
    const s = this.state,
      up = (o) => this.setState({ stage: 'form', steps: [], ...o }),
      f = (k) => (e) => up({ [k]: e.target.value }),
      addr = (d) => d.host + ':' + d.port + '/' + d.name,
      pl = (n, w) => n + ' ' + w + (n === 1 ? '' : 's'),
      busy = s.stage === 'checking' || s.stage === 'moving' || s.stage === 'done';
    const nIp = S.subnets.reduce((t, x) => t + x.ips.length, 0),
      portBad = !s.port || +s.port < 1 || +s.port > 65535;
    return {
      cur: { kind: S.db.kind, addr: addr(S.db) },
      counts:
        [
          pl(S.accounts.length, 'account'),
          pl(S.servers.length, 'server'),
          pl(S.certs.length, 'certificate'),
          pl(S.reqs.length, 'certificate request'),
          pl(S.elements.length, 'component'),
          pl(S.subnets.length, 'subnet'),
          nIp + (nIp === 1 ? ' IP address' : ' IP addresses'),
        ].join(', ') +
        ' and ' +
        pl(S.totals['personal secret'] || 0, 'personal secret'),
      prev: S.prevDb,
      prevAddr: S.prevDb ? addr(S.prevDb) : '',
      backLabel: s.back ? 'Click again to go back' : 'Go back',
      dropLabel: s.drop ? 'Click again to forget it' : 'Forget it',
      goBack: () => {
        if (!s.back) return this.setState({ back: true, drop: false });
        this.again('/api/db/back', 'Back on the previous database. Sign in again.');
      },
      drop: async () => {
        if (!s.drop) return this.setState({ drop: true, back: false });
        if (await act('POST', '/api/db/forget', undefined, 'Previous database forgotten. It still exists on its server.')) this.setState({ drop: false });
      },
      host: s.host,
      port: s.port,
      name: s.name,
      user: s.user,
      pass: s.pass,
      enc: s.enc,
      onEnc: f('enc'),
      encWarn:
        s.enc === 'none'
          ? 'Everything crosses the network unencrypted. Passwords stay encrypted with the master key, but names and addresses do not.'
          : s.enc === 'any'
            ? 'Nothing proves that it is the right server.'
            : '',
      onHost: f('host'),
      onPort: (e) => up({ port: e.target.value.replace(/\D/g, '').slice(0, 5) }),
      onName: f('name'),
      onUser: f('user'),
      onPass: f('pass'),
      showSteps: s.steps.length > 0,
      stepsTitle:
        s.stage === 'moving' ? 'Moving, please wait' : s.stage === 'done' ? 'Moved' : s.stage === 'ready' ? 'This server is ready' : s.stage === 'checking' ? 'Checking' : 'This server is not ready',
      steps: stepList(s.steps),
      canCheck: !busy && s.stage !== 'ready',
      ready: s.stage === 'ready',
      cantCheck: !s.host.trim() || portBad || !s.name.trim() || !s.user.trim() || !s.pass,
      check: () => this.check(),
      cancel: () => up({}),
      move: () => this.move(),
      othersNote:
        s.others && s.stage !== 'handed'
          ? 'There are several servers: Move everything goes through the updater of this server. Every server must reach the new database (its pg_hba.conf and firewall let each one in): that is checked first. Then IT Factory stops on every server (a minute or two, everyone signs in again), everything is copied and compared, every server uses the new database, and the databases that came with them stop.'
          : '',
      handed: s.stage === 'handed' ? 'Asked. This page stops for a minute or two while every server moves; then sign in again and follow the end in' : '',
      keyCmd: S.web.platform === 'kubernetes' ? 'kubectl -n itfactory get secret it-factory-master-key' : 'sudo cat /etc/it-factory/master.key',
      bpass: s.bpass,
      onBpass: (e) => this.setState({ bpass: e.target.value }),
      noBpass: s.bpass.length < 12 || s.busy,
      backup: async () => {
        this.setState({ busy: true });
        if (await saveFrom('POST', '/api/db/backup', { password: s.bpass })) this.setState({ bpass: '' });
        this.setState({ busy: false });
      },
      onRestore: (e) => this.setState({ rfile: e.target.files[0] || null, rsure: false, rpass: '' }),
      hasRestore: !!s.rfile,
      rpass: s.rpass,
      onRpass: (e) => this.setState({ rpass: e.target.value, rsure: false }),
      restoreLabel: s.busy ? 'Restoring' : s.rsure ? 'Click again to replace everything' : 'Restore this file',
      restore: () => {
        if (!s.rpass) return toast('Enter the password of this file');
        if (!s.rsure) return this.setState({ rsure: true });
        this.again('/api/db/restore', 'The backup is restored. Sign in again.', form({ file: s.rfile, password: s.rpass }));
      },
    };
  }
}
const endText = (u) => (u ? 'Expected back ' + new Date(u).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) + '.' : '');
class Maintenance extends Base {
  state = { mode: S.maint.mode, msg: S.maint.msg, until: S.maint.until };
  renderVals() {
    const s = this.state,
      on = S.maint.on,
      past = !!s.until && new Date(s.until) <= new Date(),
      keep = (o, t) => act('PUT', '/api/maintenance', { on: true, mode: s.mode, msg: s.msg, until: past ? '' : s.until, ...o }, t);
    return {
      on,
      off: !on,
      since: S.maint.since,
      effect: S.maint.mode === 'closed' ? 'Users see the maintenance page. Admins work normally.' : 'Users can look but not change anything. Admins work normally.',
      closed: s.mode === 'closed',
      ro: s.mode === 'ro',
      setClosed: () => this.setState({ mode: 'closed' }),
      setRo: () => this.setState({ mode: 'ro' }),
      msg: s.msg,
      onMsg: (e) => this.setState({ msg: e.target.value.slice(0, 300) }),
      until: s.until,
      onUntil: (e) => this.setState({ until: e.target.value }),
      past,
      endText: past ? '' : endText(s.until),
      turnOn: async () => {
        await keep({}, 'Maintenance is on');
        window.scrollTo(0, 0);
      },
      turnOff: async () => {
        await keep({ on: false }, 'Maintenance is off');
        this.setState({ until: '' });
      },
      update: () => keep({}, 'Message updated'),
    };
  }
}
class Closed extends Base {
  state = {};
  renderVals() {
    return {
      msg: S.closed.msg,
      endText: endText(S.closed.until),
      again: async () => {
        if (await load()) go('Main');
        else toast('Still under maintenance');
      },
    };
  }
}
class Activity extends Base {
  state = { q: '', rows: [], more: false, done: false };
  componentDidMount() {
    this.read();
  }
  componentWillUnmount() {
    clearTimeout(this.timer);
  }
  async read(next) {
    const q = this.state.q,
      last = next && this.state.rows.at(-1);
    try {
      const d = await call('GET', '/api/audit?q=' + encodeURIComponent(q) + (last ? '&before=' + encodeURIComponent(last.at) : ''));
      if (q === this.state.q) this.setState((z) => ({ rows: last ? z.rows.concat(d.rows) : d.rows, more: d.more, done: true }));
    } catch (e) {
      toast(e.message);
    }
  }
  renderVals() {
    const s = this.state;
    return {
      q: s.q,
      onQ: (e) => {
        this.setState({ q: e.target.value });
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.read(), 300);
      },
      rows: s.rows.map((r) => ({ ...r, who: r.who || 'Unknown' })),
      none: s.done && !s.rows.length,
      more: s.more,
      next: () => this.read(true),
    };
  }
}
// ---------- network
const persons = (...more) => uniq([...S.people, ...more, me()].filter(Boolean)).sort();
const ip2n = (x) => x.split('.').reduce((t, b) => t * 256 + Number(b), 0);
const n2ip = (n) => [16777216, 65536, 256, 1].map((k) => Math.floor(n / k) % 256).join('.');
function cidrOf(t) {
  const m = /^(\d+\.\d+\.\d+\.\d+)\/(\d{1,2})$/.exec((t || '').trim());
  if (!m || !isV4(m[1]) || +m[2] < 16 || +m[2] > 30) return null;
  const size = 2 ** (32 - m[2]),
    n = ip2n(m[1]),
    lo = Math.floor(n / size) * size;
  return { lo, hi: lo + size - 1, size, ok: n === lo, text: n2ip(lo) + '/' + m[2] };
}
// 'manage', 'take' or null
const rightOn = (x) => x.my; // decided by the server
const gName = (k) => k.split('|').slice(1).join('|');
const whoText = (x) =>
  x.who === 'all' ? 'Everyone' : x.who === 'user' ? (x.user === me() && x.right === 'manage' ? 'You manage it' : short(x.user)) : x.groups.map(gName).join(', ') || 'Admins only';
const elOf = (id) => S.elements.find((e) => e.id === id);
// 2.0b: on Nutanix the cluster FQDN is a DNS round-robin on every CVM (vortirgen.emeagso2026.local answers with each CVM address).
const isCvm = (e) => !!e && (e.kind === 'CVM' || Object.values(e.roles || {}).includes('CVM'));
const cvmsOf = (cl) => S.elements.filter((e) => e.part === cl.id && isCvm(e));
const rrNames = (cl) => uniq((cl.fqdns || []).concat([cl.name]).map((x) => x.toLowerCase()));
// the cluster whose FQDN is this DNS name, when the address is one of its CVMs; else null
const rrCluster = (ip, name) => {
  const n = String(name || '')
    .toLowerCase()
    .replace(/\.$/, '');
  if (!n) return null;
  const el = S.elements.find((e) => isCvm(e) && e.part && (e.ips || []).includes(ip)),
    cl = el && elOf(el.part);
  if (!cl) return null;
  return rrNames(cl).some((f) => f === n || (!f.includes('.') && n.split('.')[0] === f)) ? cl : null;
};
const usedText = (x) =>
  x.els
    .map(elOf)
    .filter(Boolean)
    .map((e) => e.name)
    .join(', ') || 'Nothing yet';
const RNAME = { reserved: 'Reserved', dhcp: 'DHCP', ipam: 'IPAM' };
function scan(x) {
  // status lookup for one subnet
  const c = cidrOf(x.cidr),
    seen = new Map(((x.scan || {}).results || []).map((r) => [ip2n(r.ip), r])),
    rec = new Map(x.ips.map((i) => [ip2n(i.ip), i])),
    rs = x.ranges.filter((r) => isV4(r.from) && isV4(r.to)).map((r) => ({ ...r, a: ip2n(r.from), b: ip2n(r.to) })),
    gw = isV4(x.gw || '') ? ip2n(x.gw) : -1;
  const at = (n) => {
    const i = rec.get(n),
      r = rs.find((k) => n >= k.a && n <= k.b);
    if (n === c.lo || n === c.hi) return { t: 'sys', why: n === c.lo ? 'Network address' : 'Broadcast address' };
    if (i) return { t: i.owner === me() ? 'mine' : 'taken', i, r };
    if (n === gw) return { t: 'sys', why: 'Gateway' };
    if (r) return { t: r.type, r };
    if (seen.has(n)) return { t: 'seen', s: seen.get(n), why: 'in use, found by scan' };
    return { t: 'free' };
  };
  return { c, at };
}
const usage = (x) => {
  const { c, at } = scan(x),
    k = { free: 0, mine: 0, taken: 0, seen: 0, reserved: 0, dhcp: 0, ipam: 0, sys: 0 };
  for (let n = c.lo; n <= c.hi; n++) k[at(n).t]++;
  return k;
};
// 2.1: VPC traffic in Network: for admins, and for users unless admins hide it; users see it only when there is a VPC
const vpcFlowsShown = () => !!S.vpcFlows && (S.role === 'Admin' || S.vpcFlows.list.length > 0);
// 2.1: sizes as Prism shows them, in binary units
const gib = (n) => (!n ? '0 GiB' : n >= 1024 ** 4 ? (n / 1024 ** 4).toFixed(1) + ' TiB' : n >= 1024 ** 3 ? Math.round(n / 1024 ** 3) + ' GiB' : Math.round(n / 1024 ** 2) + ' MiB');
// 2.1: Network by VLAN. Each VLAN groups its subnets (one range, or several on two sites) and the VLANs Prism has without addresses
function vlanGroups(subs, only) {
  const by = new Map(),
    add = (v, row) => (by.has(v) ? by.get(v).push(row) : by.set(v, [row]));
  subs.forEach((k) => add(k.vlan || '', { sub: k }));
  only.forEach((v) => add(v.vlan, { only: v }));
  return [...by.keys()]
    .sort((a, b) => (a === '') - (b === '') || +a - +b)
    .map((v) => {
      const rows = by.get(v),
        ss = rows.filter((r) => r.sub).map((r) => r.sub),
        names = uniq(rows.flatMap((r) => (r.sub ? [r.sub.name, ...(r.sub.aliases || []).map((a) => a.name)] : r.only.names.map((a) => a.name)))),
        cls = uniq(
          rows
            .flatMap((r) =>
              r.sub
                ? [
                    ...(r.sub.aliases || []).map((a) => a.clname),
                    ...r.sub.els
                      .map(elOf)
                      .filter(Boolean)
                      .map((e) => e.name),
                  ]
                : r.only.names.map((a) => a.clname),
            )
            .filter(Boolean),
        );
      return {
        key: 'v' + v,
        vlan: v,
        id: v === '' ? 'No VLAN' : v === '0' ? 'VLAN 0' : 'VLAN ' + v,
        names: names.join(', '),
        line: [ss.map((k) => k.cidr + (k.gw ? ' gw ' + k.gw : '')).join('; ') || 'No IP range yet', cls.join(', ')].filter(Boolean).join(' · '),
        warn: ss.length > 1 ? ss.length + ' ranges on this VLAN' : !ss.length ? 'No IP range yet' : '',
        rows,
      };
    });
}
function subnetRow(k, open) {
  const admin = S.role === 'Admin',
    seen = new Set((k.aliases || []).map((a) => a.cl).filter(Boolean));
  const cls = (k.aliases || [])
    .map((a, i) => ({
      t: (a.clname || '') + (a.name !== k.name ? (a.clname ? ' (as ' + a.name + ')' : 'as ' + a.name) : ''),
      can: admin,
      no: !admin,
      al: 'Remove the name ' + a.name + (a.clname ? ' on ' + a.clname : ''),
      rm: () => act('DELETE', '/api/subnets/' + k.id + '/aliases/' + i, undefined, 'Name ' + a.name + ' removed'),
    }))
    .concat(
      k.els
        .filter((id) => !seen.has(id))
        .map(elOf)
        .filter(Boolean)
        .map((e) => ({ t: e.name, can: false, no: true })),
    );
  return { can: true, only: false, name: k.name, cidr: k.cidr, gw: k.gw || '—', cls, noCl: !cls.length, who: whoText(k), ...freeInfo(k), bar: true, canForget: false, open: () => open(k) };
}
function vlanOnlyRow(v) {
  const admin = S.role === 'Admin';
  return {
    can: false,
    only: true,
    name: uniq(v.names.map((a) => a.name)).join(', '),
    cidr: '—',
    gw: '—',
    cls: v.names.map((a) => ({ t: (a.clname || '?') + ' (as ' + a.name + ')', can: false, no: true })),
    noCl: !v.names.length,
    who: '—',
    free: 'No range yet',
    bar: false,
    canForget: admin,
    forget: () => act('DELETE', '/api/vlans/' + v.vlan, undefined, 'VLAN ' + v.vlan + ' forgotten'),
  };
}
const freeInfo = (x) => {
  const c = cidrOf(x.cidr),
    k = usage(x);
  return { free: k.free + ' of ' + (c.size - 2), pct: Math.round((1 - k.free / (c.size - 2)) * 100) + '%' };
};
const COL = {
  free: ['#ffffff', '#c3cbe0', 'Free'],
  mine: ['#2346e8', '#2346e8', 'Yours'],
  taken: ['#7d88a8', '#7d88a8', 'Taken'],
  seen: ['#ffd9b0', '#e07b00', 'In use, found by scan'],
  reserved: ['#ffc680', '#ffc680', 'Reserved'],
  dhcp: ['#8fd3b4', '#8fd3b4', 'DHCP'],
  ipam: ['#c3a6f0', '#c3a6f0', 'IPAM'],
  sys: ['#101a3a', '#101a3a', 'Not usable'],
};
const recName = (i) => i.fqdn || i.host || (i.fn ? i.fn + ' (no name)' : '');
// 2.0b: addresses of the network team, which need no host name; the kind fills the Function
const NET_KINDS = [
  'Gateway (VRRP, HSRP)',
  'Switch administration',
  'Router or firewall interface',
  'BGP peering',
  'Load balancer VIP',
  'Anycast or service address',
  'Out-of-band (console server)',
  'Other network service',
];
const portName = (p) => (S.portNames[p] ? p + ' ' + S.portNames[p] : String(p));
const foundText = (r) => [r.ping ? 'Ping' : '', ...r.ports.map(portName)].filter(Boolean).join(', ') || 'Something';
const moment_ = (iso) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });
class Network extends Base {
  // the form that adds an address found by a scan to Environments
  addServer(x) {
    const a = this.state.as;
    if (!a) return { open: false };
    const up = (o) => this.setState({ as: { ...a, ...o } }),
      f = a.f.trim().toLowerCase(),
      dup = S.servers.find((v) => v.f === f);
    const fErr = f && !isFqdn(f) ? 'Enter the full name, such as nas01.myhomelab.local.' : dup ? f + ' is already in Environments, with ' + dup.ip + '.' : '',
      close = () => this.setState({ as: null });
    const save = async () => {
      if (readOnly()) return roToast();
      if (!f || fErr || a.busy) return;
      const cats = a.cats.length ? a.cats : ['Other'];
      up({ busy: true });
      const r = await act('POST', '/api/servers', { f, ip: a.ip, env: a.env, cats }, a.take ? '' : f + ' added to Environments');
      if (!r) return this.setState((st) => ({ as: st.as && { ...st.as, busy: false } }));
      if (
        a.take &&
        (await act(
          'PUT',
          '/api/subnets/' + x.id + '/ips',
          { ip: a.ip, fqdn: f, host: f.split('.')[0], fn: cats.join(', '), owner: '', was: false },
          f + ' added to Environments, and ' + a.ip + ' taken',
        )) === null
      )
        toast(f + ' was added to Environments, but ' + a.ip + ' could not be taken.');
      close();
    };
    return {
      open: true,
      ip: a.ip,
      f: a.f,
      onF: (e) => up({ f: e.target.value }),
      fErr,
      noDns: a.noDns,
      env: a.env,
      envs: S.envNames,
      onEnv: (e) => up({ env: e.target.value }),
      found: a.found,
      cats: a.cats.map((name) => ({ name, label: 'Remove the category ' + name, remove: () => up({ cats: a.cats.filter((c) => c !== name) }) })),
      catOpen: !!a.catOpen,
      toggleCat: () => up({ catOpen: !a.catOpen }),
      menu: a.catOpen ? h(CatMenu, { id: 'as-cm', taken: a.cats, pick: (c) => up({ cats: uniq(a.cats.concat(c)), catOpen: false }), create: () => {} }) : null,
      guessed: a.cats.length ? 'Guessed from the ports that answered. Change them if needed.' : 'Nothing to guess from: choose at least one, or it is filed under Other.',
      take: a.take,
      onTake: () => up({ take: !a.take }),
      subnet: x.name,
      cant: !f || !!fErr || !!a.busy,
      save,
      cancel: close,
      outside: (e) => {
        if (e.target === e.currentTarget) close();
      },
      key: (e) => {
        if (e.key === 'Escape') close();
        if (e.key === 'Enter' && e.target.tagName === 'INPUT' && e.target.type === 'text' && f && !fErr) save();
      },
    };
  }
  makeCluster(x, rows) {
    const s = this.state,
      m = s.mk,
      can = S.role === 'Admin' && rows.length > 0;
    if (!m)
      return {
        can,
        on: false,
        label: 'Make a cluster from this scan',
        hint: 'Pick its virtual IP, its nodes and their CVMs among what answered.',
        toggle: () => this.setState({ mk: { plat: 'nutanix', q: '', pick: {} } }),
      };
    const MP = PLATS.find((p) => p.id === m.plat),
      K = !!MP.k8s,
      up = (o) => this.setState({ mk: { ...m, ...o } });
    const onComp = new Map();
    S.elements.forEach((e) => e.ips.forEach((ip) => onComp.set(ip, e.name)));
    const usedRows = rows.filter((r) => onComp.has(r.ip)),
      free = rows.filter((r) => !onComp.has(r.ip));
    const oobRole = MP.roles.find((r) => /IPMI|iDRAC|iLO|BMC/.test(r));
    const opts = [{ v: '', t: 'Not in it' }].concat(
      MP.clRoles.concat(MP.extra).map((r) => ({ v: 'cl:' + r, t: r })),
      K
        ? [
            { v: 'n:cp', t: 'Control-plane node' },
            { v: 'n:w', t: 'Worker' },
          ]
        : [{ v: 'n', t: MP.node }],
      oobRole ? [{ v: 'o', t: oobRole + ' of a ' + lowKind(MP.word) }] : [],
      MP.ctl ? [{ v: 'c', t: MP.ctl.word }] : [],
    );
    // the filter: a name, or addresses written 192.168.1.110-130 or 192.168.1.110-192.168.1.130
    const q = m.q.trim().toLowerCase(),
      rg = /^(\d+\.\d+\.\d+)\.(\d+)\s*-\s*((?:\d+\.\d+\.\d+\.)?)(\d+)$/.exec(q);
    const span = rg ? [ip2n(rg[1] + '.' + rg[2]), ip2n((rg[3] || rg[1] + '.') + rg[4])] : null;
    const R = !!m.replace,
      inQ = (r) => (m.showUsed || R || !onComp.has(r.ip)) && (!q ? true : span ? r.n >= span[0] && r.n <= span[1] : (r.ip + ' ' + r.name).toLowerCase().includes(q));
    const nameOf = new Map(rows.map((r) => [r.ip, r.name === 'No DNS name' ? '' : r.name])),
      short = (ip) => (nameOf.get(ip) || '').split('.')[0].toLowerCase();
    const picked = Object.entries(m.pick)
      .filter(([ip, v]) => v && (R || !onComp.has(ip)))
      .sort((a, b) => ip2n(a[0]) - ip2n(b[0]));
    const cl = picked.filter(([, v]) => v.startsWith('cl:')),
      cps = picked.filter(([, v]) => v === 'n:cp'),
      ws = picked.filter(([, v]) => v === 'n:w' || (!K && v === 'n')),
      cvms = picked.filter(([, v]) => v === 'c'),
      oobs = picked.filter(([, v]) => v === 'o');
    const nodes = K ? cps.concat(ws) : ws,
      prefix = (names) => {
        if (!names.length) return '';
        let p = names[0];
        names.forEach((n) => {
          while (p && !n.startsWith(p)) p = p.slice(0, -1);
        });
        return p.replace(/[-.]+[a-z]*$/, '').replace(/-+$/, '');
      };
    // the cluster is named after its own name in the DNS (a virtual IP, a cluster name), else after what its nodes share; a vCenter or a SCAN is not the cluster
    const own = !['vmware', 'oracle'].includes(MP.id) && cl.find(([, v]) => v === 'cl:' + MP.clRoles[0]),
      base = (own && short(own[0])) || prefix(nodes.map(([ip]) => short(ip)).filter(Boolean)) || '';
    const say = [
      cl.map(([ip, v]) => v.slice(3) + ' ' + ip).join(', '),
      K ? (cps.length ? nOf(cps.length, 'control-plane node', 'control-plane nodes') : '') : '',
      nodes.length && !K ? nOf(nodes.length, lowKind(MP.node), lowKind(MP.node) + 's') : '',
      K && ws.length ? nOf(ws.length, 'worker', 'workers') : '',
      MP.ctl && cvms.length ? nOf(cvms.length, MP.ctl.word, MP.ctl.word + 's') : '',
      oobs.length ? nOf(oobs.length, oobRole + ' address', oobRole + ' addresses') : '',
    ].filter(Boolean);
    const problem =
      MP.ctl && cvms.length && cvms.length !== nodes.length
        ? nOf(nodes.length, 'node', 'nodes') + ' and ' + nOf(cvms.length, MP.ctl.word, MP.ctl.word + 's') + ': each node has one ' + MP.ctl.word + '. New cluster keeps one per node.'
        : K && cps.length && ![1, 3, 5].includes(cps.length)
          ? 'Kubernetes needs 1, 3 or 5 control-plane nodes: you picked ' + cps.length + '.'
          : '';
    const repl = R ? S.elements.filter((e) => picked.some(([ip]) => e.ips.includes(ip))) : [];
    const guess = () => {
      // the cluster's own name is the shortest one the others start with, such as ahv-dr for ahv-dr-n1 and ahv-dr-cvm1; out-of-band cards (IPMI, iLO) are left out
      const oob = /(^|-)(ipmi|ilo|idrac|bmc|oob)\d*($|-)/,
        shown = rows.filter(inQ).filter((r) => nameOf.get(r.ip) && (R || !onComp.has(r.ip))),
        names = shown.map((r) => short(r.ip)).filter((x) => !oob.test(x)),
        pick = { ...m.pick };
      let n = 0;
      const own = names.filter((x) => names.some((o) => o !== x && o.startsWith(x + '-'))).sort((a, b) => a.length - b.length)[0];
      // 2.0b: on Nutanix the cluster FQDN is often a DNS round-robin on the CVMs: several addresses carry the cluster's name
      const rr = !!MP.ctl && !!own && shown.filter((r) => short(r.ip) === own).length > 1;
      shown.forEach((r) => {
        const sh = short(r.ip);
        const v = oob.test(sh)
          ? oobRole
            ? 'o'
            : ''
          : MP.ctl && /cvm/.test(sh)
            ? 'c'
            : sh === own
              ? rr
                ? 'c'
                : 'cl:' + MP.clRoles[0]
              : m.plat === 'vmware' && /vcenter|vcsa/.test(sh)
                ? 'cl:vCenter'
                : K
                  ? /(^|-)(cp|master|control|m)\d*$/.test(sh)
                    ? 'n:cp'
                    : 'n:w'
                  : 'n';
        if (pick[r.ip] !== v) n++;
        pick[r.ip] = v;
      });
      up({ pick });
      toast(
        (n ? nOf(shown.length, 'address', 'addresses') + ' sorted from their names. Check each one.' : 'Nothing to change.') +
          (rr ? ' Several addresses carry the name ' + own + ' (DNS round-robin): sorted as ' + MP.ctl.word + 's; pick the virtual IP among them if it is one.' : ''),
      );
    };
    const open = () => {
      const MPn = MP.roles[0],
        left = oobs.map(([ip]) => ip),
        mine = (ip) => {
          const sh = short(ip),
            k = sh ? left.findIndex((o) => short(o).startsWith(sh + '-')) : -1;
          return k >= 0 ? left.splice(k, 1)[0] : '';
        };
      const named = nodes.map(([ip]) => mine(ip)),
        oobOf = named.map((o) => o || left.shift() || '');
      const node = (list) => Object.fromEntries(list.map(([ip], i) => [i, { ...(short(ip) ? { name: short(ip) } : {}), ips: { [MPn]: ip, ...(oobRole && oobOf[i] ? { [oobRole]: oobOf[i] } : {}) } }]));
      const roles = cl.map(([ip, v]) => ({ role: v.slice(3), v: ip })),
        clRows = MP.clRoles.map((role) => roles.find((r) => r.role === role) || { role, v: '' }).concat(roles.filter((r) => !MP.clRoles.includes(r.role)));
      const dom = [...cl, ...nodes, ...cvms].map(([ip]) => (nameOf.get(ip) || '').split('.').slice(1).join('.')).find(Boolean) || defDomain();
      S.clusterDraft = {
        replace: repl.map((e) => e.id),
        rpTyped: '',
        plat: MP.id,
        name: base,
        dom,
        env: (x.envs || []).find((e) => S.envNames.includes(e)) || S.envNames[0],
        nodes: node(nodes),
        ctls: MP.ctl ? Object.fromEntries(cvms.slice(0, nodes.length).map(([ip], i) => [i, { ...(short(ip) ? { name: short(ip) } : {}), ips: { [MP.ctl.roles[0]]: ip } }])) : {},
        ...(K ? { cp: String(cps.length), w: String(ws.length) } : { n: String(nodes.length) }),
        cl: clRows,
        need: null,
        wNeed: null,
        vss: firstNet(MP.id, freePort(swPair().filter(Boolean), nodes.length, new Set())),
        step: 2,
        imp: {
          text: 'Filled from the scan of ' + x.name + ': ' + say.join(', ') + '. Complete the other addresses and the network of each node, then create.',
          ignored: [],
          notes: problem ? [problem] : [],
        },
      };
      location.hash = 'ClusterNew';
    };
    return {
      can,
      on: true,
      label: 'Stop making a cluster',
      hint: '',
      toggle: () => this.setState({ mk: null }),
      cancel: () => this.setState({ mk: null }),
      plat: m.plat,
      plats: PLATS.map((p) => ({ v: p.id, t: p.label })),
      onPlat: (e) => up({ plat: e.target.value, pick: {} }),
      q: m.q,
      onQ: (e) => up({ q: e.target.value }),
      inQ,
      opts,
      shown: (() => {
        const n = rows.filter(inQ).length,
          base_ = m.showUsed ? rows.length : free.length;
        return (
          (q ? n + ' of ' + base_ + ' addresses shown. ' : 'Clusters often share a subnet: type a name or a range to see only one. ') +
          (usedRows.length && !m.showUsed ? nOf(usedRows.length, 'address', 'addresses') + ' already on a component ' + (usedRows.length === 1 ? 'is' : 'are') + ' not shown.' : '')
        );
      })(),
      hasUsed: usedRows.length > 0,
      showUsed: !!m.showUsed,
      onShowUsed: () => up({ showUsed: !m.showUsed }),
      usedLabel: 'Show the ' + nOf(usedRows.length, 'address', 'addresses') + ' already on a component',
      help:
        'For each address, choose what it is in the cluster: one of its own addresses (' +
        MP.clRoles.join(', ') +
        '), ' +
        (K ? 'a control-plane node or a worker' : (/^[aeiou]/i.test(MP.node) ? 'an ' : 'a ') + lowKind(MP.node)) +
        (MP.ctl ? ', or a ' + MP.ctl.word : '') +
        '.',
      guess,
      clear: () => up({ pick: {} }),
      none: !picked.length,
      summary: picked.length ? (base ? base + ': ' : '') + say.join(', ') : 'Nothing picked yet.',
      problem,
      cant: !nodes.length,
      open,
      replace: R,
      replaceLabel: 'Replace the components already on these addresses',
      onReplace: () => up({ replace: !R, pick: R ? Object.fromEntries(Object.entries(m.pick).filter(([ip]) => !onComp.has(ip))) : m.pick }),
      replaceNote: !R
        ? ''
        : repl.length
          ? 'Replaces ' +
            nOf(repl.length, 'component', 'components') +
            ': ' +
            repl.map((e) => e.name).join(', ') +
            '. They are deleted when you create the cluster: their addresses stay taken and go to the new ones, their links on the map move to the new ones. New cluster asks you to type a name first.'
          : 'Now you can also pick addresses that are already on a component: that component will be replaced by the new one.',
      row: (r) =>
        onComp.has(r.ip) && !R
          ? { mk: '', mkOff: true, onMk: () => {}, mkAl: r.ip + ' is already on ' + onComp.get(r.ip), mkBg: '#eef1f8', inSb: 'On ' + onComp.get(r.ip), color: '#55607f', can: false, note: '' }
          : {
              mk: m.pick[r.ip] || '',
              mkOff: false,
              onMk: (e) => up({ pick: { ...m.pick, [r.ip]: e.target.value } }),
              mkAl: 'What ' + r.ip + ' is in the cluster',
              mkBg: m.pick[r.ip] ? (onComp.has(r.ip) ? '#fde8e6' : '#e3e9ff') : '#ffffff',
              ...(onComp.has(r.ip) ? { inSb: m.pick[r.ip] ? 'Replaces ' + onComp.get(r.ip) : 'On ' + onComp.get(r.ip) + ', replaced if picked', color: m.pick[r.ip] ? '#9b1219' : '#55607f' } : {}),
            },
    };
  }
  constructor(p) {
    super(p);
    this.state = { q: '', view: 'used', blk: 0, typed: '', f: null, rel: false, scPing: true, scOff: {}, scPorts: {}, job: null };
    const x = this.sub();
    if (x && S.netIp) Object.assign(this.state, this.load(x, S.netIp));
    else if (!x) S.netIp = '';
  }
  sub() {
    const x = S.subnets.find((k) => k.id === S.netOpen);
    return x && rightOn(x) ? x : null;
  }
  componentDidMount() {
    const x = this.sub();
    if (x) this.watchScan(x.id, true);
  }
  componentWillUnmount() {
    clearInterval(this.pollT);
  }
  async watchScan(id, quiet) {
    clearInterval(this.pollT);
    let first = true;
    const tick = async () => {
      let j;
      try {
        j = await call('GET', '/api/subnets/' + id + '/scan');
      } catch (e) {
        clearInterval(this.pollT);
        return;
      }
      if (j.running) {
        this.setState({ job: j });
      } else {
        clearInterval(this.pollT);
        if (!(quiet && first) || this.state.job) {
          await load();
          toast('Scan finished: ' + j.found + ' answered');
        } else if (quiet && first) await load();
        this.setState({ job: null });
      }
      first = false;
      return j.running;
    };
    if (await tick()) this.pollT = setInterval(tick, 1000);
  }
  load(x, ip) {
    const i = x.ips.find((k) => k.ip === ip),
      c = cidrOf(x.cidr);
    return {
      typed: ip,
      rel: false,
      blk: Math.floor((ip2n(ip) - c.lo) / 256),
      f: { fqdn: i ? i.fqdn : '', host: i ? i.host : '', fn: i ? i.fn : '', owner: i ? i.owner : me(), touched: !!i, net: !!i && !i.fqdn && !i.host },
    };
  }
  open(x, ip) {
    S.netOpen = x.id;
    S.netIp = ip || '';
    this.watchScan(x.id, true);
    this.setState({ q: '', view: 'used', blk: 0, typed: '', f: null, rel: false, ...(ip ? this.load(x, ip) : {}) });
    window.scrollTo(0, 0);
  }
  pick(x, ip) {
    S.netIp = ip;
    this.setState(this.load(x, ip));
  }
  // 2.1: the subnets the Prism Centrals have, compared with Network; nothing changes until an admin ticks and adds
  async prismLoad() {
    this.setState((st) => ({ pr: { ...(st.pr || {}), open: true, busy: true } }));
    try {
      const d = await call('GET', '/api/prism-subnets');
      this.setState((st) => ({ pr: { ...st.pr, rows: d.rows, busy: false, off: {} } }));
    } catch (e) {
      toast(e.message);
      this.setState((st) => ({ pr: { ...st.pr, busy: false } }));
    }
  }
  fromPrism() {
    const p = this.state.pr || {},
      can = S.role === 'Admin' && S.elements.some((e) => e.kind === 'Prism Central');
    if (!can) return { can: false };
    const rows = p.rows || [],
      shown = rows.filter((r) => r.state !== 'same'),
      todo = shown.filter((r) => r.state !== 'clash'),
      ticked = todo.filter((r) => !(p.off || {})[r.key]),
      same = rows.length - shown.length;
    const TAG = { new: ['New', '#dff3e6', '#1f5a33'], alias: ['Adds a name', '#e3e9ff', '#1730b0'], vlan: ['VLAN only', '#fff1cc', '#5a3d00'], clash: ['Check first', '#ffe0de', '#8a1c14'] };
    const at = rows
      .map((r) => r.at)
      .sort()
      .pop();
    const add = async () => {
      if (!ticked.length || p.busy) return;
      this.setState({ pr: { ...p, busy: true } });
      const r = await act('POST', '/api/prism-subnets/add', { keys: ticked.map((x) => x.key) });
      if (r) toast(nOf(r.added, 'change', 'changes') + ' made in Network');
      await this.prismLoad();
    };
    return {
      can,
      open: !!p.open,
      btn: p.open ? 'Close' : p.rows ? 'Open' : 'Compare with Prism',
      toggle: () => (p.open ? this.setState({ pr: { ...p, open: false } }) : p.rows ? this.setState({ pr: { ...p, open: true } }) : this.prismLoad()),
      title: !p.rows ? 'From Prism Central' : todo.length ? 'From Prism: ' + nOf(todo.length, 'subnet', 'subnets') + ' to add' : 'From Prism: nothing to add',
      note: p.busy
        ? 'Comparing…'
        : !p.rows
          ? 'The VLAN subnets your Prism Centrals have, compared with Network. They are read with each Prism Central, with its read-only account.'
          : (at ? 'Read ' + moment_(at) + '. ' : '') + (same ? nOf(same, 'subnet is', 'subnets are') + ' already in Network. ' : '') + 'Nothing changes until you tick and add.',
      rows: shown.map((r, i) => {
        const tg = TAG[r.state],
          off = r.state === 'clash';
        return {
          id: 'pr' + i,
          name: r.name,
          where: (r.vlan && r.vlan !== '0' ? 'VLAN ' + r.vlan : 'no VLAN') + ' · on ' + (r.clname || 'a cluster not in Components') + ' · ' + r.pc,
          net: r.cidr ? r.cidr + (r.gw ? ' · gw ' + r.gw : '') + (r.pool.length ? ' · IPAM pool ' + r.pool.map((x) => x[0] + '–' + x[1]).join(', ') : '') : 'No IP range in Prism',
          tag: tg[0],
          tagBg: tg[1],
          tagFg: tg[2],
          said: r.said,
          on: !off && !(p.off || {})[r.key],
          off,
          tick: () => this.setState({ pr: { ...p, off: { ...(p.off || {}), [r.key]: !(p.off || {})[r.key] } } }),
        };
      }),
      empty: p.rows && !shown.length ? 'Every VLAN subnet of your Prism Centrals is in Network.' : '',
      add,
      cant: !ticked.length || !!p.busy,
      addLabel: ticked.length ? 'Add ' + nOf(ticked.length, 'line', 'lines') : 'Add',
      reload: () => this.prismLoad(),
      hint: 'A new subnet keeps its VLAN, gateway and IPAM pool. A network already in Network only gets the name it has on that cluster.',
    };
  }
  // 2.1: how traffic goes through one VPC, north-south and east-west, drawn from what Administration, VPCs and overlay holds
  flowView() {
    const F = S.vpcFlows,
      list = F.list,
      admin = S.role === 'Admin',
      st = this.state.fl || { flow: 'out' },
      up = (o) => this.setState({ fl: { ...st, ...o } });
    const base = {
      admin,
      users: !!F.users,
      onUsers: () => act('PUT', '/api/vpc-flows', { users: !F.users }, F.users ? 'Users no longer see VPC traffic' : 'Users now see VPC traffic in Network'),
    };
    if (!list.length)
      return { ...base, has: false, none: 'No VPC is described yet.' + (admin ? ' Describe them in Administration, VPCs and overlay: their subnets, their external network, NAT or BGP.' : '') };
    const v = list.find((x) => x.name === st.vpc) || list[0],
      flow = st.flow || 'out',
      nat = v.mode === 'nat',
      nsx = v.plat === 'nsx',
      router = nsx ? 'Tier-1 gateway' : 'VPC router';
    const at = (cidr, k, dflt) => {
      if (!cidr) return dflt;
      const c = cidrOf(cidr);
      return c.hi - c.lo > k + 1 ? n2ip(c.lo + k) : n2ip(c.lo + 1);
    };
    const sub = v.subnets[0] || { name: '', cidr: '', gw: '' },
      fipA = v.fips.find((f) => cidrOf(sub.cidr || '0.0.0.0/32').lo <= ip2n(f.int) && ip2n(f.int) <= cidrOf(sub.cidr || '0.0.0.0/32').hi) || v.fips[0];
    const a = fipA ? fipA.int : at(sub.cidr, 21, 'VM A'),
      b = at(sub.cidr, 22, 'VM B'),
      fip = fipA ? fipA.ext : '',
      ext = v.ext,
      extName = ext ? ext.name : 'the external network',
      extLine = ext ? [ext.vlan ? 'VLAN ' + ext.vlan : '', ext.cidr].filter(Boolean).join(' · ') : 'not chosen yet';
    const other = list.find((o) => o !== v && o.ext && ext && o.ext.name === ext.name) || list.find((o) => o !== v),
      oSub = other && other.subnets[0],
      oFip = other && other.fips[0] ? other.fips[0] : null,
      c = oFip ? oFip.int : oSub ? at(oSub.cidr, 31, 'VM C') : 'VM C',
      cFip = oFip ? oFip.ext : '',
      otherName = other ? other.name : 'another VPC';
    const gws = v.bgp.gws.map((g) => g.ip).filter(Boolean),
      peers = v.bgp.peers.map((g) => g.name || g.ip).filter(Boolean),
      ranges = v.subnets.map((x) => x.cidr).filter(Boolean),
      vt = F.tep ? [at(F.tep, 11, ''), at(F.tep, 12, '')] : ['', ''];
    const fipW = fip || 'its floating IP',
      snat = 'the SNAT address of ' + v.name;
    const D = {
      out: {
        lead: 'North-south, out: VM A opens a connection to a server on the Internet, 1.1.1.1.',
        order: ['hostA', 'router', 'mid', 'ext', 'up'],
        lines: ['l1', 'l2', 'l3', 'l4'],
        N: {
          note: 'Outside, nobody sees ' + a + '. Two NAT VPCs may use the same range.',
          steps: [
            ['VM A sends to its gateway: the ' + router + ', which runs on its own host.', a + ' → 1.1.1.1'],
            ['The ' + router + ' sends it toward ' + extName + '.'],
            ['Source NAT: the source becomes ' + snat + '.', 'SNAT → 1.1.1.1'],
            ['It leaves on ' + extName + (ext && ext.vlan ? ', VLAN ' + ext.vlan : '') + (nsx ? ', from the NSX Edge.' : ', from the host that holds the SNAT address.')],
            ['The upstream router takes it out. The answer comes back to the SNAT address and is changed back for VM A.', '1.1.1.1 → SNAT → ' + a],
          ],
        },
        R: {
          note: 'The VM is known by its own address everywhere: its range must be unique, and IT Factory refuses an overlap.',
          steps: [
            ['VM A sends to its gateway: the ' + router + ', which runs on its own host.', a + ' → 1.1.1.1'],
            ['The ' + router + ' sends it toward ' + extName + '.'],
            [
              'No NAT: the source stays the VM’s own address. ' + (gws.length ? 'The BGP gateways ' + gws.join(' and ') : 'BGP') + ' announce ' + (ranges.join(', ') || 'its range') + '.',
              a + ' → 1.1.1.1',
            ],
            ['It leaves on ' + extName + (ext && ext.vlan ? ', VLAN ' + ext.vlan : '') + '.'],
            ['The upstream router learned the range by BGP, so the answer finds its way back. The firewall makes the NAT for the Internet.', '1.1.1.1 → ' + a],
          ],
        },
      },
      in: {
        lead: 'North-south, in: a client of the company network opens a connection to VM A.',
        order: ['up', 'ext', 'mid', 'router', 'hostA'],
        lines: ['l1', 'l2', 'l3', 'l4'],
        N: {
          note: 'Without a floating IP, nobody outside can open a connection to a VM of a NAT VPC.',
          steps: [
            ['The client sends to ' + (fip ? 'the floating IP of VM A.' : 'a floating IP of VM A (none is recorded yet).'), 'client → ' + fipW],
            ['The upstream router sends it on ' + extName + '. The host that answers ARP for the floating IP takes it.'],
            ['Destination NAT: the floating IP becomes VM A’s address.', 'client → ' + a],
            ['The ' + router + ' sends it to VM A’s host, in Geneve when it is another host.'],
            ['VM A answers; on the way out its address becomes the floating IP again.', fipW + ' → client'],
          ],
        },
        R: {
          note: 'No floating IP needed: protect the VMs with security policies instead.',
          steps: [
            ['The client sends to VM A’s own address.', 'client → ' + a],
            ['The upstream router has the route from BGP and sends it on ' + extName + '.'],
            ['No NAT: nothing changes. Security policies decide what may pass.'],
            ['The ' + router + ' sends it to VM A’s host, in Geneve when it is another host.'],
            ['VM A answers with its own address.', a + ' → client'],
          ],
        },
      },
      vm: {
        lead: 'East-west, same VPC: VM A on host 1 talks to VM B on host 2.',
        order: ['hostA', 'router', 'hostB'],
        lines: ['l1', 'lg'],
        X: {
          note: 'Inside one VPC, NAT or not, the traffic never leaves the overlay: no NAT, no external network.',
          steps: [
            ['VM A sends to VM B.', a + ' → ' + b],
            ['The ' + router + ' on host 1 finds VM B on host 2 and wraps the packet in Geneve.', (vt[0] ? 'VTEP ' + vt[0] + ' → ' + vt[1] : 'VTEP → VTEP') + ', UDP 6081'],
            ['Host 2 unwraps it and hands it to VM B. On the same host, it does not even leave the host.'],
          ],
        },
      },
      vpc: {
        lead: 'East-west, between VPCs: VM A talks to VM C, in ' + otherName + '.',
        order: ['hostA', 'router', 'mid', 'ext', 'other'],
        lines: ['l1', 'l2', 'l3', 'lx'],
        N: {
          note: 'Each VPC only sees the other’s NAT addresses, so both may use the same range. Without a floating IP, VM C cannot be reached.',
          steps: [
            ['VM A sends to ' + (cFip ? 'the floating IP of VM C' : 'a floating IP of VM C') + ': its own address means nothing outside ' + otherName + '.', a + ' → ' + (cFip || 'floating IP')],
            ['The ' + router + ' sends it toward ' + extName + '.'],
            ['Source NAT: the source becomes ' + snat + '.', 'SNAT → ' + (cFip || 'floating IP')],
            ['On ' + extName + ', the host that holds the floating IP takes it. With another external network, the upstream router routes it there.'],
            [otherName + ' changes its floating IP into VM C’s address and hands it over.', 'SNAT → ' + c],
          ],
        },
        R: {
          note: 'The addresses are kept from end to end: both ranges must be unique, and security policies on both sides decide what passes.',
          steps: [
            ['VM A sends to VM C’s own address.', a + ' → ' + c],
            ['The ' + router + ' sends it toward ' + extName + '.'],
            ['No NAT: nothing changes.'],
            ['On ' + extName + ', it goes to ' + otherName + (oSub ? ', whose range ' + oSub.cidr + ' is announced' : '') + '. With another external network, the upstream router routes it there.'],
            [otherName + ' hands it to VM C.', a + ' → ' + c],
          ],
        },
      },
    };
    const d = D[flow],
      txt = d.X || (nat ? d.N : d.R),
      NUM = ['① ', '② ', '③ ', '④ ', '⑤ ', '⑥ '];
    const cardText = {
      up: [
        peers.length && !nat ? peers.join(', ') : 'Upstream router and firewall',
        (nat ? '' : 'BGP' + (v.bgp.peers[0] && v.bgp.peers[0].asn ? ' AS ' + v.bgp.peers[0].asn : '') + ' · ') + 'Internet 1.1.1.1 · clients of the company network',
      ],
      ext: [extName, extLine],
      mid: nat
        ? ['NAT', 'SNAT address on ' + extName + (fip ? ' · floating IP ' + fip + ' → VM A' : ' · ' + nOf(v.fips.length, 'floating IP', 'floating IPs'))]
        : ['No NAT · BGP', (gws.length ? 'gateways ' + gws.join(', ') + ' announce ' : 'announces ') + (ranges.slice(0, 2).join(', ') || 'its ranges')],
      router: [router + ', on every host', sub.gw ? 'gateway ' + sub.gw : sub.cidr],
      hostA: ['Host 1', 'VM A ' + a + (vt[0] ? ' · VTEP ' + vt[0] : '')],
      hostB: ['Host 2', 'VM B ' + b + (vt[1] ? ' · VTEP ' + vt[1] : '')],
      other: [otherName + (other ? (other.mode === 'nat' ? ', NAT' : ', No NAT') : ''), 'VM C ' + c + (cFip ? ' · floating IP ' + cFip : '')],
    };
    const cc = {},
      ll = {};
    Object.entries(cardText).forEach(([k, [title, s]]) => {
      const i = d.order.indexOf(k);
      cc[k] = { k: i >= 0 ? '#2346e8' : '#dce1ee', f: i >= 0 ? '#e3e9ff' : '#ffffff', n: i >= 0 ? NUM[i] : '', t: title, s };
    });
    ['l1', 'l2', 'l3', 'l4', 'lg', 'lx'].forEach((l) => {
      const on = d.lines.includes(l);
      ll[l] = { k: on ? '#2346e8' : '#c9d1ea', w: on ? 3 : 2 };
    });
    const btn = ([id, name]) => ({ name, on: flow === id, fw: flow === id ? 650 : 500, bg: flow === id ? '#ffffff' : 'transparent', pick: () => up({ flow: id }) });
    return {
      ...base,
      has: true,
      none: '',
      many: list.length > 1,
      vpc: v.name,
      vpcs: list.map((x) => ({ v: x.name, t: x.name + ' · ' + (x.mode === 'nat' ? 'NAT' : 'No NAT') })),
      onVpc: (e) => up({ vpc: e.target.value }),
      ns: [
        ['out', 'VM to outside'],
        ['in', 'Outside to a VM'],
      ].map(btn),
      ew: [
        ['vm', 'VM to VM, same VPC'],
        ['vpc', 'VPC to VPC'],
      ].map(btn),
      lead: d.lead,
      name: v.name,
      tag: nat ? 'NAT' : 'No NAT, BGP',
      tagBg: nat ? '#fff1cc' : '#dff3e6',
      tagFg: nat ? '#4a2f00' : '#1f5a33',
      sub: [
        (nsx ? 'NSX Tier-1 gateway' : 'Nutanix VPC') + ' · overlay ' + (ranges.join(', ') || 'no subnet yet'),
        'external ' + extName + (ext && ext.vlan ? ', VLAN ' + ext.vlan : ''),
        nat ? nOf(v.fips.length, 'floating IP', 'floating IPs') : gws.length ? 'BGP gateways ' + gws.join(', ') + (v.bgp.asn ? ', AS ' + v.bgp.asn : '') : 'no BGP gateway recorded',
      ].join(' · '),
      c: cc,
      l: ll,
      side:
        'All in software. The ' +
        router +
        (nsx ? '’s distributed part runs on every ESXi host; NAT and the uplink run on the NSX Edge.' : ' runs in the virtual switch of every AHV host, next to its VMs.') +
        (nat ? '' : ' Nothing is translated.'),
      steps: txt.steps.map((x, i) => ({ n: i + 1, t: x[0], p: x[1] || '' })),
      note: txt.note,
      diff: [
        ['What outside sees', 'The SNAT address of the VPC, never the VM', 'The VM’s own address'],
        ['Reaching a VM from outside', 'Only through a floating IP', 'Directly, as the security policies allow'],
        ['Between two VPCs', 'Through the external network, SNAT to a floating IP; both may use the same range', 'Through the external network, addresses kept; every range must be unique'],
        ['Inside one VPC', 'The overlay, between the hosts', 'The overlay, between the hosts'],
        ['What the upstream router needs', 'A route to the external network', 'BGP sessions with the gateways, which announce each range'],
      ].map(([x, y, z]) => ({ a: x, b: y, c: z })),
    };
  }
  async vmLoad(id) {
    try {
      const d = await call('GET', '/api/clusters/' + id + '/vms');
      S.vmCache = { ...(S.vmCache || {}), [id]: d };
    } catch (e) {
      S.vmCache = { ...(S.vmCache || {}), [id]: { vms: [], err: e.message } };
    }
    this.vmBusy = '';
    this.setState({});
  }
  vmView() {
    const st = this.state.vm || { by: 'subnet', q: '', n: 200 },
      up = (o) => this.setState({ vm: { ...st, ...o } });
    const cls = S.elements
      .filter((e) => NX_KINDS.includes(e.kind) || (e.kind === 'VMware cluster' && (e.meta.cap || {}).vms != null)) // 2.5d: those of a vCenter too
      .sort((a, b) => ((b.meta.cap || {}).vms != null) - ((a.meta.cap || {}).vms != null) || a.name.localeCompare(b.name));
    if (!cls.length) return { cls: [], none: 'No Nutanix cluster in Components yet.', sections: [], status: '' };
    const cl = cls.find((e) => e.id === (st.cl || S.vmCl)) || cls[0],
      cache = (S.vmCache || {})[cl.id];
    if (!cache && this.vmBusy !== cl.id) {
      this.vmBusy = cl.id;
      Promise.resolve().then(() => this.vmLoad(cl.id));
    }
    const q = (st.q || '').trim().toLowerCase(),
      all = (cache && cache.vms) || [],
      subOf = (x) => x.name + (x.vlan ? ' (VLAN ' + x.vlan + ')' : ''),
      vms = all.filter((v) => !q || [v.n, ...v.ips, v.o, v.pj, ...(v.ost || []), ...v.subs.map((x) => x.name + ' ' + x.cidr)].join(' ').toLowerCase().includes(q));
    const key = {
      subnet: (v) => (v.subs.length ? v.subs.map((x) => subOf(x)) : ['No subnet']),
      project: (v) => [v.pj || 'No project'],
      owner: (v) => [v.o || 'No owner'],
      system: (v) => [(v.ost || []).slice(-1)[0] || 'No system read'],
    }[st.by];
    const groups = new Map();
    vms.forEach((v) => [...new Set(key(v))].forEach((k) => (groups.has(k) ? groups.get(k).push(v) : groups.set(k, [v]))));
    const order = [...groups.keys()].sort((a, b) => /^No /.test(a) - /^No /.test(b) || a.localeCompare(b));
    let left = st.n || 200,
      hidden = 0;
    const sections = [];
    order.forEach((k) => {
      const list = groups.get(k),
        sub = st.by === 'subnet' ? (list[0].subs.find((x) => subOf(x) === k) || {}).cidr || '' : '';
      const take = list.slice(0, Math.max(0, left));
      hidden += list.length - take.length;
      left -= take.length;
      if (!take.length) return;
      const on = list.filter((v) => v.p === 'ON').length;
      sections.push({
        title: k,
        sub: [sub, nOf(list.length, 'VM', 'VMs'), on + ' on'].filter(Boolean).join(' · '),
        col: st.by === 'subnet' ? 'Other subnets' : 'Subnets',
        rows: take.map((v) => ({
          name: v.n,
          sys: (v.ost || []).slice(-1)[0] || '',
          open: () => set({ over: { k: 'vm', cl: cl.id, id: v.id || v.n } }),
          power: v.p === 'ON' ? 'On' : v.p === 'OFF' ? 'Off' : v.p ? v.p.charAt(0) + v.p.slice(1).toLowerCase() : 'Unknown',
          dot: v.p === 'ON' ? '#2f9e5b' : '#9aa3b8',
          where: (st.by === 'subnet' ? v.subs.filter((x) => subOf(x) !== k) : v.subs).map(subOf).join(', ') || '—',
          ip: v.ips.join(', ') || 'No address',
          size: v.cpu + ' vCPU · ' + gib(v.mem),
          owner: v.o || '—',
          project: v.pj || '—',
        })),
      });
    });
    return {
      cl: cl.id,
      cls: cls.map((e) => ({ v: e.id, t: e.name + ((e.meta.cap || {}).vms != null ? ' · ' + nOf(e.meta.cap.vms, 'VM', 'VMs') : ' · not read yet') })),
      onCl: (e) => {
        S.vmCl = e.target.value;
        up({ cl: e.target.value, n: 200 });
      },
      groups: [
        ['subnet', 'Subnet'],
        ['system', 'System'],
        ['project', 'Project'],
        ['owner', 'Owner'],
      ].map(([id, name]) => ({ name, on: st.by === id, bg: st.by === id ? '#ffffff' : 'transparent', fw: st.by === id ? 650 : 500, pick: () => up({ by: id, n: 200 }) })),
      q: st.q || '',
      onQ: (e) => up({ q: e.target.value, n: 200 }),
      status: !cache
        ? 'Reading the VMs of ' + cl.name + '…'
        : cache.err
          ? cache.err
          : !cache.at
            ? cl.name + ': not read from Prism Central yet. Set its Prism Central to be read (Components, the Prism Central, Read from Prism).'
            : nOf(all.length, 'VM', 'VMs') +
              ' on ' +
              cl.name +
              ', ' +
              all.filter((v) => v.p === 'ON').length +
              ' powered on. Read from ' +
              cache.pc +
              ', ' +
              moment_(cache.at) +
              '.' +
              (q ? ' ' + vms.length + ' match.' : ''),
      sections,
      none: cache && cache.at && !vms.length ? (q ? 'No VM matches this search on ' + cl.name + '.' : 'Prism Central has no VM on ' + cl.name + '.') : '',
      more: hidden ? 'Show 200 more (' + hidden + ' not shown)' : '',
      showMore: () => up({ n: (st.n || 200) + 200 }),
    };
  }
  renderVals() {
    const s = this.state,
      x = this.sub();
    if (!x) {
      const q = s.q.trim().toLowerCase(),
        all = S.subnets.filter(rightOn);
      const subs = all.filter(
        (k) =>
          !q ||
          [
            k.name,
            k.cidr,
            'vlan ' + k.vlan,
            whoText(k),
            ...k.els
              .map(elOf)
              .filter(Boolean)
              .flatMap((e) => [e.name, e.kind]),
          ]
            .join(' ')
            .toLowerCase()
            .includes(q) ||
          (isV4(q) && ip2n(q) >= cidrOf(k.cidr).lo && ip2n(q) <= cidrOf(k.cidr).hi),
      );
      const hits = q
        ? all.flatMap((k) =>
            k.ips
              .filter((i) => [i.ip, i.fqdn, i.host, i.fn, i.owner].join(' ').toLowerCase().includes(q))
              .map((i) => ({ ip: i.ip, name: recName(i), fn: i.fn, owner: i.owner === me() ? 'You' : short(i.owner), open: () => this.open(k, i.ip) })),
          )
        : [];
      const nview = S.netView || 'vlan',
        only = (S.vlans || []).filter((v) => !q || ('vlan ' + v.vlan + ' ' + v.names.map((a) => a.name + ' ' + a.clname).join(' ')).toLowerCase().includes(q)),
        groups = vlanGroups(subs, only),
        isOpen = (id) => !!q || (S.netVlOpen ? S.netVlOpen.includes(id) : groups.length <= 6),
        setOpen = (ids) => {
          S.netVlOpen = ids;
          this.setState({});
        };
      return {
        listing: true,
        detail: false,
        q: s.q,
        onQ: (e) => this.setState({ q: e.target.value }),
        nviews: [
          ['vlan', 'Subnets by VLAN'],
          ['vms', 'VMs'],
          ['flows', 'VPC traffic'],
          ['pgs', 'Port groups'], // 2.4a: from vCenter, admins only
        ]
          .filter(([id]) => (id !== 'flows' || vpcFlowsShown()) && (id !== 'pgs' || S.role === 'Admin'))
          .map(([id, name]) => ({
            name,
            on: nview === id,
            bg: nview === id ? '#ffffff' : 'transparent',
            fw: nview === id ? 650 : 500,
            pick: () => {
              S.netView = id;
              this.setState({});
            },
          })),
        vlView: nview === 'vlan',
        vmView: nview === 'vms',
        flowView: nview === 'flows' && vpcFlowsShown(),
        pgView: nview === 'pgs' && S.role === 'Admin',
        pgBox: nview === 'pgs' && S.role === 'Admin' ? h(PortGroupsView, { key: 'pgs', call }) : null,
        vsum:
          nOf(groups.filter((g) => g.vlan).length, 'VLAN', 'VLANs') +
          ', ' +
          nOf(subs.length, 'subnet', 'subnets') +
          (only.length ? ', ' + nOf(only.length, 'VLAN', 'VLANs') + ' without addresses' : ''),
        openAll: () => setOpen(groups.map((g) => g.key)),
        closeAll: () => setOpen([]),
        vlans: groups.map((g) => {
          const o = isOpen(g.key);
          return {
            ...g,
            open: o,
            rot: o ? 'rotate(90deg)' : 'none',
            bg: o ? '#eef2ff' : '#ffffff',
            toggle: () => setOpen(o ? (S.netVlOpen || groups.filter((x) => isOpen(x.key)).map((x) => x.key)).filter((k) => k !== g.key) : (S.netVlOpen || []).concat(g.key)),
            rows: g.rows.map((r) => (r.sub ? subnetRow(r.sub, (k) => this.open(k)) : vlanOnlyRow(r.only))),
          };
        }),
        pr: this.fromPrism(),
        vm: nview === 'vms' ? this.vmView() : {},
        flows: nview === 'flows' && vpcFlowsShown() ? this.flowView() : {},
        hasHits: hits.length > 0,
        hits: hits.slice(0, 100),
        moreHits: hits.length > 100 ? 'The first 100 of ' + hits.length.toLocaleString('en') + ' addresses. Type more of the name to see the others.' : '',
        nothing: !subs.length && !hits.length && !only.length,
      };
    }
    const right = rightOn(x),
      manage = right === 'manage',
      { c, at } = scan(x),
      k = usage(x),
      ip = S.netIp,
      f = s.f;
    const start = c.lo + s.blk * 256,
      cells = [];
    for (let n = start; n <= Math.min(start + 255, c.hi); n++) {
      const st = at(n),
        col = COL[st.t],
        a = n2ip(n);
      cells.push({
        bg: col[0],
        bd: col[1],
        ol: a === ip ? '3px solid #ff9d3c' : 'none',
        label:
          a +
          ', ' +
          (st.i
            ? recName(st.i) + (st.t === 'mine' ? ', yours' : ', ' + short(st.i.owner))
            : st.why || (st.t === 'ipam' ? 'IPAM for ' + ((elOf(st.r.el) || {}).name || 'a cluster') : COL[st.t][2].toLowerCase())),
        pick: () => this.pick(x, a),
      });
    }
    const blocks = [];
    for (let b = 0; b * 256 < c.size; b++) blocks.push({ id: String(b), name: n2ip(c.lo + b * 256) + ' to ' + n2ip(Math.min(c.lo + b * 256 + 255, c.hi)) });
    const nexts = [];
    for (let n = c.lo; n <= c.hi && nexts.length < 20; n++) if (at(n).t === 'free') nexts.push(n2ip(n));
    const recs = x.ips.slice().sort((a, b) => ip2n(a.ip) - ip2n(b.ip)),
      list = s.view === 'free' ? nexts.map((a) => ({ ip: a })) : recs.filter((i) => s.view === 'used' || i.owner === me());
    const st = ip ? at(ip2n(ip)) : null,
      t = st && st.t,
      exists = !!(st && st.i),
      canEdit = exists && (t === 'mine' || manage),
      canTake = t === 'free' || t === 'seen' || (manage && (t === 'reserved' || (t === 'sys' && st.why === 'Gateway')));
    const form = !!f && (canEdit || canTake),
      fq = f ? f.fqdn.trim().toLowerCase() : '',
      ho = f ? f.host.trim().toLowerCase() : '',
      fqErr = fq && !isFqdn(fq) ? 'Enter the full name, such as web01.myhomelab.local.' : '',
      hoErr = ho && (!isName(ho) || ho.includes('.')) ? 'Use letters, digits and hyphens only.' : '';
    const other = fq && x.ips.find((i) => i.fqdn === fq && i.ip !== ip),
      up = (o) => this.setState({ f: { ...f, ...o }, rel: false }),
      at_ = '/api/subnets/' + x.id + '/ips';
    const say = {
      seen: st && st.s ? 'In use: ' + foundText(st.s) + '. Nobody took it in ' + S.app + ' yet: taking it records it.' : '',
      free: 'Free',
      mine: 'Yours',
      sys: st && st.why,
      dhcp: 'Given out by DHCP. It cannot be taken.',
      ipam: st && st.r ? 'Handled by IPAM for ' + ((elOf(st.r.el) || {}).name || 'a cluster') + '. It cannot be taken.' : '',
      reserved: st && st.r ? 'Reserved' + (st.r.note ? ' for ' + st.r.note.toLowerCase() : '') + (manage ? '. You can still use it because you manage this subnet.' : '. It cannot be taken.') : '',
      taken: st && st.i ? (manage ? 'Taken by ' + short(st.i.owner) : 'Taken by ' + short(st.i.owner) + '. Only they or an admin can change it.') : '',
    };
    // the scan of this subnet
    const admin = S.role === 'Admin',
      sv = x.scan,
      job = s.job,
      fams = S.scanFamilies || [];
    const answered = (sv ? sv.results : []).map((r) => {
      const rr = rrCluster(r.ip, r.name),
        i = x.ips.find((v) => v.ip === r.ip),
        srv = S.servers.find((v) => v.ip.split(/[\s,;]+/).includes(r.ip) || (!rr && r.name && v.f === r.name));
      const known = srv ? srv.f : i ? i.fqdn || '' : '',
        same = !!r.name && (r.name === known || !!rr);
      // the DNS has no name, or another name than the one IT Factory knows; the cluster FQDN on a CVM is a round-robin, not a disagreement
      const dnsNote = rr
        ? 'The DNS says ' + r.name + ': the cluster FQDN of ' + rr.name + ', a DNS round-robin on its CVMs'
        : !r.name && known
          ? 'No reverse DNS (PTR) record for this address'
          : r.name && known && !same
            ? 'The DNS says ' + r.name
            : '';
      return {
        n: ip2n(r.ip),
        ip: r.ip,
        name: (rr && known) || r.name || known || 'No DNS name',
        dnsNote,
        found: foundText(r),
        inSb: i ? 'Taken by ' + (i.owner === me() ? 'you' : short(i.owner)) : srv ? 'Server ' + srv.f + ', ' + srv.env : 'Not known',
        color: i || srv ? '#07452f' : '#6b4100',
        can: !i && !srv && admin,
        label: 'Add to Environments',
        al: 'Add ' + r.ip + (r.name ? ', ' + r.name + ',' : '') + ' to Environments',
        note: !(i || srv) ? '' : rr ? 'Matches: cluster FQDN, DNS round-robin' : same || !known ? 'Matches' : r.name ? 'Check the DNS' : 'Matches by IP',
        go: () =>
          readOnly()
            ? roToast()
            : this.setState({
                as: {
                  ip: r.ip,
                  f: r.name || '',
                  noDns: !r.name,
                  env: (x.envs || []).find((e) => S.envNames.includes(e)) || S.envNames[0],
                  cats: uniq(fams.filter((f) => r.ports.some((p) => f.ports.includes(p))).map((f) => f.name)),
                  take: true,
                  found: foundText(r),
                },
              }),
      };
    });
    const silent = sv
      ? x.ips
          .filter((i) => !sv.results.some((r) => r.ip === i.ip))
          .map((i) => ({
            n: ip2n(i.ip),
            ip: i.ip,
            name: recName(i) || '',
            found: 'Nothing answered',
            inSb: 'Taken by ' + (i.owner === me() ? 'you' : short(i.owner)),
            color: '#9b1219',
            can: false,
            note: 'Check it',
          }))
      : [];
    const all_ = answered.concat(silent).sort((a, b) => a.n - b.n),
      running = !!(job && job.running),
      on = fams.filter((f) => !s.scOff[f.name]);
    const mk = this.makeCluster(x, all_),
      results = mk.on ? all_.filter(mk.inQ).map((r) => ({ ...r, ...mk.row(r) })) : all_;
    const sc = {
      canScan: manage,
      editPorts: manage && admin,
      showPorts: manage && !admin,
      ping: s.scPing,
      onPing: () => this.setState({ scPing: !s.scPing }),
      running,
      label: running ? 'Scanning' : 'Scan now',
      cant: running || (!s.scPing && !on.length),
      last: running
        ? 'Scanning…'
        : sv
          ? 'Last scan ' +
            moment_(sv.at) +
            ' by ' +
            sv.by +
            ', in ' +
            sv.secs +
            ' s: ' +
            sv.results.length +
            ' answered, ' +
            (sv.total - sv.results.length) +
            ' silent. A silent address may be behind a firewall.'
          : 'Never scanned. A scan pings every address and tries the usual ports, to find what is already in use.',
      families: fams.map((f, n) => ({
        fid: 'scf-' + n,
        name: f.name,
        on: !s.scOff[f.name],
        flip: () => this.setState({ scOff: { ...s.scOff, [f.name]: !s.scOff[f.name] } }),
        ports: h(Values, {
          id: 'scp-' + n,
          one: 'Port of ' + f.name,
          many: 'Ports of ' + f.name,
          add: 'Add a port to ' + f.name,
          list: s.scPorts[f.name] || f.ports.map(String),
          onList: (l) => this.setState({ scPorts: { ...s.scPorts, [f.name]: l } }),
          clean: (x) => x.replace(/\D/g, '').slice(0, 5),
          most: 60,
          width: 84,
          small: true,
          look: 'user',
          wrong: (x) => (+x >= 1 && +x <= 65535 ? '' : x + ' is not a port.'),
        }),
        names: f.ports.map(portName).join(' · '),
      })),
      samePorts: !Object.keys(s.scPorts).length,
      savePorts: async () => {
        if (await act('PUT', '/api/scan-families', { families: fams.map((f) => ({ name: f.name, ports: s.scPorts[f.name] ? s.scPorts[f.name].map(Number) : f.ports })) }, 'Ports saved'))
          this.setState({ scPorts: {}, mk: null });
      },
      go: async () => {
        if (readOnly()) return roToast();
        try {
          await call('POST', '/api/subnets/' + x.id + '/scan', { ping: s.scPing, families: on.map((f) => f.name) });
          toast('Scan started');
          this.watchScan(x.id, false);
        } catch (e) {
          toast(e.message);
        }
      },
      pct: job && job.total ? Math.round((job.done / job.total) * 100) + '%' : '0%',
      progress: job ? job.done + ' of ' + job.total + ' addresses' : '',
      noPing: !!(sv && sv.noPing),
      hasResults: results.length > 0,
      results,
      empty: sv && !results.length ? 'Nothing answered in the last scan.' : '',
    };
    return {
      as: this.addServer(x),
      mk,
      sc,
      listing: false,
      detail: true,
      name: x.name,
      cidr: x.cidr,
      manage,
      rights: manage ? (S.role === 'Admin' ? 'As an admin, you can change every address.' : 'You manage this whole subnet.') : 'You can take free addresses and change your own.',
      back: () => {
        S.netOpen = null;
        S.netIp = '';
        this.setState({ f: null });
      },
      edit: () => {
        S.netEdit = x.id;
      },
      editHref: S.role === 'Admin' ? '#SubnetEdit' : '#MySubnet',
      bigNet: c.size > 256,
      blk: String(s.blk),
      onBlk: (e) => this.setState({ blk: Number(e.target.value) }),
      blocks,
      cells,
      legend: ['mine', 'taken', 'seen', 'free', 'reserved', 'dhcp', 'ipam', 'sys'].filter((y) => k[y]).map((y) => ({ bg: COL[y][0], bd: COL[y][1], t: COL[y][2] + ', ' + k[y] })),
      views: [
        ['used', 'Taken'],
        ['mine', 'Yours'],
        ['free', 'Free'],
      ].map(([id, name]) => ({ name, on: s.view === id, bg: s.view === id ? '#ffffff' : 'transparent', fw: s.view === id ? 600 : 500, pick: () => this.setState({ view: id }) })),
      rows: list.map((i) => ({
        ip: i.ip,
        name: i.host ? recName(i) : i.fqdn || (i.fn ? 'No name' : ''),
        fn: i.fn || '',
        owner: i.owner ? (i.owner === me() ? 'You' : short(i.owner)) : /^VM, from /.test(i.fn || '') ? 'Prism Central' : 'Free',
        // 2.2: an address recorded from Prism Central opens the page of its VM; closing it comes back here
        vm: /^VM, from /.test(i.fn || ''),
        vmAria: 'Open the page of the VM ' + (i.host || i.ip),
        openVm: async () => {
          const r = await call('GET', '/api/vms/find?q=' + encodeURIComponent(i.ip)).catch(() => ({ vms: [] })),
            v = r.vms.find((x) => x.ips.includes(i.ip)) || r.vms.find((x) => x.n === i.host);
          if (v) set({ over: { k: 'vm', cl: v.cl, id: v.id } });
          else toast('This VM is not in the last reading of its Prism Central any more.');
        },
        on: i.ip === ip,
        bg: i.ip === ip ? '#e3e9ff' : '#ffffff',
        pick: () => this.pick(x, i.ip),
      })),
      hasRows: list.length > 0,
      noRows: list.length === 0,
      emptyText: s.view === 'mine' ? 'You have no address here yet.' : s.view === 'free' ? 'This subnet is full.' : 'No address is taken yet.',
      typed: s.typed,
      onTyped: (e) => {
        const v = e.target.value.trim();
        if (isV4(v) && ip2n(v) >= c.lo && ip2n(v) <= c.hi) this.pick(x, v);
        else {
          S.netIp = '';
          this.setState({ typed: v, f: null });
        }
      },
      typedErr: s.typed && !ip ? (isV4(s.typed) ? 'This address is not in ' + x.cidr + '.' : s.typed.split('.').length === 4 && !/\.$/.test(s.typed) ? 'Not an IP address.' : '') : '',
      nextFree: () => (nexts.length ? this.pick(x, nexts[0]) : toast('This subnet is full')),
      picked: !!ip,
      ip,
      state: t ? say[t] + (other && form ? ' This FQDN is also on ' + other.ip + '.' : '') : '',
      form,
      exists: canEdit,
      fqdn: f ? f.fqdn : '',
      host: f ? f.host : '',
      fn: f ? f.fn : '',
      owner: f ? f.owner : '',
      people: persons(f && f.owner),
      pickOwner: S.role === 'Admin',
      onFq: (e) => up({ fqdn: e.target.value, ...(f.touched ? {} : { host: e.target.value.trim().split('.')[0] }) }),
      onHo: (e) => up({ host: e.target.value, touched: true }),
      onFn: (e) => up({ fn: e.target.value.slice(0, 60) }),
      onOw: (e) => up({ owner: e.target.value }),
      fqErr,
      hoErr,
      isHost: !(f && f.net),
      isNet: !!(f && f.net),
      pickHost: () => up({ net: false }),
      pickNet: () => up({ net: true, fn: f.fn.trim() ? f.fn : NET_KINDS[0] }),
      netKind: f && NET_KINDS.includes(f.fn) ? f.fn : '',
      netKinds: [{ v: '', t: 'Choose, or write the function below' }].concat(NET_KINDS.map((k) => ({ v: k, t: k }))),
      onNetKind: (e) => e.target.value && up({ fn: e.target.value }),
      nameOpt: f && f.net ? ' (optional)' : '',
      fnHelp: f && f.net ? 'Such as Gateway VRRP vlan 175, or Switch administration sw-leaf-a.' : 'What it does, such as web server or database.',
      cantSave: !!fqErr || !!hoErr || (!fq && !ho && !(f && f.net)) || !(f && f.fn.trim()),
      saveLabel: exists ? 'Save changes' : 'Take this address',
      save: async () => {
        if (readOnly()) return roToast();
        const host = ho || fq.split('.')[0],
          r = await act(
            'PUT',
            at_,
            { ip, fqdn: fq, host, fn: f.fn.trim(), owner: S.role === 'Admin' ? f.owner : '', was: exists, net: !!f.net },
            exists ? 'Changes saved' : ip + ' is now taken by ' + (f.owner === me() ? 'you' : short(f.owner)),
          );
        if (r) this.setState({ f: { ...f, host, touched: true } });
        else load();
      },
      relLabel: s.rel ? 'Click again to release' : 'Release',
      release: () => {
        if (readOnly()) return roToast();
        if (!s.rel) return this.setState({ rel: true });
        act('DELETE', at_ + '/' + ip, undefined, ip + ' is free again').then((r) => {
          if (r) this.setState({ rel: false, f: { fqdn: '', host: '', fn: '', owner: me(), touched: false, net: false } });
        });
      },
      facts: exists && !canEdit,
      factList: exists
        ? [
            ['FQDN', st.i.fqdn],
            ['Hostname', st.i.host],
            ['Function', st.i.fn],
          ]
            .filter((y) => y[1])
            .map(([a, v]) => ({ t: a, v }))
        : [],
      about: [
        ['Gateway', x.gw],
        ['VLAN', x.vlan],
        ['Environments', (x.envs || []).join(', ')],
        ['For', whoText(x)],
        [
          'Used on',
          x.els
            .map(elOf)
            .filter(Boolean)
            .map((e) => e.name + ', ' + e.kind)
            .join('\n'),
        ],
        [
          'Ranges',
          x.ranges
            .map((r) => RNAME[r.type] + (r.type === 'ipam' ? ' for ' + ((elOf(r.el) || {}).name || 'a cluster') : r.note ? ', ' + r.note.toLowerCase() : '') + '\n' + r.from + ' to ' + r.to)
            .join('\n\n'),
        ],
      ]
        .filter((y) => y[1])
        .map(([a, v]) => ({ t: a, v })),
    };
  }
}
// ---------- scans of every subnet, now or by themselves every few hours
const AUTO0 = { on: false, every: 6, at: '02', which: 'all', ids: [], report: true, last: '', next: '' };
const AUTO = () => S.autoscan || AUTO0;
const scannable = (x) => cidrOf(x.cidr) && cidrOf(x.cidr).size <= 1024;
const whenText = (d) =>
  (d.toDateString() === new Date().toDateString() ? 'today ' : 'on ' + dateText(d.getTime()) + ' ') + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
let ALL = null; // "Scan all": the subnets queued on the server and their progress
async function scanAll() {
  let d;
  try {
    d = await call('POST', '/api/scans');
  } catch (e) {
    return toast(e.message);
  }
  ALL = { ids: d.ids, jobs: {} };
  set({});
  toast('Scan of ' + nOf(d.ids.length, 'subnet', 'subnets') + ' started');
  const tm = setInterval(async () => {
    try {
      ALL.jobs = (await call('GET', '/api/scans')).jobs;
    } catch (e) {
      clearInterval(tm);
      ALL = null;
      return set({});
    }
    if (ALL.ids.some((i) => ALL.jobs[i] && ALL.jobs[i].running)) return set({});
    clearInterval(tm);
    const f = ALL.ids.reduce((n, i) => n + ((ALL.jobs[i] || {}).found || 0), 0),
      n = ALL.ids.length;
    ALL = null;
    await load();
    toast(nOf(n, 'subnet', 'subnets') + ' scanned: ' + nOf(f, 'address answers', 'addresses answer'));
  }, 1000);
}
class NetAdmin extends Base {
  state = { a: null, q: '', on: {}, idle: [], onlyIdle: false };
  componentDidMount() {
    super.componentDidMount && super.componentDidMount();
    // 2.5d: what nothing uses is marked, from the last readings
    call('GET', '/api/itops/unused')
      .then((d) => this.setState({ idle: d.nets }))
      .catch(() => null);
  }
  renderVals() {
    const s = this.state,
      a = s.a || AUTO(),
      up = (o) => this.setState({ a: { ...a, ...o } }),
      ok = S.subnets.filter(scannable),
      big = S.subnets.filter((x) => !scannable(x));
    const busy = !!ALL,
      js = busy ? ALL.ids.map((i) => ALL.jobs[i]).filter(Boolean) : [],
      done = js.filter((j) => !j.running).length,
      cur = busy ? S.subnets.find((k) => ALL.jobs[k.id] && ALL.jobs[k.id].running) : null;
    const pct = busy ? Math.round((js.reduce((n, j) => n + (j.total ? j.done / j.total : 1), 0) / ALL.ids.length) * 100) : 0;
    const chosen = a.which === 'all' ? ok : ok.filter((x) => a.ids.includes(x.id)),
      every = Math.max(1, Math.min(168, +a.every || 0));
    const err = a.on && !(+a.every >= 1 && +a.every <= 168) ? 'Every: a number of hours from 1 to 168.' : a.on && !chosen.length ? 'Tick at least one subnet.' : '';
    const next = (() => {
      const d = new Date();
      d.setMinutes(0, 0, 0);
      const base = new Date(d);
      base.setHours(+a.at);
      while (base > d) base.setTime(base.getTime() - every * 36e5);
      while (base <= new Date()) base.setTime(base.getTime() + every * 36e5);
      return base;
    })();
    const keys = ['on', 'every', 'at', 'which', 'ids', 'report'],
      pick = (o) => JSON.stringify(keys.map((k) => (k === 'every' ? String(o[k]) : o[k]))),
      changed = pick(a) !== pick(AUTO());
    const nFree = S.subnets.filter((x) => x.free).length;
    const w = s.q.trim().toLowerCase(),
      shown = S.subnets.filter((x) => (!s.onlyIdle || s.idle.includes(x.id)) && (!w || [x.name, x.cidr, 'vlan ' + x.vlan, x.gw].join(' ').toLowerCase().includes(w))),
      ticked = S.subnets.filter((x) => s.on[x.id]);
    return {
      // 2.5d (Jerem, 18 December 19:32): tick one or more, Delete, and choose where: IT Factory, and each cluster of each Prism Central
      any: S.subnets.length > 0,
      q: s.q,
      onQ: (e) => this.setState({ q: e.target.value }),
      idleN: S.subnets.filter((x) => s.idle.includes(x.id)).length,
      onlyIdle: s.onlyIdle,
      onIdle: () => this.setState({ onlyIdle: !s.onlyIdle }),
      nothing: S.subnets.length > 0 && !shown.length,
      every_: shown.length > 0 && shown.every((x) => s.on[x.id]),
      tickAll: (e) => this.setState({ on: { ...s.on, ...Object.fromEntries(shown.map((x) => [x.id, e.target.checked])) } }),
      noTick: !ticked.length,
      delWord: ticked.length > 1 ? 'Delete ' + ticked.length + ' subnets' : 'Delete',
      remove: () => {
        location.hash = 'Operations/nets/' + ticked.map((x) => x.id).join(',');
      },
      freeCount: nFree ? ' (' + nFree + ')' : '',
      add: () => {
        S.netEdit = null;
      },
      none: S.subnets.length === 0,
      rows: shown.map((x) => {
        const j = busy && ALL.jobs[x.id];
        return {
          ...x,
          ...freeInfo(x),
          on: !!s.on[x.id],
          tick: () => this.setState({ on: { ...s.on, [x.id]: !s.on[x.id] } }),
          tl: 'Tick ' + x.name,
          vl: x.vlan ? 'VLAN ' + x.vlan : '',
          idle: s.idle.includes(x.id),
          used: usedText(x),
          who: whoText(x) + (x.who !== 'all' && x.right === 'manage' ? ', full control' : ''),
          el: 'Edit ' + x.name,
          ol: 'Addresses in ' + x.name,
          edit: () => {
            S.netEdit = x.id;
          },
          open: () => {
            S.netOpen = x.id;
            S.netIp = '';
          },
          scanned:
            j && j.running
              ? 'Scanning, ' + Math.round((j.done / Math.max(1, j.total)) * 100) + '%'
              : !scannable(x)
                ? 'Too large to scan'
                : x.scan
                  ? 'Scanned ' + agoText(x.scan.at).toLowerCase() + (x.scan.by === 'Automatic scan' ? ', automatically' : '')
                  : 'Never scanned',
        };
      }),
      scanAll: () => (readOnly() ? roToast() : ok.length ? scanAll() : toast('No subnet to scan')),
      scanBusy: busy,
      scanAllLabel: busy ? 'Scanning…' : 'Scan all the subnets now',
      scanState: busy
        ? nOf(done, 'subnet', 'subnets') + ' of ' + ALL.ids.length + ' done' + (cur ? ', now ' + cur.name + ' ' + cur.cidr : '') + '. You can leave this page: the scan goes on.'
        : nOf(ok.length, 'subnet', 'subnets') + ' can be scanned, one after another. Each takes from a few seconds to a few minutes.',
      scanPct: pct + '%',
      tooBig: big.length ? 'Not scanned, larger than /22: ' + big.map((x) => x.name + ' ' + x.cidr).join(', ') + '.' : '',
      autoOn: a.on,
      onAuto: () => up({ on: !a.on }),
      every: String(a.every),
      onEvery: (e) => up({ every: e.target.value.replace(/\D/g, '').slice(0, 3) }),
      at: a.at,
      onAt: (e) => up({ at: e.target.value }),
      atOpts: Array.from({ length: 24 }, (_, h) => ({ v: String(h).padStart(2, '0'), t: String(h).padStart(2, '0') + ':00' })),
      whichAll: a.which === 'all',
      whichSome: a.which === 'some',
      onAll: () => up({ which: 'all' }),
      onSome: () => up({ which: 'some' }),
      picks: S.subnets.map((x) => ({
        id: 'na-s-' + x.id,
        name: x.name,
        cidr: x.cidr + (scannable(x) ? '' : ', too large'),
        on: a.ids.includes(x.id) && scannable(x),
        off: !scannable(x),
        toggle: () => up({ ids: a.ids.includes(x.id) ? a.ids.filter((i) => i !== x.id) : a.ids.concat(x.id) }),
      })),
      report: a.report,
      onReport: () => up({ report: !a.report }),
      nextText: err
        ? ''
        : 'Next automatic scan: ' +
          whenText(next) +
          ', ' +
          nOf(chosen.length, 'subnet', 'subnets') +
          ', then every ' +
          nOf(every, 'hour', 'hours') +
          '. Two scans of the same subnet never run at the same time.',
      autoErr: err,
      cantSaveAuto: !!err || !changed,
      saveAuto: async () => {
        if (readOnly()) return roToast();
        if (err) return;
        const r = await act(
          'PUT',
          '/api/autoscan',
          { on: a.on, every, at: a.at, which: a.which, ids: a.ids.filter((i) => ok.some((x) => x.id === i)), report: a.report },
          a.on ? 'Automatic scans saved: every ' + nOf(every, 'hour', 'hours') : 'Automatic scans turned off',
        );
        if (r) this.setState({ a: null });
      },
      lastAuto: AUTO().last ? 'Last automatic scan: ' + whenText(new Date(AUTO().last)) : AUTO().on ? 'No automatic scan yet.' : '',
    };
  }
}
class SubnetEdit extends Base {
  constructor(p) {
    super(p);
    const x = S.subnets.find((k) => k.id === S.netEdit),
      ok = x && rightOn(x) === 'manage';
    this.adm = p.page === 'SubnetEdit';
    this.old = ok ? x : null;
    if (!ok && !this.adm) setTimeout(() => go('Network'));
    allGroups();
    this.state = {
      scanNow: true,
      add: null,
      aq: '',
      ekind: 'VMware cluster',
      busy: false,
      d: this.old
        ? { ...x, ranges: x.ranges.map((r) => ({ ...r })) }
        : { name: '', cidr: '', gw: '', vlan: '', who: 'all', groups: [], user: '', right: 'take', envs: [], els: [], ranges: [], ips: [] },
    };
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      c = cidrOf(d.cidr),
      up = (o) => this.setState((z) => ({ d: { ...z.d, ...o } })),
      num = (e) => e.target.value.replace(/\D/g, '').slice(0, 4);
    const inside = (n) => c && n >= c.lo && n <= c.hi,
      outIps = c ? d.ips.filter((i) => !inside(ip2n(i.ip))).length : 0,
      lap = c && S.subnets.find((x) => (!this.old || x.id !== this.old.id) && cidrOf(x.cidr).lo <= c.hi && cidrOf(x.cidr).hi >= c.lo);
    const cidrErr = !d.cidr.trim()
      ? ''
      : !c
        ? 'Enter a CIDR from /16 to /30, such as 192.168.10.0/24.'
        : !c.ok
          ? 'This subnet starts at ' + c.text + '.'
          : outIps
            ? outIps + (outIps === 1 ? ' taken address' : ' taken addresses') + ' would be outside this subnet. Release ' + (outIps === 1 ? 'it' : 'them') + ' first.'
            : '';
    const gwErr =
      d.gw.trim() && c && (!isV4(d.gw.trim()) || !inside(ip2n(d.gw.trim())) || [c.lo, c.hi].includes(ip2n(d.gw.trim())))
        ? 'The gateway must be an address inside the subnet.'
        : d.vlan && (+d.vlan < 1 || +d.vlan > 4094)
          ? 'The VLAN must be from 1 to 4094.'
          : '';
    const whoErr =
      d.who === 'group' && !d.groups.length
        ? this.old && this.old.who === 'group' && !this.old.groups.length
          ? '' // 2.5a: created in IT operations for the admins only
          : 'Add at least one group.'
        : d.who === 'user' && !/^[^@\s]+@[^@\s]+$/.test(d.user.trim())
          ? 'Enter the person, such as claire.martin@myhomelab.local.'
          : '';
    const span = (r) => (isV4(r.from.trim()) && isV4(r.to.trim()) ? [ip2n(r.from.trim()), ip2n(r.to.trim())] : null);
    const rErr = (r, i) => {
      const p = span(r);
      if (!r.from.trim() || !r.to.trim()) return '';
      if (!p) return 'Enter two IP addresses.';
      if (!c) return 'Enter the CIDR of the subnet first.';
      if (p[0] > p[1]) return 'The first address must come before the last.';
      if (!inside(p[0]) || !inside(p[1])) return 'This range is not inside ' + c.text + '.';
      const o = d.ranges.findIndex((z, j) => j !== i && span(z) && span(z)[0] <= p[1] && span(z)[1] >= p[0]);
      return o >= 0 ? 'This range overlaps ' + RNAME[d.ranges[o].type] + ' ' + d.ranges[o].from + ' to ' + d.ranges[o].to + '.' : '';
    };
    const todo = (r) => !r.from.trim() || !r.to.trim() || (r.type === 'ipam' && !d.els.includes(r.el)),
      setR = (i, o) => up({ ranges: d.ranges.map((r, j) => (j === i ? { ...r, ...o } : r)) }),
      addR = (type) => () => up({ ranges: d.ranges.concat({ id: 'r' + Date.now(), type, from: '', to: '', note: '', el: '' }) });
    const addEl = (id) => up({ els: uniq(d.els.concat(id)) }),
      allG = groupOpts();
    const done = () => {
      if (this.adm) go('NetAdmin');
      else {
        S.netOpen = this.old.id;
        go('Network');
      }
    };
    return {
      adm: this.adm,
      title: this.old ? (this.adm ? 'Edit ' : '') + this.old.name : 'New subnet',
      subtitle: this.adm ? '' : this.old ? this.old.cidr + '. An admin sets its size and who can use it.' : '',
      name: d.name,
      onName: (e) => up({ name: e.target.value.slice(0, 40) }),
      cidr: d.cidr,
      onCidr: (e) => up({ cidr: e.target.value }),
      cidrErr,
      cidrWarn: !cidrErr && lap ? 'Overlaps ' + lap.name + ', ' + lap.cidr + '. Save only if the two networks are separate.' : '',
      gw: d.gw,
      onGw: (e) => up({ gw: e.target.value }),
      vlan: d.vlan,
      onVlan: (e) => up({ vlan: num(e) }),
      gwErr,
      wAll: d.who === 'all',
      wGroup: d.who === 'group',
      wUser: d.who === 'user',
      wSome: d.who !== 'all',
      setAll: () => up({ who: 'all', right: 'take' }),
      setGroup: () => up({ who: 'group', right: 'take' }),
      setUser: () => up({ who: 'user', right: 'manage' }),
      whoErr,
      whoAdm: d.who === 'group' && !d.groups.length && !whoErr,
      groups: d.groups.map((g) => ({ name: gName(g), label: 'Remove group ' + gName(g), remove: () => up({ groups: d.groups.filter((z) => z !== g) }) })),
      cg: this.combo(
        'cg',
        allG.filter((g) => !d.groups.includes(g.id)),
        (id) => up({ groups: d.groups.concat(id) }),
      ),
      user: d.user,
      onUser: (e) => up({ user: e.target.value }),
      people: persons(),
      rTake: d.right === 'take',
      rManage: d.right === 'manage',
      setTake: () => up({ right: 'take' }),
      setManage: () => up({ right: 'manage' }),
      els: d.els
        .map(elOf)
        .filter(Boolean)
        .map((e) => ({ name: e.name + ', ' + e.kind, label: 'Remove ' + e.name, remove: () => up({ els: d.els.filter((z) => z !== e.id) }) })),
      senvs: (d.envs || []).map((name) => ({ name, label: 'Remove ' + name, remove: () => up({ envs: d.envs.filter((z) => z !== name) }) })),
      cen: this.combo('cen', S.envNames.filter((n) => !(d.envs || []).includes(n)).map(catOpt), (n) => up({ envs: (d.envs || []).concat(n) })),
      ekind: netKinds().includes(s.ekind) ? s.ekind : netKinds()[0],
      netKinds: netKinds(),
      onKind: (e) => this.setState({ ekind: e.target.value }),
      ce: this.combo(
        'ce',
        S.elements.filter((e) => !d.els.includes(e.id)).map((e) => ({ id: e.id, name: e.name, sub: e.kind })),
        addEl,
        this.adm &&
          (async (n) => {
            const r = await act('POST', '/api/elements', { name: n, kind: netKinds().includes(s.ekind) ? s.ekind : netKinds()[0] });
            if (r) addEl(r.id);
          }),
        '',
        'Add',
      ),
      ranges: d.ranges.map((r, i) => {
        const p = span(r),
          er = rErr(r, i),
          n = p && !er && r.type !== 'reserved' ? d.ips.filter((z) => ip2n(z.ip) >= p[0] && ip2n(z.ip) <= p[1]).length : 0;
        return {
          title: RNAME[r.type] + ' range',
          rl: 'Remove ' + RNAME[r.type] + ' range ' + (i + 1),
          fid: 'rf' + i,
          tid: 'rt' + i,
          cid: 'rc' + i,
          nid: 'rn' + i,
          from: r.from,
          to: r.to,
          note: r.note,
          el: d.els.includes(r.el) ? r.el : '',
          els: d.els.map(elOf).filter(Boolean),
          ipam: r.type === 'ipam',
          reserved: r.type === 'reserved',
          onFrom: (e) => setR(i, { from: e.target.value }),
          onTo: (e) => setR(i, { to: e.target.value }),
          onEl: (e) => setR(i, { el: e.target.value }),
          onNote: (e) => setR(i, { note: e.target.value }),
          remove: () => up({ ranges: d.ranges.filter((_, j) => j !== i) }),
          err: er,
          warn: n ? n + (n === 1 ? ' address' : ' addresses') + ' already taken in this range.' : r.type === 'ipam' && !d.els.length ? 'Add the cluster under “Used on” first.' : '',
        };
      }),
      addRes: addR('reserved'),
      addDhcp: addR('dhcp'),
      addIpam: addR('ipam'),
      cantSave: s.busy || !d.name.trim() || !c || !!cidrErr || !!gwErr || !!whoErr || d.ranges.some((r, i) => todo(r) || rErr(r, i)),
      save: async () => {
        if (readOnly()) return roToast();
        this.setState({ busy: true });
        const { name, gw, vlan, who, groups, user, right, envs, els } = d,
          r = await act(
            this.old ? 'PUT' : 'POST',
            '/api/subnets' + (this.old ? '/' + this.old.id : ''),
            {
              name: name.trim(),
              cidr: c.text,
              gw: gw.trim(),
              vlan,
              who,
              groups,
              user: user.trim(),
              right,
              envs: envs || [],
              els,
              ranges: d.ranges.map((z) => ({ type: z.type, from: z.from.trim(), to: z.to.trim(), note: z.note || '', el: z.el || '' })),
            },
            'Subnet saved',
          );
        if (!r) return this.setState({ busy: false });
        if (!this.old && s.scanNow && c.size <= 1024) {
          try {
            await call('POST', '/api/subnets/' + r.id + '/scan', { ping: true, families: (S.scanFamilies || []).map((f) => f.name) });
            S.netOpen = r.id;
            S.netIp = '';
            toast('Subnet saved. The scan has started.');
            go('Network');
            return;
          } catch (e) {
            toast(e.message);
          }
        }
        done();
      },
      cancel: done,
      isNew: !this.old,
      scanNow: s.scanNow,
      onScanNow: () => this.setState({ scanNow: !s.scanNow }),
      canDel: this.adm && !!this.old,
      delLabel: 'Delete subnet',
      del: () => {
        location.hash = 'Operations/nets/' + this.old.id; // 2.5d: what uses it, and where to delete it
      },
    };
  }
}
// ---------- import subnets from a CSV file. The page reads the file and shows each line; the server checks every line again.
const SAMPLE_CSV =
  'name,cidr,gateway,vlan,environments,clusters\nManagement,192.168.10.0/24,192.168.10.1,10,Production,ahv-mgmt|pve-lab\nKubernetes prod,10.20.4.0/22,10.20.4.1,24,Production,k8s-prod\nKubernetes dev,10.20.8.0/24,10.20.8.1,28,Staging|Lab,k8s-dev\nStorage,10.40.0.0/24,10.40.0.1,40,Production,ahv-prod\nBackup,10.50.0.0/24,10.50.0.1,50,Production,backup-cluster\nDMZ web,172.16.10.0/24,172.16.10.254,110,Production,\n';
const CSV_COLS = {
  name: ['name', 'subnet name'],
  cidr: ['cidr', 'subnet', 'network'],
  gw: ['gateway', 'gw'],
  vlan: ['vlan', 'vlan id'],
  envs: ['environments', 'environment', 'env'],
  els: ['clusters', 'cluster', 'used on'],
};
const ENVS = ['Production', 'Staging', 'Lab'];
// Reads quoted cells, commas or semicolons (whichever the first line uses more), and remembers the line of each row.
function parseCsv(text) {
  text = text.replace(/^\uFEFF/, ''); // a byte order mark at the start of a CSV file from Excel
  const first = text.split(/\r?\n/, 1)[0],
    sep = first.split(';').length > first.split(',').length ? ';' : ',';
  const rows = [];
  let cells = [],
    cell = '',
    q = false,
    line = 1,
    start = 1;
  const end = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) rows.push({ cells, line: start });
    cells = [];
    cell = '';
  };
  for (let i = 0; i < text.length; i++) {
    const ch = text.charAt(i);
    if (q) {
      if (ch === '"') {
        if (text.charAt(i + 1) === '"') {
          cell += '"';
          i++;
        } else q = false;
      } else {
        if (ch === '\n') line++;
        cell += ch;
      }
    } else if (ch === '"') q = true;
    else if (ch === sep) {
      cells.push(cell);
      cell = '';
    } else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && text.charAt(i + 1) === '\n') i++;
      end();
      line++;
      start = line;
    } else cell += ch;
  }
  if (cell || cells.length) end();
  return { sep, rows };
}
function checkCsv(parsed) {
  const names = parsed.rows[0].cells.map((h) => h.trim().toLowerCase()),
    at = {};
  Object.entries(CSV_COLS).forEach(([k, al]) => {
    const i = names.findIndex((n) => al.includes(n));
    if (i >= 0) at[k] = i;
  });
  if (at.cidr === undefined || at.name === undefined) return { err: 'The first line must name the columns, with at least name and cidr. Download the sample to see one.' };
  const extra = names.filter((n, i) => n && !Object.values(at).includes(i)),
    body = parsed.rows.slice(1),
    taken = [];
  const rows = body.slice(0, 500).map(({ cells, line }) => {
    const v = (key) => (at[key] === undefined ? '' : (cells[at[key]] || '').trim()),
      list = (key) =>
        uniq(
          v(key)
            .split('|')
            .map((x) => x.trim())
            .filter(Boolean),
        );
    const name = v('name').slice(0, 40),
      c = cidrOf(v('cidr')),
      gw = v('gw'),
      vlan = v('vlan'),
      els = list('els'),
      envs = uniq(list('envs').map((e) => ENVS.find((k) => k.toLowerCase() === e.toLowerCase()) || e));
    let err = !name
      ? 'The name is empty.'
      : !v('cidr')
        ? 'The cidr is empty.'
        : !c
          ? 'Not a CIDR from /16 to /30.'
          : !c.ok
            ? 'This subnet starts at ' + c.text + '.'
            : gw && (!isV4(gw) || ip2n(gw) <= c.lo || ip2n(gw) >= c.hi)
              ? 'The gateway is not an address inside the subnet.'
              : vlan && !(/^\d+$/.test(vlan) && +vlan >= 1 && +vlan <= 4094)
                ? 'The VLAN must be from 1 to 4094.'
                : '';
    const badEnv = envs.find((e) => !ENVS.includes(e)),
      long = els.find((e) => e.length > 80);
    if (!err && badEnv) err = 'Unknown environment ' + badEnv + '. Use Production, Staging or Lab.';
    else if (!err && long) err = 'The cluster name ' + long.slice(0, 20) + '… is longer than 80 characters.';
    const same = !err ? S.subnets.find((x) => x.cidr === c.text) : null,
      lap =
        !err && !same
          ? S.subnets.find((x) => {
              const o = cidrOf(x.cidr);
              return o.lo <= c.hi && o.hi >= c.lo;
            })
          : null,
      twice = !err ? taken.find((o) => o.lo <= c.hi && o.hi >= c.lo) : null;
    const dup = !err ? S.subnets.filter((x) => x.cidr === c.text).length : 0;
    if (dup > 1) err = dup + ' subnets in ' + S.app + ' have this CIDR. Change them by hand.';
    else if (lap) err = 'Overlaps ' + lap.name + ', ' + lap.cidr + '. Add it by hand if the two networks are separate.';
    else if (twice) err = 'Overlaps line ' + twice.line + ' of the file.';
    if (!err) taken.push({ lo: c.lo, hi: c.hi, line });
    return { line, name, cidr: v('cidr'), c, gw, vlan, envs, els, newEls: els.filter((n) => !S.elements.some((e) => e.name.toLowerCase() === n.toLowerCase())), err, same: err ? null : same };
  });
  return { rows, extra, more: Math.max(0, body.length - 500) };
}
class SubnetImport extends Base {
  state = { file: '', text: '', sep: ',', res: null, err: '', exist: 'skip', kind: 'AHV cluster', scan: true, busy: false };
  load(name, text) {
    if (text.length > 1048576) return this.setState({ file: '', text: '', res: null, err: 'This file is larger than 1 MB.' });
    const p = parseCsv(text);
    if (!p.rows.length) return this.setState({ file: name, text: '', res: null, err: 'This file is empty.' });
    const r = checkCsv(p);
    if (r.err) return this.setState({ file: name, text: '', res: null, err: r.err });
    if (!r.rows.length) return this.setState({ file: name, text: '', res: null, err: 'This file has no subnet under its first line.' });
    this.setState({ file: name, text, sep: p.sep, res: r, err: '' });
  }
  renderVals() {
    // checked again at each render, against what IT Factory holds now
    const s = this.state,
      res = s.text ? checkCsv(parseCsv(s.text)) : null,
      rows = res ? res.rows : [],
      good = rows.filter((r) => !r.err),
      nNew = good.filter((r) => !r.same).length,
      nSame = good.length - nNew,
      nUpd = s.exist === 'upd' ? nSame : 0,
      nErr = rows.length - good.length,
      total = nNew + nUpd;
    return {
      pick: async () => {
        const f = await pickFile('.csv,.txt');
        if (!f) return;
        if (f.size > 1048576) return this.setState({ file: '', text: '', res: null, err: 'This file is larger than 1 MB.' });
        this.load(f.name, await f.text());
      },
      useSample: () => this.load('it-factory-subnets-sample.csv', SAMPLE_CSV),
      getSample: () => download('it-factory-subnets-sample.csv', new Blob([SAMPLE_CSV], { type: 'text/csv' })),
      fileLine: res
        ? s.file +
          ': ' +
          rows.length +
          (rows.length === 1 ? ' line' : ' lines') +
          ', separated by ' +
          (s.sep === ';' ? 'semicolons' : 'commas') +
          '.' +
          (res.extra.length ? ' Ignored: ' + res.extra.join(', ') + '.' : '') +
          (res.more ? ' Only the first 500 lines are read.' : '')
        : '',
      fileErr: s.err ? (s.file ? s.file + ': ' : '') + s.err : '',
      hasRows: rows.length > 0,
      summary:
        [nNew + ' new', nSame ? nSame + ' already in ' + S.app : '', nErr ? nErr + (nErr === 1 ? ' with an error' : ' with errors') : ''].filter(Boolean).join(', ') +
        '.' +
        (nErr ? ' Lines with an error are not imported: fix them in the file and choose it again.' : ''),
      rows: rows.map((r) => ({
        line: r.line,
        name: r.name || 'No name',
        cidr: r.cidr || 'No cidr',
        gw: r.gw || 'No gateway',
        vlan: r.vlan ? 'VLAN ' + r.vlan : 'No VLAN',
        envs: r.envs.join(', ') || 'None',
        els: r.els.join(', ') || 'Nothing',
        newEls: !r.err && r.newEls.length ? 'Added to ' + S.app + ': ' + r.newEls.join(', ') : '',
        result: r.err ? 'Error' : r.same ? (s.exist === 'upd' ? 'Updated' : 'Left as it is') : 'New',
        color: r.err ? '#9b1219' : r.same ? '#6b4100' : '#07452f',
        why: r.err || (r.same ? 'Already in ' + S.app + ' as ' + r.same.name : ''),
      })),
      skip: s.exist === 'skip',
      upd: s.exist === 'upd',
      onSkip: () => this.setState({ exist: 'skip' }),
      onUpd: () => this.setState({ exist: 'upd' }),
      kind: netKinds().includes(s.kind) ? s.kind : netKinds()[0],
      netKinds: netKinds(),
      onKind: (e) => this.setState({ kind: e.target.value }),
      scan: s.scan,
      onScan: () => this.setState({ scan: !s.scan }),
      goLabel: s.busy ? 'Importing…' : total ? 'Import ' + total + (total === 1 ? ' subnet' : ' subnets') : 'Nothing to import',
      cant: !total || s.busy,
      cancel: () => go('NetAdmin'),
      go: async () => {
        if (readOnly()) return roToast();
        const send = good.filter((r) => !r.same || s.exist === 'upd');
        this.setState({ busy: true });
        const d = await act('POST', '/api/subnets/import', {
          lines: rows.map((r) => ({ line: r.line, name: r.name, cidr: r.cidr, gw: r.gw, vlan: r.vlan, envs: r.envs, els: r.els })),
          expect: send.map((r) => r.line),
          exist: s.exist,
          kind: netKinds().includes(s.kind) ? s.kind : netKinds()[0],
          scan: s.scan,
        });
        this.setState({ busy: false });
        if (!d) return;
        toast(
          d.added +
            (d.added === 1 ? ' subnet added' : ' subnets added') +
            (d.updated ? ', ' + d.updated + ' updated' : '') +
            (d.scans ? '. ' + (d.scans === 1 ? 'The scan has' : d.scans + ' scans have') + ' started, one after another.' : '.'),
        );
        go('NetAdmin');
      },
    };
  }
}
// ---------- dependency map
const compText = (c) => [c.name, c.kind, c.env, c.desc, ...c.fqdns, ...c.ips, ...tagsOf(c)].join(' ').toLowerCase();
const nameOf = (id) => (S.elements.find((e) => e.id === id) || {}).name;
const needText = (c) =>
  c.deps
    .filter((d) => d.id && nameOf(d.id))
    .map((d) => nameOf(d.id))
    .concat(c.deps.filter((d) => d.ids).map((d) => d.need + ' of ' + d.ids.map(nameOf).filter(Boolean).join(', ')))
    .join('; ');
const byName = (a, b) => a.name.localeCompare(b.name);
// The link itself goes to the page: changing the state here would change the link under the click.
const openComp = () => () => {};
// 2.5e: the words and the state of each component in the Management view and the Application view (GET /api/components/views, for admins), read
// again when a component changed or a source was read
const LOOK = { info: null };
const lookAgain = (page, give) => {
  if (S.role !== 'Admin') return;
  const read = (c) => ['prism', 'vc', 'ndb', 'nsx'].map((k) => ((c.meta || {})[k] || {}).at || '').join(),
    sig = S.elements.map((c) => [c.id, c.name, c.kind, c.env, c.team, c.part, c.deps.length, read(c)].join('|')).join('\n');
  if (sig === page.lookSig) return;
  page.lookSig = sig;
  call('GET', '/api/components/views').then(
    (info) => {
      LOOK.info = info;
      give(info);
    },
    () => {},
  );
};
const viewText = (c) => [compText(c), verText(c), teamName(c.team) || ''].join(' ').toLowerCase();
const spaceText = (n) => [n.name, n.as, n.a, n.b, n.team].join(' ').toLowerCase();
const mapAt = (at) => set({ wmNav: { at, back: [], fwd: [], ctx: {} }, mapView: 'world' });
const openSpace = (id, ns) => mapAt({ lv: 'k8s', id, view: 'ns', ns });
// what a click does in the tree; t: the colours of the page
const treeActs = (t) => ({
  admin: S.role === 'Admin',
  href: compHref,
  // a part says only the categories that its cluster does not have
  tags: (c) => {
    const whole = c.part ? tagsOf(elOf(c.part)) : [];
    return tagChips({ meta: { tags: tagsOf(c).filter((x) => !whole.includes(x)) } }, t);
  },
  openVm: (cl, id) => set({ over: { k: 'vm', cl, id } }),
  openNs: (id, ns) => {
    openSpace(id, ns);
    go('DepMap');
  },
  onMap: (x) => x.c && mapAt({ lv: 'focus', ref: 'c:' + x.c.id }),
});
// The Tree of the Dependency map: the same two views, for everyone, with the components this person may see
function MapTree({ list }) {
  const [side, setSide] = React.useState(kept('map.side', 'management')),
    [open, setOpen] = React.useState(kept('map.open2', null)),
    [info, setInfo] = React.useState(LOOK.info),
    page = React.useRef({});
  React.useEffect(() => lookAgain(page.current, setInfo));
  return h(TwoViews, {
    t: BLUE,
    list,
    info: S.role === 'Admin' ? info : null,
    tree: S.tree,
    view: side,
    setView: (v) => (keep('map.side', v), setSide(v)),
    q: S.mapQ,
    open,
    setOpen: (v) => (keep('map.open2', v), setOpen(v)),
    text: viewText,
    act: treeActs(BLUE),
  });
}
// 2.5e: the VMs of an NDB, in the order to start them (its page says the same)
const ndbOrder = (c) => {
  const x = LOOK.info && (LOOK.info.els[c.id] || {}).start;
  return x && x.length > 1 ? x.join(', then ') : '';
};
class DepMap extends Base {
  componentDidUpdate() {
    if (S.mapView === 'order') lookAgain(this, () => !this.gone && this.forceUpdate());
  }
  componentWillUnmount() {
    this.gone = true;
  }
  // 2.5a: what is a VM and what is a machine, for the start order (admins; GET /api/places/stands)
  componentDidMount() {
    if (S.role === 'Admin')
      call('GET', '/api/places/stands').then(
        (x) => set({ stands: x.rows || {} }),
        () => {},
      );
    this.componentDidUpdate();
  }
  renderVals() {
    const list = S.elements,
      links = linksOf(list),
      by = new Map(list.map((c) => [c.id, c])),
      name = (id) => by.get(id).name,
      view = S.mapView;
    // What is shown: the focus first, then the types picked, then the search only marks
    const f = S.focus && by.has(S.focus.id) ? S.focus : null,
      near = f ? around(links, f.id, f.lv === 'all' ? 0 : +f.lv) : null;
    const kinds = [...new Set(list.map((c) => c.kind))].sort((a, b) => (TYPES.indexOf(a) + 1 || 99) - (TYPES.indexOf(b) + 1 || 99) || a.localeCompare(b)),
      only = S.mapOnly.filter((k) => kinds.includes(k));
    // 2.0b: looking inside, step by step: a cluster, then its CVMs, then one CVM, its node, then the node's network attachment.
    // Each step is a component and the kind of what is shown under it: its parts and what it needs directly, of that kind.
    const partsAll = new Map();
    list.forEach((c) => {
      if (c.part && by.has(c.part) && c.part !== c.id) partsAll.set(c.part, (partsAll.get(c.part) || []).concat(c.id));
    });
    const under = (id) => {
      const out = new Map(),
        add = (x) => {
          const c = by.get(x);
          if (c && x !== id) out.set(c.kind, uniq((out.get(c.kind) || []).concat(x)));
        };
      (partsAll.get(id) || []).forEach(add);
      links.forEach((l) => l.a === id && !l.all && add(l.b));
      return out;
    };
    const drill = ((S.mapDrill && S.mapDrill.steps) || []).filter((st) => by.has(st.id)),
      last = drill[drill.length - 1],
      drillIds = drill.length ? new Set(drill.map((st) => st.id).concat((under(last.id).get(last.kind) || []).filter((x) => !drill.some((st) => st.id === x)))) : null;
    // 2.0d: switches shown with their fabric
    if (drillIds)
      [...drillIds].forEach((x) => {
        const c = by.get(x);
        if (c && c.kind === 'Switch' && c.part && isFabric(by.get(c.part))) drillIds.add(c.part);
      });
    const shown = drillIds ? list.filter((c) => drillIds.has(c.id)) : list.filter((c) => (!near || near.has(c.id)) && (!only.length || only.includes(c.kind) || (f && c.id === f.id))),
      ids = new Set(shown.map((c) => c.id)),
      part = shown.length < list.length;
    const q = S.mapQ.trim().toLowerCase(),
      found = shown.filter((c) => !q || compText(c).includes(q)),
      onQ = (e) => set({ mapQ: e.target.value });
    const loops = loopsOf(list, links),
      { steps, late } = startPlan(list, links, S.stands, startOrder),
      say = (x) =>
        x
          .map(name)
          .sort((a, b) => a.localeCompare(b))
          .join(', ');
    const pool = near ? list.filter((c) => near.has(c.id)) : list,
      count = (k) => pool.filter((c) => c.kind === k).length;
    const shared = f ? list.filter((c) => c.all && !near.has(c.id) && c.id !== f.id) : [],
      fc = f && by.get(f.id);
    const focus = (id) => go(mapHref(id.startsWith('fold:') ? id.slice(5) : id, f ? f.lv : '1'));
    // Folding: the nodes and CVMs of a cluster show as one box until it is unfolded. 2.0d: the switches of a fabric fold into
    // the fabric's own box, when the fabric is shown.
    const partsOf = new Map();
    list.forEach((c) => {
      if (c.part && by.has(c.part) && c.part !== c.id) partsOf.set(c.part, (partsOf.get(c.part) || []).concat(c.id));
    });
    const foldOf = new Map();
    partsOf.forEach((m, cl) => {
      if (S.unfold.includes(cl) || drillIds) return;
      const fab = isFabric(by.get(cl));
      if (fab && !ids.has(cl)) return;
      m.forEach((x) => foldOf.set(x, fab ? cl : 'fold:' + cl));
    });
    const folded = (x) => partsOf.has(x) && foldOf.get(partsOf.get(x)[0]) === x, // a fabric with its switches in its box
      disp = (x) => foldOf.get(x) || x,
      real = (x) => (x.startsWith('fold:') ? partsOf.get(x.slice(5)) : folded(x) ? [x].concat(partsOf.get(x)) : [x]);
    const plural = (k) => (/s$/i.test(k) ? k : /(x|ch|sh)$/i.test(k) ? k + 'es' : k + 's'),
      noteOf = (c) =>
        (c.deps || [])
          .filter((d) => d.ids && d.ids.length)
          .map((d) => Math.min(d.need, d.ids.length) + ' of ' + d.ids.length + (by.has(d.ids[0]) ? ' ' + plural(by.get(d.ids[0]).kind) : ''))
          .join(', ');
    const boxes = [];
    shown.forEach((c) => {
      const fid = foldOf.get(c.id);
      if (!fid && folded(c.id)) {
        const sw = partsOf.get(c.id).map((x) => by.get(x));
        return boxes.push({
          ...c,
          note: (((c.meta || {}).fabric || {}).mode || 'Fabric') + ': ' + sw.map((x) => x.name).join(', '),
          fqdns: c.fqdns.concat(sw.flatMap((x) => x.fqdns)),
          ips: c.ips.concat(sw.flatMap((x) => x.ips)),
        });
      }
      if (!fid) return boxes.push(noteOf(c) ? { ...c, note: noteOf(c) } : c);
      if (!fid.startsWith('fold:') || boxes.some((b) => b.id === fid)) return;
      const m = partsOf
          .get(c.part)
          .filter((x) => ids.has(x))
          .map((x) => by.get(x)),
        kinds = [...new Set(m.map((x) => x.kind))];
      boxes.push({
        restricted: false,
        all: '',
        deps: [],
        desc: '',
        id: fid,
        fold: c.part,
        many: true,
        name: by.get(c.part).name + ' nodes',
        kind: kinds.map((k) => m.filter((x) => x.kind === k).length + ' ' + plural(k).toLowerCase().replace('cvms', 'CVMs')).join(', '),
        env: by.get(c.part).env,
        fqdns: m.flatMap((x) => x.fqdns),
        ips: m.flatMap((x) => x.ips),
      });
    });
    const dl = new Map();
    links.forEach((l) => {
      const a = disp(l.a),
        b = disp(l.b);
      if (a === b || !ids.has(l.a) || !ids.has(l.b)) return;
      const key = a + ' ' + b,
        was = dl.get(key);
      if (!was || (was.k === 'limit' && l.k === 'stop')) dl.set(key, { a, b, k: l.k, all: l.all });
    });
    // 2.0b: with every type shown, a link is not drawn when its end is reached anyway through other links: the cluster to a
    // node (through its CVM), the cluster to a switch (through its nodes). They still count for what stops. "Show them" draws them.
    const drawn = new Map(dl),
      implied = [];
    if (!only.length && !S.mapEvery) {
      const out = new Map();
      drawn.forEach((l) => out.set(l.a, (out.get(l.a) || []).concat(l)));
      const reach = (from, to, skip) => {
        const seen = new Set([from]),
          todo = [from];
        while (todo.length) {
          const x = todo.pop();
          for (const l of out.get(x) || []) {
            if (l === skip || seen.has(l.b)) continue;
            if (l.b === to) return true;
            seen.add(l.b);
            todo.push(l.b);
          }
        }
        return false;
      };
      [...drawn.entries()].forEach(([key, l]) => {
        if (!reach(l.a, l.b, l)) return;
        drawn.delete(key);
        out.set(
          l.a,
          out.get(l.a).filter((x) => x !== l),
        );
        implied.push(l);
      });
    }
    const hiddenReal = hiddenNear(links, ids),
      hid = new Map();
    hiddenReal.forEach((n, x) => hid.set(disp(x), (hid.get(disp(x)) || 0) + n));
    const impactOf = (sels) => {
      const r = impact(links, sels.flatMap(real)),
        gone = (x) => r.stop.has(x) || sels.flatMap(real).includes(x),
        stop = new Set(),
        limit = new Set();
      boxes.forEach((b) => {
        const m = real(b.id);
        if (sels.includes(b.id)) return;
        if (m.every(gone)) stop.add(b.id);
        else if (m.some((x) => gone(x) || r.limit.has(x))) limit.add(b.id);
      });
      return { stop, limit, nStop: r.stop.size, nLimit: r.limit.size };
    };
    const selD = S.mapSel && ids.has(S.mapSel) ? disp(S.mapSel) : S.mapSel && S.mapSel.startsWith('fold:') && boxes.some((b) => b.id === S.mapSel) ? S.mapSel : null;
    const fold = (cl, open) => set({ unfold: open ? S.unfold.concat(cl) : S.unfold.filter((x) => x !== cl), mapSel: open ? S.mapSel : isFabric(by.get(cl)) ? cl : 'fold:' + cl, mapAlso: [] });
    // what to look at inside the selected one: View its CVMs (4), View its node, View its network attachment (2 switches)
    const words = (k) => {
        const p = plural(k);
        return /^[A-Z][a-z]/.test(p) ? p[0].toLowerCase() + p.slice(1) : p;
      },
      viewLabel = (c, k, n) =>
        ['net', 'shield'].includes(shapeOf(k)) && (c.net || []).length
          ? 'View its network attachment (' + n + ' ' + (n === 1 ? (/^[A-Z][a-z]/.test(k) ? k.toLowerCase() : k) : words(k)) + ')'
          : 'View its ' + (n === 1 ? (/^[A-Z][a-z]/.test(k) ? k.toLowerCase() : k) : words(k) + ' (' + n + ')'),
      inside = (id) => {
        const c = by.get(id);
        if (!c) return [];
        return [...under(id).entries()].map(([k, xs]) => [
          viewLabel(c, k, xs.length),
          () => {
            const at = drill.findIndex((st) => st.id === id),
              steps = (at >= 0 ? drill.slice(0, at) : drill.length && drillIds.has(id) ? drill : []).concat({ id, kind: k });
            set({ mapDrill: { steps }, mapSel: id, mapAlso: [] });
          },
        ]);
      };
    const actions = (id) => {
      const c = by.get(id),
        cl = id.startsWith('fold:') ? id.slice(5) : c && partsOf.has(id) ? id : c && c.part && partsOf.has(c.part) ? c.part : null;
      const more = id.startsWith('fold:') ? [] : inside(id);
      if (!cl || drillIds) return more;
      const open = S.unfold.includes(cl);
      return [[open ? 'Fold ' + by.get(cl).name : id.startsWith('fold:') ? 'Unfold' : 'Unfold ' + by.get(cl).name, () => fold(cl, !open)]].concat(more);
    };
    // the network attachment of the last one looked at: each vswitch, its bond mode, each card on its switch and port
    const lastC = last && by.get(last.id),
      attach =
        lastC && ['net', 'shield'].includes(shapeOf(last.kind)) && (lastC.net || []).length
          ? lastC.net.map(
              (v) =>
                v.name +
                (v.mode ? ' · ' + v.mode : '') +
                ': ' +
                (v.nics.length
                  ? v.nics
                      .map((n) => {
                        const sw = by.get(n.sw),
                          fab = sw && sw.part && isFabric(by.get(sw.part)) ? ' (fabric ' + by.get(sw.part).name + ')' : '';
                        return n.nic + ' → ' + (sw ? sw.name : 'a switch') + (n.port ? ' ' + n.port : '') + fab;
                      })
                      .join('; ')
                  : 'no card on a known switch'),
            )
          : [];
    // 2.2: the three views
    const NEW = ['world', 'run', 'need', 'talk'],
      isNew = NEW.includes(view),
      center = (k) => ({
        center: S[k + 'Cen'],
        setCenter: (id, cur) => set({ [k + 'Cen']: id, [k + 'Hist']: S[k + 'Hist'].concat(cur || []).slice(-30) }),
        canBack: S[k + 'Hist'].length > 0,
        back: () => {
          const hs = S[k + 'Hist'].slice();
          set({ [k + 'Cen']: hs.pop(), [k + 'Hist']: hs });
        },
      });
    const openCl = (id) => set({ over: { k: 'cl', id, tab: 'ov' } }),
      openVm = (cl, id) => set({ over: { k: 'vm', cl, id } });
    return {
      views22: [
        ['world', 'The whole company'],
        ['run', 'Where it runs'],
        ['need', 'What it needs'],
        ['talk', 'VM traffic'],
        ['order', 'Start order'], // 2.5e: beside them, as in the validated picture
      ].map(([id, n]) => ({ name: n, on: view === id, bg: view === id ? '#ffffff' : 'transparent', fw: view === id ? 600 : 500, pick: () => set({ mapView: id }) })),
      oldView: !isNew,
      v22: isNew,
      view22: !isNew
        ? null
        : view === 'world'
          ? h(
              React.Fragment,
              null,
              h(WorldMap, {
                call,
                admin: S.role === 'Admin',
                nav: S.wmNav,
                setNav: (v) => set({ wmNav: v }),
                openVm: (ref) => {
                  const [, cl, ...id] = ref.split(':');
                  openVm(cl, id.join(':'));
                },
                openCl: (id) => set({ over: { k: 'cl', id, tab: 'vm' } }), // 2.5d: the VMs of a cluster, in a table
                openComp: (id) => go(compHref(id)),
              }),
              h(TwoCards),
            )
          : view === 'run'
            ? h(RunView, { list, subnets: S.subnets, openCl, openVm, findVm: (q) => call('GET', '/api/vms/find?q=' + encodeURIComponent(q)).catch(() => ({ vms: [], more: 0 })) })
            : view === 'need'
              ? h(NeedView, { list, openCl, ...center('need') })
              : h(TalkView, { load: () => call('GET', '/api/traffic'), openVm, openComp: (id) => go(compHref(id)), ...center('talk') }),
      add: () => {
        S.compEdit = null;
        S.compBack = 'DepMap';
      },
      q: S.mapQ,
      onQ,
      views: [
        ['levels', 'By levels'],
        ['map', 'Map'],
        ['tree', 'Tree'],
        ['list', 'List'],
      ].map(([id, n]) => ({ name: n, on: view === id, bg: view === id ? '#ffffff' : 'transparent', fw: view === id ? 600 : 500, pick: () => set({ mapView: id }) })),
      // 2.1: Nutanix Central, Prism Centrals by region, vCenters, clusters, others by type, fabrics; then a Prism Central, a cluster, a CVM
      vLevels: view === 'levels' && list.length > 0,
      levelsView:
        view === 'levels'
          ? h(LevelMap, {
              list,
              view: S.mapLv || { v: 'all' },
              setView: (v) => set({ mapLv: v }),
              open: (id) => go(compHref(id)),
              byType: (k) => set({ mapView: 'map', mapOnly: [k], mapDrill: null }),
              match: q ? (c) => compText(c).includes(q) : null,
            })
          : null,
      empty: !list.length && !isNew,
      none: !isNew && !!q && !found.length && shown.length > 0,
      vMap: view === 'map' && shown.length > 0,
      vList: view === 'list' && found.length > 0,
      vTree: view === 'tree' && found.length > 0,
      treeView: view === 'tree' ? h(MapTree, { list: shown }) : null,
      vOrder: view === 'order' && list.length > 0,
      notOrder: !['order', 'levels', ...NEW].includes(view) && list.length > 0,
      // focus
      isFocus: !!f,
      fName: fc ? fc.name : '',
      fKind: fc ? fc.kind : '',
      levels: [
        ['1', '1 level'],
        ['2', '2 levels'],
        ['all', 'Everything linked'],
      ].map(([v, n]) => ({ name: n, on: !!f && f.lv === v, bg: f && f.lv === v ? '#ffffff' : 'transparent', fw: f && f.lv === v ? 600 : 500, pick: () => go(mapHref(f.id, v)) })),
      fTab: f ? tabHref(mapHref(f.id, f.lv)) : '',
      fPage: f ? compHref(f.id) : '',
      fShared: shared.length ? 'It also uses what everything uses: ' + say(shared.map((c) => c.id)) + '.' : '',
      // types
      types: [{ name: 'All types', n: pool.length, on: !only.length, pick: () => set({ mapOnly: [] }) }]
        .concat(
          kinds
            .filter((k) => count(k) > 0 || only.includes(k))
            .map((k) => ({ name: k, n: count(k), on: only.includes(k), pick: () => set({ mapOnly: only.includes(k) ? only.filter((x) => x !== k) : only.concat(k) }) })),
        )
        .map((t) => ({ ...t, bg: t.on ? '#101a3a' : '#ffffff', fg: t.on ? '#ffffff' : '#101a3a', label: t.name + ', ' + t.n })),
      showing: part ? 'Showing ' + shown.length + ' of ' + list.length + ' components.' : list.length + ' components.',
      isPart: part && !drillIds,
      drill: !!drillIds,
      crumbs: drill.map((st, i) => ({
        name: by.get(st.id).name,
        what:
          '› ' +
          (['net', 'shield'].includes(shapeOf(st.kind)) && (by.get(st.id).net || []).length
            ? 'its network attachment'
            : 'its ' +
              ((under(st.id).get(st.kind) || []).length === 1 && /^[A-Z][a-z]/.test(st.kind) ? st.kind.toLowerCase() : (under(st.id).get(st.kind) || []).length === 1 ? st.kind : words(st.kind))) +
          (i < drill.length - 1 ? ' ›' : ''),
        go: () => set({ mapDrill: { steps: drill.slice(0, i + 1) }, mapSel: st.id, mapAlso: [] }),
        cur: i === drill.length - 1,
      })),
      leaveDrill: () => set({ mapDrill: null, mapSel: last ? last.id : S.mapSel }),
      hasAttach: attach.length > 0,
      attach,
      hasImplied: view === 'map' && !only.length && (implied.length > 0 || !!S.mapEvery),
      everyLink: !!S.mapEvery,
      implied: S.mapEvery ? 'Every link is drawn.' : nOf(implied.length, 'link is', 'links are') + ' not drawn: other links already lead there.',
      impliedBtn: S.mapEvery ? 'Only the direct ones' : 'Show them',
      toggleImplied: () => set({ mapEvery: !S.mapEvery }),
      showAll: () => {
        set({ mapOnly: [], mapDrill: null });
        if (f) go('DepMap');
      },
      mapView: h(MapView, {
        key: (f ? f.id + f.lv : 'all') + only.join() + (drillIds ? '|' + drill.map((st) => st.id + st.kind).join() : ''),
        list: boxes,
        links: [...drawn.values()],
        impactOf,
        hidden: hid,
        sel: selD,
        also: S.mapAlso.map(disp),
        onAlso: (x) => set({ mapAlso: x }),
        actions,
        onDouble: (id) => (id.startsWith('fold:') ? fold(id.slice(5), true) : go(compHref(id))),
        match: q ? new Set(found.map((c) => disp(c.id))) : null,
        q: S.mapQ,
        onQ,
        onSel: (id) => set({ mapSel: id, mapAlso: [] }),
        onFocus: focus,
        tabHref: (id) => tabHref(id.startsWith('fold:') ? mapHref(id.slice(5)) : compHref(id)),
        onOpen: (id) => go(compHref(id.startsWith('fold:') ? id.slice(5) : id)),
      }),
      rows: found
        .slice()
        .sort(byName)
        .map((c) => ({
          name: c.name,
          kind: c.kind,
          icon: icon(c.kind),
          fq: c.fqdns.join('\n'),
          ip: c.ips.join('\n'),
          needs: say(links.filter((l) => l.a === c.id && !l.all).map((l) => l.b)),
          used: c.all ? 'Everything' : say(links.filter((l) => l.b === c.id).map((l) => l.a)),
          open: openComp(c.id),
          href: compHref(c.id),
        })),
      steps: steps
        .map((x) => ({
          title: x.title,
          hint: x.hint,
          items: x.ids
            .map((id) => by.get(id))
            .sort(byName)
            .map((c) => ({ name: c.name, icon: icon(c.kind), sub: ndbOrder(c) || c.ips[0] || c.fqdns[0] || c.kind, open: openComp(c.id), href: compHref(c.id) })),
        }))
        .concat(
          // the VMs of each cluster, which have no component of their own
          list.some((c) => ((c.meta || {}).cap || {}).vms)
            ? [
                {
                  title: 'The VMs of each cluster',
                  hint: 'Databases first, then applications, then web servers.',
                  items: list
                    .filter((c) => ((c.meta || {}).cap || {}).vms)
                    .sort(byName)
                    .map((c) => ({
                      name: 'VMs of ' + c.name,
                      icon: icon('Server'),
                      sub: c.meta.cap.vms + (c.meta.cap.vms === 1 ? ' VM' : ' VMs') + (c.meta.cap.vmsOn != null ? ', ' + c.meta.cap.vmsOn + ' on at the last reading' : ''),
                      open: (e) => {
                        if (e && e.preventDefault) e.preventDefault();
                        set({ over: { k: 'cl', id: c.id, tab: 'ov' } }); // 2.5d: it opened empty, on a tab with no such name (Jerem, 18 December 21:27)
                      },
                      href: compHref(c.id),
                    })),
                },
              ]
            : [],
        )
        .map((x, i) => ({ ...x, n: i + 1, hasHint: !!x.hint })),
      hasLoops: loops.length > 0,
      loops: loops.map((g) => g.map(name).join(' and ')),
      hasNotes: late.length > 0,
      notes: late.map((l) => name(l.a) + ' stops without ' + name(l.b) + ', which starts after it: check this dependency, or run ' + name(l.b) + ' somewhere else.'),
      print: () => window.print(),
    };
  }
}
// The cluster, network and switch parts of a component page
const plainNum = (a, b) => a.localeCompare(b, undefined, { numeric: true });
function netOf(c, list, by) {
  const ref = (id) => ({ name: by.get(id).name, href: compHref(id), open: () => {} }),
    say = (n) => ['None', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight'][n] || String(n);
  const groups = (c.deps || [])
    .filter((d) => d.ids && d.ids.some((x) => by.has(x)))
    .map((d) => {
      const m = d.ids.filter((x) => by.has(x)),
        need = Math.min(d.need, m.length),
        spare = m.length - need,
        bad = d.k === 'stop' ? 'stops' : 'works with limits';
      return {
        text: 'Keeps working while at least ' + need + ' of these ' + m.length + ' work.',
        what: spare ? say(spare) + ' down: works with limits. ' + say(spare + 1) + ' down: ' + bad + '.' : 'Any one down: ' + bad + '.',
        members: m.map(ref),
      };
    });
  const parts = list
      .filter((x) => x.part === c.id)
      .sort(byName)
      .map((x) => ({ ...ref(x.id), kind: x.kind })),
    host = c.part && by.has(c.part) ? ref(c.part) : null;
  const nx = isNx(c.part && by.get(c.part));
  const vs = (c.net || []).map((v) => {
    const sw = [...new Set(v.nics.map((n) => n.sw))].filter((x) => by.has(x)),
      one = v.nics.length === 1;
    return {
      name: v.name + (nx ? ' (OVS bridge ' + brOf(v.name) + ')' : '') + (v.use ? ', ' + v.use : ''),
      bond: nx ? (v.bond || brOf(v.name) + '-up') + ', ' + nxMode(v.mode) : v.mode === 'No bond' || !v.bond ? v.mode || 'No bond' : v.bond + ', ' + v.mode,
      without: v.stop ? 'It stops without it' : 'It works with limits without it',
      nics: v.nics.map((n) => ({
        nic: n.nic,
        sw: by.has(n.sw) ? by.get(n.sw).name : 'Unknown switch',
        href: by.has(n.sw) ? compHref(n.sw) : '#DepMap',
        open: () => {},
        port: n.port || 'Port not set',
      })),
      risk: !sw.length
        ? 'No NIC yet.'
        : one
          ? 'One NIC: if ' + by.get(sw[0]).name + ', its port or the cable fails, this vswitch is down.'
          : sw.length === 1
            ? 'All its NICs go to ' + by.get(sw[0]).name + ': that switch is a single point of failure.'
            : 'It survives the loss of one switch.',
      ok: sw.length > 1 && !one,
      bg: sw.length > 1 && !one ? '#e2f4e8' : '#ffe2a3',
      fg: sw.length > 1 && !one ? '#0f4d27' : '#4a2f00',
    };
  });
  const plugged = list
    .flatMap((x) =>
      (x.net || []).flatMap((v) =>
        v.nics
          .filter((n) => n.sw === c.id)
          .map((n) => ({ port: n.port || 'Port not set', name: x.name, href: compHref(x.id), open: () => {}, how: n.nic + ', ' + v.name + (v.mode && v.mode !== 'No bond' ? ', ' + v.mode : '') })),
      ),
    )
    .sort((a, b) => plainNum(a.port, b.port));
  return {
    hasGroups: groups.length > 0,
    groups,
    hasParts: parts.length > 0,
    parts,
    partsTitle: 'Made of ' + parts.length,
    hasHost: !!host,
    host: host || {},
    hasVs: vs.length > 0,
    vs,
    hasPlugged: plugged.length > 0,
    plugged,
    pluggedTitle: 'Plugged into it, ' + plugged.length + (plugged.length === 1 ? ' port' : ' ports'),
  };
}
// ---------- how to access it (1.2, ways in before 1.6): how to open a component
// The usual ways into Nutanix (2.0b): a CVM by its address, SSH as admin or nutanix; a cluster: Prism Element on its name or virtual IP,
// and SSH on its virtual IP as admin or nutanix (it lands on the Prism leader CVM); a Prism Central: Prism on its name and on its address,
// SSH as admin or nutanix. Who signs in to Prism: admin, a local account, or user@domain of the directory. The same as prism_import.py.
const PRISM_USER = 'admin, a local account or user@domain';
const NX_KINDS = ['AHV cluster', 'Nutanix ESXi cluster', 'Nutanix Hyper-V cluster']; // 2.0d: a Nutanix cluster on AHV, ESXi or Hyper-V
const usualWaysOf = (kind, fq, ip) => {
  const w = (k, host, label = '', port = '', extra = '', user = '') => ({ kind: k, label, host, port, extra, user, url: '' }),
    both = (host, label) => ['admin', 'nutanix'].map((u) => w('ssh', host, label, '', u));
  const out = NX_KINDS.includes(kind)
    ? [w('web', fq || ip, 'Prism Element', '9440', '', PRISM_USER)].concat(ip ? both(ip, 'Prism leader') : [])
    : kind === 'CVM'
      ? ip
        ? both(ip, '')
        : []
      : kind === 'Prism Central'
        ? uniq([fq, ip].filter(Boolean))
            .map((x) => w('web', x, 'Prism Central', '9440', '', PRISM_USER))
            .concat(fq || ip ? both(fq || ip, '') : [])
        : [];
  return out.filter((x) => x.host);
};
const WAYS = {
  web: ['Web page', 443, 'Path, optional', '/'],
  ssh: ['SSH', 22, 'User', 'root'],
  scp: ['SCP', 22, 'User', 'nutanix'],
  rdp: ['RDP', 3389, 'User', 'MYHOMELAB\\admin'],
  vnc: ['VNC', 5900, '', ''],
  telnet: ['Telnet', 23, '', ''],
  other: ['Other link', '', '', ''],
};
const WAY_KINDS = Object.entries(WAYS).map(([v, w]) => ({ v, t: w[0] }));
// what the usual open ports of a scan are
const PORT_WAYS = {
  443: ['web', ''],
  8443: ['web', ''],
  80: ['web', ''],
  8080: ['web', ''],
  9440: ['web', 'Prism'],
  8006: ['web', 'Proxmox'],
  5480: ['web', 'Appliance'],
  22: ['ssh', ''],
  3389: ['rdp', ''],
  5900: ['vnc', ''],
  5901: ['vnc', ''],
  23: ['telnet', ''],
};
const wayPort = (w) => (w.port === '' || w.port == null ? WAYS[w.kind][1] : +w.port);
const bracket = (h_) => (h_.includes(':') ? '[' + h_ + ']' : h_);
function wayLink(w) {
  const host = bracket((w.host || '').trim()),
    port = wayPort(w),
    x = (w.extra || '').trim();
  if (w.kind === 'other') return /^[a-z][a-z0-9+.-]*:\/\//i.test((w.url || '').trim()) ? w.url.trim() : '';
  if (!host) return '';
  if (w.kind === 'web') return (port === 80 || port === 8080 ? 'http' : 'https') + '://' + host + ([80, 443].includes(port) ? '' : ':' + port) + (x ? (x.startsWith('/') ? x : '/' + x) : '/');
  if (w.kind === 'ssh') return 'ssh://' + (x ? encodeURIComponent(x) + '@' : '') + host + (port === 22 ? '' : ':' + port);
  if (w.kind === 'scp') return 'scp://' + (x ? encodeURIComponent(x) + '@' : '') + host + (port === 22 ? '' : ':' + port) + '/';
  if (w.kind === 'vnc') return 'vnc://' + host + ':' + port;
  if (w.kind === 'telnet') return 'telnet://' + host + (port === 23 ? '' : ':' + port);
  return 'rdp://full%20address=s:' + host + ':' + port;
}
function wayCmd(w) {
  const host = bracket((w.host || '').trim()),
    port = wayPort(w),
    x = (w.extra || '').trim();
  if (!host || w.kind === 'web' || w.kind === 'other') return '';
  if (w.kind === 'ssh') return 'ssh ' + (port === 22 ? '' : '-p ' + port + ' ') + (x ? x + '@' : '') + host;
  if (w.kind === 'scp') return 'scp ' + (port === 22 ? '' : '-P ' + port + ' ') + 'FILE ' + (x ? x + '@' : '') + host + ':';
  if (w.kind === 'rdp') return 'mstsc /v:' + host + (port === 3389 ? '' : ':' + port);
  if (w.kind === 'vnc') return 'vncviewer ' + host + '::' + port;
  return 'telnet ' + host + (port === 23 ? '' : ' ' + port);
}
const wayName = (w) => (w.label || '').trim() || WAYS[w.kind][0];
// the buttons of a component: a link that opens the program, and the command to copy. RDP is a small .rdp file, which every Remote Desktop opens.
const wayButtons = (c) =>
  (c.access || [])
    .filter((w) => wayLink(w))
    .map((w, k) => {
      const href = wayLink(w),
        cmd = wayCmd(w),
        name = wayName(w),
        web = w.kind === 'web' || (w.kind === 'other' && /^https?:/i.test(href));
      const rdp =
        w.kind === 'rdp'
          ? 'full address:s:' + bracket(w.host.trim()) + ':' + wayPort(w) + '\r\n' + ((w.extra || '').trim() ? 'username:s:' + w.extra.trim() + '\r\n' : '') + 'prompt for credentials:i:1\r\n'
          : '';
      return {
        name,
        sub: (w.kind === 'web' || w.kind === 'other' ? href.replace(/^https?:\/\//, '') : cmd) + (w.kind === 'web' && (w.user || '').trim() ? '  ·  user ' + w.user.trim() : ''),
        href,
        target: web ? '_blank' : '_self',
        al: 'Open ' + c.name + ' with ' + name + (web ? ', in a new tab' : ''),
        go: rdp
          ? (e) => {
              e.preventDefault();
              download(((w.host || '').trim().split('.')[0] || c.name).replace(/[^A-Za-z0-9._-]+/g, '-') + '.rdp', rdp);
            }
          : () => {},
        cmd,
        copy: () => copyText(cmd, 'Command'),
        cl: 'Copy the command ' + cmd,
        ...signIn(c, w, k),
      };
    });
// 2.1: next to Open, the user name and the password of a vault account that signs in there: an account linked to its row in
// Environments, that this person may see. The password comes through the vault, with its rules (approval) and in Activity; it is
// cleared from the clipboard after 30 seconds. A browser cannot fill another site's sign-in form: this is the safe way.
function signIn(c, w, k) {
  if (!['web', 'ssh', 'rdp'].includes(w.kind)) return { sign: false };
  const names = new Set([...(c.fqdns || []), ...(c.ips || []), (w.host || '').trim()].map((x) => String(x).toLowerCase()).filter(Boolean));
  const rows = S.servers.filter(
    (x) =>
      names.has(x.f.toLowerCase()) ||
      String(x.ip || '')
        .split(/[\s,;]+/)
        .some((ip) => names.has(ip.toLowerCase())),
  );
  const accs = S.accounts.filter((a) => a.has.length && a.srv.some((id) => rows.some((x) => x.id === id)));
  if (!accs.length) return { sign: false };
  const key = c.id + '#' + k,
    a = accs.find((x) => x.id === (S.signAs || {})[key]) || accs[0],
    row = rows.find((x) => a.srv.includes(x.id)),
    env = row && a.has.includes(row.env) ? row.env : a.has.includes('') ? '' : a.has[0];
  return {
    sign: true,
    many: accs.length > 1,
    acc: a.id,
    accs: accs.map((x) => ({ v: x.id, t: x.name + (x.approval ? ' (approval)' : '') })),
    onAcc: (e) => set({ signAs: { ...(S.signAs || {}), [key]: e.target.value } }),
    selAl: 'The account to sign in to ' + c.name + ' with ' + wayName(w),
    copyUser: () => copyText(a.name, 'User name'),
    cuAl: 'Copy the user name ' + a.name,
    copyPw: async () => {
      const got = await copyLater(async () => {
        try {
          return (await call('POST', '/api/accounts/' + a.id + '/reveal', { env, how: 'copy' })).value;
        } catch (e) {
          toast(e.message);
          return null;
        }
      }, 'Password of ' + a.name);
      if (!got) return;
      clearTimeout(signIn.t);
      signIn.t = setTimeout(() => {
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText('').catch(() => {});
      }, 30000);
      setTimeout(() => toast('Password of ' + a.name + ' copied. It leaves the clipboard in 30 seconds.'), 50);
    },
    cpAl: 'Copy the password of ' + a.name + (env ? ', ' + env : '') + (a.approval ? '. It needs an approval first' : ''),
  };
}
// what the last scans found open on its addresses, and is not a way to access it yet
const foundWays = (c) => {
  const out = [],
    have = (w) => (c.access || []).some((a) => a.kind === w.kind && (a.host || '').trim() === w.host && wayPort(a) === wayPort(w));
  c.ips.forEach((ip) =>
    S.subnets.forEach((x) =>
      ((x.scan || {}).results || [])
        .filter((r) => r.ip === ip)
        .forEach((r) =>
          r.ports.forEach((port) => {
            const m = PORT_WAYS[port];
            if (!m) return;
            const w = { kind: m[0], label: m[1] ? m[1] : '', host: c.fqdns[0] || ip, port: String(port), extra: m[0] === 'ssh' ? '' : '', url: '' };
            if (WAYS[m[0]][1] === port) w.port = '';
            if (!have(w) && !out.some((o) => o.kind === w.kind && wayPort(o) === wayPort(w))) out.push(w);
          }),
        ),
    ),
  );
  return out;
};

// what the server keeps: a port is a number, or none for the usual one
const toAccess = (list) =>
  (list || []).map((w) => ({
    kind: w.kind,
    label: (w.label || '').trim(),
    host: (w.host || '').trim(),
    port: w.port === '' || w.port == null ? null : +w.port,
    extra: (w.extra || '').trim(),
    url: (w.url || '').trim(),
    user: w.kind === 'web' ? (w.user || '').trim() : '',
  }));

// 2.1: what Prism Central said of a Nutanix cluster: CPU, memory and storage, its VMs, its containers and volume groups
function capacityOf(c) {
  const cap = (c.meta || {}).cap || {},
    sto = (c.meta || {}).sto || {};
  if (!cap.at && !sto.at) return { hasCap: false };
  const pc = (a, b) => (a != null && b ? Math.min(100, Math.round((100 * a) / b)) : null),
    col = (p) => (p >= 85 ? '#c62828' : p >= 70 ? '#c98a00' : '#2346e8'),
    tile = (label, value, sub, p) => ({ label, value, sub, bar: p != null, pct: (p || 0) + '%', col: col(p || 0), al: label + ': ' + p + '% used' });
  const tiles = [];
  if (cap.cores || cap.hz || cap.cpuPct != null)
    tiles.push(
      tile(
        'CPU',
        cap.cpuPct != null ? cap.cpuPct + '% used' : nOf(cap.cores || 0, 'core', 'cores'),
        [cap.cores ? nOf(cap.cores, 'core', 'cores') + (cap.threads ? ', ' + cap.threads + ' threads' : '') : '', cap.hz ? (cap.hz / 1e9).toFixed(0) + ' GHz' : '', cap.model || '']
          .filter(Boolean)
          .join(' · '),
        cap.cpuPct != null ? Math.round(cap.cpuPct) : null,
      ),
    );
  if (cap.mem)
    tiles.push(
      tile(
        'Memory',
        cap.memUsed != null ? gib(cap.memUsed) + ' of ' + gib(cap.mem) : gib(cap.mem),
        cap.memUsed != null ? pc(cap.memUsed, cap.mem) + '% used' : 'in the nodes',
        pc(cap.memUsed, cap.mem),
      ),
    );
  if (cap.sto)
    tiles.push(
      tile(
        'Storage',
        cap.stoUsed != null ? gib(cap.stoUsed) + ' of ' + gib(cap.sto) : gib(cap.sto),
        [cap.stoUsed != null ? pc(cap.stoUsed, cap.sto) + '% used' : '', cap.stoFree != null ? gib(cap.stoFree) + ' free' : '', cap.logical ? gib(cap.logical) + ' written by the VMs' : '']
          .filter(Boolean)
          .join(' · '),
        pc(cap.stoUsed, cap.sto),
      ),
    );
  if (cap.vms != null)
    tiles.push(
      tile(
        'VMs',
        nOf(cap.vms, 'VM', 'VMs'),
        [
          (cap.vmsOn || 0) + ' on',
          cap.vcpu ? cap.vcpu + ' vCPU given' + (cap.threads ? ' (' + (cap.vcpu / cap.threads).toFixed(1) + ' per thread)' : '') : '',
          cap.vmem ? gib(cap.vmem) + ' memory given' + (cap.mem ? ' (' + pc(cap.vmem, cap.mem) + '%)' : '') : '',
        ]
          .filter(Boolean)
          .join(' · '),
        null,
      ),
    );
  const conts = (sto.containers || [])
    .slice()
    .sort((a, b) => a.internal - b.internal || a.name.localeCompare(b.name))
    .map((x) => ({
      name: x.name,
      sys: !!x.internal,
      max: x.max ? gib(x.max) : '—',
      used: x.used != null ? gib(x.used) : '—',
      rf: x.rf ? 'RF' + x.rf : '—',
      save: [x.comp ? 'compression' : '', x.dedup && x.dedup !== 'NONE' ? 'deduplication' : '', x.ec && x.ec !== 'OFF' ? 'erasure coding' : ''].filter(Boolean).join(', ') || 'none',
    }));
  const when = [cap.at, sto.at].filter(Boolean).sort().pop();
  return {
    hasCap: true,
    capNote:
      'Read from Prism Central, ' + demWhen(Date.parse(when)) + (cap.statsAt ? '. Usage: the last hour.' : cap.cpuPct == null && cap.at ? '. Prism gave no usage: only what the nodes have.' : '.'),
    capTiles: tiles,
    hasConts: conts.length > 0,
    conts,
    hasVgs: sto.vgn > 0, // 2.5d: with who uses each one
    vgBox: sto.vgn > 0 ? h(VolumeGroups, { key: 'vg' + c.id, call, cl: c.id, title: 'Volume groups', openVm: (cl, id) => set({ over: { k: 'vm', cl, id } }) }) : null,
    hasVmLink: cap.vms != null,
    vmLink: 'See its ' + nOf(cap.vms || 0, 'VM', 'VMs') + ' in Network',
    openVms: () => {
      S.netView = 'vms';
      S.vmCl = c.id;
      S.netOpen = '';
    },
  };
}
// 2.5e: where a component is in Components: the view, then its folder; a click on one opens the page there
const compCrumbs = (c) => {
  const side = viewOf(S.tree, c.kind),
    folders = treeFolders(),
    f = folders.find((x) => (x.types || []).some((k) => k.toLowerCase() === (c.kind || '').toLowerCase())),
    to = (more) => () => {
      keep('comp.side', side);
      keep('comp.view', 'tree');
      keep('comp.q', '');
      if (more) keep('comp.open2', uniq((kept('comp.open2', null) || []).concat(more)));
    };
  return [
    { name: 'Components', href: '#CompAdmin', go: () => {} },
    { name: viewName(side), href: '#CompAdmin', go: to() },
  ].concat(f ? [{ name: f.name, href: '#CompAdmin', go: to(['f:' + f.id].concat(f.parent ? ['f:' + f.parent] : [])) }] : []);
};
class CompPage extends Base {
  state = { info: LOOK.info };
  componentDidMount() {
    this.look();
  }
  componentDidUpdate() {
    this.look();
  }
  componentWillUnmount() {
    this.gone = true;
  }
  look() {
    lookAgain(this, (info) => !this.gone && this.setState({ info }));
  }
  constructor(p) {
    super(p);
    if (!S.elements.some((c) => c.id === S.compId)) setTimeout(() => go('DepMap'));
  }
  renderVals() {
    const list = S.elements,
      c = list.find((x) => x.id === S.compId);
    if (!c) return { has: false };
    const links = linksOf(list),
      by = new Map(list.map((x) => [x.id, x])),
      isNdb = S.role === 'Admin' && !!(c.meta || {}).ndb,
      isNsx = S.role === 'Admin' && c.kind === 'NSX Manager',
      isApp = viewOf(S.tree, c.kind) === 'application',
      said = S.role === 'Admin' && this.state.info ? (this.state.info.els || {})[c.id] : null,
      hit = impact(links, c.id),
      refs = (ids) =>
        [...ids]
          .map((id) => by.get(id))
          .sort(byName)
          .map((x) => ({ name: x.name, open: openComp(x.id), href: compHref(x.id) }));
    const own = links.filter((l) => !l.all),
      near = new Set([c.id]);
    own.forEach((l) => {
      if (l.a === c.id) near.add(l.b);
      if (l.b === c.id) near.add(l.a);
    });
    const mine = links.filter((l) => l.a === c.id && !l.vs),
      host = (u) => {
        try {
          return new URL(u).hostname;
        } catch (e) {
          return '';
        }
      };
    const where = (ip) => {
      const x = isV4(ip) && S.subnets.find((k) => ip2n(ip) >= cidrOf(k.cidr).lo && ip2n(ip) <= cidrOf(k.cidr).hi);
      return x ? 'IP address, in ' + x.name + (x.vlan ? ', VLAN ' + x.vlan : '') : 'IP address';
    };
    const servers = S.servers.filter((x) => c.fqdns.includes(x.f) || split(x.ip).some((i) => c.ips.includes(i))).map((x) => x.id);
    const also = S.accounts
      .filter((a) => a.srv.some((id) => servers.includes(id)))
      .map((a) => ({
        t: 'Service account',
        v: a.name,
        href: '#Main',
        open: () => {
          S.sel = a.name;
        },
      }))
      .concat(
        S.certs
          .filter((k) => k.kind !== 'CA' && [k.name, ...k.aliases].some((n) => c.fqdns.includes(n)))
          .map((k) => ({ t: 'Certificate, expires ' + k.exp, v: k.name, href: '#Certificates', open: () => {} })),
      )
      .concat(
        S.subnets
          .filter((x) => x.els.includes(c.id))
          .map((x) => ({
            t: 'Subnet, ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : ''),
            v: x.name,
            href: '#Network',
            open: () => {
              S.netOpen = x.id;
              S.netIp = '';
            },
          })),
      )
      .concat(
        S.apiEnvs
          .filter((e) => c.fqdns.includes(host(e.url)) || c.ips.includes(host(e.url)))
          .map((e) => ({
            t: 'API forms can act on it',
            v: e.name,
            href: '#ApiForms',
            open: () => {
              S.apiTab = 'forms';
            },
          })),
      );
    const ways = wayButtons(c),
      found = S.role === 'Admin' ? foundWays(c) : [],
      portList = found.map((w) => wayName(w) + (w.port ? ' (' + w.port + ')' : '')).join(', ');
    const wayVals = {
      hasWays: ways.length > 0,
      ways,
      waysHint: !ways.length && found.length ? 'The last scan found ' + portList + ' open.' : '',
      canAddFound: found.length > 0,
      addFoundLabel: found.length === 1 ? 'Add it as a way to access it' : 'Add them as ways to access it',
      addFound: () =>
        act('PUT', '/api/components/' + c.id + '/access', { access: toAccess((c.access || []).concat(found)) }, nOf(found.length, 'way to access it', 'ways to access it') + ' added to ' + c.name),
    };
    const netNodes = S.elements.filter((x) => x.part === c.id && (x.net || []).length);
    // Its versions, and how they compare with the same product elsewhere
    const verRows = versOf(c).map((x) => {
      const vs = uniq(
        S.elements.flatMap((o) =>
          versOf(o)
            .filter((y) => y.p === x.p)
            .map((y) => y.v),
        ),
      ).sort((a, b) => verCmp(b, a));
      const m = c.meta || {},
        from = (m.vsrc || {})[x.p],
        upd = (m.upd || {})[x.p]; // Read from Prism, and the update LCM offers
      return {
        p: x.p,
        v: x.v,
        note: [
          vs.length > 1 && verCmp(x.v, vs[0]) < 0 ? 'Behind ' + vs[0] + ', the newest here' : vs.length > 1 ? 'The newest here' : '',
          upd ? upd + ' available in LCM' : '',
          from ? 'from ' + ((m.vby || {})[x.p] || 'Prism') + ', ' + demWhen(Date.parse(from)) : '',
        ]
          .filter(Boolean)
          .join(' · '),
        fg: (vs.length > 1 && verCmp(x.v, vs[0]) < 0) || upd ? '#7a4a00' : '#55607f',
      };
    });
    const fwRows = ((c.meta || {}).fw || []).map((f) => ({ p: f.model, v: f.version, note: f.avail ? f.avail + ' available in LCM' : '', fg: f.avail ? '#7a4a00' : '#55607f' }));
    return {
      hasVers: verRows.length > 0,
      verRows,
      hasFw: fwRows.length > 0,
      fwRows,
      ...capacityOf(c),
      canNet: S.role === 'Admin' && netNodes.length > 0,
      editNet: () => {
        S.netOf = c.id;
      },
      canAll: S.role === 'Admin' && isClusterRoot(c),
      editMain: isFabric(c) ? '#CompAdmin' : isClusterRoot(c) ? '#ClusterNew' : '#CompEdit',
      ...(() => {
        const l = (c.meta || {}).vnics || [],
          sub = (id) => S.subnets.find((k) => k.id === id),
          cvmInt = c.kind === 'CVM' && isNx(S.elements.find((x) => x.id === c.part));
        return {
          hasCards: l.length > 0 || cvmInt,
          cvmInt,
          cards: l.map((x) => {
            const n = sub(x.subnet),
              tg = (x.tagged || []).map(sub).filter(Boolean);
            return {
              nic: x.nic,
              trunk:
                x.vmode === 'trunk'
                  ? 'Trunk, also tagged: ' +
                    tg
                      .map((k) => k.name + (k.vlan ? ' (VLAN ' + k.vlan + ')' : ''))
                      .concat((x.vlans || []).map((v) => 'VLAN ' + v))
                      .join(', ')
                  : '',
              sub: n ? n.name + ' ' + n.cidr + (n.vlan ? ', VLAN ' + n.vlan : '') : 'In none of the subnets',
              ip: x.ip ? x.ip + (x.role ? ' (' + x.role + ')' : '') : 'No address of its own',
              vs: x.vs ? 'through ' + x.vs + ' of its node' : '',
              href: n ? '#Network' : '',
              open: () => {
                if (n) {
                  S.netOpen = n.id;
                  S.netIp = x.ip || '';
                }
              },
            };
          }),
        };
      })(),
      editAll: () => {
        S.compEdit = c.id;
        S.compBack = 'CompPage';
      },
      ...wayVals,
      has: true,
      tagsView: h(CompTags, { key: c.id, c }), // 2.5c
      ...((l) => ({ hasRead: S.role === 'Admin' && !!(l.lists || []).length, readBox: h(ReadLists, { lists: l.lists, at: l.at }) }))((c.meta || {}).prism || {}), // 2.5d: what each list of its last reading gave
      // 2.5e: how an NDB is built and what it deployed; 2.5d: its DB servers, the VM of each, its databases with every name
      ndbOn: isNdb,
      ndbView: isNdb
        ? h(NdbPage, {
            key: 'ndb' + c.id,
            comp: c,
            call,
            act,
            openVm: (cl, id) => set({ over: { k: 'vm', cl, id } }),
            href: compHref,
            seeAll: () => {
              keep('comp.side', 'application');
              keep('comp.view', 'tree');
              keep('comp.q', c.name);
              go('CompAdmin');
            },
            tell: (form) => this.setState({ ndbForm: { id: c.id, form } }),
          })
        : null,
      ndbUrl: isNdb ? c.meta.ndb.url : '',
      nsxOn: isNsx,
      nsxView: isNsx ? h(NsxPage, { key: 'nsx' + c.id, comp: c, call, go }) : null, // 2.5e: its gateways, its segments, its VLANs
      chips: isNdb ? (this.state.ndbForm && this.state.ndbForm.id === c.id ? ndbChips(this.state.ndbForm.form) : null) : said && said.st ? h(StateChip, { st: said.st, t: BLUE }) : null,
      // 2.5e: the words of the tree: Manages anna and angharad; AOS 7.3, 4 CVMs
      said: !isNdb && !isApp && said ? [said.a, said.b].filter(Boolean).join(' · ') : '',
      appOn: isApp,
      appView: isApp
        ? h(AppPage, {
            key: 'app' + c.id,
            comp: c,
            call,
            admin: S.role === 'Admin',
            openVm: (cl, id) => set({ over: { k: 'vm', cl, id } }),
            href: compHref,
            openNs: treeActs(BLUE).openNs,
            info: LOOK.info,
          })
        : null,
      // 2.5e: an admin sees where it is in Components; the others go back to the map
      hasCrumbs: S.role === 'Admin',
      noCrumbs: S.role !== 'Admin',
      crumbs: compCrumbs(c),
      backHref: '#DepMap',
      backText: 'Dependency map',
      name: c.name,
      hasIcon: !isNdb,
      icon: icon(c.kind, 28),
      editBorder: isNdb ? '1px solid #dce1ee' : '0',
      editBg: isNdb ? '#ffffff' : '#2346e8',
      editFg: isNdb ? '#101a3a' : '#ffffff',
      sub: isNdb
        ? ['NDB', (versOf(c).find((x) => x.p === 'NDB') || {}).v].filter(Boolean).join(' ') +
          ' · it deploys, copies and patches databases. It is in Management; what it deploys is in Application.' +
          (c.env ? ' ' + c.env + '.' : '')
        : [said && said.as && !isApp ? said.as : c.kind, c.env, teamName(c.team) && 'team ' + teamName(c.team), c.restricted ? 'admins only' : ''].filter(Boolean).join(', '),
      desc: c.desc,
      see: () => {},
      seeHref: mapHref(c.id),
      edit: () => {
        if (isFabric(c)) S.fabEdit = c.id;
        else if (isClusterRoot(c)) S.clusterDraft = clusterDraftOf(c);
        else {
          S.compEdit = c.id;
          S.compBack = 'CompPage';
        }
      },
      hasAround: near.size > 1 && !isApp,
      around: h(MapView, {
        key: c.id,
        plain: true,
        list: list.filter((x) => near.has(x.id)).map((x) => ({ ...x, all: '' })),
        links: own.filter((l) => l.a === c.id || l.b === c.id),
        sel: c.id,
        onSel: () => {},
        onOpen: (id) => go(compHref(id)),
      }),
      hasNeeds: mine.length > 0,
      noNeeds: !mine.length && !(c.net || []).length,
      needs: mine.map((l) => ({
        name: by.get(l.b).name,
        kind: by.get(l.b).kind + (l.all ? ', everything depends on it' : ''),
        how: l.g && l.size > l.need ? 'Works with limits without it, needs ' + l.need + ' of ' + l.size : l.k === 'stop' ? 'Stops without it' : 'Works with limits',
        open: openComp(l.b),
        href: compHref(l.b),
      })),
      stops: refs(hit.stop),
      limits: refs(hit.limit),
      hasStops: hit.stop.size > 0,
      hasLimits: hit.limit.size > 0,
      safe: !hit.stop.size && !hit.limit.size,
      failOn: !(isNdb && !hit.stop.size && !hit.limit.size), // the page of an NDB says what stops with it
      ...netOf(c, list, by),
      addrs: c.fqdns
        .map((v, k) => ({
          v,
          t: 'FQDN' + (!k && cvmsOf(c).length ? ', also a DNS round-robin on its ' + nOf(cvmsOf(c).length, 'CVM', 'CVMs') : ''),
          cl: 'Copy ' + v,
          copy: () => copyText(v, 'FQDN'),
        }))
        .concat(
          isCvm(c) && c.part && elOf(c.part) && (elOf(c.part).fqdns || [])[0]
            ? [
                {
                  v: elOf(c.part).fqdns[0],
                  t: 'Cluster FQDN of ' + elOf(c.part).name + ', DNS round-robin on its CVMs',
                  cl: 'Copy ' + elOf(c.part).fqdns[0],
                  copy: () => copyText(elOf(c.part).fqdns[0], 'FQDN'),
                },
              ]
            : [],
          c.ips.map((v) => ({ v, t: ((c.roles || {})[v] ? c.roles[v] + ' · ' : '') + where(v), cl: 'Copy ' + v, copy: () => copyText(v, 'IP address') })),
          (c.ranges || []).map((r) => ({
            v: r.from + ' – ' + r.to,
            t: r.role + ' · ' + where(r.from).replace('IP address', 'Range'),
            cl: 'Copy ' + r.from + ' to ' + r.to,
            copy: () => copyText(r.from + '-' + r.to, 'Range'),
          })),
          (c.nets || []).map((x) => ({
            v: x.cidr,
            t: x.role + (/^pod/i.test(x.role) && (c.meta || {}).cni ? ' · ' + c.meta.cni : '') + ' · inside the cluster',
            cl: 'Copy ' + x.cidr,
            copy: () => copyText(x.cidr, 'Network'),
          })),
        ),
      hasAddrs: c.fqdns.length + c.ips.length + (c.ranges || []).length + (c.nets || []).length > 0,
      noAddrs: c.fqdns.length + c.ips.length + (c.ranges || []).length + (c.nets || []).length === 0,
      hasAlso: also.length > 0,
      also,
    };
  }
}
const ARRANGE_BTN = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: 8,
  minHeight: 44,
  padding: '0 16px',
  borderRadius: 12,
  border: '1px solid ' + RED_T.rule,
  background: '#ffffff',
  color: RED_T.ink,
  font: 'inherit',
  fontSize: 15,
  fontWeight: 600,
  cursor: 'pointer',
};
class CompAdmin extends Base {
  state = {
    q: kept('comp.q', ''),
    view: kept('comp.view', 'tree'),
    prod: kept('comp.prod', ''),
    sort: kept('comp.sort', 'name'),
    parts: kept('comp.parts', ''), // 2.5a: 'all' shows the nodes and the CVMs in the list
    side: kept('comp.side', 'management'), // 2.5e: the Management view or the Application view
    open: kept('comp.open2', null), // what is open in the tree; null: never chosen here
    info: LOOK.info, // what the server says of each component (GET /api/components/views)
    shown: [], // the clusters whose parts were opened one by one
    arrange: false,
    fabric: takeFabric(),
  };
  // keep the filter, the view, the product and the order for the next visit of this page
  setState(o, cb) {
    for (const k of ['q', 'view', 'prod', 'sort', 'parts', 'side']) if (o && typeof o === 'object' && k in o) keep('comp.' + k, o[k]);
    if (o && typeof o === 'object' && 'open' in o) keep('comp.open2', o.open);
    return super.setState(o, cb);
  }
  componentDidMount() {
    this.look();
  }
  componentDidUpdate() {
    this.look();
  }
  componentWillUnmount() {
    this.gone = true;
  }
  look() {
    lookAgain(this, (info) => !this.gone && this.setState({ info }));
  }
  renderVals() {
    const q = this.state.q.trim().toLowerCase(),
      side = this.state.side,
      mine = S.elements.filter((c) => viewOf(S.tree, c.kind) === side),
      spaces = side === 'application' ? (this.state.info && this.state.info.ns) || [] : [],
      found = mine.filter((c) => !q || compText(c).includes(q) || verText(c).toLowerCase().includes(q)),
      loops = loopsOf(S.elements, linksOf(S.elements)),
      edit = (id) => () => {
        S.compEdit = id;
        S.compBack = 'CompAdmin';
      };
    // the Tree (2.0b): Edit opens the whole cluster for a cluster, as in the list
    // 2.0d: a switch fabric opens its own editor, here on this page
    const fabEdit = (c) => (e) => {
      if (e && e.preventDefault) e.preventDefault();
      this.setState({ fabric: fabricDraft(c), arrange: false });
      window.scrollTo(0, 0);
    };
    const editOf = (c) =>
      isFabric(c)
        ? { href: '#CompAdmin', label: 'Edit the switch fabric ' + c.name, onClick: fabEdit(c) }
        : isClusterRoot(c)
          ? { href: '#ClusterNew', label: 'Edit the whole cluster ' + c.name, onClick: () => (S.clusterDraft = clusterDraftOf(c)) }
          : { href: '#CompEdit', label: 'Edit ' + c.name, onClick: edit(c.id) };
    const vals = this.versions(edit, mine),
      fab = this.state.fabric,
      tree = this.state.view === 'tree';
    return {
      ...vals,
      // while a fabric is edited, only its editor shows
      ...(fab ? { tabList: false, tabVers: false } : {}),
      fabricOpen: !!fab,
      readAll: fab ? null : h(ReadAll, { elements: S.elements, call, set, toast }), // 2.5c: the sources set before 2.5a
      notFab: !fab,
      fabricEdit: fab ? h(FabricEdit, { key: fab.id || 'new', draft: fab, onDone: () => this.setState({ fabric: null }) }) : null,
      newFabric: fabEdit(null),
      arranging: !fab && tree && this.state.arrange,
      twoViews: fab
        ? null
        : h(TwoViews, {
            t: RED_T,
            list: S.elements,
            info: this.state.info,
            tree: S.tree,
            view: side,
            setView: (v) => this.setState({ side: v }),
            tabs: vals.views,
            showTree: tree && !this.state.arrange,
            q: this.state.q,
            setQ: vals.tabVers || this.state.arrange ? null : (v) => this.setState({ q: v }),
            open: this.state.open,
            setOpen: (v) => this.setState({ open: v }),
            text: viewText,
            act: treeActs(RED_T),
            foot: h('div', null, h('button', { type: 'button', onClick: () => this.setState({ arrange: true }), style: ARRANGE_BTN }, FOLDER_SVG, 'Arrange the folders')),
          }),
      treeEdit: h(TreeEdit, { onDone: () => this.setState({ arrange: false }) }),
      add: edit(null),
      hasLoops: loops.length > 0,
      loops: loops.map((g) => g.map((id) => S.elements.find((c) => c.id === id).name).join(' and ')),
      none: !found.length && !spaces.some((n) => !q || spaceText(n).includes(q)),
      noneText: q
        ? 'Nothing matches this search in the ' + VIEWS.find(([id]) => id === side)[1] + ' view.'
        : side === 'application'
          ? 'Nothing yet. The databases come with the reading of an NDB, the applications with the category AppType of the VMs.'
          : 'No component yet. Add the first one, such as your network.',
      // 2.2: the capacity of each cluster, read from its Prism Central; sort by it
      sort: this.state.sort,
      onSort: (e) => this.setState({ sort: e.target.value }),
      // 2.5a (Jerem, 18 December 15:10: "do not show all the sub components automaticaly"): a cluster or a fabric on one line, its parts
      // under it when they are asked for; a search looks in the parts too
      partsAll: this.state.parts === 'all',
      onPartsAll: () => this.setState({ parts: this.state.parts === 'all' ? '' : 'all', shown: [] }),
      partsN: String(mine.filter((c) => c.part).length),
      hasPartsAll: !q && mine.some((c) => c.part),
      rows: (q ? found : found.filter((c) => !c.part || !S.elements.some((x) => x.id === c.part)))
        .slice()
        .sort((a, b) => {
          const k = this.state.sort,
            used = (c) => {
              const x = (c.meta || {}).cap || {};
              return k === 'cpu' ? x.cpuPct : k === 'mem' ? (x.mem ? x.memUsed / x.mem : null) : k === 'sto' ? (x.sto ? x.stoUsed / x.sto : null) : null;
            };
          if (['cpu', 'mem', 'sto'].includes(k)) {
            const ua = used(a),
              ub = used(b);
            if (ua !== ub) return ub === null || ub === undefined ? -1 : ua === null || ua === undefined ? 1 : ub - ua;
          }
          return k === 'kind' ? a.kind.localeCompare(b.kind) || byName(a, b) : byName(a, b);
        })
        .flatMap((c) => (!q && (this.state.parts === 'all' || this.state.shown.includes(c.id)) ? [c].concat(S.elements.filter((x) => x.part === c.id).sort(byName)) : [c]))
        .map((c) => {
          const e = editOf(c),
            cap = capLines(c),
            isCl = NX_KINDS.includes(c.kind),
            n = S.elements.filter((x) => x.part === c.id).length,
            open_ = this.state.shown.includes(c.id);
          return {
            pad: !q && c.part ? '44px' : '12px',
            hasParts: !q && n > 0 && this.state.parts !== 'all',
            partsText: (open_ ? 'Hide its ' : 'Show its ') + n + (n === 1 ? ' part' : ' parts'),
            partsOpen: open_ ? 'true' : 'false',
            partsAria: (open_ ? 'Hide' : 'Show') + ' the parts of ' + c.name,
            partsTurn: () => this.setState({ shown: open_ ? this.state.shown.filter((x) => x !== c.id) : this.state.shown.concat(c.id) }),
            hasCap: cap.length > 0,
            noCap: !cap.length,
            capNone: isCl ? 'Not read yet' : '—',
            cap: cap.map((l) => ({ k: l.k, t: l.t, w: Math.min(100, l.p || 0) + '%', c: l.p >= 85 ? '#b3161f' : l.p >= 70 ? '#d97706' : '#7a3b36' })),
            isCl,
            page: () => set({ over: { k: 'cl', id: c.id, tab: 'ov' } }),
            pageAria: 'Open the page of ' + c.name,
            name: c.name,
            kind: c.kind,
            tags: tagChips(c, RED_T),
            icon: icon(c.kind),
            fq: c.fqdns.join('\n'),
            ip: c.ips.join('\n'),
            vers: verText(c) || '—',
            needs: needText(c) || 'Nothing',
            // 2.5e: what a reading added for a team is seen by this team and the admins
            who: c.restricted || ((c.meta || {}).src && !c.team) ? 'Admins only' : (c.meta || {}).src ? teamName(c.team) || 'Admins only' : 'Everyone',
            canEdit: true,
            el: e.label,
            ol: 'Open ' + c.name,
            edit: e.onClick,
            editHref: e.href,
            open: openComp(c.id),
            href: compHref(c.id),
          };
        })
        .concat(
          // 2.5e: the namespaces, in the Application view: no component, so nothing to edit
          spaces
            .filter((n) => !q || spaceText(n).includes(q))
            .map((n) => ({
              pad: '12px',
              hasParts: false,
              hasCap: false,
              noCap: true,
              capNone: '—',
              isCl: false,
              name: n.name,
              kind: n.as,
              icon: icon('Namespace'),
              fq: n.a,
              ip: '',
              vers: '—',
              needs: n.b,
              who: n.team || 'Admins only',
              canEdit: false,
              ol: 'Open ' + n.name + ' on the map',
              open: () => openSpace(n.k8s.sid, n.k8s.ns),
              href: '#DepMap',
            })),
        ),
    };
  }
}
// ---------- switch fabrics (2.0d): two switches or more that work as one, such as a top-of-rack pair (MLAG, vPC, VLT) or a stack
// A fabric is a component of type Switch fabric; its switches are its parts. Made and changed in Administration, Components.
const FABRIC = 'Switch fabric',
  FAB_MODES = [
    ['MLAG', 'MLAG (Arista and others)'],
    ['vPC', 'vPC (Cisco Nexus)'],
    ['VLT', 'VLT (Dell)'],
    ['Stack', 'Stack (several switches as one)'],
    ['Other', 'Other'],
  ];
const isFabric = (c) => !!c && c.kind === FABRIC;
const fabricDraft = (c) =>
  c
    ? { id: c.id, name: c.name, mode: ((c.meta || {}).fabric || {}).mode || 'MLAG', switches: S.elements.filter((x) => x.part === c.id).map((x) => x.id), desc: c.desc || '' }
    : { id: null, name: '', mode: 'MLAG', switches: [], desc: '' };
// the fabric a component page asked to edit (Edit on its page)
const takeFabric = () => {
  const c = S.fabEdit && S.elements.find((x) => x.id === S.fabEdit);
  S.fabEdit = null;
  return isFabric(c) ? fabricDraft(c) : null;
};
// The name the switches of a pair share: ecx-r1r3-tor-sw1 and ecx-r1r3-tor-sw2 give ecx-r1r3-tor
const fabricStem = (n) => (/\.[a-z]/i.test(n) ? n.split('.')[0] : n).replace(/[-_.]?(?:sw|switch|leaf|spine|member|unit)?[-_.]?(?:\d+|[ab])$/i, '').replace(/[-_.]+$/, '');
// Switches not in a fabric yet whose names say they are a pair (or more)
function fabricSuggestions() {
  const free = S.elements.filter((c) => c.kind === 'Switch' && !c.part),
    by = new Map();
  free.forEach((c) => {
    const st = fabricStem(c.name),
      k = st.toLowerCase();
    if (!st || k === c.name.toLowerCase()) return;
    const g = by.get(k) || { name: st, ids: [] };
    by.set(k, { ...g, ids: g.ids.concat(c.id) });
  });
  return [...by.values()].filter((g) => g.ids.length > 1 && !S.elements.some((c) => c.name.toLowerCase() === g.name.toLowerCase()));
}
class FabricEdit extends React.Component {
  state = { ...this.props.draft, busy: false, err: '', sure: false };
  async save() {
    const { id, name, mode, switches, desc } = this.state;
    if (!name.trim()) return this.setState({ err: 'Give the fabric a name, such as ecx-r1r3-tor.' });
    if (switches.length < 2) return this.setState({ err: 'Tick two switches or more.' });
    this.setState({ busy: true, err: '' });
    try {
      const d = await call(id ? 'PUT' : 'POST', id ? '/api/fabrics/' + encodeURIComponent(id) : '/api/fabrics', { name: name.trim(), mode, switches, desc });
      if (d.state) set(d.state);
      toast(id ? 'Switch fabric ' + name.trim() + ' saved.' : 'Switch fabric ' + name.trim() + ' created.');
      this.props.onDone();
    } catch (e) {
      this.setState({ busy: false, err: e.message });
    }
  }
  async remove() {
    const { id, name } = this.state;
    this.setState({ busy: true, err: '' });
    try {
      const d = await call('DELETE', '/api/components/' + encodeURIComponent(id));
      if (d.state) set(d.state);
      toast('Switch fabric ' + name + ' deleted. Its switches stay, on their own.');
      this.props.onDone();
    } catch (e) {
      this.setState({ busy: false, err: e.message, sure: false });
    }
  }
  render() {
    const t = RED_T,
      { id, name, mode, switches, desc, busy, err, sure } = this.state,
      was = id ? S.elements.find((x) => x.id === id) : null,
      all = S.elements.filter((c) => c.kind === 'Switch').sort((a, b) => plainNum(a.name, b.name)),
      sugg = id ? [] : fabricSuggestions(),
      nameOf_ = (x) => (S.elements.find((c) => c.id === x) || {}).name,
      btn = {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 8,
        minHeight: 46,
        padding: '0 20px',
        borderRadius: 12,
        border: '1px solid ' + t.rule,
        background: '#ffffff',
        color: t.ink,
        font: 'inherit',
        fontWeight: 600,
        cursor: 'pointer',
        boxSizing: 'border-box',
      },
      dark = { ...btn, border: 0, background: t.ink, color: '#ffffff' },
      field = { width: '100%', minHeight: 46, boxSizing: 'border-box', padding: '0 14px', font: 'inherit', color: t.ink, background: '#ffffff', border: '1px solid ' + t.line, borderRadius: 12 },
      label = { display: 'block', fontWeight: 600, marginBottom: 6 },
      tick = (x) => () => this.setState({ switches: switches.includes(x) ? switches.filter((y) => y !== x) : switches.concat(x), err: '' });
    return h(
      'section',
      { 'aria-labelledby': 'fab-t', style: { display: 'flex', flexDirection: 'column', gap: 20, padding: 24, border: '1px solid ' + t.rule, borderRadius: 18 } },
      h(
        'div',
        null,
        h('h2', { id: 'fab-t', style: { margin: 0, fontSize: 24, fontWeight: 700 } }, was ? 'Switch fabric ' + was.name : 'New switch fabric'),
        h(
          'p',
          { style: { margin: '6px 0 0', color: t.muted, maxWidth: '75ch' } },
          'Two switches or more that work as one, such as a top-of-rack pair. On the dependency map the switches fold into the fabric; each node keeps each card on its own switch, so what one switch down stops stays exact.',
        ),
      ),
      sugg.length
        ? h(
            'div',
            { style: { display: 'flex', flexDirection: 'column', gap: 8 } },
            h('span', { style: { fontWeight: 600 } }, 'Found in the switch names'),
            h(
              'div',
              { style: { display: 'flex', flexWrap: 'wrap', gap: 8 } },
              sugg.map((g) =>
                h(
                  'button',
                  {
                    key: g.name,
                    type: 'button',
                    onClick: () => this.setState({ name: g.name, switches: g.ids, err: '' }),
                    'aria-pressed': name === g.name && switches.length === g.ids.length && g.ids.every((x) => switches.includes(x)),
                    style: { ...btn, minHeight: 44, padding: '6px 14px', textAlign: 'left', flexDirection: 'column', alignItems: 'flex-start', gap: 0 },
                  },
                  h('span', null, g.name),
                  h('span', { style: { fontSize: 14, fontWeight: 400, color: t.muted } }, g.ids.map(nameOf_).join(', ')),
                ),
              ),
            ),
          )
        : null,
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 16 } },
        h(
          'div',
          { style: { flex: '1 1 280px' } },
          h('label', { htmlFor: 'fab-name', style: label }, 'Name'),
          h('input', { id: 'fab-name', value: name, maxLength: 80, placeholder: 'ecx-r1r3-tor', onChange: (e) => this.setState({ name: e.target.value, err: '' }), style: field }),
        ),
        h(
          'div',
          { style: { flex: '1 1 280px' } },
          h('label', { htmlFor: 'fab-mode', style: label }, 'How they work together'),
          h(
            'select',
            { id: 'fab-mode', value: mode, onChange: (e) => this.setState({ mode: e.target.value }), style: field },
            FAB_MODES.map(([v, n]) => h('option', { key: v, value: v }, n)),
          ),
        ),
      ),
      h(
        'fieldset',
        { style: { margin: 0, padding: 0, border: 0, display: 'flex', flexDirection: 'column', gap: 6, minWidth: 0 } },
        h('legend', { style: { padding: 0, fontWeight: 600, marginBottom: 6 } }, 'Its switches, two or more (' + switches.length + ' ticked)'),
        all.length
          ? all.map((c) => {
              const other = c.part && c.part !== id ? nameOf_(c.part) : '',
                hasParts = S.elements.some((x) => x.part === c.id),
                off = !!other || hasParts,
                fid = 'fab-sw-' + c.id;
              return h(
                'div',
                {
                  key: c.id,
                  style: { display: 'flex', alignItems: 'center', gap: 12, minHeight: 44, padding: '2px 10px', borderRadius: 10, background: switches.includes(c.id) ? t.pick : 'transparent' },
                },
                h('input', {
                  id: fid,
                  type: 'checkbox',
                  checked: switches.includes(c.id),
                  disabled: off,
                  onChange: tick(c.id),
                  style: { width: 20, height: 20, margin: 0, accentColor: t.accent, flex: 'none' },
                }),
                h(
                  'label',
                  { htmlFor: fid, style: { display: 'flex', flexWrap: 'wrap', gap: '0 12px', minWidth: 0, color: off ? t.muted : t.ink, cursor: off ? 'default' : 'pointer' } },
                  h('span', { style: { fontWeight: 600 } }, c.name),
                  h('span', { style: { fontFamily: "'JetBrains Mono', Consolas, monospace", fontSize: 13, alignSelf: 'center' } }, c.ips[0] || c.fqdns[0] || ''),
                  other
                    ? h('span', { style: { fontSize: 15 } }, 'In ' + other + ': take it out there first')
                    : hasParts
                      ? h('span', { style: { fontSize: 15 } }, 'Other components are part of it')
                      : null,
                ),
              );
            })
          : h(
              'p',
              { style: { margin: 0, color: t.muted } },
              'No switch yet. Add the switches first, as components of type Switch, or read a Prism Central: it adds the switches its nodes see by LLDP.',
            ),
      ),
      h(
        'div',
        null,
        h('label', { htmlFor: 'fab-desc', style: label }, 'Description (optional)'),
        h('textarea', {
          id: 'fab-desc',
          value: desc,
          maxLength: 300,
          rows: 2,
          onChange: (e) => this.setState({ desc: e.target.value }),
          style: { ...field, padding: '10px 14px', resize: 'vertical' },
        }),
      ),
      err ? h('p', { role: 'alert', style: { margin: 0, color: '#9b1219', fontWeight: 500 } }, err) : null,
      sure
        ? h(
            'div',
            {
              role: 'group',
              'aria-label': 'Delete',
              style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, padding: '14px 18px', borderRadius: 14, background: '#ffe2a3', color: '#4a2f00' },
            },
            h('span', { style: { flex: '1 1 260px' } }, 'Delete the fabric ' + (was ? was.name : '') + '? Its switches stay, on their own, with their links to the nodes.'),
            h('button', { type: 'button', disabled: busy, onClick: () => this.remove(), style: { ...dark, background: '#9b1219' } }, 'Yes, delete it'),
            h('button', { type: 'button', onClick: () => this.setState({ sure: false }), style: btn }, 'Keep it'),
          )
        : h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', gap: 8 } },
            h('button', { type: 'button', disabled: busy, onClick: () => this.save(), style: dark }, busy ? 'Saving…' : was ? 'Save the fabric' : 'Create the fabric'),
            h('button', { type: 'button', onClick: () => this.props.onDone(), style: btn }, 'Cancel'),
            was ? h('button', { type: 'button', onClick: () => this.setState({ sure: true }), style: { ...btn, marginLeft: 'auto', color: '#9b1219' } }, 'Delete the fabric') : null,
          ),
    );
  }
}
// ---------- the folders of the Components tree (2.0b): an admin defines them, each holding component types (Administration, Components, Tree).
// 2.5e: the tree itself is in twoviews.js, in two views.
const NO_FOLDER = 'Not in a folder';
const treeFolders = () => (S.tree && S.tree.folders) || [];
const FOLDER_SVG = h(
  'svg',
  {
    'aria-hidden': true,
    width: 20,
    height: 20,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.8,
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
    style: { flex: 'none' },
  },
  h('path', { d: 'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z' }),
);
// The folder editor (admins): folders and subfolders, the types in each. Saved all at once.
const newFolderId = (folders) => {
  let id;
  do id = 'f' + Math.random().toString(36).slice(2, 8);
  while (folders.some((f) => f.id === id));
  return id;
};
const treeFlat = (folders) => {
  const sub = new Map(),
    out = [];
  folders.forEach((f) => sub.set(f.parent || '', (sub.get(f.parent || '') || []).concat(f)));
  const walk = (p, d) => (sub.get(p) || []).forEach((f) => (out.push({ f, d }), walk(f.id, d + 1)));
  walk('', 1);
  return out;
};
const treeHeight = (folders, id) => 1 + Math.max(0, ...folders.filter((x) => x.parent === id).map((x) => treeHeight(folders, x.id)));
const TREE_DEPTH = 4;
class TreeEdit extends React.Component {
  state = { folders: treeFolders().map((f) => ({ ...f, types: (f.types || []).slice() })), add: {}, err: '', note: '', busy: false };
  change(fn, note = '') {
    this.setState((z) => {
      const folders = z.folders.map((f) => ({ ...f, types: f.types.slice() }));
      const err = fn(folders) || '';
      return err ? { err, note: '' } : { folders: treeFlat(folders).map((x) => x.f), err: '', note };
    });
  }
  render() {
    const t = RED_T,
      { folders, add, err, note, busy } = this.state,
      flat = treeFlat(folders),
      depthOf = new Map(flat.map((x) => [x.f.id, x.d])),
      inUse = (k) => S.elements.filter((c) => c.kind.toLowerCase() === k.toLowerCase()).length,
      placed = new Map(folders.flatMap((f) => f.types.map((k) => [k.toLowerCase(), f]))),
      known = uniq(CFG.type.all().concat(((S.tree && S.tree.usual) || []).flatMap((f) => f.types))),
      loose = known.filter((k) => !placed.has(k.toLowerCase())),
      looseUsed = loose.filter(inUse),
      btn = {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 6,
        minHeight: 40,
        minWidth: 40,
        padding: '0 12px',
        borderRadius: 10,
        border: '1px solid ' + t.line,
        background: '#ffffff',
        color: t.ink,
        font: 'inherit',
        fontSize: 15,
        fontWeight: 600,
        cursor: 'pointer',
        boxSizing: 'border-box',
      },
      field = { minHeight: 42, boxSizing: 'border-box', padding: '0 12px', font: 'inherit', color: t.ink, background: '#ffffff', border: '1px solid ' + t.line, borderRadius: 10 };
    // the views a folder shows in: the one of its types, and of those of its subfolders
    const sees = (f) =>
      f.types
        .map((k) => viewName(viewOf(S.tree, k)))
        .concat(f.id === 'k8sapps' ? [viewName('application')] : [])
        .concat(folders.filter((x) => x.parent === f.id).flatMap(sees));
    const sibs = (folders_, f) => folders_.filter((x) => (x.parent || '') === (f.parent || ''));
    const ops = {
      up: (id) =>
        this.change((fs) => {
          const f = fs.find((x) => x.id === id),
            s = sibs(fs, f),
            j = s.indexOf(f);
          if (j < 1) return;
          const a = fs.indexOf(f),
            b = fs.indexOf(s[j - 1]);
          [fs[a], fs[b]] = [fs[b], fs[a]];
        }),
      down: (id) =>
        this.change((fs) => {
          const f = fs.find((x) => x.id === id),
            s = sibs(fs, f),
            j = s.indexOf(f);
          if (j < 0 || j >= s.length - 1) return;
          const a = fs.indexOf(f),
            b = fs.indexOf(s[j + 1]);
          [fs[a], fs[b]] = [fs[b], fs[a]];
        }),
      into: (id) =>
        this.change((fs) => {
          const f = fs.find((x) => x.id === id),
            s = sibs(fs, f),
            j = s.indexOf(f);
          if (j < 1) return 'There is no folder above it at the same level to move it into.';
          const p = s[j - 1];
          if (depthOf.get(p.id) + treeHeight(fs, f.id) > TREE_DEPTH) return 'Keep at most ' + TREE_DEPTH + ' levels of folders.';
          f.parent = p.id;
          fs.splice(fs.indexOf(f), 1);
          fs.push(f);
        }),
      out: (id) =>
        this.change((fs) => {
          const f = fs.find((x) => x.id === id),
            p = fs.find((x) => x.id === f.parent);
          if (!p) return;
          f.parent = p.parent || '';
          fs.splice(fs.indexOf(f), 1);
          fs.splice(fs.indexOf(p) + 1, 0, f);
        }),
      addSub: (id) =>
        this.change((fs) => {
          if (id && depthOf.get(id) >= TREE_DEPTH) return 'Keep at most ' + TREE_DEPTH + ' levels of folders.';
          fs.push({ id: newFolderId(fs), name: 'New folder', parent: id || '', types: [] });
        }),
      del: (id) =>
        this.change((fs) => {
          const f = fs.find((x) => x.id === id),
            kids = fs.filter((x) => x.parent === id);
          kids.forEach((x) => {
            x.parent = f.parent || '';
            fs.splice(fs.indexOf(x), 1);
          });
          fs.splice(fs.indexOf(f), 1, ...kids);
        }, 'Folder deleted. Its subfolders moved up one level, and its types are in no folder now.'),
      name: (id, v) => this.change((fs) => void (fs.find((x) => x.id === id).name = v.slice(0, 60))),
      addType: (id) => {
        const k = (add[id] || '').trim().replace(/\s+/g, ' ');
        if (!k) return;
        if (k.length > 40) return this.setState({ err: 'A type has at most 40 characters.' });
        const same = known.find((x) => x.toLowerCase() === k.toLowerCase()) || k,
          was = placed.get(k.toLowerCase());
        this.setState({ add: { ...add, [id]: '' } });
        this.change(
          (fs) => {
            fs.forEach((x) => (x.types = x.types.filter((y) => y.toLowerCase() !== k.toLowerCase())));
            fs.find((x) => x.id === id).types.push(same);
          },
          was && was.id !== id ? same + ' moved here from ' + was.name + '.' : known.includes(same) ? '' : same + ' is a new type: it joins Component types when you save.',
        );
      },
      dropType: (id, k) => this.change((fs) => void (fs.find((x) => x.id === id).types = fs.find((x) => x.id === id).types.filter((y) => y !== k))),
    };
    const save = async () => {
      if (flat.some((x) => !x.f.name.trim())) return this.setState({ err: 'Give every folder a name.' });
      this.setState({ busy: true, err: '' });
      try {
        const d = await call('PUT', '/api/names/tree', { folders: flat.map(({ f }) => ({ id: f.id, name: f.name, parent: f.parent || '', types: f.types })) });
        if (d.state) set(d.state);
        toast('Folders saved');
        this.props.onDone();
      } catch (e) {
        this.setState({ err: e.message, busy: false });
      }
    };
    const icoBtn = (label, onClick, text, off) =>
      h('button', { type: 'button', 'aria-label': label, title: label, onClick, disabled: !!off, style: { ...btn, opacity: off ? 0.4 : 1, cursor: off ? 'default' : 'pointer' } }, text);
    return h(
      'section',
      { 'aria-label': 'Arrange the folders', style: { display: 'flex', flexDirection: 'column', gap: 14 } },
      h('h2', { style: { margin: 0, fontSize: 21, fontWeight: 650 } }, 'Arrange the folders'),
      h(
        'p',
        { style: { margin: 0, color: t.muted, maxWidth: '80ch' } },
        'Each folder holds component types, and shows in the view of these types (Component types: Management or Application). A component shows in the folder of its type; a cluster shows under its Prism Central or its vCenter, and its CVMs and hosts under it. A type sits in one folder. Everyone sees these folders, each with only the components they may see. At most ' +
          TREE_DEPTH +
          ' levels.',
      ),
      h(
        'ol',
        { style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8 } },
        flat.map(({ f, d }, i) => {
          const s = sibs(folders, f),
            j = s.indexOf(f),
            listId = 'tt-' + f.id;
          return h(
            'li',
            { key: f.id, style: { marginLeft: (d - 1) * 32, padding: 12, borderRadius: 14, background: t.soft, display: 'flex', flexDirection: 'column', gap: 10 } },
            h(
              'div',
              { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 } },
              h('span', { style: { color: t.accent, display: 'flex' } }, FOLDER_SVG),
              h('label', { htmlFor: 'tn-' + f.id, style: { position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)' } }, 'Name of folder ' + (i + 1)),
              h('input', { id: 'tn-' + f.id, value: f.name, maxLength: 60, onChange: (e) => ops.name(f.id, e.target.value), style: { ...field, flex: '1 1 220px', fontWeight: 600 } }),
              h('span', { style: { color: t.muted, fontSize: 15 } }, uniq(sees(f)).join(' and ')),
              icoBtn('Move ' + f.name + ' up', () => ops.up(f.id), '↑', j < 1),
              icoBtn('Move ' + f.name + ' down', () => ops.down(f.id), '↓', j >= s.length - 1),
              icoBtn('Move ' + f.name + ' out of its folder', () => ops.out(f.id), '←', !f.parent),
              icoBtn('Move ' + f.name + ' into the folder above it', () => ops.into(f.id), '→', j < 1),
              icoBtn('Add a subfolder to ' + f.name, () => ops.addSub(f.id), '+ Subfolder', d >= TREE_DEPTH),
              icoBtn('Delete ' + f.name, () => ops.del(f.id), 'Delete'),
            ),
            h(
              'div',
              { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 } },
              f.types.length
                ? null
                : h(
                    'span',
                    { style: { color: t.muted, fontSize: 15 } },
                    f.id === 'k8sapps' ? 'The namespaces of the Kubernetes clusters that Security reads show in it.' : 'No type: only its subfolders show in it.',
                  ),
              f.types.map((k) =>
                h(
                  'span',
                  {
                    key: k,
                    style: { display: 'inline-flex', alignItems: 'center', gap: 4, padding: '2px 4px 2px 10px', borderRadius: 10, background: '#ffffff', border: '1px solid ' + t.line, fontSize: 15 },
                  },
                  k,
                  h('span', { style: { color: t.muted, fontSize: 13 } }, inUse(k) ? ' · ' + inUse(k) : ' · none yet'),
                  h(
                    'button',
                    { type: 'button', 'aria-label': 'Take ' + k + ' out of ' + f.name, onClick: () => ops.dropType(f.id, k), style: { ...btn, minHeight: 30, minWidth: 30, padding: 0, border: 0 } },
                    '×',
                  ),
                ),
              ),
              h('label', { htmlFor: 'ta-' + f.id, style: { position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)' } }, 'Add a type to ' + f.name),
              h('input', {
                id: 'ta-' + f.id,
                list: listId,
                value: add[f.id] || '',
                placeholder: 'Add a type',
                maxLength: 40,
                onChange: (e) => this.setState({ add: { ...add, [f.id]: e.target.value } }),
                onKeyDown: (e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    ops.addType(f.id);
                  }
                },
                style: { ...field, flex: '0 1 220px', minHeight: 38 },
              }),
              h(
                'datalist',
                { id: listId },
                loose.map((k) => h('option', { key: k, value: k })),
              ),
              h('button', { type: 'button', onClick: () => ops.addType(f.id), style: btn }, 'Add'),
            ),
          );
        }),
      ),
      h('div', null, h('button', { type: 'button', onClick: () => ops.addSub(''), style: btn }, '+ Add a folder')),
      looseUsed.length ? h('p', { style: { margin: 0, color: t.muted } }, 'In no folder, so under “' + NO_FOLDER + '”: ' + looseUsed.join(', ') + '.') : null,
      note ? h('p', { role: 'status', style: { margin: 0, color: '#1f5a33' } }, note) : null,
      err ? h('p', { role: 'alert', style: { margin: 0, color: '#9b1219', fontWeight: 600 } }, err) : null,
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', gap: 8 } },
        h(
          'button',
          { type: 'button', onClick: save, disabled: busy, style: { ...btn, minHeight: 46, padding: '0 20px', background: t.ink, color: '#ffffff', border: 0 } },
          busy ? 'Saving…' : 'Save the folders',
        ),
        h('button', { type: 'button', onClick: () => this.props.onDone(), style: { ...btn, minHeight: 46 } }, 'Cancel'),
        h(
          'button',
          {
            type: 'button',
            onClick: () => this.setState({ folders: ((S.tree && S.tree.usual) || []).map((f) => ({ ...f, types: f.types.slice() })), note: 'The usual folders are back. Save to keep them.', err: '' }),
            style: { ...btn, minHeight: 46 },
          },
          'Back to the usual folders',
        ),
      ),
    );
  }
}
// ---------- Look for clusters, nodes and CVMs (2.0b): what Prism has, compared with Components, then the clusters ticked are added or changed
// The server runs every change and undoes it to show it, so what is listed is what would happen, problems included (prism_import.py).
class PrismFound extends React.Component {
  state = { busy: false, res: null, done: null, pick: [], err: '' };
  async look() {
    this.setState({ busy: true, err: '', done: null });
    try {
      const d = await call('POST', '/api/components/' + this.props.id + '/prism/clusters');
      this.setState({ busy: false, res: d, pick: d.clusters.filter((x) => (x.state === 'new' || x.state === 'changes') && !x.problem).map((x) => x.key) });
    } catch (e) {
      this.setState({ busy: false, err: e.message });
    }
  }
  async add() {
    this.setState({ busy: true, err: '' });
    try {
      const d = await call('POST', '/api/components/' + this.props.id + '/prism/clusters/add', { keys: this.state.pick });
      if (d.state) set(d.state);
      const ok = d.clusters.filter((x) => x.done).length;
      toast(ok ? nOf(ok, 'cluster', 'clusters') + ' added or changed from Prism' : 'Nothing changed');
      this.setState({ busy: false, done: d.clusters, res: null, pick: [] });
    } catch (e) {
      this.setState({ busy: false, err: e.message });
    }
  }
  render() {
    const t = RED_T,
      { busy, res, done, pick, err } = this.state,
      btn = {
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 8,
        minHeight: 46,
        padding: '0 20px',
        borderRadius: 12,
        border: '1px solid ' + t.rule,
        background: '#ffffff',
        color: t.ink,
        font: 'inherit',
        fontWeight: 600,
        cursor: 'pointer',
      },
      tag = (x) =>
        x.problem
          ? ['Cannot be added', '#fde0dd', '#8c0f16']
          : x.state === 'new'
            ? ['New', '#dff3e6', '#1f5a33']
            : x.state === 'changes'
              ? [nOf(x.changes.length, 'change', 'changes'), '#fff1cc', '#4a2f00']
              : ['The same as in Components', t.soft, t.muted],
      list = (items, color) =>
        items.length
          ? h(
              'ul',
              { style: { margin: 0, paddingLeft: 22, color, fontSize: 15, display: 'flex', flexDirection: 'column', gap: 2 } },
              items.map((x, i) => h('li', { key: i, style: { overflowWrap: 'anywhere' } }, x)),
            )
          : null;
    const card = (x) => {
      const [tt, bg, fg] = tag(x),
        can = (x.state === 'new' || x.state === 'changes') && !x.problem,
        id = 'pf-' + x.key.replace(/[^a-zA-Z0-9-]/g, '');
      return h(
        'li',
        { key: x.key, style: { padding: 14, borderRadius: 14, border: '1px solid ' + t.rule, display: 'flex', flexDirection: 'column', gap: 8 } },
        h(
          'div',
          { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
          can
            ? h('input', {
                id,
                type: 'checkbox',
                checked: pick.includes(x.key),
                onChange: () => this.setState({ pick: pick.includes(x.key) ? pick.filter((k) => k !== x.key) : pick.concat(x.key) }),
                style: { width: 22, height: 22, margin: 0, accentColor: t.accent },
              })
            : null,
          h('label', { htmlFor: can ? id : undefined, style: { fontWeight: 650, fontSize: 18 } }, x.as && x.as !== x.name ? x.as + ' (' + x.name + ' in Prism)' : x.name),
          h('span', { style: { padding: '3px 10px', borderRadius: 8, fontSize: 14, fontWeight: 600, background: bg, color: fg } }, tt),
        ),
        x.problem ? h('p', { role: 'alert', style: { margin: 0, color: '#9b1219', fontWeight: 600 } }, x.problem) : null,
        list(x.changes, t.ink),
        list(x.notes, t.muted),
      );
    };
    const shown = done || (res && res.clusters) || [];
    return h(
      'div',
      { style: { display: 'flex', flexDirection: 'column', gap: 12, paddingTop: 8, borderTop: '1px solid ' + t.rule } },
      h('h3', { style: { margin: 0, fontSize: 19, fontWeight: 650 } }, 'Clusters, nodes and CVMs in Prism'),
      h(
        'p',
        { style: { margin: 0, color: t.muted, maxWidth: '80ch' } },
        'IT Factory reads the AHV clusters, their nodes and CVMs, their addresses and the network of the nodes (virtual switches, bond mode, and the switch port of each card when LLDP is on), then compares them with Components. Nothing changes until you tick a cluster and add it. Nothing is ever removed.',
      ),
      h(
        'div',
        null,
        h('button', { type: 'button', onClick: () => this.look(), disabled: busy, style: btn }, busy && !res ? 'Reading Prism…' : done || res ? 'Look again' : 'Look for clusters, nodes and CVMs'),
      ),
      err ? h('p', { role: 'alert', style: { margin: 0, color: '#9b1219', fontWeight: 600 } }, err) : null,
      done
        ? h(
            'p',
            { role: 'status', style: { margin: 0 } },
            nOf(done.filter((x) => x.done).length, 'cluster was', 'clusters were') + ' added or changed.' + (done.some((x) => x.problem) ? ' The ones with a problem were not.' : ''),
          )
        : null,
      res && !res.clusters.length ? h('p', { role: 'status', style: { margin: 0 } }, 'Prism has no AHV cluster.') : null,
      shown.length ? h('ul', { 'aria-label': 'Clusters in Prism', style: { listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 } }, shown.map(card)) : null,
      res && res.clusters.length
        ? h(
            'div',
            { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 } },
            h(
              'button',
              { type: 'button', onClick: () => this.add(), disabled: busy || !pick.length, style: { ...btn, border: 0, background: pick.length ? t.ink : '#b8a9a7', color: '#ffffff' } },
              busy ? 'Adding…' : 'Add or change the ' + nOf(pick.length, 'cluster', 'clusters') + ' ticked',
            ),
            h('span', { style: { color: t.muted, fontSize: 15 } }, 'Prism is read again first: what it says then is what is kept.'),
          )
        : null,
    );
  }
}
// A cluster with parts opens Edit the whole cluster: every setting of the cluster and its nodes in one form
const isClusterRoot = (c) => !c.part && !(c.net || []).length && S.elements.some((x) => x.part === c.id) && PLATS.some((p) => p.cl === c.kind || p.id === (c.meta || {}).platform);
// How a component reaches the network. A physical server: NICs on switch ports. A virtual machine or an appliance (Prism Central,
// vCenter, NDB, a CVM...): network cards, each in a subnet, with its address there. Chosen by its type, and the admin can change it.
const PHYSICAL = /^(node|esxi host|hyper-v host|rac node|server|physical server|bare metal|switch|router|firewall|storage|nas|san)/i;
const subOfIp = (ip) =>
  S.subnets.find((x) => {
    const q = cidrOf(x.cidr);
    return q && isV4(ip) && ip2n(ip) >= q.lo && ip2n(ip) <= q.hi;
  });
// VLAN numbers typed for a trunk ("100, 200-205"): a list, or null when one is not a VLAN
const vlanList = (t) => {
  const out = [];
  for (const p of String(t || '')
    .split(/[\s,]+/)
    .filter(Boolean)) {
    const m = p.match(/^(\d{1,4})(?:-(\d{1,4}))?$/);
    if (!m) return null;
    const a = +m[1],
      b = m[2] ? +m[2] : a;
    if (a < 1 || b > 4094 || b < a || b - a > 59) return null;
    for (let v = a; v <= b; v++) if (!out.includes(v)) out.push(v);
  }
  return out.length > 60 ? null : out.sort((x, y) => x - y);
};
const cardsFrom = (ips, roles) => ips.filter(isV4).map((ip, i) => ({ nic: 'eth' + i, role: (roles || {})[ip] || '', ip, subnet: (subOfIp(ip) || {}).id || '', vs: '' }));
// Components, Versions in use: each product, each version, which components run it, the newest first
CompAdmin.prototype.versions = function (edit, list) {
  const s = this.state,
    all = list.flatMap((c) => versOf(c).map((x) => ({ c, p: x.p, v: x.v.trim() }))),
    prods = uniq(all.map((x) => x.p)).sort((a, b) => VER_PRODUCTS.indexOf(a) - VER_PRODUCTS.indexOf(b));
  const prod = prods.includes(s.prod) ? s.prod : '',
    shown = prod ? [prod] : prods;
  const groups = shown.map((p) => {
    const vs = uniq(all.filter((x) => x.p === p).map((x) => x.v)).sort((a, b) => verCmp(b, a)),
      newest = vs[0];
    return {
      p,
      count: nOf(all.filter((x) => x.p === p).length, 'component', 'components') + ', ' + nOf(vs.length, 'version', 'versions'),
      rows: vs.map((v, i) => {
        const on = all
          .filter((x) => x.p === p && x.v === v)
          .map((x) => x.c)
          .sort(byName);
        return {
          v,
          tag: i === 0 ? (vs.length > 1 ? 'Newest here' : 'The only version here') : 'Behind ' + newest,
          tagBg: i === 0 ? '#dff3e6' : '#fff1cc',
          tagFg: i === 0 ? '#1f5a33' : '#4a2f00',
          n: nOf(on.length, 'component', 'components'),
          comps: on.map((c) => ({ name: c.name, href: compHref(c.id), open: openComp(c.id), el: 'Edit ' + c.name, edit: edit(c.id) })),
        };
      }),
    };
  });
  const behind = groups.reduce((n, g) => n + g.rows.slice(1).reduce((k, r) => k + r.comps.length, 0), 0),
    none = list.filter((c) => verUsual(c).length && !versOf(c).length);
  return {
    tabList: s.view === 'list',
    tabVers: s.view === 'vers',
    views: [
      ['tree', 'Tree'],
      ['list', 'List'],
      ['vers', 'Versions in use'],
    ].map(([id, n]) => ({ name: n, on: s.view === id, bg: s.view === id ? '#ffffff' : 'transparent', fw: s.view === id ? 600 : 500, pick: () => this.setState({ view: id, arrange: false }) })),
    prod,
    prods: [{ v: '', t: 'Every product' }].concat(prods.map((p) => ({ v: p, t: p }))),
    onProd: (e) => this.setState({ prod: e.target.value }),
    vgroups: groups,
    noVers: !groups.length,
    versSummary: !all.length
      ? 'No version yet. Add them in each component: Edit, Versions.'
      : nOf(behind, 'component runs', 'components run') +
        ' a version behind the newest one here.' +
        (none.length
          ? ' ' +
            nOf(none.length, 'component has', 'components have') +
            ' no version yet: ' +
            none
              .slice(0, 6)
              .map((c) => c.name)
              .join(', ') +
            (none.length > 6 ? '…' : '') +
            '.'
          : ''),
    versHelp: 'Newest here means the newest version among your components, not the newest one released.',
  };
};
class CompEdit extends Base {
  // How to access the parts of a cluster. It is the same for every part of a kind (every node: SSH and IPMI over HTTPS; every CVM:
  // Prism over HTTPS, SSH, SCP if wanted): set once per kind, and each part gets it with its own address (its name, or its address for a role).
  // Read the versions from Prism (a Prism Central, or the Prism Element of an AHV cluster) with a read-only account of the vault.
  // The server reads at once when this is saved, and again at each automatic scan if asked.
  envRowHas() {
    const d = this.state.d,
      names = [(d.fqdns || [])[0], d.name].filter(Boolean).map((x) => x.trim().toLowerCase());
    return S.servers.some((x) => names.includes(x.f.toLowerCase()));
  }
  envRowOn() {
    return this.envRowHas() ? false : (this.state.envRow ?? !this.old);
  }
  // 2.5a: a new Prism Central, cluster, vCenter or NDB server with an account is read at once; then its page shows its versions and what came
  async readNew(id) {
    const kind = this.state.d.kind.trim(),
      [path, body] =
        kind === 'vCenter'
          ? ['vcenter', this.vcDraft]
          : kind === 'Database service'
            ? ['ndb', this.ndbDraft]
            : kind === 'NSX Manager'
              ? ['nsx', this.nsxDraft]
              : kind === 'Prism Central' || NX_KINDS.includes(kind)
                ? ['prism', this.prDraft]
                : ['', null];
    if (!body || !body.acc || !/^https:\/\//.test(body.url)) return false;
    toast('Reading ' + this.state.d.name.trim() + '. It can take a few minutes: Running tasks shows how far it is');
    const x = await act('PUT', '/api/components/' + id + '/' + path, body);
    if (x) toast(x.ok === false ? 'Saved, but the reading failed: ' + x.error : 'Saved and read. ' + (x.lines || []).slice(0, 3).join('. '));
    S.compId = id;
    go(compHref(id));
    return true;
  }
  prismVals() {
    const d = this.state.d,
      kind = d.kind || '';
    if (!['Prism Central'].concat(NX_KINDS).includes(kind)) return { on: false };
    const help =
      'IT Factory reads AOS, AHV, NCC, Prism Central and what LCM found, then fills in the versions of ' +
      (kind === 'Prism Central' ? 'this Prism Central, its AHV clusters, their nodes and CVMs' : 'this cluster, its nodes and CVMs') +
      '. Only reading: an account with the Viewer role is enough. IT Factory never starts an inventory or an upgrade.';
    // 2.5a: a new one too, read as soon as it is saved (Jerem, 18 December 14:55: "is not added automaticaly when we add it")
    const isNew = !this.old,
      at = this.old || { fqdns: d.fqdns, ips: d.ips, meta: {} };
    const now_ = (this.old && S.elements.find((x) => x.id === this.old.id)) || at,
      cfg = (now_.meta || {}).prism || {},
      p = {
        url: cfg.url || 'https://' + ((at.fqdns || [])[0] || (at.ips || [])[0] || 'prism') + ':9440',
        acc: cfg.acc || '',
        env: cfg.env || '',
        auto: cfg.on !== false,
        add: cfg.url ? !!cfg.add : true, // on at first
        ...(this.state.pr || {}),
      };
    const up = (o) => this.setState({ pr: { ...(this.state.pr || {}), ...o } });
    this.prDraft = { url: p.url.trim(), acc: p.acc, env: p.env, on: p.auto, add: p.add };
    const accs = S.accounts.filter((a) => !a.approval && a.has.length),
      a = accs.find((x) => x.id === p.acc);
    const envs = a ? a.has.map((e) => ({ v: e, t: e || 'The same in every environment' })) : [];
    const res = this.state.prRes,
      when = (iso) => (iso ? demWhen(Date.parse(iso)) : '');
    return {
      on: true,
      help,
      isNew,
      newSay: p.acc ? 'It is read when you press Save component.' : 'Choose an account, and it is read when you press Save component. Or leave it, and come back here later.',
      isOld: !isNew,
      can: true,
      url: p.url,
      onUrl: (e) => up({ url: e.target.value }),
      acc: p.acc,
      onAcc: (e) => {
        const x = accs.find((y) => y.id === e.target.value);
        up({ acc: e.target.value, env: x ? x.has[0] : '' });
      },
      accs: [{ v: '', t: accs.length ? 'Choose an account' : 'No account without approval has a password' }].concat(accs.map((x) => ({ v: x.id, t: x.name + (x.desc ? ', ' + x.desc : '') }))),
      env: p.env,
      envs,
      hasEnvs: envs.length > 1,
      onEnv: (e) => up({ env: e.target.value }),
      auto: p.auto,
      toggleAuto: () => up({ auto: !p.auto }),
      add: p.add,
      toggleAdd: () => up({ add: !p.add }),
      addHelp:
        (kind === 'Prism Central'
          ? 'At each reading: its new clusters with their nodes and CVMs, the switches they are plugged into, its subnets (every user sees them in Network) and its VPCs.'
          : 'At each reading: its new nodes and CVMs.') + ' Nothing is changed or removed, and what you delete here is not added again.',
      addOld: cfg.add && !cfg.nets && kind === 'Prism Central' && p.add ? 'Set before 2.5a: it adds clusters, nodes and CVMs only. Save and read now adds its subnets and its VPCs too.' : '',
      found: cfg.url ? h(PrismFound, { id: this.old.id }) : null,
      has: !!cfg.url,
      cant: !a || !/^https:\/\//.test(p.url.trim()) || this.state.prBusy,
      status: cfg.at
        ? 'Last read ' + when(cfg.at) + ': ' + (cfg.seen || '') + (cfg.stale ? '. The last LCM inventory failed in Prism: some versions may be old.' : '.')
        : cfg.url
          ? 'Not read yet.'
          : '',
      err: res && !res.ok ? res.error : cfg.err ? 'Last try ' + when(cfg.tried) + ': ' + cfg.err : '',
      lists: cfg.at && cfg.lists ? h(ReadLists, { lists: cfg.lists, admin: true }) : null,
      certErr: /certificate|trusted CA/i.test((res && !res.ok ? res.error : cfg.err) || ''),
      lookCerts: () => {
        S.trustAddr = p.url.trim();
        go('CertAdmin');
      },
      lines: res && res.ok ? (res.lines.length ? res.lines : ['Nothing changed.']) : [],
      save: async () => {
        this.setState({ prBusy: true, prRes: null });
        const r = await act('PUT', '/api/components/' + this.old.id + '/prism', { url: p.url.trim(), acc: p.acc, env: p.env, on: p.auto, add: p.add });
        this.setState({ prBusy: false, prRes: r, pr: null });
        if (r) toast(r.ok ? 'Versions read from Prism' : 'Saved, but Prism could not be read');
      },
      readNow: async () => {
        this.setState({ prBusy: true, prRes: null });
        const r = await act('POST', '/api/components/' + this.old.id + '/prism/read');
        this.setState({ prBusy: false, prRes: r });
      },
      forget: async () => {
        if (await act('DELETE', '/api/components/' + this.old.id + '/prism', undefined, 'Prism is no longer read. The versions stay.')) this.setState({ pr: null, prRes: null });
      },
    };
  }
  partsAccess() {
    const s = this.state,
      parts = this.old ? S.elements.filter((x) => x.part === this.id).sort(byName) : [];
    if (!parts.length) {
      this.paBad = false;
      this.paSave = null;
      return { on: false };
    }
    const kindsOf = uniq(parts.map((x) => x.kind)),
      of = (k) => parts.filter((x) => x.kind === k),
      nameOf = (x) => (x.fqdns || [])[0] || x.ips[0] || '';
    const viaOf = (x, host) =>
      (host && host === nameOf(x)) || host === x.name ? 'name' : (x.roles || {})[host] || (host.includes(x.name) ? 'pat:' + host.split(x.name).join('{name}') : host ? 'fix:' + host : 'name');
    const hostOf = (x, via) =>
      via === 'name'
        ? nameOf(x)
        : via.startsWith('pat:')
          ? via.slice(4).split('{name}').join(x.name)
          : via.startsWith('fix:')
            ? via.slice(4)
            : Object.keys(x.roles || {}).find((ip) => x.roles[ip] === via) || '';
    const first = (k) =>
      (of(k)[0].access || [])
        .filter((w) => w.kind !== 'other')
        .map((w) => ({ kind: w.kind, label: w.label || '', via: viaOf(of(k)[0], (w.host || '').trim()), port: w.port == null ? '' : String(w.port), extra: w.extra || '', user: w.user || '' }));
    const T = s.paT || Object.fromEntries(kindsOf.map((k) => [k, first(k)])),
      setT = (k, f) => this.setState((z) => ({ paT: { ...(z.paT || T), [k]: f((z.paT || T)[k].map((r) => ({ ...r }))) }, del: false }));
    const res = (x, r) => ({ kind: r.kind, label: r.label, host: hostOf(x, r.via), port: r.port, extra: r.extra, user: r.kind === 'web' ? (r.user || '').trim() : '', url: '' });
    const norm = (l) =>
      JSON.stringify(
        (l || [])
          .filter((w) => w.kind !== 'other')
          .map((w) => [w.kind, (w.label || '').trim(), (w.host || '').trim(), String(w.port == null ? '' : w.port), (w.extra || '').trim(), (w.user || '').trim()]),
      );
    let bad = false;
    const PRE = {
      Node: [
        ['SSH as root', { kind: 'ssh', label: '', via: 'name', port: '', extra: 'root' }],
        ['IPMI over HTTPS', { kind: 'web', label: 'IPMI', via: '*oob', port: '', extra: '', user: 'ADMIN' }],
      ],
      CVM: [
        ['SSH as admin', { kind: 'ssh', label: '', via: 'CVM', port: '', extra: 'admin' }],
        ['SSH as nutanix', { kind: 'ssh', label: '', via: 'CVM', port: '', extra: 'nutanix' }],
        ['Prism over HTTPS', { kind: 'web', label: 'Prism Element', via: 'name', port: '9440', extra: '', user: PRISM_USER }],
        ['SCP as nutanix', { kind: 'scp', label: '', via: 'CVM', port: '', extra: 'nutanix' }],
      ],
    };
    const groups = kindsOf.map((k) => {
      const xs = of(k),
        roles = uniq(xs.flatMap((x) => Object.values(x.roles || {}))),
        oob = roles.find((r) => /IPMI|iDRAC|iLO|BMC/i.test(r));
      const vias = [{ v: 'name', t: 'Its name' }].concat(
        roles.map((r) => ({ v: r, t: 'Its ' + r + ' address' })),
        uniq(T[k].map((r) => r.via).filter((v) => /^(pat|fix):/.test(v))).map((v) => ({ v, t: v.startsWith('pat:') ? v.slice(4).replace('{name}', '<name>') : v.slice(4) + ' (the same for all)' })),
      );
      const rows = T[k].map((r, i) => {
        const pb = r.port !== '' && !(+r.port >= 1 && +r.port <= 65535),
          miss = xs.filter((x) => !hostOf(x, r.via)).map((x) => x.name);
        if (pb) bad = true;
        const ex =
          xs
            .slice(0, 2)
            .map((x) => {
              const w = res(x, r);
              return x.name + ': ' + (wayCmd(w) || wayLink(w) || 'no address') + (w.user ? ' as ' + w.user : '');
            })
            .join('   ·   ') + (xs.length > 2 ? '   ·   …' : '');
        return {
          al: 'Every ' + k + ', ' + wayName(r),
          kind: r.kind,
          onKind: (e) =>
            setT(k, (l) => {
              l[i] = { ...l[i], kind: e.target.value, port: '', extra: WAYS[e.target.value][3] || '' };
              return l;
            }),
          label: r.label,
          labelPh: WAYS[r.kind][0],
          onLabel: (e) =>
            setT(k, (l) => {
              l[i].label = e.target.value.slice(0, 40);
              return l;
            }),
          via: r.via,
          onVia: (e) =>
            setT(k, (l) => {
              l[i].via = e.target.value;
              return l;
            }),
          port: r.port,
          portPh: String(WAYS[r.kind][1] || ''),
          onPort: (e) =>
            setT(k, (l) => {
              l[i].port = e.target.value.replace(/\D/g, '').slice(0, 5);
              return l;
            }),
          extra: r.extra,
          extraPh: WAYS[r.kind][3] || '',
          extraLabel: WAYS[r.kind][2] || 'nothing else',
          extraHead: WAYS[r.kind][2] || 'Nothing else',
          onExtra: (e) =>
            setT(k, (l) => {
              l[i].extra = e.target.value.slice(0, 120);
              return l;
            }),
          hasUser: r.kind === 'web',
          user: r.user || '',
          onUser: (e) =>
            setT(k, (l) => {
              l[i].user = e.target.value.slice(0, 120);
              return l;
            }),
          del: () => setT(k, (l) => l.filter((_, j) => j !== i)),
          preview: pb ? 'The port is from 1 to 65535.' : ex + (miss.length ? '. No address for ' + miss.join(', ') + ': left out for ' + (miss.length === 1 ? 'it' : 'them') + '.' : ''),
          fg: pb ? '#9b1219' : '#2a1210',
        };
      });
      const pre = (PRE[k] || [['SSH as root', { kind: 'ssh', label: '', via: 'name', port: '', extra: 'root' }]]).map(([label, r]) => {
        const rr = { ...r, via: r.via === '*oob' ? oob || 'name' : r.via },
          has = T[k].some((x) => x.kind === rr.kind && x.via === rr.via && String(x.port) === String(rr.port));
        return { label: 'Add ' + label, has, add: () => setT(k, (l) => l.concat(rr)) };
      });
      const differ = xs.filter((x) => norm(x.access) !== norm(T[k].map((r) => res(x, r)))).map((x) => x.name);
      return {
        kind: k,
        title: 'Every ' + k + ' (' + xs.length + ')',
        vias,
        rows,
        none: rows.length ? '' : 'None yet.',
        pre,
        add: () => setT(k, (l) => l.concat({ kind: 'ssh', label: '', via: 'name', port: '', extra: 'root' })),
        diff:
          s.paT && differ.length
            ? 'Saving gives ' + (differ.length === xs.length ? 'all of them' : differ.join(', ')) + ' exactly these. A link of another kind, set in a part itself, is kept.'
            : !s.paT && differ.length > 1 && differ.length < xs.length
              ? 'Today ' + differ.join(', ') + ' differ from ' + xs[0].name + ', shown here.'
              : '',
      };
    });
    this.paBad = bad;
    this.paSave = s.paT
      ? () =>
          Object.fromEntries(
            parts.map((x) => [
              x.id,
              T[x.kind]
                .map((r) => res(x, r))
                .filter((w) => w.host)
                .concat((x.access || []).filter((w) => w.kind === 'other')),
            ]),
          )
      : null;
    return {
      on: true,
      types: WAY_KINDS.filter((o) => o.v !== 'other'),
      groups,
      help: 'The same for every part of a kind: set it once. Each part gets it with its own address: its name, or its address for a role such as IPMI. Saved with the cluster.',
    };
  }
  // The versions it runs: the usual products of its type first
  vers() {
    const d = this.state.d,
      list = d.vers || [],
      setV = (f) => this.setState((z) => ({ d: { ...z.d, vers: f((z.d.vers || []).map((x) => ({ ...x }))) }, del: false }));
    const usual = verUsual(d),
      used = list.map((x) => x.p),
      opts = VER_PRODUCTS.map((p) => ({ v: p, t: p }));
    this.verBad = list.some((x) => !x.v.trim() || verBad(x.v)) || uniq(used).length < used.length;
    return {
      vrows: list.map((x, i) => ({
        id: 'ver' + i,
        p: x.p,
        onP: (e) =>
          setV((l) => {
            l[i].p = e.target.value;
            return l;
          }),
        v: x.v,
        onV: (e) =>
          setV((l) => {
            l[i].v = e.target.value.slice(0, 40);
            return l;
          }),
        pl: 'Product ' + (i + 1),
        vl: 'Version of ' + x.p,
        err: !x.v.trim()
          ? 'Type the version, such as ' + (VER_HINT[x.p] || '7.0.1')
          : verBad(x.v)
            ? 'Letters, digits, dots, spaces and - _ + ( ) only'
            : used.indexOf(x.p) !== i
              ? x.p + ' is already above'
              : '',
        ph: VER_HINT[x.p] || '',
        del: () => setV((l) => l.filter((_, j) => j !== i)),
        dl: 'Remove ' + x.p,
      })),
      vopts: opts,
      vnone: !list.length,
      vquick: usual.filter((p) => !used.includes(p)).map((p) => ({ label: 'Add ' + p, add: () => setV((l) => l.concat({ p, v: '' })) })),
      vadd: () => setV((l) => l.concat({ p: VER_PRODUCTS.find((p) => !used.includes(p)) || 'Other', v: '' })),
      vhelp: usual.length ? 'For ' + (d.kind || 'this type') + ': ' + usual.join(' and ') + '.' : 'Choose the product, then type its version.',
      vaddLabel: list.length ? 'Add another version' : 'Add a version',
    };
  }
  // How to access it: web page, SSH, SCP, RDP, VNC, Telnet, or any other link
  ways() {
    const d = this.state.d,
      list = d.access || [],
      setW = (f) => this.setState((z) => ({ d: { ...z.d, access: f(z.d.access || []) }, del: false }));
    const at = (i, o) => setW((l) => l.map((w, j) => (j === i ? { ...w, ...o } : w))),
      hosts = uniq((d.fqdns || []).concat(d.ips || []));
    const found = foundWays({ ...d, access: list, ips: d.ips || [], fqdns: d.fqdns || [] }),
      roleIp = (r) => Object.keys(d.roles || {}).find((ip) => d.roles[ip] === r && (d.ips || []).includes(ip)),
      same = (a, b) => a.kind === b.kind && (a.host || '').trim() === b.host && wayPort(a) === wayPort(b) && (a.extra || '').trim() === b.extra,
      usual = usualWaysOf(d.kind, (d.fqdns || [])[0] || '', roleIp(d.kind === 'CVM' ? 'CVM' : 'Cluster virtual IP') || (d.ips || [])[0] || '').filter((w) => !list.some((a) => same(a, w)));
    return {
      kinds: WAY_KINDS,
      hosts,
      ways: list.map((w, i) => {
        const link = wayLink(w),
          cmd = wayCmd(w),
          bad = w.port !== '' && w.port != null && !(+w.port >= 1 && +w.port <= 65535);
        return {
          hid: 'way' + i,
          gl: 'Access ' + (i + 1) + ', ' + wayName(w),
          kind: w.kind,
          onKind: (e) => at(i, { kind: e.target.value, port: '', extra: '' }),
          label: w.label || '',
          labelPh: WAYS[w.kind][0],
          onLabel: (e) => at(i, { label: e.target.value.slice(0, 40) }),
          isUrl: w.kind === 'other',
          notUrl: w.kind !== 'other',
          url: w.url || '',
          onUrl: (e) => at(i, { url: e.target.value.trim().slice(0, 300) }),
          host: w.host || '',
          onHost: (e) => at(i, { host: e.target.value.trim() }),
          port: w.port === '' || w.port == null ? '' : String(w.port),
          onPort: (e) => at(i, { port: e.target.value.replace(/\D/g, '').slice(0, 5) }),
          extraLabel: WAYS[w.kind][2] || 'Nothing else',
          extra: w.extra || '',
          extraPh: WAYS[w.kind][3] || '',
          onExtra: (e) => at(i, { extra: e.target.value.slice(0, 120) }),
          hasUser: w.kind === 'web',
          user: w.user || '',
          onUser: (e) => at(i, { user: e.target.value.slice(0, 120) }),
          preview: bad
            ? 'The port is from 1 to 65535.'
            : link
              ? cmd
                ? cmd
                : link
              : w.kind === 'other'
                ? 'A link that starts with its kind, such as spice:// or https://.'
                : 'Give the address to open.',
          fg: link && !bad ? '#2a1210' : '#9b1219',
          del: () => setW((l) => l.filter((_, j) => j !== i)),
          delAl: 'Remove the access ' + wayName(w),
        };
      }),
      addWay: () => {
        setW((l) => l.concat({ kind: list.length ? 'ssh' : 'web', label: '', host: hosts[0] || '', port: '', extra: '', url: '' }));
        setTimeout(() => {
          const f = document.getElementById('way' + list.length + '-k');
          if (f) f.focus();
        });
      },
      found: found.length + usual.length > 0,
      foundText: usual.length ? 'Usual for ' + d.kind + (found.length ? ', then open at the last scan:' : ':') : 'The last scan found these open on its addresses:',
      foundWays: usual
        .map((w) => ({ name: wayName(w) + (w.kind === 'ssh' ? ' ' + w.extra + '@' : ' ') + w.host + (w.port ? ':' + w.port : ''), add: () => setW((l) => l.concat(w)) }))
        .concat(found.map((w) => ({ name: wayName(w) + (w.port ? ' ' + w.port : ''), add: () => setW((l) => l.concat(w)) }))),
      waysBad: list.some((w) => !wayLink(w) || (w.port !== '' && w.port != null && !(+w.port >= 1 && +w.port <= 65535))),
    };
  }
  groups() {
    return this.state.groups.filter((g) => g.ids.length).map((g) => ({ ids: g.ids, need: Math.max(1, Math.min(g.need, g.ids.length)), k: g.k }));
  }
  net() {
    const nx = isNx(S.elements.find((x) => x.id === this.state.d.part));
    return this.state.d.net.map((v) => ({ ...v, name: v.name.trim(), mode: nx ? nxMode(v.mode) : v.mode, nics: v.nics.filter((n) => n.sw) }));
  }
  // Redundancy groups, what it is part of, and its network
  extra(others) {
    const s = this.state,
      d = s.d,
      nm = (id) => (S.elements.find((x) => x.id === id) || {}).name || 'Unknown';
    const setG = (i, o) => this.setState((z) => ({ groups: z.groups.map((g, j) => (j === i ? { ...g, ...o } : g)), del: false }));
    const setNet = (f) => this.setState((z) => ({ d: { ...z.d, net: f(z.d.net) }, del: false })),
      setV = (i, o) => setNet((n) => n.map((v, j) => (j === i ? { ...v, ...o } : v))),
      setN = (i, k, o) => setNet((n) => n.map((v, j) => (j === i ? { ...v, nics: v.nics.map((x, m) => (m === k ? { ...x, ...o } : x)) } : v)));
    const switches = others.filter((x) => /switch|network|router|fabric/i.test(x.kind)).sort(byName);
    // A port used by another component, or twice in this form, is refused here too, as in New cluster and by the server
    const busy = new Map();
    others.forEach((x) => (x.net || []).forEach((v) => v.nics.forEach((n) => n.sw && n.port && busy.set(n.sw + '|' + n.port.trim().toLowerCase(), x.name + ' (' + n.nic + ')'))));
    const here = {};
    d.net.forEach((v) =>
      v.nics.forEach((n) => {
        if (n.sw && n.port.trim()) {
          const key = n.sw + '|' + n.port.trim().toLowerCase();
          here[key] = (here[key] || 0) + 1;
        }
      }),
    );
    const portErrOf = (n) => {
      if (!n.sw || !n.port.trim()) return '';
      const key = n.sw + '|' + n.port.trim().toLowerCase();
      return here[key] > 1 ? n.port.trim() + ' is used twice in this form' : busy.has(key) ? n.port.trim() + ' on ' + nm(n.sw) + ' is already used by ' + busy.get(key) : '';
    };
    this.portBad = d.net.some((v) => v.nics.some((n) => portErrOf(n)));
    return {
      partOpts: others
        .filter((x) => !x.part)
        .sort(byName)
        .map((x) => ({ id: x.id, name: x.name + ', ' + x.kind })),
      part: d.part,
      onPart: (e) => this.setState((z) => ({ d: { ...z.d, part: e.target.value }, del: false })),
      groups: s.groups.map((g, i) => ({
        hid: 'g' + i,
        title: 'Group ' + (i + 1),
        need: String(Math.min(g.need, Math.max(1, g.ids.length))),
        needs: Array.from({ length: Math.max(1, g.ids.length) }, (_, n) => String(n + 1)),
        onNeed: (e) => setG(i, { need: +e.target.value }),
        size: 'of these ' + g.ids.length,
        members: g.ids.map((id) => ({ name: nm(id), label: 'Remove ' + nm(id) + ' from group ' + (i + 1), remove: () => setG(i, { ids: g.ids.filter((x) => x !== id) }) })),
        hasMembers: g.ids.length > 0,
        ...this.adds(g, i, others, setG),
        k: g.k,
        onK: (e) => setG(i, { k: e.target.value }),
        say: g.ids.length
          ? g.ids.length - Math.min(g.need, g.ids.length)
            ? 'With ' + (g.ids.length - Math.min(g.need, g.ids.length)) + ' down it works with limits. With more down it ' + (g.k === 'stop' ? 'stops.' : 'still works, with limits.')
            : 'With any one down it ' + (g.k === 'stop' ? 'stops.' : 'works with limits.')
          : 'Add the members, such as the CVMs of a cluster.',
        rl: 'Remove group ' + (i + 1),
        remove: () => this.setState((z) => ({ groups: z.groups.filter((_, j) => j !== i) })),
      })),
      addGroup: () => this.setState((z) => ({ groups: z.groups.concat({ ids: [], need: 1, k: 'stop' }) })),
      vs: d.net.map((v, i) => {
        const sw = [...new Set(v.nics.map((n) => n.sw).filter(Boolean))],
          nxNode = isNx(S.elements.find((x) => x.id === d.part));
        return {
          hid: 'v' + i,
          name: v.name,
          onName: (e) => setV(i, { name: e.target.value.slice(0, 30) }),
          use: v.use,
          onUse: (e) => setV(i, { use: e.target.value.slice(0, 60) }),
          bond: v.bond,
          onBond: (e) => setV(i, { bond: e.target.value.slice(0, 30) }),
          mode: nxNode ? nxMode(v.mode) : v.mode,
          modes: nxNode ? NX_MODES.map(([m, t]) => ({ v: m, t })) : MODES.map((m) => ({ v: m, t: m })),
          ovs: nxNode ? 'OVS bridge ' + brOf(v.name) + ', its uplink bond ' + (v.bond || brOf(v.name) + '-up') : '',
          onMode: (e) => setV(i, { mode: e.target.value }),
          k: v.stop ? 'stop' : 'limit',
          onK: (e) => setV(i, { stop: e.target.value === 'stop' }),
          nics: v.nics.map((n, k) => ({
            portErr: portErrOf(n),
            hid: 'v' + i + 'n' + k,
            nic: n.nic,
            onNic: (e) => setN(i, k, { nic: e.target.value.slice(0, 20) }),
            sw: n.sw,
            onSw: (e) => setN(i, k, { sw: e.target.value }),
            port: n.port,
            onPort: (e) => setN(i, k, { port: e.target.value.slice(0, 60) }),
            nl: 'NIC ' + (k + 1) + ' of ' + (v.name || 'this vswitch'),
            rl: 'Remove NIC ' + (k + 1) + ' of ' + (v.name || 'this vswitch'),
            remove: () => setV(i, { nics: v.nics.filter((_, m) => m !== k) }),
          })),
          switches: switches.map((x) => ({ id: x.id, name: x.name })),
          addNic: () => setV(i, { nics: v.nics.concat({ nic: 'eth' + v.nics.length, sw: '', port: '' }) }),
          rl: 'Remove vswitch ' + (v.name || i + 1),
          remove: () => setNet((n) => n.filter((_, j) => j !== i)),
          risk: !sw.length
            ? 'Choose the switch of each NIC.'
            : v.nics.length === 1
              ? 'One NIC: this vswitch is down if ' + nm(sw[0]) + ' or its port fails.'
              : sw.length === 1
                ? 'All NICs go to ' + nm(sw[0]) + ': that switch is a single point of failure.'
                : 'It survives the loss of one switch.',
          bg: sw.length > 1 && v.nics.length > 1 ? '#e2f4e8' : '#ffe2a3',
          fg: sw.length > 1 && v.nics.length > 1 ? '#0f4d27' : '#4a2f00',
        };
      }),
      noSwitch: !switches.length ? 'Add your switches as components first, with the type Switch.' : '',
      ...this.cards(),
      addVs: () =>
        setNet((n) =>
          n.concat({
            name: 'vs' + n.length,
            use: '',
            bond: 'br' + n.length + '-up',
            mode: isNx(S.elements.find((x) => x.id === d.part)) ? 'active-backup' : 'Active-backup',
            stop: !n.length,
            nics: [
              { nic: 'eth' + 2 * n.length, sw: '', port: '' },
              { nic: 'eth' + (2 * n.length + 1), sw: '', port: '' },
            ],
          }),
        ),
    };
  }
  netMode() {
    const s = this.state,
      d = s.d;
    return s.netMode || ((d.net || []).length ? 'ports' : s.cards !== null && s.cards.length ? 'cards' : PHYSICAL.test(d.kind || '') ? 'ports' : 'cards');
  }
  cardList() {
    const s = this.state,
      d = s.d;
    return s.cards !== null ? s.cards : cardsFrom(d.ips, d.roles);
  }
  cards() {
    const s = this.state,
      d = s.d,
      mode = this.netMode(),
      list = this.cardList(),
      setC = (f) => this.setState({ cards: f(list.map((x) => ({ ...x }))), del: false });
    const subName = (id) => {
      const x = S.subnets.find((k) => k.id === id);
      return x ? x.name + ' ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') : '';
    };
    const nics = list.map((x) => x.nic.trim().toLowerCase());
    const errOf = (x, i) =>
      !x.nic.trim()
        ? 'Give the card a name, such as eth0'
        : nics.indexOf(x.nic.trim().toLowerCase()) !== i
          ? x.nic.trim() + ' is there twice'
          : x.ip && !d.ips.includes(x.ip)
            ? x.ip + ' is no longer one of its addresses'
            : x.ip && x.subnet && (subOfIp(x.ip) || {}).id !== x.subnet
              ? x.ip + ' is not in ' + subName(x.subnet)
              : x.vmode === 'trunk' && vlanList(x.vtext != null ? x.vtext : (x.vlans || []).join(',')) === null
                ? 'A VLAN is a number from 1 to 4094, such as 100, 200-205'
                : x.vmode === 'trunk' && !(x.tagged || []).filter((t) => t !== x.subnet).length && !(vlanList(x.vtext != null ? x.vtext : (x.vlans || []).join(',')) || []).length
                  ? 'A trunk carries at least one other subnet: tick it, or type its VLAN'
                  : '';
    // a cluster has no network of its own: the network of its nodes, edited on Network of the nodes
    const nodes = S.elements.filter((x) => x.part === this.id && (x.net || []).length).sort(byName),
      isCl = S.elements.some((x) => x.part === this.id) && !(d.net || []).length;
    const swName = (id) => (S.elements.find((x) => x.id === id) || {}).name || 'unknown switch';
    const clNet = !nodes.length
      ? []
      : nodes[0].net.map((v) => ({
          name: v.name + (v.use ? ', ' + v.use : ''),
          how: (v.mode || 'No bond') + (v.bond ? ', bond ' + v.bond : ''),
          nics: v.nics.map(
            (k) =>
              k.nic +
              ' → ' +
              swName(k.sw) +
              ': ' +
              nodes
                .map((x) => {
                  const w = (x.net || []).find((y) => y.name === v.name),
                    n = w && w.nics.find((z) => z.nic === k.nic);
                  return (n && n.port) || '—';
                })
                .join(', '),
          ),
        }));
    this.cardBad = !isCl && mode === 'cards' && list.some((x, i) => errOf(x, i));
    return {
      isCl,
      notCl: !isCl,
      clNet,
      clNone: isCl && !nodes.length,
      clNetHelp: nodes.length ? 'The same on its ' + nOf(nodes.length, 'node', 'nodes') + ' (' + nodes.map((x) => x.name).join(', ') + '); the ports are listed node by node, in that order.' : '',
      editNodesNet: () => {
        S.netOf = this.id;
      },
      netCards: mode === 'cards',
      netPorts: mode === 'ports',
      pickCards: () => this.setState({ netMode: 'cards' }),
      pickPorts: () => this.setState({ netMode: 'ports' }),
      cardsHelp: 'A virtual machine or an appliance, such as Prism Central, vCenter, NDB or a CVM: each network card is in a subnet, with its address there.',
      portsHelp: 'A physical server, such as a node or a host: each vswitch, its bond, and the switch port of each NIC.',
      crows: list.map((x, i) => ({
        hid: 'card' + i,
        nic: x.nic,
        onNic: (e) =>
          setC((l) => {
            l[i].nic = e.target.value.trim().slice(0, 20);
            return l;
          }),
        nl: 'Name of network card ' + (i + 1),
        sub: x.subnet,
        onSub: (e) =>
          setC((l) => {
            l[i].subnet = e.target.value;
            if (l[i].ip && (subOfIp(l[i].ip) || {}).id !== e.target.value) l[i].ip = d.ips.find((ip) => (subOfIp(ip) || {}).id === e.target.value) || '';
            return l;
          }),
        sl: 'Subnet of ' + (x.nic || 'card ' + (i + 1)),
        ip: x.ip,
        onIp: (e) =>
          setC((l) => {
            l[i].ip = e.target.value;
            if (e.target.value) l[i].subnet = (subOfIp(e.target.value) || {}).id || l[i].subnet;
            return l;
          }),
        il: 'Address of ' + (x.nic || 'card ' + (i + 1)),
        ips: [{ v: '', t: 'No address of its own here' }].concat(d.ips.filter(isV4).map((ip) => ({ v: ip, t: ip + ((d.roles || {})[ip] ? ', ' + d.roles[ip] : '') }))),
        vmode: x.vmode || 'access',
        onVmode: (e) =>
          setC((l) => {
            l[i].vmode = e.target.value;
            if (e.target.value === 'trunk') {
              l[i].tagged = l[i].tagged || [];
              l[i].vtext = l[i].vtext || '';
            }
            return l;
          }),
        trunk: x.vmode === 'trunk',
        tlist: S.subnets
          .filter((k) => k.id !== x.subnet)
          .sort((a, b) => (a.vlan || 9999) - (b.vlan || 9999) || byName(a, b))
          .map((k) => ({
            t: k.name + ' ' + k.cidr + (k.vlan ? ', VLAN ' + k.vlan : ''),
            on: (x.tagged || []).includes(k.id),
            flip: () =>
              setC((l) => {
                const t = l[i].tagged || [];
                l[i].tagged = t.includes(k.id) ? t.filter((z) => z !== k.id) : t.concat(k.id);
                return l;
              }),
          })),
        tnone: S.subnets.filter((k) => k.id !== x.subnet).length === 0,
        vtext: h(Values, {
          id: 'cr-v-' + i,
          one: 'Other VLAN of ' + (x.nic || 'card ' + (i + 1)),
          many: 'Other VLANs of ' + (x.nic || 'card ' + (i + 1)),
          add: 'Add a VLAN',
          list: split(x.vtext != null ? x.vtext : (x.vlans || []).join(',')),
          onList: (v) =>
            setC((l) => {
              l[i].vtext = v.join(', ');
              return l;
            }),
          clean: (v) => v.replace(/[^0-9-]/g, '').slice(0, 9),
          most: 30,
          width: 110,
          small: true,
          ph: '200-205',
          wrong: (v) => (vlanList(v) ? '' : v + ' is not a VLAN.'),
        }),
        native: (() => {
          const n = S.subnets.find((k) => k.id === x.subnet);
          return n ? n.name + (n.vlan ? ' (VLAN ' + n.vlan + ')' : '') + ' untagged' : 'no untagged subnet';
        })(),
        tagText: (() => {
          const t = S.subnets.filter((k) => (x.tagged || []).includes(k.id)),
            v = vlanList(x.vtext != null ? x.vtext : (x.vlans || []).join(','));
          return t.length || (v && v.length)
            ? t
                .map((k) => k.name + (k.vlan ? ' (VLAN ' + k.vlan + ')' : ''))
                .concat((v || []).map((n) => 'VLAN ' + n))
                .join(', ') + ' tagged'
            : 'no tagged subnet yet';
        })(),
        err: errOf(x, i),
        del: () => setC((l) => l.filter((_, j) => j !== i)),
        dl: 'Remove ' + (x.nic || 'network card ' + (i + 1)),
      })),
      csubs: [{ v: '', t: 'In none of the subnets of ' + S.app }].concat(S.subnets.map((x) => ({ v: x.id, t: x.name + ' ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') }))),
      cnone: !list.length,
      addCard: () =>
        setC((l) => {
          let k = 0;
          while (l.some((x) => x.nic === 'eth' + k)) k++;
          return l.concat({ nic: 'eth' + k, role: '', ip: '', subnet: '', vs: '' });
        }),
      fillCards: () => this.setState({ cards: cardsFrom(d.ips, d.roles) }),
      canFill: d.ips.some(isV4),
    };
  }
  constructor(p) {
    super(p);
    const c = S.elements.find((x) => x.id === S.compEdit);
    this.old = c || null;
    this.id = c ? c.id : 'new component';
    const uses = (x) => x.deps.find((d) => d.id === this.id),
      needs = Object.fromEntries((c ? c.deps : []).filter((d) => d.id).map((d) => [d.id, d.k])),
      used = Object.fromEntries(S.elements.filter((x) => c && uses(x)).map((x) => [x.id, uses(x).k]));
    this.first = { needs: { ...needs }, used: { ...used } };
    this.state = {
      d: c
        ? {
            ...c,
            net: (c.net || []).map((v) => ({ ...v, nics: v.nics.map((n) => ({ ...n })) })),
            part: c.part || '',
            vers: versOf(c),
            region: (c.meta || {}).region || '',
            lvPc: (c.meta || {}).pc || '',
            lvVc: (c.meta || {}).vc || '',
            lvMg: (c.meta || {}).mgmt || '',
            team: c.team || '',
          }
        : { name: '', kind: '', desc: '', env: '', fqdns: [], ips: [], restricted: false, all: '', deps: [], net: [], part: '', vers: [], region: '', lvPc: '', lvVc: '', lvMg: '', team: '' },
      groups: c ? c.deps.filter((d) => d.ids).map((d) => ({ ...d, ids: [...d.ids] })) : [],
      needs,
      used,
      tab: 'needs',
      lq: '',
      add: null,
      aq: '',
      fqErr: '',
      ipErr: '',
      del: false,
      busy: false,
      netMode: null,
      cards: c && (c.meta || {}).vnics ? c.meta.vnics.map((x) => ({ ...x })) : null,
    };
  }
  // every component as it would be once saved
  // Who can be a member. An AHV cluster (Prism Element) keeps its nodes and CVMs in its own subnets; a vSphere cluster may stretch
  // over two sites (vSphere Metro Storage Cluster), so other subnets are listed too, marked. Parts of another component are left out.
  adds(g, i, others, setG) {
    const s = this.state,
      d = s.d,
      subOf = (ip) =>
        S.subnets.find((x) => {
          const c = cidrOf(x.cidr);
          return c && isV4(ip) && ip2n(ip) >= c.lo && ip2n(ip) <= c.hi;
        });
    const mine = new Set(
      d.ips
        .concat(...g.ids.map((id) => (S.elements.find((x) => x.id === id) || { ips: [] }).ips))
        .map(subOf)
        .filter(Boolean)
        .map((x) => x.id),
    );
    const inMine = (x) =>
        x.ips.some((ip) => {
          const n = subOf(ip);
          return n && mine.has(n.id);
        }),
      ahv = d.kind === 'AHV cluster',
      vmw = d.kind === 'VMware cluster',
      wide = (s.wide || {})[i];
    // a cluster is never a member of another cluster's group
    const base = others.filter((x) => !g.ids.includes(x.id) && (!x.part || x.part === this.id) && !((ahv || vmw) && mainIn(CFG.type, x.kind) === 'Clusters'));
    const list = ahv && mine.size && !wide ? base.filter(inMine) : base,
      names = S.subnets
        .filter((x) => mine.has(x.id))
        .map((x) => x.name + ' ' + x.cidr)
        .join(', ');
    const hidden = base.length - list.length;
    return {
      adds: list
        .sort((a, b) => (vmw ? (inMine(b) ? 1 : 0) - (inMine(a) ? 1 : 0) : 0) || byName(a, b))
        .map((x) => ({ id: x.id, name: x.name + ', ' + x.kind + (vmw && mine.size && !inMine(x) ? ', other subnet (Metro)' : '') })),
      onAdd: (e) => e.target.value && setG(i, { ids: g.ids.concat(e.target.value) }),
      addNote: ahv
        ? !mine.size
          ? 'Give the cluster its address first: then only the components in its subnets are listed.'
          : wide
            ? 'All components are listed, also outside ' + names + '.'
            : 'Only the components in the subnets of this cluster: ' +
              names +
              '. An AHV cluster keeps its nodes and CVMs together.' +
              (hidden ? ' ' + nOf(hidden, 'other component is', 'other components are') + ' not listed.' : '')
        : vmw && mine.size
          ? 'Components of other subnets are listed too, marked “other subnet (Metro)”: a vSphere Metro Storage Cluster stretches over two sites.'
          : '',
      canWiden: ahv && mine.size > 0,
      widenLabel: wide ? 'Only its subnets' : 'Show all components',
      widen: () => this.setState((z) => ({ wide: { ...(z.wide || {}), [i]: !wide } })),
    };
  }
  draft() {
    const s = this.state,
      mine = {
        ...s.d,
        id: this.id,
        deps: Object.entries(s.needs)
          .map(([id, k]) => ({ id, k }))
          .concat(this.groups()),
        net: this.net(),
      },
      rest = S.elements.filter((x) => x.id !== this.id).map((x) => ({ ...x, deps: x.deps.filter((d) => d.id !== this.id).concat(s.used[x.id] ? { id: this.id, k: s.used[x.id] } : []) }));
    return rest.concat(mine);
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      up = (o) => this.setState((z) => ({ d: { ...z.d, ...o }, del: false })),
      draft = this.draft(),
      links = linksOf(draft),
      side = s.tab,
      put = (o) => this.setState((z) => ({ [side]: { ...z[side], ...o }, del: false })),
      off = (id) =>
        this.setState((z) => {
          const n = { ...z[side] };
          delete n[id];
          return { [side]: n, del: false };
        });
    const all = (id) => (side === 'needs' ? links.find((l) => l.all && l.a === this.id && l.b === id) : links.find((l) => l.all && l.b === this.id && l.a === id)),
      others = S.elements.filter((x) => x.id !== this.id),
      lq = s.lq.trim().toLowerCase();
    const usedF = new Set(others.flatMap((x) => (x.fqdns || []).map((f) => f.toLowerCase()))),
      usedI = new Set(others.flatMap((x) => x.ips || []));
    const taken = others.some((x) => x.name.toLowerCase() === d.name.trim().toLowerCase()),
      loop = loopsOf(draft, links).find((g) => g.includes(this.id)),
      label = (id) => (id === this.id ? d.name.trim() || 'this component' : (draft.find((x) => x.id === id) || {}).name),
      count = (k) => Object.keys(s[k]).length;
    const addFq = (t) => {
      const l = split(t),
        bad = l.filter((x) => !isFqdn(x));
      up({ fqdns: uniq(d.fqdns.concat(l.filter(isFqdn).map((x) => x.toLowerCase()))) });
      this.setState({ fqErr: bad.length ? (bad.some(isIp) ? bad.find(isIp) + ' is an IP address. Add it below.' : 'Enter the full name, such as web01.myhomelab.local.') : '' });
    };
    const addIp = (t) => {
      const l = split(t),
        bad = l.filter((x) => !isIp(x));
      up({ ips: uniq(d.ips.concat(l.filter(isIp).map((x) => x.toLowerCase()))) });
      this.setState({ ipErr: bad.length ? 'Not an IP address: ' + bad.join(', ') : '' });
    };
    const chipsOf = (k) => d[k].map((name) => ({ name, label: 'Remove ' + name, remove: () => up({ [k]: d[k].filter((x) => x !== name) }) })),
      done = () => go(S.compBack === 'CompPage' && !S.elements.some((x) => x.id === S.compId) ? 'CompAdmin' : S.compBack);
    const rows = others
      .slice()
      .sort((x, y) => (this.first[side][y.id] ? 1 : 0) - (this.first[side][x.id] ? 1 : 0) || byName(x, y))
      .filter((x) => !lq || compText(x).includes(lq) || s[side][x.id])
      // The parts of a component (nodes, CVMs, workers) are reached through it: hidden unless asked for, ticked or searched
      .filter((x) => !x.part || s.showParts || !!lq || s[side][x.id] || all(x.id))
      .map((x) => {
        const own = s[side][x.id],
          l = !own && all(x.id),
          on = !!own || !!l;
        return {
          hid: 'l-' + x.id,
          name: x.name,
          sub: x.kind + (l ? (side === 'needs' ? '. Everything depends on it' : '. It depends on this one, like everything') : ''),
          on,
          locked: !!l,
          bg: on ? '#fde8e6' : '#f8f0ef',
          k: own || (l ? l.k : 'stop'),
          sl: side === 'needs' ? 'Without ' + x.name : x.name + ' without this one',
          flip: () => (own ? off(x.id) : put({ [x.id]: 'stop' })),
          onK: (e) => put({ [x.id]: e.target.value }),
        };
      });
    return {
      title: this.old ? 'Edit ' + this.old.name : 'New component',
      name: d.name,
      onName: (e) => up({ name: e.target.value.slice(0, 80) }),
      taken: taken ? 'Another component already has this name.' : '',
      kind: d.kind,
      kindText: d.kind || 'Choose a type',
      kindIcon: d.kind ? icon(d.kind, 20) : null,
      kindOpen: !!this.state.kindOpen,
      toggleKind: () => this.setState({ kindOpen: !this.state.kindOpen }),
      kindMenu: this.state.kindOpen
        ? h(CatMenu, {
            id: 'ck-m',
            cfg: CFG.type,
            t: RED_T,
            taken: d.kind ? [d.kind] : [],
            pick: (k) => {
              up({ kind: k });
              this.setState({ kindOpen: false });
              setTimeout(() => {
                const b = document.getElementById('ck');
                b && b.focus();
              });
            },
            create: () => {},
          })
        : null,
      env: d.env,
      onEnv: (e) => up({ env: e.target.value }),
      team: d.team || '',
      onTeam: (e) => up({ team: e.target.value }),
      teamOpts: [{ v: '', t: 'No team' }].concat(S.teams.map((t) => ({ v: t.id, t: t.name }))),
      hasTeams: S.teams.length > 0,
      teamHelp: ((this.old || {}).meta || {}).src ? 'Its team and the admins see it.' : 'It owns it: on the map, the other teams see it locked.',
      // Environments lists the servers the accounts of the vault open; a component is listed there when asked
      envRowShow: !this.envRowHas(),
      envRow: this.envRowOn(),
      toggleEnvRow: () => this.setState({ envRow: !this.envRowOn() }),
      envRowHelp: this.envRowHas()
        ? ''
        : (d.fqdns || [])[0] || d.name.trim()
          ? 'As ' + ((d.fqdns || [])[0] || d.name.trim()) + ((d.ips || [])[0] ? ', ' + d.ips[0] : '') + ', in ' + (d.env || S.envNames[0] || 'the first environment')
          : '',
      desc: d.desc,
      onDesc: (e) => up({ desc: e.target.value.slice(0, 300) }),
      fqdns: chipsOf('fqdns'),
      ips: chipsOf('ips'),
      fqErr: s.fqErr,
      ipErr: s.ipErr,
      // 2.0b: a server already on another component is not offered again
      cfqdn: this.combo(
        'cfqdn',
        S.servers.filter((x) => !d.fqdns.includes(x.f) && !usedF.has(x.f.toLowerCase()) && !split(x.ip).some((i) => usedI.has(i))).map(srvOpt),
        (id) => {
          const x = S.servers.find((v) => v.id === id);
          up({ fqdns: uniq(d.fqdns.concat(x.f)), ips: uniq(d.ips.concat(split(x.ip).filter(isIp))) });
          this.setState({ fqErr: '' });
        },
        addFq,
        '',
        'Add',
      ),
      cip: this.combo(
        'cip',
        S.servers
          .flatMap((x) =>
            split(x.ip)
              .filter(isIp)
              .map((i) => ({ id: i, name: i, sub: x.f })),
          )
          .filter((x) => !d.ips.includes(x.id) && !usedI.has(x.id) && !usedF.has(x.sub.toLowerCase())),
        addIp,
        addIp,
        '',
        'Add',
      ),
      visAll: !d.restricted,
      visAllText: this.old && (this.old.meta || {}).src ? (d.team && teamName(d.team) ? 'The team ' + teamName(d.team) : 'Its team, once it has one') + ', and the admins' : 'Everyone', // 2.5e: what a reading added
      visAdm: d.restricted,
      setAll: () => up({ restricted: false }),
      setAdm: () => up({ restricted: true }),
      tabs: [
        ['needs', 'It depends on'],
        ['used', 'It is used by'],
      ].map(([id, n]) => ({
        name: n + (count(id) ? ', ' + count(id) : ''),
        on: side === id,
        bg: side === id ? '#ffffff' : 'transparent',
        fw: side === id ? 600 : 500,
        pick: () => this.setState({ tab: id, lq: '' }),
      })),
      tabHelp: side === 'needs' ? 'Tick what it needs to work.' : 'Tick what needs it to work.',
      many: others.length > 8,
      lq: s.lq,
      onLq: (e) => this.setState({ lq: e.target.value }),
      links: rows,
      noLinks: others.length ? (rows.length ? '' : 'Nothing matches.') : 'Add other components first.',
      ...(() => {
        const n = others.filter((x) => x.part && !s[side][x.id] && !all(x.id)).length;
        return {
          hasParts: n > 0,
          showParts: !!s.showParts,
          onShowParts: () => this.setState({ showParts: !s.showParts }),
          partsLabel: 'Show the parts of clusters too (' + nOf(n, 'node, CVM or worker', 'nodes, CVMs and workers') + ')',
        };
      })(),
      loop: loop ? loop.map(label).join(' and ') + ' need each other, so none of them can start first. Choose “Works with limits” for one of them if that is true.' : '',
      isAll: !!d.all,
      onAll: () => up({ all: d.all ? '' : 'limit' }),
      aStop: d.all === 'stop',
      aLimit: d.all === 'limit',
      setAStop: () => up({ all: 'stop' }),
      setALimit: () => up({ all: 'limit' }),
      ...this.extra(others),
      ...this.ways(),
      ...this.vers(),
      pa: this.partsAccess(),
      pr: this.prismVals(),
      // 2.3c; 2.5a: an NDB server only (or one read already), not every component: NDB is no part of a Prism Central or of a cluster
      ndbBox:
        S.role === 'Admin' && (d.kind.trim() === 'Database service' || ((this.old || {}).meta || {}).ndb)
          ? this.old
            ? h(NdbSetup, { key: 'ndb-' + this.old.id, comp: this.old, accounts: S.accounts || [], act })
            : h(NdbSetup, { key: 'ndb-new', comp: { fqdns: d.fqdns, ips: d.ips }, accounts: S.accounts || [], act, draft: (x) => (this.ndbDraft = x) })
          : null,
      // 2.5e: reading an NSX Manager; the same form
      nsxBox:
        S.role === 'Admin' && (this.old ? this.old.kind : d.kind.trim()) === 'NSX Manager'
          ? this.old
            ? h(NdbSetup, { key: 'nsx-' + this.old.id, source: 'nsx', comp: S.elements.find((x) => x.id === this.old.id) || this.old, accounts: S.accounts || [], act })
            : h(NdbSetup, { key: 'nsx-new', source: 'nsx', comp: { fqdns: d.fqdns, ips: d.ips }, accounts: S.accounts || [], act, draft: (x) => (this.nsxDraft = x) })
          : null,
      // 2.4a: reading a vCenter, and its clusters ticked into Components
      vcBox:
        S.role === 'Admin' && (this.old ? this.old.kind : d.kind.trim()) === 'vCenter'
          ? this.old
            ? h(VcenterSetup, { key: 'vc-' + this.old.id, comp: S.elements.find((x) => x.id === this.old.id) || this.old, accounts: S.accounts || [], act, call })
            : h(VcenterSetup, { key: 'vc-new', comp: { fqdns: d.fqdns, ips: d.ips }, accounts: S.accounts || [], act, call, draft: (x) => (this.vcDraft = x) })
          : null,
      lvl: (() => {
        // 2.1: where it sits on the map by levels
        const k = d.kind.trim(),
          up2 = (o) => this.setState((z) => ({ d: { ...z.d, ...o } }));
        const isPc = k === 'Prism Central',
          isCl = NX_KINDS.includes(k),
          isK8s = k === 'Kubernetes'; // 2.5e: its management cluster
        return {
          on: isPc || isCl || isK8s,
          title: isK8s ? 'Management' : 'On the map by levels',
          isK8s,
          mg: d.lvMg || '',
          onMg: (e) => up2({ lvMg: e.target.value }),
          mgs: [{ v: '', t: 'None' }].concat(S.elements.filter((x) => x.kind === 'Kubernetes' && x.id !== this.id).map((x) => ({ v: x.id, t: x.name }))),
          isPc,
          isCl,
          region: d.region || '',
          onRegion: (e) => up2({ region: e.target.value }),
          regions: uniq(S.elements.map((x) => (x.kind === 'Prism Central' && x.id !== this.id ? ((x.meta || {}).region || '').trim() : '')).filter(Boolean)).sort(),
          pc: d.lvPc || '',
          onPc: (e) => up2({ lvPc: e.target.value }),
          pcs: [{ v: '', t: 'None' }].concat(S.elements.filter((x) => x.kind === 'Prism Central').map((x) => ({ v: x.id, t: x.name }))),
          vc: d.lvVc || '',
          onVc: (e) => up2({ lvVc: e.target.value }),
          vcs: [{ v: '', t: 'None' }].concat(S.elements.filter((x) => x.kind === 'vCenter').map((x) => ({ v: x.id, t: x.name }))),
          hasVc: k !== 'AHV cluster' || !!d.lvVc,
          pcNote: (this.old && (this.old.meta || {}).pc) === d.lvPc && d.lvPc ? 'Set by the last reading of that Prism Central.' : 'Reading a Prism Central sets it for each of its clusters.',
        };
      })(),
      cantSave: !d.name.trim() || taken || s.busy || this.ways().waysBad || (this.netMode() === 'ports' && this.portBad) || this.cardBad || this.paBad || this.verBad,
      cancel: done,
      save: async () => {
        this.setState({ busy: true });
        const list = (k) => Object.entries(s[k]).map(([id, v]) => ({ id, k: v })),
          r = await act(
            this.old ? 'PUT' : 'POST',
            '/api/components' + (this.old ? '/' + this.id : ''),
            {
              access: toAccess(d.access),
              name: d.name.trim(),
              kind: d.kind.trim(),
              desc: d.desc.trim(),
              env: d.env,
              team: d.team || '',
              envRow: this.envRowOn(),
              fqdns: d.fqdns,
              ips: d.ips,
              restricted: d.restricted,
              all: d.all,
              vers: (d.vers || []).map((x) => ({ product: x.p, version: x.v.trim() })),
              ...(d.kind.trim() === 'Prism Central' ? { region: d.region.trim() } : {}),
              ...(NX_KINDS.includes(d.kind.trim()) ? { pc: d.lvPc, vc: d.lvVc } : {}),
              ...(d.kind.trim() === 'Kubernetes' && (d.lvMg || '') !== (((this.old || {}).meta || {}).mgmt || '') ? { mgmt: d.lvMg || '' } : {}),
              needs: list('needs'),
              used: list('used'),
              part: d.part,
              groups: this.groups(),
              net: S.elements.some((x) => x.part === this.id) && !(d.net || []).length ? [] : this.netMode() === 'ports' ? this.net() : [],
              vnics:
                S.elements.some((x) => x.part === this.id) && !(d.net || []).length
                  ? null
                  : this.netMode() === 'cards'
                    ? s.cards === null && !s.netMode && S.elements.some((x) => x.part === this.id)
                      ? null
                      : this.cardList().map((x) => ({
                          nic: x.nic.trim(),
                          role: x.role || '',
                          ip: x.ip || '',
                          subnet: x.subnet || '',
                          vs: x.vs || '',
                          ...(x.vmode === 'trunk'
                            ? {
                                vmode: 'trunk',
                                tagged: (x.tagged || []).filter((t) => t !== x.subnet && S.subnets.some((k) => k.id === t)),
                                vlans: vlanList(x.vtext != null ? x.vtext : (x.vlans || []).join(',')) || [],
                              }
                            : {}),
                        }))
                    : [],
            },
            'Component saved',
          );
        if (!r) return this.setState({ busy: false });
        const pw = this.paSave ? this.paSave() : null;
        if (pw && !(await act('PUT', '/api/clusters/' + r.id + '/access', { parts: Object.fromEntries(Object.entries(pw).map(([k, l]) => [k, toAccess(l)])) }))) return this.setState({ busy: false });
        S.compId = r.id;
        if (S.compBack === 'DepMap') S.mapSel = r.id;
        if (!this.old && (await this.readNew(r.id))) return;
        done();
      },
      canDel: !!this.old,
      delErr: '',
      delLabel: s.del ? 'Click again to delete' + (count('used') ? ', ' + count('used') + (count('used') === 1 ? ' component uses it' : ' components use it') : '') : 'Delete component',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', '/api/components/' + this.id, undefined, 'Component deleted')) {
          S.mapSel = null;
          done();
        } else this.setState({ del: false });
      },
    };
  }
}
// ---------- API forms
// the actions of a model are read once, when a page needs them
const modelOf = (id) => S.models.find((m) => m.id === id),
  opsOf = (id) => {
    const m = modelOf(id),
      k = m && S.ops[id];
    return k && k.ver === m.ver ? k.ops : null;
  },
  opOf = (f) => (opsOf(f.model) || []).find((o) => o.id === f.op);
const needOps = (id) => {
  const m = modelOf(id);
  if (!m || opsOf(id) || S.ops['?' + id]) return;
  S.ops['?' + id] = true;
  call('GET', '/api/models/' + id).then(
    (d) => {
      delete S.ops['?' + id];
      S.ops[id] = { ver: d.ver, ops: d.ops };
      set({});
    },
    (e) => {
      delete S.ops['?' + id];
      toast(e.message);
    },
  );
};
const loginOf = (id) => {
  const n = (modelOf(id) || { name: '' }).name;
  return /proxmox/i.test(n) ? 'pve' : /harbor/i.test(n) ? 'short' : 'full';
};
const sees = (x) => x.shared || x.owner === me() || S.role === 'Admin',
  owns = (x) => x.owner === me() || S.role === 'Admin';
const httpsOk = (u) => {
  try {
    const x = new URL(u);
    return x.protocol === 'https:' && !!x.hostname && !x.username && !x.password && x.pathname === '/' && !x.search && !x.hash;
  } catch (e) {
    return false;
  }
};
const urlErrText = (u) =>
  !u.trim() || 'https://'.startsWith(u.trim()) || httpsOk(u.trim())
    ? ''
    : /^http:/i.test(u.trim())
      ? 'Use https, so your password is encrypted on the network.'
      : /^https:\/\/.*@/i.test(u)
        ? 'Do not put a user name in the address.'
        : 'Enter the start of the address only, such as https://pc.myhomelab.local:9440.';
// only accounts from a directory that checks passwords: never a local account
function accountErr(v) {
  const t = v.trim().toLowerCase(),
    ok = S.dirs.filter((d) => d.on && isLdap(d)).map((d) => d.name.toLowerCase());
  if (!t) return '';
  const p = t.split('@');
  if (p.length === 2 && p[0] && ok.includes(p[1])) return '';
  return 'Local accounts are refused. Use your directory account, ending in @' + ok.join(' or @') + '.';
}
const myAccount = () => {
  const l = S.dirs.filter((d) => d.on && isLdap(d));
  return l.some((d) => me().endsWith('@' + d.name.toLowerCase())) ? me() : l.length ? '@' + l[0].name : '';
};
// 2.5c: a field that takes a list: a box for each value. It is kept as it always was, the values separated by commas
const apiList = (id, name, value, put) =>
  h(Values, { id, one: name + ', value', many: name, add: 'Add a value to ' + name, list: String(value || '').split(','), onList: (l) => put(l.join(', ')), cut: COMMAS, most: 60, look: 'user' });
// turns saved fields into inputs
const optsOf = (f) => (f.enum || (f.type === 'bool' ? ['true', 'false'] : [])).map((v, i) => ({ v, t: f.names ? f.names[i] : f.type === 'bool' ? (v === 'true' ? 'Yes' : 'No') : v }));
const given = (x, f, vals) => {
  const v = x.mode === 'fixed' ? x.value : vals[f.id];
  return v === true || (typeof v === 'string' && v.trim() !== '');
};
// a field that only exists for one type of object
const applies = (form, f, vals) => {
  if (!f.when) return true;
  const x = form.find((y) => y.id === f.when.id);
  return !!x && (x.mode === 'fixed' ? x.value : vals[x.id]) === f.when.is;
};
function badValue(f, v) {
  const t = String(v === undefined ? '' : v).trim();
  if (!t || f.type === 'bool') return '';
  if (f.type === 'number')
    return !/^-?\d+(\.\d+)?$/.test(t) || (f.int && t.includes('.'))
      ? 'Enter a number.'
      : f.min !== undefined && +t < f.min
        ? 'The smallest value is ' + f.min + '.'
        : f.max !== undefined && +t > f.max
          ? 'The largest value is ' + f.max + '.'
          : '';
  if (f.maxLength && t.length > f.maxLength) return 'Use at most ' + f.maxLength + ' characters.';
  if (f.pattern) {
    try {
      if (!new RegExp(f.pattern).test(t)) return /\{8\}.*\{4\}.*\{12\}/.test(f.pattern) ? 'Enter an ID, such as 1a2b3c4d-1111-2222-3333-444455556666.' : 'This is not in the expected format.';
    } catch (e) {}
  }
  return '';
}
function inputs(form, op, vals, put, pre) {
  return form
    .filter((x) => x.mode === 'ask')
    .map((x) => {
      const f = op.fields.find((y) => y.id === x.id);
      if (!f || !applies(form, f, vals)) return null;
      const v = vals[f.id];
      const must =
        f.required ||
        (!!f.nf &&
          form.some((y) => {
            const g = op.fields.find((z) => z.id === y.id);
            return g && g !== f && under(g.key, f.nf) && applies(form, g, vals) && given(y, g, vals);
          }));
      return {
        hid: pre + f.id.replace(/[^a-z0-9]/gi, '-'),
        label: x.label || f.label,
        star: must ? '' : ', optional',
        desc: f.desc.length > 120 ? f.desc.slice(0, 117) + '…' : f.desc,
        isBool: f.type === 'bool',
        isBox: f.type !== 'bool',
        isEnum: f.type === 'enum',
        isText: !['bool', 'enum', 'list'].includes(f.type),
        listBox: f.type === 'list' ? apiList(pre + f.id.replace(/[^a-z0-9]/gi, '-'), x.label || f.label, v, (t) => put(f.id, t)) : null,
        itype: f.secret ? 'password' : 'text',
        enums: optsOf(f),
        val: f.type === 'bool' ? v === true : v === undefined ? '' : v,
        on: (e) => put(f.id, e.target.value),
        onCheck: (e) => put(f.id, e.target.checked),
        err: badValue(f, v),
        need: must && f.type !== 'bool' && !String(v === undefined ? '' : v).trim(),
      };
    })
    .filter(Boolean);
}
// the request as text. Passwords inside it are always masked.
function buildReq(form, op, vals, base) {
  let path = op.path;
  const body = {},
    query = [],
    head = op.auto ? [op.auto + ': created for each call'] : [];
  form.fields.forEach((x) => {
    const f = op.fields.find((y) => y.id === x.id);
    if (!f || !applies(form.fields, f, vals)) return;
    let v = x.mode === 'fixed' ? x.value : vals[f.id];
    if (v === undefined || v === '') {
      if (f.in === 'path') path = path.replace('{' + f.key + '}', '…');
      return;
    }
    if (f.secret) v = '••••••';
    else if (f.type === 'number') v = Number(v);
    if (f.type === 'bool') v = v === true || v === 'true';
    if (f.type === 'list')
      v = String(v)
        .split(',')
        .map((z) => z.trim())
        .filter(Boolean);
    if (f.in === 'path') path = path.replace('{' + f.key + '}', encodeURIComponent(v));
    else if (f.in === 'query') query.push(encodeURIComponent(f.key) + '=' + encodeURIComponent(v));
    else if (f.in === 'header') head.push(f.key + ': ' + v);
    else setPath(body, f.key, v);
  });
  return (
    'POST ' +
    base.replace(/\/+$/, '') +
    path +
    (query.length ? '?' + query.join('&') : '') +
    (head.length ? '\n' + head.join('\n') : '') +
    (Object.keys(body).length ? '\n\n' + JSON.stringify(body, null, 2) : '')
  );
}
// ---------- Administration, Components, New cluster
const PLATS = [
  {
    id: 'nutanix',
    label: 'Nutanix AHV',
    desc: 'AHV nodes, one CVM on each, Prism Element',
    cl: 'AHV cluster',
    node: 'Node',
    word: 'node',
    roles: ['AHV host', 'IPMI'],
    ctl: { type: 'CVM', word: 'CVM', roles: ['CVM', 'Backplane'] },
    clRoles: ['Cluster virtual IP', 'Data services IP'],
    extra: ['Replication', 'Volumes (iSCSI)', 'Files', 'Objects', 'Witness'],
    need: (n) => Math.max(1, n - 1),
    needHelp: 'With replication factor 2 the cluster keeps running when one CVM is down: it needs N − 1 of N. With RF3 and 5 nodes or more, N − 2.',
    hints: { 'Cluster virtual IP': 'Prism Element and the cluster name', 'Data services IP': 'iSCSI for Volumes, Files and Objects' },
  },
  // 2.0d: Nutanix on ESXi or Hyper-V: CVMs and Prism Element as on AHV, the hosts run another hypervisor (its switches are not OVS)
  {
    id: 'nutanix-esxi',
    label: 'Nutanix on ESXi',
    desc: 'ESXi nodes in a vCenter, one CVM on each, Prism Element',
    cl: 'Nutanix ESXi cluster',
    node: 'Node',
    word: 'node',
    roles: ['ESXi host', 'IPMI'],
    ctl: { type: 'CVM', word: 'CVM', roles: ['CVM', 'Backplane'] },
    clRoles: ['Cluster virtual IP', 'Data services IP', 'vCenter'],
    extra: ['vMotion', 'Replication', 'Volumes (iSCSI)', 'Files', 'Witness'],
    need: (n) => Math.max(1, n - 1),
    needHelp: 'With replication factor 2 the cluster keeps running when one CVM is down: it needs N − 1 of N. With RF3 and 5 nodes or more, N − 2.',
    hints: { 'Cluster virtual IP': 'Prism Element and the cluster name', 'Data services IP': 'iSCSI for Volumes, Files and Objects', vCenter: 'The vCenter that manages these hosts' },
  },
  {
    id: 'nutanix-hyperv',
    label: 'Nutanix on Hyper-V',
    desc: 'Hyper-V nodes in a Windows failover cluster, one CVM on each, Prism Element',
    cl: 'Nutanix Hyper-V cluster',
    node: 'Node',
    word: 'node',
    roles: ['Hyper-V host', 'IPMI'],
    ctl: { type: 'CVM', word: 'CVM', roles: ['CVM', 'Backplane'] },
    clRoles: ['Cluster virtual IP', 'Data services IP', 'Cluster name (CNO)'],
    extra: ['Live migration', 'Replication', 'Witness'],
    need: (n) => Math.max(1, n - 1),
    needHelp: 'With replication factor 2 the cluster keeps running when one CVM is down: it needs N − 1 of N. With RF3 and 5 nodes or more, N − 2.',
    hints: { 'Cluster virtual IP': 'Prism Element and the cluster name', 'Data services IP': 'iSCSI for Volumes and Files' },
  },
  {
    id: 'vmware',
    label: 'VMware vSphere',
    desc: 'ESXi hosts in a vCenter cluster, with vSAN or shared storage',
    cl: 'VMware cluster',
    node: 'ESXi host',
    word: 'host',
    roles: ['Management', 'vMotion', 'vSAN', 'iDRAC / iLO'],
    ctl: null,
    clRoles: ['vCenter'],
    extra: ['vSAN witness', 'iSCSI target', 'NFS datastore'],
    need: (n) => Math.max(1, n - 1),
    needHelp: 'With HA admission control for one host, the workloads keep running when one host is down.',
    hints: { vCenter: 'The vCenter that manages this cluster' },
  },
  {
    id: 'microsoft',
    label: 'Microsoft Hyper-V',
    desc: 'Windows failover cluster or Azure Local, with Storage Spaces Direct',
    cl: 'Windows failover cluster',
    node: 'Hyper-V host',
    word: 'host',
    roles: ['Management', 'Storage 1 (SMB)', 'Storage 2 (SMB)', 'BMC'],
    ctl: null,
    clRoles: ['Cluster name (CNO)'],
    extra: ['Live migration', 'File share witness', 'Scale-out file server'],
    need: (n) => Math.floor(n / 2) + 1,
    needHelp: 'A failover cluster needs a majority of its votes. A witness adds one vote.',
    hints: { 'Cluster name (CNO)': 'The cluster name object in Active Directory' },
  },
  {
    id: 'oracle',
    label: 'Oracle RAC',
    desc: 'Database nodes with Grid Infrastructure and SCAN listeners',
    cl: 'Oracle RAC',
    node: 'RAC node',
    word: 'node',
    roles: ['Public', 'Node VIP', 'Private interconnect'],
    ctl: null,
    clRoles: ['SCAN 1', 'SCAN 2', 'SCAN 3'],
    extra: ['Data Guard', 'Backup network'],
    need: () => 1,
    needHelp: 'The database stays open while one node is up.',
    hints: { 'SCAN 1': 'The three SCAN addresses share one name in the DNS' },
  },
  {
    id: 'k8s',
    label: 'Kubernetes',
    desc: 'Control-plane and worker nodes: kubeadm, NKP, RKE2, k3s, OpenShift, or one node like minikube',
    cl: 'Kubernetes',
    node: 'Node',
    word: 'node',
    roles: ['Node IP'],
    ctl: null,
    clRoles: ['API server VIP', 'Ingress (public IP)'],
    extra: ['Egress IP', 'Gateway API', 'Registry mirror'],
    need: (n) => Math.floor(n / 2) + 1,
    k8s: true,
    needHelp: 'etcd needs a majority of the control-plane nodes: 1 of 1, 2 of 3, 3 of 5.',
    hints: { 'API server VIP': 'kube-vip or a load balancer in front of the API, port 6443', 'Ingress (public IP)': 'What users and other applications reach' },
  },
  {
    id: 'other',
    label: 'Other',
    desc: 'Proxmox, or anything with nodes and a virtual IP',
    cl: 'Proxmox cluster',
    node: 'Node',
    word: 'node',
    roles: ['Management'],
    ctl: null,
    clRoles: ['Cluster virtual IP'],
    extra: ['Storage', 'Replication', 'Ingress'],
    need: (n) => Math.floor(n / 2) + 1,
    needHelp: 'Most clusters need a majority of their nodes to keep a quorum.',
    hints: {},
  },
];
const DISTS = [
  { id: 'kubeadm', t: 'Kubernetes (kubeadm)' },
  { id: 'nkp', t: 'Nutanix NKP' },
  { id: 'rke2', t: 'RKE2' },
  { id: 'k3s', t: 'k3s' },
  { id: 'openshift', t: 'OpenShift' },
  { id: 'mini', t: 'minikube or kind, one node' },
];
const CNIS = ['Calico', 'Cilium', 'Flannel', 'Canal', 'Antrea', 'Other'];
// a network of a cluster (pods, services): /8 to /28
const cnetOf = (t) => {
  const m = /^(\d+\.\d+\.\d+\.\d+)\/(\d{1,2})$/.exec((t || '').trim());
  if (!m || !isV4(m[1]) || +m[2] < 8 || +m[2] > 28) return null;
  const size = 2 ** (32 - m[2]),
    lo = Math.floor(ip2n(m[1]) / size) * size;
  return { lo, hi: lo + size - 1, text: n2ip(lo) + '/' + m[2] };
};
// How each platform names the network of a node: a virtual switch (AHV, vSphere, Hyper-V), a Linux bridge (Proxmox), or a plain bond (Kubernetes, Oracle)
const NETW = {
  nutanix: { one: 'virtual switch', One: 'Virtual switch', pre: 'vs', nic: 'eth', n0: 0, use: 'Management and CVM', use2: 'Workloads', bond: (x) => brOf(x) + '-up' },
  vmware: { one: 'virtual switch', One: 'Virtual switch', pre: 'vSwitch', nic: 'vmnic', n0: 0, use: 'Management and vMotion', use2: 'Virtual machines', bond: () => '' },
  microsoft: { one: 'virtual switch', One: 'Virtual switch', pre: 'SETswitch', nic: 'NIC', n0: 1, use: 'Management, storage and live migration', use2: 'Virtual machines', bond: () => '' },
  oracle: { one: 'bond', One: 'Bond', pre: 'bond', nic: 'eno', n0: 1, use: 'Public and node VIP', use2: 'Private interconnect', bond: (x) => x },
  k8s: { one: 'bond', One: 'Bond', pre: 'bond', nic: 'eno', n0: 1, use: 'Node IP', use2: 'Storage', bond: (x) => x },
  other: { one: 'bridge', One: 'Bridge', pre: 'vmbr', nic: 'eno', n0: 1, use: 'Management and virtual machines', use2: 'Virtual machines', bond: (x) => 'bond' + x.replace(/\D/g, '') },
};
// the domain proposed for new names: the one of this address (it-factory.myhomelab.local gives myhomelab.local), else the most used one
const defDomain = () => {
  const hn = location.hostname;
  if (/[a-z]/i.test(hn) && hn.split('.').length > 2) return hn.split('.').slice(1).join('.');
  const n = {};
  S.servers.forEach((x) => {
    const d = x.f.split('.').slice(1).join('.');
    if (d) n[d] = (n[d] || 0) + 1;
  });
  return Object.keys(n).sort((a, b) => n[b] - n[a])[0] || '';
};
// the switches NICs go to by default: the first two, or the same one twice, or none
const swPair = () => {
  const sw = S.elements.filter((e) => e.kind === 'Switch').sort(byName);
  return sw.length ? [sw[0].id, (sw[1] || sw[0]).id] : ['', ''];
};
const isHost = (e) => mainIn(CFG.type, e.kind) === 'Clusters' && !['Kubernetes', 'Oracle RAC'].includes(e.kind);
const firstNet = (plat, port) => {
  const w = NETW[plat],
    [a, b] = swPair();
  return [
    {
      name: w.pre + '0',
      use: null,
      mode: modeFor(plat, 'Active-backup'),
      stop: true,
      nics: [
        { nic: w.nic + w.n0, sw: a, port: a ? port : '' },
        { nic: w.nic + (w.n0 + 1), sw: b, port: b ? port : '' },
      ],
    },
  ];
};
// ---------- New cluster from a CSV file: one line per setting, address, virtual switch (or bridge, or bond) and NIC
// columns: item, name, for, value
const CL_CSV = {
  nutanix: {
    name: 'ahv-dr',
    set: [
      ['redundancy', '2'],
      ['category', 'Virtualization'],
      ['depends on', 'Core network'],
    ],
    cl: [
      ['Cluster virtual IP', '192.168.1.110'],
      ['Data services IP', '10.40.0.90'],
    ],
    items: [
      [
        'node',
        'n',
        3,
        [
          ['AHV host', '192.168.1.111'],
          ['IPMI', '172.16.10.91'],
        ],
      ],
      [
        'cvm',
        'cvm',
        3,
        [
          ['CVM', '192.168.1.114'],
          ['Backplane', '10.40.0.91'],
        ],
      ],
    ],
    net: [
      [
        'virtual switch',
        'vs0',
        'Management and CVM',
        'Active-backup',
        [
          ['eth0', 'sw-leaf-a Ethernet1/30'],
          ['eth1', 'sw-leaf-b Ethernet1/30'],
        ],
      ],
      [
        'virtual switch',
        'vs1',
        'Workloads',
        'LACP (802.3ad)',
        [
          ['eth2', 'sw-leaf-a Ethernet1/40'],
          ['eth3', 'sw-leaf-b Ethernet1/40'],
        ],
      ],
    ],
  },
  vmware: {
    name: 'vsphere-prod',
    set: [
      ['redundancy', '1'],
      ['category', 'Virtualization'],
      ['depends on', 'Core network'],
    ],
    cl: [['vCenter', '192.168.1.100']],
    items: [
      [
        'host',
        'h',
        2,
        [
          ['Management', '192.168.1.101'],
          ['vMotion', '10.40.0.101'],
          ['vSAN', '10.40.0.111'],
          ['iDRAC / iLO', '172.16.10.101'],
        ],
      ],
    ],
    net: [
      [
        'virtual switch',
        'vSwitch0',
        'Management and vMotion',
        'Active-backup',
        [
          ['vmnic0', 'sw-leaf-a Ethernet1/50'],
          ['vmnic1', 'sw-leaf-b Ethernet1/50'],
        ],
      ],
    ],
  },
  microsoft: {
    name: 'hv-clu',
    set: [
      ['redundancy', '2'],
      ['category', 'Virtualization'],
      ['depends on', 'Active Directory'],
    ],
    cl: [['Cluster name (CNO)', '192.168.1.140']],
    items: [
      [
        'host',
        'h',
        3,
        [
          ['Management', '192.168.1.141'],
          ['Storage 1 (SMB)', '10.40.0.141'],
          ['Storage 2 (SMB)', '10.40.0.151'],
          ['BMC', '172.16.10.141'],
        ],
      ],
    ],
    net: [
      [
        'virtual switch',
        'SETswitch0',
        'Management, storage and live migration',
        'Active-backup',
        [
          ['NIC1', 'sw-leaf-a Ethernet1/60'],
          ['NIC2', 'sw-leaf-b Ethernet1/60'],
        ],
      ],
    ],
  },
  oracle: {
    name: 'ora-rac',
    set: [
      ['redundancy', '1'],
      ['category', 'Database'],
      ['depends on', 'DNS'],
    ],
    cl: [
      ['SCAN 1', '192.168.1.160'],
      ['SCAN 2', '192.168.1.161'],
      ['SCAN 3', '192.168.1.162'],
    ],
    items: [
      [
        'node',
        'n',
        2,
        [
          ['Public', '192.168.1.163'],
          ['Node VIP', '192.168.1.165'],
          ['Private interconnect', '10.40.0.163'],
        ],
      ],
    ],
    net: [
      [
        'bond',
        'bond0',
        'Public and node VIP',
        'Active-backup',
        [
          ['eno1', 'sw-leaf-a Ethernet1/70'],
          ['eno2', 'sw-leaf-b Ethernet1/70'],
        ],
      ],
      [
        'bond',
        'bond1',
        'Private interconnect',
        'Active-backup',
        [
          ['eno3', 'sw-leaf-a Ethernet1/72'],
          ['eno4', 'sw-leaf-b Ethernet1/72'],
        ],
      ],
    ],
  },
  k8s: {
    name: 'k8s-lab',
    set: [
      ['distribution', 'Nutanix NKP'],
      ['runs on', 'ahv-prod'],
      ['network plugin', 'Calico'],
      ['redundancy', '2'],
      ['workers redundancy', '1'],
      ['category', 'Kubernetes'],
      ['depends on', 'Core network'],
    ],
    cl: [
      ['API server VIP', '10.20.0.40'],
      ['Ingress (public IP)', '10.20.0.50'],
    ],
    pool: '10.20.0.60-10.20.0.79',
    nets: [
      ['Pod network', '10.244.0.0/16'],
      ['Service network', '10.96.0.0/12'],
    ],
    items: [
      ['control plane', 'cp', 3, [['Node IP', '10.20.0.41']]],
      ['worker', 'w', 2, [['Node IP', '10.20.0.44']]],
    ],
    net: [],
  },
  other: {
    name: 'pve-prod',
    set: [
      ['redundancy', '2'],
      ['category', 'Virtualization'],
      ['depends on', 'Core network'],
    ],
    cl: [['Cluster virtual IP', '192.168.1.230']],
    items: [['node', 'n', 3, [['Management', '192.168.1.231']]]],
    net: [
      [
        'bridge',
        'vmbr0',
        'Management and virtual machines',
        'Active-backup',
        [
          ['eno1', 'sw-leaf-a Ethernet1/80'],
          ['eno2', 'sw-leaf-b Ethernet1/80'],
        ],
      ],
    ],
  },
};
const csvCell = (v) => (/[",;\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v);
const csvNames = (t) => {
  const sw = S.elements
      .filter((e) => e.kind === 'Switch')
      .sort(byName)
      .map((e) => e.name),
    host = S.elements.filter(isHost).sort(byName)[0],
    netw = S.elements.find((e) => e.kind === 'Network');
  const swap = (v) => v.replace(/^sw-leaf-a /, (sw[0] || 'sw-leaf-a') + ' ').replace(/^sw-leaf-b /, (sw[1] || sw[0] || 'sw-leaf-b') + ' ');
  return {
    ...t,
    set: t.set
      .map(([k, v]) => [k, k === 'runs on' ? (host ? host.name : 'bare metal') : k === 'depends on' && v === 'Core network' ? (netw ? netw.name : v) : v])
      .filter(([k, v]) => !(k === 'depends on' && !S.elements.some((e) => e.name.toLowerCase() === v.toLowerCase()))),
    net: t.net.map(([item, nm, use, mode, nics]) => [item, nm, use, mode, nics.map(([k, v]) => [k, swap(v)])]),
  };
};
const clusterCsv = (plat) => {
  const t = csvNames(CL_CSV[plat]),
    P_ = PLATS.find((x) => x.id === plat),
    rows = [
      ['item', 'name', 'for', 'value'],
      ['setting', 'platform', '', P_.label],
      ['setting', 'domain', '', defDomain()],
      ['setting', 'environment', '', S.envNames[0]],
    ];
  t.set.forEach(([k, v]) => rows.push(['setting', k, '', v]));
  rows.push(['setting', 'add to environments', '', 'yes'], ['setting', 'take addresses in network', '', 'yes']);
  t.cl.forEach(([r, v]) => rows.push(['cluster', t.name, r, v]));
  if (t.pool) rows.push(['pool', t.name, 'Load balancer pool', t.pool]);
  (t.nets || []).forEach(([r, v]) => rows.push(['network', t.name, r, v]));
  t.items.forEach(([item, pre, count, roles]) => {
    for (let i = 0; i < count; i++) roles.forEach(([r, v]) => rows.push([item, t.name + '-' + pre + (i + 1), r, n2ip(ip2n(v) + i)]));
  });
  t.net.forEach(([item, nm, use, mode, nics]) => {
    rows.push([item, nm, use, mode]);
    nics.forEach(([k, v]) => rows.push(['nic', nm, k, v]));
  });
  return rows.map((r) => r.map(csvCell).join(',')).join('\r\n') + '\r\n';
};
// read a cluster CSV into the state of the New cluster form; returns { state, used, ignored }
const readClusterCsv = (text, cur) => {
  const rows = parseCsv(text).rows,
    low = (x) => (x || '').trim().toLowerCase(),
    out = { ignored: [], notes: [], used: 0 },
    bad = (r, why) => out.ignored.push('Line ' + r.line + ': ' + why);
  if (!rows.length || low(rows[0].cells[0]) !== 'item') return { error: 'The first line must be: item, name, for, value. Start from a template.' };
  const body = rows.slice(1),
    get = (r, k) => (r.cells[k] || '').trim();
  const setv = (k) => body.filter((r) => low(r.cells[0]) === 'setting' && low(r.cells[1]) === k).map((r) => get(r, 3));
  const platTxt = low(setv('platform')[0]),
    P_ = platTxt ? PLATS.find((x) => low(x.label) === platTxt || x.id === platTxt || low(x.label).split(' ')[0] === platTxt) : PLATS.find((x) => x.id === cur.plat);
  if (!P_) return { error: 'Unknown platform: ' + setv('platform')[0] + '. Use one of: ' + PLATS.map((x) => x.label).join(', ') + '.' };
  const K = !!P_.k8s,
    st = { plat: P_.id, nodes: {}, ctls: {}, cl: null, need: null, wNeed: null, shown: {}, err: '' };
  const kinds = K ? { 'control plane': 'cp', worker: 'w' } : P_.ctl ? { node: 'node', host: 'node', cvm: 'ctl' } : { node: 'node', host: 'node' };
  const order = { node: [], ctl: [], cp: [], w: [] },
    ips = {},
    vss = [],
    cl = [];
  body.forEach((r) => {
    const item = low(r.cells[0]),
      name = get(r, 1).toLowerCase(),
      role = get(r, 2),
      v = get(r, 3);
    if (item === 'setting') {
      const k = low(r.cells[1]);
      out.used++;
      if (k === 'platform') return;
      if (k === 'domain') return (st.dom = v.replace(/^\./, ''));
      if (k === 'environment') {
        const e = S.envNames.find((x) => low(x) === low(v));
        return e ? (st.env = e) : bad(r, 'the environment must be ' + S.envNames.join(', ').replace(/, ([^,]*)$/, ' or $1'));
      }
      if (k === 'redundancy') return /^\d+$/.test(v) ? (st.need = v) : bad(r, 'the redundancy is a number of nodes');
      if (k === 'workers redundancy') return K && /^\d+$/.test(v) ? (st.wNeed = v) : bad(r, K ? 'a number of workers' : 'only for Kubernetes');
      if (k === 'distribution') {
        const d = DISTS.find((x) => low(x.t) === low(v) || x.id === low(v));
        return K && d ? (st.dist = d.id) : bad(r, K ? 'unknown distribution: ' + v : 'only for Kubernetes');
      }
      if (k === 'network plugin') {
        const c = CNIS.find((x) => low(x) === low(v));
        return K && c ? (st.cni = c) : bad(r, 'unknown network plugin: ' + v);
      }
      if (k === 'runs on') {
        if (!K) return bad(r, 'only for Kubernetes');
        if (/bare metal|physical/i.test(v)) return (st.runOn = 'metal');
        const e = S.elements.find((x) => low(x.name) === low(v));
        return e ? (st.runOn = e.id) : bad(r, 'no component is called ' + v);
      }
      if (k === 'category') return (st.envCats = uniq((st.envCats || []).concat(v)));
      if (k === 'depends on') {
        const e = S.elements.find((x) => low(x.name) === low(v));
        if (!e) return bad(r, 'no component is called ' + v);
        return (st.deps = { ...(st.deps || {}), [e.id]: true });
      }
      if (k === 'add to environments') return (st.envOn = /^(yes|y|true|1|oui)$/i.test(v));
      if (k === 'take addresses in network') return (st.take = /^(yes|y|true|1|oui)$/i.test(v));
      out.used--;
      return bad(r, 'unknown setting: ' + get(r, 1));
    }
    if (item === 'cluster') {
      if (st.name && st.name !== name) return bad(r, 'another cluster name than ' + st.name);
      st.name = name;
      if (v) cl.push({ role, v });
      out.used++;
      return;
    }
    if (item === 'pool') {
      const m = /^(\S+)\s*(?:-|–|to)\s*(\S+)$/i.exec(v);
      if (!K || !m) return bad(r, K ? 'write the pool as first-last, like 10.20.0.60-10.20.0.79' : 'only for Kubernetes');
      st.lbFrom = m[1];
      st.lbTo = m[2];
      out.used++;
      return;
    }
    if (item === 'network') {
      if (!K) return bad(r, 'only for Kubernetes');
      if (/^pod/i.test(role)) st.pods = v;
      else if (/^serv/i.test(role)) st.svc = v;
      else return bad(r, 'for must be Pod network or Service network');
      out.used++;
      return;
    }
    if (['virtual switch', 'bridge', 'bond'].includes(item)) {
      const m = MODES.concat(NX_MODES.map((x) => x[0])).find((x) => low(x) === low(v));
      if (v && !m) return bad(r, 'unknown mode: ' + v);
      if (vss.some((x) => x.name === get(r, 1))) return bad(r, get(r, 1) + ' is there twice');
      vss.push({ name: get(r, 1), use: role, mode: modeFor(P_.id, m || 'Active-backup'), stop: !vss.length, nics: [] });
      out.used++;
      return;
    }
    if (item === 'nic') {
      let vs = vss.find((x) => x.name === get(r, 1));
      if (!vs) {
        vs = { name: get(r, 1), use: '', mode: modeFor(P_.id, 'Active-backup'), stop: !vss.length, nics: [] };
        vss.push(vs);
      }
      const m = /^(\S+)\s+(\S+)$/.exec(v),
        sw = m && S.elements.find((x) => low(x.name) === low(m[1]));
      if (!m || !sw) return bad(r, 'write the switch and the port of the first node, like sw-leaf-a Ethernet1/30');
      vs.nics.push({ nic: role, sw: sw.id, port: m[2] });
      out.used++;
      return;
    }
    const kk = kinds[item];
    if (!kk)
      return bad(
        r,
        'unknown item “' +
          get(r, 0) +
          '” for ' +
          P_.label +
          ': use ' +
          Object.keys(kinds)
            .concat('cluster', 'setting')
            .concat(K ? ['pool', 'network'] : [], ['nic'])
            .join(', '),
      );
    const roles = kk === 'ctl' ? P_.ctl.roles : P_.roles,
      rr = roles.find((x) => low(x) === low(role));
    if (!rr) return bad(r, '“' + role + '” is not an address of a ' + (kk === 'ctl' ? P_.ctl.word : get(r, 0)) + ': use ' + roles.join(', '));
    if (!name) return bad(r, 'no name');
    if (!order[kk].includes(name)) order[kk].push(name);
    ips[kk + '|' + name] = { ...(ips[kk + '|' + name] || {}), [rr]: v };
    out.used++;
  });
  const nodeNames = K ? order.cp.concat(order.w) : order.node,
    kinds2 = K ? order.cp.map(() => 'cp').concat(order.w.map(() => 'w')) : order.node.map(() => 'node');
  if (!nodeNames.length) return { error: 'No ' + (K ? 'control-plane or worker' : P_.word) + ' line: add one line per address of each ' + P_.word + '.' };
  nodeNames.forEach((nm, i) => {
    st.nodes[i] = { name: nm, ips: ips[kinds2[i] + '|' + nm] || {} };
  });
  order.ctl.forEach((nm, i) => {
    st.ctls[i] = { name: nm, ips: ips['ctl|' + nm] || {} };
  });
  if (P_.ctl && order.ctl.length !== order.node.length)
    out.notes.push(
      'The file has ' +
        nOf(order.node.length, 'node', 'nodes') +
        ' and ' +
        nOf(order.ctl.length, P_.ctl.word, P_.ctl.word + 's') +
        ': the form keeps one ' +
        P_.ctl.word +
        ' per node. Give the missing addresses in the ' +
        P_.ctl.word +
        's step.',
    );
  if (K) {
    st.cp = String(order.cp.length);
    st.w = String(order.w.length);
  } else st.n = String(nodeNames.length);
  st.cl = cl.length ? cl : null;
  if (vss.length) st.vss = vss;
  else if (!K) st.vss = firstNet(P_.id, '');
  if (!st.name) st.name = cur.name || '';
  st.step = 5;
  for (let i = 0; i < 64; i++) {
    st.shown['nodes' + i] = true;
    st.shown['ctls' + i] = true;
  }
  return { state: st, used: out.used, ignored: out.ignored, notes: out.notes };
};
const MODES = ['Active-backup', 'LACP (802.3ad)', 'Balance-SLB', 'Balance-TCP', 'No bond'];
// 1.8 (preview): AHV bonds as Nutanix names them. Each vswitch vsN is the OVS bridge brN, its uplink bond brN-up.
const modeFor = (plat, m) => (plat === 'nutanix' ? nxMode(m) : m);
const NX_MODES = [
  ['active-backup', 'active-backup (default, recommended)'],
  ['balance-slb', 'balance-slb'],
  ['balance-tcp with LACP', 'balance-tcp with LACP'],
];
const nxMode = (m) =>
  ({ 'Active-backup': 'active-backup', 'LACP (802.3ad)': 'balance-tcp with LACP', 'Balance-SLB': 'balance-slb', 'Balance-TCP': 'balance-tcp with LACP', 'No bond': 'active-backup' })[m] || m;
const NX_MODE_HELP = {
  'active-backup': 'One NIC carries everything; another takes over when it fails. Nothing to set on the switches.',
  'balance-slb': 'Each VM NIC goes out on one uplink, spread across them; a VM with several NICs uses several uplinks. Nothing to set on the switches; take care with multicast.',
  'balance-tcp with LACP': 'Each TCP session goes out on any uplink: one VM NIC can use them all. The switches need LACP on one port-channel, and two switches must run as one MLAG pair.',
};
const brOf = (vs) => 'br' + (vs.match(/\d+$/) || ['0'])[0];
// A Nutanix cluster (AHV): its nodes use OVS bridges, its CVMs the internal 192.168.5.0/24
const isNx = (cl) => !!cl && (cl.kind === 'AHV cluster' || (cl.meta || {}).platform === 'nutanix');
const bump = (ip, i) => (isV4(ip) ? n2ip(ip2n(ip) + i) : ip);
const portAt = (port, i) => (port || '').replace(/(\d+)(?!.*\d)/, (n) => String(+n + i));
// switch port -> who uses it, from the components already in IT Factory
const usedPorts = (skip) => {
  const m = new Map();
  S.elements.forEach((e) => (skip && skip.has(e.id)) || (e.net || []).forEach((v) => v.nics.forEach((k) => k.sw && k.port && m.set(k.sw + '|' + k.port, e.name + ' (' + k.nic + ')'))));
  return m;
};
// the first Ethernet1/N where N to N+count-1 are free on every switch given
const freePort = (sws, count, also) => {
  const u = usedPorts();
  for (let k = 1; k < 200; k++) {
    let free = true;
    for (const sw of sws) for (let i = 0; i < count; i++) if (u.has(sw + '|Ethernet1/' + (k + i)) || also.has(sw + '|Ethernet1/' + (k + i))) free = false;
    if (free) return 'Ethernet1/' + k;
  }
  return '';
};
const formPorts = (vss, n) => {
  const o = new Set();
  vss.forEach((v) =>
    v.nics.forEach((k) => {
      for (let i = 0; i < n; i++) if (k.port) o.add(k.sw + '|' + portAt(k.port, i));
    }),
  );
  return o;
};
// [kind, label, port, path or user, who signs in to a web page, 'ip' to use the address even when there is a name]
const USUAL_WAYS = {
  nutanix: {
    cl: [
      ['web', 'Prism Element', '9440', '', PRISM_USER],
      ['ssh', 'Prism leader', '', 'admin', '', 'ip'],
      ['ssh', 'Prism leader', '', 'nutanix', '', 'ip'],
    ],
    node: [['ssh', '', '', 'root']],
    ctl: [
      ['ssh', '', '', 'admin', '', 'ip'],
      ['ssh', '', '', 'nutanix', '', 'ip'],
    ],
    oob: [['web', 'IPMI', '', '', 'ADMIN']],
  },
  'nutanix-esxi': {
    cl: [
      ['web', 'Prism Element', '9440', '', PRISM_USER],
      ['ssh', 'Prism leader', '', 'admin', '', 'ip'],
      ['ssh', 'Prism leader', '', 'nutanix', '', 'ip'],
    ],
    node: [
      ['web', 'Host client', '', '/ui', 'root'],
      ['ssh', '', '', 'root'],
    ],
    ctl: [
      ['ssh', '', '', 'admin', '', 'ip'],
      ['ssh', '', '', 'nutanix', '', 'ip'],
    ],
    oob: [['web', 'IPMI', '', '', 'ADMIN']],
  },
  'nutanix-hyperv': {
    cl: [
      ['web', 'Prism Element', '9440', '', PRISM_USER],
      ['ssh', 'Prism leader', '', 'admin', '', 'ip'],
      ['ssh', 'Prism leader', '', 'nutanix', '', 'ip'],
    ],
    node: [['rdp', '', '', '']],
    ctl: [
      ['ssh', '', '', 'admin', '', 'ip'],
      ['ssh', '', '', 'nutanix', '', 'ip'],
    ],
    oob: [['web', 'IPMI', '', '', 'ADMIN']],
  },
  vmware: {
    vc: [['web', 'vCenter', '', '/ui', 'administrator@vsphere.local']],
    node: [
      ['web', 'Host client', '', '/ui'],
      ['ssh', '', '', 'root'],
    ],
    oob: [['web', 'iDRAC / iLO', '', '']],
  },
  microsoft: { node: [['rdp', '', '', '']], oob: [['web', 'BMC', '', '']] },
  oracle: { node: [['ssh', '', '', 'oracle']] },
  k8s: { node: [['ssh', '', '', '']] },
  other: {
    node: [
      ['web', 'Proxmox', '8006', ''],
      ['ssh', '', '', 'root'],
    ],
  },
};
// Edit the whole cluster: the New cluster form filled with a cluster that exists. Each part keeps its id, so what depends on it,
// its accounts, licences and bookings follow. The network of the nodes stays on its own page (one layout, ports per node).
function clusterDraftOf(cl) {
  const parts = S.elements.filter((x) => x.part === cl.id),
    meta = cl.meta || {};
  const P_ = PLATS.find((x) => x.id === meta.platform) || PLATS.find((x) => x.cl === cl.kind) || PLATS.find((x) => x.id === 'other'),
    K = !!P_.k8s;
  const num = (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true });
  const ctlAll = P_.ctl ? parts.filter((x) => x.kind === P_.ctl.type) : [];
  let nodes0 = parts.filter((x) => !ctlAll.includes(x));
  nodes0 = K
    ? nodes0
        .filter((x) => x.kind === 'Control plane')
        .sort(num)
        .concat(nodes0.filter((x) => x.kind !== 'Control plane').sort(num))
    : nodes0.sort(num);
  const left = ctlAll.slice().sort(num),
    hostOf = (x) => (x.deps || []).map((d) => d.id).find((id) => nodes0.some((nd) => nd.id === id));
  const ctls0 = nodes0
    .map((nd) => {
      const k = left.findIndex((x) => hostOf(x) === nd.id);
      return k >= 0 ? left.splice(k, 1)[0] : null;
    })
    .map((x) => x || left.shift() || null);
  const bag = (x, roles) => {
    if (!x) return {};
    const ips = {},
      extra = [];
    x.ips.forEach((ip) => {
      const r = (x.roles || {})[ip] || '';
      if (roles.includes(r) && !ips[r]) ips[r] = ip;
      else extra.push({ role: r || 'Address', ip });
    });
    return { id: x.id, name: x.name, ips, extra };
  };
  const dom = ((cl.fqdns || [])[0] || '').split('.').slice(1).join('.');
  const groups = (cl.deps || []).filter((d) => d.ids),
    outside = (cl.deps || []).filter((d) => d.id);
  const runOn = K ? (nodes0[0] && (nodes0[0].deps || []).map((d) => d.id).find((id) => nodes0.every((nd) => (nd.deps || []).some((d) => d.id === id)))) || 'metal' : null;
  const pool = (cl.ranges || []).find((r) => r.role === 'Load balancer pool'),
    netOf = (re) => ((cl.nets || []).find((x) => re.test(x.role)) || {}).cidr;
  const row = S.servers.find((x) => x.f === (cl.fqdns || [])[0]);
  const cpN = K ? nodes0.filter((x) => x.kind === 'Control plane').length : 0;
  return {
    plat: P_.id,
    name: cl.name,
    dom,
    env: cl.env || S.envNames[0],
    n: String(nodes0.length),
    cp: String(cpN || 1),
    w: String(K ? nodes0.length - cpN : 3),
    nodes: Object.fromEntries(nodes0.map((x, i) => [i, { ...bag(x, P_.roles), ports: Object.fromEntries((x.net || []).flatMap((v) => v.nics.map((k) => [v.name + '|' + k.nic, k.port || '']))) }])),
    ctls: P_.ctl ? Object.fromEntries(ctls0.map((x, i) => [i, bag(x, P_.ctl.roles)])) : {},
    cl: cl.ips.map((ip) => ({ role: (cl.roles || {})[ip] || '', v: ip })),
    need: groups[0] ? String(groups[0].need) : null,
    wNeed: groups[1] ? String(groups[1].need) : null,
    deps: Object.fromEntries(outside.filter((d) => d.id !== runOn).map((d) => [d.id, true])),
    runOn,
    lbFrom: pool ? pool.from : '',
    lbTo: pool ? pool.to : '',
    pods: netOf(/pod/i) || '10.244.0.0/16',
    svc: netOf(/service/i) || '10.96.0.0/12',
    dist: meta.dist || 'kubeadm',
    cni: meta.cni || 'Calico',
    vss: (nodes0[0] && nodes0[0].net) || [],
    envCats: row ? row.cats : null,
    envOn: !!row || parts.some((x) => S.servers.some((v) => v.f === (x.fqdns || [])[0])),
    envPick: (() => {
      const inE = (l) => l.some((x) => x && S.servers.some((v) => v.f === (x.fqdns || [])[0]));
      return { cl: true, nodes: inE(K ? nodes0.slice(0, cpN) : nodes0), ws: inE(nodes0.slice(cpN)), ctls: inE(ctls0) };
    })(),
    step: 1,
    edit: { id: cl.id, name: cl.name, fq: (cl.fqdns || [])[0] || '', ids: parts.map((x) => x.id) },
  };
}
class ClusterNew extends Base {
  constructor(p) {
    super(p);
    if (S.clusterDraft) {
      const d = S.clusterDraft;
      S.clusterDraft = null;
      this.state = { ...this.state, ...d, shown: this.mark(64) };
    }
  }
  state = {
    step: 1,
    plat: 'nutanix',
    name: '',
    dom: defDomain(),
    env: S.envNames[0],
    n: 3,
    nodes: {},
    ctls: {},
    vss: firstNet('nutanix', freePort(swPair().filter(Boolean), 3, new Set())),
    busy: false,
    cl: null,
    need: null,
    deps: Object.fromEntries(
      S.elements
        .filter((e) => e.kind === 'Network')
        .slice(0, 1)
        .map((e) => [e.id, true]),
    ),
    take: true,
    waysOn: true,
    dist: 'kubeadm',
    cp: '3',
    w: '3',
    runOn: null,
    lbFrom: '',
    lbTo: '',
    cni: 'Calico',
    pods: '10.244.0.0/16',
    svc: '10.96.0.0/12',
    wNeed: null,
    envOn: true,
    envPick: { cl: true, nodes: true, ctls: true, ws: true },
    envCats: null,
    catOpen: false,
    err: '',
    shown: {},
  };
  renderVals() {
    const s0 = this.state,
      P_ = PLATS.find((x) => x.id === s0.plat),
      s = { ...s0, envCats: s0.envCats || [P_.k8s ? 'Kubernetes' : 'Virtualization'] },
      K = !!P_.k8s,
      cpN = K ? +s.cp : 0,
      wN = K ? Math.max(0, Math.min(50, Math.floor(+s.w) || 0)) : 0,
      n = K ? cpN + wN : Math.max(1, Math.min(32, +s.n || 1)),
      base = s.name.trim() || 'cluster',
      dom = s.dom.trim().replace(/^\./, ''),
      fq = (x) => (x ? x + (dom ? '.' + dom : '') : '');
    const up = (o) => this.setState({ ...o, err: '' });
    // Edit the whole cluster: the cluster and its parts are not in their own way (names, addresses, ports, ranges)
    const ED = s.edit || null,
      edIds = new Set(ED ? [ED.id, ...ED.ids] : []),
      edNames = new Set(S.elements.filter((e) => edIds.has(e.id)).map((e) => e.name.toLowerCase()));
    const freeName = (pre, i, bagKey) => {
      const used = new Set(
        Object.values(s[bagKey] || {})
          .map((b) => b && b.name)
          .filter(Boolean),
      );
      let k = i + 1;
      while (used.has(pre + k)) k++;
      return pre + k;
    };
    const nodeName = (i) =>
      s.nodes[i] && s.nodes[i].name !== undefined
        ? s.nodes[i].name
        : ED
          ? K
            ? freeName(base + (i < cpN ? '-cp' : '-w'), i < cpN ? i : i - cpN, 'nodes')
            : freeName(base + '-' + (P_.ctl ? 'n' : P_.word === 'host' ? 'h' : 'n'), i, 'nodes')
          : K
            ? base + (i < cpN ? '-cp' + (i + 1) : '-w' + (i - cpN + 1))
            : base + '-' + (P_.ctl ? 'n' : P_.word === 'host' ? 'h' : 'n') + (i + 1);
    const kindOf = (i) => (K ? (i < cpN ? 'Control plane' : 'Worker') : P_.node);
    const ctlName = (i) => (s.ctls[i] && s.ctls[i].name !== undefined ? s.ctls[i].name : ED ? freeName(base + '-cvm', i, 'ctls') : base + '-cvm' + (i + 1));
    const val = (bag, i, role) => ((bag[i] || {}).ips || {})[role] || '';
    const clIps = s.cl || P_.clRoles.map((role) => ({ role, v: '' }));
    // every address typed, for duplicates and clashes
    const all = [];
    for (let i = 0; i < n; i++) {
      P_.roles.forEach((r) => all.push({ v: val(s.nodes, i, r), who: nodeName(i), role: r }));
      if (P_.ctl) P_.ctl.roles.forEach((r) => all.push({ v: val(s.ctls, i, r), who: ctlName(i), role: r }));
    }
    clIps.forEach((c) => all.push({ v: c.v, who: base, role: c.role }));
    const count = {};
    all.forEach((a) => {
      if (a.v.trim()) count[a.v.trim()] = (count[a.v.trim()] || 0) + 1;
    });
    const rangeName = (r, x) =>
      r.type === 'dhcp'
        ? 'the DHCP range of ' + x.name
        : r.type === 'ipam'
          ? 'the ' + (r.note ? r.note.toLowerCase() : 'address pool') + ' of ' + ((S.elements.find((e) => e.id === r.el) || {}).name || x.name)
          : 'a reserved range of ' + x.name + (r.note ? ' (' + r.note + ')' : '');
    const subOf = (ip) =>
      S.subnets.find((x) => {
        const c = cidrOf(x.cidr);
        return c && isV4(ip) && ip2n(ip) >= c.lo && ip2n(ip) <= c.hi;
      });
    const over = new Set(s.over || []);
    // Components replaced by this cluster (from a scan); deleted at Create, once the name is typed. The same rule as the server for the name.
    const rep = (s.replace || []).map((id) => S.elements.find((e) => e.id === id)).filter(Boolean),
      repIds = new Set(rep.map((e) => e.id)),
      repNames = new Set(rep.map((e) => e.name.toLowerCase()));
    const rpNeed = (() => {
      const by = (l) => l.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
      const l = by(rep.filter((e) => rep.some((o) => o.part === e.id)));
      const top = l.length ? l : by(rep.filter((e) => !e.part));
      return (top[0] || by([...rep])[0] || {}).name || '';
    })();
    const rpOk = !rep.length || (s.rpTyped || '').trim() === rpNeed;
    const skip = new Set([...repIds, ...edIds]),
      skipNames = new Set([...repNames, ...edNames]);
    // addresses of the form taken in their subnet under another name: they can be taken over
    const otherName = (ip) => {
      const x = subOf(ip),
        t = x && x.ips.find((k) => k.ip === ip);
      if (
        !t ||
        S.elements.some((e) => !skip.has(e.id) && e.ips.includes(ip)) ||
        skipNames.has((t.host || '').toLowerCase()) ||
        all.some((a) => a.v.trim() === ip && (t.host === a.who || t.fqdn === fq(a.who)))
      )
        return null;
      return { x, t };
    };
    const clash = (v) => {
      const ip = v.trim();
      if (!ip) return '';
      if (!isV4(ip)) return 'Not an IPv4 address';
      if (count[ip] > 1) return 'Used twice in this form';
      if (inLb(ip)) return 'In the load balancer pool of this cluster';
      const e = S.elements.find((x) => !skip.has(x.id) && x.ips.includes(ip));
      if (e) return 'Already on ' + e.name;
      const x = subOf(ip);
      if (!x) return '';
      const c = cidrOf(x.cidr);
      if (ip2n(ip) === c.lo || ip2n(ip) === c.hi) return (ip2n(ip) === c.lo ? 'Network' : 'Broadcast') + ' address of ' + x.name;
      if (x.gw === ip) return 'Gateway of ' + x.name;
      // an address taken for the same name (found by a scan, or written before) is taken over by the new component
      // Or, when the admin chose to, an address taken under another name
      const t = x.ips.find((k) => k.ip === ip);
      if (t && !over.has(ip) && !skipNames.has((t.host || '').toLowerCase()) && !all.some((a) => a.v.trim() === ip && (t.host === a.who || t.fqdn === fq(a.who))))
        return 'Taken in ' + x.name + ' by ' + (t.host || t.owner);
      if (t) return '';
      const r = (x.ranges || []).find((g) => !edIds.has(g.el) && isV4(g.from) && isV4(g.to) && ip2n(ip) >= ip2n(g.from) && ip2n(ip) <= ip2n(g.to));
      return r ? 'In ' + rangeName(r, x) : '';
    };
    const lb = { a: s.lbFrom.trim(), b: s.lbTo.trim() },
      inLb = (ip) => K && isV4(lb.a) && isV4(lb.b) && isV4(ip) && ip2n(ip) >= ip2n(lb.a) && ip2n(ip) <= ip2n(lb.b);
    const lbErr = (() => {
      if (!K || (!lb.a && !lb.b)) return '';
      if (!lb.a || !lb.b) return 'Give both ends of the pool';
      if (!isV4(lb.a) || !isV4(lb.b)) return 'Not an IPv4 address';
      const a = ip2n(lb.a),
        b = ip2n(lb.b);
      if (a > b) return 'The first address is after the last one';
      if (b - a > 1023) return 'At most 1024 addresses';
      const x = subOf(lb.a);
      if (x !== subOf(lb.b)) return 'Both ends must be in the same subnet';
      const mine = all.find((z) => isV4(z.v.trim()) && ip2n(z.v.trim()) >= a && ip2n(z.v.trim()) <= b);
      if (mine) return 'Contains ' + mine.v.trim() + ', ' + mine.role + ' of ' + mine.who;
      const e = S.elements.find((el) => !skip.has(el.id) && el.ips.some((ip) => isV4(ip) && ip2n(ip) >= a && ip2n(ip) <= b));
      if (e) return 'Contains an address of ' + e.name;
      if (!x) return '';
      const c = cidrOf(x.cidr);
      if (a <= c.lo || b >= c.hi) return 'Contains the network or broadcast address of ' + x.name;
      if (x.gw && ip2n(x.gw) >= a && ip2n(x.gw) <= b) return 'Contains the gateway of ' + x.name;
      const t = x.ips.find((k) => !skipNames.has((k.host || '').toLowerCase()) && ip2n(k.ip) >= a && ip2n(k.ip) <= b);
      if (t) return 'Contains ' + t.ip + ', taken by ' + (t.host || t.owner);
      const r = (x.ranges || []).find((g) => !edIds.has(g.el) && isV4(g.from) && isV4(g.to) && ip2n(g.from) <= b && a <= ip2n(g.to));
      return r ? 'Overlaps ' + rangeName(r, x) : '';
    })();
    const netErr = (t, what, other) => {
      const c = cnetOf(t);
      if (!c) return 'Not a network, like ' + (what === 'pods' ? '10.244.0.0/16' : '10.96.0.0/12');
      const x = S.subnets.find((k) => {
        const d = cidrOf(k.cidr);
        return d && d.lo <= c.hi && c.lo <= d.hi;
      });
      if (x) return 'Overlaps ' + x.name + ', ' + x.cidr + ': ' + what + ' could not reach it';
      const o = cnetOf(other);
      return o && o.lo <= c.hi && c.lo <= o.hi ? 'Overlaps the ' + (what === 'pods' ? 'service' : 'pod') + ' network' : '';
    };
    const podsErr = K ? netErr(s.pods, 'pods', s.svc) : '',
      svcErr = K ? netErr(s.svc, 'services', s.pods) : '';
    const cellErr = (v, need, key) => (need && !v.trim() && s.shown[key] ? 'Needed' : clash(v));
    const setIp = (bagKey, i, role, v) => {
      const bag = { ...s[bagKey] };
      bag[i] = { ...(bag[i] || {}), ips: { ...((bag[i] || {}).ips || {}), [role]: v.trim() } };
      up({ [bagKey]: bag });
    };
    const setName = (bagKey, i, v) => {
      const bag = { ...s[bagKey] };
      bag[i] = { ...(bag[i] || {}), name: v.trim().toLowerCase() };
      up({ [bagKey]: bag });
    };
    const fill = (bagKey, role, label) => () => {
      const first = val(s[bagKey], 0, role);
      if (!isV4(first)) return toast('Type the address of the first row, then Fill down.');
      const bag = { ...s[bagKey] };
      for (let i = 1; i < n; i++) bag[i] = { ...(bag[i] || {}), ips: { ...((bag[i] || {}).ips || {}), [role]: bump(first, i) } };
      up({ [bagKey]: bag });
      toast(label + ': ' + first + ' to ' + bump(first, n - 1));
    };
    const dropAt = (i) => {
      const shift = (bag) => {
        const o = {};
        Object.keys(bag || {})
          .map(Number)
          .forEach((k) => {
            if (k < i) o[k] = bag[k];
            else if (k > i) o[k - 1] = bag[k];
          });
        return o;
      };
      const p1 = i === 0 ? (s.nodes[1] || {}).ports || {} : null,
        vss1 = p1 ? (s.vss || []).map((v) => ({ ...v, nics: v.nics.map((k) => ({ ...k, port: p1[v.name.trim() + '|' + k.nic.trim()] || k.port })) })) : s.vss;
      up({ vss: vss1, nodes: shift(s.nodes), ctls: shift(s.ctls), need: null, ...(K ? (i < cpN ? { cp: String(cpN - 1) } : { w: String(wN - 1) }) : { n: String(n - 1) }) });
    };
    const rows = (bagKey, roles, nameOf, what) =>
      Array.from({ length: n }, (_, i) => ({
        id: (s[bagKey][i] || {}).id || '',
        extra: (s[bagKey][i] || {}).extra || [],
        canDrop: !!ED && bagKey === 'nodes' && n > 1,
        drop: () => dropAt(i),
        dropAl: 'Remove ' + nameOf(i) + (P_.ctl ? ' and its ' + P_.ctl.word : ''),
        dropLabel: P_.ctl ? 'Remove with its ' + P_.ctl.word : 'Remove',
        name: nameOf(i),
        onName: (e) => setName(bagKey, i, e.target.value),
        nameAl: 'Name of ' + what + ' ' + (i + 1),
        fqdn: fq(nameOf(i)),
        sub: (K && bagKey === 'nodes' ? kindOf(i) + ' · ' : '') + fq(nameOf(i)),
        cells: roles.map((r, k) => {
          const v = val(s[bagKey], i, r),
            er = cellErr(v, k === 0, bagKey + i);
          return { v, on: (e) => setIp(bagKey, i, r, e.target.value), al: r + ' address of ' + nameOf(i), ph: k === 0 ? 'Needed' : 'Optional', err: er, bad: !!er, line: er ? '#9b1219' : '#a0827f' };
        }),
      }));
    const cols = (bagKey, roles) => roles.map((r) => ({ label: r, fill: fill(bagKey, r, r), fillAl: 'Fill the ' + r + ' addresses down from the first row, one more each time' }));
    const nodeRows = rows('nodes', P_.roles, nodeName, P_.word),
      ctlRows = P_.ctl ? rows('ctls', P_.ctl.roles, ctlName, P_.ctl.word) : [];
    const steps = [
      { k: 1, label: 'Platform and name' },
      { k: 2, label: P_.word === 'host' ? 'Hosts' : 'Nodes' },
    ].concat(P_.ctl ? [{ k: 3, label: P_.ctl.word + 's' }] : [], [
      { k: 4, label: 'Cluster' },
      { k: 5, label: ED ? 'Check and save' : 'Check and create' },
    ]);
    const order = steps.map((x) => x.k),
      at = order.indexOf(s.step);
    const sameName = (x) => S.elements.find((e) => !skip.has(e.id) && e.name.toLowerCase() === x.toLowerCase());
    const showNet = !K || s.runOn === 'metal' || (s.runOn === null && !S.elements.some(isHost)),
      vss = s.vss || [],
      NW = NETW[P_.id],
      defUse = NW.use,
      swName = (id) => (S.elements.find((e) => e.id === id) || {}).name || '?';
    const useOf = (v, j) => (v.use === null ? (j === 0 ? defUse : '') : v.use);
    // When editing, each node keeps its own ports (s.nodes[i].ports, by vswitch|NIC); new ones count up from the first node
    const pkey = (v, k) => v.name.trim() + '|' + k.nic.trim();
    const portOf = (i, v, k) => {
      if (!ED || i === 0) return portAt(k.port, i);
      const o = ((s.nodes[i] || {}).ports || {})[pkey(v, k)];
      return o != null ? o : portAt(k.port, i);
    };
    const taken = usedPorts(skip),
      count2 = {};
    vss.forEach((v) =>
      v.nics.forEach((k) => {
        if (!k.sw) return;
        for (let i = 0; i < n; i++) {
          const pt = portOf(i, v, k);
          if (pt) {
            const key = k.sw + '|' + pt;
            count2[key] = (count2[key] || 0) + 1;
          }
        }
      }),
    );
    const portErrAt = (i, v, k) => {
      const pt = portOf(i, v, k),
        key = k.sw + '|' + pt;
      if (!pt || !k.sw) return '';
      if (count2[key] > 1) return pt + ' on ' + swName(k.sw) + ' is used twice in this form';
      if (taken.has(key)) return pt + ' on ' + swName(k.sw) + ' is already used by ' + taken.get(key);
      return '';
    };
    const portErr = (k, v) => {
      if (!k.port && !ED) return '';
      for (let i = 0; i < n; i++) {
        const e = portErrAt(i, v, k);
        if (e) return e;
      }
      return '';
    };
    const nicCount = {};
    vss.forEach((v) =>
      v.nics.forEach((k) => {
        const x = k.nic.trim();
        if (x) nicCount[x] = (nicCount[x] || 0) + 1;
      }),
    );
    const nicErr = (k) => (!k.nic.trim() ? 'Give the NIC a name' : nicCount[k.nic.trim()] > 1 ? 'Used twice' : '');
    const vsCount = {};
    vss.forEach((v) => {
      const x = v.name.trim();
      vsCount[x] = (vsCount[x] || 0) + 1;
    });
    const setVs = (j, o) => up({ vss: vss.map((v, m) => (m === j ? { ...v, ...o } : v)), netTouched: true });
    const setNic = (j, q, o) => setVs(j, { nics: vss[j].nics.map((k, m) => (m === q ? { ...k, ...o } : k)) });
    const nextNic = (plus = 0) => NW.nic + (Math.max(NW.n0 - 1, ...vss.flatMap((v) => v.nics.map((k) => +((k.nic.match(/(\d+)$/) || [])[1] ?? -1)))) + 1 + plus);
    const names = [base].concat(
      nodeRows.map((r) => r.name),
      ctlRows.map((r) => r.name),
    );
    // what blocks each step
    const issues = (k) => {
      const out = [];
      if (k === 1) {
        if (!s.name.trim()) out.push('Give the cluster a name.');
        else if (sameName(base)) out.push('A component is already called ' + base + '.');
        if (K ? !(+s.w >= 0 && +s.w <= 50 && Math.floor(+s.w) === +s.w) : !(+s.n >= 1 && +s.n <= 32)) out.push(K ? 'Between 0 and 50 worker nodes.' : 'Between 1 and 32 ' + P_.word + 's.');
      }
      const tab = (list, what) =>
        list.forEach((r, i) => {
          if (!r.name.trim()) out.push(what + ' ' + (i + 1) + ' has no name.');
          else if (sameName(r.name)) out.push('A component is already called ' + r.name + '.');
          else if (names.filter((x) => x === r.name).length > 1) out.push(r.name + ' is used twice.');
          r.cells.forEach((c, j) => {
            if (j === 0 && !c.v) out.push(r.name + ': its ' + (k === 3 ? P_.ctl.roles[0] : P_.roles[0]) + ' address is needed.');
            else if (c.v && clash(c.v)) out.push(r.name + ', ' + c.al.split(' address')[0] + ': ' + clash(c.v) + '.');
          });
        });
      if (k === 2) {
        tab(nodeRows, P_.node);
        (showNet ? vss : []).forEach((v) => {
          const nm_ = v.name.trim();
          if (!nm_) out.push('Give each ' + NW.one + ' a name.');
          else if (vsCount[nm_] > 1) out.push('Two ' + NW.one + (NW.one === 'virtual switch' ? 'es' : 's') + ' are called ' + nm_ + '.');
          v.nics.forEach((q) => {
            if (nicErr(q)) out.push((nm_ || 'A ' + NW.one) + ', ' + (q.nic.trim() || 'a NIC') + ': ' + nicErr(q).toLowerCase() + '.');
            if (portErr(q, v)) out.push(portErr(q, v) + '.');
          });
        });
      }
      if (k === 3 && P_.ctl) tab(ctlRows, P_.ctl.word);
      if (k === 4 && K) {
        if (lbErr) out.push('Load balancer pool: ' + lbErr + '.');
        if (podsErr) out.push('Pod network: ' + podsErr + '.');
        if (svcErr) out.push('Service network: ' + svcErr + '.');
      }
      if (k === 4)
        clIps.forEach((c) => {
          if (c.v && clash(c.v)) out.push(c.role + ': ' + clash(c.v) + '.');
          if (c.v && !c.role.trim()) out.push(c.v + ': say what this address is for.');
        });
      return out;
    };
    const goTo = (k) => {
      const bad = order.filter((x) => x < k).find((x) => issues(x).length);
      if (bad && bad !== s.step) return up({ step: bad, shown: { ...s.shown, ...this.mark(n) } });
      up({ step: k });
    };
    const next = () => {
      const bad = issues(s.step);
      if (bad.length) return this.setState({ err: bad[0] + (bad.length > 1 ? ' (and ' + (bad.length - 1) + ' more)' : ''), shown: { ...s.shown, ...this.mark(n) } });
      up({ step: order[at + 1] });
      setTimeout(() => window.scrollTo(0, 0));
    };
    const gN = K ? cpN : n,
      needN = s.need === null ? P_.need(gN) : Math.min(+s.need, gN);
    const wNeedN = s.wNeed === null ? Math.min(1, wN) : Math.min(+s.wNeed, wN),
      gWord = K ? 'control-plane node' : P_.ctl ? P_.ctl.word : P_.word;
    const hosts = S.elements.filter(isHost).sort(byName);
    const runOn = s.runOn !== null ? s.runOn : (hosts.find((e) => e.env === s.env) || hosts[0] || {}).id || 'metal',
      onHost = K && runOn !== 'metal' && hosts.find((e) => e.id === runOn);
    const deps = S.elements.filter((e) => ['Network', 'Switch', 'DNS service', 'Directory'].includes(e.kind));
    const swUsed = new Set(showNet ? vss.flatMap((v) => v.nics.map((k) => k.sw)).filter(Boolean) : []),
      swFollow = showNet && swUsed.size > 0;
    const depOn = (e) => (e.kind === 'Switch' && swFollow ? swUsed.has(e.id) : !!s.deps[e.id]);
    const clRows = clIps.map((c, i) => {
      const er = c.v ? clash(c.v) : '';
      return {
        role: c.role,
        onRole: (e) => up({ cl: clIps.map((x, j) => (j === i ? { ...x, role: e.target.value } : x)) }),
        roleAl: 'What address ' + (i + 1) + ' is for',
        hint: P_.hints[c.role] || '',
        v: c.v,
        on: (e) => up({ cl: clIps.map((x, j) => (j === i ? { ...x, v: e.target.value.trim() } : x)) }),
        al: c.role + ' address of the cluster',
        ph: 'IP address',
        err: er,
        bad: !!er,
        line: er ? '#9b1219' : '#a0827f',
        del: () => up({ cl: clIps.filter((_, j) => j !== i) }),
        delAl: 'Remove the address for ' + c.role,
      };
    });
    // review
    const addrs = [];
    nodeRows.forEach((r) => r.cells.forEach((c, k) => c.v && addrs.push({ ip: c.v, who: r.name, role: P_.roles[k] })));
    ctlRows.forEach((r) => r.cells.forEach((c, k) => c.v && addrs.push({ ip: c.v, who: r.name, role: P_.ctl.roles[k] })));
    clIps.forEach((c) => c.v && addrs.push({ ip: c.v, who: base, role: c.role }));
    const inSub = addrs.filter((a) => subOf(a.ip)),
      outSub = addrs.filter((a) => !subOf(a.ip)),
      lbSub = K && lb.a && !lbErr ? subOf(lb.a) : null;
    // the network a node gets: the layout with its own ports. When editing, a node keeps the network it has until the layout or a port is changed
    const netFor = (r, i) =>
      ED && !s.netTouched && elOf(r.id)
        ? elOf(r.id).net
        : vss.map((v, j) => ({
            name: v.name.trim(),
            use: useOf(v, j),
            bond: modeFor(P_.id, v.mode) === 'No bond' ? '' : NW.bond(v.name.trim()),
            mode: modeFor(P_.id, v.mode),
            stop: v.stop,
            nics: v.nics.filter((k) => k.sw).map((k) => ({ nic: k.nic.trim(), sw: k.sw, port: portOf(i, v, k) })),
          }));
    const nicText = (i) =>
      vss.length
        ? vss
            .map(
              (v) => v.name.trim() + ' (' + modeFor(s.plat, v.mode) + '): ' + (v.nics.map((k) => k.nic + ' → ' + swName(k.sw) + (portOf(i, v, k) ? ' ' + portOf(i, v, k) : '')).join(', ') || 'no NIC'),
            )
            .join('; ')
        : 'No uplink';
    const ipText = (r, roles) =>
      r.cells
        .map((c, k) => (c.v ? roles[k] + ' ' + c.v : ''))
        .filter(Boolean)
        .join(', ');
    const allIssues = order.filter((k) => k < 5).flatMap(issues);
    const inEnv = (f) => S.servers.find((x) => x.f.toLowerCase() === f.toLowerCase());
    const clIp = (clIps.find((c) => c.v) || {}).v || '';
    const envGroups = (
      K
        ? [
            { k: 'nodes', label: 'Its ' + nOf(cpN, 'control-plane node', 'control-plane nodes'), list: nodeRows.slice(0, cpN).map((r) => ({ id: r.id, name: r.name, f: r.fqdn, ip: r.cells[0].v })) },
          ].concat(wN ? [{ k: 'ws', label: 'Its ' + nOf(wN, 'worker', 'workers'), list: nodeRows.slice(cpN).map((r) => ({ id: r.id, name: r.name, f: r.fqdn, ip: r.cells[0].v })) }] : [])
        : [{ k: 'nodes', label: 'Its ' + nOf(n, P_.word, P_.word + 's'), list: nodeRows.map((r) => ({ id: r.id, name: r.name, f: r.fqdn, ip: r.cells[0].v })) }]
    ).concat(P_.ctl ? [{ k: 'ctls', label: 'Its ' + nOf(n, P_.ctl.word, P_.ctl.word + 's'), list: ctlRows.map((r) => ({ id: r.id, name: r.name, f: r.fqdn, ip: r.cells[0].v })) }] : []);
    const envCl = { id: ED ? ED.id : '', name: base, f: fq(base), ip: clIp },
      envParts = envGroups
        .filter((g) => s.envPick[g.k])
        .flatMap((g) => g.list)
        .filter((x) => x.f && x.ip);
    const envAll = s.envOn && envCl.ip ? [envCl].concat(envParts) : [];
    const wasIn = (x) => {
      const e = x.id && S.elements.find((k) => k.id === x.id);
      return !!(e && (e.fqdns || [])[0] && inEnv(e.fqdns[0]));
    };
    const envNew = envAll.filter((x) => !inEnv(x.f) && !wasIn(x)),
      envOld = envAll.filter((x) => inEnv(x.f) || wasIn(x));
    const UW = USUAL_WAYS[P_.id] || {},
      oobRole = P_.roles.find((r) => /IPMI|iDRAC|iLO|BMC/.test(r));
    const mkWays = (list, host, ip) =>
      host ? (list || []).map(([kind, label, port, extra, user, via]) => ({ kind, label, host: via === 'ip' ? ip || host : host, port, extra, user: user || '', url: '' })) : [];
    const vcIp = (clIps.find((c) => c.role === 'vCenter' && c.v) || {}).v;
    const usual = !s.waysOn
      ? { cl: [], node: () => [], ctl: () => [] }
      : {
          cl: P_.id === 'vmware' ? mkWays(UW.vc, vcIp) : mkWays(UW.cl, dom ? fq(base) : clIp, clIp),
          node: (r) => mkWays(UW.node, dom ? r.fqdn : r.cells[0].v, r.cells[0].v).concat(oobRole ? mkWays(UW.oob, (r.cells[P_.roles.indexOf(oobRole)] || {}).v) : []),
          ctl: (r) => mkWays(UW.ctl, dom ? r.fqdn : r.cells[0].v, r.cells[0].v),
        };
    const wayText = (w) => wayName(w) + ' ' + (wayCmd(w) || wayLink(w)) + (w.user ? ' as ' + w.user : '');
    const usualText = [
      usual.cl.length ? usual.cl.map(wayName).join(', ') + ' on the cluster' : '',
      (UW.node || []).length ? (UW.node || []).map(([k, l, , x]) => (l || WAYS[k][0]) + (x && k === 'ssh' ? ' ' + x : '')).join(' and ') + ' on each ' + P_.word : '',
      (UW.ctl || []).length && P_.ctl ? (UW.ctl || []).map(([k, l, , x]) => (l || WAYS[k][0]) + (x ? ' ' + x : '')).join(', ') + ' on each ' + P_.ctl.word : '',
      oobRole && UW.oob ? 'the ' + oobRole + ' page of each ' + P_.word + ' that has one' : '',
    ]
      .filter(Boolean)
      .join(', ');
    const review = [
      {
        title: 'The cluster',
        items: [base + ' (' + P_.cl + (K ? ', ' + DISTS.find((d) => d.id === s.dist).t : '') + '), ' + s.env + (dom ? ', ' + fq(base) : '')].concat(
          clIps.filter((c) => c.v).map((c) => c.role + ': ' + c.v),
          K && lb.a ? ['Load balancer pool: ' + lb.a + ' to ' + lb.b] : [],
          K ? ['Pods: ' + s.pods.trim() + ' (' + s.cni + '), services: ' + s.svc.trim()] : [],
          K && wN ? ['Its workers: it needs at least ' + wNeedN + ' of ' + wN] : [],
          [
            'It needs at least ' + needN + ' of its ' + gN + ' ' + gWord + 's',
            'It depends on: ' +
              (deps
                .filter(depOn)
                .map((e) => e.name)
                .join(', ') || 'nothing else'),
          ],
        ),
      },
      {
        title: nOf(n, P_.node, P_.node + 's'),
        items: nodeRows.map((r, i) => r.name + ': ' + (K ? kindOf(i) + ', ' : '') + ipText(r, P_.roles) + '. ' + (onHost ? 'Runs on ' + onHost.name : nicText(i))),
      },
    ].concat(
      P_.ctl ? [{ title: nOf(n, P_.ctl.word, P_.ctl.word + 's'), items: ctlRows.map((r, i) => r.name + ': ' + ipText(r, P_.ctl.roles) + '. Runs on ' + nodeRows[i].name) }] : [],
      s.take
        ? [
            {
              title: 'Addresses taken in Network',
              items:
                inSub.length || lbSub
                  ? inSub
                      .map((a) => a.ip + ' in ' + subOf(a.ip).name + ', for ' + a.who + ' (' + a.role + ')')
                      .concat(lbSub ? [lb.a + ' to ' + lb.b + ' in ' + lbSub.name + ', the load balancer pool of ' + base] : [])
                  : ['None of these addresses is in one of your subnets.'],
            },
          ]
        : [],
      outSub.length ? [{ title: 'Not in a subnet: only written on the components', items: outSub.map((a) => a.ip + ', ' + a.who + ' (' + a.role + ')') }] : [],
      ED
        ? [
            {
              title: 'How to access them',
              items: ['Every part keeps its own, following its new name and addresses.'].concat(
                s.waysOn
                  ? nodeRows
                      .filter((r) => !r.id)
                      .flatMap((r) => usual.node(r).map((w) => r.name + ' (new): ' + wayText(w)))
                      .concat(ctlRows.filter((r) => !r.id).flatMap((r) => usual.ctl(r).map((w) => r.name + ' (new): ' + wayText(w))))
                  : [],
              ),
            },
          ]
        : s.waysOn
          ? [
              {
                title: 'How to access them',
                items: [].concat(
                  usual.cl.map((w) => base + ': ' + wayText(w)),
                  nodeRows.flatMap((r) => usual.node(r).map((w) => r.name + ': ' + wayText(w))),
                  ctlRows.flatMap((r) => usual.ctl(r).map((w) => r.name + ': ' + wayText(w))),
                ),
              },
            ]
          : [],
      envAll.length
        ? [
            {
              title: 'Added in Environments',
              items: envNew
                .map((x, k) => (x === envCl ? 'One row: ' : 'Listed under it: ') + x.f + ', ' + x.ip + (x === envCl ? ', ' + s.env + (s.envCats.length ? ', ' + s.envCats.join(', ') : '') : ''))
                .concat(envOld.map((x) => x.f + ' is already there: kept as it is, and listed under it')),
            },
          ]
        : [],
    );
    const pairs = (r, roles) => r.cells.map((cell, k) => ({ role: roles[k], ip: cell.v })).concat(r.extra || []);
    const elOf = (id) => (id ? S.elements.find((e) => e.id === id) : null),
      clEl = ED ? elOf(ED.id) : null;
    // the nodes that do not share the layout of the first one today (the layout of a cluster is one for all)
    const netDiffers = ED
      ? (() => {
          const sh = (l) => JSON.stringify((l || []).map((v) => [v.name, v.mode, v.nics.map((k) => [k.nic, k.sw])]));
          const ns = nodeRows.map((r) => elOf(r.id)).filter(Boolean);
          return ns.filter((x) => sh(x.net) !== sh(ns[0].net)).map((x) => x.name);
        })()
      : [];
    const removed = ED
      ? ED.ids
          .filter((id) => !nodeRows.some((r) => r.id === id) && !ctlRows.some((r) => r.id === id))
          .map(elOf)
          .filter(Boolean)
      : [];
    const rmOk = !removed.length || (s.rmTyped || '').trim() === ED.name;
    const changes =
      !ED || !clEl
        ? []
        : (() => {
            const out = [],
              oldDom = ED.fq.split('.').slice(1).join('.');
            const cmp = (x, name, list) => {
              if (x.name !== name) out.push(x.name + ' renamed ' + name);
              const old = {},
                nw = {};
              Object.entries(x.roles || {}).forEach(([ip, r]) => {
                old[r] = ip;
              });
              x.ips
                .filter((ip) => !(x.roles || {})[ip])
                .forEach((ip) => {
                  old.Address = ip;
                });
              list
                .filter((q) => q.ip)
                .forEach((q) => {
                  nw[q.role] = q.ip;
                });
              uniq(Object.keys(old).concat(Object.keys(nw))).forEach((r) => {
                if ((old[r] || '') !== (nw[r] || '')) out.push(name + ' ' + r + ': ' + (old[r] || 'none') + ' → ' + (nw[r] || 'none'));
              });
            };
            if ((clEl.env || '') !== s.env) out.push('Environment: ' + (clEl.env || 'none') + ' → ' + s.env);
            if (oldDom !== dom) out.push('Domain: ' + (oldDom || 'none') + ' → ' + (dom || 'none'));
            cmp(
              clEl,
              base,
              clIps.filter((q) => q.v).map((q) => ({ role: q.role, ip: q.v })),
            );
            nodeRows.forEach((r) => {
              const x = elOf(r.id);
              if (!x) out.push(r.name + ' added');
              else cmp(x, r.name, pairs(r, P_.roles));
            });
            ctlRows.forEach((r) => {
              const x = elOf(r.id);
              if (!x) out.push(r.name + ' added');
              else cmp(x, r.name, pairs(r, P_.ctl.roles));
            });
            removed.forEach((x) => out.push(x.name + ' removed'));
            const g0 = (clEl.deps || []).filter((d) => d.ids);
            if (g0[0] && +g0[0].need !== needN) out.push('It needs at least ' + needN + ' of its ' + gN + ' ' + gWord + 's (was ' + g0[0].need + ')');
            const d0 = (clEl.deps || [])
                .filter((d) => d.id && !(K && d.id === runOn))
                .map((d) => d.id)
                .sort()
                .join(),
              d1 = deps
                .filter(depOn)
                .map((e) => e.id)
                .sort()
                .join();
            if (d0 !== d1)
              out.push(
                'It depends on: ' +
                  (deps
                    .filter(depOn)
                    .map((e) => e.name)
                    .join(', ') || 'nothing else'),
              );
            const p0 = (clEl.ranges || []).find((r) => r.role === 'Load balancer pool');
            if (K && (p0 ? p0.from + '-' + p0.to : '') !== (lb.a ? lb.a + '-' + lb.b : '')) out.push('Load balancer pool: ' + (lb.a ? lb.a + ' to ' + lb.b : 'none'));
            if (s.netTouched && !onHost) {
              const shape = (l) => JSON.stringify((l || []).map((v) => [v.name, v.use || '', v.mode, !!v.stop, v.nics.map((k) => [k.nic, k.sw])]));
              const first = nodeRows.map((r) => elOf(r.id)).find(Boolean),
                nw0 = netFor(nodeRows[0], 0);
              if (!first || shape(first.net) !== shape(nw0) || netDiffers.length)
                out.push(
                  'Network of every ' +
                    P_.word +
                    ': ' +
                    (vss.map((v) => v.name.trim() + ' (' + modeFor(s.plat, v.mode) + '): ' + (v.nics.map((k) => k.nic + ' → ' + swName(k.sw)).join(', ') || 'no NIC')).join('; ') || 'no uplink'),
                );
              const lines = [];
              nodeRows.forEach((r, i) => {
                const x = elOf(r.id);
                if (!x) return;
                const was = {};
                (x.net || []).forEach((v) =>
                  v.nics.forEach((k) => {
                    was[v.name + '|' + k.nic] = k.sw + '|' + (k.port || '');
                  }),
                );
                netFor(r, i).forEach((v) =>
                  v.nics.forEach((k) => {
                    const w = was[v.name + '|' + k.nic],
                      now = k.sw + '|' + k.port;
                    if (w !== undefined && w !== now)
                      lines.push(r.name + ' ' + k.nic + ': ' + swName(w.split('|')[0]) + ' ' + (w.split('|')[1] || 'no port') + ' → ' + swName(k.sw) + ' ' + (k.port || 'no port'));
                  }),
                );
              });
              out.push(...lines.slice(0, 24));
              if (lines.length > 24) out.push('and ' + nOf(lines.length - 24, 'other port', 'other ports'));
            }
            return out;
          })();
    // the ways in of a part follow its new name and addresses
    const moveWays = (x, name, fqdn, list) => {
      const byRole = {};
      list
        .filter((q) => q.ip)
        .forEach((q) => {
          byRole[q.role] = q.ip;
        });
      const oldFq = (x.fqdns || [])[0];
      return (x.access || []).map((w) => {
        if (w.kind === 'other') return w;
        const h0 = (w.host || '').trim();
        let host = h0;
        if (oldFq && h0 === oldFq) host = fqdn || name;
        else if (h0 === x.name) host = name;
        else if (h0.startsWith(x.name + '-') || h0.startsWith(x.name + '.')) host = name + h0.slice(x.name.length);
        else {
          const r = (x.roles || {})[h0];
          if (r && byRole[r]) host = byRole[r];
        }
        return { ...w, host };
      });
    };
    const create = async () => {
      if (allIssues.length || s.busy || !rpOk || !rmOk || (ED && !changes.length)) return;
      const body = {
        platform: P_.id,
        name: base,
        kind: P_.cl,
        domain: dom,
        env: s.env,
        desc: (K ? DISTS.find((d) => d.id === s.dist).t : P_.label) + ' cluster of ' + nOf(n, P_.word, P_.word + 's'),
        access: toAccess(
          clEl
            ? moveWays(
                clEl,
                base,
                dom ? fq(base) : '',
                clIps.map((q) => ({ role: q.role, ip: q.v })),
              )
            : usual.cl,
        ),
        ips: clIps.filter((cell) => cell.v).map((cell) => ({ role: cell.role.trim(), ip: cell.v })),
        nodes: nodeRows.map((r, i) => ({
          id: r.id,
          name: r.name,
          kind: kindOf(i),
          ips: pairs(r, P_.roles),
          access: toAccess(elOf(r.id) ? moveWays(elOf(r.id), r.name, dom ? r.fqdn : '', pairs(r, P_.roles)) : usual.node(r)),
          net: onHost ? [] : netFor(r, i),
        })),
        ctls: ctlRows.map((r, i) => ({
          id: r.id,
          name: r.name,
          kind: P_.ctl.type,
          on: i,
          ips: pairs(r, P_.ctl.roles),
          access: toAccess(elOf(r.id) ? moveWays(elOf(r.id), r.name, dom ? r.fqdn : '', pairs(r, P_.ctl.roles)) : usual.ctl(r)),
        })),
        cp: K ? cpN : 0,
        need: needN,
        wneed: Math.max(1, wNeedN),
        deps: deps.filter(depOn).map((e) => e.id),
        runs_on: onHost ? onHost.id : '',
        pool: K && lb.a ? { from: lb.a, to: lb.b } : null,
        nets: K
          ? [
              { role: 'Pod network', cidr: s.pods.trim() },
              { role: 'Service network', cidr: s.svc.trim() },
            ]
          : [],
        meta: K ? { dist: s.dist, cni: s.cni } : {},
        take: s.take,
        takeover: [...over].filter((ip) => all.some((a) => a.v.trim() === ip)),
        servers: envNew.map((x) => x.name),
        cats: s.envCats,
        replace: rep.map((e) => e.id),
        confirm: rep.length ? (s.rpTyped || '').trim() : removed.length ? (s.rmTyped || '').trim() : '',
      };
      this.setState({ busy: true });
      if (ED) {
        const d = await act('PUT', '/api/clusters/' + ED.id, { ...body, replace: [], takeover: body.takeover }, base + ': ' + nOf(changes.length, 'change', 'changes') + ' saved');
        if (!d) return this.setState({ busy: false });
        S.compId = ED.id;
        return go(compHref(ED.id));
      }
      const d = await act('POST', '/api/clusters', body);
      if (!d) return this.setState({ busy: false });
      toast(
        base +
          ' created: ' +
          nOf(n, P_.word, P_.word + 's') +
          (P_.ctl ? ', ' + nOf(n, P_.ctl.word, P_.ctl.word + 's') : '') +
          (d.taken ? ', ' + nOf(d.taken, 'address', 'addresses') + ' taken' : '') +
          (d.servers ? ', ' + nOf(d.servers, 'server', 'servers') + ' added in Environments' : ''),
      );
      if (rep.length) setTimeout(() => toast(nOf(rep.length, 'component', 'components') + ' replaced: ' + rep.map((e) => e.name).join(', ')), 3200);
      go(compHref(d.id));
    };
    const c = (on) =>
      on ? { bg: '#2a1210', fg: '#ffffff', line: '#2a1210', dotBg: '#ffffff', dotFg: '#2a1210' } : { bg: '#ffffff', fg: '#2a1210', line: '#ecd9d7', dotBg: '#f8f0ef', dotFg: '#2a1210' };
    return {
      s5Title: ED ? 'Check and save' : 'Check and create',
      notEdit: !ED,
      isEd: !!ED,
      edAlone: () => {
        S.compEdit = ED.id;
        S.compBack = 'CompPage';
      },
      edNet:
        ED && s.step === 2 && !showNet
          ? 'The network of the ' +
            P_.word +
            "s stays as it is: change it on the cluster's page, Network of the nodes (one layout for every " +
            P_.word +
            ', then the ports). ' +
            (nodeRows.some((r) => !r.id) ? 'New ' + P_.word + 's get the same layout, without ports: give them there after saving.' : '')
          : '',
      title: ED ? 'Edit ' + ED.name : 'New cluster',
      subtitle: ED
        ? 'Every part keeps what depends on it, its accounts and its history. Check the changes in the last step before saving.'
        : 'Creates its ' + P_.word + 's' + (P_.ctl ? ', their ' + P_.ctl.word + 's' : '') + ' and the cluster in one go, with what each address is for. You can change everything later in Components.',
      steps: steps.map((x, i) => ({ ...c(x.k === s.step), label: x.label, mark: i < at ? '✓' : String(i + 1), cur: x.k === s.step ? 'step' : 'false', off: false, go: () => goTo(x.k) })),
      s1: s.step === 1,
      s2: s.step === 2,
      s3: s.step === 3,
      s4: s.step === 4,
      s5: s.step === 5,
      plats: PLATS.filter((x) => !ED || x.id === s.plat).map((x) => ({
        label: x.label,
        desc: x.desc,
        on: x.id === s.plat,
        border: x.id === s.plat ? '2px solid #2a1210' : '1px solid #ecd9d7',
        bg: x.id === s.plat ? '#f8f0ef' : '#ffffff',
        pick: () => !ED && up({ plat: x.id, vss: firstNet(x.id, freePort(swPair().filter(Boolean), x.k8s ? 6 : 3, new Set())), cl: null, need: null, wNeed: null, nodes: {}, ctls: {} }),
      })),
      name: s.name,
      onName: (e) => up({ name: e.target.value.toLowerCase().replace(/\s+/g, '-').slice(0, 40) }),
      nameHelp: 'Its ' + P_.word + 's are named from it: ' + nodeName(0) + (n > 1 ? ', ' + nodeName(K && wN ? cpN : 1) : '') + '…' + (P_.ctl ? ' and ' + ctlName(0) + '…' : ''),
      dom: s.dom,
      onDom: (e) => up({ dom: e.target.value.trim() }),
      env: s.env,
      envs: S.envNames,
      onEnv: (e) => up({ env: e.target.value }),
      countLabel: 'Number of ' + P_.word + 's',
      n: s.n,
      onN: (e) => up({ n: e.target.value, need: null }),
      k8s: K,
      notK8s: !K,
      dist: s.dist,
      dists: DISTS,
      onDist: (e) => up({ dist: e.target.value, ...(e.target.value === 'mini' ? { cp: '1', w: '0', need: null, wNeed: null } : {}) }),
      distHelp:
        s.dist === 'mini'
          ? 'One node runs the control plane and the workloads.'
          : s.dist === 'nkp'
            ? 'Give the addresses of the NKP cluster file, so IT Factory and NKP agree.'
            : 'The addresses and networks are the same for every distribution.',
      cp: s.cp,
      onCp: (e) => up({ cp: e.target.value, need: null }),
      w: s.w,
      onW: (e) => up({ w: e.target.value, wNeed: null }),
      runOn,
      onRunOn: (e) => up({ runOn: e.target.value }),
      runOpts: hosts.map((e) => ({ v: e.id, t: e.name + ' (' + e.kind + ', ' + (e.env || 'every environment') + ')' })).concat({ v: 'metal', t: 'Physical servers (bare metal)' }),
      runHelp: onHost ? 'Each node depends on ' + onHost.name + ': on the map, the cluster stops when ' + onHost.name + ' stops.' : 'Give the network of each node below.',
      showNet,
      lbFrom: s.lbFrom,
      lbTo: s.lbTo,
      onLbFrom: (e) => up({ lbFrom: e.target.value.trim(), lbTo: s.lbTo || '' }),
      onLbTo: (e) => up({ lbTo: e.target.value.trim() }),
      lbErr,
      lbErrBad: !!lbErr,
      lbToErr: '',
      lbToErrBad: !!lbErr,
      lbLine: lbErr ? '#9b1219' : '#a0827f',
      lbInfo: lbSub
        ? nOf(ip2n(lb.b) - ip2n(lb.a) + 1, 'address', 'addresses') + ' in ' + lbSub.name + (s.take ? ', kept there for ' + base + '.' : '.')
        : lb.a && lb.b && !lbErr
          ? nOf(ip2n(lb.b) - ip2n(lb.a) + 1, 'address', 'addresses') + ', in none of your subnets.'
          : '',
      cni: s.cni,
      cnis: CNIS,
      onCni: (e) => up({ cni: e.target.value }),
      pods: s.pods,
      onPods: (e) => up({ pods: e.target.value.trim() }),
      svc: s.svc,
      onSvc: (e) => up({ svc: e.target.value.trim() }),
      podsErr,
      podsErrBad: !!podsErr,
      podsLine: podsErr ? '#9b1219' : '#a0827f',
      svcErr,
      svcErrBad: !!svcErr,
      svcLine: svcErr ? '#9b1219' : '#a0827f',
      needLabel: K ? 'Control plane' : 'Redundancy',
      hasW: K && wN > 0,
      wNeed: String(wNeedN),
      onWNeed: (e) => up({ wNeed: e.target.value }),
      wNeedOpts: Array.from({ length: wN }, (_, i) => ({ v: String(i + 1), t: 'The workloads need at least ' + (i + 1) + ' of its ' + nOf(wN, 'worker', 'workers') })),
      nodesTitle: P_.word === 'host' ? 'Hosts' : 'Nodes',
      nodesHelp: 'One row for each ' + P_.word + '. Type the first address of a column, then Fill down: one more for each row. Red means the address is wrong, used twice, or already in use.',
      nodeWord: P_.node,
      nodeWordLow: P_.word,
      nodes: nodeRows,
      nodeCols: cols('nodes', P_.roles),
      netOne: NW.one,
      netOne_: NW.One,
      netMany: NW.one + (NW.one === 'virtual switch' ? 'es' : 's'),
      modeLabel: NW.one === 'bond' ? 'Mode' : 'Bond',
      modes: P_.id === 'nutanix' ? NX_MODES.map((x) => x[0]) : MODES,
      switches: (S.elements.some((e) => ['Switch', 'Network'].includes(e.kind)) ? [] : [{ id: '', name: 'No switch yet' }]).concat(
        S.elements
          .filter((e) => ['Switch', 'Network'].includes(e.kind))
          .sort(byName)
          .map((e) => ({ id: e.id, name: e.name })),
      ),
      vss: vss.map((v, j) => {
        const sws = [...new Set(v.nics.map((k) => k.sw))],
          two = sws.length > 1 && v.nics.length > 1,
          nm_ = v.name.trim() || NW.one + ' ' + (j + 1);
        return {
          hid: 'cn-vs' + j,
          gl: NW.One + ' ' + nm_,
          name: v.name,
          onName: (e) => setVs(j, { name: e.target.value.trim().slice(0, 30) }),
          use: useOf(v, j),
          usePh: j === 0 ? defUse : NW.use2,
          onUse: (e) => setVs(j, { use: e.target.value.slice(0, 60) }),
          mode: modeFor(s.plat, v.mode),
          onMode: (e) => setVs(j, { mode: e.target.value }),
          ovs: P_.id === 'nutanix' && v.name.trim() ? 'OVS bridge ' + brOf(v.name.trim()) + ', uplink bond ' + brOf(v.name.trim()) + '-up' : '',
          k: v.stop ? 'stop' : 'limit',
          onK: (e) => setVs(j, { stop: e.target.value === 'stop' }),
          nics: v.nics.map((k, q) => {
            const er = ED ? portErrAt(0, v, k) : portErr(k, v),
              ne = nicErr(k);
            return {
              nic: k.nic,
              onNic: (e) => setNic(j, q, { nic: e.target.value.trim().slice(0, 20) }),
              nicAl: 'NIC ' + (q + 1) + ' of ' + nm_,
              nicErr: ne,
              nicBad: !!ne,
              nicLine: ne ? '#9b1219' : '#a0827f',
              sw: k.sw,
              onSw: (e) => setNic(j, q, { sw: e.target.value }),
              swAl: 'Switch of ' + (k.nic || 'NIC ' + (q + 1)) + ', ' + nm_,
              port: k.port,
              onPort: (e) => setNic(j, q, { port: e.target.value.trim() }),
              portAl: 'Port of ' + (k.nic || 'NIC ' + (q + 1)) + ' on the first ' + P_.word + ', ' + nm_,
              last: !ED && n > 1 && k.port ? 'Last ' + P_.word + ': ' + portAt(k.port, n - 1) : '',
              err: er,
              bad: !!er,
              line: er ? '#9b1219' : '#a0827f',
              del: () => setVs(j, { nics: v.nics.filter((_, m) => m !== q) }),
              delAl: 'Remove ' + (k.nic || 'NIC ' + (q + 1)) + ' from ' + nm_,
            };
          }),
          risk: !v.nics.length
            ? 'No NIC: this ' + NW.one + ' reaches no switch.'
            : v.nics.length === 1
              ? 'One NIC: it is down if ' + swName(v.nics[0].sw) + ' or that port fails.'
              : sws.length === 1
                ? 'All its NICs go to ' + swName(sws[0]) + ': that switch is a single point of failure.'
                : 'It survives the loss of one switch.',
          bg: two ? '#e2f4e8' : '#ffe2a3',
          fg: two ? '#0f4d27' : '#4a2f00',
          addNic: () => {
            const sw = (S.elements.find((e) => e.kind === 'Switch') || {}).id || '';
            setVs(j, { nics: v.nics.concat({ nic: nextNic(), sw, port: freePort([sw], n, formPorts(vss, n)) }) });
          },
          addNicAl: 'Add a NIC to ' + nm_,
          canDel: vss.length > 1,
          del: () => up({ vss: vss.filter((_, m) => m !== j), netTouched: true }),
          delAl: 'Remove the ' + NW.one + ' ' + nm_,
        };
      }),
      netHelp: ED
        ? 'One layout for every ' +
          P_.word +
          ': ' +
          NW.one +
          (NW.one === 'virtual switch' ? 'es' : 's') +
          ', bond mode and the switch of each NIC. Each ' +
          P_.word +
          ' keeps its own ports, in the table below.'
        : 'The same ' +
          NW.one +
          (NW.one === 'virtual switch' ? 'es' : 's') +
          ' on every ' +
          P_.word +
          '. Give the port of the first ' +
          P_.word +
          ': the port number goes up by one for each of the others.',
      netDiff: netDiffers.length
        ? 'Today ' +
          netDiffers.join(', ') +
          (netDiffers.length === 1 ? ' does' : ' do') +
          ' not have the same layout as the first ' +
          P_.word +
          ': a change here gives every ' +
          P_.word +
          ' this layout, each with its own ports.'
        : '',
      ...(() => {
        const cl_ = vss.flatMap((v, j) => v.nics.map((k, q) => ({ v, k, j, q }))).filter((x) => x.k.sw);
        const setPort = (i, j, q, val) => {
          if (i === 0) return setNic(j, q, { port: val });
          const v = vss[j],
            k = v.nics[q],
            b = s.nodes[i] || {};
          up({ netTouched: true, nodes: { ...s.nodes, [i]: { ...b, ports: { ...(b.ports || {}), [pkey(v, k)]: val } } } });
        };
        return {
          hasPorts: !!ED && showNet && cl_.length > 0,
          portCols: cl_.map((x) => ({ t: x.v.name.trim() + ' ' + x.k.nic, sw: swName(x.k.sw) })),
          portRows: nodeRows.map((r, i) => ({
            name: r.name,
            cells: cl_.map((x) => {
              const er = portErrAt(i, x.v, x.k);
              return {
                v: portOf(i, x.v, x.k),
                on: (e) => setPort(i, x.j, x.q, e.target.value.trim().slice(0, 40)),
                al: 'Port of ' + x.k.nic + ' of ' + r.name + ' on ' + swName(x.k.sw),
                err: er,
                bad: !!er,
                line: er ? '#9b1219' : '#a0827f',
              };
            }),
          })),
          numberPorts: () => {
            const nodes_ = { ...s.nodes };
            for (let i = 1; i < n; i++) {
              const b = nodes_[i] || {},
                pt = { ...(b.ports || {}) };
              cl_.forEach((x) => {
                pt[pkey(x.v, x.k)] = portAt(x.k.port, i);
              });
              nodes_[i] = { ...b, ports: pt };
            }
            up({ nodes: nodes_, netTouched: true });
            toast('Ports numbered from the first ' + P_.word);
          },
          numberAl: 'Number the ports of every ' + P_.word + ' from the first one, one more each time',
        };
      })(),
      addVs: () => {
        const e0 = nextNic(),
          e1 = nextNic(1),
          [sa, sb] = swPair(),
          p0 = freePort([sa, sb].filter(Boolean), n, formPorts(vss, n));
        up({
          netTouched: true,
          vss: vss.concat({
            name: NW.pre + vss.length,
            use: vss.length === 1 ? NW.use2 : '',
            mode: modeFor(P_.id, 'LACP (802.3ad)'),
            stop: false,
            nics: [
              { nic: e0, sw: sa, port: sa ? p0 : '' },
              { nic: e1, sw: sb, port: sb ? p0 : '' },
            ],
          }),
        });
        setTimeout(() => {
          const f = document.getElementById('cn-vs' + vss.length + '-n');
          if (f) f.focus();
        });
      },
      ctlTitle: P_.ctl ? P_.ctl.word + 's' : '',
      ctlHelp: P_.ctl ? 'One ' + P_.ctl.word + ' runs on each node, and stops with it. The cluster needs most of them: you choose how many in the next step.' : '',
      ctlWord: P_.ctl ? P_.ctl.word : '',
      ctls: ctlRows,
      ctlCols: P_.ctl ? cols('ctls', P_.ctl.roles) : [],
      clHelp: 'The addresses of the cluster itself, which move from ' + P_.word + ' to ' + P_.word + '. Change what each one is for, or add others.',
      clIps: clRows,
      roleOpts: P_.clRoles.concat(P_.extra).filter((r) => !clIps.some((c) => c.role === r)),
      onAddRole: (e) => {
        const v = e.target.value;
        e.target.value = '';
        if (!v) return;
        up({ cl: clIps.concat({ role: v === '__own' ? '' : v, v: '' }) });
      },
      need: String(needN),
      onNeed: (e) => up({ need: e.target.value }),
      needOpts: Array.from({ length: gN }, (_, i) => ({
        v: String(i + 1),
        t: 'It needs at least ' + (i + 1) + ' of its ' + gN + ' ' + gWord + (gN === 1 ? '' : 's') + (i + 1 === P_.need(gN) ? ' (usual)' : ''),
      })),
      needHelp: P_.needHelp,
      // The switches follow the network of the nodes: ticked when a NIC uses them, never by hand
      deps: deps.map((e) => {
        const sw = e.kind === 'Switch' && swFollow;
        return {
          name: e.name + ' (' + e.kind + ')' + (sw ? (swUsed.has(e.id) ? ', used by the network of the ' + P_.word + 's' : ', not used by the ' + P_.word + 's') : ''),
          on: sw ? swUsed.has(e.id) : !!s.deps[e.id],
          locked: sw,
          flip: () => {
            if (!sw) up({ deps: { ...s.deps, [e.id]: !s.deps[e.id] } });
          },
        };
      }),
      take: s.take,
      onTake: () => up({ take: !s.take }),
      waysOn: s.waysOn,
      onWaysOn: () => up({ waysOn: !s.waysOn }),
      waysHelp:
        (ED ? 'For the new parts only; the others keep theirs, following their new names and addresses. ' : '') +
        (usualText ? 'The usual ones: ' + usualText + '. Change or add others later, in Edit.' : 'This platform has no usual ones.'),
      envOn: s.envOn,
      onEnvOn: () => up({ envOn: !s.envOn, catOpen: false }),
      envCl: envCl.f + (envCl.ip ? ' (' + envCl.ip + ')' : ''),
      envWhat: envGroups.map((g) => ({
        label: g.label + ', listed when you select the cluster',
        sub: g.list.map((x) => x.f + (x.ip ? ' (' + x.ip + ')' : '')).join(', '),
        on: !!s.envPick[g.k],
        flip: () => up({ envPick: { ...s.envPick, [g.k]: !s.envPick[g.k] } }),
      })),
      envCats: s.envCats.map((c) => ({ name: c, delAl: 'Remove the category ' + c, del: () => up({ envCats: s.envCats.filter((x) => x !== c) }) })),
      noEnvCat: !s.envCats.length,
      catOpen: s.catOpen,
      catToggle: () => this.setState({ catOpen: !s.catOpen }),
      catMenu: h(CatMenu, {
        taken: s.envCats,
        pick: (c) => this.setState({ envCats: uniq(s.envCats.concat(c)), catOpen: false }),
        create: (c) => this.setState({ envCats: uniq(s.envCats.concat(c)), catOpen: false }),
      }),
      envNote: [
        !envCl.ip ? 'The cluster has no address yet: give it one above, Environments needs it.' : '',
        envOld.length
          ? nOf(envOld.length, 'server is', 'servers are') +
            ' already in Environments: ' +
            envOld.map((x) => x.f).join(', ') +
            '. Kept as ' +
            (envOld.length === 1 ? 'it is' : 'they are') +
            ', with ' +
            (envOld.length === 1 ? 'its' : 'their') +
            ' accounts, and listed under the cluster.'
          : '',
        envCl.ip && envParts.length < envGroups.filter((g) => s.envPick[g.k]).flatMap((g) => g.list).length ? 'Those without an address yet are not added.' : '',
      ]
        .filter(Boolean)
        .join(' '),
      problems: s.step === 5 && allIssues.length > 0,
      problemsTitle: 'Fix these first:',
      problemList: allIssues,
      review: ED ? [{ title: 'What changes', items: changes.length ? changes : ['Nothing changed yet.'] }].concat(review) : review,
      ...(() => {
        const seen = new Set(),
          rows = all
            .filter((a) => {
              const ip = a.v.trim();
              if (!ip || !isV4(ip) || count[ip] > 1 || seen.has(ip)) return false;
              seen.add(ip);
              return !!otherName(ip);
            })
            .map((a) => {
              const ip = a.v.trim(),
                o = otherName(ip),
                on = over.has(ip);
              return {
                text: on
                  ? ip + ' will be taken over from ' + (o.t.host || o.t.owner) + ' for ' + a.who + ' (' + a.role + ').'
                  : ip + ' is taken in ' + o.x.name + ' by ' + (o.t.host || o.t.owner) + '. It is for ' + a.who + ' (' + a.role + ') here.',
                on,
                label: on ? 'Undo' : 'Take it over',
                aria: (on ? 'Do not take over ' : 'Take over ') + ip,
                act: () => this.setState({ over: on ? [...over].filter((x) => x !== ip) : [...over, ip], err: '' }),
              };
            });
        const left = rows.filter((r) => !r.on);
        return {
          tk: {
            has: rows.length > 0,
            rows,
            many: left.length > 1,
            allLabel: 'Take all ' + left.length + ' over',
            all: () => this.setState({ over: uniq([...over, ...all.map((a) => a.v.trim()).filter((ip) => ip && otherName(ip))]), err: '' }),
            help: 'Taken under another name, usually by a scan that read the DNS, or by hand. Taking it over gives it to the new component: its name and what it is for change in Network, and Activity keeps the old name.',
          },
        };
      })(),
      err: s.err,
      canBack: at > 0,
      back: () => up({ step: order[at - 1] }),
      canNext: s.step !== 5,
      next,
      nextLabel: 'Next: ' + (steps[at + 1] || {}).label,
      tplLabel: 'Download the template for ' + P_.label,
      getTpl: () => download('it-factory-cluster-' + P_.id + '.csv', clusterCsv(P_.id)),
      upload: async () => {
        const f = await pickFile('.csv,.txt');
        if (f) this.loadCsv(f.name, await f.text());
      },
      imp: !!s.imp,
      impErr: s.imp && s.imp.err ? 'Could not read ' + s.imp.file + '. ' + s.imp.err : '',
      impOk: !!(s.imp && !s.imp.err),
      impText:
        s.imp && s.imp.text
          ? s.imp.text
          : s.imp && !s.imp.err
            ? 'Filled from ' +
              s.imp.file +
              ': ' +
              nOf(s.imp.used, 'line', 'lines') +
              ' used' +
              (s.imp.ignored.length ? ', ' + nOf(s.imp.ignored.length, 'line', 'lines') + ' ignored.' : '.') +
              ' Check every step, then create.'
            : '',
      impList: s.imp && !s.imp.err ? s.imp.ignored.concat(s.imp.notes) : [],
      impClose: () => this.setState({ imp: null }),
      create,
      cantCreate: allIssues.length > 0 || s.busy || !rpOk || !rmOk || (!!ED && !changes.length),
      rp: ED
        ? {
            on: s.step === 5 && removed.length > 0,
            title: 'This removes ' + nOf(removed.length, 'part', 'parts'),
            items: removed.map((e) => e.name + ' (' + e.kind + (e.ips.length ? ', ' + e.ips.join(', ') : '') + ')'),
            keep: 'They leave the map, and their addresses are released in Network. Their rows in Environments stay, with their accounts. The other parts are not touched.',
            label: 'Type ' + ED.name + ' to confirm',
            typed: s.rmTyped || '',
            onTyped: (e) => up({ rmTyped: e.target.value }),
            help: rmOk ? 'Confirmed.' : 'Save stays grey until the name is typed exactly.',
          }
        : {
            on: s.step === 5 && rep.length > 0,
            title: 'This cluster replaces ' + nOf(rep.length, 'component', 'components'),
            items: rep.map((e) => e.name + ' (' + e.kind + (e.ips.length ? ', ' + e.ips.join(', ') : '') + ')'),
            keep: 'They are deleted from the map at Create. Their addresses stay taken in Network and go to the new components; what depended on them now depends on the new ones. Environments, accounts and passwords are not touched.',
            label: 'Type ' + rpNeed + ' to confirm',
            typed: s.rpTyped || '',
            onTyped: (e) => up({ rpTyped: e.target.value }),
            help: rpOk ? 'Confirmed.' : 'Create stays grey until the name is typed exactly.',
          },
      createLabel: ED
        ? changes.length
          ? 'Save ' + nOf(changes.length, 'change', 'changes')
          : 'Nothing changed'
        : 'Create ' + base + ' and its ' + nOf(n + (P_.ctl ? ctlRows.length : 0), 'part', 'parts'),
    };
  }
  mark(n) {
    const o = {};
    for (let i = 0; i < n; i++) {
      o['nodes' + i] = true;
      o['ctls' + i] = true;
    }
    return o;
  }
  loadCsv(file, text) {
    const r = readClusterCsv(text, this.state);
    if (r.error) return this.setState({ imp: { file, err: r.error } });
    this.setState({ ...r.state, imp: { file, used: r.used, ignored: r.ignored, notes: r.notes } });
    setTimeout(() => window.scrollTo(0, 0));
  }
}
class ApiForms extends Base {
  state = { del: null, xn: '', xu: '', xm: (S.models[0] || {}).id || '', xl: '', xr: '', call: null };
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      forms = S.forms.filter(sees),
      envs = S.apiEnvs.filter(sees),
      calls = S.calls,
      who = (x) => (x.shared ? 'Everyone' : x.owner === me() ? 'Only you' : short(x.owner)),
      mn = (id) => (modelOf(id) || { name: 'Removed' }).name,
      call = calls.find((c) => c.id === s.call),
      xErr = urlErrText(s.xu);
    return {
      add: () => {
        S.formId = null;
      },
      tabs: [
        ['forms', 'Saved forms'],
        ['envs', 'Environments'],
        ['calls', 'History'],
      ].map(([id, name]) => ({
        name,
        on: S.apiTab === id,
        bg: S.apiTab === id ? '#ffffff' : 'transparent',
        fw: S.apiTab === id ? 600 : 500,
        pick: () => {
          S.apiTab = id;
          this.setState({ del: null, call: null });
        },
      })),
      tForms: S.apiTab === 'forms',
      tEnvs: S.apiTab === 'envs',
      tCalls: S.apiTab === 'calls',
      hasForms: forms.length > 0,
      noForms: !forms.length,
      forms: forms.map((f) => ({
        name: f.name,
        sys: mn(f.model),
        act: f.act || 'This action is no longer in the model',
        who: who(f),
        mine: owns(f),
        ul: 'Use ' + f.name,
        el: 'Edit ' + f.name,
        use: () => {
          S.formId = f.id;
        },
        edit: () => {
          S.formId = f.id;
        },
        delLabel: s.del === f.id ? 'Click again' : 'Delete',
        del: () => {
          if (readOnly()) return roToast();
          if (s.del !== f.id) return this.setState({ del: f.id });
          act('DELETE', '/api/forms/' + f.id, undefined, 'Form deleted');
        },
      })),
      envs: envs.map((e) => ({
        ...e,
        sys: mn(e.model),
        who: who(e),
        mine: owns(e),
        canShare: admin && !e.shared,
        shareLabel: 'Share',
        share: () => act('POST', '/api/envs/' + e.id + '/share', undefined, e.name + ' is now for everyone'),
        del: () => {
          if (readOnly()) return roToast();
          act('DELETE', '/api/envs/' + e.id, undefined, e.name + ' removed');
        },
      })),
      models: S.models,
      xn: s.xn,
      xu: s.xu,
      xm: s.xm,
      onXn: (e) => this.setState({ xn: e.target.value }),
      onXu: (e) => this.setState({ xu: e.target.value }),
      onXm: (e) => this.setState({ xm: e.target.value, xl: '' }),
      xl: s.xl || loginOf(s.xm),
      onXl: (e) => this.setState({ xl: e.target.value }),
      xPve: (s.xl || loginOf(s.xm)) === 'pve',
      xr: s.xr,
      onXr: (e) => this.setState({ xr: e.target.value }),
      xErr,
      xCant: !s.xm || !s.xn.trim() || !httpsOk(s.xu.trim()) || readOnly(),
      addEnv: async () => {
        if (
          await act('POST', '/api/envs', { model: s.xm, name: s.xn.trim(), url: s.xu.trim().replace(/\/+$/, ''), login: s.xl || loginOf(s.xm), realm: s.xr.trim(), shared: admin }, 'Environment added')
        )
          this.setState({ xn: '', xu: '', xr: '' });
      },
      hasCalls: calls.length > 0,
      noCalls: !calls.length,
      calls: calls.map((c) => ({
        ...c,
        account: c.account + (c.by !== c.account ? ', by ' + short(c.by) : ''),
        open: s.call === c.id,
        pick: () => this.setState({ call: s.call === c.id ? null : c.id }),
      })),
      call: call && { ...call, full: call.req + (call.resp ? '\n\n' + call.result + '\n' + call.resp : '') },
    };
  }
}
class FormEdit extends Base {
  constructor(p) {
    super(p);
    const f = S.forms.find((x) => x.id === S.formId && owns(x));
    this.old = f || null;
    this.state = {
      add: null,
      aq: '',
      q: '',
      model: f ? f.model : (S.models[0] || {}).id || (S.role === 'Admin' ? '+' : ''),
      op: f ? f.op : null,
      fields: f ? f.fields.map((x) => ({ ...x })) : [],
      name: f ? f.name : '',
      shared: f ? f.shared : S.role === 'Admin',
      vals: {},
      mName: '',
      mErr: '',
      mRead: null,
      mTo: '',
      link: '',
      reading: false,
      busy: false,
      named: !!f,
    };
  }
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      m = modelOf(s.model),
      ops = opsOf(s.model),
      op = ops && ops.find((o) => o.id === s.op),
      found = ops ? findOps(ops, s.q) : [],
      fld = (id) => op.fields.find((y) => y.id === id);
    const pick = (o) =>
      this.setState({
        op: o.id,
        fields: o.fields.filter((f) => f.required).map((f) => ({ id: f.id, label: f.label, mode: 'ask', value: '' })),
        vals: {},
        add: null,
        ...(s.named ? {} : { name: o.title + ', ' + m.name }),
      });
    const bring = (list, ids) => {
      const all = closure(op, list.map((x) => x.id).concat(ids)),
        pos = (f) => {
          const k = list.findIndex((z) => z.id === f.id);
          return k < 0 ? 999 : k;
        };
      return op.fields
        .filter((f) => all.includes(f.id))
        .sort((x, y) => pos(x) - pos(y))
        .map((f) => list.find((z) => z.id === f.id) || { id: f.id, label: f.label, mode: 'ask', value: '' });
    };
    const setVal = (x, v) => {
      const f = fld(x.id),
        list = s.fields.map((y) => (y.id === x.id ? { ...y, value: v } : y));
      if (!/\$objectType$/.test(f.key)) return this.setState({ fields: list });
      const keep = list.filter((y) => {
          const g = fld(y.id);
          return !(g && g.when && g.when.id === f.id && g.when.is !== v);
        }),
        need = op.fields.filter((g) => g.when && g.when.id === f.id && g.when.is === v && !g.own).map((g) => g.id);
      this.setState({ fields: keep.concat(need.filter((id) => !keep.some((y) => y.id === id)).map((id) => ({ id, label: fld(id).label, mode: 'ask', value: '' }))) });
    };
    const drop = (x) => {
      const f = fld(x.id);
      this.setState({
        fields: s.fields.filter((y) => {
          const g = fld(y.id);
          return !g || (y.id !== x.id && !(f.nf && under(g.key, f.nf)) && !(g.when && g.when.id === f.id));
        }),
      });
    };
    const upd = (id, o) => this.setState((z) => ({ fields: z.fields.map((f) => (f.id === id ? { ...f, ...o } : f)) }));
    const rest = op ? op.fields.filter((f) => !s.fields.some((x) => x.id === f.id) && (!f.when || s.fields.some((x) => x.id === f.when.id && (x.mode === 'ask' || x.value === f.when.is)))) : [],
      taken = S.forms.some((f) => f !== this.old && f.owner === me() && f.name.toLowerCase() === s.name.trim().toLowerCase()),
      fixErr = (x) => {
        const f = fld(x.id);
        return x.mode !== 'fixed' ? '' : !String(x.value).trim() ? 'Enter the value.' : badValue(f, x.value);
      };
    if (m && !ops) setTimeout(() => needOps(s.model));
    const read = (t, more) => {
      try {
        const r = parseModel(t);
        this.setState({
          mRead: r,
          mErr: '',
          mName: this.state.mName || r.name.slice(0, 40),
          mTo: (/nutanix/i.test(r.name) && (S.models.find((x) => /nutanix/i.test(x.name)) || {}).id) || this.state.mTo,
          ...more,
        });
      } catch (x) {
        this.setState({ mErr: x.message, mRead: null, ...more });
        // 2.3c: where it goes wrong, in plain words (Check what people paste)
        lintFirst(call, /^\s*[{[]/.test(t) ? 'json' : 'yaml', t).then((w) => w && this.state.mErr === x.message && this.setState({ mErr: x.message + ' ' + w }));
      }
    };
    return {
      canModel: admin,
      noModel: !admin && !S.models.length,
      canStarter: admin && !S.models.length,
      addStarter: async () => {
        for (const x of SAMPLES) if (!(await act('POST', '/api/models', { name: x.name, ops: x.ops }))) return;
        this.setState({ model: S.models[0].id });
        toast('API models added');
      },
      title: this.old ? 'Edit ' + this.old.name : 'New form',
      models: S.models,
      model: s.model,
      onModel: (e) => this.setState({ model: e.target.value, op: null, fields: [], q: '', mErr: '', mRead: null }),
      adding: admin && s.model === '+',
      hasModel: !!m,
      link: s.link,
      onLink: (e) => this.setState({ link: e.target.value, mErr: '' }),
      linkCant: !modelLink(s.link) || s.reading,
      readLink: async () => {
        this.setState({ reading: true, mErr: '', mRead: null });
        try {
          read((await call('POST', '/api/models/read-link', { url: modelLink(s.link) })).text, { reading: false });
        } catch (e) {
          this.setState({ mErr: e.message, reading: false });
        }
      },
      mTo: s.mTo,
      onMTo: (e) => this.setState({ mTo: e.target.value }),
      mNew: !s.mTo,
      mName: s.mName,
      onMName: (e) => this.setState({ mName: e.target.value }),
      mErr: s.mErr,
      mOk: s.mRead ? s.mRead.ops.length + (s.mRead.ops.length === 1 ? ' action found.' : ' actions found.') : '',
      mCant: !s.mRead || (!s.mTo && !s.mName.trim()) || readOnly(),
      onMFile: (e) => {
        const f = e.target.files[0];
        if (!f) return;
        if (f.size > 20e6) return this.setState({ mErr: 'This file is too large.', mRead: null });
        f.text().then((t) => read(t));
      },
      addModel: async () => {
        const r = await act('POST', '/api/models', { id: s.mTo, name: s.mName.trim(), ops: s.mRead.ops }, 'API model added');
        if (r) this.setState({ model: r.id, mRead: null, mName: '', link: '', q: '' });
      },
      q: s.q,
      onQ: (e) => this.setState({ q: e.target.value }),
      ops: found
        .slice(0, 6)
        .map((o) => ({ title: o.title, area: o.area, path: o.path, on: s.op === o.id, bd: s.op === o.id ? '#2346e8' : '#dce1ee', bg: s.op === o.id ? '#e3e9ff' : '#ffffff', pick: () => pick(o) })),
      moreOps: found.length > 6 ? found.length - 6 + ' more. Type a word to narrow the list.' : '',
      noOps: !!ops && !found.length,
      op,
      noOp: !op,
      fields: op
        ? s.fields
            .filter((x) => fld(x.id))
            .map((x) => {
              const f = fld(x.id),
                ch = f.enum || f.type === 'bool' ? optsOf(f) : null,
                wf = f.when && op.fields.find((y) => y.id === f.when.id);
              return {
                key: f.key.replace(/\[0\]/g, ''),
                req: f.required,
                only: wf ? 'Only for ' + wf.names[wf.enum.indexOf(f.when.is)].toLowerCase() : '',
                canRemove: !f.required,
                rl: 'Remove ' + x.label,
                remove: () => drop(x),
                label: x.label,
                ll: 'Label for ' + f.key.replace(/\[0\]/g, ''),
                ml: 'How to fill ' + x.label,
                vl: 'Value of ' + x.label,
                onLabel: (e) => upd(x.id, { label: e.target.value.slice(0, 60) }),
                mode: x.mode,
                onMode: (e) => upd(x.id, { mode: e.target.value }),
                fixed: x.mode === 'fixed',
                choices: ch,
                free: !ch && f.type !== 'list',
                listBox: f.type === 'list' ? apiList('fv-' + f.id.replace(/[^a-z0-9]/gi, '-'), x.label, x.value, (t) => setVal(x, t)) : null,
                value: x.value,
                onValue: (e) => setVal(x, e.target.value),
                err: x.mode === 'fixed' && String(x.value).trim() ? fixErr(x) : '',
              };
            })
        : [],
      hasMore: rest.length > 0,
      moreText: rest.length + (rest.length === 1 ? ' optional field' : ' optional fields'),
      cfld: op
        ? this.combo(
            'cfld',
            rest.map((f) => ({ id: f.id, name: f.label, sub: f.key.replace(/\[0\]/g, '') })),
            (id) => this.setState({ fields: bring(s.fields, [id]) }),
          )
        : { opts: [] },
      name: s.name,
      onName: (e) => this.setState({ name: e.target.value.slice(0, 60), named: true }),
      taken,
      shAll: s.shared,
      shMe: !s.shared,
      setAll: () => this.setState({ shared: true }),
      setMe: () => this.setState({ shared: false }),
      notAdmin: !admin,
      previewTitle: s.name.trim() || 'Preview',
      preview: op ? inputs(s.fields, op, s.vals, (id, v) => this.setState({ vals: { ...s.vals, [id]: v } }), 'pv-') : [],
      cantSave: !op || !s.name.trim() || taken || s.fields.some((x) => fld(x.id) && fixErr(x)) || s.busy || readOnly(),
      save: async () => {
        this.setState({ busy: true });
        const r = await act(
          this.old ? 'PUT' : 'POST',
          '/api/forms' + (this.old ? '/' + this.old.id : ''),
          { name: s.name.trim(), model: s.model, op: s.op, shared: s.shared, fields: s.fields.filter((x) => fld(x.id)).map(({ id, label, mode, value }) => ({ id, label, mode, value })) },
          'Form saved',
        );
        if (!r) return this.setState({ busy: false });
        S.apiTab = 'forms';
        go('ApiForms');
      },
      cancel: () => go('ApiForms'),
    };
  }
}
class FormRun extends Base {
  constructor(p) {
    super(p);
    const f = S.forms.find((x) => x.id === S.formId);
    this.f = f && f.act ? f : null;
    if (this.f) needOps(f.model);
    else setTimeout(() => go('ApiForms'));
    const e = this.f && S.apiEnvs.filter(sees).find((x) => x.model === f.model);
    this.state = { env: e ? e.id : '+', nName: '', nUrl: '', nLogin: f ? loginOf(f.model) : 'full', nRealm: '', vals: {}, acct: myAccount(), pass: '', busy: false, done: '', failed: '', answer: '' };
  }
  renderVals() {
    const s = this.state,
      f = this.f;
    if (!f || !opOf(f)) return { title: f ? f.name : '', fields: [], envs: [] };
    const op = opOf(f),
      envs = S.apiEnvs.filter((x) => x.model === f.model && sees(x)),
      env = envs.find((x) => x.id === s.env),
      isNew = !env,
      base = isNew ? s.nUrl.trim().replace(/\/+$/, '') : env.url,
      okUrl = httpsOk(base),
      up = (o) => this.setState({ done: '', failed: '', answer: '', ...o });
    const ins = inputs(f.fields, op, s.vals, (id, v) => up({ vals: { ...s.vals, [id]: v } }), 'rf-'),
      need = ins.filter((x) => x.need),
      acErr = accountErr(s.acct),
      busy = s.busy,
      mineAcct = s.acct.trim().toLowerCase() === me(),
      host = okUrl ? new URL(base).host : 'the environment you choose',
      req = buildReq(f, op, s.vals, okUrl ? base : 'https://…'),
      name = isNew ? s.nName.trim() : env.name;
    const why =
      isNew && !s.nName.trim()
        ? 'Name the new environment.'
        : !okUrl
          ? 'Enter the address of the environment.'
          : need.length
            ? 'Fill in ' + need[0].label.toLowerCase() + '.'
            : ins.some((x) => x.err)
              ? 'Correct the fields in red.'
              : !s.acct.trim()
                ? 'Enter your user name.'
                : acErr
                  ? 'Use a directory account.'
                  : !s.pass
                    ? 'Enter your password.'
                    : readOnly()
                      ? 'Read only during maintenance.'
                      : '';
    return {
      title: f.name,
      sub: op.title + ' on ' + modelOf(f.model).name,
      envs,
      env: isNew ? '+' : s.env,
      onEnv: (e) => up({ env: e.target.value }),
      newEnv: isNew,
      oldEnv: !isNew,
      url: base,
      nLogin: s.nLogin,
      onNLogin: (e) => up({ nLogin: e.target.value }),
      nPve: s.nLogin === 'pve',
      nRealm: s.nRealm,
      onNRealm: (e) => up({ nRealm: e.target.value }),
      nName: s.nName,
      onNName: (e) => up({ nName: e.target.value }),
      nUrl: s.nUrl,
      onNUrl: (e) => up({ nUrl: e.target.value }),
      urlErr: isNew ? urlErrText(s.nUrl) : '',
      fields: ins,
      roles: op.roles.join(', '),
      acct: s.acct,
      onAcct: (e) => up({ acct: e.target.value }),
      acErr,
      acNote: !acErr && s.acct.trim() && !mineAcct ? 'You are signed in as ' + me() + '. Both names will be recorded.' : '',
      pass: s.pass,
      onPass: (e) => up({ pass: e.target.value }),
      host,
      req,
      steps: null,
      done: s.done,
      failed: s.failed,
      answer: s.answer,
      sendLabel: busy ? 'Sending' : 'Send',
      cantSend: !!why || busy,
      missing: busy || s.done || s.failed ? '' : why,
      send: async () => {
        if (why || busy) return;
        this.setState({ busy: true, done: '', failed: '', answer: '' });
        try {
          const d = await call('POST', '/api/calls', {
            form: f.id,
            env: isNew ? '' : s.env,
            new: isNew ? { model: f.model, name, url: base, login: s.nLogin, realm: s.nRealm.trim() } : null,
            values: s.vals,
            account: s.acct.trim(),
            password: s.pass,
          });
          const made = isNew && d.state.apiEnvs.find((x) => x.url === base && x.name === name);
          set(d.state);
          this.setState({
            busy: false,
            pass: '',
            answer: d.answer,
            ...(made ? { env: made.id } : {}),
            ...(d.ok ? { done: d.result + '. Its owner is ' + s.acct.trim().toLowerCase() + '.' } : { failed: d.result + '.' }),
          });
        } catch (e) {
          this.setState({ busy: false, pass: '', failed: e.message });
          load();
        }
      },
    };
  }
}

// ---------- approvals: passwords that need someone's agreement, and requests for projects
class Approvals extends Base {
  state = { no: null, why: '' };
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      guard = (f) => () => (readOnly() ? roToast() : f());
    const plural = (n, w) => n + ' ' + w + (n === 1 ? '' : 's'),
      docs = (r) => {
        const u = (r.urls || []).length,
          f = (r.files || []).length;
        return u || f ? ' With ' + [u ? plural(u, 'link') : '', f ? plural(f, 'file') : ''].filter(Boolean).join(' and ') + '.' : '';
      };
    const span = (r) => 'From ' + isoText(r.start) + ' to ' + isoText(r.due) + '.' + (r.links.length ? ' Touches ' + r.links.map(linkName).join(', ') + '.' : '') + docs(r);
    const refusing = (id, path) => ({
      calm: s.no !== id,
      refusing: s.no === id,
      fid: 'no-' + id,
      no: guard(() => this.setState({ no: id, why: '' })),
      back: () => this.setState({ no: null }),
      sure: async () => {
        if (await act('POST', path + '/refuse', { note: s.why.trim() }, 'Request refused')) this.setState({ no: null });
      },
    });
    const todo = S.asks
      .filter((x) => x.status === 'wait' && x.canAnswer)
      .map((x) => ({
        title: x.whoName + ' asks for ' + x.acc,
        why: x.why,
        sub: 'For ' + howLong(x.hours) + '. Asked ' + sinceWhen(x.at) + '.',
        yl: 'Approve ' + x.whoName + ', ' + x.acc,
        nl: 'Refuse ' + x.whoName + ', ' + x.acc,
        yes: guard(() => act('POST', '/api/asks/' + x.id + '/approve', undefined, 'Open until ' + clock(Date.now() + x.hours * 36e5))),
        ...refusing(x.id, '/api/asks/' + x.id),
      }))
      .concat(
        admin
          ? S.preqs
              .filter((r) => r.status === 'wait' && r.who !== me())
              .map((r) => ({
                title: r.whoName + ' asks for a new project: ' + r.title,
                why: r.why,
                obj: r.objective || '',
                sub: span(r) + ' Asked ' + sinceWhen(r.at) + '.',
                yl: 'Approve ' + r.whoName + ', ' + r.title,
                nl: 'Refuse ' + r.whoName + ', ' + r.title,
                yes: guard(() => act('POST', '/api/project-requests/' + r.id + '/approve', undefined, 'Project created')),
                ...refusing(r.id, '/api/project-requests/' + r.id),
              }))
          : [],
      )
      .concat(
        S.manager
          ? S.dreqs
              .filter((r) => r.status === 'wait' && r.who !== me())
              .map((r) => ({
                title: r.whoName + ' asks to move the due date of ' + r.title,
                why: r.why,
                obj: '',
                sub: 'Critical project. From ' + isoText(r.old) + ' to ' + isoText(r.new) + '. Asked ' + sinceWhen(r.at) + '. Who answers: Managers.',
                yl: 'Approve ' + r.whoName + ', due date of ' + r.title,
                nl: 'Refuse ' + r.whoName + ', due date of ' + r.title,
                yes: guard(() => act('POST', '/api/due-requests/' + r.id + '/approve', undefined, 'Due date moved to ' + isoText(r.new))),
                ...refusing(r.id, '/api/due-requests/' + r.id),
              }))
          : [],
      );
    const wait = S.asks
      .filter((x) => x.status === 'wait' && x.mine)
      .map((x) => {
        const a = S.accounts.find((v) => v.id === x.account) || {};
        return {
          title: x.acc,
          why: x.why,
          sub: 'For ' + howLong(x.hours) + '. Asked ' + sinceWhen(x.at) + '. Who answers: ' + whoAnswers(a) + '.',
          cancel: guard(() => act('POST', '/api/asks/' + x.id + '/cancel', undefined, 'Request cancelled')),
        };
      })
      .concat(
        S.preqs
          .filter((r) => r.status === 'wait' && r.who === me())
          .map((r) => ({
            title: 'New project: ' + r.title,
            why: r.why,
            obj: r.objective || '',
            sub: span(r) + ' Asked ' + sinceWhen(r.at) + '. Who answers: Admins.',
            cancel: guard(() => act('POST', '/api/project-requests/' + r.id + '/cancel', undefined, 'Request cancelled')),
          })),
      )
      .concat(
        S.dreqs
          .filter((r) => r.status === 'wait' && r.who === me())
          .map((r) => ({
            title: 'Due date of ' + r.title,
            why: r.why,
            obj: '',
            sub: 'From ' + isoText(r.old) + ' to ' + isoText(r.new) + '. Asked ' + sinceWhen(r.at) + '. Who answers: Managers.',
            cancel: guard(() => act('POST', '/api/due-requests/' + r.id + '/cancel', undefined, 'Request cancelled')),
          })),
      );
    const open = S.asks
      .filter((x) => x.status === 'open' && x.until > Date.now())
      .map((x) => ({
        title: x.mine ? x.acc : x.whoName + ' uses ' + x.acc,
        why: x.why,
        sub: 'Until ' + clock(x.until) + '. Approved by ' + x.byName + '.',
        mine: x.mine && x.seeable,
        use: () => {
          S.sel = x.acc;
        },
        cl: 'Close ' + x.acc + ' for ' + x.whoName,
        close: guard(() => act('POST', '/api/asks/' + x.id + '/close', undefined, 'Access closed')),
      }));
    const past = S.asks
      .filter((x) => !['wait', 'open'].includes(x.status) || (x.status === 'open' && x.until <= Date.now()))
      .map((x) => ({
        at: x.at,
        when: clock(x.at),
        acc: x.acc,
        person: x.whoName,
        why: x.why,
        res:
          x.status === 'cancelled'
            ? 'Cancelled'
            : x.status === 'refused'
              ? 'Refused by ' + x.byName + (x.note ? ': ' + x.note : '')
              : 'Approved by ' + x.byName + ', ' + (x.how || 'it closed by itself'),
      }))
      .concat(
        S.preqs
          .filter((r) => r.status !== 'wait')
          .map((r) => ({
            at: r.at,
            when: clock(r.at),
            acc: 'New project: ' + r.title,
            person: r.whoName,
            why: r.why,
            res: r.status === 'cancelled' ? 'Cancelled' : r.status === 'refused' ? 'Refused by ' + r.byName + (r.note ? ': ' + r.note : '') : 'Approved by ' + r.byName + ', project created',
          })),
      )
      .concat(
        S.dreqs
          .filter((r) => r.status !== 'wait')
          .map((r) => ({
            at: r.at,
            when: clock(r.at),
            acc: 'Due date of ' + r.title + ': ' + isoText(r.new),
            person: r.whoName,
            why: r.why,
            res: r.status === 'cancelled' ? 'Cancelled' + (r.note ? ': ' + r.note : '') : r.status === 'refused' ? 'Refused by ' + r.byName + (r.note ? ': ' + r.note : '') : 'Approved by ' + r.byName,
          })),
      )
      .sort((a, b) => b.at - a.at)
      .slice(0, 30);
    return {
      todo,
      wait,
      open,
      past,
      hasTodo: todo.length > 0,
      hasWait: wait.length > 0,
      hasOpen: open.length > 0,
      hasPast: past.length > 0,
      nothing: !todo.length && !wait.length && !open.length,
      why: s.why,
      onWhy: (e) => this.setState({ why: e.target.value }),
    };
  }
}

// ---------- teams (admins): one or more directory groups
class Teams extends Base {
  state = { d: null, del: false, add: null, aq: '', busy: false };
  componentDidMount() {
    allGroups();
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      up = (o) => this.setState({ d: { ...d, ...o }, del: false });
    const taken = d && S.teams.some((x) => x.id !== d.id && x.name.toLowerCase() === d.name.trim().toLowerCase());
    return {
      listing: !d,
      editing: !!d,
      title: !d ? 'Teams' : d.id ? 'Edit ' + (S.teams.find((x) => x.id === d.id) || d).name : 'New team',
      subtitle: d ? '' : 'A team sees the accounts you give it. Its people come from your directory, and can sign in as users.',
      has: S.teams.length > 0,
      none: !S.teams.length,
      add: () => this.setState({ d: { id: '', name: '', groups: [] }, del: false, add: null, aq: '' }),
      rows: S.teams
        .slice()
        .sort(byName)
        .map((x) => ({
          name: x.name,
          el: 'Edit ' + x.name,
          groups: x.groups.map(gName).join('\n'),
          accounts:
            S.accounts
              .filter((a) => (a.teams || []).includes(x.id))
              .map((a) => a.name)
              .join(', ') || 'None yet',
          edit: () => this.setState({ d: { ...x }, del: false, add: null, aq: '' }),
        })),
      name: d ? d.name : '',
      onName: (e) => up({ name: e.target.value.slice(0, 40) }),
      taken: taken ? 'Another team already has this name.' : '',
      groups: d ? d.groups.map((g) => ({ name: gName(g), label: 'Remove group ' + gName(g), remove: () => up({ groups: d.groups.filter((z) => z !== g) }) })) : [],
      cg: this.combo(
        'cg',
        groupOpts().filter((g) => !d || !d.groups.includes(g.id)),
        (id) => up({ groups: d.groups.concat(id) }),
        null,
        'Groups come from the directories in Directories.',
      ),
      cantSave: !d || !d.name.trim() || taken || !d.groups.length || s.busy,
      cancel: () => this.setState({ d: null }),
      save: async () => {
        this.setState({ busy: true });
        const r = await act(d.id ? 'PUT' : 'POST', '/api/teams' + (d.id ? '/' + d.id : ''), { name: d.name.trim(), groups: d.groups }, 'Team saved');
        this.setState(r ? { d: null, busy: false } : { busy: false });
      },
      canDel: !!d && !!d.id,
      delLabel: s.del ? 'Click again to delete' : 'Delete team',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', '/api/teams/' + d.id, undefined, 'Team deleted')) this.setState({ d: null });
        else this.setState({ del: false });
      },
    };
  }
}

// ---------- projects: cards on a timeline, vertical or horizontal
class Projects extends Base {
  state = {
    who: 'all',
    team: '',
    status: 'open',
    open: S.projOpen,
    form: null,
    add: null,
    aq: '',
    del: false,
    busy: false,
    lName: '',
    lUrl: '',
    flName: '',
    flUrl: '',
    obj: null,
    ed: null,
    fv: {},
    why2: '',
    cal: null,
    calM: 0,
    typed: {},
  };
  componentDidMount() {
    S.projOpen = null;
  }
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      view = S.prefs.projects || 'v',
      guard = (f) => () => (readOnly() ? roToast() : f());
    const all = S.projects.map((x) => ({ ...x, s0: fromIso(x.start), d0: fromIso(x.due), e0: fromIso(endIso(x)) })); // e0: the end, due date of a critical project
    const shown = all.filter((x) => (s.who === 'all' || isMine(x)) && (!s.team || x.owner.t === s.team) && (s.status === 'all' || (s.status === 'open' ? x.status !== 'done' : x.status === s.status)));
    const openP = (x) => () => this.setState({ open: x.id, add: null, aq: '', del: false, obj: null, ed: null, cal: null, typed: {} });
    const cardOf = (x) => ({
      title: x.title,
      sub: ownerName(x) + (x.owner.t ? ', team' : ''),
      ini: initials(ownerName(x)),
      st: stOf(x),
      crit: !!x.critical,
      links: x.links.map(linkName),
      al: x.title + ', ' + ownerName(x) + ', ' + stOf(x).name + (x.critical ? ', critical' : '') + ', ' + projEnd(x).toLowerCase(),
      open: openP(x),
    });
    const byDay = {};
    shown
      .slice()
      .sort((a, b) => a.e0 - b.e0)
      .forEach((x) => {
        (byDay[endIso(x)] = byDay[endIso(x)] || []).push(x);
      });
    const today = isoDay(Date.now());
    const days = Object.entries(byDay).map(([k, xs]) => ({
      label: dateText(xs[0].e0) + (k === today ? ', today' : ''),
      sub: xs.length + (xs.length === 1 ? ' project' : ' projects'),
      dot: k === today ? '#2346e8' : k < today ? '#8a94b3' : '#55607f',
      fill: k === today ? '#2346e8' : '#ffffff',
      cards: xs.map(cardOf),
    }));
    const lo = Math.min(dayN(-3), ...shown.map((x) => x.s0)),
      hi = Math.max(lo + 14 * DAY, dayN(4), ...shown.map((x) => x.e0 + DAY)),
      pct = (ms) => (((ms - lo) / (hi - lo)) * 100).toFixed(2) + '%';
    const n = Math.round((hi - lo) / DAY),
      step = Math.max(1, Math.ceil(n / 7)),
      ticks = [];
    for (let i = 0; i < n; i += step) {
      const ms = lo + i * DAY;
      ticks.push({ left: pct(ms), label: dateText(ms).slice(0, 5), fg: isoDay(ms) === today ? '#2346e8' : '#55607f', fw: isoDay(ms) === today ? 700 : 400 });
    }
    const bars = shown
      .slice()
      .sort((a, b) => a.s0 - b.s0 || a.e0 - b.e0)
      .map((x) => ({
        ...cardOf(x),
        sub: ownerName(x) + ', ' + stOf(x).name.toLowerCase() + (x.critical ? ', critical, due ' + isoText(x.firm) : ''),
        left: pct(x.s0),
        width: (((x.e0 + DAY - x.s0) / (hi - lo)) * 100).toFixed(2) + '%',
        bg: stOf(x).bar,
      }));
    const mineWait = S.preqs.filter((r) => r.status === 'wait' && r.who === me()).length;
    const base = {
      listing: !s.open && !s.form,
      opened: !!s.open,
      creating: !!s.form,
      teamOpts: S.teams.slice().sort(byName),
      who: s.who,
      team: s.team,
      status: s.status,
      onWho: (e) => this.setState({ who: e.target.value }),
      onTeam: (e) => this.setState({ team: e.target.value }),
      onStatus: (e) => this.setState({ status: e.target.value }),
      subtitle: admin ? 'Everyone sees the projects. Admins create them; people ask for them in Approvals.' : 'Everyone sees the projects. To start one, ask: an admin answers in Approvals.',
      views: [
        ['v', 'Vertical'],
        ['h', 'Horizontal'],
      ].map(([k, name]) => ({
        name,
        on: view === k,
        bg: view === k ? '#ffffff' : 'transparent',
        fw: view === k ? 600 : 500,
        pick: () => {
          if (view !== k) {
            S.prefs = { ...S.prefs, projects: k };
            set({});
            act('PUT', '/api/me/prefs', { projects: k });
          }
        },
      })),
      addLabel: admin ? 'New project' : 'Ask for a project',
      add: guard(() =>
        this.setState({
          form: { title: '', why: '', objective: '', start: isoDay(dayN(0)), due: isoDay(dayN(7)), links: [], urls: [], files: [] },
          add: null,
          aq: '',
          cal: null,
          typed: {},
          flName: '',
          flUrl: '',
        }),
      ),
      myWait: mineWait ? 'You asked for ' + (mineWait === 1 ? 'a project' : mineWait + ' projects') + '. An admin answers in Approvals.' : '',
      vertical: view === 'v' && shown.length > 0,
      horizontal: view === 'h' && shown.length > 0,
      days,
      ticks,
      bars,
      todayLeft: dayN(0) >= lo && dayN(0) <= hi ? pct(dayN(0)) : '',
      none: shown.length ? '' : S.projects.length ? 'No project matches these filters.' : admin ? 'No project yet. Create the first one.' : 'No project yet. Ask for the first one.',
    };
    const x = s.open && all.find((v) => v.id === s.open);
    if (s.open && !x) setTimeout(() => this.setState({ open: null }));
    let p = {},
      cg = {},
      giveHelp = '';
    if (x) {
      const can = x.canChange,
        mine = S.persons.find((v) => v.id === me()),
        dir = mine ? mine.dir : '';
      const people = S.persons
        .filter((v) => (dir === 'local' || v.dir === dir) && v.id !== x.owner.u && v.dir !== 'local')
        .map((v) => ({ id: 'u|' + v.id, name: v.name, sub: 'Person, ' + short(v.id) }));
      const teams = S.teams.filter((v) => v.id !== x.owner.t).map((v) => ({ id: 't|' + v.id, name: v.name, sub: 'Team' + (v.groups.length ? ', ' + v.groups.map(gName).join(', ') : '') }));
      cg = this.combo('cg', teams.concat(people), async (id) => {
        if (readOnly()) return roToast();
        const [kind, k] = [id.slice(0, 1), id.slice(2)],
          to = kind === 't' ? 'the team ' + teamName(k) : personName(k),
          still = !admin && !(kind === 't' ? S.myTeams.includes(k) : k === me());
        if (await act('POST', '/api/projects/' + x.id + '/give', { to: id }, still ? 'Given to ' + to + '. You still see it, but cannot change it.' : 'Given to ' + to)) this.setState({ add: null });
      });
      giveHelp = 'People who signed in at least once, or a team. ' + (admin ? 'As an admin, you can still change it afterwards.' : 'After that, you still see it, but cannot change it.');
      const at = '/api/projects/' + x.id,
        mgr = S.manager;
      const dt = (() => {
        // dates: start and estimated due by the owner and admins; the due date of a critical project by managers
        const ed = s.ed,
          fv = s.fv,
          ms = (k) => fromIso(fv[k] || ''),
          ty = s.typed || {},
          typing = ['start', 'est', 'due'].some((n) => ty[n] !== undefined && isNaN(fromMdy(ty[n])));
        const ask = S.dreqs.find((r) => r.pid === x.id && r.status === 'wait'),
          close = () => this.setState({ ed: null, cal: null, typed: {}, why2: '' });
        const open = (kind, vals) => guard(() => this.setState({ ed: kind, fv: vals, cal: null, typed: {}, why2: '' }));
        const field = (k, label) => dateField(this, k, label, fv[k] || '', (v) => this.setState((z) => ({ fv: { ...z.fv, [k]: v } })));
        const ST = {
          dates: ['Change dates', 'Save the dates'],
          firm: ['Change the due date', 'Save the due date'],
          ask: ['Ask to change the due date', 'Send to the managers'],
          mark: ['Mark as critical', 'Mark as critical'],
          unmark: ['No longer critical', 'Remove the critical mark'],
        }[ed] || ['', ''];
        const f0 = fromIso(x.firm),
          st = ed === 'dates' ? ms('start') : x.s0,
          due = ms('due'),
          est = ms('est');
        const err = typing
          ? 'Enter the dates as MM/DD/YYYY.'
          : ed === 'dates' && est < st
            ? 'The estimated due date is before the start.'
            : ['firm', 'ask', 'mark'].includes(ed) && due < x.s0
              ? 'The due date is before the start, ' + dateText(x.s0) + '.'
              : ed === 'dates' && x.critical && f0 < st
                ? 'The start is after the due date, ' + dateText(f0) + '.'
                : '';
        const help =
          {
            dates: x.critical ? 'The due date, ' + dateText(f0) + ', stays: only a manager changes it.' : 'Everyone who follows this project sees the change in its history.',
            firm: 'As a manager, you change it at once. Now ' + dateText(f0) + '.',
            ask: 'Now ' + dateText(f0) + '. A manager agrees or refuses in Approvals.',
            mark: 'A critical project has a due date that only managers change. Its estimated due date, ' + dateText(x.d0) + ', stays.',
            unmark: 'The due date, ' + (x.firm ? dateText(f0) : '') + ', is removed; the estimated due date, ' + dateText(x.d0) + ', stays.',
          }[ed] || '';
        const same = ed === 'dates' ? isoDay(st) === x.start && isoDay(est) === x.due : ['firm', 'ask'].includes(ed) && isoDay(due) === x.firm;
        const bad = ed === 'dates' ? isNaN(st) || isNaN(est) : ['firm', 'ask', 'mark'].includes(ed) ? isNaN(due) : false;
        const save = guard(async () => {
          this.setState({ busy: true });
          let r = null;
          if (ed === 'dates') r = await act('PUT', at + '/dates', { start: isoDay(st), due: isoDay(est) }, 'Dates saved');
          if (ed === 'firm') r = await act('PUT', at + '/firm', { firm: isoDay(due) }, 'Due date moved to ' + dateText(due));
          if (ed === 'mark') r = await act('PUT', at + '/critical', { critical: true, firm: isoDay(due) }, 'Marked as critical');
          if (ed === 'unmark') r = await act('PUT', at + '/critical', { critical: false }, 'No longer critical');
          if (ed === 'ask') r = await act('POST', at + '/due-requests', { firm: isoDay(due), why: s.why2.trim() }, 'Sent to the managers');
          this.setState({ busy: false });
          if (r) close();
        });
        return {
          critical: !!x.critical,
          canDates: x.canChange && !ed,
          canFirm: mgr && x.critical && !ed,
          canAskFirm: !mgr && x.canChange && x.critical && !ask && !ed,
          canMark: mgr && !x.critical && !ed,
          canUnmark: mgr && x.critical && !ed,
          edDates: ed === 'dates',
          edFirm: ed === 'firm',
          edAsk: ed === 'ask',
          edMark: ed === 'mark',
          edUnmark: ed === 'unmark',
          openDates: open('dates', { start: x.start, est: x.due }),
          openFirm: open('firm', { due: x.firm }),
          openAsk: open('ask', { due: x.firm }),
          openMark: open('mark', { due: x.due }),
          openUnmark: open('unmark', {}),
          ed: !!ed,
          edTitle: ST[0],
          edLabel: ST[1],
          edStart: ed === 'dates',
          edEst: ed === 'dates',
          edDue: ['firm', 'ask', 'mark'].includes(ed),
          edWhy: ed === 'ask',
          why2: s.why2,
          onWhy2: (e) => this.setState({ why2: e.target.value.slice(0, 100) }),
          fStart: field('start', 'Start'),
          fEst: field('est', 'Estimated due date'),
          fDue: field('due', 'Due date'),
          edHelp: help,
          edErr: err,
          edCant: bad || !!err || same || s.busy || (ed === 'ask' && !s.why2.trim()),
          edSave: save,
          edCancel: close,
          pending: ask ? 'Waiting for a manager: ' + ask.whoName + ' asks to move the due date to ' + isoText(ask.new) + '.' : '',
          canCancelAsk: !!ask && ask.who === me(),
          cancelAsk: guard(() => act('POST', '/api/due-requests/' + (ask || {}).id + '/cancel', undefined, 'Request cancelled')),
          dates: 'Start ' + dateText(x.s0) + '\nEstimated due ' + dateText(x.d0) + (x.critical ? '\nDue ' + dateText(f0) + ', critical' : '') + (isLate(x) ? '\nLate' : ''),
        };
      })();
      p = {
        ...dt,
        title: x.title,
        why: x.why,
        st: stOf(x),
        owner: ownerName(x),
        ownerSub: x.owner.t ? 'Team' : 'Person',
        ini: initials(ownerName(x)),
        admin: x.adminName,
        objective: x.objective || '',
        objSection: !!x.objective || can,
        objShow: !!x.objective && s.obj === null,
        objNone: !x.objective && s.obj === null,
        canObj: can && s.obj === null,
        objEditing: s.obj !== null,
        objText: s.obj || '',
        onObj: (e) => this.setState({ obj: e.target.value.slice(0, 500) }),
        objLeft: 'Up to 500 characters: ' + (500 - (s.obj || '').length) + ' left.',
        objOpen: guard(() => this.setState({ obj: x.objective || '' })),
        objCancel: () => this.setState({ obj: null }),
        objCant: !(s.obj || '').trim() || (s.obj || '').trim() === (x.objective || ''),
        objSave: guard(async () => {
          if (await act('PUT', at + '/objective', { objective: s.obj.trim() }, 'Objective saved')) this.setState({ obj: null });
        }),
        can,
        cant: !can,
        status: x.status,
        onStatus: (e) => {
          if (readOnly()) return roToast();
          const v = e.target.value;
          act('PUT', '/api/projects/' + x.id + '/status', { status: v }, 'Moved to ' + PSTATUS[v][0]);
        },
        away:
          !can && (x.past || []).includes(me())
            ? 'You gave this project away. You still see it, but cannot change it.'
            : !can
              ? 'Only ' + ownerName(x) + ' and the admins can change this project.'
              : '',
        links: x.links.map((k) => ({
          name: linkName(k),
          acc: k.startsWith('a|'),
          text: !k.startsWith('a|'),
          go: () => {
            S.sel = linkName(k);
          },
        })),
        noLinks: !x.links.length,
        log: x.log
          .slice()
          .reverse()
          .map((l) => ({ when: pClock(l.at), text: l.text })),
        canDel: admin,
        urls: (x.urls || []).map((l) => {
          const host = hostText(l.url);
          return { name: l.name, url: l.url, host, can, rl: 'Remove the link ' + l.name, remove: guard(() => act('DELETE', '/api/projects/' + x.id + '/links/' + l.id, undefined, 'Link removed')) };
        }),
        files: (x.files || []).map((f) => ({
          name: f.name,
          dl: 'Download ' + f.name,
          sub: fsize(f.size) + ', ' + f.byName + ', ' + pClock(f.at),
          can,
          rf: 'Remove the file ' + f.name,
          get: () => saveFrom('GET', '/api/projects/' + x.id + '/files/' + f.id),
          remove: guard(() => act('DELETE', '/api/projects/' + x.id + '/files/' + f.id, undefined, 'File removed')),
        })),
        noUrls: !(x.urls || []).length && !(x.files || []).length,
        lName: s.lName,
        onLName: (e) => this.setState({ lName: e.target.value }),
        lUrl: s.lUrl,
        onLUrl: (e) => this.setState({ lUrl: e.target.value.trim() }),
        cantLink: !s.lName.trim() || !/^https?:\/\/\S+$/.test(s.lUrl),
        addLink: guard(async () => {
          if (await act('POST', '/api/projects/' + x.id + '/links', { name: s.lName.trim(), url: s.lUrl }, 'Link added')) this.setState({ lName: '', lUrl: '' });
        }),
        addFile: guard(async () => {
          const f = await pickFile(FILE_TYPES);
          if (!f) return;
          if (f.size > 10485760) return toast('This file is larger than 10 MB.');
          act('POST', '/api/projects/' + x.id + '/files', form({ file: f }), 'File added');
        }),
      };
    }
    const f = s.form,
      upf = (o) => this.setState({ form: { ...f, ...o } });
    let fv = {};
    if (f) {
      const st = fromIso(f.start),
        du = fromIso(f.due),
        ty = s.typed || {},
        err =
          isNaN(st) || isNaN(du) || ['start', 'due'].some((n) => ty[n] !== undefined && isNaN(fromMdy(ty[n])))
            ? 'Enter both dates as MM/DD/YYYY.'
            : du < st
              ? 'The estimated due date is before the start.'
              : '';
      const opts = S.accounts
        .map((a) => ({ id: 'a|' + a.id, name: a.name, sub: 'Account' + (a.desc ? ', ' + a.desc : '') }))
        .concat(S.servers.map((v) => ({ id: 's|' + v.id, name: v.f, sub: 'Server, ' + v.env })))
        .filter((o) => !f.links.includes(o.id));
      fv = {
        formTitle: admin ? 'New project' : 'Ask for a project',
        formHelp: admin
          ? 'You will be its owner and its admin. You can give it to someone else afterwards.'
          : 'An admin answers in Approvals. If they agree, the project starts with you as its owner.',
        fName: f.title,
        onFName: (e) => upf({ title: e.target.value }),
        fWhy: f.why,
        onFWhy: (e) => upf({ why: e.target.value.slice(0, 100) }),
        whyLeft: 'Up to 100 characters: ' + (100 - f.why.length) + ' left.',
        fObj: f.objective,
        onFObj: (e) => upf({ objective: e.target.value.slice(0, 500) }),
        objLeft: 'What the project must achieve, and how you know it is done. Up to 500 characters: ' + (500 - f.objective.length) + ' left.',
        fs: dateField(this, 'start', 'Start', f.start, (v) => upf({ start: v })),
        fd: dateField(this, 'due', 'Estimated due date', f.due, (v) => upf({ due: v })),
        fUrls: f.urls.map((l) => ({ name: l.name, host: hostText(l.url), rl: 'Remove the link ' + l.name, remove: () => upf({ urls: f.urls.filter((v) => v !== l) }) })),
        fFiles: f.files.map((v) => ({ name: v.name, sub: fsize(v.size), rf: 'Remove the file ' + v.name, remove: () => upf({ files: f.files.filter((z) => z !== v) }) })),
        fLName: s.flName,
        onFLName: (e) => this.setState({ flName: e.target.value }),
        fLUrl: s.flUrl,
        onFLUrl: (e) => this.setState({ flUrl: e.target.value.trim() }),
        fLinkErr: s.flUrl && !okUrl(s.flUrl) ? 'Enter an address that starts with https:// or http://.' : '',
        fCantLink: !s.flName.trim() || !okUrl(s.flUrl) || f.urls.length >= 20,
        fAddLink: () => {
          upf({ urls: f.urls.concat({ name: s.flName.trim(), url: s.flUrl }) });
          this.setState({ flName: '', flUrl: '' });
        },
        fAddFile: async () => {
          const v = await pickFile(FILE_TYPES);
          if (!v) return;
          if (v.size > 10485760) return toast('This file is larger than 10 MB.');
          if (f.files.length >= 20) return toast('Up to 20 files.');
          this.setState((z) => ({ form: { ...z.form, files: z.form.files.concat(v) } }));
        },
        fLinks: f.links.map((k) => ({ name: linkName(k), label: 'Remove ' + linkName(k), remove: () => upf({ links: f.links.filter((v) => v !== k) }) })),
        cl: this.combo('cl', opts, (id) => upf({ links: f.links.concat(id) })),
        formErr: f.title.trim() && f.why.trim() && f.objective.trim() ? err : '',
        cantSend: !f.title.trim() || !f.why.trim() || !f.objective.trim() || !!err || s.busy,
        sendLabel: admin ? 'Create project' : 'Send the request',
        cancel: () => this.setState({ form: null, cal: null, typed: {} }),
        send: guard(async () => {
          this.setState({ busy: true });
          const body = { title: f.title.trim(), why: f.why.trim(), objective: f.objective.trim(), start: f.start, due: f.due, links: f.links, urls: f.urls };
          const r = await act('POST', admin ? '/api/projects' : '/api/project-requests', body, f.files.length ? '' : admin ? 'Project created' : 'Request sent');
          if (r && f.files.length) {
            // the files go one by one, once the project or the request exists
            let n = 0;
            for (const v of f.files) if (await act('POST', (admin ? '/api/projects/' : '/api/project-requests/') + r.id + '/files', form({ file: v }))) n++;
            toast((admin ? 'Project created' : 'Request sent') + (n === f.files.length ? '' : '. ' + (f.files.length - n) + ' file' + (f.files.length - n === 1 ? ' was' : 's were') + ' not added.'));
          }
          this.setState(r ? { form: null, busy: false, open: admin ? r.id : null, cal: null, typed: {} } : { busy: false });
        }),
      };
    }
    return {
      ...base,
      ...fv,
      p,
      cg,
      giveHelp,
      back: () => this.setState({ open: null, del: false, ed: null, obj: null, cal: null, typed: {} }),
      delLabel: s.del ? 'Click again to delete' : 'Delete project',
      del: guard(async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', '/api/projects/' + s.open, undefined, 'Project deleted')) this.setState({ open: null, del: false });
      }),
    };
  }
}

// ---------- shell
// ---------- Administration, Categories and Administration, Component types: one page for both lists
// The whole list behind "and 6 more", as a table to sort and filter: servers, accounts or components
const POP_COLS = {
  server: [
    ['f', 'Server'],
    ['ip', 'IP address'],
    ['env', 'Environment'],
    ['cats', 'Categories'],
  ],
  account: [
    ['name', 'Account'],
    ['desc', 'Description'],
    ['srv', 'Servers'],
    ['cats', 'Categories'],
  ],
  component: [
    ['name', 'Component'],
    ['ips', 'Addresses'],
    ['env', 'Environment'],
    ['part', 'Part of'],
  ],
};
function popRows(kind, n, cfg) {
  const elName = (id) => (S.elements.find((x) => x.id === id) || {}).name || '';
  if (kind === 'server') return S.servers.filter((x) => x.cats.includes(n)).map((x) => ({ f: x.f, ip: x.ip, env: x.env, cats: x.cats.join(', ') }));
  if (kind === 'account')
    return S.accounts
      .filter((a) => a.cats.includes(n))
      .map((a) => ({
        name: a.name,
        desc: a.desc || '',
        srv: a.srv
          .map((id) => (S.servers.find((v) => v.id === id) || {}).f)
          .filter(Boolean)
          .join(', '),
        cats: a.cats.join(', '),
      }));
  return S.elements.filter((c) => (cfg.icons ? c.kind === n : tagsOf(c).includes(n))).map((c) => ({ name: c.name, ips: c.ips.concat(c.fqdns).join(', '), env: c.env || '', part: elName(c.part) }));
}
const few = (names) => (!names.length ? 'None' : names.length <= 4 ? names.join(', ') : names.slice(0, 4).join(', ') + ' and ' + (names.length - 4) + ' more');
const nOf = (n, one, many) => n + ' ' + (n === 1 ? one : many);
const USUAL_CATS = ['Directory', 'DNS', 'Network', 'Databases', 'Storage', 'Backup', 'Web apps', 'Virtualization', 'Monitoring', 'Remote access'];
const viewName = (v) => VIEWS.find(([id]) => id === v)[1];
class NameList extends Base {
  state = { d: null, del: false, busy: false, pop: null };
  renderVals() {
    const cfg = this.props.page === 'Types' ? CFG.type : CFG.cat,
      L = cfg.L(),
      N = cfg.noun,
      Ns = cfg.nouns,
      mainWord = cfg.icons ? 'main type' : 'main category',
      base = '/api/names/' + cfg.key;
    const s = this.state,
      d = s.d,
      names = cfg.all(),
      same = (a, b) => a.toLowerCase() === b.toLowerCase(),
      isCat = !!d && d.kind === 'cat',
      isMain = !!d && d.kind === 'main',
      own = L.mains || [];
    const mo = (x) => mainIn(cfg, x),
      mainsAll = uniq(own.concat(mainsIn(cfg, names))),
      withOther = mainsAll.filter((m) => m !== OTHER).concat(names.some((c) => mo(c) === OTHER) ? [OTHER] : []),
      inMain = (m) => names.filter((c) => mo(c) === m);
    const useOf = (n) => cfg.usedBy(n).filter((u) => u[2].length),
      useText = (n) =>
        useOf(n)
          .map((u) => nOf(u[2].length, u[0], u[1]))
          .join(', ')
          .replace(/, ([^,]*)$/, ' and $1');
    const nm = d ? d.name.trim() : '',
      isNew = !!d && !d.orig,
      pool = isCat ? names : mainsAll.concat(OTHER),
      other = d && nm ? pool.find((c) => same(c, nm) && c !== d.orig) : null;
    const used = isCat ? !isNew && useOf(d.orig).length > 0 : isMain && !isNew && inMain(d.orig).length > 0,
      uses = isCat && d.orig ? useText(d.orig) : isMain && d.orig ? nOf(inMain(d.orig).length, N, Ns) : '';
    const join = !isNew && other && !same(other, d.orig),
      taken = isNew && other ? other + ' already exists.' : '';
    const newMain = isCat && d.main === '__new',
      mn = d && d.mainName ? d.mainName.trim() : '';
    const save = async () => {
      if (!nm || taken || (newMain && !mn) || s.busy) return;
      if (readOnly()) return roToast();
      this.setState({ busy: true });
      const r = isCat
        ? await act(
            'PUT',
            base + '/items',
            { orig: d.orig, name: nm, main: newMain ? mn : d.main, icon: d.icon || '', ...(cfg.icons ? { view: d.view || 'management' } : {}) },
            isNew ? cfg.Noun + ' ' + nm + ' added' : join ? d.orig + ' joined into ' + other : d.orig !== nm ? d.orig + ' is now ' + nm + (used ? ', on ' + uses : '') : cfg.Noun + ' saved',
          )
        : await act('PUT', base + '/mains', { orig: d.orig, name: nm }, isNew ? 'Main ' + N + ' ' + nm + ' added' : join ? d.orig + ' joined into ' + other : 'Saved');
      this.setState(r ? { d: null, busy: false } : { busy: false });
    };
    const openCat = (c) => this.setState({ d: { kind: 'cat', orig: c, name: c, main: mo(c), mainName: '', icon: (L.icons || {})[c] || '', view: viewOf(S.tree, c) }, del: false });
    const P = s.pop,
      close = () => {
        const back = P && document.getElementById(P.from);
        this.setState({ pop: null });
        if (back) setTimeout(() => back.focus());
      };
    const cell = (c, x, j) => {
      const kind = x[0],
        id = 'more-' + j + '-' + c.replace(/[^A-Za-z0-9]+/g, '-');
      return {
        text: few(x[2]),
        more: x[2].length > 4,
        id,
        al: 'See all ' + nOf(x[2].length, x[0], x[1]) + ' in ' + c,
        open: () => {
          this.setState({ pop: { n: c, kind, many: x[1], q: '', k: POP_COLS[kind][0][0], asc: true, from: id } });
          setTimeout(() => {
            const f = document.getElementById('pop-q');
            if (f) f.focus();
          });
        },
      };
    };
    const pop = (() => {
      if (!P) return { on: false };
      const cols = POP_COLS[P.kind],
        all = popRows(P.kind, P.n, cfg),
        q = P.q.trim().toLowerCase(),
        cmp = (a, b) => String(a[P.k]).localeCompare(String(b[P.k]), undefined, { numeric: true, sensitivity: 'base' });
      const rows = all.filter((r) => !q || cols.some(([k]) => String(r[k]).toLowerCase().includes(q))).sort((a, b) => (P.asc ? cmp(a, b) : cmp(b, a)));
      return {
        on: true,
        title: P.n + ': ' + nOf(all.length, P.many.replace(/s$/, ''), P.many),
        q: P.q,
        onQ: (e) => this.setState({ pop: { ...P, q: e.target.value.slice(0, 80) } }),
        shown: q ? rows.length + ' of ' + all.length + ' shown' : 'Click a column title to sort by it.',
        none: !rows.length,
        heads: cols.map(([k, label]) => ({
          label,
          sort: P.k === k ? (P.asc ? 'ascending' : 'descending') : 'none',
          mark: P.k === k ? (P.asc ? ' ▲' : ' ▼') : '',
          al: 'Sort by ' + label.toLowerCase(),
          pick: () => this.setState({ pop: { ...P, k, asc: P.k === k ? !P.asc : true } }),
        })),
        rows: rows.map((r) => ({ first: r[cols[0][0]], rest: cols.slice(1).map(([k]) => r[k] || '—') })),
        close,
        key: (e) => {
          if (e.key === 'Escape') close();
        },
        back: (e) => {
          if (e.target === e.currentTarget) close();
        },
      };
    })();
    return {
      pop,
      listing: !d,
      editing: !!d,
      isCat,
      icons: !!cfg.icons,
      isIcon: isCat && !!cfg.icons,
      heads: cfg.icons ? ['View in Components', 'Used by'] : ['Servers', 'Accounts', 'Components'],
      span: cfg.icons ? 4 : 5,
      firstHead: cfg.Noun,
      addLabel: 'Add a ' + N,
      addMainLabel: 'Add a ' + mainWord,
      title: !d ? cfg.page : isCat ? (isNew ? 'New ' + N : 'Edit ' + d.orig) : isNew ? 'New ' + mainWord : 'Edit ' + mainWord + ' ' + d.orig,
      subtitle: d
        ? ''
        : cfg.icons
          ? 'Types describe the components of the dependency map and choose their icon and their view, Management or Application. Each one sits under a main type, so the menus stay short. Rename one here, and every component that has it follows.'
          : 'Categories sort the servers in Environments, the accounts in the Vault and the components. IT Factory gives Nutanix, AHV, ESXi, Hyper-V and VMware by itself. Each one sits under a main category, so the menus stay short. Rename one here, and everything that has it follows.',
      has: names.length + mainsAll.length > 0,
      none: !names.length && !mainsAll.length,
      usual: USUAL_CATS.join(', '),
      canUsual: !cfg.icons,
      addUsual: () => act('POST', '/api/names/cat/usual', {}, 'The usual categories are added'),
      add: () => this.setState({ d: { kind: 'cat', orig: '', name: '', main: own[0] || OTHER, mainName: '', icon: '' }, del: false }),
      addMain: () => this.setState({ d: { kind: 'main', orig: '', name: '' }, del: false }),
      groups: withOther.map((m) => {
        const list = inMain(m);
        return {
          name: m,
          count: list.length ? nOf(list.length, N, Ns) : 'Empty',
          canEdit: m !== OTHER,
          el: 'Rename the ' + mainWord + ' ' + m,
          edit: () => this.setState({ d: { kind: 'main', orig: m, name: m }, del: false }),
          rows: list.map((c) => {
            const u = cfg.usedBy(c);
            return {
              name: c,
              ic: cfg.icons ? icon(c, 20) : null,
              unused: u.every((x) => !x[2].length),
              cols: (cfg.icons ? [{ text: viewName(viewOf(S.tree, c)) }] : []).concat(u.map((x, j) => cell(c, x, j))),
              el: 'Edit ' + c,
              edit: () => openCat(c),
            };
          }),
        };
      }),
      nameLabel: isMain ? 'Name of the ' + mainWord : 'Name',
      nameHelp: isMain
        ? (cfg.icons ? 'Such as Network, Compute or Storage.' : 'Such as Infrastructure, Data or Applications.') + ' At most 40 characters.'
        : (cfg.icons ? 'Such as Load balancer, NAS or Hypervisor.' : 'Such as Hypervisor, Backup or Monitoring.') + ' At most 40 characters.',
      mainLabel: cfg.icons ? 'Main type' : 'Main category',
      mainHelp: 'The menus show the ' + mainWord + 's first, then the ' + Ns + ' under the one you point at.',
      newMainLabel: 'Name of the new ' + mainWord,
      name: d ? d.name : '',
      onName: (e) => this.setState({ d: { ...d, name: e.target.value.slice(0, 40) }, del: false }),
      key: (e) => {
        if (e.key === 'Enter') save();
      },
      main: isCat ? d.main : '',
      onMain: (e) => this.setState({ d: { ...d, main: e.target.value } }),
      mainOpts: uniq(own.concat(OTHER))
        .map((m) => ({ v: m, t: m }))
        .concat({ v: '__new', t: 'New ' + mainWord + '…' }),
      newMain,
      mainName: (d && d.mainName) || '',
      onMainName: (e) => this.setState({ d: { ...d, mainName: e.target.value.slice(0, 40) } }),
      iconVal: isCat ? d.icon || '' : '',
      onIcon: (e) => this.setState({ d: { ...d, icon: e.target.value } }),
      iconOpts: [{ v: '', t: 'Guess from the name' }].concat(ICONS.map((k) => ({ v: k, t: ICON_NAMES[k] || k }))),
      iconNow: isCat && cfg.icons ? icon(nm || 'box', 28, d.icon || undefined) : null,
      // 2.5e: the view of Components where its components are
      viewVal: isCat ? d.view || 'management' : 'management',
      onView: (e) => this.setState({ d: { ...d, view: e.target.value } }),
      viewOpts: VIEWS.map(([v, name, what]) => ({ v, t: name + ': ' + what[0].toLowerCase() + what.slice(1) })),
      taken,
      joins: join ? other + ' already exists. Saving joins the two: ' + (used ? 'the ' + uses + ' of ' + d.orig + ' go into ' + other + ', and ' : '') + d.orig + ' disappears.' : '',
      renames: !isNew && !join && used && nm && nm !== d.orig ? (isCat ? 'Saving renames it on its ' + uses + '.' : 'Its ' + uses + ' stay in it.') : '',
      usedBy:
        isCat && used
          ? useOf(d.orig)
              .map((u) => u[1][0].toUpperCase() + u[1].slice(1) + ': ' + few(u[2]))
              .join('. ')
          : isMain && used
            ? cfg.Nouns + ': ' + few(inMain(d.orig))
            : '',
      saveLabel: isNew ? (isCat ? 'Add ' + N : 'Add ' + mainWord) : join ? 'Join into ' + other : isCat ? 'Save ' + N : 'Save ' + mainWord,
      cantSave: !nm || !!taken || (newMain && !mn) || s.busy,
      save,
      cancel: () => this.setState({ d: null }),
      // 2.0d: a category in use can be deleted too: it is taken off its servers, accounts and components, which stay. A type in use cannot.
      canDel: !!d && !isNew && (!used || (isCat && !cfg.icons)),
      delLabel: s.del ? (used ? 'Click again: take it off its ' + uses + ' and delete it' : 'Click again to delete') : 'Delete ' + (isCat ? N : mainWord),
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        const everywhere = isCat && used ? '?everywhere=true' : '';
        const r = await act('DELETE', base + (isCat ? '/items/' : '/mains/') + encodeURIComponent(d.orig) + everywhere, null, d.orig + ' deleted' + (everywhere ? ', taken off its ' + uses : ''));
        if (r) this.setState({ d: null, del: false });
      },
      cantDel:
        d && !isNew && used
          ? isCat && !cfg.icons
            ? 'Deleting it takes it off its ' + uses + ': they stay, without this ' + N + '. Or join it into another ' + N + ' by giving it that name.'
            : isCat
              ? 'To delete it, remove it from its ' + uses + ' first, or join it into another ' + N + ' by giving it that name.'
              : 'To delete it, move its ' + Ns + ' to another ' + mainWord + ' first, or join it into another one by giving it that name.'
          : '',
    };
  }
}
// ---------- Administration, Updates: the updater service of the server checks, installs and goes back; this page asks and watches
// 2.3: Maintenance, Maintenance admins: the directory group of the Maintenance view, and the named local accounts
class MaintAdmins extends Base {
  state = { v: null, dir: '', name: '', newName: '', shown: '', shownName: '', busy: false, open: false, found: null, fErr: '' };
  componentDidMount() {
    this.load();
  }
  componentWillUnmount() {
    this.gone = true;
    clearTimeout(this.timer);
  }
  // 2.5c: the groups of the directory, while the name is typed
  find(name, dir) {
    clearTimeout(this.timer);
    this.timer = setTimeout(async () => {
      try {
        const r = await call('GET', '/api/maint-admins/groups?dir=' + encodeURIComponent(dir) + '&q=' + encodeURIComponent(name.trim()));
        if (!this.gone && name === this.state.name && dir === this.state.dir) this.setState({ found: r.groups, fErr: '' });
      } catch (e) {
        if (!this.gone && name === this.state.name && dir === this.state.dir) this.setState({ found: [], fErr: e.message });
      }
    }, 250);
  }
  async load() {
    try {
      const v = await call('GET', '/api/maint-admins');
      if (!this.gone) this.setState({ v, dir: (v.group && v.group.dir) || (v.dirs[0] && v.dirs[0].id) || '', name: (v.group && v.group.name) || '' });
    } catch (e) {
      toast(e.message);
    }
  }
  renderVals() {
    const s = this.state,
      v = s.v || { dirs: [], locals: [], group: {}, me: '' },
      d = v.dirs.find((x) => x.id === s.dir) || {},
      found = s.found || [];
    const g = v.group || {};
    const changed = s.name.trim() && (s.name.trim() !== g.name || s.dir !== g.dir);
    const locals = [
      {
        name: 'emergency@local',
        note: 'The emergency account: no phone code, by design',
        code: 'never',
        last: v.emergencyLast ? dateText(new Date(v.emergencyLast).getTime()) : 'never',
        canRemove: false,
      },
    ].concat(
      v.locals.map((a) => ({
        name: a.name,
        note: 'Named local account, added by ' + (a.by || '?'),
        code: a.code ? 'set' : 'at its first sign-in',
        last: a.last ? dateText(new Date(a.last).getTime()) : 'never',
        canRemove: a.name !== v.me,
        removeAria: 'Remove ' + a.name,
        remove: async () => {
          if (!window.confirm('Remove ' + a.name + '? Its sessions end and its phone code goes.')) return;
          try {
            const nv = await call('DELETE', '/api/local-accounts/' + encodeURIComponent(a.name));
            this.setState({ v: nv });
            toast(a.name + ' removed');
          } catch (e) {
            toast(e.message);
          }
        },
      })),
    );
    return {
      groupNow: g.name ? 'Today: ' + g.name + ' in ' + ((v.dirs.find((x) => x.id === g.dir) || {}).name || '?') + '.' : 'No group yet: only the local accounts are maintenance admins.',
      dirs: v.dirs,
      dir: s.dir,
      onDir: (e) => this.setState({ dir: e.target.value, found: null, open: false }),
      name: s.name,
      onName: (e) => {
        this.setState({ name: e.target.value, open: true });
        this.find(e.target.value, s.dir);
      },
      onFind: () => {
        if (s.open || !s.dir) return;
        this.setState({ open: true });
        this.find(s.name, s.dir);
      },
      finding: s.open && !!s.dir,
      noFind: () => this.setState({ open: false }),
      found: found.map((x) => ({ name: x.n, ou: x.ou ? 'In ' + x.ou : '', pick: () => this.setState({ name: x.n, open: false }) })),
      fSays:
        s.fErr ||
        (!s.found
          ? 'Looking in ' + (d.name || 'the directory') + '…'
          : found.length
            ? found.length < 20
              ? ''
              : 'The first 20. Type more letters to find another.'
            : 'No group of ' + d.name + ' has this in its name.'),
      cantSave: !changed || s.busy,
      saveGroup: async () => {
        this.setState({ busy: true });
        try {
          const nv = await call('PUT', '/api/maint-admins', { dir: s.dir, name: s.name.trim() });
          this.setState({ v: nv, name: nv.group.name, busy: false, open: false });
          toast(nv.unread ? 'Saved. ' + nv.unread : 'Saved: ' + nv.group.name + ' sees the Maintenance view');
        } catch (e) {
          this.setState({ busy: false });
          toast(e.message);
        }
      },
      locals,
      newName: s.newName,
      onNew: (e) => this.setState({ newName: e.target.value.toLowerCase() }),
      cantAdd: !/^[a-z][a-z0-9.-]{1,30}(@local)?$/.test(s.newName.trim()) || s.busy,
      addLocal: async () => {
        try {
          const r = await call('POST', '/api/local-accounts', { name: s.newName.trim() });
          this.setState({ v: r, newName: '', shown: r.password, shownName: r.name });
        } catch (e) {
          toast(e.message);
        }
      },
      shown: s.shown,
      shownName: s.shownName,
      copyShown: () => copyText(s.shown, 'The password'),
      hideShown: () => this.setState({ shown: '', shownName: '' }),
    };
  }
}
// 2.3: the address of a Maintenance page, for someone outside the Maintenance view
class MaintLocked extends Base {
  componentDidMount() {
    call('GET', '/api/maint-admins').catch(() => {}); // the server writes the refusal in Activity
  }
  renderVals() {
    const need = !!(S.mv && S.mv.needCode);
    return {
      why: need
        ? 'You are in the group of maintenance admins, but you signed in without your phone code. Sign in again: the code is asked, then the Maintenance view opens.'
        : S.role === 'Admin'
          ? 'You are an admin, but not a maintenance admin. Deployment and recovery, Updates, Add-ons, Replication, Database and Maintenance mode are in the Maintenance view, for the directory group that maintenance admins choose and for local accounts.'
          : 'This page is in the Maintenance view, for maintenance admins.',
      backTo: S.role === 'Admin' ? 'Settings' : 'Main',
      needCode: need,
      signOut,
    };
  }
}
class Updates extends Base {
  state = { info: null, job: null, st: null, file: '', warn: '', away: false, busy: false, upErr: '' };
  componentDidMount() {
    this.load();
  }
  componentWillUnmount() {
    clearTimeout(this.timer);
    this.gone = true;
  }
  async load() {
    try {
      const info = await call('GET', '/api/updates');
      if (!this.gone) this.setState({ info });
      if (info.last && info.last.state === 'running' && !this.state.job) {
        this.setState({ st: info.last });
        this.watch(info.last.id, info.last.action);
      }
    } catch (e) {
      if (!this.gone) this.setState({ err: e.message });
    }
  }
  watch(job, want) {
    clearTimeout(this.timer);
    this.setState({ job });
    const tick = async () => {
      if (this.gone) return;
      try {
        const st = await call('GET', '/api/updates/' + job);
        // until the updater picks up an install or a going back, the file still holds the answer of the check
        if (want && st.action !== want) {
          this.setState({ away: false });
          this.timer = setTimeout(tick, 1500);
          return;
        }
        this.setState({ st, away: false });
        if (['waiting', 'running'].includes(st.state)) this.timer = setTimeout(tick, 1500);
        else this.load();
      } catch (e) {
        this.setState({ away: true });
        this.timer = setTimeout(tick, 3000);
      } // IT Factory is restarting
    };
    tick();
  }
  renderVals() {
    const s = this.state,
      info = s.info || { version: '', history: [], gone: [], signers: [] },
      st = s.st,
      v = info.version,
      hist = info.history || [],
      cur = hist[0] && hist[0].ver === v ? hist[0] : null;
    const OK = { icon: h_('M5 12l5 5 9-10'), color: '#1f7a3a' },
      NO = { icon: h_('M6 6l12 12M18 6L6 18'), color: '#9b1219' },
      SKIP = { icon: h('span', { 'aria-hidden': true, style: { width: 20, textAlign: 'center' } }, '–'), color: '#6b5552' };
    function h_(d) {
      return h(
        'svg',
        { 'aria-hidden': true, width: 20, height: 20, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2.2, strokeLinecap: 'round', strokeLinejoin: 'round' },
        h('path', { d }),
      );
    }
    const action = st && st.action,
      running = !!st && (action === 'install' || action === 'back'),
      checking = !!st && !running;
    const onFile = async (e) => {
      const f = e.target.files && e.target.files[0];
      e.target.value = '';
      if (!f) return;
      if (f.size > 100 * 1048576) return this.setState({ upErr: f.name + ' is larger than 100 MB.' });
      this.setState({ busy: true, file: f.name, st: { state: 'waiting' }, warn: '', upErr: '' });
      // A refusal stays on the page, with the file's name, instead of a toast that goes away
      try {
        const r = await call('POST', '/api/updates', form({ file: f }));
        this.setState({ busy: false });
        this.watch(r.id);
      } catch (e) {
        if (!this.gone) this.setState({ busy: false, st: null, upErr: f.name + ' was not sent: ' + e.message });
      }
    };
    const install = async () => {
      const r = await act('POST', '/api/updates/' + s.job + '/install', {});
      if (r) {
        this.setState({ st: { ...st, action: 'install', state: 'waiting', steps: [] } });
        this.watch(r.id, 'install');
      }
    };
    const goBack = async () => {
      if (!s.warn)
        return this.setState({
          warn:
            'Going back restores the backup made just before ' +
            cur.ver +
            ' was installed, on ' +
            cur.when +
            '. Everything changed in IT Factory since then is lost. Click again to go back to ' +
            cur.from +
            '.',
        });
      this.setState({ warn: '' });
      const r = await act('POST', '/api/updates/back', {});
      if (r) {
        this.setState({ st: { action: 'back', state: 'waiting', steps: [] } });
        this.watch(r.id, 'back');
      }
    };
    const fin = st && ['done', 'rolledback', 'broken', 'failed', 'refused'].includes(st.state);
    const titleOf = () =>
      !st
        ? ''
        : s.away
          ? 'IT Factory is restarting… This page goes on by itself.'
          : st.state === 'waiting'
            ? action
              ? 'Waiting for the updater…'
              : 'Checking ' + s.file + '…'
            : st.state === 'running'
              ? action === 'back'
                ? 'Going back to ' + st.version + '… Do not close this page.'
                : 'Installing ' + st.version + '… Do not close this page.'
              : st.state === 'done'
                ? (action === 'back' ? 'Back on ' + st.version + '. ' + st.from + ' is no longer in use.' : 'IT Factory ' + st.version + ' is installed.') +
                  (st.kept || []).map((k) => ' ' + k.name + ' kept its version: ' + k.why).join('')
                : st.state === 'rolledback'
                  ? st.error + ' ' + (st.from || '') + ' is in use again, with the data of just before.'
                  : st.error || 'It did not work.';
    const alive = (S.copies || []).filter((x) => x.alive && !x.waits);
    return {
      copiesWarn: info.others
        ? 'This server takes the new version first (a backup, the new tables, its checks), then ' +
          (info.others === 1 ? 'the other server' : 'each of the ' + info.others + ' other servers') +
          ' of Deployment and recovery' +
          (info.others === 1 ? '' : ', one at a time') +
          '. A server that fails keeps its version, and says why here.'
        : alive.length > 1
          ? nOf(alive.length, 'copy', 'copies') +
            ' of IT Factory use this database (' +
            alive.map((x) => x.name + ' ' + x.v).join(', ') +
            '). This page updates this one only: update the others right after, with their own Updates page or git pull.'
          : '',
      title: 'Updates',
      subtitle: 'Install a new version of IT Factory from its signed update file, and go back if needed.',
      ver: v,
      since: cur ? cur.when + ', by ' + short(cur.by) : 'With git pull, before this page',
      upText: info.ready ? 'Installed and ready' : 'Not installed',
      upColor: info.ready ? '#1f7a3a' : '#9b1219',
      noUpdater: !!s.info && !info.ready,
      signers: (info.signers || []).join(', ') || 'None',
      idle: !st,
      checking: checking && !!st,
      running: running,
      done: running && fin,
      onFile,
      fileName: s.file || 'Update file',
      upErr: s.upErr,
      checks: ((st && st.checks) || []).map((c) => ({ ...(c.ok ? OK : c.ok === false ? NO : SKIP), label: c.label, detail: c.detail || '' })),
      good: checking && st.state === 'checked',
      newVer: (st && st.version) || '',
      news: (st && st.news) || [],
      installLabel: 'Install ' + ((st && st.version) || ''),
      install,
      cancel: () => {
        clearTimeout(this.timer);
        this.setState({ st: null, job: null, file: '' });
      },
      cancelLabel: checking && st.state === 'checked' ? 'Cancel' : 'Choose another file',
      runTitle: titleOf(),
      steps: ((st && st.steps) || []).map((x) => ({
        label: x.label,
        mark: x.state === 'done' ? '✓' : x.state === 'run' ? '…' : x.state === 'failed' ? '✗' : '',
        color: x.state === 'failed' ? '#9b1219' : x.state ? '#2a1210' : '#6b5552',
        weight: x.state === 'run' ? 700 : 400,
      })),
      finish: () => location.reload(),
      finishLabel: st && st.state === 'done' ? 'Open the new version' : 'Reload the page',
      history: hist
        .map((x, i) => ({
          ver: x.ver,
          now: x.ver === v && i === 0,
          back: '',
          when: x.when,
          by: short(x.by),
          backup: x.backup,
          can: i === 0 && x.ver === v && !!x.from && !(running && !fin) && info.ready,
          label: s.warn ? 'Click again to go back' : 'Go back to ' + x.from,
          al: s.warn ? 'Click again to go back to ' + x.from : 'Go back to ' + x.from,
          go: goBack,
        }))
        .concat(cur || !v ? [] : [{ ver: v, now: true, back: '', when: 'With git pull', by: '', backup: '', can: false }])
        .concat((info.gone || []).map((g) => ({ ver: g.ver, now: false, back: 'Gone back from it on ' + g.when, when: '', by: short(g.by), backup: '', can: false }))),
      backWarn: s.warn,
    };
  }
}
// ---------- phone code: the second step of the sign-in, and the page of each person
function QR(text) {
  const q = qrcode(0, 'M');
  q.addData(text);
  q.make();
  const n = q.getModuleCount();
  let d = '';
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) d += 'M' + c + ' ' + r + 'h1v1h-1z';
  return h(
    'svg',
    { viewBox: '0 0 ' + n + ' ' + n, width: '100%', role: 'img', 'aria-label': 'Picture to scan with your phone', shapeRendering: 'crispEdges', style: { display: 'block' } },
    h('path', { d, fill: '#000000' }),
  );
}
const recFile = (codes) => download(S.app + '-recovery-codes.txt', S.app + ' recovery codes for ' + (S.me.id || '') + '\nEach one works once, instead of a phone code.\n\n' + codes.join('\n') + '\n');
// 2.5d (Jerem, 18 December 20:34: "Once someone accepts the disclaimer you don't have to keep it no ?"): the notice of the sign-in page, after
// the right password and before anything opens; once for each person, and again when its text changes. After a provider (single sign-on) the
// page is opened from its address, and the text comes from the sign-in page.
class Notice extends Base {
  state = { busy: false, bad: '' };
  async accept() {
    if (this.state.busy) return;
    this.setState({ busy: true, bad: '' });
    try {
      const d = await call('POST', '/api/login/accept');
      if (d.code) {
        S.pending = d;
        S.codeSetup = null;
        return go('Code');
      }
      S.pending = null;
      await load();
      const to = takeAfter() || landing();
      if (location.hash === '#' + to) root.move();
      else go(to);
    } catch (x) {
      if (/password again/.test(x.message)) return this.leave(x.message);
      this.setState({ busy: false, bad: x.message });
    }
  }
  leave(msg) {
    S.pending = null;
    S.loginMsg = msg || '';
    go('Login');
    set({});
  }
  renderVals() {
    return {
      text: (S.pending && S.pending.notice) || (S.pub.look || {}).notice || '',
      busy: this.state.busy,
      bad: this.state.bad,
      accept: () => this.accept(),
      leave: () => this.leave(),
    };
  }
}
class Code extends Base {
  constructor(p) {
    super(p);
    const pd = S.pending || {},
      mine = S.codeSetup || null;
    this.mine = !!mine;
    this.first = this.mine || pd.code === 'setup';
    this.key = (mine || pd).key || '';
    this.uri = (mine || pd).uri || '';
    this.state = { code: '', rec: false, codes: S.newCodes || null, bad: '', busy: false }; // the page opens again once signed in: the codes wait in S
  }
  after() {
    if (this.mine) return go('MyCode');
    const to = takeAfter() || landing();
    if (location.hash === '#' + to) root.move();
    else go(to);
  }
  async enter() {
    const s = this.state,
      short = s.rec ? s.code.replace('-', '').length !== 8 : s.code.length !== 6;
    if (s.busy || short) return;
    this.setState({ busy: true, bad: '' });
    try {
      if (this.mine) {
        const d = await call('POST', '/api/code/confirm', { code: s.code });
        S.codeSetup = null;
        if (d.state) set(d.state);
        return this.setState({ codes: d.codes, busy: false });
      }
      const d = await call('POST', '/api/login/code', { code: s.code, recovery: s.rec });
      S.pending = null;
      if (d.codes && d.codes.length) S.newCodes = d.codes;
      await load();
      if (!S.newCodes) this.after();
    } catch (x) {
      if (/password again|Try again in/.test(x.message)) {
        S.pending = null;
        S.loginMsg = x.message;
        go('Login');
        return set({});
      }
      this.setState({ busy: false, code: '', bad: x.message });
    }
  }
  renderVals() {
    const s = this.state,
      short = s.rec ? s.code.replace('-', '').length !== 8 : s.code.length !== 6;
    return {
      asking: !s.codes,
      codes: s.codes,
      dlCodes: () => recFile(s.codes),
      savedCodes: () => {
        S.newCodes = null;
        this.after();
      },
      first: this.first,
      next: !this.first,
      qr: this.first && !s.codes && this.uri ? QR(this.uri) : null,
      key: (this.key.match(/.{1,4}/g) || []).join(' '),
      code: s.code,
      codeLabel: s.rec ? 'Recovery code' : 'Code',
      im: s.rec ? 'text' : 'numeric',
      ac: s.rec ? 'off' : 'one-time-code',
      onCode: (e) =>
        this.setState({
          code: s.rec
            ? e.target.value
                .toLowerCase()
                .replace(/[^a-z0-9-]/g, '')
                .slice(0, 9)
            : e.target.value.replace(/\D/g, '').slice(0, 6),
          bad: '',
        }),
      onKey: (e) => {
        if (e.key === 'Enter') this.enter();
      },
      short: short || s.busy,
      bad: s.bad,
      enter: () => this.enter(),
      btn: s.busy ? 'Checking' : this.mine ? 'Turn on' : 'Sign in',
      toggleRec: () => this.setState({ rec: !s.rec, code: '', bad: '' }),
      recLabel: s.rec ? 'Use the phone code instead' : 'Use a recovery code instead',
      help: this.first
        ? 'Any of these apps reads the picture: Microsoft Authenticator (choose "Other account"), Okta Verify (choose "Other"), Google Authenticator, FreeOTP or KeePassXC. The phone never talks to ' +
          S.app +
          '.'
        : 'Lost your phone? Use a recovery code, or ask an admin to reset your phone code.',
    };
  }
}
// ---------- AD passwords (2.2): the checks people see as they type; AD has the last word
function newPwRules(n1, n2, user, old, rules) {
  const kinds = [/[a-z]/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/].filter((r) => r.test(n1)).length,
    login = (user || '').toLowerCase().replace(/^.*\\/, '').replace(/@.*$/, ''),
    len = (rules && rules.len) || 0,
    out = [];
  if (len) out.push(['At least ' + len + ' characters', n1.length >= len]);
  if (!rules || rules.complex) out.push(['3 kinds of: small letters, capitals, digits, symbols', kinds >= 3]);
  if (login && (!rules || rules.complex)) out.push(['Not your name (' + login + ')', !!n1 && !n1.toLowerCase().includes(login)]);
  out.push(['Not your current password', !!n1 && n1 !== old]);
  out.push(['The same twice', !!n1 && n1 === n2]);
  return out.map(([t, ok]) => ({ t, mark: ok ? '✓' : '·', c: ok ? '#14532d' : '#55607f' }));
}
const adMs = (x) => (x && x.length > 10 ? new Date(x).getTime() : fromIso(x)); // a date and time from AD, or a day
const adDate = (x) => dateText(adMs(x));
const daysUntil = (iso) => Math.ceil((adMs(iso) - Date.now()) / 86400000);
const adLater = () => {
  try {
    return localStorage.getItem('it-factory-adpw-later') || '';
  } catch (e) {
    return '';
  }
};
// The banner before the AD password ends: from the number of days an admin chose, red in the last 3
// 2.4c: a kubeconfig's certificate ends in 30 days or less: a reminder on every page, until tomorrow if asked
function kubeLater() {
  try {
    return localStorage.getItem('it-factory-kube-later');
  } catch (e) {
    return '';
  }
}
function adBanner() {
  const a = S.adpw;
  if (!a || !a.banner || !a.ends) return null;
  const d = daysUntil(a.ends);
  if (d > a.warn || adLater() === new Date().toDateString()) return null;
  return {
    urgent: d <= 3,
    text: 'Your AD password ends on ' + adDate(a.ends) + (d <= 0 ? ', today.' : d === 1 ? ', tomorrow.' : ', in ' + d + ' days.'),
    more: a.mine ? '' : ' Change it in Windows: Ctrl+Alt+Del, Change a password.',
  };
}
class MyAdPassword extends Base {
  state = { info: null, err: '', old: '', n1: '', n2: '', others: true, busy: false, res: '', ok: false };
  componentDidMount() {
    call('GET', '/api/me/ad-password').then(
      (info) => this.setState({ info }),
      (e) => this.setState({ err: e.message }),
    );
  }
  async submit(e) {
    e.preventDefault();
    const s = this.state;
    if (s.busy) return;
    this.setState({ busy: true, res: '' });
    try {
      const d = await call('POST', '/api/me/ad-password', { old: s.old, new: s.n1, others: s.others });
      if (d.state) set(d.state);
      const info = { ...(s.info || {}), ends: d.ends };
      this.setState({
        busy: false,
        old: '',
        n1: '',
        n2: '',
        info,
        ok: true,
        res:
          'Your AD password is changed.' +
          (d.ends ? ' It ends on ' + adDate(d.ends) + '.' : '') +
          (s.others ? ' Signed out on ' + d.closed + ' other device' + (d.closed === 1 ? '' : 's') + '.' : '') +
          ' Use the new password everywhere now.',
      });
    } catch (x) {
      this.setState({ busy: false, ok: false, res: x.message });
    }
  }
  renderVals() {
    const s = this.state,
      i = s.info || {},
      left = i.ends ? daysUntil(i.ends) : null,
      warn = (S.adpw && S.adpw.warn) || 14;
    return {
      who: S.me.id,
      dirName: i.dir || (S.adpw && S.adpw.dir) || 'AD',
      loading: !s.info && !s.err,
      loadErr: s.err,
      facts: s.info
        ? [
            {
              k: 'Ends on',
              v: i.ends ? adDate(i.ends) : 'Never',
              more: left === null ? '' : left <= 0 ? ' · today' : ' · in ' + left + ' day' + (left === 1 ? '' : 's'),
              bg: left !== null && left <= 3 ? '#fde2e1' : left !== null && left <= warn ? '#ffe2a3' : '#eef1f8',
              fg: left !== null && left <= 3 ? '#7a1712' : left !== null && left <= warn ? '#4a2f00' : '#101a3a',
            },
            { k: 'Last changed', v: i.last ? adDate(i.last) : '—', more: '', bg: '#eef1f8', fg: '#101a3a' },
            { k: 'Can change it again', v: i.again ? adDate(i.again) : 'now', more: '', bg: '#eef1f8', fg: '#101a3a' },
          ]
        : [],
      old: s.old,
      n1: s.n1,
      n2: s.n2,
      others: s.others,
      onOld: (e) => this.setState({ old: e.target.value, res: '' }),
      onN1: (e) => this.setState({ n1: e.target.value, res: '' }),
      onN2: (e) => this.setState({ n2: e.target.value, res: '' }),
      onOthers: (e) => this.setState({ others: e.target.checked }),
      rules: newPwRules(s.n1, s.n2, S.me.id, s.old, i.policy || null).concat((i.rules || []).filter((t) => /last|once/i.test(t)).map((t) => ({ t, mark: '·', c: '#55607f' }))),
      result: s.res,
      resBg: s.ok ? '#dff3e4' : '#fde2e1',
      resFg: s.ok ? '#14532d' : '#7a1712',
      cant: s.busy || !s.info || !s.old || !s.n1 || s.n1 !== s.n2 || s.n1 === s.old,
      label: s.busy ? 'Changing' : 'Change my password',
      submit: (e) => this.submit(e),
    };
  }
}
class AdPasswords extends Base {
  constructor(p) {
    super(p);
    const a = S.adpw || {},
      c = a.cfg || {};
    this.state = {
      f: { banner: !!c.banner, expired: !!c.expired, mine: !!c.mine, reset: !!c.reset, rot: !!c.rot },
      warn: String(c.warn || 14),
      approve: c.approve !== false,
      team: c.team || '',
      time: c.time || '1 working hour',
      dirs: Object.fromEntries((a.dirs || []).map((d) => [d.id, { acc: d.acc || '', ous: d.ous || [] }])),
      checks: {},
      busy: '',
    };
    this.first = JSON.stringify(this.body());
  }
  async save() {
    if (await act('PUT', '/api/adpw', this.body(), 'AD passwords saved')) {
      this.first = JSON.stringify(this.body());
      this.setState({});
    }
  }
  body() {
    const s = this.state;
    return {
      ...s.f,
      warn: parseInt(s.warn, 10) || 14,
      approve: s.approve,
      team: s.team,
      time: s.time,
      dirs: Object.fromEntries(
        Object.entries(s.dirs).map(([id, d]) => [
          id,
          {
            acc: d.acc,
            ous: d.ous,
          },
        ]),
      ),
    };
  }
  async check(id) {
    this.setState({ busy: id });
    try {
      const r = await call('POST', '/api/adpw/' + id + '/check');
      this.setState({ busy: '', checks: { ...this.state.checks, [id]: r } });
    } catch (x) {
      this.setState({ busy: '', checks: { ...this.state.checks, [id]: { lines: [{ ok: false, t: x.message }], ous: [] } } });
    }
  }
  renderVals() {
    const s = this.state,
      a = S.adpw || {},
      NONE = ['No new right', '#dff3e4', '#14532d'],
      RST = ['Needs the account that resets', '#ffe2a3', '#4a2f00'];
    const F = [
      ['banner', 'Warn before the password ends', 'A banner on every page, from the number of days below, red in the last 3.', NONE],
      ['expired', 'Change an expired password at sign-in', 'When AD says the password has expired or must change (532, 773), ask for a new one instead of refusing.', NONE],
      ['mine', 'My AD password, for everyone', 'Under each person’s name. A change: AD checks the current password.', NONE],
      ['reset', 'Reset an AD password, in IT demands', 'The built-in form: a manager approves, the team resets, the new password is shown once.', RST],
      ['rot', 'Rotate vault accounts in AD', 'On the vault accounts where an admin turns it on, with the applications that use each one.', RST],
    ];
    const free = S.accounts.filter((x) => !x.approval),
      saved = JSON.stringify(this.body()) === this.first;
    return {
      noAd: !(a.dirs || []).length,
      feats: F.filter(([k]) => k !== 'reset' && k !== 'rot').map(([k, t, h_, g]) => ({
        // reset and rotation: the next part of 2.2
        t,
        h: h_,
        on: s.f[k],
        tag: g[0],
        tagBg: g[1],
        tagFg: g[2],
        toggle: () => this.setState({ f: { ...s.f, [k]: !s.f[k] } }),
      })),
      warn: s.warn,
      onWarn: (e) => this.setState({ warn: e.target.value.replace(/\D/g, '').slice(0, 2) }),
      approve: s.approve,
      onApprove: (e) => this.setState({ approve: e.target.checked }),
      team: s.team,
      onTeam: (e) => this.setState({ team: e.target.value }),
      teams: [{ v: '', t: 'The admins' }].concat(S.teams.map((t) => ({ v: t.id, t: t.name }))),
      time: s.time,
      onTime: (e) => this.setState({ time: e.target.value }),
      dirs: (a.dirs || []).map((d) => {
        const x = s.dirs[d.id] || { acc: '', ous: [] },
          up = (o) => this.setState({ dirs: { ...s.dirs, [d.id]: { ...x, ...o } } }),
          r = s.checks[d.id];
        return {
          name: d.name,
          accId: 'ap-acc-' + d.id,
          ouId: 'ap-ou-' + d.id,
          acc: x.acc,
          onAcc: (e) => up({ acc: e.target.value }),
          accs: [{ v: '', t: 'None: no resets, no rotation' }].concat(free.map((y) => ({ v: y.id, t: y.name }))),
          ous: h(Values, {
            id: 'ap-ou-' + d.id,
            one: 'OU',
            many: 'OUs where it may reset',
            add: 'Add an OU',
            list: x.ous,
            onList: (l) => up({ ous: l }),
            cut: LINES,
            full: true,
            ph: 'OU=Service Accounts,' + d.base,
            wrong: (v) => (/^(OU|CN)=[^,]+(,\s*(OU|CN|DC)=[^,]+)*$/i.test(v) ? '' : v + ' is not an OU: write it as OU=Service Accounts,' + d.base + '.'),
          }),
          check: () => this.check(d.id),
          checking: s.busy === d.id,
          checkLabel: s.busy === d.id ? 'Checking' : 'Check now',
          lines: ((r && r.lines) || []).map((l) => ({ t: l.t, m: l.ok === true ? '✓' : l.ok === false ? '✕' : '·', c: l.ok === true ? '#14532d' : l.ok === false ? '#7a1712' : '#6b5552' })),
          ouLines: ((r && r.ous) || []).map((o) => ({ ou: o.ou, t: o.t, m: o.ok ? '✓' : '✕', c: o.ok ? '#14532d' : '#7a1712', cmd: o.cmd, copy: () => copyText(o.cmd, 'The command') })),
        };
      }),
      cantSave: saved,
      save: () => this.save(),
    };
  }
}

// ---------- 2.2: Cluster deployment (Administration): the methods, and the clusters people book and an admin deploys
const CD_ST = {
  free: ['Free', '#dff3e4', '#14532d'],
  booked: ['Booked, to deploy', '#e3e9ff', '#10237a'],
  deploying: ['Being deployed', '#e3e9ff', '#10237a'],
  ready: ['Ready', '#dff3e4', '#14532d'],
  failed: ['Deployment failed', '#fde8e6', '#7a0f15'],
  ending: ['Ending', '#fff4d6', '#4a2f00'],
  over: ['Booking over: end it', '#fff4d6', '#4a2f00'],
  kept: ['Kept as a lab cluster', '#eef1f8', '#55607f'],
};
const CD_HINT = {
  fnd: 'The cluster only; register it to its Prism Central by hand. The nodes are imaged through their IPMI.',
  fc: 'The cluster only, through Foundation Central: its nodes must be known to it. Register it by hand.',
  ztf: 'The cluster through Foundation Central, then registered to its Prism Central when Methods says so.',
};
const CD_KEYS = [
  'name',
  'where',
  'model',
  'n',
  'aos',
  'ahv',
  'aosFile',
  'ahvFile',
  'meth',
  'serial',
  'subnet',
  'host0',
  'cvm0',
  'ipmi0',
  'vip',
  'dsip',
  'ipmiUser',
  'ipmiMode',
  'ipmiAcc',
  'ipmiPer',
  'ipmiNew',
  'ipmiRotate',
  'adm',
  'admAcc',
  'pc',
  'dns',
  'ntp',
  'domain',
];
const cdLines = (rows) =>
  (rows || []).map((l) => ({
    k: l.k,
    t: l.t,
    word: l.ok ? (l.warn ? 'Warning: ' : 'OK: ') : 'Failed: ',
    m: l.ok ? (l.warn ? '!' : '✓') : '✕',
    c: l.ok ? (l.warn ? '#6b4300' : '#14532d') : '#7a1712',
  }));
const ipPlus = (ip, k) => (/^(\d{1,3}\.){3}\d{1,3}$/.test(String(ip || '').trim()) ? n2ip(ip2n(String(ip).trim()) + k) : '');
const cdDefs = () => (BK() && BK().deploy) || { defs: [], meth: {}, cfg: {} };
// ---------- Administration, Add-ons (2.2): Flow logs and ZTF turned on or off through the updater; the setting of Flow logs
const AO_PILL = {
  on: ['On', '#dff3e4', '#14532d'],
  quiet: ['On, not reporting', '#fff4d6', '#4a2f00'],
  down: ['On, not answering', '#fde8e6', '#7a0f15'],
  off: ['Off', '#eef1f8', '#55607f'],
  busy: ['Being changed', '#e3e9ff', '#10237a'],
};
const AO_NAME = { flows: 'Flow logs', ztf: 'ZTF' };
const aoNum = (n) => Number(n || 0).toLocaleString('en-US');
const aoIp = (x) => /^(\d{1,3}\.){3}\d{1,3}$/.test(x) || /^[0-9a-f:]+$/i.test(x);
// a time of the updater (UTC, ISO), in the words of this browser: "at 08:28", or "on 16 December at 08:28"
const aoWhen = (iso, old) => {
  const d = new Date(iso || '');
  if (isNaN(d)) return old ? 'at ' + old : '';
  const t = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === new Date().toDateString() ? 'at ' + t : 'on ' + d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' }) + ' at ' + t;
};
const aoSize = (b) => (b >= 1073741824 ? Math.round(b / 107374182.4) / 10 + ' GB' : b >= 1048576 ? Math.round(b / 104857.6) / 10 + ' MB' : Math.round(b / 1024) + ' kB');
class Addons extends Base {
  state = { v: null, err: '', f: null, fErr: '', busy: false };
  componentDidMount() {
    this.load();
  }
  componentWillUnmount() {
    clearTimeout(this.timer);
    this.gone = true;
  }
  async load() {
    try {
      const v = await call('GET', '/api/addons');
      if (this.gone) return;
      this.setState({ v, err: '' });
      if (v.busy && v.jobs[v.busy]) this.watch(v.jobs[v.busy].id);
    } catch (e) {
      if (!this.gone) this.setState({ err: e.message });
    }
  }
  // the job of the updater, every 2 seconds until it ends; then the whole page again
  watch(id) {
    clearTimeout(this.timer);
    const tick = async () => {
      if (this.gone) return;
      try {
        const st = await call('GET', '/api/addons/jobs/' + id);
        const v = this.state.v;
        if (v && st.addon) this.setState({ v: { ...v, jobs: { ...v.jobs, [st.addon]: st } } });
        if (st.state === 'running' || (st.state === 'waiting' && !st.late)) this.timer = setTimeout(tick, 2000);
        else this.load();
      } catch (e) {
        this.timer = setTimeout(tick, 4000);
      }
    };
    tick();
  }
  async turn(name, how) {
    this.setState({ busy: true });
    const r = await act('POST', '/api/addons/' + name, { turn: how }, AO_NAME[name] + ': turning ' + how + ' asked');
    if (this.gone) return;
    const real = !!(r && r.flows); // the demo answers a change with a note, not with the page
    this.setState({ busy: false, ...(real ? { v: r } : {}) });
    if (real) this.watch(r.id);
  }
  // the form of Flow logs, from the saved setting: Prism Centrals ticked when all their addresses are taken
  base() {
    const v = this.state.v,
      c = v.flows.cfg,
      allow = c.allow || [],
      mine = new Set(v.flows.pcs.flatMap((p) => p.ips));
    return {
      on: !!c.on,
      tcp: !!c.tcp,
      udp: !!c.udp,
      pcs: Object.fromEntries(v.flows.pcs.map((p) => [p.id, p.ips.length > 0 && p.ips.every((ip) => allow.includes(ip))])),
      others: allow.filter((ip) => !mine.has(ip) || !v.flows.pcs.some((p) => p.ips.includes(ip) && p.ips.every((x) => allow.includes(x)))),
      keep: !!c.keep,
      fw: !!c.fw,
      vm: String(c.vm),
      day: String(c.day),
    };
  }
  async saveFlows(f) {
    const v = this.state.v,
      others = f.others,
      bad = others.filter((x) => !aoIp(x)),
      n = (x) => (/^\d+$/.test(x) ? +x : NaN);
    if (bad.length) return this.setState({ fErr: bad.join(', ') + (bad.length > 1 ? ' are not addresses.' : ' is not an address.') });
    if (!f.tcp && !f.udp) return this.setState({ fErr: 'Tick TCP, UDP or both.' });
    if (!(n(f.vm) >= 1 && n(f.vm) <= 31)) return this.setState({ fErr: 'Detail per VM: 1 to 31 days.' });
    if (!(n(f.day) >= 7 && n(f.day) <= 400)) return this.setState({ fErr: 'Totals per day: 7 to 400 days.' });
    const allow = [...new Set([...v.flows.pcs.filter((p) => f.pcs[p.id]).flatMap((p) => p.ips), ...others])];
    this.setState({ busy: true, fErr: '' });
    try {
      const r = await call('PUT', '/api/flows-settings', { on: f.on, tcp: f.tcp, udp: f.udp, allow, vm: n(f.vm), day: n(f.day), keep: !!f.keep, fw: !!f.fw });
      if (r && r.flows) toast('Flow logs saved: the receiver takes them within a minute');
      this.setState({ ...(r && r.flows ? { v: r } : {}), f: null, busy: false });
    } catch (e) {
      this.setState({ busy: false, fErr: e.message });
    }
  }
  job(k) {
    const st = (this.state.v.jobs || {})[k];
    if (!st) return { has: false };
    const what = 'Turning ' + AO_NAME[k] + ' ' + st.turn,
      lines = (st.lines || []).slice(-40).join('\n'),
      running = st.state === 'running',
      waiting = st.state === 'waiting',
      ok = st.state === 'done';
    return {
      has: true,
      title: waiting
        ? what + (st.late ? ': the updater has not picked it up in 2 minutes' : ': waiting for the updater')
        : running
          ? what + ': running since ' + aoWhen(st.startedAt, st.started).replace(/^at |^on /, '')
          : ok
            ? AO_NAME[k] + ' turned ' + st.turn + ' ' + aoWhen(st.endedAt, st.ended) + (st.by ? ', asked by ' + short(st.by) : '')
            : what + ' failed ' + aoWhen(st.endedAt, st.ended) + '. ' + (st.error || 'What the script printed says why.'),
      hint:
        waiting && st.late
          ? 'Is its service on? On the server:'
          : running
            ? k === 'ztf' && st.turn === 'on'
              ? 'The first build takes 10 to 20 minutes. You can leave this page.'
              : 'The last lines of the script, as they come.'
            : '',
      late: waiting && !!st.late,
      bg: ok ? '#eef7f0' : st.state === 'failed' ? '#fde8e6' : '#f8f0ef',
      open: (running || st.state === 'failed') && !!lines,
      closed: ok && !!lines,
      lines,
      aria: 'What the script printed',
    };
  }
  renderVals() {
    const s = this.state,
      v = s.v;
    if (!v) return { cantAsk: false, err: s.err, fl: { pcs: [], stats: [], rows: [], job: {} }, zt: { job: {} }, mon: {}, reload: () => this.load() };
    const app = v.app || '/opt/it-factory',
      fv = v.flows,
      zv = v.ztf,
      f = s.f || this.base(),
      up = (o) => this.setState({ f: { ...f, ...o }, fErr: '' }),
      changed = !!s.f && JSON.stringify(s.f) !== JSON.stringify(this.base()),
      st = fv.status,
      names = Object.fromEntries(fv.pcs.flatMap((p) => p.ips.map((ip) => [ip, p.name]))),
      allow = fv.cfg.allow || [],
      ago = (sec) => (sec < 90 ? Math.round(sec) + ' seconds ago' : sec < 5400 ? Math.round(sec / 60) + ' minutes ago' : Math.round(sec / 3600) + ' hours ago'),
      busyNow = !!v.busy || s.busy,
      turnOf = (k, on) => ({
        name: AO_NAME[k],
        showOn: v.can && !on,
        showOff: v.can && on,
        turnOn: () => this.turn(k, 'on'),
        turnOff: () => this.turn(k, 'off'),
        cantTurn: busyNow,
      }),
      pillOf = (k) => {
        const [pill, pillBg, pillFg] = AO_PILL[k];
        return { pill, pillBg, pillFg };
      },
      flState = v.busy === 'flows' ? 'busy' : !fv.on ? 'off' : fv.reporting ? 'on' : 'quiet',
      ztState = v.busy === 'ztf' ? 'busy' : !zv.on ? 'off' : zv.health ? 'on' : 'down',
      transport = [fv.cfg.tcp && 'TCP', fv.cfg.udp && 'UDP'].filter(Boolean).join(' and ') || 'none',
      refusedNow = Object.entries((st && st.refused) || {}).filter(([ip]) => !allow.includes(ip)), // allowed since: gone at once
      rows = [...new Set([...allow, ...Object.keys((st && st.senders) || {})])].map((ip) => {
        const x = ((st && st.senders) || {})[ip];
        return {
          name: names[ip] || 'Another address',
          ip,
          last: x ? agoText(x.last) : st ? 'Nothing received' : '–',
          hint: !x && st ? 'Set its syslog server: the steps are below.' : '',
          n: x ? aoNum(x.n) : '–',
          bad: x ? aoNum(x.bad) : '–',
        };
      });
    return {
      cantAsk: !v.can,
      why: v.why,
      install: 'cd ' + app + '\nsudo bash scripts/install-updater.sh',
      err: s.err,
      reload: () => this.load(),
      fl: {
        ...pillOf(flState),
        ...turnOf('flows', fv.on),
        job: this.job('flows'),
        listen: fv.on ? 'The container listens on ' + (fv.address || 'the address of the server') + ', port ' + fv.port + ', TCP and UDP. It takes lines by ' + transport + '.' : '',
        rcv: f.on,
        onRcv: (e) => up({ on: e.target.checked }),
        tcp: f.tcp,
        onTcp: (e) => up({ tcp: e.target.checked }),
        udp: f.udp,
        onUdp: (e) => up({ udp: e.target.checked }),
        // 2.3: Keep in step with Components, the firewall, the refused senders
        keep: !!f.keep,
        onKeep: (e) => up({ keep: e.target.checked }),
        fw: !!f.fw,
        onFw: (e) => up({ fw: e.target.checked }),
        hasRefused: refusedNow.length > 0,
        refused: refusedNow
          .sort((a, b) => b[1].n - a[1].n)
          .slice(0, 30)
          .map(([ip, x]) => ({
            ip,
            name: names[ip] ? names[ip] + ' (Prism Central in Components)' : 'Not in Components',
            n: aoNum(x.n),
            last: agoText(x.last),
            cant: s.busy || !!f.keep,
            aria: 'Allow ' + ip,
            allow: () => {
              const pc = fv.pcs.find((p) => p.ips.includes(ip));
              this.saveFlows(pc ? { ...f, pcs: { ...f.pcs, [pc.id]: true } } : { ...f, others: f.others.concat(ip) });
            },
          })),
        pcs: fv.pcs.map((p) => ({
          name: p.name,
          ips: p.ips.length ? p.ips.join(', ') : 'No address in Components: give it under Other addresses.',
          on: f.keep ? p.ips.length > 0 : !!f.pcs[p.id],
          cant: !p.ips.length || !!f.keep,
          pick: (e) => up({ pcs: { ...f.pcs, [p.id]: e.target.checked } }),
        })),
        noPcs: !fv.pcs.length,
        others: h(Values, {
          id: 'ao-oth',
          one: 'Other address',
          many: 'Other addresses',
          add: 'Add an address',
          list: f.others,
          onList: (l) => up({ others: l }),
          most: 60,
          wrong: (x) => (aoIp(x) ? '' : x + ' is not an address.'),
        }),
        vm: f.vm,
        onVm: (e) => up({ vm: e.target.value.trim() }),
        day: f.day,
        onDay: (e) => up({ day: e.target.value.trim() }),
        size: 'Kept now: ' + aoSize(fv.size || 0) + '. At 10,000 VMs, about 250 MB with 14 and 90 days.',
        err: s.fErr,
        save: () => this.saveFlows(f),
        cantSave: !changed || s.busy,
        changed,
        undo: () => this.setState({ f: null, fErr: '' }),
        report: !st
          ? fv.on
            ? 'The receiver has not reported yet: it does once a minute, once it reads the database.'
            : 'Nothing received yet: turn Flow logs on.'
          : 'Last report ' +
            ago(fv.age) +
            (fv.reporting ? '.' : ': the receiver has stopped reporting. Is the container on?') +
            ' Counted since ' +
            new Date(st.since).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) +
            '.',
        hasStats: !!st,
        stats: st
          ? [
              {
                k: 'Lines a second',
                v: String(st.rate),
                hint: 'Peak ' + st.peak + (st.peakAt ? ' at ' + new Date(st.peakAt).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : ''),
              },
              { k: 'Lines read', v: aoNum(st.lines), hint: 'Each read, counted and forgotten' },
              { k: 'Not understood', v: aoNum(st.bad), hint: 'The last ones are below' },
              { k: 'From other addresses', v: aoNum(st.others), hint: st.lastOther ? 'Last from ' + st.lastOther : 'Dropped and counted' },
              { k: 'Dropped while off', v: aoNum(st.off), hint: 'Receive off, or its transport unticked' },
            ].concat(st.folded ? [{ k: 'Folded', v: aoNum(st.folded), hint: 'Past 100,000 totals in a minute' }] : [])
          : [],
        hasRows: rows.length > 0,
        rows,
        hasSamples: !!(st && st.samples && st.samples.length),
        samples: st && st.samples ? st.samples.join('\n') : '',
        address: fv.address || 'the address of this server',
        port: fv.port,
        transport: fv.cfg.tcp ? 'TCP' : 'UDP',
        hand: 'cd ' + app + '\nsudo bash scripts/setup-flows.sh\n# or, to turn it off:\nsudo bash scripts/setup-flows.sh off',
      },
      zt: {
        ...pillOf(ztState),
        ...turnOf('ztf', zv.on),
        job: this.job('ztf'),
        health: zv.health
          ? 'ZTF answers: ' + (zv.health.ztf || 'version not shown') + '. ' + (zv.health.running ? zv.health.running + ' job' + (zv.health.running > 1 ? 's' : '') + ' running.' : 'No job running.')
          : zv.on
            ? 'ZTF does not answer: ' + zv.why
            : 'Off: clusters deployed with ZTF cannot be deployed or ended.',
        warn: zv.on && !zv.token ? 'The token IT Factory gives ZTF is missing on this server: turn ZTF on again.' : '',
        source: zv.base ? 'Built from ' + zv.base + ', kept in your registry (ZTF_BASE_IMAGE in .env).' : zv.image ? 'Image ' + zv.image + ', built from GitHub.' : '',
        github: !zv.base && !zv.on,
        used: zv.used.length ? 'Clusters deployed with ZTF: ' + zv.used.join(', ') + '.' : 'No cluster that can be booked is deployed with ZTF yet (Administration, Cluster deployment).',
        hand: 'cd ' + app + '\nsudo bash scripts/setup-ztf.sh\n# or, to turn it off:\nsudo bash scripts/setup-ztf.sh off',
      },
      mon: {
        ...pillOf(v.monitoring ? 'on' : 'off'),
        hand: 'cd ' + app + '\nsudo bash scripts/setup-monitoring.sh',
      },
    };
  }
}
class ClusterDeploy extends Base {
  state = { m: null, chk: null, busy: false, f: null, del: '' };
  base() {
    const c = cdDefs().cfg || {};
    return { fvm: c.fvm || '', fc: c.fc || '', fcAcc: c.fcAcc || '', img: c.img || '', reg: !!c.reg };
  }
  blank() {
    return {
      id: '',
      name: '',
      where: '',
      model: '',
      n: 3,
      aos: '',
      ahv: '',
      aosFile: '',
      ahvFile: '',
      meth: 'fnd',
      serial: '',
      subnet: '',
      host0: '',
      cvm0: '',
      ipmi0: '',
      vip: '',
      dsip: '',
      ipmiUser: 'ADMIN',
      ipmiMode: 'same',
      ipmiAcc: '',
      ipmiPer: ['', '', '', ''],
      ipmiNew: ['', '', '', ''],
      ipmiRotate: false,
      adm: 'gen',
      admAcc: '',
      pc: '',
      dns: [],
      ntp: [],
      domain: '',
      err: '',
    };
  }
  fromDef(d) {
    return {
      ...this.blank(),
      ...d,
      subnet: d.subnetId,
      ipmiPer: (d.ipmiPer || []).concat(['', '', '', '']).slice(0, 4),
      ipmiNew: ['', '', '', ''],
      dns: d.dns || [],
      ntp: d.ntp || [],
      err: '',
    };
  }
  async saveDef() {
    const f = this.state.f,
      n = +f.n,
      body = Object.fromEntries(CD_KEYS.map((k) => [k, f[k]]));
    Object.assign(body, { n, dns: f.dns, ntp: f.ntp, ipmiPer: f.ipmiPer.slice(0, n), ipmiNew: f.ipmiNew.slice(0, n).map((x, k) => (f.ipmiPer[k] === 'new' ? x : '')) });
    this.setState({ busy: true });
    try {
      const d = await call(f.id ? 'PUT' : 'POST', '/api/cluster-defs' + (f.id ? '/' + f.id : ''), body);
      if (d.state) set(d.state);
      toast(f.id ? f.name + ' saved' : f.name + ' added: its addresses are held in Network');
      this.setState({ f: null, busy: false });
    } catch (e) {
      this.setState({ busy: false, f: { ...this.state.f, err: e.message } });
    }
  }
  async check() {
    this.setState({ busy: true, chk: null });
    try {
      const r = await call('POST', '/api/deploy-settings/check');
      this.setState({ busy: false, chk: r.lines });
    } catch (e) {
      this.setState({ busy: false, chk: [{ k: 'Check', ok: false, t: e.message }] });
    }
  }
  renderVals() {
    const s = this.state,
      dv = cdDefs(),
      m = s.m || this.base(),
      saved = JSON.stringify(m) === JSON.stringify(this.base()),
      upM = (o) => this.setState({ m: { ...m, ...o }, chk: null }),
      pcs = S.elements.filter((e) => e.kind === 'Prism Central').map((e) => ({ id: e.id, name: e.name })),
      accs = S.accounts.filter((a) => !a.approval).map((a) => ({ id: a.id, name: a.name })),
      used = (k) =>
        dv.defs
          .filter((d) => d.meth === k)
          .map((d) => d.name)
          .join(', ') || 'no cluster yet';
    return {
      pcs,
      accs,
      busy: s.busy,
      m: {
        fvm: m.fvm,
        onFvm: (e) => upM({ fvm: e.target.value.trim() }),
        fc: m.fc,
        onFc: (e) => upM({ fc: e.target.value }),
        pcs,
        fcAcc: m.fcAcc,
        onFcAcc: (e) => upM({ fcAcc: e.target.value }),
        accs,
        img: m.img,
        onImg: (e) => upM({ img: e.target.value.trim() }),
        reg: m.reg,
        onReg: (e) => upM({ reg: e.target.checked }),
        usedFnd: used('fnd'),
        usedFc: used('fc') + (used('ztf') !== 'no cluster yet' ? '; with ZTF: ' + used('ztf') : ''),
        usedZtf: used('ztf'),
        check: () => this.check(),
        cantCheck: !saved || s.busy,
        save: async () => {
          if (await act('PUT', '/api/deploy-settings', m, 'Methods saved')) this.setState({ m: null });
        },
        cantSave: saved || s.busy,
        hasChk: !!s.chk,
        chk: cdLines(s.chk),
      },
      add: () => this.setState({ f: this.blank(), del: '' }),
      hasDefs: dv.defs.length > 0,
      noDefs: !dv.defs.length,
      defs: dv.defs.map((d) => {
        const [st, bg, fg] = CD_ST[d.st] || CD_ST.free,
          b = d.booking ? BK().list.find((x) => x.id === d.booking) : null,
          n = d.nodes,
          z = n[n.length - 1],
          end = (a, k) => a + '–' + z[k].split('.').pop(),
          confirm = s.del === d.id;
        return {
          name: d.name,
          where: d.where || '',
          nodes: d.n + ' × ' + (d.model || 'node') + ', block ' + d.serial,
          vers: 'AOS ' + d.aos + ', AHV ' + d.ahv + ', RF' + d.rf,
          vip: d.vip,
          parts: 'hosts ' + end(n[0].host, 'host') + ' · CVMs ' + end(n[0].cvm, 'cvm') + ' · IPMI ' + end(n[0].ipmi, 'ipmi') + ' · DSIP ' + d.dsip + ' · VLAN ' + (d.vlan || '?'),
          meth: dv.meth[d.meth] || d.meth,
          st,
          stBg: bg,
          stFg: fg,
          who: b ? b.whoName + ', ' + isoText(b.start) + ' to ' + isoText(b.end) : '',
          canEdit: d.st === 'free',
          edit: () => {
            this.setState({ f: this.fromDef(d), del: '' });
            window.scrollTo(0, document.body.scrollHeight);
          },
          canDelete: d.st === 'free' || d.st === 'kept',
          delLabel: confirm ? 'Click again to delete' : 'Delete',
          delAria: (confirm ? 'Confirm: delete ' : 'Delete ') + d.name,
          del: async () => {
            if (!confirm) return this.setState({ del: d.id });
            await act('DELETE', '/api/cluster-defs/' + d.id, undefined, d.name + ' deleted');
            this.setState({ del: '' });
          },
          busy: d.st === 'free' || d.st === 'kept' ? '' : 'Booked: change it once its booking is over',
        };
      }),
      f: s.f ? this.formVals(s.f) : { on: false },
    };
  }
  formVals(f) {
    const up = (o) => this.setState({ f: { ...this.state.f, ...o, err: '' } }),
      val = (k) => (e) => up({ [k]: e.target.value }),
      ip = (k) => (e) => up({ [k]: e.target.value.replace(/[^\d.]/g, '').slice(0, 15) }),
      n = +f.n,
      nm = f.name || 'name',
      rows = [];
    for (let k = 0; k < n; k++) {
      const node = nm + '-' + (k + 1);
      rows.push({
        name: node,
        pos: 'ABCD'[k],
        ipmi: ipPlus(f.ipmi0, k) || '?',
        host: ipPlus(f.host0, k) || '?',
        cvm: ipPlus(f.cvm0, k) || '?',
        acc: f.ipmiPer[k] || '',
        typing: f.ipmiPer[k] === 'new',
        pw: f.ipmiNew[k] || '',
        accAria: 'IPMI account of ' + node,
        pwAria: 'IPMI password of ' + node + ', typed once',
        onAcc: (e) => {
          const p = [...this.state.f.ipmiPer];
          p[k] = e.target.value;
          up({ ipmiPer: p });
        },
        onPw: (e) => {
          const p = [...this.state.f.ipmiNew];
          p[k] = e.target.value;
          up({ ipmiNew: p });
        },
      });
    }
    const subs = S.subnets.filter((x) => x.gw).map((x) => ({ id: x.id, name: x.name + ' · ' + x.cidr + (x.vlan ? ' · VLAN ' + x.vlan : '') })),
      need = [f.name, f.aosFile, f.ahvFile, f.serial, f.subnet, f.host0, f.cvm0, f.ipmi0, f.vip, f.dsip, f.dns, f.ntp].every((x) => String(x || '').trim());
    return {
      on: true,
      title: f.id ? 'Edit ' + f.name : 'Add a cluster that can be booked',
      name: f.name,
      onName: (e) =>
        up({
          name: e.target.value
            .toLowerCase()
            .replace(/[^a-z0-9-]/g, '')
            .slice(0, 40),
        }),
      name1: nm + '-1',
      cvm1: nm + '-1-cvm',
      where: f.where,
      onWhere: val('where'),
      model: f.model,
      onModel: val('model'),
      n: String(n),
      onN: (e) => up({ n: +e.target.value }),
      serial: f.serial,
      onSerial: (e) => up({ serial: e.target.value.replace(/[^A-Za-z0-9_-]/g, '').slice(0, 40) }),
      aos: f.aos,
      onAos: val('aos'),
      aosFile: f.aosFile,
      onAosFile: (e) => up({ aosFile: e.target.value.trim() }),
      ahv: f.ahv,
      onAhv: val('ahv'),
      ahvFile: f.ahvFile,
      onAhvFile: (e) => up({ ahvFile: e.target.value.trim() }),
      meths: ['fnd', 'fc', 'ztf'].map((k) => ({ name: cdDefs().meth[k] || k, hint: CD_HINT[k], on: f.meth === k, pick: () => up({ meth: k }) })),
      subnet: f.subnet,
      onSubnet: val('subnet'),
      subs,
      host0: f.host0,
      onHost0: ip('host0'),
      cvm0: f.cvm0,
      onCvm0: ip('cvm0'),
      ipmi0: f.ipmi0,
      onIpmi0: ip('ipmi0'),
      vip: f.vip,
      onVip: ip('vip'),
      dsip: f.dsip,
      onDsip: ip('dsip'),
      admGen: f.adm === 'gen',
      admAcc: f.adm === 'acc',
      onAdmGen: () => up({ adm: 'gen' }),
      onAdmAcc: () => up({ adm: 'acc' }),
      admAccId: f.admAcc,
      onAdmAccId: val('admAcc'),
      ipmiUser: f.ipmiUser,
      onIpmiUser: val('ipmiUser'),
      same: f.ipmiMode === 'same',
      perNode: f.ipmiMode === 'node',
      onSame: () => up({ ipmiMode: 'same' }),
      onPerNode: () => up({ ipmiMode: 'node' }),
      ipmiAcc: f.ipmiAcc,
      onIpmiAcc: val('ipmiAcc'),
      rotate: f.ipmiRotate,
      onRotate: (e) => up({ ipmiRotate: e.target.checked }),
      rows,
      dns: h(Values, { id: 'cd-dns', one: 'DNS server', many: 'DNS servers', add: 'Add a DNS server', list: f.dns, onList: (l) => up({ dns: l }), most: 3, width: 160, wrong: notIp }),
      ntp: h(Values, {
        id: 'cd-ntp',
        one: 'NTP server',
        many: 'NTP servers',
        add: 'Add an NTP server',
        list: f.ntp,
        onList: (l) => up({ ntp: l }),
        most: 3,
        width: 160,
        wrong: (x) => (isIp(x) || isName(x) ? '' : x + ' is not an address or a name.'),
      }),
      domain: f.domain,
      onDomain: (e) => up({ domain: e.target.value.trim().toLowerCase() }),
      pc: f.pc,
      onPc: val('pc'),
      err: f.err || '',
      cantSave: !need || this.state.busy,
      saveLabel: this.state.busy ? 'Saving' : f.id ? 'Save' : 'Add it',
      save: () => this.saveDef(),
      cancel: () => this.setState({ f: null }),
    };
  }
}

// ---------- Text size and font, for each person: a font (Onest, Atkinson Hyperlegible, the computer's own, fixed-width) and a size.
// Kept with the person (prefs.text), the default of everyone set by an admin (setting text). The size enlarges the whole page, so nothing overlaps.
const TEXT_FONTS = [
  ['onest', 'Onest', "'Onest', 'Segoe UI', sans-serif", 'The font of IT Factory.'],
  [
    'atkinson',
    'Atkinson Hyperlegible',
    "'Atkinson Hyperlegible', 'Segoe UI', sans-serif",
    'Made by the Braille Institute to be easy to read with low vision: letters that look alike are drawn apart.',
  ],
  ['system', 'The font of your computer', "system-ui, 'Segoe UI', Roboto, 'Helvetica Neue', sans-serif", 'Segoe UI on Windows, San Francisco on a Mac.'],
  ['mono', 'JetBrains Mono', "'JetBrains Mono', Consolas, monospace", 'Every letter the same width, as in a terminal.'],
];
const TEXT_SIZES = [90, 100, 112, 125, 150];
const textOf = (o) => {
  const f = TEXT_FONTS.some((x) => x[0] === (o || {}).font) ? o.font : 'onest',
    z = TEXT_SIZES.includes(+(o || {}).size) ? +o.size : 100;
  return { font: f, size: z };
};
let TEXT_TRY = null; // what the Text page shows before it is saved
function applyText() {
  if (typeof document === 'undefined') return;
  const t = textOf(TEXT_TRY || (S.prefs && S.prefs.text) || S.textDef),
    el = document.documentElement,
    f = TEXT_FONTS.find((x) => x[0] === t.font);
  if (t.font === 'onest') {
    delete el.dataset.font;
    el.style.removeProperty('--ufont');
  } else {
    el.dataset.font = t.font;
    el.style.setProperty('--ufont', f[2]);
  }
  const z = t.size === 100 ? '' : String(t.size / 100);
  if (document.body && document.body.style.zoom !== z) document.body.style.zoom = z;
}
class MyText extends Base {
  state = { t: null, busy: false };
  componentWillUnmount() {
    TEXT_TRY = null;
    applyText();
  }
  renderVals() {
    const mine = (S.prefs || {}).text,
      def = textOf(S.textDef),
      now = textOf(mine || S.textDef),
      t = this.state.t || now;
    const pick = (o) => {
      const n = { ...t, ...o };
      TEXT_TRY = n;
      this.setState({ t: n });
      applyText();
    };
    const word = (x) => TEXT_FONTS.find((f) => f[0] === x.font)[1] + ', ' + x.size + ' %';
    const changed = t.font !== now.font || t.size !== now.size;
    return {
      fonts: TEXT_FONTS.map(([id, label, , desc]) => ({
        label: label + (id === def.font ? ' (default)' : ''),
        desc,
        on: t.font === id,
        border: t.font === id ? '2px solid #2346e8' : '1px solid #dce1ee',
        bg: t.font === id ? '#eef1f8' : '#ffffff',
        pick: () => pick({ font: id }),
      })),
      sizes: TEXT_SIZES.map((z) => ({
        label: z + ' %' + (z === def.size ? ' (default)' : ''),
        on: t.size === z,
        border: t.size === z ? '2px solid #2346e8' : '1px solid #dce1ee',
        bg: t.size === z ? '#eef1f8' : '#ffffff',
        pick: () => pick({ size: z }),
      })),
      note: changed
        ? 'Shown on this page, not saved yet. Leaving the page without saving puts back ' + word(now) + '.'
        : mine
          ? 'Saved for you: ' + word(now) + '.'
          : 'You use the default: ' + word(def) + '.',
      cantSave: !changed || this.state.busy,
      canReset: !!mine,
      save: async () => {
        if (readOnly()) return roToast();
        this.setState({ busy: true });
        const r = await act('PUT', '/api/me/prefs', { text: t }, 'Saved: ' + word(t));
        TEXT_TRY = null;
        this.setState({ busy: false, t: r ? null : t });
        applyText();
      },
      reset: async () => {
        const r = await act('PUT', '/api/me/prefs', { text: null }, 'Back to the default: ' + word(def));
        if (r) {
          TEXT_TRY = null;
          this.setState({ t: null });
          applyText();
        }
      },
      isAdmin: S.role === 'Admin',
      defText: word(def),
      cantDef: t.font === def.font && t.size === def.size,
      defLabel: 'Make ' + word(t) + ' the default for everyone',
      setDef: () => act('PUT', '/api/text-default', t, 'Default for everyone: ' + word(t)),
    };
  }
}
class MyCode extends Base {
  state = { codes: null, off: false, busy: false };
  async setup(e) {
    e.preventDefault();
    const d = await act('POST', '/api/code/start');
    if (d) {
      S.codeSetup = d;
      go('Code');
    }
  }
  renderVals() {
    const s = this.state,
      c = S.code || {},
      on = !!c.on,
      rules = { no: 'Not used in ' + S.app + ' at the moment.', choose: 'Each person chooses.', admin: 'Required for admins, your choice for the others.', all: 'Required for everyone.' };
    return {
      on,
      off: !on && c.rule !== 'no' && c.here,
      stText: on ? 'On' : 'Off',
      stBg: on ? '#d8f3e6' : '#eef1f8',
      stFg: on ? '#07452f' : '#101a3a',
      left: c.left + ' of 10',
      rule: c.here ? rules[c.rule] : 'You sign in through a provider: it asks for its own second step.',
      setup: (e) => this.setup(e),
      newCodes: async () => {
        const d = await act('POST', '/api/code/recovery', undefined, 'New recovery codes made. The old ones no longer work.');
        if (d) this.setState({ codes: d.codes });
      },
      canOff: !c.must,
      must: c.must ? 'The admins require it for ' + (c.rule === 'all' ? 'everyone' : 'admins') + ', so it stays on.' : '',
      offLabel: s.off ? 'Click again to turn off' : 'Turn off',
      turnOff: async () => {
        if (!s.off) return this.setState({ off: true });
        if (await act('DELETE', '/api/code', undefined, 'Phone code turned off')) this.setState({ off: false, codes: null });
      },
      codes: s.codes,
      dlCodes: () => recFile(s.codes),
      savedCodes: () => this.setState({ codes: null }),
    };
  }
}

// ---------- logs and monitoring
const FACS = ['local0', 'local1', 'local2', 'local3', 'local4', 'local5', 'local6', 'local7', 'auth', 'authpriv', 'daemon', 'user'];
const FAC_N = { user: 1, daemon: 3, auth: 4, authpriv: 10, local0: 16, local1: 17, local2: 18, local3: 19, local4: 20, local5: 21, local6: 22, local7: 23 };
const PROTOS = [
  ['tls', 'TLS (encrypted)', '6514'],
  ['tcp', 'TCP', '514'],
  ['udp', 'UDP', '514'],
];
const PROTO_HELP = {
  tls: 'Encrypted. The server certificate is checked against the public CAs and the CAs that ' + 'IT Factory trusts (Certificates).',
  tcp: 'Not encrypted. No line is lost when the server is slow.',
  udp: 'Not encrypted, and lines can be lost. Only for an old server that knows nothing else.',
};
const inside = (x) => /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|127\.|localhost$)/i.test(x) || /\.(local|lan|internal|home\.arpa)$/i.test(x);
const okHost = (x) => /^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$/i.test(x) || /^\d{1,3}(\.\d{1,3}){3}$/.test(x);
const isoLocal = (d) => {
  const o = -d.getTimezoneOffset(),
    p = (n, w = 2) => String(Math.abs(n)).padStart(w, '0');
  return (
    d.getFullYear() +
    '-' +
    p(d.getMonth() + 1) +
    '-' +
    p(d.getDate()) +
    'T' +
    p(d.getHours()) +
    ':' +
    p(d.getMinutes()) +
    ':' +
    p(d.getSeconds()) +
    '.' +
    p(d.getMilliseconds(), 3) +
    (o >= 0 ? '+' : '-') +
    p(Math.floor(Math.abs(o) / 60)) +
    ':' +
    p(Math.abs(o) % 60)
  );
};
const agoText = (iso) => {
  if (!iso) return 'Never';
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 6e4);
  return m < 1
    ? 'Just now'
    : m < 60
      ? m + ' minute' + (m > 1 ? 's' : '') + ' ago'
      : m < 1440
        ? Math.round(m / 60) + ' hour' + (Math.round(m / 60) > 1 ? 's' : '') + ' ago'
        : new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
};
const syForm = (y) => ({
  on: !!y.on,
  host: y.host || '',
  port: String(y.port || 6514),
  proto: y.proto || 'tls',
  fac: y.fac || 'local0',
  what: y.what || 'all',
  cc: !!y.cc,
  cert: y.cert || '',
  key: '',
  keyName: y.cc && y.hasKey ? 'kept' : '',
  certName: y.cert ? 'kept' : '',
});
// 2.3: Administration, DNS. Namespaces: a domain, its DNS servers, the subnets whose scans ask them.
// 2.3c: Disaster recovery, for everyone (admins see the plans, the pairs, the requests to answer and the settings)
class Recovery extends Base {
  renderVals() {
    return { drView: h(DrView, { key: 'dr', call, accounts: S.accounts || [], toast, onAnswered: load }) }; // 2.5c: load, for the number in the menu
  }
}
// 2.3c: Check a file (Administration): the checks of what people paste, for any file
class CheckFile extends Base {
  renderVals() {
    return { checkView: h(CheckView, { key: 'ck', call }) };
  }
}
// 2.3c: the break-glass export, on the Maintenance view
class BreakGlass extends Base {
  renderVals() {
    return {
      title: 'Break-glass export',
      subtitle: 'The passwords that rebuild the lab, the master key and the emergency password, in one file locked with a password of its own. It opens without IT Factory, offline.',
      bgView: h(BreakGlassView, { key: 'bg', call, toast, download, onMade: load }), // the menu's count of what changed since the last file
    };
  }
}
// 2.4b: Maintenance, Keys: the master key, the vault key, the key shares, the read-only servers that use them
class Keys extends Base {
  renderVals() {
    return {
      title: 'Keys',
      subtitle: "The keys that open IT Factory's data, who holds the shares, and the read-only servers that use them.",
      keysView: h(KeysView, { key: 'keys', call, toast, go }),
    };
  }
}
// 2.5f: Maintenance, Restore to any minute
class Minute extends Base {
  renderVals() {
    return {
      title: 'Restore to any minute',
      subtitle: 'A full backup each week, the differences each night and every change as it happens, encrypted, in a bucket of Nutanix Objects.',
      minuteView: h(PitrView, { key: 'minute', call, toast, take: (name) => saveFrom('GET', '/api/pitr/file/' + name) }),
    };
  }
}
// 2.3c: the Business view, for the members of a group with the Business right
class Business extends Base {
  renderVals() {
    return { bizView: h(BusinessView, { key: 'biz', call, toast, envs: S.envNames }) };
  }
}
// 2.4a: Security, for everyone (cut for each person by the server: itfactory/security.py)
class Security extends Base {
  renderVals() {
    return { securityView: h(SecurityView, { key: 'security', call, toast, admin: S.role === 'Admin' }) };
  }
}
// 2.3c: Storage, and Backup and replication, for everyone (cut for each person by the server)
class Storage extends Base {
  renderVals() {
    return {
      storageView: h(StorageView, {
        key: 'storage',
        call,
        openVm: (ref) => {
          const [, cl, ...id] = ref.split(':');
          set({ over: { k: 'vm', cl, id: id.join(':') } });
        },
      }),
    };
  }
}
class Backups extends Base {
  renderVals() {
    return {
      backupsView: h(BackupsView, {
        key: 'backups',
        call,
        openVm: (ref) => {
          const [, cl, ...id] = ref.split(':');
          set({ over: { k: 'vm', cl, id: id.join(':') } });
        },
        onMap: (ref) => {
          set({ wmNav: { at: { lv: 'focus', ref }, back: [], fwd: [], ctx: {} }, mapView: 'world' });
          go('DepMap');
        },
      }),
    };
  }
}
// 2.3c: Administration, Places and links (the map of the whole company)
// 2.4c: Administration, Clouds (admins) and My clouds (everyone), as screens 14 and 15 of the sample
class Clouds extends Base {
  renderVals() {
    return { cloudsView: h(CloudsView, { key: 'clouds', call, toast, envNames: S.envNames || [] }) };
  }
}
// 2.5a: Administration, IT operations: the workflows that change Prism Central
class Operations extends Base {
  renderVals() {
    return { itopsView: h(ItopsView, { key: 'itops' + location.hash, call, toast, set, accounts: S.accounts.filter((a) => !a.approval).map((a) => ({ id: a.id, name: a.name })) }) };
  }
}
class MyClouds extends Base {
  renderVals() {
    return { myCloudsView: h(MyCloudsView, { key: 'myclouds', call, toast }) };
  }
}
class Places extends Base {
  renderVals() {
    return {
      placesView: h(PlacesEditor, { key: 'places', data: S.places, elements: S.elements, teams: S.teams, call, act: { done: (d) => d && d.state && set(d.state) }, toast }),
    };
  }
}
// 2.5c: the DNS servers and the domain controllers that came in Environments with a Save (itfactory/envlines.py)
const inEnvs = (added) => ((added || []).length ? '. In Environments: ' + added.join('; ') + '.' : '');
class Dns extends Base {
  state = { d: null, list: [], note: '', busy: false, tests: {}, sure: '' };
  componentDidMount() {
    this.read();
  }
  async read() {
    try {
      const d = await call('GET', '/api/dns');
      this.setState({ d, list: d.namespaces.map((n, k) => ({ ...n, key: 'k' + k })), note: '' });
    } catch (e) {
      toast(e.message);
    }
  }
  renderVals() {
    const st = this.state,
      d = st.d || { subnets: [], server: '' },
      list = st.list;
    const set = (key, o) => this.setState({ list: list.map((n) => (n.key === key ? { ...n, ...o } : n)), note: 'Changes not saved yet' });
    const used = new Set(list.flatMap((n) => n.subnets)),
      byId = Object.fromEntries(d.subnets.map((x) => [x.id, x])),
      free = d.subnets.filter((x) => !used.has(x.id));
    return {
      title: 'DNS',
      subtitle: 'Namespaces: the domain and DNS servers each subnet uses for its scans and for Create in Prism. A new DNS server also comes in Environments.',
      none: !!st.d && !list.length,
      spaces: list.map((n) => {
        const tr = st.tests[n.key];
        return {
          aria: 'Namespace ' + (n.name || 'without a name'),
          idName: 'dn-n-' + n.key,
          idDomain: 'dn-d-' + n.key,
          idServers: 'dn-s-' + n.key,
          idAdd: 'dn-a-' + n.key,
          name: n.name,
          onName: (e) => set(n.key, { name: e.target.value.slice(0, 40) }),
          domain: n.domain,
          onDomain: (e) => set(n.key, { domain: e.target.value.replace(/\s/g, '').toLowerCase().slice(0, 200) }),
          servers: h(Values, {
            id: 'dn-s-' + n.key,
            one: 'DNS server',
            many: 'DNS servers',
            add: 'Add a DNS server',
            list: n.servers,
            onList: (l) => set(n.key, { servers: l }),
            most: 4,
            wrong: notIp,
          }),
          cantTest: st.busy || !n.domain || !n.servers.length,
          testNote: tr ? 'Asked from ' + tr.server + ', ' + tr.at : 'Asks each server for the domain, from this IT Factory server.',
          hasResults: !!(tr && tr.results.length),
          results: tr ? tr.results.map((r) => ({ server: r.server, says: r.says, bg: r.ok ? '#e6f6ee' : '#fde8e6', fg: r.ok ? '#07452f' : '#7a0f15' })) : [],
          test: async () => {
            this.setState({ busy: true });
            try {
              const r = await call('POST', '/api/dns/test', { domain: n.domain, servers: n.servers });
              this.setState((z) => ({ tests: { ...z.tests, [n.key]: { ...r, at: new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) } } }));
            } catch (e) {
              toast(e.message);
            }
            this.setState({ busy: false });
          },
          noSubnets: !n.subnets.length,
          subnets: n.subnets
            .filter((id) => byId[id])
            .map((id) => ({
              name: byId[id].name,
              cidr: byId[id].cidr,
              dropLabel: 'Take ' + byId[id].name + ' out of ' + (n.name || 'this namespace'),
              drop: () => set(n.key, { subnets: n.subnets.filter((x) => x !== id) }),
            })),
          free: free.map((x) => ({ id: x.id, label: x.name + ' · ' + x.cidr })),
          noFree: !free.length,
          onAdd: (e) => e.target.value && set(n.key, { subnets: [...n.subnets, e.target.value] }),
          addAll: () => set(n.key, { subnets: [...n.subnets, ...free.map((x) => x.id)] }),
          removeText: st.sure === n.key ? 'Click again to remove it' : 'Remove this namespace',
          remove: () => {
            if (st.sure !== n.key) return this.setState({ sure: n.key });
            this.setState({ sure: '', list: list.filter((x) => x.key !== n.key), note: 'Changes not saved yet' });
          },
        };
      }),
      full: list.length >= 40,
      add: () => this.setState({ list: [...list, { key: 'n' + Date.now(), id: '', name: '', domain: '', servers: [], subnets: [] }], note: 'Changes not saved yet' }),
      cantSave: st.busy || !st.d,
      note: st.note,
      save: async () => {
        this.setState({ busy: true });
        try {
          const d2 = await call('PUT', '/api/dns', { namespaces: list.map((n) => ({ id: n.id || '', name: n.name, domain: n.domain, servers: n.servers, subnets: n.subnets })) });
          if ((d2.added || []).length) {
            toast('DNS saved' + inEnvs(d2.added));
            load();
          }
          this.setState({
            d: d2,
            list: d2.namespaces.map((n, k) => ({ ...n, key: 'k' + k })),
            note: 'Saved. The next scans of these subnets ask these servers.',
            tests: {},
          });
        } catch (e) {
          this.setState({ note: e.message });
        }
        this.setState({ busy: false });
      },
    };
  }
}

// 2.3: the numbers of Logs and monitoring, Servers and Jobs
const gb = (n) => (n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : Math.round((n || 0) / 1e6) + ' MB');
const num1 = (n) => (n == null ? '–' : n >= 100 ? String(Math.round(n)) : String(Math.round(n * 10) / 10));
function spark(vals) {
  const v = vals.length ? vals : [0],
    top = Math.max(1e-9, ...v);
  return v.map((x, i) => (v.length > 1 ? (i / (v.length - 1)) * 120 : 60).toFixed(1) + ',' + (31 - (x / top) * 29).toFixed(1)).join(' ');
}
function serverView(v) {
  const h = v.hour || [],
    m = v.mem || {},
    disks = Object.entries(v.disks || {}),
    iops = disks.reduce((a, [, d]) => a + d.rio + d.wio, 0),
    mbs = disks.reduce((a, [, d]) => a + d.rmb + d.wmb, 0);
  const chart = (label, now, vals, sub, unit) => ({ label, now, pts: spark(vals), sub, aria: label + ', last hour, now ' + now + (unit ? ' ' + unit : '') });
  return {
    name: v.name,
    state: v.fresh ? 'Reporting, ' + agoText(v.at) : 'Not reporting since ' + agoText(v.at),
    bg: v.fresh ? '#e6f6ee' : '#fde8e6',
    fg: v.fresh ? '#07452f' : '#7a0f15',
    charts: [
      chart(
        'CPU of the host',
        v.cpu == null ? '–' : num1(v.cpu) + ' %',
        h.map((x) => x.cpu),
        v.cpus + ' CPUs, the last hour',
      ),
      chart(
        'Memory used',
        gb(m.used),
        h.map((x) => x.mem),
        gb(m.available) + ' available of ' + gb(m.total),
      ),
      chart(
        'Disk reads and writes',
        num1(iops) + ' a second',
        h.map((x) => x.iops),
        num1(mbs) + ' MB/s, all disks',
      ),
      chart(
        'Database reads and writes',
        num1(v.db && v.db.reads != null ? v.db.reads + v.db.writes : null) + ' a second',
        h.map((x) => x.db),
        'From pg_stat_io',
      ),
    ],
    hasRows: disks.length + (v.containers || []).length > 0,
    rows: [
      ...disks.map(([n, d]) => ({ name: n, kind: 'disk', cpu: '', mem: '', rio: num1(d.rio), wio: num1(d.wio), mb: num1(d.rmb) + ', ' + num1(d.wmb) })),
      ...(v.containers || []).map((c) => ({ name: c.name, kind: 'container', cpu: num1(c.cpu) + ' %', mem: gb(c.mem), rio: num1(c.rio), wio: num1(c.wio), mb: num1(c.rmb) + ', ' + num1(c.wmb) })),
    ],
  };
}
function jobsView(j) {
  const kinds = {};
  const row = (k, what) => (kinds[k] = kinds[k] || { what, queued: 0, running: 0, done: 0, failed: 0, last: '' });
  (j.live || []).forEach((x) => (row(x.kind, x.what)[x.state] = x.n));
  (j.done || []).forEach((x) => (row(x.kind, x.what).done = x.n));
  (j.failed || []).forEach((x) => {
    const r = row(x.kind, x.what);
    r.failed = x.n;
    r.last = x.last ? agoText(x.last.at) + ': ' + x.last.title + (x.last.detail ? '. ' + x.last.detail : '') + (x.last.state === 'lost' ? ' (lost)' : '') : '';
  });
  const rows = Object.values(kinds).map((r) => ({ ...r, badFg: r.failed ? '#7a0f15' : 'inherit', badFw: r.failed ? 700 : 400 }));
  const sum = (k) => rows.reduce((a, r) => a + r[k], 0),
    lost = (j.failed || []).reduce((a, x) => a + x.lost, 0);
  const tile = (label, n, warn) => ({ label, n, bg: warn && n ? '#fde8e6' : '#f8f0ef', fg: warn && n ? '#7a0f15' : '#2a1210' });
  return {
    jobTiles: [
      tile('Running', sum('running')),
      tile('Queued', sum('queued')),
      tile('Done, 24 hours', sum('done')),
      tile('Failed, 24 hours', sum('failed') - lost, true),
      tile('Lost, 24 hours', lost, true),
    ],
    jobRows: rows,
    hasJobRows: rows.length > 0,
    noJobs: rows.length === 0,
  };
}

// 2.3b: First start, the assistant of a new IT Factory (Administration). Each step says what is there already; Prism Central and vCenter have a short form.
class FirstStart extends Base {
  state = {
    d: null,
    busy: false,
    pc: { fqdn: '', ip: '', region: '', env: '', login: '', password: '', add: true },
    vc: { fqdn: '', ip: '', env: '', login: '', password: '', add: true },
    pcNote: '',
    vcNote: '',
    pcLines: [], // 2.5a: what came with the last one added
    vcLines: [],
  };
  componentDidMount() {
    this.read();
  }
  async read() {
    try {
      const d = await call('GET', '/api/first-start');
      S.fsSteps = d.steps; // 2.4f: for the way back from the page a step opens
      this.setState({ d });
    } catch (e) {
      toast(e.message);
    }
  }
  async put(body) {
    const d = await act('PUT', '/api/first-start', body);
    if (d) this.setState({ d });
    load();
  }
  form(k, d) {
    const st = this.state,
      f = st[k],
      pc = k === 'pc',
      up = (o) => this.setState({ [k]: { ...this.state[k], ...o }, [k + 'Note']: '', [k + 'Lines']: [] });
    const v = (name, value, on) => ({ [k + 'Id' + name]: 'fs-' + k + '-' + name.toLowerCase(), [k + name]: value, [k + 'On' + name]: on });
    return {
      ...v('Fqdn', f.fqdn, (e) => up({ fqdn: e.target.value.trim().slice(0, 253) })),
      ...v('Ip', f.ip, (e) => up({ ip: e.target.value.trim().slice(0, 45) })),
      ...v('Region', f.region, (e) => up({ region: e.target.value.slice(0, 60) })),
      ...v('Env', f.env || d.envs[0] || '', (e) => up({ env: e.target.value })),
      ...v('Login', f.login, (e) => up({ login: e.target.value.trim().slice(0, 256) })),
      ...v('Password', f.password, (e) => up({ password: e.target.value.slice(0, 1000) })),
      ...v('Found', f.add, (e) => up({ add: e.target.checked })),
      [k + 'FoundHelp']: pc
        ? 'Its clusters with their nodes and CVMs, the switches they are plugged into, its subnets (every user sees them in Network) and its VPCs. Then what is new, at each reading.'
        : 'Its clusters with their ESXi hosts, the switches they are plugged into, and the subnets whose range it knows (every user sees them in Network). Then what is new, at each reading.',
      [k + 'LoginHint']: pc
        ? 'A read-only account of Prism Central, such as svc-itf-ro@emeagso2026.local.'
        : 'A read-only account of vCenter: the role Read-only, at the top of the inventory, propagated.',
      [k + 'CantAdd']: st.busy || !f.fqdn || !f.login || !f.password,
      [k + 'AddText']: 'Read it, then add it',
      [k + 'Note']: st[k + 'Note'],
      [k + 'Lines']: st[k + 'Lines'],
      [k + 'HasLines']: st[k + 'Lines'].length > 0,
      [k + 'Add']: async () => {
        this.setState({ busy: true, [k + 'Lines']: [], [k + 'Note']: 'Reading ' + f.fqdn + ' with this account' + (f.add ? ', then adding what it finds' : '') + '. It can take a few minutes…' });
        try {
          const r = await call('POST', '/api/first-start/' + (pc ? 'prism' : 'vcenter'), { ...f, env: f.env || d.envs[0] || '' }),
            came = (r.lines || []).filter((x) => /^(Added|To check|Good to know|Not added)/.test(x));
          const said = !r.ok
            ? h('span', null, 'Added, but the reading failed: ' + r.error, certLink(r.error, f.fqdn + (pc ? ':9440' : '')))
            : came.length
              ? 'Added and read. This came with it:'
              : 'Added and read. ' + (r.lines || []).slice(0, 3).join('. ');
          this.setState({ d: r, [k]: { ...f, fqdn: '', ip: '', password: '' }, [k + 'Note']: said, [k + 'Lines']: came });
          load();
        } catch (e) {
          this.setState({ [k + 'Note']: e.message });
        }
        this.setState({ busy: false });
      },
    };
  }
  renderVals() {
    const st = this.state,
      d = st.d || { steps: [], done: 0, total: 0, envs: [], maint: false };
    const LABEL = {
      CertAdmin: 'Open Certificates',
      General: 'Open General settings',
      Dns: 'Open DNS',
      Settings: 'Open Directories',
      Groups: 'Open Groups and rights',
      MaintAdmins: 'Open Maintenance admins',
      Replication: 'Open Replication',
      Monitoring: 'Open Logs and monitoring',
      Addons: 'Open Add-ons',
    };
    return {
      title: 'First start',
      subtitle: 'What a new IT Factory needs, in order. Each step says what is there already: stop when you want, and come back from the menu.',
      progress: d.done + ' of ' + d.total + ' needed steps done',
      progressNote: 'Optional steps are not counted.',
      pct: d.total ? Math.round((100 * d.done) / d.total) : 0,
      finished: !!d.finished,
      hideText: d.hidden ? 'Open it after sign-in again' : 'Hide this assistant',
      hideNote: d.hidden ? 'Hidden: it stays in Administration, First start.' : 'It opens after each sign-in of an admin until it is hidden.',
      toggleHide: () => this.put({ hidden: !d.hidden }),
      steps: d.steps.map((x, i) => {
        const pill = x.done ? ['Done', '#e6f6ee', '#07452f'] : x.skipped ? ['Skipped', '#f1ecea', '#4a3633'] : x.optional ? ['Optional', '#eef2f7', '#1f3a5a'] : ['To do', '#fff1d6', '#6b4500'];
        const locked = !!x.maint && !d.maint;
        return {
          aria: 'Step ' + (i + 1) + ': ' + x.title + ', ' + pill[0].toLowerCase(),
          mark: x.done ? '✓' : String(i + 1),
          dotBg: x.done ? '#1f7a4d' : '#f3e6e4',
          dotFg: x.done ? '#ffffff' : '#2a1210',
          border: x.done ? '#cfe9da' : '#ecd9d7',
          title: x.title,
          why: x.why,
          now: x.now,
          pill: pill[0],
          pillBg: pill[1],
          pillFg: pill[2],
          needMaint: locked,
          hasPage: !!x.page && !locked,
          page: x.page ? '#' + x.page : '', // an address made here is not turned into #Page by compile.mjs
          pageLabel: LABEL[x.page] || 'Open',
          hasPage2: !!x.page2,
          page2: x.page2 ? '#' + x.page2 : '',
          page2Label: LABEL[x.page2] || 'Open',
          isEnv: x.action === 'env',
          cantList: st.busy || x.done,
          listThem: async () => {
            this.setState({ busy: true });
            const r = await act('POST', '/api/first-start/environments', undefined, 'Listed in Environments.');
            if (r) this.setState({ d: r });
            this.setState({ busy: false });
            load();
          },
          canSkip: !x.done && !x.optional,
          skipText: x.skipped ? 'Do it after all' : 'Skip for now',
          skip: () => this.put(x.skipped ? { unskip: x.id } : { skip: x.id }),
          envs: d.envs,
          hasList: !!(x.list && x.list.length),
          list: (x.list || []).map((r) => ({
            name: r.name,
            href: compHref(r.id),
            words:
              r.state === 'ok' && r.at
                ? 'read ' + new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(r.at) ? r.at : r.at + 'Z').toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
                : r.words || 'in Components and Environments',
            bg: r.state === 'ok' ? '#e6f6ee' : r.state === 'bad' ? '#fde8e6' : '#f8f0ef',
            fg: r.state === 'ok' ? '#07452f' : r.state === 'bad' ? '#7a0f15' : '#2a1210',
          })),
          formTitle:
            x.form === 'prism'
              ? x.list && x.list.length
                ? 'Add another Prism Central'
                : 'Add a Prism Central'
              : x.form === 'vcenter'
                ? x.list && x.list.length
                  ? 'Add another vCenter'
                  : 'Add a vCenter'
                : '',
          isPc: x.form === 'prism',
          isVc: x.form === 'vcenter',
          ...(x.form === 'prism' ? this.form('pc', d) : x.form === 'vcenter' ? this.form('vc', d) : {}),
        };
      }),
    };
  }
}
// 2.3b: Deployment and recovery (Maintenance): the servers, the moving address, the servers' key; each action is a request for the updater.
const HA_ROLE = {
  primary: ['Primary: takes changes', '#e6f6ee', '#07452f'],
  replica: ['Streaming replica', '#e8f0fb', '#123a6b'],
  joining: ['Joining', '#f1ecea', '#4a3633'],
  sync: ['Patroni replica, synchronous', '#e8f0fb', '#123a6b'],
  down: ['Not seen now', '#fde8e6', '#7a0f15'],
  app: ['IT Factory, on your PostgreSQL', '#e6f6ee', '#07452f'],
};
const HA_BACK = {
  aside: ['Stepped aside: it waits to come back', '#fff1d6', '#5c3b00'],
  running: ['Back: it steps aside within seconds', '#fff1d6', '#5c3b00'],
  stopped: ['Its IT Factory is stopped', '#fff1d6', '#5c3b00'],
};
const HA_TWO = () => [
  { ip: '', name: 'itf-2', site: '', hk: null, fp: '', trusted: false, readNote: '' },
  { ip: '', name: 'itf-3', site: '', hk: null, fp: '', trusted: false, readNote: '' },
];
// 2.3b: Maintenance, Logs: one zip of the logs of IT Factory and of its servers, made by the logs service of this server
// (scripts/logs.py: secrets masked), downloaded here. The same from the shell when the page does not answer.
const LOG_SINCE = { '1h': 'Last hour', '24h': 'Last 24 hours', '7d': 'Last 7 days' };
class Logs extends Base {
  state = { v: null, since: '24h', which: 'this', note: '', asking: false };
  componentDidMount() {
    this.load();
    this.timer = setInterval(() => this.tick(), 2000);
  }
  componentWillUnmount() {
    this.gone = true;
    clearInterval(this.timer);
  }
  async load() {
    try {
      const v = await call('GET', '/api/logs', undefined, true);
      if (this.gone) return;
      const was = this.state.v && this.state.v.jobs.find((j) => j.state === 'running' || j.state === 'queued');
      const now = was && v.jobs.find((j) => j.id === was.id);
      const note = now && now.state === 'done' ? 'The zip is ready: download it below.' : now && now.state === 'failed' ? '' : this.state.note;
      this.setState({ v, note });
    } catch (e) {
      toast(e.message);
    }
  }
  tick() {
    const v = this.state.v;
    if (v && v.jobs.some((j) => j.state === 'running' || j.state === 'queued')) this.load();
  }
  async make() {
    const s = this.state;
    this.setState({ asking: true, note: '' });
    try {
      const v = await call('POST', '/api/logs', { since: s.since, which: s.which });
      if (!this.gone) this.setState({ v, asking: false, note: 'Asked: about a minute for this server, a few for every server.' });
    } catch (e) {
      if (!this.gone) this.setState({ asking: false, note: e.message });
    }
  }
  renderVals() {
    const s = this.state,
      v = s.v || { ready: true, why: '', here: '', servers: [], jobs: [], app: '/opt/it-factory', keepHours: 24 };
    const many = v.servers.length > 1;
    const live = v.jobs.find((j) => j.state === 'running' || j.state === 'queued');
    const last = live || (v.jobs[0] && v.jobs[0].state === 'failed' ? v.jobs[0] : null);
    const size = (n) => (n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB');
    const which = (j) => (j.which === 'all' ? 'Every server' : j.server === v.here ? 'This server' : j.server);
    const app = v.app || '/opt/it-factory';
    return {
      title: 'Logs',
      subtitle: 'One zip with the logs of IT Factory and of its servers, for troubleshooting. Maintenance admins only.',
      notReady: !!v.why,
      why: v.why,
      periods: Object.keys(LOG_SINCE).map((k) => ({ id: 'lg-' + k, label: LOG_SINCE[k], on: s.since === k, pick: () => this.setState({ since: k, note: '' }) })),
      many,
      whiches: [
        { id: 'lg-this', label: 'This server' + (v.here ? ' (' + v.here + ')' : ''), on: s.which === 'this', pick: () => this.setState({ which: 'this', note: '' }) },
        { id: 'lg-all', label: 'Every server (' + v.servers.length + ')', on: s.which === 'all', pick: () => this.setState({ which: 'all', note: '' }) },
      ],
      make: () => this.make(),
      cantMake: !v.ready || !!live || s.asking,
      note: s.note,
      keepHours: v.keepHours,
      hasRun: !!last,
      runTitle: last ? 'Logs of ' + (last.which === 'all' ? 'every server' : 'this server') + ', ' + (LOG_SINCE[last.since] || '').toLowerCase() : '',
      runState: !last ? '' : live ? 'Being made' : 'Failed',
      runBg: live ? '#e8f0fb' : '#fde8e6',
      runFg: live ? '#123a6b' : '#7a0f15',
      runSteps: ((last && last.steps) || []).map((r, i) => ({
        label: r.label,
        mark: r.state === 'done' ? '✓' : r.state === 'failed' ? '✗' : String(i + 1),
        bg: r.state === 'done' ? '#1f7a4d' : r.state === 'failed' ? '#9b1219' : r.state === 'run' ? '#0f5c56' : '#e3eeec',
        fg: r.state ? '#ffffff' : '#10201f',
        said: r.state === 'done' ? ', done' : r.state === 'run' ? ', running' : r.state === 'failed' ? ', failed' : '',
      })),
      hasLines: !!(last && (last.lines.length || last.error)),
      runLines: last
        ? last.lines
            .concat(last.error && !last.lines.includes(last.error) ? [last.error] : [])
            .slice(-8)
            .join('\n')
        : '',
      noJobs: !v.jobs.length,
      hasJobs: !!v.jobs.length,
      rows: v.jobs.map((j) => {
        const st = j.ready
          ? [size(j.size), '#e6f6ee', '#07452f']
          : j.state === 'running' || j.state === 'queued'
            ? ['Being made', '#e8f0fb', '#123a6b']
            : j.state === 'failed'
              ? ['Failed', '#fde8e6', '#7a0f15']
              : j.elsewhere
                ? ['On ' + j.server, '#f1f7f6', '#10201f']
                : ['Removed', '#f1f7f6', '#4f6563'];
        return {
          when: j.started ? moment_(j.started) : '',
          period: LOG_SINCE[j.since] || j.since,
          servers: which(j),
          by: j.by,
          state: st[0],
          bg: st[1],
          fg: st[2],
          detail:
            j.state === 'failed'
              ? j.error
              : j.ready && j.missed.length
                ? 'Missing: ' + j.missed.join('; ')
                : j.state === 'done' && !j.ready && !j.elsewhere
                  ? 'Zips are kept ' + v.keepHours + ' hours.'
                  : '',
          ready: j.ready,
          take: () => saveFrom('GET', '/api/logs/' + j.id + '/zip'),
          takeLabel: 'Download the logs of ' + (j.started ? moment_(j.started) : ''),
        };
      }),
      cmds: 'cd ' + app + '\nsudo bash scripts/logs.sh',
    };
  }
}

class Deployment extends Base {
  state = {
    v: null,
    dlg: null,
    name: '',
    add: { ip: '', name: 'itf-2', site: '', pw: '' },
    hk: null,
    fp: '',
    trusted: false,
    readNote: '',
    addNote: '',
    rm: '',
    job: null,
    st: null,
    shown: '',
    keyNote: '',
    checkJob: null,
    two: HA_TWO(),
    twoPw: '',
    twoPw2: '',
    twoSame: true,
  };
  componentDidMount() {
    this.load();
    this.timer = setInterval(() => this.tick(), 2000);
  }
  setTwo(i, o) {
    this.setState({ two: this.state.two.map((h, j) => (j === i ? { ...h, ...o } : h)) });
  }
  componentWillUnmount() {
    this.gone = true;
    clearInterval(this.timer);
  }
  async load() {
    try {
      const v = await call('GET', '/api/ha', undefined, true);
      if (this.gone) return;
      const job = v.running ? v.running.id : this.state.job;
      this.setState({ v, job });
      if (job) this.follow(job);
    } catch (e) {
      if (!this.state.v || !this.state.v.running) toast(e.message); // 2.5f: a server stops for the drill, the other one answers soon
    }
  }
  async follow(job) {
    try {
      const st = await call('GET', '/api/ha/jobs/' + job, undefined, true);
      if (!this.gone) this.setState({ st });
    } catch (e) {
      /* gone: the page says it at the next read */
    }
  }
  async tick() {
    const s = this.state;
    if (s.hk) {
      try {
        const st = await call('GET', '/api/ha/jobs/' + s.hk, undefined, true);
        if (st.state === 'done') this.setState({ hk: null, fp: st.fingerprint || '', trusted: false, readNote: st.fingerprint ? '' : 'No host key was read.' });
        else if (st.state === 'failed') this.setState({ hk: null, readNote: st.error || 'It did not answer.' });
      } catch (e) {
        this.setState({ hk: null, readNote: e.message });
      }
    }
    for (const [i, h] of s.two.entries()) {
      if (!h.hk) continue;
      try {
        const st = await call('GET', '/api/ha/jobs/' + h.hk, undefined, true);
        if (st.state === 'done') this.setTwo(i, { hk: null, fp: st.fingerprint || '', trusted: false, readNote: st.fingerprint ? '' : 'No host key was read.' });
        else if (st.state === 'failed') this.setTwo(i, { hk: null, readNote: st.error || 'It did not answer.' });
      } catch (e) {
        this.setTwo(i, { hk: null, readNote: e.message });
      }
    }
    if (s.checkJob) {
      try {
        const st = await call('GET', '/api/ha/jobs/' + s.checkJob, undefined, true);
        if (st.state === 'done' || st.state === 'failed') this.setState({ checkJob: null, keyNote: (st.lines || []).join(' · ') || st.error || 'Checked.' });
      } catch (e) {
        this.setState({ checkJob: null });
      }
    }
    if ((s.v && s.v.running) || (s.st && ['running', 'waiting', 'queued'].includes(s.st.state))) this.load();
  }
  // 2.4b: the host key of a new read-only server, read by the updater, for the person to compare with its console
  async readKey(ip) {
    try {
      const r = await call('POST', '/api/ha/hostkey', { ip });
      for (let i = 0; i < 40; i++) {
        await new Promise((ok) => setTimeout(ok, 1500));
        const st = await call('GET', '/api/ha/jobs/' + r.id, undefined, true);
        if (st.state === 'done') return { fp: st.fingerprint || '', note: st.fingerprint ? '' : 'No host key was read.' };
        if (st.state === 'failed') return { fp: '', note: st.error || 'It did not answer.' };
      }
      return { fp: '', note: 'It did not answer within a minute.' };
    } catch (e) {
      return { fp: '', note: e.message };
    }
  }
  async ask(method, path, body, after) {
    try {
      const r = await call(method, path, body);
      after && after(r);
      return r;
    } catch (e) {
      toast(e.message);
      return null;
    }
  }
  renderVals() {
    const s = this.state,
      v = s.v || { servers: [], scenario: 1, key: null, vip: {}, ready: true, why: '', user: 'sysadmin', running: null };
    const pri = v.servers.find((x) => x.role === 'primary') || { name: v.here || 'this server', ip: '' };
    const sc = v.scenario,
      busy = !!v.running || !v.ready;
    const st = s.st;
    const live = st && ['running', 'waiting', 'queued'].includes(st.state);
    const a = s.add,
      up = (o) => this.setState({ add: { ...this.state.add, ...o }, addNote: '' });
    const scen =
      sc === 1
        ? ['One server: recovery from the last export', '#fff1d6', '#5c3b00']
        : sc === 2
          ? v.servers.some((x) => x.away)
            ? ['Two servers, and only one has the data now', '#fff1d6', '#5c3b00'] // 2.5f
            : ['Two servers: a quick restart on the other', '#e6f6ee', '#07452f']
          : sc === 3
            ? ['Three servers: a site can be lost', '#e6f6ee', '#07452f']
            : [v.servers.length + ' servers on your own PostgreSQL', '#e6f6ee', '#07452f'];
    const lagText = (x) => (x.lag ? (x.lag.bytes ? Math.round(x.lag.bytes / 1024) + ' KB behind' : 'Not behind') : x.role === 'replica' ? 'Not seen now' : '');
    // 2.5f: with two servers, the old primary after a failover: what it says now, then Bring it back
    const old = v.servers.find((x) => x.role === 'down'); // with two servers: nobody follows until it is back
    const roleOf = (x) =>
      x.back && (x.role === 'down' || x.back === 'aside')
        ? HA_BACK[x.back]
        : sc === 3 && x.role === 'replica'
          ? ['Patroni replica', '#e8f0fb', '#123a6b']
          : HA_ROLE[x.role] || [x.role, '#f1ecea', '#4a3633'];
    return {
      title: 'Deployment and recovery',
      subtitle: 'The servers of IT Factory, the address everyone uses, and what happens if one is lost. Maintenance admins only.',
      notReady: !!v.why,
      why: v.why,
      scenText: scen[0],
      scenBg: scen[1],
      scenFg: scen[2],
      vipAddress: (v.vip && v.vip.address) || 'no moving address yet: sudo bash scripts/ha.sh vip ADDRESS',
      nodes: v.servers.map((x) => ({
        name: x.name,
        ip: x.ip || 'this server',
        site: x.site || '',
        role: roleOf(x)[0],
        border: x.role === 'primary' ? '#0f5c56' : x.role !== 'down' ? '#9cc9c3' : x.back === 'aside' ? '#b7791f' : '#9b1219',
        holds: v.holder ? x.name === v.holder : sc === 3 ? x.name === v.here && !!(v.vip && v.vip.here) : x.role === 'primary' && !!(v.vip && v.vip.address), // 2.5f: the one that answers there
      })),
      hasRun: !!st,
      runTitle: v.running
        ? v.running.title
        : st
          ? {
              add: 'Add a server',
              'add-two': 'Add two servers',
              remove: 'Remove a server',
              primary: 'Make it the primary',
              rejoin: 'Bring a server back',
              drill: 'Failover drill',
              'key-install': "Install the servers' key",
              'check-key': "Check the servers' key",
              'to-external': 'Every server on your PostgreSQL',
            }[st.op] || 'The last change'
          : '',
      runState: !st ? '' : live ? 'Running' : st.state === 'done' ? 'Done' : 'Failed',
      runBg: !st ? '' : live ? '#e8f0fb' : st.state === 'done' ? '#e6f6ee' : '#fde8e6',
      runFg: !st ? '' : live ? '#123a6b' : st.state === 'done' ? '#07452f' : '#7a0f15',
      runSteps: ((st && st.steps) || []).map((r, i) => ({
        label: r.label,
        mark: r.state === 'done' ? '✓' : r.state === 'failed' ? '✗' : String(i + 1),
        bg: r.state === 'done' ? '#1f7a4d' : r.state === 'failed' ? '#9b1219' : r.state === 'run' ? '#0f5c56' : '#e3eeec',
        fg: r.state ? '#ffffff' : '#10201f',
        said: r.state === 'done' ? ', done' : r.state === 'run' ? ', running' : r.state === 'failed' ? ', failed' : '',
      })),
      hasLines: !!(st && st.lines && st.lines.length),
      runLines: st && st.lines ? st.lines.slice(-6).join('\n') : '',
      runError: st && st.state === 'failed' ? st.error || 'It stopped.' : '',
      ways: [
        {
          title: '1. A new VM from the last export',
          now: sc === 1,
          border: sc === 1 ? '#0f5c56' : '#d5e4e2',
          text: 'One server. If it is lost: a new VM with this version or a newer one, then rebuild.sh restores the last export from Nutanix Objects.',
          cost: 'Data lost: back to the last export. Back in: about 30 minutes.',
          hasButton: false,
        },
        {
          title: '2. Two servers',
          now: sc === 2,
          border: sc === 2 ? '#0f5c56' : '#d5e4e2',
          text: 'A streaming replica on another site, its add-ons ready, in the moving address as backup. Failover: Make it the primary here, or one command on it.',
          cost: 'Data lost: seconds at most. Back in: about 2 minutes.',
          hasButton: sc === 1,
          button: 'Add one server',
          cant: busy || !v.key || !(v.vip && v.vip.address),
          go: () => this.setState({ dlg: 'add', add: { ip: '', name: 'itf-2', site: '', pw: '' }, fp: '', trusted: false, hk: null, readNote: '', addNote: '' }),
          note: sc === 1 && !v.key ? "Make the servers' key first, below." : '',
        },
        {
          title: '3. Three servers',
          now: sc === 3,
          border: sc === 3 ? '#0f5c56' : '#d5e4e2',
          text: 'Three full Docker VMs, PostgreSQL 18 with Patroni and etcd on each, synchronous. A site can be lost: the others go on, the tasks are taken over.',
          cost: 'Data lost: none. Back in: about 30 seconds, by itself.',
          hasButton: sc === 1,
          button: 'Add two servers',
          cant: busy || !v.key || !(v.vip && v.vip.address),
          go: () => this.setState({ dlg: 'two', two: HA_TWO(), twoPw: '', twoPw2: '', twoSame: true }),
          note:
            sc === 1 && !v.key
              ? "Make the servers' key first, below."
              : sc === 2
                ? 'From two servers: remove the replica first (Servers, Remove), then Add two servers. Its VM can be one of the two.'
                : '',
        },
      ],
      dlgAdd: s.dlg === 'add',
      dlgTwo: s.dlg === 'two',
      twoHosts: s.two.map((h, i) => ({
        title: (i === 0 ? 'The second server' : 'The third server') + (h.name ? ': ' + h.name : ''),
        idIp: 'ha2-ip-' + i,
        idName: 'ha2-name-' + i,
        idSite: 'ha2-site-' + i,
        ip: h.ip,
        name: h.name,
        site: h.site,
        onIp: (e) => this.setTwo(i, { ip: e.target.value.trim().slice(0, 15), fp: '', trusted: false }),
        onName: (e) => this.setTwo(i, { name: e.target.value.trim().toLowerCase().slice(0, 32) }),
        onSite: (e) => this.setTwo(i, { site: e.target.value.slice(0, 60) }),
        read: () => this.ask('POST', '/api/ha/hostkey', { ip: h.ip }, (r) => this.setTwo(i, { hk: r.id, fp: '', trusted: false, readNote: 'Connecting to ' + h.ip + '…' })),
        cantRead: !h.ip || !!h.hk || !v.ready,
        readNote: h.readNote,
        hasFp: !!h.fp,
        fp: h.fp,
        fpBg: h.trusted ? '#e6f6ee' : '#fff1d6',
        notTrusted: !h.trusted,
        trusted: h.trusted,
        trust: () => this.setTwo(i, { trusted: true }),
      })),
      twoPw: s.twoPw,
      onTwoPw: (e) => this.setState({ twoPw: e.target.value.slice(0, 1000) }),
      twoSame: s.twoSame,
      onTwoSame: (e) => this.setState({ twoSame: e.target.checked, twoPw2: '' }),
      twoOther: !s.twoSame,
      twoPw2: s.twoPw2,
      onTwoPw2: (e) => this.setState({ twoPw2: e.target.value.slice(0, 1000) }),
      twoName1: s.two[0].name || 'the second server',
      twoName2: s.two[1].name || 'the third server',
      addTwo: () =>
        this.ask('POST', '/api/ha/servers/two', { servers: s.two.map((h) => ({ ip: h.ip, name: h.name, site: h.site, fp: h.fp })), password: s.twoPw, password2: s.twoSame ? '' : s.twoPw2 }, (r) => {
          this.setState({ dlg: null, job: r.id, st: null, twoPw: '', twoPw2: '', v: r });
          toast('Asked: the updater of this server adds ' + s.two[0].name + ' and ' + s.two[1].name + '. Follow it here or in Running tasks.');
        }),
      cantTwo: !s.two.every((h) => h.trusted && h.name) || !s.twoPw || (!s.twoSame && !s.twoPw2) || busy,
      // 2.4b: the asks of the read-only servers, on top; the read-only servers, below the servers
      roAsks: h(ReadonlyAsks, { key: 'ro-asks', ro: v.readonly, call, toast, reload: () => this.load() }),
      roServers: h(ReadonlyServers, { key: 'ro-servers', ro: v.readonly, ha: v, call, toast, reload: () => this.load(), readKey: (ip) => this.readKey(ip), job: !!s.hk }),
      dlgPrimary: s.dlg === 'primary',
      dlgRemove: s.dlg === 'remove',
      dlgName: s.name,
      closeDlg: () => this.setState({ dlg: null, add: { ...this.state.add, pw: '' }, twoPw: '', twoPw2: '' }),
      user: v.user,
      addIp: a.ip,
      onIp: (e) => up({ ip: e.target.value.trim().slice(0, 15) }) || this.setState({ fp: '', trusted: false }),
      addName: a.name,
      onName: (e) => up({ name: e.target.value.trim().toLowerCase().slice(0, 32) }),
      addSite: a.site,
      onSite: (e) => up({ site: e.target.value.slice(0, 60) }),
      addPw: a.pw,
      onPw: (e) => up({ pw: e.target.value.slice(0, 1000) }),
      readKey: () => this.ask('POST', '/api/ha/hostkey', { ip: a.ip }, (r) => this.setState({ hk: r.id, fp: '', trusted: false, readNote: 'Connecting to ' + a.ip + '…' })),
      cantRead: !a.ip || !!s.hk || !v.ready,
      readNote: s.readNote,
      hasFp: !!s.fp,
      fp: s.fp,
      fpBg: s.trusted ? '#e6f6ee' : '#fff1d6',
      fpNotTrusted: !s.trusted,
      fpTrusted: s.trusted,
      trust: () => this.setState({ trusted: true }),
      addIt: () =>
        this.ask('POST', '/api/ha/servers', { ip: a.ip, name: a.name, site: a.site, fp: s.fp, password: a.pw }, (r) => {
          this.setState({ dlg: null, job: r.id, st: null, add: { ...this.state.add, pw: '' }, v: r });
          toast('Asked: the updater of this server adds ' + a.name + '. Follow it here or in Running tasks.');
        }),
      cantAdd: !s.trusted || !a.pw || !a.name || busy,
      addNote: s.addNote,
      dlgBack: s.dlg === 'back',
      cantBack: busy,
      doBack: () => this.ask('POST', '/api/ha/servers/' + s.name + '/rejoin', undefined, (r) => this.setState({ dlg: null, job: r.id, st: null, v: r })),
      doPrimary: () => this.ask('POST', '/api/ha/servers/' + s.name + '/primary', undefined, (r) => this.setState({ dlg: null, job: r.id, st: null, v: r })),
      rmTyped: s.rm,
      onRm: (e) => this.setState({ rm: e.target.value }),
      cantRemove: s.rm.trim() !== s.name || busy,
      doRemove: () => this.ask('POST', '/api/ha/servers/' + s.name + '/remove', { confirm: s.rm.trim() }, (r) => this.setState({ dlg: null, job: r.id, st: null, v: r, rm: '' })),
      rows: v.servers.map((x) => {
        const r = roleOf(x);
        return {
          name: x.name,
          ip: x.ip || '',
          site: x.site || '',
          role: r[0],
          bg: r[1],
          fg: r[2],
          lag: lagText(x),
          busy,
          canPrimary: sc === 3 ? x.role === 'sync' : x.role === 'replica',
          primaryLabel: 'Make ' + x.name + ' the primary',
          primary: () => this.setState({ dlg: 'primary', name: x.name }),
          canBack: sc === 2 && !!x.away,
          backLabel: 'Bring ' + x.name + ' back',
          back: () => this.setState({ dlg: 'back', name: x.name }),
          canRemove: !x.alone && x.role !== 'primary' && !(sc === 4 && x.name === v.here), // 2.5e: also one that did not finish joining
          removeLabel: 'Remove ' + x.name,
          remove: () => this.setState({ dlg: 'remove', name: x.name, rm: '' }),
        };
      }),
      hasKey: !!v.key,
      keyState: v.newKey ? 'A new key is being installed' : v.key ? 'Made' : 'Not made yet',
      keyBg: v.key && !v.newKey ? '#e6f6ee' : '#fff1d6',
      keyFg: v.key && !v.newKey ? '#07452f' : '#5c3b00',
      keyFp: v.key ? v.key.fp : '',
      keyMade: v.key
        ? (v.key.at ? new Date(v.key.at).toLocaleString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '') + (v.key.by ? ', by ' + v.key.by : '')
        : '',
      keyPub: v.key ? v.key.pub : '',
      makeKeyText: v.key ? 'Make a new key' : "Make the servers' key",
      cantKey: busy || v.newKey,
      makeKey: () =>
        this.ask('POST', '/api/ha/key', undefined, (r) =>
          this.setState({
            job: r.id,
            st: null,
            v: r,
            keyNote: v.key ? 'A new key is made: it goes on every server, is checked there, then the old one is removed.' : 'Made: the updater puts it on this server, root only.',
          }),
        ),
      cantCheck: !!s.checkJob || !v.ready,
      checkKey: () => this.ask('POST', '/api/ha/check-key', undefined, (r) => this.setState({ checkJob: r.id, keyNote: 'Checking each server…' })),
      showText: s.shown ? 'Hide the private key' : 'Show the private key',
      showKey: () => (s.shown ? this.setState({ shown: '' }) : this.ask('POST', '/api/ha/key/show', undefined, (r) => this.setState({ shown: r.private }))),
      shown: s.shown,
      keyNote: s.keyNote,
      lostTitle: 'If ' + pri.name + ' is lost today',
      lostText:
        sc === 1
          ? 'Make a VM like it (Rocky Linux 10, 4 vCPU, 16 GB, a second disk for /data) with the same address' + (pri.ip ? ' ' + pri.ip : '') + ', then on it:'
          : sc === 2 && old
            ? 'No other server follows now: bring ' +
              old.name +
              ' back first. If ' +
              pri.name +
              ' is lost before that, give the work back to ' +
              old.name +
              ', with its own data, the one of before the failover. On it:'
            : sc === 2
              ? 'Make the other server the primary: here (Make it the primary), or on it:'
              : sc === 3
                ? 'Nothing to do: Patroni promotes the next one within 30 seconds, Keepalived moves the address, and the tasks of the lost server are taken over. Then remove it here, and add one on another site.'
                : 'Nothing to do here: IT Factory goes on on the other servers, Keepalived moves the address, and the tasks of the lost server are taken over. Your PostgreSQL has its own protection (its replicas, its backups). Then remove the lost server here.',
      lostCmd:
        sc === 1
          ? 'sudo dnf -y install git\nsudo git clone ' + (v.origin || 'git@gitlab.myhomelab.local:jerem/it-factory.git') + ' /opt/it-factory\ncd /opt/it-factory\nsudo bash scripts/rebuild.sh'
          : sc === 2 && old
            ? 'cd /opt/it-factory\nsudo docker compose exec app python -m itfactory take-work'
            : sc === 2
              ? 'cd /opt/it-factory\nsudo bash scripts/standby.sh failover'
              : '',
      lostAfter:
        sc === 1
          ? 'rebuild.sh installs Docker on the second disk if it is not there, asks for the master key, the bucket in Objects and the export password, restores the last export and takes the moving address. Then turn the add-ons back on in Maintenance, Add-ons.'
          : sc === 2 && old
            ? 'Only when ' + pri.name + ' is lost for good: what was changed there since the failover is not on ' + old.name + '.'
            : sc === 2
              ? 'It checks first that its IT Factory can open the database (the same version), then promotes it; the moving address follows.'
              : '',
      drillView: h(DrillCard, {
        key: 'drill',
        v,
        busy,
        start: (confirm, after) =>
          this.ask('POST', '/api/ha/drill', { confirm }, (r) => {
            this.setState({ v: r, job: r.id, st: null });
            after();
          }),
      }),
    };
  }
}
class Monitoring extends Base {
  state = { d: null, period: 'day', sy: null, test: null, note: '', show: '', sure: '', busy: false, sv: null };
  componentDidMount() {
    this.read();
    this.readServers();
    this.timer = setInterval(() => this.readServers(), 30000);
  }
  async readServers() {
    try {
      const sv = await call('GET', '/api/monitor/servers', undefined, true);
      if (!this.gone) this.setState({ sv });
    } catch {
      /* the next look tries again */
    }
  }
  async read(period = this.state.period) {
    try {
      const d = await call('GET', '/api/monitor?period=' + period);
      if (!this.gone) this.setState((z) => ({ d, period, sy: z.sy && z.note === 'Changes not saved yet' ? z.sy : syForm(d.syslog) }));
    } catch (e) {
      toast(e.message);
    }
  }
  componentWillUnmount() {
    this.gone = true;
    clearInterval(this.timer);
  }
  body() {
    const y = this.state.sy;
    return { on: y.on, host: y.host.trim().toLowerCase(), port: +y.port || 0, proto: y.proto, fac: y.fac, what: y.what, cc: y.cc && y.proto === 'tls', cert: y.cc ? y.cert : '', key: y.key };
  }
  renderVals() {
    const s = this.state,
      d = s.d,
      y = s.sy || syForm({}),
      host = S.web.host || location.hostname,
      up = (o) => this.setState({ sy: { ...y, ...o }, test: null, note: 'Changes not saved yet' });
    const proto = PROTOS.find((p) => p[0] === y.proto),
      port = +y.port,
      hn = y.host.trim().toLowerCase(),
      day = s.period === 'day';
    const syErr = !y.on
      ? ''
      : hn && !okHost(hn)
        ? 'Enter a server name or address, such as siem.example.com.'
        : !/^\d+$/.test(y.port) || port < 1 || port > 65535
          ? 'Use a port from 1 to 65535.'
          : y.proto === 'tls' && y.cc && (!y.cert || (!y.key && y.keyName !== 'kept'))
            ? 'Add the client certificate and its key.'
            : '';
    const si = d ? d.signins : { bars: [], people: [], paused: [], ok: 0, refused: 0, now: 0, emergency: 0 },
      top = Math.max(1, ...si.bars.map((b) => b.ok + b.no));
    const when = (b) => {
      const t = new Date(b.at);
      return day ? String(t.getHours()).padStart(2, '0') + ':00' : t.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
    };
    const label = (b) => when(b) + ': ' + b.ok + ' signed in, ' + b.no + ' refused';
    const st = d && d.syslog.status,
      saved = d && JSON.stringify(syForm(d.syslog)) === JSON.stringify({ ...y, key: '' }) && !y.key;
    const tile = (label, n, bg, fg) => ({ label, n, bg, fg });
    return {
      ...(() => {
        const sv = s.sv || { servers: [], db: {}, jobs: {} },
          db = sv.db || {};
        return {
          svNote: s.sv ? 'Read again every 30 seconds' : 'Reading…',
          svNone: !!s.sv && !sv.servers.length,
          servers: sv.servers.map(serverView),
          hasDb: db.conns != null,
          dbIo: db.reads != null ? num1(db.reads) + ' reads and ' + num1(db.writes) + ' writes a second' : '',
          dbConns: db.conns + ' connections',
          dbSize: gb(db.size) + ' on disk',
          ...jobsView(sv.jobs || {}),
        };
      })(),
      title: 'Logs and monitoring',
      subtitle: 'Who signs in, and the activity sent to your syslog server or SIEM and to Prometheus and Grafana.',
      periods: [
        ['day', 'Last 24 hours'],
        ['week', 'Last 7 days'],
      ].map(([k, name]) => ({ name, on: s.period === k, bg: s.period === k ? '#ffffff' : 'transparent', fw: s.period === k ? 700 : 500, pick: () => this.read(k) })),
      tiles: [
        tile('Signed in', si.ok, '#e8edff', '#10237a'),
        tile('Refused', si.refused, si.refused ? '#fde8e6' : '#e6f6ee', si.refused ? '#7a0f15' : '#07452f'),
        tile('Signed in now', si.now, '#e8edff', '#10237a'),
        tile('Paused names', si.paused.length, si.paused.length ? '#fff4d6' : '#e6f6ee', si.paused.length ? '#4a2f00' : '#07452f'),
        tile('Emergency sign-ins', si.emergency, si.emergency ? '#fde8e6' : '#e6f6ee', si.emergency ? '#7a0f15' : '#07452f'),
      ],
      bars: si.bars.map((b) => ({ ok: (b.ok / top) * 100, bad: (b.no / top) * 100, r: b.no ? '0' : '3px 3px 0 0', tip: label(b) })),
      barsLabel: 'Sign-ins ' + (day ? 'per hour, last 24 hours' : 'per day, last 7 days') + '. ' + si.bars.map(label).join('. '),
      axisFrom: si.bars.length ? when(si.bars[0]) : '',
      axisTo: day ? 'Now' : 'Today',
      locked: si.paused.map((p) => p.name + ' must wait ' + p.minutes + ' more minute' + (p.minutes > 1 ? 's' : '') + ', after too many wrong passwords or codes.').join(' '),
      who: si.people.map((x) => ({
        name: x.name,
        login: x.id,
        when: agoText(x.last),
        ip: x.ip || '',
        how: x.way,
        code: x.code === 'provider' ? 'At the provider' : x.code === 'on' ? 'On' : 'Off',
        bad: x.refused,
        now: x.sessions ? 'Signed in' + (x.sessions > 1 ? ' (' + x.sessions + ')' : '') : 'No',
        nowBg: x.sessions ? '#d8f3e6' : '#f3f4f7',
        nowFg: x.sessions ? '#07452f' : '#55607f',
        canReset: x.code === 'on',
        resetText: s.sure === x.id ? 'Click again' : 'Reset',
        resetLabel: (s.sure === x.id ? 'Click again to reset the phone code of ' : 'Reset the phone code of ') + x.name,
        reset: async () => {
          if (s.sure !== x.id) return this.setState({ sure: x.id });
          this.setState({ sure: '' });
          if (await act('POST', '/api/code/reset', { person: x.id }, 'Phone code of ' + x.name + ' reset. A new one is set up at the next sign-in, when one is required.')) this.read();
        },
      })),
      // syslog
      syOn: y.on,
      onSyOn: () => up({ on: !y.on }),
      syHost: y.host,
      onSyHost: (e) => up({ host: e.target.value.replace(/\s/g, '').slice(0, 253) }),
      syPort: y.port,
      onSyPort: (e) => up({ port: e.target.value.replace(/\D/g, '').slice(0, 5) }),
      protos: PROTOS.map(([k, name, def]) => ({ id: 'sy-' + k, name, on: y.proto === k, pick: () => up({ proto: k, port: y.port === proto[2] || !y.port ? def : y.port }) })),
      protoHelp: PROTO_HELP[y.proto],
      isTls: y.proto === 'tls',
      plainOut:
        y.proto !== 'tls' && hn && okHost(hn) && !inside(hn)
          ? hn + ' looks outside your network. With ' + y.proto.toUpperCase() + ', the activity would cross it in clear text, names and addresses included: choose TLS.'
          : '',
      syCc: y.cc,
      onSyCc: () => up({ cc: !y.cc }),
      onSyCert: async (e) => {
        const f = e.target.files[0];
        up({ cert: f ? (await f.text()).slice(0, 20000) : '', certName: f ? f.name : '' });
      },
      onSyKey: async (e) => {
        const f = e.target.files[0];
        up({ key: f ? (await f.text()).slice(0, 20000) : '', keyName: f ? f.name : '' });
      },
      facs: FACS,
      syFac: y.fac,
      onSyFac: (e) => up({ fac: e.target.value }),
      syWhat: y.what,
      onSyWhat: (e) => up({ what: e.target.value }),
      syExample:
        '<' +
        (FAC_N[y.fac] * 8 + 5) +
        '>1 ' +
        isoLocal(new Date()) +
        ' ' +
        host +
        ' itfactory - signin [itfactory@32473 who="' +
        (S.me.id || 'someone') +
        '" ip="10.0.10.25" action="Signed in" target="' +
        ((S.dirs[0] || {}).name || 'myhomelab.local') +
        '" detail="' +
        S.role +
        '"] Signed in: ' +
        ((S.dirs[0] || {}).name || 'myhomelab.local') +
        ' by ' +
        (S.me.id || 'someone') +
        ' from 10.0.10.25',
      syErr,
      syBad: !!syErr || !hn || s.busy,
      syCant: !!syErr || (y.on && !hn) || saved || s.busy,
      syNote: s.note,
      syOffSave: !y.on && d && d.syslog.on,
      sySave: async () => {
        this.setState({ busy: true });
        const r = await act('PUT', '/api/syslog', this.body(), y.on ? 'Syslog on: ' + hn + ':' + y.port : 'Syslog off');
        this.setState({ busy: false, note: r ? 'Saved' : s.note });
        if (r) {
          this.setState({ sy: null, note: 'Saved' });
          this.read();
        }
      },
      syTry: async () => {
        this.setState({ busy: true, test: null });
        try {
          const r = await call('POST', '/api/syslog/test', this.body());
          this.setState({ busy: false, test: { t: r.message, bg: r.ok ? '#d8f3e6' : '#fde8e6', fg: r.ok ? '#07452f' : '#7a0f15' } });
        } catch (e) {
          this.setState({ busy: false, test: { t: e.message, bg: '#fde8e6', fg: '#7a0f15' } });
        }
      },
      syTest: s.test && s.test.t,
      syTestBg: s.test && s.test.bg,
      syTestFg: s.test && s.test.fg,
      syStatus:
        d && d.syslog.on && saved && st
          ? 'Sent since ' +
            S.app +
            ' started: ' +
            st.sent.toLocaleString('en-GB') +
            ' line' +
            (st.sent === 1 ? '' : 's') +
            '. Waiting: ' +
            st.waiting +
            '. Dropped: ' +
            st.dropped +
            '.' +
            (st.up === false ? ' Last problem: ' + st.problem : st.up ? ' The server answers.' : '')
          : '',
      // prometheus and grafana
      moOn: !!(d && d.monitor.on),
      onMoOn: async () => {
        if (!d) return;
        const on = !d.monitor.on;
        this.setState({ d: { ...d, monitor: { ...d.monitor, on } } });
        await act('PUT', '/api/monitor', { on }, on ? 'Numbers published at /metrics' : 'Numbers no longer published');
        this.read();
      },
      moUrl: d ? d.monitor.url : '',
      moTokenState:
        d && d.monitor.made
          ? 'Made on ' + new Date(d.monitor.made + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }) + '. Only Prometheus should have it.'
          : 'None yet: Prometheus cannot read the numbers until you make one.',
      moShow: !!s.show,
      moToken: s.show,
      moHide: () => this.setState({ show: '' }),
      moCopy: () => copyText(s.show, 'Token'),
      moNewLabel: d && d.monitor.made ? 'Replace the token' : 'Make a token',
      moNew: async () => {
        const r = await act('POST', '/api/monitor/token', undefined, d.monitor.made ? 'New token made. The old one no longer works.' : '');
        if (r) {
          this.setState({ show: r.token });
          this.read();
        }
      },
      dlDash: async () => {
        try {
          const j = await call('GET', '/api/monitor/dashboard.json');
          download('it-factory-grafana-dashboard.json', new Blob([JSON.stringify(j, null, 2)], { type: 'application/json' }));
        } catch (e) {
          toast(e.message);
        }
      },
      dlProm: () => saveFrom('GET', '/api/monitor/prometheus.yml'),
      moWhat: [
        'Sign-ins: worked, refused (wrong password, wrong code, paused, no right), per hour',
        'Who is signed in now, and how many sessions',
        'The last sign-in of each person: when, from which address, and how',
        'Paused names, and every use of the emergency account',
        'Phone codes: the rule, and how many people have one',
        'Syslog: reached or not, lines sent, waiting and dropped',
        'What people do, per hour, and the version of ' + S.app,
      ],
    };
  }
}
// ---------- VPCs and overlay: each VPC or Tier-1 gateway is an address space of its own; Network is the underlay
const VPC_PLAT = { nutanix: 'Nutanix Flow (VPC)', nsx: 'VMware NSX (Tier-1)' };
const vOver = (a, b) => {
  const x = cidrOf(a),
    y = cidrOf(b);
  return !!(x && y && x.lo <= y.hi && y.lo <= x.hi);
};
const vIn = (ip, c) => {
  const x = cidrOf(c);
  return !!(x && isV4(ip) && ip2n(ip) >= x.lo && ip2n(ip) <= x.hi);
};
const vExt = (id) => S.vpc.externals.find((x) => x.id === id) || { name: 'None', cidr: '', vlan: '', nat: true };
const vMode = (v) => (v.mode === 'nonat' ? 'No-NAT, BGP' : 'NAT');
const VPC_SAMPLE = {
  pc: {
    vpcs: [{ name: 'qa-vpc', vpcType: 'REGULAR', externalSubnets: [{ name: 'ext-nat' }], externallyRoutablePrefixes: [] }],
    subnets: [
      { name: 'qa-app', vpcName: 'qa-vpc', ipConfig: [{ ipv4: { ipSubnet: { ip: { value: '10.0.2.0' }, prefixLength: 24 }, defaultGatewayIp: { value: '10.0.2.1' } } }] },
      { name: 'qa-db', vpcName: 'qa-vpc', ipConfig: [{ ipv4: { ipSubnet: { ip: { value: '10.0.3.0' }, prefixLength: 24 }, defaultGatewayIp: { value: '10.0.3.1' } } }] },
    ],
    floatingIps: [{ vpcName: 'qa-vpc', floatingIp: { ipv4: { value: '192.168.50.40' } }, privateIp: '10.0.2.10', vmName: 'qa-web01' }],
  },
  nsx: {
    tier1s: { results: [{ resource_type: 'Tier1', id: 't1-qa', display_name: 't1-qa', tier0_path: '/infra/tier-0s/t0-edge', route_advertisement_types: ['TIER1_CONNECTED'] }] },
    segments: {
      results: [
        { display_name: 'qa-web', connectivity_path: '/infra/tier-1s/t1-qa', subnets: [{ gateway_address: '10.100.50.1/24' }] },
        { display_name: 'qa-api', connectivity_path: '/infra/tier-1s/t1-qa', subnets: [{ gateway_address: '10.100.51.1/24' }] },
      ],
    },
  },
};
// every check, for the whole overlay; each line names the VPC it is about
function vpcChecks() {
  const V = S.vpc,
    u = V.under,
    out = [],
    add = (lvl, t, d, vpc) => out.push({ lvl, t, d, vpcs: [].concat(vpc || []) }),
    mtu = +u.mtu || 0;
  if (mtu < 1600)
    add(
      'bad',
      'Underlay MTU ' + (u.mtu || 'not set'),
      'Geneve and VXLAN add 50 to 100 bytes to each packet: with this MTU, large packets are dropped. Use 9000, or at least 1600, on every switch port and host.',
    );
  else if (mtu < 9000) add('warn', 'Underlay MTU ' + mtu, 'It works. 9000 (jumbo frames) leaves room for the overlay and for storage traffic.');
  else add('ok', 'Underlay MTU ' + mtu, 'Room for the overlay headers.');
  const tep = cidrOf(u.tep),
    nsx = V.list.some((v) => v.plat === 'nsx'),
    need = (+u.hosts || 0) * (nsx ? 2 : 1) + 2;
  if (!tep) add('bad', 'TEP pool', 'Give the range of the TEP (VTEP) addresses, such as 10.50.0.0/24.');
  else if (tep.size - 2 < need)
    add('bad', 'TEP pool ' + u.tep, tep.size - 2 + ' addresses for ' + u.hosts + ' hosts' + (nsx ? ', two TEPs each with NSX' : '') + ': ' + need + ' are needed with the gateway.');
  else add('ok', 'TEP pool ' + u.tep, tep.size - 2 + ' addresses for ' + u.hosts + ' hosts.');
  const excl = (u.excl || '').split(/[\s,;]+/).filter(Boolean),
    all = [];
  V.list.forEach((v) => v.subnets.forEach((n) => all.push({ v, n })));
  for (let i = 0; i < all.length; i++)
    for (let j = i + 1; j < all.length; j++) {
      const a = all[i],
        b = all[j];
      if (a.v === b.v || !vOver(a.n.cidr, b.n.cidr)) continue;
      if (a.v.mode === 'nonat' && b.v.mode === 'nonat')
        add(
          'bad',
          'Same range announced twice',
          a.v.name +
            ' ' +
            a.n.name +
            ' ' +
            a.n.cidr +
            ' and ' +
            b.v.name +
            ' ' +
            b.n.name +
            ' ' +
            b.n.cidr +
            ' are both routed through BGP: the switches cannot know which one to reach. Change one range, or put one VPC behind NAT.',
          [a.v.name, b.v.name],
        );
      else
        add(
          'ok',
          'Same range, behind NAT',
          a.v.name +
            ' and ' +
            b.v.name +
            ' both use ' +
            (a.n.cidr === b.n.cidr ? a.n.cidr : a.n.cidr + ' and ' + b.n.cidr) +
            ': allowed, ' +
            (a.v.mode === 'nat' && b.v.mode === 'nat' ? 'both are' : 'one is') +
            ' behind NAT.',
          a.v.name,
        );
    }
  const under = S.subnets
    .map((x) => ({ name: x.name, cidr: x.cidr }))
    .concat(
      V.externals.map((x) => ({ name: x.name, cidr: x.cidr })),
      tep ? [{ name: 'TEP pool', cidr: u.tep }] : [],
    );
  all
    .filter((a) => a.v.mode === 'nonat')
    .forEach((a) =>
      under
        .filter((x) => vOver(x.cidr, a.n.cidr))
        .forEach((x) =>
          add('bad', 'Overlay on top of the underlay', a.v.name + ' ' + a.n.name + ' ' + a.n.cidr + ' overlaps ' + x.name + ' ' + x.cidr + ' of the physical network, and is routed.', a.v.name),
        ),
    );
  all
    .filter((a) => a.n.stretch)
    .forEach((a) => {
      const kept = excl.some((e) => cidrOf(e) && cidrOf(a.n.cidr) && cidrOf(e).lo <= cidrOf(a.n.cidr).lo && cidrOf(a.n.cidr).hi <= cidrOf(e).hi);
      if (a.v.mode === 'nonat' && !kept)
        add(
          'bad',
          'Stretched subnet announced',
          a.v.name + ' ' + a.n.name + ' ' + a.n.cidr + ' is stretched to the other site, and not in the prefixes kept out of BGP: both sites announce it. Add it in Underlay.',
          a.v.name,
        );
      else add('ok', 'Stretched subnet', a.v.name + ' ' + a.n.name + ' ' + a.n.cidr + (kept ? ' is kept out of BGP.' : ' is behind NAT.'), a.v.name);
    });
  const seen = {};
  V.list.forEach((v) => {
    const x = vExt(v.ext);
    v.fips.forEach((f) => {
      if (!vIn(f.ext, x.cidr)) add('bad', 'Floating IP outside its network', v.name + ': ' + f.ext + ' is not in ' + x.name + ' ' + x.cidr + '.', v.name);
      if (seen[f.ext]) add('bad', 'Floating IP used twice', f.ext + ': ' + seen[f.ext] + ' and ' + v.name + '.', v.name);
      seen[f.ext] = v.name;
      if (!v.subnets.some((n) => vIn(f.int, n.cidr))) add('bad', 'Floating IP to nowhere', v.name + ': ' + f.int + ' is in none of its subnets.', v.name);
    });
    if (v.mode === 'nonat') {
      const b = v.bgp || { gws: [], peers: [] };
      if (!b.gws.length || !b.peers.length)
        add('bad', 'No BGP for a routed VPC', v.name + ' is No-NAT: it needs at least one gateway VM and one peer, or nothing outside reaches its subnets.', v.name);
      else if (b.gws.length < 2) add('warn', 'One BGP gateway', v.name + ' has a single gateway VM: when it stops, the VPC is cut off. Two are usual.', v.name);
      b.gws
        .concat(b.peers)
        .filter((g) => !vIn(g.ip, x.cidr))
        .forEach((g) => add('bad', 'BGP address outside the external network', v.name + ': ' + (g.name || g.ip) + ' ' + g.ip + ' is not in ' + x.name + ' ' + x.cidr + '.', v.name));
      if (b.asn && b.asn === u.asn) add('warn', 'Same AS number', v.name + ' uses AS ' + b.asn + ', like the switches: eBGP needs two different numbers.', v.name);
    }
  });
  return out;
}
// what the server keeps of a VPC
const vpcBody = (v) => ({
  name: v.name,
  plat: v.plat,
  mode: v.mode,
  ext: v.ext || '',
  t0: v.plat === 'nsx' ? v.t0 || '' : '',
  subnets: v.subnets.map((n) => ({ name: n.name.trim(), cidr: n.cidr, gw: n.gw, stretch: !!n.stretch })),
  fips: v.fips.map((f) => ({ ext: f.ext, int: f.int, vm: f.vm || '' })),
  bgp:
    v.mode === 'nonat'
      ? { asn: v.bgp.asn || '', gws: v.bgp.gws.map((g) => ({ name: g.name || '', ip: g.ip })), peers: v.bgp.peers.map((g) => ({ name: g.name || '', ip: g.ip, asn: g.asn || '' })) }
      : { asn: v.bgp.asn || '', gws: [], peers: [] },
});
const VPC_LVL = { bad: ['Problem', '#fde8e6', '#7a0f15'], warn: ['Look at it', '#fff4d6', '#4a2f00'], ok: ['OK', '#e6f6ee', '#07452f'] };
// 2.2: VPCs and overlay, From Prism: the overlay subnets read from each Prism Central, ticked to add
function FromPrism() {
  const [d, setD] = React.useState(null);
  const [off, setOff] = React.useState({});
  const [busy, setBusy] = React.useState(false);
  const [no, setNo] = React.useState([]);
  const load = () => call('GET', '/api/vpcs/prism').then(setD, (e) => setD({ err: e.message, rows: [], read: [] }));
  React.useEffect(() => {
    load();
  }, []);
  const R = { line: '#ecd9d7', grey: '#6b5552', red: '#b3161f', dark: '#9b1219', pale: '#f8f0ef' };
  if (!d) return null;
  // 2.5a: the floating IPs too. One that goes somewhere else now is not ticked: it changes what is here
  const from = d.nsx ? 'From Prism and NSX' : 'From Prism', // 2.5e: the segments of an NSX Manager too
    rows = d.rows
      .map((r) => ({ ...r, line: r.cidr + (r.plat === 'nsx' ? ' · Tier-1 ' : ' · VPC ') + r.vpc + ' · ' + (r.mode === 'nonat' ? 'No-NAT' : 'NAT') + ' · ' + r.pc }))
      .concat((d.fips || []).map((x) => ({ ...x, fip: true, name: x.ext, line: 'floating IP · VPC ' + x.vpc + ' · ' + x.pc }))),
    ticked = (r) => !r.bad && !(r.key in off ? off[r.key] : r.old),
    on = rows.filter(ticked),
    count = (l) => {
      const n = l.filter((r) => !r.fip).length,
        m = l.length - n;
      return [n || !m ? nOf(n, 'overlay subnet', 'overlay subnets') : '', m ? nOf(m, 'floating IP', 'floating IPs') : ''].filter(Boolean).join(' and ');
    },
    when = d.read.length
      ? 'Read from ' + d.read.map((r) => r.pc + ' on ' + new Date(r.at).toLocaleString('en-GB', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })).join(', ')
      : '';
  return h(
    'section',
    { 'aria-labelledby': 'vp-prism', style: { padding: 20, border: '1px solid ' + R.line, borderRadius: 16, display: 'flex', flexDirection: 'column', gap: 12 } },
    h(
      'div',
      { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '4px 14px' } },
      h('h2', { id: 'vp-prism', style: { margin: 0, fontSize: 19, fontWeight: 650 } }, from + (rows.length ? ': ' + count(rows) + ' to add' : ': nothing to add')),
      h(
        'span',
        { style: { fontSize: 14, color: R.grey } },
        d.err || when || 'No Prism Central and no NSX Manager read yet: add one in Components, with a read-only account (a Prism Central in First start too).',
      ),
    ),
    rows.map((r) =>
      h(
        'label',
        { key: r.key, style: { display: 'flex', gap: 10, alignItems: 'flex-start', padding: '10px 12px', borderRadius: 12, background: R.pale } },
        h('input', {
          type: 'checkbox',
          disabled: !!r.bad,
          checked: ticked(r),
          onChange: (e) => setOff({ ...off, [r.key]: !e.target.checked }),
          style: { width: 20, height: 20, margin: '2px 0 0', accentColor: R.red, flex: 'none' },
        }),
        h(
          'span',
          { style: { display: 'flex', flexDirection: 'column', gap: 2 } },
          h(
            'span',
            null,
            h('b', null, r.name),
            ' ',
            h('span', { style: { color: R.grey } }, '· ' + r.line),
            r.bad ? h('b', { style: { marginLeft: 8, color: R.dark } }, 'Refused') : r.warn ? h('b', { style: { marginLeft: 8, color: '#7a4b00' } }, 'To check') : null,
          ),
          h('span', { style: { fontSize: 14, color: r.bad ? R.dark : R.grey } }, r.bad || r.what + (r.warn ? ' ' + r.warn : '')),
        ),
      ),
    ),
    rows.length > 0 &&
      h(
        'div',
        { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 } },
        h(
          'button',
          {
            type: 'button',
            disabled: !on.length || busy,
            onClick: async () => {
              setBusy(true);
              const r = await act('POST', '/api/vpcs/prism/add', { keys: on.map((x) => x.key) });
              setBusy(false);
              if (r && r.added) {
                toast(count(r.added.map(() => ({})).concat((r.fips || []).map(() => ({ fip: true })))) + ' added');
                setNo(r.refused || []);
                setOff({});
                load();
              }
            },
            style: { minHeight: 46, padding: '0 22px', border: 0, borderRadius: 12, background: R.red, color: '#ffffff', fontWeight: 600 },
          },
          'Add ' + count(on),
        ),
        h('span', { style: { fontSize: 14, color: R.grey } }, 'Nothing changes until you add. Nothing is changed in Prism' + (d.nsx ? ' or in NSX.' : '.')),
      ),
    no.length > 0 && h('div', { role: 'alert', style: { color: R.dark, fontSize: 15 } }, 'Not added: ', no.join('; '), '.'),
  );
}
class Vpcs extends Base {
  state = { tab: 'list', d: null, isNew: false, del: false, busy: false, u: null, unNote: '', imSrc: 'nsx', imText: '', imRead: null, imErr: '', x: null, xDel: false };
  edit(v) {
    this.setState({
      tab: 'edit',
      isNew: !v,
      del: false,
      d: JSON.parse(
        JSON.stringify(
          v || {
            id: 'v' + Date.now(),
            name: '',
            plat: 'nutanix',
            mode: 'nat',
            ext: (S.vpc.externals.find((x) => x.nat) || S.vpc.externals[0] || {}).id || '',
            t0: '',
            bgp: { asn: '', gws: [], peers: [] },
            subnets: [{ name: '', cidr: '', gw: '', stretch: false }],
            fips: [],
          },
        ),
      ),
    });
  }
  renderVals() {
    const s = this.state,
      V = S.vpc,
      checks = vpcChecks();
    const tabs = [
      ['list', 'VPCs'],
      ['under', 'Underlay'],
      ['checks', 'Checks'],
      ['import', 'Import'],
    ].map(([k, name]) => {
      const on = s.tab === k || (k === 'list' && s.tab === 'edit'),
        n = k === 'checks' ? checks.filter((c) => c.lvl === 'bad').length : 0;
      return { name: name + (n ? ' (' + n + ')' : ''), on, bg: on ? '#ffffff' : 'transparent', fw: on ? 700 : 500, pick: () => this.setState({ tab: k, d: null }) };
    });
    const sum = (name) => {
      const b = checks.filter((c) => c.vpcs.includes(name) && c.lvl === 'bad').length,
        w = checks.filter((c) => c.vpcs.includes(name) && c.lvl === 'warn').length;
      return b ? [nOf(b, 'problem', 'problems'), '#fde8e6', '#7a0f15'] : w ? ['Look at ' + w, '#fff4d6', '#4a2f00'] : ['OK', '#e6f6ee', '#07452f'];
    };
    const out = {
      title: 'VPCs and overlay',
      subtitle: 'Virtual networks over the physical one: Nutanix Flow Virtual Networking and VMware NSX, down to the switches.',
      tabs,
      tList: s.tab === 'list',
      fromPrism: s.tab === 'list' ? h(FromPrism) : null, // 2.2: overlay subnets read from Prism Central
      tEdit: s.tab === 'edit' && !!s.d,
      tUnder: s.tab === 'under',
      tChecks: s.tab === 'checks',
      tImport: s.tab === 'import',
      addVpc: () => this.edit(null),
      vpcs: V.list.map((v) => {
        const [ck, ckBg, ckFg] = sum(v.name);
        return {
          name: v.name,
          plat: VPC_PLAT[v.plat],
          mode: vMode(v),
          ext: vExt(v.ext).name,
          nets: v.subnets.map((n) => n.cidr).join(', '),
          fips: v.fips.length || 'None',
          ck,
          ckBg,
          ckFg,
          open: () => this.edit(v),
        };
      }),
      checks: checks
        .slice()
        .sort((a, b) => ['bad', 'warn', 'ok'].indexOf(a.lvl) - ['bad', 'warn', 'ok'].indexOf(b.lvl))
        .map((c) => ({ st: VPC_LVL[c.lvl][0], bg: VPC_LVL[c.lvl][1], fg: VPC_LVL[c.lvl][2], t: c.t, d: c.d })),
    };
    if (s.tab === 'edit' && s.d) Object.assign(out, this.editVals());
    if (s.tab === 'under') Object.assign(out, this.underVals(), this.extVals());
    if (s.tab === 'import') Object.assign(out, this.importVals());
    return out;
  }
  editVals() {
    const s = this.state,
      d = s.d,
      V = S.vpc,
      up = (o) => this.setState({ d: { ...d, ...o }, del: false }),
      nonat = d.mode === 'nonat',
      x = vExt(d.ext);
    const setL = (k, i, o) => up({ [k]: d[k].map((r, j) => (j === i ? { ...r, ...o } : r)) }),
      setB = (k, i, o) => up({ bgp: { ...d.bgp, [k]: d.bgp[k].map((r, j) => (j === i ? { ...r, ...o } : r)) } });
    const others = V.list.filter((v) => v.id !== d.id),
      bad = [];
    const nets = d.subnets.map((n, i) => {
      const c = cidrOf(n.cidr),
        lbl = n.name.trim() || 'subnet ' + (i + 1);
      let msg = '',
        red = true;
      if (n.cidr.trim() && (!c || !c.ok)) msg = c ? 'Write the start of the range: ' + c.text + '.' : 'Not a range, such as 10.100.20.0/24 (from /16 to /30).';
      else if (n.gw.trim() && !vIn(n.gw.trim(), n.cidr)) msg = 'The gateway is not in ' + n.cidr + '.';
      else if (c) {
        const mine = d.subnets.find((o, j) => j !== i && vOver(o.cidr, n.cidr)),
          other = others.flatMap((v) => v.subnets.filter((o) => vOver(o.cidr, n.cidr)).map((o) => ({ v, o })))[0];
        const phys = S.subnets.concat(V.externals).find((o) => vOver(o.cidr, n.cidr));
        if (mine) msg = 'Overlaps ' + (mine.name || 'another subnet') + ' of this VPC.';
        else if (other && nonat && other.v.mode === 'nonat') msg = 'Also routed in ' + other.v.name + ' (' + other.o.cidr + '): both would be announced through BGP.';
        else if (phys && nonat) msg = 'Overlaps ' + phys.name + ' ' + phys.cidr + ' of the physical network, and this VPC is routed.';
        else if (other) {
          msg = 'Also used in ' + other.v.name + ': allowed, behind NAT.';
          red = false;
        }
      }
      if (msg && red) bad.push(msg);
      return {
        i: i + 1,
        lbl,
        gl: 'Subnet ' + (i + 1) + (n.name.trim() ? ', ' + n.name.trim() : ''),
        nid: 'vn' + i,
        cid: 'vc' + i,
        gid: 'vg' + i,
        sid: 'vs' + i,
        name: n.name,
        cidr: n.cidr,
        gw: n.gw,
        stretch: !!n.stretch,
        onName: (e) => setL('subnets', i, { name: e.target.value.slice(0, 40) }),
        onCidr: (e) => setL('subnets', i, { cidr: e.target.value.trim() }),
        onGw: (e) => setL('subnets', i, { gw: e.target.value.trim() }),
        onStretch: () => setL('subnets', i, { stretch: !n.stretch }),
        del: () => up({ subnets: d.subnets.filter((_, j) => j !== i) }),
        dl: 'Remove subnet ' + lbl,
        msg,
        msgBg: red ? '#fde8e6' : '#eef1f8',
        msgFg: red ? '#7a0f15' : '#10237a',
      };
    });
    const row = (k, r, i, extra) => {
      const ipBad = r.ip.trim() && !vIn(r.ip.trim(), x.cidr) ? r.ip.trim() + ' is not in ' + x.name + ' ' + x.cidr + '.' : '';
      if (ipBad) bad.push(ipBad);
      return {
        i: i + 1,
        nid: k + 'n' + i,
        iid: k + 'i' + i,
        aid: k + 'a' + i,
        name: r.name || '',
        ip: r.ip,
        asn: r.asn || '',
        msg: ipBad,
        gl: (k === 'g' ? 'Gateway VM ' : 'BGP peer ') + (i + 1),
        onName: (e) => setB(k === 'g' ? 'gws' : 'peers', i, { name: e.target.value.slice(0, 40) }),
        onIp: (e) => setB(k === 'g' ? 'gws' : 'peers', i, { ip: e.target.value.trim() }),
        onAsn: (e) => setB('peers', i, { asn: e.target.value.replace(/\D/g, '').slice(0, 10) }),
        del: () => up({ bgp: { ...d.bgp, [k === 'g' ? 'gws' : 'peers']: d.bgp[k === 'g' ? 'gws' : 'peers'].filter((_, j) => j !== i) } }),
        dl: 'Remove ' + (k === 'g' ? 'gateway VM ' : 'BGP peer ') + (r.name || r.ip || i + 1),
        ...extra,
      };
    };
    const fips = d.fips.map((f, i) => {
      let msg = '';
      if (f.ext.trim() && !vIn(f.ext.trim(), x.cidr)) msg = f.ext + ' is not in ' + x.name + ' ' + x.cidr + '.';
      else if (f.int.trim() && !d.subnets.some((n) => vIn(f.int.trim(), n.cidr))) msg = f.int + ' is in none of the subnets above.';
      else if (f.ext.trim() && others.some((v) => v.fips.some((o) => o.ext === f.ext.trim())))
        msg = f.ext + ' is already a floating IP of ' + others.find((v) => v.fips.some((o) => o.ext === f.ext.trim())).name + '.';
      if (msg) bad.push(msg);
      return {
        i: i + 1,
        eid: 'fe' + i,
        iid: 'fi' + i,
        vid: 'fv' + i,
        gl: 'Floating IP ' + (i + 1),
        ext: f.ext,
        int: f.int,
        vm: f.vm,
        msg,
        onExt: (e) => setL('fips', i, { ext: e.target.value.trim() }),
        onInt: (e) => setL('fips', i, { int: e.target.value.trim() }),
        onVm: (e) => setL('fips', i, { vm: e.target.value.slice(0, 60) }),
        del: () => up({ fips: d.fips.filter((_, j) => j !== i) }),
        dl: 'Remove floating IP ' + (f.ext || i + 1),
      };
    });
    const gws = nonat ? d.bgp.gws.map((g, i) => row('g', g, i)) : [],
      peers = nonat ? d.bgp.peers.map((p, i) => row('p', p, i)) : [];
    const name = d.name.trim(),
      taken = others.some((v) => v.name.toLowerCase() === name.toLowerCase());
    const sws = S.elements.filter((e) => [S.vpc.under.torA, S.vpc.under.torB].includes(e.id)).map((e) => e.name);
    const path = [
      {
        t: nOf(d.subnets.length, 'subnet', 'subnets'),
        s:
          d.subnets
            .map((n) => n.cidr)
            .filter(Boolean)
            .join(', ') || 'None yet',
      },
      { t: name || 'This VPC', s: VPC_PLAT[d.plat] + ', ' + vMode(d) },
    ]
      .concat(
        d.plat === 'nsx' ? [{ t: d.t0 || 'Tier-0', s: 'Tier-0 gateway, on the Edge nodes' }] : [],
        [{ t: x.name, s: x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') }],
        nonat
          ? [{ t: nOf(d.bgp.gws.length, 'BGP gateway', 'BGP gateways'), s: 'AS ' + (d.bgp.asn || '?') + ' to ' + (d.bgp.peers.map((p) => p.name || p.ip).join(', ') || 'no peer') }]
          : [{ t: 'NAT', s: nOf(d.fips.length, 'floating IP', 'floating IPs') }],
        [
          { t: sws.join(' + ') || 'Top-of-rack switches', s: 'AS ' + (S.vpc.under.asn || '?') },
          { t: 'Underlay', s: 'TEP ' + (S.vpc.under.tep || '?') + ', MTU ' + (S.vpc.under.mtu || '?') },
        ],
      )
      .map((p, i, a) => ({ ...p, more: i < a.length - 1, bg: i === 1 ? '#2a1210' : '#f8f0ef', fg: i === 1 ? '#ffffff' : '#2a1210' }));
    const edErr = !name
      ? 'Give it a name.'
      : taken
        ? 'Another VPC already has this name.'
        : !d.subnets.length
          ? 'Add at least one subnet.'
          : d.subnets.some((n) => !n.cidr.trim() || !n.name.trim())
            ? 'Give each subnet a name and a range.'
            : bad[0] || '';
    return {
      edTitle: s.isNew ? 'New VPC' : d.plat === 'nsx' ? 'Tier-1 gateway ' + d.name : 'VPC ' + d.name,
      name: d.name,
      onName: (e) => up({ name: e.target.value.replace(/\s/g, '-').slice(0, 63) }),
      plat: d.plat,
      onPlat: (e) => up({ plat: e.target.value }),
      isNsx: d.plat === 'nsx',
      t0: d.t0 || '',
      onT0: (e) => up({ t0: e.target.value.slice(0, 63) }),
      isNat: !nonat,
      isNoNat: nonat,
      setNat: () => up({ mode: 'nat', ext: (V.externals.find((e) => e.nat) || x).id }),
      setNoNat: () => up({ mode: 'nonat', ext: (V.externals.find((e) => !e.nat) || x).id }),
      ext: d.ext,
      onExt: (e) => up({ ext: e.target.value }),
      exts: V.externals.filter((e) => e.nat === !nonat).map((e) => ({ id: e.id, name: e.name + ', ' + e.cidr + ', VLAN ' + e.vlan })),
      extHelp: nonat ? 'Its subnets are announced to the switches through this network.' : 'Its floating IPs come from this network.',
      noExts: !V.externals.some((e) => e.nat === !nonat),
      noExtsText: 'No ' + (nonat ? 'routed' : 'NAT') + ' external network yet: add one in Underlay first.',
      nets,
      addNet: () => up({ subnets: d.subnets.concat({ name: '', cidr: '', gw: '', stretch: false }) }),
      asn: d.bgp.asn || '',
      onAsn: (e) => up({ bgp: { ...d.bgp, asn: e.target.value.replace(/\D/g, '').slice(0, 10) } }),
      gwHelp:
        d.plat === 'nsx'
          ? 'With NSX, the Tier-0 on the Edge nodes speaks BGP: list its uplink addresses as gateways.'
          : 'The BGP gateway VMs of the VPC, on the external network: two, for when one stops.',
      gws,
      addGw: () => up({ bgp: { ...d.bgp, gws: d.bgp.gws.concat({ name: '', ip: '' }) } }),
      addGwLabel: d.plat === 'nsx' ? 'Add an uplink' : 'Add a gateway VM',
      peers,
      addPeer: () => up({ bgp: { ...d.bgp, peers: d.bgp.peers.concat({ name: '', ip: '', asn: V.under.asn }) } }),
      fips,
      addFip: () => up({ fips: d.fips.concat({ ext: '', int: '', vm: '' }) }),
      path,
      edErr,
      cantSave: !!edErr || s.busy,
      save: async () => {
        this.setState({ busy: true });
        const r = await act(s.isNew ? 'POST' : 'PUT', '/api/vpcs' + (s.isNew ? '' : '/' + d.id), vpcBody({ ...d, name }), (d.plat === 'nsx' ? 'Tier-1 gateway ' : 'VPC ') + name + ' saved');
        this.setState(r ? { tab: 'list', d: null, busy: false } : { busy: false });
      },
      back: () => this.setState({ tab: 'list', d: null }),
      canDel: !s.isNew,
      delLabel: s.del ? 'Click again to delete' : 'Delete',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', '/api/vpcs/' + d.id, undefined, d.name + ' deleted')) this.setState({ tab: 'list', d: null });
      },
    };
  }
  // external networks of the underlay: behind NAT for floating IPs, or routed with BGP
  extVals() {
    const s = this.state,
      V = S.vpc,
      x = s.x,
      up = (o) => this.setState({ x: { ...x, ...o }, xDel: false });
    const c = x && cidrOf(x.cidr),
      other = x && V.externals.find((e) => e.id !== x.id && e.name.toLowerCase() === x.name.trim().toLowerCase());
    const over = x && c && c.ok && V.externals.find((e) => e.id !== x.id && vOver(e.cidr, x.cidr)),
      users = x && x.id ? V.list.filter((v) => v.ext === x.id) : [];
    const clash = users.filter((v) => (v.mode === 'nat') !== x.nat),
      err = !x
        ? ''
        : !x.name.trim()
          ? 'Give it a name.'
          : other
            ? 'Another external network is already called ' + other.name + '.'
            : !x.cidr.trim()
              ? 'Give its range, such as 172.16.100.0/24.'
              : !c || !c.ok
                ? c
                  ? 'Write the start of the range: ' + c.text + '.'
                  : 'Not a range, such as 172.16.100.0/24 (from /16 to /30).'
                : over
                  ? 'Overlaps ' + over.name + ' ' + over.cidr + '.'
                  : x.vlan && (+x.vlan < 1 || +x.vlan > 4094)
                    ? 'A VLAN goes from 1 to 4094.'
                    : clash.length
                      ? clash.map((v) => v.name).join(', ') +
                        ' use' +
                        (clash.length === 1 ? 's' : '') +
                        ' it ' +
                        (x.nat ? 'routed' : 'behind NAT') +
                        ': change ' +
                        (clash.length === 1 ? 'it' : 'them') +
                        ' first.'
                      : '';
    return {
      hasExt: V.externals.length > 0,
      noExt: !V.externals.length,
      extRows: V.externals.map((e) => ({
        name: e.name,
        cidr: e.cidr,
        vlan: e.vlan || 'None',
        kind: e.nat ? 'NAT: floating IPs' : 'No-NAT: routed, BGP',
        used:
          V.list
            .filter((v) => v.ext === e.id)
            .map((v) => v.name)
            .join(', ') || 'None',
        el: 'Edit ' + e.name,
        edit: () => this.setState({ x: { ...e }, xDel: false }),
      })),
      exOpen: !!x,
      exClosed: !x,
      exTitle: x && x.id ? 'Edit ' + (V.externals.find((e) => e.id === x.id) || x).name : 'New external network',
      exName: x ? x.name : '',
      onExName: (e) => up({ name: e.target.value.replace(/\s/g, '-').slice(0, 63) }),
      exCidr: x ? x.cidr : '',
      onExCidr: (e) => up({ cidr: e.target.value.trim() }),
      exVlan: x ? x.vlan : '',
      onExVlan: (e) => up({ vlan: e.target.value.replace(/\D/g, '').slice(0, 4) }),
      exNat: x ? x.nat : true,
      onExNat: () => up({ nat: !x.nat }),
      exErr: err,
      exCant: !!err,
      exAdd: () => this.setState({ x: { id: '', name: '', cidr: '', vlan: '', nat: true }, xDel: false }),
      exClose: () => this.setState({ x: null, xDel: false }),
      exCanDel: !!(x && x.id),
      exDelLabel: s.xDel ? 'Click again to delete' : 'Delete',
      exSave: () => this.saveExt({ name: x.name.trim(), cidr: c.text, vlan: x.vlan, nat: x.nat }),
      exDel: () => {
        if (users.length) return toast('Used by ' + users.map((v) => v.name).join(', ') + '. Change ' + (users.length === 1 ? 'it' : 'them') + ' first.');
        if (!s.xDel) return this.setState({ xDel: true });
        this.delExt();
      },
    };
  }
  async saveExt(e) {
    const x = this.state.x;
    if (await act(x.id ? 'PUT' : 'POST', '/api/vpc-externals' + (x.id ? '/' + x.id : ''), e, 'External network ' + e.name + ' saved')) this.setState({ x: null });
  }
  async delExt() {
    const x = this.state.x;
    if (await act('DELETE', '/api/vpc-externals/' + x.id, undefined, x.name + ' deleted')) this.setState({ x: null, xDel: false });
  }
  underVals() {
    const s = this.state,
      V = S.vpc,
      u = s.u || V.under,
      up = (o) => this.setState({ u: { ...u, ...o }, unNote: 'Changes not saved yet' }),
      num = (k) => (e) => up({ [k]: e.target.value.replace(/\D/g, '').slice(0, 6) });
    const sw = S.elements.filter((e) => /switch/i.test(e.kind)).map((e) => ({ id: e.id, name: e.name }));
    return {
      tep: u.tep,
      onTep: (e) => up({ tep: e.target.value.trim() }),
      mtu: u.mtu,
      onMtu: num('mtu'),
      hosts: u.hosts,
      onHosts: num('hosts'),
      uasn: u.asn,
      onUasn: (e) => up({ asn: e.target.value.replace(/\D/g, '').slice(0, 10) }),
      switches: [{ id: '', name: 'None' }].concat(sw),
      torA: u.torA || '',
      torB: u.torB || '',
      onTorA: (e) => up({ torA: e.target.value }),
      onTorB: (e) => up({ torB: e.target.value }),
      excl: h(Values, {
        id: 'un-excl',
        one: 'Prefix kept out of BGP',
        many: 'Prefixes kept out of BGP',
        add: 'Add a prefix',
        list: split(u.excl || ''),
        onList: (l) => up({ excl: l.join(', ') }),
        most: 30,
        ph: '10.100.10.0/24',
        wrong: (x) => (cidrOf(x) ? '' : x + ' is not a prefix.'),
      }),
      extRows: V.externals.map((x) => ({
        name: x.name,
        cidr: x.cidr,
        vlan: x.vlan,
        kind: x.nat ? 'NAT: floating IPs' : 'No-NAT: routed, BGP',
        used:
          V.list
            .filter((v) => v.ext === x.id)
            .map((v) => v.name)
            .join(', ') || 'None',
      })),
      cantUnder: !s.u || !cidrOf(u.tep) || s.busy,
      unNote: s.unNote,
      saveUnder: async () => {
        this.setState({ busy: true });
        const r = await act('PUT', '/api/underlay', u, 'Underlay saved');
        this.setState(r ? { u: null, unNote: 'Saved', busy: false } : { busy: false });
      },
    };
  }
  importVals() {
    const s = this.state,
      V = S.vpc,
      sample = () => this.setState({ imText: JSON.stringify(VPC_SAMPLE[s.imSrc], null, 2), imRead: null, imErr: '' });
    const read = () => {
      let j;
      try {
        j = JSON.parse(s.imText);
      } catch (e) {
        return this.setState({ imErr: 'This is not JSON: ' + e.message, imRead: null });
      }
      const cid = (ip, len) => ip + '/' + len,
        out = [];
      try {
        if (s.imSrc === 'pc')
          (j.vpcs || []).forEach((v) => {
            const ext = (V.externals.find((x) => (v.externalSubnets || []).some((e) => e.name === x.name)) || V.externals.find((x) => x.nat) || {}).id;
            out.push({
              id: 'v' + Date.now() + out.length,
              name: v.name,
              plat: 'nutanix',
              mode: (v.externallyRoutablePrefixes || []).length ? 'nonat' : 'nat',
              ext,
              t0: '',
              bgp: { asn: '', gws: [], peers: [] },
              subnets: (j.subnets || [])
                .filter((n) => n.vpcName === v.name)
                .map((n) => {
                  const c = n.ipConfig[0].ipv4;
                  return { name: n.name, cidr: cid(c.ipSubnet.ip.value, c.ipSubnet.prefixLength), gw: (c.defaultGatewayIp || {}).value || '', stretch: false };
                }),
              fips: (j.floatingIps || []).filter((f) => f.vpcName === v.name).map((f) => ({ ext: f.floatingIp.ipv4.value, int: f.privateIp, vm: f.vmName || '' })),
            });
          });
        else
          ((j.tier1s || {}).results || []).forEach((t) => {
            const segs = ((j.segments || {}).results || []).filter((g) => g.connectivity_path === '/infra/tier-1s/' + t.id);
            out.push({
              id: 'v' + Date.now() + out.length,
              name: String(t.display_name).replace(/\s+/g, '-'),
              plat: 'nsx',
              mode: 'nonat',
              ext: (V.externals.find((x) => !x.nat) || {}).id,
              t0: (t.tier0_path || '').split('/').pop(),
              bgp: { asn: '', gws: [], peers: [] },
              subnets: segs.map((g) => {
                const [gw, len] = g.subnets[0].gateway_address.split('/'),
                  c = cidrOf(gw + '/' + len);
                return { name: g.display_name, cidr: c ? c.text : '', gw, stretch: false };
              }),
              fips: [],
            });
          });
      } catch (e) {
        return this.setState({ imErr: 'Some fields are missing: is it the answer of ' + (s.imSrc === 'pc' ? 'Prism Central' : 'NSX') + '?', imRead: null });
      }
      this.setState({ imRead: out, imErr: out.length ? '' : 'Nothing to import in it.' });
    };
    const rd = s.imRead || [],
      fresh = rd.filter((v) => !V.list.some((o) => o.name === v.name));
    return {
      imSrc: s.imSrc,
      onImSrc: (e) => this.setState({ imSrc: e.target.value, imRead: null, imErr: '' }),
      imText: s.imText,
      onImText: (e) => this.setState({ imText: e.target.value, imRead: null }),
      imLint: h(LintNote, { key: 'iml', call, kind: 'json', text: s.imText, what: 'The answer' }), // 2.3c: checked as typed
      imHelp:
        s.imSrc === 'pc'
          ? 'GET /api/networking/v4.0/config/vpcs, /subnets and /floating-ips of Prism Central, together.'
          : 'GET /policy/api/v1/infra/tier-1s and /infra/segments of NSX Manager, together.',
      imSample: sample,
      imRead: read,
      imCant: !s.imText.trim(),
      imErr: s.imErr,
      imHas: rd.length > 0,
      imTitle: 'Found ' + nOf(rd.length, 'VPC', 'VPCs') + (rd.length - fresh.length ? ', ' + (rd.length - fresh.length) + ' already here, kept as they are' : ''),
      imList: rd.map(
        (v) =>
          v.name +
          ': ' +
          vMode(v) +
          ', ' +
          v.subnets.map((n) => n.name + ' ' + n.cidr).join(', ') +
          (v.fips.length ? ', ' + nOf(v.fips.length, 'floating IP', 'floating IPs') : '') +
          (V.list.some((o) => o.name === v.name) ? ' (already here)' : ''),
      ),
      imDoLabel: fresh.length ? 'Import ' + nOf(fresh.length, 'VPC', 'VPCs') : 'Nothing new',
      imDo: async () => {
        if (!fresh.length) return;
        const r = await act('POST', '/api/vpcs/import', { vpcs: fresh.map(vpcBody) });
        if (r) {
          this.setState({ imRead: null, imText: '', tab: 'list' });
          toast(nOf(r.added.length, 'VPC', 'VPCs') + ' imported. Check them in Checks.');
        }
      },
    };
  }
}
// ---------- licences: admins only. A product says what its licences attach to; a licence keeps a serial, a file or both.
// The serial number never comes with the page data: Show and Copy ask the server, which writes it in Activity.
const LIC_RULE = { cat: 'Every server of a category', vc: 'A vCenter', vcc: 'Clusters of a vCenter', pc: 'A Prism Central', type: 'Components of a type', none: 'Nothing, kept on its own' };
const LIC_KEEP = { serial: 'Serial number', file: 'Licence file', both: 'Serial number and file' };
const LIC_LVL = { bad: ['#fde8e6', '#7a0f15'], warn: ['#fff4d6', '#4a2f00'], ok: ['#e6f6ee', '#07452f'] };
const LIC = () => S.lic || { products: [], list: [], vcenters: [] };
const licProd = (id) => LIC().products.find((p) => p.id === id) || { id: '', name: 'Choose a product', vendor: '', rule: 'none', keep: 'serial', unit: '' };
const licVc = (id) => LIC().vcenters.find((v) => v.id === id);
const elName = (id) => {
  const e = S.elements.find((x) => x.id === id),
    v = licVc(id);
  return e ? e.name : v ? v.name : 'a deleted component';
};
const ofKind = (k) => S.elements.filter((e) => e.kind === k);
const vcClusters = (vc) => ((licVc(vc) || {}).clusters || []).map((id) => S.elements.find((e) => e.id === id)).filter(Boolean);
// clusters that depend on the Prism Central; if none, the cluster it runs on (a Prism Central of the management cluster)
const pcClusters = (pc) => {
  const p = S.elements.find((e) => e.id === pc),
    ahv = ofKind('AHV cluster'),
    m = ahv.filter((e) => e.deps.some((d) => d.id === pc));
  return m.length ? m : ahv.filter((e) => p && p.deps.some((d) => d.id === e.id));
};
const catServers = (c) => S.servers.filter((x) => (x.cats || []).includes(c));
const hostOf = (x) => x.f.split('.')[0];
const longDay = (iso) => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
const daysTo = (iso) => Math.round((fromIso(iso) - day0()) / DAY);
const ruleText = (p) => (p.rule === 'cat' ? 'Servers in ' + p.cat : p.rule === 'type' ? p.type + ' components' : LIC_RULE[p.rule]);
function licCovers(l) {
  const p = licProd(l.prod);
  if (p.rule === 'cat') {
    const n = catServers(p.cat).length;
    return n ? nOf(n, 'server', 'servers') + ' in ' + p.cat : 'No server in ' + p.cat + ' yet';
  }
  if (p.rule === 'vc') return l.vc ? elName(l.vc) : 'No vCenter chosen';
  if (p.rule === 'vcc') return (l.vc ? elName(l.vc) : 'No vCenter') + ': ' + (l.comps.map(elName).join(', ') || 'no cluster');
  if (p.rule === 'pc') {
    const cl = pcClusters(l.pc).map((e) => e.name);
    return l.pc ? elName(l.pc) + (cl.length ? ', which manages ' + cl.join(', ') : '') : 'No Prism Central chosen';
  }
  if (p.rule === 'type') return l.comps.map(elName).join(', ') || 'Nothing ticked';
  return 'Nothing linked';
}
// all licences in date of a category product together, against the servers in the category
function licOver(p) {
  if (p.rule !== 'cat') return null;
  const ls = LIC().list.filter((l) => l.prod === p.id && (!l.end || daysTo(l.end) >= 0));
  if (!ls.length || ls.some((l) => !l.qty)) return null;
  const bought = ls.reduce((a, l) => a + +l.qty, 0),
    n = catServers(p.cat).length;
  return n > bought ? { n, bought } : null;
}
function licStatus(l) {
  const p = licProd(l.prod),
    d = l.end ? daysTo(l.end) : null,
    o = licOver(p);
  if (d !== null && d < 0) return ['Ended ' + nOf(-d, 'day', 'days') + ' ago', 'bad'];
  if (o) return [o.n + ' servers, ' + o.bought + ' bought', 'bad'];
  if (d !== null && d <= 90) return ['Ends in ' + nOf(d, 'day', 'days'), 'warn'];
  return ['OK', 'ok'];
}
function licNeeds() {
  const L = LIC(),
    out = [],
    P = L.products,
    rule = (l) => licProd(l.prod).rule,
    lic = (r) => L.list.filter((l) => rule(l) === r);
  L.list.forEach((l) => {
    const p = licProd(l.prod),
      [st, lvl] = licStatus(l),
      c = l.contact;
    if (lvl !== 'ok')
      out.push({ t: p.name + ':', d: st.charAt(0).toLowerCase() + st.slice(1) + (c.name || c.email ? '. Renewal: ' + (c.name || c.email) + (c.company ? ', ' + c.company : '') + '.' : '.'), lvl });
  });
  uniq(P.filter((p) => p.rule === 'cat').map((p) => p.cat)).forEach((c) => {
    const xs = catServers(c);
    if (xs.length && !L.list.some((l) => rule(l) === 'cat' && licProd(l.prod).cat === c)) out.push({ t: 'No licence for ' + c + ':', d: xs.map(hostOf).join(', ') + '.', lvl: 'bad' });
  });
  const miss = (r, got, what) => {
    if (P.some((p) => p.rule === r) && got.length) out.push({ t: what + ':', d: got.map((e) => e.name).join(', ') + '.', lvl: 'bad' });
  };
  miss(
    'vc',
    L.vcenters.filter((v) => !lic('vc').some((l) => l.vc === v.id)),
    'vCenter without a licence',
  );
  miss(
    'vcc',
    ofKind('VMware cluster').filter((e) => !lic('vcc').some((l) => l.comps.includes(e.id))),
    'VMware cluster without an ESXi licence',
  );
  miss(
    'pc',
    ofKind('Prism Central').filter((e) => !lic('pc').some((l) => l.pc === e.id)),
    'Prism Central without a licence file',
  );
  P.filter((p) => p.rule === 'type' && p.type).forEach((p) => {
    const gap = ofKind(p.type).filter((e) => !L.list.some((l) => l.prod === p.id && l.comps.includes(e.id)));
    if (gap.length) out.push({ t: 'No ' + p.name + ' licence for:', d: gap.map((e) => e.name).join(', ') + '.', lvl: 'bad' });
  });
  return out.sort((a, b) => (a.lvl === 'bad' ? 0 : 1) - (b.lvl === 'bad' ? 0 : 1));
}
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
// the shared calendar is blue; on an admin page it is red
const redCal = (f) => ({
  ...f,
  weeks: f.weeks.map((w) => ({
    days: w.days.map((c) => ({ ...c, bg: c.bg === '#2346e8' ? '#b3161f' : c.bg, fg: c.fg === '#101a3a' ? '#2a1210' : c.fg === '#8a94b3' ? '#a0827f' : c.fg, bd: c.bd.replace('#2346e8', '#b3161f') })),
  })),
});
// ---------- Cluster booking: one or two AHV clusters, dates, what will be deployed, why. The server decides: booked at once, or waits for an admin.
const BK = () => S.book;
const bkToday = () => isoDay(dayN(0));
const bkCl = (id) => BK().clusters.find((c) => c.id === id) || S.elements.find((e) => e.id === id) || { id, name: 'a deleted cluster' };
const bkActive = (b) => (b.st === 'booked' || b.st === 'wait') && b.end >= bkToday();
const bkCross = (a, b) => a.start <= b.end && b.start <= a.end && a.cl.some((c) => b.cl.includes(c));
const bkClashes = (b) => BK().list.filter((x) => x.id !== b.id && bkActive(x) && bkCross(b, x));
const bkDays = (b) => Math.round((fromIso(b.end) - fromIso(b.start)) / DAY) + 1;
const bkFirst = (b) => (b.whoName || '').split(' ')[0];
const bkTitle = (b) => b.cl.map((c) => bkCl(c).name).join(' and ');
const bkWhen = (b) => isoText(b.start) + ' to ' + isoText(b.end) + ', ' + nOf(bkDays(b), 'day', 'days');
function bkStatus(b) {
  const t = bkToday();
  if (b.st === 'wait') return ['Waiting for an admin', '#fff4d6', '#4a2f00'];
  if (b.st === 'refused') return ['Refused', '#fde8e6', '#7a0f15'];
  if (b.st === 'cancelled') return ['Cancelled', '#eef1f8', '#55607f'];
  const d = b.dep; // 2.2: a cluster to deploy
  if (d) {
    const r = d.run || {};
    if (d.running) return r.what === 'deploy' ? ['Being deployed', '#e3e9ff', '#10237a'] : ['Ending', '#fff4d6', '#4a2f00'];
    if (d.ended) return ['Ended', '#eef1f8', '#55607f'];
    if (d.made) return b.end < t ? ['Over: to end', '#fff4d6', '#4a2f00'] : ['Ready', '#e6f6ee', '#07452f'];
    if (r.what === 'deploy' && r.state === 'failed') return ['Deployment failed', '#fde8e6', '#7a0f15'];
    if (b.end < t) return ['Ended', '#eef1f8', '#55607f'];
    return ['Booked, to deploy', '#e3e9ff', '#10237a'];
  }
  if (b.end < t) return ['Ended', '#eef1f8', '#55607f'];
  if (b.start <= t) return ['In use', '#e6f6ee', '#07452f'];
  return ['Booked', '#e3e9ff', '#10237a'];
}
const bkClashText = (x) =>
  x.cl.map((c) => bkCl(c).name).join(' and ') + ': ' + x.whoName + ', ' + isoText(x.start) + ' to ' + isoText(x.end) + ', ' + x.what + (x.st === 'wait' ? ' (waiting too)' : '');
const bkLog = (l) => dateText(new Date(l[0]).getTime()) + ': ' + l[1];
const bkWaiting = () => (S.role === 'Admin' ? BK().list.filter((b) => b.st === 'wait' && b.who !== me() && b.end >= bkToday()).length : 0);
let bkTimer = null;
class Bookings extends Base {
  state = { tab: 'cal', w: 0, open: null, form: null, reason: '', cDel: false, newOpt: '', cfg: null, busy: false, cal: null, calM: 0, typed: {}, dp: null };
  componentWillUnmount() {
    clearTimeout(this.runT);
  }
  newForm(def) {
    return {
      cl: def ? [def] : [],
      def: def || '',
      start: isoDay(dayN(1)),
      end: isoDay(dayN(5)),
      what: BK().opts[0] || 'Other',
      size: 'whole',
      cpu: '',
      mem: '',
      disk: '',
      net: def ? 'none' : 'vlan',
      netText: '',
      rep: false,
      after: 'clean',
      why: '',
    };
  }
  // 2.2: the run of a cluster to deploy, read again every 3 seconds while it goes on
  async readRun(id, quiet) {
    clearTimeout(this.runT);
    let r;
    try {
      r = await call('GET', '/api/bookings/' + id + '/run');
    } catch (e) {
      return;
    }
    const was = this.state.dp && this.state.dp.id === id && this.state.dp.running;
    if (this.state.open !== id) return;
    this.setState({ dp: { ...(this.state.dp && this.state.dp.id === id ? this.state.dp : {}), id, ...r } });
    if (r.running) this.runT = setTimeout(() => this.readRun(id, true), 3000);
    else if (was || !quiet) {
      await load();
      if (was) toast(r.run.state === 'ok' ? 'Done: ' + (r.run.text || '') : 'Stopped: ' + (r.run.text || ''));
    }
  }
  renderVals() {
    const s = this.state,
      admin = S.role === 'Admin',
      guard = (f) => () => (readOnly() ? roToast() : f());
    const nWait = bkWaiting();
    const tabs = [
      ['cal', 'Calendar'],
      ['mine', 'My bookings'],
    ]
      .concat(cdDefs().defs.length ? [['deploy', 'Clusters to deploy']] : [])
      .concat(
        admin
          ? [
              ['wait', 'To answer' + (nWait ? ' (' + nWait + ')' : '')],
              ['clusters', 'Clusters'],
            ]
          : [],
      )
      .map(([k, name]) => {
        const on = s.tab === k && !s.open && !s.form;
        return { name, on, bg: on ? '#ffffff' : 'transparent', fw: on ? 600 : 500, pick: () => this.setState({ tab: k, open: null, form: null, cfg: null, cal: null, typed: {}, dp: null }) };
      });
    const mineWait = BK().list.filter((b) => b.who === me() && b.st === 'wait' && b.end >= bkToday()).length;
    const out = {
      subtitle: 'Ask for one or two Nutanix clusters for a few days. When nobody else has them, they are yours at once; when the dates cross another booking, an admin answers.',
      tabs,
      add: guard(() => this.setState({ form: this.newForm(''), open: null, cal: null, typed: {} })),
      myNote: mineWait && !s.form && !s.open ? 'You have ' + (mineWait === 1 ? 'a booking' : mineWait + ' bookings') + ' waiting for an admin, because the dates cross another booking.' : '',
      tCal: !s.open && !s.form && s.tab === 'cal',
      tMine: !s.open && !s.form && s.tab === 'mine',
      tWait: admin && !s.open && !s.form && s.tab === 'wait',
      tDeploy: !s.open && !s.form && s.tab === 'deploy',
      tClusters: admin && !s.open && !s.form && s.tab === 'clusters',
      tForm: !!s.form,
      tOne: !!s.open && !s.form,
    };
    if (out.tCal) Object.assign(out, this.calVals());
    const cardOf = (b) => {
      const [st, bg, fg] = bkStatus(b),
        cx = b.st === 'wait' ? bkClashes(b) : [];
      return {
        title: bkTitle(b) + ', ' + b.what,
        sub: b.whoName + ', ' + bkWhen(b),
        st,
        stBg: bg,
        stFg: fg,
        clash: cx.length
          ? 'Crosses ' +
            cx
              .map(
                (x) =>
                  x.whoName +
                  ' on ' +
                  x.cl
                    .filter((c) => b.cl.includes(c))
                    .map((c) => bkCl(c).name)
                    .join(' and '),
              )
              .join('; ')
          : '',
        open: () => this.setState({ open: b.id, reason: '', cDel: false }),
      };
    };
    if (out.tMine) {
      const m = BK()
        .list.filter((b) => b.who === me())
        .sort((a, b) => (a.start < b.start ? 1 : -1));
      Object.assign(out, { mine: m.map(cardOf), noMine: m.length ? '' : 'No booking yet. Book a cluster to start.' });
    }
    if (out.tWait) {
      const w = BK().list.filter((b) => b.st === 'wait' && b.end >= bkToday());
      Object.assign(out, { waits: w.map(cardOf), noWait: w.length ? '' : 'Nothing to answer.' });
    }
    if (out.tClusters) Object.assign(out, this.clusterVals());
    if (out.tDeploy) Object.assign(out, this.deployVals(guard, admin));
    if (out.tForm) Object.assign(out, this.formVals(guard));
    if (out.tOne) Object.assign(out, this.oneVals(guard, admin));
    return out;
  }
  deployVals(guard, admin) {
    const dv = cdDefs();
    const cards = dv.defs.map((d) => {
      const [st, bg, fg] = CD_ST[d.st] || CD_ST.free,
        b = d.booking ? BK().list.find((x) => x.id === d.booking) : null,
        n = d.nodes,
        z = n[n.length - 1],
        open = () => {
          this.setState({ open: b.id, reason: '', cDel: false, dp: null });
          this.readRun(b.id, true);
        };
      return {
        name: d.name,
        st,
        stBg: bg,
        stFg: fg,
        sub: [d.where, d.n + ' nodes' + (d.model ? ' ' + d.model : ''), 'AOS ' + d.aos + ', AHV ' + d.ahv].filter(Boolean).join(' · ') + (admin && d.meth ? ' · ' + dv.meth[d.meth] : ''),
        addr: 'VIP ' + d.vip + ' · DSIP ' + d.dsip + ' · hosts ' + n[0].host + '–' + z.host.split('.').pop() + ' · VLAN ' + (d.vlan || '?'),
        next: b ? (b.who === me() ? 'Your booking: ' : b.whoName + ': ') + isoText(b.start) + ' to ' + isoText(b.end) : '',
        canBook: !d.kept,
        book: guard(() => this.setState({ form: this.newForm(d.id), open: null, cal: null, typed: {} })),
        canOpen: !!b && (admin || b.who === me()),
        open,
        openLabel: admin && d.st === 'booked' ? 'Deploy it' : admin && (d.st === 'ready' || d.st === 'over') ? 'End the booking' : 'Open the booking',
      };
    });
    return {
      defCards: cards,
      deployLead: admin
        ? 'Clusters defined in Administration, Cluster deployment, each deployed by its own method. Open a booking to deploy the cluster, then to end the booking.'
        : 'Clusters with their nodes and addresses ready. Book one: an admin deploys it for you, then you get its address, and its admin password in My secrets. At the end it is re-imaged: keep nothing on it.',
      noDefs: cards.length ? '' : 'No cluster to deploy yet.',
    };
  }
  calVals() {
    const s = this.state,
      lo = dayN(-7 + 7 * s.w),
      hi = lo + 56 * DAY,
      pct = (ms) => (((ms - lo) / (hi - lo)) * 100).toFixed(2) + '%',
      loI = isoDay(lo),
      hiI = isoDay(hi - DAY);
    const ticks = [];
    for (let i = 0; i < 56; i += 7) {
      const ms = lo + i * DAY;
      ticks.push({ left: pct(ms), label: dateText(ms).slice(0, 5), fg: '#55607f', fw: 400 });
    }
    const shown = BK().clusters.filter((c) => c.on || BK().list.some((b) => b.cl.includes(c.id) && b.end >= loI && b.start <= hiI));
    const rows = shown.map((c) => {
      const bs = BK()
          .list.filter((b) => b.cl.includes(c.id) && (b.st === 'booked' || b.st === 'wait') && b.end >= loI && b.start <= hiI)
          .sort((a, b) => (a.start < b.start ? -1 : 1)),
        lanes = [];
      const bars = bs.map((b) => {
        let l = lanes.findIndex((end) => end < b.start);
        if (l < 0) {
          l = lanes.length;
          lanes.push(b.end);
        } else lanes[l] = b.end;
        const a = Math.max(fromIso(b.start), lo),
          z = Math.min(fromIso(b.end) + DAY, hi),
          [st] = bkStatus(b),
          w = b.st === 'wait',
          ended = st === 'Ended';
        return {
          top: 10 + l * 38 + 'px',
          left: pct(a),
          width: (((z - a) / (hi - lo)) * 100).toFixed(2) + '%',
          label: bkFirst(b) + ', ' + b.what,
          al:
            b.whoName +
            ', ' +
            b.what +
            ', ' +
            bkWhen(b) +
            ', ' +
            st.toLowerCase() +
            (b.cl.length > 1
              ? ', with ' +
                b.cl
                  .filter((x) => x !== c.id)
                  .map((x) => bkCl(x).name)
                  .join(' ')
              : ''),
          bg: w ? '#fff4d6' : ended ? '#dce1ee' : b.who === me() ? '#2346e8' : '#6f86f0',
          fg: w ? '#4a2f00' : ended ? '#55607f' : '#ffffff',
          bd: w ? '1.5px dashed #b07800' : '0',
          open: () => this.setState({ open: b.id, reason: '', cDel: false }),
        };
      });
      return { name: c.name, sub: c.on ? c.note || 'Can be booked' : 'Not open to booking', h: Math.max(52, 20 + lanes.length * 38) + 'px', bars };
    });
    const now = dayN(0);
    return {
      ticks,
      rows,
      todayLeft: now >= lo && now < hi ? pct(now) : '',
      noClusters: rows.length ? '' : 'No cluster can be booked yet.' + (S.role === 'Admin' ? ' Open clusters in the tab Clusters.' : ' An admin opens them.'),
      legend: [
        ['Mine', '#2346e8'],
        ['Booked', '#6f86f0'],
        ['Waiting for an admin', '#fff4d6'],
        ['Ended', '#dce1ee'],
      ].map(([name, bg]) => ({ name, bg })),
      prevWeeks: () => this.setState({ w: s.w - 4 }),
      nextWeeks: () => this.setState({ w: s.w + 4 }),
      nowWeeks: () => this.setState({ w: 0 }),
    };
  }
  formVals(guard) {
    const s = this.state,
      f = s.form,
      up = (o) => this.setState({ form: { ...this.state.form, ...o } }),
      t = bkToday(),
      max = BK().maxDays;
    const open = BK().clusters.filter((c) => c.on && !c.def),
      isDef = !!f.def,
      dd = isDef ? cdDefs().defs.find((x) => x.id === f.def) : null;
    const pick = open.map((c) => {
      const on = f.cl.includes(c.id),
        busy = BK()
          .list.filter((b) => bkActive(b) && b.cl.includes(c.id))
          .sort((a, b) => (a.start < b.start ? -1 : 1))[0];
      return {
        id: 'bk-c-' + c.id,
        name: c.name,
        on,
        off: !on && f.cl.length >= 2,
        sub: (c.note || '') + (busy ? (c.note ? '. ' : '') + 'Next booking: ' + isoText(busy.start) + ' to ' + isoText(busy.end) : ''),
        toggle: () => up({ cl: on ? f.cl.filter((x) => x !== c.id) : f.cl.concat(c.id), rep: on && f.cl.length === 2 ? false : f.rep }),
      };
    });
    const b = { id: '', ...f },
      ok = f.cl.length && f.start && f.end && f.end >= f.start,
      cx = ok ? bkClashes(b) : [],
      n = ok ? bkDays(b) : 0;
    const num = (v) => v.replace(/[^\d]/g, ''),
      why = f.why.trim();
    const err = !f.cl.length
      ? 'Choose one or two clusters.'
      : !f.start || !f.end
        ? 'Give the start and the end date.'
        : f.start < t
          ? 'The start date is in the past.'
          : f.end < f.start
            ? 'The end date is before the start date.'
            : n > max
              ? 'A booking is at most ' + nOf(max, 'day', 'days') + '. Ask again for what comes next.'
              : f.size === 'part' && !(+f.cpu || +f.mem || +f.disk)
                ? 'Say how much of the cluster: CPU cores, memory or storage.'
                : isDef && cx.length
                  ? 'These dates cross another booking of ' + (dd ? dd.name : 'this cluster') + ': choose other dates.'
                  : why.length < 20
                    ? 'Say why, in a sentence or two (at least 20 characters).'
                    : '';
    const nextFree = () => {
      const len = bkDays(b) - 1;
      let st = f.start < t ? t : f.start;
      for (let i = 0; i < 400; i++) {
        const tryB = { ...b, start: st, end: isoDay(fromIso(st) + len * DAY) };
        if (!bkClashes(tryB).length) {
          up({ start: tryB.start, end: tryB.end });
          this.setState({ typed: {} });
          return toast('Free from ' + isoText(tryB.start) + ' to ' + isoText(tryB.end));
        }
        st = isoDay(fromIso(st) + DAY);
      }
      toast('No free dates in the next year');
    };
    const nets = [
      ['vlan', 'A VLAN of the lab'],
      ['vpc', 'An overlay VPC'],
      ['none', 'No network needed'],
    ];
    return {
      pick,
      formTitle: isDef ? 'Book ' + (dd ? dd.name : 'a cluster to deploy') : 'Book one or two clusters',
      isDef,
      notDef: !isDef,
      defName: dd ? dd.name + ': ' + dd.n + ' nodes' + (dd.model ? ' ' + dd.model : '') + ', AOS ' + dd.aos + ', AHV ' + dd.ahv + ', VIP ' + dd.vip : '',
      defInfo:
        'An admin deploys it for you before the first day, in about 90 minutes. Then you get its address, and its admin password in My secrets. Nobody shares it with you. At the end an admin re-images it: keep nothing on it.',
      fStart: dateField(this, 'start', 'Start date', f.start, (v) => up({ start: v })),
      fEnd: dateField(this, 'end', 'End date', f.end, (v) => up({ end: v })),
      daysText: n > 0 ? nOf(n, 'day', 'days') + ', ends in the evening of the end date.' : '',
      what: f.what,
      whatOpts: BK().opts,
      onWhat: (e) => up({ what: e.target.value }),
      whole: f.size === 'whole',
      part: f.size === 'part',
      onWhole: () => up({ size: 'whole' }),
      onPart: () => up({ size: 'part' }),
      cpu: f.cpu,
      mem: f.mem,
      disk: f.disk,
      onCpu: (e) => up({ cpu: num(e.target.value).slice(0, 4) }),
      onMem: (e) => up({ mem: num(e.target.value).slice(0, 5) }),
      onDisk: (e) => up({ disk: (/^\d{0,4}(\.\d?)?/.exec(e.target.value.replace(/[^\d.]/g, '')) || [''])[0] }),
      nets: nets.map(([id, name]) => ({ id: 'bk-n-' + id, name, on: f.net === id, pick: () => up({ net: id }) })),
      netDetail: f.net !== 'none',
      netLabel: f.net === 'vpc' ? 'Which VPC, or what it needs (optional)' : 'Which VLAN, or how many addresses (optional)',
      netText: f.netText,
      onNetText: (e) => up({ netText: e.target.value.slice(0, 120) }),
      two: f.cl.length === 2,
      rep: f.rep,
      onRep: () => up({ rep: !f.rep }),
      clean: f.after === 'clean',
      keep: f.after === 'keep',
      onClean: () => up({ after: 'clean' }),
      onKeep: () => up({ after: 'keep' }),
      why: f.why,
      onWhy: (e) => up({ why: e.target.value.slice(0, 500) }),
      whyLeft: 500 - f.why.length + ' characters left',
      hasClash: cx.length > 0,
      clashes: cx.map(bkClashText),
      clashTitle: isDef
        ? 'These dates cross another booking of this cluster: choose other dates.'
        : 'These dates cross ' + (cx.length === 1 ? 'another booking' : cx.length + ' other bookings') + ': your booking will wait for an admin.',
      nextFree,
      fErr: err,
      cantSend: !!err || s.busy,
      sendLabel: cx.length && !isDef ? 'Ask an admin' : 'Book',
      closeForm: () => this.setState({ form: null, cal: null, typed: {} }),
      send: guard(async () => {
        if (err || this.state.busy) return;
        this.setState({ busy: true });
        const d = await act('POST', '/api/bookings', {
          cl: f.cl,
          start: f.start,
          end: f.end,
          what: f.what,
          size: f.size,
          cpu: f.cpu,
          mem: f.mem,
          disk: f.disk,
          net: f.net,
          netText: f.netText,
          rep: f.rep && f.cl.length === 2,
          after: f.after,
          why,
        });
        this.setState({ busy: false });
        if (!d) return;
        const nb = BK().list.find((x) => x.id === d.id);
        this.setState({ form: null, open: d.id, cal: null, typed: {} });
        toast(
          isDef
            ? 'Booked: an admin deploys ' + (dd ? dd.name : 'it') + ' for you before ' + isoText(f.start)
            : d.st === 'wait'
              ? 'Sent: an admin answers'
              : 'Booked: ' + (nb ? bkTitle(nb) : 'the clusters') + (f.cl.length > 1 ? ' are' : ' is') + ' yours from ' + isoText(f.start),
        );
      }),
    };
  }
  oneVals(guard, admin) {
    const s = this.state,
      b = BK().list.find((x) => x.id === s.open);
    if (!b) return { tOne: false };
    const [st, bg, fg] = bkStatus(b),
      cx = bkClashes(b),
      t = bkToday(),
      mine = b.who === me(),
      live = b.st === 'booked' || b.st === 'wait';
    const facts = [
      ['Asked by', b.whoName],
      ['Dates', bkWhen(b)],
      ['Deployment', b.what],
      ['How much', b.size === 'whole' ? 'The whole cluster' : [b.cpu && b.cpu + ' CPU cores', b.mem && b.mem + ' GB of memory', b.disk && b.disk + ' TB of storage'].filter(Boolean).join(', ')],
      ['Network', { vlan: 'A VLAN of the lab', vpc: 'An overlay VPC', none: 'No network needed' }[b.net] + (b.netText ? ': ' + b.netText : '')],
    ]
      .concat(b.cl.length === 2 ? [['Replication', b.rep ? 'Between the two clusters' : 'No']] : [])
      .concat([
        ['At the end', b.after === 'clean' ? 'Clean the clusters' : 'Kept; ' + bkFirst(b) + ' cleans'],
        ['Justification', b.why],
      ])
      .concat(b.reason ? [['Reason of the refusal', b.reason]] : []);
    const post = (path, body, ok) => act('POST', '/api/bookings/' + b.id + '/' + path, body, ok);
    const dd = b.dep ? cdDefs().defs.find((x) => x.id === b.cl[0]) : null;
    if (dd) {
      // 2.2: a cluster to deploy: what it is instead of how much and which network
      facts.splice(
        2,
        facts.length - 2,
        ['Deployment', b.what],
        ['Cluster', dd.n + ' nodes' + (dd.model ? ' ' + dd.model : '') + ', AOS ' + dd.aos + ', AHV ' + dd.ahv + (dd.where ? ', ' + dd.where : '')],
        ['Addresses', 'Prism Element https://' + dd.vip + ':9440 · DSIP ' + dd.dsip + ' · VLAN ' + (dd.vlan || '?')],
        ['Justification', b.why],
      );
      if (this.reading !== b.id) {
        this.reading = b.id;
        setTimeout(() => this.readRun(b.id, true), 0);
      }
    }
    return {
      dp: dd ? this.dpVals(b, dd, guard, admin) : { on: false },
      o: {
        title: bkTitle(b),
        st,
        stBg: bg,
        stFg: fg,
        facts: facts.map(([k, v]) => ({ k, v })),
        hasClash: live && cx.length > 0,
        clashes: live ? cx.map(bkClashText) : [],
        clashTitle: b.st === 'wait' ? 'Why it waits: the dates cross' : 'Shares the cluster with',
        log: b.log.map(bkLog),
        canAnswer: admin && b.st === 'wait' && !mine && b.end >= t,
        canEnd: mine && b.st === 'booked' && b.start <= t && b.end >= t,
        canCancel: (mine || admin) && live && b.start > t && !(b.dep && (b.dep.made || b.dep.running)),
      },
      back: () => {
        clearTimeout(this.runT);
        this.reading = null;
        this.setState({ open: null, dp: null });
      },
      reason: s.reason,
      onReason: (e) => this.setState({ reason: e.target.value.slice(0, 200) }),
      cantRefuse: !s.reason.trim(),
      approve: guard(async () => {
        if (await post('approve', undefined, 'Approved')) this.setState({ open: null, tab: 'wait' });
      }),
      refuse: guard(async () => {
        if (await post('refuse', { reason: s.reason.trim() }, 'Refused')) this.setState({ open: null, tab: 'wait', reason: '' });
      }),
      endNow: guard(() => post('end', undefined, 'Given back: the clusters are free from tomorrow')),
      cancelLabel: s.cDel ? 'Click again to cancel the booking' : 'Cancel the booking',
      cancel: guard(async () => {
        if (!s.cDel) return this.setState({ cDel: true });
        await post('cancel', undefined, 'Booking cancelled');
        this.setState({ cDel: false });
      }),
    };
  }
  // 2.2: deploy a cluster for its booking, follow the run, end the booking
  dpVals(b, d, guard, admin) {
    const s = this.state,
      x = s.dp && s.dp.id === b.id ? s.dp : { id: b.id },
      dep = b.dep,
      running = x.running !== undefined ? x.running : dep.running,
      made = x.made !== undefined ? x.made : dep.made,
      ended = x.ended !== undefined ? x.ended : dep.ended,
      r = x.run || null,
      t = bkToday(),
      on = x.on || d.nodes.map(() => true),
      up = (o) => this.setState({ dp: { ...x, ...o } }),
      how = x.how || 'reimage',
      typed = x.typed || '';
    const STEP = { ok: ['✓', '#14532d', 'Done: '], bad: ['✕', '#7a1712', 'Failed: '], warn: ['!', '#6b4300', 'To do by hand: '], run: ['…', '#2346e8', 'Going on: '] };
    const WHAT = { deploy: 'Deployment', continue: 'Deployment, continued', destroy: 'Destroy', reimage: 'Re-image', keep: 'Keep it' };
    const okRun = r && r.state === 'ok',
      badRun = r && (r.state === 'failed' || r.state === 'stopped');
    const canDeploy = admin && b.st === 'booked' && !made && !running && !ended && b.end >= t;
    const checked = x.chk && x.chkFor === JSON.stringify(on),
      chkOk = checked && x.chk.every((l) => l.ok),
      n = on.filter(Boolean).length;
    const HOWS = [
      [
        'reimage',
        'Re-image it',
        'For the next booking. ' +
          (d.meth === 'fnd' ? 'The Foundation VM images the nodes again through IPMI' : 'The cluster is destroyed from its first CVM, then Foundation Central images the nodes again') +
          ': AOS ' +
          d.aos +
          ' and AHV ' +
          d.ahv +
          ', nothing left on them. About 60 to 90 minutes.',
      ],
      ['destroy', 'Destroy the cluster', 'Quicker: cluster stop and cluster destroy on its first CVM. The nodes keep their images, without a cluster; the next deployment images them anyway.'],
      ['keep', 'Keep it', 'It stays as a cluster of the lab, in Components, and is no longer offered for booking. Its admin password changes, so the booking ends for ' + b.whoName + '.'],
    ];
    return {
      on: true,
      name: d.name,
      title:
        made && !running ? d.name + ' is deployed' : running ? WHAT[(r && r.what) || 'deploy'] + ' of ' + d.name + ', going on' : ended ? d.name + ': the booking is over' : 'Deployment of ' + d.name,
      ready:
        made && !running
          ? 'Prism Element: https://' +
            d.vip +
            ':9440, as admin. ' +
            (b.who === me()
              ? 'Its password is in My secrets, as ' + d.name + ' admin.'
              : 'Its password is in My secrets of ' + b.whoName + (admin ? ', and in the vault as ' + d.name + '-admin.' : '.'))
          : '',
      wait: !admin && !made && !running && !ended && b.st === 'booked' ? 'An admin deploys it before the first day. This page shows each step while it goes on.' : '',
      canDeploy,
      how: 'With ' + ((cdDefs().meth || {})[d.meth] || d.meth) + '. Check before running reads each node and the servers, and changes nothing.',
      nodes: d.nodes.map((nd, i) => ({
        id: 'dp-n-' + i,
        name: nd.name,
        pos: nd.pos,
        on: on[i],
        sub: 'IPMI ' + nd.ipmi + ' · host ' + nd.host + ' · CVM ' + nd.cvm,
        toggle: () => up({ on: on.map((v, j) => (j === i ? !v : v)) }),
      })),
      busy: !!x.busy,
      checkLabel: x.busy === 'check' ? 'Checking' : 'Check before running',
      check: async () => {
        up({ busy: 'check', chk: null });
        try {
          const res = await call('POST', '/api/bookings/' + b.id + '/deploy/check', { on });
          this.setState({ dp: { ...this.state.dp, busy: '', chk: res.lines, chkFor: JSON.stringify(on) } });
        } catch (e) {
          this.setState({ dp: { ...this.state.dp, busy: '', chk: [{ k: 'Check', ok: false, t: e.message }], chkFor: JSON.stringify(on) } });
        }
      },
      cantDeploy: !chkOk || n < 3 || !!x.busy,
      deployHint: n < 3 ? 'Tick at least 3 nodes.' : !checked ? 'Check before running first.' : !chkOk ? 'Fix what failed, then check again.' : 'Checked again just before anything is sent.',
      deploy: guard(async () => {
        up({ busy: 'deploy' });
        const res = await act('POST', '/api/bookings/' + b.id + '/deploy', { on }, 'Deployment started: follow it here');
        this.setState({ dp: { ...this.state.dp, busy: '', chk: null } });
        if (res) this.readRun(b.id, true);
      }),
      hasChk: canDeploy && !!x.chk,
      chk: cdLines(x.chk),
      hasRun: !!(r && r.steps && r.steps.length),
      runTitle: r ? (WHAT[r.what] || r.what) + ', by ' + r.by + ', started ' + dateText(new Date(r.at).getTime()) : '',
      steps: ((r && r.steps) || []).map((st) => {
        const [m, c, word] = STEP[st.st] || STEP.run;
        return { k: st.k, t: st.t, m, c, word: st.st === 'run' && !running ? 'Stopped: ' : word };
      }),
      runText: r && !running ? r.text || '' : '',
      runBg: okRun ? '#e6f6ee' : badRun ? '#fde8e6' : '#eef1f8',
      runFg: okRun ? '#07452f' : badRun ? '#7a0f15' : '#101a3a',
      canEnd: admin && made && !running,
      // 2.3: a deployment stopped after the cluster was created goes on from there
      canContinue: admin && !running && !!(r && r.canContinue),
      cont: guard(async () => {
        up({ busy: 'continue' });
        const res = await act('POST', '/api/bookings/' + b.id + '/deploy/continue', {}, 'Continued: follow it here');
        this.setState({ dp: { ...this.state.dp, busy: '' } });
        if (res) this.readRun(b.id, true);
      }),
      hows: HOWS.map(([k, name, hint]) => ({ id: 'dp-h-' + k, name, hint, on: how === k, pick: () => up({ how: k }) })),
      needTyped: how !== 'keep',
      typedLabel: 'Type ' + d.name + ' to confirm: its VMs and data are lost',
      typed,
      onTyped: (e) => up({ typed: e.target.value }),
      endLabel: { reimage: 'Re-image it', destroy: 'Destroy the cluster', keep: 'Keep it' }[how],
      cantEnd: (how !== 'keep' && typed.trim() !== d.name) || !!x.busy,
      finish: guard(async () => {
        up({ busy: 'end' });
        const res = await act('POST', '/api/bookings/' + b.id + '/finish', { how, typed: typed.trim() }, 'Started: follow it here');
        this.setState({ dp: { ...this.state.dp, busy: '', typed: '' } });
        if (res) this.readRun(b.id, true);
      }),
    };
  }
  // admins: a copy of the setting, saved after each change (text fields after a short pause)
  clusterVals() {
    const s = this.state,
      base = { clusters: Object.fromEntries(BK().clusters.map((c) => [c.id, { on: c.on, note: c.note }])), maxDays: BK().maxDays, opts: BK().opts };
    const cfg = s.cfg || base;
    const save = (next, later) => {
      this.setState({ cfg: next });
      clearTimeout(bkTimer);
      const go_ = async () => {
        const d = await act('PUT', '/api/booking-settings', next);
        if (d) this.setState({ cfg: null });
      };
      if (later) bkTimer = setTimeout(go_, 700);
      else go_();
    };
    const upC = (id, o, later) => save({ ...cfg, clusters: { ...cfg.clusters, [id]: { on: false, note: '', ...cfg.clusters[id], ...o } } }, later);
    return {
      cls: BK().clusters.map((e) => {
        const c = cfg.clusters[e.id] || { on: false, note: '' };
        return {
          id: 'bk-on-' + e.id,
          name: e.name,
          sub: e.desc || '',
          on: !!c.on,
          onText: c.on ? 'Yes' : 'No',
          onAria: e.name + ' can be booked',
          toggle: () => {
            upC(e.id, { on: !c.on });
            toast(e.name + (c.on ? ' can no longer be booked' : ' can be booked'));
          },
          note: c.note || '',
          noteAria: 'What people see about ' + e.name,
          onNote: (ev) => upC(e.id, { note: ev.target.value.slice(0, 120) }, true),
        };
      }),
      maxDays: String(cfg.maxDays),
      onMaxDays: (e) => {
        const v = +e.target.value.replace(/\D/g, '').slice(0, 3);
        save({ ...cfg, maxDays: Math.min(365, Math.max(1, v || 1)) }, true);
      },
      optRows: cfg.opts.map((o) => ({
        name: o,
        aria: 'Remove ' + o,
        remove: () => (cfg.opts.length > 1 ? save({ ...cfg, opts: cfg.opts.filter((x) => x !== o) }) : toast('Keep at least one choice')),
      })),
      newOpt: s.newOpt,
      onNewOpt: (e) => this.setState({ newOpt: e.target.value.slice(0, 40) }),
      addOpt: () => {
        const v = s.newOpt.trim();
        if (!v) return;
        if (cfg.opts.some((o) => o.toLowerCase() === v.toLowerCase())) return toast('Already in the list');
        save({ ...cfg, opts: cfg.opts.concat(v) });
        this.setState({ newOpt: '' });
      },
    };
  }
}

class Licences extends Base {
  state = { tab: 'list', d: null, isNew: false, del: false, busy: false, q: '', shown: {}, showKey: false, pd: null, pIsNew: false, pDel: false, cal: null, calM: 0, typed: {} };
  edit(l) {
    const p = l ? licProd(l.prod) : null,
      empty = { name: '', company: '', email: '', phone: '' };
    this.setState({
      tab: 'edit',
      isNew: !l,
      del: false,
      showKey: false,
      cal: null,
      typed: {},
      d: l
        ? {
            id: l.id,
            prod: l.prod,
            serial: '',
            tail: l.tail,
            hasSerial: l.hasSerial,
            file: l.file,
            newFile: null,
            qty: l.qty,
            end: l.end,
            noEnd: !l.end,
            vc: l.vc,
            pc: l.pc,
            clusters: p.rule === 'vcc' ? l.comps.slice() : [],
            comps: p.rule === 'type' ? l.comps.slice() : [],
            contact: { ...empty, ...l.contact },
            note: l.note,
          }
        : { id: '', prod: '', serial: '', tail: '', hasSerial: false, file: null, newFile: null, qty: '', end: '', noEnd: false, vc: '', pc: '', clusters: [], comps: [], contact: empty, note: '' },
    });
  }
  pedit(p) {
    this.setState({ tab: 'pedit', pIsNew: !p, pDel: false, pd: { ...(p || { id: '', name: '', vendor: '', rule: 'cat', cat: '', type: '', keep: 'serial', unit: 'servers' }) } });
  }
  async serial(l, how) {
    try {
      const v = (await call('POST', '/api/licences/' + l.id + '/serial', { how })).value;
      return v;
    } catch (e) {
      toast(e.message);
      return null;
    }
  }
  renderVals() {
    const s = this.state,
      t = s.tab;
    const tabs = [
      ['list', 'Licences'],
      ['prods', 'Products'],
    ].map(([k, name]) => {
      const on = t === k || (k === 'list' && t === 'edit') || (k === 'prods' && t === 'pedit');
      return { name, on, bg: on ? '#ffffff' : 'transparent', fw: on ? 700 : 500, pick: () => this.setState({ tab: k, d: null, pd: null }) };
    });
    const out = {
      title: 'Licences',
      subtitle: 'Serial numbers and licence files: what they cover, when they end and who renews them. Only admins see this page.',
      tabs,
      tList: t === 'list',
      tEdit: t === 'edit' && !!s.d,
      tProds: t === 'prods',
      tPedit: t === 'pedit' && !!s.pd,
    };
    if (t === 'list') Object.assign(out, this.listVals());
    if (t === 'edit' && s.d) Object.assign(out, this.editVals());
    if (t === 'prods') Object.assign(out, this.prodsVals());
    if (t === 'pedit' && s.pd) Object.assign(out, this.peditVals());
    return out;
  }
  listVals() {
    const s = this.state,
      q = s.q.trim().toLowerCase(),
      needs = licNeeds();
    const rows = LIC()
      .list.map((l) => {
        const p = licProd(l.prod),
          c = l.contact,
          [st, lvl] = licStatus(l),
          cov = licCovers(l),
          shown = s.shown[l.id];
        const hay = [p.name, p.vendor, cov, c.name, c.company, c.email, l.tail, l.file ? l.file.name : '', p.rule === 'cat' ? catServers(p.cat).map(hostOf).join(' ') : ''].join(' ').toLowerCase();
        return {
          hay,
          prod: p.name,
          vendor: p.vendor,
          open: () => this.edit(l),
          hasSerial: l.hasSerial,
          key: shown || '•••••-•••••-' + l.tail,
          showLabel: shown ? 'Hide' : 'Show',
          showAria: (shown ? 'Hide' : 'Show') + ' the serial number of ' + p.name,
          show: async () => {
            if (shown) return this.setState({ shown: { ...s.shown, [l.id]: '' } });
            const v = await this.serial(l, 'show');
            if (v) this.setState({ shown: { ...this.state.shown, [l.id]: v } });
          },
          copyAria: 'Copy the serial number of ' + p.name,
          copy: async () => {
            const v = await this.serial(l, 'copy');
            if (v) copyText(v, 'Serial number');
          },
          hasFile: !!l.file,
          fileName: l.file ? l.file.name : '',
          dlAria: 'Download ' + (l.file ? l.file.name : ''),
          dl: () => saveFrom('GET', '/api/licences/' + l.id + '/file'),
          covers: cov,
          ends: l.end ? longDay(l.end) : 'No end date',
          cName: c.name,
          cCompany: c.company,
          cEmail: c.email,
          mailto: c.email ? 'mailto:' + c.email + '?subject=' + encodeURIComponent('Renewal of ' + p.name + (l.end ? ', ending ' + longDay(l.end) : '')) : '',
          st,
          stBg: LIC_LVL[lvl][0],
          stFg: LIC_LVL[lvl][1],
        };
      })
      .filter((r) => !q || r.hay.includes(q))
      .sort((a, b) => a.prod.localeCompare(b.prod));
    return {
      needs: needs.map((n) => ({ t: n.t, d: n.d, bg: LIC_LVL[n.lvl][0], fg: LIC_LVL[n.lvl][1] })),
      allGood: !needs.length,
      addLic: () => this.edit(null),
      q: s.q,
      onQ: (e) => this.setState({ q: e.target.value }),
      rows,
      noRows: rows.length ? '' : LIC().list.length ? 'No licence matches.' : 'No licence yet. Add the first one.',
    };
  }
  editVals() {
    const s = this.state,
      d = s.d,
      p = licProd(d.prod),
      up = (o) => this.setState({ d: { ...this.state.d, ...o }, del: false }),
      upC = (o) => up({ contact: { ...d.contact, ...o } });
    const tick = (k, id) => up({ [k]: d[k].includes(id) ? d[k].filter((x) => x !== id) : d[k].concat(id) });
    const vcs = LIC().vcenters,
      pcs = ofKind('Prism Central'),
      cls = d.vc ? vcClusters(d.vc) : [],
      tys = p.rule === 'type' ? ofKind(p.type) : [];
    const xs = p.rule === 'cat' ? catServers(p.cat) : [],
      wantS = p.keep !== 'file',
      wantF = p.keep !== 'serial',
      dd = d.end ? daysTo(d.end) : null;
    const hasS = !!d.serial.trim() || d.hasSerial,
      hasF = !!d.newFile || !!d.file,
      c = d.contact;
    const err = !d.prod
      ? 'Choose a product.'
      : p.keep === 'serial' && !hasS
        ? 'Give the serial number.'
        : p.keep === 'file' && !hasF
          ? 'Add the licence file.'
          : p.keep === 'both' && !hasS && !hasF
            ? 'Give the serial number, the file or both.'
            : (p.rule === 'vc' || p.rule === 'vcc') && !d.vc
              ? 'Choose the vCenter.'
              : p.rule === 'vcc' && !d.clusters.length
                ? 'Tick at least one cluster.'
                : p.rule === 'pc' && !d.pc
                  ? 'Choose the Prism Central.'
                  : p.rule === 'type' && !d.comps.length
                    ? 'Tick at least one component.'
                    : !d.noEnd && !d.end
                      ? 'Give the end date, or tick No end date.'
                      : !c.name.trim() && !c.email.trim()
                        ? 'Give the renewal contact: a name or an email.'
                        : c.email.trim() && !EMAIL.test(c.email.trim())
                          ? 'The email is not valid, such as anne@reseller.example.'
                          : '';
    const n = xs.length,
      qty = +d.qty || 0,
      others =
        p.rule === 'cat'
          ? LIC()
              .list.filter((l) => l.id !== d.id && l.prod === p.id && l.qty && (!l.end || daysTo(l.end) >= 0))
              .reduce((a, l) => a + +l.qty, 0)
          : 0;
    const file = d.newFile ? { name: d.newFile.name, size: d.newFile.size } : d.file,
      back = () => this.setState({ tab: 'list', d: null });
    const body = () => ({
      prod: d.prod,
      serial: wantS ? d.serial.trim() : '',
      qty: d.qty,
      end: d.noEnd ? '' : d.end,
      vc: d.vc,
      clusters: p.rule === 'vcc' ? d.clusters : [],
      pc: d.pc,
      comps: p.rule === 'type' ? d.comps : [],
      contact: { name: c.name.trim(), company: c.company.trim(), email: c.email.trim(), phone: c.phone.trim() },
      note: d.note,
    });
    return {
      edTitle: s.isNew ? 'New licence' : p.name,
      back,
      prod: d.prod,
      prodOpts: (d.prod ? [] : [{ id: '', name: 'Choose a product' }]).concat(LIC().products),
      onProd: (e) => up({ prod: e.target.value, vc: '', clusters: [], pc: '', comps: [] }),
      ruleHelp: !d.prod ? 'Missing one? Add it in Products.' : (p.vendor ? p.vendor + '. ' : '') + 'Attached to: ' + ruleText(p).charAt(0).toLowerCase() + ruleText(p).slice(1) + '.',
      isCat: p.rule === 'cat',
      catTitle: 'Attached by itself to the ' + nOf(n, 'server', 'servers') + ' in ' + p.cat,
      catList: xs.map((x) => x.f).join(', ') || 'None yet. Put a server in ' + p.cat + ' in Environments.',
      isVc: p.rule === 'vc',
      isVcc: p.rule === 'vcc',
      vc: d.vc,
      vcOpts: (d.vc ? [] : [{ id: '', name: 'Choose a vCenter' }]).concat(vcs.map((v) => ({ id: v.id, name: v.name }))),
      onVc: (e) => up({ vc: e.target.value, clusters: [] }),
      noVc: vcs.length ? '' : 'No vCenter in Components yet. Add it there with the type vCenter, or make the VMware cluster with New cluster and its vCenter address.',
      clRows: cls.map((e) => ({ id: 'lc-' + e.id, name: e.name, on: d.clusters.includes(e.id), toggle: () => tick('clusters', e.id) })),
      noCl: d.vc && !cls.length ? 'No VMware cluster of this vCenter in Components.' : '',
      isPc: p.rule === 'pc',
      pc: d.pc,
      pcOpts: (d.pc ? [] : [{ id: '', name: 'Choose a Prism Central' }]).concat(pcs.map((e) => ({ id: e.id, name: e.name }))),
      onPc: (e) => up({ pc: e.target.value }),
      pcHelp: d.pc
        ? pcClusters(d.pc).length
          ? 'It manages ' +
            pcClusters(d.pc)
              .map((e) => e.name)
              .join(', ') +
            '.'
          : 'It manages no cluster in Components.'
        : pcs.length
          ? 'The file is linked to it, as in Prism Central > Licensing.'
          : 'No Prism Central in Components yet.',
      isType: p.rule === 'type',
      typeLegend: p.type + ' components it covers',
      tyRows: tys.map((e) => ({ id: 'lt-' + e.id, name: e.name, on: d.comps.includes(e.id), toggle: () => tick('comps', e.id) })),
      noTy: p.rule === 'type' && !tys.length ? 'No ' + p.type + ' component yet.' : '',
      hasSerialField: !!d.prod && wantS,
      serialLabel: d.hasSerial ? 'New serial number (empty keeps the one ending ' + d.tail + ')' : p.keep === 'both' ? 'Serial number (optional with a file)' : 'Serial number',
      serial: d.serial,
      onSerial: (e) => up({ serial: e.target.value.replace(/^\s+/, '').slice(0, 120) }),
      keyType: s.showKey ? 'text' : 'password',
      showKey: () => this.setState({ showKey: !s.showKey }),
      showKeyLabel: s.showKey ? 'Hide' : 'Show',
      showKeyAria: (s.showKey ? 'Hide' : 'Show') + ' the serial number you type',
      hasFileField: !!d.prod && wantF,
      fileLabel: file ? 'Replace the licence file' : 'Licence file',
      hasFile: !!d.file && !d.newFile,
      fileText: file
        ? (d.newFile ? 'To send: ' : 'Kept: ') + file.name + ', ' + (file.size < 1024 ? file.size + ' bytes' : kbText(file.size)) + '. Encrypted like the passwords.'
        : 'Up to 1 MB. Encrypted like the passwords.',
      onFile: (e) => {
        const f = e.target.files && e.target.files[0];
        if (!f) return;
        if (f.size > 1048576) {
          e.target.value = '';
          return toast('A licence file is up to 1 MB');
        }
        up({ newFile: f });
      },
      dlFile: () => saveFrom('GET', '/api/licences/' + d.id + '/file'),
      qty: d.qty,
      onQty: (e) => up({ qty: e.target.value.replace(/\D/g, '').slice(0, 7) }),
      qtyLabel: 'Quantity bought' + (p.unit ? ', in ' + p.unit : '') + ' (optional)',
      qtyWarn:
        p.rule === 'cat' && qty && n > qty + others
          ? 'There are ' + n + ' servers in ' + p.cat + (others ? ', and ' + (qty + others) + ' bought with the other licences of this product.' : ', more than the ' + qty + ' bought.')
          : '',
      hasEnd: !d.noEnd,
      endF: redCal(dateField(this, 'end', 'End date', d.end, (v) => up({ end: v }))),
      noEnd: !!d.noEnd,
      onNoEnd: () => {
        up({ noEnd: !d.noEnd, end: '' });
        this.setState({ cal: null, typed: {} });
      },
      endInfo: d.noEnd
        ? 'Perpetual: it never ends.'
        : dd === null
          ? ''
          : dd < 0
            ? 'Ended ' + nOf(-dd, 'day', 'days') + ' ago.'
            : dd <= 90
              ? 'Ends in ' + nOf(dd, 'day', 'days') + '. Time to ask for the renewal.'
              : 'Ends in ' + nOf(dd, 'day', 'days') + '.',
      endBg: dd !== null && dd < 0 ? '#fde8e6' : dd !== null && dd <= 90 ? '#fff4d6' : '#eef1f8',
      endFg: dd !== null && dd < 0 ? '#7a0f15' : dd !== null && dd <= 90 ? '#4a2f00' : '#10237a',
      cName: c.name,
      onCName: (e) => upC({ name: e.target.value.slice(0, 80) }),
      cCompany: c.company,
      onCCompany: (e) => upC({ company: e.target.value.slice(0, 80) }),
      cEmail: c.email,
      onCEmail: (e) => upC({ email: e.target.value.trim().slice(0, 120) }),
      cPhone: c.phone,
      onCPhone: (e) => upC({ phone: e.target.value.replace(/[^\d+ ().-]/g, '').slice(0, 30) }),
      mailto:
        EMAIL.test(c.email.trim()) && d.prod ? 'mailto:' + c.email.trim() + '?subject=' + encodeURIComponent('Renewal of ' + p.name + (d.end && !d.noEnd ? ', ending ' + longDay(d.end) : '')) : '',
      mailLabel: 'Write to ' + (c.name.trim() || c.email.trim()),
      note: d.note,
      onNote: (e) => up({ note: e.target.value.slice(0, 1000) }),
      edErr: err,
      cantSave: !!err || s.busy,
      save: async () => {
        this.setState({ busy: true });
        const r = await act(
          s.isNew ? 'POST' : 'PUT',
          '/api/licences' + (s.isNew ? '' : '/' + d.id),
          form({ data: JSON.stringify(body()), file: wantF ? d.newFile : null }),
          'Licence of ' + p.name + ' saved',
        );
        this.setState(r ? { busy: false, tab: 'list', d: null, shown: {} } : { busy: false });
      },
      canDel: !s.isNew,
      delLabel: s.del ? 'Click again to delete' : 'Delete',
      del: async () => {
        if (!s.del) return this.setState({ del: true });
        if (await act('DELETE', '/api/licences/' + d.id, undefined, 'Licence of ' + p.name + ' deleted')) back();
      },
    };
  }
  prodsVals() {
    return {
      addProd: () => this.pedit(null),
      prodRows: LIC().products.map((p) => ({
        name: p.name,
        vendor: p.vendor || 'None',
        rule: ruleText(p),
        keep: LIC_KEEP[p.keep],
        n: LIC().list.filter((l) => l.prod === p.id).length || 'None',
        edit: () => this.pedit(p),
      })),
    };
  }
  peditVals() {
    const s = this.state,
      d = s.pd,
      up = (o) => this.setState({ pd: { ...this.state.pd, ...o }, pDel: false }),
      used = LIC().list.filter((l) => l.prod === d.id);
    const same = LIC().products.find((p) => p.id !== d.id && p.name.trim().toLowerCase() === d.name.trim().replace(/\s+/g, ' ').toLowerCase());
    const err = !d.name.trim()
      ? 'Give it a name.'
      : same
        ? 'There is already a product called ' + same.name + '.'
        : d.rule === 'cat' && !d.cat
          ? 'Choose the category.'
          : d.rule === 'type' && !d.type
            ? 'Choose the component type.'
            : '';
    const ruleHelp = {
      cat: 'Each licence covers every server put in this category, now and later. Windows: one category per edition, such as w2k22ServerStd.',
      vc: 'Each licence is for one vCenter you choose.',
      vcc: 'Each licence: you choose a vCenter, then which of its clusters.',
      pc: 'Each licence is linked to one Prism Central you choose, usually with its licence file.',
      type: 'Each licence: you tick which components of this type it covers.',
      none: 'The licence is kept with its end date and contact, linked to nothing.',
    };
    const back = () => this.setState({ tab: 'prods', pd: null });
    return {
      pTitle: s.pIsNew ? 'New product' : d.name || 'Product',
      pBack: back,
      pName: d.name,
      onPName: (e) => up({ name: e.target.value.slice(0, 80) }),
      pVendor: d.vendor,
      onPVendor: (e) => up({ vendor: e.target.value.slice(0, 60) }),
      pRule: d.rule,
      ruleOpts: Object.entries(LIC_RULE).map(([id, name]) => ({ id, name })),
      pRuleHelp: ruleHelp[d.rule] + (used.length ? ' Changing it clears what the ' + nOf(used.length, 'licence', 'licences') + ' of this product are attached to.' : ''),
      onPRule: (e) => up({ rule: e.target.value, unit: e.target.value === 'cat' ? 'servers' : d.unit === 'servers' ? '' : d.unit }),
      isCatP: d.rule === 'cat',
      pCat: d.cat,
      catOpts: (d.cat ? [] : [{ id: '', name: 'Choose a category' }]).concat(CFG.cat.all().map((c) => ({ id: c, name: c }))),
      onPCat: (e) => up({ cat: e.target.value }),
      isTypeP: d.rule === 'type',
      pType: d.type,
      typeOpts: (d.type ? [] : [{ id: '', name: 'Choose a type' }]).concat(CFG.type.all().map((x) => ({ id: x, name: x }))),
      onPType: (e) => up({ type: e.target.value }),
      keeps: Object.entries(LIC_KEEP).map(([id, name]) => ({ id: 'lk-' + id, name, on: d.keep === id, pick: () => up({ keep: id }) })),
      hasUnit: d.rule !== 'cat',
      pUnit: d.unit,
      onPUnit: (e) => up({ unit: e.target.value.slice(0, 30) }),
      pErr: err,
      pCant: !!err || s.busy,
      pSave: async () => {
        this.setState({ busy: true });
        const r = await act(
          s.pIsNew ? 'POST' : 'PUT',
          '/api/licence-products' + (s.pIsNew ? '' : '/' + d.id),
          { name: d.name, vendor: d.vendor, rule: d.rule, cat: d.cat, type: d.type, keep: d.keep, unit: d.unit },
          'Product ' + d.name.trim() + ' saved',
        );
        this.setState({ busy: false });
        if (r) back();
      },
      pCanDel: !s.pIsNew,
      pDelLabel: s.pDel ? 'Click again to delete' : 'Delete',
      pDel: async () => {
        if (used.length) return toast('Used by ' + nOf(used.length, 'licence', 'licences') + '. Delete them first.');
        if (!s.pDel) return this.setState({ pDel: true });
        if (await act('DELETE', '/api/licence-products/' + d.id, undefined, 'Product ' + d.name + ' deleted')) back();
      },
    };
  }
}
// ---------- the network of the nodes of a cluster: one layout for every node, then the ports of each; one layout for every CVM. PC page, no phone layout.
class ClusterNet extends Base {
  constructor(p) {
    super(p);
    const c = S.elements.find((x) => x.id === S.netOf);
    this.c = c || null;
    if (!c || S.role !== 'Admin') setTimeout(() => go(c ? 'CompPage' : 'CompAdmin'));
    const parts = c ? S.elements.filter((x) => x.part === c.id) : [],
      nodes = parts.filter((x) => (x.net || []).length).sort(byName),
      cvms = parts.filter((x) => x.kind === 'CVM').sort(byName);
    this.nodes = nodes;
    this.cvms = cvms.map((x) => ({ x, host: nodes.find((n) => (x.deps || []).some((d) => d.id === n.id)) || null }));
    const base = nodes[0] ? nodes[0].net : [],
      key = (v, n) => v.name + '|' + n.nic;
    const NX = !!c && (c.kind === 'AHV cluster' || (c.meta || {}).platform === 'nutanix');
    this.nx = NX;
    const layout = base.map((v) => ({ name: v.name, use: v.use || '', mode: NX ? nxMode(v.mode) : v.mode, stop: v.stop, bond: v.bond || '', nics: v.nics.map((n) => ({ nic: n.nic, sw: n.sw })) }));
    const ports = Object.fromEntries(nodes.map((x) => [x.id, Object.fromEntries(x.net.flatMap((v) => v.nics.map((n) => [key(v, n), n.port || ''])))]));
    const subOf = (ip) =>
      S.subnets.find((s) => {
        const q = cidrOf(s.cidr);
        return q && isV4(ip) && ip2n(ip) >= q.lo && ip2n(ip) <= q.hi;
      });
    const c0 = this.cvms[0],
      roleOf = (x, ip, i) => (x.roles || {})[ip] || (i === 0 ? 'CVM' : 'Backplane');
    const guessVs = (back) => (layout.find((v) => back && /backplane/i.test(v.use)) || layout.find((v) => /cvm|management/i.test(v.use)) || layout[0] || {}).name || '';
    const cvl = c0
      ? (c0.x.meta || {}).vnics
        ? c0.x.meta.vnics.map((v) => ({ nic: v.nic, role: v.role, subnet: v.subnet, vs: v.vs }))
        : c0.x.ips.map((ip, i) => {
            const role = roleOf(c0.x, ip, i),
              back = /backplane/i.test(role);
            return { nic: back ? 'eth2' : 'eth' + i, role, subnet: (subOf(ip) || {}).id || '', vs: guessVs(back) };
          })
      : [];
    // where the nodes differ today from the first one
    const sig = (net) => JSON.stringify(net.map((v) => [v.name, v.mode, v.nics.map((n) => [n.nic, n.sw])]));
    this.diffs = nodes
      .slice(1)
      .filter((x) => sig(x.net) !== sig(base))
      .map((x) => x.name + ' differs from ' + nodes[0].name + ': ' + x.net.map((v) => v.name + ' ' + v.mode + ' (' + v.nics.map((n) => n.nic).join(', ') + ')').join('; '));
    this.first = { layout: JSON.parse(JSON.stringify(layout)), ports: JSON.parse(JSON.stringify(ports)), cvl: JSON.parse(JSON.stringify(cvl)) };
    this.state = { layout, ports, cvl };
  }
  renderVals() {
    const c = this.c;
    if (!c) return { name: '', layout: [], cols: [], prows: [], modes: [], switches: [], cv: { on: false } };
    const s = this.state,
      nodes = this.nodes,
      ids = new Set(nodes.map((x) => x.id)),
      name = (id) => (S.elements.find((x) => x.id === id) || {}).name || '',
      key = (v, n) => v.name + '|' + n.nic;
    const switches = S.elements
      .filter((x) => /switch|network|router|fabric/i.test(x.kind) && !ids.has(x.id))
      .sort(byName)
      .map((x) => ({ id: x.id, name: x.name }));
    const L = s.layout,
      setL = (f) => this.setState((z) => ({ layout: f(JSON.parse(JSON.stringify(z.layout))) }));
    const layout = L.map((v, j) => {
      const sws = uniq(v.nics.map((n) => n.sw).filter(Boolean));
      return {
        al: 'vswitch ' + v.name,
        name: v.name,
        onName: (e) =>
          setL((l) => {
            l[j].name = e.target.value.trim().slice(0, 20);
            return l;
          }),
        use: v.use,
        onUse: (e) =>
          setL((l) => {
            l[j].use = e.target.value.slice(0, 60);
            return l;
          }),
        mode: v.mode,
        onMode: (e) =>
          setL((l) => {
            l[j].mode = e.target.value;
            return l;
          }),
        ovs: this.nx ? 'OVS bridge ' + brOf(v.name) + ', its uplink bond ' + brOf(v.name) + '-up' : '',
        modeHelp: this.nx ? NX_MODE_HELP[v.mode] || '' : '',
        remove: () => setL((l) => l.filter((_, a) => a !== j)),
        addNic: () =>
          setL((l) => {
            const all = l.flatMap((w) => w.nics.map((n) => n.nic));
            let i = 0;
            while (all.includes('eth' + i)) i++;
            l[j].nics.push({ nic: 'eth' + i, sw: '' });
            return l;
          }),
        note:
          /LACP/.test(v.mode) && sws.length > 1
            ? 'LACP across ' + sws.map(name).join(' and ') + ': they must run as one MLAG pair (Arista MLAG, Cisco vPC), with the same port-channel on both.'
            : sws.length === 1 && v.nics.length > 1
              ? 'Every NIC goes to ' + name(sws[0]) + ': that switch is a single point of failure.'
              : v.nics.length === 1
                ? 'A single NIC: ' + v.name + ' stops when its port or switch fails.'
                : '',
        nics: v.nics.map((n, q) => ({
          nic: n.nic,
          nicAl: 'NIC ' + (q + 1) + ' of ' + v.name + ' on every node',
          onNic: (e) =>
            setL((l) => {
              l[j].nics[q].nic = e.target.value.trim().slice(0, 20);
              return l;
            }),
          sw: n.sw,
          swAl: 'Switch of ' + n.nic + ' on every node',
          onSw: (e) =>
            setL((l) => {
              l[j].nics[q].sw = e.target.value;
              return l;
            }),
          rmAl: 'Remove ' + n.nic + ' from every node',
          remove: () =>
            setL((l) => {
              l[j].nics.splice(q, 1);
              return l;
            }),
        })),
      };
    });
    // the ports, node by node
    const cols = L.flatMap((v) => v.nics.map((n) => ({ k: key(v, n), nic: n.nic, sw: name(n.sw) || 'no switch', swId: n.sw, vs: v.name + ', ' + v.mode })));
    const portOf = (x, k) => (s.ports[x.id] || {})[k] || '',
      setP = (id, k, v) => this.setState((z) => ({ ports: { ...z.ports, [id]: { ...z.ports[id], [k]: v } } }));
    const busy = new Map();
    S.elements
      .filter((x) => !ids.has(x.id))
      .forEach((x) => (x.net || []).forEach((v) => v.nics.forEach((n) => n.sw && n.port && busy.set(n.sw + '|' + n.port.trim().toLowerCase(), x.name + ' (' + n.nic + ')'))));
    const count = {};
    nodes.forEach((x) =>
      cols.forEach((co) => {
        const p_ = portOf(x, co.k).trim();
        if (co.swId && p_) {
          const kk = co.swId + '|' + p_.toLowerCase();
          count[kk] = (count[kk] || 0) + 1;
        }
      }),
    );
    const changes = [],
      notes = [];
    const prows = nodes.map((x, ni) => ({
      node: x.name,
      cells: cols.map((co) => {
        const p_ = portOf(x, co.k).trim(),
          kk = co.swId + '|' + p_.toLowerCase(),
          was = (this.first.ports[x.id] || {})[co.k],
          moved = was !== undefined && was.trim() !== p_ && !!was.trim();
        const err = !p_ ? 'Give the port' : !co.swId ? 'Choose the switch above' : count[kk] > 1 ? p_ + ' on ' + co.sw + ' is used twice here' : busy.has(kk) ? 'Already used by ' + busy.get(kk) : '';
        if (moved) changes.push(x.name + ' ' + co.nic + ': ' + was.trim() + ' → ' + p_);
        return {
          port: portOf(x, co.k),
          on: (e) => setP(x.id, co.k, e.target.value.slice(0, 60)),
          al: 'Port of ' + co.nic + ' on ' + x.name,
          err,
          line: err ? '#9b1219' : moved ? '#2a1210' : '#a0827f',
          was: moved ? 'Was ' + was.trim() : '',
          canFill: ni === 0 && nodes.length > 1 && !!p_,
          fillAl: 'Fill down the ports of ' + co.nic,
          fill: () => this.setState((z) => ({ ports: Object.fromEntries(nodes.map((y, yi) => [y.id, { ...z.ports[y.id], [co.k]: portAt(p_, yi) }])) })),
        };
      }),
    }));
    // what changed in the layout, for every node
    const F = this.first.layout,
      fk = new Map(F.flatMap((v) => v.nics.map((n) => [key(v, n), { v, n }])));
    L.forEach((v) => {
      const o = F.find((w) => w.name === v.name);
      if (!o) changes.push('Every node: new ' + v.name + ', ' + v.mode);
      else if (o.mode !== v.mode) changes.push('Every node, ' + v.name + ': ' + o.mode + ' → ' + v.mode);
    });
    F.forEach((o) => {
      if (!L.some((v) => v.name === o.name)) changes.push('Every node: ' + o.name + ' removed');
    });
    cols.forEach((co) => {
      const o = fk.get(co.k);
      if (!o) changes.push('Every node: ' + co.nic + ' added on ' + co.vs.split(',')[0] + ', to ' + co.sw);
      else if (o.n.sw !== co.swId) changes.push('Every node, ' + co.nic + ': ' + (name(o.n.sw) || 'no switch') + ' → ' + co.sw);
    });
    fk.forEach((o, k2) => {
      if (!cols.some((co) => co.k === k2)) changes.push('Every node: ' + o.n.nic + ' removed from ' + o.v.name);
    });
    if (this.diffs.length) changes.push(nOf(this.diffs.length, 'node is', 'nodes are') + ' brought to the same layout as ' + nodes[0].name);
    // the CVMs
    const subOf = (ip) =>
        S.subnets.find((x) => {
          const q = cidrOf(x.cidr);
          return q && isV4(ip) && ip2n(ip) >= q.lo && ip2n(ip) <= q.hi;
        }),
      subName = (id) => {
        const x = S.subnets.find((k2) => k2.id === id);
        return x ? x.name + ' ' + x.cidr : 'no subnet';
      };
    const setC = (k2, o) => this.setState((z) => ({ cvl: z.cvl.map((v, a) => (a === k2 ? { ...v, ...o } : v)) }));
    const ipOf = (x, v, i) => Object.keys(x.roles || {}).find((ip) => x.roles[ip] === v.role) || x.ips[i] || '';
    s.cvl.forEach((v, k2) => {
      const o = this.first.cvl[k2];
      if (o && (o.subnet !== v.subnet || o.vs !== v.vs)) changes.push('Every CVM ' + v.nic + ': ' + subName(o.subnet) + ' on ' + o.vs + ' → ' + subName(v.subnet) + ' on ' + v.vs);
    });
    s.cvl.forEach((v) => {
      const w = L.find((z) => z.name === v.vs);
      if (w && /backplane/i.test(v.role) && w.nics.length < 2) notes.push('The backplane (' + v.nic + ') goes through ' + v.vs + ', which has a single NIC.');
    });
    const addrs = this.cvms.map(({ x, host }) => {
      const bad = (host ? [] : [x.name + ' is linked to no node: link it to its node in its form first'])
        .concat(
          s.cvl.map((v, i) => {
            const ip = ipOf(x, v, i),
              sb = subOf(ip);
            return !ip ? v.nic + ' has no ' + v.role + ' address' : v.subnet && (!sb || sb.id !== v.subnet) ? ip + ' is not in ' + subName(v.subnet) : '';
          }),
        )
        .filter(Boolean);
      return { cvm: x.name, host: host ? host.name : 'unknown node', text: s.cvl.map((v, i) => v.nic + ' ' + (ipOf(x, v, i) || '?')).join(', '), err: bad.join('. ') };
    });
    const cvBad = s.cvl.some((v) => !v.subnet || !v.vs || !L.some((w) => w.name === v.vs)) || addrs.some((a) => a.err);
    const bad = prows.reduce((n, r) => n + r.cells.filter((x) => x.err).length, 0) + (L.some((v) => !v.name || v.nics.some((n) => !n.nic || !n.sw)) ? 1 : 0) + (cvBad ? 1 : 0);
    return {
      name: c.name,
      back: () => {
        S.compId = c.id;
      },
      hasNodes: nodes.length > 0,
      none: nodes.length ? '' : 'Its nodes have no network yet. Give one to a node, or make the cluster with New cluster.',
      subtitle: 'The layout is the same on every node: set it once. Then only the ports differ. The CVMs share one layout too.',
      layoutHelp: 'Its vswitches, their bond mode, and the switch of each NIC, for all ' + nOf(nodes.length, 'node', 'nodes') + ' at once.',
      layout,
      modes: this.nx ? NX_MODES.map(([v, t]) => ({ v, t })) : MODES.map((m) => ({ v: m, t: m })),
      switches,
      addVs: () =>
        setL((l) => {
          let i = 0;
          while (l.some((w) => w.name === 'vs' + i)) i++;
          const all = l.flatMap((w) => w.nics.map((n) => n.nic));
          let e = 0;
          while (all.includes('eth' + e)) e++;
          l.push({
            name: 'vs' + i,
            use: '',
            mode: this.nx ? 'active-backup' : 'Active-backup',
            stop: false,
            bond: 'br' + i + '-up',
            nics: [
              { nic: 'eth' + e, sw: '' },
              { nic: 'eth' + (e + 1), sw: '' },
            ],
          });
          return l;
        }),
      cols,
      prows,
      hasDiff: this.diffs.length > 0,
      diffTitle: 'The nodes differ today. Saving gives them all the layout of ' + (nodes[0] || {}).name + ', shown below:',
      diffs: this.diffs,
      cv: {
        on: this.cvms.length > 0,
        help: 'Each NIC of the CVMs goes to the same subnet, through the same vswitch of its node, on every CVM. Only their addresses differ.',
        rows: s.cvl.map((v, k2) => ({
          nic: v.nic,
          role: v.role,
          sub: v.subnet,
          onSub: (e) => setC(k2, { subnet: e.target.value }),
          subAl: 'Subnet of ' + v.nic + ' on every CVM',
          vs: v.vs,
          onVs: (e) => setC(k2, { vs: e.target.value }),
          vsAl: 'vswitch of ' + v.nic + ' on every CVM',
        })),
        hasInt: !!this.nx,
        intNic: 'eth1',
        intRole: 'Internal, always there',
        intNet: '192.168.5.0/24, on virbr0',
        intWhat:
          'Every CVM: 192.168.5.2 and 192.168.5.254. Its host: 192.168.5.1. Only between a CVM and its own host, never on your network: the same on every node, never removed, never a conflict.',
        subnets: S.subnets.map((x) => ({ id: x.id, name: x.name + ' ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') })),
        vss: L.map((w) => ({ v: w.name, t: w.name + (this.nx ? ' (' + brOf(w.name) + ')' : '') + (w.use ? ', ' + w.use : '') + ', ' + w.mode })),
        addrs,
      },
      notes,
      hasNotes: notes.length > 0,
      changes,
      hasChanges: changes.length > 0,
      changesTitle: nOf(changes.length, 'change', 'changes') + ' to save',
      errText: bad ? 'Some fields need a fix before saving: they are in red.' : '',
      cantSave: !!bad || !changes.length,
      saveLabel: changes.length ? 'Save ' + nOf(changes.length, 'change', 'changes') : 'Nothing changed',
      busy: !!s.busy,
      save: async () => {
        if (readOnly()) return roToast();
        if (bad || !changes.length || s.busy) return;
        const net = (x) =>
          L.map((v) => ({ name: v.name, use: v.use, bond: v.bond || '', mode: v.mode, stop: !!v.stop, nics: v.nics.map((n) => ({ nic: n.nic, sw: n.sw, port: portOf(x, key(v, n)).trim() })) }));
        const body = {
          nodes: Object.fromEntries(nodes.map((x) => [x.id, net(x)])),
          cvms: Object.fromEntries(this.cvms.filter((k2) => k2.host).map(({ x }) => [x.id, s.cvl.map((v, i) => ({ nic: v.nic, role: v.role, ip: ipOf(x, v, i), subnet: v.subnet, vs: v.vs }))])),
        };
        this.setState({ busy: true });
        const d = await act('PUT', '/api/clusters/' + c.id + '/network', body, nOf(changes.length, 'change', 'changes') + ' saved on ' + c.name);
        if (!d) return this.setState({ busy: false });
        S.compId = c.id;
        go(compHref(c.id));
      },
    };
  }
}
// ---------- IT demands. Admins design forms and publish them; people send demands; a manager approves first when the form asks;
// a team takes the demand, writes to the person and marks it done. The server checks every answer again: this code only helps to fill.
const DEM = () => S.dem;
const DEM_ST = {
  wait: ['Waiting for a manager', '#fff4d6', '#4a2f00'],
  todo: ['Waiting for the team', '#e3e9ff', '#1b2f99'],
  doing: ['In progress', '#2346e8', '#ffffff'],
  done: ['Done', '#dff3e4', '#14532d'],
  refused: ['Refused', '#fde2e1', '#7a1712'],
  cancelled: ['Cancelled', '#eef1f8', '#55607f'],
};
const DEM_DATA = {
  envs: 'Environments',
  ahv: 'AHV clusters',
  subnets: 'Subnets',
  kind: 'Components of a type',
  comps: 'All components',
  servers: 'Servers of Environments',
  projects: 'Projects',
  teams: 'Teams',
};
const DEM_KINDS = [
  ['text', 'Short text', 'Aa'],
  ['long', 'Long text', '¶'],
  ['number', 'Number', '12'],
  ['date', 'Date', '▦'],
  ['list', 'List', '▾'],
  ['multi', 'Several choices', '☰'],
  ['yesno', 'Yes or no', '✓'],
  ['table', 'Table', '⊞'],
  ['heading', 'Heading', 'H'],
  ['help', 'Help text', 'i'],
];
const DEM_KIND_NAME = Object.fromEntries(DEM_KINDS.map(([k, n]) => [k, n]));
const DEM_ICONS = { net: 'Network', fw: 'Firewall', dns: 'DNS', vm: 'Virtual machine', app: 'Solution', key: 'Account or key', db: 'Database', disk: 'Storage', other: 'Other' };
const DEM_INPUTS = ['text', 'long', 'number', 'date', 'list', 'multi', 'yesno', 'table'];
const demIcon = (k) => Object.fromEntries(Object.keys(DEM_ICONS).map((x) => ['i_' + x, x === (DEM_ICONS[k] ? k : 'other')]));
const demWhen = (ms) => {
  const d = new Date(ms);
  return dateText(ms) + ' ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
};

// The choices of a list from IT Factory data, as the server gives them to this person (routes/demands.py, choices()).
function demChoices(data, of) {
  const byName = (a, b) => a.t.toLowerCase().localeCompare(b.t.toLowerCase());
  const els = (keep) => S.elements.filter(keep).map((e) => ({ v: e.id, t: e.name }));
  if (data === 'envs') return S.envNames.map((e) => ({ v: e, t: e }));
  if (data === 'servers') return S.servers.map((x) => ({ v: x.id, t: x.f + ', ' + x.env }));
  if (data === 'ahv') {
    const on = new Set(
      BK()
        .clusters.filter((c) => c.on)
        .map((c) => c.id),
    );
    return els((e) => e.kind === 'AHV cluster' && (of !== 'booking' || on.has(e.id)));
  }
  if (data === 'kind') return els((e) => (e.kind || '').toLowerCase() === (of || '').toLowerCase());
  if (data === 'comps') return els(() => true);
  if (data === 'subnets') return S.subnets.map((x) => ({ v: x.id, t: x.name + ', ' + x.cidr + (x.vlan ? ', VLAN ' + x.vlan : '') }));
  if (data === 'projects') return S.projects.map((p) => ({ v: p.id, t: p.title })).sort(byName);
  if (data === 'teams') return S.teams.map((t) => ({ v: t.id, t: t.name })).sort(byName);
  return [];
}
const demOpts = (f) =>
  f.src === 'ado'
    ? demChoices(f.data, f.of)
    : (f.opts || [])
        .map((o) => o.trim())
        .filter(Boolean)
        .map((o) => ({ v: o, t: o }));

// Whether a field is shown, from its "show when" rule, with the answers of the fields shown above it (as the server decides).
function demShown(f, vis) {
  const w = f.when;
  if (!w) return true;
  const v = vis[w.f],
    text = Array.isArray(v) ? v.join(', ') : v === true ? 'yes' : v === false ? 'no' : String(v ?? '');
  if (w.op === 'set') return !!text;
  if (w.op === 'unset') return !text;
  const want = (w.v || '').toLowerCase(),
    same = text.toLowerCase() === want || (Array.isArray(v) && v.some((x) => String(x).toLowerCase() === want));
  return w.op === 'is' ? same : !same;
}
const demEmpty = (f, v) => v === undefined || v === null || v === '' || (Array.isArray(v) && (f.kind !== 'table' ? !v.length : !v.some((r) => Object.values(r).some((x) => String(x).trim()))));
const demStart = (fields) => {
  const a = {};
  fields.forEach((f) => {
    if (f.default !== undefined && f.default !== '') a[f.id] = f.default;
    if (f.kind === 'table') a[f.id] = [{}];
  });
  return a;
};

// The fields as people fill them: one object per field for the templates (the same markup in IT demands and in the admins' preview).
function demFieldVals(prefix, fields, ans, set, errs) {
  const vis = {},
    out = [];
  fields.forEach((f) => {
    if (!demShown(f, vis)) return;
    const input = DEM_INPUTS.includes(f.kind),
      v = ans[f.id];
    if (input && !demEmpty(f, v)) vis[f.id] = v;
    const domId = prefix + f.id,
      err = (errs && errs[f.id]) || '',
      helpId = f.help ? domId + '-h' : '',
      errId = err ? domId + '-e' : '';
    const x = {
      key: f.id,
      domId,
      label: f.label,
      help: input || f.kind === 'heading' ? f.help : '',
      helpId,
      err,
      errId,
      desc: [helpId, errId].filter(Boolean).join(' ') || undefined,
      bad: !!err,
      req: !!f.req,
      optional: input && !f.req,
      ado: f.src === 'ado',
      isHeading: f.kind === 'heading',
      isHelp: f.kind === 'help',
      value: v ?? '',
      onValue: (e) => set(f.id, e.target.value),
    };
    if (f.kind === 'help') x.help = f.help;
    const opts = ['list', 'multi'].includes(f.kind) ? demOpts(f) : [];
    if (['text', 'long', 'number', 'date'].includes(f.kind) || f.kind === 'list') {
      x.isPlain = true;
      x.maxLen = f.kind === 'text' ? Math.min(200, f.max || 200) : f.kind === 'long' ? Math.min(4000, f.max || 4000) : undefined;
      if (f.kind === 'list' && f.new && f.src !== 'ado') Object.assign(x, { isCombo: true, listId: domId + '-dl', opts });
      else if (f.kind === 'list') Object.assign(x, { isSelect: true, opts: [{ v: '', t: opts.length ? 'Choose…' : 'Nothing to choose from yet' }].concat(opts) });
      else x['is' + { text: 'Text', long: 'Long', number: 'Number', date: 'Date' }[f.kind]] = true;
    }
    if (f.kind === 'multi') {
      const now = Array.isArray(v) ? v : [];
      Object.assign(x, {
        isGroup: true,
        isMulti: true,
        noChoice: opts.length ? '' : 'Nothing to choose from yet.',
        checks: opts.map((o, i) => ({ id: domId + '-' + i, t: o.t, on: now.includes(o.v), toggle: () => set(f.id, now.includes(o.v) ? now.filter((y) => y !== o.v) : now.concat(o.v)) })),
      });
    }
    if (f.kind === 'yesno') Object.assign(x, { isGroup: true, isYesno: true, yes: v === true, no: v === false, pickYes: () => set(f.id, true), pickNo: () => set(f.id, false) });
    if (f.kind === 'table') {
      const rows = Array.isArray(v) && v.length ? v : [{}],
        most = f.rows || 10;
      const setCell = (i, col, val) =>
        set(
          f.id,
          rows.map((r, j) => (j === i ? { ...r, [col]: val } : r)),
        );
      Object.assign(x, {
        isGroup: true,
        isTable: true,
        cols: f.cols.map((k) => ({ t: k.label })),
        full: rows.length >= most,
        rowsLeft: rows.length + ' of ' + most + ' rows',
        addRow: () => set(f.id, rows.concat({})),
        rows: rows.map((r, i) => ({
          aria: 'Remove row ' + (i + 1) + ' of ' + f.label,
          remove: () => set(f.id, rows.length > 1 ? rows.filter((_, j) => j !== i) : [{}]),
          cells: f.cols.map((k) => ({
            aria: k.label + ', row ' + (i + 1),
            value: r[k.id] ?? '',
            onValue: (e) => setCell(i, k.id, e.target.value),
            isList: k.kind === 'list',
            isInput: k.kind !== 'list',
            mode: k.kind === 'number' ? 'decimal' : 'text',
            opts: [{ v: '', t: '' }].concat((k.opts || []).map((o) => ({ v: o, t: o }))),
          })),
        })),
      });
    }
    out.push(x);
  });
  return out;
}

// What is sent: the answers of the fields shown, in the types the server expects. Also the first missing answers, to show them in place.
function demAnswers(fields, ans) {
  const vis = {},
    out = {},
    errs = {};
  fields.forEach((f) => {
    if (!demShown(f, vis) || !DEM_INPUTS.includes(f.kind)) return;
    let v = ans[f.id];
    if (f.kind === 'table') v = (Array.isArray(v) ? v : []).filter((r) => Object.values(r).some((x) => String(x).trim()));
    if (typeof v === 'string') v = v.trim();
    if (demEmpty(f, v)) {
      if (f.req) errs[f.id] = 'This answer is needed.';
      return;
    }
    vis[f.id] = v;
    out[f.id] = v;
  });
  return { out, errs };
}

class Demands extends Base {
  state = { tab: 'forms', fill: null, ans: {}, errs: {}, needed: '', project: '', open: null, note: '', msg: '', cDel: false, busy: false, q: '', sendErr: '', gv: null };
  componentDidMount() {
    if (S.demOpen) {
      this.setState({ open: S.demOpen, tab: 'mine' });
      S.demOpen = null;
    }
  }
  renderVals() {
    const s = this.state,
      D = DEM(),
      admin = S.role === 'Admin',
      guard = (f) => () => (readOnly() ? roToast() : f());
    const toApprove = D.list.filter((d) => d.canApprove),
      toAnswer = D.list.filter((d) => d.canWork && (d.myTeam || !d.team || admin));
    const views = [
      ['forms', 'Forms'],
      ['mine', 'My demands'],
    ]
      .concat(S.manager || toApprove.length ? [['approve', 'To approve' + (toApprove.length ? ' (' + toApprove.length + ')' : '')]] : [])
      .concat(S.myTeams.length || admin ? [['answer', 'To answer' + (toAnswer.length ? ' (' + toAnswer.length + ')' : '')]] : [])
      .concat(admin ? [['all', 'All']] : []);
    const pickTab = (k) => this.setState({ tab: k, fill: null, open: null });
    const out = {
      tabs: views.map(([k, name]) => ({ name, on: s.tab === k, bg: s.tab === k ? '#ffffff' : 'transparent', fw: s.tab === k ? 600 : 500, pick: () => pickTab(k) })),
      tLists: !s.fill && !s.open,
      tFill: !!s.fill,
      tOne: !!s.open && !s.fill,
      back: () => this.setState({ fill: null, open: null, note: '', msg: '', cDel: false, sendErr: '' }),
      q: s.q,
      onQ: (e) => this.setState({ q: e.target.value }),
    };
    if (out.tLists) {
      out.tForms = s.tab === 'forms';
      out.tList = !out.tForms;
      if (out.tForms) {
        const A = D.subnetAsk || {},
          built = A.on
            ? [
                {
                  id: '',
                  builtIn: 'SubnetAsk',
                  name: 'Ask for a subnet',
                  cat: 'Network',
                  icon: 'net',
                  team: A.teamName,
                  approve: A.approve,
                  time: A.time,
                  descr: 'A free subnet, already on the switches, for your VMs. On one site, or stretched across two.',
                },
              ]
            : [];
        // 2.5a: what IT operations offers: a security policy, a storage container, copies
        for (const f of D.opsAsk || []) built.push({ id: '', builtIn: 'OpsAsk/' + f.kind, name: f.name, cat: f.cat, icon: f.icon, team: '', approve: true, time: f.time, descr: f.descr });
        const q = s.q.trim().toLowerCase(),
          hit = built.concat(D.forms).filter((f) => !q || (f.name + ' ' + f.descr + ' ' + f.cat).toLowerCase().includes(q));
        const cats = uniq(hit.map((f) => f.cat)).sort((a, b) => (a === 'Other') - (b === 'Other') || a.localeCompare(b));
        out.cats = cats.map((name) => ({
          name,
          forms: hit
            .filter((f) => f.cat === name)
            .map((f) => ({
              ...demIcon(f.icon),
              name: f.name,
              descr: f.descr,
              team: 'Answered by ' + (f.team || 'the admins'),
              approve: f.approve,
              time: f.time,
              aria: 'Ask with the form ' + f.name,
              pick: f.builtIn ? guard(() => go(f.builtIn)) : guard(() => this.setState({ fill: f.id, ans: demStart(f.fields), errs: {}, needed: '', project: '', sendErr: '' })),
            })),
        }));
        out.noForms = D.forms.length || built.length ? (hit.length ? '' : 'No form matches.') : 'No form yet. The admins publish them in Administration, IT demand forms.';
      } else {
        const list = { mine: D.list.filter((d) => d.mine), approve: toApprove, answer: toAnswer, all: D.list }[s.tab] || [];
        out.listName = { mine: 'My demands', approve: 'To approve', answer: 'To answer', all: 'All demands' }[s.tab];
        out.listNote =
          {
            approve: 'Demands that wait for a manager. Nobody approves their own.',
            answer: 'Demands for your teams. Take one, write to the person, and mark it done.',
            all: 'Every demand, as an admin sees them.',
          }[s.tab] || '';
        out.rows = list.map((d) => {
          const [st, bg, fg] = DEM_ST[d.st] || DEM_ST.wait;
          return {
            ...demIcon(d.icon),
            title: d.num + ' · ' + d.form,
            st,
            stBg: bg,
            stFg: fg,
            sub: (d.mine ? 'Asked' : 'Asked by ' + d.whoName) + ' on ' + demWhen(d.at) + ' · ' + (d.team || 'the admins') + (d.needed ? ' · needed by ' + isoText(d.needed) : ''),
            open: () => this.setState({ open: d.id, note: '', msg: '', cDel: false }),
          };
        });
        out.noRows = list.length
          ? ''
          : { mine: 'You have not asked anything yet. Choose a form in Forms.', approve: 'Nothing to approve.', answer: 'Nothing to answer.', all: 'No demand yet.' }[s.tab];
      }
    }
    if (out.tFill) Object.assign(out, this.fillVals(guard));
    if (out.tOne) Object.assign(out, this.oneVals(guard));
    return out;
  }
  fillVals(guard) {
    const s = this.state,
      f = DEM().forms.find((x) => x.id === s.fill);
    if (!f) return { tFill: false, tLists: true };
    const put = (id, v) => this.setState({ ans: { ...this.state.ans, [id]: v }, errs: { ...this.state.errs, [id]: '' }, sendErr: '' });
    return {
      fill: {
        name: f.name,
        sub: f.descr,
        after: (f.approve ? 'A manager approves it first, then ' : 'Then ') + (f.team || 'the admins') + ' answer' + (f.team ? 's' : '') + (f.time ? ', usually in ' + f.time : '') + '.',
      },
      items: demFieldVals('dm-f-', f.fields, s.ans, put, s.errs),
      needed: s.needed,
      onNeeded: (e) => this.setState({ needed: e.target.value }),
      project: s.project,
      onProject: (e) => this.setState({ project: e.target.value }),
      projects: [{ v: '', t: 'No project' }].concat(demChoices('projects')),
      busy: s.busy,
      sendErr: s.sendErr,
      send: guard(async () => {
        const { out, errs } = demAnswers(f.fields, s.ans);
        if (Object.keys(errs).length) {
          this.setState({ errs, sendErr: 'Some answers are needed: see the fields marked.' });
          const first = document.getElementById('dm-f-' + Object.keys(errs)[0]);
          if (first) first.focus();
          return;
        }
        this.setState({ busy: true });
        try {
          const d = await call('POST', '/api/demands', { form: f.id, answers: out, needed: s.needed || null, project: s.project });
          if (d.state) set(d.state);
          this.setState({ busy: false, fill: null, open: d.id, tab: 'mine' });
          toast('Sent: ' + d.num);
        } catch (e) {
          this.setState({ busy: false, sendErr: e.message });
        }
      }),
    };
  }
  // While its automation runs, the open demand is read again every 2 seconds.
  // 2.2, Ask for a subnet: the free subnets that fit, the smallest first; the others by hand. Read when the demand opens.
  // 2.2: where the subnet was created in Prism, cluster by cluster; Create in Prism again where it failed
  prismVals(d, guard) {
    const rows = (d.ask && d.ask.prism) || [];
    if (!rows.length) return { inPrism: false };
    const busy = rows.some((r) => r.state === 'waiting' || r.state === 'running'),
      failed = rows.filter((r) => r.state === 'failed');
    this.follow(busy);
    const W = {
      waiting: ['Waiting', '#eef1f8', '#55607f'],
      running: ['Creating…', '#e3e9ff', '#101a3a'],
      created: ['Created', '#dff3e4', '#14532d'],
      exists: ['Already there', '#dff3e4', '#14532d'],
      failed: ['Not created', '#fde2e1', '#7a1712'],
    };
    return {
      inPrism: true,
      prismRows: rows.map((r) => ({
        name: r.name,
        where: r.region + (r.pc ? ' · ' + r.pc : ''),
        st: W[r.state][0],
        stBg: W[r.state][1],
        stFg: W[r.state][2],
        detail: r.detail,
      })),
      prismBusy: busy ? 'Prism Central is working on it. This page follows it.' : '',
      canAgain: !busy && failed.length > 0 && d.canTeam,
      againLabel: 'Create in Prism again on ' + failed.map((r) => r.name).join(', '),
      again: guard(() => act('POST', '/api/demands/' + d.id + '/subnet/prism', { clusters: failed.map((r) => r.cl) }, 'Prism Central is asked again')),
    };
  }
  giveVals(d, guard) {
    if (!d.ask || d.ask.op || !d.canWork) return { give: false };
    const g = this.state.gv;
    if (!g || g.id !== d.id) {
      this.loadGive(d.id);
      return { give: true, giveLoading: true, giveOpts: [], giveOthers: [], giveHand: false };
    }
    if (!g.data) return { give: true, giveLoading: !g.err, giveErr: g.err || '', giveOpts: [], giveOthers: [] };
    const up = (o) => this.setState({ gv: { ...g, ...o } });
    const inPrism = (g.data.prism || []).filter((t) => t.ok && (g.pr || {})[t.id]);
    const all = g.data.fits.concat(g.hand ? g.data.others : []),
      sel = all.find((x) => x.id === g.pick) || g.data.fits[0] || null;
    const row = (x, other) => ({
      id: 'dg-' + x.id,
      on: !!sel && sel.id === x.id,
      pick: () => up({ pick: x.id, name: g.name || '' }),
      head: (x.vlan ? 'VLAN ' + x.vlan + ' · ' : '') + x.cidr,
      tag: other ? 'By hand' : x.best ? 'Smallest that fits' : x.room >= g.data.need * 4 ? 'Larger than needed' : 'Fits',
      tagBg: other ? '#fff4d6' : x.best ? '#dff3e4' : '#eef1f8',
      line: nOf(x.room, 'address', 'addresses') + (x.gw ? ' · gateway ' + x.gw : '') + (x.st ? ' · stretched: ' + andList(x.sites) + (x.how ? ', ' + x.how : '') : ' · one site'),
      reach: x.reach.length ? 'Reaches ' + x.reach.join(', ') : 'Not used on a cluster yet',
      border: !!sel && sel.id === x.id ? '#2346e8' : '#dce1ee',
      bg: !!sel && sel.id === x.id ? '#f3f6ff' : '#ffffff',
    });
    const team = d.team || 'The admins';
    return {
      give: true,
      giveLoading: false,
      giveErr: g.err || '',
      giveIntro:
        'Free ' + (d.ask.st ? 'stretched' : 'one-site') + ' subnets of ' + d.ask.env + ' that reach every cluster asked, with room for about ' + g.data.need + ' addresses. The smallest comes first.',
      giveOpts: g.data.fits.map((x) => row(x, false)),
      giveNone: g.data.fits.length ? '' : 'No free subnet fits. Mark one free in Administration, Network, Free subnets, or choose one by hand.',
      giveOthers: g.hand ? g.data.others.map((x) => row(x, true)) : [],
      giveHand: g.hand,
      canHand: g.data.others.length > 0,
      toggleHand: () => up({ hand: !g.hand }),
      handLabel: g.hand ? 'Hide the other free subnets' : 'Choose another free subnet by hand (' + g.data.others.length + ')',
      giveName: g.name ?? '',
      onGiveName: (e) => up({ name: e.target.value.slice(0, 40) }),
      ownerAsker: g.owner === 'asker',
      ownerTeam: g.owner === 'team',
      ownerAll: g.owner === 'all',
      pickAsker: () => up({ owner: 'asker' }),
      pickTeam: () => up({ owner: 'team' }),
      pickAll: () => up({ owner: 'all' }),
      askerName: d.whoName,
      teamOwner: team,
      cantGive: !sel || !(g.name || '').trim(),
      giveLabel: sel ? 'Give ' + (sel.vlan ? 'VLAN ' + sel.vlan : sel.cidr) + (inPrism.length ? ' and create it in Prism on ' + inPrism.map((t) => t.name).join(', ') : '') : 'Give it',
      prismTargets: (g.data.prism || []).map((t) => ({
        domId: 'dg-p-' + t.id,
        name: t.name,
        where: t.region + (t.pc ? ' · through ' + t.pc : ''),
        on: !!(g.pr || {})[t.id] && t.ok,
        off: !t.ok,
        why: t.why,
        toggle: () => up({ pr: { ...(g.pr || {}), [t.id]: !(g.pr || {})[t.id] } }),
      })),
      hasPrism: (g.data.prism || []).length > 0,
      showPool: g.data.pool && inPrism.length > 0,
      poolFrom: g.pf || (sel && sel.pool ? sel.pool[0] : ''),
      poolTo: g.pt || (sel && sel.pool ? sel.pool[1] : ''),
      onPoolFrom: (e) => up({ pf: e.target.value.trim() }),
      onPoolTo: (e) => up({ pt: e.target.value.trim() }),
      poolHelp: sel ? 'Inside ' + sel.cidr + ', without the gateway' + (sel.gw ? ' ' + sel.gw : '') + '. The VMs of each cluster get their address from it.' : '',
      giveIt: guard(async () => {
        if (!sel) return;
        const other = !g.data.fits.some((x) => x.id === sel.id),
          pool = g.data.pool && inPrism.length ? { poolFrom: g.pf || (sel.pool || [])[0] || '', poolTo: g.pt || (sel.pool || [])[1] || '' } : {};
        try {
          const r = await call('POST', '/api/demands/' + d.id + '/subnet', { subnet: sel.id, name: (g.name || '').trim(), owner: g.owner, byHand: other, prism: inPrism.map((t) => t.id), ...pool });
          if (r.state) set(r.state);
          toast('Given: ' + sel.cidr + '. The demand is done.');
          this.setState({ gv: null });
        } catch (e) {
          up({ err: e.message });
        }
      }),
    };
  }
  async loadGive(id) {
    if (this.giveBusy === id) return;
    this.giveBusy = id;
    try {
      const data = await call('GET', '/api/demands/' + id + '/subnets');
      const d = DEM().list.find((x) => x.id === id);
      const what = d ? (d.answers.find((a) => a.f === 'what') || {}).show || '' : '';
      const name = what
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '')
        .slice(0, 40);
      const pr = Object.fromEntries((data.prism || []).filter((t) => t.ok).map((t) => [t.id, true]));
      this.setState({ gv: { id, data, pick: (data.fits[0] || {}).id || '', name, owner: 'asker', hand: false, err: '', pr, pf: '', pt: '' } });
    } catch (e) {
      this.setState({ gv: { id, data: null, err: e.message } });
    }
    this.giveBusy = null;
  }
  follow(on) {
    if (!on || this.timer) return;
    this.timer = setTimeout(async () => {
      this.timer = null;
      await load();
    }, 2000);
  }
  componentWillUnmount() {
    clearTimeout(this.timer);
    this.timer = null;
  }
  oneVals(guard) {
    const s = this.state,
      d = DEM().list.find((x) => x.id === s.open);
    if (!d) return { tOne: false, tLists: true };
    this.follow(d.running);
    const [st, bg, fg] = DEM_ST[d.st] || DEM_ST.wait,
      live = ['wait', 'todo', 'doing'].includes(d.st);
    const refusedByMgr = d.st === 'refused' && d.log.some((e) => e[2].startsWith('Refused by the manager'));
    const keys = ['sent'].concat(d.approve ? ['mgr'] : []).concat(['team', 'done']);
    const at =
      d.st === 'wait'
        ? 'mgr'
        : d.st === 'todo' || d.st === 'doing'
          ? 'team'
          : d.st === 'done'
            ? 'end'
            : refusedByMgr
              ? 'mgr'
              : d.st === 'refused'
                ? 'team'
                : keys[Math.min(keys.length - 2, keys.indexOf(d.approve && !d.mgrName ? 'mgr' : 'team'))];
    const cur = at === 'end' ? keys.length : keys.indexOf(at);
    const names = { sent: 'Sent', mgr: 'Manager approves', team: d.team || 'The admins', done: 'Done' };
    const subs = (k, i) =>
      k === 'sent'
        ? demWhen(d.at)
        : i < cur
          ? (k === 'mgr' ? d.mgrName : k === 'team' ? d.takerName : demWhen(d.changed)) || 'Done'
          : i === cur
            ? d.st === 'refused'
              ? 'Refused'
              : d.st === 'cancelled'
                ? 'Cancelled'
                : k === 'team' && d.takerName
                  ? 'Taken by ' + d.takerName
                  : 'Now'
            : 'Next';
    const steps = keys.map((k, i) => {
      const done = i < cur || k === 'sent' || (k === 'done' && d.st === 'done'),
        now = i === cur && !done,
        stop = now && (d.st === 'refused' || d.st === 'cancelled');
      return {
        name: names[k],
        sub: k === 'done' && d.st === 'done' ? demWhen(d.changed) : subs(k, i),
        bg: stop ? (d.st === 'refused' ? '#fde2e1' : '#eef1f8') : done ? '#dff3e4' : now ? '#2346e8' : '#eef1f8',
        fg: stop ? (d.st === 'refused' ? '#7a1712' : '#55607f') : done ? '#14532d' : now ? '#ffffff' : '#55607f',
      };
    });
    const proj = d.project ? (S.projects.find((p) => p.id === d.project) || {}).title : '';
    const answers = d.answers.map((a) =>
      a.kind === 'table'
        ? { label: a.label, isTable: true, cols: a.cols.map((k) => k.label), rows: a.v.map((r) => a.cols.map((k) => String(r[k.id] ?? ''))) }
        : { label: a.label, text: true, show: a.show },
    );
    const post = (path, body, ok) => act('POST', '/api/demands/' + d.id + '/' + path, body, ok),
      note = s.note.trim();
    return {
      o: {
        title: d.num + ' · ' + d.form,
        st,
        stBg: bg,
        stFg: fg,
        steps,
        answers,
        sub: 'Asked by ' + d.whoName + ' on ' + demWhen(d.at) + (proj ? ' · Project ' + proj : '') + (d.needed ? ' · Needed by ' + isoText(d.needed) : ''),
        reasonTitle: d.st === 'done' ? 'Answer of ' + (d.team || 'the admins') : 'Reason of the refusal',
        reasonText: d.st === 'done' || d.st === 'refused' ? d.reason : '',
        reasonBg: d.st === 'done' ? '#dff3e4' : '#fde2e1',
        events: d.log.filter((e) => e[3] !== 'msg').map((e) => demWhen(Date.parse(e[0])) + ', ' + e[1] + ': ' + e[2]),
        msgs: d.log.filter((e) => e[3] === 'msg').map((e) => ({ who: e[1] + ' · ' + demWhen(Date.parse(e[0])), text: e[2] })),
        noMsg: !d.log.some((e) => e[3] === 'msg'),
        canApprove: d.canApprove,
        canWork: d.canWork,
        canTake: d.canWork && d.st === 'todo',
        teamTitle: d.team || 'The admins',
        canCancel: d.mine && live,
        ...demAutoVals(d, s.rerun === d.id),
        ...this.giveVals(d, guard),
        ...this.prismVals(d, guard),
        ops: !!(d.ask && d.ask.op) && d.canWork && S.role === 'Admin',
        openOps: () => go('Operations/' + (d.ask || {}).op + '/' + d.id),
      },
      note: s.note,
      onNote: (e) => this.setState({ note: e.target.value }),
      noNote: !note,
      msg: s.msg,
      onMsg: (e) => this.setState({ msg: e.target.value }),
      noMsg: !s.msg.trim(),
      approve: guard(async () => {
        if (await post('approve', undefined, 'Approved: the team can start')) this.setState({ note: '' });
      }),
      refuse: guard(async () => {
        if (!note) return toast('Give the reason first');
        if (await post('refuse', { text: note }, 'Refused')) this.setState({ note: '' });
      }),
      take: guard(() => post('take', undefined, 'It is yours')),
      run: guard(async () => {
        if (d.runs.some((r) => !r.dry) && s.rerun !== d.id) return this.setState({ rerun: d.id });
        this.setState({ rerun: '' });
        if (await post('run', { dry: false, ...typedBody(s, 'd') }, 'Automation started')) this.setState({ dPass: '' });
      }),
      dryRun: guard(async () => {
        if (await post('run', { dry: true, ...typedBody(s, 'd') }, 'Dry run started: nothing that writes is sent')) this.setState({ dPass: '' });
      }),
      dVault: s.dSign !== 'typed',
      dTyped: s.dSign === 'typed',
      pickVault: () => this.setState({ dSign: 'vault', dPass: '' }),
      pickTyped: () => this.setState({ dSign: 'typed' }),
      dKind: s.dKind || 'directory',
      onKind: (e) => this.setState({ dKind: e.target.value }),
      dLogin: s.dLogin || '',
      dLoginPh: typedPh(s.dKind),
      onLogin: (e) => this.setState({ dLogin: e.target.value }),
      dPass: s.dPass || '',
      onPass: (e) => this.setState({ dPass: e.target.value }),
      done: guard(async () => {
        if (await post('done', { text: note }, 'Marked done')) this.setState({ note: '' });
      }),
      sendMsg: guard(async () => {
        if (!s.msg.trim()) return;
        if (await post('messages', { text: s.msg.trim() }, 'Message sent')) this.setState({ msg: '' });
      }),
      cancelLabel: s.cDel ? 'Click again to cancel the demand' : 'Cancel the demand',
      cancel: guard(async () => {
        if (!s.cDel) return this.setState({ cDel: true });
        await post('cancel', undefined, 'Demand cancelled');
        this.setState({ cDel: false });
      }),
    };
  }
}

// The automation of a demand (1.9b): what it calls, the Run button, and each run with its steps.
// 2.0b: what a step of automation does to the other system, and what a dry run does with it (as automation.kind and automation._dry)
const autoDry = (st) => {
  if (st.how === 'http' && st.method === 'GET') return 'send';
  if (['check', 'skip', 'send'].includes(st.dry) && !(st.dry === 'send' && st.how !== 'http')) return st.dry;
  return st.how === 'http' && st.auth === 'none' ? 'skip' : 'check';
};
const autoKind = (st) => {
  if (st.how === 'awx') return 'removed (AWX)'; // a step of 2.1, kept but never run since 2.2
  if (st.how === 'model') return 'creates';
  const m = st.method || 'POST';
  if (m === 'GET' || autoDry(st) === 'send') return 'only reads';
  return { PUT: 'changes', PATCH: 'changes', DELETE: 'deletes' }[m] || (st.auth !== 'none' ? 'creates' : 'sends a message');
};
const KIND_COLORS = {
  'only reads': ['#e3f3ea', '#07452f'],
  creates: ['#e6eefc', '#1d3d99'],
  'sends a message': ['#e6eefc', '#1d3d99'],
  changes: ['#fff0cc', '#6b4300'],
  deletes: ['#fde2e2', '#8f1d1d'],
  'removed (AWX)': ['#fde2e2', '#8f1d1d'],
};
// the steps of a run or a test, for the page: not sent in a dry run is neither a success nor a failure
const runSteps = (list) =>
  (list || []).map((x) => ({
    name: x.name,
    result: (x.result || '').replace(/\.$/, ''),
    mark: x.dry === 'not sent' ? '–' : x.ok ? '✓' : '✕',
    fg: x.dry === 'not sent' ? '#55607f' : x.ok ? '#14532d' : '#7a1712',
    keptText: Object.entries(x.kept || {})
      .map(([k, v]) => k + ' = ' + v)
      .join(', '),
    req: x.req || '',
    answer: x.answer || '',
  }));
// an account typed for one run or test: what the server needs, and the example under the user name
const typedBody = (s, pre) => {
  const typed = s[pre + 'Sign'] === 'typed';
  return { typed, kind: s[pre + 'Kind'] || 'directory', login: typed ? (s[pre + 'Login'] || '').trim() : '', password: typed ? s[pre + 'Pass'] || '' : '' };
};
const typedPh = (kind) => {
  if (kind === 'local') return 'admin';
  const id = String(me() || '')
    .split('|')
    .pop();
  return id.includes('@') ? id : (id || 'jeremie.moreau') + '@emeagso2026.local';
};

function demAutoVals(d, again) {
  if (!d.auto) return { auto: false };
  const when =
    d.autoWhen === 'approved'
      ? 'Runs by itself ' +
        (d.approve ? 'once a manager approves' : 'as soon as it is sent') +
        (d.autoDone ? ', and marks the demand done when every step succeeds.' : '. The team checks the result and marks it done.')
      : 'The team runs it with the button below' + (d.autoDone ? '; the demand is marked done when every step succeeds.' : ', checks the result and marks it done.');
  const st = { ok: ['Succeeded', '#dff3e4', '#14532d'], failed: ['Failed', '#fde2e1', '#7a1712'], running: ['Running', '#eef1f8', '#101a3a'] };
  return {
    auto: true,
    autoWhen: when,
    plan: d.plan || [],
    running: d.running,
    canRun: d.canRun,
    canDry: d.canDry,
    signs: d.signs,
    dryHelp:
      'A dry run sends only what reads: a step that writes is checked with a GET to its address instead, or not sent. It never marks the demand done.' +
      (d.st === 'wait' ? ' It can be done before approval.' : ''),
    runLabel: again ? 'Click again to run it again' : d.runs.filter((r) => !r.dry).length ? 'Run again' : 'Run the automation',
    runs: d.runs
      .slice()
      .reverse()
      .map((r) => {
        const [w, bg, fg] = st[r.state === 'running' && !d.running ? 'failed' : r.state] || st.failed;
        return {
          title:
            (r.dry ? 'Dry run, ' : '') +
            (r.state === 'running' && !d.running ? 'Stopped (IT Factory restarted)' : r.dry ? w.toLowerCase() : w) +
            ', ' +
            demWhen(Date.parse(r.at)) +
            (r.by ? ', ' + r.by : '') +
            (r.typed ? ', as ' + r.typed : ''),
          bg: r.dry && r.state === 'ok' ? '#eef1f8' : bg,
          fg,
          error: r.error || '',
          steps: runSteps(r.steps),
        };
      }),
  };
}

// Examples an admin starts from. Each opens as a draft.
const DEM_EX = [
  // 2.2: no New subnet example any more: Ask for a subnet is built in, and people never type a VLAN or a range
  {
    name: 'Firewall opening',
    cat: 'Network',
    icon: 'fw',
    descr: 'Open ports between two places, for a while or for good.',
    approve: true,
    time: '1 working day',
    fields: [
      { id: 'from', kind: 'text', label: 'From', help: 'An address, a subnet or a name.', req: true },
      { id: 'to', kind: 'text', label: 'To', help: 'An address, a subnet or a name.', req: true },
      {
        id: 'ports',
        kind: 'table',
        label: 'Ports',
        rows: 20,
        req: true,
        cols: [
          { id: 'port', label: 'Port', kind: 'number', opts: [], min: 1, max: 65535 },
          { id: 'proto', label: 'Protocol', kind: 'list', opts: ['TCP', 'UDP'] },
        ],
      },
      { id: 'until', kind: 'date', label: 'Until', help: 'Leave it empty when the opening stays.' },
      { id: 'why', kind: 'long', label: 'Why', req: true, min: 20 },
    ],
  },
  {
    name: 'DNS record',
    cat: 'Network',
    icon: 'dns',
    descr: 'A new name in one of our DNS zones, or a change to one.',
    approve: false,
    time: 'Same day',
    fields: [
      { id: 'zone', kind: 'list', label: 'Zone', src: 'own', opts: ['emeagso2026.local', 'myhomelab.local'], new: true, req: true },
      { id: 'type', kind: 'list', label: 'Type of record', src: 'own', opts: ['A', 'CNAME', 'PTR', 'SRV', 'TXT'], req: true },
      { id: 'name', kind: 'text', label: 'Name', req: true, pattern: '^[A-Za-z0-9_.-]+$', help: 'Only the part before the zone.' },
      { id: 'value', kind: 'text', label: 'Value', req: true, help: 'An address for A, a name for CNAME.' },
      { id: 'why', kind: 'long', label: 'Why' },
    ],
  },
  {
    name: 'Deploy a solution',
    cat: 'Compute',
    icon: 'app',
    descr: 'NKP, NDB, Objects, Files or another solution on one of our clusters.',
    approve: true,
    time: '3 working days',
    fields: [
      { id: 'h1', kind: 'heading', label: 'What to deploy' },
      {
        id: 'sol',
        kind: 'list',
        label: 'Solution',
        src: 'own',
        opts: ['NKP', 'NDB', 'Objects', 'Files', 'Flow Virtual Networking', 'Other'],
        new: true,
        req: true,
        help: 'Pick one, or type a new one: it is offered to the admins.',
      },
      { id: 'cluster', kind: 'list', label: 'Cluster', src: 'ado', data: 'ahv', of: 'booking', req: true, when: { f: 'sol', op: 'not', v: 'Other' } },
      { id: 'from', kind: 'date', label: 'From' },
      { id: 'to', kind: 'date', label: 'To' },
      {
        id: 'vms',
        kind: 'table',
        label: 'Virtual machines',
        rows: 20,
        cols: [
          { id: 'name', label: 'Name', kind: 'text', opts: [] },
          { id: 'cpu', label: 'vCPU', kind: 'number', opts: [], min: 1, max: 64 },
          { id: 'mem', label: 'Memory (GB)', kind: 'number', opts: [], min: 1, max: 1024 },
          { id: 'disk', label: 'Disk (GB)', kind: 'number', opts: [], min: 10, max: 10000 },
        ],
      },
      { id: 'why', kind: 'long', label: 'Why', req: true, min: 20 },
    ],
  },
  {
    name: 'New virtual machine',
    cat: 'Compute',
    icon: 'vm',
    descr: 'One virtual machine, with its system, size and network.',
    approve: true,
    time: '1 working day',
    fields: [
      { id: 'env', kind: 'list', label: 'Environment', src: 'ado', data: 'envs', req: true },
      { id: 'cluster', kind: 'list', label: 'Cluster', src: 'ado', data: 'kind', of: 'AHV cluster' },
      { id: 'os', kind: 'list', label: 'System', src: 'own', opts: ['Rocky Linux 9', 'Rocky Linux 10', 'Ubuntu 24.04', 'Windows Server 2025'], req: true },
      { id: 'cpu', kind: 'number', label: 'vCPU', min: 1, max: 64, req: true, default: '2' },
      { id: 'mem', kind: 'number', label: 'Memory (GB)', min: 1, max: 1024, req: true, default: '8' },
      { id: 'disk', kind: 'number', label: 'Disk (GB)', min: 20, max: 10000, default: '100' },
      { id: 'subnet', kind: 'list', label: 'Subnet', src: 'ado', data: 'subnets' },
      { id: 'backup', kind: 'yesno', label: 'Backed up every night' },
      { id: 'why', kind: 'long', label: 'Why', req: true },
    ],
  },
  {
    name: 'Service account',
    cat: 'Accounts',
    icon: 'key',
    descr: 'An account for an application or a script, with only the rights it needs.',
    approve: true,
    time: '1 working day',
    fields: [
      { id: 'dir', kind: 'list', label: 'Directory', src: 'own', opts: ['Active Directory', 'FreeIPA', 'Local account on a server'], req: true },
      { id: 'name', kind: 'text', label: 'Name', req: true, pattern: '^svc-[a-z0-9-]{3,30}$', help: 'Starts with svc-, then lower case letters, digits or dashes.' },
      { id: 'used', kind: 'list', label: 'Used by', src: 'ado', data: 'comps' },
      { id: 'rights', kind: 'multi', label: 'Rights', src: 'own', opts: ['Read only', 'Read and write', 'Admin on one server', 'Log on as a service'], req: true },
      { id: 'team', kind: 'list', label: 'Team that owns it', src: 'ado', data: 'teams', req: true },
      { id: 'expires', kind: 'date', label: 'Ends on', help: 'Leave it empty when it has no end.' },
      { id: 'why', kind: 'long', label: 'Why', req: true, min: 20 },
    ],
  },
];

// A form field for an input of an API action that no field fills yet.
function demFieldFromSpec(fields, f) {
  const base =
    String(f.key.split('.').pop() || 'f')
      .replace(/([a-z])([A-Z])/g, '$1_$2')
      .replace(/[^a-zA-Z0-9]+/g, '_')
      .toLowerCase()
      .replace(/^[^a-z]+/, '')
      .slice(0, 20) || 'f';
  let id = base,
    n = 2;
  while (fields.some((x) => x.id === id)) id = base + n++;
  const x = { id, label: String(f.label || f.key).slice(0, 80), help: String(f.desc || '').slice(0, 600), req: !!f.required };
  if (f.type === 'bool') return { ...x, kind: 'yesno' };
  if (f.type === 'number') return { ...x, kind: 'number', min: f.min ?? null, max: f.max ?? null };
  if (f.type === 'enum' && (f.enum || []).length) return { ...x, kind: 'list', src: 'own', opts: f.enum.slice(0, 200).map(String), new: false };
  return { ...x, kind: 'text' };
}
// Make a field of the form for each value of a JSON body, and put {{field}} in its place.
function demFieldsFromBody(fields, body) {
  let doc;
  try {
    doc = JSON.parse(body);
  } catch (e) {
    return { error: 'The body must be JSON without placeholders yet, such as one read from a curl command.' };
  }
  const made = [],
    marks = [];
  const walk = (x, key) => {
    if (Array.isArray(x)) return x.map((y, i) => walk(y, key));
    if (x && typeof x === 'object') return Object.fromEntries(Object.entries(x).map(([k, y]) => [k, walk(y, k)]));
    if (made.length >= 30 || x === null) return x;
    const f = demFieldFromSpec(fields.concat(made), {
      key: key || 'value',
      label: String(key || 'Value')
        .replace(/([a-z])([A-Z])/g, '$1 $2')
        .replace(/_/g, ' '),
      type: typeof x === 'number' ? 'number' : typeof x === 'boolean' ? 'bool' : 'text',
    });
    f.label = f.label.charAt(0).toUpperCase() + f.label.slice(1);
    if (typeof x !== 'boolean') f.default = String(x);
    made.push(f);
    marks.push([f.id, typeof x === 'string']);
    return '@@F' + (marks.length - 1) + '@@';
  };
  let text = JSON.stringify(walk(doc, ''), null, 2);
  marks.forEach(([id, str], i) => {
    text = text.replace('"@@F' + i + '@@"', str ? '"{{' + id + '}}"' : '{{' + id + '}}');
  });
  return made.length ? { fields: made, body: text } : { error: 'The body has no value to make a field from.' };
}
// Read a curl command, as Prism Central's API explorer, Postman or a browser give it.
function curlRead(text) {
  const words = [];
  let cur = null,
    q = '';
  const src = text.replace(/\\\r?\n/g, ' ').replace(/\^\r?\n/g, ' ');
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (q) {
      if (ch === q) q = '';
      else if (ch === '\\' && q === '"' && i + 1 < src.length) cur += src[++i];
      else cur += ch;
    } else if (ch === "'" || ch === '"') {
      q = ch;
      cur = cur ?? '';
    } else if (/\s/.test(ch)) {
      if (cur !== null) words.push(cur);
      cur = null;
    } else if (ch === '\\' && i + 1 < src.length) cur = (cur ?? '') + src[++i];
    else cur = (cur ?? '') + ch;
  }
  if (cur !== null) words.push(cur);
  if (words[0] !== 'curl') return { error: 'Paste a command that starts with curl.' };
  let method = '',
    url = '',
    body = '';
  const headers = [],
    dropped = [];
  for (let i = 1; i < words.length; i++) {
    const w = words[i];
    if (w === '-X' || w === '--request') method = (words[++i] || '').toUpperCase();
    else if (w === '-H' || w === '--header') {
      const h = words[++i] || '',
        k = h.split(':')[0].trim(),
        v = h.slice(h.indexOf(':') + 1).trim();
      if (/^(authorization|cookie|content-length|host)$/i.test(k)) dropped.push(k);
      else if (/^(ntnx-request-id|x-request-id|idempotency-key)$/i.test(k)) headers.push({ k, v: '{{demand.uuid}}' });
      else if (!/^(content-type|accept)$/i.test(k) && k) headers.push({ k, v });
    } else if (/^(-d|--data|--data-raw|--data-binary|--json)$/.test(w)) body = words[++i] || '';
    else if (w === '-u' || w === '--user') {
      i++;
      dropped.push('the user name and password');
    } else if (w === '--url') url = words[++i] || '';
    else if (/^https?:\/\//i.test(w)) url = w;
  }
  let u;
  try {
    u = new URL(url);
  } catch (e) {
    return { error: 'No https address in this command.' };
  }
  if (u.protocol !== 'https:') return { error: 'IT Factory calls https addresses only.' };
  try {
    body = body ? JSON.stringify(JSON.parse(body), null, 2) : '';
  } catch (e) {
    /* not JSON: kept as it is, the check on saving says so */
  }
  return { method: method || (body ? 'POST' : 'GET'), base: u.origin, path: (u.pathname || '/') + u.search, headers, body, dropped };
}
const demBlank = () => ({ id: '', name: 'New form', cat: '', descr: '', icon: 'other', fields: [], who: { mode: 'all', teams: [] }, approve: true, team: '', time: '', auto: {} });
function demNewField(fields, kind, data) {
  let n = 1;
  while (fields.some((f) => f.id === 'f' + n)) n++;
  const f = { id: 'f' + n, kind, label: DEM_KIND_NAME[kind], help: '', req: false };
  if (kind === 'list' || kind === 'multi')
    Object.assign(
      f,
      data ? { src: 'ado', data, of: data === 'kind' ? CFG.type.all()[0] || '' : '', opts: [], label: DEM_DATA[data] } : { src: 'own', opts: ['First choice', 'Second choice'], new: false },
    );
  if (kind === 'table')
    Object.assign(f, {
      cols: [
        { id: 'c1', label: 'Name', kind: 'text', opts: [] },
        { id: 'c2', label: 'Quantity', kind: 'number', opts: [] },
      ],
      rows: 10,
    });
  if (kind === 'heading') f.label = 'A new part';
  if (kind === 'help') Object.assign(f, { label: '', help: 'What people need to know here.' });
  return f;
}
// What a field looks like on the designer's canvas: a hint of its control, and its rules.
function demLook(f, all) {
  if (f.kind === 'heading' || f.kind === 'help') return '';
  if (f.kind === 'list' || f.kind === 'multi') {
    if (f.src === 'ado')
      return (f.kind === 'multi' ? 'Several of: ' : 'One of: ') + DEM_DATA[f.data] + (f.data === 'kind' ? ' ' + f.of : f.data === 'ahv' && f.of === 'booking' ? ' open to booking' : '');
    return (f.kind === 'multi' ? 'Several of: ' : f.new ? 'Pick one, or type a new one: ' : 'One of: ') + (f.opts || []).slice(0, 6).join(', ') + ((f.opts || []).length > 6 ? '…' : '');
  }
  if (f.kind === 'table') return 'Table: ' + f.cols.map((k) => k.label).join(', ') + ' (up to ' + f.rows + ' rows)';
  if (f.kind === 'yesno') return 'Yes / No';
  if (f.kind === 'date') return 'A date';
  if (f.kind === 'number') return f.min != null && f.max != null ? f.min + ' to ' + f.max : 'A number';
  return f.kind === 'long' ? 'Several lines of text' : 'One line of text';
}
const DEM_OPS = { is: 'is', not: 'is not', set: 'has an answer', unset: 'has no answer' };
const demWhenText = (f, all) => {
  if (!f.when) return '';
  const o = all.find((x) => x.id === f.when.f);
  if (!o) return '';
  const named =
    o.kind === 'yesno'
      ? [
          { v: 'yes', t: 'Yes' },
          { v: 'no', t: 'No' },
        ]
      : ['list', 'multi'].includes(o.kind)
        ? demOpts(o)
        : [];
  const v = ['set', 'unset'].includes(f.when.op) ? '' : ' ' + ((named.find((x) => x.v === f.when.v) || {}).t || f.when.v);
  return 'Shown when ' + (o.label || o.id) + ' ' + DEM_OPS[f.when.op] + v;
};
const demNum = (v) => (v === '' || v === null || v === undefined || isNaN(+v) ? null : +v);

// 2.2: Ask for a subnet. People never type a VLAN or a range: the team gives a free subnet, already on the switches.
// A region first (the region of a Prism Central), then the clusters of that region; two sites when stretched.
const SA_ROOM = (n) => Math.ceil(Math.max(1, n) * ((DEM().subnetAsk || {}).grow || 1.2));
const SA_SITES = 4; // stretched: two production sites, and up to two more (a witness site, a cloud...)
// "A and B", "A, B and C": the sites of a stretched subnet, read as a sentence
const andList = (xs) => (xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1]);
const SA_SIZE = (need) => [30, 29, 28, 27, 26, 25, 24, 23, 22, 21, 20].find((p) => 2 ** (32 - p) - 3 >= need) || 20;
// 2.5a: what people ask of IT operations (opsask.js): #OpsAsk/policy, /container, /copies
class OpsAsk extends Base {
  renderVals() {
    const sent = (d) => {
      if (d.state) set(d.state);
      S.demOpen = d.id;
      go('Demands');
    };
    return { opsAskView: h(OpsAskView, { key: 'opsask' + location.hash, call, toast, sent }) };
  }
}
class SubnetAsk extends Base {
  state = { env: '', st: false, ns: 2, r: ['', '', '', ''], on: [{}, {}, {}, {}], what: '', n: '', ip: 'pool', fw: [], why: '', needed: '', err: '', busy: false };
  renderVals() {
    const s = this.state,
      A = DEM().subnetAsk || { on: false, regions: [], free: [], envs: [] },
      R = A.regions,
      names = R.map((x) => x.name);
    const back = () => go('Demands');
    if (!A.on) return { off: true, on: false, back };
    const env = s.env || A.envs[0] || '',
      count = s.st ? Math.min(SA_SITES, Math.max(2, s.ns), Math.max(2, names.length)) : 1;
    // each site in a region of its own: a region taken by an earlier site is not offered again
    const regs = [];
    for (let k = 0; k < count; k++) regs.push(names.includes(s.r[k]) && !regs.includes(s.r[k]) ? s.r[k] : names.find((x) => !regs.includes(x)) || '');
    const regionAt = (i) => regs[i] || '';
    const picked = [];
    const sites = [0, 1, 2, 3].slice(0, count).map((i) => {
      const region = regionAt(i),
        reg = R.find((x) => x.name === region) || { clusters: [] };
      const clusters = reg.clusters.map((c) => {
        const on = !!s.on[i][c.id];
        if (on) picked.push(c.id);
        return {
          domId: 'sa-c' + i + '-' + c.id,
          name: c.name,
          pc: c.pc ? '· ' + c.pc : '',
          on,
          bg: on ? '#e8edff' : '#ffffff',
          line: on ? '#2346e8' : '#dce1ee',
          toggle: () => {
            const o = s.on.slice();
            o[i] = { ...o[i], [c.id]: !on };
            this.setState({ on: o, err: '' });
          },
        };
      });
      return {
        title: s.st ? 'Site ' + (i + 1) : 'Site',
        selId: 'sa-r' + i,
        region,
        regions: names.filter((x) => !regs.slice(0, i).includes(x)).map((x) => ({ v: x, t: x })),
        canRemove: s.st && i >= 2,
        removeAria: 'Remove site ' + (i + 1),
        remove: () =>
          this.setState({
            ns: count - 1,
            r: s.r.filter((_, k) => k !== i).concat(''),
            on: s.on.filter((_, k) => k !== i).concat({}),
          }),
        clLabel: 'Clusters to apply it to, in ' + region,
        clusters,
        none: reg.clusters.length ? '' : 'No cluster in this region.',
        onRegion: (e) => {
          const r = [0, 1, 2, 3].map((k) => regionAt(k)),
            o = s.on.slice();
          r[i] = e.target.value;
          o[i] = {};
          this.setState({ r, on: o, err: '' });
        },
      };
    });
    const sitesOut = [0, 1, 2, 3]
      .slice(0, count)
      .map((i) => ({ region: regionAt(i), cls: ((R.find((g) => g.name === regionAt(i)) || {}).clusters || []).filter((c) => s.on[i][c.id]).map((c) => c.id) }));
    const n = +s.n || 0,
      need = SA_ROOM(n || 1),
      fits = A.free.filter((f) => f.st === s.st && (!f.envs.length || f.envs.includes(env)) && f.room >= need && picked.every((id) => f.reach.includes(id))).length;
    const kind = s.st ? 'stretched ' : 'one-site ';
    const none = !picked.length,
      nofit = !none && !fits;
    const fwRow = (r, i) => {
      const up = (k) => (e) => this.setState({ fw: s.fw.map((x, j) => (j === i ? { ...x, [k]: k === 'port' ? e.target.value.replace(/\D/g, '').slice(0, 5) : e.target.value } : x)) });
      return {
        ...r,
        onTo: up('to'),
        onPort: up('port'),
        onProto: up('proto'),
        toAria: 'Row ' + (i + 1) + ', to',
        portAria: 'Row ' + (i + 1) + ', port',
        protoAria: 'Row ' + (i + 1) + ', protocol',
        rmAria: 'Remove row ' + (i + 1),
        remove: () => this.setState({ fw: s.fw.filter((_, j) => j !== i) }),
      };
    };
    const send = async (e) => {
      if (e) e.preventDefault();
      if (readOnly()) return roToast();
      const missing = sites.some((x) => !x.clusters.some((c) => c.on))
        ? s.st
          ? 'Tick at least one cluster on each site.'
          : 'Tick at least one cluster.'
        : !s.what.trim()
          ? 'Say what it is for.'
          : !(n >= 1)
            ? 'About how many machines: a number, such as 40.'
            : s.why.trim().length < 10
              ? 'Why: a sentence, ten characters or more.'
              : '';
      if (missing) return this.setState({ err: missing });
      this.setState({ busy: true, err: '' });
      try {
        const d = await call('POST', '/api/subnet-requests', {
          env,
          st: s.st,
          sites: sitesOut,
          ip: s.ip,
          needed: s.needed || null,
          answers: { what: s.what.trim(), n, why: s.why.trim(), fw: s.fw.filter((r) => r.to.trim() || r.port).map((r) => ({ to: r.to.trim(), port: r.port, proto: r.proto })) },
        });
        if (d.state) set(d.state);
        toast((d.num || 'The demand') + ' sent: ' + (A.approve ? 'a manager approves first' : 'the team takes it from here'));
        S.demOpen = d.id;
        go('Demands');
      } catch (x) {
        this.setState({ err: x.message, busy: false });
      }
    };
    return {
      on: true,
      off: false,
      back,
      submit: send,
      env,
      envOpts: A.envs.map((x) => ({ v: x, t: x })),
      onEnv: (e) => this.setState({ env: e.target.value }),
      oneOn: !s.st,
      stOn: s.st,
      oneBg: s.st ? 'transparent' : '#ffffff',
      stBg: s.st ? '#ffffff' : 'transparent',
      oneFw: s.st ? 500 : 650,
      stFw: s.st ? 650 : 500,
      toOne: () => this.setState({ st: false, err: '' }),
      toSt: () => this.setState({ st: true, err: '' }),
      whereHelp: s.st
        ? 'Your VMs keep the same addresses on every site: the two production sites, and a third or fourth if needed (a witness site, a cloud). For each site, pick a region, then its clusters.'
        : 'Pick the region, then the clusters where your VMs run.',
      canAdd: s.st && count < Math.min(SA_SITES, names.length),
      addSite: () => this.setState({ ns: count + 1 }),
      addHelp: 'Up to ' + SA_SITES + ' sites, each in a region of its own.',
      sites,
      what: s.what,
      onWhat: (e) => this.setState({ what: e.target.value }),
      n: s.n,
      onN: (e) => this.setState({ n: e.target.value.replace(/\D/g, '').slice(0, 4) }),
      sizeLine: n
        ? 'Room for about ' + need + ' addresses (your machines and a fifth more to grow): a /' + SA_SIZE(need) + ' or larger.'
        : 'The team gives a subnet with room for them, and a fifth more to grow.',
      ipPool: s.ip === 'pool',
      ipFixed: s.ip === 'fixed',
      pickPool: () => this.setState({ ip: 'pool' }),
      pickFixed: () => this.setState({ ip: 'fixed' }),
      fw: s.fw.map(fwRow),
      addRow: () => this.setState({ fw: s.fw.concat({ to: '', port: '', proto: 'TCP' }) }),
      full: s.fw.length >= 20,
      why: s.why,
      onWhy: (e) => this.setState({ why: e.target.value }),
      needed: s.needed,
      onNeeded: (e) => this.setState({ needed: e.target.value }),
      err: s.err,
      busy: s.busy,
      after: 'Answered by ' + (A.teamName || 'the admins') + (A.approve ? ', after a manager approves' : '') + (A.time ? ' · usually ' + A.time : ''),
      fitBg: nofit ? '#fff4d6' : '#eef1f8',
      fitLine: none ? 'Tick at least one cluster.' : nofit ? 'No free ' + kind + 'subnet fits yet.' : nOf(fits, 'free ' + kind + 'subnet fits', 'free ' + kind + 'subnets fit') + ' what you ticked.',
      fitHelp: nofit
        ? 'Send it anyway: the team adds one, or tells you why not.'
        : s.st
          ? 'Stretched subnets go only to stretched demands. The team picks one after approval.'
          : 'The team picks one after approval.',
      nextSteps: (A.approve ? ['A manager approves.'] : []).concat([
        (A.teamName || 'The admins') + ' give' + (A.teamName ? 's' : '') + ' you a free subnet that reaches every cluster you ticked.',
        'You get its VLAN, its range and its gateway, in My demands.',
      ]),
    };
  }
}
// 2.2: Free subnets (Administration, Network). Subnets marked free are the only ones Ask for a subnet hands out.
const FS_KIND = (x) => (x.stretch && x.stretch.on ? 'Stretched' : 'One site');
const FS_PREFIX = (x) => +x.cidr.split('/')[1];
class FreeSubnets extends Base {
  state = { ask: null, f: 'All', chk: {}, ed: null, edErr: '', sug: null };
  componentDidMount() {
    this.loadSug();
  }
  async loadSug() {
    try {
      this.setState({ sug: await call('GET', '/api/free-subnets/suggest') });
    } catch (e) {
      this.setState({ sug: { list: [], unscanned: 0, err: e.message } });
    }
  }
  async mark(ids, free) {
    if (readOnly()) return roToast();
    const r = await act('PUT', '/api/free-subnets', { ids, free }, nOf(ids.length, 'subnet', 'subnets') + (free ? ' marked free' : ' not free any more'));
    if (r) {
      this.setState({ chk: {} });
      this.loadSug();
    }
  }
  renderVals() {
    const s = this.state,
      A = DEM().subnetAsk || { on: false, approve: true, team: '', time: '', regions: [] },
      ask = s.ask || { on: A.on, approve: A.approve, team: A.team, time: A.time, prismAcc: A.prismAcc || '', dns: A.dns || [], domain: A.domain || '' },
      upAsk = (o) => this.setState({ ask: { ...ask, ...o } }),
      keysAsk = (o) => JSON.stringify([o.on, o.approve, o.team, o.time, o.prismAcc || '', (o.dns || []).join(', '), o.domain || '']),
      changedAsk = keysAsk(ask) !== keysAsk(A);
    const R = A.regions,
      clName = (id) => (R.flatMap((g) => g.clusters).find((c) => c.id === id) || {}).name,
      els = (x) => uniq(x.els.map((i) => clName(i) || (S.elements.find((e) => e.id === i) || {}).name).filter(Boolean));
    // what is left, by environment and kind, and by size
    const free = S.subnets.filter((x) => x.free && !(x.given && x.given.num));
    const sizes = uniq(free.map(FS_PREFIX)).sort((a, b) => b - a);
    const groups = {};
    free.forEach((x) => (x.envs.length ? x.envs : ['Any environment']).forEach((env) => (groups[env + '|' + FS_KIND(x)] = groups[env + '|' + FS_KIND(x)] || []).push(x)));
    const stock = Object.keys(groups)
      .sort()
      .map((k) => {
        const [env, kind] = k.split('|'),
          xs = groups[k];
        return {
          env,
          kind,
          cells: sizes.map((p) => String(xs.filter((x) => FS_PREFIX(x) === p).length)),
          left: xs.length,
          warn: xs.length <= 3 ? 'Few left' : 'Enough',
          warnBg: xs.length <= 3 ? '#ffe2a3' : '#dff3e4',
        };
      });
    const state = (x) => (x.free ? 'Free' : x.given && x.given.num ? 'Given' : 'In use');
    const pass = (x) => s.f === 'All' || (s.f === 'Stretched' ? x.stretch.on : state(x) === s.f);
    const list = S.subnets.filter(pass);
    const checked = Object.keys(s.chk).filter((k) => s.chk[k] && S.subnets.some((x) => x.id === k));
    // the editor of where a subnet works
    const edX = s.ed && S.subnets.find((x) => x.id === s.ed.id);
    let ed = {};
    if (edX) {
      const e = s.ed,
        names = R.map((g) => g.name),
        count = Math.min(SA_SITES, Math.max(2, e.n || 2), Math.max(2, names.length)),
        regs = [];
      for (let k = 0; k < count; k++) regs.push(names.includes(e.r[k]) && !regs.includes(e.r[k]) ? e.r[k] : names.find((x) => !regs.includes(x)) || '');
      const regionAt = (i) => regs[i] || '';
      const upEd = (o) => this.setState({ ed: { ...e, ...o }, edErr: '' });
      const edSites = e.st
        ? [0, 1, 2, 3].slice(0, count).map((i) => {
            const reg = R.find((g) => g.name === regionAt(i)) || { clusters: [] };
            return {
              title: 'Site ' + (i + 1),
              selId: 'fs-r' + i,
              region: regionAt(i),
              regions: names.filter((x) => !regs.slice(0, i).includes(x)).map((x) => ({ v: x, t: x })),
              canRemove: i >= 2,
              removeAria: 'Remove site ' + (i + 1),
              remove: () => upEd({ n: count - 1, r: e.r.filter((_, k) => k !== i).concat(''), on: e.on.filter((_, k) => k !== i).concat({}) }),
              onRegion: (ev) => {
                const r = [0, 1, 2, 3].map((k) => regionAt(k)),
                  on = e.on.slice();
                r[i] = ev.target.value;
                on[i] = {};
                upEd({ r, on });
              },
              clusters: reg.clusters.map((c) => ({
                domId: 'fs-c' + i + '-' + c.id,
                name: c.name,
                on: !!e.on[i][c.id],
                toggle: () => {
                  const on = e.on.slice();
                  on[i] = { ...on[i], [c.id]: !e.on[i][c.id] };
                  upEd({ on });
                },
              })),
            };
          })
        : [];
      ed = {
        ed: true,
        edTitle: 'Where ' + edX.name + ' works · ' + edX.cidr + (edX.vlan ? ' · VLAN ' + edX.vlan : ''),
        edSt: e.st,
        toggleEdSt: () => upEd({ st: !e.st }),
        edOne: e.st ? '' : 'On one site: it works on the clusters of Used on (' + (els(edX).join(', ') || 'none yet') + '). Change them in Edit, in Network.',
        edSites,
        edCanAdd: e.st && count < Math.min(SA_SITES, names.length),
        edAdd: () => upEd({ n: count + 1 }),
        edFvn: e.how !== 'fabric',
        edFab: e.how === 'fabric',
        pickFvn: () => upEd({ how: 'fvn' }),
        pickFab: () => upEd({ how: 'fabric' }),
        edChecks: e.st && edX.stretch.on ? edX.checks.map((k) => ({ text: k.text, mark: k.ok ? '✓' : '!', fg: k.ok ? '#14532d' : '#7a1712' })) : [],
        edErr: s.edErr,
        closeEd: () => this.setState({ ed: null, edErr: '' }),
        saveEd: async () => {
          if (readOnly()) return roToast();
          const body = e.st
            ? {
                on: true,
                how: e.how,
                sites: [0, 1, 2, 3]
                  .slice(0, count)
                  .map((i) => ({ region: regionAt(i), cls: ((R.find((g) => g.name === regionAt(i)) || {}).clusters || []).filter((c) => e.on[i][c.id]).map((c) => c.id) })),
              }
            : { on: false };
          try {
            const d = await call('PUT', '/api/subnets/' + edX.id + '/stretch', body);
            if (d.state) set(d.state);
            toast(e.st ? edX.name + ' is stretched' : edX.name + ' works on one site');
            this.setState({ ed: null, edErr: '' });
          } catch (x) {
            this.setState({ edErr: x.message });
          }
        },
      };
    }
    const openEd = (x) => {
      const st = x.stretch.on,
        sites = st ? x.stretch.sites : [];
      this.setState({
        edErr: '',
        ed: {
          id: x.id,
          st,
          how: x.stretch.how || 'fvn',
          n: Math.max(2, sites.length),
          r: [0, 1, 2, 3].map((i) => (sites[i] || {}).region || ''),
          on: [0, 1, 2, 3].map((i) => Object.fromEntries(((sites[i] || {}).cls || []).map((c) => [c, true]))),
        },
      });
    };
    const sug = s.sug;
    return {
      askOn: ask.on,
      onAskOn: () => upAsk({ on: !ask.on }),
      askApprove: ask.approve,
      onAskApprove: () => upAsk({ approve: !ask.approve }),
      askTeam: ask.team,
      onAskTeam: (e) => upAsk({ team: e.target.value }),
      teamOpts: [{ v: '', t: 'The admins' }].concat(S.teams.map((t) => ({ v: t.id, t: t.name }))),
      askTime: ask.time,
      onAskTime: (e) => upAsk({ time: e.target.value }),
      askAcc: ask.prismAcc,
      onAskAcc: (e) => upAsk({ prismAcc: e.target.value }),
      accOpts: [{ v: '', t: 'None: give without creating in Prism' }].concat(S.accounts.filter((a) => !a.approval).map((a) => ({ v: a.id, t: a.name }))),
      askDns: h(Values, { id: 'fs-dns', one: 'DNS server', many: 'DNS servers', add: 'Add a DNS server', list: ask.dns, onList: (l) => upAsk({ dns: l }), most: 6, ph: '10.68.40.11', wrong: notIp }),
      askDomain: ask.domain,
      onAskDomain: (e) => upAsk({ domain: e.target.value }),
      cantSaveAsk: !changedAsk,
      askNote: A.on ? 'Offered now. People find it in IT demands, Forms, Network.' : 'Not offered yet.',
      saveAsk: async () => {
        if (readOnly()) return roToast();
        if (await act('PUT', '/api/subnet-ask', ask, ask.on ? 'Ask for a subnet is offered' : 'Ask for a subnet is not offered')) this.setState({ ask: null });
      },
      hasStock: stock.length > 0,
      noStock: stock.length ? '' : 'No free subnet yet. Mark some free below, or among those that look free.',
      stockHead: ['Environment', 'Kind'].concat(
        sizes.map((p) => '/' + p),
        ['Left'],
      ),
      stock,
      sugLoading: !sug,
      sug: ((sug && sug.list) || []).map((x) => ({ ...x, cidr: x.cidr + (x.vlan ? ' · VLAN ' + x.vlan : ''), mark: () => this.mark([x.id], true) })),
      sugNone: !sug
        ? ''
        : (sug.err || (sug.list.length ? '' : 'None now.')) + (sug.unscanned ? ' ' + nOf(sug.unscanned, 'subnet was', 'subnets were') + ' never scanned: scan them in Network to know.' : ''),
      chips: ['All', 'Free', 'Given', 'In use', 'Stretched'].map((name) => ({
        name,
        on: s.f === name,
        bg: s.f === name ? '#2a1210' : '#ffffff',
        fg: s.f === name ? '#ffffff' : '#2a1210',
        pick: () => this.setState({ f: name }),
      })),
      anyChecked: checked.length > 0,
      nChecked: nOf(checked.length, 'subnet chosen', 'subnets chosen'),
      markFree: () => this.mark(checked, true),
      markNotFree: () => this.mark(checked, false),
      listHead: ['State', 'Subnet', 'Where it works', 'Owner', ''],
      rows: list.map((x) => {
        const st = state(x),
          given = x.given && x.given.num;
        return {
          chk: !!s.chk[x.id],
          chkAria: 'Choose ' + x.name,
          toggle: () => this.setState({ chk: { ...s.chk, [x.id]: !s.chk[x.id] } }),
          state: st,
          stBg: st === 'Free' ? '#dff3e4' : st === 'Given' ? '#e3e9ff' : '#f8f0ef',
          rowBg: s.ed && s.ed.id === x.id ? '#fdf6f5' : '#ffffff',
          name: x.name,
          net: x.cidr + (x.vlan ? ' · VLAN ' + x.vlan : '') + ' · ' + nOf(x.room, 'address', 'addresses'),
          where: x.stretch.on ? 'Stretched: ' + andList(x.stretch.sites.map((t) => t.region)) : 'One site',
          reach: x.stretch.on
            ? x.stretch.sites.map((t) => t.names.join(', ')).join(' · ') + (x.stretch.howText ? ' · ' + x.stretch.howText : '')
            : els(x).length
              ? 'Used on ' + els(x).join(', ')
              : 'Not used on a cluster yet',
          owner: given ? 'Given to ' + x.given.to + ' by ' + x.given.num : x.free ? 'Free' + (x.freeAt ? ' since ' + isoText(x.freeAt) : '') : whoText(x),
          note: given ? 'On ' + isoText(x.given.at) + ', by ' + x.given.by : x.envs.join(', '),
          edit: () => openEd(x),
          editAria: 'Where ' + x.name + ' works',
          canRelease: !!given,
          releaseLabel: 'Release',
          release: async () => {
            if (readOnly()) return roToast();
            if (await act('POST', '/api/subnets/' + x.id + '/release', undefined, x.name + ' is free again')) this.loadSug();
          },
        };
      }),
      noRows: list.length ? '' : S.subnets.length ? 'None here.' : 'No subnet yet. Add them in Network.',
      ed: false,
      ...ed,
    };
  }
}
class DemandForms extends Base {
  state = { d: null, sel: null, tab: 'fields', ptab: 'look', over: -1, preview: false, pans: {}, del: false, busy: false, err: '', dirty: false, curl: {}, allIn: {}, calls: null };
  dragging = null;
  ops = {}; // the actions of each API model, read once
  // Automation (1.9b): after approval, call other systems with the answers. See itfactory/automation.py.
  opsOf(mid) {
    if (!mid || this.ops[mid]) return this.ops[mid] || [];
    this.ops[mid] = [];
    call('GET', '/api/models/' + mid).then(
      (m) => {
        this.ops[mid] = m.ops;
        this.setState({});
      },
      () => {},
    );
    return [];
  }
  // 2.0b: a dry run or a test for real of the design on the screen, with the answers of the preview
  componentWillUnmount() {
    clearTimeout(this._tt);
    this._gone = true;
  }
  async followTest(id) {
    clearTimeout(this._tt);
    try {
      const r = await call('GET', '/api/demand-forms/automation/test/' + id);
      if (this._gone) return;
      const ended = r.state !== 'running';
      this.setState(ended ? { test: r, tBusy: false, tPass: '' } : { test: r });
      if (!ended) this._tt = setTimeout(() => this.followTest(id), 1500);
    } catch (e) {
      if (!this._gone) this.setState({ err: e.message, tBusy: false });
    }
  }
  testVals(d, au) {
    const s = this.state,
      T = s.test,
      busy = !!s.tBusy;
    const go = async (dry) => {
      if (!dry && !s.tSure) return this.setState({ tSure: true });
      this.setState({ tSure: false, tBusy: true, test: null, err: '' });
      try {
        const r = await call('POST', '/api/demand-forms/automation/test', {
          fields: d.fields,
          auto: au,
          answers: demAnswers(d.fields, s.pans).out,
          name: d.name || '',
          dry,
          sure: !dry,
          ...typedBody(s, 't'),
        });
        this.followTest(r.id);
      } catch (e) {
        this.setState({ err: e.message, tBusy: false });
        toast(e.message);
      }
    };
    const head = !T
      ? 'Starting…'
      : T.state === 'running'
        ? T.dry
          ? 'Dry run running…'
          : 'Running for real…'
        : T.state === 'ok'
          ? T.dry
            ? 'The dry run succeeded: nothing was changed.'
            : 'Every step succeeded.'
          : T.state === 'stopped'
            ? 'The test stopped without an end (IT Factory restarted).'
            : T.dry
              ? 'The dry run found a problem: the steps after it did not run.'
              : 'A step failed: the steps after it did not run.';
    return {
      tVault: s.tSign !== 'typed',
      tTyped: s.tSign === 'typed',
      pickVault: () => this.setState({ tSign: 'vault', tPass: '' }),
      pickTyped: () => this.setState({ tSign: 'typed' }),
      tKind: s.tKind || 'directory',
      onKind: (e) => this.setState({ tKind: e.target.value }),
      tLogin: s.tLogin || '',
      tLoginPh: typedPh(s.tKind),
      onLogin: (e) => this.setState({ tLogin: e.target.value }),
      tPass: s.tPass || '',
      onPass: (e) => this.setState({ tPass: e.target.value }),
      tBusy: busy,
      dryRun: () => go(true),
      realRun: () => go(false),
      realSure: !!s.tSure,
      realLabel: s.tSure ? 'Click again: run for real' : 'Run for real',
      hasTest: busy || !!T,
      tHead: head,
      tColor: !T || T.state === 'running' ? '#2a1210' : T.state === 'ok' ? '#07452f' : '#9b1219',
      tError: T ? T.error || '' : '',
      tSteps: runSteps(T ? T.steps : []).map((x) => ({ ...x, color: x.fg, kept: x.keptText, more: !!(x.req || x.answer) })),
    };
  }
  autoVals(d) {
    const s = this.state,
      au = d.auto && d.auto.steps ? d.auto : { on: !!(d.auto && d.auto.on), when: 'team', done: false, steps: [] },
      upA = (o) => this.up({ auto: { ...au, ...o } }),
      upS = (i, o) => upA({ steps: au.steps.map((x, j) => (j === i ? { ...x, ...o } : x)) }),
      inputs = d.fields.filter((f) => DEM_INPUTS.includes(f.kind)),
      accs = S.accounts.filter((a) => !a.approval && a.has.length);
    const parts = { subnets: ['cidr', 'network', 'prefix', 'vlan', 'gateway'], kind: ['fqdn', 'ip'], comps: ['fqdn', 'ip'], ahv: ['fqdn', 'ip'], servers: ['fqdn', 'ip'] };
    const chips = inputs
      .flatMap((f) =>
        [{ t: '{{' + f.id + '}}', l: f.label }].concat(
          (f.src === 'ado' && f.kind === 'list' ? parts[f.data] || [] : []).map((p) => ({ t: '{{' + f.id + '.' + p + '}}', l: f.label + ', ' + p })),
          f.kind === 'multi' || f.kind === 'table' ? [{ t: '{{' + f.id + '.json}}', l: f.label + ', as JSON' }] : [],
        ),
      )
      .concat([
        { t: '{{demand.num}}', l: 'the number, DEM-0012' },
        { t: '{{demand.whoName}}', l: 'who asked' },
        { t: '{{demand.needed}}', l: 'needed by' },
        { t: '{{demand.uuid}}', l: 'a new UUID for each call, for NTNX-Request-Id' },
      ])
      .concat(au.steps.flatMap((st, i) => (st.keep || []).filter((k) => k.name).map((k) => ({ t: '{{s' + (i + 1) + '.' + k.name + '}}', l: 'kept by step ' + (i + 1) }))));
    const newStep = (n) => ({ name: 'Step ' + n, how: 'http', base: '', auth: 'basic', acc: '', env: '', login: 'full', method: 'POST', path: '/', headers: [], body: '', ok: '200-299', keep: [] });
    const opt = (pairs) => pairs.map(([v, t]) => ({ v, t }));
    const steps = au.steps.map((st, i) => {
      const acc = accs.find((a) => a.id === st.acc),
        envs = acc ? acc.has.map((e) => ({ v: e, t: e || 'The same in every environment' })) : [],
        hid = 'au-' + i,
        move = (j) => {
          const x = au.steps.slice();
          const [y] = x.splice(i, 1);
          x.splice(j, 0, y);
          upA({ steps: x });
        };
      const v = {
        hid,
        n: i + 1,
        gl: 'Step ' + (i + 1) + ', ' + (st.name || ''),
        name: st.name,
        onName: (e) => upS(i, { name: e.target.value }),
        how: st.how,
        hows: opt(
          (st.how === 'awx' ? [['awx', 'An AWX job template: removed in 2.2, choose another kind']] : []).concat([
            ['http', 'A call written by hand, a pasted curl, or a webhook'],
            ['model', 'An action of an API model (Swagger)'],
          ]),
        ),
        onHow: (e) => {
          const h = e.target.value;
          upS(
            i,
            h === 'model'
              ? { how: h, auth: st.auth === 'none' ? 'basic' : st.auth, model: st.model || '', op: st.op || '', map: st.map || {} }
              : h === 'awx'
                ? st
                : { how: h, method: st.method || 'POST', path: st.path || '/', headers: st.headers || [], body: st.body || '' },
          );
        },
        base: st.base,
        onBase: (e) => upS(i, { base: e.target.value }),
        basePh: 'https://pc-anna.emeagso2026.local:9440',
        auth: st.auth,
        auths: opt(
          [
            ['basic', 'User name and password'],
            ['bearer', 'A token (Bearer)'],
          ].concat(st.how === 'model' ? [] : [['none', 'No sign-in (a webhook)']]),
        ),
        onAuth: (e) => upS(i, { auth: e.target.value }),
        needAcc: st.auth !== 'none',
        acc: st.acc,
        accOpts: [{ v: '', t: accs.length ? 'Choose an account' : 'No account without approval has a password' }].concat(accs.map((a) => ({ v: a.id, t: a.name + (a.desc ? ', ' + a.desc : '') }))),
        onAcc: (e) => {
          const a = accs.find((x) => x.id === e.target.value);
          upS(i, { acc: e.target.value, env: a ? a.has[0] : '' });
        },
        accHelp: st.auth === 'bearer' ? 'The token is the password of this account in the vault.' : '',
        hasEnvs: envs.length > 1,
        env: st.env,
        envs,
        onEnv: (e) => upS(i, { env: e.target.value }),
        isBasic: st.auth === 'basic',
        short: st.login === 'short',
        toggleShort: () => upS(i, { login: st.login === 'short' ? 'full' : 'short' }),
        isModel: st.how === 'model',
        isHttp: st.how === 'http',
        isAwx: st.how === 'awx',
        ok: st.ok || '200-299',
        onOk: (e) => upS(i, { ok: e.target.value }),
        keep: (st.keep || []).map((k, j) => ({
          hid: hid + '-k' + j,
          name: k.name,
          path: k.path,
          onName: (e) => upS(i, { keep: st.keep.map((x, m) => (m === j ? { ...x, name: e.target.value } : x)) }),
          onPath: (e) => upS(i, { keep: st.keep.map((x, m) => (m === j ? { ...x, path: e.target.value } : x)) }),
          del: () => upS(i, { keep: st.keep.filter((x, m) => m !== j) }),
        })),
        addKeep: () => upS(i, { keep: (st.keep || []).concat({ name: '', path: '$.' }) }),
        canUp: i > 0,
        canDown: i < au.steps.length - 1,
        moveUp: () => move(i - 1),
        moveDown: () => move(i + 1),
        del: () => upA({ steps: au.steps.filter((x, j) => j !== i) }),
        kindTxt: autoKind(st),
        kindBg: KIND_COLORS[autoKind(st)][0],
        kindFg: KIND_COLORS[autoKind(st)][1],
        dryNow: {
          send: 'In a dry run it is sent: it only reads.',
          skip: 'In a dry run it is not sent.',
          check: 'In a dry run a GET to its address is sent instead.',
        }[autoDry(st)],
        dryCan: !(st.how === 'http' && st.method === 'GET'),
        dry: autoDry(st),
        dryOpts: opt(
          [
            ['check', 'Send a GET to its address instead: checks the address, the sign-in, and that it exists'],
            ['skip', 'Send nothing (such as a webhook)'],
          ].concat(st.how === 'http' ? [['send', 'Send it: this call only reads (such as a v3 …/list)']] : []),
        ),
        onDry: (e) => upS(i, { dry: e.target.value }),
      };
      if (st.how === 'http') {
        const pasted = s.curl[i] || '';
        Object.assign(v, {
          method: st.method,
          methods: opt(['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].map((m) => [m, m])),
          onMethod: (e) => upS(i, { method: e.target.value }),
          path: st.path,
          onPath: (e) => upS(i, { path: e.target.value }),
          headers: (st.headers || []).map((h, j) => ({
            hid: hid + '-h' + j,
            k: h.k,
            v: h.v,
            onK: (e) => upS(i, { headers: st.headers.map((x, m) => (m === j ? { ...x, k: e.target.value } : x)) }),
            onV: (e) => upS(i, { headers: st.headers.map((x, m) => (m === j ? { ...x, v: e.target.value } : x)) }),
            del: () => upS(i, { headers: st.headers.filter((x, m) => m !== j) }),
          })),
          addHeader: () => upS(i, { headers: (st.headers || []).concat({ k: '', v: '' }) }),
          body: st.body,
          onBody: (e) => upS(i, { body: e.target.value }),
          bodyLint: h(LintNote, { key: 'bl' + i, call, kind: 'json', text: filled(st.body), what: 'The body' }), // 2.3c: the placeholders count as values
          curl: pasted,
          onCurl: (e) => this.setState({ curl: { ...this.state.curl, [i]: e.target.value } }),
          noCurl: !pasted.trim(),
          curlLint: h(LintNote, { key: 'cl' + i, call, kind: 'json', text: (pasted.trim() && !curlRead(pasted).error && curlRead(pasted).body) || '', what: 'The body in it' }),
          readCurl: () => {
            const c = curlRead(pasted);
            if (c.error) return toast(c.error);
            upS(i, { method: c.method, base: c.base, path: c.path, headers: c.headers, body: c.body });
            this.setState({ curl: { ...this.state.curl, [i]: '' } });
            toast('Read' + (c.dropped.length ? '. Not kept: ' + c.dropped.join(', ') + ' (the sign-in comes from the vault account)' : ''));
          },
          fromBody: () => {
            const r = demFieldsFromBody(d.fields, st.body);
            if (r.error) return toast(r.error);
            this.up({ fields: d.fields.concat(r.fields), auto: { ...au, steps: au.steps.map((x, j) => (j === i ? { ...x, body: r.body } : x)) } });
            toast(nOf(r.fields.length, 'field', 'fields') + ' added to the form, at the end');
          },
        });
      }
      if (st.how === 'awx')
        v.awxGone =
          'AWX job template ' +
          (st.tpl || '') +
          ': AWX steps were removed in 2.2 (AWX has had no release since July 2024). This step is kept so you can see it, but the form cannot be saved or published until you change it to another kind, or remove it.';
      if (st.how === 'model') {
        const ops = this.opsOf(st.model),
          op = ops.find((o) => o.id === st.op),
          specs = op ? op.fields.filter((f) => !f.when) : [],
          mp = st.map || {},
          shownSpecs = s.allIn[i] ? specs : specs.filter((f) => f.required || mp[f.id]);
        const setMap = (nm) => upS(i, { map: nm });
        Object.assign(v, {
          model: st.model || '',
          models: [{ v: '', t: S.models.length ? 'Choose a model' : 'No API model yet: add one in API forms' }].concat(S.models.map((m) => ({ v: m.id, t: m.name }))),
          onModel: (e) => upS(i, { model: e.target.value, op: '', map: {} }),
          op: st.op || '',
          opOpts: [{ v: '', t: op || !st.model ? 'Choose an action' : ops.length ? 'Choose an action' : 'Reading the model…' }].concat(ops.map((o) => ({ v: o.id, t: o.title + ' · ' + o.path }))),
          onOp: (e) => upS(i, { op: e.target.value, map: {} }),
          hasOp: !!op,
          inputs: shownSpecs.slice(0, 200).map((f, j) => {
            const m = mp[f.id] || { m: '', v: '' };
            return {
              hid: hid + '-i' + j,
              label: f.label + (f.required ? ' (needed)' : ''),
              key: f.key + ', ' + f.in + (f.secret ? ', secret' : ''),
              sel: m.m === 'field' ? 'f:' + m.v : m.m,
              opts: [{ v: '', t: f.required ? 'Not filled yet' : 'Not sent' }]
                .concat(inputs.map((x) => ({ v: 'f:' + x.id, t: 'Field: ' + x.label })))
                .concat([
                  { v: 'fixed', t: 'A fixed value' },
                  { v: 'text', t: 'A text with placeholders' },
                ])
                .concat(f.secret ? [{ v: 'vault', t: 'The password of the vault account' }] : []),
              onSel: (e) => {
                const x = e.target.value,
                  nm = { ...mp };
                if (!x) delete nm[f.id];
                else nm[f.id] = x.startsWith('f:') ? { m: 'field', v: x.slice(2) } : { m: x, v: m.m === x ? m.v : '' };
                setMap(nm);
              },
              hasV: m.m === 'fixed' || m.m === 'text',
              v: m.v,
              onV: (e) => setMap({ ...mp, [f.id]: { ...m, v: e.target.value } }),
              miss: f.required && !mp[f.id],
              bg: f.required && !mp[f.id] ? '#fff4d6' : '#ffffff',
            };
          }),
          moreIn: specs.length > shownSpecs.length ? 'Show all ' + specs.length + ' inputs' : s.allIn[i] && specs.length ? 'Only the needed and filled inputs' : '',
          toggleIn: () => this.setState({ allIn: { ...s.allIn, [i]: !s.allIn[i] } }),
          makeFields: () => {
            const todo = specs.filter((f) => f.required && !mp[f.id] && !f.secret);
            if (!todo.length) return toast('Every needed input is filled');
            const made = [],
              nm = { ...mp };
            todo.forEach((f) => {
              const x = demFieldFromSpec(d.fields.concat(made), f);
              made.push(x);
              nm[f.id] = { m: 'field', v: x.id };
            });
            this.up({ fields: d.fields.concat(made), auto: { ...au, steps: au.steps.map((x, j) => (j === i ? { ...x, map: nm } : x)) } });
            toast(nOf(made.length, 'field', 'fields') + ' added to the form, at the end');
          },
        });
      }
      return v;
    });
    return {
      au: {
        on: !!au.on,
        toggleOn: () => upA({ on: !au.on, steps: au.steps.length || au.on ? au.steps : [newStep(1)] }),
        teamRuns: au.when !== 'approved',
        selfRuns: au.when === 'approved',
        pickTeam: () => upA({ when: 'team' }),
        pickSelf: () => upA({ when: 'approved' }),
        bdTeam: au.when !== 'approved' ? '2px solid #2a1210' : '1px solid #ecd9d7',
        bdSelf: au.when === 'approved' ? '2px solid #2a1210' : '1px solid #ecd9d7',
        selfHelp: d.approve ? 'Once a manager approves the demand.' : 'Nobody approves this form: as soon as a demand is sent.',
        done: !!au.done,
        toggleDone: () => upA({ done: !au.done }),
        chips,
        steps,
        canAdd: au.steps.length < 5,
        add: () => upA({ steps: au.steps.concat(newStep(au.steps.length + 1)) }),
        noAccs: !accs.length,
        warn: (() => {
          const risky = au.steps.map((st, i) => [i + 1, autoKind(st)]).filter(([, k]) => k === 'changes' || k === 'deletes');
          if (au.when !== 'approved' || !risky.length) return '';
          const parts = risky.map(([n, k], j) => (j ? 'step ' : 'Step ') + n + ' ' + k);
          return (
            'This form runs by itself as soon as ' +
            (d.approve ? 'a manager approves' : 'a demand is sent') +
            ', and ' +
            (parts.length > 1 ? parts.slice(0, -1).join(', ') + ' and ' + parts[parts.length - 1] : parts[0].toLowerCase()) +
            ' existing things. Test it with a dry run first, or choose The team presses Run.'
          );
        })(),
        ...this.testVals(d, au),
        calls: (s.calls || []).map((c) => ({ ...c, ok: !c.error })),
        hasCalls: !!s.calls,
        preview: async () => {
          try {
            const r = await call('POST', '/api/demand-forms/automation/preview', { fields: d.fields, auto: au, answers: demAnswers(d.fields, s.pans).out });
            this.setState({ calls: r.calls, err: '' });
          } catch (e) {
            this.setState({ err: e.message, calls: null });
          }
        },
      },
    };
  }
  edit(d) {
    this.setState({ d: JSON.parse(JSON.stringify(d)), sel: null, tab: 'fields', ptab: 'look', over: -1, preview: false, pans: demStart(d.fields), del: false, err: '', dirty: false });
  }
  up(o) {
    this.setState({ d: { ...this.state.d, ...o }, dirty: true, err: '' });
  }
  upField(id, o) {
    this.up({ fields: this.state.d.fields.map((f) => (f.id === id ? { ...f, ...o } : f)) });
  }
  insert(i, f) {
    const fs = this.state.d.fields.slice();
    fs.splice(i, 0, f);
    this.up({ fields: fs });
    this.setState({ sel: f.id, ptab: 'look' });
  }
  dropAt(i) {
    const g = this.dragging,
      fs = this.state.d.fields;
    this.dragging = null;
    this.setState({ over: -1 });
    if (!g) return;
    if (g.move) {
      const from = fs.findIndex((f) => f.id === g.move);
      if (from < 0) return;
      const x = fs.slice();
      const [f] = x.splice(from, 1);
      x.splice(i > from ? i - 1 : i, 0, f);
      this.up({ fields: x });
      this.setState({ sel: f.id });
    } else this.insert(i, demNewField(fs, g.kind, g.data));
  }
  async save(quiet) {
    const d = this.state.d,
      body = { name: d.name, cat: d.cat, descr: d.descr, icon: d.icon, fields: d.fields, who: d.who, approve: d.approve, team: d.team, time: d.time, auto: d.auto || {} };
    this.setState({ busy: true });
    try {
      const r = await call(d.id ? 'PUT' : 'POST', '/api/demand-forms' + (d.id ? '/' + d.id : ''), body);
      if (r.state) set(r.state);
      this.setState({ busy: false, dirty: false, err: '', d: { ...this.state.d, id: d.id || r.id } });
      if (!quiet) toast('Saved: a draft until you publish');
      return d.id || r.id;
    } catch (e) {
      this.setState({ busy: false, err: e.message });
      return null;
    }
  }
  renderVals() {
    const s = this.state,
      D = DEM(),
      adm = D.admin || { forms: [], managers: false };
    if (!s.d) {
      const offers = adm.forms.flatMap((f) => f.offers.map((o) => ({ ...o, form: f })));
      const stOf = (f) =>
        !f.published
          ? ['Draft', '#f8f0ef', '#2a1210']
          : !f.on
            ? ['Hidden', '#eeeeee', '#4b4b4b']
            : f.changedSince
              ? ['Published, draft changed', '#fff4d6', '#4a2f00']
              : ['Published', '#dff3e4', '#14532d'];
      const teamName = (id) => (S.teams.find((t) => t.id === id) || {}).name || '';
      return {
        tList: true,
        noManager: !adm.managers,
        newForm: () => this.edit(demBlank()),
        newSample: () => this.setState({ sample: !this.state.sample }), // 2.3c: New form from a sample
        sampleBox: this.state.sample
          ? h(FormFromSample, {
              key: 'sample',
              call,
              toast,
              curlRead,
              accounts: S.accounts.map((x) => ({ id: x.id, name: x.name })),
              onCancel: () => this.setState({ sample: false }),
              onDone: (f) => (this.setState({ sample: false }), this.edit(f)),
            })
          : null,
        hasOffers: offers.length > 0,
        noForms: !adm.forms.length,
        offers: offers.map((o) => {
          const fl = o.form.fields.find((x) => x.id === o.f);
          return {
            v: o.v,
            where: 'in ' + (fl ? fl.label : o.f) + ', form ' + o.form.name + ', DEM-' + String(o.num).padStart(4, '0'),
            keep: () => act('POST', '/api/demand-forms/' + o.form.id + '/offers', { id: o.id, keep: true }, 'Kept: ' + o.v + ' is now in the list'),
            drop: () => act('POST', '/api/demand-forms/' + o.form.id + '/offers', { id: o.id, keep: false }, 'Not kept'),
          };
        }),
        forms: adm.forms.map((f) => {
          const [st, bg, fg] = stOf(f);
          return {
            name: f.name,
            descr: f.descr,
            cat: f.cat || 'Other',
            st,
            stBg: bg,
            stFg: fg,
            n: f.n,
            who: f.who.mode === 'all' ? 'Everyone' : f.who.mode === 'admins' ? 'Admins only' : f.who.teams.map(teamName).filter(Boolean).join(', '),
            team: teamName(f.team) || 'The admins',
            approve: f.approve,
            open: () => this.edit(f),
          };
        }),
        examples: DEM_EX.map((x) => ({
          name: x.name,
          pick: () => {
            let name = x.name,
              i = 2;
            while (adm.forms.some((f) => f.name.toLowerCase() === name.toLowerCase())) name = x.name + ' (' + i++ + ')';
            this.edit({ ...demBlank(), ...JSON.parse(JSON.stringify(x)), name });
          },
        })),
      };
    }
    const d = s.d,
      saved = adm.forms.find((f) => f.id === d.id),
      fs = d.fields;
    const [st, stBg, stFg] =
      !saved || !saved.published
        ? ['Draft', '#f8f0ef', '#2a1210']
        : !saved.on
          ? ['Hidden', '#eeeeee', '#4b4b4b']
          : s.dirty || saved.changedSince
            ? ['Published, draft changed', '#fff4d6', '#4a2f00']
            : ['Published', '#dff3e4', '#14532d'];
    const views = [
      ['fields', 'Fields'],
      ['who', 'Who can ask'],
      ['appr', 'Approval and team'],
      ['auto', 'Automation'],
    ];
    const out = {
      tEdit: true,
      title: d.name || 'New form',
      d,
      st,
      stBg,
      stFg,
      err: s.err,
      busy: s.busy,
      curly: '{{field}}',
      back: () => {
        if (s.dirty && !window.confirm('Leave without saving the changes?')) return;
        this.setState({ d: null });
      },
      preview: s.preview,
      previewLabel: s.preview ? 'Back to the design' : 'Preview',
      togglePreview: () => this.setState({ preview: !s.preview, pans: s.preview ? s.pans : demStart(fs) }),
      tabs: views.map(([k, name]) => ({
        name,
        on: s.tab === k && !s.preview,
        bg: s.tab === k && !s.preview ? '#ffffff' : 'transparent',
        fw: s.tab === k && !s.preview ? 600 : 500,
        pick: () => this.setState({ tab: k, preview: false }),
      })),
      save: () => this.save(),
      publish: async () => {
        const id = await this.save(true);
        if (!id) return;
        try {
          const r = await call('POST', '/api/demand-forms/' + id + '/publish');
          if (r.state) set(r.state);
          this.setState({ err: '' });
          toast('Published in IT demands');
        } catch (e) {
          this.setState({ err: e.message });
        }
      },
      showPreview: s.preview,
      tFields: !s.preview && s.tab === 'fields',
      tWho: !s.preview && s.tab === 'who',
      tAppr: !s.preview && s.tab === 'appr',
      tAuto: !s.preview && s.tab === 'auto',
    };
    if (s.preview) out.pitems = demFieldVals('df-p-', fs, s.pans, (id, v) => this.setState({ pans: { ...this.state.pans, [id]: v } }), {});
    if (out.tFields) Object.assign(out, this.fieldVals(d, fs));
    if (out.tAuto) Object.assign(out, this.autoVals(d));
    if (out.tWho) {
      const m = d.who.mode;
      Object.assign(out, {
        whoModes: [
          ['all', 'Everyone'],
          ['teams', 'Some teams'],
          ['admins', 'Admins only'],
        ].map(([k, name]) => ({ name, on: m === k, bd: m === k ? '2px solid #2a1210' : '1px solid #ecd9d7', pick: () => this.up({ who: { ...d.who, mode: k } }) })),
        whoTeamsOn: m === 'teams',
        noTeams: !S.teams.length,
        whoTeams: S.teams.map((t) => {
          const on = d.who.teams.includes(t.id);
          return { id: 'df-wt-' + t.id, name: t.name, on, toggle: () => this.up({ who: { ...d.who, teams: on ? d.who.teams.filter((x) => x !== t.id) : d.who.teams.concat(t.id) } }) };
        }),
        whoHelp:
          m === 'all'
            ? 'Everyone who signs in to IT Factory sees this form in IT demands.'
            : m === 'teams'
              ? 'Only the members of the teams ticked see it. Admins always do.'
              : 'Only the admins see it, for their own demands.',
      });
    }
    if (out.tAppr)
      Object.assign(out, {
        toggleApprove: () => this.up({ approve: !d.approve }),
        noManager: !adm.managers && d.approve,
        teamOpts: [{ v: '', t: 'The admins' }].concat(S.teams.map((t) => ({ v: t.id, t: t.name }))),
        onTeam: (e) => this.up({ team: e.target.value }),
        catOpts: uniq(
          adm.forms
            .map((f) => f.cat)
            .filter(Boolean)
            .concat(['Network', 'Compute', 'Storage', 'Accounts', 'Security']),
        ).sort(),
        onCat: (e) => this.up({ cat: e.target.value }),
        onTime: (e) => this.up({ time: e.target.value }),
        stHelp: !saved
          ? 'Not saved yet.'
          : !saved.published
            ? 'A draft: nobody sees it in IT demands.'
            : saved.on
              ? 'Published: people see it in IT demands' + (saved.n ? ', and sent ' + nOf(saved.n, 'demand', 'demands') : '') + '.'
              : 'Hidden: published before, but nobody sees it now. Publish to show it again.',
        canHide: !!saved && saved.on,
        hide: () => act('POST', '/api/demand-forms/' + d.id + '/unpublish', undefined, 'Hidden from IT demands'),
        delLabel: s.del ? 'Click again to delete the form' : 'Delete the form',
        del: async () => {
          if (!d.id) return this.setState({ d: null });
          if (!s.del) return this.setState({ del: true });
          if (await act('DELETE', '/api/demand-forms/' + d.id, undefined, 'Form deleted. Its demands keep their answers.')) this.setState({ d: null });
        },
      });
    return out;
  }
  fieldVals(d, fs) {
    const s = this.state,
      dragEnd = () => {
        this.dragging = null;
        this.setState({ over: -1 });
      };
    const start = (g) => (e) => {
      this.dragging = g;
      try {
        e.dataTransfer.setData('text/plain', g.move || g.kind);
        e.dataTransfer.effectAllowed = g.move ? 'move' : 'copy';
      } catch (x) {
        /* some browsers refuse: the drag still works */
      }
    };
    const over = (i) => (e) => {
      if (!this.dragging) return;
      e.preventDefault();
      if (this.state.over !== i) this.setState({ over: i });
    };
    const drop = (i) => (e) => {
      e.preventDefault();
      e.stopPropagation();
      this.dropAt(i);
    };
    const move = (i, j) => {
      const x = fs.slice();
      [x[i], x[j]] = [x[j], x[i]];
      this.up({ fields: x });
    };
    const out = {
      dragEnd,
      icons: Object.entries(DEM_ICONS).map(([k, name]) => ({
        ...demIcon(k),
        name,
        on: d.icon === k,
        bd: d.icon === k ? '2px solid #2a1210' : '1px solid #ecd9d7',
        bg: d.icon === k ? '#f8f0ef' : '#ffffff',
        pick: () => this.up({ icon: k }),
      })),
      onName: (e) => this.up({ name: e.target.value }),
      onDescr: (e) => this.up({ descr: e.target.value }),
      palette: DEM_KINDS.map(([k, name, glyph]) => ({ name, glyph, aria: 'Add ' + name.toLowerCase(), dragStart: start({ kind: k }), add: () => this.insert(fs.length, demNewField(fs, k)) })),
      adoPalette: Object.entries(DEM_DATA).map(([k, name]) => ({
        name,
        aria: 'Add a list of ' + name.toLowerCase(),
        dragStart: start({ kind: 'list', data: k }),
        add: () => this.insert(fs.length, demNewField(fs, 'list', k)),
      })),
      canvas: fs.map((f, i) => ({
        zone: s.over === i,
        on: s.sel === f.id,
        bd: s.sel === f.id ? '2px solid #2a1210' : '1px solid #ecd9d7',
        title: f.kind === 'help' ? f.help : f.label || '(no label)',
        fw: f.kind === 'heading' ? 700 : f.kind === 'help' ? 400 : 600,
        fs: f.kind === 'heading' ? '19px' : '16px',
        req: !!f.req,
        ado: f.src === 'ado',
        look: demLook(f, fs),
        note: demWhenText(f, fs),
        dragStart: start({ move: f.id }),
        over: over(i),
        drop: drop(i),
        pick: () => this.setState({ sel: f.id }),
        first: i === 0,
        last: i === fs.length - 1,
        up: () => move(i, i - 1),
        down: () => move(i, i + 1),
        remove: () => {
          this.up({ fields: fs.filter((x) => x.id !== f.id).map((x) => (x.when && x.when.f === f.id ? { ...x, when: null } : x)) });
          if (s.sel === f.id) this.setState({ sel: null });
        },
        upAria: 'Move ' + (f.label || 'the help text') + ' up',
        downAria: 'Move ' + (f.label || 'the help text') + ' down',
        removeAria: 'Remove ' + (f.label || 'the help text'),
      })),
      zoneEnd: s.over === fs.length && fs.length > 0,
      emptyCanvas: !fs.length,
      overEnd: over(fs.length),
      dropEnd: drop(fs.length),
    };
    const f = fs.find((x) => x.id === s.sel);
    out.noSel = !f;
    out.p = { on: !!f };
    if (!f) return out;
    const set = (o) => this.upField(f.id, o),
      input = DEM_INPUTS.includes(f.kind),
      choice = f.kind === 'list' || f.kind === 'multi';
    out.ptabs = [
      ['look', 'Look'],
      ['values', 'Values'],
      ['rules', 'Rules'],
    ].map(([k, name]) => ({ name, on: s.ptab === k, bg: s.ptab === k ? '#f8f0ef' : 'transparent', fw: s.ptab === k ? 600 : 500, pick: () => this.setState({ ptab: k }) }));
    out.pLook = s.ptab === 'look';
    out.pValues = s.ptab === 'values';
    out.pRules = s.ptab === 'rules';
    const above = fs.slice(0, fs.indexOf(f)).filter((x) => DEM_INPUTS.includes(x.kind) && x.kind !== 'table'),
      w = f.when,
      wf = w && above.find((x) => x.id === w.f);
    const wVals = wf
      ? wf.kind === 'yesno'
        ? [
            { v: 'yes', t: 'Yes' },
            { v: 'no', t: 'No' },
          ]
        : ['list', 'multi'].includes(wf.kind)
          ? demOpts(wf)
          : null
      : null;
    Object.assign(out.p, {
      id: f.id,
      title: f.kind === 'help' ? 'Help text' : f.label || '(no label)',
      kindName: DEM_KIND_NAME[f.kind] + (f.src === 'ado' ? ', from IT Factory' : ''),
      hasLabel: f.kind !== 'help',
      labelName: f.kind === 'heading' ? 'Heading' : 'Label',
      label: f.label,
      onLabel: (e) => set({ label: e.target.value }),
      helpName: f.kind === 'help' ? 'Text' : 'Help under the field',
      help: f.help || '',
      onHelp: (e) => set({ help: e.target.value }),
      isChoice: choice,
      isList: f.kind === 'list',
      own: choice && f.src !== 'ado',
      adoOn: choice && f.src === 'ado',
      pickOwn: () => set({ src: 'own', opts: f.opts && f.opts.length ? f.opts : ['First choice', 'Second choice'] }),
      pickAdo: () => set({ src: 'ado', data: f.data || 'envs', of: f.of || '', new: false }),
      optsText: (f.opts || []).join('\n'),
      onOpts: (e) => set({ opts: e.target.value.split('\n').map((x) => x.slice(0, 80)) }),
      newOn: !!f.new,
      toggleNew: () => set({ new: !f.new }),
      data: f.data || 'envs',
      dataOpts: Object.entries(DEM_DATA).map(([v, t]) => ({ v, t })),
      onData: (e) => set({ data: e.target.value, of: e.target.value === 'kind' ? CFG.type.all()[0] || '' : '' }),
      isKind: f.data === 'kind',
      types: CFG.type.all(),
      of: f.of || '',
      onOf: (e) => set({ of: e.target.value }),
      isAhv: f.data === 'ahv',
      booking: f.of === 'booking',
      toggleBooking: () => set({ of: f.of === 'booking' ? '' : 'booking' }),
      count: choice && f.src === 'ado' ? nOf(demChoices(f.data, f.of).length, 'choice for you', 'choices for you') : '',
      isTable: f.kind === 'table',
      rows: String(f.rows || 10),
      onRows: (e) => set({ rows: Math.max(1, Math.min(50, +e.target.value.replace(/\D/g, '') || 1)) }),
      colsFull: (f.cols || []).length >= 8,
      addCol: () => {
        let n = 1;
        while (f.cols.some((k) => k.id === 'c' + n)) n++;
        set({ cols: f.cols.concat({ id: 'c' + n, label: 'Column ' + n, kind: 'text', opts: [] }) });
      },
      cols: (f.cols || []).map((k, i) => {
        const setK = (o) => set({ cols: f.cols.map((y, j) => (j === i ? { ...y, ...o } : y)) });
        return {
          label: k.label,
          onLabel: (e) => setK({ label: e.target.value }),
          kind: k.kind,
          onKind: (e) => setK({ kind: e.target.value, opts: e.target.value === 'list' ? (k.opts.length ? k.opts : ['A', 'B']) : [] }),
          isList: k.kind === 'list',
          isNum: k.kind === 'number',
          opts: h(Values, {
            id: 'df-ko-' + k.id,
            one: 'Choice of ' + (k.label || 'this column'),
            many: 'Choices of ' + (k.label || 'this column'),
            add: 'Add a choice',
            list: k.opts,
            onList: (l) => setK({ opts: l }),
            cut: COMMAS,
            clean: (x) => x.slice(0, 80),
            most: 60,
            width: 130,
            small: true,
            plain: true,
          }),
          min: k.min ?? '',
          max: k.max ?? '',
          onMin: (e) => setK({ min: demNum(e.target.value) }),
          onMax: (e) => setK({ max: demNum(e.target.value) }),
          remove: () => (f.cols.length > 1 ? set({ cols: f.cols.filter((_, j) => j !== i) }) : toast('Keep at least one column')),
          labelAria: 'Name of column ' + (i + 1),
          kindAria: 'Kind of column ' + (i + 1),
          optsAria: 'Choices of column ' + (i + 1),
          minAria: 'Minimum of column ' + (i + 1),
          maxAria: 'Maximum of column ' + (i + 1),
          removeAria: 'Remove column ' + (i + 1),
        };
      }),
      hasDefault: ['text', 'long', 'number', 'date'].includes(f.kind) || (f.kind === 'list' && f.src !== 'ado'),
      def: f.default || '',
      onDef: (e) => set({ default: e.target.value }),
      noValues: !choice && f.kind !== 'table' && !['text', 'long', 'number', 'date'].includes(f.kind),
      isInput: input,
      req: !!f.req,
      toggleReq: () => set({ req: !f.req }),
      hasRange: ['number', 'text', 'long'].includes(f.kind),
      minName: f.kind === 'number' ? 'Smallest' : 'Fewest characters',
      maxName: f.kind === 'number' ? 'Largest' : 'Most characters',
      min: f.min ?? '',
      max: f.max ?? '',
      onMin: (e) => set({ min: demNum(e.target.value) }),
      onMax: (e) => set({ max: demNum(e.target.value) }),
      isText: f.kind === 'text',
      pattern: f.pattern || '',
      onPattern: (e) => set({ pattern: e.target.value }),
      whenF: w ? w.f : '',
      whenFields: [{ v: '', t: above.length ? 'Always shown' : 'Always shown (no field above to depend on)' }].concat(above.map((x) => ({ v: x.id, t: x.label || x.id }))),
      onWhenF: (e) => set({ when: e.target.value ? { f: e.target.value, op: 'is', v: '' } : null }),
      hasWhen: !!wf,
      whenOp: w ? w.op : 'is',
      onWhenOp: (e) => set({ when: { ...w, op: e.target.value } }),
      whenNeedsV: !!w && ['is', 'not'].includes(w.op),
      whenPick: !!wVals,
      whenType: !wVals,
      whenVals: [{ v: '', t: 'Choose…' }].concat(wVals || []),
      whenV: w ? w.v : '',
      onWhenV: (e) => set({ when: { ...w, v: e.target.value } }),
    });
    return out;
  }
}

// ---------- replication and copies (2.0): see itfactory/replication.py
const bytesText = (n) => (n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? (n / 1e6).toFixed(1) + ' MB' : n >= 1e3 ? Math.round(n / 1e3) + ' KB' : n + ' bytes');
const isoWhen = (iso) => (iso ? demWhen(Date.parse(iso)) : '');
class Replication extends Base {
  state = { v: null, f: null, busy: false, objs: null, err: '' };
  componentDidMount() {
    this.load();
  }
  async load() {
    try {
      const v = await call('GET', '/api/replication');
      this.setState({ v, f: this.state.f || this.form(v.s3), err: '' });
    } catch (e) {
      this.setState({ err: e.message });
    }
  }
  form(x) {
    return { on: x.on, endpoint: x.endpoint, bucket: x.bucket, prefix: x.prefix, region: x.region, access: x.access, secret: '', password: '', every: String(x.every), at: x.at, keep: String(x.keep) };
  }
  renderVals() {
    const s = this.state,
      v = s.v,
      f = s.f || { on: false, endpoint: '', bucket: '', prefix: 'itfactory/', region: 'us-east-1', access: '', secret: '', password: '', every: '24', at: '02', keep: '14' };
    const up = (k) => (e) => this.setState({ f: { ...this.state.f, [k]: e.target.value } });
    const run = async (method, path, body, ok, after) => {
      this.setState({ busy: true });
      const r = await act(method, path, body, ok);
      this.setState({ busy: false });
      if (r && r.repl) this.setState({ v: r.repl });
      if (r && after) after(r);
      return r;
    };
    const out = {
      err: s.err,
      f,
      busy: s.busy,
      on: Object.fromEntries(['endpoint', 'bucket', 'prefix', 'region', 'access', 'secret', 'password', 'every', 'at', 'keep'].map((k) => [k, up(k)])),
      toggleOn: () => this.setState({ f: { ...f, on: !f.on } }),
      everyOpts: [1, 2, 3, 4, 6, 8, 12, 24, 48, 168].map((h) => ({ v: String(h), t: h === 1 ? 'hour' : h === 24 ? 'day' : h === 48 ? '2 days' : h === 168 ? 'week' : h + ' hours' })),
      atOpts: Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0')).map((h) => ({ v: h, t: h + ':00' })),
      save: () => run('PUT', '/api/replication/s3', { ...f, every: +f.every || 24, keep: +f.keep || 14 }, 'Saved', () => this.setState({ f: { ...this.state.f, secret: '', password: '' } })),
      test: () => run('POST', '/api/replication/s3/test', undefined, 'The bucket works: a test file was written, listed and deleted'),
      exportNow: () => run('POST', '/api/replication/s3/export', undefined, null, (r) => toast('Sent: ' + r.key + ', ' + bytesText(r.size) + (r.deleted ? '; ' + r.deleted + ' older deleted' : ''))),
      exportLabel: s.busy ? 'Working…' : 'Export now',
      list: async () => {
        try {
          const r = await call('POST', '/api/replication/s3/list');
          this.setState({ objs: r.objects });
        } catch (e) {
          toast(e.message);
        }
      },
      hasObjs: !!(s.objs && s.objs.length),
      noObjs: !!(s.objs && !s.objs.length),
      objs: (s.objs || []).map((o) => ({ key: o.key, size: bytesText(o.size), at: isoWhen(o.at) })),
    };
    if (!v) return { ...out, copies: [], mixed: '', stText: 'Reading…', stFg: '#6b5552', reps: [], sbText: '', s3Text: '', noTest: true, skPh: '', pwPh: '' };
    const vers = uniq(v.copies.filter((x) => x.alive && !x.waits).map((x) => x.v));
    const st = v.streaming;
    const sb = v.standby || {},
      x3 = v.s3;
    return {
      ...out,
      copies: v.copies.map((x) => ({
        name: x.name + (x.me ? ' (this one)' : ''),
        v: x.v,
        st: x.waits ? 'Waits for a failover' : x.alive ? 'Running' : 'Stopped', // 2.5e: with two servers, the one that follows
        fg: x.waits ? '#4f6563' : x.alive ? '#0b6b4a' : '#8a4b00',
        seen: isoWhen(x.seen),
      })),
      mixed: vers.length > 1 ? 'Copies of different versions run on the same database (' + vers.join(', ') + '): update the others now, with their Updates page or git pull.' : '',
      stText:
        st.role === 'primary'
          ? 'This database sends its changes to ' + nOf(st.replicas.length, 'replica', 'replicas') + '.'
          : st.role === 'replica'
            ? 'This database is a read-only replica.'
            : st.role === 'alone'
              ? 'No replica receives the changes of this database.'
              : 'The replication status is not known.',
      stFg: st.role === 'primary' ? '#0b6b4a' : '#6b5552',
      hasReps: st.replicas.length > 0,
      reps: st.replicas.map((r) => ({
        who: (r.name || 'replica') + (r.addr ? ', ' + r.addr : ''),
        state: (r.state || 'unknown') + (r.sync ? ', ' + r.sync : ''),
        lag: r.lagBytes == null ? '' : bytesText(r.lagBytes) + (r.lagSeconds != null ? ', ' + r.lagSeconds.toFixed(1) + ' s' : ''),
      })),
      stErr: st.error,
      sbText: !sb.at
        ? 'No copy sent to a standby server yet.'
        : (sb.ok ? 'Last copy ' + (sb.mode === 'keep' ? 'kept' : 'restored') + ' on ' : 'Last copy failed, to ') + sb.to + ', ' + isoWhen(sb.at) + '.',
      sbFg: !sb.at ? '#6b5552' : sb.ok ? '#0b6b4a' : '#9b1219',
      sbDetail: sb.detail || '',
      s3Text: !x3.on
        ? 'Off.' + (x3.lastOk ? ' Last export ' + isoWhen(x3.lastOk) + '.' : '')
        : (x3.lastOk ? 'Last export ' + isoWhen(x3.lastOk) + ', ' + bytesText(x3.lastSize) + '. ' : 'No export sent yet. ') + (x3.next ? 'Next: ' + isoWhen(x3.next) + '.' : ''),
      s3Fg: x3.on && x3.lastOk && !x3.lastErr ? '#0b6b4a' : '#6b5552',
      s3Err: x3.lastErr ? 'Last try ' + isoWhen(x3.lastTry) + ': ' + x3.lastErr : '',
      noTest: s.busy || !x3.endpoint || !x3.hasSecret,
      skPh: x3.hasSecret ? 'Kept: type a new one to change it' : '',
      pwPh: x3.hasPassword ? 'Kept: type a new one to change it' : '',
    };
  }
}

const PAGES = {
  Security,
  Operations,
  Places,
  Clouds,
  MyClouds,
  CheckFile,
  BreakGlass,
  Keys,
  Minute,
  Business,
  Storage,
  Backups,
  Recovery,
  Deployment,
  Logs,
  FirstStart,
  MaintAdmins,
  MaintLocked,
  Addons,
  Demands,
  SubnetAsk,
  OpsAsk,
  FreeSubnets,
  DemandForms,
  MyText,
  MyAdPassword,
  AdPasswords,
  ClusterDeploy,
  ClusterNet,
  Bookings,
  Licences,
  Vpcs,
  Monitoring,
  Dns,
  MyCode,
  Code,
  Notice,
  ClusterNew,
  Updates,
  Categories: NameList,
  Types: NameList,
  SubnetImport,
  Approvals,
  Teams,
  Projects,
  DepMap,
  CompPage,
  CompAdmin,
  CompEdit,
  Export,
  ApiForms,
  FormEdit,
  FormRun,
  Network,
  NetAdmin,
  SubnetEdit,
  MySubnet: SubnetEdit,
  Maintenance,
  Database,
  Replication,
  General,
  Main,
  Environments,
  Certificates,
  MySecrets,
  Login,
  Settings,
  Connection,
  Groups,
  CertAdmin,
  EditAccount,
  Activity,
};
// why a sign-in through a provider such as Authentik did not work
function cookieMessage() {
  const m = /(?:^|; )itfactory_message="?([^;"]*)/.exec(document.cookie);
  if (!m) return '';
  document.cookie = 'itfactory_message=; max-age=0; path=/';
  try {
    return decodeURIComponent(m[1]);
  } catch (e) {
    return '';
  }
}
// Column widths. Drag the right edge of a column title to change its width; double-click it to go back to the usual widths.
// Kept for each person (prefs.cols), for each table of each page, so the same table opens the same way on any PC.
const colKey = (tb, i) => {
  const page = location.hash.slice(1).split('/')[0] || 'Main';
  const hs = [...tb.querySelectorAll('thead th')].map((x) => (x.textContent || '').replace(/[▲▼]/g, '').trim().slice(0, 20)).join('|');
  return (page + '#' + i + ':' + hs).slice(0, 120);
};
function saveCols(key, widths) {
  S.prefs = { ...(S.prefs || {}), cols: { ...((S.prefs || {}).cols || {}), [key]: widths } };
  if (!widths.length) delete S.prefs.cols[key];
  call('PUT', '/api/me/prefs', { cols: { key, widths } }).catch(() => {});
}
function fitCols(tb, widths) {
  const ths = [...tb.querySelectorAll('thead tr:first-child > th')];
  if (!widths || widths.length !== ths.length) {
    if (tb.dataset.sized) {
      tb.style.tableLayout = '';
      tb.style.width = tb.dataset.w0 || '';
      tb.style.minWidth = tb.dataset.mw0 || '';
      ths.forEach((x) => {
        x.style.width = x.dataset.w0 || '';
      });
      delete tb.dataset.sized;
    }
    return;
  }
  if (!tb.dataset.sized) {
    tb.dataset.w0 = tb.style.width;
    tb.dataset.mw0 = tb.style.minWidth;
    ths.forEach((x) => {
      x.dataset.w0 = x.style.width;
    });
    tb.dataset.sized = '1';
  }
  tb.style.tableLayout = 'fixed';
  tb.style.width = widths.reduce((a, b) => a + b, 0) + 'px';
  tb.style.minWidth = '0';
  ths.forEach((x, k) => {
    x.style.width = widths[k] + 'px';
  });
}
function sizeTables() {
  if (!S.ready) return;
  document.querySelectorAll('main table.t').forEach((tb, i) => {
    const ths = [...tb.querySelectorAll('thead tr:first-child > th')];
    if (ths.length < 2) return;
    const key = colKey(tb, i);
    fitCols(tb, ((S.prefs || {}).cols || {})[key]);
    ths.forEach((th, k) => {
      if (th.querySelector(':scope > .colgrip')) return;
      if (getComputedStyle(th).position === 'static') th.style.position = 'relative';
      const g = document.createElement('span');
      g.className = 'colgrip';
      g.setAttribute('aria-hidden', 'true');
      g.title = 'Drag to change the width. Double-click: the usual widths.';
      g.addEventListener('pointerdown', (e) => {
        e.preventDefault();
        e.stopPropagation();
        g.setPointerCapture(e.pointerId);
        const all = [...tb.querySelectorAll('thead tr:first-child > th')],
          start = all.map((x) => Math.round(x.getBoundingClientRect().width)),
          x0 = e.clientX,
          z = parseFloat(document.body.style.zoom) || 1;
        let w = start.slice(),
          moved = false;
        const move = (ev) => {
          if (Math.abs(ev.clientX - x0) < 3 && !moved) return;
          moved = true;
          w = start.slice();
          w[k] = Math.max(48, Math.round(start[k] + (ev.clientX - x0) / z));
          fitCols(tb, w);
        };
        const up = () => {
          g.removeEventListener('pointermove', move);
          g.removeEventListener('pointerup', up);
          g.removeEventListener('pointercancel', up);
          if (moved) saveCols(colKey(tb, i), w);
        };
        g.addEventListener('pointermove', move);
        g.addEventListener('pointerup', up);
        g.addEventListener('pointercancel', up);
      });
      g.addEventListener('click', (e) => e.stopPropagation());
      g.addEventListener('dblclick', (e) => {
        e.preventDefault();
        e.stopPropagation();
        fitCols(tb, null);
        saveCols(colKey(tb, i), []);
      });
      th.appendChild(g);
    });
  });
}
// 2.2: the page of a cluster or of a VM, on top of any page: from the map, Environments, Components or another VM
function overlay() {
  const o = S.over,
    close = () => set({ over: null });
  const to = {
    subnet: (id) => {
      S.netOpen = id;
      S.netIp = '';
      set({ over: null });
      go(S.role === 'Admin' ? 'NetAdmin' : 'Network');
    },
    page: (id) => {
      set({ over: null });
      location.hash = compHref(id);
    },
    cluster: (id) => set({ over: { k: 'cl', id, tab: 'ov' } }),
    vm: (cl, id) => set({ over: { k: 'vm', cl, id, from: o } }),
    prism: (id) => {
      const pc = S.elements.find((e) => e.id === id);
      return (pc && ((pc.meta || {}).prism || {}).url) || '';
    },
  };
  if (o.k === 'cl') {
    const c = S.elements.find((e) => e.id === o.id);
    if (!c) return null;
    return h(ClusterPage, {
      key: 'cl' + o.id,
      c,
      list: S.elements,
      subnets: S.subnets,
      tab: o.tab || 'ov',
      setTab: (t) => set({ over: { ...o, tab: t } }),
      close,
      openVm: (cl, id) => set({ over: { k: 'vm', cl, id, from: o } }),
      loadVms: (id) => call('GET', '/api/clusters/' + id + '/vms'),
      call,
      go: to,
      admin: S.role === 'Admin',
      makeComps: async (id, ids) => {
        const r = await act('POST', '/api/clusters/' + id + '/vms/components', { ids });
        if (r && r.made) toast(nOf(r.made.length, 'VM is', 'VMs are') + ' components now' + (r.skipped.length ? '; already components: ' + r.skipped.join(', ') : ''));
        return !!r;
      },
    });
  }
  return h(VmPage, {
    key: 'vm' + o.cl + '/' + o.id,
    cl: o.cl,
    id: o.id,
    close,
    back: o.from ? () => set({ over: o.from }) : null,
    backLabel: o.from ? (o.from.k === 'cl' ? 'Back to the cluster' : 'Back to the VM before') : '',
    load: (cl, id) => call('GET', '/api/clusters/' + cl + '/vms/' + encodeURIComponent(id)),
    go: to,
  });
}
// before someone is signed in: the sign-in page, the notice to accept, or the phone code
const before = (p) => (p === 'Code' && S.pending && S.pending.code ? p : p === 'Notice' && ((S.pending && S.pending.notice) || (S.pub.look || {}).accept) ? p : 'Login');
class App extends React.Component {
  componentDidUpdate() {
    setTimeout(sizeTables);
  }
  componentWillUnmount() {
    if (this.mo) this.mo.disconnect();
  }
  state = { page: 'Login', n: 0 };
  read() {
    const [p, a, b] = location.hash
      .slice(1)
      .split('/')
      .map((x) => {
        try {
          return decodeURIComponent(x);
        } catch (e) {
          return '';
        }
      });
    if (p === 'CompPage' && a) S.compId = a;
    // 2.5a (Jerem, 18 December 15:23): a component opened from Administration, Components goes back there, also after Edit and Save
    if (p === 'CompAdmin') keep('comp.from', p);
    else if (!['CompPage', 'CompEdit', 'ClusterNew', 'ClusterNet'].includes(p)) keep('comp.from', '');
    if (p === 'CertAdmin' && a) S.trustAddr = a; // 2.4f: opened by "Look at its certificates" of a directory, in a new tab
    if (p === 'DepMap') {
      S.focus = a ? { id: a, lv: ['1', '2', 'all'].includes(b) ? b : '1' } : null;
      if (a) {
        const c = S.elements.find((x) => x.id === a);
        S.mapView = 'map';
        S.mapSel = a;
        S.mapAlso = [];
        if (c && c.part && !S.unfold.includes(c.part)) S.unfold = S.unfold.concat(c.part);
      }
    }
    if (S.ready && MAINT_PAGES.includes(p) && PAGES[p] && !(S.mv && S.mv.on)) return 'MaintLocked';
    if (S.ready && S.role === 'Business' && !['Business', 'MyText', 'MyCode', 'MyAdPassword', 'Code', 'Login'].includes(p)) return 'Business'; // 2.3c: the Business view only
    return !S.ready ? before(p) : !PAGES[p] || p === 'Login' || p === 'Notice' || (S.role === 'User' && RED.includes(p)) ? 'Main' : p;
  }
  async componentDidMount() {
    let pend = 0;
    this.mo = new MutationObserver(() => {
      if (!pend)
        pend = requestAnimationFrame(() => {
          pend = 0;
          sizeTables();
        });
    });
    this.mo.observe(document.body, { childList: true, subtree: true });
    root = this;
    await look();
    const wanted = location.hash.slice(1);
    if (!(await load())) {
      keepAfter(wanted);
      if (!S.closed) S.loginMsg = cookieMessage();
    } else {
      const after = takeAfter();
      if (after && /^(Main)?$/.test(wanted)) location.hash = after;
    }
    S.started = true;
    this.move();
    window.addEventListener('hashchange', () => {
      if (S.ready && !S.closed) load();
      this.move();
    });
    // a menu entry always opens the first view of its page, even when that page is already open
    document.addEventListener('click', (e) => {
      const a = e.target.closest && e.target.closest('nav a[href^="#"]');
      if (!a) return;
      if (a.getAttribute('href') === '#Network') {
        S.netOpen = null;
        S.netIp = '';
      }
      if (a.getAttribute('href') === location.hash) this.move();
    });
    window.addEventListener('focus', () => {
      if (S.ready && !S.closed && !S.maint.moving) load();
    });
  }
  move() {
    const from = this.state.page,
      page = this.read();
    // 2.4f: a page that a step of First start opened shows the way back (Jerem, 18 December 12:43)
    if (page === 'FirstStart') S.fsBack = null;
    else if (from === 'FirstStart' && S.fsSteps) {
      const on = (x) => x.page === page || x.page2 === page,
        i = S.fsSteps.findIndex((x) => !x.done && on(x)),
        j = i >= 0 ? i : S.fsSteps.findIndex(on);
      if (j >= 0) S.fsBack = { n: j + 1, title: S.fsSteps[j].title };
    }
    this.setState({ page, n: this.state.n + 1 });
    window.scrollTo(0, 0);
  }
  render() {
    if (!S.started) return h('div', { className: 'wait' }, 'Opening');
    const p = !S.ready ? before(this.state.page) : ['Login', 'Notice'].includes(this.state.page) ? 'Main' : this.state.page,
      m = S.maint,
      admin = S.role === 'Admin';
    document.title = TITLES[S.closed ? 'Closed' : p] + ', ' + S.app;
    return h(
      React.Fragment,
      null,
      S.ready &&
        !S.closed &&
        m.on &&
        h(
          'div',
          { className: 'maint', role: 'status' },
          h(
            'span',
            null,
            h('strong', null, admin ? 'Maintenance is on. ' : 'Read only. '),
            admin ? (m.mode === 'closed' ? 'Users see the maintenance page.' : 'Users can look but not change anything.') : m.msg + ' ' + endText(m.until),
          ),
          S.mv &&
            S.mv.on && // 2.3: Maintenance mode is in the Maintenance view
            p !== 'Maintenance' &&
            p !== 'Database' &&
            h('button', { type: 'button', onClick: () => act('PUT', '/api/maintenance', { on: false, mode: m.mode, msg: m.msg }, 'Maintenance is off') }, 'Turn off'),
        ),
      S.ready && !S.closed && roBanner(S.ro, go, !!(S.mv && S.mv.on)), // 2.4b: a read-only server's banner; the alarms of the read-only servers on the primary
      S.ready &&
        !S.closed &&
        admin &&
        S.fsBack &&
        p !== 'FirstStart' &&
        h(
          'div',
          { className: 'maint', role: 'status', style: { background: '#eef2f7', color: '#1f3a5a' } },
          h('span', null, h('strong', null, 'First start, step ' + S.fsBack.n + ': '), S.fsBack.title + '.'),
          h('button', { type: 'button', onClick: () => go('FirstStart') }, 'Back to First start'),
        ),
      S.ready &&
        !S.closed &&
        adBanner() &&
        h(
          'div',
          { className: 'maint adpw' + (adBanner().urgent ? ' urgent' : ''), role: 'status' },
          h('span', null, h('strong', null, adBanner().text), adBanner().more),
          S.adpw.mine && p !== 'MyAdPassword' && h('button', { type: 'button', onClick: () => go('MyAdPassword') }, 'Change it now'),
          h(
            'button',
            {
              type: 'button',
              className: 'later',
              onClick: () => {
                try {
                  localStorage.setItem('it-factory-adpw-later', new Date().toDateString());
                } catch (e) {}
                set({});
              },
            },
            'Remind me tomorrow',
          ),
        ),
      S.ready &&
        !S.closed &&
        kubeLater() !== new Date().toDateString() &&
        kubeBanner(S.secrets) &&
        h(
          'div',
          { className: 'maint adpw', role: 'status' },
          h('span', null, h('strong', null, kubeBanner(S.secrets))),
          p !== 'MySecrets' && h('button', { type: 'button', onClick: () => go('MySecrets') }, 'My secrets'),
          h(
            'button',
            {
              type: 'button',
              className: 'later',
              onClick: () => {
                try {
                  localStorage.setItem('it-factory-kube-later', new Date().toDateString());
                } catch (e) {}
                set({});
              },
            },
            'Remind me tomorrow',
          ),
        ),
      S.closed
        ? h(Closed, { page: 'Closed', key: 'closed' })
        : !S.ready && S.pub && S.pub.readonly && !S.pub.readonly.open // 2.4b: a read-only server waits for its keys
          ? h(LockedPage, { key: 'locked', pub: S.pub, call })
          : h(PAGES[p], { page: p, key: p + this.state.n + S.role + (p === 'Login' ? S.loginMsg : '') }),
      S.ready && !S.closed && S.over && overlay(),
      S.ready && !S.closed && !['Login', 'Code', 'Notice'].includes(p) && h(TasksPanel, { key: 'tasks' }),
      h('div', { className: 'toast', role: 'status', style: { opacity: S.toast ? 1 : 0 } }, S.toast),
    );
  }
}
// 2.3: Running tasks, on every page: what runs now (its step, how far, the time left, Stop after this step) and what ended lately.
// The tasks are kept in the database: if a server stops, another one takes its tasks over, or says where they stopped.
const TASK_ST = {
  running: ['#e3e9ff', '#10237a', 'Running'],
  queued: ['#eceef3', '#3d4459', 'Waiting its turn'],
  done: ['#e6f6ee', '#07452f', 'Done'],
  failed: ['#fde8e6', '#7a0f15', 'Failed'],
  stopped: ['#fff4d6', '#4a2f00', 'Stopped'],
  lost: ['#fde8e6', '#7a0f15', 'Its server stopped'],
};
function leftText(s) {
  if (s == null) return '';
  return s >= 90 ? 'about ' + Math.round(s / 60) + ' min left' : s + ' s left';
}
function taskText(t) {
  if (t.state === 'queued') return 'Waits for the one before it' + (t.stop ? ' · will not start' : '');
  if (t.state !== 'running') return t.detail || '';
  const parts = [];
  if (t.total) parts.push(t.done + ' of ' + t.total);
  if (t.stepName) parts.push(t.steps ? 'Step ' + t.step + ' of ' + t.steps + ': ' + t.stepName : t.stepName);
  if (t.pct != null) parts.push(t.pct + ' %');
  if (t.left != null) parts.push(leftText(t.left));
  if (t.stop) parts.push('stops after this step');
  return parts.join(' · ');
}
function TaskBar(t) {
  const pct = t.state === 'done' ? 100 : t.pct;
  const c = t.state === 'done' ? '#1f8a4c' : t.state === 'failed' || t.state === 'lost' ? '#b3261e' : '#2346e8';
  return h(
    'div',
    {
      role: 'progressbar',
      'aria-label': t.title,
      'aria-valuemin': 0,
      'aria-valuemax': 100,
      'aria-valuenow': pct == null ? undefined : pct,
      style: { height: 10, borderRadius: 999, background: '#eef1f8', overflow: 'hidden' },
    },
    h('div', {
      className: pct == null && t.state === 'running' ? 'tbar-ind' : '',
      style: { height: '100%', width: (pct == null ? 35 : pct) + '%', borderRadius: 'inherit', background: c, transition: 'width .5s' },
    }),
  );
}
function TasksPanel() {
  const [d, setD] = React.useState({ running: [], recent: [] });
  const [open, setOpen] = React.useState(false);
  const [n, setN] = React.useState(0);
  React.useEffect(() => {
    if (!S.ready || S.closed) return undefined;
    let t,
      alive = true;
    const read = async () => {
      let x = null;
      try {
        x = await call('GET', '/api/tasks', undefined, true);
      } catch (e) {
        x = null;
      }
      if (!alive) return;
      if (x) setD(x);
      // fast while something runs or the panel is open; otherwise a look each minute, and at each page change.
      // The demo replays one recording: read once.
      if (!DEMO) t = setTimeout(read, open || (x && x.running.length) ? 3000 : 60000);
    };
    read();
    const again = () => setN((k) => k + 1);
    window.addEventListener('hashchange', again);
    return () => {
      alive = false;
      clearTimeout(t);
      window.removeEventListener('hashchange', again);
    };
  }, [open, n]);
  React.useEffect(() => {
    if (!open) return undefined;
    const esc = (e) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [open]);
  if (!S.ready || S.closed) return null;
  const run = (d.running || []).slice().sort((a, b) => (a.state === 'queued') - (b.state === 'queued')),
    old = (d.recent || []).slice(0, 8);
  const stop = async (t) => {
    const r = await act('POST', '/api/tasks/' + t.id + '/stop', {}, 'It stops after the step under way');
    if (r) setN((k) => k + 1);
  };
  const card = (t) => {
    const [bg, fg, word] = TASK_ST[t.state] || TASK_ST.running;
    return h(
      'li',
      {
        key: t.id,
        style: {
          listStyle: 'none',
          border: '1px solid #dce1ee',
          borderRadius: 14,
          padding: 14,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
          background: t.state === 'running' ? '#fff' : '#f6f8fd',
        },
      },
      h(
        'div',
        { style: { display: 'flex', gap: 8, justifyContent: 'space-between', alignItems: 'flex-start' } },
        h(
          'div',
          { style: { minWidth: 0 } },
          h(
            'div',
            { style: { fontWeight: 650, overflowWrap: 'anywhere' } },
            t.kind === 'itops' && S.role === 'Admin' ? h('a', { href: '#Operations/change/' + t.ref, onClick: () => setOpen(false), style: { color: 'inherit' } }, t.title) : t.title,
          ),
          h('div', { style: { fontSize: 13.5, color: '#55607f' } }, t.what + ' · on ' + t.server + (t.by ? ' · by ' + t.by : '')),
        ),
        h(
          'span',
          { style: { flex: 'none', display: 'inline-flex', alignItems: 'center', minHeight: 26, padding: '0 10px', borderRadius: 999, fontSize: 13, fontWeight: 600, background: bg, color: fg } },
          word,
        ),
      ),
      TaskBar(t),
      h('div', { style: { fontSize: 13.5, color: '#55607f', overflowWrap: 'anywhere' } }, taskText(t)),
      t.canStop &&
        h(
          'div',
          null,
          h(
            'button',
            { type: 'button', onClick: () => stop(t), style: { minHeight: 36, padding: '0 12px', borderRadius: 10, border: '1px solid #dce1ee', background: '#fff', fontWeight: 600 } },
            'Stop after this step',
          ),
        ),
    );
  };
  return h(
    React.Fragment,
    null,
    h(
      'button',
      {
        type: 'button',
        className: 'tasks-btn noprint',
        'aria-haspopup': 'dialog',
        'aria-expanded': open,
        onClick: () => setOpen(!open),
      },
      run.length ? h('span', { className: 'tspin', 'aria-hidden': true }) : null,
      'Running tasks',
      run.length ? h('span', { className: 'tcount', 'aria-label': run.length + ' running' }, run.length) : null,
    ),
    open && h('div', { className: 'tscrim', onClick: () => setOpen(false) }),
    open &&
      h(
        'aside',
        { className: 'tdrawer', role: 'dialog', 'aria-label': 'Running tasks' },
        h(
          'header',
          { style: { display: 'flex', alignItems: 'center', gap: 12, padding: '18px 20px', borderBottom: '1px solid #dce1ee' } },
          h('h2', { style: { flex: 1, margin: 0, fontSize: 20 } }, 'Running tasks'),
          h(
            'button',
            {
              type: 'button',
              autoFocus: true,
              onClick: () => setOpen(false),
              'aria-label': 'Close',
              style: { minWidth: 40, minHeight: 40, borderRadius: 10, border: '1px solid #dce1ee', background: '#fff', fontSize: 20 },
            },
            '×',
          ),
        ),
        h(
          'div',
          { style: { overflowY: 'auto', padding: '16px 20px 30px', display: 'flex', flexDirection: 'column', gap: 12 } },
          h('p', { style: { margin: 0, fontSize: 14, color: '#55607f' } }, 'Kept in the database: if a server stops, another one takes its task over within 3 minutes, or says where it stopped.'),
          h('h3', { style: { margin: 0, fontSize: 17 } }, 'Now'),
          run.length
            ? h('ul', { style: { margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 } }, run.map(card))
            : h('p', { style: { margin: 0, color: '#55607f' } }, 'Nothing runs now.'),
          h('h3', { style: { margin: 0, fontSize: 17 } }, 'Ended lately'),
          old.length
            ? h('ul', { style: { margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 10 } }, old.map(card))
            : h('p', { style: { margin: 0, color: '#55607f' } }, 'Nothing yet.'),
        ),
      ),
  );
}
createRoot(document.getElementById('app')).render(h(App));
