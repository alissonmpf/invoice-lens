import pt from '../i18n/pt-BR.json' with { type: 'json' };
import type { Issue } from './types.ts';

export type Lang = 'pt-BR' | 'en';
type Params = Record<string, string | number>;
type Numeric = number | string;

/** Texts and formats for a language. The English text is the key; pt-BR.json has the Portuguese. */
export function locale(lang: Lang) {
  const dictionary: Record<string, string> = lang === 'en' ? {} : pt;
  const region = lang === 'en' ? 'en-US' : 'pt-BR';
  const number = (options: Intl.NumberFormatOptions) => {
    const format = new Intl.NumberFormat(region, options);
    return (n: Numeric) => format.format(n as number);
  };
  const day = (options: Intl.DateTimeFormatOptions) => {
    const format = new Intl.DateTimeFormat(region, { ...options, timeZone: 'UTC' });
    return (iso: string) => format.format(new Date(iso));
  };

  const t = (text: string, params: Params = {}) =>
    (dictionary[text] ?? text).replace(/\{(\w+)\}/g, (_, name) => String(params[name]));
  const money = number({ style: 'currency', currency: 'BRL' });

  return {
    lang,
    t,
    money,
    shortMoney: number({ style: 'currency', currency: 'BRL', notation: 'compact', maximumFractionDigits: 1 }),
    count: number({}),
    quantity: number({ maximumFractionDigits: 4 }),
    date: day({ day: '2-digit', month: '2-digit', year: 'numeric' }),
    month: day({ month: 'short' }),
    longMonth: day({ month: 'long', year: 'numeric' }),

    issue({ kind, line = 0, expected = 0, stated = 0, other_number = 0 }: Issue): string {
      const values = { line, expected: money(expected), stated: money(stated), number: other_number };
      switch (kind) {
        case 'duplicate':
          return t('Looks like a repeat of invoice {number}', values);
        case 'price_jump':
          return t('Line {line}: {stated} each, usually {expected}', values);
        case 'item_math':
          return t('Line {line}: quantity times price gives {expected}, the invoice says {stated}', values);
        case 'products_sum':
          return t('The items add up to {expected}, the invoice says {stated}', values);
        case 'total_mismatch':
          return t('The total should be {expected}, the invoice says {stated}', values);
        case 'bad_key':
          return t('The access key has the wrong check digit');
        case 'not_authorized':
          return t('The file has no proof that the invoice was authorized');
        case 'test_environment':
          return t('Issued in the test environment, with no fiscal value');
        case 'return':
          return t('This is a return, not a purchase');
        default:
          return kind;
      }
    },
  };
}

/** 11.111.111/0001-00 for a company, letters included, and 111.111.111-00 for a person. */
export function taxId(id: string): string {
  return id.length === 14
    ? id.replace(/^(.{2})(.{3})(.{3})(.{4})(.{2})$/, '$1.$2.$3/$4-$5')
    : id.replace(/^(.{3})(.{3})(.{3})(.{2})$/, '$1.$2.$3-$4');
}
