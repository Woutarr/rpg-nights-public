import '@testing-library/jest-dom';

if (typeof global.ResizeObserver === 'undefined') {
  global.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

// Mock next-intl
jest.mock('next-intl', () => ({
  useTranslations: () => {
    const t = (key) => key;
    t.rich = (key, values) => {
      if (typeof values?.link === 'function') {
        return (
          <>
            {key}
            {values.link('link')}
          </>
        );
      }
      return key;
    };
    return t;
  },
  useLocale: () => 'en',
}));

// Mock next/navigation
jest.mock('next/navigation', () => ({
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => '/nights',
}));

// Mock @/i18n/routing
jest.mock('@/i18n/routing', () => ({
  Link: ({ children, href }) => <a href={href}>{children}</a>,
  useRouter: () => ({
    push: jest.fn(),
    replace: jest.fn(),
  }),
  usePathname: () => '/nights',
}));
