<script lang="ts">
  import { SvelteSet } from 'svelte/reactivity';
  import { goto } from '$app/navigation';
  import type { Item } from '#lib/api/items.ts';
  import { formatPrice } from '#lib/format.ts';
  import { sheetSaysInStock, type SortDir, type SortField } from '#lib/items/listing.ts';

  interface Props {
    items: Item[];
    selectedIds: SvelteSet<number>;
    sortField: SortField;
    sortDir: SortDir;
  }

  let {
    items,
    selectedIds,
    sortField = $bindable(),
    sortDir = $bindable()
  }: Props = $props();

  const MIN_COLUMN_WIDTH = 50;
  const COLUMNS: { key: string; label: string; width: number; minWidth?: string; sort?: SortField; cellClass?: string; colClass?: string }[] = [
    { key: 'article', label: 'Article', width: 132, sort: 'article' },
    { key: 'name', label: 'Назва', width: 300, minWidth: '120px', sort: 'name', cellClass: 'text-ellipsis' },
    { key: 'brand', label: 'Бренд', width: 108, sort: 'brand' },
    { key: 'type', label: 'Тип', width: 104, cellClass: 'hidden md:table-cell', colClass: 'hidden md:table-column' },
    { key: 'ean', label: 'EAN', width: 92, cellClass: 'hidden lg:table-cell', colClass: 'hidden lg:table-column' },
    { key: 'rrp', label: 'RRP', width: 120, sort: 'rrp_price', cellClass: 'text-right' },
    { key: 'status', label: 'Статус', width: 136 },
  ];
  const CHECKBOX_CLASS =
    'w-3.5 h-3.5 rounded-sm border-slate-600 bg-slate-800 text-violet-500 focus:ring-violet-500 focus:ring-offset-0 cursor-pointer';
  const CELL_CLASS = 'px-2 py-1 overflow-hidden text-ellipsis whitespace-nowrap';

  let widths = $state<Record<string, number>>(Object.fromEntries(COLUMNS.map((c) => [c.key, c.width])));
  let resizing = $state<{ key: string; startX: number; startWidth: number } | null>(null);

  function resizeHandle(node: HTMLElement, key: string) {
    function onMouseDown(event: MouseEvent) {
      const th = node.closest('th') as HTMLElement;
      resizing = { key, startX: event.clientX, startWidth: th.offsetWidth };
      event.preventDefault();
      event.stopPropagation();
    }
    node.addEventListener('mousedown', onMouseDown);
    return { destroy: () => node.removeEventListener('mousedown', onMouseDown) };
  }

  function onMouseMove(event: MouseEvent) {
    if (!resizing) return;
    widths = { ...widths, [resizing.key]: Math.max(MIN_COLUMN_WIDTH, resizing.startWidth + event.clientX - resizing.startX) };
  }

  function toggleSort(field: SortField) {
    sortDir = sortField === field && sortDir === 'asc' ? 'desc' : 'asc';
    sortField = field;
  }

  function toggleSelect(id: number) {
    if (!selectedIds.delete(id)) selectedIds.add(id);
  }

  function toggleSelectAll() {
    const all = selectedIds.size === items.length;
    selectedIds.clear();
    if (!all) items.forEach((i) => selectedIds.add(i.id));
  }

  function arrow(field: SortField | undefined): string {
    return field && sortField === field ? (sortDir === 'asc' ? '↑' : '↓') : '';
  }
</script>

<svelte:window onmousemove={onMouseMove} onmouseup={() => (resizing = null)} />

<div class="bg-slate-900 rounded-lg border border-slate-700 overflow-x-auto">
  <table class="w-full divide-y divide-slate-800" style="table-layout: fixed;">
    <colgroup>
      <col style="width: 36px" />
      {#each COLUMNS as column (column.key)}
        <col class={column.colClass ?? ''} style:width="{widths[column.key]}px" style:min-width={column.minWidth} />
      {/each}
      <col style="width: 72px" />
    </colgroup>
    <thead class="bg-slate-800">
      <tr>
        <th class="px-2 py-1.5 text-center">
          <input
            type="checkbox"
            checked={items.length > 0 && selectedIds.size === items.length}
            onchange={toggleSelectAll}
            onclick={(e) => e.stopPropagation()}
            class={CHECKBOX_CLASS}
          />
        </th>
        {#each COLUMNS as column (column.key)}
          {@const sort = column.sort}
          <th
            class="{column.cellClass ?? ''} {column.key === 'rrp' ? 'text-right' : 'text-left'} px-2 py-1.5 text-xs font-medium text-slate-400 uppercase tracking-wider relative group overflow-hidden whitespace-nowrap
              {sort ? 'cursor-pointer hover:text-slate-200 select-none' : ''}"
            onclick={() => sort && toggleSort(sort)}
          >
            {column.label} {arrow(sort)}
            <span use:resizeHandle={column.key} class="absolute right-0 top-0 bottom-0 w-1 cursor-col-resize group-hover:bg-slate-600"></span>
          </th>
        {/each}
        <th class="px-2 py-1.5 text-center text-xs font-medium text-slate-400 uppercase tracking-wider overflow-hidden whitespace-nowrap">Посилання</th>
      </tr>
    </thead>
    <tbody class="divide-y divide-slate-800">
      {#each items as item (item.id)}
        {@const inStock = sheetSaysInStock(item)}
        <tr
          class="hover:bg-slate-800 transition-colors cursor-pointer border-l-2
            {inStock ? 'border-l-green-400' : item.status ? 'border-l-red-400' : 'border-l-transparent'}"
          onclick={() => goto(`/items/${item.id}`)}
        >
          <td class="px-2 py-1 text-center" onclick={(e) => e.stopPropagation()}>
            <input type="checkbox" checked={selectedIds.has(item.id)} onchange={() => toggleSelect(item.id)} class={CHECKBOX_CLASS} />
          </td>
          <td class="{CELL_CLASS} font-mono text-xs text-slate-400">{item.article ?? '—'}</td>
          <td class="{CELL_CLASS} text-xs font-medium text-slate-100">
            {item.name}
            {#if item.missing_from_source_at}
              <span class="ml-1 px-1.5 py-0.5 rounded-sm text-[10px] font-semibold bg-amber-900/50 text-amber-300" title="Товар зник із таблиці каталогу">немає в прайсі</span>
            {/if}
          </td>
          <td class="{CELL_CLASS} text-xs text-slate-400">{item.brand ?? '—'}</td>
          <td class="hidden md:table-cell {CELL_CLASS} text-xs text-slate-500">{item.device_type ?? '—'}</td>
          <td class="hidden lg:table-cell {CELL_CLASS} font-mono text-xs text-slate-500">{item.ean ?? '—'}</td>
          <td class="px-2 py-1 text-right text-xs font-semibold text-slate-200 overflow-hidden whitespace-nowrap">
            {#if item.rrp_price}
              {formatPrice(item.rrp_price)}
            {:else}
              <span class="text-slate-600">—</span>
            {/if}
          </td>
          <td class="px-2 py-1 text-xs overflow-hidden">
            {#if !item.status}
              <span class="text-slate-600 text-xs">—</span>
            {:else}
              <span class="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium whitespace-nowrap
                {inStock ? 'bg-emerald-900/60 text-emerald-300' : 'bg-red-900/40 text-red-400'}">
                {item.status}
              </span>
            {/if}
          </td>
          <td class="px-2 py-1 text-center">
            {#if item.partner_link_count > 0}
              <span class="inline-flex items-center justify-center w-5 h-5 rounded-full text-xs font-semibold bg-violet-900/60 text-violet-300">
                {item.partner_link_count}
              </span>
            {:else}
              <span class="text-slate-700 text-xs">—</span>
            {/if}
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
