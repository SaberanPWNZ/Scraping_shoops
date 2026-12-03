<script lang="ts">
  import type { DumpingRow } from '#lib/api/items.ts';
  import { nextSort, sortIcon, type DumpingSort, type DumpingSortField } from '#lib/dumping.ts';
  import { formatAmount } from '#lib/format.ts';

  interface Props {
    rows: DumpingRow[];
    sort: DumpingSort;
  }

  let { rows, sort = $bindable() }: Props = $props();

  const COLUMNS: { field: DumpingSortField; label: string; numeric: boolean }[] = [
    { field: 'partner_name', label: 'Партнер', numeric: false },
    { field: 'article', label: 'Артикул', numeric: false },
    { field: 'name', label: 'Назва', numeric: false },
    { field: 'brand', label: 'Бренд', numeric: false },
    { field: 'partner_price', label: 'Ціна партнера', numeric: true },
    { field: 'rrp_price', label: 'РРЦ', numeric: true },
    { field: 'diff', label: 'Різниця', numeric: true },
  ];
</script>

<div class="overflow-x-auto rounded-xl border border-slate-700/50">
  <table class="w-full text-sm" data-testid="dumping-table">
    <thead>
      <tr class="bg-slate-900/80 text-slate-400 text-xs uppercase tracking-wider">
        {#each COLUMNS as column (column.field)}
          <th
            class="px-4 py-3 {column.numeric ? 'text-right' : 'text-left'} cursor-pointer hover:text-slate-200 select-none"
            onclick={() => (sort = nextSort(sort, column.field))}
          >
            {column.label} {sortIcon(sort, column.field)}
          </th>
        {/each}
        <th class="px-4 py-3 text-center">Наявність</th>
      </tr>
    </thead>
    <tbody>
      {#each rows as row (row.item_id + '-' + row.partner_id)}
        <tr class="border-t border-slate-800/50 hover:bg-slate-800/40 transition-colors">
          <td class="px-4 py-3 text-slate-300 font-medium">{row.partner_name}</td>
          <td class="px-4 py-3 text-slate-400 font-mono text-xs">{row.article ?? '—'}</td>
          <td class="px-4 py-3">
            <a href="/items/{row.item_id}" class="text-violet-400 hover:text-violet-300 hover:underline transition-colors">
              {row.name}
            </a>
          </td>
          <td class="px-4 py-3 text-slate-400">{row.brand ?? '—'}</td>
          <td class="px-4 py-3 text-right font-mono text-slate-200">
            {formatAmount(row.partner_price)}
            {#if row.below_wholesale}
              <span class="block text-[10px] font-sans font-semibold text-red-300" title="Ціна нижча за партнерську {formatAmount(row.wholesale_price)}">⛔ нижче партнерської ціни</span>
            {/if}
          </td>
          <td class="px-4 py-3 text-right font-mono text-slate-400">{formatAmount(row.rrp_price)}</td>
          <td class="px-4 py-3 text-right font-mono font-bold text-red-400">{formatAmount(row.diff)}</td>
          <td class="px-4 py-3 text-center">
            {#if row.is_available}
              <span class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-900/60 text-emerald-300">Так</span>
            {:else}
              <span class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-slate-800 text-slate-500">Ні</span>
            {/if}
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
