import { getAccessToken } from '@/lib/api/client';

export async function downloadApiCsv(pathWithQuery: string, filename: string): Promise<void> {
  const token = getAccessToken();
  const res = await fetch(pathWithQuery, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error(`Failed to download ${filename}`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}