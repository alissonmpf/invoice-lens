import type { Metadata } from 'next';
import Link from 'next/link';
import { cache } from 'react';
import { Boxes } from '../../../components/Boxes.tsx';
import { CategorySelect } from '../../../components/CategorySelect.tsx';
import { DeleteInvoice } from '../../../components/DeleteInvoice.tsx';
import { taxId } from '../../../lib/locale.ts';
import { get, getLocale } from '../../../lib/server.ts';
import type { Invoice, Item } from '../../../lib/types.ts';

type Props = { params: Promise<{ key: string }> };

const load = cache((key: string) => get<Invoice & { items: Item[] }>(`invoices/${encodeURIComponent(key)}`));

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const [{ t }, { number }] = await Promise.all([getLocale(), load((await params).key)]);
  return { title: t('Invoice {number}', { number }) };
}

export default async function InvoicePage({ params }: Props) {
  const [{ t, money, date, quantity, issue }, invoice] = await Promise.all([getLocale(), load((await params).key)]);
  const flaggedLines = new Set(invoice.issues.map((i) => i.line));

  return (
    <>
      <p><Link href="/invoices">{t('All invoices')}</Link></p>
      <div className="page-head">
        <h1>{t('Invoice {number}', { number: invoice.number })}</h1>
        <DeleteInvoice invoiceKey={invoice.key} number={invoice.number} />
      </div>
      {invoice.issues.length > 0 && (
        <section className="issues" aria-labelledby="issues-title">
          <h2 id="issues-title">{t('Check before paying')}</h2>
          <ul>
            {invoice.issues.map((found, n) => (
              <li key={n}>
                {found.other_key ? <Link href={`/invoices/${found.other_key}`}>{issue(found)}</Link> : issue(found)}
              </li>
            ))}
          </ul>
        </section>
      )}
      <Boxes title={t('Issuer')} boxes={[
        { label: t('Supplier'), value: invoice.supplier_name, wide: true },
        { label: t('Tax id'), value: <span className="code">{taxId(invoice.supplier_tax_id)}</span> },
        { label: t('Issued on'), value: date(invoice.issued_on) },
        { label: t('Series'), value: invoice.series },
        { label: t('Access key'), value: <span className="key">{invoice.key.match(/.{4}/g)!.join(' ')}</span>, wide: true },
      ]} />
      <Boxes title={t('Totals and taxes')} boxes={[
        { label: t('Products'), value: money(invoice.products) },
        { label: t('Discount'), value: money(invoice.discount) },
        { label: t('Freight'), value: money(invoice.freight) },
        { label: t('Other costs'), value: money(invoice.other) },
        { label: 'ICMS', value: money(invoice.icms) },
        { label: 'ICMS-ST', value: money(invoice.icms_st) },
        { label: 'IPI', value: money(invoice.ipi) },
        { label: 'PIS', value: money(invoice.pis) },
        { label: 'COFINS', value: money(invoice.cofins) },
        { label: 'IBS', value: money(invoice.ibs) },
        { label: 'CBS', value: money(invoice.cbs) },
        { label: t('Total'), value: money(invoice.total), tone: 'main' },
      ]} />
      <section className="form">
        <h2>{t('Products')}</h2>
        <table className="items">
          <thead>
            <tr>
              <th>{t('Description')}</th><th>{t('Category')}</th><th>NCM</th>
              <th className="num">{t('Quantity')}</th><th className="num">{t('Unit price')}</th><th className="num">{t('Total')}</th>
            </tr>
          </thead>
          <tbody>
            {invoice.items.map((i) => (
              <tr key={i.line} data-flagged={flaggedLines.has(i.line) || undefined}>
                <td><small>{i.line}</small> {i.description}</td>
                <td><CategorySelect item={i} /></td>
                <td data-label="NCM">{i.ncm}</td>
                <td className="num" data-label={t('Quantity')}>{quantity(i.quantity)} {i.unit}</td>
                <td className="num" data-label={t('Unit price')}>{money(i.unit_price)}</td>
                <td className="num" data-label={t('Total')}>{money(i.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted">{t('A category applies to the product, so changing it here changes it on every invoice.')}</p>
      </section>
    </>
  );
}
