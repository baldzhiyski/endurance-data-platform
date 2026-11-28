import { Paper, Typography } from '@mui/material';
import type { TrainingWeek } from '../../api/types';
import { duration, total, weekDate } from '../../lib/format';
import { orderSports, sportInfo } from './sports';

type Props = {
  weeks: TrainingWeek[];
  selected: string | undefined;
  onSelect: (start: string) => void;
};

export function WeekChart({ weeks, selected, onSelect }: Props) {
  const max = Math.max(1, ...weeks.map(total));
  const visibleSports = orderSports(weeks.flatMap((week) => Object.keys(week.seconds_by_sport)));
  return (
    <Paper component="section" variant="outlined" className="panel" aria-labelledby="weekly-heading">
      <Typography component="h2" variant="h6" id="weekly-heading">Training time by week</Typography>
      <ul className="legend" aria-label="Sports">
        {visibleSports.map((sport) => <li key={sport}><i style={{ background: sportInfo(sport).color }} />{sportInfo(sport).label}</li>)}
      </ul>
      <div className="bar-list">
        {[...weeks].reverse().map((week) => {
          const label = weekDate.format(new Date(week.week_start));
          const sportTotals = visibleSports.flatMap((sport) => {
            const seconds = week.seconds_by_sport[sport];
            return seconds === undefined ? [] : [`${sportInfo(sport).label} ${duration(seconds)}`];
          });
          return (
            <button key={week.week_start} type="button" className="week-bar"
              aria-pressed={selected === week.week_start} aria-controls="sessions"
              aria-label={[`Week of ${label}`, duration(total(week)), ...sportTotals].join(', ')}
              onClick={() => onSelect(week.week_start)}>
              <span>{label}</span>
              <span className="track" aria-hidden="true">
                {visibleSports.map((sport) => <span key={sport} title={sportInfo(sport).label}
                  style={{ width: `${100 * (week.seconds_by_sport[sport] ?? 0) / max}%`, background: sportInfo(sport).color }} />)}
              </span>
              <span>{duration(total(week))}</span>
            </button>
          );
        })}
      </div>
    </Paper>
  );
}
