'use client';

import { useEffect, useState } from 'react';

interface RichTextContentProps {
  html: string;
  className?: string;
}

export function RichTextContent({ html, className }: RichTextContentProps) {
  const [clean, setClean] = useState('');

  useEffect(() => {
    void import('isomorphic-dompurify').then(({ default: DOMPurify }) => {
      setClean(
        DOMPurify.sanitize(html, {
          ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a', 'img'],
          ALLOWED_ATTR: ['href', 'title', 'rel', 'src', 'alt'],
        }),
      );
    });
  }, [html]);

  if (!clean) return null;

  return (
    <div
      className={`prose prose-sm dark:prose-invert max-w-none [&_img]:max-w-full [&_a]:text-ludis-primary ${className ?? ''}`}
      dangerouslySetInnerHTML={{ __html: clean }}
    />
  );
}

export { htmlToPlainExcerpt } from './richTextUtils';