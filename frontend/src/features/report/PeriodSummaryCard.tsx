import { Paper, Typography } from '@mui/material';
import type { Period, PeriodSummary } from '../../api/types';
import { duration, km, meters, periodLabel, rangeLabel, signedPercent } from '../../lib/format';

type Props = { summary: PeriodSummary; period: Period };

/**
 * The selected week or month at a glance: one large number (training time)
 * and four small ones. Distance and elevation only add up sessions that
 * recorded them, so a strength-only week shows "–" instead of "0 km".
 */
export function PeriodSummaryCard({ summary, period }: Props) {
  const distances = summary.sports.flatMap((s) => (s.distance_meters === null ? [] : [s.distance_meters]));
  const climbs = summary.sports.flatMap((s) => (s.elevation_gain_meters === null ? [] : [s.elevation_gain_meters]));
  const sessions = summary.sports.reduce((sum, s) => sum + s.sessions, 0);
  const change = summary.change_from_previous;

  return (
    <Paper component="section" variant="outlined" className="panel summary" aria-labelledby="summary-heading">
      <Typography component="h2" variant="overline" color="primary" id="summary-heading">
        {periodLabel(summary.start, period)} · {rangeLabel(summary.start, summary.end)}
      </Typography>
      <p className="hero-figure">{duration(summary.moving_seconds)}</p>
      <p className="hero-caption">
        training time
        {change !== null && (
          <span className="delta">
            <span aria-hidden="true">{change > 0 ? '↑' : change < 0 ? '↓' : '→'}</span>
            {signedPercent(change)} on the {period} before
          </span>
        )}
      </p>
      <dl className="stat-tiles">
        <Stat label="Sessions" value={String(sessions)} />
        <Stat label="Distance" value={distances.length ? km(distances.reduce((a, b) => a + b, 0)) : '–'} />
        <Stat label="Elevation gain" value={climbs.length ? meters(climbs.reduce((a, b) => a + b, 0)) : '–'} />
        <Stat label={`4-${period} average`} value={duration(summary.rolling_average_seconds)} />
      </dl>
    </Paper>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="stat">
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
