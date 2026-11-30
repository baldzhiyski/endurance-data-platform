import { useElementWidth } from './useElementWidth';

/**
 * A small trend line without axes, for the headline figures. It stretches to
 * the width of its tile. The latest point is drawn in the accent colour so the
 * eye lands on "now". Example: weekly hours [3.1, 4.0, 2.6, 4.4] draw a line
 * ending in a dot at 4.4.
 */
export function Sparkline({ values, height = 36, color = '#c5ee78' }: { values: number[]; height?: number; color?: string }) {
  const [ref, width] = useElementWidth<HTMLDivElement>(160);
  const pad = 4;
  const max = Math.max(...values, 1e-9);
  const x = (i: number) => pad + (i / Math.max(values.length - 1, 1)) * (width - pad * 2);
  const y = (v: number) => height - pad - (v / max) * (height - pad * 2);
  const points = values.map((v, i) => `${x(i)},${y(v)}`).join(' ');
  const last = values.length - 1;

  return (
    <div ref={ref} className="sparkline" aria-hidden="true">
      {values.length > 1 && (
        <svg width={width} height={height}>
          <path d={`M${x(0)},${height - pad} L${points.replaceAll(' ', ' L')} L${x(last)},${height - pad} Z`} fill={color} opacity={0.12} />
          <polyline points={points} fill="none" stroke="#7d8b8a" strokeWidth={1.5} strokeLinejoin="round" />
          <circle cx={x(last)} cy={y(values[last])} r={3.5} fill={color} stroke="#0f1514" strokeWidth={2} />
        </svg>
      )}
    </div>
  );
}
