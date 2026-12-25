'use client';

import Form from 'next/form';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useRef, type FormEvent, type ReactNode } from 'react';
import type { Supplier } from '../lib/types.ts';
import { useLocale } from './Locale.tsx';

/** A GET form: the filters live in the address, so a filtered view can be bookmarked or shared. */
export function Filters({ query, suppliers, children }: { query: string; suppliers: Supplier[]; children?: ReactNode }) {
  const { t } = useLocale();
  const path = usePathname();
  const form = useRef<HTMLFormElement>(null);

  // A chart link or the back button changes the address without touching the fields.
  useEffect(() => {
    const current = new URLSearchParams(query);
    for (const field of form.current?.querySelectorAll<HTMLInputElement | HTMLSelectElement>('[name]') ?? []) {
      if (field.type === 'checkbox') (field as HTMLInputElement).checked = current.has(field.name);
      else field.value = current.get(field.name) ?? '';
    }
  }, [query]);

  const submit = (event: FormEvent<HTMLFormElement>) => {
    // While the year 2026 is typed the date passes through 0002, which `min` makes invalid.
    if (event.currentTarget.checkValidity()) event.currentTarget.requestSubmit();
  };

  return (
    <Form ref={form} action={path} className="filters" onChange={submit}>
      <label>
        {t('From')}
        <input type="date" name="start" min="2000-01-01" />
      </label>
      <label>
        {t('To')}
        <input type="date" name="end" min="2000-01-01" />
      </label>
      <label>
        {t('Supplier')}
        <select name="supplier">
          <option value="">{t('All')}</option>
          {suppliers.map((s) => <option key={s.supplier_tax_id} value={s.supplier_tax_id}>{s.supplier_name}</option>)}
        </select>
      </label>
      {children}
      {query && <Link className="clear" href={path}>{t('Clear')}</Link>}
    </Form>
  );
}
