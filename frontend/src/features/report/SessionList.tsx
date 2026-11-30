import { Paper, Typography } from '@mui/material';
import type { PeriodSummary } from '../../api/types';
import { duration, effort, km, weekday } from '../../lib/format';
import { sportInfo } from './sports';

type Props = { summary: PeriodSummary; timezone: string; onOpen: (sourceId: number) => void };

/** The sessions behind the selected period, newest first. Each row opens the detail drawer. */
export function SessionList({ summary, timezone, onOpen }: Props) {
  return (
    <Paper component="section" variant="outlined" className="panel" aria-labelledby="sessions-heading">
      <Typography component="h2" variant="h6" id="sessions-heading">Sessions</Typography>
      {summary.activities.length === 0 ? (
        <Typography color="text.secondary">No sessions in this period.</Typography>
      ) : (
        <ul className="session-list">
          {summary.activities.map((activity) => {
            const info = sportInfo(activity.sport);
            const speed = activity.distance_meters && activity.moving_seconds ? activity.distance_meters / activity.moving_seconds : null;
            const pace = speed ? 1000 / speed : null;
            const detail = [
              activity.distance_meters === null ? undefined : km(activity.distance_meters),
              effort(activity.sport, pace, speed),
            ].filter(Boolean).join(' · ');
            return (
              <li key={activity.source_id}>
                <button type="button" className="session" onClick={() => onOpen(activity.source_id)}>
                  <i className="swatch swatch--tall" style={{ background: info.color }} />
                  <span className="session__main">
                    <strong>{info.label}</strong>
                    <time dateTime={activity.started_at}>{weekday(activity.started_at, timezone)}</time>
                  </span>
                  <span className="session__side">
                    <strong>{duration(activity.moving_seconds)}</strong>
                    <span>{detail || 'No distance'}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </Paper>
  );
}
