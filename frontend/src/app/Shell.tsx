// The frame of every page: the menu of its area on the left, the page on the right. The menu is written here, once (until 2.5f: in each page).
import { managesPage, seesPage } from '../core/menus';
import type { MouseEvent, ReactNode } from 'react';
import { Icon, type IconName } from '../core/icons';

export type Area = 'user' | 'admin' | 'maint' | 'business';

// What the menus say of the person and of what waits: Base.common() gives it to every page.
export interface ShellVals {
  app: string;
  userName: string;
  roleLabel: string;
  version: string;
  isAdmin: boolean;
  mvOn: boolean; // 2.3: the link to the Maintenance view
  bizOn: boolean; // 2.3c: the link to the Business view
  bizOnly: boolean; // someone with only the Business right: their own pages lead back to the Business view
  backToApp: boolean;
  adMenu: boolean;
  codeMenu: boolean;
  demoMenu: boolean;
  toAnswer: number | '';
  demBadge: number | '';
  drN: number | '';
  waiting: number | '';
  opsN: number | '';
  bgChanged: number | '';
  openDemo: (e: MouseEvent) => void;
  signOut: (e: MouseEvent) => void;
  adminHome?: string; // 2.6d: the first page of Administration of someone whose group manages a menu, else ''
  redMember?: boolean; // 2.6d: in the red team: the Red button first in the menu
}
type Count = 'toAnswer' | 'demBadge' | 'drN' | 'waiting' | 'opsN' | 'bgChanged';
interface Entry {
  page: string;
  label: string;
  icon: IconName;
  count?: [Count, string];
}
interface Group {
  group: string;
  icon: IconName;
  entries: [page: string, label: string][];
}

const USER: Entry[] = [
  { page: 'Main', label: 'Vault', icon: 'vault' },
  { page: 'Approvals', label: 'Approvals', icon: 'approvals', count: ['toAnswer', 'to answer'] },
  { page: 'Projects', label: 'Projects', icon: 'projects' },
  { page: 'Bookings', label: 'Cluster booking', icon: 'cluster-booking' },
  { page: 'Demands', label: 'IT demands', icon: 'clipboard', count: ['demBadge', 'to answer'] },
  // 2.6e (Jerem, 21 December 2026, 18:32 and 19:45): Applications, each entry shown by the groups of the person (Menus and groups)
  { page: 'Applications', label: 'Applications', icon: 'box' },
  { page: 'Environments', label: 'Environments', icon: 'server' },
  { page: 'DepMap', label: 'Dependency map', icon: 'infrastructure' },
  { page: 'Security', label: 'Security', icon: 'security' },
  { page: 'Recovery', label: 'Disaster recovery', icon: 'disaster-recovery', count: ['drN', 'waiting for an admin'] },
  { page: 'Backups', label: 'Backup and replication', icon: 'replication' },
  { page: 'Storage', label: 'Storage', icon: 'storage-2' },
  { page: 'Network', label: 'Network', icon: 'network' },
  { page: 'ApiForms', label: 'API forms', icon: 'api-forms' },
  { page: 'CheckFile', label: 'Check a file', icon: 'check-a-file' },
  { page: 'Certificates', label: 'Certificates', icon: 'certificate' },
  { page: 'MySecrets', label: 'My secrets', icon: 'key' },
  { page: 'MyClouds', label: 'My clouds', icon: 'my-clouds' },
];
// 2.5a (Jerem, 18 December 10:58): the menu of Administration in groups
const ADMIN: (Entry | Group)[] = [
  { page: 'FirstStart', label: 'First start', icon: 'first-start' },
  { page: 'Operations', label: 'IT operations', icon: 'it-operations', count: ['opsN', 'to approve'] },
  {
    group: 'People',
    icon: 'people',
    entries: [
      ['Settings', 'Directories'],
      ['Groups', 'Groups and rights'],
      ['Menus', 'Menus and groups'], // 2.6d
      ['Teams', 'Teams'],
    ],
  },
  {
    group: 'Infrastructure',
    icon: 'infrastructure',
    entries: [
      ['CompAdmin', 'Components'],
      ['DbAdmin', 'Databases'], // 2.6e
      ['LibraryAdmin', 'Software library'], // 2.6g
      ['IconAdmin', 'Application icons'], // 2.6j
      ['Types', 'Component types'],
      ['Categories', 'Categories'],
      ['Places', 'Places and links'],
      ['Clouds', 'Clouds'],
      ['ClusterDeploy', 'Cluster deployment'],
      ['Licences', 'Licences'],
    ],
  },
  {
    group: 'Network',
    icon: 'network',
    entries: [
      ['NetAdmin', 'Subnets and VLANs'],
      ['Dns', 'DNS'],
      ['Vpcs', 'VPCs and overlay'],
    ],
  },
  { page: 'CertAdmin', label: 'Certificates', icon: 'certificate', count: ['waiting', 'waiting'] },
  { page: 'DemandForms', label: 'IT demand forms', icon: 'it-demand-forms' },
  {
    group: 'Settings',
    icon: 'settings',
    entries: [
      ['General', 'General settings'],
      ['Export', 'Export'],
      ['Monitoring', 'Logs and monitoring'],
    ],
  },
  { page: 'Activity', label: 'Activity', icon: 'activity' },
];
const MAINT: Entry[] = [
  { page: 'Deployment', label: 'Deployment and recovery', icon: 'deployment-and-recovery' },
  { page: 'MaintAdmins', label: 'Maintenance admins', icon: 'maintenance' },
  { page: 'RedTeam', label: 'Red team', icon: 'warning' }, // 2.6d
  { page: 'Updates', label: 'Updates', icon: 'updates' },
  { page: 'Addons', label: 'Add-ons', icon: 'add-ons' },
  { page: 'Replication', label: 'Replication', icon: 'replication' },
  { page: 'Database', label: 'Database', icon: 'storage' },
  { page: 'Minute', label: 'Restore to any minute', icon: 'restore-to-any-minute' },
  { page: 'BreakGlass', label: 'Break-glass export', icon: 'break-glass-export', count: ['bgChanged', 'changed since the last file'] },
  { page: 'Keys', label: 'Keys', icon: 'keys' },
  { page: 'Maintenance', label: 'Maintenance mode', icon: 'wrench' },
  { page: 'Logs', label: 'Logs', icon: 'logs' },
];

const Badge = ({ v, count: [key, says] }: { v: ShellVals; count: [Count, string] }) =>
  v[key] ? (
    <span className="badge" aria-label={`${v[key]} ${says}`}>
      {v[key]}
    </span>
  ) : null;

const Item = ({ v, at, e }: { v: ShellVals; at: string; e: Entry }) => (
  <a href={'#' + e.page} aria-current={at === e.page ? 'page' : undefined} className="side-item">
    <Icon name={e.icon} />
    {e.label}
    {e.count ? <Badge v={v} count={e.count} /> : null}
  </a>
);

const Folded = ({ at, g }: { at: string; g: Group }) => {
  const here = g.entries.some(([p]) => p === at);
  return (
    <details className="grp" name="administration" open={here}>
      <summary className={here ? 'side-group here' : 'side-group'}>
        <Icon name={g.icon} />
        {g.group}
        <Icon name="chevron-right" size={18} className="chev push" />
      </summary>
      <div className="side-entries">
        {g.entries.map(([page, label]) => (
          <a key={page} href={'#' + page} aria-current={at === page ? 'page' : undefined} className="side-entry">
            {label}
          </a>
        ))}
      </div>
    </details>
  );
};

// 2.6e: the group Applications of the user menu: always open, its title opens the page that lists them
const Opened = ({ at, g }: { at: string; g: Group }) => (
  <div className="grp">
    <a href="#Applications" aria-current={at === 'Applications' ? 'page' : undefined} className="side-item">
      <Icon name={g.icon} />
      {g.group}
    </a>
    <div className="side-entries">
      {g.entries.map(([page, label]) => (
        <a key={page} href={'#' + page} aria-current={at === page ? 'page' : undefined} className="side-entry">
          {label}
        </a>
      ))}
    </div>
  </div>
);

// 2.6d: an admin sees all of Administration; someone whose group manages a menu, that menu's part only
const adminMenu = (v: ShellVals): (Entry | Group)[] =>
  v.isAdmin ? ADMIN : ADMIN.map((x) => ('group' in x ? { ...x, entries: x.entries.filter(([p]) => managesPage(p)) } : x)).filter((x) => ('group' in x ? x.entries.length > 0 : managesPage(x.page)));
// 2.6d: the menus given to this person's groups; the Red button first for the red team
const RED_BUTTON: Entry = { page: 'RedButton', label: 'Red button', icon: 'warning' };
// 2.6j (Jerem, 22 December 2026, 19:23): by alphabet
export const APPS: [page: string, label: string][] = [
  ['AiServices', 'AI'],
  ['BizApps', 'Business applications'],
  ['Databases', 'Databases'],
  ['DevOps', 'DevOps tools'], // 2.6j
  ['FileServers', 'Files'],
  ['Kubernetes', 'Kubernetes'],
  ['ObjectStores', 'Object storage'],
  ['Library', 'Software library'], // 2.6g
];
export const myApps = () => APPS.filter(([p]) => seesPage(p));
const userMenu = (v: ShellVals): (Entry | Group)[] => [
  ...(v.redMember ? [RED_BUTTON] : []),
  ...USER.flatMap((x): (Entry | Group)[] =>
    x.page === 'Applications' ? (myApps().length ? [{ group: 'Applications', icon: 'box' as IconName, entries: myApps() }] : []) : seesPage(x.page) ? [x] : [],
  ),
];

const Menu = ({ v, at, menu }: { v: ShellVals; at: string; menu: Area }) =>
  menu === 'admin' ? (
    <nav aria-label="Administration" className="col gap-4">
      {adminMenu(v).map((x) => ('group' in x ? <Folded key={x.group} at={at} g={x} /> : <Item key={x.page} v={v} at={at} e={x} />))}
    </nav>
  ) : (
    <nav aria-label={menu === 'maint' ? 'Maintenance' : 'Main'} className="col gap-4">
      {(menu === 'maint' ? MAINT : userMenu(v)).map((x) => ('group' in x ? <Opened key={x.group} at={at} g={x} /> : <Item key={x.page} v={v} at={at} e={x} />))}
    </nav>
  );

const Link = ({ page, icon, children }: { page: string; icon: IconName; children: ReactNode }) => (
  <a href={'#' + page} className="side-link">
    <Icon name={icon} />
    {children}
  </a>
);

const BANNER: Record<Area, string> = {
  user: '',
  business: '',
  admin: 'Admin area. Changes here apply to everyone.',
  maint: 'Maintenance area. Changes here apply to every server of IT Factory.',
};
const OWN = ['MyAdPassword', 'MyCode', 'MyText']; // the pages of the person: also for someone who has the Business right only

export interface ShellProps {
  area: Area;
  page: string; // the entry of the menu where the page is
  menu?: Area; // when it is not the one of the area
  banner?: boolean; // Admin area, Maintenance area
  v: ShellVals;
  children: ReactNode;
}
export function Shell({ area, page, menu = area, banner = false, v, children }: ShellProps) {
  const own = OWN.includes(page);
  return (
    <div className={`shell area-${area}`}>
      <div className="side">
        <div className="side-name">
          {v.app}
          {menu === 'admin' || menu === 'maint' ? <div className="side-area">{menu === 'admin' ? 'Administration' : 'Maintenance'}</div> : null}
        </div>
        {area === 'business' ? (
          <nav aria-label="Business" className="col gap-4">
            <a href="#Business" aria-current="page" className="side-item">
              <Icon name="business-view" />
              Business view
            </a>
            {v.backToApp ? (
              <a href="#Main" className="side-item back">
                Back to IT Factory
              </a>
            ) : null}
          </nav>
        ) : own && v.bizOnly ? (
          <nav aria-label="Business" className="col gap-4">
            <a href="#Business" className="side-item white">
              <Icon name="business-view" />
              Business view
            </a>
          </nav>
        ) : !own || v.backToApp ? (
          <Menu v={v} at={page} menu={menu} />
        ) : null}
        <div className="side-foot">
          {menu === 'user' && area !== 'business' && v.bizOn ? (
            <Link page="Business" icon="business-view">
              Business view
            </Link>
          ) : null}
          {(menu === 'user' || menu === 'maint') && area !== 'business' && v.isAdmin ? (
            <Link page="Settings" icon="settings">
              Administration
              <Badge v={v} count={['opsN', 'to approve']} />
            </Link>
          ) : (menu === 'user' || menu === 'maint') && area !== 'business' && v.adminHome ? (
            <Link page={v.adminHome} icon="settings">
              Administration
            </Link>
          ) : null}
          {(menu === 'user' || menu === 'admin') && area !== 'business' && v.mvOn ? (
            <Link page="Deployment" icon="maintenance">
              Maintenance
            </Link>
          ) : null}
          {menu === 'admin' || menu === 'maint' ? (
            <Link page="Main" icon="arrow-left">
              Back to {v.app}
            </Link>
          ) : null}
          <div className="side-who">
            {v.userName}
            <div className="fs-14">{v.roleLabel}</div>
            <div className="side-version">{v.version}</div>
          </div>
          {v.adMenu ? <Mine page="MyAdPassword" at={page} label="My AD password" /> : null}
          {v.codeMenu ? <Mine page="MyCode" at={page} label="Phone code" /> : null}
          <Mine page="MyText" at={page} label="Text size and font" />
          {v.demoMenu ? (
            <a href="/demo" onClick={v.openDemo} className="side-mine">
              Open the demo
            </a>
          ) : null}
          <a href="#Login" onClick={v.signOut} className="side-mine">
            Sign out
          </a>
        </div>
      </div>
      <main className="sheet">
        {banner ? (
          <>
            <div className="stripes" aria-hidden="true" />
            <div className="banner">
              <Icon name="warning" />
              {BANNER[area]}
            </div>
          </>
        ) : null}
        {children}
      </main>
    </div>
  );
}
const Mine = ({ page, at, label }: { page: string; at: string; label: string }) => (
  <a href={'#' + page} aria-current={at === page ? 'page' : undefined} className="side-mine">
    {label}
  </a>
);
