import { useState, type PointerEvent } from 'react';
import type { LoadPoint } from '../../api/types';
import { duration, fromIsoDate, hours } from '../../lib/format';
import { Legend } from '../charts/ChartTooltip';
import { useElementWidth } from '../charts/useElementWidth';
import { Panel } from './Panel';

const HEIGHT = 250;
const MARGIN = { top: 14, right: 16, bottom: 28, left: 44 };
// Categorical slots 1 and 2 of the validated palette, in their fixed order.
const CHRONIC = '#338ced';
const ACUTE = '#e76624';

const dayFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

/**
 * Form over time, both lines in hours per week on one axis:
 *   "Last 7 days"   the training of the past week (moves fast)
 *   "Usual week"    the average week of the past 28 days (moves slowly)
 * When the orange line rises well above the blue one, the athlete is training
 * much more than usual. Example: 9 h against a usual 6 h is a ratio of 1.5.
 */
export function LoadChart({ load }: { load: LoadPoint[] }) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number>();

  const plotWidth = Math.max(0, width - MARGIN.left - MARGIN.right);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const peak = Math.max(3600, ...load.map((p) => Math.max(p.acute_seconds, p.chronic_weekly_seconds)));
  const step = [1, 2, 5, 10, 20].find((s) => peak / 3600 / s <= 5) ?? 50;
  const ticks = Array.from({ length: Math.ceil(peak / 3600 / step) + 1 }, (_, i) => i * step * 3600);
  const top = ticks[ticks.length - 1];
  const x = (i: number) => MARGIN.left + (load.length > 1 ? (i / (load.length - 1)) * plotWidth : plotWidth / 2);
  const y = (seconds: number) => MARGIN.top + plotHeight - (seconds / top) * plotHeight;

  const line = (pick: (p: LoadPoint) => number) => load.map((p, i) => `${x(i)},${y(pick(p))}`).join(' ');
  const chronicArea = `M${x(0)},${y(0)} L${line((p) => p.chronic_weekly_seconds).replaceAll(' ', ' L')} L${x(load.length - 1)},${y(0)} Z`;
  // Month starts make calm x-axis labels.
  const monthTicks = load.flatMap((p, i) => (fromIsoDate(p.day).getUTCDate() === 1 ? [i] : []));

  function onMove(event: PointerEvent<SVGRectElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const share = (event.clientX - box.left) / box.width;
    setHover(Math.round(share * (load.length - 1)));
  }

  const point = hover === undefined ? undefined : load[hover];

  return (
    <Panel
      id="load"
      checkpoint="CP 01 · Form"
      title="Last 7 days against your usual week"
      subtitle="Hours per week. Orange above blue means more training than usual."
      className="panel--wide"
    >
      <Legend items={[
        { key: 'acute', label: 'Last 7 days', color: ACUTE, kind: 'line' },
        { key: 'chronic', label: 'Usual week (28-day average)', color: CHRONIC, kind: 'line' },
      ]} />
      <div ref={ref} className="chart">
        <svg width={width} height={HEIGHT} role="img" aria-label="Acute and chronic training load over time">
          {ticks.map((tick) => (
            <g key={tick}>
              <line className={tick === 0 ? 'axis-line' : 'grid-line'} x1={MARGIN.left} x2={width - MARGIN.right} y1={y(tick)} y2={y(tick)} />
              <text className="tick" x={MARGIN.left - 8} y={y(tick)} dy="0.32em" textAnchor="end">{hours(tick)}</text>
            </g>
          ))}
          {monthTicks.map((i) => (
            <text key={i} className="tick" x={x(i)} y={HEIGHT - 8} textAnchor="middle">{dayFormat.format(fromIsoDate(load[i].day))}</text>
          ))}
          {load.length > 1 && (
            <>
              <path d={chronicArea} fill={CHRONIC} opacity={0.1} />
              <polyline className="series-line draw-in" points={line((p) => p.chronic_weekly_seconds)} stroke={CHRONIC} />
              <polyline className="series-line draw-in" points={line((p) => p.acute_seconds)} stroke={ACUTE} />
            </>
          )}
          {point && hover !== undefined && (
            <g pointerEvents="none">
              <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={MARGIN.top} y2={MARGIN.top + plotHeight} />
              <circle className="end-dot" cx={x(hover)} cy={y(point.chronic_weekly_seconds)} r={4.5} fill={CHRONIC} />
              <circle className="end-dot" cx={x(hover)} cy={y(point.acute_seconds)} r={4.5} fill={ACUTE} />
            </g>
          )}
          <rect
            className="hit-target hit-target--plain"
            x={MARGIN.left}
            y={MARGIN.top}
            width={plotWidth}
            height={plotHeight}
            onPointerMove={onMove}
            onPointerLeave={() => setHover(undefined)}
          />
        </svg>
        {point && hover !== undefined && (
          <div className="chart-tooltip" style={{ left: Math.min(x(hover) + 14, Math.max(8, width - 230)), top: MARGIN.top }}>
            <div className="chart-tooltip__title">{dayFormat.format(fromIsoDate(point.day))}</div>
            <div className="chart-tooltip__row"><i className="line-key" style={{ background: ACUTE }} /><strong>{duration(point.acute_seconds)}</strong><span>last 7 days</span></div>
            <div className="chart-tooltip__row"><i className="line-key" style={{ background: CHRONIC }} /><strong>{duration(point.chronic_weekly_seconds)}</strong><span>usual week</span></div>
            <div className="chart-tooltip__row"><i className="line-key line-key--none" /><strong>{point.ratio === null ? '–' : point.ratio.toFixed(2)}</strong><span>ratio</span></div>
          </div>
        )}
      </div>
    </Panel>
  );
}
