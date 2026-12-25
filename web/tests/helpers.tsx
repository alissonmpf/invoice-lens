import { render } from '@testing-library/react';
import type { ReactNode } from 'react';
import { vi } from 'vitest';
import { LocaleProvider } from '../components/Locale.tsx';
import type { Lang } from '../lib/locale.ts';

export const show = (node: ReactNode, lang: Lang = 'en') => render(<LocaleProvider lang={lang}>{node}</LocaleProvider>);

/** Answers each request in turn, and records them all. */
export function answer(...replies: (object | number | Error)[]) {
  const fetch = vi.fn(async (_url: string, _init?: RequestInit) => {
    const reply = replies.shift();
    if (reply instanceof Error) throw reply;
    return typeof reply === 'number' ? new Response(null, { status: reply }) : Response.json(reply);
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}
