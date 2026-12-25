'use client';

import { useLocale } from '../components/Locale.tsx';

export default function Failure({ reset }: { reset: () => void }) {
  const { t } = useLocale();
  return (
    <section className="message">
      <h1>{t('The API is not answering')}</h1>
      <p>{t('Check that it is running, then try again.')}</p>
      <button className="button" onClick={reset}>{t('Try again')}</button>
    </section>
  );
}
