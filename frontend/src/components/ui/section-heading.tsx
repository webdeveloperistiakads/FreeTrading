import type { ReactNode } from 'react';

interface SectionHeadingProps {
  id: string;
  title: string;
  /** Sits at the end of the row: a link or a timer. */
  action?: ReactNode;
}

export function SectionHeading({ id, title, action }: SectionHeadingProps) {
  return (
    <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
      <h2 id={id} className="text-h2">
        {title}
      </h2>
      {action}
    </div>
  );
}

