'use client';

import { createContext, useContext, useMemo, type ReactNode } from 'react';

export interface OrgSummary {
  id: string;
  name: string;
  slug: string;
  is_public: boolean;
  timezone: string;
  icon_url?: string | null;
}

const OrgContext = createContext<OrgSummary | null>(null);

export function OrgProvider({
  org,
  children,
}: {
  org: OrgSummary;
  children: ReactNode;
}) {
  const value = useMemo(() => org, [org]);
  return <OrgContext.Provider value={value}>{children}</OrgContext.Provider>;
}

export function useOrg(): OrgSummary {
  const org = useContext(OrgContext);
  if (!org) {
    throw new Error('useOrg must be used within an OrgProvider');
  }
  return org;
}

export function useOptionalOrg(): OrgSummary | null {
  return useContext(OrgContext);
}