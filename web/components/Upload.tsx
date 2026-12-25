'use client';

import { useRouter } from 'next/navigation';
import { useState, type DragEvent } from 'react';
import type { Upload as Result } from '../lib/types.ts';
import { useLocale } from './Locale.tsx';

const BATCH = 20;

async function post(path: string, body?: FormData) {
  const response = await fetch(path, { method: 'POST', body });
  if (!response.ok) throw new Error(`${path} answered ${response.status}`);
  return response.json();
}

export function Upload() {
  const { t } = useLocale();
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [results, setResults] = useState<Result[] | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [over, setOver] = useState(false);

  const send = async (files: File[]) => {
    if (busy || !files.length) return;
    const found: Result[] = [];
    setResults(null);
    setNote(null);
    try {
      for (let start = 0; start < files.length; start += BATCH) {
        setBusy(t('Reading {n} of {total} files…', { n: start, total: files.length }));
        const body = new FormData();
        for (const file of files.slice(start, start + BATCH)) body.append('files', file);
        found.push(...(await post('/api/invoices', body)));
      }
      setResults(found);
      if (found.some((r) => r.status === 'imported')) {
        setBusy(t('Classifying the products…'));
        const { pending, problem } = await post('/api/classify');
        if (problem) setNote(`${t(problem)} ${t('Categories were guessed from the product code.')}`);
        else if (pending) setNote(t('Claude is not set up, so categories were guessed from the product code.'));
      }
    } catch {
      // Earlier batches are already saved, so their results are shown along with the failure.
      setResults(found);
      setNote(t('The API stopped answering. Send the files again: the ones already imported are skipped.'));
    } finally {
      setBusy(null);
      router.refresh();
    }
  };

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    send([...event.dataTransfer.files]);
  };

  const total = (status: Result['status']) => results?.filter((r) => r.status === status).length ?? 0;
  const rejected = results?.filter((r) => r.status === 'rejected') ?? [];

  return (
    <section className="upload" data-over={over || undefined} aria-busy={busy !== null} onDrop={drop}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}>
      <label className="button">
        {t('Choose XML files')}
        <input type="file" multiple accept=".xml,text/xml,application/xml" disabled={busy !== null}
          onChange={(e) => {
            send([...(e.target.files ?? [])]);
            e.target.value = ''; // lets the same file be chosen again
          }} />
      </label>
      <p className="muted">{t('or drop them here. Up to 2 MB each.')}</p>
      <div className="upload-status" role="status">
        {busy}
        {results && !busy && (
          <p>
            {t('Imported: {imported}. Already here: {repeated}. Rejected: {rejected}.', {
              imported: total('imported'), repeated: total('repeated'), rejected: rejected.length,
            })}
          </p>
        )}
        {note && <p>{note}</p>}
      </div>
      {rejected.length > 0 && (
        <ul className="rejected">
          {rejected.map((r, i) => <li key={i}><b>{r.file}</b> {t(r.reason ?? '')}</li>)}
        </ul>
      )}
    </section>
  );
}
