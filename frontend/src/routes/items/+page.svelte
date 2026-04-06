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

  onMount(() => {
    itemsStore.loadItems(0, 500);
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
  }

  async function handleScrapeAll() {
    if (scraping) { stopScrape(); return; }
    try {
      const res = await itemsApi.scrapeAll();
      scrapeQueued = res.data.queued;
      if (scrapeQueued === 0) return;
      scraping = true;
      scrapeCount = 0;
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
    <h1 class="text-2xl font-bold text-gray-900">Items <span class="text-base font-normal text-gray-400 ml-2">{$itemsStore.items.length}</span></h1>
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

  <div class="mb-4">
    <Input
      type="text"
      bind:value={searchQuery}
      placeholder="Search by name or article..."
      on:input={handleSearch}
    />
  </div>

  {#if $itemsStore.loading}
    <p class="text-center text-gray-500 py-16">Loading...</p>
  {:else if $itemsStore.error}
    <p class="text-center text-red-500 py-16">{$itemsStore.error}</p>
  {:else if $itemsStore.items.length === 0}
    <p class="text-center text-gray-400 py-16">No items found</p>
  {:else}
    <div class="bg-white rounded-lg border border-gray-200 overflow-hidden">
      <table class="min-w-full divide-y divide-gray-100">
        <thead class="bg-gray-50">
          <tr>
            <th class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-36">Article</th>
            <th class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Name</th>
            <th class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-28">Brand</th>
            <th class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-24">EAN</th>
            <th class="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider w-32">RRP</th>
            <th class="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider w-36">Status</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          {#each $itemsStore.items as item (item.id)}
            {@const sheetAvail = item.status?.toLowerCase() ?? ''}
            {@const available = sheetAvail.includes('наявн') || sheetAvail.includes('в наявн')}
            {@const noData = !item.status}
            <tr
              class="hover:bg-gray-50 transition-colors cursor-pointer {available ? 'border-l-2 border-green-400' : noData ? 'border-l-2 border-transparent' : 'border-l-2 border-red-200'}"
              on:click={() => window.location.href = `/items/${item.id}`}
            >
              <td class="px-4 py-3 font-mono text-xs text-gray-500">{item.article ?? '—'}</td>
              <td class="px-4 py-3 text-sm font-medium text-gray-900">{item.name}</td>
              <td class="px-4 py-3 text-sm text-gray-500">{item.brand ?? '—'}</td>
              <td class="px-4 py-3 font-mono text-xs text-gray-400">{item.ean ?? '—'}</td>
              <td class="px-4 py-3 text-right text-sm font-semibold text-gray-800">
                {#if item.rrp_price}
                  {item.rrp_price.toLocaleString('uk-UA')} ₴
                {:else}
                  <span class="text-gray-300">—</span>
                {/if}
              </td>
              <td class="px-4 py-3 text-sm">
                {#if noData}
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
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</div>
