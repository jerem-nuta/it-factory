// What the server answers and takes, route by route ({} is an id). Written by frontend/tools/answers.py: the answers from what the tests and the
// demo get, what a route takes from its Pydantic model. A key that some answers do not have has a question mark.

import type { AdDnsAnswer, AdDnsChange, AdDnsCheck, AdDnsFill, AdDnsForm, AdDnsLook } from './addns';
import type { Note, NoteForm } from './journal';
import type { DevIcon, DevOne, DevTools } from './devops';
import type { KubeList, KubeOne } from './nkp';
import type { LiveAlert, LiveBackups, LiveClusters, LiveNow, LiveOne, LivePast, LiveSettings, LiveVmNow, LiveVmOne, LiveVms } from './live';
import type { Images, ImgCheck, RegAdmin } from './images';
import type { BoxForm, BoxLook, BoxView, KubeFound, KubeUsual, KubeAdminView, KubeChange, KubeChangeOne, KubeChoices, KubeForm, KubeLook, KubeRight, Kind as KubeKind } from './kube';
import type { Lib, LibBuildOne, LibCheck, LibForm, LibKit, LibRules, LibVersions } from './library';
export interface Account {
  id: string;
  name: string;
  use: string;
  desc: string;
  cats: string[];
  restricted: boolean;
  pwMode: string;
  has: string[];
  key: string;
  hasKey: boolean;
  srv: string[];
  teams: string[];
  approval: StateApproval | null;
  seenNote?: string;
  ask?: boolean; // 2.7a: this person must ask first
  els?: string[]; // 2.7a: the applications and components it shows on
  envs?: string[]; // 2.7a: the whole environments
}
export interface AccountsDone {
  state: string | State;
  id: string;
}
export interface AccountsGone {
  state: State;
}
export interface AccountsKeyDone {
  name: string;
  value: string;
}
export interface AccountsRevealDone {
  value: string;
}
export interface AdPw {
  ad: boolean;
  banner: boolean;
  warn: number;
  ends: string | null;
  mine: boolean;
  reset: boolean;
  rot: boolean;
  dir: string;
  resetTeam?: string;
  resetApprove?: boolean;
  resetTime?: string;
  cfg?: StateCfg2;
  dirs?: StateDir[];
}
export interface Addons {
  can: boolean;
  why: string;
  app: string;
  profiles: string[];
  monitoring: boolean;
  busy: string;
  jobs: AddonsJob;
  flows: AddonsFlow2;
  ztf: AddonsZtf2;
}
export interface AddonsCfg {
  on: boolean;
  tcp: boolean;
  udp: boolean;
  allow: string[];
  vm: number;
  day: number;
  keep: boolean;
  fw: boolean;
}
export interface AddonsDone {
  id: string;
  can: boolean;
  why: string;
  app: string;
  profiles: string[];
  monitoring: boolean;
  busy: string;
  jobs: AddonsJob;
  flows: AddonsFlow2;
  ztf: AddonsZtf2;
}
export interface AddonsFlow {
  id: string;
  addon: string;
  turn: string;
  state: string;
  late?: boolean;
  by: string;
  lines: string[];
  action?: string;
  rc?: number;
  endedAt?: string;
  startedAt?: string;
}
export interface AddonsFlow2 {
  cfg: AddonsCfg;
  status: AddonsStatu | null;
  reporting: boolean;
  age: number | null;
  pcs: AddonsPcs[];
  size: number;
  on: boolean;
  address: string;
  port: string;
}
export interface AddonsHealth {
  ok: boolean;
  ztf: string;
  running: number;
}
export interface AddonsJob {
  flows: AddonsFlow | null;
  ztf: AddonsZtf | null;
}
export interface AddonsJobs {
  id: string;
  action: string;
  addon: string;
  turn: string;
  state: string;
  rc?: number;
  lines: string[];
  by: string;
}
export interface AddonsPcs {
  id: string;
  ips: string[];
  name: string;
}
export interface AddonsReceiver {
  server: string;
  at: string;
  rate: number;
  lines: number;
}
export interface AddonsSender {
  n: number;
  bad?: number;
  last: string;
}
export interface AddonsStatu {
  at: string;
  since: string;
  lastOther: string;
  peak: number;
  peakAt: string;
  senders: Record<string, AddonsSender>;
  samples: string[];
  receivers: AddonsReceiver[];
  lines: number;
  bad: number;
  others: number;
  off: number;
  folded: number;
  rate: number;
  refused: Record<string, { n: number; last: string }>;
}
export interface AddonsZtf {
  id: string;
  addon: string;
  turn: string;
  state: string;
  late?: boolean;
  by: string;
  lines: string[];
  action?: string;
  rc?: number;
}
export interface AddonsZtf2 {
  on: boolean;
  health: AddonsHealth | null;
  why: string;
  token: boolean;
  base: string;
  image: string;
  used: any[];
}
export interface AdpwCheckDone {
  lines: { ok: boolean | null; t: string }[];
  ous: any[];
  rules: any[];
}
export interface ApiCall {
  id: string;
  when: string;
  form: string;
  env: string;
  by: string;
  account: string;
  result: string;
  req: string;
  resp: string;
}
export interface ApiEnv {
  id: string;
  model: string;
  name: string;
  url: string;
  login: string;
  realm: string;
  shared: boolean;
  owner: string;
}
export interface ApiForm {
  id: string;
  name: string;
  model: string;
  op: string;
  act: string;
  shared: boolean;
  owner: string;
  fields: StateField[];
}
export interface ApiModel {
  id: string;
  name: string;
  ver: number;
  n: number;
}
export interface Ask {
  id: string;
  account: string;
  acc: string;
  who: string;
  whoName: string;
  why: string;
  hours: number;
  status: string;
  by: string;
  byName: string;
  note: string;
  how: string;
  at: number;
  until: number | null;
  mine: boolean;
  canAnswer: boolean;
  seeable: boolean;
}
export interface AuditRow {
  id: string;
  at: string;
  when: string;
  who: string;
  ip: string;
  action: string;
  target: string;
  detail: string;
}
export interface Backups {
  admin: boolean;
  policies: BackupsPolicy[];
  domains: BackupsDomain[];
  vms: BackupsVms[];
  bare: BackupsVms[];
  read: boolean;
}
export interface BackupsDomain {
  name: string;
  cluster: string;
  on: boolean;
  every: string;
  to: string[];
  vms: number;
}
export interface BackupsPolicy {
  name: string;
  cats: string[];
  rpo: string;
  rpoSec: number;
  from: string[];
  to: string[];
  toSites: string[];
  vms: number;
  met: number;
  missed: number;
  unknown: number;
  last: string;
  read: BackupsRead[];
  state: string;
}
export interface BackupsRead {
  id: string;
  pc: string;
  at: string;
}
export interface BackupsVms {
  ref: string;
  n: string;
  on: string;
  policies: string[];
  domains: string[];
  last: string;
  kind: string;
  points: number;
  rpo: string;
  rpoSec: number;
  age: number | null;
  read: string;
  met: boolean | null;
  where: string[];
}
export interface BookCluster {
  id: string;
  name: string;
  desc: string;
  on: boolean;
  note: string;
  def?: boolean;
}
export interface Booked {
  id: string;
  who: string;
  whoName: string;
  cl: string[];
  start: string;
  end: string;
  what: string;
  size: string;
  cpu: string;
  mem: string;
  disk: string;
  net: string;
  netText: string;
  rep: boolean;
  after: string;
  why: string;
  st: string;
  reason: string;
  log: string[][];
  dep?: StateDep2;
}
export interface Booking {
  clusters: BookCluster[];
  maxDays: number;
  opts: string[];
  today: string;
  deploy: StateDeploy;
  list: Booked[];
}
export interface BookingsDeployCheckLine {
  k: string;
  ok: boolean;
  t: string;
  warn?: boolean;
}
export interface BookingsDone {
  state: State;
  id: string;
  st: string;
}
export interface BookingsRun {
  run: BookingsRunRun;
  running: boolean;
  made: boolean;
  ended: string;
  log: string[][];
}
export interface BookingsRunRun {
  what: string;
  state: string;
  at: string;
  end: string;
  by: string;
  steps: BookingsRunStep[];
  text: string;
  task: string;
  canContinue: boolean;
}
export interface BookingsRunStep {
  k: string;
  t: string;
  st: string;
}
export interface BreakGlass {
  accounts: BreakGlassAccount[];
  master: boolean;
  keyId: string;
  keyFile: string;
  last: BreakGlassLast | null;
  changed: string[];
  gone: string[];
  keyChanged: boolean;
  bucket: boolean;
  bucketChanged: boolean;
  code: boolean;
  emergencyOn: boolean;
  least: number;
  most: number;
}
export interface BreakGlassAccount {
  id: string;
  name: string;
  descr: string;
  where: string[];
  more: number;
  envs: string[];
  key: boolean;
  approval: boolean;
  changed: string;
  in: boolean;
  since: boolean;
}
export interface BreakGlassLast {
  at: string;
  by: string;
  n: number;
  names: string[];
  master: boolean;
  emergency: boolean;
}
export interface Business {
  apps: BusinessApp[];
  projects: BusinessProject[];
  asks: BusinessAsk[];
  rto: string[];
  rpo: string[];
}
export interface BusinessApp {
  name: string;
  what: string;
  owner: string[];
  where: string[];
  vms: number;
  env: string[];
  dbs: any[];
  dr: string;
  plans: string[];
  protected: number;
  test: string;
}
export interface BusinessAsk {
  id: string;
  title: string;
  status: string;
  note: string;
  at: string;
  use: BusinessUse;
}
export interface BusinessProject {
  title: string;
  why: string;
  objective: string;
  status: string;
  due: string;
  critical: boolean;
}
export interface BusinessUse {
  rpo: string;
  rto: string;
  who: string;
  envs: string[];
  what: string;
  needed: string;
}
export interface CallsAccount {
  id: string;
  name: string;
  use: string;
  desc: string;
  cats: string[];
  restricted: boolean;
  pwMode: string;
  has: string[];
  key: string;
  hasKey: boolean;
  srv: string[];
  teams: any[];
  approval: StateApproval | null;
}
export interface CallsAdpw {
  ad: boolean;
  banner: boolean;
  warn: number;
  ends: string | null;
  mine: boolean;
  reset: boolean;
  rot: boolean;
  dir: string;
}
export interface CallsCap {
  sto?: number;
  vms?: number;
  nodes: number;
  stoUsed?: number;
  at?: string;
  hz?: number;
  mem?: number;
  vcpu?: number;
  vmem?: number;
  vmsAt?: string;
  vmsOn?: number;
  cpuPct?: number;
  memUsed?: number;
  statsAt?: string;
  stoFree?: number;
}
export interface CallsContainer {
  ec?: string;
  id?: string;
  rf: number | null;
  adv?: number | null;
  max: number | null;
  res?: any;
  comp?: boolean;
  name: string;
  used: number | null;
  dedup?: string;
  delay?: number | null;
  internal?: boolean;
}
export interface CallsDem {
  forms: DemandForm[];
  list: Demand[];
  subnetAsk: CallsSubnetAsk;
  opsAsk: StateOpsAsk[];
}
export interface CallsDir {
  id: string;
  name: string;
  type: string;
  on: boolean;
}
export interface CallsDone {
  state: CallsState;
  ok: boolean;
  result: string;
  answer: string;
}
export interface CallsElement {
  id: string;
  name: string;
  kind: string;
  desc: string;
  env: string;
  fqdns: any[];
  ips: string[];
  restricted: boolean;
  all: string;
  part: string;
  net: any[];
  deps: any[];
  roles: Record<string, any>;
  ranges: any[];
  nets: any[];
  meta: CallsMeta;
  access: any[];
  team: string;
}
export interface CallsList {
  k: string;
  n: number;
  w: string;
  at: string;
  of: number | null;
  no?: string;
}
export interface CallsMeta {
  pc?: string;
  tags?: string[];
  tagged?: string[];
  region?: string;
  prism?: CallsPrism;
  cap?: CallsCap;
  ext?: string;
  sto?: CallsSto;
  upd?: Record<string, any>;
  prot?: CallsProt;
  vers?: CallsVer[];
  vsrc?: Record<string, string>;
}
export interface CallsPps {
  to: string[];
  ids?: string[];
  rpo: number;
  vms?: number;
  cats: string[];
  name: string;
}
export interface CallsPrism {
  url: string;
  at?: string;
  acc?: string;
  env?: string;
  err?: string;
  host?: string;
  seen?: string;
  lists?: CallsList[];
  stale?: boolean;
}
export interface CallsProt {
  pps: CallsPps[];
  ppsAt: string;
}
export interface CallsState {
  me: StateMe;
  mv: MaintView;
  code: StateCode;
  rules: StateRule;
  role: string;
  app: string;
  envNames: string[];
  maint: MaintMode;
  ro: any;
  servers: Server[];
  accounts: CallsAccount[];
  secrets: Secret[];
  certs: Cert[];
  reqs: CertAsk[];
  elements: CallsElement[];
  names: Names;
  tree: StateTree;
  subnets: Subnet[];
  vlans: any[];
  vpcFlows: StateVpcFlow;
  dirs: CallsDir[];
  groupNames: Record<string, any>;
  map: Record<string, any>;
  people: any[];
  models: ApiModel[];
  apiEnvs: ApiEnv[];
  forms: ApiForm[];
  teams: Team[];
  myTeams: string[];
  asks: Ask[];
  projects: Project[];
  preqs: ProjectAsk[];
  dreqs: DeployAsk[];
  manager: boolean;
  prefs: Prefs;
  textDef: Record<string, any>;
  persons: Person[];
  book: Booking;
  dem: CallsDem;
  adpw: CallsAdpw;
  scanFamilies: StateScanFamily[];
  portNames: Record<string, string>;
  calls: ApiCall[];
  biz: boolean;
  bgChanged: number;
  opsN: number;
  drN: number;
}
export interface CallsSto {
  at?: string;
  vgn?: number;
  containers: CallsContainer[];
}
export interface CallsSubnetAsk {
  on: boolean;
  approve: boolean;
  team: string;
  teamName: string;
  time: string;
  regions: StateRegion[];
  envs: string[];
  free: StateFree[];
  grow: number;
}
export interface CallsVer {
  product: string;
  version: string;
}
export interface Cert {
  id: string;
  reqId: string | null;
  who: string;
  name: string;
  kind: string;
  root: boolean;
  hidden: boolean;
  aliases: string[];
  ips: string[];
  exp: string;
  soon: string;
}
export interface CertAsk {
  id: string;
  who: string;
  type: string;
  name: string;
  aliases: string[];
  ips: string[];
  kind: string;
  sent: string;
  why: string;
  key: string;
  status: string;
  reason: string;
}
export interface CertificatesInspectCert {
  name: string;
  issuer: string;
  until: string;
  ca: boolean;
  selfSigned: boolean;
  names: string[];
  fp: string;
  published: boolean;
  pem: string;
}
export interface CertificatesInspectDone {
  state: State;
  host: string;
  port: number;
  trusted: boolean;
  why: string;
  certs: CertificatesInspectCert[];
  missing: string;
  found: CertificatesInspectFound | null;
  ownSigned: boolean;
  could: string[]; // 2.6f: names of its certificate, trusted, that IT Factory may check it for
  named: string; // 2.6f: the name it is checked for now, else ''
}
export interface CertificatesInspectFound {
  name: string;
  issuer: string;
  until: string;
  ca: boolean;
  selfSigned: boolean;
  names: any[];
  fp: string;
  published: boolean;
  pem: string;
  at: string;
}
export interface Clouds {
  providers: CloudsProvider[];
  accounts: CloudsAccount[];
  personal: CloudsPersonal[];
  teams: StateCluster2[];
  places: CloudsPlace[];
  vault: StateCluster2[];
  free: CloudsFree[];
}
export interface CloudsAccount {
  id: string;
  provider: string;
  name: string;
  ids: CloudsIds;
  regions: string[];
  envs: string[];
  team: string;
  seen: string;
  console: string;
  vault: StateCluster2[];
  secrets: string[];
  place: string;
  placeName: string;
  purpose: string;
  state: string;
  at: string;
  changed: string;
  by: string;
  subnets: CloudsSubnet[];
  mine: boolean;
}
export interface CloudsFree {
  cidr: string;
  id: string;
  name: string;
}
export interface CloudsIds {
  account?: string;
  tenant?: string;
  subscription?: string;
  project?: string;
}
export interface CloudsPersonal {
  id: string;
  provider: string;
  account: string;
  owner: string;
  changed: string;
  state: string;
}
export interface CloudsPlace {
  cloud: boolean;
  id: string;
  name: string;
  region: string;
}
export interface CloudsProvider {
  id: string;
  name: string;
  how: string;
  on: boolean;
}
export interface CloudsSubnet {
  id: string;
  cidr: string;
  name: string;
  vlan: string;
}
export interface ClustersDone {
  state: State;
  id: string;
  taken: number;
  servers: number;
}
export interface ClustersSaved {
  state: State;
  id: string;
  changes: number;
  taken: number;
  servers: number;
}
export interface ClustersVgs {
  at: string;
  pc: string;
  pcId: string;
  part: boolean;
  admin: boolean;
  n: number;
  rows: ClustersVgsRow[];
  free: number;
}
export interface ClustersVgsBy {
  k: string;
  ref?: string;
  n: string;
  cl?: string;
  on?: string;
  how: string;
  id?: string;
  p?: string;
  dbs?: string[];
}
export interface ClustersVgsClaim {
  ns: string;
  name: string;
  on: string;
  st: string;
}
export interface ClustersVgsRow {
  id: string;
  name: string;
  size: number;
  disks: number;
  share: string;
  descr: string;
  by: ClustersVgsBy[];
  claim: ClustersVgsClaim | null;
  state: string;
  why: string;
}
export interface ClustersVms {
  at: string;
  pc: string;
  vms: ClustersVmsVms[];
}
export interface ClustersVms2 {
  vm: ClustersVmsVms;
  cluster: ClustersVmsCluster;
  vgs: ClustersVmsVgs[];
  databases: ClustersVmsDatabase[];
  dbservers: ClustersVmsDbserver[];
  pc: StateCluster2 | null;
  at: string;
  subnets: ClustersVmsSubnet[];
  prot: ClustersVmsProt[];
  protRead: boolean;
  flows: ClustersVmsFlow[];
  hours: number;
  flowsOn: boolean;
  noLogs?: boolean;
}
export interface ClustersVmsCluster {
  id: string;
  name: string;
  kind: string;
}
export interface ClustersVmsComponentsDone {
  state: State;
  made: string[];
  skipped: any[];
}
export interface ClustersVmsDatabase {
  id: string;
  name: string;
  db: string;
  inside: string[];
  engine: string;
  ver: string;
  status: string;
  tm: string;
  sla: string;
  ndb: string;
  ndbId: string;
  server: string;
  role: string;
  nodes: number;
  clone: string;
}
export interface ClustersVmsDbserver {
  name: string;
  ndb: string;
  ndbId: string;
  status: string;
  engine: string;
  how: string;
}
export interface ClustersVmsFlow {
  dir: string;
  ip: string;
  name: string;
  kind: string;
  cl: string;
  vm: string;
  app: string;
  p: string;
  act: string;
  pol: string;
  n: number;
}
export interface ClustersVmsNic {
  ips: string[];
  cidr: string;
  name: string;
  type: string;
  vlan: string;
  sw?: string;
}
export interface ClustersVmsProt {
  kind: string;
  name: string;
  how: string;
}
export interface ClustersVmsSub {
  cidr: string;
  name: string;
  type: string;
  vlan: string;
}
export interface ClustersVmsSubnet {
  nic: string;
  ip: string;
  as: string;
  vlan: string;
  cidr: string;
  type: string;
  subnet: StateCluster2 | null;
  how: string;
}
export interface ClustersVmsVgs {
  name: string;
  size: number;
  disks: number;
}
export interface ClustersVmsVms {
  d: (string | number)[][];
  h?: string;
  n: string;
  o: string;
  p: string;
  id: string;
  pj: string;
  cpu: number;
  ips: string[];
  mem: number;
  cats: string[];
  host?: string;
  nics?: ClustersVmsNic[];
  subs?: ClustersVmsSub[];
  os?: string;
  ost?: string[];
  osby?: string;
}
export interface Comp {
  id: string;
  name: string;
  kind: string;
  desc: string;
  env: string;
  fqdns: string[];
  ips: string[];
  restricted: boolean;
  all: string;
  part: string;
  net: StateNet[];
  deps: StateDep[];
  roles: Record<string, string>;
  ranges: StateRange[];
  nets: { cidr: string; role: string }[];
  meta: CompMeta;
  access: StateAccess[];
  team: string;
  place?: string;
  u?: number | null;
  uh?: number;
}
export interface CompMeta {}
export interface ComponentsNdb {
  at: string;
  err: string;
  servers: ComponentsNdbServer[];
  loose: { name: string; engine: string }[];
  noVm: number;
  form: ComponentsNdbForm;
  vms: ComponentsNdbVms2[];
  dbs: ComponentsNdbDbs[];
}
export interface ComponentsNdbAuto {
  form: string;
  name: string;
  how: string;
  words: string;
}
export interface ComponentsNdbDbs {
  id: string;
  name: string;
  engine: string;
  servers: string[];
  on: string[];
  env: string;
  team: string;
  users: string;
}
export interface ComponentsNdbForm {
  form: string;
  name: string;
  by: string;
  how: string;
  auto: ComponentsNdbAuto;
  roles: ComponentsNdbRole[];
  gone: number;
  vip: string;
  start: ComponentsNdbStart[];
  clusters: { name: string; status: string }[];
  agents: string[];
}
export interface ComponentsNdbRole {
  id: string;
  name: string;
  one: string;
  what: string;
  vms: ComponentsNdbVms[];
}
export interface ComponentsNdbSaved {
  state: State;
  ok: boolean;
  lines: string[];
}
export interface ComponentsNdbServer {
  id: string;
  name: string;
  vmName: string;
  ips: string[];
  engine: string;
  status: string;
  cluster: string;
  vm: ComponentsNdbVm | null;
  dbs: ClustersVmsDatabase[];
}
export interface ComponentsNdbStart {
  id: string;
  name: string;
  why: string;
}
export interface ComponentsNdbVm {
  n: string;
  id: string;
  cl: string;
  clName: string;
  how: string;
}
export interface ComponentsNdbVms {
  ref: string;
  id: string;
  cl: string;
  n: string;
  on: string;
  host: string;
  ip: string;
  p: string;
  st: string[];
  vip?: boolean;
}
export interface ComponentsNdbVms2 {
  ref: string;
  id: string;
  cl: string;
  n: string;
  on: string;
  host: string;
  ip: string;
  p: string;
  role: string;
  mine: boolean;
}
export interface ComponentsNsx {
  at: string;
  version: string;
  vcs: string[];
  t0s: ComponentsNsxT0s[];
  t1s: ComponentsNsxT1s[];
  alone: ComponentsNsxAlone[];
  vlans: { name: string; vlans: string[] }[];
}
export interface ComponentsNsxAlone {
  name: string;
  cidr: string;
  on: string;
}
export interface ComponentsNsxSaved {
  state: State;
  ok: boolean;
  lines?: string[];
  error?: string;
}
export interface ComponentsNsxT0s {
  name: string;
  asn: string;
  up: ComponentsNsxUp[];
  peers: StatePeer[];
}
export interface ComponentsNsxT1s {
  name: string;
  said: string;
  t0: string;
  mode: string;
  subnets: StateSubnet[];
}
export interface ComponentsNsxUp {
  ip: string;
  seg: string;
  cidr: string;
  name: string;
}
export interface ComponentsPrismClustersAddDone {
  state: State;
  clusters: ComponentsPrismClustersCluster[];
  lines: string[];
}
export interface ComponentsPrismClustersCluster {
  key: string;
  name: string;
  as: string;
  state: string;
  changes: string[];
  notes: string[];
  clash: string[];
  know: string[];
  problem: string;
  done: boolean;
}
export interface ComponentsPrismClustersDone {
  clusters: ComponentsPrismClustersCluster[];
  net: boolean;
  kind: string;
}
export interface ComponentsVcenterClustersAddDone {
  state: State;
  ok: boolean;
  lines: string[];
  clusters: ComponentsVcenterClustersCluster[];
}
export interface ComponentsVcenterClustersCluster {
  key: string;
  name: string;
  storage: string;
  ha: boolean;
  drs: boolean;
  vms: number;
  hosts: ComponentsVcenterClustersHost[];
  state: string;
  as: string;
  problem: string;
  done: boolean;
  notes: string[];
  clash: string[];
  know: any[];
  changes: string[];
}
export interface ComponentsVcenterClustersHost {
  name: string;
  version: string;
  model: string;
  mgmt: string;
  maint: boolean;
  uplinks: ComponentsVcenterClustersUplink[];
}
export interface ComponentsVcenterClustersUplink {
  dev: string;
  speed: number;
  sw?: string;
  port?: string;
  via?: string;
}
export interface ComponentsViewsEls {
  as?: string;
  st?: string[];
  a?: string;
  up: string;
  b?: string;
  rows?: ComponentsViewsRow[];
  ns?: string[];
  els?: string[];
  by?: StateCluster2;
  servers?: string[];
  on?: string[];
  m?: string;
  start?: string[];
}
export interface ComponentsViewsNs {
  key: string;
  k8s: { sid: string; ns: string };
  name: string;
  as: string;
  a: string;
  b: string;
  st: string[];
  rows: ComponentsViewsRow2[];
  appId: string;
  team: string;
}
export interface ComponentsViewsRow {
  key: string;
  vm?: { cl: string; id: string };
  name: string;
  as: string;
  a: string;
  m: string;
  st: string[];
}
export interface ComponentsViewsRow2 {
  key: string;
  name: string;
  as: string;
  a: string;
  st: string[];
}
export interface DbCheckStep {
  t: string;
  s: string;
  ok: boolean | null;
}
export interface DbJob {
  steps: any[];
  state: string;
  error: string;
}
export interface Demand {
  id: string;
  num: string;
  form: string;
  formId: string;
  icon: string;
  who: string;
  whoName: string;
  answers: StateAnswer[];
  needed: string;
  project: string;
  approve: boolean;
  team: string;
  st: string;
  mgrName: string;
  takerName: string;
  reason: string;
  log: string[][];
  at: number;
  changed: number;
  mine: boolean;
  canApprove: boolean;
  canWork: boolean;
  myTeam: boolean;
  ask: StateAsk | null;
  canTeam: boolean;
  auto: boolean;
  autoWhen?: string;
  autoDone?: boolean;
  plan?: string[];
  runs?: StateRun2[];
  running?: boolean;
  canRun?: boolean;
  canDry?: boolean;
  signs?: boolean;
}
export interface DemandForm {
  id: string;
  name: string;
  cat: string;
  descr: string;
  icon: string;
  fields: StateField2[];
  approve: boolean;
  team: string;
  time: string;
}
export interface DemandFormsAutomationPreviewCall {
  name: string;
  text: string;
  error: string;
}
export interface DemandFormsAutomationTest {
  t: number;
  at: string;
  by: string;
  dry: boolean;
  end: string;
  form: string;
  task: string;
  state: string;
  steps: StateStep[];
  error: string;
}
export interface DemandFormsAutomationTestDone {
  id: string;
}
export interface Demands {
  forms: DemandForm[];
  list: Demand[];
  admin?: StateAdmin;
  subnetAsk: StateSubnetAsk;
  opsAsk: StateOpsAsk[];
}
export interface DemandsDone {
  state: CallsState;
  id: string;
  num: string;
}
export interface DemandsSubnets {
  fits: DemandsSubnetsFit[];
  others: DemandsSubnetsFit[];
  need: number;
  ask: DemandsSubnetsAsk;
  given: any;
  prism: DemandsSubnetsPrism[];
  pool: boolean;
}
export interface DemandsSubnetsAsk {
  n: number;
  ip: string;
  st: boolean;
  env: string;
  sites: StateSite2[];
}
export interface DemandsSubnetsFit {
  id: string;
  name: string;
  cidr: string;
  vlan: string;
  gw: string;
  room: number;
  st: boolean;
  how: string;
  sites: string[];
  reach: string[];
  envs: string[];
  best: boolean;
  pool: string[];
}
export interface DemandsSubnetsPrism {
  id: string;
  name: string;
  pc: string;
  region: string;
  ok: boolean;
  why: string;
}
export interface Demo {
  user: Record<string, string | DemoUser>;
  admin?: Record<string, string | DemoUser>;
  maint?: Record<string, string | DemoUser>;
}
export interface DemoBody {
  nic?: string;
  sub?: string;
  vlan?: string;
  port?: string;
  sw?: string;
  devices?: number;
  id?: string;
  name?: string;
  pct?: number;
  ref?: string;
  u?: number;
  used?: number;
  apps?: any[];
  max?: number;
  rf?: number;
  vms?: number;
  box?: DemoBox;
  kids?: any[];
}
export interface DemoBody10 {
  cl?: string;
  id?: string;
  mode?: string;
  teams?: any[];
  links?: DemoLink[];
  node?: string;
  sw?: string;
}
export interface DemoBody11 {
  name: string;
  vms: string[];
}
export interface DemoBody2 {
  app?: string;
  at?: string;
  clusters?: number;
  env?: string;
  health?: string;
  kind?: string;
  name?: string;
  notes?: any[];
  ref?: string;
  team?: string;
  tier?: string;
  cpu?: number | null;
  mem?: number | null;
  sto?: number | null;
  vms?: number;
  containers?: DemoContainer[];
  parts?: number;
  type?: string;
  uid?: string;
  excludeByName?: DemoExcludeByName;
  indexByName?: Record<string, any>;
  renameByName?: DemoRenameByName;
}
export interface DemoBody3 {
  by?: any[];
  id?: string;
  name?: string;
  pc?: string;
  cls?: string[];
  names?: string[];
  region?: string;
  matcher?: DemoMatcher;
  properties?: DemoProperty[];
  desc?: boolean;
  displayName?: string;
  product?: string;
  version?: string;
}
export interface DemoBody4 {
  comp?: boolean;
  dedup?: string;
  ec?: string;
  internal?: boolean;
  max?: number | null;
  name?: string;
  rf?: number;
  used?: number | null;
  at?: string;
  k?: string;
  n?: number;
  of?: number;
  w?: string;
  options?: Record<string, DemoOption2>;
  type?: string;
  every?: string;
  on?: boolean;
  to?: string[];
  vms?: number | string[];
  cats?: string[];
  rpo?: number;
}
export interface DemoBody5 {
  mode?: string;
  steps?: DemoStep[];
  drawStyle?: string;
  fillOpacity?: number;
  lineWidth?: number;
  stacking?: DemoStacking;
  align?: string;
  cellOptions?: DemoCellOption;
}
export interface DemoBody6 {
  cl?: string;
  host?: string;
  id?: string;
  ip?: string;
  n?: string;
  on?: string;
  p?: string;
  ref?: string;
  st?: string[];
  vip?: boolean;
  name?: string;
  f?: string;
  kind?: string;
  label?: string;
  show?: string;
  v?: string | number | StateV[];
  cols?: StateCol2[];
  ext?: string;
  int?: string;
  vm?: string;
  cidr?: string;
  gw?: string;
  stretch?: boolean;
  data?: string;
  help?: string;
  new?: boolean;
  of?: string;
  req?: boolean;
  src?: string;
  max?: number | null;
  min?: number | null;
  pattern?: string;
}
export interface DemoBody7 {
  at?: string;
  cl?: string;
  detail?: string;
  ext?: string;
  name?: string;
  pc?: string;
  region?: string;
  state?: string;
  cls?: string[];
  ip?: string;
  asn?: string;
}
export interface DemoBody8 {
  end?: string;
  state?: string;
  text?: string;
  what?: string;
  byHand?: boolean;
  cidr?: string;
  dns?: string[];
  domain?: string;
  gw?: string;
  name?: string;
  pool?: string[];
  subnet?: string;
  vlan?: string;
}
export interface DemoBody9 {
  data?: string;
  help?: string;
  id?: string;
  kind?: string;
  label?: string;
  new?: boolean;
  of?: string;
  req?: boolean;
  src?: string;
  max?: number | null;
  min?: number | null;
  pattern?: string;
  cvm?: string;
  host?: string;
  ipmi?: string;
  name?: string;
  pos?: string;
  pc?: string;
  region?: string;
}
export interface DemoBox {
  app?: string;
  cpu?: number | null;
  env?: string;
  health: string;
  kind: string;
  mem?: number | null;
  name: string;
  notes?: string[];
  ref: string;
  sto?: number | null;
  team?: string;
  tier?: string;
  vms: number;
}
export interface DemoCellOption {
  type: string;
}
export interface DemoContainer {
  apps: any[];
  max?: number;
  name: string;
  pct?: number;
  rf?: number;
  used?: number;
  vms: number;
}
export interface DemoExcludeByName {
  Time: boolean;
  __name__: boolean;
  instance: boolean;
  job: boolean;
}
export interface DemoLink {
  nic: string;
  port: string;
  ref: string;
  to: string;
}
export interface DemoMatcher {
  id: string;
  options: string | DemoOption;
}
export interface DemoOption {
  excludeByName: DemoExcludeByName;
  renameByName: DemoRenameByName;
  indexByName: Record<string, any>;
}
export interface DemoOption2 {
  index: number;
  text: string;
}
export interface DemoProperty {
  id: string;
  value: string | DemoValue;
}
export interface DemoRenameByName {
  Value: string;
  person: string;
  ip?: string;
  way?: string;
}
export interface DemoStacking {
  group: string;
  mode: string;
}
export interface DemoStep {
  color: string;
  value: number | null;
}
export interface DemoUser {
  body: Record<
    string,
    | string
    | number
    | boolean
    | (
        | string
        | string[]
        | Record<
            string,
            | string
            | number
            | boolean
            | (string | number | (string | number)[] | Record<string, string | number | boolean | (string | number | DemoBody)[] | DemoBody2 | null>)[]
            | Record<string, string | number | boolean | (string | DemoBody3)[] | Record<string, string | number | boolean | (string | DemoBody4)[] | DemoBody5> | null>
            | null
          >
      )[]
    | Record<
        string,
        | string
        | number
        | boolean
        | (
            | string
            | (string | number)[]
            | Record<string, string | number | boolean | (string | string[] | DemoBody6)[] | Record<string, string | number | boolean | (string | DemoBody7)[] | DemoBody8 | null> | null>
          )[]
        | Record<
            string,
            | string
            | number
            | boolean
            | (string | string[] | Record<string, string | number | boolean | (string | DemoBody9)[] | DemoBody10>)[]
            | Record<string, string | number | boolean | ([string, number, string] | DemoBody11)[] | AddonsSender | null>
            | null
          >
        | null
      >
    | null
  >;
  status: number;
  type?: string;
}
export interface DemoValue {
  fixedColor: string;
  mode: string;
}
export interface DeployAsk {
  id: string;
  pid: string;
  title: string;
  who: string;
  whoName: string;
  old: string;
  new: string;
  why: string;
  status: string;
  by: string;
  byName: string;
  note: string;
  at: number;
}
export interface Dir {
  id: string;
  name: string;
  type: string;
  on: boolean;
  servers?: string[];
  enc?: string;
  hasPass?: boolean;
  seen?: string[];
  config?: StateConfig;
}
export interface DirsDone {
  state: State;
  id: string;
  added: string[];
}
export interface DirsGroupsGroup {
  n: string;
  dn: string;
  ou: string;
  m: number | null;
}
export interface Dns {
  namespaces: DnsNamespace[];
  subnets: CloudsFree[];
  server: string;
}
export interface DnsNamespace {
  domain: string;
  id: string;
  name: string;
  servers: string[];
  subnets: string[];
}
export interface DnsSaved {
  namespaces: DnsNamespace[];
  subnets: CloudsFree[];
  server: string;
  added: string[];
}
export interface Dr {
  admin: boolean;
  mine: DrMine;
  form: DrForm;
  overview?: DrOverview;
  pairs?: DrPair2[];
  settings?: DrSetting;
}
export interface DrApp {
  app: string;
  vms: DrVms[];
}
export interface DrCat {
  key?: string;
  new?: boolean;
  value?: string;
}
export interface DrFix {
  what: string;
  detail: string;
  do: string;
  cl?: string;
  name?: string;
  vlan?: string;
  cidr?: string;
  gw?: string;
  pool?: string[];
  pc?: string;
  plan?: string;
  maps?: DrMap2[];
}
export interface DrFixDone {
  steps: DrFix[];
  plan: string;
  dr?: Dr;
  request?: string;
}
export interface DrForm {
  pcs: StateVcenter[];
  cats: Record<string, string[]>;
  security: string[];
  pps: Record<string, DrPps[]>;
  plans: DrPlan2[];
  inPlan: Record<string, string>;
  acc: boolean;
  testBase: number;
}
export interface DrMap {
  name: string;
  vlan: string;
  cidr: string;
  gw: string;
  on: string[];
  vms: number;
  how: string;
  howText: string;
  rec: string;
  test: string;
  testVlan: number;
  testOk: boolean;
  prism: any;
  state: string;
  pool: string[];
}
export interface DrMap2 {
  rec: string;
  src: string;
  test: string;
}
export interface DrMine {
  apps: DrApp[];
  requests: DrRequest[];
}
export interface DrNeed {
  plan: string;
  id: string;
  pc: string;
  state: string;
  why: string;
}
export interface DrOutDone {
  dr: Dr;
  request: string;
  num: string;
  st: string;
}
export interface DrOverview {
  pairs: DrPair[];
  inPlan: number;
  noPlan: number;
  noPlanApps: string[];
  bare: number;
  bareApps: string[];
  needs: DrNeed[];
  plans: DrPlan3[];
}
export interface DrPair {
  from: string;
  to: string;
  plans: string[];
}
export interface DrPair2 {
  name: string;
  vlan: string;
  cidr: string;
  gw: string;
  how: string;
  howText: string;
  rec: string;
  test: string;
  testOk: boolean;
  to: string;
  toCls: string[];
  subnet: string;
}
export interface DrPairsSaved {
  dr: Dr;
}
export interface DrPlan {
  name: string;
  stage: number;
  by: string;
}
export interface DrPlan2 {
  id: string;
  name: string;
  pc: string;
}
export interface DrPlan3 {
  id: string;
  name: string;
  pc: string;
  from: string;
  fromId: string;
  to: string;
  toId: string;
  fromCls: string[];
  toCls: string[];
  cats: string[];
  stages: DrStage[];
  vms: number;
  maps: DrMap[];
  state: string;
  fix: DrFix[];
}
export interface DrPps {
  to: string[];
  rpo: number;
  cats: string[];
  name: string;
}
export interface DrRequest {
  id: string;
  num: string;
  kind: string;
  who: string;
  whoName: string;
  plan: string;
  pc: string;
  toPc: string;
  toCls: string[];
  cat: DrCat;
  vms: DrVms2[];
  order: string;
  tests: boolean;
  policy: string;
  why: string;
  st: string;
  by: string;
  reason: string;
  steps: DrStep[];
  mine: boolean;
  on: string[];
  canWrite: boolean;
  at: string;
  changed: string;
}
export interface DrRequestsDone {
  dr?: Dr;
  request?: string;
  num?: string;
  st?: string;
  steps?: DrRequestsStep[];
  envs?: string[];
  on?: string[];
  now?: boolean;
  others?: string[];
}
export interface DrRequestsStage {
  ids: string[];
  vms: string[];
  cats: Record<string, string>;
}
export interface DrRequestsStep {
  what: string;
  detail: string;
  do: string;
  pcs?: string[];
  key?: string;
  value?: string;
  pc?: string;
  vms?: string[];
  toPc?: string;
  cls?: string[];
  fromCls?: string[];
  name?: string;
  stages?: DrRequestsStage[];
  maps?: DrMap2[];
}
export interface DrSetting {
  acc: string;
  testBase: number;
  on: string[];
  emergency: boolean;
}
export interface DrStage {
  cats: string[];
  vms: string[];
  delay: number;
}
export interface DrStep {}
export interface DrVms {
  ref: string;
  cl: string;
  id: string;
  n: string;
  on: string;
  pc: string;
  protected: boolean;
  plan: DrPlan | null;
  cats: string[];
  project: string;
}
export interface DrVms2 {
  n: string;
  cl: string;
  id: string;
}
export interface ExportPeoplePeople {
  dir: string;
  groups: string[];
  login: string;
  name: string;
  of: string[];
  sam: string;
  status: string;
}
export interface FirstStart {
  steps: FirstStartStep[];
  hidden: boolean;
  done: number;
  total: number;
  finished: boolean;
  envs: string[];
  maint: boolean;
  regions: string[];
}
export interface FirstStartEnvironmentsDone {
  steps: FirstStartStep[];
  hidden: boolean;
  done: number;
  total: number;
  finished: boolean;
  envs: string[];
  maint: boolean;
  regions: any[];
  added: string[];
}
export interface FirstStartList {
  id: string;
  name: string;
  state: string;
  words: string;
  at: string;
}
export interface FirstStartPrismDone {
  steps: FirstStartStep[];
  hidden: boolean;
  done: number;
  total: number;
  finished: boolean;
  envs: string[];
  maint: boolean;
  regions: string[];
  ok: boolean;
  lines: string[];
  error: string;
  id: string;
}
export interface FirstStartStep {
  id: string;
  title: string;
  page?: string;
  why: string;
  done: boolean;
  now: string;
  skipped: boolean;
  page2?: string;
  maint?: boolean;
  form?: string;
  list?: FirstStartList[];
  optional?: boolean;
  action?: string;
}
export interface FreeSubnetsSuggestList {
  id: string;
  name: string;
  cidr: string;
  vlan: string;
  why: string;
}
export interface GeneralHostSaved {
  state: State;
  host: string;
  old: string;
  own_ok: boolean;
}
export interface Ha {
  ready: boolean;
  why: string;
  here: string;
  vip: HaVip;
  holder: string;
  servers: HaServer[];
  readonly: HaReadonly;
  scenario: number;
  user: string;
  origin: string;
  key: HaKey | null;
  newKey: boolean;
  running: HaRunning | null;
  jobs: HaJob[];
  drill: HaDrill;
}
export interface HaAlarm {
  button: string;
  key: string;
  kind: string;
  text: string;
}
export interface HaAsk {
  id: string;
  server: string;
  at: string;
  fp: string;
  from: string;
  why: string;
  version: string;
  address: string;
}
export interface HaDrill {
  at?: string;
  gone?: number;
  lost?: string;
  next?: string;
  note?: string;
  marks?: number;
  seconds?: number;
  servers?: number;
  words?: string;
}
export interface HaDrillDone {
  id: string;
  ready: boolean;
  why: string;
  here: string;
  vip: HaVip;
  holder: string;
  servers: HaDrillServer[];
  readonly: HaReadonly;
  scenario: number;
  user: string;
  origin: string;
  key: HaKey | null;
  newKey: boolean;
  running: HaRunning;
  jobs: HaJob[];
  drill: Record<string, any>;
}
export interface HaDrillServer {}
export interface HaJob {
  id: string;
  op: string;
  args: string[];
  state: string;
}
export interface HaJobs {
  id: string;
  state: string;
  lines: string[];
  fingerprint: string;
}
export interface HaKey {
  pub: string;
  fp: string | null;
  at: string | null;
  by: string | null;
}
export interface HaReadonly {
  servers: HaServer2[];
  asks: HaAsk[];
  vault: boolean;
}
export interface HaRunning {
  id: string;
  title: string;
}
export interface HaServer {
  name: string;
  ip: string;
  site: string;
  role: string;
  added?: string;
  alone?: boolean;
  away?: boolean;
  back?: string;
  lag?: { state: string; bytes: number };
}
export interface HaServer2 {
  name: string;
  ip: string;
  site: string;
  dns: string;
  auto: boolean;
  status: HaStatu;
  left: number;
  alarm: HaAlarm | null;
}
export interface HaStatu {
  at?: string;
  fp?: any;
  from?: string;
  how?: any;
  lag?: any;
  left?: number;
  lockedSince?: string;
  open?: boolean;
  reason?: string;
  seen?: string;
  vault?: boolean;
  version?: any;
}
export interface HaVip {
  address?: string;
  here?: boolean;
}
export interface Ip {
  ip: string;
  host: string;
  fqdn: string;
  fn: string;
  owner: string;
}
export interface Itops {
  ask: ItopsAsk;
  acc: string;
  accUsed: string;
  accName: string;
  accVc: string;
  accVcName: string;
  vcs: number;
  approve: Record<string, boolean>;
  setBy: Record<string, string[]>;
  envs: string[];
  changes: ItopsChange[];
  others: string[];
  canAsk: boolean;
  toApprove: number;
}
export interface ItopsAsk {
  policy: boolean;
  container: boolean;
  copies: boolean;
  time: string;
}
export interface ItopsAsked {
  id: string;
  num: string;
  who: string;
  op: string;
  why: string;
  needed: string;
  notes: string[];
  ask: ItopsAskedAsk;
}
export interface ItopsAskedAsk {
  op: string;
  pc?: string;
  more?: ItopsAskedMore[];
  name: string;
  rules?: ItopsAskedRule[];
  value?: string;
  vms?: ItopsAskedVms[];
  gone?: number;
  tib?: number;
  clusters?: string[];
  to?: string;
  rpo?: number;
  plan?: boolean;
}
export interface ItopsAskedMore {
  ip: string;
  who: string;
  port: string;
  tier: string;
  proto: string;
}
export interface ItopsAskedPp {
  id: string;
  name: string;
  rpo: number;
}
export interface ItopsAskedRule {
  ip: string;
  dir: string;
  far: string;
  port: number;
  tier: string;
  proto: string;
}
export interface ItopsAskedSec {
  id: string;
  name: string;
  mode: string;
}
export interface ItopsAskedVms {
  ref: string;
  n: string;
  cl: string;
  clId: string;
  pc: string;
  ip: string;
  env: string;
  app: string;
  tier: string;
  gib: number;
  sec: ItopsAskedSec[];
  pp: ItopsAskedPp[];
  plan: StateCluster2[];
}
export interface ItopsChange {
  id: string;
  num: string;
  kind: string;
  title: string;
  place: string;
  envs: string[];
  whoName: string;
  mine: boolean;
  why: string;
  st: string;
  gate: boolean;
  byName: string;
  byAt: string;
  reason: string;
  n: number;
  step: number;
  waits: boolean;
  canAnswer: boolean;
  canRefuse: boolean;
  canCancel: boolean;
  canAgain: boolean;
  typed: string;
  at: string;
  changed: string;
  demand: string;
  canBack: boolean;
  keepUntil: string;
  canCreate: boolean;
  undoBy: string;
}
export interface ItopsChanges {
  id: string;
  num: string;
  kind: string;
  title: string;
  place: string;
  envs: string[];
  whoName: string;
  mine: boolean;
  why: string;
  st: string;
  gate: boolean;
  byName: string;
  byAt: string;
  reason: string;
  n: number;
  step: number;
  waits: boolean;
  canAnswer: boolean;
  canRefuse: boolean;
  canCancel: boolean;
  canAgain: boolean;
  typed: string;
  at: string;
  changed: string;
  demand: string;
  canBack: boolean;
  keepUntil: string;
  canCreate: boolean;
  undoBy: string;
  steps: ItopsChangesStep[];
  info: ItopsChangesInfo;
  accNames: string[];
}
export interface ItopsChangesAgainDone {
  state: State;
  itops: Itops;
}
export interface ItopsChangesDone {
  state: State;
  itops: Itops;
  change: string;
}
export interface ItopsChangesInfo {
  new?: string;
  old?: string;
  vms?: [string, number, string][];
  order?: DemoBody11[];
  kept?: string;
  uses?: any[];
  many?: boolean;
  typed?: string;
}
export interface ItopsChangesStep {
  title: string;
  detail: string;
  gate: boolean;
  state: string;
  note: string;
  at: string;
  vms?: { n: string; ok: boolean }[];
}
export interface ItopsLists {
  clusters: ItopsListsCluster[];
  subnets: ItopsListsSubnet[];
  policies: ItopsListsPolicy[];
  protections: ItopsListsProtection[];
  plans: ItopsListsPlan[];
  categories: ItopsListsCategory[];
  pcs: ItopsListsPcs[];
  teams: any[];
  dns: any[];
  flow: boolean;
}
export interface ItopsListsBox {
  id: string;
  name: string;
  rf: number;
  comp: boolean;
  delay: number;
  dedup: string;
  ec: string;
  adv: number | null;
  res: any;
  used: number;
}
export interface ItopsListsCategory {
  pc: string;
  pcName: string;
  id: string;
  name: string;
}
export interface ItopsListsCluster {
  id: string;
  name: string;
  ahv: boolean;
  kind: string;
  pc: string;
  pcName: string;
  place: string;
  env: string;
  nodes: number;
  free: number;
  boxes: ItopsListsBox[];
}
export interface ItopsListsPcs {
  id: string;
  name: string;
  place: string;
}
export interface ItopsListsPlan {
  pc: string;
  pcName: string;
  id: string;
  name: string;
  vms: number;
}
export interface ItopsListsPolicy {
  id: string;
  ext: string;
  name: string;
  mode: string;
  kind: string;
  pc: string;
  pcName: string;
  secures: string[];
  vms: number;
  rules: number;
  since: string;
  envs: string[];
  catchall: boolean;
}
export interface ItopsListsProtection {
  pc: string;
  pcName: string;
  id: string;
  name: string;
  cats: string[];
  rpo: number;
  to: string[];
}
export interface ItopsListsSubnet {
  pc: string;
  id: string;
  name: string;
  vlan: string;
  cidr: string;
  cl: string;
  envs: string[];
}
export interface ItopsLookDone {
  title: string;
  place: string;
  envs: string[];
  gate: boolean;
  gateIn: string[];
  others: string[];
  steps: ItopsLookStep[];
  checks: string[][];
  errors: string[];
  typed: string;
  info: ItopsChangesInfo;
  at: string;
  rules?: ItopsLookRule[];
  seen?: boolean;
  flows?: ItopsLookFlow[];
  matched?: number;
  vms?: string[];
  rulesN?: number;
  since?: string;
  days?: number;
}
export interface ItopsLookFlow {
  key: string;
  dir: string;
  tier: string;
  ip: string;
  proto: string;
  port: number;
  vms: string[];
  day: number;
  name: string;
  net: string;
}
export interface ItopsLookRule {
  dir: string;
  tier: string;
  far: string;
  ip: string;
  proto: string;
  port: number;
  name?: string;
  net?: string;
  many?: number;
  day: number;
  on: boolean;
}
export interface ItopsLookStep {
  title: string;
  detail: string;
  gate: boolean;
}
export interface ItopsNames {
  clusters: ItopsNamesCluster[];
  subnets: ItopsNamesSubnet[];
  nSubnets: number;
  containers: ItopsNamesContainer[];
  nContainers: number;
  read: ItopsNamesRead[];
  reading: number;
}
export interface ItopsNamesCell {
  pc: string;
  id: string;
  name: string;
  by: string[];
}
export interface ItopsNamesCell2 {
  id: string;
  vms: number;
  bytes: number;
  rf: number;
  comp: boolean;
  ec: string;
  dedup: string;
  delay: number;
  by: string[];
}
export interface ItopsNamesCluster {
  id: string;
  name: string;
  pc: string;
  place: string;
  env: string;
}
export interface ItopsNamesContainer {
  name: string;
  cells: Record<string, ItopsNamesCell2>;
  missing: ItopsNamesMissing[];
  lock: ItopsNamesLock | null;
}
export interface ItopsNamesLock {
  at: string;
  by: string;
  why: string;
}
export interface ItopsNamesMissing {
  cl: string;
  policy: string;
  vms: number;
}
export interface ItopsNamesRead {
  pc: string;
  at: string;
}
export interface ItopsNamesSubnet {
  key: string;
  vlan: string;
  cidr: string;
  cells: Record<string, ItopsNamesCell[]>;
  names: string[];
  keep: string;
  only: string;
  stuck: string;
  lock: ItopsNamesLock | null;
  many: boolean;
  differs: boolean;
  inNetwork: string;
}
export interface ItopsPlaces {
  rows: ItopsPlacesRow[];
  acc: boolean;
  accVc: boolean;
}
export interface ItopsPlacesPlace {
  what: string;
  on: string;
  pc: string;
  pcName: string;
  id: string;
  name: string;
  cl: string;
  clName: string;
  vms: string[];
  why: string;
}
export interface ItopsPlacesRow {
  id: string;
  name: string;
  cidr: string;
  vlan: string;
  vms: string[];
  nVms: number;
  places: ItopsPlacesPlace[];
  ips: number;
  hand: number;
}
export interface ItopsSettingsTestDone {
  rows: ItopsSettingsTestRow[] | Record<string, ItopsSettingsTestRow2>;
}
export interface ItopsSettingsTestRow {
  pc?: string;
  ok?: boolean;
  said?: string;
  may?: boolean | null;
  role?: string;
}
export interface ItopsSettingsTestRow2 {
  as: string;
  id?: string;
  name?: string;
}
export interface ItopsSwitches {
  clusters: Record<string, { switches: ItopsSwitchesSwitch[]; err: string }>;
  vmware: ItopsSwitchesVmware[];
  accVc: boolean;
}
export interface ItopsSwitchesSwitch {
  id: string;
  name: string;
  kind: string;
  default: boolean;
  on?: number;
  of?: number;
  out?: boolean;
}
export interface ItopsSwitchesVmware {
  id: string;
  name: string;
  kind: string;
  vc: string;
  vcName: string;
  env: string;
  hosts: number;
}
export interface ItopsUnused {
  rows: ItopsUnusedRow[];
  n: ItopsUnusedN;
  most: number;
  nets: any[];
  unsure: ItopsUnusedUnsure[];
  read: ItopsNamesRead[];
}
export interface ItopsUnusedN {
  subnet: number;
  container: number;
  vg: number;
  policy: number;
  protect: number;
  plan: number;
  category: number;
}
export interface ItopsUnusedRow {
  what: string;
  pc: string;
  pcName: string;
  id: string;
  name: string;
  on: string;
  why: string;
  more: string;
  envs: string[];
  gate: boolean;
  cl: string;
  ref: string;
}
export interface ItopsUnusedUnsure {
  name: string;
  on: string;
  why: string;
  state: string;
}
export interface Keys {
  master: KeysMaster;
  vault: KeysVault;
  servers: any[];
  version: string;
  backup: KeysBackup;
  shares: KeysShare;
  escrow: string;
  breakglass: any;
  readonly: KeysReadonly[];
}
export interface KeysBackup {
  at: string;
  ok: boolean;
}
export interface KeysHolder {
  n: number;
  holder: string;
  at: string;
}
export interface KeysMaster {
  id: string;
  file: string;
}
export interface KeysReadonly {
  address: string;
  name: string;
  site: string;
}
export interface KeysShare {
  made: boolean;
  at: string;
  by: string;
  holders: KeysHolder[];
}
export interface KeysSharesDone {
  master: KeysMaster;
  vault: KeysVault;
  servers: any[];
  version: string;
  backup: KeysBackup;
  shares: KeysShare;
  escrow: string;
  breakglass: any;
  readonly: any[];
  given: KeysSharesGiven[];
}
export interface KeysSharesGiven {
  n: number;
  holder: string;
  text: string;
}
export interface KeysVault {
  on: boolean;
  id: string;
  here: boolean;
  at: string;
  by: string;
  values: number;
  left: number;
  file: string;
}
export interface LintDone {
  kind: string;
  ok: boolean;
  problems: LintProblem[];
  more: number;
  fixed: string;
}
export interface LintProblem {
  line: number;
  col: number;
  level: string;
  msg: string;
  fix: string;
}
export interface LocalAccountsDone {
  name: string;
  password: string;
  group: Record<string, any>;
  dirs: StateCluster2[];
  locals: LocalAccountsLocal[];
  me: string;
  emergencyLast: string;
}
export interface LocalAccountsGone {
  group: { dir?: string; name?: string };
  dirs: StateCluster2[];
  locals: LocalAccountsLocal[];
  me: string;
  emergencyLast: string;
}
export interface LocalAccountsLocal {
  name: string;
  on: boolean;
  code: boolean;
  by: string;
  at: string;
  last: string;
}
export interface LoginAcceptDone {
  role?: string;
  code?: string;
  key?: string;
  uri?: string;
}
export interface LoginDone {
  role?: string;
  change?: string;
  code?: string;
  key?: string;
  uri?: string;
  notice?: string;
}
export interface Logs {
  ready: boolean;
  why: string;
  here: string;
  servers: LogsServer[];
  app: string;
  jobs: LogsJob[];
  keepHours: number;
}
export interface LogsDone {
  id: string;
  ready: boolean;
  why: string;
  here: string;
  servers: LogsServer[];
  app: string;
  jobs: LogsJob[];
  keepHours: number;
}
export interface LogsJob {
  id: string;
  state: string;
  since: string;
  which: string;
  by: string;
  server: string;
  started: string;
  ended: string;
  steps: any[];
  lines: any[];
  error: string;
  missed: any[];
  file: string;
  size: number;
  ready: boolean;
  elsewhere: boolean;
}
export interface LogsServer {
  ip: string;
  name: string;
  role: string;
}
export interface Look {
  side: string;
  welcome: string;
  notice: string;
  accept: boolean;
  pic: string;
  logo: string;
  picName: string;
  logoName: string;
  first: StateFirst;
  said: number;
}
export interface MaintAdminsSaved {
  group: { dir: string; name: string };
  dirs: StateCluster2[];
  locals: any[];
  me: string;
  emergencyLast: string;
  unread: string;
}
export interface MaintMode {
  on: boolean;
  mode: string;
  msg: string;
  until: string;
  since: string;
}
export interface MaintView {
  on: boolean;
  needCode: boolean;
}
export interface MapApps {
  dbs: { name: string; rows: MapAppsRow[] }[];
  apps: MapAppsApp[];
  ns: ComponentsViewsNs[];
  admin: boolean;
}
export interface MapAppsApp {
  locked?: boolean;
  kind: string;
  team: string;
  ref?: string;
  name?: string;
  env?: string;
  health?: string;
  notes?: any[];
  app?: string;
  tier?: string;
}
export interface MapAppsRow {
  ref?: string;
  name?: string;
  kind: string;
  env?: string;
  health?: string;
  notes?: any[];
  app?: string;
  team: string;
  tier?: string;
  by?: string;
  locked?: boolean;
}
export interface MapFindHit {
  ref: string;
  level: string;
  name: string;
  kind: string;
  where: string;
  n?: number;
  id?: string;
  view?: string;
  ns?: string;
}
export interface MapFocus {
  center: MapFocusCenter;
  in: MapFocusIn[];
  out: MapFocusOut2[];
  above: MapFocusAbove[];
  below: MapFocusBelow[];
  admin: boolean;
  hours: number;
  over: MapFocusOver[];
  app?: MapFocusApp;
  on?: MapFocusOn2[];
  built?: { name: string; boxes: MapFocusBox[] }[];
}
export interface MapFocusAbove {
  id?: string;
  kind: string;
  name: string;
  ref?: string;
}
export interface MapFocusApp {
  on: MapFocusOn[];
  parts: MapFocusPart[];
  partsName: string;
  needs: MapFocusNeed[];
  users: MapFocusUser[];
  db: MapFocusDb | null;
  ns: any[];
}
export interface MapFocusBelow {
  nic: string;
  group: string;
  mode: string;
  to: string;
  toRef: string;
  port: string;
}
export interface MapFocusBox {
  ref: string;
  name: string;
  kind: string;
  on: string;
  power: string;
  app: string;
  cats: string[];
  owner: string;
  project: string;
  team: string;
  health: string;
  notes: string[];
  os: string[];
  port: string;
  env?: string;
}
export interface MapFocusCap {
  nodes: number | null;
  cpuPct: number | null;
  mem: number | null;
  memUsed: number | null;
  sto: number | null;
  stoUsed: number | null;
}
export interface MapFocusCenter {
  ref: string;
  name: string;
  kind: string;
  on?: string;
  power?: string;
  app?: string;
  cats?: string[];
  owner?: string;
  project?: string;
  team?: string;
  health: string;
  notes?: string[];
  os?: string[];
  env?: string;
  details: MapFocusDetail;
  tier?: string;
  view?: string;
  vms?: number;
  sto?: number | null;
  cpu?: number | null;
  mem?: number | null;
}
export interface MapFocusDb {
  name: string;
  db: string;
  inside: string[];
  engine: string;
  ver: string;
  status: string;
  tm: string;
  sla: string;
  clone: string;
  ndb: string;
  form: string;
  own: boolean;
  made: string;
  fresh: string;
}
export interface MapFocusDetail {
  os?: string;
  osby?: string;
  ost?: string[];
  cpu?: number;
  mem?: number;
  power?: string;
  cluster?: string;
  pc?: string;
  disks?: MapFocusDisk[];
  databases?: ClustersVmsDatabase[];
  dbservers?: ClustersVmsDbserver[];
  cats?: { cat: string; uses: string[] }[];
  tags?: any;
  security?: MapFocusSecurity[];
  secRead?: boolean;
  protection?: MapFocusProtection[];
  last?: MapFocusLast | null;
  rpoMet?: boolean | null;
  dr?: MapFocusDr[];
  drRead?: boolean;
  ips?: string[];
  owner?: string;
  project?: string;
  net?: MapFocusNet[];
  host?: string;
  kind?: string;
  env?: string;
  desc?: string;
  team?: string;
  fqdns?: string[];
  ndb?: MapFocusNdb[];
  vms?: number;
  cap?: MapFocusCap;
  containers?: DemoContainer[];
}
export interface MapFocusDisk {
  name: string;
  size: number;
  container: string;
  vg: string;
}
export interface MapFocusDr {
  name: string;
  stage: number;
  stages: number;
  by: string;
  maps: number;
}
export interface MapFocusIn {
  ref?: string;
  name?: string;
  kind: string;
  on?: string;
  power?: string;
  app?: string;
  cats?: string[];
  owner?: string;
  project?: string;
  team?: string;
  health?: string;
  notes?: string[];
  os?: string[];
  ports?: string[];
  n?: number;
  blocked?: number;
  flow?: boolean;
  locked?: boolean;
  env?: string;
  tier?: string;
  port?: string;
  vms?: number;
  sto?: number | null;
  cpu?: number | null;
  mem?: number | null;
  more?: MapFocusMore[];
}
export interface MapFocusLast {
  at: string;
  kind: string;
  n: number;
}
export interface MapFocusMore {
  ref: string;
  name: string;
  kind: string;
  env: string;
  health: string;
  notes: any[];
  app: string;
  team: string;
  tier: string;
}
export interface MapFocusNdb {
  name: string;
  db: string;
  inside: string[];
  engine: string;
  status: string;
  clone: string;
  on: string[];
}
export interface MapFocusNeed {
  locked?: boolean;
  kind: string;
  team: string;
  port?: string;
  ports?: string[];
  ref?: string;
  name?: string;
  env?: string;
  health?: string;
  notes?: any[];
  app?: string;
  tier?: string;
  flow?: boolean;
  n?: number;
  blocked?: number;
}
export interface MapFocusNet {
  name: string;
  vlan: string;
  cidr: string;
  ips: string[];
  gw: string;
  net: string;
  vpc: string;
  fips: any[];
  gwOn?: string;
  out?: MapFocusOut;
}
export interface MapFocusOn {
  ref?: string;
  name?: string;
  kind: string;
  vms?: number;
  health?: string;
  env?: string;
  notes?: string[];
  app?: string;
  team?: string;
  tier?: string;
  sto?: number;
  cpu?: number | null;
  mem?: number | null;
  locked?: boolean;
}
export interface MapFocusOn2 {
  ref?: string;
  name?: string;
  kind: string;
  power?: string;
  app?: string;
  owner?: string;
  project?: string;
  team: string;
  health?: string;
  notes?: string[];
  os?: string[];
  env?: string;
  locked?: boolean;
}
export interface MapFocusOut {
  sw: string;
  mode: string;
  node: string;
  links: DemoLink[];
}
export interface MapFocusOut2 {
  locked?: boolean;
  kind: string;
  team?: string;
  ports?: string[];
  n?: number;
  blocked?: number;
  flow?: boolean;
  ref?: string;
  name?: string;
  env?: string;
  health?: string;
  notes?: string[];
  app?: string;
  tier?: string;
  on?: string;
  power?: string;
  cats?: string[];
  owner?: string;
  project?: string;
  os?: string[];
  port?: string;
  vms?: number;
  sto?: number | null;
  cpu?: number | null;
  mem?: number | null;
  count?: number;
}
export interface MapFocusOver {
  ref: string;
  name: string;
  kind: string;
  env: string;
  health: string;
  notes: any[];
  app: string;
  team: string;
  tier: string;
  why: string;
  vms?: number;
  sto?: any;
  cpu?: any;
  mem?: any;
}
export interface MapFocusPart {
  ref?: string;
  name?: string;
  kind: string;
  on?: string;
  power?: string;
  app?: string;
  cats?: string[];
  owner?: string;
  project?: string;
  team?: string;
  health?: string;
  notes?: string[];
  os?: string[];
  cpu?: number;
  mem?: number;
  port?: string;
  env?: string;
  locked?: boolean;
  ports?: string[];
  blocked?: number;
  count?: number;
  n?: number;
}
export interface MapFocusProtection {
  kind: string;
  name: string;
  rpo: string;
  to: string[];
}
export interface MapFocusRule {
  dir: string;
  other: string;
  ports: string;
}
export interface MapFocusSecurity {
  name: string;
  type: string;
  state: string;
  rules: MapFocusRule[];
}
export interface MapFocusUser {
  ref?: string;
  name?: string;
  kind: string;
  env?: string;
  health?: string;
  notes?: string[];
  app?: string;
  team?: string;
  tier?: string;
  flow?: boolean;
  ports?: string[];
  n?: number;
  blocked?: number;
  vms?: number;
  on?: string;
  power?: string;
  cats?: string[];
  owner?: string;
  project?: string;
  os?: any[];
  port?: string;
  locked?: boolean;
}
export interface MapGroup {
  key: string;
  value: string;
  boxes: MapGroupBox[];
  more: number;
}
export interface MapGroupBox {
  ref: string;
  name: string;
  kind: string;
  on: string;
  power: string;
  app: string;
  cats: string[];
  owner: string;
  project: string;
  team: string;
  health: string;
  notes: any[];
  os: string[];
  env: string;
}
export interface MapK8s {
  view: string;
  cluster: MapK8sCluster;
  site: { path: ClustersVmsCluster[] };
  nodes?: MapK8sNode[];
  hosts?: MapK8sHost[];
  cni?: MapK8sCni;
  pods?: string[];
  kube?: string;
  lb?: MapK8sLb[];
  classes?: MapK8sClass[];
  pending?: MapK8sPending[];
  drivers?: string[];
  read?: MapK8sRead;
  needs?: number;
  hubble: boolean;
  namespaces?: MapK8sNamespace[];
  outside?: MapK8sOutside[];
  lines?: MapK8sLine[];
  teams?: StateCluster2[];
  ns?: string;
  team?: string;
  workloads?: MapK8sWorkload[];
  ends?: MapK8sEnd[];
  rest?: MapK8sRest;
  services?: MapK8sService[];
}
export interface MapK8sClass {
  ctr: string;
  name: string;
  bytes: number;
  driver: string;
  binding: string;
  default: boolean;
  pending: number;
  reclaim: string;
  volumes: number;
}
export interface MapK8sCluster {
  id: string;
  name: string;
  url: string;
  at: string;
  version: string;
  full: boolean;
  admin: boolean;
}
export interface MapK8sCni {
  ds: string;
  name: string;
  version: string;
}
export interface MapK8sCpu {
  used: number | null;
  total: number;
  req: number;
  pct: number | null;
}
export interface MapK8sEnd {
  key: string;
  name?: string;
  kind: string;
  note?: string;
  team?: string;
  locked?: boolean;
  ns?: string;
  sub?: string;
}
export interface MapK8sHost {
  name: string;
  ref: string;
  cluster: string;
  nodes: string[];
  ports: MapFocusBelow[];
}
export interface MapK8sLb {
  ns: string;
  name: string;
  ip: string;
  subnet: MapK8sSubnet;
}
export interface MapK8sLine {
  a: string;
  b: string;
  ports: string[];
  policies: string[];
  pids: string[];
  state: string;
}
export interface MapK8sNamespace {
  key: string;
  name: string;
  team: string;
  locked: boolean;
  teamId?: string;
  teamFrom?: string;
  label?: string;
  workloads?: number;
  pods?: number;
  policies?: number;
  openIn?: boolean;
  openOut?: boolean;
  count?: number;
}
export interface MapK8sNode {
  name: string;
  role: string;
  ip: string;
  ready: boolean;
  pressure: any[];
  cordoned: boolean;
  cidrs: string[];
  kubelet: string;
  os: string;
  runtime: string;
  pods: number[];
  cpu: MapK8sCpu;
  mem: MapK8sCpu;
  needs: string[];
  vm: MapK8sVm;
  host: { name: string; ref: string };
  ports: MapFocusBelow[];
  agent: string;
  subnet?: MapK8sSubnet;
}
export interface MapK8sOutside {
  key: string;
  name: string;
  kind: string;
  note?: string;
  sub?: string;
}
export interface MapK8sPending {
  ns: string;
  name: string;
  class: string;
}
export interface MapK8sPod {
  name: string;
  ip: string;
  node: string;
  host: string;
  phase: string;
  restarts: number;
  image: string;
  req: number[];
  use: number[] | null;
}
export interface MapK8sRead {
  pvs: boolean;
  pvcs: boolean;
  nodes: boolean;
  classes: boolean;
  csidrivers: boolean;
  node_metrics: boolean;
}
export interface MapK8sRest {
  in: string;
  out: string;
  openIn: boolean;
  openOut: boolean;
}
export interface MapK8sService {
  ip: string;
  lb: string[];
  ns: string;
  wls: string[];
  name: string;
  type: string;
  ports: string[];
}
export interface MapK8sSubnet {
  cidr: string;
  name: string;
}
export interface MapK8sTeamSaved {
  ok: boolean;
}
export interface MapK8sVm {
  name: string;
  ref: string;
  on: string;
}
export interface MapK8sWorkload {
  key: string;
  name: string;
  kind: string;
  services: string[];
  pods: MapK8sPod[];
  count: number;
  policies: number;
}
export interface MapRack {
  rack: MapRackRack;
  units: MapRackUnit[];
  loose: any[];
  free: number;
}
export interface MapRackRack {
  id: string;
  ref: string;
  name: string;
  u: number;
  path: ClustersVmsCluster[];
}
export interface MapRackUnit {
  ref: string;
  name: string;
  kind: string;
  env: string;
  health: string;
  notes: any[];
  app: string;
  team: string;
  tier: string;
  u: number;
  h: number;
}
export interface MapRegion {
  region: MapRegionRegion;
  sites: MapRegionSite[];
  metros: { name: string; sites: string[] }[];
  lines: MapRegionLine[];
  out: MapRegionOut[];
  copies: MapRegionCopy[];
  idle: number;
  admin: boolean;
  virtual: boolean;
}
export interface MapRegionBox {
  ref: string;
  name: string;
  kind: string;
  env?: string;
  health: string;
  notes?: any[];
  app?: string;
  team?: string;
  tier: string;
  clusters?: number;
  at?: string;
  vms?: number;
  containers?: MapRegionContainer[];
  sto?: any;
  cpu?: any;
  mem?: any;
  parts?: number;
}
export interface MapRegionContainer {
  name: string;
  vms: number;
  apps: any[];
}
export interface MapRegionCopy {
  a: string;
  b: string;
  bName: string;
  toName: string;
  policies: MapRegionPolicy[];
  met: number;
  missed: number;
  unknown: number;
  vms: number;
  state: string;
  from?: string;
  into?: string;
}
export interface MapRegionLine {
  a: string;
  b: string;
  lines: MapRegionLine2[];
  redundant: boolean;
  bw: number | null;
}
export interface MapRegionLine2 {
  id: string;
  kind: string;
  label: string;
  pair: string;
  provider?: string;
  bw?: number;
  lat?: number | null;
  use?: any;
  note?: string;
  aDev?: string;
  bDev?: string;
}
export interface MapRegionOut {
  a: string;
  b: string;
  lines: MapRegionLine2[];
  redundant: boolean;
  bw: number | null;
  site: string;
  to: string;
  toId: string;
}
export interface MapRegionPolicy {
  name: string;
  rpo: string;
  kind: string;
  vms: number;
  met: number;
  missed: number;
  unknown: number;
}
export interface MapRegionRegion {
  ref: string;
  id: string;
  kind: string;
  name: string;
  countries: string[];
  owners: string;
  path: ClustersVmsCluster[];
  alien?: boolean;
}
export interface MapRegionSite {
  ref: string;
  id: string;
  kind: string;
  name: string;
  type: string;
  city: string;
  metro: string;
  provider: string;
  clusters: DemoBox[];
  vms: number;
  notProtected: number;
  racks?: number;
  devices?: number;
  sto?: number | null;
  stoUsed?: number | null;
  health: string;
  tree: MapRegionTree[];
  alien?: boolean;
}
export interface MapRegionTree {
  box: MapRegionBox;
  kids: MapRegionTree[];
}
export interface MapSite {
  site: MapSiteSite;
  view?: string;
  tiers?: MapSiteTier[];
  tree?: MapRegionTree[];
  links?: MapSiteLink[];
  admin?: boolean;
  clouds?: MapSiteCloud[];
  k8s?: MapSiteK8s[];
  rooms?: MapSiteRoom[];
  notInRack?: string[];
  notInRackN?: number;
  refused?: string;
}
export interface MapSiteBox {
  ref: string;
  name: string;
  kind: string;
  env?: string;
  health: string;
  notes?: string[];
  app?: string;
  team?: string;
  tier: string;
  vms?: number;
  sto?: number | null;
  cpu?: number | null;
  mem?: number | null;
  parts?: number;
  containers?: DemoContainer[];
}
export interface MapSiteCloud {
  id: string;
  name: string;
  provider: string;
  providerName: string;
  regions: string[];
  envs: string[];
  subnets: MapK8sSubnet[];
}
export interface MapSiteK8s {
  id: string;
  name: string;
  version: string;
  nodes: number;
  pods: number;
  on: string[];
  refs: string[];
  cni: string;
  full: boolean;
  needs: number;
}
export interface MapSiteLink {
  a: string;
  b: string;
  k: string;
}
export interface MapSiteRack {
  id: string;
  ref: string;
  name: string;
  u: number;
  used: number;
  devices: number;
  pct: number;
}
export interface MapSiteRoom {
  id: string;
  name: string;
  rows: MapSiteRow[];
}
export interface MapSiteRow {
  id: string;
  name: string;
  racks: MapSiteRack[];
}
export interface MapSiteSite {
  ref: string;
  id: string;
  kind: string;
  name: string;
  type: string;
  city: string;
  metro: string;
  provider: string;
  clusters: number;
  vms: number;
  notProtected: number;
  racks?: number;
  devices?: number;
  sto?: number | null;
  stoUsed?: number | null;
  health: string;
  path: ClustersVmsCluster[];
  alien?: boolean;
}
export interface MapSiteTier {
  id: string;
  name: string;
  boxes: MapSiteBox[];
}
export interface MapTalk {
  region: MapTalkRegion;
  by: string;
  zones: StateCluster2[];
  cells: MapTalkCell[];
  declared: MapTalkDeclared[];
  hours: number;
  admin: boolean;
}
export interface MapTalkCell {
  a: string;
  b: string;
  allowed: number;
  blocked: number;
  ports: string[];
}
export interface MapTalkDeclared {
  a: string;
  b: string;
  n: number;
}
export interface MapTalkRegion {
  ref: string;
  id: string;
  kind: string;
  name: string;
  countries: string[];
  owners: string;
  path: ClustersVmsCluster[];
}
export interface MapWorld {
  regions: MapWorldRegion[];
  lines: MapRegionLine[];
  virtual: boolean;
  admin: boolean;
  empty?: string;
}
export interface MapWorldRegion {
  ref: string;
  id: string;
  kind: string;
  name: string;
  countries: string[];
  owners: string;
  sites: MapWorldSite[];
  health: string;
  vms: number;
  alien?: boolean;
  clusters?: number;
  others?: number;
  some?: MapWorldSome[];
}
export interface MapWorldSite {
  ref: string;
  id: string;
  kind: string;
  name: string;
  type: string;
  city: string;
  metro: string;
  provider: string;
  clusters: number;
  vms: number;
  notProtected: number;
  racks?: number;
  devices?: number;
  sto?: number | null;
  stoUsed?: number | null;
  health: string;
  alien?: boolean;
}
export interface MapWorldSome {
  ref: string;
  name: string;
  kind: string;
  health: string;
  notes: string[];
}
export interface MeAdPassword {
  ends: string;
  last: string;
  again: string;
  rules: string[];
  policy: MeAdPasswordPolicy;
  dir: string;
}
export interface MeAdPasswordDone {
  state: CallsState;
  ends: string;
  closed: number;
}
export interface MeAdPasswordPolicy {
  len: number;
  history: number;
  complex: boolean;
  minAge: number;
  maxAge: number;
}
export interface Models {
  id: string;
  name: string;
  ver: number;
  ops: ModelsOps[];
}
export interface ModelsField {
  id: string;
  in: string;
  key: string;
  type: string;
  label: string;
}
export interface ModelsOps {
  id: string;
  path: string;
  title: string;
  fields: ModelsField[];
  method: string;
}
export interface Monitor {
  signins: MonitorSignin;
  syslog: MonitorSyslog;
  monitor: MonitorMonitor;
}
export interface MonitorBar {
  at: string;
  ok: number;
  no: number;
}
export interface MonitorDashboardJson {
  title: string;
  uid: string;
  tags: string[];
  timezone: string;
  editable: boolean;
  graphTooltip: number;
  schemaVersion: number;
  version: number;
  refresh: string;
  time: { from: string; to: string };
  description: string;
  templating: { list: MonitorDashboardJsonList[] };
  annotations: { list: any[] };
  links: any[];
  panels: MonitorDashboardJsonPanel[];
}
export interface MonitorDashboardJsonColor {
  mode: string;
}
export interface MonitorDashboardJsonCustom {
  drawStyle?: string;
  fillOpacity?: number;
  lineWidth?: number;
  stacking?: DemoStacking;
  align?: string;
  cellOptions?: DemoCellOption;
}
export interface MonitorDashboardJsonDefault {
  unit?: string;
  decimals?: number;
  color?: MonitorDashboardJsonColor;
  thresholds?: { mode: string; steps: DemoStep[] };
  custom?: MonitorDashboardJsonCustom;
  mappings?: { type: string; options: Record<string, DemoOption2> }[];
  min?: number;
  max?: number;
}
export interface MonitorDashboardJsonFooter {
  show: boolean;
  reducer: string[];
  fields: string;
}
export interface MonitorDashboardJsonGridPo {
  h: number;
  w: number;
  x: number;
  y: number;
}
export interface MonitorDashboardJsonLegend {
  displayMode: string;
  placement: string;
  showLegend: boolean;
}
export interface MonitorDashboardJsonList {
  name: string;
  label: string;
  type: string;
  query: string;
  current: Record<string, any>;
  hide: number;
  refresh: number;
  options: any[];
}
export interface MonitorDashboardJsonOption {
  reduceOptions?: MonitorDashboardJsonReduceOption;
  colorMode?: string;
  graphMode?: string;
  justifyMode?: string;
  textMode?: string;
  orientation?: string;
  legend?: MonitorDashboardJsonLegend;
  tooltip?: { mode: string; sort: string };
  showHeader?: boolean;
  cellHeight?: string;
  footer?: MonitorDashboardJsonFooter;
  sortBy?: { displayName: string; desc: boolean }[];
}
export interface MonitorDashboardJsonPanel {
  type: string;
  title: string;
  id: number;
  collapsed?: boolean;
  gridPos: MonitorDashboardJsonGridPo;
  panels?: any[];
  datasource?: { type: string; uid: string };
  description?: string;
  targets?: MonitorDashboardJsonTarget[];
  fieldConfig?: { defaults: MonitorDashboardJsonDefault; overrides: { matcher: DemoMatcher; properties: DemoProperty[] }[] };
  options?: MonitorDashboardJsonOption;
  interval?: string;
  transformations?: DemoMatcher[];
}
export interface MonitorDashboardJsonReduceOption {
  calcs: string[];
  fields: string;
  values: boolean;
}
export interface MonitorDashboardJsonTarget {
  refId: string;
  datasource: { type: string; uid: string };
  expr: string;
  instant?: boolean;
  legendFormat?: string;
  format?: string;
}
export interface MonitorMonitor {
  on: boolean;
  made: string;
  url: string;
}
export interface MonitorPeople {
  id: string;
  name: string;
  last: string;
  ip: string;
  way: string;
  code: string;
  refused: number;
  sessions: number;
}
export interface MonitorServers {
  servers: MonitorServersServer[];
  db: MonitorServersDb;
  jobs: MonitorServersJob;
  every: number;
}
export interface MonitorServersContainer {
  name: string;
  cpu: number;
  mem: number;
  rio: number;
  rmb: number;
  wio: number;
  wmb: number;
}
export interface MonitorServersDb {
  size: number;
  conns: number;
  reads: number;
  writes: number;
}
export interface MonitorServersDone {
  kind: string;
  what: string;
  n: number;
}
export interface MonitorServersFailed {
  kind: string;
  what: string;
  n: number;
  lost: number;
  last: MonitorServersLast;
}
export interface MonitorServersHour {
  at: string;
  db: number;
  cpu: number;
  mbs: number;
  mem: number;
  iops: number;
}
export interface MonitorServersJob {
  live: MonitorServersLive[];
  failed: MonitorServersFailed[];
  done: MonitorServersDone[];
}
export interface MonitorServersLast {
  title: string;
  detail: string;
  at: string;
  server: string;
  state: string;
}
export interface MonitorServersLive {
  kind: string;
  what: string;
  state: string;
  n: number;
}
export interface MonitorServersMem {
  used: number;
  total: number;
  available: number;
}
export interface MonitorServersSdb {
  rio: number;
  rmb: number;
  wio: number;
  wmb: number;
}
export interface MonitorServersServer {
  name: string;
  at: string;
  age: number;
  fresh: boolean;
  cpus: number;
  cpu: number;
  mem: MonitorServersMem;
  disks: { sdb: MonitorServersSdb; sda?: MonitorServersSdb };
  containers: MonitorServersContainer[];
  db: MonitorServersDb;
  hour: MonitorServersHour[];
}
export interface MonitorSignin {
  ok: number;
  refused: number;
  now: number;
  emergency: number;
  bars: MonitorBar[];
  people: MonitorPeople[];
  paused: any[];
}
export interface MonitorStatu {
  sent: number;
  waiting: number;
  dropped: number;
  up: boolean | null;
  problem: string;
  problemAt: string;
}
export interface MonitorSyslog {
  on: boolean;
  host: string;
  port: number;
  proto: string;
  fac: string;
  what: string;
  cc: boolean;
  cert: string;
  hasKey: boolean;
  status: MonitorStatu;
}
export interface MyClouds {
  mine: CloudsAccount[];
  shared: any[];
  company: MyCloudsCompany[];
  providers: CloudsProvider[];
  keys: MyCloudsKey[];
  teams: StateCluster2[];
}
export interface MyCloudsCompany {
  id: string;
  provider: string;
  name: string;
  ids: CloudsIds;
  regions: string[];
  envs: string[];
  team: string;
  seen: string;
  console: string;
  secrets: any[];
  place: string;
  placeName: string;
  purpose: string;
  state: string;
  at: string;
  changed: string;
  by: string;
  subnets: CloudsSubnet[];
  mine: boolean;
}
export interface MyCloudsKey {
  id: string;
  name: string;
  type: string;
}
export interface Names {
  cat: StateCat;
  type: StateType;
}
export interface OpsAsk {
  kind: string;
  time: string;
  sites?: StateRegion[];
  vms?: OpsAskVms[];
  tiers?: string[];
  flow?: boolean;
  every?: string[][];
}
export interface OpsAskPolicySeenFrom {
  t: string;
  sub?: string;
  lock?: boolean;
}
export interface OpsAskPolicySeenRule {
  k: string;
  from: OpsAskPolicySeenFrom;
  to: { t: string };
  what: string;
  day: number;
  on: boolean;
}
export interface OpsAskVms {
  ref: string;
  n: string;
  cl: string;
  clId: string;
  site: string;
  app: string;
  tier: string;
  gib: number;
  sec: string[];
  pp: any[];
}
export interface Person {
  id: string;
  name: string;
  dir: string;
}
export interface Pitr {
  ready: boolean;
  why: string;
  mode: string;
  on: boolean;
  state: PitrState;
  archived: PitrArchived;
  now: PitrCount;
  files: PitrFile[];
  words: PitrCount;
  cfg: PitrCfg;
  export: PitrExport;
  running: any;
  last: PitrLast | null;
}
export interface PitrArchived {
  at?: string;
  bad?: string;
}
export interface PitrBackup {
  label: string;
  type: string;
  start: string;
  stop: string;
  size: number;
  stored: number;
  db: number;
}
export interface PitrBackupDone {
  id: string;
  ready: boolean;
  why: string;
  mode: string;
  on: boolean;
  state: PitrBackupState;
  archived: PitrArchived;
  now: PitrCount;
  files: any[];
  words: PitrCount;
  cfg: PitrCfg;
  export: PitrExport;
  running: PitrBackupRunning;
  last: PitrLast;
}
export interface PitrBackupRunning {
  id: string;
  title: string;
  op: string;
}
export interface PitrBackupState {
  on: boolean;
  bucket: string;
  endpoint: string;
  at: string;
  state: string;
  stored: number;
  from: string;
  checked: KeysBackup;
  backups: PitrBackup[];
  copy: PitrCopy;
}
export interface PitrCfg {
  endpoint: string;
  bucket: string;
  region: string;
  access: string;
  at: string;
  by: string;
  hasSecret: boolean;
  export: boolean;
}
export interface PitrCopy {
  when: string;
  at?: string;
  counts: PitrCount;
}
export interface PitrCount {
  account: string | number;
  element: string | number;
  demand: string | number;
  audit: string | number;
}
export interface PitrExport {
  endpoint: string;
  region: string;
  access: string;
  bucket: string;
  hasSecret: boolean;
}
export interface PitrFile {
  name: string;
  size: number;
  at: string;
}
export interface PitrLast {
  id: string;
  op: string;
  title: string;
  state: string;
  error: string;
  ended: string;
}
export interface PitrState {
  on?: boolean;
  bucket?: string;
  endpoint?: string;
  at?: string;
  state?: string;
  stored?: number;
  from?: string;
  checked?: KeysBackup;
  backups?: PitrBackup[];
  copy?: PitrCopy;
  switched?: PitrSwitched;
}
export interface PitrSwitched {
  when: string;
  before: string;
  at: string;
}
export interface PlacesFromPrismDone {
  state: State;
  made: number;
  placed: number;
}
export interface Prefs {
  text?: StateText;
  projects?: string;
  cols?: Record<string, number[]>;
  adEnds?: string;
  notice?: { h: string; at: string };
}
export interface Project {
  id: string;
  title: string;
  why: string;
  owner: { u?: string; t?: string };
  ownerName: string;
  admin: string;
  adminName: string;
  start: string;
  due: string;
  status: string;
  objective: string;
  critical: boolean;
  firm: string;
  links: string[];
  past: string[];
  log: StateLog[];
  urls: StateUrl[];
  files: StateFile[];
  notes: Note[];
  older: number;
  canChange: boolean;
}
export interface ProjectAsk {
  id: string;
  who: string;
  whoName: string;
  title: string;
  why: string;
  objective: string;
  start: string;
  due: string;
  links: any[];
  urls: StateUrl2[];
  files: StateFile2[];
  status: string;
  by: string;
  byName: string;
  note: string;
  at: number;
}
export interface Public {
  app: string;
  version: string;
  maint: PublicMaint;
  readonly: StateHere | null;
  dirs: MyCloudsKey[];
  emergency: boolean;
  look: PublicLook;
  red?: { on: boolean; at: string }; // 2.6d
}
export interface PublicLook {
  side: string;
  welcome: string;
  notice: string;
  accept: boolean;
  pic: string;
  logo: string;
}
export interface PublicMaint {
  on: boolean;
  mode: string;
  msg: string;
  until: string;
}
export interface ReadOnly {
  alarms?: StateAlarm[];
  here?: StateHere;
  mine?: number;
  most?: number;
}
export interface ReadingsAddAllDone {
  state: State;
  reading: number;
  busy: any[];
}
export interface ReadonlyHere {
  readonly: boolean;
  name: string;
  primary: string;
  open: boolean;
  how: string;
  vault: StateVault;
  fp: string;
  asked: Record<string, any>;
  why: string;
  lockedSince: string;
  shares: any[];
  paused: number;
  lag: any;
  sharesMade: boolean;
}
export interface Replication {
  copies: any[];
  me: string;
  streaming: ReplicationStreaming;
  standby: ReplicationStandby;
  s3: ReplicationS3;
}
export interface ReplicationS3 {
  on: boolean;
  endpoint: string;
  bucket: string;
  prefix: string;
  region: string;
  access: string;
  every: number;
  at: string;
  keep: number;
  lastOk: string;
  lastKey: string;
  lastSize: number;
  lastErr: string;
  lastTry: string;
  hasSecret: boolean;
  hasPassword: boolean;
  next: string;
}
export interface ReplicationS3ExportDone {
  state: State;
  repl: Replication;
  key: string;
  size: number;
  deleted: number;
}
export interface ReplicationS3ListObject {
  key: string;
  size: number;
  at: string;
}
export interface ReplicationStandby {
  at?: string;
  ok?: boolean;
  to?: string;
  mode?: string;
  detail?: string;
}
export interface ReplicationStreaming {
  role: string;
  replicas: any[];
  error: string;
}
export interface RequestsIssueDone {
  state: State;
  missing: any[];
  cas: any[];
}
export interface ScansJob {
  running: boolean;
  done: number;
  total: number;
  found: number;
  task?: string;
  state?: string;
}
export interface Secret {
  id: string;
  name: string;
  type: string;
  pub: string;
  keyOf: string | null;
  added: string;
  user: string;
  expires: string;
}
export interface SecurityFindItem {
  ref: string;
  kind: string;
  name: string;
  detail: string;
}
export interface SecurityK8sChange {
  at: string;
  source: string;
  policy: string;
  what: string;
  level: string;
}
export interface SecurityK8sDone {
  ok: boolean;
  lines: string[];
  sources: SecurityK8sSource[];
  changes: SecurityK8sChange[];
  k8s: SecurityK8sK8s;
}
export interface SecurityK8sExtra {
  calico: number | boolean;
  cilium: number | boolean;
  anp: number | boolean;
}
export interface SecurityK8sFound {
  first: boolean;
  rules: number;
  agroups?: number;
  sgroups?: number;
  policies: number;
  workloads: number;
  bare?: string[];
  pods?: number;
  extras?: SecurityK8sExtra;
  namespaces?: number;
}
export interface SecurityK8sGone {
  sources: SecurityK8sSource[];
  changes: SecurityK8sChange[];
  k8s: SecurityK8sK8s;
}
export interface SecurityK8sK8s {
  yaml: string;
  cmd: string;
}
export interface SecurityK8sSource {
  id: string;
  kind: string;
  name: string;
  ref: string;
  url: string;
  account: string;
  version: string;
  at: string;
  took: number;
  calls: number;
  found: SecurityK8sFound;
  auto: boolean;
  error: string;
  user?: string;
}
export interface SecurityK8sTestDone {
  ok: boolean;
  user: string;
  problems: string[];
  lists: SecurityK8sTestList;
  found: SecurityK8sExtra;
  more: SecurityK8sTestMore;
}
export interface SecurityK8sTestList {
  namespaces: boolean;
  pods: boolean;
  services: boolean;
  networkpolicies: boolean;
}
export interface SecurityK8sTestMore {
  nodes: boolean;
  pvs: boolean;
  classes: boolean;
  node_metrics: boolean;
}
export interface SecurityMap {
  center?: SecurityMapCenter;
  in?: SecurityMapIn[];
  out?: SecurityMapOut[];
  moreIn?: number;
  moreOut?: number;
  full?: boolean;
  hours?: number;
  unusedDays?: number;
  missing?: boolean;
  start?: boolean;
  read?: boolean;
  noPolicy?: number;
  vms?: SecurityMapVms[];
  apps?: SecurityMapApp[];
  k8sNoPolicy?: number;
  k8s?: SecurityMapK8s[];
}
export interface SecurityMapAlso {
  kind: string;
  mode: string;
  pid: string;
  policy: string;
  rule: string;
  state: string;
}
export interface SecurityMapApp {
  ref: string;
  name: string;
  count: number;
}
export interface SecurityMapBox {
  ref?: string;
  name?: string;
  kind: string;
  on?: string;
  power?: string;
  app?: string;
  cats?: string[];
  owner?: string;
  project?: string;
  team?: string;
  health?: string;
  notes?: string[];
  os?: string[];
  env?: string;
  addrs?: string[];
  via?: string;
  note?: string;
  count?: number;
  vms?: string[];
  any?: boolean;
  items?: string[];
  locked?: boolean;
  k8s?: boolean;
  ns?: string;
  cluster?: string;
  pods?: number;
}
export interface SecurityMapBox2 {
  ref?: string;
  name?: string;
  kind: string;
  on?: string;
  power?: string;
  app?: string;
  cats?: string[];
  owner?: string;
  project?: string;
  team?: string;
  health?: string;
  notes?: string[];
  os?: any[];
  env?: string;
  addrs?: string[];
  via?: string;
  any?: boolean;
  locked?: boolean;
  k8s?: boolean;
  ns?: string;
  cluster?: string;
  pods?: number;
  items?: string[];
  who?: string[];
  tier?: string;
  count?: number;
  vms?: string[];
}
export interface SecurityMapCenter {
  ref: string;
  name: string;
  kind: string;
  on?: string;
  power?: string;
  app?: string;
  cats?: string[];
  owner?: string;
  project?: string;
  team?: string;
  health?: string;
  notes?: string[];
  os?: string[];
  env?: string;
  addrs?: string[];
  labels?: string[];
  cluster?: string;
  source?: string;
  sid?: string;
  read?: string;
  policies: SecurityMapPolicy[];
  noPolicy: boolean;
  outAll?: boolean;
  inAll?: boolean;
  count?: number;
  k8s?: boolean;
  vms?: string[];
  label?: string;
  vlan?: string;
  ns?: string;
  pods?: number;
}
export interface SecurityMapIn {
  box: SecurityMapBox;
  dir: string;
  policy: string;
  pid?: string;
  mode?: string;
  kind?: string;
  rule?: string;
  rid?: string;
  ports: string[];
  action?: string;
  from?: string;
  to?: string;
  state: string;
  seen: number;
  blocked: number;
  unused?: boolean;
  within?: boolean;
  else?: boolean;
  note?: string;
  also?: SecurityMapAlso[];
}
export interface SecurityMapK8s {
  ref: string;
  name: string;
  noPolicy: boolean;
  source: string;
  kind: string;
  ns: string;
}
export interface SecurityMapOut {
  box: SecurityMapBox2;
  dir: string;
  policy: string;
  pid?: string;
  mode?: string;
  kind?: string;
  rule?: string;
  rid?: string;
  ports: string[];
  action?: string;
  from?: string;
  to?: string;
  state: string;
  seen: number;
  blocked: number;
  unused?: boolean;
  else?: boolean;
  note?: string;
  also?: SecurityMapAlso[];
}
export interface SecurityMapPolicy {
  id: string;
  name: string;
  mode: string;
  rules: number;
  touch: number;
}
export interface SecurityMapVms {
  ref: string;
  name: string;
  noPolicy: boolean;
  source: string;
}
export interface SecurityPolicies {
  id: string;
  name: string;
  kind: string;
  mode: string;
  secures: string[];
  source: string;
  read: string;
  rules: SecurityPoliciesRule[];
  all: number;
  own: boolean;
  hits: boolean;
  catchAll: boolean;
  vms: number;
}
export interface SecurityPoliciesFrom {
  text: string;
  k: string;
  items: string[];
  locked: boolean;
  ref: string;
}
export interface SecurityPoliciesRule {
  id: string;
  n: number;
  dir: string;
  kind: string;
  from: SecurityPoliciesFrom[];
  to: SecurityPoliciesFrom[];
  ports: string[];
  action: string;
  svc: any[];
  seen: number | null;
  level: string;
}
export interface SecurityProtections {
  policies: SecurityProtectionsPolicy[];
  needs: SecurityProtectionsNeed[];
  full: boolean;
  sources: SecurityProtectionsSource[];
}
export interface SecurityProtectionsNeed {
  key: string;
  level: string;
  title: string;
  text: string;
  refs?: { ref: string; name: string }[];
  pid?: string;
}
export interface SecurityProtectionsPolicy {
  id: string;
  name: string;
  kind: string;
  mode: string;
  secures: string[];
  rules: number;
  vms: number;
  source: string;
  sid: string;
  changed: string;
  first: string;
  days: number;
  hits: boolean;
  catchAll: boolean;
}
export interface SecurityProtectionsSource {
  id: string;
  name: string;
  at: string;
}
export interface Server {
  id: string;
  f: string;
  ip: string;
  env: string;
  cats: string[];
}
export interface State {
  me: StateMe;
  mv: MaintView;
  code: StateCode;
  rules: StateRule;
  role: string;
  app: string;
  envNames: string[];
  maint: MaintMode;
  ro: ReadOnly | null;
  servers: Server[];
  accounts: Account[];
  secrets: Secret[];
  certs: Cert[];
  reqs: CertAsk[];
  elements: Comp[];
  names: Names;
  tree: StateTree;
  subnets: Subnet[];
  vlans: StateVlan[];
  vpcFlows: StateVpcFlow | null;
  dirs: Dir[];
  groupNames: Record<string, string>;
  map: Record<string, string>;
  people: string[];
  models: ApiModel[];
  apiEnvs: ApiEnv[];
  forms: ApiForm[];
  teams: Team[];
  myTeams: string[];
  asks: Ask[];
  projects: Project[];
  preqs: ProjectAsk[];
  dreqs: DeployAsk[];
  manager: boolean;
  prefs: Prefs;
  textDef: StateText;
  persons: Person[];
  book: Booking;
  dem: Demands;
  adpw: AdPw;
  scanFamilies: StateScanFamily[];
  portNames: Record<string, string>;
  calls: ApiCall[];
  biz: boolean;
  bgChanged: number;
  opsN: number;
  drN: number;
  web?: StateWeb;
  emergency?: StateEmergency;
  db?: StateDb;
  prevDb?: any;
  totals?: Record<string, number>;
  look?: Look;
  vpc?: VpcState;
  lic?: StateLic;
  autoscan?: StateAutoscan;
  copies?: StateCopy[];
  firstStart?: boolean;
  places?: StatePlace;
  menus: MenusView; // 2.6d
  red: RedView; // 2.6d
  icons: Record<string, string>; // 2.6j: the application icons there are, {key: hash}
}
// 2.6d: the menus by group
export type MenuLevel = 'hidden' | 'sees' | 'manages';
export interface MenuDef {
  key: string;
  label: string;
  manage: boolean;
  later: string;
  note: string;
}
export interface MenuGroup {
  key: string;
  name: string;
  dir: string;
  right: string;
  line: Record<string, MenuLevel>;
  saved: boolean;
}
export interface MenuAsk {
  id: string;
  who: string;
  name: string;
  menu: string;
  why: string;
  at: string;
  open: boolean;
  groups: string[];
}
export interface MenusView {
  mine: Record<string, MenuLevel>;
  keys: string[];
  labels: Record<string, string>;
  groups?: MenuGroup[];
  admins?: string[];
  menus?: MenuDef[];
  asks?: MenuAsk[];
  asked?: { menu: string; at: string; open: boolean; said: string }[];
}
// 2.6d: the red button
export interface RedTeam {
  dir: string;
  name: string;
  locals: string[];
  by: string;
  at: string;
  seen: string[];
}
export interface RedView {
  on: boolean;
  menu: string;
  at: string;
  member: boolean;
  needCode: boolean;
  by?: string;
  why?: string;
  ask?: { by: string; name: string; at: string } | null;
  out?: number;
  stopped?: string[];
  refused?: number;
  last?: { closed: string; by: string; menu: string; opened: string; who: string[] } | null;
  team?: RedTeam;
}
export interface StateAccess {
  host?: string;
  kind: string;
  port?: number | null;
  extra?: string;
  label: string;
  user?: string;
  url?: string;
}
export interface StateAdmin {
  managers: boolean;
  forms: StateForm[];
}
export interface StateAlarm {
  server: string;
  key: string;
  text: string;
  kind: string;
  button: string;
}
export interface StateAliase {
  cl: string;
  name: string;
  clname: string;
}
export interface StateAnswer {
  f: string;
  label: string;
  kind: string;
  show: string;
  v: string | number | boolean | StateV[];
  cols?: StateCol2[];
}
export interface StateApproval {
  free?: string[]; // 2.7a: the teams that copy it without asking
  by: string;
  max: number;
}
export interface StateAsk {
  n?: number;
  ip?: string;
  st?: boolean;
  env?: string;
  sites?: StateSite2[];
  given?: StateGiven2;
  prism?: StatePrism[];
  op?: string;
}
export interface StateAuto {
  on?: boolean;
  done?: boolean;
  when?: string;
  steps?: StateStep2[];
}
export interface StateAutoscan {
  on: boolean;
  every: number;
  at: string;
  which: string;
  ids: string[];
  report: boolean;
  last: string;
  next: string;
}
export interface StateBgp {
  asn?: string;
  gws?: StateGws[];
  peers?: StatePeer[];
}
export interface StateCat {
  items: string[];
  map: Record<string, string>;
  mains: string[];
  icons: Record<string, string>;
}
export interface StateCfg {
  fvm: string;
  fc: string;
  fcAcc: string;
  img: string;
  reg: boolean;
}
export interface StateCfg2 {
  warn: number;
  banner: boolean;
  expired: boolean;
  mine: boolean;
  reset: boolean;
  rot: boolean;
  approve: boolean;
  time: string;
  team: string;
  teamName: string;
}
export interface StateCheck {
  ok: boolean;
  text: string;
}
export interface StateCluster {}
export interface StateCluster2 {
  id: string;
  name: string;
}
export interface StateCode {
  rule: string;
  on: boolean;
  left: number;
  must: boolean;
  here: boolean;
}
export interface StateCol {
  id: string;
  max: number | null;
  min: number | null;
  kind: string;
  opts: string[];
  label: string;
}
export interface StateCol2 {
  id: string;
  label: string;
}
export interface StateConfig {
  enc?: string;
  servers?: string[];
  ca?: string;
  attr?: string;
  base?: string;
  user?: string;
  issuer?: string;
  client_id?: string;
}
export interface StateContact {
  name: string;
  company: string;
  email: string;
  phone: string;
}
export interface StateCopy {
  name: string;
  v: string;
  seen: string;
  since: string;
  alive: boolean;
  me: boolean;
  vault: string;
  waits: boolean;
}
export interface StateDb {
  kind: string;
  host: string;
  port: string;
  name: string;
}
export interface StateDef {
  id: string;
  name: string;
  where: string;
  model: string;
  n: number;
  rf: number;
  aos: string;
  ahv: string;
  vip: string;
  dsip: string;
  nodes: StateNode[];
  vlan: string;
  subnet: string;
  st: string;
  booking: string;
  kept: boolean;
  meth?: string;
  serial?: string;
  subnetId?: string;
  host0?: string;
  cvm0?: string;
  ipmi0?: string;
  aosFile?: string;
  ahvFile?: string;
  ipmiUser?: string;
  ipmiMode?: string;
  ipmiAcc?: string;
  ipmiPer?: string[];
  ipmiRotate?: boolean;
  adm?: string;
  admAcc?: string;
  pc?: string;
  dns?: string[];
  ntp?: string[];
  domain?: string;
  pins?: number;
}
export interface StateDep {
  id?: string;
  k: string;
  ids?: string[];
  need?: number;
}
export interface StateDep2 {
  made: boolean;
  ended: string;
  run: StateRun;
  running: boolean;
  nodes: string[];
}
export interface StateDeploy {
  defs: StateDef[];
  meth: StateMeth;
  cfg?: StateCfg;
}
export interface StateDir {
  id: string;
  name: string;
  base: string;
  acc: string;
  ous: string[];
}
export interface StateEmergency {
  on: boolean;
  changed: string;
}
export interface StateExt {
  name: string;
  cidr: string;
  vlan: string;
  nat: boolean;
}
export interface StateExternal {
  id: string;
  name: string;
  cidr: string;
  vlan: string;
  nat: boolean;
}
export interface StateField {
  id: string;
  mode: string;
  label: string;
  value: string;
}
export interface StateField2 {
  id: string;
  of?: string;
  new?: boolean;
  req: boolean;
  src?: string;
  data?: string;
  help: string;
  kind: string;
  label: string;
  opts?: string[];
  max?: number | null;
  min?: number | null;
  when?: StateWhen;
  cols?: StateCol[];
  rows?: number;
  pattern?: string;
}
export interface StateFile {
  id: string;
  name: string;
  size: number;
  byName: string;
  at: number;
}
export interface StateFile2 {
  id: string;
  name: string;
  size: number;
}
export interface StateFile3 {
  name: string;
  size: number;
}
export interface StateFip {
  ext: string;
  int: string;
  vm: string;
}
export interface StateFirst {
  welcome: string;
  notice: string;
}
export interface StateFolder {
  id: string;
  name: string;
  parent: string;
  types: string[];
}
export interface StateForm {
  id: string;
  name: string;
  cat: string;
  descr: string;
  icon: string;
  fields: StateField2[];
  who: StateWho;
  approve: boolean;
  team: string;
  time: string;
  auto: StateAuto;
  on: boolean;
  published: boolean;
  changedSince: boolean;
  offers: StateOffer[];
  n: number;
  changed: number;
}
export interface StateFree {
  room: number;
  st: boolean;
  envs: string[];
  reach: string[];
}
export interface StateGiven {
  num?: string;
  to?: string;
  at?: string;
  by?: string;
}
export interface StateGiven2 {
  gw: string;
  cidr: string;
  name: string;
  vlan: string;
  byHand: boolean;
  subnet: string;
  dns?: string[];
  pool?: string[] | null;
  domain?: string;
}
export interface StateGws {
  name: string;
  ip: string;
}
export interface StateHere {
  readonly: boolean;
  name: string;
  primary: string;
  open: boolean;
  how: string;
  vault: StateVault;
  fp: string;
  asked: Record<string, any>;
  why: string;
  lockedSince: string;
  shares: StateShare[];
  paused: number;
}
export interface StateKind {
  dedicated: string;
  vpn: string;
  satellite: string;
  mpls: string;
  sdwan: string;
  fiber: string;
}
export interface StateLic {
  products: StateProduct[];
  list: StateList2[];
  vcenters: StateVcenter[];
}
export interface StateLink {
  id: string;
  a: string;
  b: string;
  kind: string;
  provider: string;
  bw: number;
  lat: number | null;
  use: any;
  pair: string;
  aDev: string;
  bDev: string;
  note: string;
}
export interface StateList {
  name: string;
  plat: string;
  mode: string;
  ext: StateExt | null;
  subnets: StateSubnet[];
  fips: StateFip[];
  bgp: StateBgp;
}
export interface StateList2 {
  id: string;
  prod: string;
  tail: string;
  hasSerial: boolean;
  file: StateFile3 | null;
  qty: string;
  end: string;
  vc: string;
  pc: string;
  comps: string[];
  contact: StateContact;
  note: string;
}
export interface StateLog {
  at: number;
  text: string;
}
export interface StateMap {
  m: string;
  v: string;
}
export interface StateMe {
  id: string;
  name: string;
  emergency: boolean;
  local: boolean;
}
export interface StateMeta {
  owners?: string;
  countries?: string[];
  city?: string;
  type?: string;
  metro?: string;
  provider?: string;
  u?: number;
}
export interface StateMeth {
  fnd: string;
  fc: string;
  ztf: string;
}
export interface StateNdb {
  ndb: string;
  name: string;
  cluster: string;
  how: string;
  pools: string[][];
  gw: string;
}
export interface StateNet {
  use?: string;
  bond?: string;
  mode: string;
  name: string;
  nics: StateNic[];
  stop?: boolean;
}
export interface StateNic {
  sw: string;
  nic: string;
  port: string;
}
export interface StateNode {
  pos: string;
  name: string;
  host: string;
  cvm: string;
  ipmi: string;
}
export interface StateOffer {
  id: string;
  f: string;
  v: string;
  num: number;
}
export interface StateOpsAsk {
  kind: string;
  name: string;
  cat: string;
  descr: string;
  icon: string;
  time: string;
}
export interface StatePeer {
  name: string;
  ip: string;
  asn: string;
}
export interface StatePlace {
  places: StatePlace2[];
  links: StateLink[];
  kinds: StateKind;
  siteTypes: StateSiteType;
}
export interface StatePlace2 {
  id: string;
  kind: string;
  name: string;
  parent: string;
  meta: StateMeta;
  sort: number;
}
export interface StatePrism {
  at: string;
  cl: string;
  pc: string;
  ext: string;
  name: string;
  state: string;
  detail: string;
  region: string;
}
export interface StateProduct {
  id: string;
  name: string;
  vendor: string;
  rule: string;
  cat: string;
  type: string;
  keep: string;
  unit: string;
}
export interface StateRange {
  to: string;
  from: string;
  role: string;
}
export interface StateRange2 {
  el: string;
  id?: string;
  to: string;
  from: string;
  note?: string;
  type: string;
}
export interface StateRegion {
  name: string;
  clusters: StateCluster[];
}
export interface StateResult {
  ip: string;
  name: string;
  ping: boolean;
  ports: number[];
}
export interface StateRule {
  mfa: string;
  idle: number;
  pause: number;
}
export interface StateRun {
  what?: string;
  state?: string;
  end?: string;
  text?: string;
}
export interface StateRun2 {
  state: string;
  at: string;
  t: number;
  by: string;
  steps: StateStep[];
  dry: boolean;
  task: string;
  end?: string;
  error?: string;
  typed?: string;
}
export interface StateScan {
  at: string;
  by?: string;
  ping?: boolean;
  secs?: number;
  ports?: number[];
  total?: number;
  noPing?: boolean;
  results: StateResult[];
}
export interface StateScanFamily {
  name: string;
  ports: number[];
}
export interface StateShare {
  n: number;
  name: string;
  at: string;
}
export interface StateSite {
  region: string;
  cls: string[];
  names: string[];
}
export interface StateSite2 {
  cls: string[];
  region: string;
}
export interface StateSiteType {
  dc: string;
  cloud: string;
  edge: string;
  office: string;
}
export interface StateStep {
  name: string;
  how?: string;
  req?: string;
  status?: number;
  ok: boolean;
  result: string;
  answer?: string;
  kept?: { task?: string; entity?: string };
  dry?: string;
}
export interface StateStep2 {
  id: string;
  name: string;
  how: string;
  base: string;
  auth: string;
  acc: string;
  env: string;
  login: string;
  method?: string;
  path?: string;
  headers?: { k: string; v: string }[];
  body?: string;
  dry: string;
  ok: string;
  keep: { name: string; path: string }[];
  model?: string;
  op?: string;
  map?: Record<string, StateMap>;
}
export interface StateStretch {
  on: boolean;
  how?: string;
  howText?: string;
  sites?: StateSite[];
}
export interface StateSubnet {
  name: string;
  cidr: string;
  gw: string;
}
export interface StateSubnet2 {
  gw: string;
  cidr: string;
  name: string;
  stretch: boolean;
}
export interface StateSubnetAsk {
  on: boolean;
  approve: boolean;
  team: string;
  teamName: string;
  time: string;
  regions: StateRegion[];
  envs: string[];
  free: StateFree[];
  grow: number;
  prismAcc?: string;
  dns?: string[];
  domain?: string;
}
export interface StateText {
  font?: string;
  size?: number;
}
export interface StateTree {
  folders: StateFolder[];
  saved: boolean;
  usual: StateFolder[];
  views: Record<string, string>;
}
export interface StateType {
  items: string[];
  map: Record<string, string>;
  mains: string[];
  icons: Record<string, string>;
  views?: Record<string, string>;
}
export interface StateUnder {
  tep: string;
  mtu: string;
  hosts: string;
  asn: string;
  torA: string;
  torB: string;
  excl: string;
}
export interface StateUrl {
  id: string;
  name: string;
  url: string;
}
export interface StateUrl2 {
  name: string;
  url: string;
}
export interface StateV {
  to?: string;
  port?: number;
  proto?: string;
  vm?: string;
  tier?: string;
  cl?: string;
  from?: string;
  what?: string;
  day?: string;
}
export interface StateVault {
  open: boolean;
  until: string;
  left: number;
  closed: string;
}
export interface StateVcenter {
  id: string;
  name: string;
  clusters: (string | StateCluster2)[];
}
export interface StateVlan {
  vlan: string;
  names: StateAliase[];
}
export interface StateVpcFlow {
  users: boolean;
  list: StateList[];
  tep: string;
}
export interface StateWeb {
  mode: string;
  http: string;
  https: string;
  cert: string;
  selfExp: string;
  host: string;
  behind: boolean;
  envHttp: string;
  envHttps: string;
  platform: string;
}
export interface StateWhen {
  f: string;
  v: string;
  op: string;
}
export interface StateWho {
  mode: string;
  teams: string[];
}
export interface Storage {
  admin: boolean;
  containers: StorageContainer[];
  clusters: StorageCluster[];
  arrays: StorageArray[];
  warn: number;
  alert: number;
}
export interface StorageArray {
  ref: string;
  name: string;
  kind: string;
  site: string;
  env: string;
  ips: string[];
  team: string;
}
export interface StorageCluster {
  id: string;
  name: string;
  kind: string;
  site: string;
  pc: string;
  over: { name: string; kind: string }[];
  sto: number | null;
  used: number | null;
  free: any;
  logical: any;
  pct: number | null;
  level: string;
  vgn: number;
  vms: number;
  at: string;
}
export interface StorageContainer {
  cl: string;
  cluster: string;
  site: string;
  pc: string;
  name: string;
  vms: number;
  type: string;
  disks: StorageDisk[];
  mine: number;
  max?: number;
  used?: number;
  pct?: number;
  level?: string;
  rf?: number | null;
  comp?: boolean | null;
  dedup?: string | null;
  ec?: string | null;
  shared?: boolean | null;
  nas?: string;
}
export interface StorageDisk {
  vm: string;
  disk: string;
  size: number;
  id: string;
  p: string;
  os: string;
}
export interface StorageVms {
  cluster: string;
  name: string;
  vms: StorageVmsVms[];
  at: string;
}
export interface StorageVmsVms {
  ref: string;
  n: string;
  p: string;
  os: string;
  disks: { disk: string; size: number }[];
  size: number;
}
export interface Subnet {
  free: boolean;
  freeAt: string;
  room: number;
  stretch: StateStretch;
  given: StateGiven;
  checks: StateCheck[];
  ndb: StateNdb[];
  id: string;
  name: string;
  cidr: string;
  gw: string;
  vlan: string;
  cloud: string;
  who: string;
  groups: string[];
  user: string;
  right: string;
  my: string;
  envs: string[];
  els: string[];
  ranges: StateRange2[];
  ips: Ip[];
  scan: StateScan | null;
  aliases: StateAliase[];
}
export interface SubnetRequestsDone {
  state: CallsState;
  id: string;
  num: string;
  fit: number;
}
export interface SubnetsImportDone {
  state: State;
  added: number;
  updated: number;
  scans: number;
}
export interface Tasks {
  running: TasksRunning[];
  recent: TasksRunning[];
  at: string;
}
export interface TasksRunning {
  id: string;
  kind: string;
  what: string;
  ref: string;
  title: string;
  server: string;
  state: string;
  step: number;
  steps: number;
  stepName: string;
  done: number;
  total: number;
  pct: number | null;
  left: number | null;
  late: number | null;
  by: string;
  detail: string;
  started: string;
  ended: string;
  stop: boolean;
  canStop: boolean;
}
export interface Team {
  id: string;
  name: string;
  groups: string[];
}
export interface Traffic {
  hours: number;
  on: boolean;
  groups: TrafficGroup[];
  flows: TrafficFlow[];
}
export interface TrafficFlow {
  f: string;
  t: string;
  p: string[];
  n: number;
  act: string[];
  pol: string[];
}
export interface TrafficGroup {
  id: string;
  name: string;
  kind: string;
  n: number;
  el?: string;
  vm?: string;
  vms?: TrafficVms[];
  cls?: string[];
  pcs?: string[];
  what?: string;
}
export interface TrafficNic {
  nic: string;
  sub: string;
  vlan: string;
}
export interface TrafficVms {
  n: string;
  cl: string;
  clName: string;
  id: string;
  disks: number;
  cap: number;
  nics: TrafficNic[];
  prot: boolean;
}
export interface Updates {
  version: string;
  ready: boolean;
  signers: string[];
  history: any[];
  gone: any[];
  last: any;
  server: string;
  servers: Record<string, UpdatesServer>;
  others: number;
  waits: any;
}
export interface Updates2 {
  id: string;
  state: string;
  server?: string;
  lines?: any[];
  checks?: any[];
  version?: string;
}
export interface UpdatesServer {
  at: string;
  ha: any;
  app: string | null;
  vip: any;
  ready: boolean;
  secrets: any;
  signers: string[];
  updater: string;
  profiles: string[];
}
export interface VcenterPortgroupsRow {
  name: string;
  kind: string;
  sw: string;
  vc: string;
  how: string;
  vlan: number | null;
  hosts: number;
  subnets: CloudsFree[];
  missing: boolean;
}
export interface VcenterPortgroupsVcenter {
  id: string;
  name: string;
  at: string;
  wsErr: string;
}
export interface VmsFindVms {
  cl: string;
  clName: string;
  id: string;
  n: string;
  ips: string[];
  p: string;
}
export interface Vpc {
  id: string;
  name: string;
  plat: string;
  mode: string;
  ext: string;
  t0: string;
  bgp: StateBgp;
  subnets: StateSubnet2[];
  fips: StateFip[];
}
export interface VpcState {
  externals: StateExternal[];
  list: Vpc[];
  under: StateUnder;
}
export interface VpcsPrism {
  rows: VpcsPrismRow[];
  fips: VpcsPrismFip[];
  read: VpcsPrismRead[];
  nsx: boolean;
}
export interface VpcsPrismAddDone {
  state: State;
  added: string[];
  fips: string[];
  refused: string[];
}
export interface VpcsPrismFip {
  key: string;
  vpc: string;
  vm: string;
  ext: string;
  int: string;
  pc: string;
  old: boolean;
  what: string;
}
export interface VpcsPrismRead {
  pc: string;
  at: string;
  src: string;
}
export interface VpcsPrismRow {
  key: string;
  vpc: string;
  name: string;
  cidr: string;
  gw: string;
  mode: string;
  ext: string;
  pc: string;
  what: string;
  warn: string;
  bad: string;
  plat: string;
  t0: string;
  extCidr: string;
  bgp: StateBgp;
}

export interface Answers {
  // 2.6j: the DevOps tools and the icons
  'GET /api/addns': AdDnsAnswer;
  'POST /api/addns/look': AdDnsLook;
  'POST /api/addns/changes': AdDnsChange;
  'GET /api/addns/changes/{}': AdDnsChange;
  'POST /api/addns/changes/{}/{}': AdDnsChange;
  'POST /api/addns/{}/read': AdDnsAnswer;
  'PUT /api/addns/{}': { ok: boolean };
  'POST /api/addns/{}/check': AdDnsCheck;
  'GET /api/addns/{}/network': AdDnsFill;
  'POST /api/addns/{}/network': { nets: number; ips: number };
  'GET /api/live': LiveNow; // 2.7c
  'GET /api/live/clusters': LiveClusters;
  'GET /api/live/cluster': LiveOne;
  'GET /api/live/vms': LiveVms;
  'GET /api/live/vm': LiveVmOne;
  'POST /api/live/vm/now': LiveVmNow;
  'GET /api/live/backups': LiveBackups;
  'GET /api/live/history': LivePast;
  'POST /api/live/alerts/{}/seen': LiveAlert;
  'GET /api/admin/live': LiveSettings;
  'PUT /api/admin/live': LiveSettings;
  'PUT /api/admin/live/own/{}': { ok: boolean };
  'POST /api/admin/live/read': LiveSettings;
  'POST /api/admin/live/hycu': LiveSettings;
  'DELETE /api/admin/live/hycu/{}': LiveSettings;
  'GET /api/kubernetes': KubeList; // 2.7a
  'GET /api/kubernetes/one': KubeOne;
  'POST /api/kubernetes/read': { ok: boolean; bad: string[] };
  'POST /api/kubernetes/add': { ok: boolean; id: string };
  'GET /api/kubernetes/choices': KubeChoices; // 2.7b
  'POST /api/kubernetes/look': KubeLook;
  'GET /api/kubernetes/changes': { rows: KubeChange[] };
  'POST /api/kubernetes/changes': { ok: boolean; id: string };
  'GET /api/kubernetes/changes/{}': KubeChangeOne;
  'POST /api/kubernetes/changes/{}/{}': { ok: boolean };
  'GET /api/admin/kubernetes': KubeAdminView;
  'PUT /api/admin/kubernetes': { ok: boolean };
  'PUT /api/admin/kubernetes/{}/writer': { ok: boolean; user: string };
  'POST /api/admin/kubernetes/server': { ok: boolean };
  'GET /api/admin/nkp-machines': BoxView; // 2.7d
  'POST /api/library/nutanix/look': { name: string; plain: string; until: string; product: string; version: string; kind: string; platform: string; have: boolean; label: string; disk: string };
  'POST /api/library/nutanix': { ok: boolean; task: string };
  'GET /api/library/inbox': { rows: { name: string; size: number; why: string; product?: string; version?: string; kind?: string; platform?: string; patch?: string }[]; folder: string; host: string };
  'POST /api/library/inbox': { ok: boolean; task: string };
  'POST /api/library/prism': { ok: boolean; tasks: string[]; skipped: { file: string; pc: string; why: string }[] };
  'POST /api/library/prism/category': { ok: boolean; was: boolean };
  'GET /api/kubernetes/found': KubeFound;
  'GET /api/apps/objects/buckets': import('../nasviews').ObjectsView;
  'GET /api/admin/kubernetes/usual': KubeUsual;
  'PUT /api/admin/kubernetes/usual': { ok: boolean };
  'POST /api/admin/nkp-machines/key': { type: string; fp: string };
  'POST /api/admin/nkp-machines/look': BoxLook;
  'POST /api/admin/nkp-machines': { ok: boolean; id: string };
  'PUT /api/admin/nkp-machines/{}': { ok: boolean };
  'POST /api/admin/nkp-machines/{}/{}': { ok: boolean };
  'GET /api/library/images': Images;
  'POST /api/library/images/check': ImgCheck;
  'POST /api/library/images/load': { ok: boolean; task: string };
  'POST /api/library/images/stop': { ok: boolean };
  'POST /api/library/images/copy': { ok: boolean; image: string };
  'POST /api/library/images/delete': { ok: boolean };
  'POST /api/library/images/account': { user: string; value: string };
  'GET /api/admin/library/registry': RegAdmin;
  'POST /api/admin/library/registry/test': { ok: boolean; why: string };
  'PUT /api/admin/library/registry/hub': { ok: boolean; why: string };
  'PUT /api/admin/library/registry/rbac': { ok: boolean };
  'PUT /api/admin/library/registry/other': { ok: boolean; id: string };
  'POST /api/admin/library/registry/password': { ok: boolean; value: string };
  'GET /api/devops': DevTools;
  'POST /api/devops': DevOne;
  'GET /api/devops/{}': DevOne;
  'PUT /api/devops/{}': DevOne;
  'DELETE /api/devops/{}': { ok: boolean };
  'POST /api/devops/{}/read': DevOne;
  'PUT /api/devops-every': { ok: boolean };
  'GET /api/devops-groups': { groups: { n: string; ou: string }[]; all: boolean; why?: string };
  'GET /api/icons': { icons: DevIcon[]; side: number };
  'POST /api/icon/{}': { hash: string };
  'DELETE /api/icon/{}': { ok: boolean };
  // 2.6g: the Software library
  'GET /api/library': Lib;
  'POST /api/library/guess': { product: string; version: string; kind: string; platform: string; patch: string };
  'POST /api/library/files': { id: string; have: number[]; part: number; parts: number };
  'POST /api/library/files/{}/parts/{}': { ok: boolean; have: number };
  'POST /api/library/files/{}/done': { ok: boolean; task: string };
  'POST /api/library/files/{}/link': { url: string; until: string; curl: string; cloudinit: string };
  'POST /api/library/files/{}/retire': { ok: boolean };
  'POST /api/library/files/{}/delete': { ok: boolean; asked?: boolean; deleted?: boolean };
  'POST /api/library/files/{}/prism': { ok: boolean; task: string };
  'POST /api/library/address': { what: string; url: string; sums: string; proxy: string };
  'GET /api/library/versions/{}': LibVersions;
  'POST /api/library/fetch': { ok: boolean; task: string };
  'GET /api/library/prisms': { prisms: { id: string; name: string }[] };
  'GET /api/library/prisms/{}': { clusters: { id: string; name: string }[]; images: { id: string; name: string; iso: boolean; size: number; sha: string }[] };
  'POST /api/library/copy': { ok: boolean; task: string };
  'GET /api/library/sets/{}/{}': LibKit;
  'POST /api/library/hostkey': { type: string; fp: string };
  'POST /api/library/check': LibCheck;
  'POST /api/library/builds': { ok: boolean; id: string };
  'GET /api/library/builds/{}': LibBuildOne;
  'POST /api/library/builds/{}/{}': { ok: boolean };
  'GET /api/library/builds/{}/files/{}': { blob: Blob; name: string };
  'GET /api/admin/library': LibRules;
  'PUT /api/admin/library': { ok: boolean };
  'GET /api/admin/library/groups': { groups: { n: string; ou: string }[]; all: boolean; why?: string };
  'GET /api/state': State;
  'POST /api/accounts': AccountsDone;
  'DELETE /api/accounts/{}': AccountsGone;
  'PUT /api/accounts/{}': AccountsGone;
  'POST /api/accounts/{}/add': AccountsGone;
  'POST /api/accounts/{}/remove': AccountsGone;
  'POST /api/accounts/{}/key': AccountsKeyDone;
  'POST /api/accounts/{}/reveal': AccountsRevealDone;
  'DELETE /api/accounts/{}/servers/{}': AccountsGone;
  'GET /api/addons': Addons;
  'GET /api/addons/jobs/{}': AddonsJobs;
  'POST /api/addons/{}': AddonsDone;
  'PUT /api/adpw': AccountsGone;
  'POST /api/adpw/{}/check': AdpwCheckDone;
  'POST /api/asks': AccountsGone;
  'POST /api/asks/{}/approve': AccountsGone;
  'POST /api/asks/{}/cancel': AccountsGone;
  'POST /api/asks/{}/close': AccountsGone;
  'POST /api/asks/{}/refuse': AccountsGone;
  'GET /api/audit': { rows: AuditRow[]; more: boolean };
  'PUT /api/autoscan': AccountsGone;
  'GET /api/backups': Backups;
  'PUT /api/booking-settings': AccountsGone;
  'POST /api/bookings': BookingsDone;
  'POST /api/bookings/{}/approve': AccountsGone;
  'POST /api/bookings/{}/cancel': AccountsGone;
  'POST /api/bookings/{}/deploy': AccountsGone;
  'POST /api/bookings/{}/deploy/check': { lines: BookingsDeployCheckLine[] };
  'POST /api/bookings/{}/deploy/continue': AccountsGone;
  'POST /api/bookings/{}/end': AccountsGone;
  'POST /api/bookings/{}/finish': AccountsGone;
  'POST /api/bookings/{}/refuse': AccountsGone;
  'GET /api/bookings/{}/run': BookingsRun;
  'GET /api/break-glass': BreakGlass;
  'GET /api/business': Business;
  'POST /api/business/requests': { id: string; business: Business };
  'POST /api/calls': CallsDone;
  'POST /api/certificates/inspect': CertificatesInspectDone;
  'POST /api/certificates/trust': { state: State; names: string[] };
  'GET /api/certificates/names': { names: { address: string; name: string }[] };
  'POST /api/certificates/names': { state: State; address: string; name: string };
  'DELETE /api/certificates/names/{}': { state: State };
  'POST /api/certs': { state: State; names: string[] };
  'DELETE /api/certs/{}': AccountsGone;
  'PUT /api/certs/{}/file': AccountsGone;
  'GET /api/certs/{}/files/{}': AccountsKeyDone;
  'GET /api/clouds': Clouds;
  'POST /api/clouds/accounts': Clouds;
  'DELETE /api/clouds/accounts/{}': Clouds;
  'PUT /api/clouds/accounts/{}': Clouds;
  'POST /api/clouds/accounts/{}/approve': Clouds;
  'POST /api/clouds/accounts/{}/refuse': Clouds;
  'PUT /api/clouds/accounts/{}/subnets': Clouds;
  'PUT /api/clouds/providers': Clouds;
  'POST /api/cluster-defs': AccountsDone;
  'DELETE /api/cluster-defs/{}': AccountsGone;
  'PUT /api/cluster-defs/{}': AccountsGone;
  'POST /api/clusters': ClustersDone;
  'PUT /api/clusters/{}': ClustersSaved;
  'PUT /api/clusters/{}/access': AccountsGone;
  'PUT /api/clusters/{}/network': { state: State; changes: number };
  'GET /api/clusters/{}/vgs': ClustersVgs;
  'GET /api/clusters/{}/vms': ClustersVms;
  'POST /api/clusters/{}/vms/components': ClustersVmsComponentsDone;
  'GET /api/clusters/{}/vms/{}': ClustersVms2;
  'DELETE /api/code': AccountsGone;
  'POST /api/code/confirm': { state: CallsState; codes: string[] };
  'POST /api/code/recovery': { state: CallsState; codes: string[] };
  'POST /api/code/reset': AccountsGone;
  'POST /api/code/start': { key: string; uri: string };
  'POST /api/components': AccountsDone;
  'GET /api/components/views': { els: Record<string, ComponentsViewsEls>; ns: ComponentsViewsNs[] };
  'DELETE /api/components/{}': AccountsGone;
  'PUT /api/components/{}': AccountsDone;
  'PUT /api/components/{}/access': AccountsGone;
  'DELETE /api/components/{}/ndb': AccountsGone;
  'GET /api/components/{}/ndb': ComponentsNdb;
  'PUT /api/components/{}/ndb': ComponentsNdbSaved;
  'PUT /api/components/{}/ndb/form': AccountsGone;
  'POST /api/components/{}/ndb/read': ComponentsNdbSaved;
  'DELETE /api/components/{}/nsx': AccountsGone;
  'GET /api/components/{}/nsx': ComponentsNsx;
  'PUT /api/components/{}/nsx': ComponentsNsxSaved;
  'POST /api/components/{}/nsx/read': ComponentsNdbSaved;
  'DELETE /api/components/{}/prism': AccountsGone;
  'PUT /api/components/{}/prism': ComponentsNdbSaved;
  'POST /api/components/{}/prism/clusters': ComponentsPrismClustersDone;
  'POST /api/components/{}/prism/clusters/add': ComponentsPrismClustersAddDone;
  'POST /api/components/{}/prism/read': ComponentsNsxSaved;
  'PUT /api/components/{}/tags': AccountsGone;
  'PUT /api/components/{}/vcenter': ComponentsNsxSaved;
  'POST /api/components/{}/vcenter/clusters': { clusters: ComponentsVcenterClustersCluster[] };
  'POST /api/components/{}/vcenter/clusters/add': ComponentsVcenterClustersAddDone;
  'POST /api/components/{}/vcenter/read': ComponentsNdbSaved;
  'POST /api/db/back': { signin: boolean };
  'POST /api/db/check': { steps: DbCheckStep[] };
  'POST /api/db/forget': AccountsGone;
  'GET /api/db/job': DbJob;
  'POST /api/db/move': Record<string, any>;
  'POST /api/db/restore': { signin: boolean };
  'POST /api/demand-forms': AccountsDone;
  'POST /api/demand-forms/automation/preview': { calls: DemandFormsAutomationPreviewCall[] };
  'POST /api/demand-forms/automation/test': DemandFormsAutomationTestDone;
  'GET /api/demand-forms/automation/test/{}': DemandFormsAutomationTest;
  'DELETE /api/demand-forms/{}': AccountsGone;
  'PUT /api/demand-forms/{}': AccountsGone;
  'POST /api/demand-forms/{}/offers': AccountsGone;
  'POST /api/demand-forms/{}/publish': AccountsGone;
  'POST /api/demand-forms/{}/unpublish': AccountsGone;
  'POST /api/demands': DemandsDone;
  'POST /api/demands/{}/approve': AccountsGone;
  'POST /api/demands/{}/cancel': AccountsGone;
  'POST /api/demands/{}/done': AccountsGone;
  'POST /api/demands/{}/messages': AccountsGone;
  'POST /api/demands/{}/refuse': AccountsGone;
  'POST /api/demands/{}/run': AccountsGone;
  'POST /api/demands/{}/subnet': AccountsGone;
  'POST /api/demands/{}/subnet/prism': AccountsGone;
  'GET /api/demands/{}/subnets': DemandsSubnets;
  'POST /api/demands/{}/take': AccountsGone;
  'GET /api/demo': Demo;
  'PUT /api/deploy-settings': AccountsGone;
  'POST /api/deploy-settings/check': { lines: BookingsDeployCheckLine[] };
  'POST /api/dirs': DirsDone;
  'POST /api/dirs/test': { steps: DbCheckStep[] };
  'DELETE /api/dirs/{}': AccountsGone;
  'GET /api/dirs/{}/groups': { sso: boolean; groups: DirsGroupsGroup[] };
  'GET /api/dirs/{}/status': { status: string };
  'POST /api/dirs/{}/switch': AccountsGone;
  'GET /api/dns': Dns;
  'PUT /api/dns': DnsSaved;
  'POST /api/dns/test': { server: string; results: { ip: string; ok: boolean }[] };
  'GET /api/dr': Dr;
  'POST /api/dr/fix': DrFixDone;
  'POST /api/dr/out': DrOutDone;
  'PUT /api/dr/pairs/{}': DrPairsSaved;
  'POST /api/dr/requests': DrRequestsDone;
  'POST /api/dr/requests/{}/again': DrPairsSaved;
  'POST /api/dr/requests/{}/approve': DrPairsSaved;
  'POST /api/dr/requests/{}/cancel': DrPairsSaved;
  'POST /api/dr/requests/{}/refuse': DrPairsSaved;
  'PUT /api/dr/settings': DrPairsSaved;
  'POST /api/due-requests/{}/approve': AccountsGone;
  'POST /api/due-requests/{}/cancel': AccountsGone;
  'POST /api/due-requests/{}/refuse': AccountsGone;
  'POST /api/elements': AccountsDone;
  'PUT /api/emergency': AccountsGone;
  'POST /api/envs': AccountsDone;
  'DELETE /api/envs/{}': AccountsGone;
  'POST /api/envs/{}/share': AccountsGone;
  'POST /api/export/done': Record<string, any>;
  'GET /api/export/people': { people: ExportPeoplePeople[]; problems: any[] };
  'POST /api/fabrics': AccountsDone;
  'PUT /api/fabrics/{}': AccountsDone;
  'GET /api/first-start': FirstStart;
  'PUT /api/first-start': FirstStart;
  'POST /api/first-start/environments': FirstStartEnvironmentsDone;
  'POST /api/first-start/prism': FirstStartPrismDone;
  'POST /api/first-start/vcenter': FirstStartPrismDone;
  'POST /api/first-start/ndb': FirstStartPrismDone;
  'POST /api/first-start/central': FirstStartPrismDone;
  'POST /api/first-start/security': FirstStartPrismDone;
  'PUT /api/flows-settings': Addons;
  'POST /api/forms': AccountsDone;
  'DELETE /api/forms/{}': AccountsGone;
  'PUT /api/forms/{}': AccountsGone;
  'PUT /api/free-subnets': AccountsGone;
  'GET /api/free-subnets/suggest': { list: FreeSubnetsSuggestList[]; unscanned: number };
  'POST /api/general': AccountsGone;
  'PUT /api/general/host': GeneralHostSaved;
  'POST /api/general/self-signed': AccountsGone;
  'GET /api/ha': Ha;
  'POST /api/ha/drill': HaDrillDone;
  'POST /api/ha/external': DemandFormsAutomationTestDone;
  'POST /api/ha/hostkey': DemandFormsAutomationTestDone;
  'GET /api/ha/jobs/{}': HaJobs;
  'POST /api/ha/key': HaDrillDone;
  'POST /api/ha/key/show': { private: string; pub: string };
  'POST /api/ha/servers': HaDrillDone;
  'POST /api/ha/servers/two': HaDrillDone;
  'POST /api/ha/servers/{}/primary': HaDrillDone;
  'POST /api/ha/servers/{}/rejoin': HaDrillDone;
  'POST /api/ha/servers/{}/remove': HaDrillDone;
  'GET /api/itops': Itops;
  'GET /api/itops/asked/{}': ItopsAsked;
  'POST /api/itops/changes': ItopsChangesDone;
  'GET /api/itops/changes/{}': ItopsChanges;
  'POST /api/itops/changes/{}/again': ItopsChangesAgainDone;
  'POST /api/itops/changes/{}/approve': ItopsChangesAgainDone;
  'POST /api/itops/changes/{}/back': ItopsChangesDone;
  'POST /api/itops/changes/{}/cancel': ItopsChangesAgainDone;
  'POST /api/itops/changes/{}/recreate': ItopsChangesDone;
  'POST /api/itops/changes/{}/refuse': ItopsChangesAgainDone;
  'GET /api/itops/lists': ItopsLists;
  'POST /api/itops/look': ItopsLookDone;
  'GET /api/itops/names': ItopsNames;
  'PUT /api/itops/names/lock': ItopsNames;
  'GET /api/itops/places': ItopsPlaces;
  'PUT /api/itops/settings': ItopsChangesDone;
  'POST /api/itops/settings/test': ItopsSettingsTestDone;
  'GET /api/itops/switches': ItopsSwitches;
  'GET /api/itops/unused': ItopsUnused;
  'GET /api/itops/vms': { rows: ItopsAskedVms[]; n: number };
  'GET /api/keys': Keys;
  'POST /api/keys/shares': KeysSharesDone;
  'POST /api/keys/vault': Keys;
  'POST /api/licence-products': AccountsGone;
  'DELETE /api/licence-products/{}': AccountsGone;
  'PUT /api/licence-products/{}': AccountsGone;
  'POST /api/licences': AccountsDone;
  'DELETE /api/licences/{}': AccountsGone;
  'PUT /api/licences/{}': AccountsGone;
  'POST /api/licences/{}/serial': AccountsRevealDone;
  'POST /api/lint': LintDone;
  'POST /api/local-accounts': LocalAccountsDone;
  'DELETE /api/local-accounts/{}': LocalAccountsGone;
  'POST /api/login': LoginDone;
  'POST /api/login/accept': LoginAcceptDone;
  'POST /api/login/code': { role: string; codes: string[] };
  'POST /api/login/new-password': { role: string };
  'POST /api/logout': Record<string, any>;
  'GET /api/logs': Logs;
  'POST /api/logs': LogsDone;
  'POST /api/look': AccountsGone;
  'GET /api/maint-admins': LocalAccountsGone;
  'PUT /api/maint-admins': MaintAdminsSaved;
  'GET /api/maint-admins/groups': { groups: { n: string; ou: string }[] };
  'PUT /api/maintenance': AccountsGone;
  'GET /api/map/apps': MapApps;
  'GET /api/map/find': { hits: MapFindHit[]; more: number };
  'GET /api/map/focus': MapFocus;
  'GET /api/map/group': MapGroup;
  'GET /api/map/k8s': MapK8s;
  'PUT /api/map/k8s/team': MapK8sTeamSaved;
  'GET /api/map/rack': MapRack;
  'GET /api/map/region': MapRegion;
  'GET /api/map/site': MapSite;
  'GET /api/map/talk': MapTalk;
  'GET /api/map/world': MapWorld;
  'GET /api/me/ad-password': MeAdPassword;
  'POST /api/me/ad-password': MeAdPasswordDone;
  'PUT /api/me/prefs': AccountsGone;
  'POST /api/models': AccountsDone;
  'POST /api/models/read-link': { text: string };
  'DELETE /api/models/{}': AccountsGone;
  'GET /api/models/{}': Models;
  'GET /api/monitor': Monitor;
  'PUT /api/monitor': AccountsGone;
  'GET /api/monitor/dashboard.json': MonitorDashboardJson;
  'GET /api/monitor/servers': MonitorServers;
  'POST /api/monitor/token': { state: State; token: string };
  'GET /api/my-clouds': MyClouds;
  'POST /api/my-clouds': MyClouds;
  'DELETE /api/my-clouds/{}': MyClouds;
  'PUT /api/my-clouds/{}': MyClouds;
  'POST /api/my-clouds/{}/ask': MyClouds;
  'POST /api/my-clouds/{}/share': MyClouds;
  'POST /api/names/cat/usual': AccountsGone;
  'PUT /api/names/tree': AccountsGone;
  'PUT /api/names/{}/items': AccountsGone;
  'DELETE /api/names/{}/items/{}': AccountsGone;
  'PUT /api/names/{}/mains': AccountsGone;
  'DELETE /api/names/{}/mains/{}': AccountsGone;
  'POST /api/ops-ask/policy/seen': { rules: OpsAskPolicySeenRule[] };
  'GET /api/ops-ask/{}': OpsAsk;
  'POST /api/ops-ask/{}': DemandsDone;
  'GET /api/pitr': Pitr;
  'POST /api/pitr/backup': PitrBackupDone;
  'POST /api/pitr/drop': PitrBackupDone;
  'POST /api/pitr/keep': PitrBackupDone;
  'POST /api/pitr/off': PitrBackupDone;
  'POST /api/pitr/on': PitrBackupDone;
  'POST /api/pitr/restore': PitrBackupDone;
  'POST /api/pitr/switch': PitrBackupDone;
  'PUT /api/places': AccountsGone;
  'POST /api/places/from-prism': PlacesFromPrismDone;
  'GET /api/places/stands': ItopsSettingsTestDone;
  'PUT /api/places/where': { state: State; moved: number };
  'GET /api/prism-subnets': ItopsSettingsTestDone;
  'POST /api/prism-subnets/add': { state: State; added: number };
  'POST /api/project-requests': AccountsDone;
  'POST /api/project-requests/{}/approve': AccountsDone;
  'POST /api/project-requests/{}/cancel': AccountsGone;
  'POST /api/project-requests/{}/files': AccountsGone;
  'POST /api/project-requests/{}/refuse': AccountsGone;
  'POST /api/projects': AccountsDone;
  'DELETE /api/projects/{}': AccountsGone;
  'PUT /api/projects/{}/critical': AccountsGone;
  'PUT /api/projects/{}/dates': AccountsGone;
  'POST /api/projects/{}/due-requests': AccountsGone;
  'POST /api/projects/{}/files': AccountsGone;
  'DELETE /api/projects/{}/files/{}': AccountsGone;
  'PUT /api/projects/{}/firm': AccountsGone;
  'POST /api/projects/{}/give': AccountsGone;
  'POST /api/projects/{}/links': AccountsGone;
  'GET /api/projects/{}/notes': { notes: Note[] };
  'POST /api/projects/{}/notes': AccountsGone;
  'PUT /api/projects/{}/notes/{}': AccountsGone;
  'DELETE /api/projects/{}/notes/{}': AccountsGone;
  'DELETE /api/projects/{}/links/{}': AccountsGone;
  'PUT /api/projects/{}/objective': AccountsGone;
  'PUT /api/projects/{}/status': AccountsGone;
  'GET /api/public': Public;
  'PUT /api/menus': { state: State; changed: number };
  'POST /api/menus/ask': { state: State };
  'POST /api/menus/asks/{}/answer': { state: State };
  'PUT /api/red/team': { state: State };
  'POST /api/red/close': { state: State };
  'POST /api/red/open': { state: State; open: boolean };
  'POST /api/readings/add-all': ReadingsAddAllDone;
  'POST /api/readonly/ask': AccountsDone;
  'POST /api/readonly/asks/{}/open': { ok: boolean; until: string };
  'GET /api/readonly/here': ReadonlyHere;
  'POST /api/readonly/here/share': StateHere;
  'POST /api/readonly/status': MapK8sTeamSaved;
  'GET /api/replication': Replication;
  'PUT /api/replication/s3': { state: State; repl: Replication };
  'POST /api/replication/s3/export': ReplicationS3ExportDone;
  'POST /api/replication/s3/list': { objects: ReplicationS3ListObject[] };
  'POST /api/replication/s3/test': { state: State; ok: boolean };
  'POST /api/requests': AccountsDone;
  'POST /api/requests/{}/csr': AccountsKeyDone;
  'POST /api/requests/{}/issue': RequestsIssueDone;
  'POST /api/requests/{}/key': AccountsKeyDone;
  'GET /api/requests/{}/names': { cn: string; extra: string[] };
  'POST /api/requests/{}/reject': AccountsGone;
  'PUT /api/rights': AccountsGone;
  'PUT /api/scan-families': AccountsGone;
  'GET /api/scans': { jobs: Record<string, ScansJob> };
  'POST /api/scans': { ids: string[]; queued: number };
  'POST /api/secrets': AccountsGone;
  'POST /api/secrets/kubeconfig': AccountsDone;
  'DELETE /api/secrets/{}': AccountsGone;
  'PUT /api/secrets/{}/kubeconfig': AccountsGone;
  'POST /api/secrets/{}/kubeconfig/get': { text: string; name?: string };
  'POST /api/secrets/{}/reveal': AccountsRevealDone;
  'PUT /api/secrets/{}/user': AccountsGone;
  'GET /api/security/find': { items: SecurityFindItem[]; more: number };
  'POST /api/security/k8s': SecurityK8sDone;
  'POST /api/security/k8s/test': SecurityK8sTestDone;
  'DELETE /api/security/k8s/{}': SecurityK8sGone;
  'GET /api/security/map': SecurityMap;
  'GET /api/security/policies/{}': SecurityPolicies;
  'GET /api/security/protections': SecurityProtections;
  'GET /api/security/sources': SecurityK8sGone;
  'POST /api/security/sources/{}/read': SecurityK8sDone;
  'POST /api/servers': AccountsDone;
  'DELETE /api/servers/{}': AccountsGone;
  'PUT /api/servers/{}': AccountsGone;
  'PUT /api/signin-rules': AccountsGone;
  'GET /api/storage': Storage;
  'GET /api/storage/vms': StorageVms;
  'PUT /api/subnet-ask': AccountsGone;
  'POST /api/subnet-requests': SubnetRequestsDone;
  'POST /api/subnets': AccountsDone;
  'POST /api/subnets/import': SubnetsImportDone;
  'DELETE /api/subnets/{}': AccountsGone;
  'PUT /api/subnets/{}': AccountsGone;
  'DELETE /api/subnets/{}/aliases/{}': AccountsGone;
  'PUT /api/subnets/{}/ips': AccountsGone;
  'DELETE /api/subnets/{}/ips/{}': AccountsGone;
  'POST /api/subnets/{}/release': AccountsGone;
  'GET /api/subnets/{}/scan': ScansJob;
  'POST /api/subnets/{}/scan': MapK8sTeamSaved;
  'PUT /api/subnets/{}/stretch': AccountsGone;
  'PUT /api/syslog': AccountsGone;
  'POST /api/syslog/test': { ok: boolean; message: string };
  'GET /api/tasks': Tasks;
  'GET /api/tasks/{}': TasksRunning;
  'POST /api/tasks/{}/stop': TasksRunning;
  'POST /api/teams': AccountsDone;
  'DELETE /api/teams/{}': AccountsGone;
  'PUT /api/teams/{}': AccountsGone;
  'PUT /api/text-default': AccountsGone;
  'GET /api/traffic': Traffic;
  'PUT /api/underlay': AccountsGone;
  'GET /api/updates': Updates;
  'POST /api/updates': DemandFormsAutomationTestDone;
  'POST /api/updates/back': DemandFormsAutomationTestDone;
  'GET /api/updates/{}': Updates2;
  'POST /api/updates/{}/install': { id: string; busy?: { what: string; title: string; pct: number | null; left: number | null; server: string }[]; queued?: boolean };
  'POST /api/updates/{}/cancel': DemandFormsAutomationTestDone;
  'GET /api/vcenter/portgroups': { vcenters: VcenterPortgroupsVcenter[]; rows: VcenterPortgroupsRow[] };
  'DELETE /api/vlans/{}': AccountsGone;
  'GET /api/vms/find': { vms: VmsFindVms[]; more?: number };
  'POST /api/vpc-externals': AccountsGone;
  'DELETE /api/vpc-externals/{}': AccountsGone;
  'PUT /api/vpc-externals/{}': AccountsGone;
  'PUT /api/vpc-flows': AccountsGone;
  'POST /api/vpcs': AccountsGone;
  'POST /api/vpcs/import': { state: State; added: string[] };
  'GET /api/vpcs/prism': VpcsPrism;
  'POST /api/vpcs/prism/add': VpcsPrismAddDone;
  'DELETE /api/vpcs/{}': AccountsGone;
  'PUT /api/vpcs/{}': AccountsGone;
}

export interface ToAccessIn {
  access?: ToWayIn[];
}
export interface ToAccountIn {
  name: string;
  desc?: string;
  cats?: string[];
  restricted?: boolean;
  pwMode?: string;
  passwords?: Record<string, string>;
  key?: ToKey;
  srv?: string[];
  teams?: string[];
  approval?: ToApproval | null;
}
export interface ToAdd {
  category?: string;
  server?: string;
}
export interface ToAdpwIn {
  warn?: number;
  banner?: boolean;
  expired?: boolean;
  mine?: boolean;
  reset?: boolean;
  rot?: boolean;
  approve?: boolean;
  team?: string;
  time?: string;
  dirs?: Record<string, ToAdpasswordsDirIn>;
}
export interface ToAgainIn {
  clusters: string[];
}
export interface ToAllIn {
  on?: boolean;
}
export interface ToAnswer {
  note?: string;
}
export interface ToAnswerIn {
  typed?: string;
  reason?: string;
}
export interface ToAutoIn {
  on: boolean;
  every: number;
  at: string;
  which: string;
  ids?: string[];
  report?: boolean;
}
export interface ToBookingIn {
  cl: string[];
  start: string;
  end: string;
  what: string;
  size?: string;
  cpu?: string;
  mem?: string;
  disk?: string;
  net?: string;
  netText?: string;
  rep?: boolean;
  after?: string;
  why: string;
}
export interface ToCallIn {
  form: string;
  env?: string;
  new?: ToEnvIn | null;
  values?: Record<string, string | boolean | number | null>;
  account: string;
  password: string;
}
export interface ToCloudIn {
  provider: string;
  name: string;
  ids?: Record<string, string>;
  regions?: string[];
  envs?: string[];
  team?: string;
  seen?: string;
  console?: string;
  vault?: string[];
  secrets?: string[];
  place?: string;
  purpose?: string;
}
export interface ToClusterNetIn {
  nodes?: Record<string, ToVswitchIn[]>;
  cvms?: Record<string, ToVnicIn[]>;
}
export interface ToComponentIn {
  name: string;
  kind?: string;
  desc?: string;
  envRow?: boolean;
  env?: string;
  fqdns?: string[];
  ips?: string[];
  restricted?: boolean;
  all?: string;
  needs?: ToComponentsLink[];
  used?: ToComponentsLink[];
  part?: string;
  groups?: ToComponentsGroupIn[];
  net?: ToVswitchIn[];
  access?: ToWayIn[];
  vnics?: ToCardIn[] | null;
  vers?: ToVerIn[] | null;
  region?: string | null;
  pc?: string | null;
  vc?: string | null;
  mgmt?: string | null;
  team?: string | null;
}
export interface ToCriticalIn {
  critical: boolean;
  firm?: string | null;
}
export interface ToDatesIn {
  start: string;
  due: string;
}
export interface ToDefIn {
  name: string;
  where?: string;
  model?: string;
  n?: number;
  aos?: string;
  ahv?: string;
  aosFile?: string;
  ahvFile?: string;
  meth?: string;
  serial?: string;
  subnet?: string;
  host0?: string;
  cvm0?: string;
  ipmi0?: string;
  vip?: string;
  dsip?: string;
  ipmiUser?: string;
  ipmiMode?: string;
  ipmiAcc?: string;
  ipmiPer?: string[];
  ipmiNew?: string[];
  ipmiRotate?: boolean;
  adm?: string;
  admAcc?: string;
  pc?: string;
  dns?: string[];
  ntp?: string[];
  domain?: string;
}
export interface ToDemandIn {
  form: string;
  answers?: Record<string, any>;
  needed?: string | null;
  project?: string;
}
export interface ToDnsIn {
  namespaces?: ToNamespaceIn[];
}
export interface ToDrillIn {
  confirm?: string;
}
export interface ToDueAskIn {
  firm: string;
  why: string;
}
export interface ToElementIn {
  name: string;
  kind: string;
}
export interface ToEnvIn {
  model: string;
  name: string;
  url: string;
  login?: string;
  realm?: string;
  shared?: boolean;
}
export interface ToExternalIn {
  name: string;
  cidr: string;
  vlan?: string;
  nat?: boolean;
}
export interface ToFabricIn {
  name: string;
  mode?: string;
  switches: string[];
  desc?: string;
}
export interface ToFamiliesIn {
  families: ToFamily[];
}
export interface ToFinishIn {
  how: string;
  typed?: string;
}
export interface ToFirmIn {
  firm: string;
}
export interface ToFirstStartIn {
  hidden?: boolean | null;
  skip?: string;
  unskip?: string;
}
export interface ToFixIn {
  pc: string;
  plan: string;
  write?: boolean;
}
export interface ToFreeIn {
  ids: string[];
  free: boolean;
}
export interface ToInspectIn {
  address: string;
}
export interface ToIpIn {
  ip: string;
  fqdn?: string;
  host?: string;
  fn: string;
  owner?: string;
  was?: boolean;
  net?: boolean;
}
export interface ToItemIn {
  orig?: string;
  name: string;
  main?: string;
  icon?: string;
  view?: string;
}
export interface ToK8sIn {
  name?: string;
  url: string;
  ca?: string;
  token: string;
}
export interface ToKubeGet {
  how?: string;
  context?: string;
}
export interface ToKubeIn {
  name?: string;
  purpose?: string;
  text: string;
}
export interface ToLintIn {
  kind?: string;
  text: string;
  data?: boolean;
}
export interface ToLocalIn {
  name: string;
}
export interface ToLockIn {
  key: string;
  why?: string;
  on?: boolean;
}
export interface ToLogin {
  dir: string;
  user: string;
  password: string;
  accepted?: boolean;
}
export interface ToLogsIn {
  since?: string;
  which?: string;
}
export interface ToMainIn {
  orig?: string;
  name: string;
}
export interface ToMaint {
  on: boolean;
  mode?: string;
  msg?: string;
  until?: string;
}
export interface ToMessageIn {
  text: string;
}
export interface ToMineIn {
  old: string;
  new: string;
  others?: boolean;
}
export interface ToModelIn {
  id?: string;
  name?: string;
  ops: Record<string, any>[];
}
export interface ToMonitorIn {
  on: boolean;
}
export interface ToNdbIn {
  url: string;
  acc: string;
  env?: string;
  on?: boolean;
  add?: boolean;
}
export interface ToNewPassword {
  password: string;
  on?: boolean;
}
export interface ToNewPasswordIn {
  dir: string;
  user: string;
  password: string;
  accepted?: boolean;
  new: string;
}
export interface ToNsTeam {
  id: string;
  ns: string;
  team?: string;
}
export interface ToNsxIn {
  url: string;
  acc: string;
  env?: string;
  on?: boolean;
  add?: boolean;
}
export interface ToObjectiveIn {
  objective: string;
}
export interface ToOfferIn {
  id: string;
  keep: boolean;
}
export interface ToOpIn {
  op: string;
  why?: string;
  typed?: string;
  demand?: string;
}
export interface ToOpenIn {
  what?: string;
  hours?: number;
  code?: string;
}
export interface ToOutIn {
  ref: string;
  reason?: string;
}
export interface ToPairIn {
  to?: string;
  test?: string;
}
export interface ToPartsAccessIn {
  parts?: Record<string, ToWayIn[]>;
}
export interface ToPersonIn {
  person: string;
}
export interface ToPlacesIn {
  places?: ToPlacesPlaceIn[];
  links?: ToPlacesLinkIn[];
  confirm?: boolean;
}
export interface ToPrefsIn {
  projects?: string | null;
  text?: ToTextIn | null;
  cols?: ToColsIn | null;
}
export interface ToPreviewIn {
  fields?: ToFieldIn[];
  auto?: Record<string, any>;
  answers?: Record<string, any>;
}
export interface ToProductIn {
  name: string;
  vendor?: string;
  rule: string;
  cat?: string;
  type?: string;
  keep: string;
  unit?: string;
}
export interface ToProjectIn {
  title: string;
  why: string;
  objective: string;
  start: string;
  due: string;
  links?: string[];
  urls?: ToLinkIn[];
}
export interface ToProvidersIn {
  on?: Record<string, boolean>;
  add?: string;
}
export interface ToReadonlyIn {
  ip: string;
  name: string;
  site?: string;
  fp: string;
  dns: string;
  auto?: boolean;
  password: string;
}
export interface ToRemoveIn {
  confirm: string;
}
export interface ToRights {
  map: Record<string, string>;
}
export interface ToRulesIn {
  mfa: string;
  idle: number;
  pause: number;
}
export interface ToRunIn {
  dry?: boolean;
  typed?: boolean;
  kind?: string;
  login?: string;
  password?: string;
}
export interface ToS3In {
  on?: boolean;
  endpoint?: string;
  bucket?: string;
  prefix?: string;
  region?: string;
  access?: string;
  secret?: string;
  password?: string;
  every?: number;
  at?: string;
  keep?: number;
}
export interface ToScanIn {
  ping?: boolean;
  families?: string[];
}
export interface ToSecretIn {
  kind: string;
  name: string;
  value?: string;
  comment?: string;
  user?: string;
}
export interface ToSeenIn {
  vms?: Record<string, any>[];
}
export interface ToSharesIn {
  code?: string;
  holders: string[];
}
export interface ToSigned {
  body: Record<string, any>;
  sig: string;
}
export interface ToStatusIn {
  status: string;
}
export interface ToStretchIn {
  on: boolean;
  how?: string;
  sites?: ToSiteIn[];
}
export interface ToSubnetLink {
  subnet: string;
  on?: boolean;
}
export interface ToSyslogIn {
  on: boolean;
  host?: string;
  port?: number;
  proto?: string;
  fac?: string;
  what?: string;
  cc?: boolean;
  cert?: string;
  key?: string;
}
export interface ToTagsIn {
  tags?: string[];
}
export interface ToTarget {
  host: string;
  port: number;
  name: string;
  user: string;
  password: string;
  enc?: string;
}
export interface ToTeamIn {
  name: string;
  groups: string[];
}
export interface ToTextIn {
  font: string;
  size: number;
}
export interface ToTreeIn {
  folders: ToFolderIn[];
}
export interface ToTrustIn {
  pem: string;
  source?: string;
}
export interface ToTurnIn {
  turn: string;
  server?: string | null;
}
export interface ToTwoIn {
  servers: ToOneIn[];
  password: string;
  password2?: string;
}
export interface ToUnderIn {
  tep: string;
  mtu?: string;
  hosts?: string;
  asn?: string;
  torA?: string;
  torB?: string;
  excl?: string;
}
export interface ToUseIn {
  what: string;
  who: string;
  rto: string;
  rpo: string;
  envs?: string[];
  needed: string;
  why: string;
}
export interface ToVaultIn {
  code?: string;
  backup?: boolean;
}
export interface ToVcIn {
  url: string;
  acc: string;
  env?: string;
  on?: boolean;
  add?: boolean;
}
export interface ToVpcIn {
  name: string;
  plat: string;
  mode: string;
  ext?: string;
  t0?: string;
  subnets: ToVpcsSubnetIn[];
  fips?: ToFipIn[];
  bgp?: ToBgpIn;
}
export interface ToWhereIn {
  rows: ToWhereRow[];
}
export interface ToFlowsIn {
  on?: boolean;
  tcp?: boolean;
  udp?: boolean;
  allow?: string[];
  vm?: number;
  day?: number;
  keep?: boolean;
  fw?: boolean;
}
export interface ToReason {
  reason?: string;
}
export interface ToSettingsIn {
  clusters: Record<string, ToBookingsClusterIn>;
  maxDays: number;
  opts: string[];
}
export interface ToMakeIn {
  ids?: string[];
  master?: boolean;
  password: string;
  again: string;
  emergency?: string;
  code?: string;
}
export interface ToCertificatesReason {
  reason: string;
}
export interface ToRequestIn {
  type: string;
  name: string;
  aliases?: string[];
  ips?: string[];
  kind: string;
  csr?: string;
  why?: string;
}
export interface ToShareIn {
  team?: string;
}
export interface ToOnIn {
  on?: boolean[];
}
export interface ToClusterdeploySettingsIn {
  fvm?: string;
  fc?: string;
  fcAcc?: string;
  img?: string;
  reg?: boolean;
}
export interface ToClusterIn {
  platform?: string;
  name: string;
  kind: string;
  domain?: string;
  env?: string;
  desc?: string;
  ips?: ToRoleIp[];
  nodes: ToMemberIn[];
  ctls?: ToMemberIn[];
  cp?: number;
  need?: number;
  wneed?: number;
  deps?: string[];
  access?: ToWayIn[];
  runs_on?: string;
  pool?: ToPoolIn | null;
  nets?: ToNetIn[];
  meta?: Record<string, string>;
  take?: boolean;
  servers?: string[];
  cats?: string[];
  takeover?: string[];
  replace?: string[];
  confirm?: string;
}
export interface ToCodeIn {
  code: string;
}
export interface ToPickIn {
  keys?: string[];
}
export interface ToPrismIn {
  url: string;
  acc: string;
  env: string;
  on?: boolean;
  add?: boolean;
}
export interface ToDemandsFormIn {
  name: string;
  cat?: string;
  descr?: string;
  icon?: string;
  fields?: ToFieldIn[];
  who?: ToWhoIn;
  approve?: boolean;
  team?: string;
  time?: string;
  auto?: Record<string, any>;
}
export interface ToDemandsReason {
  text?: string;
}
export interface ToTestIn {
  fields?: ToFieldIn[];
  auto?: Record<string, any>;
  answers?: Record<string, any>;
  name?: string;
  dry?: boolean;
  sure?: boolean;
  typed?: boolean;
  kind?: string;
  login?: string;
  password?: string;
}
export interface ToDnsTestIn {
  domain: string;
  servers: string[];
}
export interface ToDrAskIn {
  kind?: string;
  plan?: string;
  planId?: string;
  pc: string;
  toPc?: string;
  toCls?: string[];
  cat?: Record<string, any>;
  vms?: Record<string, any>[];
  order?: string;
  tests?: boolean;
  policy?: string;
  why?: string;
  dry?: boolean;
}
export interface ToDrReason {
  reason?: string;
}
export interface ToDrSettingsIn {
  acc?: string;
  testBase?: number;
}
export interface ToPlaceIn {
  fqdn: string;
  ip?: string;
  region?: string;
  env?: string;
  login: string;
  password: string;
  add?: boolean;
}
export interface ToPartIn {
  fqdn: string;
  ip?: string;
  env?: string;
  on?: string;
}
export interface ToFormsFormIn {
  name: string;
  model: string;
  op: string;
  shared?: boolean;
  fields: ToField[];
}
export interface ToLink {
  url: string;
}
export interface ToFreesubnetsAskIn {
  on?: boolean;
  approve?: boolean;
  team?: string;
  time?: string;
  prismAcc?: string;
  dns?: string[];
  domain?: string;
}
export interface ToGiveIn {
  subnet: string;
  name: string;
  owner?: string;
  byHand?: boolean;
  prism?: string[];
  poolFrom?: string;
  poolTo?: string;
}
export interface ToFreesubnetsRequestIn {
  env: string;
  st?: boolean;
  sites: ToAskSiteIn[];
  ip?: string;
  answers?: Record<string, any>;
  needed?: string | null;
}
export interface ToConfirmIn {
  confirm: string;
}
export interface ToHaHostIn {
  ip: string;
}
export interface ToServerIn {
  ip: string;
  name: string;
  site?: string;
  fp: string;
  password: string;
}
export interface ToInventoryPickIn {
  keys: string[];
}
export interface ToItopsSettingsIn {
  acc?: string;
  accVc?: string | null;
  approve?: Record<string, boolean>;
  ask?: Record<string, any> | null;
  sure?: boolean;
}
export interface ToItopsTestIn {
  acc?: string;
  vc?: boolean;
}
export interface ToLicencesReveal {
  how?: string;
}
export interface ToGroupIn {
  dir: string;
  name: string;
}
export interface ToFormIn {
  form?: string;
  vms?: Record<string, string[]>;
}
export interface ToImportIn {
  lines: ToImportLine[];
  exist?: string;
  kind?: string;
  scan?: boolean;
  expect?: number[];
}
export interface ToSubnetIn {
  name: string;
  cidr: string;
  gw?: string;
  vlan?: string;
  who?: string;
  groups?: string[];
  user?: string;
  right?: string;
  envs?: string[];
  els?: string[];
  ranges?: ToRange[];
  cloud?: string | null;
}
export interface ToOpsaskAskIn {
  why?: string;
  needed?: string;
}
export interface ToPitrBackupIn {
  kind?: string;
}
export interface ToPitrConfirmIn {
  confirm?: string;
}
export interface ToPitrOnIn {
  export?: boolean;
  endpoint?: string;
  bucket?: string;
  region?: string;
  access?: string;
  secret?: string;
}
export interface ToWhenIn {
  when: string;
}
export interface ToReadonlyShareIn {
  name: string;
  share: string;
}
export interface ToBackupIn {
  password: string;
}
export interface ToDirIn {
  id?: string;
  is_new?: boolean;
  name: string;
  type: string;
  password?: string;
  servers?: string[];
  enc?: string;
  user?: string;
  base?: string;
  attr?: string;
  ca?: string;
  metadata_url?: string;
  metadata_xml?: string;
  issuer?: string;
  client_id?: string;
  group_attr?: string;
  user_attr?: string;
}
export interface ToHostIn {
  name: string;
}
export interface ToSignInCodeIn {
  code: string;
  recovery?: boolean;
}
export interface ToReveal {
  env?: string;
  how?: string;
}
export interface ToVaultServerIn {
  f: string;
  ip: string;
  env: string;
  cats?: string[];
  acc?: string[];
}
export interface ToVcenterPickIn {
  keys?: string[];
}
export interface ToVmpageMakeIn {
  ids?: string[];
}
export interface ToVpcsFlowsIn {
  users: boolean;
}
export interface ToVpcsImportIn {
  vpcs: ToVpcIn[];
}
export interface ToVpcsPrismIn {
  keys: string[];
}
export interface ToAskIn {
  account: string;
  why: string;
  hours: number;
}
export interface ToWorkflowsGiveIn {
  to: string;
}
export interface ToLinkIn {
  name: string;
  url: string;
}
export interface ToApproval {
  by?: string;
  max?: number;
}
export interface ToAskSiteIn {
  region: string;
  cls: string[];
}
export interface ToBgpIn {
  asn?: string;
  gws?: ToGwIn[];
  peers?: ToGwIn[];
}
export interface ToCardIn {
  nic: string;
  role?: string;
  ip?: string;
  subnet?: string;
  vs?: string;
  vmode?: string;
  tagged?: string[];
  vlans?: number[];
}
export interface ToColsIn {
  key: string;
  widths?: number[];
}
export interface ToFamily {
  name: string;
  ports: number[];
}
export interface ToFieldIn {
  id: string;
  kind: string;
  label?: string;
  help?: string;
  req?: boolean;
  src?: string;
  opts?: string[];
  data?: string;
  of?: string;
  new?: boolean;
  min?: number | null;
  max?: number | null;
  pattern?: string;
  default?: string;
  when?: ToDemandsWhenIn | null;
  cols?: ToColIn[];
  rows?: number;
}
export interface ToField {
  id: string;
  label: string;
  mode: string;
  value?: string | boolean | number | null;
}
export interface ToFipIn {
  ext: string;
  int: string;
  vm?: string;
}
export interface ToFolderIn {
  id: string;
  name: string;
  parent?: string;
  types?: string[];
}
export interface ToImportLine {
  line: number;
  name?: string;
  cidr?: string;
  gw?: string;
  vlan?: string;
  envs?: string[];
  els?: string[];
}
export interface ToKey {
  do?: string;
  text?: string;
}
export interface ToMemberIn {
  name: string;
  kind: string;
  ips?: ToRoleIp[];
  net?: ToVswitchIn[];
  on?: number;
  access?: ToWayIn[];
  id?: string;
}
export interface ToNamespaceIn {
  id?: string;
  name: string;
  domain: string;
  servers?: string[];
  subnets?: string[];
}
export interface ToNetIn {
  role?: string;
  cidr?: string;
}
export interface ToOneIn {
  ip: string;
  name: string;
  site?: string;
  fp: string;
}
export interface ToPoolIn {
  from?: string;
  to?: string;
}
export interface ToRange {
  type: string;
  from: string;
  to: string;
  note?: string;
  el?: string;
}
export interface ToRoleIp {
  role?: string;
  ip?: string;
}
export interface ToSiteIn {
  region: string;
  cls?: string[];
}
export interface ToVerIn {
  product: string;
  version: string;
}
export interface ToVnicIn {
  nic: string;
  role?: string;
  ip?: string;
  subnet?: string;
  vs?: string;
}
export interface ToVswitchIn {
  name?: string;
  use?: string;
  bond?: string;
  mode?: string;
  stop?: boolean;
  nics?: ToNicIn[];
}
export interface ToWayIn {
  kind: string;
  label?: string;
  host?: string;
  port?: number | null;
  extra?: string;
  url?: string;
  user?: string;
}
export interface ToWhereRow {
  id: string;
  place?: string;
  u?: number | null;
  uh?: number;
  team?: string;
}
export interface ToWhoIn {
  mode?: string;
  teams?: string[];
}
export interface ToAdpasswordsDirIn {
  acc?: string;
  ous?: string[];
}
export interface ToBookingsClusterIn {
  on?: boolean;
  note?: string;
}
export interface ToComponentsGroupIn {
  ids?: string[];
  need?: number;
  k?: string;
}
export interface ToComponentsLink {
  id: string;
  k: string;
}
export interface ToPlacesLinkIn {
  id?: string;
  a: string;
  b: string;
  kind?: string;
  provider?: string;
  bw?: number;
  lat?: number | null;
  use?: number | null;
  pair?: string;
  a_dev?: string;
  b_dev?: string;
  note?: string;
}
export interface ToPlacesPlaceIn {
  id?: string;
  kind: string;
  name: string;
  parent?: string;
  meta?: Record<string, any>;
  sort?: number;
}
export interface ToVpcsSubnetIn {
  name: string;
  cidr: string;
  gw?: string;
  stretch?: boolean;
}
export interface ToColIn {
  id: string;
  label: string;
  kind?: string;
  opts?: string[];
  min?: number | null;
  max?: number | null;
}
export interface ToGwIn {
  name?: string;
  ip: string;
  asn?: string;
}
export interface ToNicIn {
  nic?: string;
  sw?: string;
  port?: string;
}
export interface ToDemandsWhenIn {
  f: string;
  op?: string;
  v?: string;
}

export interface Takes {
  // 2.6j: as the forms of the library
  'POST /api/addns/look': AdDnsForm;
  'POST /api/addns/changes': AdDnsForm;
  'POST /api/addns/changes/{}/{}': { reason?: string };
  'PUT /api/addns/{}': AdDnsForm;
  'POST /api/addns/{}/network': { keys: string[]; cidrs: string[] };
  'POST /api/kubernetes/read': { ref?: string };
  'POST /api/kubernetes/add': { ref: string };
  'POST /api/kubernetes/look': { kind: KubeKind; form: KubeForm };
  'POST /api/kubernetes/changes': { kind: KubeKind; form: KubeForm; why?: string };
  'POST /api/kubernetes/changes/{}/{}': { reason?: string };
  'PUT /api/admin/kubernetes': { rows: Record<string, KubeRight[]>; approve: Record<string, boolean> };
  'PUT /api/admin/kubernetes/{}/writer': { token: string };
  'PUT /api/admin/kubernetes/usual': KubeUsual;
  'POST /api/admin/nkp-machines/key': { form: BoxForm };
  'POST /api/admin/nkp-machines/look': { form: BoxForm };
  'POST /api/admin/nkp-machines': { form: BoxForm };
  'PUT /api/admin/nkp-machines/{}': { form: BoxForm };
  'POST /api/admin/nkp-machines/{}/{}': { form: BoxForm };
  'POST /api/library/images/check': LibForm;
  'POST /api/library/images/load': LibForm;
  'POST /api/library/images/copy': LibForm;
  'POST /api/library/images/delete': LibForm;
  'POST /api/library/images/account': LibForm;
  'PUT /api/admin/library/registry/hub': LibForm;
  'PUT /api/admin/library/registry/rbac': LibForm;
  'PUT /api/admin/library/registry/other': LibForm;
  'POST /api/admin/library/registry/password': LibForm;
  'POST /api/devops': LibForm;
  'PUT /api/devops/{}': LibForm;
  'PUT /api/devops-every': { every: number };
  // 2.6g: the forms of the library are checked field by field on the server
  'POST /api/library/guess': LibForm;
  'POST /api/library/files': LibForm;
  'POST /api/library/files/{}/link': LibForm;
  'POST /api/library/files/{}/retire': LibForm;
  'POST /api/library/files/{}/delete': LibForm;
  'POST /api/library/files/{}/prism': LibForm;
  'POST /api/library/address': LibForm;
  'POST /api/library/fetch': LibForm;
  'POST /api/library/copy': LibForm;
  'POST /api/library/hostkey': LibForm;
  'POST /api/library/check': LibForm;
  'POST /api/library/builds': LibForm;
  'PUT /api/admin/library': { hours: number; keep: number; warn: number; proxy: string; products: Record<string, { groups: string[]; note: string }> };
  'PUT /api/menus': { lines: Record<string, Record<string, string>> };
  'POST /api/menus/ask': { menu: string; why?: string };
  'POST /api/menus/asks/{}/answer': { said?: string };
  'PUT /api/red/team': { dir?: string; name?: string; locals?: string[]; code?: string };
  'POST /api/red/close': { menu?: string; why: string; code?: string };
  'POST /api/red/open': { code?: string };
  'POST /api/accounts': ToAccountIn;
  'PUT /api/accounts/{}': ToAccountIn;
  'POST /api/accounts/{}/add': ToAdd;
  'POST /api/accounts/{}/remove': ToAdd;
  'POST /api/accounts/{}/reveal': ToReveal;
  'POST /api/addons/{}': ToTurnIn;
  'PUT /api/adpw': ToAdpwIn;
  'POST /api/asks': ToAskIn;
  'POST /api/asks/{}/refuse': ToAnswer;
  'PUT /api/autoscan': ToAutoIn;
  'PUT /api/booking-settings': ToSettingsIn;
  'POST /api/bookings': ToBookingIn;
  'POST /api/bookings/{}/deploy': ToOnIn;
  'POST /api/bookings/{}/deploy/check': ToOnIn;
  'POST /api/bookings/{}/finish': ToFinishIn;
  'POST /api/bookings/{}/refuse': ToReason;
  'POST /api/break-glass': ToMakeIn;
  'POST /api/business/requests': ToUseIn;
  'POST /api/calls': ToCallIn;
  'POST /api/certificates/inspect': ToInspectIn;
  'POST /api/certificates/trust': ToTrustIn;
  'POST /api/clouds/accounts': ToCloudIn;
  'PUT /api/clouds/accounts/{}': ToCloudIn;
  'PUT /api/clouds/accounts/{}/subnets': ToSubnetLink;
  'PUT /api/clouds/providers': ToProvidersIn;
  'POST /api/cluster-defs': ToDefIn;
  'PUT /api/cluster-defs/{}': ToDefIn;
  'POST /api/clusters': ToClusterIn;
  'PUT /api/clusters/{}': ToClusterIn;
  'PUT /api/clusters/{}/access': ToPartsAccessIn;
  'PUT /api/clusters/{}/network': ToClusterNetIn;
  'POST /api/clusters/{}/vms/components': ToVmpageMakeIn;
  'POST /api/code/confirm': ToCodeIn;
  'POST /api/code/reset': ToPersonIn;
  'POST /api/components': ToComponentIn;
  'PUT /api/components/{}': ToComponentIn;
  'PUT /api/components/{}/access': ToAccessIn;
  'PUT /api/components/{}/ndb': ToNdbIn;
  'PUT /api/components/{}/ndb/form': ToFormIn;
  'PUT /api/components/{}/nsx': ToNsxIn;
  'PUT /api/components/{}/prism': ToPrismIn;
  'POST /api/components/{}/prism/clusters/add': ToPickIn;
  'PUT /api/components/{}/tags': ToTagsIn;
  'PUT /api/components/{}/vcenter': ToVcIn;
  'POST /api/components/{}/vcenter/clusters/add': ToVcenterPickIn;
  'POST /api/db/backup': ToBackupIn;
  'POST /api/db/check': ToTarget;
  'POST /api/db/move': ToTarget;
  'POST /api/demand-forms': ToDemandsFormIn;
  'POST /api/demand-forms/automation/preview': ToPreviewIn;
  'POST /api/demand-forms/automation/test': ToTestIn;
  'PUT /api/demand-forms/{}': ToDemandsFormIn;
  'POST /api/demand-forms/{}/offers': ToOfferIn;
  'POST /api/demands': ToDemandIn;
  'POST /api/demands/{}/done': ToDemandsReason;
  'POST /api/demands/{}/messages': ToMessageIn;
  'POST /api/demands/{}/refuse': ToDemandsReason;
  'POST /api/demands/{}/run': ToRunIn | null;
  'POST /api/demands/{}/subnet': ToGiveIn;
  'POST /api/demands/{}/subnet/prism': ToAgainIn;
  'PUT /api/deploy-settings': ToClusterdeploySettingsIn;
  'POST /api/dirs': ToDirIn;
  'POST /api/dirs/test': ToDirIn;
  'PUT /api/dns': ToDnsIn;
  'POST /api/dns/test': ToDnsTestIn;
  'POST /api/dr/fix': ToFixIn;
  'POST /api/dr/out': ToOutIn;
  'PUT /api/dr/pairs/{}': ToPairIn;
  'POST /api/dr/requests': ToDrAskIn;
  'POST /api/dr/requests/{}/refuse': ToDrReason;
  'PUT /api/dr/settings': ToDrSettingsIn;
  'POST /api/due-requests/{}/refuse': ToAnswer;
  'POST /api/elements': ToElementIn;
  'PUT /api/emergency': ToNewPassword;
  'POST /api/envs': ToEnvIn;
  'POST /api/fabrics': ToFabricIn;
  'PUT /api/fabrics/{}': ToFabricIn;
  'PUT /api/first-start': ToFirstStartIn;
  'POST /api/first-start/prism': ToPlaceIn;
  'POST /api/first-start/vcenter': ToPlaceIn;
  'POST /api/first-start/ndb': ToPlaceIn;
  'POST /api/first-start/central': ToPartIn;
  'POST /api/first-start/security': ToPartIn;
  'PUT /api/flows-settings': ToFlowsIn;
  'POST /api/forms': ToFormsFormIn;
  'PUT /api/forms/{}': ToFormsFormIn;
  'PUT /api/free-subnets': ToFreeIn;
  'PUT /api/general/host': ToHostIn;
  'POST /api/ha/drill': ToDrillIn;
  'POST /api/ha/external': ToTarget;
  'POST /api/ha/hostkey': ToHaHostIn;
  'POST /api/ha/readonly': ToReadonlyIn;
  'POST /api/ha/readonly/{}/remove': ToConfirmIn;
  'POST /api/ha/servers': ToServerIn;
  'POST /api/ha/servers/two': ToTwoIn;
  'POST /api/ha/servers/{}/remove': ToRemoveIn;
  'POST /api/itops/changes': ToOpIn;
  'POST /api/itops/changes/{}/approve': ToAnswerIn;
  'POST /api/itops/changes/{}/refuse': ToAnswerIn;
  'POST /api/itops/look': ToOpIn;
  'PUT /api/itops/names/lock': ToLockIn;
  'PUT /api/itops/settings': ToItopsSettingsIn;
  'POST /api/itops/settings/test': ToItopsTestIn;
  'POST /api/keys/shares': ToSharesIn;
  'POST /api/keys/vault': ToVaultIn;
  'POST /api/licence-products': ToProductIn;
  'PUT /api/licence-products/{}': ToProductIn;
  'POST /api/licences/{}/serial': ToLicencesReveal;
  'POST /api/lint': ToLintIn;
  'POST /api/local-accounts': ToLocalIn;
  'POST /api/login': ToLogin;
  'POST /api/login/code': ToSignInCodeIn;
  'POST /api/login/new-password': ToNewPasswordIn;
  'POST /api/logs': ToLogsIn;
  'PUT /api/maint-admins': ToGroupIn;
  'PUT /api/maintenance': ToMaint;
  'PUT /api/map/k8s/team': ToNsTeam;
  'POST /api/me/ad-password': ToMineIn;
  'PUT /api/me/prefs': ToPrefsIn;
  'POST /api/models': ToModelIn;
  'POST /api/models/read-link': ToLink;
  'PUT /api/monitor': ToMonitorIn;
  'POST /api/my-clouds': ToCloudIn;
  'PUT /api/my-clouds/{}': ToCloudIn;
  'POST /api/my-clouds/{}/share': ToShareIn;
  'PUT /api/names/tree': ToTreeIn;
  'PUT /api/names/{}/items': ToItemIn;
  'PUT /api/names/{}/mains': ToMainIn;
  'POST /api/ops-ask/policy/seen': ToSeenIn;
  'POST /api/ops-ask/{}': ToOpsaskAskIn;
  'POST /api/pitr/backup': ToPitrBackupIn;
  'POST /api/pitr/off': ToPitrConfirmIn;
  'POST /api/pitr/on': ToPitrOnIn;
  'POST /api/pitr/restore': ToWhenIn;
  'POST /api/pitr/switch': ToPitrConfirmIn;
  'PUT /api/places': ToPlacesIn;
  'PUT /api/places/where': ToWhereIn;
  'POST /api/prism-subnets/add': ToInventoryPickIn;
  'POST /api/project-requests': ToProjectIn;
  'POST /api/project-requests/{}/refuse': ToAnswer;
  'POST /api/projects': ToProjectIn;
  'PUT /api/projects/{}/critical': ToCriticalIn;
  'PUT /api/projects/{}/dates': ToDatesIn;
  'POST /api/projects/{}/due-requests': ToDueAskIn;
  'PUT /api/projects/{}/firm': ToFirmIn;
  'POST /api/projects/{}/give': ToWorkflowsGiveIn;
  'POST /api/projects/{}/links': ToLinkIn;
  'POST /api/projects/{}/notes': NoteForm;
  'PUT /api/projects/{}/notes/{}': { done: boolean };
  'PUT /api/projects/{}/objective': ToObjectiveIn;
  'PUT /api/projects/{}/status': ToStatusIn;
  'POST /api/readings/add-all': ToAllIn;
  'POST /api/readonly/ask': ToSigned;
  'POST /api/readonly/asks/{}/open': ToOpenIn;
  'POST /api/readonly/here/share': ToReadonlyShareIn;
  'POST /api/readonly/status': ToSigned;
  'PUT /api/replication/s3': ToS3In;
  'POST /api/requests': ToRequestIn;
  'POST /api/requests/{}/reject': ToCertificatesReason;
  'PUT /api/rights': ToRights;
  'PUT /api/scan-families': ToFamiliesIn;
  'POST /api/secrets': ToSecretIn;
  'POST /api/secrets/kubeconfig': ToKubeIn;
  'PUT /api/secrets/{}/kubeconfig': ToKubeIn;
  'POST /api/secrets/{}/kubeconfig/get': ToKubeGet;
  'POST /api/secrets/{}/reveal': ToReveal;
  'PUT /api/secrets/{}/user': { user: string };
  'POST /api/security/k8s': ToK8sIn;
  'POST /api/security/k8s/test': ToK8sIn;
  'POST /api/servers': ToVaultServerIn;
  'PUT /api/servers/{}': ToVaultServerIn;
  'PUT /api/signin-rules': ToRulesIn;
  'PUT /api/subnet-ask': ToFreesubnetsAskIn;
  'POST /api/subnet-requests': ToFreesubnetsRequestIn;
  'POST /api/subnets': ToSubnetIn;
  'POST /api/subnets/import': ToImportIn;
  'PUT /api/subnets/{}': ToSubnetIn;
  'PUT /api/subnets/{}/ips': ToIpIn;
  'POST /api/subnets/{}/scan': ToScanIn;
  'PUT /api/subnets/{}/stretch': ToStretchIn;
  'PUT /api/syslog': ToSyslogIn;
  'POST /api/syslog/test': ToSyslogIn;
  'POST /api/teams': ToTeamIn;
  'PUT /api/teams/{}': ToTeamIn;
  'PUT /api/text-default': ToTextIn;
  'PUT /api/underlay': ToUnderIn;
  'POST /api/vpc-externals': ToExternalIn;
  'PUT /api/vpc-externals/{}': ToExternalIn;
  'PUT /api/vpc-flows': ToVpcsFlowsIn;
  'POST /api/vpcs': ToVpcIn;
  'POST /api/vpcs/import': ToVpcsImportIn;
  'POST /api/vpcs/prism/add': ToVpcsPrismIn;
  'PUT /api/vpcs/{}': ToVpcIn;
}
