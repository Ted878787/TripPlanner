<script lang="ts">
  import { onMount } from 'svelte';
  import { ApiError, listTrips, type Trip } from '$lib/api/client';
  import { formatDateRange } from '$lib/format';

  let trips = $state<Trip[] | null>(null);
  let error = $state<string | null>(null);
  let loading = $state(true);

  async function load(): Promise<void> {
    loading = true;
    error = null;
    try {
      trips = await listTrips();
    } catch (cause) {
      trips = null;
      error = cause instanceof ApiError ? cause.message : '發生未預期的錯誤';
    } finally {
      loading = false;
    }
  }

  onMount(() => {
    void load();
  });
</script>

<h1>行程</h1>
<p class="lede">每一趟旅行一份行程；點進去可以看逐日安排。</p>

{#if loading}
  <p class="muted" aria-live="polite">載入行程…</p>
  <div class="skeleton" aria-hidden="true"></div>
{:else if error}
  <div class="notice notice--warn" role="alert">
    <p>{error}</p>
    <button class="button" type="button" onclick={() => void load()}>重新載入</button>
  </div>
{:else if trips && trips.length > 0}
  <ul class="trip-list">
    {#each trips as trip (trip.id)}
      <li class="card">
        <a href={`/trips/${trip.id}`}>
          <span class="trip-list__name">{trip.name}</span>
          <span class="trip-list__meta">
            {formatDateRange(trip.startDate, trip.endDate)} · {trip.days.length} 天
          </span>
        </a>
      </li>
    {/each}
  </ul>
{:else}
  <div class="notice">
    <p>還沒有行程。</p>
    <p class="muted">建立行程的功能接上 API 後，這裡會出現第一趟旅行。</p>
  </div>
{/if}
