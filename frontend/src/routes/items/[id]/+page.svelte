<script lang="ts">
  import { page } from '$app/stores';
  import { onMount, onDestroy } from 'svelte';
  import { itemsApi, type ItemDetail } from '$lib/api/items';
  import { partnersApi, type Partner } from '$lib/api/partners';
  import Card from '$lib/components/ui/Card.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import Input from '$lib/components/ui/Input.svelte';

  let item: ItemDetail | null = null;
  let partners: Partner[] = [];
  let loading = true;
  let error = '';

  let polling = false;
  let pollingStartedAt: Date | null = null;
  let pollInterval: ReturnType<typeof setInterval> | null = null;
  let pollCount = 0;
  const POLL_MAX = 30;
  const POLL_MS = 3000;

  let linkPartnerId: number | '' = '';
  let linkUrl = '';
  let linkArticle = '';
  let linkSaving = false;
  let linkError = '';

  const DEVICE_TYPES = [
    'Ноутбук', 'Планшет', 'Смартфон', 'Монітор', 'Принтер',
    'МФУ', 'Сканер', 'Проектор', 'Навушники', 'Колонка',
    'Клавіатура', 'Мишка', 'Веб-камера', 'Роутер', 'Жорсткий диск',
    'SSD', 'Флешка', 'Картридж', 'Тонер', 'Інше',
  ];

  let deviceType = '';
  let deviceTypeSaving = false;
  let deviceTypeSaved = false;

  $: if (item) deviceType = item.device_type ?? '';

  async function saveDeviceType() {
    if (!item) return;
    deviceTypeSaving = true;
    deviceTypeSaved = false;
    try {
      await itemsApi.update(itemId, { device_type: deviceType || null });
      item = { ...item, device_type: deviceType || null };
      deviceTypeSaved = true;
      setTimeout(() => deviceTypeSaved = false, 2000);
    } catch {}
    deviceTypeSaving = false;
  }

  let showNewPartner = false;
  let newPartnerName = '';
  let newPartnerSite = '';
  let newPartnerSaving = false;
  let newPartnerError = '';

  $: itemId = Number($page.params.id);

  $: staleIds = pollingStartedAt && item
    ? new Set(
        item.partner_prices
          .filter(pp => pp.partner_url && (!pp.last_checked || new Date(pp.last_checked) < pollingStartedAt!))
          .map(pp => pp.link_id)
      )
    : new Set<number | null>();

  onMount(async () => {
    await Promise.all([loadItem(), loadPartners()]);
  });

  onDestroy(() => stopPolling());

  async function loadItem() {
    loading = true;
    error = '';
    try {
      const res = await itemsApi.get(itemId);
      item = res.data;
    } catch (e: any) {
      error = e.response?.data?.detail || 'Failed to load item';
    }
    loading = false;
  }

  async function silentReload() {
    try {
      const res = await itemsApi.get(itemId);
      item = res.data;
    } catch {}
  }

  async function loadPartners() {
    try {
      const res = await partnersApi.list();
      partners = res.data;
    } catch {}
  }

  function stopPolling() {
    if (pollInterval) {
      clearInterval(pollInterval);
      pollInterval = null;
    }
    polling = false;
    pollCount = 0;
  }

  function allUpdated(): boolean {
    if (!item || !pollingStartedAt) return false;
    const linked = item.partner_prices.filter(pp => pp.partner_url);
    if (linked.length === 0) return true;
    return linked.every(pp => pp.last_checked && new Date(pp.last_checked) >= pollingStartedAt!);
  }

  async function handleScrape() {
    if (polling) { stopPolling(); return; }
    try {
      const res = await itemsApi.scrapeLinks(itemId);
      if (res.data.queued === 0) return;
      pollingStartedAt = new Date();
      polling = true;
      pollCount = 0;
      pollInterval = setInterval(async () => {
        pollCount++;
        await silentReload();
        if (allUpdated() || pollCount >= POLL_MAX) stopPolling();
      }, POLL_MS);
    } catch {}
  }

  async function handleAddLink() {
    if (!linkPartnerId || !linkUrl.trim()) return;
    linkSaving = true;
    linkError = '';
    try {
      await itemsApi.addLink(Number(linkPartnerId), {
        item_id: itemId,
        partner_url: linkUrl.trim(),
        partner_article: linkArticle.trim() || undefined,
      });
      linkPartnerId = '';
      linkUrl = '';
      linkArticle = '';
      await loadItem();
      await handleScrape();
    } catch (e: any) {
      linkError = e.response?.data?.detail || 'Failed to add link';
    }
    linkSaving = false;
  }

  async function handleDeleteLink(linkId: number) {
    if (!confirm('Remove this link?')) return;
    try {
      await itemsApi.deleteLink(linkId);
      await loadItem();
    } catch {}
  }

  async function handleCreatePartner() {
    if (!newPartnerName.trim()) return;
    newPartnerSaving = true;
    newPartnerError = '';
    try {
      const res = await partnersApi.create({
        name: newPartnerName.trim(),
        web_site: newPartnerSite.trim() || undefined,
      });
      partners = [...partners, res.data].sort((a, b) => a.name.localeCompare(b.name));
      linkPartnerId = res.data.id;
      newPartnerName = '';
      newPartnerSite = '';
      showNewPartner = false;
    } catch (e: any) {
      newPartnerError = e.response?.data?.detail || 'Failed to create partner';
    }
    newPartnerSaving = false;
  }
</script>

<svelte:head>
  <title>{item?.name || 'Item'} - Scraping Shops</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <div class="mb-6">
    <a href="/items" class="text-sm text-gray-500 hover:text-primary-600">← Back to Items</a>
  </div>

  {#if loading}
    <Card>
      <p class="text-center text-gray-500 py-8">Loading item...</p>
    </Card>
  {:else if error}
    <Card>
      <p class="text-center text-red-500 py-8">{error}</p>
    </Card>
  {:else if item}
    <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
      <div class="md:col-span-1">
        {#if item.image_url}
          <img
            src={item.image_url}
            alt={item.name}
            class="w-full rounded-lg shadow-sm border border-gray-200"
          />
        {:else}
          <div class="w-full h-48 bg-gray-100 rounded-lg flex items-center justify-center text-gray-400">
            No image
          </div>
        {/if}
      </div>

      <div class="md:col-span-2">
        <h1 class="text-2xl font-bold text-gray-900 mb-4">{item.name}</h1>

        <div class="grid grid-cols-2 gap-4 text-sm">
          {#if item.article}
            <div>
              <span class="text-gray-500">Article:</span>
              <span class="font-mono font-medium ml-2">{item.article}</span>
            </div>
          {/if}
          {#if item.brand}
            <div>
              <span class="text-gray-500">Brand:</span>
              <span class="font-medium ml-2">{item.brand}</span>
            </div>
          {/if}
          {#if item.category}
            <div>
              <span class="text-gray-500">Category:</span>
              <span class="font-medium ml-2">{item.category}</span>
            </div>
          {/if}
          {#if item.ean}
            <div>
              <span class="text-gray-500">EAN:</span>
              <span class="font-mono font-medium ml-2">{item.ean}</span>
            </div>
          {/if}
          {#if item.warranty}
            <div>
              <span class="text-gray-500">Warranty:</span>
              <span class="font-medium ml-2">{item.warranty}</span>
            </div>
          {/if}
          {#if item.rrp_price}
            <div>
              <span class="text-gray-500">RRP:</span>
              <span class="text-xl font-bold text-primary-600 ml-2">
                {item.rrp_price.toLocaleString('uk-UA')} ₴
              </span>
            </div>
          {/if}
          <div class="col-span-2">
            <span class="text-gray-500 block mb-1">Device type:</span>
            <div class="flex items-center gap-2">
              <select
                bind:value={deviceType}
                class="flex-1 px-2 py-1 rounded border border-gray-200 text-sm text-gray-800 bg-white focus:outline-none focus:ring-1 focus:ring-indigo-400"
              >
                <option value="">— not set —</option>
                {#each DEVICE_TYPES as t}
                  <option value={t}>{t}</option>
                {/each}
              </select>
              <input
                type="text"
                bind:value={deviceType}
                placeholder="or type custom..."
                class="w-40 px-2 py-1 rounded border border-gray-200 text-sm text-gray-800 bg-white focus:outline-none focus:ring-1 focus:ring-indigo-400"
              />
              <button
                on:click={saveDeviceType}
                disabled={deviceTypeSaving}
                class="px-3 py-1 rounded text-xs font-medium
                  {deviceTypeSaved ? 'bg-green-100 text-green-700' : 'bg-indigo-600 hover:bg-indigo-700 text-white'}
                  disabled:opacity-50 transition-colors"
              >
                {deviceTypeSaving ? '...' : deviceTypeSaved ? '✓ Saved' : 'Save'}
              </button>
            </div>
          </div>
        </div>

        {#if item.description}
          <p class="mt-4 text-sm text-gray-600">{item.description}</p>
        {/if}
      </div>
    </div>

    <div class="mb-6">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-base font-semibold text-gray-900">Partner Prices ({item.partner_prices.length})</h2>
        <div class="flex items-center gap-3">
          {#if polling}
            <span class="text-xs text-blue-500 flex items-center gap-1">
              <span class="inline-block w-1.5 h-1.5 rounded-full bg-blue-400 animate-ping"></span>
              Оновлення...
            </span>
          {/if}
          <button
            on:click={handleScrape}
            disabled={!polling && item.partner_prices.filter(p => p.partner_url).length === 0}
            class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium
              {polling ? 'bg-blue-50 text-blue-600 hover:bg-blue-100' : 'bg-gray-100 hover:bg-gray-200 text-gray-700'}
              disabled:opacity-40 transition-colors"
          >
            <svg class="w-3.5 h-3.5 {polling ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            {polling ? 'Зупинити' : 'Оновити ціни'}
          </button>
        </div>
      </div>

      {#if item.partner_prices.length === 0}
        <p class="text-center text-gray-500 py-6 bg-white rounded-lg border border-gray-200">No partner prices available</p>
      {:else}
        <div class="bg-white rounded-lg border border-gray-200 overflow-hidden">
          <table class="w-full text-sm">
            <thead class="bg-gray-50">
              <tr class="border-b border-gray-100 text-left text-gray-500">
                <th class="px-4 py-3 font-medium">Partner</th>
                <th class="px-4 py-3 font-medium">Article</th>
                <th class="px-4 py-3 font-medium text-right">Price</th>
                <th class="px-4 py-3 font-medium text-right">RRP Diff</th>
                <th class="px-4 py-3 font-medium">Available</th>
                <th class="px-4 py-3 font-medium">Updated</th>
                <th class="px-4 py-3 font-medium">Link</th>
                <th class="px-4 py-3 font-medium"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-50">
              {#each item.partner_prices as pp}
                {@const partner = partners.find(p => p.id === pp.partner_id)}
                {@const diff = pp.price && item.rrp_price ? pp.price - item.rrp_price : null}
                {@const stale = polling && staleIds.has(pp.link_id)}
                <tr class="hover:bg-gray-50 transition-colors {stale ? 'animate-pulse bg-blue-50/40' : ''}">
                  <td class="px-4 py-3">
                    <a href="/partners/{pp.partner_slug}" class="flex items-center gap-2 font-medium text-primary-600 hover:underline">
                      {#if partner?.logo_url}
                        <img src={partner.logo_url} alt="" class="w-4 h-4 rounded-sm object-contain" />
                      {/if}
                      {pp.partner_name}
                    </a>
                  </td>
                  <td class="px-4 py-3 font-mono text-sm text-gray-600">{pp.partner_article || '—'}</td>
                  <td class="px-4 py-3 text-right font-semibold
                    {diff !== null && diff < 0 ? 'text-red-600' : diff !== null && diff > 0 ? 'text-yellow-600' : 'text-green-600'}">
                    {pp.price !== null ? `${pp.price.toLocaleString('uk-UA')} ₴` : '—'}
                  </td>
                  <td class="px-4 py-3 text-right text-sm">
                    {#if diff !== null}
                      <span class="{diff < 0 ? 'text-red-600' : diff > 0 ? 'text-yellow-600' : 'text-green-600'}">
                        {diff > 0 ? '+' : ''}{diff.toLocaleString('uk-UA')} ₴
                      </span>
                    {:else}
                      —
                    {/if}
                  </td>
                  <td class="px-4 py-3">
                    <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium
                      {pp.is_available ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}">
                      {pp.is_available ? 'Yes' : 'No'}
                    </span>
                  </td>
                  <td class="px-4 py-3 text-xs text-gray-400">
                    {pp.last_checked ? new Date(pp.last_checked).toLocaleString('uk-UA') : '—'}
                  </td>
                  <td class="px-4 py-3">
                    {#if pp.partner_url}
                      <a href={pp.partner_url} target="_blank" rel="noopener noreferrer" class="text-xs text-gray-400 hover:text-gray-600">
                        Open →
                      </a>
                    {/if}
                  </td>
                  <td class="px-4 py-3 text-right">
                    {#if pp.link_id}
                      {@const lid = pp.link_id}
                      <button
                        on:click={() => handleDeleteLink(lid)}
                        class="text-xs text-red-400 hover:text-red-600"
                      >
                        Remove
                      </button>
                    {/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </div>

    <Card title="Link Partner URL">
      <div class="space-y-3">
        <div class="flex gap-2">
          <select
            bind:value={linkPartnerId}
            class="flex-1 border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            <option value="">Select partner...</option>
            {#each partners as p (p.id)}
              <option value={p.id}>
                {p.name}
              </option>
            {/each}
          </select>
          <button
            type="button"
            on:click={() => { showNewPartner = !showNewPartner; newPartnerError = ''; }}
            class="shrink-0 px-3 py-2 rounded-md text-sm font-medium border border-gray-300 text-gray-600 hover:bg-gray-50 transition-colors"
            title="Create new partner"
          >+ New</button>
        </div>

        {#if showNewPartner}
          <div class="bg-gray-50 rounded-lg p-3 space-y-2 border border-gray-200">
            <Input bind:value={newPartnerName} placeholder="Partner name *" />
            <Input bind:value={newPartnerSite} placeholder="Website (e.g. https://ktc.ua)" />
            {#if newPartnerError}
              <p class="text-xs text-red-600">{newPartnerError}</p>
            {/if}
            <div class="flex gap-2">
              <Button on:click={handleCreatePartner} disabled={newPartnerSaving || !newPartnerName.trim()} fullWidth>
                {newPartnerSaving ? 'Creating...' : 'Create & Select'}
              </Button>
              <button
                type="button"
                on:click={() => { showNewPartner = false; newPartnerName = ''; newPartnerSite = ''; }}
                class="px-3 py-2 rounded-md text-sm text-gray-500 hover:text-gray-700"
              >Cancel</button>
            </div>
          </div>
        {/if}

        <Input bind:value={linkUrl} placeholder="Product URL on partner site *" />
        <Input bind:value={linkArticle} placeholder="Partner article (optional)" />
        {#if linkError}
          <p class="text-sm text-red-600">{linkError}</p>
        {/if}
        <Button
          on:click={handleAddLink}
          disabled={linkSaving || !linkPartnerId || !linkUrl.trim()}
          fullWidth
        >
          {linkSaving ? 'Saving...' : 'Add Link'}
        </Button>
      </div>
    </Card>
  {/if}
</div>
