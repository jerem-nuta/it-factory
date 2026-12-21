// The pages, each in a file of its own that the browser reads the first time the page is opened, then keeps.
import type { ComponentType } from 'react';

export interface PageProps {
  page: string;
}
type Page = ComponentType<PageProps>;

const FILES = {
  Security: () => import('../pages/Security').then((m) => m.Security),
  Menus: () => import('../pages/Menus').then((m) => m.Menus), // 2.6d
  Hidden: () => import('../pages/Hidden').then((m) => m.Hidden),
  Applications: () => import('../pages/AppList').then((m) => m.AppList), // 2.6e
  Databases: () => import('../pages/AppList').then((m) => m.AppList), // 2.6e
  NewDatabase: () => import('../pages/NewDatabase').then((m) => m.NewDatabase), // 2.6e
  DbAdmin: () => import('../pages/DbAdmin').then((m) => m.DbAdmin), // 2.6e
  Kubernetes: () => import('../pages/AppList').then((m) => m.AppList), // 2.6e
  ObjectStores: () => import('../pages/AppList').then((m) => m.AppList), // 2.6e
  FileServers: () => import('../pages/AppList').then((m) => m.AppList), // 2.6e
  AiServices: () => import('../pages/AppList').then((m) => m.AppList), // 2.6e
  BizApps: () => import('../pages/AppList').then((m) => m.AppList), // 2.6e
  RedTeam: () => import('../pages/RedTeam').then((m) => m.RedTeam),
  RedButton: () => import('../pages/RedButton').then((m) => m.RedButton),
  Operations: () => import('../pages/Operations').then((m) => m.Operations),
  Places: () => import('../pages/Places').then((m) => m.Places),
  Clouds: () => import('../pages/Clouds').then((m) => m.Clouds),
  MyClouds: () => import('../pages/MyClouds').then((m) => m.MyClouds),
  CheckFile: () => import('../pages/CheckFile').then((m) => m.CheckFile),
  BreakGlass: () => import('../pages/BreakGlass').then((m) => m.BreakGlass),
  Keys: () => import('../pages/Keys').then((m) => m.Keys),
  Minute: () => import('../pages/Minute').then((m) => m.Minute),
  Business: () => import('../pages/Business').then((m) => m.Business),
  Storage: () => import('../pages/Storage').then((m) => m.Storage),
  Backups: () => import('../pages/Backups').then((m) => m.Backups),
  Recovery: () => import('../pages/Recovery').then((m) => m.Recovery),
  Deployment: () => import('../pages/Deployment').then((m) => m.Deployment),
  Logs: () => import('../pages/Logs').then((m) => m.Logs),
  FirstStart: () => import('../pages/FirstStart').then((m) => m.FirstStart),
  MaintAdmins: () => import('../pages/MaintAdmins').then((m) => m.MaintAdmins),
  MaintLocked: () => import('../pages/MaintLocked').then((m) => m.MaintLocked),
  Addons: () => import('../pages/Addons').then((m) => m.Addons),
  Demands: () => import('../pages/Demands').then((m) => m.Demands),
  SubnetAsk: () => import('../pages/SubnetAsk').then((m) => m.SubnetAsk),
  OpsAsk: () => import('../pages/OpsAsk').then((m) => m.OpsAsk),
  FreeSubnets: () => import('../pages/FreeSubnets').then((m) => m.FreeSubnets),
  DemandForms: () => import('../pages/DemandForms').then((m) => m.DemandForms),
  MyText: () => import('../pages/MyText').then((m) => m.MyText),
  MyAdPassword: () => import('../pages/MyAdPassword').then((m) => m.MyAdPassword),
  AdPasswords: () => import('../pages/AdPasswords').then((m) => m.AdPasswords),
  ClusterDeploy: () => import('../pages/ClusterDeploy').then((m) => m.ClusterDeploy),
  ClusterNet: () => import('../pages/ClusterNet').then((m) => m.ClusterNet),
  Bookings: () => import('../pages/Bookings').then((m) => m.Bookings),
  Licences: () => import('../pages/Licences').then((m) => m.Licences),
  Vpcs: () => import('../pages/Vpcs').then((m) => m.Vpcs),
  Monitoring: () => import('../pages/Monitoring').then((m) => m.Monitoring),
  Dns: () => import('../pages/Dns').then((m) => m.Dns),
  MyCode: () => import('../pages/MyCode').then((m) => m.MyCode),
  Code: () => import('../pages/Code').then((m) => m.Code),
  Notice: () => import('../pages/Notice').then((m) => m.Notice),
  ClusterNew: () => import('../pages/ClusterNew').then((m) => m.ClusterNew),
  Updates: () => import('../pages/Updates').then((m) => m.Updates),
  Categories: () => import('../pages/NameList').then((m) => m.NameList),
  Types: () => import('../pages/NameList').then((m) => m.NameList),
  SubnetImport: () => import('../pages/SubnetImport').then((m) => m.SubnetImport),
  Approvals: () => import('../pages/Approvals').then((m) => m.Approvals),
  Teams: () => import('../pages/Teams').then((m) => m.Teams),
  Projects: () => import('../pages/Projects').then((m) => m.Projects),
  DepMap: () => import('../pages/DepMap').then((m) => m.DepMap),
  CompPage: () => import('../pages/CompPage').then((m) => m.CompPage),
  CompAdmin: () => import('../pages/CompAdmin').then((m) => m.CompAdmin),
  CompEdit: () => import('../pages/CompEdit').then((m) => m.CompEdit),
  Export: () => import('../pages/Export').then((m) => m.Export),
  ApiForms: () => import('../pages/ApiForms').then((m) => m.ApiForms),
  FormEdit: () => import('../pages/FormEdit').then((m) => m.FormEdit),
  FormRun: () => import('../pages/FormRun').then((m) => m.FormRun),
  Network: () => import('../pages/Network').then((m) => m.Network),
  NetAdmin: () => import('../pages/NetAdmin').then((m) => m.NetAdmin),
  SubnetEdit: () => import('../pages/SubnetEdit').then((m) => m.SubnetEdit),
  MySubnet: () => import('../pages/SubnetEdit').then((m) => m.SubnetEdit),
  Maintenance: () => import('../pages/Maintenance').then((m) => m.Maintenance),
  Database: () => import('../pages/Database').then((m) => m.Database),
  Replication: () => import('../pages/Replication').then((m) => m.Replication),
  General: () => import('../pages/General').then((m) => m.General),
  Main: () => import('../pages/Main').then((m) => m.Main),
  Environments: () => import('../pages/Environments').then((m) => m.Environments),
  Certificates: () => import('../pages/Certificates').then((m) => m.Certificates),
  MySecrets: () => import('../pages/MySecrets').then((m) => m.MySecrets),
  Login: () => import('../pages/Login').then((m) => m.Login),
  Settings: () => import('../pages/Settings').then((m) => m.Settings),
  Connection: () => import('../pages/Connection').then((m) => m.Connection),
  Groups: () => import('../pages/Groups').then((m) => m.Groups),
  CertAdmin: () => import('../pages/CertAdmin').then((m) => m.CertAdmin),
  EditAccount: () => import('../pages/EditAccount').then((m) => m.EditAccount),
  Activity: () => import('../pages/Activity').then((m) => m.Activity),
} satisfies Record<string, () => Promise<Page>>;
export type PageName = keyof typeof FILES;

const here = new Map<string, Page>();
export const isPage = (p: string): p is PageName => Object.hasOwn(FILES, p);
export const isOpen = (p: string) => here.has(p);

// After an update the files have new names: a tab that was open before asks for one that is gone, and reads the new version once.
const AGAIN = 'it-factory-read-again';
function readAgain() {
  try {
    if (sessionStorage.getItem(AGAIN)) return;
    sessionStorage.setItem(AGAIN, '1');
  } catch (e) {
    return;
  }
  location.reload();
}

export async function openPage(p: string) {
  if (here.has(p) || !isPage(p)) return;
  try {
    here.set(p, await FILES[p]());
    sessionStorage.removeItem(AGAIN);
  } catch (e) {
    if (!here.has(p)) readAgain();
  }
}

// The page, or a word while its file comes: then draw() draws it
export function thePage(p: string, key: string, draw: () => void) {
  const Page = here.get(p);
  if (Page) return <Page key={key} page={p} />;
  openPage(p).then(draw);
  return <div className="wait">Opening</div>;
}

// When nothing else happens: the other pages, one after the other, so each opens at once
export function readAhead() {
  const left = Object.keys(FILES).filter((p) => !here.has(p));
  const idle = window.requestIdleCallback ?? ((f: () => void) => setTimeout(f, 200));
  const next = () => {
    const p = left.shift();
    if (p) idle(() => openPage(p).then(next));
  };
  setTimeout(next, 1500);
}
