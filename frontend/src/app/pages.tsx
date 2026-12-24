// The pages, each in a file of its own that the browser reads the first time the page is opened, then keeps.
import { Component, Fragment, type ComponentType, type ReactNode } from 'react';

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
  DevOps: () => import('../pages/DevOps').then((m) => m.DevOps), // 2.6j
  IconAdmin: () => import('../pages/IconAdmin').then((m) => m.IconAdmin), // 2.6j
  Library: () => import('../pages/Library').then((m) => m.Library), // 2.6g
  LibraryBuild: () => import('../pages/LibraryBuild').then((m) => m.LibraryBuild), // 2.6g
  LibraryAdmin: () => import('../pages/LibraryAdmin').then((m) => m.LibraryAdmin), // 2.6g
  Kubernetes: () => import('../pages/Kubernetes').then((m) => m.Kubernetes), // 2.7a
  KubeAdmin: () => import('../pages/KubeAdmin').then((m) => m.KubeAdmin), // 2.7b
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
  Live: () => import('../pages/Live').then((m) => m.Live), // 2.7c
  LiveAdmin: () => import('../pages/LiveAdmin').then((m) => m.LiveAdmin),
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
  AdReset: () => import('../pages/AdReset').then((m) => m.AdReset),
  FreeSubnets: () => import('../pages/FreeSubnets').then((m) => m.FreeSubnets),
  DemandForms: () => import('../pages/DemandForms').then((m) => m.DemandForms),
  MyText: () => import('../pages/MyText').then((m) => m.MyText),
  MyAdPassword: () => import('../pages/MyAdPassword').then((m) => m.MyAdPassword),
  AdPasswords: () => import('../pages/AdPasswords').then((m) => m.AdPasswords),
  PrismPasswords: () => import('../pages/PrismPasswords').then((m) => m.PrismPasswords),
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

// After an update the files have new names: a tab that was open before asks for one that is gone, and reads the new version.
// 2.6f (Jerem, 22 December 2026, 06:52: a dark page on Certificates): once a minute at most; else the page says so, with Reload, never an empty screen.
const AGAIN = 'it-factory-read-again';
const failed = new Map<string, string>(); // a page whose file did not come, and why
function readAgain(): boolean {
  try {
    if (Date.now() - Number(sessionStorage.getItem(AGAIN) || 0) < 60_000) return false;
    sessionStorage.setItem(AGAIN, String(Date.now()));
  } catch (e) {
    return false;
  }
  location.reload();
  return true;
}

export async function openPage(p: string) {
  if (here.has(p) || !isPage(p)) return;
  try {
    here.set(p, await FILES[p]());
    failed.delete(p);
  } catch (e) {
    if (!here.has(p)) failed.set(p, e instanceof Error ? e.message : String(e));
  }
}

const BOX = { maxWidth: 560, margin: '0 24px', padding: '28px 30px', borderRadius: 16, background: '#ffffff', color: '#1f2430', font: "400 16px/1.5 'Onest','Segoe UI',sans-serif" } as const;

function Stopped({ title, text, why, again }: { title: string; text: string; why: string; again?: () => void }) {
  return (
    <div className="wait" role="alert">
      <div style={BOX}>
        <h1 style={{ margin: '0 0 8px', fontSize: 22 }}>{title}</h1>
        <p style={{ margin: '0 0 12px' }}>{text}</p>
        {why ? <p style={{ margin: '0 0 18px', fontSize: 13, color: '#55607f', wordBreak: 'break-word' }}>{why}</p> : null}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          <button type="button" className="btn dark" onClick={() => location.reload()}>
            Reload
          </button>
          {again ? (
            <button type="button" className="btn" onClick={again}>
              Try again
            </button>
          ) : null}
          <a href="#" className="btn" style={{ textDecoration: 'none' }} onClick={() => setTimeout(() => location.reload())}>
            Home page
          </a>
        </div>
      </div>
    </div>
  );
}

// A page that breaks while it is drawn says so, with Reload, in place of an empty screen
// 2.6f: drawn again once by itself first (an extension that wrote into the page is gone then), then it says so
class Kept extends Component<{ page: string; children: ReactNode }, { why: string; n: number }> {
  state = { why: '', n: 0 };
  last = 0;
  static getDerivedStateFromError(e: unknown) {
    return { why: e instanceof Error ? e.message : String(e) };
  }
  componentDidCatch(e: unknown) {
    console.error('IT Factory, page ' + this.props.page, e);
    if (Date.now() - this.last > 10_000) {
      this.last = Date.now();
      this.setState({ why: '', n: this.state.n + 1 });
    }
  }
  render() {
    if (this.state.why)
      return <Stopped title="This page stopped" text="Something on this page went wrong while it was drawn. Reload it; if it comes back, send this line to your admin." why={this.state.why} />;
    return <Fragment key={this.state.n}>{this.props.children}</Fragment>;
  }
}

// The page, or a word while its file comes: then draw() draws it
export function thePage(p: string, key: string, draw: () => void) {
  const Page = here.get(p);
  if (Page)
    return (
      <Kept key={key} page={p}>
        <Page page={p} />
      </Kept>
    );
  if (failed.has(p)) {
    if (readAgain()) return <div className="wait">Opening</div>;
    return (
      <Stopped
        title="This page cannot be opened"
        text="Its file did not come. IT Factory was perhaps updated since this tab opened, or the network dropped: Reload reads the new version."
        why={failed.get(p) || ''}
        again={() => {
          failed.delete(p);
          draw();
        }}
      />
    );
  }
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
