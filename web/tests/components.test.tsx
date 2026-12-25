import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { BarList, MonthChart } from '../components/Charts.tsx';
import { CategorySelect } from '../components/CategorySelect.tsx';
import { DeleteInvoice } from '../components/DeleteInvoice.tsx';
import { Upload } from '../components/Upload.tsx';
import { answer, show } from './helpers.tsx';

const router = { refresh: vi.fn(), replace: vi.fn() };
vi.mock('next/navigation', () => ({ useRouter: () => router, usePathname: () => '/' }));
beforeEach(() => {
  router.refresh.mockClear();
  router.replace.mockClear();
});

const xml = (n: number) => new File(['<x/>'], `${n}.xml`, { type: 'text/xml' });

describe('Upload', () => {
  it('sends the files in batches, classifies once and refreshes the page', async () => {
    const imported = (n: number) => Array.from({ length: n }, () => ({ file: 'a.xml', status: 'imported' }));
    const fetch = answer(imported(20), imported(5), { classified: 3, pending: 0, problem: null });
    show(<Upload />);
    await userEvent.upload(screen.getByLabelText('Choose XML files'), Array.from({ length: 25 }, (_, n) => xml(n)));
    expect(await screen.findByText('Imported: 25. Already here: 0. Rejected: 0.')).toBeVisible();
    expect(fetch.mock.calls.map(([url]) => url)).toEqual(['/api/invoices', '/api/invoices', '/api/classify']);
    expect((fetch.mock.calls[1][1]!.body as FormData).getAll('files')).toHaveLength(5);
    expect(router.refresh).toHaveBeenCalledOnce();
  });

  it('names each rejected file with the reason, and does not classify when nothing came in', async () => {
    const fetch = answer([
      { file: 'boleto.xml', status: 'rejected', reason: 'The file is not an NF-e.' },
      { file: 'b.xml', status: 'repeated' },
    ]);
    show(<Upload />, 'pt-BR');
    await userEvent.upload(screen.getByLabelText('Escolher arquivos XML'), [xml(1), xml(2)]);
    expect(await screen.findByText('Importadas: 0. Já existentes: 1. Recusadas: 1.')).toBeVisible();
    expect(screen.getByText('boleto.xml').parentElement).toHaveTextContent('O arquivo não é uma NF-e.');
    expect(fetch).toHaveBeenCalledOnce();
  });

  it.each([
    [{ classified: 0, pending: 4, problem: null }, 'Claude is not set up, so categories were guessed from the product code.'],
    [
      { classified: 0, pending: 4, problem: 'The Claude API could not be reached.' },
      'The Claude API could not be reached. Categories were guessed from the product code.',
    ],
  ])('says when the categories are a guess', async (classified, message) => {
    answer([{ file: '1.xml', status: 'imported' }], classified);
    show(<Upload />);
    await userEvent.upload(screen.getByLabelText('Choose XML files'), xml(1));
    expect(await screen.findByText(message)).toBeVisible();
  });

  it('keeps what was imported when the API stops halfway', async () => {
    answer([{ file: '1.xml', status: 'imported' }], new TypeError('network'));
    show(<Upload />);
    await userEvent.upload(screen.getByLabelText('Choose XML files'), Array.from({ length: 21 }, (_, n) => xml(n)));
    expect(await screen.findByText(/The API stopped answering/)).toBeVisible();
    expect(screen.getByText('Imported: 1. Already here: 0. Rejected: 0.')).toBeVisible();
    expect(router.refresh).toHaveBeenCalledOnce();
  });
});

describe('CategorySelect', () => {
  const item = { description: 'TONER', ncm: '84439933', category: 'Furniture', source: 'rule' as const };

  it('saves the choice for the product and says where the current one came from', async () => {
    const fetch = answer(204);
    show(<CategorySelect item={item} />);
    expect(screen.getByText('by product code')).toBeVisible();
    await userEvent.selectOptions(screen.getByLabelText('Category of TONER'), 'Office supplies');
    expect(JSON.parse(fetch.mock.calls[0][1]!.body as string)).toEqual({
      description: 'TONER', ncm: '84439933', category: 'Office supplies',
    });
    await waitFor(() => expect(router.refresh).toHaveBeenCalledOnce());
  });

  it('says when it was not saved', async () => {
    answer(500);
    show(<CategorySelect item={item} />);
    await userEvent.selectOptions(screen.getByLabelText('Category of TONER'), 'Other');
    expect(await screen.findByRole('alert')).toHaveTextContent('Not saved. Try again.');
    expect(router.refresh).not.toHaveBeenCalled();
  });
});

describe('DeleteInvoice', () => {
  it('asks first, then deletes and leaves the page', async () => {
    const fetch = answer(204);
    show(<DeleteInvoice invoiceKey="K1" number={42} />);
    await userEvent.click(screen.getByRole('button', { name: 'Delete invoice' }));
    expect(fetch).not.toHaveBeenCalled();
    const dialog = screen.getByRole('dialog', { name: 'Delete invoice 42?' });
    await userEvent.click(dialog.querySelector('.danger')!);
    expect(fetch).toHaveBeenCalledWith('/api/invoices/K1', { method: 'DELETE' });
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith('/invoices'));
  });

  it('stays open when the API fails', async () => {
    answer(new TypeError('network'));
    show(<DeleteInvoice invoiceKey="K1" number={42} />);
    await userEvent.click(screen.getByRole('button', { name: 'Delete invoice' }));
    await userEvent.click(screen.getByRole('dialog').querySelector('.danger')!);
    expect(await screen.findByRole('alert')).toHaveTextContent('Not deleted. Try again.');
    expect(router.replace).not.toHaveBeenCalled();
  });
});

describe('Charts', () => {
  it('sizes the bars against the largest and shows each share of the total', () => {
    show(<BarList bars={[{ id: 'a', label: 'Paper', total: '300.00', href: '/?supplier=a' }, { id: 'b', label: 'Ink', total: '100.00' }]} />);
    const [first, second] = screen.getAllByRole('listitem');
    expect(first).toHaveTextContent('R$300.00');
    expect(first).toHaveTextContent('75%');
    expect(first.style.getPropertyValue('--share')).toBe('100%');
    expect(Number.parseFloat(second.style.getPropertyValue('--share'))).toBeCloseTo(33.3, 1);
    expect(screen.getByRole('link', { name: 'Paper' })).toHaveAttribute('href', '/?supplier=a');
  });

  it('links each month to its first and last day, keeping the supplier', () => {
    show(<MonthChart months={[{ month: '2028-02-01', total: '10.00' }, { month: '2028-03-01', total: '0' }]} query="supplier=a" />);
    expect(screen.getByRole('link', { name: 'February 2028: R$10.00' })).toHaveAttribute(
      'href', '/?supplier=a&start=2028-02-01&end=2028-02-29');
    expect(screen.getByRole('link', { name: 'March 2028: R$0.00' })).toBeVisible();
  });
});
