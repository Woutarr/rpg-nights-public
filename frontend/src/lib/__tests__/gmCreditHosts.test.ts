import type { GmCreditHostSummary } from '@/lib/api/endpoints/gmCredits';
import {
  filterGmCreditHostsBySearch,
  gmCreditHostsCsvContent,
  sortGmCreditHosts,
} from '../gmCreditHosts';

function host(partial: Partial<GmCreditHostSummary> & Pick<GmCreditHostSummary, 'user_id'>): GmCreditHostSummary {
  return {
    user_id: partial.user_id,
    full_name: partial.full_name ?? null,
    email: partial.email ?? 'user@example.com',
    available: partial.available ?? 0,
    reserved: partial.reserved ?? 0,
    pending_requested_count: partial.pending_requested_count ?? 0,
    open_request: partial.open_request ?? null,
  };
}

describe('gmCreditHosts', () => {
  const hosts: GmCreditHostSummary[] = [
    host({
      user_id: '1',
      full_name: 'Alice GM',
      email: 'alice@example.com',
      available: 3,
    }),
    host({
      user_id: '2',
      full_name: 'Bob Host',
      email: 'bob@example.com',
      available: 10,
    }),
  ];

  it('filters hosts by name case-insensitively', () => {
    const result = filterGmCreditHostsBySearch(hosts, 'alice');
    expect(result).toHaveLength(1);
    expect(result[0].user_id).toBe('1');
  });

  it('filters hosts by email', () => {
    const result = filterGmCreditHostsBySearch(hosts, 'BOB@');
    expect(result).toHaveLength(1);
    expect(result[0].user_id).toBe('2');
  });

  it('sorts available credits descending', () => {
    const result = sortGmCreditHosts(hosts, '-available');
    expect(result.map((h) => h.user_id)).toEqual(['2', '1']);
  });

  it('builds CSV with header and one row', () => {
    const text = gmCreditHostsCsvContent([hosts[0]]);
    expect(text).toContain('host,email,available,reserved,pending_requests');
    expect(text).toContain('Alice GM,alice@example.com,3,0,0');
    expect(text.charCodeAt(0)).toBe('\ufeff'.charCodeAt(0));
  });
});