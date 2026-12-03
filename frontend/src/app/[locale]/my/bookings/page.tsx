'use client';

import { useEffect } from 'react';
import { useRouter } from '@/i18n/routing';

export default function MyBookingsRedirectPage() {
  const router = useRouter();

  useEffect(() => {
    router.replace('/my/history');
  }, [router]);

  return null;
}