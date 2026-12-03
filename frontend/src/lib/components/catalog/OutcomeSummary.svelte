<script lang="ts">
  import type { ImportOutcome } from '#lib/api/catalog.ts';

  interface Props {
    outcome: ImportOutcome;
  }

  let { outcome }: Props = $props();

  let counters = $derived([
    { label: 'Нових', value: outcome.created, cls: 'text-emerald-300' },
    { label: 'Змінено', value: outcome.updated, cls: 'text-violet-300' },
    { label: 'Без змін', value: outcome.unchanged, cls: 'text-slate-300' },
    { label: 'Пропущено', value: outcome.skipped, cls: outcome.skipped ? 'text-amber-300' : 'text-slate-500' },
    { label: 'Розділів', value: outcome.sections, cls: 'text-slate-400' },
    { label: 'Немає в прайсі', value: outcome.missing, cls: outcome.missing ? 'text-amber-300' : 'text-slate-500' },
  ]);
</script>

{#if outcome.error}
  <p class="text-sm text-red-400 bg-red-900/20 border border-red-900/50 rounded-md px-3 py-2">{outcome.error}</p>
{:else}
  <div class="flex flex-wrap gap-x-4 gap-y-1 text-sm" data-testid="outcome">
    {#each counters as counter (counter.label)}
      <span class="text-slate-500">{counter.label}: <b class={counter.cls}>{counter.value}</b></span>
    {/each}
  </div>
{/if}
{#each outcome.warnings as warning, i (i)}
  <p class="mt-2 text-sm text-amber-300">⚠ {warning}</p>
{/each}
{#if outcome.items_skipped.length}
  <details class="mt-2 text-sm text-slate-400">
    <summary class="cursor-pointer hover:text-slate-300">Пропущені рядки ({outcome.items_skipped.length})</summary>
    <ul class="mt-1 ml-4 list-disc">
      {#each outcome.items_skipped.slice(0, 30) as skipped (skipped.row)}
        <li>Рядок {skipped.row}: {skipped.error}</li>
      {/each}
    </ul>
  </details>
{/if}
