import { api } from '../../client';
import { gmCreditsApi } from '../gmCredits';

jest.mock('../../client', () => ({
  api: {
    get: jest.fn(() => Promise.resolve({ data: null, error: null })),
    post: jest.fn(() => Promise.resolve({ data: null, error: null })),
    patch: jest.fn(() => Promise.resolve({ data: null, error: null })),
  },
}));

describe('gmCreditsApi', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('encodes organization id for my overview', async () => {
    await gmCreditsApi.myOverview('org/special?id');
    expect(api.get).toHaveBeenCalledWith(
      '/api/v1/users/me/gm-credits?organization_id=org%2Fspecial%3Fid'
    );
  });

  it('encodes organization id for create redemption', async () => {
    await gmCreditsApi.createRedemption('abc', { store_id: 's', amount: 1 });
    expect(api.post).toHaveBeenCalledWith(
      '/api/v1/users/me/gm-credits/redemptions?organization_id=abc',
      { store_id: 's', amount: 1 }
    );
  });
});