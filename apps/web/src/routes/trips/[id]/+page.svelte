<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import {
    ApiError,
    getTrip,
    listPlaces,
    type DayItem,
    type Place,
    type Trip,
    type TripDay
  } from '$lib/api/client';
  import {
    formatDate,
    formatDateRange,
    formatStopDuration,
    formatTime,
    PACE_LABELS
  } from '$lib/format';

  let trip = $state<Trip | null>(null);
  let places = $state<Map<string, Place>>(new Map());
  let loading = $state(true);
  let error = $state<string | null>(null);

  const tripId = $derived(page.params.id ?? '');
  const stopCount = $derived(
    trip ? trip.days.reduce((count, item) => count + item.items.length, 0) : 0
  );

  function sortedItems(day: TripDay): DayItem[] {
    return [...day.items].sort((a, b) => a.seq - b.seq);
  }

  function placeFor(placeId: string): Place | undefined {
    return places.get(placeId);
  }

  function placeLabel(placeId: string): string {
    return placeFor(placeId)?.name ?? '未知景點';
  }

  async function load(): Promise<void> {
    if (!tripId) {
      error = '網址缺少行程編號';
      loading = false;
      return;
    }
    loading = true;
    error = null;
    try {
      const [loadedTrip, loadedPlaces] = await Promise.all([getTrip(tripId), listPlaces()]);
      places = new Map(loadedPlaces.map((place) => [place.id, place]));
      trip = loadedTrip;
    } catch (cause) {
      trip = null;
      error = cause instanceof ApiError ? cause.message : '發生未預期的錯誤';
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    void load();
  });
</script>

{#if loading}
  <p class="muted" aria-live="polite">載入行程…</p>
  <div class="skeleton" aria-hidden="true"></div>
{:else if error}
  <div class="notice notice--warn" role="alert">
    <p>{error}</p>
    <button class="button" type="button" onclick={() => void load()}>重新載入</button>
    <p><a href="/trips">回到行程列表</a></p>
  </div>
{:else if trip}
  <article>
    <header class="trip-header">
      <h1>{trip.name}</h1>
      <p class="muted">{formatDateRange(trip.startDate, trip.endDate)}</p>
      <ul class="trip-stats">
        <li>{trip.days.length} 天</li>
        <li>{stopCount} 個景點</li>
        {#if trip.pace}
          <li>節奏：{PACE_LABELS[trip.pace] ?? trip.pace}</li>
        {/if}
      </ul>
    </header>

    {#if trip.days.length === 0}
      <div class="notice">
        <p>這趟旅行還沒有安排任何一天。</p>
        <p class="muted">排程功能完成後，這裡會出現逐日行程。</p>
      </div>
    {:else}
      {#each trip.days as day (day.date)}
        <section class="day card" aria-labelledby={`day-${day.date}`}>
          <div class="day__header">
            <h2 id={`day-${day.date}`}>
              <time datetime={day.date}>{formatDate(day.date)}</time>
            </h2>
            <span class="day__count">
              {day.items.length} 個點{#if day.startTime && day.endTime}
                · {formatTime(day.startTime)}–{formatTime(day.endTime)}
              {/if}
            </span>
          </div>

          {#if day.items.length === 0}
            <p class="muted">這天還沒有安排景點。</p>
          {:else}
            <ol class="stops">
              {#each sortedItems(day) as item (item.id ?? `${day.date}-${item.seq}`)}
                {@const place = placeFor(item.placeId)}
                <li class="stop">
                  <span class="stop__time">
                    {#if item.plannedStart}
                      <time datetime={item.plannedStart}>{formatTime(item.plannedStart)}</time>
                      {#if item.plannedEnd}
                        <br />{formatTime(item.plannedEnd)}
                      {/if}
                    {:else}
                      —
                    {/if}
                  </span>
                  <span>
                    <span class="stop__name">{placeLabel(item.placeId)}</span>
                    {#if item.locked}
                      <span class="locked">已鎖定</span>
                    {/if}
                    <span class="stop__meta">
                      {#if place?.city}{place.city}{:else}地點未對應{/if}
                      {#if item.plannedStart && item.plannedEnd}
                        · 停留 {formatStopDuration(item.plannedStart, item.plannedEnd)}
                      {/if}
                    </span>
                  </span>
                </li>
              {/each}
            </ol>
          {/if}
        </section>
      {/each}
    {/if}
  </article>
{/if}
