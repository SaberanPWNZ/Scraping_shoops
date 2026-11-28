<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { apiErrorMessage } from '$lib/api/client';
  import { itemsApi } from '$lib/api/items';
  import ItemsFilterBar from '$lib/components/items/ItemsFilterBar.svelte';
  import ItemsTable from '$lib/components/items/ItemsTable.svelte';
  import Pagination from '$lib/components/ui/Pagination.svelte';
  import { ITEMS_PAGE_SIZE, SCRAPE_POLL_INTERVAL_MS, SCRAPE_POLL_MAX_ATTEMPTS, SEARCH_DEBOUNCE_MS } from '$lib/config';
  import { downloadCsv } from '$lib/download';
  import {
    filterItems,
    itemsCsv,
    sortItems,
    uniqueSorted,
    type ItemFilters,
    type SortDir,
    type SortField,
  } from '$lib/items/listing';
  import { createPoller } from '$lib/poller';
  import { itemsStore } from '$lib/stores/items';

  const SCRAPE_STORAGE_KEY = 'scrapeAllState';
  const FILTER_STORAGE_KEY = 'itemsFilterState';
  const LIST_LIMIT = 500;
  const SEARCH_LIMIT = 200;

  let query = '';
  let filters: ItemFilters = { brand: '', deviceType: '', availability: 'all' };
  let sortField: SortField = 'name';
  let sortDir: SortDir = 'asc';
  let currentPage = 1;
  let selectedIds = new Set<number>();
  let initialized = false;
  let searchTimeout: ReturnType<typeof setTimeout>;

  let scrapeError = '';
  let scrapeQueued = 0;
  let scrapeDone = 0;
  let progressSource: EventSource | null = null;

  const poller = createPoller(() => itemsStore.loadItems(0, LIST_LIMIT), SCRAPE_POLL_INTERVAL_MS, SCRAPE_POLL_MAX_ATTEMPTS);
  const scraping = poller.active;
  let wasScraping = false;
  $: {
    if (wasScraping && !$scraping) closeProgress();
    wasScraping = $scraping;
  }

  $: brands = uniqueSorted($itemsStore.items.map((i) => i.brand));
  $: deviceTypes = uniqueSorted($itemsStore.items.map((i) => i.device_type));
  $: shownItems = sortItems(filterItems($itemsStore.items, filters), sortField, sortDir);

  let lastViewKey = '';
  $: viewKey = JSON.stringify([query, filters, sortField, sortDir]);
  $: if (viewKey !== lastViewKey) {
    if (initialized) currentPage = 1;
    lastViewKey = viewKey;
  }
  $: if (initialized) { viewKey; currentPage; saveFilters(); }
  $: pagedItems = shownItems.slice((currentPage - 1) * ITEMS_PAGE_SIZE, currentPage * ITEMS_PAGE_SIZE);

  function load() {
    const text = query.trim();
    if (text) itemsStore.searchItems(text, SEARCH_LIMIT);
    else itemsStore.loadItems(0, LIST_LIMIT);
  }

  function onSearch() {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(load, SEARCH_DEBOUNCE_MS);
  }

  function saveFilters() {
    try {
      sessionStorage.setItem(FILTER_STORAGE_KEY, JSON.stringify({ query, filters, sortField, sortDir, currentPage }));
    } catch {}
  }

  function restoreFilters() {
    try {
      const saved = JSON.parse(sessionStorage.getItem(FILTER_STORAGE_KEY) ?? 'null');
      if (!saved) return;
      query = saved.query ?? query;
      filters = { ...filters, ...saved.filters };
      sortField = saved.sortField ?? sortField;
      sortDir = saved.sortDir ?? sortDir;
      currentPage = saved.currentPage ?? currentPage;
    } catch {}
  }

  function resumeScrape() {
    try {
      const saved = JSON.parse(localStorage.getItem(SCRAPE_STORAGE_KEY) ?? 'null');
      if (!saved) return;
      const elapsed = Date.now() - saved.startedAt;
      if (elapsed >= SCRAPE_POLL_MAX_ATTEMPTS * SCRAPE_POLL_INTERVAL_MS) {
        localStorage.removeItem(SCRAPE_STORAGE_KEY);
        return;
      }
      scrapeQueued = saved.queued;
      poller.start(Math.floor(elapsed / SCRAPE_POLL_INTERVAL_MS));
    } catch {
      localStorage.removeItem(SCRAPE_STORAGE_KEY);
    }
  }

  function closeProgress() {
    progressSource?.close();
    progressSource = null;
    scrapeDone = 0;
    try {
      localStorage.removeItem(SCRAPE_STORAGE_KEY);
    } catch {}
  }

  function followProgress() {
    const token = localStorage.getItem('token') ?? '';
    const baseUrl = import.meta.env.VITE_API_URL || '/api/v1';
    progressSource = new EventSource(`${baseUrl}/items/scrape-progress?token=${token}`);
    progressSource.onmessage = async (event) => {
      try {
        const { total, done } = JSON.parse(event.data);
        scrapeQueued = total;
        scrapeDone = done;
        if (total > 0 && done >= total) {
          await itemsStore.loadItems(0, LIST_LIMIT);
          poller.stop();
        }
      } catch {}
    };
    progressSource.onerror = () => {
      progressSource?.close();
      progressSource = null;
    };
  }

  async function toggleScrapeAll() {
    if ($scraping) {
      poller.stop();
      return;
    }
    try {
      scrapeQueued = (await itemsApi.scrapeAll()).data.queued;
      if (scrapeQueued === 0) return;
      poller.start();
      localStorage.setItem(SCRAPE_STORAGE_KEY, JSON.stringify({ startedAt: Date.now(), queued: scrapeQueued }));
      followProgress();
    } catch (e) {
      scrapeError = apiErrorMessage(e, 'Не вдалось запустити оновлення цін');
    }
  }

  async function scrapeSelected() {
    if (selectedIds.size === 0 || $scraping) return;
    try {
      scrapeQueued = (await itemsApi.scrapeBulk([...selectedIds])).data.queued;
      if (scrapeQueued === 0) return;
      poller.start();
      selectedIds = new Set();
    } catch (e) {
      scrapeError = apiErrorMessage(e, 'Не вдалось запустити оновлення');
    }
  }

  onMount(() => {
    restoreFilters();
    load();
    requestAnimationFrame(() => (initialized = true));
    resumeScrape();
  });
  onDestroy(poller.stop);
</script>

<svelte:head>
  <title>Товари - PricePulse</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8">
  <div class="flex justify-between items-center mb-6">
    <h1 class="text-2xl font-bold text-slate-100">Товари <span class="text-base font-normal text-slate-500 ml-2">{shownItems.length}</span></h1>
    <div class="flex items-center gap-2">
      <button
        on:click={() => downloadCsv(itemsCsv(shownItems), 'items')}
        disabled={shownItems.length === 0}
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 disabled:opacity-40 transition-colors"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        CSV
      </button>
      <button
        on:click={toggleScrapeAll}
        aria-label={$scraping ? 'Зупинити оновлення цін' : 'Оновити всі ціни'}
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium transition-colors
          {$scraping ? 'bg-slate-700 text-violet-300 border border-slate-600' : 'bg-violet-600 hover:bg-violet-700 text-white'}"
      >
        <svg class="w-4 h-4 {$scraping ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
        </svg>
        {$scraping ? `Оновлення ${scrapeDone}/${scrapeQueued}...` : 'Оновити всі ціни'}
      </button>
    </div>
  </div>

  {#if scrapeError}
    <p class="text-sm text-red-400 mb-4">{scrapeError}</p>
  {/if}

  {#if selectedIds.size > 0}
    <div class="flex items-center gap-3 mb-4 px-3 py-2 bg-violet-900/20 border border-violet-500/30 rounded-lg">
      <span class="text-sm text-violet-300">Обрано: {selectedIds.size}</span>
      <button
        on:click={scrapeSelected}
        disabled={$scraping}
        class="inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium bg-violet-600 hover:bg-violet-700 text-white disabled:opacity-50 transition-colors"
      >
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
        </svg>
        Оновити ціни обраних
      </button>
      <button on:click={() => (selectedIds = new Set())} class="text-xs text-slate-400 hover:text-slate-200 transition-colors">Зняти вибір</button>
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
    <ItemsTable items={pagedItems} bind:selectedIds bind:sortField bind:sortDir />
    <Pagination bind:page={currentPage} total={shownItems.length} pageSize={ITEMS_PAGE_SIZE} />
  {/if}
</div>
