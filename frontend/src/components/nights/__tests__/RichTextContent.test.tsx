import { htmlToPlainExcerpt, RichTextContent } from '../RichTextContent';
import { render, screen } from '@testing-library/react';

describe('RichTextContent', () => {
  it('strips scripts from rendered output', () => {
    render(<RichTextContent html='<p>Hello</p><script>alert(1)</script>' />);
    expect(screen.getByText('Hello')).toBeInTheDocument();
    expect(document.querySelector('script')).toBeNull();
  });

  it('htmlToPlainExcerpt removes tags', () => {
    expect(htmlToPlainExcerpt('<p><strong>Title</strong> body</p>')).toBe('Title body');
  });
});
