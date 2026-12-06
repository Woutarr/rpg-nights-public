import { render, screen } from '@testing-library/react';
import { NightTableCoverFields } from '../NightTableCoverFields';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/lib/api', () => ({
  nightsApi: {
    uploadNightTableImage: jest.fn(),
    deleteNightTableImage: jest.fn(),
    setNightTableImageUrl: jest.fn(),
  },
}));

describe('NightTableCoverFields', () => {
  it('shows suggest checkbox when there is no catalog image and a custom cover', () => {
    render(
      <NightTableCoverFields
        tableId="table-1"
        gameSystemImageUrl={null}
        tableImageUrl="https://example.com/cover.png"
      />
    );
    expect(screen.getByRole('checkbox', { name: /sessionCoverSuggestDefault/ })).toBeInTheDocument();
  });

  it('hides suggest checkbox when the game system already has a catalog image', () => {
    render(
      <NightTableCoverFields
        tableId="table-1"
        gameSystemImageUrl="/game-systems/dnd.png"
        tableImageUrl="https://example.com/cover.png"
      />
    );
    expect(
      screen.queryByRole('checkbox', { name: /sessionCoverSuggestDefault/ })
    ).not.toBeInTheDocument();
  });
});