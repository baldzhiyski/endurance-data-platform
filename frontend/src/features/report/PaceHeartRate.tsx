import type { Activity, PeriodSummary } from '../../api/types';
import { dateTime, km } from '../../lib/format';
import { Legend, useChartTooltip } from '../charts/ChartTooltip';
import { useElementWidth } from '../charts/useElementWidth';
import { Panel } from './Panel';
import { sportInfo } from './sports';

const HEIGHT = 260;
const MARGIN = { top: 12, right: 16, bottom: 34, left: 44 };
// At most three series on a scatter: more colours cannot be told apart reliably.
const SPORTS = ['run', 'trail_run'];

type Props = { periods: PeriodSummary[]; timezone: string; onOpen: (id: number) => void };

/**
 * Pace against average heart rate for every run and trail run. Faster runs sit
 * further right. If the same pace needs a lower heart rate over the season,
 * fitness is improving. Example: 5:30 /km at 150 bpm in June and at 144 bpm
 * in October. Each dot opens its session.
 */
export function PaceHeartRate({ periods, timezone, onOpen }: Props) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const tooltip = useChartTooltip();

  const runs = periods
    .flatMap((p) => p.activities)
    .filter((a): a is Activity & { distance_meters: number; average_heart_rate: number } =>
      SPORTS.includes(a.sport) && !!a.distance_meters && a.average_heart_rate !== null)
    .map((a) => ({ activity: a, pace: a.moving_seconds / (a.distance_meters / 1000), bpm: a.average_heart_rate }));

  const plotWidth = Math.max(0, width - MARGIN.left - MARGIN.right);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const paces = runs.map((r) => r.pace);
  const bpms = runs.map((r) => r.bpm);
  // Round the axis ends outwards to whole 30 s of pace and 10 bpm.
  const slow = Math.ceil(Math.max(...paces, 420) / 30) * 30;
  const fast = Math.floor(Math.min(...paces, 270) / 30) * 30;
  const low = Math.floor(Math.min(...bpms, 130) / 10) * 10;
  const high = Math.ceil(Math.max(...bpms, 170) / 10) * 10;
  // Slower pace on the left, faster on the right.
  const x = (pace: number) => MARGIN.left + ((slow - pace) / (slow - fast)) * plotWidth;
  const y = (bpm: number) => MARGIN.top + plotHeight - ((bpm - low) / (high - low)) * plotHeight;
  const paceTicks = Array.from({ length: Math.round((slow - fast) / 60) + 1 }, (_, i) => slow - i * 60).filter((p) => p >= fast);
  const bpmTicks = Array.from({ length: (high - low) / 10 + 1 }, (_, i) => low + i * 10);

  return (
    <Panel id="pace" checkpoint="CP 06 · Efficiency" title="Pace against heart rate" subtitle="Runs and trail runs. Right is faster, lower is easier.">
      <Legend items={SPORTS.map((s) => ({ key: s, label: sportInfo(s).label, color: sportInfo(s).color }))} />
      <div ref={ref} className="chart" onPointerLeave={tooltip.hide}>
        <svg width={width} height={HEIGHT} role="img" aria-label={`${runs.length} runs, pace against heart rate`}>
          {bpmTicks.map((b) => (
            <g key={b}>
              <line className={b === low ? 'axis-line' : 'grid-line'} x1={MARGIN.left} x2={width - MARGIN.right} y1={y(b)} y2={y(b)} />
              <text className="tick" x={MARGIN.left - 8} y={y(b)} dy="0.32em" textAnchor="end">{b}</text>
            </g>
          ))}
          {paceTicks.map((p) => (
            <text key={p} className="tick" x={x(p)} y={HEIGHT - 16} textAnchor="middle">{Math.floor(p / 60)}:{String(p % 60).padStart(2, '0')}</text>
          ))}
          <text className="tick" x={MARGIN.left + plotWidth / 2} y={HEIGHT - 2} textAnchor="middle">pace per km</text>
          {runs.map(({ activity, pace, bpm }) => (
            <g key={activity.source_id}>
              <circle className="dot" cx={x(pace)} cy={y(bpm)} r={4.5} fill={sportInfo(activity.sport).color} />
              {/* A 24 px target so the dot does not need to be hit dead-centre. */}
              <circle
                className="hit-target"
                cx={x(pace)}
                cy={y(bpm)}
                r={12}
                role="button"
                tabIndex={0}
                aria-label={`${sportInfo(activity.sport).label}, ${km(activity.distance_meters)}, ${Math.round(bpm)} bpm`}
                onPointerMove={() => show(activity, pace, bpm)}
                onFocus={() => show(activity, pace, bpm)}
                onBlur={tooltip.hide}
                onClick={() => onOpen(activity.source_id)}
                onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onOpen(activity.source_id)}
              />
            </g>
          ))}
        </svg>
        {tooltip.element}
      </div>
    </Panel>
  );

  function show(activity: Activity, pace: number, bpm: number) {
    tooltip.show(Math.min(x(pace) + 14, Math.max(8, width - 220)), Math.max(0, y(bpm) - 40), {
      title: `${sportInfo(activity.sport).label} · ${dateTime(activity.started_at, timezone)}`,
      rows: [
        { key: 'pace', label: 'per km', value: `${Math.floor(pace / 60)}:${String(Math.round(pace % 60)).padStart(2, '0')}` },
        { key: 'hr', label: 'average', value: `${Math.round(bpm)} bpm` },
        { key: 'km', label: 'distance', value: km(activity.distance_meters ?? 0) },
      ],
    });
  }
}
