// 2.6d: the menus by group. The level of each menu comes from the server (S.menus.mine); this file says which page is in which menu.
import { S } from './state';

// the pages of each menu of the user area, and the part of Administration that Manages opens
export const MENU_PAGES: Record<string, string[]> = {
  environments: ['Environments'],
  map: ['DepMap'],
  security: ['Security'],
  recovery: ['Recovery'],
  backups: ['Backups'],
  storage: ['Storage'],
  live: ['Live'], // 2.7c
  network: ['Network', 'SubnetAsk'],
  booking: ['Bookings'],
  secrets: ['MySecrets'],
  clouds: ['MyClouds'],
  databases: ['Databases', 'NewDatabase'], // 2.6e, Applications
  kubernetes: ['Kubernetes'],
  objects: ['ObjectStores'],
  files: ['FileServers'],
  ai: ['AiServices'],
  apps: ['BizApps'],
  devops: ['DevOps'], // 2.6j
  library: ['Library', 'LibraryBuild'], // 2.6g
};
export const MENU_ADMIN: Record<string, string[]> = {
  map: ['Places'],
  network: ['NetAdmin', 'SubnetEdit', 'SubnetImport', 'FreeSubnets', 'Dns', 'Vpcs'],
  booking: ['ClusterDeploy'],
  clouds: ['Clouds'],
  library: ['LibraryAdmin'], // 2.6g
  devops: ['IconAdmin'], // 2.6j
  live: ['LiveAdmin'], // 2.7c
};

export function menuOf(page: string): string {
  return Object.keys(MENU_PAGES).find((k) => MENU_PAGES[k].includes(page)) || '';
}
export function adminMenuOf(page: string): string {
  return Object.keys(MENU_ADMIN).find((k) => MENU_ADMIN[k].includes(page)) || '';
}
const level = (k: string) => (S.menus && S.menus.mine && S.menus.mine[k]) || 'sees';

// a page of the user area this person may open
export function seesPage(page: string): boolean {
  const k = menuOf(page);
  return !k || level(k) !== 'hidden';
}
// a page of Administration that a person who is not admin opens, because their group manages its menu
export function managesPage(page: string): boolean {
  const k = adminMenuOf(page);
  return !!k && level(k) === 'manages';
}
// the menus this person manages, which have a part of Administration
export function managed(): string[] {
  return S.role === 'Admin' ? [] : Object.keys(MENU_ADMIN).filter((k) => level(k) === 'manages');
}
// the menu a hidden page belongs to, or ''
export function hiddenMenu(page: string): string {
  const k = menuOf(page);
  return k && level(k) === 'hidden' ? k : '';
}
