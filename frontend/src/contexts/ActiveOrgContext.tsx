'use client';

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { usePathname, useRouter } from '@/i18n/routing';
import { useAuth } from '@/contexts/AuthContext';
import { organizationsApi, type Organization } from '@/lib/api/endpoints/organizations';
import {
  clearStoredOrgSlug,
  readStoredOrgSlug,
  writeStoredOrgSlug,
} from '@/lib/activeOrgStorage';
import { orgSlugFromPathname, pathWithOrgSlug } from '@/lib/pathOrg';
import { scopedPath as buildScopedPath } from '@/lib/orgPaths';

export const ALL_ORGS_SLUG = '';

export interface SelectableOrg {
  id: string;
  name: string;
  slug: string;
  icon_url?: string | null;
}

export interface ActiveOrgContextType {
  activeOrg: SelectableOrg | null;
  activeOrganizationId: string | null;
  isAllOrganizations: boolean;
  showOrgSwitcher: boolean;
  selectableOrgs: SelectableOrg[];
  switcherValue: string;
  setActiveOrgBySlug: (slug: string) => void;
  /** Reload the super admin organisation list, e.g. after archiving one. */
  refreshOrganizations: () => void;
  isOrgPlatformAdminForActive: boolean;
  canAccessAdmin: boolean;
  canCollectPayments: boolean;
  scopedPath: (path: string) => string;
  displayOrgLabel: string | null;
}

const ActiveOrgContext = createContext<ActiveOrgContextType | undefined>(undefined);

function membershipToSelectable(m: {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  icon_url?: string | null;
}): SelectableOrg {
  return {
    id: m.organization_id,
    name: m.organization_name,
    slug: m.organization_slug,
    icon_url: m.icon_url ?? null,
  };
}

function orgToSelectable(o: Pick<Organization, 'id' | 'name' | 'slug' | 'icon_url'>): SelectableOrg {
  return { id: o.id, name: o.name, slug: o.slug, icon_url: o.icon_url ?? null };
}

export function ActiveOrgProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, orgMemberships, isAuthenticated, isLoading } = useAuth();
  const [allOrgs, setAllOrgs] = useState<Organization[]>([]);
  const [storedSlug, setStoredSlug] = useState<string | null>(null);

  const isSuperAdmin = user?.global_role === 'SUPER_ADMIN';

  useEffect(() => {
    setStoredSlug(readStoredOrgSlug());
  }, []);

  const [orgListVersion, setOrgListVersion] = useState(0);
  const refreshOrganizations = useCallback(
    () => setOrgListVersion((version) => version + 1),
    []
  );

  useEffect(() => {
    if (!isAuthenticated || !isSuperAdmin) {
      setAllOrgs([]);
      return;
    }
    let cancelled = false;
    organizationsApi.listAdmin().then((res) => {
      if (!cancelled && res.data) {
        setAllOrgs(res.data);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, isSuperAdmin, orgListVersion]);

  useEffect(() => {
    if (!isAuthenticated) {
      clearStoredOrgSlug();
      setStoredSlug(null);
    }
  }, [isAuthenticated]);

  const membershipOrgs = useMemo(
    () => orgMemberships.map(membershipToSelectable),
    [orgMemberships]
  );

  const selectableOrgs = useMemo((): SelectableOrg[] => {
    if (isSuperAdmin) {
      const fromAll = allOrgs.map(orgToSelectable);
      const seen = new Set(fromAll.map((o) => o.id));
      const merged = [...fromAll];
      for (const m of membershipOrgs) {
        if (!seen.has(m.id)) {
          merged.push(m);
          seen.add(m.id);
        }
      }
      return merged.sort((a, b) => a.name.localeCompare(b.name));
    }
    return membershipOrgs;
  }, [isSuperAdmin, allOrgs, membershipOrgs]);

  const pathSlug = useMemo(() => orgSlugFromPathname(pathname), [pathname]);

  const resolvedSlug = useMemo(() => {
    if (pathSlug && selectableOrgs.some((o) => o.slug === pathSlug)) {
      return pathSlug;
    }
    if (pathSlug && isSuperAdmin && allOrgs.some((o) => o.slug === pathSlug)) {
      return pathSlug;
    }
    const stored = storedSlug;
    if (stored === ALL_ORGS_SLUG) {
      return ALL_ORGS_SLUG;
    }
    if (stored && selectableOrgs.some((o) => o.slug === stored)) {
      return stored;
    }
    if (membershipOrgs.length === 1) {
      return membershipOrgs[0].slug;
    }
    if (isSuperAdmin && membershipOrgs.length === 0) {
      return ALL_ORGS_SLUG;
    }
    if (membershipOrgs.length > 0) {
      return membershipOrgs[0].slug;
    }
    return ALL_ORGS_SLUG;
  }, [
    pathSlug,
    storedSlug,
    selectableOrgs,
    membershipOrgs,
    isSuperAdmin,
    allOrgs,
  ]);

  const isAllOrganizations = resolvedSlug === ALL_ORGS_SLUG;

  const activeOrg = useMemo(() => {
    if (isAllOrganizations) {
      return null;
    }
    return selectableOrgs.find((o) => o.slug === resolvedSlug) ?? null;
  }, [isAllOrganizations, selectableOrgs, resolvedSlug]);

  const activeOrganizationId = activeOrg?.id ?? null;

  const showOrgSwitcher = useMemo(() => {
    if (!isAuthenticated || isLoading) {
      return false;
    }
    const optionCount = selectableOrgs.length + (isSuperAdmin ? 1 : 0);
    return optionCount > 1;
  }, [isAuthenticated, isLoading, isSuperAdmin, selectableOrgs.length]);

  useEffect(() => {
    if (!isAuthenticated || isLoading) {
      return;
    }
    if (pathSlug && resolvedSlug === pathSlug && pathSlug !== ALL_ORGS_SLUG) {
      writeStoredOrgSlug(pathSlug);
      setStoredSlug(pathSlug);
    }
  }, [pathSlug, resolvedSlug, isAuthenticated, isLoading]);

  const switcherValue = isAllOrganizations ? ALL_ORGS_SLUG : resolvedSlug;

  const setActiveOrgBySlug = useCallback(
    (slug: string) => {
      writeStoredOrgSlug(slug);
      setStoredSlug(slug);

      if (slug === ALL_ORGS_SLUG) {
        if (pathSlug) {
          router.push(pathWithOrgSlug(pathname, null));
        }
        return;
      }

      const nextPath = pathWithOrgSlug(pathname, slug);
      if (nextPath !== pathname) {
        router.push(nextPath);
      }
    },
    [pathname, pathSlug, router]
  );

  const activeMembershipRole = useMemo(() => {
    if (!activeOrganizationId) {
      return null;
    }
    return orgMemberships.find((m) => m.organization_id === activeOrganizationId)?.role ?? null;
  }, [activeOrganizationId, orgMemberships]);

  const isOrgPlatformAdminForActive = useMemo(() => {
    if (isSuperAdmin) {
      return true;
    }
    return activeMembershipRole === 'ADMIN';
  }, [isSuperAdmin, activeMembershipRole]);

  const canAccessAdmin = useMemo(() => {
    if (isSuperAdmin) {
      return true;
    }
    if (isAllOrganizations) {
      return orgMemberships.some((m) => m.role === 'ADMIN');
    }
    return activeMembershipRole === 'ADMIN';
  }, [isSuperAdmin, isAllOrganizations, orgMemberships, activeMembershipRole]);

  const canCollectPayments = useMemo(() => {
    if (isSuperAdmin) {
      return true;
    }
    if (isAllOrganizations || !activeOrganizationId) {
      return false;
    }
    const membership = orgMemberships.find(
      (m) => m.organization_id === activeOrganizationId
    );
    if (!membership) {
      return false;
    }
    return membership.role === 'ADMIN' || Boolean(membership.can_collect_payments);
  }, [isSuperAdmin, isAllOrganizations, activeOrganizationId, orgMemberships]);

  const scopedPathFn = useCallback(
    (path: string) => {
      if (isAllOrganizations || !activeOrg?.slug) {
        return buildScopedPath(undefined, path);
      }
      return buildScopedPath(activeOrg.slug, path);
    },
    [activeOrg?.slug, isAllOrganizations]
  );

  const displayOrgLabel = useMemo(() => {
    if (!isAuthenticated) {
      return null;
    }
    if (showOrgSwitcher) {
      return null;
    }
    if (activeOrg) {
      return activeOrg.name;
    }
    if (membershipOrgs.length === 1) {
      return membershipOrgs[0].name;
    }
    return null;
  }, [isAuthenticated, showOrgSwitcher, activeOrg, membershipOrgs]);

  const value: ActiveOrgContextType = {
    activeOrg,
    activeOrganizationId,
    isAllOrganizations,
    showOrgSwitcher,
    selectableOrgs,
    switcherValue,
    setActiveOrgBySlug,
    refreshOrganizations,
    isOrgPlatformAdminForActive,
    canAccessAdmin,
    canCollectPayments,
    scopedPath: scopedPathFn,
    displayOrgLabel,
  };

  return (
    <ActiveOrgContext.Provider value={value}>{children}</ActiveOrgContext.Provider>
  );
}

export function useActiveOrg(): ActiveOrgContextType {
  const context = useContext(ActiveOrgContext);
  if (context === undefined) {
    throw new Error('useActiveOrg must be used within an ActiveOrgProvider');
  }
  return context;
}