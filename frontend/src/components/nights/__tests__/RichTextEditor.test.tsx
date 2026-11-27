import { render, screen } from '@testing-library/react';
import { RichTextEditor } from '../RichTextEditor';

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@tiptap/react', () => ({
  useEditor: () => ({
    getText: () => '',
    getHTML: () => '<p></p>',
    chain: () => ({
      focus: () => ({
        toggleBold: () => ({ run: () => undefined }),
        toggleBulletList: () => ({ run: () => undefined }),
        extendMarkRange: () => ({ setLink: () => ({ run: () => undefined }) }),
        setImage: () => ({ run: () => undefined }),
      }),
    }),
    isActive: () => false,
    commands: { setContent: () => undefined },
  }),
  EditorContent: () => <div data-testid="tiptap-editor" />,
}));

describe('RichTextEditor', () => {
  it('renders content shell with stable min height', () => {
    const { container } = render(
      <RichTextEditor
        label="Details"
        value=""
        onChange={() => undefined}
        placeholder="Write details"
      />
    );

    expect(screen.getByText('Details')).toBeInTheDocument();
    const shell = container.querySelector('.min-h-\\[12rem\\]');
    expect(shell).toBeTruthy();
    expect(shell?.className).toContain('[&_.ProseMirror]:min-h-[12rem]');
  });
});
