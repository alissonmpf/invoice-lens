import type { Metadata } from 'next';
import Link from 'next/link';
import { Filters } from '../../components/Filters.tsx';
import { Upload } from '../../components/Upload.tsx';
import { get, getLocale, readFilters, type Search } from '../../lib/server.ts';
import type { Invoice, Supplier } from '../../lib/types.ts';

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getLocale()).t('Invoices') };
}

export default async function Invoices({ searchParams }: { searchParams: Search }) {
  const query = await readFilters(searchParams);
  const flagged = (await searchParams).flagged === '1';
  const [{ t, money, date, issue }, all, suppliers] = await Promise.all([
    getLocale(), get<Invoice[]>(`invoices?${query}`), get<Supplier[]>('suppliers'),
  ]);
  const invoices = flagged ? all.filter((i) => i.issues.length) : all;
  if (flagged) query.set('flagged', '1');

  return (
    <>
      <h1>{t('Invoices')}</h1>
      <Upload />
      {suppliers.length > 0 && (
        <Filters query={query.toString()} suppliers={suppliers}>
          <label className="check">
            <input type="checkbox" name="flagged" value="1" /> {t('Only with warnings')}
          </label>
        </Filters>
      )}
      {invoices.length > 0 ? (
        <table className="invoices">
          <thead>
            <tr>
              <th>{t('Issued on')}</th><th>{t('Number')}</th><th>{t('Supplier')}</th>
              <th className="num">{t('Total')}</th><th>{t('Warnings')}</th>
            </tr>
          </thead>
          <tbody>
            {/* Every row at once, fine up to a few thousand; page it in the API past that. */}
            {invoices.map((i) => (
              <tr key={i.key} data-flagged={i.issues.length > 0 || undefined}>
                <td>{date(i.issued_on)}</td>
                <td><Link href={`/invoices/${i.key}`} prefetch={false}>{i.number}</Link></td>
                <td>{i.supplier_name}</td>
                <td className="num">{money(i.total)}</td>
                <td>{i.issues.map((found, n) => <p key={n}>{issue(found)}</p>)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : suppliers.length > 0 && <p className="message">{t('No invoices match these filters.')}</p>}
    </>
  );
}
