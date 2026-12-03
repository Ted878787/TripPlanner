import type { Place, Trip, TripDay } from './client';

// 開發預覽用的假資料，只在 import.meta.env.DEV 且網址帶 ?mock=1 時載入。
// 內容刻意與大阪、京都的種子資料形狀一致，方便對照真實 API。

function place(
  id: string,
  city: string,
  district: string,
  name: string,
  lat: number,
  lon: number,
  suggestedStayMinutes: number,
  priority: number,
  openingHours?: Place['openingHours']
): Place {
  return {
    id,
    city,
    district,
    name,
    lat,
    lon,
    suggestedStayMinutes,
    priority,
    openingHours,
    archived: false,
    createdAt: '2026-12-01T00:00:00Z',
    updatedAt: '2026-12-01T00:00:00Z'
  };
}

const places: Place[] = [
  place(
    '11111111-1111-4111-8111-111111111101',
    '大阪',
    '中央區',
    '大阪城公園',
    34.6873,
    135.5259,
    120,
    1,
    {
      tz: 'Asia/Tokyo',
      allDay: false,
      open: '09:00',
      close: '17:00',
      closedWeekdays: [],
      closedDates: []
    }
  ),
  place(
    '11111111-1111-4111-8111-111111111102',
    '大阪',
    '中央區',
    '道頓堀',
    34.6687,
    135.5013,
    90,
    2
  ),
  place(
    '11111111-1111-4111-8111-111111111103',
    '大阪',
    '浪速區',
    '通天閣',
    34.6525,
    135.5063,
    60,
    2
  ),
  place(
    '11111111-1111-4111-8111-111111111104',
    '大阪',
    '北區',
    '梅田藍天大廈',
    34.7052,
    135.4897,
    75,
    3
  ),
  place(
    '11111111-1111-4111-8111-111111111105',
    '京都',
    '東山區',
    '清水寺',
    34.9949,
    135.785,
    120,
    1
  )
];

function day(date: string, startTime: string, endTime: string, items: TripDay['items']): TripDay {
  return {
    id: `22222222-2222-4222-8222-2222222222${date.slice(-2)}`,
    date,
    startTime,
    endTime,
    items
  };
}

function item(
  id: string,
  placeId: string,
  seq: number,
  plannedStart: string,
  plannedEnd: string,
  locked = false
): TripDay['items'][number] {
  const found = places.find((candidate) => candidate.id === placeId);
  if (!found) {
    throw new Error(`mock place not found: ${placeId}`);
  }
  return {
    id,
    placeId,
    place: {
      id: found.id,
      name: found.name,
      city: found.city,
      district: found.district
    },
    seq,
    plannedStart,
    plannedEnd,
    locked
  };
}

export const mockTrip: Trip = {
  id: '33333333-3333-4333-8333-333333333301',
  version: 3,
  name: '大阪京都五日',
  startDate: '2026-12-10',
  endDate: '2026-12-14',
  pace: 'medium',
  createdAt: '2026-12-01T00:00:00Z',
  updatedAt: '2026-12-01T00:00:00Z',
  days: [
    day('2026-12-10', '09:00', '18:00', [
      item('44444444-4444-4444-8444-444444444401', places[0].id, 0, '09:30', '11:30'),
      item('44444444-4444-4444-8444-444444444402', places[1].id, 1, '13:00', '14:30'),
      item('44444444-4444-4444-8444-444444444403', places[2].id, 2, '15:00', '16:00')
    ]),
    day('2026-12-11', '09:00', '18:00', [
      item('44444444-4444-4444-8444-444444444404', places[4].id, 0, '09:30', '11:30', true)
    ]),
    day('2026-12-12', '09:00', '18:00', [])
  ]
};

export const mockTrips: Trip[] = [
  mockTrip,
  {
    id: '33333333-3333-4333-8333-333333333302',
    version: 1,
    name: '東京週末',
    startDate: '2027-03-06',
    endDate: '2027-03-08',
    pace: 'relaxed',
    createdAt: '2026-12-01T00:00:00Z',
    updatedAt: '2026-12-01T00:00:00Z',
    days: []
  }
];

export const mockPlaces: Place[] = places;
