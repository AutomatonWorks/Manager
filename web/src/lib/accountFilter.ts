// Account ids are hexadecimal. Keep existing single-id selections and the empty "all" value.
export const NO_ACCOUNTS = '-';

export function effectiveFilter(ids: string[], value: string): string {
  if ((value === '') || (value === NO_ACCOUNTS)) {
    return value;
  }
  return value.split(',').filter((id) => ids.includes(id)).join(',');
}

export function includesAccount(value: string, id: string): boolean {
  return (value === '') || value.split(',').includes(id);
}

export type CheckState = 'all' | 'some' | 'none';

export function allAccountsCheck(checked: number, total: number): CheckState {
  if (checked === total) {
    return 'all';
  }
  return (checked === 0) ? 'none' : 'some';
}

export function partialLabel(checked: number, total: number): string {
  return `${checked} of ${total} accounts`;
}

export function toggleAccount(ids: string[], value: string, id: string): string {
  const selected = ids.filter((entry) => includesAccount(value, entry));
  if (id === '') {
    return (selected.length === ids.length) ? NO_ACCOUNTS : '';
  }
  const next = ids.filter((entry) => selected.includes(entry) !== (entry === id));
  return (next.length === ids.length) ? '' : (next.join(',') || NO_ACCOUNTS);
}
