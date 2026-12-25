'use client';

import { useRouter } from 'next/navigation';
import { useRef, useState } from 'react';
import { useLocale } from './Locale.tsx';

export function DeleteInvoice({ invoiceKey, number }: { invoiceKey: string; number: number }) {
  const { t } = useLocale();
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const [failed, setFailed] = useState(false);

  const remove = async () => {
    const response = await fetch(`/api/invoices/${invoiceKey}`, { method: 'DELETE' }).catch(() => null);
    if (!response?.ok) return setFailed(true);
    router.replace('/invoices');
    router.refresh();
  };

  return (
    <>
      <button className="button quiet" onClick={() => dialog.current?.showModal()}>{t('Delete invoice')}</button>
      <dialog ref={dialog} aria-labelledby="delete-title" onClose={() => setFailed(false)}>
        <h2 id="delete-title">{t('Delete invoice {number}?', { number })}</h2>
        <p>{t('It leaves the totals and the reports. Sending the XML file again brings it back.')}</p>
        {failed && <p className="failure" role="alert">{t('Not deleted. Try again.')}</p>}
        <div className="actions">
          <button className="button quiet" onClick={() => dialog.current?.close()}>{t('Keep it')}</button>
          <button className="button danger" onClick={remove}>{t('Delete invoice')}</button>
        </div>
      </dialog>
    </>
  );
}
