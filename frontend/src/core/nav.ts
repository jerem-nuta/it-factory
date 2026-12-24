// The menus on the left, written once. 2.7a (Jerem, 23 December 2026, 12:02 and 12:05: "a new logical organisation to have less entries on the left menu panel by
// default and more sub menus", "Maybe security and network and flow map"): groups that open one at a time, their pages by alphabet. Samples menu-1 to menu-3.
import type { IconName } from './icons';

export type Count = 'toAnswer' | 'demBadge' | 'drN' | 'waiting' | 'opsN' | 'bgChanged';
export interface Entry {
  page: string;
  label: string;
  icon: IconName; // shown when the page stands alone: a person who sees one page of a group gets that page
  count?: [Count, string];
}
export interface Group {
  group: string;
  icon: IconName;
  entries: Entry[];
}
export type Line = Entry | Group;
const e = (page: string, label: string, icon: IconName, count?: [Count, string]): Entry => ({ page, label, icon, ...(count ? { count } : {}) });

export const APPS: Entry[] = [
  e('AiServices', 'AI', 'box'),
  e('BizApps', 'Business applications', 'box'),
  e('Databases', 'Databases', 'storage'),
  e('DevOps', 'DevOps tools', 'box'), // 2.6j
  e('FileServers', 'Files', 'box'),
  e('Kubernetes', 'Kubernetes', 'box'),
  e('ObjectStores', 'Object storage', 'box'),
  e('Library', 'Software library', 'box'), // 2.6g
];
export const USER: Line[] = [
  {
    group: 'Vault',
    icon: 'vault',
    entries: [e('Main', 'Accounts', 'vault'), e('Certificates', 'Certificates', 'certificate'), e('MyClouds', 'My clouds', 'my-clouds'), e('MySecrets', 'My secrets', 'key')],
  },
  {
    group: 'Requests',
    icon: 'approvals',
    entries: [
      e('Approvals', 'Approvals', 'approvals', ['toAnswer', 'to answer']),
      e('Bookings', 'Cluster booking', 'cluster-booking'),
      e('Demands', 'IT demands', 'clipboard', ['demBadge', 'to answer']),
    ],
  },
  e('Projects', 'Projects', 'projects'),
  { group: 'Applications', icon: 'box', entries: [e('Applications', 'Overview', 'box'), ...APPS] },
  {
    group: 'Infrastructure',
    icon: 'server',
    entries: [
      e('Backups', 'Backup and replication', 'replication'),
      e('Recovery', 'Disaster recovery', 'disaster-recovery', ['drN', 'waiting for an admin']),
      e('Environments', 'Environments', 'server'),
      e('Live', 'Live monitoring', 'activity'), // 2.7c
      e('Storage', 'Storage', 'storage-2'),
    ],
  },
  { group: 'Network and security', icon: 'security', entries: [e('DepMap', 'Dependency map', 'infrastructure'), e('Network', 'Network', 'network'), e('Security', 'Security', 'security')] },
  { group: 'Tools', icon: 'api-forms', entries: [e('ApiForms', 'API forms', 'api-forms'), e('CheckFile', 'Check a file', 'check-a-file')] },
];
export const ADMIN: Line[] = [
  e('Operations', 'IT operations', 'it-operations', ['opsN', 'to approve']),
  { group: 'Requests', icon: 'it-demand-forms', entries: [e('CertAdmin', 'Certificates', 'certificate', ['waiting', 'waiting']), e('DemandForms', 'IT demand forms', 'it-demand-forms')] },
  {
    group: 'People',
    icon: 'people',
    entries: [e('Settings', 'Directories', 'people'), e('Groups', 'Groups and rights', 'people'), e('Menus', 'Menus and groups', 'people'), e('Teams', 'Teams', 'people')],
  },
  {
    group: 'Applications',
    icon: 'box',
    entries: [e('IconAdmin', 'Application icons', 'box'), e('DbAdmin', 'Databases', 'storage'), e('KubeAdmin', 'Kubernetes', 'box'), e('LibraryAdmin', 'Software library', 'box')],
  },
  {
    group: 'Infrastructure',
    icon: 'infrastructure',
    entries: [
      e('Categories', 'Categories', 'infrastructure'),
      e('Clouds', 'Clouds', 'my-clouds'),
      e('ClusterDeploy', 'Cluster deployment', 'cluster-booking'),
      e('Types', 'Component types', 'infrastructure'),
      e('CompAdmin', 'Components', 'infrastructure'),
      e('LiveAdmin', 'Live monitoring', 'activity'), // 2.7c
      e('PrismPasswords', 'Passwords of Prism', 'infrastructure'), // 2.7e
      e('Places', 'Places and links', 'infrastructure'),
    ],
  },
  { group: 'Network', icon: 'network', entries: [e('Dns', 'DNS', 'network'), e('NetAdmin', 'Subnets and VLANs', 'network'), e('Vpcs', 'VPCs and overlay', 'network')] },
  {
    group: 'Settings',
    icon: 'settings',
    entries: [
      e('Activity', 'Activity', 'activity'),
      e('Export', 'Export', 'settings'),
      e('FirstStart', 'First start', 'first-start'),
      e('General', 'General settings', 'settings'),
      e('Licences', 'Licences', 'settings'),
      e('Monitoring', 'Logs and monitoring', 'logs'),
    ],
  },
];
export const MAINT: Line[] = [
  {
    group: 'Servers',
    icon: 'deployment-and-recovery',
    entries: [
      e('Addons', 'Add-ons', 'add-ons'),
      e('Deployment', 'Deployment and recovery', 'deployment-and-recovery'),
      e('Logs', 'Logs', 'logs'),
      e('Maintenance', 'Maintenance mode', 'wrench'),
      e('Updates', 'Updates', 'updates'),
    ],
  },
  {
    group: 'Data',
    icon: 'storage',
    entries: [
      e('BreakGlass', 'Break-glass export', 'break-glass-export', ['bgChanged', 'changed since the last file']),
      e('Database', 'Database', 'storage'),
      e('Replication', 'Replication', 'replication'),
      e('Minute', 'Restore to any minute', 'restore-to-any-minute'),
    ],
  },
  { group: 'Safety', icon: 'keys', entries: [e('Keys', 'Keys', 'keys'), e('MaintAdmins', 'Maintenance admins', 'maintenance'), e('RedTeam', 'Red team', 'warning')] },
];

/** The menu of a person: the pages they see. A group with one page left is that page; the overview of Applications comes with two others or more. */
export const mine = (menu: Line[], sees: (page: string) => boolean): Line[] =>
  menu.flatMap((x): Line[] => {
    if (!('group' in x)) return sees(x.page) ? [x] : [];
    const own = x.entries.filter((i) => i.page !== 'Applications' && sees(i.page));
    return own.length > 1 ? [{ ...x, entries: x.entries.filter((i) => i.page === 'Applications' || own.includes(i)) }] : own;
  });

/** What waits in a group, as one number and its words: shown while the group is closed. */
export const waiting = (g: Group, v: Record<Count, number | ''>): { n: number; says: string } => {
  const on = g.entries.filter((x) => x.count && v[x.count[0]]);
  return { n: on.reduce((n, x) => n + Number(v[x.count![0]]), 0), says: on.map((x) => `${x.label}: ${v[x.count![0]]} ${x.count![1]}`).join(', ') };
};
