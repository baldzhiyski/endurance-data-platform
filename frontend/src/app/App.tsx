import { useState } from 'react';
import { Alert, Box, Button, Chip, Stack, Typography } from '@mui/material';
import { ApiError, fetchDemoReport } from '../api/client';
import type { DemoReport } from '../api/types';
import { SessionList } from '../features/training/SessionList';
import { WeekChart } from '../features/training/WeekChart';

export function App() {
  const [report, setReport] = useState<DemoReport>();
  const [selected, setSelected] = useState<string>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>();
  const selectedWeek = report?.weeks.find((week) => week.week_start === selected);

  async function loadDemo() {
    setLoading(true);
    setError(undefined);
    try {
      const data = await fetchDemoReport();
      setReport(data);
      setSelected(data.weeks[0]?.week_start);
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : 'Something went wrong while loading the demo.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Box component="main" className="dashboard">
      <Stack component="header" spacing={1.5} className="hero">
        <Typography variant="body2" color="primary">Endurance Data Platform</Typography>
        <Typography component="h1" className="page-title">Training review</Typography>
        <Typography color="text.secondary">Compare weekly volume and see the sessions behind each total.</Typography>
        <Box><Button variant="contained" onClick={loadDemo} disabled={loading}>{loading ? 'Loading…' : 'Load demo'}</Button></Box>
      </Stack>
      {error && <Alert severity="error">{error}</Alert>}
      {report && <Stack spacing={2}>
        <Stack direction="row" gap={1} flexWrap="wrap">
          <Chip label="Synthetic activities" color="primary" variant="outlined" />
          <Chip label={report.timezone} variant="outlined" />
        </Stack>
        {report.weeks.length === 0 ? <Alert severity="info">No activities to review.</Alert> :
          <WeekChart weeks={report.weeks} selected={selected} onSelect={setSelected} />}
        {selectedWeek && <SessionList week={selectedWeek} timezone={report.timezone} />}
      </Stack>}
    </Box>
  );
}
