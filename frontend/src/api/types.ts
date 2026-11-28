// Response shapes of the FastAPI contract. Once the backend has Pydantic
// response models, these are generated from /openapi.json instead of hand-written.
import type { Sport } from '../features/training/sports';

export type Activity = {
  source_id: number;
  sport: Sport;
  started_at: string;
  moving_seconds: number;
  distance_meters: number | null;
};

export type TrainingWeek = {
  week_start: string;
  seconds_by_sport: Partial<Record<Sport, number>>;
  activities: Activity[];
};

export type DemoReport = { source: 'synthetic'; timezone: string; weeks: TrainingWeek[] };
