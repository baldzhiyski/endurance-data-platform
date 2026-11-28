// The only module that knows URLs. Components call functions, never fetch().
import type { DemoReport } from './types';

export class ApiError extends Error {}

export async function fetchDemoReport(): Promise<DemoReport> {
  let response: Response;
  try {
    response = await fetch('/api/demo/weeks');
  } catch {
    throw new ApiError('Could not reach the backend.');
  }
  if (!response.ok) {
    throw new ApiError('Could not load the demo. Check that the backend is running and try again.');
  }
  return response.json() as Promise<DemoReport>;
}
