<script lang="ts">
  import { partnersStore } from '$lib/stores/partners';
  import { partnersApi } from '$lib/api/partners';
  import { page } from '$app/stores';
  import { onMount, onDestroy } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';

  $: slug = $page.params.slug;

  let polling = false;
  let pollInterval: ReturnType<typeof setInterval> | null = null;
  let pollCount = 0;
  const POLL_MAX = 30;
  const POLL_MS = 3000;

  let editing = false;
  let editName = '';
  let editWebSite = '';
  let editActive = true;
  let saving = false;
  let editError = '';

  onMount(() => {
    partnersStore.loadPartner(slug);
  });

  onDestroy(() => stopPolling());

  $: if (slug) {
    partnersStore.loadPartner(slug);
  }

  function startEdit() {
    const p = $partnersStore.current;
    if (!p) return;
    editName = p.name;
    editWebSite = p.web_site ?? '';
    editActive = p.is_active;
    editError = '';
    editing = true;
  }

  function cancelEdit() {
    editing = false;
    editError = '';
  }

  async function handleSave() {
    if (!editName.trim()) return;
    const p = $partnersStore.current;
    if (!p) return;
    saving = true;
    editError = '';
    try {
      await partnersStore.update(p.id, {
        name: editName.trim(),
        web_site: editWebSite.trim() || undefined,
        is_active: editActive,
      });
      await partnersStore.loadPartner(editName.trim().toLowerCase().replace(/[^\w\s-]/g, '').replace(/[\s_-]+/g, '-'));
      editing = false;
    } catch (e: any) {
      editError = e.response?.data?.detail || 'Failed to save';
    }
    saving = false;
  }

  function stopPolling() {
    if (pollInterval) { clearInterval(pollInterval); pollInterval = null; }
    polling = false;
    pollCount = 0;
  }

  async function handleScrape() {
    if (polling) { stopPolling(); return; }
    const p = $partnersStore.current;
    if (!p) return;
    try {
      const res = await partnersApi.scrapePartner(p.id);
      if (res.data.queued === 0) return;
      polling = true;
      pollCount = 0;
      pollInterval = setInterval(async () => {
        pollCount++;
        await partnersStore.loadPartnerSilent(slug);
        if (pollCount >= POLL_MAX) stopPolling();
      }, POLL_MS);
    } catch {}
  }

  function priceCompare(price: number | null, rrp: number | null): string {
    if (price === null || rrp === null) return '';
    if (price < rrp) return 'text-red-600';
    if (price > rrp) return 'text-yellow-600';
    return 'text-green-600';
  }

  function priceIcon(price: number | null, rrp: number | null): string {
    if (price === null || rrp === null) return '';
    if (price < rrp) return '🛑';
    if (price > rrp) return '⚠️';
    return '✅';
  }
</script>

<svelte:head>
  <title>{$partnersStore.current?.name || 'Partner'} - Scraping Shops</title>
</svelte:head>

<div class="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <div class="mb-6">
    <a href="/partners" class="text-sm text-gray-500 hover:text-primary-600">← Back to Partners</a>
  </div>

  {#if $partnersStore.loading}
    <Card>
      <p class="text-center text-gray-500 py-8">Loading partner...</p>
    </Card>
  {:else if $partnersStore.error}
    <Card>
      <p class="text-center text-red-500 py-8">{$partnersStore.error}</p>
    </Card>
  {:else if $partnersStore.current}
    {@const p = $partnersStore.current}

    {#if editing}
      <div class="mb-6 bg-white border border-gray-200 rounded-lg p-5 shadow-sm">
        <h2 class="text-base font-semibold text-gray-900 mb-4">Редагувати партнера</h2>
        <div class="space-y-3">
          <div>
            <label class="block text-xs font-medium text-gray-600 mb-1">Назва</label>
            <input
              bind:value={editName}
              class="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
              placeholder="Назва партнера"
            />
          </div>
          <div>
            <label class="block text-xs font-medium text-gray-600 mb-1">Веб-сайт</label>
            <input
              bind:value={editWebSite}
              class="w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
              placeholder="https://example.com"
            />
          </div>
          <div class="flex items-center gap-2">
            <input type="checkbox" id="editActive" bind:checked={editActive} class="rounded border-gray-300 text-primary-600" />
            <label for="editActive" class="text-sm text-gray-700">Активний</label>
          </div>
          {#if editError}
            <p class="text-xs text-red-600">{editError}</p>
          {/if}
          <div class="flex gap-2 pt-1">
            <button
              on:click={handleSave}
              disabled={saving || !editName.trim()}
              class="px-4 py-2 rounded-md text-sm font-medium bg-primary-600 text-white hover:bg-primary-700 disabled:opacity-50 transition-colors"
            >
              {saving ? 'Збереження...' : 'Зберегти'}
            </button>
            <button
              on:click={cancelEdit}
              class="px-4 py-2 rounded-md text-sm font-medium bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
            >
              Скасувати
            </button>
          </div>
        </div>
      </div>
    {/if}

    <div class="flex items-center justify-between mb-6">
      <div class="flex items-center gap-3 min-w-0">
        {#if p.logo_url}
          <img src={p.logo_url} alt={p.name} class="w-8 h-8 rounded-md flex-shrink-0" />
        {/if}
        <div class="min-w-0">
          <h1 class="text-3xl font-bold text-gray-900">{p.name}</h1>
          {#if p.web_site}
            <a href={p.web_site} target="_blank" rel="noopener noreferrer" class="text-sm text-primary-600 hover:underline">
              {p.web_site}
            </a>
          {/if}
        </div>
      </div>
      <div class="flex items-center gap-2 flex-shrink-0 ml-4">
        <span
          class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium {p.is_active ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-500'}"
        >
          {p.is_active ? 'Активний' : 'Неактивний'}
        </span>
        <button
          on:click={startEdit}
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-gray-100 hover:bg-gray-200 text-gray-700 transition-colors"
        >
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
          </svg>
          Редагувати
        </button>
        <button
          on:click={handleScrape}
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium
            {polling ? 'bg-blue-50 text-blue-600 hover:bg-blue-100' : 'bg-indigo-600 hover:bg-indigo-700 text-white'}
            transition-colors"
        >
          <svg class="w-3.5 h-3.5 {polling ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          {#if polling}
            <span class="inline-block w-1.5 h-1.5 rounded-full bg-blue-400 animate-ping mr-0.5"></span>
            Зупинити
          {:else}
            Оновити ціни
          {/if}
        </button>
      </div>
    </div>

    <Card title="Items ({p.items.length})">
      {#if p.items.length === 0}
        <p class="text-center text-gray-500 py-8">No items linked to this partner</p>
      {:else}
        <div class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead>
              <tr class="border-b border-gray-200 text-left text-gray-500">
                <th class="pb-3 font-medium">Article</th>
                <th class="pb-3 font-medium">Linked Item</th>
                <th class="pb-3 font-medium text-right">Partner Price</th>
                <th class="pb-3 font-medium text-right">RRP</th>
                <th class="pb-3 font-medium">Status</th>
                <th class="pb-3 font-medium"></th>
              </tr>
            </thead>
            <tbody>
              {#each p.items as item (item.id)}
                <tr class="border-b border-gray-100 last:border-0 {polling ? 'animate-pulse' : ''}">
                  <td class="py-3 font-mono text-sm">{item.article}</td>
                  <td class="py-3">
                    {#if item.item_id}
                      <a href="/items/{item.item_id}" class="text-primary-600 hover:underline font-medium">
                        {item.item_name}
                      </a>
                    {:else}
                      <span class="text-gray-400">Not linked</span>
                    {/if}
                  </td>
                  <td class="py-3 text-right font-medium {priceCompare(item.price, item.item_rrp_price)}">
                    {item.price !== null ? `${item.price.toLocaleString('uk-UA')} ₴` : '—'}
                    {priceIcon(item.price, item.item_rrp_price)}
                  </td>
                  <td class="py-3 text-right text-gray-500">
                    {item.item_rrp_price !== null ? `${item.item_rrp_price.toLocaleString('uk-UA')} ₴` : '—'}
                  </td>
                  <td class="py-3">
                    {#if item.availability}
                      <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium
                        {item.availability === 'True' || item.availability === 'true' ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-500'}">
                        {item.availability}
                      </span>
                    {/if}
                  </td>
                  <td class="py-3 text-right">
                    {#if item.item_id}
                      <a href="/items/{item.item_id}" class="text-xs text-gray-400 hover:text-gray-600">View →</a>
                    {/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </Card>
  {/if}
</div>
