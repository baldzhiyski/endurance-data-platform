import type { ReactNode } from 'react';

type Props = {
  id: string;
  checkpoint: string;
  title: string;
  subtitle?: ReactNode;
  action?: ReactNode;
  className?: string;
  children: ReactNode;
};

/**
 * The card every dashboard section sits in. The small label above the title
 * reads like a race checkpoint ("CP 03"), so the page scans as a route from
 * the headline numbers down to single sessions.
 */
export function Panel({ id, checkpoint, title, subtitle, action, className, children }: Props) {
  return (
    <section className={`panel ${className ?? ''}`} aria-labelledby={`${id}-title`}>
      <header className="panel__head">
        <div>
          <p className="panel__checkpoint">{checkpoint}</p>
          <h2 className="panel__title" id={`${id}-title`}>{title}</h2>
          {subtitle && <p className="panel__subtitle">{subtitle}</p>}
        </div>
        {action}
      </header>
      {children}
    </section>
  );
}
