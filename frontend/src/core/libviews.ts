import type { LibFile } from './library';

// 2.7b: the files of a distribution, one line for each version, its kinds side by side. The three kinds are always there; another one only when a file has it.
export interface Row {
  version: string;
  by: Record<string, LibFile[]>;
}
const KINDS = [
  { key: 'ISO', label: 'ISO' },
  { key: 'Disk image', label: 'Disk image (qcow2)' },
  { key: 'OVA', label: 'OVA' },
];
export function cells(files: LibFile[]): { kinds: { key: string; label: string }[]; rows: Row[] } {
  const more = [...new Set(files.map((f) => f.kind))].filter((k) => !KINDS.some((x) => x.key === k)).sort(),
    versions = [...new Set(files.map((f) => f.version))].sort((a, b) => b.localeCompare(a, undefined, { numeric: true }));
  return {
    kinds: [...KINDS, ...more.map((k) => ({ key: k, label: k }))],
    rows: versions.map((v) => {
      const by: Record<string, LibFile[]> = {};
      for (const f of files) if (f.version === v) (by[f.kind] ||= []).push(f);
      return { version: v, by };
    }),
  };
}
