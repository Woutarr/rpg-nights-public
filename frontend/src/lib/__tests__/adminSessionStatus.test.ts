import { allowedStatusTransitions } from '../adminSessionStatus';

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