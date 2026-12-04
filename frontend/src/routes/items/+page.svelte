<script lang="ts">
  import { SvelteSet } from 'svelte/reactivity';
  import { onDestroy, onMount, untrack } from 'svelte';
  import ItemsFilterBar from '#lib/components/items/ItemsFilterBar.svelte';
  import ItemsTable from '#lib/components/items/ItemsTable.svelte';
  import Pagination from '#lib/components/ui/Pagination.svelte';
  import { ITEMS_FETCH_PAGE_SIZE, ITEMS_PAGE_SIZE, SEARCH_DEBOUNCE_MS } from '#lib/config.ts';
  import { downloadCsv } from '#lib/download.ts';
  import { filterItems, itemsCsv, sortItems, uniqueSorted } from '#lib/items/listing.ts';
  import { createScrapeAll } from '#lib/items/scrapeAll.ts';
  import { defaultView, parseView, type ItemsView } from '#lib/items/viewState.ts';
  import { itemsStore } from '#lib/stores/items.ts';

  const VIEW_STORAGE_KEY = 'itemsFilterState';
  const SEARCH_LIMIT = 200;

  const initial = defaultView();
  let query = $state(initial.query);
  let filters = $state(initial.filters);
  let sortField = $state(initial.sortField);
  let sortDir = $state(initial.sortDir);
  let currentPage = $state(initial.page);
  const selectedIds = new SvelteSet<number>();
  let initialized = $state(false);
  let searchTimeout: ReturnType<typeof setTimeout>;

  const scrape = createScrapeAll(() => itemsStore.loadAll(ITEMS_FETCH_PAGE_SIZE));
  const scraping = scrape.active;
  const progress = scrape.state;
  let lastViewKey = '';

  function load() {
    const text = query.trim();
    if (text) itemsStore.searchItems(text, SEARCH_LIMIT);
    else itemsStore.loadAll(ITEMS_FETCH_PAGE_SIZE);
  }

  function onSearch() {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(load, SEARCH_DEBOUNCE_MS);
  }

  function saveView(view: ItemsView) {
    try {
      sessionStorage.setItem(VIEW_STORAGE_KEY, JSON.stringify(view));
    } catch {}
  }

  function restoreView() {
    let raw: string | null = null;
    try {
      raw = sessionStorage.getItem(VIEW_STORAGE_KEY);
    } catch {}
    const view = parseView(raw);
    query = view.query;
    filters = view.filters;
    sortField = view.sortField;
    sortDir = view.sortDir;
    currentPage = view.page;
  }

  async function scrapeSelected() {
    if (await scrape.scrapeSelected([...selectedIds])) selectedIds.clear();
  }

  onMount(() => {
    restoreView();
    load();
    requestAnimationFrame(() => (initialized = true));
    scrape.resume();
  });
  onDestroy(() => {
    clearTimeout(searchTimeout);
    scrape.destroy();
  });
  let brands = $derived(uniqueSorted($itemsStore.items.map((i) => i.brand)));
  let deviceTypes = $derived(uniqueSorted($itemsStore.items.map((i) => i.device_type)));
  let shownItems = $derived(sortItems(filterItems($itemsStore.items, filters), sortField, sortDir));
  let viewKey = $derived(JSON.stringify([query, filters, sortField, sortDir]));
  $effect.pre(() => {
    const key = viewKey;
    untrack(() => {
      if (key === lastViewKey) return;
      if (initialized) currentPage = 1;
      lastViewKey = key;
    });
  });

  $effect(() => {
    if (initialized) saveView($state.snapshot({ query, filters, sortField, sortDir, page: currentPage }));
  });
  let pagedItems = $derived(shownItems.slice((currentPage - 1) * ITEMS_PAGE_SIZE, currentPage * ITEMS_PAGE_SIZE));
</script>

<svelte:head>
  <title>Товари - PricePulse</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8">
  <div class="flex justify-between items-center mb-6">
    <h1 class="text-2xl font-bold text-slate-100">Товари <span class="text-base font-normal text-slate-500 ml-2">{shownItems.length}</span></h1>
    <div class="flex items-center gap-2">
      <button
        onclick={() => downloadCsv(itemsCsv(shownItems), 'items')}
        disabled={shownItems.length === 0}
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 disabled:opacity-40 transition-colors"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        CSV
      </button>
      <button
        onclick={scrape.toggleAll}
        aria-label={$scraping ? 'Зупинити оновлення цін' : 'Оновити всі ціни'}
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium transition-colors
          {$scraping ? 'bg-slate-700 text-violet-300 border border-slate-600' : 'bg-violet-600 hover:bg-violet-700 text-white'}"
      >
        <svg class="w-4 h-4 {$scraping ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
        </svg>
        {$scraping ? `Оновлення ${$progress.done}/${$progress.queued}...` : 'Оновити всі ціни'}
      </button>
    </div>
  </div>

  {#if $progress.error}
    <p class="text-sm text-red-400 mb-4">{$progress.error}</p>
  {/if}

  {#if selectedIds.size > 0}
    <div class="flex items-center gap-3 mb-4 px-3 py-2 bg-violet-900/20 border border-violet-500/30 rounded-lg">
      <span class="text-sm text-violet-300">Обрано: {selectedIds.size}</span>
      <button
        onclick={scrapeSelected}
        disabled={$scraping}
        class="inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium bg-violet-600 hover:bg-violet-700 text-white disabled:opacity-50 transition-colors"
      >
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
        </svg>
        Оновити ціни обраних
      </button>
      <button onclick={() => selectedIds.clear()} class="text-xs text-slate-400 hover:text-slate-200 transition-colors">Зняти вибір</button>
    </div>
  {/if}

  <ItemsFilterBar bind:query bind:filters {brands} {deviceTypes} {onSearch} />

  {#if $itemsStore.loading}
    <div class="min-h-[60vh] flex items-center justify-center">
      <p class="text-center text-slate-400">Завантаження...</p>
    </div>
  {:else if $itemsStore.error}
    <div class="min-h-[60vh] flex items-center justify-center">
      <p class="text-center text-red-400">{$itemsStore.error}</p>
    </div>
  {:else if shownItems.length === 0}
    <div class="min-h-[60vh] flex items-center justify-center">
      <p class="text-center text-slate-500">Товарів не знайдено</p>
    </div>
  {:else}
    <ItemsTable items={pagedItems} {selectedIds} bind:sortField bind:sortDir />
    <Pagination bind:page={currentPage} total={shownItems.length} pageSize={ITEMS_PAGE_SIZE} />
  {/if}
</div>
