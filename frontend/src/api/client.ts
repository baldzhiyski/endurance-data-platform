// The only module that knows URLs. Components call these through hooks.
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import type { Activity, Period, Report } from './types';

export class ApiError extends Error {}

async function getJson<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path);
  } catch {
    throw new ApiError('Could not reach the backend. Check that it is running.');
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => undefined);
    const detail = typeof body === 'object' && body !== null && 'detail' in body ? body.detail : undefined;
    throw new ApiError(typeof detail === 'string' ? detail : `Request failed (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

export type ReportQuery = { period: Period; start?: string; end?: string };

export function useReport(query: ReportQuery) {
  const params = new URLSearchParams({ period: query.period });
  if (query.start) params.set('start', query.start);
  if (query.end) params.set('end', query.end);
  return useQuery({
    queryKey: ['report', query],
    queryFn: () => getJson<Report>(`/api/demo/report?${params}`),
    // Refetch keeps the frame: show the previous report while the next one loads.
    placeholderData: keepPreviousData,
  });
}

export function useActivity(sourceId: number | undefined) {
  return useQuery({
    queryKey: ['activity', sourceId],
    queryFn: () => getJson<Activity>(`/api/demo/activities/${sourceId}`),
    enabled: sourceId !== undefined,
  });
}
