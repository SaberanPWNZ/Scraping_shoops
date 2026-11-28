<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { partnersStore } from '$lib/stores/partners';
  import { isStaff } from '$lib/stores/currentUser';
  import { partnersApi } from '$lib/api/partners';
  import { page } from '$app/stores';
  import { onDestroy } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import LinkHealthBadge from '$lib/components/LinkHealthBadge.svelte';
  import { POLL_INTERVAL_MS, POLL_MAX_ATTEMPTS } from '$lib/config';

  $: slug = $page.params.slug as string;

  let polling = false;
  let pollInterval: ReturnType<typeof setInterval> | null = null;
  let pollCount = 0;

  let editing = false;
  let editName = '';
  let editWebSite = '';
  let editActive = true;
  let saving = false;
  let editError = '';
  let editLogoUrl = '';

  onDestroy(() => stopPolling());

  $: if (slug) {
    stopPolling();
    partnersStore.loadPartner(slug);
  }

  function startEdit() {
    const p = $partnersStore.current;
    if (!p) return;
    editName = p.name;
    editWebSite = p.web_site ?? '';
    editLogoUrl = p.logo_url ?? '';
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
        logo_url: editLogoUrl.trim() || undefined,
        is_active: editActive,
      });
      await partnersStore.loadPartner(editName.trim().toLowerCase().replace(/[^\w\s-]/g, '').replace(/[\s_-]+/g, '-'));
      editing = false;
    } catch (e) {
      editError = apiErrorMessage(e, 'Failed to save');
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
        if (pollCount >= POLL_MAX_ATTEMPTS) stopPolling();
      }, POLL_INTERVAL_MS);
    } catch {
      partnersStore.loadPartner(slug);
    }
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

  async function handleExportCsv() {
    const p = $partnersStore.current;
    if (!p) return;
    try {
      const res = await partnersApi.exportCsv(p.slug);
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${p.slug}_${new Date().toISOString().slice(0, 10)}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {}
  }
</script>

<svelte:head>
  <title>{$partnersStore.current?.name || 'Партнер'} - PricePulse</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8">
  <div class="mb-6">
    <a href="/partners" class="text-sm text-slate-400 hover:text-violet-400">← Назад до партнерів</a>
  </div>

  {#if $partnersStore.loading}
    <Card>
      <p class="text-center text-slate-400 py-8">Завантаження...</p>
    </Card>
  {:else if $partnersStore.error}
    <Card>
      <p class="text-center text-red-500 py-8">{$partnersStore.error}</p>
    </Card>
  {:else if $partnersStore.current}
    {@const p = $partnersStore.current}

    {#if editing && $isStaff}
      <div class="mb-6 bg-slate-900 border border-slate-700 rounded-lg p-5">
        <h2 class="text-base font-semibold text-slate-100 mb-4">Редагувати партнера</h2>
        <div class="space-y-3">
          <div>
            <label for="editName" class="block text-xs font-medium text-slate-400 mb-1">Назва</label>
            <input
              id="editName"
              bind:value={editName}
              class="w-full border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-none focus:ring-2 focus:ring-violet-500 focus:border-transparent"
              placeholder="Назва партнера"
            />
          </div>
          <div>
            <label for="editWebSite" class="block text-xs font-medium text-slate-400 mb-1">Веб-сайт</label>
            <input
              id="editWebSite"
              bind:value={editWebSite}
              class="w-full border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-none focus:ring-2 focus:ring-violet-500 focus:border-transparent"
              placeholder="https://example.com"
            />
          </div>
          <div>
            <label for="editLogoUrl" class="block text-xs font-medium text-slate-400 mb-1">URL логотипу</label>
            <input
              id="editLogoUrl"
              bind:value={editLogoUrl}
              class="w-full border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-none focus:ring-2 focus:ring-violet-500 focus:border-transparent"
              placeholder="https://example.com/logo.png"
            />
          </div>
          <div class="flex items-center gap-2">
            <input type="checkbox" id="editActive" bind:checked={editActive} class="rounded border-slate-600 text-violet-500" />
            <label for="editActive" class="text-sm text-slate-300">Активний</label>
          </div>
          {#if editError}
            <p class="text-xs text-red-600">{editError}</p>
          {/if}
          <div class="flex gap-2 pt-1">
            <button
              on:click={handleSave}
              disabled={saving || !editName.trim()}
              class="px-4 py-2 rounded-md text-sm font-medium bg-violet-600 text-white hover:bg-violet-700 disabled:opacity-50 transition-colors"
            >
              {saving ? 'Збереження...' : 'Зберегти'}
            </button>
            <button
              on:click={cancelEdit}
              class="px-4 py-2 rounded-md text-sm font-medium bg-slate-700 text-slate-300 hover:bg-slate-600 transition-colors"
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
          <h1 class="text-3xl font-bold text-slate-100">{p.name}</h1>
          {#if p.web_site}
            <a href={p.web_site} target="_blank" rel="noopener noreferrer" class="text-sm text-violet-400 hover:underline">
              {p.web_site}
            </a>
          {/if}
        </div>
      </div>
      <div class="flex items-center gap-2 flex-shrink-0 ml-4">
        <span
          class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium {p.is_active ? 'bg-emerald-900/60 text-emerald-300' : 'bg-slate-700 text-slate-400'}"
        >
          {p.is_active ? 'Активний' : 'Неактивний'}
        </span>
        {#if $isStaff}
        <button
          on:click={startEdit}
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 transition-colors"
        >
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
          </svg>
          Редагувати
        </button>
        {/if}
        <button
          on:click={handleExportCsv}
          disabled={!p.items.length}
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 disabled:opacity-40 transition-colors"
        >
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          CSV
        </button>
        <button
          on:click={handleScrape}
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium
            {polling ? 'bg-slate-700 text-violet-300 hover:bg-slate-600' : 'bg-violet-600 hover:bg-violet-700 text-white'}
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

    <Card title="Товари ({p.items.length})">
      {#if p.items.length === 0}
        <p class="text-center text-slate-400 py-8">Немає прив'язаних товарів</p>
      {:else}
        <div class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead>
              <tr class="border-b border-slate-700 text-left text-slate-400">
                <th class="pb-3 font-medium">Артикул</th>
                <th class="pb-3 font-medium">Товар</th>
                <th class="pb-3 font-medium text-right">Ціна партнера</th>
                <th class="pb-3 font-medium text-right">РРЦ</th>
                <th class="pb-3 font-medium">Наявність</th>
                <th class="pb-3 font-medium">Парсинг</th>
                <th class="pb-3 font-medium"></th>
              </tr>
            </thead>
            <tbody>
              {#each p.items as item (item.id)}
                <tr class="border-b border-slate-800 last:border-0 {polling ? 'animate-pulse' : ''}">
                  <td class="py-3">
                    <a href={item.partner_url} target="_blank" rel="noopener noreferrer" class="font-mono text-sm text-violet-400 hover:underline">
                      {item.article || '—'}
                    </a>
                  </td>
                  <td class="py-3">
                    {#if item.item_id}
                      <a href="/items/{item.item_id}" class="text-violet-400 hover:underline font-medium">
                        {item.item_name}
                      </a>
                    {:else}
                      <span class="text-slate-500">Не прив'язано</span>
                    {/if}
                  </td>
                  <td class="py-3 text-right font-medium {priceCompare(item.price, item.item_rrp_price)}">
                    {item.price !== null ? `${item.price.toLocaleString('uk-UA')} ₴` : '—'}
                    {priceIcon(item.price, item.item_rrp_price)}
                  </td>
                  <td class="py-3 text-right text-slate-400">
                    {item.item_rrp_price !== null ? `${item.item_rrp_price.toLocaleString('uk-UA')} ₴` : '—'}
                  </td>
                  <td class="py-3">
                    {#if item.availability}
                      <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium
                        {item.availability === 'in_stock' ? 'bg-emerald-900/60 text-emerald-300' : 'bg-slate-700 text-slate-400'}">
                        {item.availability === 'in_stock' ? 'Є в наявності' : 'Немає'}
                      </span>
                    {/if}
                  </td>
                  <td class="py-3">
                    <LinkHealthBadge
                      health={item.health}
                      lastError={item.last_error}
                      lastSuccessAt={item.last_success_at}
                      lastAttemptAt={item.last_attempt_at}
                      consecutiveFailures={item.consecutive_failures}
                    />
                  </td>
                  <td class="py-3 text-right">
                    {#if item.item_id}
                      <a href="/items/{item.item_id}" class="text-xs text-slate-400 hover:text-violet-400">Відкрити →</a>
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
