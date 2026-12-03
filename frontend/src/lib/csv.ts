export function csvEscape(value: string): string {
  if (/[",\n\r]/.test(value)) {
    return `"${value.replace(/"/g, '""')}"`;
  }
  return value;
}

export function rowsToCsvContent(
  header: string[],
  rows: (string | number | boolean | null | undefined)[][]
): string {
  const lines = [
    header.map(csvEscape).join(','),
    ...rows.map((row) =>
      row
        .map((cell) => {
          if (cell === null || cell === undefined) return '';
          if (typeof cell === 'boolean') return cell ? 'true' : 'false';
          return csvEscape(String(cell));
        })
        .join(',')
    ),
  ];
  return '\ufeff' + lines.join('\n');
}

export function downloadCsvContent(content: string, filename: string): void {
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function downloadCsvRows(
  header: string[],
  rows: (string | number | boolean | null | undefined)[][],
  filename: string
): void {
  downloadCsvContent(rowsToCsvContent(header, rows), filename);
}