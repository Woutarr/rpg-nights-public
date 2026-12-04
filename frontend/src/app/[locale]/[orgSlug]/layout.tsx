import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { OrgProvider, type OrgSummary } from '@/contexts/OrgContext';

async function fetchOrganizationBySlug(slug: string): Promise<OrgSummary | null> {
  const apiUrl = process.env.API_URL || 'http://localhost:8000';
  const res = await fetch(
    `${apiUrl}/api/v1/organizations/by-slug/${encodeURIComponent(slug)}`,
    { cache: 'no-store' }
  );
  if (!res.ok) {
    return null;
  }
  return res.json();
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string; orgSlug: string }>;
}): Promise<Metadata> {
  const { orgSlug } = await params;
  const org = await fetchOrganizationBySlug(orgSlug);
  if (!org?.icon_url) {
    return {};
  }
  return {
    icons: {
      icon: org.icon_url,
    },
  };
}

export default async function OrgSlugLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string; orgSlug: string }>;
}) {
  const { orgSlug } = await params;
  const org = await fetchOrganizationBySlug(orgSlug);
  if (!org) {
    notFound();
  }

  return <OrgProvider org={org}>{children}</OrgProvider>;
}