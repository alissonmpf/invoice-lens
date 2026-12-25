import Link from 'next/link';
import { Boxes } from '../components/Boxes.tsx';
import { BarList, MonthChart } from '../components/Charts.tsx';
import { Filters } from '../components/Filters.tsx';
import { Upload } from '../components/Upload.tsx';
import { get, getLocale, readFilters, type Search } from '../lib/server.ts';
import type { Summary, Supplier } from '../lib/types.ts';

export default async function Spending({ searchParams }: { searchParams: Search }) {
  const query = (await readFilters(searchParams)).toString();
  const [{ t, money, count, lang }, summary, suppliers] = await Promise.all([
    getLocale(), get<Summary>(`summary?${query}`), get<Supplier[]>('suppliers'),
  ]);

  if (!suppliers.length) {
    return (
      <>
        <h1>{t('Start with your invoices')}</h1>
        <p className="lead">{t('Send the XML files of the NF-e your suppliers issued. Each one is checked, its products are put into categories and the totals appear here.')}</p>
        <Upload />
      </>
    );
  }

  const { totals, flagged } = summary;
  const flaggedLink = `/invoices?${new URLSearchParams([...new URLSearchParams(query), ['flagged', '1']])}`;
  const withSupplier = (id: string) => {
    const params = new URLSearchParams(query);
    params.set('supplier', id);
    return `/?${params}`;
  };

  return (
    <>
      <div className="page-head">
        <h1>{t('Spending')}</h1>
        <Filters query={query} suppliers={suppliers} />
        <a className="button quiet" href={`/api/export?${query}&lang=${lang}`} download>{t('Export to Excel')}</a>
      </div>
      <Boxes boxes={[
        { label: t('Total spent'), value: money(totals.total), tone: 'main', wide: true },
        { label: t('Invoices'), value: count(totals.invoices) },
        { label: t('Suppliers'), value: count(totals.suppliers) },
        flagged.invoices
          ? { label: t('With warnings'), tone: 'warn', wide: true, value: <Link href={flaggedLink}>{count(flagged.invoices)} <small>{money(flagged.total)}</small></Link> }
          : { label: t('With warnings'), value: count(0), wide: true },
      ]} />
      <Boxes title={t('Taxes in the invoices')} boxes={[
        { label: 'ICMS', value: money(totals.icms) },
        { label: 'ICMS-ST', value: money(totals.icms_st) },
        { label: 'IPI', value: money(totals.ipi) },
        { label: 'PIS', value: money(totals.pis) },
        { label: 'COFINS', value: money(totals.cofins) },
        { label: 'IBS', value: money(totals.ibs) },
        { label: 'CBS', value: money(totals.cbs) },
      ]} />
      {totals.invoices ? (
        <>
          <section className="panel">
            <h2>{t('By month')}</h2>
            <MonthChart months={summary.months} query={query} />
          </section>
          <div className="columns">
            <section className="panel">
              <h2>{t('By supplier')}</h2>
              <BarList bars={summary.suppliers.map((s) => ({
                id: s.supplier_tax_id, label: s.supplier_name, total: s.total, href: withSupplier(s.supplier_tax_id),
                note: s.invoices === 1 ? t('1 invoice,') : t('{n} invoices,', { n: count(s.invoices) }),
              }))} />
            </section>
            <section className="panel">
              <h2>{t('By category')}</h2>
              <BarList bars={summary.categories.map((c) => ({
                id: c.category ?? '', label: t(c.category ?? 'Unclassified'), total: c.total ?? '0',
                note: c.items === 1 ? t('1 item,') : t('{n} items,', { n: count(c.items) }),
              }))} />
            </section>
          </div>
        </>
      ) : <p className="message">{t('No invoices match these filters.')}</p>}
    </>
  );
}
