export const ACTIVE_ORG_STORAGE_KEY = 'structura-ludis-active-org-slug';

/** Persisted slug; empty string means “all organisations” (super admin). */
export function readStoredOrgSlug(): string | null {
  if (typeof window === 'undefined') {
    return null;
  }
  try {
    const raw = localStorage.getItem(ACTIVE_ORG_STORAGE_KEY);
    if (raw === null) {
      return null;
    }
    return raw;
  } catch {
    return null;
  }
}

export function writeStoredOrgSlug(slug: string | null): void {
  if (typeof window === 'undefined') {
    return;
  }
  try {
    if (slug === null) {
      localStorage.removeItem(ACTIVE_ORG_STORAGE_KEY);
    } else {
      localStorage.setItem(ACTIVE_ORG_STORAGE_KEY, slug);
    }
  } catch {
    /* ignore */
  }
}

export function clearStoredOrgSlug(): void {
  writeStoredOrgSlug(null);
}