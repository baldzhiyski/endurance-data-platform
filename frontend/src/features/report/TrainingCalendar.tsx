import { Paper, Typography } from '@mui/material';
import type { PeriodSummary } from '../../api/types';
import { duration, fromIsoDate, localIsoDate } from '../../lib/format';
import { useChartTooltip } from '../charts/ChartTooltip';
import { useElementWidth } from '../charts/useElementWidth';
import { sportInfo } from './sports';

// Squares grow to fill the card for short ranges (up to 28 px) and stay at
// 12 px with horizontal scrolling for long ones, such as a whole year.
const MIN_CELL = 12;
const MAX_CELL = 28;
const GAP = 3;
const LEFT = 30; // room for the weekday labels
const TOP = 18; // room for the month labels
const MAX_WEEKS = 53;

// One blue ramp, darkest for little training and brightest for a lot. The four
// steps were checked as an ordered ramp against the card surface.
const RAMP = ['#1757ac', '#257de0', '#519ced', '#9dc8f7'];
const EMPTY = '#243032';

const dayFormat = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
const monthFormat = new Intl.DateTimeFormat('en-GB', { month: 'short', timeZone: 'UTC' });

type Day = { iso: string; seconds: number; sports: string[] };

/**
 * A calendar with one square per day, coloured by training time, weeks as
 * columns from Monday to Sunday. Example: a 2-hour long run is a bright
 * square, a rest day stays grey.
 */
export function TrainingCalendar({ periods, timezone }: { periods: PeriodSummary[]; timezone: string }) {
  const tooltip = useChartTooltip();
  const [ref, available] = useElementWidth<HTMLDivElement>();
  const weeks = buildWeeks(periods, timezone);
  const fit = Math.floor((available - LEFT) / Math.max(weeks.length, 1)) - GAP;
  const cell = Math.min(MAX_CELL, Math.max(MIN_CELL, fit));
  const step = cell + GAP;
  const peak = Math.max(1, ...weeks.flat().map((day) => day.seconds));
  const trainingDays = weeks.flat().filter((day) => day.seconds > 0);
  const width = LEFT + weeks.length * step;
  const height = TOP + 7 * step;

  // Label the first week of each month. Labels need about 34 px. Example: a
  // range starting on Mon 28 Sep would put "Sept" and "Oct" one column apart;
  // the leftover September week then loses its label so "Oct" stays readable.
  const monthLabels = new Map<number, string>();
  let lastLabel = { column: -1, x: -Infinity };
  weeks.forEach((week, column) => {
    const monday = fromIsoDate(week[0].iso);
    const x = LEFT + column * step;
    if (column !== 0 && monday.getUTCDate() > 7) return;
    if (x - lastLabel.x < 34) {
      if (lastLabel.column !== 0) return;
      monthLabels.delete(0);
    }
    monthLabels.set(column, monthFormat.format(monday));
    lastLabel = { column, x };
  });

  function color(seconds: number) {
    if (seconds === 0) return EMPTY;
    const share = seconds / peak; // 0..1, the biggest day is 1
    return RAMP[Math.min(RAMP.length - 1, Math.floor(share * RAMP.length - 1e-9))];
  }

  return (
    <Paper component="section" variant="outlined" className="panel" aria-labelledby="calendar-heading">
      <div className="panel__head">
        <div>
          <Typography component="h2" variant="h6" id="calendar-heading">Training calendar</Typography>
          <Typography variant="body2" color="text.secondary">
            {trainingDays.length} training days, in {timezone.replace('_', ' ')} time.
          </Typography>
        </div>
        <div className="ramp-legend" aria-hidden="true">
          <span>Less</span>
          {[EMPTY, ...RAMP].map((shade) => <i key={shade} style={{ background: shade }} />)}
          <span>More</span>
        </div>
      </div>
      <div ref={ref} className="chart chart--scroll" onPointerLeave={tooltip.hide}>
        <svg width={width} height={height} role="img" aria-label={`Training calendar with ${trainingDays.length} training days`}>
          {['Mon', 'Wed', 'Fri'].map((label, i) => (
            <text key={label} className="tick" x={0} y={TOP + i * 2 * step + cell - 2}>{label}</text>
          ))}
          {weeks.map((week, column) => {
            const label = monthLabels.get(column);
            return (
              <g key={week[0].iso}>
                {label && <text className="tick" x={LEFT + column * step} y={11}>{label}</text>}
                {week.map((day, row) => (
                  <rect
                    key={day.iso}
                    x={LEFT + column * step}
                    y={TOP + row * step}
                    width={cell}
                    height={cell}
                    rx={2}
                    fill={color(day.seconds)}
                    onPointerMove={() =>
                      tooltip.show(Math.min(LEFT + column * step + 18, Math.max(8, width - 200)), TOP + row * step, {
                        title: dayFormat.format(fromIsoDate(day.iso)),
                        rows: day.seconds
                          ? day.sports.map((sport) => ({ key: sport, color: sportInfo(sport).color, label: sportInfo(sport).label, value: '' })).concat([{ key: 'total', color: '', label: 'in total', value: duration(day.seconds) }])
                          : [{ key: 'rest', label: 'Rest day', value: '' }],
                      })
                    }
                  />
                ))}
              </g>
            );
          })}
        </svg>
        {tooltip.element}
      </div>
      <table className="visually-hidden">
        <caption>Training days</caption>
        <tbody>
          {trainingDays.map((day) => (
            <tr key={day.iso}><th scope="row">{day.iso}</th><td>{duration(day.seconds)}</td></tr>
          ))}
        </tbody>
      </table>
    </Paper>
  );
}

/**
 * Full Monday-to-Sunday weeks covering every period in the report, oldest
 * first, capped at the latest 53 weeks. Days are calendar days in the
 * report's timezone, so a run at 23:30 UTC can land on the next day in Berlin.
 */
function buildWeeks(periods: PeriodSummary[], timezone: string): Day[][] {
  if (periods.length === 0) return [];
  const byDay = new Map<string, Day>();
  for (const activity of periods.flatMap((p) => p.activities)) {
    const iso = localIsoDate(activity.started_at, timezone);
    const day = byDay.get(iso) ?? { iso, seconds: 0, sports: [] };
    day.seconds += activity.moving_seconds;
    if (!day.sports.includes(activity.sport)) day.sports.push(activity.sport);
    byDay.set(iso, day);
  }

  const first = mondayOnOrBefore(periods[periods.length - 1].start);
  const last = periods[0].end;
  const weeks: Day[][] = [];
  for (let monday = first; monday <= last; monday = addDays(monday, 7)) {
    weeks.push(Array.from({ length: 7 }, (_, i) => {
      const iso = addDays(monday, i);
      return byDay.get(iso) ?? { iso, seconds: 0, sports: [] };
    }));
  }
  return weeks.slice(-MAX_WEEKS);
}

function addDays(iso: string, days: number) {
  const date = fromIsoDate(iso);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function mondayOnOrBefore(iso: string) {
  const weekday = (fromIsoDate(iso).getUTCDay() + 6) % 7; // Monday = 0
  return addDays(iso, -weekday);
}
