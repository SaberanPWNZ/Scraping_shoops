<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/stores';
  import { apiErrorMessage } from '$lib/api/client';
  import { itemsApi, type ItemDetail, type PartnerPrice } from '$lib/api/items';
  import { partnersApi, type Partner } from '$lib/api/partners';
  import AddPartnerLinkForm from '$lib/components/item/AddPartnerLinkForm.svelte';
  import ItemDetails from '$lib/components/item/ItemDetails.svelte';
  import PartnerPricesTable from '$lib/components/item/PartnerPricesTable.svelte';
  import PriceHistoryPanel from '$lib/components/item/PriceHistoryPanel.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import { POLL_INTERVAL_MS, POLL_MAX_ATTEMPTS } from '$lib/config';
  import { createPoller } from '$lib/poller';
  import { isStaff } from '$lib/stores/currentUser';

  let item: ItemDetail | null = null;
  let partners: Partner[] = [];
  let deviceTypes: string[] = [];
  let loading = true;
  let error = '';
  let deleting = false;
  let scrapeStartedAt: Date | null = null;

  $: itemId = Number($page.params.id);

  const poller = createPoller(
    async () => {
      await reloadSilently();
      return allLinksAttempted();
    },
    POLL_INTERVAL_MS,
    POLL_MAX_ATTEMPTS
  );
  const polling = poller.active;

  $: linkedPrices = item ? item.partner_prices.filter((pp) => pp.partner_url) : [];
  $: staleLinkIds = $polling && scrapeStartedAt
    ? new Set(linkedPrices.filter((pp) => !attemptedSince(pp, scrapeStartedAt!)).map((pp) => pp.link_id))
    : new Set<number | null>();

  function attemptedSince(pp: PartnerPrice, since: Date): boolean {
    const at = pp.last_attempt_at ?? pp.last_checked;
    return !!at && new Date(at) >= since;
  }

  function allLinksAttempted(): boolean {
    return !!scrapeStartedAt && linkedPrices.every((pp) => attemptedSince(pp, scrapeStartedAt!));
  }

  function showError(message: string) {
    error = message;
  }

  async function loadItem() {
    loading = true;
    error = '';
    try {
      item = (await itemsApi.get(itemId)).data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити товар');
    }
    loading = false;
  }

  async function reloadSilently() {
    try {
      item = (await itemsApi.get(itemId)).data;
    } catch {}
  }

  async function loadLookups() {
    const [partnersRes, typesRes] = await Promise.allSettled([partnersApi.list(), itemsApi.deviceTypes()]);
    if (partnersRes.status === 'fulfilled') partners = partnersRes.value.data;
    if (typesRes.status === 'fulfilled') deviceTypes = typesRes.value.data;
  }

  async function toggleScrape() {
    if ($polling) {
      poller.stop();
      return;
    }
    try {
      const res = await itemsApi.scrapeLinks(itemId);
      if (res.data.queued === 0) return;
      scrapeStartedAt = new Date();
      poller.start();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось запустити оновлення цін');
    }
  }

  async function linkAdded() {
    await loadItem();
    await toggleScrape();
  }

  async function deleteItem() {
    if (!confirm('Видалити цей товар? Всі посилання та ціни також будуть видалені.')) return;
    deleting = true;
    try {
      await itemsApi.delete(itemId);
      goto('/items');
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось видалити товар');
      deleting = false;
    }
  }

  onMount(() => Promise.all([loadItem(), loadLookups()]));
  onDestroy(poller.stop);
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
            on:click={deleteItem}
            disabled={deleting}
            class="shrink-0 px-3 py-1.5 rounded-md text-xs font-medium bg-red-900/40 text-red-400 hover:bg-red-900/60 border border-red-800 transition-colors disabled:opacity-50"
          >
            {deleting ? 'Видалення...' : 'Видалити товар'}
          </button>
        {/if}
      </div>
      <ItemDetails bind:item bind:deviceTypes canEdit={$isStaff} onError={showError} />
    </div>

    <PriceHistoryPanel {itemId} rrpPrice={item.rrp_price} />

    <div class="mb-6">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-base font-semibold text-slate-100">Ціни партнерів ({item.partner_prices.length})</h2>
        <div class="flex items-center gap-3">
          {#if $polling}
            <span class="text-xs text-violet-400 flex items-center gap-1">
              <span class="inline-block w-1.5 h-1.5 rounded-full bg-violet-400 animate-ping"></span>
              Оновлення...
            </span>
          {/if}
          <button
            on:click={toggleScrape}
            disabled={!$polling && linkedPrices.length === 0}
            class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-slate-700 hover:bg-slate-600
              {$polling ? 'text-violet-300' : 'text-slate-300'} disabled:opacity-40 transition-colors"
          >
            <svg class="w-3.5 h-3.5 {$polling ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            {$polling ? 'Зупинити' : 'Оновити ціни'}
          </button>
        </div>
      </div>

      {#if item.partner_prices.length === 0}
        <p class="text-center text-slate-400 py-6 bg-slate-900 rounded-lg border border-slate-700">Немає цін партнерів</p>
      {:else}
        <PartnerPricesTable
          {item}
          {partners}
          {staleLinkIds}
          canEdit={$isStaff}
          onChange={poller.stop}
          onChanged={loadItem}
          onError={showError}
        />
      {/if}
    </div>

    {#if $isStaff}
      <AddPartnerLinkForm {itemId} bind:partners onAdded={linkAdded} />
    {/if}
  {/if}
</div>
