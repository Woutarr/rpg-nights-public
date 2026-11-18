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
  useAgeLimit: false,
  minAge: '',
  description: '',
};

describe('NightTableFormFields', () => {
  it('hides min age until useAgeLimit is checked', () => {
    const onChange = jest.fn();
    render(<NightTableFormFields values={baseValues} onChange={onChange} />);

    expect(screen.queryByLabelText('minAge')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('checkbox'));
    expect(onChange).toHaveBeenCalledWith(
      expect.objectContaining({ useAgeLimit: true })
    );
  });
});
