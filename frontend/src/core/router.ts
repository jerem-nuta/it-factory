import { S } from './state';

// 2.3: the pages of the Maintenance view: for maintenance admins only (S.mv.on), whatever their role
export const MAINT_PAGES = ['Deployment', 'MaintAdmins', 'RedTeam', 'Updates', 'Addons', 'Replication', 'Database', 'Minute', 'BreakGlass', 'Keys', 'Maintenance', 'Logs'];
// 2.4b: Keys; 2.5f: Minute
export const RED = [
  'FirstStart',
  'Operations', // 2.5a
  'Places',
  'Clouds', // 2.4c
  'AdPasswords',
  'PrismPasswords', // 2.7e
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
  'Menus', // 2.6d
  'DbAdmin', // 2.6e
  'LibraryAdmin', // 2.6g
  'KubeAdmin', // 2.7b
  'IconAdmin', // 2.6j
  'LiveAdmin', // 2.7c
  'CertAdmin',
  'EditAccount',
  'Activity',
];

export const TITLES: Record<string, string> = {
  Security: 'Security',
  Menus: 'Menus and groups', // 2.6d
  Hidden: 'Not shown to you',
  Applications: 'Applications', // 2.6e
  Databases: 'Databases',
  NewDatabase: 'New database',
  DbAdmin: 'Databases, administration',
  DevOps: 'DevOps tools', // 2.6j
  IconAdmin: 'Application icons',
  Library: 'Software library', // 2.6g
  LibraryBuild: 'Build set',
  LibraryAdmin: 'Software library, administration',
  KubeAdmin: 'Kubernetes, administration',
  Kubernetes: 'Kubernetes',
  ObjectStores: 'Object storage',
  FileServers: 'Files',
  AiServices: 'AI',
  BizApps: 'Business applications',
  RedTeam: 'Red team',
  RedButton: 'Red button',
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
  Live: 'Live monitoring', // 2.7c
  LiveAdmin: 'Live monitoring, administration',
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
  AdReset: 'Reset an AD password',
  FreeSubnets: 'Free subnets',
  DemandForms: 'IT demand forms',
  MyText: 'Text size and font',
  MyAdPassword: 'My AD password',
  AdPasswords: 'AD passwords',
  PrismPasswords: 'Passwords of Prism',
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

export const go = (p: string): void => {
  location.hash = p;
};

// Addresses that name what they show, so they work in a new tab, as a bookmark or sent to someone.
export const compHref = (id: string): string => '#CompPage/' + encodeURIComponent(id);

export const mapHref = (id: string, lv?: string): string => '#DepMap/' + encodeURIComponent(id) + (lv && lv !== '1' ? '/' + lv : '');

export const tabHref = (h_: string): string => location.href.split('#')[0] + h_;

// The page asked for before signing in, such as a link to a component: kept for this tab, even through a sign-in provider.
export const keepAfter = (h_: string): void => {
  try {
    if (h_ && !/^(Login|Main|Code|Notice)?$/.test(h_)) sessionStorage.setItem('it-factory-after', h_);
  } catch (e) {}
};

// 2.3b: an admin lands on First start until it is hidden
export const landing = () => (S.role === 'Admin' && S.firstStart ? 'FirstStart' : 'Main');

export const takeAfter = () => {
  try {
    const h_ = sessionStorage.getItem('it-factory-after') || '';
    sessionStorage.removeItem('it-factory-after');
    return h_;
  } catch (e) {
    return '';
  }
};

// The link itself goes to the page: changing the state here would change the link under the click.
export const openComp = () => () => {};
