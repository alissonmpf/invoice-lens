import type { ReactNode } from 'react';

export type Box = { label: string; value: ReactNode; tone?: 'warn' | 'main'; wide?: boolean };

/** Fields in joined boxes with a small label on top, the way the printed invoice (DANFE) shows them. */
export function Boxes({ title, boxes }: { title?: string; boxes: Box[] }) {
  return (
    <section className="form">
      {title && <h2>{title}</h2>}
      <dl className="boxes">
        {boxes.map((b) => (
          <div key={b.label} data-tone={b.tone} data-wide={b.wide || undefined}>
            <dt>{b.label}</dt>
            <dd>{b.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
