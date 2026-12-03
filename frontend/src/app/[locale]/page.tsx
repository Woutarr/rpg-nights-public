'use client';

import { useTranslations } from 'next-intl';
import { Link } from '@/i18n/routing';
import { Button, Card } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { PublicOrgRows } from '@/components/home/PublicOrgRows';

export default function HomePage() {
  const t = useTranslations('Home');
  const tCommon = useTranslations('Common');
  const { isAuthenticated } = useAuth();

  return (
    <div className="space-y-12">
      {/* Hero Section */}
      <section className="text-center py-12">
        <h1 className="text-4xl md:text-5xl font-bold mb-4">
          <span className="text-gradient">Structura Ludis</span>
        </h1>
        <p className="text-xl text-slate-600 dark:text-slate-400 max-w-2xl mx-auto mb-8">
          {t('subtitle')}
        </p>
        {!isAuthenticated && (
          <div className="flex items-center justify-center gap-4">
            <Link href="/auth/register">
              <Button variant="primary" size="lg">
                {tCommon('register')}
              </Button>
            </Link>
          </div>
        )}
      </section>

      {/* Features */}
      <section>
        <h2 className="text-2xl font-bold text-slate-900 dark:text-white mb-6">{t('howItWorks')}</h2>
        <div className="grid md:grid-cols-3 gap-6">
          <Card>
            <Card.Content className="text-center py-8">
              <div className="text-4xl mb-4">🎲</div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">{t('feature1Title')}</h3>
              <p className="text-slate-600 dark:text-slate-400 text-sm">
                {t('feature1Description')}
              </p>
            </Card.Content>
          </Card>

          <Card>
            <Card.Content className="text-center py-8">
              <div className="text-4xl mb-4">📅</div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">{t('feature2Title')}</h3>
              <p className="text-slate-600 dark:text-slate-400 text-sm">
                {t('feature2Description')}
              </p>
            </Card.Content>
          </Card>

          <Card>
            <Card.Content className="text-center py-8">
              <div className="text-4xl mb-4">🔔</div>
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">{t('feature3Title')}</h3>
              <p className="text-slate-600 dark:text-slate-400 text-sm">
                {t('feature3Description')}
              </p>
            </Card.Content>
          </Card>
        </div>
      </section>

      <PublicOrgRows />
    </div>
  );
}
