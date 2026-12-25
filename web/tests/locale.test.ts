import { readFileSync, globSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import pt from '../i18n/pt-BR.json';
import { locale, taxId } from '../lib/locale.ts';
import { CATEGORIES } from '../lib/types.ts';

const read = (pattern: string) => globSync(pattern).map((file) => readFileSync(file, 'utf8')).join('\n');
const web = read('{app,components,lib}/**/*.{ts,tsx}');
const api = read('../api/invoice_lens/*.py');

describe('translations', () => {
  it('cover every text on the screens', () => {
    const used = [...web.matchAll(/\bt\(\s*'((?:[^'\\]|\\.)+)'/g)].map((m) => m[1]);
    expect(used.length).toBeGreaterThan(60);
    expect([...used, ...CATEGORIES].filter((text) => !(text in pt))).toEqual([]);
  });

  it('cover every message and column the API writes', () => {
    const messages = [...api.matchAll(/(?:InvoiceError|ClassifierError)\("([^"]+)"/g)].map((m) => m[1]);
    const issues = [...api.matchAll(/^ {4}"[a-z_]+": "([^"]+)",$/gm)].map((m) => m[1]);
    expect(messages.length).toBeGreaterThan(8);
    expect(issues).toHaveLength(9);
    expect([...messages, ...issues].filter((text) => !(text in pt))).toEqual([]);
  });

  it('have no leftovers and keep the placeholders', () => {
    const source = web + api;
    expect(Object.keys(pt).filter((text) => !source.includes(text))).toEqual([]);
    const names = (text: string) => (text.match(/\{\w+\}/g) ?? []).toSorted().join();
    expect(Object.entries(pt).filter(([en, translated]) => names(en) !== names(translated))).toEqual([]);
  });
});

describe('formats', () => {
  it('keeps every cent of a long amount', () => {
    expect(locale('en').money('9007199254740993.07')).toBe('R$9,007,199,254,740,993.07');
    expect(locale('pt-BR').date('2026-12-05')).toBe('05/12/2026');
  });

  it('explains each issue in both languages', () => {
    const issue = { kind: 'price_jump', line: 2, stated: 49.9, expected: 25 };
    expect(locale('en').issue(issue)).toBe('Line 2: R$49.90 each, usually R$25.00');
    expect(locale('pt-BR').issue(issue).replace(/\s/g, ' ')).toBe('Item 2: R$ 49,90 por unidade, o normal é R$ 25,00');
    expect(locale('en').issue({ kind: 'duplicate', other_number: 12345 })).toBe('Looks like a repeat of invoice 12345');
  });

  it('punctuates tax ids with letters', () => {
    expect(taxId('8A8B8C8D000100')).toBe('8A.8B8.C8D/0001-00');
    expect(taxId('11122233344')).toBe('111.222.333-44');
  });
});
