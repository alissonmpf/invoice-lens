import { cookies } from 'next/headers';
import { notFound } from 'next/navigation';
import { API_URL } from './config.ts';
import { locale } from './locale.ts';

export type Search = Promise<Record<string, string | string[] | undefined>>;

/** The language comes from a cookie, so the server already renders the right one. */
export async function getLocale() {
  return locale((await cookies()).get('lang')?.value === 'en' ? 'en' : 'pt-BR');
}

export async function get<T>(path: string): Promise<T> {
  const response = await fetch(`${API_URL}/api/${path}`, { cache: 'no-store' });
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error(`GET ${path} answered ${response.status}`);
  return response.json();
}

/** The filters in the page's address, checked, as a query string for the API. */
export async function readFilters(search: Search) {
  const found = await search;
  const query = new URLSearchParams();
  for (const name of ['start', 'end'] as const) {
    const value = found[name];
    if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value))) {
      query.set(name, value);
    }
  }
  if (typeof found.supplier === 'string' && found.supplier) query.set('supplier', found.supplier);
  return query;
}
