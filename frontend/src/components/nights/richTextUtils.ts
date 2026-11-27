/** Plain-text excerpt without pulling in isomorphic-dompurify (SSR-safe). */
export function htmlToPlainExcerpt(html: string, maxLen = 140): string {
  const text = html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  if (text.length <= maxLen) return text;
  return `${text.slice(0, maxLen)}…`;
}