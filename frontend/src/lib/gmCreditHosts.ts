import type { GmCreditHostSummary } from '@/lib/api/endpoints/gmCredits';

export type GmCreditHostSortKey =
  | 'host'
  | 'email'
  | 'available'
  | 'reserved'
  | 'pending_requested_count';

export function hostDisplayName(host: GmCreditHostSummary): string {
  return (host.full_name?.trim() || host.email).trim();
}

export function filterGmCreditHostsBySearch(
  hosts: GmCreditHostSummary[],
  query: string
): GmCreditHostSummary[] {
  const needle = query.trim().toLowerCase();
  if (!needle) return hosts;
  return hosts.filter((host) => {
    const name = hostDisplayName(host).toLowerCase();
    const email = host.email.toLowerCase();
    return name.includes(needle) || email.includes(needle);
  });
}

function compareStrings(a: string, b: string): number {
  return a.localeCompare(b, undefined, { sensitivity: 'base' });
}

function sortValue(host: GmCreditHostSummary, key: GmCreditHostSortKey): string | number {
  switch (key) {
    case 'host':
      return hostDisplayName(host);
    case 'email':
      return host.email;
    case 'available':
      return host.available;
    case 'reserved':
      return host.reserved;
    case 'pending_requested_count':
      return host.pending_requested_count;
    default:
      return hostDisplayName(host);
  }
}

export function sortGmCreditHosts(
  hosts: GmCreditHostSummary[],
  sort: string
): GmCreditHostSummary[] {
  const descending = sort.startsWith('-');
  const key = (descending ? sort.slice(1) : sort) as GmCreditHostSortKey;
  const copy = [...hosts];
  copy.sort((a, b) => {
    const va = sortValue(a, key);
    const vb = sortValue(b, key);
    let cmp: number;
    if (typeof va === 'number' && typeof vb === 'number') {
      cmp = va - vb;
    } else {
      cmp = compareStrings(String(va), String(vb));
    }
    return descending ? -cmp : cmp;
  });
  return copy;
}

export function paginateGmCreditHosts<T>(
  rows: T[],
  skip: number,
  pageSize: number
): T[] {
  return rows.slice(skip, skip + pageSize);
}

function csvEscape(value: string): string {
  if (/[",\n\r]/.test(value)) {
    return `"${value.replace(/"/g, '""')}"`;
  }
  return value;
}

export function gmCreditHostsCsvContent(hosts: GmCreditHostSummary[]): string {
  const lines = [
    'host,email,available,reserved,pending_requests',
    ...hosts.map((host) =>
      [
        csvEscape(hostDisplayName(host)),
        csvEscape(host.email),
        String(host.available),
        String(host.reserved),
        String(host.pending_requested_count),
      ].join(',')
    ),
  ];
  return '\ufeff' + lines.join('\n');
}

export function gmCreditHostsCsvBytes(hosts: GmCreditHostSummary[]): Blob {
  return new Blob([gmCreditHostsCsvContent(hosts)], { type: 'text/csv;charset=utf-8' });
}

export function downloadGmCreditHostsCsv(hosts: GmCreditHostSummary[]): void {
  const blob = gmCreditHostsCsvBytes(hosts);
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = 'gm-credits.csv';
  anchor.click();
  URL.revokeObjectURL(url);
}