import { Paper, Typography } from '@mui/material';
import type { TrainingWeek } from '../../api/types';
import { distanceFormat, duration, weekDate } from '../../lib/format';
import { sportInfo } from './sports';

type Props = { week: TrainingWeek; timezone: string };

export function SessionList({ week, timezone }: Props) {
  const activityDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: timezone });
  return (
    <Paper component="section" variant="outlined" id="sessions" className="panel" aria-labelledby="session-heading">
      <Typography component="h2" variant="h6" id="session-heading">Week of {weekDate.format(new Date(week.week_start))}</Typography>
      <ul className="session-list">
        {week.activities.map((activity) => (
          <li key={activity.source_id}>
            <div><strong>{sportInfo(activity.sport).label}</strong><br />
              <time dateTime={activity.started_at}>{activityDate.format(new Date(activity.started_at))}</time></div>
            <div><strong>{duration(activity.moving_seconds)}</strong><br />
              {activity.distance_meters === null ? 'No distance' : `${distanceFormat.format(activity.distance_meters / 1000)} km`}</div>
          </li>
        ))}
      </ul>
    </Paper>
  );
}
