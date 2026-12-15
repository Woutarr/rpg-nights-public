'use client';

import { useEffect, useId, useRef, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Link, usePathname } from '@/i18n/routing';
import { UserAvatar } from '@/components/ui/UserAvatar';
import { LanguageSwitcher } from './LanguageSwitcher';
import { ThemeToggle } from './ThemeToggle';

export interface UserMenuProps {
  name: string;
  email?: string | null;
  avatarUrl?: string | null;
  onLogout: () => void;
}

/**
 * Desktop account menu: collapses settings, theme, language and logout behind the avatar
 * so the header nav keeps room at laptop widths.
 */
export function UserMenu({ name, email, avatarUrl, onLogout }: UserMenuProps) {
  const t = useTranslations('Common');
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const menuId = useId();
  const pathname = usePathname();

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: MouseEvent) => {
      if (!containerRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        className="flex items-center gap-2 rounded-full p-1 pr-2 transition-colors hover:bg-black/5 dark:hover:bg-white/10"
        aria-haspopup="true"
        aria-expanded={open}
        aria-controls={menuId}
        aria-label={t('accountMenu')}
        onClick={() => setOpen((v) => !v)}
      >
        <UserAvatar src={avatarUrl} name={name} size={28} />
        <span
          className="hidden xl:block max-w-[10rem] truncate text-sm"
          style={{ color: 'var(--color-text-secondary)' }}
        >
          {name}
        </span>
        <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true" style={{ color: 'var(--color-text-muted)' }}>
          <path
            fillRule="evenodd"
            d="M5.23 7.21a.75.75 0 011.06.02L10 11.06l3.71-3.83a.75.75 0 111.08 1.04l-4.25 4.39a.75.75 0 01-1.08 0L5.21 8.27a.75.75 0 01.02-1.06z"
            clipRule="evenodd"
          />
        </svg>
      </button>

      {open && (
        <div
          id={menuId}
          className="absolute right-0 mt-2 w-64 rounded-lg border shadow-lg py-2 z-50"
          style={{
            backgroundColor: 'var(--color-bg-secondary)',
            borderColor: 'var(--color-border)',
          }}
        >
          <div className="px-4 pb-2 border-b" style={{ borderColor: 'var(--color-border)' }}>
            <p className="text-sm font-medium truncate" style={{ color: 'var(--color-text-primary)' }}>
              {name}
            </p>
            {email && email !== name ? (
              <p className="text-xs truncate" style={{ color: 'var(--color-text-muted)' }}>
                {email}
              </p>
            ) : null}
          </div>

          <Link
            href="/my/settings"
            className="block px-4 py-2 text-sm hover:bg-black/5 dark:hover:bg-white/10"
            style={{ color: 'var(--color-text-primary)' }}
            onClick={() => setOpen(false)}
          >
            {t('settings')}
          </Link>

          <div className="flex items-center justify-between px-4 py-2 text-sm">
            <span style={{ color: 'var(--color-text-secondary)' }}>{t('theme')}</span>
            <ThemeToggle />
          </div>
          <div className="flex items-center justify-between px-4 py-2 text-sm">
            <span style={{ color: 'var(--color-text-secondary)' }}>{t('language')}</span>
            <LanguageSwitcher />
          </div>

          <div className="border-t mt-1 pt-1" style={{ borderColor: 'var(--color-border)' }}>
            <button
              type="button"
              className="block w-full text-left px-4 py-2 text-sm hover:bg-black/5 dark:hover:bg-white/10"
              style={{ color: 'var(--color-text-primary)' }}
              onClick={() => {
                setOpen(false);
                onLogout();
              }}
            >
              {t('logout')}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
