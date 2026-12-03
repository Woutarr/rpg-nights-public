export function filterRowsBySearch<T>(
  rows: T[],
  query: string,
  textForRow: (row: T) => string
): T[] {
  const needle = query.trim().toLowerCase();
  if (!needle) return rows;
  return rows.filter((row) => textForRow(row).toLowerCase().includes(needle));
}

export function sortRows<T>(
  rows: T[],
  sort: string,
  valueForKey: (row: T, key: string) => string | number
): T[] {
  const descending = sort.startsWith('-');
  const key = descending ? sort.slice(1) : sort;
  const copy = [...rows];
  copy.sort((a, b) => {
    const va = valueForKey(a, key);
    const vb = valueForKey(b, key);
    let cmp: number;
    if (typeof va === 'number' && typeof vb === 'number') {
      cmp = va - vb;
    } else {
      cmp = String(va).localeCompare(String(vb), undefined, { sensitivity: 'base' });
    }
    return descending ? -cmp : cmp;
  });
  return copy;
}

export function paginateRows<T>(rows: T[], skip: number, pageSize: number): T[] {
  return rows.slice(skip, skip + pageSize);
}