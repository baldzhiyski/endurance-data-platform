import type { PeriodSummary } from '../../api/types';
import { duration } from '../../lib/format';
import { useChartTooltip } from '../charts/ChartTooltip';
import { useElementWidth } from '../charts/useElementWidth';
import { Panel } from './Panel';

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const FIRST_HOUR = 5;
const LAST_HOUR = 22;
const LEFT = 40;
const TOP = 8;
const ROW = 40;
const COLOR = '#338ced';

/**
 * When in the week training happens: one row per weekday, one column per
 * start hour, the dot's area grows with the hours trained in that slot.
 * Example: the long trail runs that start around 8:00 make the biggest dots
 * on Saturday morning. Hours come from the start time in the report's timezone.
 */
export function WeeklyRhythm({ periods, timezone }: { periods: PeriodSummary[]; timezone: string }) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const tooltip = useChartTooltip();
  const parts = new Intl.DateTimeFormat('en-GB', { weekday: 'short', hour: 'numeric', hourCycle: 'h23', timeZone: timezone });

  // seconds[day][hour], day 0 = Monday.
  const seconds = DAYS.map(() => new Map<number, number>());
  for (const a of periods.flatMap((p) => p.activities)) {
    const fields = Object.fromEntries(parts.formatToParts(new Date(a.started_at)).map((f) => [f.type, f.value]));
    const day = DAYS.indexOf(fields.weekday);
    const hour = Math.min(LAST_HOUR, Math.max(FIRST_HOUR, Number(fields.hour)));
    if (day >= 0) seconds[day].set(hour, (seconds[day].get(hour) ?? 0) + a.moving_seconds);
  }
  const peak = Math.max(1, ...seconds.flatMap((m) => [...m.values()]));
  const hourCount = LAST_HOUR - FIRST_HOUR + 1;
  const column = (width - LEFT - 8) / hourCount;
  const maxRadius = Math.min(column, ROW) / 2 - 1;
  const height = TOP + DAYS.length * ROW + 22;
  const busiest = seconds.flatMap((m, day) => [...m.entries()].map(([hour, s]) => ({ day, hour, s }))).sort((a, b) => b.s - a.s)[0];

  return (
    <Panel
      id="rhythm"
      checkpoint="CP 05 · Rhythm"
      title="Your training week"
      subtitle={busiest ? `Most time starts on ${DAYS[busiest.day]} around ${busiest.hour}:00.` : 'No sessions yet.'}
    >
      <div ref={ref} className="chart" onPointerLeave={tooltip.hide}>
        <svg width={width} height={height} role="img" aria-label="Training time by weekday and start hour">
          {DAYS.map((day, d) => (
            <g key={day}>
              <line className="grid-line" x1={LEFT} x2={width - 8} y1={TOP + d * ROW + ROW / 2} y2={TOP + d * ROW + ROW / 2} />
              <text className="tick" x={0} y={TOP + d * ROW + ROW / 2} dy="0.32em">{day}</text>
              {[...seconds[d].entries()].map(([hour, s]) => {
                const cx = LEFT + (hour - FIRST_HOUR + 0.5) * column;
                const cy = TOP + d * ROW + ROW / 2;
                // Area, not radius, follows the hours: radius grows with the square root.
                const r = Math.max(3, Math.sqrt(s / peak) * maxRadius);
                return (
                  <g key={hour}>
                    <circle className="bubble" cx={cx} cy={cy} r={r} fill={COLOR} />
                    <rect
                      className="hit-target"
                      x={cx - column / 2}
                      y={cy - ROW / 2}
                      width={column}
                      height={ROW}
                      onPointerMove={() => tooltip.show(Math.min(cx + 14, Math.max(8, width - 200)), cy - 10, {
                        title: `${day} · ${hour}:00–${hour + 1}:00`,
                        rows: [{ key: 'time', color: COLOR, label: 'started in this hour', value: duration(s) }],
                      })}
                    />
                  </g>
                );
              })}
            </g>
          ))}
          {[6, 9, 12, 15, 18, 21].map((hour) => (
            <text key={hour} className="tick" x={LEFT + (hour - FIRST_HOUR + 0.5) * column} y={height - 4} textAnchor="middle">{hour}:00</text>
          ))}
        </svg>
        {tooltip.element}
      </div>
      <dl className="rhythm-split">
        {dayParts(seconds).map((part) => (
          <div key={part.label}>
            <dt>{part.label}</dt>
            <dd>
              {part.share}<span> %</span>
              <small className="rhythm-split__hours">{part.hours}</small>
            </dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

/**
 * Share of training time by start: morning before 12:00, midday 12:00 to
 * 16:59, evening from 17:00. Example: 120 h of 200 h starting before noon
 * is 60 % mornings.
 */
function dayParts(seconds: Map<number, number>[]) {
  const parts = [
    { label: 'Mornings', from: 0, to: 11 },
    { label: 'Midday', from: 12, to: 16 },
    { label: 'Evenings', from: 17, to: 23 },
  ];
  const totals = parts.map((part) =>
    seconds.reduce((sum, day) => sum + [...day.entries()].filter(([h]) => h >= part.from && h <= part.to).reduce((t, [, s]) => t + s, 0), 0),
  );
  const all = totals.reduce((a, b) => a + b, 0) || 1;
  return parts.map((part, i) => ({ label: part.label, share: Math.round((totals[i] / all) * 100), hours: duration(totals[i]) }));
}
