import { render, screen, fireEvent } from '@testing-library/react';
import { RichTextEditor } from '../RichTextEditor';

const run = jest.fn();
const chainMock = {
  focus: jest.fn(),
  toggleBold: jest.fn(() => ({ run })),
  toggleItalic: jest.fn(() => ({ run })),
  toggleBulletList: jest.fn(() => ({ run })),
  toggleOrderedList: jest.fn(() => ({ run })),
  extendMarkRange: jest.fn(),
  setLink: jest.fn(() => ({ run })),
  unsetLink: jest.fn(() => ({ run })),
  setImage: jest.fn(() => ({ run })),
  undo: jest.fn(() => ({ run })),
  redo: jest.fn(() => ({ run })),
  run: jest.fn(),
};
chainMock.focus.mockImplementation(() => chainMock);
chainMock.extendMarkRange.mockImplementation(() => chainMock);

const editorMock = {
  isDestroyed: false,
  getText: () => '',
  getHTML: () => '<p></p>',
  getAttributes: () => ({}),
  chain: () => chainMock,
  isActive: jest.fn(() => false),
  can: () => ({
    toggleBold: () => true,
    toggleItalic: () => true,
    toggleBulletList: () => true,
    toggleOrderedList: () => true,
    undo: () => true,
    redo: () => true,
  }),
  commands: { setContent: jest.fn() },
  on: jest.fn(),
  off: jest.fn(),
};

jest.mock('next-intl', () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock('@tiptap/react', () => ({
  useEditor: () => editorMock,
  useEditorState: ({ selector }: { selector: (ctx: { editor: typeof editorMock }) => unknown }) =>
    selector({ editor: editorMock }),
  EditorContent: () => <div data-testid="tiptap-editor" />,
}));

describe('RichTextEditor', () => {
  beforeEach(() => {
    run.mockClear();
    chainMock.focus.mockClear();
    editorMock.isActive.mockReturnValue(false);
  });

  it('renders toolbar with prose content shell', () => {
    const { container } = render(
      <RichTextEditor
        label="Details"
        value=""
        onChange={() => undefined}
        placeholder="Write details"
      />,
    );

    expect(screen.getByText('Details')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'editorBold' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'editorItalic' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'editorOrderedList' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'editorUndo' })).toBeInTheDocument();
    expect(container.querySelector('[data-testid="tiptap-editor"]')).toBeTruthy();
  });

  it('invokes bold, italic, and list commands from the toolbar', () => {
    render(
      <RichTextEditor label="Details" value="" onChange={() => undefined} placeholder="Write" />,
    );

    fireEvent.click(screen.getByRole('button', { name: 'editorBold' }));
    fireEvent.click(screen.getByRole('button', { name: 'editorItalic' }));
    fireEvent.click(screen.getByRole('button', { name: 'editorBulletList' }));
    fireEvent.click(screen.getByRole('button', { name: 'editorOrderedList' }));
    fireEvent.click(screen.getByRole('button', { name: 'editorUndo' }));
    fireEvent.click(screen.getByRole('button', { name: 'editorRedo' }));

    expect(chainMock.toggleBold).toHaveBeenCalled();
    expect(chainMock.toggleItalic).toHaveBeenCalled();
    expect(chainMock.toggleBulletList).toHaveBeenCalled();
    expect(chainMock.toggleOrderedList).toHaveBeenCalled();
    expect(chainMock.undo).toHaveBeenCalled();
    expect(chainMock.redo).toHaveBeenCalled();
    expect(run).toHaveBeenCalled();
  });

  it('applies link URL from inline field', () => {
    render(
      <RichTextEditor label="Details" value="" onChange={() => undefined} placeholder="Write" />,
    );

    fireEvent.click(screen.getByRole('button', { name: 'editorLink' }));
    const input = screen.getByLabelText('editorLinkUrlLabel');
    fireEvent.change(input, { target: { value: 'https://example.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'editorApplyUrl' }));

    expect(chainMock.setLink).toHaveBeenCalledWith({ href: 'https://example.com' });
    expect(run).toHaveBeenCalled();
  });
});