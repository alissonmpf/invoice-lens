'use client';

import Link from 'next/link';
import type { CSSProperties } from 'react';
import type { Money, Summary } from '../lib/types.ts';
import { useLocale } from './Locale.tsx';

const share = (value: Money, max: number) => ({ '--share': `${max ? (Number(value) / max) * 100 : 0}%` }) as CSSProperties;

export type Bar = { id: string; label: string; total: Money; note?: string; href?: string };

export function BarList({ bars }: { bars: Bar[] }) {
  const { money, count } = useLocale();
  const max = Math.max(...bars.map((b) => Number(b.total)));
  const sum = bars.reduce((total, b) => total + Number(b.total), 0);
  return (
    <ul className="bars">
      {bars.map((b) => (
        <li key={b.id} style={share(b.total, max)}>
          <span className="bar-label">{b.href ? <Link href={b.href}>{b.label}</Link> : b.label}</span>
          <span className="bar-value">{money(b.total)}</span>
          <span className="bar-note">{b.note} {sum > 0 && `${count(Math.round((Number(b.total) / sum) * 100))}%`}</span>
        </li>
      ))}
    </ul>
  );
}

/** One column per month, each a link to that month alone. On a phone the columns lie down as rows. */
export function MonthChart({ months, query }: { months: Summary['months']; query: string }) {
  const { money, shortMoney, month, longMonth } = useLocale();
  const max = Math.max(...months.map((m) => Number(m.total)));
  return (
    <ol className="months">
      {months.map((m, i) => {
        const [year, number] = m.month.split('-').map(Number);
        const params = new URLSearchParams(query);
        params.set('start', m.month);
        params.set('end', new Date(Date.UTC(year, number, 0)).toISOString().slice(0, 10));
        return (
          <li key={m.month} style={share(m.total, max)}>
            <Link href={`/?${params}`} aria-label={`${longMonth(m.month)}: ${money(m.total)}`} title={money(m.total)}>
              <span className="month-value">{shortMoney(m.total)}</span>
              <span className="month-bar" />
              <span className="month-name">{month(m.month)}{(i === 0 || number === 1) && <small> {year}</small>}</span>
            </Link>
          </li>
        );
      })}
    </ol>
  );
}
