<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { page } from '$app/state';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { itemsApi, type ItemDetail } from '#lib/api/items.ts';
  import { partnersApi, type Partner } from '#lib/api/partners.ts';
  import AddPartnerLinkForm from '#lib/components/item/AddPartnerLinkForm.svelte';
  import DeleteItemButton from '#lib/components/item/DeleteItemButton.svelte';
  import ItemDetails from '#lib/components/item/ItemDetails.svelte';
  import PartnerPricesTable from '#lib/components/item/PartnerPricesTable.svelte';
  import PriceHistoryPanel from '#lib/components/item/PriceHistoryPanel.svelte';
  import RefreshPricesButton from '#lib/components/item/RefreshPricesButton.svelte';
  import SubscribeSelect from '#lib/components/SubscribeSelect.svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import { POLL_INTERVAL_MS, POLL_MAX_ATTEMPTS } from '#lib/config.ts';
  import { allLinksAttempted, pendingLinkIds } from '#lib/items/scrapeTracking.ts';
  import { createPoller } from '#lib/poller.ts';
  import { isStaff } from '#lib/stores/currentUser.ts';

  let item = $state<ItemDetail | null>(null);
  let partners = $state<Partner[]>([]);
  let deviceTypes = $state<string[]>([]);
  let loading = $state(true);
  let error = $state('');
  let scrapeStartedAt = $state<Date | null>(null);

  let itemId = $derived(Number(page.params.id));

  const poller = createPoller(
    async () => {
      await reloadSilently();
      return allLinksAttempted(linkedPrices, scrapeStartedAt);
    },
    POLL_INTERVAL_MS,
    POLL_MAX_ATTEMPTS
  );
  const polling = poller.active;

  let linkedPrices = $derived(item ? item.partner_prices.filter((pp) => pp.partner_url) : []);
  let staleLinkIds = $derived(pendingLinkIds(linkedPrices, $polling ? scrapeStartedAt : null));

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
        <div class="flex items-center gap-3 shrink-0">
          <SubscribeSelect itemId={item.id} />
          {#if $isStaff}
            <DeleteItemButton {itemId} onError={showError} />
          {/if}
        </div>
      </div>
      <ItemDetails bind:item bind:deviceTypes canEdit={$isStaff} onError={showError} />
    </div>

    <PriceHistoryPanel {itemId} rrpPrice={item.rrp_price} />

    <div class="mb-6">
      <div class="flex items-center justify-between mb-3">
        <h2 class="text-base font-semibold text-slate-100">Ціни партнерів ({item.partner_prices.length})</h2>
        <RefreshPricesButton polling={$polling} disabled={linkedPrices.length === 0} onClick={toggleScrape} />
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
