'use client';

import { useEffect } from 'react';
import { useRouter } from '@/i18n/routing';

export default function AdminMessagingRedirectPage() {
  const router = useRouter();

  useEffect(() => {
    router.replace('/admin/messaging/messages');
  }, [router]);

  return null;
}