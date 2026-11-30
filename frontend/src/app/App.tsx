import { Alert, Button, Skeleton, Typography } from '@mui/material';
import { useReport } from '../api/client';
import type { Period } from '../api/types';
import { ActivityDrawer } from '../features/report/ActivityDrawer';
import { ContourArt } from '../features/report/ContourArt';
import { FilterBar } from '../features/report/FilterBar';
import { PeriodSummaryCard } from '../features/report/PeriodSummaryCard';
import { SessionList } from '../features/report/SessionList';
import { SportBreakdown } from '../features/report/SportBreakdown';
import { TrainingCalendar } from '../features/report/TrainingCalendar';
import { VolumeChart } from '../features/report/VolumeChart';
import { WorkloadGauge } from '../features/report/WorkloadGauge';
import { useUrlState } from './useUrlState';

/**
 * The dashboard. All state lives in the URL, for example
 *   /?period=month&start=2026-10-01&selected=2026-10-01&activity=9
 * so every view can be bookmarked and the back button undoes a change.
 */
export function App() {
  const url = useUrlState();
  const period: Period = url.get('period') === 'month' ? 'month' : 'week';
  const start = url.get('start');
  const end = url.get('end');
  const activityParam = url.get('activity');
  const activityId = activityParam && /^\d+$/.test(activityParam) ? Number(activityParam) : undefined;

  const report = useReport({ period, start, end });
  const periods = report.data?.periods ?? [];
  // The selected column, or the newest period when nothing (or something stale) is selected.
  const selected = periods.find((p) => p.start === url.get('selected')) ?? periods[0];
  // While a new filter loads, the old report stays on screen, dimmed.
  const refreshing = report.isFetching && report.isPlaceholderData;

  return (
    <main className="dashboard">
      <header className="hero">
        <ContourArt />
        <p className="hero__kicker">Endurance Data Platform</p>
        <h1 className="hero__title">Training review</h1>
        <p className="hero__lead">Weekly and monthly volume across every sport, the sessions behind each total, and how this week compares with the last four.</p>
      </header>

      <FilterBar
        period={period}
        start={start}
        end={end}
        timezone={report.data?.timezone}
        // A new grouping or range makes the old selection meaningless, so it is cleared.
        onChange={(changes) => url.update({ ...changes, selected: undefined })}
        onReset={() => url.update({ start: undefined, end: undefined, selected: undefined })}
      />

      {report.isPending && <LoadingLayout />}

      {report.error && (
        <Alert severity="error" action={<Button color="inherit" size="small" onClick={() => report.refetch()}>Retry</Button>}>
          {report.error.message}
        </Alert>
      )}

      {report.data && periods.length === 0 && (
        <Alert severity="info">No training in this date range. Widen the dates or choose “All dates”.</Alert>
      )}

      {report.data && selected && (
        <div className={refreshing ? 'layout is-refreshing' : 'layout'} aria-busy={refreshing}>
          <div className="layout__summary">
            <PeriodSummaryCard summary={selected} period={period} />
            <WorkloadGauge workload={report.data.workload} />
          </div>
          <VolumeChart
            periods={periods}
            period={period}
            selected={selected.start}
            onSelect={(value) => url.update({ selected: value }, false)}
          />
          <TrainingCalendar periods={periods} timezone={report.data.timezone} />
          <div className="layout__details">
            <SportBreakdown summary={selected} />
            <SessionList summary={selected} timezone={report.data.timezone} onOpen={(id) => url.update({ activity: String(id) })} />
          </div>
        </div>
      )}

      <ActivityDrawer
        sourceId={activityId}
        timezone={report.data?.timezone ?? 'UTC'}
        onClose={() => url.update({ activity: undefined })}
      />

      <footer className="footer">
        <Typography variant="body2" color="text.secondary">
          Synthetic demo data. It tests the software and says nothing about anyone’s real training.
        </Typography>
      </footer>
    </main>
  );
}

/** Placeholder shapes for the first load only; later loads keep the old report on screen. */
function LoadingLayout() {
  return (
    <div className="layout" aria-label="Loading report">
      <div className="layout__summary">
        <Skeleton variant="rounded" height={230} />
        <Skeleton variant="rounded" height={230} />
      </div>
      <Skeleton variant="rounded" height={360} />
      <Skeleton variant="rounded" height={190} />
    </div>
  );
}
