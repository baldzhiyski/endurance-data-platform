import type { PeriodSummary } from '../../api/types';
import { fromIsoDate, localIsoDate } from '../../lib/format';
import { useElementWidth } from '../charts/useElementWidth';
import { Panel } from './Panel';

const HEIGHT = 220;
const MARGIN = { top: 26, right: 16, bottom: 26, left: 52 };
const COLOR = '#00a888';
const MONT_BLANC = 4806; // metres, for a sense of scale

const integer = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 });
const oneDecimal = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 1 });
const monthFormat = new Intl.DateTimeFormat('en-GB', { month: 'short', timeZone: 'UTC' });

/**
 * Metres climbed, added up day by day, so the line only ever goes up and
 * reads like an elevation profile of the whole range. Example: the demo season's
 * 86,525 m is about 18 times the height of Mont Blanc (4,806 m).
 */
export function ClimbChart({ periods, timezone }: { periods: PeriodSummary[]; timezone: string }) {
  const [ref, width] = useElementWidth<HTMLDivElement>();

  const byDay = new Map<string, number>();
  for (const a of periods.flatMap((p) => p.activities)) {
    if (a.elevation_gain === null) continue;
    const day = localIsoDate(a.started_at, timezone);
    byDay.set(day, (byDay.get(day) ?? 0) + a.elevation_gain);
  }
  const first = periods[periods.length - 1]?.start;
  const last = periods[0]?.end;
  const days: { day: string; total: number }[] = [];
  let total = 0;
  for (let d = first; d && last && d <= last; d = nextDay(d)) {
    total += byDay.get(d) ?? 0;
    days.push({ day: d, total });
  }

  const plotWidth = Math.max(0, width - MARGIN.left - MARGIN.right);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const stepMeters = [500, 1000, 2000, 5000, 10000].find((s) => Math.max(total, 1) / s <= 4) ?? 20000;
  const ticks = Array.from({ length: Math.ceil(Math.max(total, 1) / stepMeters) + 1 }, (_, i) => i * stepMeters);
  const top = ticks[ticks.length - 1];
  const x = (i: number) => MARGIN.left + (days.length > 1 ? (i / (days.length - 1)) * plotWidth : 0);
  const y = (m: number) => MARGIN.top + plotHeight - (m / top) * plotHeight;
  const points = days.map((d, i) => `${x(i)},${y(d.total)}`).join(' ');
  const area = days.length ? `M${x(0)},${y(0)} L${points.replaceAll(' ', ' L')} L${x(days.length - 1)},${y(0)} Z` : '';
  const monthStarts = days.flatMap((d, i) => (fromIsoDate(d.day).getUTCDate() === 1 ? [i] : []));
  const end = days.length - 1;

  return (
    <Panel
      id="climb"
      checkpoint="CP 07 · Vertical"
      title={`${integer.format(total)} m climbed`}
      subtitle={total > 0 ? `${oneDecimal.format(total / MONT_BLANC)} × the height of Mont Blanc.` : 'No climbing recorded in this range.'}
    >
      <div ref={ref} className="chart">
        <svg width={width} height={HEIGHT} role="img" aria-label={`Cumulative climbing, ${integer.format(total)} metres`}>
          {ticks.map((t) => (
            <g key={t}>
              <line className={t === 0 ? 'axis-line' : 'grid-line'} x1={MARGIN.left} x2={width - MARGIN.right} y1={y(t)} y2={y(t)} />
              <text className="tick" x={MARGIN.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{t >= 1000 ? `${t / 1000}k` : t} m</text>
            </g>
          ))}
          {monthStarts.map((i) => (
            <text key={i} className="tick" x={x(i)} y={HEIGHT - 6} textAnchor="middle">{monthFormat.format(fromIsoDate(days[i].day))}</text>
          ))}
          {days.length > 1 && (
            <>
              <path d={area} fill="url(#climb-fill)" />
              <polyline className="series-line draw-in" points={points} stroke={COLOR} />
              <circle className="end-dot" cx={x(end)} cy={y(days[end].total)} r={4.5} fill={COLOR} />
              <text className="end-label" x={x(end) - 8} y={y(days[end].total) - 12} textAnchor="end">{integer.format(total)} m</text>
            </>
          )}
          <defs>
            <linearGradient id="climb-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor={COLOR} stopOpacity={0.22} />
              <stop offset="1" stopColor={COLOR} stopOpacity={0.02} />
            </linearGradient>
          </defs>
        </svg>
      </div>
    </Panel>
  );
}

function nextDay(iso: string) {
  const date = fromIsoDate(iso);
  date.setUTCDate(date.getUTCDate() + 1);
  return date.toISOString().slice(0, 10);
}
