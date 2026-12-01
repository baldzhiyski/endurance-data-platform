// Short names for the generated API types. Never hand-write response shapes:
// with the backend running, `npm run api:types` regenerates schema.d.ts from
// FastAPI's /openapi.json, and `npm run build` then fails wherever the
// dashboard no longer matches the API.
import type { components } from './schema';

type Schemas = components['schemas'];

export type Report = Schemas['ReportOut'];
export type PeriodSummary = Schemas['PeriodOut'];
export type SportTotals = Schemas['SportTotalsOut'];
export type Workload = Schemas['WorkloadOut'];
export type LoadPoint = Schemas['LoadPointOut'];
export type Activity = Schemas['ActivityOut'];
export type Period = Report['period'];
export type StravaStatus = Schemas['StravaStatus'];
export type SyncResult = Schemas['SyncOut'];
