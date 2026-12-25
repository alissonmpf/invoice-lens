'use client';

import { createContext, useContext, useMemo, type ReactNode } from 'react';
import { locale, type Lang } from '../lib/locale.ts';

const Context = createContext(locale('pt-BR'));
export const useLocale = () => useContext(Context);

export function LocaleProvider({ lang, children }: { lang: Lang; children: ReactNode }) {
  return <Context value={useMemo(() => locale(lang), [lang])}>{children}</Context>;
}
