import { useState, type ReactNode } from 'react';

export type TooltipRow = { key: string; color?: string; label: string; value: string };
export type TooltipContent = { title: string; rows: TooltipRow[] };
type State = { x: number; y: number; content: TooltipContent } | undefined;

/** One floating readout per chart. Positions are relative to the chart container. */
export function useChartTooltip() {
  const [state, setState] = useState<State>();
  return {
    show: (x: number, y: number, content: TooltipContent) => setState({ x, y, content }),
    hide: () => setState(undefined),
    element: state ? <ChartTooltip {...state} /> : null,
  };
}

function ChartTooltip({ x, y, content }: { x: number; y: number; content: TooltipContent }) {
  return (
    <div className="chart-tooltip" style={{ left: x, top: y }} role="status">
      <div className="chart-tooltip__title">{content.title}</div>
      {content.rows.map((row) => (
        <div className="chart-tooltip__row" key={row.key}>
          {row.color ? <i className="line-key" style={{ background: row.color }} /> : <i className="line-key line-key--none" />}
          <strong>{row.value}</strong>
          <span>{row.label}</span>
        </div>
      ))}
    </div>
  );
}

export function Legend({ items }: { items: { key: string; label: ReactNode; color: string; kind?: 'rect' | 'line' }[] }) {
  return (
    <ul className="legend" aria-label="Legend">
      {items.map((item) => (
        <li key={item.key}>
          <i className={item.kind === 'line' ? 'legend__line' : 'legend__rect'} style={{ background: item.color }} />
          {item.label}
        </li>
      ))}
    </ul>
  );
}
