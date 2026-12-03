'use client';

import { useEffect } from 'react';
import { useRouter } from '@/i18n/routing';

/** @deprecated Merged into /admin/sessions */
export default function AdminHistoryRedirectPage() {
  const router = useRouter();

  useEffect(() => {
    router.replace('/admin/sessions');
  }, [router]);

  return null;
}