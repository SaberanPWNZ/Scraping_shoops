<script lang="ts">
  import { page } from '$app/stores';
  import { goto } from '$app/navigation';
  import { onMount, onDestroy } from 'svelte';
  import { itemsApi, type ItemDetail, type PartnerPrice, type PriceHistoryPoint, type PartnerInsight } from '$lib/api/items';
  import { partnersApi, type Partner } from '$lib/api/partners';
  import Card from '$lib/components/ui/Card.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import PriceHistoryChart from '$lib/components/PriceHistoryChart.svelte';
  import LinkHealthBadge from '$lib/components/LinkHealthBadge.svelte';
  import { isStaff } from '$lib/stores/currentUser';
  import { POLL_INTERVAL_MS, POLL_MAX_ATTEMPTS } from '$lib/config';

  let item: ItemDetail | null = null;
  let partners: Partner[] = [];
  let loading = true;
  let error = '';

  let polling = false;
  let pollingStartedAt: Date | null = null;
  let pollInterval: ReturnType<typeof setInterval> | null = null;
  let pollCount = 0;

  let linkPartnerId: number | '' = '';
  let linkUrl = '';
  let linkArticle = '';
  let linkSaving = false;
  let linkError = '';

  let deviceTypes: string[] = [];
  let deviceType = '';
  let newDeviceType = '';
  let showNewDeviceType = false;
  let deviceTypeSaving = false;
  let deviceTypeSaved = false;

  let editingLinkId: number | null = null;
  let editLinkUrl = '';
  let editLinkArticle = '';
  let editLinkSaving = false;

  let deleting = false;

  let priceHistory: PriceHistoryPoint[] = [];
  let historyDays = 90;
  let historyLoading = false;
  let insights: PartnerInsight[] = [];

  async function loadPriceHistory() {
    historyLoading = true;
    try {
      const [histRes, insRes] = await Promise.all([
        itemsApi.priceHistory(itemId, historyDays),
        itemsApi.priceInsights(itemId),
      ]);
      priceHistory = histRes.data;
      insights = insRes.data.partners;
    } catch {}
    historyLoading = false;
  }

  async function loadDeviceTypes() {
    try {
      const res = await itemsApi.deviceTypes();
      deviceTypes = res.data;
    } catch {}
  }

  async function saveDeviceType() {
    if (!item) return;
    const val = showNewDeviceType ? newDeviceType.trim() : deviceType;
    deviceTypeSaving = true;
    deviceTypeSaved = false;
    try {
      await itemsApi.update(itemId, { device_type: val || null });
      item = { ...item, device_type: val || null };
      deviceType = val;
      if (val && showNewDeviceType && !deviceTypes.includes(val)) {
        deviceTypes = [...deviceTypes, val].sort();
      }
      showNewDeviceType = false;
      newDeviceType = '';
      deviceTypeSaved = true;
      setTimeout(() => deviceTypeSaved = false, 2000);
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось зберегти тип пристрою';
    }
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
          .filter(pp => pp.partner_url && !attemptedSince(pp, pollingStartedAt!))
          .map(pp => pp.link_id)
      )
    : new Set<number | null>();

  $: bestPrice = item
    ? Math.min(...item.partner_prices.filter(pp => pp.price !== null && pp.price > 0).map(pp => pp.price!))
    : Infinity;

  onMount(async () => {
    await Promise.all([loadItem(), loadPartners(), loadDeviceTypes(), loadPriceHistory()]);
  });

  onDestroy(() => stopPolling());

  async function loadItem() {
    loading = true;
    error = '';
    try {
      const res = await itemsApi.get(itemId);
      item = res.data;
      deviceType = res.data.device_type ?? '';
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось завантажити товар';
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
    return linked.every(pp => attemptedSince(pp, pollingStartedAt!));
  }

  function attemptedSince(pp: PartnerPrice, since: Date): boolean {
    const at = pp.last_attempt_at ?? pp.last_checked;
    return !!at && new Date(at) >= since;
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
        if (allUpdated() || pollCount >= POLL_MAX_ATTEMPTS) stopPolling();
      }, POLL_INTERVAL_MS);
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось запустити оновлення цін';
    }
  }

  $: validLinkUrl = /^https?:\/\/.+/.test(linkUrl.trim());

  async function handleAddLink() {
    if (!linkPartnerId || !validLinkUrl) return;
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
      linkError = e.response?.data?.detail || 'Не вдалось додати посилання';
    }
    linkSaving = false;
  }

  async function handleDeleteLink(linkId: number) {
    if (!confirm('Видалити це посилання?')) return;
    stopPolling();
    try {
      await itemsApi.deleteLink(linkId);
      await loadItem();
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось видалити посилання';
    }
  }

  async function handleDeletePrice(partnerId: number) {
    if (!confirm('Видалити ціну цього партнера?')) return;
    stopPolling();
    try {
      await itemsApi.deletePrice(itemId, partnerId);
      await loadItem();
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось видалити ціну';
    }
  }

  function startEditLink(pp: { link_id: number | null; partner_url: string | null; partner_article: string | null }) {
    if (!pp.link_id) return;
    editingLinkId = pp.link_id;
    editLinkUrl = pp.partner_url || '';
    editLinkArticle = pp.partner_article || '';
  }

  function cancelEditLink() {
    editingLinkId = null;
    editLinkUrl = '';
    editLinkArticle = '';
  }

  async function saveEditLink() {
    if (!editingLinkId || !editLinkUrl.trim()) return;
    editLinkSaving = true;
    try {
      await itemsApi.updateLink(editingLinkId, {
        partner_url: editLinkUrl.trim(),
        partner_article: editLinkArticle.trim(),
      });
      editingLinkId = null;
      await loadItem();
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось оновити посилання';
    }
    editLinkSaving = false;
  }

  async function handleDeleteItem() {
    if (!confirm('Видалити цей товар? Всі посилання та ціни також будуть видалені.')) return;
    deleting = true;
    try {
      await itemsApi.delete(itemId);
      goto('/items');
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось видалити товар';
      deleting = false;
    }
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
      newPartnerError = e.response?.data?.detail || 'Не вдалось створити партнера';
    }
    newPartnerSaving = false;
  }
</script>

<svelte:head>
  <title>{item?.name || 'Товар'} - PricePulse</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8">
  <div class="mb-6">
    <a href="/items" class="text-sm text-slate-400 hover:text-violet-400">← Назад до товарів</a>
  </div>

  {#if loading}
    <Card>
      <p class="text-center text-slate-400 py-8">Завантаження...</p>
    </Card>
  {:else if error}
    <Card>
      <p class="text-center text-red-400 py-8">{error}</p>
    </Card>
  {:else if item}
    <div class="mb-8">
      <div class="flex items-start justify-between gap-4">
        <h1 class="text-2xl font-bold text-slate-100 mb-4">{item.name}</h1>
        {#if $isStaff}
        <button
          on:click={handleDeleteItem}
          disabled={deleting}
          class="shrink-0 px-3 py-1.5 rounded-md text-xs font-medium bg-red-900/40 text-red-400 hover:bg-red-900/60 border border-red-800 transition-colors disabled:opacity-50"
        >
          {deleting ? 'Видалення...' : 'Видалити товар'}
        </button>
        {/if}
      </div>

        <div class="grid grid-cols-2 gap-4 text-sm">
          {#if item.article}
            <div>
              <span class="text-slate-400">Артикул:</span>
              <span class="font-mono font-medium ml-2">{item.article}</span>
            </div>
          {/if}
          {#if item.brand}
            <div>
              <span class="text-slate-400">Бренд:</span>
              <span class="font-medium ml-2">{item.brand}</span>
            </div>
          {/if}
          {#if item.category}
            <div>
              <span class="text-slate-400">Категорія:</span>
              <span class="font-medium ml-2">{item.category}</span>
            </div>
          {/if}
          {#if item.ean}
            <div>
              <span class="text-slate-400">EAN:</span>
              <span class="font-mono font-medium ml-2">{item.ean}</span>
            </div>
          {/if}
          {#if item.warranty}
            <div>
              <span class="text-slate-400">Гарантія:</span>
              <span class="font-medium ml-2">{item.warranty}</span>
            </div>
          {/if}
          {#if item.rrp_price}
            <div>
              <span class="text-slate-400">РРЦ:</span>
              <span class="text-xl font-bold text-violet-400 ml-2">
                {item.rrp_price.toLocaleString('uk-UA')} ₴
              </span>
            </div>
          {/if}
          <div class="col-span-2">
            <span class="text-slate-400 block mb-1">Тип пристрою:</span>
            {#if !$isStaff}
              <span class="text-slate-200">{item.device_type || '—'}</span>
            {:else if showNewDeviceType}
              <div class="flex items-center gap-2">
                <input
                  type="text"
                  bind:value={newDeviceType}
                  placeholder="Введіть новий тип..."
                  class="flex-1 px-2 py-1 rounded border border-slate-700 text-sm text-slate-200 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
                />
                <button
                  on:click={saveDeviceType}
                  disabled={deviceTypeSaving || !newDeviceType.trim()}
                  class="px-3 py-1 rounded text-xs font-medium
                    {deviceTypeSaved ? 'bg-emerald-900/60 text-emerald-300' : 'bg-violet-600 hover:bg-violet-700 text-white'}
                    disabled:opacity-50 transition-colors"
                >
                  {deviceTypeSaving ? '...' : 'Зберегти'}
                </button>
                <button
                  on:click={() => { showNewDeviceType = false; newDeviceType = ''; }}
                  class="px-3 py-1 rounded text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 transition-colors"
                >
                  Скасувати
                </button>
              </div>
            {:else}
              <div class="flex items-center gap-2">
                <select
                  bind:value={deviceType}
                  class="flex-1 px-2 py-1 rounded border border-slate-700 text-sm text-slate-200 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
                >
                  <option value="">— не вказано —</option>
                  {#each deviceTypes as t}
                    <option value={t}>{t}</option>
                  {/each}
                </select>
                <button
                  on:click={saveDeviceType}
                  disabled={deviceTypeSaving}
                  class="px-3 py-1 rounded text-xs font-medium
                    {deviceTypeSaved ? 'bg-emerald-900/60 text-emerald-300' : 'bg-violet-600 hover:bg-violet-700 text-white'}
                    disabled:opacity-50 transition-colors"
                >
                  {deviceTypeSaving ? '...' : deviceTypeSaved ? '✓ Збережено' : 'Зберегти'}
                </button>
                <button
                  on:click={() => { showNewDeviceType = true; }}
                  class="px-3 py-1 rounded text-xs font-medium border border-slate-700 text-slate-400 hover:bg-slate-800 transition-colors"
                >
                  + Новий
                </button>
              </div>
            {/if}
          </div>
        </div>

        {#if item.description}
          <p class="mt-4 text-sm text-slate-400">{item.description}</p>
        {/if}
    </div>

    <div class="mb-6 bg-slate-900 rounded-lg border border-slate-700 p-4">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-base font-semibold text-slate-100">Динаміка цін</h2>
        <div class="flex items-center gap-2">
          {#each [30, 90, 180, 365] as d}
            <button
              on:click={() => { historyDays = d; loadPriceHistory(); }}
              class="px-2.5 py-1 rounded text-xs font-medium transition-colors
                {historyDays === d ? 'bg-violet-600 text-white' : 'text-slate-400 hover:bg-slate-700'}"
            >{d === 365 ? '1р' : `${d}д`}</button>
          {/each}
        </div>
      </div>
      {#if historyLoading}
        <div class="flex items-center justify-center h-[340px] text-slate-500 text-sm">Завантаження...</div>
      {:else}
        <PriceHistoryChart data={priceHistory} rrpPrice={item.rrp_price} />
      {/if}

      {#if insights.length > 0}
        <div class="mt-4 grid gap-3 {insights.length === 1 ? 'grid-cols-1' : insights.length === 2 ? 'grid-cols-2' : 'grid-cols-2 lg:grid-cols-3'}">
          {#each insights as ins}
            <div class="bg-slate-800 rounded-lg border border-slate-700 p-3 space-y-2">
              <p class="text-xs font-semibold text-slate-300 truncate">{ins.partner_name}</p>
              <div class="flex items-baseline gap-2">
                <span class="text-lg font-bold {ins.below_avg_90d ? 'text-emerald-400' : 'text-slate-100'}">
                  {ins.current_price !== null ? `${ins.current_price.toLocaleString('uk-UA')} ₴` : '—'}
                </span>
                {#if ins.below_avg_90d}
                  <span class="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">НИЖЧЕ СЕРЕДНЬОЇ</span>
                {/if}
              </div>
              <div class="flex gap-4 text-xs text-slate-400">
                <span>Min 30д: <span class="text-slate-200">{ins.min_30d !== null ? `${ins.min_30d.toLocaleString('uk-UA')} ₴` : '—'}</span></span>
                <span>Avg 90д: <span class="text-slate-200">{ins.avg_90d !== null ? `${ins.avg_90d.toLocaleString('uk-UA')} ₴` : '—'}</span></span>
              </div>
            </div>
          {/each}
        </div>
      {/if}
    </div>

    <div class="mb-6">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-base font-semibold text-slate-100">Ціни партнерів ({item.partner_prices.length})</h2>
        <div class="flex items-center gap-3">
          {#if polling}
            <span class="text-xs text-violet-400 flex items-center gap-1">
              <span class="inline-block w-1.5 h-1.5 rounded-full bg-violet-400 animate-ping"></span>
              Оновлення...
            </span>
          {/if}
          <button
            on:click={handleScrape}
            disabled={!polling && item.partner_prices.filter(p => p.partner_url).length === 0}
            class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium
              {polling ? 'bg-slate-700 text-violet-300 hover:bg-slate-600' : 'bg-slate-700 hover:bg-slate-600 text-slate-300'}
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
        <p class="text-center text-slate-400 py-6 bg-slate-900 rounded-lg border border-slate-700">Немає цін партнерів</p>
      {:else}
        <div class="bg-slate-900 rounded-lg border border-slate-700 overflow-hidden">
          <table class="w-full text-sm">
            <thead class="bg-slate-800">
              <tr class="border-b border-slate-700 text-left text-slate-400">
                <th class="px-4 py-3 font-medium">Партнер</th>
                <th class="px-4 py-3 font-medium">Артикул</th>
                <th class="px-4 py-3 font-medium text-right">Ціна</th>
                <th class="px-4 py-3 font-medium text-right">Різниця РРЦ</th>
                <th class="px-4 py-3 font-medium">Наявність</th>
                <th class="px-4 py-3 font-medium">Оновлено</th>
                <th class="px-4 py-3 font-medium">Посилання</th>
                <th class="px-4 py-3 font-medium"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-800">
              {#each item.partner_prices as pp}
                {@const partner = partners.find(p => p.id === pp.partner_id)}
                {@const diff = pp.price && item.rrp_price ? pp.price - item.rrp_price : null}
                {@const stale = polling && staleIds.has(pp.link_id)}
                {@const isEditing = editingLinkId === pp.link_id}
                {@const isBest = pp.price !== null && pp.price > 0 && pp.price === bestPrice}
                <tr class="hover:bg-slate-800 transition-colors {stale ? 'animate-pulse bg-violet-900/10' : ''} {isBest ? 'bg-emerald-900/10' : ''}">
                  <td class="px-4 py-3">
                    <a href="/partners/{pp.partner_slug}" class="flex items-center gap-2 font-medium text-violet-400 hover:underline">
                      {#if partner?.logo_url}
                        <img src={partner.logo_url} alt="" class="w-4 h-4 rounded-sm object-contain" />
                      {/if}
                      {pp.partner_name}
                    </a>
                  </td>
                  <td class="px-4 py-3 font-mono text-sm text-slate-400">
                    {#if isEditing}
                      <input
                        type="text"
                        bind:value={editLinkArticle}
                        class="w-full px-2 py-1 rounded border border-slate-600 text-xs text-slate-200 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
                      />
                    {:else}
                      {pp.partner_article || '—'}
                    {/if}
                  </td>
                  <td class="px-4 py-3 text-right font-semibold
                    {diff !== null && diff < 0 ? 'text-red-600' : diff !== null && diff > 0 ? 'text-yellow-600' : 'text-green-600'}">
                    {#if pp.price !== null}
                      <span class="inline-flex items-center gap-1">
                        {pp.price.toLocaleString('uk-UA')} ₴
                        {#if isBest}
                          <span class="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">MIN</span>
                        {/if}
                      </span>
                    {:else}
                      —
                    {/if}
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
                      {pp.is_available ? 'bg-emerald-900/60 text-emerald-300' : 'bg-red-900/40 text-red-400'}">
                      {pp.is_available ? 'В наявності' : 'Немає'}
                    </span>
                  </td>
                  <td class="px-4 py-3 text-xs text-slate-400">
                    <div class="flex flex-col items-start gap-1">
                      <span>{pp.last_checked ? new Date(pp.last_checked).toLocaleString('uk-UA') : '—'}</span>
                      {#if pp.link_id && pp.health && pp.health !== 'ok'}
                        <LinkHealthBadge
                          health={pp.health}
                          lastError={pp.last_error}
                          lastSuccessAt={pp.last_success_at}
                          lastAttemptAt={pp.last_attempt_at}
                          consecutiveFailures={pp.consecutive_failures}
                        />
                      {/if}
                    </div>
                  </td>
                  <td class="px-4 py-3">
                    {#if isEditing}
                      <input
                        type="text"
                        bind:value={editLinkUrl}
                        class="w-full px-2 py-1 rounded border border-slate-600 text-xs text-slate-200 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
                      />
                    {:else if pp.partner_url}
                      <a href={pp.partner_url} target="_blank" rel="noopener noreferrer" class="text-xs text-slate-500 hover:text-violet-400 truncate block max-w-[200px]" title={pp.partner_url}>
                        Відкрити →
                      </a>
                    {/if}
                  </td>
                  <td class="px-4 py-3 text-right">
                    {#if !$isStaff}
                      <!-- read-only for regular users -->
                    {:else if pp.link_id}
                      {@const lid = pp.link_id}
                      {#if isEditing}
                        <div class="flex items-center gap-1 justify-end">
                          <button
                            on:click={saveEditLink}
                            disabled={editLinkSaving || !editLinkUrl.trim()}
                            class="text-xs text-emerald-400 hover:text-emerald-300 disabled:opacity-50"
                          >
                            {editLinkSaving ? '...' : '✓'}
                          </button>
                          <button
                            on:click={cancelEditLink}
                            class="text-xs text-slate-500 hover:text-slate-300"
                          >
                            ✕
                          </button>
                        </div>
                      {:else}
                        <div class="flex items-center gap-2 justify-end">
                          <button
                            on:click={() => startEditLink(pp)}
                            class="text-xs text-slate-500 hover:text-violet-400"
                            title="Редагувати"
                          >
                            ✎
                          </button>
                          <button
                            on:click={() => handleDeleteLink(lid)}
                            class="text-xs text-red-400 hover:text-red-600"
                            title="Видалити"
                          >
                            ✕
                          </button>
                        </div>
                      {/if}
                    {:else}
                      <button
                        on:click={() => handleDeletePrice(pp.partner_id)}
                        class="text-xs text-red-400 hover:text-red-600"
                        title="Видалити ціну"
                      >
                        ✕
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

    {#if $isStaff}
    <Card title="Додати посилання партнера">
      <div class="space-y-3">
        <div class="flex gap-2">
          <select
            bind:value={linkPartnerId}
            class="flex-1 border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-none focus:ring-2 focus:ring-violet-500"
          >
            <option value="">Оберіть партнера...</option>
            {#each partners as p (p.id)}
              <option value={p.id}>
                {p.name}
              </option>
            {/each}
          </select>
          <button
            type="button"
            on:click={() => { showNewPartner = !showNewPartner; newPartnerError = ''; }}
            class="shrink-0 px-3 py-2 rounded-md text-sm font-medium border border-slate-700 text-slate-400 hover:bg-slate-800 transition-colors"
            title="Створити нового партнера"
          >+ Новий</button>
        </div>

        {#if showNewPartner}
          <div class="bg-slate-800 rounded-lg p-3 space-y-2 border border-slate-700">
            <Input bind:value={newPartnerName} placeholder="Назва партнера *" />
            <Input bind:value={newPartnerSite} placeholder="Сайт (напр. https://ktc.ua)" />
            {#if newPartnerError}
              <p class="text-xs text-red-400">{newPartnerError}</p>
            {/if}
            <div class="flex gap-2">
              <Button on:click={handleCreatePartner} disabled={newPartnerSaving || !newPartnerName.trim()} fullWidth>
                {newPartnerSaving ? 'Створення...' : 'Створити та обрати'}
              </Button>
              <button
                type="button"
                on:click={() => { showNewPartner = false; newPartnerName = ''; newPartnerSite = ''; }}
                class="px-3 py-2 rounded-md text-sm text-slate-500 hover:text-slate-300"
              >Скасувати</button>
            </div>
          </div>
        {/if}

        <Input bind:value={linkUrl} placeholder="URL товару на сайті партнера *" />
        <Input bind:value={linkArticle} placeholder="Артикул партнера (необов'язково)" />
        {#if linkUrl.trim() && !validLinkUrl}
          <p class="text-sm text-slate-500">URL має починатися з http:// або https://</p>
        {/if}
        {#if linkError}
          <p class="text-sm text-red-400">{linkError}</p>
        {/if}
        <Button
          on:click={handleAddLink}
          disabled={linkSaving || !linkPartnerId || !validLinkUrl}
          fullWidth
        >
          {linkSaving ? 'Зберігається...' : 'Додати посилання'}
        </Button>
      </div>
    </Card>
    {/if}
  {/if}
</div>
