import type { Metadata } from 'next';
import { cookies } from 'next/headers';
import type { ReactNode } from 'react';
import { Header } from '../components/Header.tsx';
import { LocaleProvider } from '../components/Locale.tsx';
import { getLocale } from '../lib/server.ts';
import './styles.css';

export const metadata: Metadata = {
  title: { default: 'Invoice Lens', template: '%s · Invoice Lens' },
  description: 'Reads NF-e files and shows what was spent, with whom and on what.',
};

export default async function Layout({ children }: { children: ReactNode }) {
  const { lang, t } = await getLocale();
  const theme = (await cookies()).get('theme')?.value;
  return (
    // The theme button edits data-theme directly, so React must not compare it with its own copy.
    <html lang={lang} data-theme={theme === 'dark' || theme === 'light' ? theme : undefined} suppressHydrationWarning>
      <body>
        <LocaleProvider lang={lang}>
          <a className="skip" href="#content">{t('Skip to content')}</a>
          <Header />
          <main id="content" tabIndex={-1}>{children}</main>
        </LocaleProvider>
      </body>
    </html>
  );
}
