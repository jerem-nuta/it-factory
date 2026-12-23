// The frame of every page: the menu of its area on the left, the page on the right. The menu is written here, once (until 2.5f: in each page).
import { type MouseEvent, type ReactNode, useEffect, useState } from 'react';
import { Icon, type IconName } from '../core/icons';
import { managesPage, seesPage } from '../core/menus';
import { ADMIN, APPS, type Count, type Entry, type Group, type Line, MAINT, USER, mine, waiting } from '../core/nav';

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

// 2.7a: a group is closed until it is pressed, or until one of its pages is open; the browser closes the others (details of one name)
const Folded = ({ v, at, g }: { v: ShellVals; at: string; g: Group }) => {
  const here = g.entries.some((x) => x.page === at),
    { n, says } = waiting(g, v);
  return (
    <details className="grp" name="menu" open={here}>
      <summary className={here ? 'side-group here' : 'side-group'}>
        <Icon name={g.icon} />
        <span className="grow">{g.group}</span>
        {n ? (
          <span className="badge sum" aria-label={says}>
            {n}
          </span>
        ) : null}
        <Icon name="chevron-right" size={18} className="chev" />
      </summary>
      <div className="side-entries">
        {g.entries.map((x) => (
          <a key={x.page} href={'#' + x.page} aria-current={at === x.page ? 'page' : undefined} className="side-entry">
            {x.label}
            {x.count ? <Badge v={v} count={x.count} /> : null}
          </a>
        ))}
      </div>
    </details>
  );
};

export const myApps = (): [page: string, label: string][] => APPS.filter((x) => seesPage(x.page)).map((x) => [x.page, x.label]);
// 2.6d: the menus given to this person's groups, the Red button first for the red team; an admin sees all of Administration, someone whose group manages a menu, that part only
const RED_BUTTON: Entry = { page: 'RedButton', label: 'Red button', icon: 'warning' };
const linesOf = (v: ShellVals, menu: Area): Line[] =>
  menu === 'admin' ? mine(ADMIN, v.isAdmin ? () => true : managesPage) : menu === 'maint' ? MAINT : [...(v.redMember ? [RED_BUTTON] : []), ...mine(USER, seesPage)];

const Menu = ({ v, at, lines, label }: { v: ShellVals; at: string; lines: Line[]; label: string }) => (
  <nav aria-label={label} className="col gap-4">
    {lines.map((x) => ('group' in x ? <Folded key={x.group} v={v} at={at} g={x} /> : <Item key={x.page} v={v} at={at} e={x} />))}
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
  const own = OWN.includes(page),
    [open, setOpen] = useState(false), // on a phone the page comes first, and the menu is behind a button
    lines = linesOf(v, menu),
    waits = lines.reduce((n, x) => n + ('group' in x ? waiting(x, v).n : x.count ? Number(v[x.count[0]]) : 0), 0);
  useEffect(() => {
    const shut = () => setOpen(false);
    window.addEventListener('hashchange', shut);
    return () => window.removeEventListener('hashchange', shut);
  }, []);
  return (
    <div className={`shell area-${area}`}>
      <div className={open ? 'side open' : 'side'}>
        <div className="side-top">
          <div className="side-name">
            {v.app}
            {menu === 'admin' || menu === 'maint' ? <div className="side-area">{menu === 'admin' ? 'Administration' : 'Maintenance'}</div> : null}
          </div>
          {waits ? (
            <span className="badge side-n" aria-label={`${waits} waiting`}>
              {waits}
            </span>
          ) : null}
          <button type="button" className="side-menu" aria-expanded={open} aria-controls="side-rest" onClick={() => setOpen(!open)}>
            {open ? 'Close' : 'Menu'}
          </button>
        </div>
        <div id="side-rest" className="side-rest">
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
            <Menu v={v} at={page} lines={lines} label={menu === 'admin' ? 'Administration' : menu === 'maint' ? 'Maintenance' : 'Main'} />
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
            <details className="side-mines" open={own}>
              <summary className="side-who">
                <span className="grow min-0">
                  {v.userName}
                  <span className="block fs-14">{v.roleLabel}</span>
                </span>
                <Icon name="chevron-right" size={18} className="chev" />
              </summary>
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
            </details>
            <div className="side-version">{v.version}</div>
          </div>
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
