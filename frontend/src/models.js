// Reads an OpenAPI 3 or Swagger 2 model and turns "create" actions into form fields.
import { load as yamlLoad } from 'js-yaml';
const ACR = {
  ip: 'IP',
  id: 'ID',
  vlan: 'VLAN',
  cidr: 'CIDR',
  url: 'URL',
  dns: 'DNS',
  dhcp: 'DHCP',
  cpu: 'CPU',
  vm: 'VM',
  uuid: 'UUID',
  ipv4: 'IPv4',
  ipv6: 'IPv6',
  mtu: 'MTU',
  nfs: 'NFS',
  nat: 'NAT',
  vpc: 'VPC',
  tftp: 'TFTP',
  bgp: 'BGP',
  src: 'source',
  dst: 'destination',
};
export function human(k) {
  const w = k
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .replace(/[_\-.]+/g, ' ')
    .trim()
    .toLowerCase()
    .split(' ')
    .map((x) => ACR[x] || x)
    .join(' ');
  return w.charAt(0).toUpperCase() + w.slice(1);
}
export function parseModel(text) {
  let d;
  try {
    d = JSON.parse(text);
  } catch (e) {
    try {
      d = yamlLoad(text);
    } catch (e2) {
      throw Error('This file is neither JSON nor YAML.');
    }
  }
  if (!d || typeof d !== 'object' || !d.paths) throw Error('This is not an OpenAPI or Swagger model: it lists no actions.');
  const ref = (o, seen = 0) => {
    if (!o || !o.$ref || seen > 8) return o || {};
    if (!o.$ref.startsWith('#/')) return {};
    const r = o.$ref
      .slice(2)
      .split('/')
      .reduce((x, k) => (x || {})[k.replace(/~1/g, '/').replace(/~0/g, '~')], d);
    return ref(r, seen + 1);
  };
  const merge = (s) => {
    s = ref(s);
    if (s.allOf) {
      const o = { ...s, properties: { ...(s.properties || {}) }, required: [...(s.required || [])] };
      s.allOf.forEach((x) => {
        const m = merge(x);
        Object.assign(o.properties, m.properties || {});
        o.required.push(...(m.required || []));
        if (!o.type) o.type = m.type;
      });
      return o;
    }
    const alt = s.oneOf || s.anyOf;
    return alt && alt.length && !s.properties ? { ...s, ...merge(alt[0]) } : s;
  };
  const kind = (s) => (s.enum ? 'enum' : s.type === 'boolean' ? 'bool' : s.type === 'integer' || s.type === 'number' ? 'number' : 'text');
  const vals = (s) => s.enum && s.enum.filter((v) => !/^\$/.test(String(v))).map(String),
    last = (x) =>
      String(x || '')
        .split(/[./]/)
        .pop();
  // nf: the part of the request that makes this field necessary ('' = always). when: only for one type of object.
  const walk = (schema, key, nf, out, depth, when) => {
    const raw = ref(schema),
      s = merge(schema);
    if (s.readOnly || raw.readOnly || depth > 10 || out.length > 400) return;
    const add = (o) => out.push({ key, in: 'body', required: nf === '' && !when, nf: nf === key ? '' : nf, own: nf === key, when, desc: s.description || raw.description || '', ...o });
    const ot = (raw.properties || {}).$objectType,
      alts = raw.oneOf || [];
    if (ot && alts.length) {
      const names = vals(ref(ot)) || [],
        id = 'body:' + key + '.$objectType';
      add({ key: key + '.$objectType', type: 'enum', enum: names, names: names.map((n) => human(last(n).replace(/Spec$/, ''))), desc: '' });
      alts.forEach((a) => {
        const n = names.find((x) => last(x) === last(a.$ref));
        if (n) {
          const t = merge(a);
          Object.entries(t.properties || {}).forEach(([k, v]) => {
            const req = (t.required || []).includes(k);
            walk(v, key + '.' + k, req ? nf : key + '.' + k, out, depth + 1, { id, is: n });
          });
        }
      });
      return;
    }
    if (s.properties) {
      Object.entries(s.properties).forEach(([k, v]) => {
        if (k.startsWith('$')) return;
        const ck = key ? key + '.' + k : k;
        walk(v, ck, (s.required || []).includes(k) ? nf : ck, out, depth + 1, when);
      });
      return;
    }
    if (s.type === 'array') {
      const it = merge(s.items || {}),
        itr = ref(s.items || {});
      if (it.properties || itr.oneOf) return walk(s.items, key + '[0]', nf === key ? key + '[0]' : nf, out, depth + 1, when);
      add({ type: 'list' });
      return;
    }
    if (!key || s.type === 'object') return;
    add({ type: kind(s), int: s.type === 'integer', enum: vals(s), min: s.minimum, max: s.maximum, pattern: s.pattern, maxLength: s.maxLength, secret: s.format === 'password' });
  };
  const sv = ((d.servers || [])[0] || {}).url || '',
    base = (d.basePath || sv.replace(/^[a-z]+:\/\/[^/]+/i, '')).replace(/\{[^}]*\}|\/+$/g, '');
  const ops = [];
  Object.entries(d.paths).forEach(([path, item]) => {
    const op = ref(item).post;
    if (!op) return;
    const fields = [];
    let auto = '';
    [...(item.parameters || []), ...(op.parameters || [])]
      .map((p) => ref(p))
      .forEach((p) => {
        if (p.in === 'body') return walk(p.schema || {}, '', '', fields, 0);
        if (/^ntnx-request-id$/i.test(p.name)) auto = p.name;
        if (p.in === 'cookie' || /^(authorization|content-type|accept|ntnx-request-id|x-request-id)$/i.test(p.name)) return;
        const s = merge(p.schema || p);
        fields.push({
          key: p.name,
          in: p.in === 'formData' ? 'body' : p.in,
          type: kind(s),
          enum: vals(s),
          int: s.type === 'integer',
          required: !!p.required || p.in === 'path',
          nf: '',
          own: !p.required && p.in !== 'path',
          pattern: s.pattern,
          maxLength: s.maxLength,
          desc: p.description || '',
        });
      });
    const c = ref(op.requestBody || {}).content || {},
      body = c['application/json'] || c['application/x-www-form-urlencoded'] || Object.values(c)[0];
    if (body) walk(body.schema || {}, '', '', fields, 0);
    fields.forEach((f) => {
      f.id = f.in + ':' + f.key + (f.when ? '@' + last(f.when.is) : '');
    });
    const seen = new Set(),
      uniq = fields.filter((f) => !seen.has(f.id) && seen.add(f.id));
    uniq.forEach((f) => {
      const p = f.key.replace(/\[0\]/g, '').split('.');
      if (p.length > 1 && /^(value|ext_?id)$/i.test(p[p.length - 1])) p.pop();
      f.label = human(p[p.length - 1]);
      f.parent = p.length > 1 ? human(p[p.length - 2]) : '';
      if (p[p.length - 1] === '$objectType') {
        f.label = 'Type of ' + (f.parent || 'object').toLowerCase();
        f.parent = '';
      }
    });
    uniq.forEach((f) => {
      if (f.parent && uniq.some((g) => g !== f && g.key !== f.key && g.label === f.label)) f.label2 = f.parent + ', ' + f.label.charAt(0).toLowerCase() + f.label.slice(1);
    });
    uniq.forEach((f) => {
      if (f.label2) f.label = f.label2;
    });
    const t = (op.summary || human(op.operationId || path)).replace(/\.$/, '');
    ops.push({
      id: op.operationId || path,
      path: base + path,
      area: (d.info && d.info.title) || '',
      roles: (op['x-permissions'] || {}).roleList || [],
      auto,
      title: t,
      words: [t, op.operationId || '', path, (op.tags || []).join(' '), op.description || '']
        .join(' ')
        .replace(/([a-z])([A-Z])/g, '$1 $2')
        .toLowerCase(),
      fields: uniq.sort((a, b) => b.required - a.required),
    });
  });
  if (!ops.length) throw Error('This model has no action that creates something.');
  return { name: (d.info && d.info.title) || 'API', ops };
}
const SYN = [
  ['network', 'subnet', 'vlan', 'bridge', 'reseau', 'réseau'],
  ['storage', 'container', 'datastore', 'volume', 'stockage'],
  ['machine', 'vm', 'vms', 'virtual', 'server', 'serveur'],
  ['project', 'projet'],
  ['user', 'utilisateur'],
  ['image', 'iso'],
];
const STOP = /^(create|add|new|make|a|an|the|i|want|to|creer|créer|ajouter|un|une|le|la|je|veux|with|for|of)$/;
export function findOps(ops, q) {
  const ws = q
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .filter((w) => w && !STOP.test(w));
  if (!ws.length) return ops;
  const inTitle = (o) =>
    ws.filter((w) => [w, w.replace(/s$/, ''), ...(SYN.find((s) => s.includes(w) || s.includes(w.replace(/s$/, ''))) || [])].some((x) => x && o.title.toLowerCase().includes(x))).length;
  return ops
    .map((o) => ({ o, n: ws.filter((w) => [w, w.replace(/s$/, ''), ...(SYN.find((s) => s.includes(w) || s.includes(w.replace(/s$/, ''))) || [])].some((x) => x && o.words.includes(x))).length }))
    .filter((x) => x.n === ws.length)
    .sort((a, b) => inTitle(b.o) - inTitle(a.o) || a.o.title.length - b.o.title.length)
    .map((x) => x.o);
}
export const under = (key, part) => key === part || key.startsWith(part + '.') || key.startsWith(part + '[');
// the fields a new field brings with it, so the request stays complete
export function closure(op, ids) {
  const set = new Set(ids);
  for (let k = 0; k < 8; k++) {
    const n = set.size;
    op.fields.forEach((f) => {
      if (
        !set.has(f.id) &&
        f.nf &&
        !f.own &&
        [...set].some((id) => {
          const x = op.fields.find((y) => y.id === id);
          return x && under(x.key, f.nf) && (!f.when || (x.when && x.when.is === f.when.is));
        })
      )
        set.add(f.id);
    });
    if (set.size === n) break;
  }
  return [...set];
}
export function modelLink(t) {
  try {
    const u = new URL(t.trim());
    if (u.protocol !== 'https:') return '';
    const ns = u.searchParams.get('namespace'),
      v = u.searchParams.get('version');
    if (u.hostname === 'developers.nutanix.com' && ns && v && /^[a-z0-9-]+$/i.test(ns) && /^[a-z0-9.-]+$/i.test(v))
      return 'https://developers.nutanix.com/api/v1/namespaces/' + ns + '/versions/' + v + '/yaml';
    return u.href;
  } catch (e) {
    return '';
  }
}
export function setPath(o, key, val) {
  const p = key.replace(/\[(\d+)\]/g, '.$1').split('.');
  let x = o;
  p.forEach((k, i) => {
    if (i === p.length - 1) x[k] = val;
    else {
      if (x[k] === undefined) x[k] = /^\d+$/.test(p[i + 1]) ? [] : {};
      x = x[k];
    }
  });
}
// ---- simplified sample models
const post = (id, summary, props, required, extra = {}) => ({
  post: { operationId: id, summary, ...extra, requestBody: { content: { 'application/json': { schema: { type: 'object', required, properties: props } } } } },
});
const str = (description, o = {}) => ({ type: 'string', description, ...o }),
  int = (description, o = {}) => ({ type: 'integer', description, ...o }),
  bool = (description) => ({ type: 'boolean', description }),
  val = (description) => ({ type: 'object', required: ['value'], properties: { value: str(description) } });
const UUID = '^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$',
  RID = { parameters: [{ name: 'NTNX-Request-Id', in: 'header', required: true, schema: { type: 'string', format: 'uuid' } }] };
export const SAMPLES = [
  [
    'ntnx',
    'Nutanix',
    [
      {
        openapi: '3.0.1',
        info: { title: 'Networking v4.4' },
        servers: [{ url: 'https://{host}:{port}/api' }],
        paths: {
          '/networking/v4.4/config/subnets': post(
            'createSubnet',
            'Create a subnet',
            {
              name: str('', { maxLength: 128 }),
              description: str('', { maxLength: 1000 }),
              subnetType: str('', { enum: ['OVERLAY', 'VLAN', '$UNKNOWN', '$REDACTED'] }),
              networkId: int('For a VLAN network, its VLAN number', { minimum: 0, maximum: 16777215 }),
              clusterReference: str('ID of the cluster', { pattern: UUID }),
              virtualSwitchReference: str('ID of the virtual switch', { pattern: UUID }),
              vpcReference: str('ID of the VPC', { pattern: UUID }),
              isNatEnabled: bool(''),
              isExternal: bool(''),
              isAdvancedNetworking: bool(''),
              bridgeName: str('', { maxLength: 128 }),
              reservedIpAddresses: { type: 'array', readOnly: true, items: { type: 'string' } },
              dhcpOptions: {
                type: 'object',
                properties: { domainName: str('', { maxLength: 255 }), searchDomains: { type: 'array', items: { type: 'string' } }, tftpServerName: str(''), bootFileName: str('') },
              },
              ipConfig: {
                type: 'array',
                maxItems: 1,
                items: {
                  type: 'object',
                  properties: {
                    ipv4: {
                      type: 'object',
                      required: ['ipSubnet'],
                      properties: {
                        ipSubnet: { type: 'object', required: ['ip', 'prefixLength'], properties: { ip: val('Network address'), prefixLength: int('Such as 24', { minimum: 0, maximum: 32 }) } },
                        defaultGatewayIp: val('Gateway'),
                        dhcpServerAddress: val('DHCP server'),
                        poolList: { type: 'array', items: { type: 'object', required: ['startIp', 'endIp'], properties: { startIp: val('First IPAM address'), endIp: val('Last IPAM address') } } },
                      },
                    },
                  },
                },
              },
            },
            ['name', 'subnetType'],
            RID,
          ),
          '/networking/v4.4/config/bgp-sessions': post(
            'createBgpSession',
            'Create BGP session',
            {
              name: str('', { maxLength: 128 }),
              description: str(''),
              localGatewayReference: str('ID of the local gateway', { pattern: UUID }),
              remoteGatewayReference: str('ID of the remote gateway', { pattern: UUID }),
              dynamicRoutePriority: int('', { minimum: 300, maximum: 1000 }),
              password: str('', { format: 'password' }),
              shouldAdvertiseAllExternallyRoutablePrefixes: bool(''),
            },
            ['name', 'localGatewayReference', 'remoteGatewayReference'],
            { ...RID, 'x-permissions': { roleList: ['Prism Admin', 'Project Admin', 'Super Admin', 'VPC Admin'] } },
          ),
        },
      },
      {
        openapi: '3.0.1',
        info: { title: 'Security v4.3' },
        servers: [{ url: 'https://{host}:{port}/api' }],
        paths: {
          '/microseg/v4.3/config/policies': post(
            'createNetworkSecurityPolicy',
            'Create a Network Security Policy',
            {
              name: str('', { maxLength: 63 }),
              type: str('', { enum: ['QUARANTINE', 'ISOLATION', 'APPLICATION', 'SHAREDSERVICE', 'CRITICAL', 'COREINFRASTRUCTURE', 'ZONE', 'WORKLOAD', '$UNKNOWN', '$REDACTED'] }),
              description: str('', { maxLength: 512 }),
              state: str('', { enum: ['SAVE', 'MONITOR', 'ENFORCE', '$UNKNOWN', '$REDACTED'] }),
              scope: str('', { enum: ['ALL_VLAN', 'ALL_VPC', 'VPC_LIST', 'GLOBAL', 'VPC_AS_CATEGORY', '$UNKNOWN', '$REDACTED'] }),
              priority: int('', { minimum: 1, maximum: 350 }),
              isHitlogEnabled: bool(''),
              isIpv6TrafficAllowed: bool(''),
              vpcReferences: { type: 'array', items: { type: 'string' } },
              isSystemDefined: { type: 'boolean', readOnly: true },
              rules: {
                type: 'array',
                items: {
                  type: 'object',
                  required: ['spec', 'type'],
                  properties: {
                    name: str('', { maxLength: 64 }),
                    type: str('', { enum: ['QUARANTINE', 'TWO_ENV_ISOLATION', 'APPLICATION', 'INTRA_GROUP', 'SHARED_SERVICE', 'FLEX', '$UNKNOWN', '$REDACTED'] }),
                    isLoggingEnabled: bool(''),
                    spec: {
                      type: 'object',
                      required: ['$objectType'],
                      properties: {
                        $objectType: { type: 'string', enum: ['microseg.v4.config.TwoEnvIsolationRuleSpec', 'microseg.v4.config.IntraEntityGroupRuleSpec', 'microseg.v4.config.FlexRuleSpec'] },
                      },
                      oneOf: [
                        { $ref: '#/components/schemas/microseg.v4.3.config.TwoEnvIsolationRuleSpec' },
                        { $ref: '#/components/schemas/microseg.v4.3.config.IntraEntityGroupRuleSpec' },
                        { $ref: '#/components/schemas/microseg.v4.3.config.FlexRuleSpec' },
                      ],
                    },
                  },
                },
              },
            },
            ['name', 'type'],
            { ...RID, 'x-permissions': { roleList: ['Super Admin', 'Prism Admin', 'Flow Admin', 'Project Admin', 'Tenant Admin'] } },
          ),
        },
        components: {
          schemas: {
            'microseg.v4.3.config.TwoEnvIsolationRuleSpec': {
              type: 'object',
              required: ['firstIsolationGroup', 'secondIsolationGroup'],
              properties: {
                firstIsolationGroup: { type: 'array', description: 'Category IDs, separated by commas', items: { type: 'string' } },
                secondIsolationGroup: { type: 'array', description: 'Category IDs, separated by commas', items: { type: 'string' } },
              },
            },
            'microseg.v4.3.config.IntraEntityGroupRuleSpec': {
              type: 'object',
              required: ['securedGroupAction'],
              properties: { securedGroupAction: str('', { enum: ['ALLOW', 'DENY', '$UNKNOWN', '$REDACTED'] }) },
            },
            'microseg.v4.3.config.FlexRuleSpec': {
              type: 'object',
              required: ['action', 'direction'],
              properties: {
                action: str('', { enum: ['ALLOW', 'DENY', 'REJECT'] }),
                direction: str('', { enum: ['IN', 'OUT', 'IN_OUT'] }),
                priority: int('', { minimum: 1, maximum: 250 }),
                shouldAllowAnySrc: bool(''),
                shouldAllowAnyDst: bool(''),
                ipVersion: str('', { enum: ['IPV4', 'IPV6', 'IPV4_IPV6'] }),
              },
            },
          },
        },
      },
      {
        openapi: '3.0.1',
        info: { title: 'Storage and VMs, simplified' },
        paths: {
          '/api/clustermgmt/v4.0/config/storage-containers': post(
            'createStorageContainer',
            'Create a storage container',
            {
              name: str(''),
              replicationFactor: int('Copies of the data', { minimum: 1, maximum: 3 }),
              logicalAdvertisedCapacityBytes: int('Maximum size, in bytes'),
              isCompressionEnabled: bool(''),
              erasureCode: str('', { enum: ['NONE', 'OFF', 'ON'] }),
            },
            ['name'],
            { parameters: [{ name: 'X-Cluster-Id', in: 'header', required: true, description: 'ID of the cluster', schema: { type: 'string' } }] },
          ),
          '/api/vmm/v4.0/ahv/config/vms': post(
            'createVm',
            'Create a virtual machine',
            {
              name: str(''),
              numSockets: int('CPU sockets', { minimum: 1 }),
              numCoresPerSocket: int('', { minimum: 1 }),
              memorySizeBytes: int('Memory, in bytes'),
              cluster: { type: 'object', required: ['extId'], properties: { extId: str('ID of the cluster') } },
              description: str(''),
            },
            ['name', 'cluster'],
          ),
        },
      },
    ],
  ],
  [
    'pve',
    'Proxmox',
    {
      openapi: '3.0.1',
      info: { title: 'Proxmox' },
      paths: {
        '/api2/json/nodes/{node}/network': post(
          'createNetwork',
          'Create a network device',
          {
            iface: str('Such as vmbr1'),
            type: str('', { enum: ['bridge', 'bond', 'vlan', 'OVSBridge'] }),
            cidr: str('Such as 10.0.0.1/24'),
            gateway: str(''),
            bridge_ports: str('Physical ports'),
            autostart: bool(''),
            comments: str(''),
          },
          ['iface', 'type'],
          { parameters: [{ name: 'node', in: 'path', required: true, description: 'Name of the Proxmox server', schema: { type: 'string' } }] },
        ),
        '/api2/json/storage': post(
          'createStorage',
          'Create a storage',
          {
            storage: str('Name of the storage'),
            type: str('', { enum: ['dir', 'nfs', 'cifs', 'lvm', 'lvmthin', 'zfspool', 'rbd', 'pbs'] }),
            server: str('For NFS or CIFS'),
            export: str('NFS export'),
            content: str('Such as images,iso'),
            nodes: str(''),
            shared: bool(''),
          },
          ['storage', 'type'],
        ),
      },
    },
  ],
  [
    'harbor',
    'Harbor',
    {
      openapi: '3.0.1',
      info: { title: 'Harbor' },
      paths: {
        '/api/v2.0/projects': post('createProject', 'Create a project', { project_name: str(''), public: bool(''), storage_limit: int('Maximum size, in bytes. -1 means no limit', { minimum: -1 }) }, [
          'project_name',
        ]),
      },
    },
  ],
].map(([id, name, d]) => ({ id, name, ops: [].concat(d).flatMap((x) => parseModel(JSON.stringify(x)).ops) }));
