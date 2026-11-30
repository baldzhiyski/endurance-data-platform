import { Paper, Typography } from '@mui/material';
import type { PeriodSummary } from '../../api/types';
import { bpm, duration, effort, km, meters } from '../../lib/format';
import { sportInfo } from './sports';

/**
 * One row per sport in the selected period, largest training time first (the
 * API already sorts them). The thin bar shows each sport's share of the time.
 * Pace or speed depends on the sport: 5:12 /km for a run, 28.4 km/h for a ride.
 */
export function SportBreakdown({ summary }: { summary: PeriodSummary }) {
  return (
    <Paper component="section" variant="outlined" className="panel" aria-labelledby="sports-heading">
      <Typography component="h2" variant="h6" id="sports-heading">By sport</Typography>
      {summary.sports.length === 0 ? (
        <Typography color="text.secondary">No training in this period.</Typography>
      ) : (
        <div className="table-scroll">
          <table className="data-table sport-table">
            <thead>
              <tr>
                <th scope="col">Sport</th>
                <th scope="col">Time</th>
                <th scope="col">Sessions</th>
                <th scope="col">Distance</th>
                <th scope="col">Pace or speed</th>
                <th scope="col">Climb</th>
                <th scope="col">Avg HR</th>
              </tr>
            </thead>
            <tbody>
              {summary.sports.map((s) => {
                const info = sportInfo(s.sport);
                const share = summary.moving_seconds ? s.moving_seconds / summary.moving_seconds : 0;
                return (
                  <tr key={s.sport}>
                    <th scope="row">
                      <span className="sport-name"><i className="swatch" style={{ background: info.color }} />{info.label}</span>
                      <span className="share-bar" aria-hidden="true"><span style={{ width: `${share * 100}%`, background: info.color }} /></span>
                    </th>
                    <td>{duration(s.moving_seconds)}</td>
                    <td>{s.sessions}</td>
                    <td>{s.distance_meters === null ? '–' : km(s.distance_meters)}</td>
                    <td>{effort(s.sport, s.pace_seconds_per_km, s.average_speed_meters_per_second) ?? '–'}</td>
                    <td>{s.elevation_gain_meters === null ? '–' : meters(s.elevation_gain_meters)}</td>
                    <td>{s.average_heart_rate_bpm === null ? '–' : bpm(s.average_heart_rate_bpm)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Paper>
  );
}
