import type { Place, Trip, TripDay } from './client';

// 開發預覽用的假資料，只在 import.meta.env.DEV 且網址帶 ?mock=1 時載入。
// 內容刻意與大阪、京都的種子資料形狀一致，方便對照真實 API。

const places: Place[] = [
  {
    id: '11111111-1111-4111-8111-111111111101',
    city: '大阪',
    name: '大阪城公園',
    lat: 34.6873,
    lon: 135.5259,
    suggestedStayMinutes: 120,
    openingHours: { mon: ['09:00-17:00'] }
  },
  {
    id: '11111111-1111-4111-8111-111111111102',
    city: '大阪',
    name: '道頓堀',
    lat: 34.6687,
    lon: 135.5013,
    suggestedStayMinutes: 90
  },
  {
    id: '11111111-1111-4111-8111-111111111103',
    city: '大阪',
    name: '通天閣',
    lat: 34.6525,
    lon: 135.5063,
    suggestedStayMinutes: 60
  },
  {
    id: '11111111-1111-4111-8111-111111111104',
    city: '大阪',
    name: '梅田藍天大廈',
    lat: 34.7052,
    lon: 135.4897,
    suggestedStayMinutes: 75
  },
  {
    id: '11111111-1111-4111-8111-111111111105',
    city: '京都',
    name: '清水寺',
    lat: 34.9949,
    lon: 135.785,
    suggestedStayMinutes: 120
  }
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
  return { id, placeId, seq, plannedStart, plannedEnd, locked };
}

export const mockTrip: Trip = {
  id: '33333333-3333-4333-8333-333333333301',
  version: 3,
  name: '大阪京都五日',
  startDate: '2026-12-10',
  endDate: '2026-12-14',
  pace: 'medium',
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
    days: []
  }
];

export const mockPlaces: Place[] = places;
