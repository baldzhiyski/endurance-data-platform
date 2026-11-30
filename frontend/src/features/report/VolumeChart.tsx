import { useState, type KeyboardEvent } from 'react';
import { Button, Paper, Typography } from '@mui/material';
import type { Period, PeriodSummary } from '../../api/types';
import { duration, hours, periodLabel, signedPercent } from '../../lib/format';
import { Legend, useChartTooltip, type TooltipContent } from '../charts/ChartTooltip';
import { useElementWidth } from '../charts/useElementWidth';
import { orderSports, sportInfo } from './sports';

const HEIGHT = 260;
const MARGIN = { top: 16, right: 12, bottom: 30, left: 44 };
const MAX_BAR = 24; // columns never get thicker than this, however wide the screen
const GAP = 2; // surface-coloured gap between stacked segments
const AVERAGE_COLOR = '#d6dede';

type Props = {
  periods: PeriodSummary[];
  period: Period;
  selected: string | undefined;
  onSelect: (start: string) => void;
};

/**
 * Training time per week or month, stacked by sport, with the rolling average
 * as a line on the same hours axis. Each column is a button: click or press
 * Enter to select that period for the panels below.
 */
export function VolumeChart({ periods, period, selected, onSelect }: Props) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const tooltip = useChartTooltip();
  const [showTable, setShowTable] = useState(false);

  const oldestFirst = [...periods].reverse();
  const sports = orderSports(periods.flatMap((p) => p.sports.map((s) => s.sport)));
  const plotWidth = Math.max(0, width - MARGIN.left - MARGIN.right);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const band = oldestFirst.length ? plotWidth / oldestFirst.length : plotWidth;
  const barWidth = Math.min(MAX_BAR, band * 0.56);

  const peak = Math.max(1, ...oldestFirst.map((p) => Math.max(p.moving_seconds, p.rolling_average_seconds)));
  const ticks = hourTicks(peak);
  const top = ticks[ticks.length - 1];
  const y = (seconds: number) => MARGIN.top + plotHeight - (seconds / top) * plotHeight;
  const centerX = (index: number) => MARGIN.left + band * index + band / 2;
  // Show every n-th label so neighbouring labels never overlap (about 48 px each).
  const labelEvery = Math.max(1, Math.ceil(48 / Math.max(band, 1)));

  const averagePoints = oldestFirst.map((p, i) => `${centerX(i)},${y(p.rolling_average_seconds)}`).join(' ');
  const last = oldestFirst.length - 1;
  const averageLabel = `4-${period} average`;

  function describe(p: PeriodSummary): TooltipContent {
    const rows = sports
      .map((sport) => ({ sport, seconds: p.sports.find((s) => s.sport === sport)?.moving_seconds ?? 0 }))
      .filter((row) => row.seconds > 0)
      .map((row) => ({ key: row.sport, color: sportInfo(row.sport).color, label: sportInfo(row.sport).label, value: duration(row.seconds) }));
    rows.push({ key: 'average', color: AVERAGE_COLOR, label: averageLabel, value: duration(p.rolling_average_seconds) });
    const change = p.change_from_previous === null ? '' : ` · ${signedPercent(p.change_from_previous)}`;
    return { title: `${periodLabel(p.start, period)} · ${duration(p.moving_seconds)}${change}`, rows };
  }

  function showFor(index: number) {
    const x = Math.min(Math.max(centerX(index) + 14, 8), Math.max(8, width - 220));
    tooltip.show(x, MARGIN.top, describe(oldestFirst[index]));
  }

  function onKey(event: KeyboardEvent, start: string) {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      onSelect(start);
    }
  }

  return (
    <Paper component="section" variant="outlined" className="panel" aria-labelledby="volume-heading">
      <div className="panel__head">
        <div>
          <Typography component="h2" variant="h6" id="volume-heading">Training time by {period}</Typography>
          <Typography variant="body2" color="text.secondary">Select a column to see that {period} below.</Typography>
        </div>
        <Button size="small" onClick={() => setShowTable((value) => !value)} aria-expanded={showTable}>
          {showTable ? 'Hide table' : 'Show table'}
        </Button>
      </div>
      <Legend
        items={[
          ...sports.map((sport) => ({ key: sport, label: sportInfo(sport).label, color: sportInfo(sport).color })),
          { key: 'average', label: averageLabel, color: AVERAGE_COLOR, kind: 'line' as const },
        ]}
      />
      <div ref={ref} className="chart" onPointerLeave={tooltip.hide}>
        <svg width={width} height={HEIGHT} role="group" aria-label={`Training time by ${period}`}>
          {ticks.map((tick) => (
            <g key={tick}>
              <line className={tick === 0 ? 'axis-line' : 'grid-line'} x1={MARGIN.left} x2={width - MARGIN.right} y1={y(tick)} y2={y(tick)} />
              <text className="tick" x={MARGIN.left - 8} y={y(tick)} dy="0.32em" textAnchor="end">{hours(tick)}</text>
            </g>
          ))}

          {oldestFirst.map((p, index) => {
            const isSelected = p.start === selected;
            const x = centerX(index) - barWidth / 2;
            let stacked = 0;
            const segments = sports.flatMap((sport) => {
              const seconds = p.sports.find((s) => s.sport === sport)?.moving_seconds ?? 0;
              if (seconds === 0) return [];
              const bottom = stacked;
              stacked += seconds;
              return [{ sport, bottom, top: stacked }];
            });
            return (
              <g key={p.start}>
                {isSelected && <rect className="column-selected" x={MARGIN.left + band * index + 1} y={MARGIN.top - 6} width={Math.max(0, band - 2)} height={plotHeight + 6} rx={6} />}
                {segments.map((segment, i) => {
                  const isTop = i === segments.length - 1;
                  // Every segment above the first leaves a 2 px gap below itself.
                  const yTop = y(segment.top);
                  const yBottom = y(segment.bottom) - (i > 0 ? GAP : 0);
                  const h = Math.max(0, yBottom - yTop);
                  return isTop ? (
                    <path key={segment.sport} d={roundedTop(x, yTop, barWidth, h, 4)} fill={sportInfo(segment.sport).color} />
                  ) : (
                    <rect key={segment.sport} x={x} y={yTop} width={barWidth} height={h} fill={sportInfo(segment.sport).color} />
                  );
                })}
                {index % labelEvery === (last % labelEvery) && (
                  <text className={isSelected ? 'tick tick--strong' : 'tick'} x={centerX(index)} y={HEIGHT - 10} textAnchor="middle">
                    {periodLabel(p.start, period, true)}
                  </text>
                )}
                {/* The hit target is the whole column band, not just the painted bar. */}
                <rect
                  className="hit-target"
                  x={MARGIN.left + band * index}
                  y={MARGIN.top}
                  width={band}
                  height={plotHeight}
                  role="button"
                  tabIndex={0}
                  aria-pressed={isSelected}
                  aria-label={`${periodLabel(p.start, period)}, ${duration(p.moving_seconds)}`}
                  onPointerMove={() => showFor(index)}
                  onFocus={() => showFor(index)}
                  onBlur={tooltip.hide}
                  onClick={() => onSelect(p.start)}
                  onKeyDown={(event) => onKey(event, p.start)}
                />
              </g>
            );
          })}

          {oldestFirst.length > 1 && <polyline className="average-line" points={averagePoints} stroke={AVERAGE_COLOR} />}
          {oldestFirst.length > 0 && (
            <circle className="end-dot" cx={centerX(last)} cy={y(oldestFirst[last].rolling_average_seconds)} r={4} fill={AVERAGE_COLOR} />
          )}
        </svg>
        {tooltip.element}
      </div>
      {showTable && <VolumeTable periods={periods} period={period} sports={sports} />}
    </Paper>
  );
}

/** Same numbers as the chart, for screen readers and anyone who prefers a table. */
function VolumeTable({ periods, period, sports }: { periods: PeriodSummary[]; period: Period; sports: string[] }) {
  return (
    <div className="table-scroll">
      <table className="data-table">
        <caption className="visually-hidden">Training time by {period} and sport</caption>
        <thead>
          <tr>
            <th scope="col">{period === 'week' ? 'Week' : 'Month'}</th>
            {sports.map((sport) => <th scope="col" key={sport}>{sportInfo(sport).label}</th>)}
            <th scope="col">Total</th>
            <th scope="col">Change</th>
            <th scope="col">4-{period} average</th>
          </tr>
        </thead>
        <tbody>
          {periods.map((p) => (
            <tr key={p.start}>
              <th scope="row">{periodLabel(p.start, period)}</th>
              {sports.map((sport) => {
                const seconds = p.sports.find((s) => s.sport === sport)?.moving_seconds;
                return <td key={sport}>{seconds ? duration(seconds) : '–'}</td>;
              })}
              <td>{duration(p.moving_seconds)}</td>
              <td>{p.change_from_previous === null ? '–' : signedPercent(p.change_from_previous)}</td>
              <td>{duration(p.rolling_average_seconds)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Axis ticks in whole, readable hour steps that cover `peakSeconds`.
 * Example: a 3.6 h peak gives ticks at 0, 1, 2, 3, 4 h.
 */
function hourTicks(peakSeconds: number) {
  const peakHours = peakSeconds / 3600;
  const step = [0.5, 1, 2, 3, 5, 10, 20, 50].find((candidate) => peakHours / candidate <= 5) ?? 100;
  const count = Math.max(1, Math.ceil(peakHours / step));
  return Array.from({ length: count + 1 }, (_, i) => i * step * 3600);
}

/** A rectangle with 4 px rounded top corners and a square base on the axis. */
function roundedTop(x: number, y: number, w: number, h: number, radius: number) {
  const r = Math.min(radius, h, w / 2);
  return `M${x},${y + h} V${y + r} Q${x},${y} ${x + r},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h} Z`;
}
