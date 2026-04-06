<script lang="ts">
  import { itemsStore } from '$lib/stores/items';
  import { itemsApi } from '$lib/api/items';
  import { onMount, onDestroy } from 'svelte';
  import Input from '$lib/components/ui/Input.svelte';

  let searchQuery = '';
  let searchTimeout: ReturnType<typeof setTimeout>;

  let scraping = false;
  let scrapeCount = 0;
  let scrapeInterval: ReturnType<typeof setInterval> | null = null;
  let scrapeQueued = 0;
  const SCRAPE_POLL_MAX = 60;
  const SCRAPE_POLL_MS = 5000;
  const SCRAPE_STORAGE_KEY = 'scrapeAllState';

  type SortField = 'name' | 'article' | 'brand' | 'rrp_price';
  type SortDir = 'asc' | 'desc';
  type FilterAvail = 'all' | 'available' | 'unavailable';

  let sortField: SortField = 'name';
  let sortDir: SortDir = 'asc';
  let filterAvail: FilterAvail = 'all';
  let filterBrand = '';

  $: brands = [...new Set($itemsStore.items.map(i => i.brand).filter(Boolean) as string[])].sort();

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

  function toggleSort(field: SortField) {
    if (sortField === field) {
      sortDir = sortDir === 'asc' ? 'desc' : 'asc';
    } else {
      sortField = field;
      sortDir = 'asc';
    }
  }

  onMount(() => {
    itemsStore.loadItems(0, 500);
    const saved = localStorage.getItem(SCRAPE_STORAGE_KEY);
    if (saved) {
      try {
        const { startedAt, queued } = JSON.parse(saved);
        const elapsed = Date.now() - startedAt;
        const maxMs = SCRAPE_POLL_MAX * SCRAPE_POLL_MS;
        if (elapsed < maxMs) {
          scrapeQueued = queued;
          scraping = true;
          scrapeCount = Math.floor(elapsed / SCRAPE_POLL_MS);
          scrapeInterval = setInterval(async () => {
            scrapeCount++;
            await itemsStore.loadItems(0, 500);
            if (scrapeCount >= SCRAPE_POLL_MAX) stopScrape();
          }, SCRAPE_POLL_MS);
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
    }, 300);
  }

  function stopScrape() {
    if (scrapeInterval) { clearInterval(scrapeInterval); scrapeInterval = null; }
    scraping = false;
    scrapeCount = 0;
    localStorage.removeItem(SCRAPE_STORAGE_KEY);
  }

  async function handleScrapeAll() {
    if (scraping) { stopScrape(); return; }
    try {
      const res = await itemsApi.scrapeAll();
      scrapeQueued = res.data.queued;
      if (scrapeQueued === 0) return;
      scraping = true;
      scrapeCount = 0;
      localStorage.setItem(SCRAPE_STORAGE_KEY, JSON.stringify({ startedAt: Date.now(), queued: scrapeQueued }));
      scrapeInterval = setInterval(async () => {
        scrapeCount++;
        await itemsStore.loadItems(0, 500);
        if (scrapeCount >= SCRAPE_POLL_MAX) stopScrape();
      }, SCRAPE_POLL_MS);
    } catch {}
  }
</script>

<svelte:head>
  <title>Items - Scraping Shops</title>
</svelte:head>

<div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <div class="flex justify-between items-center mb-6">
    <h1 class="text-2xl font-bold text-gray-900">Items <span class="text-base font-normal text-gray-400 ml-2">{displayItems.length}</span></h1>
    <button
      on:click={handleScrapeAll}
      class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-sm font-medium
        {scraping ? 'bg-blue-50 text-blue-600 border border-blue-200' : 'bg-indigo-600 hover:bg-indigo-700 text-white'}
        transition-colors"
    >
      <svg class="w-4 h-4 {scraping ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
      </svg>
      {#if scraping}
        Оновлення {scrapeQueued} цін...
      {:else}
        Оновити всі ціни
      {/if}
    </button>
  </div>

  <div class="flex flex-wrap gap-3 mb-4">
    <div class="flex-1 min-w-48">
      <Input
        type="text"
        bind:value={searchQuery}
        placeholder="Search by name or article..."
        on:input={handleSearch}
      />
    </div>
    <select
      bind:value={filterBrand}
      class="px-3 py-2 rounded-md border border-gray-200 text-sm text-gray-700 bg-white focus:outline-none focus:ring-1 focus:ring-indigo-400"
    >
      <option value="">All brands</option>
      {#each brands as brand}
        <option value={brand}>{brand}</option>
      {/each}
    </select>
    <select
      bind:value={filterAvail}
      class="px-3 py-2 rounded-md border border-gray-200 text-sm text-gray-700 bg-white focus:outline-none focus:ring-1 focus:ring-indigo-400"
    >
      <option value="all">All statuses</option>
      <option value="available">In stock</option>
      <option value="unavailable">Out of stock</option>
    </select>
  </div>

  {#if $itemsStore.loading}
    <p class="text-center text-gray-500 py-16">Loading...</p>
  {:else if $itemsStore.error}
    <p class="text-center text-red-500 py-16">{$itemsStore.error}</p>
  {:else if displayItems.length === 0}
    <p class="text-center text-gray-400 py-16">No items found</p>
  {:else}
    <div class="bg-white rounded-lg border border-gray-200 overflow-hidden">
      <table class="min-w-full divide-y divide-gray-100">
        <thead class="bg-gray-50">
          <tr>
            <th
              class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-36 cursor-pointer hover:text-gray-700 select-none"
              on:click={() => toggleSort('article')}
            >
              Article {sortField === 'article' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
            </th>
            <th
              class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer hover:text-gray-700 select-none"
              on:click={() => toggleSort('name')}
            >
              Name {sortField === 'name' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
            </th>
            <th
              class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-28 cursor-pointer hover:text-gray-700 select-none"
              on:click={() => toggleSort('brand')}
            >
              Brand {sortField === 'brand' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
            </th>
            <th class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-28">Type</th>
            <th class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-24">EAN</th>
            <th
              class="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider w-32 cursor-pointer hover:text-gray-700 select-none"
              on:click={() => toggleSort('rrp_price')}
            >
              RRP {sortField === 'rrp_price' ? (sortDir === 'asc' ? '↑' : '↓') : ''}
            </th>
            <th class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-36">Status</th>
            <th class="px-4 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider w-20">Links</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          {#each displayItems as item, index (item.id)}
            {@const sheetAvail = (item.status ?? '').toLowerCase()}
            {@const available = sheetAvail.includes('наявн') || sheetAvail.includes('в наявн')}
            <tr
              class="hover:bg-gray-50 transition-colors cursor-pointer
                {index === 0 ? 'ring-2 ring-inset ring-green-400' : ''}
                {available ? 'border-l-2 border-green-400' : item.status ? 'border-l-2 border-red-200' : 'border-l-2 border-transparent'}"
              on:click={() => window.location.href = `/items/${item.id}`}
            >
              <td class="px-4 py-3 font-mono text-xs text-gray-500">{item.article ?? '—'}</td>
              <td class="px-4 py-3 text-sm font-medium text-gray-900">{item.name}</td>
              <td class="px-4 py-3 text-sm text-gray-500">{item.brand ?? '—'}</td>
              <td class="px-4 py-3 text-xs text-gray-400">{item.device_type ?? '—'}</td>
              <td class="px-4 py-3 font-mono text-xs text-gray-400">{item.ean ?? '—'}</td>
              <td class="px-4 py-3 text-right text-sm font-semibold text-gray-800">
                {#if item.rrp_price}
                  {item.rrp_price.toLocaleString('uk-UA')} ₴
                {:else}
                  <span class="text-gray-300">—</span>
                {/if}
              </td>
              <td class="px-4 py-3 text-sm">
                {#if !item.status}
                  <span class="text-gray-300 text-xs">—</span>
                {:else if available}
                  <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-800">
                    {item.status}
                  </span>
                {:else}
                  <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-50 text-red-600">
                    {item.status}
                  </span>
                {/if}
              </td>
              <td class="px-4 py-3 text-center">
                {#if item.partner_link_count > 0}
                  <span class="inline-flex items-center justify-center w-6 h-6 rounded-full text-xs font-semibold bg-blue-100 text-blue-700">
                    {item.partner_link_count}
                  </span>
                {:else}
                  <span class="text-gray-200 text-xs">—</span>
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</div>
