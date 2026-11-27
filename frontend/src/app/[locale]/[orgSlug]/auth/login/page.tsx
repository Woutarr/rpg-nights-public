'use client';

import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Card } from '@/components/ui';
import { LoginForm } from '@/components/auth';
import { useOrg } from '@/contexts/OrgContext';

export default function OrgLoginPage() {
  const t = useTranslations('Auth');
  const org = useOrg();

  return (
    <div className="max-w-md mx-auto mt-8">
      <Card>
        <Card.Header>
          <Card.Title>{t('loginTitle')}</Card.Title>
          <Card.Description>
            {org.name} · {t('loginSubtitle')}
          </Card.Description>
        </Card.Header>
        <Card.Content>
          <LoginForm redirectTo={`/${org.slug}/nights`} />
        </Card.Content>
        <Card.Footer className="text-center">
          <p className="text-sm text-slate-600 dark:text-slate-400">
            {t('noAccount')}{' '}
            <Link
              href={`/${org.slug}/auth/register`}
              className="text-ludis-primary hover:underline"
            >
              {t('registerButton')}
            </Link>
          </p>
        </Card.Footer>
      </Card>
    </div>
  );
}