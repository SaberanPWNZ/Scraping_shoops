<script lang="ts">
  interface Props {
    page: number;
    total: number;
    pageSize: number;
  }

  let { page = $bindable(), total, pageSize }: Props = $props();

  const VISIBLE_AROUND = 2;
  const NAV_CLASS = 'px-2 py-1 rounded-sm text-xs text-slate-400 hover:bg-slate-700 disabled:opacity-30 disabled:cursor-default transition-colors';

  let totalPages = $derived(Math.ceil(total / pageSize));
  let pages = $derived(Array.from({ length: totalPages }, (_, i) => i + 1).filter((p) => Math.abs(p - page) <= VISIBLE_AROUND));
</script>

{#if totalPages > 1}
  <div class="flex items-center justify-between mt-4 px-1">
    <span class="text-xs text-slate-500">
      {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, total)} з {total}
    </span>
    <div class="flex items-center gap-1">
      <button onclick={() => (page = 1)} disabled={page === 1} class={NAV_CLASS}>«</button>
      <button onclick={() => page--} disabled={page === 1} class={NAV_CLASS}>‹</button>
      {#each pages as p (p)}
        <button
          onclick={() => (page = p)}
          class="px-2.5 py-1 rounded text-xs font-medium transition-colors
            {p === page ? 'bg-violet-600 text-white' : 'text-slate-400 hover:bg-slate-700'}"
        >{p}</button>
      {/each}
      <button onclick={() => page++} disabled={page === totalPages} class={NAV_CLASS}>›</button>
      <button onclick={() => (page = totalPages)} disabled={page === totalPages} class={NAV_CLASS}>»</button>
    </div>
  </div>
{/if}
