// Names for the generated API types. Do not hand-write response shapes here:
// with the backend running, `npm run api:types` regenerates schema.d.ts from
// FastAPI's /openapi.json, so the compiler reports any drift from the backend.
import type { components } from './schema';

type Schemas = components['schemas'];

export type Report = Schemas['ReportOut'];
export type PeriodSummary = Schemas['PeriodOut'];
export type SportTotals = Schemas['SportTotalsOut'];
export type Workload = Schemas['WorkloadOut'];
export type Activity = Schemas['ActivityOut'];
export type Period = Report['period'];
