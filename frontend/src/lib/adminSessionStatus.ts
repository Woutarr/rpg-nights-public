/** Status values that have `admin.sessions.statusChangeHint.*` copy. */
export const STATUS_CHANGE_HINT_TARGETS = new Set([
  'DRAFT',
  'PUBLISHED',
  'SESSION_COMPLETED',
  'COMPLETED',
  'ARCHIVED',
  'CANCELLED',
]);

/** Allowed admin status transitions (mirrors backend NightService.admin_set_table_status). */
export function allowedStatusTransitions(
  current: string,
  statusBeforeCancel?: string | null,
  canRestore?: boolean
): string[] {
  if (current === 'CANCELLED' && canRestore && statusBeforeCancel) {
    return [statusBeforeCancel];
  }
  const map: Record<string, string[]> = {
    DRAFT: ['PUBLISHED', 'CANCELLED'],
    PUBLISHED: ['SESSION_COMPLETED', 'COMPLETED', 'CANCELLED'],
    SESSION_COMPLETED: ['COMPLETED', 'PUBLISHED'],
    COMPLETED: ['SESSION_COMPLETED', 'ARCHIVED'],
    ARCHIVED: ['COMPLETED'],
  };
  return map[current] ?? [];
}

export function statusBadgeVariant(
  status: string
): 'default' | 'primary' | 'success' | 'warning' | 'danger' | 'secondary' {
  switch (status) {
    case 'PUBLISHED':
      return 'primary';
    case 'COMPLETED':
      return 'success';
    case 'SESSION_COMPLETED':
      return 'warning';
    case 'CANCELLED':
      return 'danger';
    case 'ARCHIVED':
      return 'secondary';
    default:
      return 'default';
  }
}