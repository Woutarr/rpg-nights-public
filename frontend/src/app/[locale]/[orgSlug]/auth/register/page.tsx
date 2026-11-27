'use client';

import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Card } from '@/components/ui';
import { RegisterForm } from '@/components/auth';
import { useOrg } from '@/contexts/OrgContext';

export default function OrgRegisterPage() {
  const t = useTranslations('Auth');
  const org = useOrg();

  return (
    <div className="max-w-md mx-auto mt-8">
      <Card>
        <Card.Header>
          <Card.Title>{t('registerTitle')}</Card.Title>
          <Card.Description>
            {org.name} · {t('registerSubtitle')}
          </Card.Description>
        </Card.Header>
        <Card.Content>
          <RegisterForm organizationSlug={org.slug} />
        </Card.Content>
        <Card.Footer className="text-center">
          <p className="text-sm text-slate-600 dark:text-slate-400">
            {t('hasAccount')}{' '}
            <Link
              href={`/${org.slug}/auth/login`}
              className="text-ludis-primary hover:underline"
            >
              {t('loginButton')}
            </Link>
          </p>
        </Card.Footer>
      </Card>
    </div>
  );
}