const WEEKDAYS = ['日', '一', '二', '三', '四', '五', '六'];

/** 把 API 的 date（YYYY-MM-DD）格式化為「12/10（三）」，不做時區轉換。 */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split('-').map(Number);
  if (!year || !month || !day) return isoDate;
  const weekday = new Date(Date.UTC(year, month - 1, day)).getUTCDay();
  return `${month}/${day}（${WEEKDAYS[weekday]}）`;
}

/** 把 API 的 time（HH:MM:SS 或 HH:MM）取到分鐘。 */
export function formatTime(time: string | undefined | null): string {
  if (!time) return '';
  return time.slice(0, 5);
}

export function formatDateRange(startDate: string, endDate: string): string {
  if (startDate === endDate) return formatDate(startDate);
  return `${formatDate(startDate)} – ${formatDate(endDate)}`;
}

/** 兩個當地時刻之間的分鐘數；缺一端或跨午夜回 null。 */
export function minutesBetween(
  startTime: string | undefined | null,
  endTime: string | undefined | null
): number | null {
  if (!startTime || !endTime) return null;
  const minutes = toMinutes(endTime) - toMinutes(startTime);
  return minutes > 0 ? minutes : null;
}

function toMinutes(time: string): number {
  const [hours, minutes] = time.split(':').map(Number);
  return hours * 60 + minutes;
}

export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (hours === 0) return `${rest} 分`;
  if (rest === 0) return `${hours} 小時`;
  return `${hours} 小時 ${rest} 分`;
}

export function formatStopDuration(startTime?: string | null, endTime?: string | null): string {
  const minutes = minutesBetween(startTime, endTime);
  return minutes === null ? '' : formatDuration(minutes);
}

export const PACE_LABELS: Record<string, string> = {
  relaxed: '鬆',
  medium: '適中',
  packed: '緊'
};
