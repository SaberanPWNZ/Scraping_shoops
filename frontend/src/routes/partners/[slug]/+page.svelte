<script lang="ts">
  import { partnersStore } from '#lib/stores/partners.ts';
  import { isStaff } from '#lib/stores/currentUser.ts';
  import { partnersApi } from '#lib/api/partners.ts';
  import { page } from '$app/state';
  import { onDestroy, untrack } from 'svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import SubscribeSelect from '#lib/components/SubscribeSelect.svelte';
  import PartnerDomains from '#lib/components/partner/PartnerDomains.svelte';
  import PartnerEditForm from '#lib/components/partner/PartnerEditForm.svelte';
  import PartnerItemsTable from '#lib/components/partner/PartnerItemsTable.svelte';
  import PartnerReport from '#lib/components/partner/PartnerReport.svelte';
  import { POLL_INTERVAL_MS, POLL_MAX_ATTEMPTS } from '#lib/config.ts';
  import { downloadBlob } from '#lib/download.ts';
  import { createPoller } from '#lib/poller.ts';

  let slug = $derived(page.params.slug as string);

  const poller = createPoller(() => partnersStore.loadPartnerSilent(slug), POLL_INTERVAL_MS, POLL_MAX_ATTEMPTS);
  const polling = poller.active;

  let editing = $state(false);

  onDestroy(poller.stop);

  $effect(() => {
    const current = slug;
    if (!current) return;
    untrack(() => {
      poller.stop();
      partnersStore.loadPartner(current);
    });
  });

  async function handleSaved(newSlug: string) {
    await partnersStore.loadPartner(newSlug);
    editing = false;
  }

  async function handleScrape() {
    if ($polling) { poller.stop(); return; }
    const p = $partnersStore.current;
    if (!p) return;
    try {
      const res = await partnersApi.scrapePartner(p.id);
      if (res.data.queued === 0) return;
      poller.start();
    } catch {
      partnersStore.loadPartner(slug);
    }
  }

  async function handleExportCsv() {
    const p = $partnersStore.current;
    if (!p) return;
    try {
      const res = await partnersApi.exportCsv(p.slug);
      downloadBlob(res.data, `${p.slug}_${new Date().toISOString().slice(0, 10)}.csv`);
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
      <PartnerEditForm partner={p} onSaved={handleSaved} onCancel={() => (editing = false)} />
    {/if}

    <div class="flex items-center justify-between mb-6">
      <div class="flex items-center gap-3 min-w-0">
        {#if p.logo_url}
          <img src={p.logo_url} alt={p.name} class="w-8 h-8 rounded-md shrink-0" />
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
      <div class="flex items-center gap-2 shrink-0 ml-4">
        {#key p.id}<SubscribeSelect partnerId={p.id} />{/key}
        <span
          class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium {p.is_active ? 'bg-emerald-900/60 text-emerald-300' : 'bg-slate-700 text-slate-400'}"
        >
          {p.is_active ? 'Активний' : 'Неактивний'}
        </span>
        {#if $isStaff}
        <button
          onclick={() => (editing = true)}
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 transition-colors"
        >
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
          </svg>
          Редагувати
        </button>
        {/if}
        <button
          onclick={handleExportCsv}
          disabled={!p.items.length}
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 disabled:opacity-40 transition-colors"
        >
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          CSV
        </button>
        <button
          onclick={handleScrape}
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium
            {$polling ? 'bg-slate-700 text-violet-300 hover:bg-slate-600' : 'bg-violet-600 hover:bg-violet-700 text-white'}
            transition-colors"
        >
          <svg class="w-3.5 h-3.5 {$polling ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          {#if $polling}
            <span class="inline-block w-1.5 h-1.5 rounded-full bg-blue-400 animate-ping mr-0.5"></span>
            Зупинити
          {:else}
            Оновити ціни
          {/if}
        </button>
      </div>
    </div>

    <div class="mb-6">
      <PartnerDomains partnerId={p.id} canEdit={$isStaff} />
    </div>

    <div class="mb-6">
      {#key p.slug}
        <PartnerReport slug={p.slug} />
      {/key}
    </div>

    <Card title="Товари ({p.items.length})">
      {#if p.items.length === 0}
        <p class="text-center text-slate-400 py-8">Немає прив'язаних товарів</p>
      {:else}
        <PartnerItemsTable items={p.items} polling={$polling} />
      {/if}
    </Card>
  {/if}
</div>
