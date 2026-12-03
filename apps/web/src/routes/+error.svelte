<script lang="ts">
  import { page } from '$app/state';
</script>

<h1>頁面發生錯誤</h1>
<p class="lede">{page.error?.message ?? '發生未預期的錯誤。'}</p>
<p><a href="/trips">回到行程列表</a></p>
