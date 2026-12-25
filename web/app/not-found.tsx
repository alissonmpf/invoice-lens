import Link from 'next/link';
import { getLocale } from '../lib/server.ts';

export default async function NotFound() {
  const { t } = await getLocale();
  return (
    <section className="message">
      <h1>{t('Page not found')}</h1>
      <p>{t('The address may be wrong, or the invoice was deleted.')}</p>
      <Link className="button" href="/invoices">{t('See all invoices')}</Link>
    </section>
  );
}
