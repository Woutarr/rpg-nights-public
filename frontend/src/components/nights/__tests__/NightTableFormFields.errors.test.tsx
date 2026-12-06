import { render, screen } from '@testing-library/react';
import {
  NightTableFormFields,
  type NightTableFormValues,
} from '../NightTableFormFields';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/lib/api', () => ({
  nightsApi: { searchGameSystems: jest.fn().mockResolvedValue({ data: [] }) },
}));

const baseValues: NightTableFormValues = {
  title: 'Test',
  gameSystemName: 'D&D',
  language: 'nl',
  maxPlayers: 5,
  useMinPlayers: true,
  minPlayers: 8,
  useAgeLimit: false,
  minAge: '',
  useMaxAge: false,
  maxAge: '',
  description: '',
};

describe('NightTableFormFields field errors', () => {
  it('marks max and min player inputs invalid when errors are provided', () => {
    render(
      <NightTableFormFields
        values={baseValues}
        onChange={jest.fn()}
        fieldErrors={{
          maxPlayers: 'maxPlayersRequired',
          minPlayers: 'minPlayersExceedsMax',
        }}
      />
    );

    expect(screen.getByLabelText('maxPlayers')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByLabelText('minPlayers')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByText('maxPlayersRequired')).toBeInTheDocument();
    expect(screen.getByText('minPlayersExceedsMax')).toBeInTheDocument();
  });
});