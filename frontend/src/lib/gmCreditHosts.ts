import type { GmCreditHostSummary } from '@/lib/api/endpoints/gmCredits';
import { downloadCsvContent, rowsToCsvContent } from '@/lib/csv';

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

export function gmCreditHostsCsvContent(hosts: GmCreditHostSummary[]): string {
  return rowsToCsvContent(
    ['host', 'email', 'available', 'reserved', 'pending_requests'],
    hosts.map((host) => [
      hostDisplayName(host),
      host.email,
      host.available,
      host.reserved,
      host.pending_requested_count,
    ])
  );
}

export function downloadGmCreditHostsCsv(hosts: GmCreditHostSummary[]): void {
  downloadCsvContent(gmCreditHostsCsvContent(hosts), 'gm-credits.csv');
}