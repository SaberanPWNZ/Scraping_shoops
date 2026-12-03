<script lang="ts">
  import Input from '#lib/components/ui/Input.svelte';
  import type { ItemFilters } from '#lib/items/listing.ts';

  interface Props {
    query: string;
    filters: ItemFilters;
    brands: string[];
    deviceTypes: string[];
    onSearch: () => void;
  }

  let {
    query = $bindable(),
    filters = $bindable(),
    brands,
    deviceTypes,
    onSearch
  }: Props = $props();

  const SELECT_CLASS =
    'px-3 py-2 rounded-md border border-slate-700 text-sm text-slate-300 bg-slate-800 focus:outline-hidden focus:ring-1 focus:ring-violet-500';
</script>

<div class="flex flex-wrap gap-3 mb-4">
  <div class="flex-1 min-w-48">
    <Input type="text" bind:value={query} placeholder="Пошук за назвою або артикулом..." oninput={onSearch} />
  </div>
  <select bind:value={filters.brand} class="min-w-[140px] {SELECT_CLASS}">
    <option value="">Всі бренди</option>
    {#each brands as brand (brand)}
      <option value={brand}>{brand}</option>
    {/each}
  </select>
  <select bind:value={filters.deviceType} class="min-w-[120px] {SELECT_CLASS}">
    <option value="">Всі типи</option>
    {#each deviceTypes as type (type)}
      <option value={type}>{type}</option>
    {/each}
  </select>
  <select bind:value={filters.availability} class="min-w-[160px] {SELECT_CLASS}">
    <option value="all">Всі статуси</option>
    <option value="available">В наявності</option>
    <option value="unavailable">Немає в наявності</option>
  </select>
</div>
