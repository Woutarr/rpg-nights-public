'use client';

import { useEffect } from 'react';
import { useActiveOrg } from '@/contexts/ActiveOrgContext';
import { useOrgFromPath } from '@/hooks/useOrgFromPath';
import { DEFAULT_APP_ICON_PATH } from '@/lib/branding/appIcon';
import { d20SvgDataUrl } from '@/lib/branding/orgDiceColor';

export const DEFAULT_FAVICON = DEFAULT_APP_ICON_PATH;

function getOrCreateFaviconLink(): HTMLLinkElement {
  let link = document.querySelector<HTMLLinkElement>('link[rel~="icon"]');
  if (!link) {
    link = document.createElement('link');
    link.rel = 'icon';
    document.head.appendChild(link);
  }
  return link;
}

/** Keep the browser tab icon aligned with header org branding. */
export function OrgTabFavicon() {
  const { activeOrg } = useActiveOrg();
  const { org: orgFromPath, isResolving } = useOrgFromPath();
  const brandOrg = orgFromPath ?? activeOrg;
  const iconUrl = brandOrg?.icon_url ?? null;
  const fallbackFavicon = brandOrg?.id
    ? d20SvgDataUrl(brandOrg.id)
    : DEFAULT_FAVICON;

  useEffect(() => {
    if (isResolving) {
      return;
    }
    const link = getOrCreateFaviconLink();
    link.href = iconUrl ?? fallbackFavicon;
  }, [iconUrl, fallbackFavicon, isResolving]);

  return null;
}