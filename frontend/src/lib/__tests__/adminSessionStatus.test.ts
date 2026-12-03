import {
  ADMIN_SESSION_ATTENTION_PRESETS,
  ADMIN_TABLE_STATUS_FILTER_VALUES,
  allowedStatusTransitions,
} from '../adminSessionStatus';

describe('ADMIN_TABLE_STATUS_FILTER_VALUES', () => {
  it('includes every night table lifecycle status', () => {
    expect(ADMIN_TABLE_STATUS_FILTER_VALUES).toEqual([
      '',
      'DRAFT',
      'PUBLISHED',
      'SESSION_COMPLETED',
      'COMPLETED',
      'CANCELLED',
      'ARCHIVED',
    ]);
  });
});

describe('ADMIN_SESSION_ATTENTION_PRESETS', () => {
  it('excludes duplicate cancelled preset', () => {
    expect(ADMIN_SESSION_ATTENTION_PRESETS).toEqual(['', 'unpaid', 'started']);
  });
});

describe('allowedStatusTransitions', () => {
  it('lists next statuses for published tables', () => {
    expect(allowedStatusTransitions('PUBLISHED')).toEqual([
      'SESSION_COMPLETED',
      'COMPLETED',
      'CANCELLED',
    ]);
  });

  it('offers restore target when cancelled', () => {
    expect(allowedStatusTransitions('CANCELLED', 'DRAFT', true)).toEqual(['DRAFT']);
    expect(allowedStatusTransitions('CANCELLED', 'DRAFT', false)).toEqual([]);
  });
});