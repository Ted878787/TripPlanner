<script lang="ts">
  import { onMount } from 'svelte';

  let health = $state('檢查中…');

  onMount(async () => {
    try {
      const response = await fetch('/api/healthz');
      health = response.ok ? 'API 正常' : `API 回應 ${response.status}`;
    } catch {
      health = 'API 未連線';
    }
  });
</script>

<main>
  <h1>TripPlanner</h1>
  <p>自動排出逐日行程，隨時可以調整。</p>
  <p class="status">API：{health}</p>
  <p class="note">W0 骨架：前端靜態化、API 健康檢查、資料庫 migration 已就位。</p>
</main>

<style>
  main {
    font-family: system-ui, -apple-system, 'Noto Sans TC', sans-serif;
    max-width: 40rem;
    margin: 0 auto;
    padding: 2rem 1.25rem;
    line-height: 1.6;
  }
  h1 {
    font-size: 1.75rem;
  }
  .status {
    padding: 0.75rem 1rem;
    border-radius: 0.5rem;
    background: #eef6ff;
  }
  .note {
    color: #555;
    font-size: 0.9rem;
  }
</style>
