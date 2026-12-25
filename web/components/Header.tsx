'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useLocale } from './Locale.tsx';

const YEAR = 60 * 60 * 24 * 365;
const remember = (name: string, value: string) => {
  document.cookie = `${name}=${value}; path=/; max-age=${YEAR}; samesite=lax`;
};

export function Header() {
  const { t, lang } = useLocale();
  const path = usePathname();
  const router = useRouter();

  const flipTheme = () => {
    const root = document.documentElement;
    const dark = root.dataset.theme
      ? root.dataset.theme === 'dark'
      : matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme = dark ? 'light' : 'dark';
    remember('theme', root.dataset.theme);
  };

  return (
    <header className="top">
      <Link className="brand" href="/" translate="no">
        <svg viewBox="0 0 32 32" aria-hidden="true">
          <path className="sheet" d="M6 3h15l6 6v20l-3.5-2-3.5 2-3.5-2-3.5 2-3.5-2L6 29z" />
          <circle cx="15" cy="14" r="5" />
          <path d="M18.6 17.6 23 22" />
        </svg>
        <span>Invoice Lens</span>
      </Link>
      <nav aria-label={t('Pages')}>
        <Link href="/" aria-current={path === '/' ? 'page' : undefined}>{t('Spending')}</Link>
        <Link href="/invoices" aria-current={path.startsWith('/invoices') ? 'page' : undefined}>{t('Invoices')}</Link>
      </nav>
      <div className="preferences">
        <button
          onClick={() => {
            remember('lang', lang === 'en' ? 'pt-BR' : 'en');
            router.refresh();
          }}
          lang={lang === 'en' ? 'pt-BR' : 'en'}
        >
          {lang === 'en' ? 'Português' : 'English'}
        </button>
        <button onClick={flipTheme} aria-label={t('Switch between light and dark')}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8" /><path className="half" d="M12 4a8 8 0 0 1 0 16z" /></svg>
        </button>
      </div>
    </header>
  );
}
