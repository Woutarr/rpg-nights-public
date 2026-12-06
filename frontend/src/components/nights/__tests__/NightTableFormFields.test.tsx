import { render, screen, fireEvent } from '@testing-library/react';
import {
  NightTableFormFields,
  NightTableFormValues,
} from '../NightTableFormFields';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@/lib/api', () => ({
  nightsApi: { searchGameSystems: jest.fn().mockResolvedValue({ data: [] }) },
}));

jest.mock('../RichTextEditor', () => ({
  RichTextEditor: ({
    label,
    onChange,
  }: {
    label: string;
    onChange: (v: string) => void;
  }) => (
    <textarea aria-label={label} onChange={(e) => onChange(e.target.value)} />
  ),
}));

const baseValues: NightTableFormValues = {
  title: 'Test',
  gameSystemName: '',
  language: 'nl',
  maxPlayers: 5,
  useMinPlayers: false,
  minPlayers: '',
  useAgeLimit: false,
  minAge: '',
  useMaxAge: false,
  maxAge: '',
  description: '',
};

describe('NightTableFormFields', () => {
  it('hides min players until useMinPlayers is checked', () => {
    const onChange = jest.fn();
    render(<NightTableFormFields values={baseValues} onChange={onChange} />);

    expect(screen.queryByLabelText('minPlayers')).not.toBeInTheDocument();

    const checkboxes = screen.getAllByRole('checkbox');
    fireEvent.click(checkboxes[0]);
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ useMinPlayers: true })
    );
  });

  it('disables useAgeLimit when series requires min age', () => {
    const onChange = jest.fn();
    render(
      <NightTableFormFields
        values={{ ...baseValues, useAgeLimit: true, minAge: 16 }}
        onChange={onChange}
        seriesAgeBounds={{ seriesMinAge: 16 }}
      />
    );
    const checkboxes = screen.getAllByRole('checkbox');
    expect(checkboxes[1]).toBeDisabled();
  });

  it('hides min age until useAgeLimit is checked', () => {
    const onChange = jest.fn();
    render(<NightTableFormFields values={baseValues} onChange={onChange} />);

    expect(screen.queryByLabelText('minAge')).not.toBeInTheDocument();

    const checkboxes = screen.getAllByRole('checkbox');
    fireEvent.click(checkboxes[1]);
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ useAgeLimit: true })
    );
  });
});
