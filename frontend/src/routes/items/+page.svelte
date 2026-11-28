<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { goto } from '$app/navigation';
  import { itemsStore } from '$lib/stores/items';
  import { itemsApi } from '$lib/api/items';
  import { onMount, onDestroy } from 'svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import { SCRAPE_POLL_MAX_ATTEMPTS, SCRAPE_POLL_INTERVAL_MS, ITEMS_PAGE_SIZE, SEARCH_DEBOUNCE_MS } from '$lib/config';

  let searchQuery = '';
  let searchTimeout: ReturnType<typeof setTimeout>;

  let scraping = false;
  let scrapeCount = 0;
  let scrapeError = '';
  let scrapeInterval: ReturnType<typeof setInterval> | null = null;
  let scrapeQueued = 0;
  let scrapeDone = 0;
  let eventSource: EventSource | null = null;
  const SCRAPE_STORAGE_KEY = 'scrapeAllState';
  const FILTER_STORAGE_KEY = 'itemsFilterState';

  let selectedIds = new Set<number>();

  function toggleSelect(id: number, e: Event) {
    e.stopPropagation();
    if (selectedIds.has(id)) {
      selectedIds.delete(id);
    } else {
      selectedIds.add(id);
    }
    selectedIds = new Set(selectedIds);
  }

  function toggleSelectAll() {
    if (selectedIds.size === pagedItems.length) {
      selectedIds = new Set();
    } else {
      selectedIds = new Set(pagedItems.map(i => i.id));
    }
  }

  async function handleBulkScrape() {
    if (selectedIds.size === 0 || scraping) return;
    try {
      const res = await itemsApi.scrapeBulk([...selectedIds]);
      scrapeQueued = res.data.queued;
      if (scrapeQueued === 0) return;
      scraping = true;
      scrapeCount = 0;
      scrapeInterval = setInterval(async () => {
        scrapeCount++;
        await itemsStore.loadItems(0, 500);
        if (scrapeCount >= SCRAPE_POLL_MAX_ATTEMPTS) stopScrape();
      }, SCRAPE_POLL_INTERVAL_MS);
      selectedIds = new Set();
    } catch (e) {
      scrapeError = apiErrorMessage(e, 'Не вдалось запустити оновлення');
    }
  }

  type SortField = 'name' | 'article' | 'brand' | 'rrp_price';
  type SortDir = 'asc' | 'desc';
  type FilterAvail = 'all' | 'available' | 'unavailable';

  let sortField: SortField = 'name';
  let sortDir: SortDir = 'asc';
  let filterAvail: FilterAvail = 'all';
  let filterBrand = '';
  let filterDeviceType = '';

  let currentPage = 1;

  const COL_DEFAULTS = { article: 132, name: 300, brand: 108, type: 104, ean: 92, rrp: 120, status: 136, links: 72 };
  let colWidths = { ...COL_DEFAULTS };
  let resizing: { col: keyof typeof colWidths; startX: number; startW: number } | null = null;

  function onResizeMove(e: MouseEvent) {
    if (!resizing) return;
    const delta = e.clientX - resizing.startX;
    colWidths[resizing.col] = Math.max(50, resizing.startW + delta);
    colWidths = { ...colWidths };
  }

  function onResizeEnd() {
    resizing = null;
  }

  function resizeHandle(node: HTMLElement, col: keyof typeof colWidths) {
    function onmousedown(e: MouseEvent) {
      const th = node.closest('th') as HTMLElement;
      resizing = { col, startX: e.clientX, startW: th.offsetWidth };
      e.preventDefault();
      e.stopPropagation();
    }
    node.addEventListener('mousedown', onmousedown);
    return { destroy() { node.removeEventListener('mousedown', onmousedown); } };
  }

  $: brands = [...new Set($itemsStore.items.map(i => i.brand).filter(Boolean) as string[])].sort();
  $: deviceTypes = [...new Set($itemsStore.items.map(i => i.device_type).filter(Boolean) as string[])].sort();

  $: displayItems = (() => {
    let items = [...$itemsStore.items];
    if (filterAvail === 'available') {
      items = items.filter(i => {
        const s = (i.status ?? '').toLowerCase();
        return s.includes('наявн') || i.any_available === true;
      });
    } else if (filterAvail === 'unavailable') {
      items = items.filter(i => {
        const s = (i.status ?? '').toLowerCase();
        return !s.includes('наявн') && i.any_available !== true;
      });
    }
    if (filterBrand) items = items.filter(i => i.brand === filterBrand);
    if (filterDeviceType) items = items.filter(i => i.device_type === filterDeviceType);
    items.sort((a, b) => {
      let av: string | number | null = a[sortField];
      let bv: string | number | null = b[sortField];
      if (av === null || av === undefined) av = sortField === 'rrp_price' ? -Infinity : '';
      if (bv === null || bv === undefined) bv = sortField === 'rrp_price' ? -Infinity : '';
      if (typeof av === 'string' && typeof bv === 'string') {
        return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
      }
      return sortDir === 'asc' ? (av as number) - (bv as number) : (bv as number) - (av as number);
    });
    return items;
  })();

  let initialized = false;

  $: if (initialized) { filterBrand; filterAvail; filterDeviceType; sortField; sortDir; searchQuery; currentPage = 1; }
  $: if (initialized && typeof sessionStorage !== 'undefined') { searchQuery; sortField; sortDir; filterAvail; filterBrand; filterDeviceType; currentPage; saveFilters(); }
  $: pagedItems = displayItems.slice((currentPage - 1) * ITEMS_PAGE_SIZE, currentPage * ITEMS_PAGE_SIZE);
  $: totalPages = Math.ceil(displayItems.length / ITEMS_PAGE_SIZE);

  function toggleSort(field: SortField) {
    if (sortField === field) {
      sortDir = sortDir === 'asc' ? 'desc' : 'asc';
    } else {
      sortField = field;
      sortDir = 'asc';
    }
  }

  function saveFilters() {
    sessionStorage.setItem(FILTER_STORAGE_KEY, JSON.stringify({
      searchQuery, sortField, sortDir, filterAvail, filterBrand, filterDeviceType, currentPage
    }));
  }

  function restoreFilters() {
    try {
      const raw = sessionStorage.getItem(FILTER_STORAGE_KEY);
      if (!raw) return;
      const f = JSON.parse(raw);
      if (f.searchQuery) searchQuery = f.searchQuery;
      if (f.sortField) sortField = f.sortField;
      if (f.sortDir) sortDir = f.sortDir;
      if (f.filterAvail) filterAvail = f.filterAvail;
      if (f.filterBrand) filterBrand = f.filterBrand;
      if (f.filterDeviceType) filterDeviceType = f.filterDeviceType;
      if (f.currentPage) currentPage = f.currentPage;
    } catch {}
  }

  onMount(() => {
    restoreFilters();
    if (searchQuery.trim().length >= 1) {
      itemsStore.searchItems(searchQuery.trim(), 200);
    } else {
      itemsStore.loadItems(0, 500);
    }
    requestAnimationFrame(() => initialized = true);
    const saved = localStorage.getItem(SCRAPE_STORAGE_KEY);
    if (saved) {
      try {
        const { startedAt, queued } = JSON.parse(saved);
        const elapsed = Date.now() - startedAt;
        const maxMs = SCRAPE_POLL_MAX_ATTEMPTS * SCRAPE_POLL_INTERVAL_MS;
        if (elapsed < maxMs) {
          scrapeQueued = queued;
          scraping = true;
          scrapeCount = Math.floor(elapsed / SCRAPE_POLL_INTERVAL_MS);
          scrapeInterval = setInterval(async () => {
            scrapeCount++;
            await itemsStore.loadItems(0, 500);
            if (scrapeCount >= SCRAPE_POLL_MAX_ATTEMPTS) stopScrape();
          }, SCRAPE_POLL_INTERVAL_MS);
        } else {
          localStorage.removeItem(SCRAPE_STORAGE_KEY);
        }
      } catch {
        localStorage.removeItem(SCRAPE_STORAGE_KEY);
      }
    }
  });

  onDestroy(() => stopScrape());

  function handleSearch() {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => {
      if (searchQuery.trim().length >= 1) {
        itemsStore.searchItems(searchQuery.trim(), 200);
      } else {
        itemsStore.loadItems(0, 500);
      }
    }, SEARCH_DEBOUNCE_MS);
  }

  function stopScrape() {
    if (scrapeInterval) { clearInterval(scrapeInterval); scrapeInterval = null; }
    if (eventSource) { eventSource.close(); eventSource = null; }
    scraping = false;
    scrapeCount = 0;
    scrapeDone = 0;
    localStorage.removeItem(SCRAPE_STORAGE_KEY);
  }

  function startScrapeSSE() {
    const token = typeof localStorage !== 'undefined' ? localStorage.getItem('token') : null;
    const baseUrl = import.meta.env.VITE_API_URL || '/api/v1';
    eventSource = new EventSource(`${baseUrl}/items/scrape-progress?token=${token || ''}`);
    eventSource.onmessage = async (e) => {
      try {
        const { total, done } = JSON.parse(e.data);
        scrapeQueued = total;
        scrapeDone = done;
        if (total > 0 && done >= total) {
          await itemsStore.loadItems(0, 500);
          stopScrape();
        }
      } catch {}
    };
    eventSource.onerror = () => {
      if (eventSource) { eventSource.close(); eventSource = null; }
    };
  }

  async function handleScrapeAll() {
    if (scraping) { stopScrape(); return; }
    try {
      const res = await itemsApi.scrapeAll();
      scrapeQueued = res.data.queued;
      if (scrapeQueued === 0) return;
      scraping = true;
      scrapeCount = 0;
      scrapeDone = 0;
      localStorage.setItem(SCRAPE_STORAGE_KEY, JSON.stringify({ startedAt: Date.now(), queued: scrapeQueued }));
      startScrapeSSE();
      scrapeInterval = setInterval(async () => {
        scrapeCount++;
        await itemsStore.loadItems(0, 500);
        if (scrapeCount >= SCRAPE_POLL_MAX_ATTEMPTS) stopScrape();
      }, SCRAPE_POLL_INTERVAL_MS);
    } catch (e) {
      scrapeError = apiErrorMessage(e, 'Не вдалось запустити оновлення цін');
    }
  }

  function exportCsv() {
    const header = ['Артикул', 'Назва', 'Бренд', 'Тип', 'EAN', 'РРЦ', 'Статус', 'Посилань'];
    const rows = displayItems.map(i => [
      i.article ?? '',
      i.name,
      i.brand ?? '',
      i.device_type ?? '',
      i.ean ?? '',
      i.rrp_price ?? '',
      i.status ?? '',
      i.partner_link_count,
    ]);
    const csv = [header, ...rows].map(r => r.map(c => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n');
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `items_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }
</script>

<svelte:window on:mousemove={onResizeMove} on:mouseup={onResizeEnd} />

<svelte:head>
  <title>Товари - PricePulse</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8">
  <div class="flex justify-between items-center mb-6">
    <h1 class="text-2xl font-bold text-slate-100">Товари <span class="text-base font-normal text-slate-500 ml-2">{displayItems.length}</span></h1>
    <div class="flex items-center gap-2">
      <button
        on:click={exportCsv}
        disabled={displayItems.length === 0}
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 disabled:opacity-40 transition-colors"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
        </svg>
        CSV
      </button>
      <button
        on:click={handleScrapeAll}
        aria-label={scraping ? 'Зупинити оновлення цін' : 'Оновити всі ціни'}
        class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium
          {scraping ? 'bg-slate-700 text-violet-300 border border-slate-600' : 'bg-violet-600 hover:bg-violet-700 text-white'}
          transition-colors"
      >
        <svg class="w-4 h-4 {scraping ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
        </svg>
        {#if scraping}
          Оновлення {scrapeDone}/{scrapeQueued}...
        {:else}
          Оновити всі ціни
        {/if}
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
        on:click={handleBulkScrape}
        disabled={scraping}
        class="inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-medium bg-violet-600 hover:bg-violet-700 text-white disabled:opacity-50 transition-colors"
      >
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
        </svg>
        Оновити ціни обраних
      </button>
      <button
        on:click={() => selectedIds = new Set()}
        class="text-xs text-slate-400 hover:text-slate-200 transition-colors"
      >Зняти вибір</button>
    </div>
  {/if}

  <div class="flex flex-wrap gap-3 mb-4">
    <div class="flex-1 min-w-48">
      <Input
        type="text"
        bind:value={searchQuery}
        placeholder="Пошук за назвою або артикулом..."
        on:input={handleSearch}
      />
    </div>
    <select
      bind:value={filterBrand}
      class="min-w-[140px] px-3 py-2 rounded-md border border-slate-700 text-sm text-slate-300 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
    >
      <option value="">Всі бренди</option>
      {#each brands as brand (brand)}
        <option value={brand}>{brand}</option>
      {/each}
    </select>
    <select
      bind:value={filterDeviceType}
      class="min-w-[120px] px-3 py-2 rounded-md border border-slate-700 text-sm text-slate-300 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
    >
      <option value="">Всі типи</option>
      {#each deviceTypes as dt (dt)}
        <option value={dt}>{dt}</option>
      {/each}
    </select>
    <select
      bind:value={filterAvail}
      class="min-w-[160px] px-3 py-2 rounded-md border border-slate-700 text-sm text-slate-300 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
    >
      <option value="all">Всі статуси</option>
      <option value="available">В наявності</option>
      <option value="unavailable">Немає в наявності</option>
    </select>
  </div>

  {#if $itemsStore.loading}
    <div class="min-h-[60vh] flex items-center justify-center">
      <p class="text-center text-slate-400">Завантаження...</p>
    </div>
  {:else if $itemsStore.error}
    <div class="min-h-[60vh] flex items-center justify-center">
      <p class="text-center text-red-400">{$itemsStore.error}</p>
    </div>
  {:else if displayItems.length === 0}
    <div class="min-h-[60vh] flex items-center justify-center">
      <p class="text-center text-slate-500">Товарів не знайдено</p>
    </div>
  {:else}
    <div class="bg-slate-900 rounded-lg border border-slate-700 overflow-x-auto">
      <table
        class="w-full divide-y divide-slate-800"
        style="table-layout: fixed;"
      >
        <colgroup>
          <col style="width: 36px" />
          <col style="width: {colWidths.article}px" />
          <col style="width: {colWidths.name}px; min-width: 120px" />
          <col style="width: {colWidths.brand}px" />
          <col class="hidden md:table-column" style="width: {colWidths.type}px" />
          <col class="hidden lg:table-column" style="width: {colWidths.ean}px" />
          <col style="width: {colWidths.rrp}px" />
          <col style="width: {colWidths.status}px" />
          <col style="width: {colWidths.links}px" />
        </colgroup>
        <thead class="bg-slate-800">
          <tr>
            <th class="px-2 py-1.5 text-center">
              <input
                type="checkbox"
                checked={pagedItems.length > 0 && selectedIds.size === pagedItems.length}
                on:change={toggleSelectAll}
                on:click|stopPropagation
                class="w-3.5 h-3.5 rounded border-slate-600 bg-slate-800 text-violet-500 focus:ring-violet-500 focus:ring-offset-0 cursor-pointer"
              />
            </th>
            <th
              class="px-2 py-1.5 text-left text-xs font-medium text-slate-400 uppercase tracking-wider cursor-pointer hover:text-slate-200 select-none relative group"
              on:click={() => toggleSort('article')}
            >
              Article {sortField === 'article' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
              <span use:resizeHandle={'article'} class="absolute right-0 top-0 bottom-0 w-1 cursor-col-resize group-hover:bg-slate-600"></span>
            </th>
            <th
              class="px-2 py-1.5 text-left text-xs font-medium text-slate-400 uppercase tracking-wider cursor-pointer hover:text-slate-200 select-none relative group overflow-hidden text-ellipsis whitespace-nowrap"
              on:click={() => toggleSort('name')}
            >
              Назва {sortField === 'name' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
              <span use:resizeHandle={'name'} class="absolute right-0 top-0 bottom-0 w-1 cursor-col-resize group-hover:bg-slate-600"></span>
            </th>
            <th
              class="px-2 py-1.5 text-left text-xs font-medium text-slate-400 uppercase tracking-wider cursor-pointer hover:text-slate-200 select-none relative group overflow-hidden whitespace-nowrap"
              on:click={() => toggleSort('brand')}
            >
              Бренд {sortField === 'brand' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
              <span use:resizeHandle={'brand'} class="absolute right-0 top-0 bottom-0 w-1 cursor-col-resize group-hover:bg-slate-600"></span>
            </th>
            <th class="hidden md:table-cell px-2 py-1.5 text-left text-xs font-medium text-slate-400 uppercase tracking-wider relative group overflow-hidden whitespace-nowrap">
              Тип
              <span use:resizeHandle={'type'} class="absolute right-0 top-0 bottom-0 w-1 cursor-col-resize group-hover:bg-slate-600"></span>
            </th>
            <th class="hidden lg:table-cell px-2 py-1.5 text-left text-xs font-medium text-slate-400 uppercase tracking-wider relative group overflow-hidden whitespace-nowrap">
              EAN
              <span use:resizeHandle={'ean'} class="absolute right-0 top-0 bottom-0 w-1 cursor-col-resize group-hover:bg-slate-600"></span>
            </th>
            <th
              class="px-2 py-1.5 text-right text-xs font-medium text-slate-400 uppercase tracking-wider cursor-pointer hover:text-slate-200 select-none relative group overflow-hidden whitespace-nowrap"
              on:click={() => toggleSort('rrp_price')}
            >
              RRP {sortField === 'rrp_price' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
              <span use:resizeHandle={'rrp'} class="absolute right-0 top-0 bottom-0 w-1 cursor-col-resize group-hover:bg-slate-600"></span>
            </th>
            <th class="px-2 py-1.5 text-left text-xs font-medium text-slate-400 uppercase tracking-wider relative group overflow-hidden whitespace-nowrap">
              Статус
              <span use:resizeHandle={'status'} class="absolute right-0 top-0 bottom-0 w-1 cursor-col-resize group-hover:bg-slate-600"></span>
            </th>
            <th class="px-2 py-1.5 text-center text-xs font-medium text-slate-400 uppercase tracking-wider overflow-hidden whitespace-nowrap">Посилання</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-800">
          {#each pagedItems as item (item.id)}
            {@const sheetAvail = (item.status ?? '').toLowerCase()}
            {@const available = sheetAvail.includes('наявн') || sheetAvail.includes('в наявн')}
            <tr
              class="hover:bg-slate-800 transition-colors cursor-pointer
                {available ? 'border-l-2 border-green-400' : item.status ? 'border-l-2 border-red-400' : 'border-l-2 border-transparent'}"
              on:click={() => goto(`/items/${item.id}`)}
            >
              <td class="px-2 py-1 text-center" on:click|stopPropagation>
                <input
                  type="checkbox"
                  checked={selectedIds.has(item.id)}
                  on:change={(e) => toggleSelect(item.id, e)}
                  class="w-3.5 h-3.5 rounded border-slate-600 bg-slate-800 text-violet-500 focus:ring-violet-500 focus:ring-offset-0 cursor-pointer"
                />
              </td>
              <td class="px-2 py-1 font-mono text-xs text-slate-400 overflow-hidden text-ellipsis whitespace-nowrap">{item.article ?? '—'}</td>
              <td class="px-2 py-1 text-xs font-medium text-slate-100 overflow-hidden text-ellipsis whitespace-nowrap">{item.name}</td>
              <td class="px-2 py-1 text-xs text-slate-400 overflow-hidden text-ellipsis whitespace-nowrap">{item.brand ?? '—'}</td>
              <td class="hidden md:table-cell px-2 py-1 text-xs text-slate-500 overflow-hidden text-ellipsis whitespace-nowrap">{item.device_type ?? '—'}</td>
              <td class="hidden lg:table-cell px-2 py-1 font-mono text-xs text-slate-500 overflow-hidden text-ellipsis whitespace-nowrap">{item.ean ?? '—'}</td>
              <td class="px-2 py-1 text-right text-xs font-semibold text-slate-200 overflow-hidden whitespace-nowrap">
                {#if item.rrp_price}
                  {item.rrp_price.toLocaleString('uk-UA')} ₴
                {:else}
                  <span class="text-slate-600">—</span>
                {/if}
              </td>
              <td class="px-2 py-1 text-xs overflow-hidden">
                {#if !item.status}
                  <span class="text-slate-600 text-xs">—</span>
                {:else if available}
                  <span class="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-emerald-900/60 text-emerald-300 whitespace-nowrap">
                    {item.status}
                  </span>
                {:else}
                  <span class="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-red-900/40 text-red-400 whitespace-nowrap">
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

    {#if totalPages > 1}
      <div class="flex items-center justify-between mt-4 px-1">
        <span class="text-xs text-slate-500">
          {(currentPage - 1) * ITEMS_PAGE_SIZE + 1}–{Math.min(currentPage * ITEMS_PAGE_SIZE, displayItems.length)} з {displayItems.length}
        </span>
        <div class="flex items-center gap-1">
          <button
            on:click={() => currentPage = 1}
            disabled={currentPage === 1}
            class="px-2 py-1 rounded text-xs text-slate-400 hover:bg-slate-700 disabled:opacity-30 disabled:cursor-default transition-colors"
          >«</button>
          <button
            on:click={() => currentPage--}
            disabled={currentPage === 1}
            class="px-2 py-1 rounded text-xs text-slate-400 hover:bg-slate-700 disabled:opacity-30 disabled:cursor-default transition-colors"
          >‹</button>
          {#each Array.from({length: totalPages}, (_, i) => i + 1).filter(p => Math.abs(p - currentPage) <= 2) as p (p)}
            <button
              on:click={() => currentPage = p}
              class="px-2.5 py-1 rounded text-xs font-medium transition-colors
                {p === currentPage ? 'bg-violet-600 text-white' : 'text-slate-400 hover:bg-slate-700'}"
            >{p}</button>
          {/each}
          <button
            on:click={() => currentPage++}
            disabled={currentPage === totalPages}
            class="px-2 py-1 rounded text-xs text-slate-400 hover:bg-slate-700 disabled:opacity-30 disabled:cursor-default transition-colors"
          >›</button>
          <button
            on:click={() => currentPage = totalPages}
            disabled={currentPage === totalPages}
            class="px-2 py-1 rounded text-xs text-slate-400 hover:bg-slate-700 disabled:opacity-30 disabled:cursor-default transition-colors"
          >»</button>
        </div>
      </div>
    {/if}
  {/if}
</div>
