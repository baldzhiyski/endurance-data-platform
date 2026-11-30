import { Alert, Drawer, IconButton, Skeleton, Typography } from '@mui/material';
import { useActivity } from '../../api/client';
import { bpm, dateTime, duration, effort, km, meters } from '../../lib/format';
import { sportInfo } from './sports';

type Props = { sourceId: number | undefined; timezone: string; onClose: () => void };

/**
 * Side panel with every recorded metric of one session. It loads the session
 * from /api/demo/activities/{id}, so a shared link with ?activity=9 opens it
 * directly.
 */
export function ActivityDrawer({ sourceId, timezone, onClose }: Props) {
  const { data: activity, error, isPending } = useActivity(sourceId);
  const open = sourceId !== undefined;
  // Prefer distance / time, as the session list does; fall back to the recorded average.
  const speed = activity
    ? activity.distance_meters && activity.moving_seconds
      ? activity.distance_meters / activity.moving_seconds
      : activity.average_speed
    : null;

  return (
    <Drawer anchor="right" open={open} onClose={onClose} slotProps={{ paper: { className: 'drawer' } }}>
      <div className="drawer__head">
        <Typography component="h2" variant="h6">{activity ? sportInfo(activity.sport).label : 'Session'}</Typography>
        <IconButton aria-label="Close" onClick={onClose}>×</IconButton>
      </div>
      {error && <Alert severity="error">{error.message}</Alert>}
      {open && isPending && <Skeleton variant="rounded" height={220} />}
      {activity && (
        <>
          <Typography color="text.secondary">{dateTime(activity.started_at, timezone)}</Typography>
          <dl className="detail-grid">
            <Detail label="Moving time" value={duration(activity.moving_seconds)} />
            <Detail label="Distance" value={activity.distance_meters === null ? undefined : km(activity.distance_meters)} />
            <Detail
              label="Pace or speed"
              value={effort(activity.sport, speed ? 1000 / speed : null, speed)}
            />
            <Detail label="Elevation gain" value={activity.elevation_gain === null ? undefined : meters(activity.elevation_gain)} />
            <Detail label="Elevation loss" value={activity.elevation_loss === null ? undefined : meters(activity.elevation_loss)} />
            <Detail label="Average heart rate" value={activity.average_heart_rate === null ? undefined : bpm(activity.average_heart_rate)} />
            <Detail label="Maximum heart rate" value={activity.maximum_heart_rate === null ? undefined : bpm(activity.maximum_heart_rate)} />
            <Detail label="Minimum heart rate" value={activity.minimum_heart_rate === null ? undefined : bpm(activity.minimum_heart_rate)} />
          </dl>
          <Typography variant="body2" color="text.secondary">Session {activity.source_id} · synthetic demo data</Typography>
        </>
      )}
    </Drawer>
  );
}

function Detail({ label, value }: { label: string; value: string | undefined }) {
  return (
    <div className="stat">
      <dt>{label}</dt>
      <dd>{value ?? '–'}</dd>
    </div>
  );
}
