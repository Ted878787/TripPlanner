import type { components } from './schema';

export type Trip = components['schemas']['Trip'];
export type TripDay = components['schemas']['TripDay'];
export type DayItem = components['schemas']['DayItem'];
export type Place = components['schemas']['Place'];
export type TripInput = components['schemas']['TripInput'];

const API_BASE = '/api';

export class ApiError extends Error {
  readonly status: number;
  readonly payload: unknown;

  constructor(message: string, status: number, payload?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

async function get<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { accept: 'application/json' }
    });
  } catch {
    throw new ApiError('無法連線到伺服器', 0);
  }

  if (!response.ok) {
    const payload = await readJson(response);
    throw new ApiError(messageForStatus(response.status), response.status, payload);
  }

  try {
    return (await response.json()) as T;
  } catch {
    // 例如反向代理設錯，回傳 HTML 而不是 JSON。
    throw new ApiError('伺服器回應格式不正確', response.status);
  }
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return undefined;
  }
}

function messageForStatus(status: number): string {
  if (status === 404) return '找不到這筆資料';
  if (status === 409) return '這份行程已在其他地方被修改';
  if (status === 422) return '資料格式不正確';
  if (status >= 500) return '伺服器暫時無法回應';
  return `請求失敗（${status}）`;
}

/** 開發時加 ?mock=1 可用假資料預覽畫面，正式建置不會包含這段。 */
function useMock(): boolean {
  return (
    import.meta.env.DEV &&
    typeof location !== 'undefined' &&
    new URLSearchParams(location.search).has('mock')
  );
}

export async function listTrips(): Promise<Trip[]> {
  if (useMock()) {
    return (await import('./mock')).mockTrips;
  }
  return get<Trip[]>('/trips');
}

export async function getTrip(tripId: string): Promise<Trip> {
  if (useMock()) {
    return (await import('./mock')).mockTrip;
  }
  return get<Trip>(`/trips/${encodeURIComponent(tripId)}`);
}

export async function listPlaces(): Promise<Place[]> {
  if (useMock()) {
    return (await import('./mock')).mockPlaces;
  }
  return get<Place[]>('/places');
}
