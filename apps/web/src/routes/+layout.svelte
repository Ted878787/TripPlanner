<script lang="ts">
  import '../app.css';
  import { page } from '$app/state';

  let { children } = $props();

  const onTrips = $derived(page.url.pathname.startsWith('/trips'));
</script>

<a class="skip-link" href="#main">跳過導覽</a>

<header class="site-header">
  <div class="site-header__inner">
    <a class="brand" href="/trips">TripPlanner</a>
    <nav class="site-nav" aria-label="主要導覽">
      <a href="/trips" aria-current={onTrips ? 'page' : undefined}>行程</a>
    </nav>
  </div>
</header>

<main id="main" class="page">
  {@render children()}
</main>
