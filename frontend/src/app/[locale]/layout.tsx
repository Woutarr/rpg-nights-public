import type { Metadata } from 'next';
import { NextIntlClientProvider } from 'next-intl';
import {
  DEFAULT_APP_ICON_PATH,
  DEFAULT_SOURCE_REPOSITORY_URL,
} from '@/lib/branding/appIcon';
import { getMessages } from 'next-intl/server';
import { notFound } from 'next/navigation';
import { Inter } from 'next/font/google';
import { routing } from '@/i18n/routing';
import { AuthProvider } from '@/contexts/AuthContext';
import { ActiveOrgProvider } from '@/contexts/ActiveOrgContext';
import { ThemeProvider } from '@/contexts/ThemeContext';
import { ToastProvider } from '@/contexts/ToastContext';
import { Header } from '@/components/layout';
import { OrgTabFavicon } from '@/components/layout/OrgTabFavicon';
import { DocumentTitle } from '@/components/layout/DocumentTitle';
import { EmailVerificationBanner } from '@/components/auth';
import '../globals.css';

const inter = Inter({ subsets: ['latin'], variable: '--font-inter' });

export const metadata: Metadata = {
  icons: {
    icon: DEFAULT_APP_ICON_PATH,
    shortcut: DEFAULT_APP_ICON_PATH,
  },
};

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;

  // Validate that the incoming locale is supported
  if (!routing.locales.includes(locale as typeof routing.locales[number])) {
    notFound();
  }

  const messages = await getMessages();

  return (
    <html lang={locale} suppressHydrationWarning>
      <head>
        {/* Prevent flash of wrong theme */}
        <script
          dangerouslySetInnerHTML={{
            __html: `
              (function() {
                try {
                  var theme = localStorage.getItem('structura-ludis-theme');
                  var resolved = theme;
                  if (!theme || theme === 'system') {
                    resolved = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
                  }
                  document.documentElement.classList.add(resolved);
                } catch (e) {
                  document.documentElement.classList.add('dark');
                }
              })();
            `,
          }}
        />
      </head>
      <body
        className={`${inter.variable} font-sans antialiased min-h-screen transition-colors`}
      >
        <NextIntlClientProvider messages={messages}>
          <ThemeProvider>
            <AuthProvider>
              <ActiveOrgProvider>
                <OrgTabFavicon />
                <DocumentTitle />
              <ToastProvider>
                <div className="flex flex-col min-h-screen">
                  <Header />
                  <main className="flex-1 mx-auto w-full max-w-[96rem] px-4 sm:px-6 py-8">
                    <EmailVerificationBanner />
                    {children}
                  </main>
                  <footer
                    className="border-t py-6 transition-colors"
                    style={{ borderColor: 'var(--color-border)' }}
                  >
                    <div
                      className="mx-auto w-full max-w-[96rem] px-4 sm:px-6 text-center text-sm"
                      style={{ color: 'var(--color-text-muted)' }}
                    >
                      RPG Nights — forked from Structura Ludis &copy;{' '}
                      {new Date().getFullYear()} ·{' '}
                      <a
                        href="https://www.gnu.org/licenses/agpl-3.0.html"
                        className="underline hover:opacity-80"
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        AGPL-3.0
                      </a>{' '}
                      ·{' '}
                      <a
                        href={
                          process.env.NEXT_PUBLIC_SOURCE_REPOSITORY_URL ??
                          DEFAULT_SOURCE_REPOSITORY_URL
                        }
                        className="underline hover:opacity-80"
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Source code
                      </a>
                    </div>
                  </footer>
                </div>
              </ToastProvider>
              </ActiveOrgProvider>
            </AuthProvider>
          </ThemeProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
