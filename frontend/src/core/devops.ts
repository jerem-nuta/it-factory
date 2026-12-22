// 2.6j: what /api/devops and /api/icons say (itfactory/devops.py, icons.py).
export type ToolState = 'up' | 'warn' | 'down' | 'link' | 'todo';
export interface DevKind {
  key: string;
  label: string;
  group: string;
  about: string;
  reads: boolean;
  adds: string;
}
export interface DevAccount {
  id: string;
  name: string;
  label: string;
  ask: boolean;
}
export interface DevJob {
  id: number;
  name: string;
  st: string;
  at: string;
  s: number;
  by: string;
}
export interface DevTool {
  id: string;
  key: string;
  name: string;
  url: string;
  about: string;
  sso: boolean;
  on: boolean;
  env: string;
  st: ToolState;
  why: string;
  ver: string;
  at: string;
  since: string;
  cert: { until?: string; issuer?: string; days?: number };
  facts: [string, string][];
  account: DevAccount | null;
  comp: { id: string; name: string } | null;
  templates: number;
  last: DevJob | null;
  groups?: string[]; // these two for who manages the menu
  reader?: DevAccount | null;
}
export interface DevOne extends DevTool {
  lists: { templates?: { id: number; name: string; desc: string; on: string; st: string; at: string }[]; jobs?: DevJob[] };
}
export interface DevTools {
  manage: boolean;
  every: number;
  groups: Record<string, string>;
  kinds: DevKind[];
  tools: DevTool[];
  cli: { key: string; label: string; about: string; files: number; ver: string }[];
}
export interface DevIcon {
  key: string;
  label: string;
  group: string;
  hash: string;
  file: string;
  at: string;
}

export const host = (url: string): string => url.replace(/^https:\/\//, '');

/** The icon keys of the database engines, as icons.ENGINES on the server. */
export const ENGINES: Record<string, string> = { postgresql: 'PostgreSQL', mysql: 'MySQL', mariadb: 'MariaDB', mongodb: 'MongoDB', oracle: 'Oracle', sqlserver: 'SQL Server' };
/** NDB says postgres_database; the icon is postgresql. */
export const engineIcon = (id: string): string => Object.keys(ENGINES).find((k) => id.replace(/[^a-z]/g, '').startsWith(k.replace('postgresql', 'postgres'))) || '';
