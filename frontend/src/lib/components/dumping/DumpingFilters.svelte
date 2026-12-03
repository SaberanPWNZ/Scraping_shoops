<script lang="ts">
  import type { DumpingFilters } from '#lib/dumping.ts';

  interface Props {
    filters: DumpingFilters;
    partners: string[];
    brands: string[];
  }

  let { filters = $bindable(), partners, brands }: Props = $props();

  const field = 'bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-300 focus:outline-hidden focus:border-violet-500';
</script>

<div class="flex flex-wrap gap-3 mb-5">
  <select bind:value={filters.partner} class={field} aria-label="Партнер">
    <option value="">Всі партнери</option>
    {#each partners as partner (partner)}
      <option value={partner}>{partner}</option>
    {/each}
  </select>

  <select bind:value={filters.brand} class={field} aria-label="Бренд">
    <option value="">Всі бренди</option>
    {#each brands as brand (brand)}
      <option value={brand}>{brand}</option>
    {/each}
  </select>

  <input
    type="text"
    bind:value={filters.query}
    placeholder="Пошук за назвою / артикулом..."
    class="{field} placeholder-slate-600 w-64"
  />
</div>
