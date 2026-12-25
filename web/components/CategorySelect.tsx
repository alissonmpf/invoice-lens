'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { CATEGORIES, type Item } from '../lib/types.ts';
import { useLocale } from './Locale.tsx';

export function CategorySelect({ item }: { item: Pick<Item, 'description' | 'ncm' | 'category' | 'source'> }) {
  const { t } = useLocale();
  const router = useRouter();
  const [state, setState] = useState<'idle' | 'saving' | 'failed'>('idle');

  const save = async (category: string) => {
    setState('saving');
    const response = await fetch('/api/labels', {
      method: 'PUT',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ description: item.description, ncm: item.ncm, category }),
    }).catch(() => null);
    setState(response?.ok ? 'idle' : 'failed');
    if (response?.ok) router.refresh();
  };

  const origin = { rule: t('by product code'), ai: t('by Claude'), user: t('by you') };
  return (
    <span className="category">
      <select aria-label={t('Category of {product}', { product: item.description })} value={item.category ?? ''}
        disabled={state === 'saving'} onChange={(e) => save(e.target.value)}>
        {!item.category && <option value="">{t('Unclassified')}</option>}
        {CATEGORIES.map((c) => <option key={c} value={c}>{t(c)}</option>)}
      </select>
      <small role={state === 'failed' ? 'alert' : undefined}>
        {state === 'failed' ? t('Not saved. Try again.') : item.source && origin[item.source]}
      </small>
    </span>
  );
}
