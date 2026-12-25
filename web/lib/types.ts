/** Money arrives as decimal text, which Intl formats without rounding it to a float first. */
export type Money = string;

export type Issue = {
  kind: string;
  line?: number;
  expected?: number;
  stated?: number;
  other_key?: string;
  other_number?: number;
};

export type Invoice = {
  key: string;
  number: number;
  series: number;
  issued_on: string;
  supplier_tax_id: string;
  supplier_name: string;
  products: Money;
  discount: Money;
  freight: Money;
  other: Money;
  icms_st: Money;
  total: Money;
  item_count: number;
  issues: Issue[];
} & Taxes;

export type Taxes = Record<'icms' | 'ipi' | 'pis' | 'cofins' | 'ibs' | 'cbs', Money>;

export type Item = {
  line: number;
  code: string;
  description: string;
  ncm: string;
  unit: string;
  quantity: string;
  unit_price: Money;
  total: Money;
  category: string | null;
  source: 'rule' | 'ai' | 'user' | null;
};

export type Supplier = { supplier_tax_id: string; supplier_name: string };

export type Summary = {
  totals: { invoices: number; suppliers: number; total: Money; icms_st: Money } & Taxes;
  suppliers: (Supplier & { invoices: number; total: Money })[];
  months: { month: string; total: Money }[];
  categories: { category: string | null; total: Money; items: number }[];
  flagged: { invoices: number; total: Money };
};

export type Upload = { file: string; status: 'imported' | 'repeated' | 'rejected'; reason?: string };

export const CATEGORIES = [
  'Office supplies',
  'IT and electronics',
  'Furniture',
  'Cleaning and hygiene',
  'Food and pantry',
  'Fuel and vehicles',
  'Tools and maintenance',
  'Packaging',
  'Safety gear',
  'Other',
];
