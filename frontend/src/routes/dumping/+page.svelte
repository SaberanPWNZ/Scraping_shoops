<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { itemsApi, type DumpingRow } from '#lib/api/items.ts';
  import DumpingFilters from '#lib/components/dumping/DumpingFilters.svelte';
  import DumpingTable from '#lib/components/dumping/DumpingTable.svelte';
  import HappyFrost from '#lib/components/festive/HappyFrost.svelte';
  import ViolatorSack from '#lib/components/festive/ViolatorSack.svelte';
  import { downloadBlob } from '#lib/download.ts';
  import {
    DEFAULT_DUMPING_SORT,
    filterDumping,
    sortDumping,
    violatorsByPartner,
    type DumpingFilters as Filters,
  } from '#lib/dumping.ts';
  import { uniqueSorted } from '#lib/items/listing.ts';
  import { pluralUk, type SackGift } from '#lib/festive.ts';
  import { festiveOn } from '#lib/stores/festive.ts';

  let rows = $state<DumpingRow[]>([]);
  let loading = $state(true);
  let error = $state('');
  let filters = $state<Filters>({ partner: '', brand: '', query: '' });
  let sort = $state(DEFAULT_DUMPING_SORT);

  let partners = $derived(uniqueSorted(rows.map((r) => r.partner_name)));
  let brands = $derived(uniqueSorted(rows.map((r) => r.brand)));
  let filteredRows = $derived(sortDumping(filterDumping(rows, filters), sort));
  let gifts = $derived<SackGift[]>(
    violatorsByPartner(rows).map((v) => ({
      key: v.partner,
      label: v.partner,
      count: v.items,
      caption: pluralUk(v.items, ['товар', 'товари', 'товарів']),
    }))
  );

  function pickPartner(partner: string) {
    filters.partner = filters.partner === partner ? '' : partner;
  }

  async function loadReport() {
    loading = true;
    error = '';
    try {
      rows = (await itemsApi.dumpingReport()).data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити звіт');
    } finally {
      loading = false;
    }
  }

  async function handleDownloadCsv() {
    try {
      const res = await itemsApi.dumpingCsv();
      const blob = new Blob([res.data], { type: 'text/csv;charset=utf-8;' });
      downloadBlob(blob, `dumping_${new Date().toISOString().slice(0, 10)}.csv`);
    } catch {
      alert('Не вдалось завантажити CSV');
    }
  }

  onMount(loadReport);
</script>

<svelte:head>
  <title>Демпінг — PricePulse</title>
</svelte:head>

<div class="max-w-7xl mx-auto px-3 lg:px-5 py-8">
  <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 mb-6">
    <div>
      <h1 class="text-2xl font-bold text-slate-100">Демпінг</h1>
      <p class="text-sm text-slate-500 mt-1">
        Товари, де ціна партнера нижче РРЦ
        {#if !loading}
          <span class="text-violet-400 font-semibold">({filteredRows.length})</span>
        {/if}
      </p>
    </div>

    <button
      onclick={handleDownloadCsv}
      disabled={loading || rows.length === 0}
      class="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all
        {rows.length === 0 ? 'bg-slate-800 text-slate-600 cursor-not-allowed' : 'bg-violet-600 hover:bg-violet-500 text-white'}"
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
        <polyline points="7 10 12 15 17 10"/>
        <line x1="12" y1="15" x2="12" y2="3"/>
      </svg>
      Завантажити CSV
    </button>
  </div>

  {#if $festiveOn && !loading && gifts.length > 0}
    <ViolatorSack
      {gifts}
      title="Дід Мороз висипав порушників РРЦ"
      stats={[
        { label: 'Магазинів', value: gifts.length },
        { label: 'товарів з порушеннями', value: new Set(rows.map((r) => r.item_id)).size },
      ]}
      hint="Клікніть подарунок, щоб відфільтрувати таблицю."
      active={filters.partner}
      onpick={pickPartner}
    />
  {/if}

  <DumpingFilters bind:filters {partners} {brands} />

  {#if loading}
    <div class="flex items-center justify-center py-20">
      <div class="w-8 h-8 border-2 border-violet-500 border-t-transparent rounded-full animate-spin"></div>
    </div>
  {:else if error}
    <div class="bg-red-900/30 border border-red-500/30 text-red-300 rounded-lg px-4 py-3 text-sm">{error}</div>
  {:else if rows.length === 0 && $festiveOn}
    <HappyFrost title="Порушників немає — Дід Мороз задоволений!" text="Усі ціни партнерів відповідають РРЦ. Гарних свят!" />
  {:else if rows.length === 0}
    <div class="text-center py-20">
      <div class="text-4xl mb-3">✅</div>
      <p class="text-lg text-slate-400">Демпінгу не виявлено</p>
      <p class="text-sm text-slate-600 mt-1">Всі ціни партнерів відповідають РРЦ</p>
    </div>
  {:else}
    <DumpingTable rows={filteredRows} bind:sort />

    {#if filteredRows.length === 0 && rows.length > 0}
      <p class="text-center text-slate-500 py-10">Нічого не знайдено за вибраними фільтрами</p>
    {/if}
  {/if}
</div>
