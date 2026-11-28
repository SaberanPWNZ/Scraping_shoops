<script lang="ts">
  export let page: number;
  export let total: number;
  export let pageSize: number;

  const VISIBLE_AROUND = 2;
  const NAV_CLASS = 'px-2 py-1 rounded text-xs text-slate-400 hover:bg-slate-700 disabled:opacity-30 disabled:cursor-default transition-colors';

  $: totalPages = Math.ceil(total / pageSize);
  $: pages = Array.from({ length: totalPages }, (_, i) => i + 1).filter((p) => Math.abs(p - page) <= VISIBLE_AROUND);
</script>

{#if totalPages > 1}
  <div class="flex items-center justify-between mt-4 px-1">
    <span class="text-xs text-slate-500">
      {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, total)} з {total}
    </span>
    <div class="flex items-center gap-1">
      <button on:click={() => (page = 1)} disabled={page === 1} class={NAV_CLASS}>«</button>
      <button on:click={() => page--} disabled={page === 1} class={NAV_CLASS}>‹</button>
      {#each pages as p (p)}
        <button
          on:click={() => (page = p)}
          class="px-2.5 py-1 rounded text-xs font-medium transition-colors
            {p === page ? 'bg-violet-600 text-white' : 'text-slate-400 hover:bg-slate-700'}"
        >{p}</button>
      {/each}
      <button on:click={() => page++} disabled={page === totalPages} class={NAV_CLASS}>›</button>
      <button on:click={() => (page = totalPages)} disabled={page === totalPages} class={NAV_CLASS}>»</button>
    </div>
  </div>
{/if}
