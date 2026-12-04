<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { itemsApi, type PartnerInsight, type PriceHistoryPoint, type RrpChange } from '#lib/api/items.ts';
  import PriceHistoryChart from '#lib/components/PriceHistoryChart.svelte';
  import { DATE_ONLY, formatDateTime, formatPrice } from '#lib/format.ts';
  import { recordedRrpChanges } from '#lib/items/priceChart.ts';

  interface Props {
    itemId: number;
    rrpPrice: number | null;
  }

  let { itemId, rrpPrice }: Props = $props();

  const PERIODS = [30, 90, 180, 365];

  let days = $state(90);
  let loading = $state(false);
  let error = $state('');
  let history = $state<PriceHistoryPoint[]>([]);
  let insights = $state<PartnerInsight[]>([]);
  let rrpHistory = $state<RrpChange[]>([]);
  let request = 0;

  async function load() {
    const current = ++request;
    loading = true;
    error = '';
    try {
      const [historyRes, insightsRes] = await Promise.all([
        itemsApi.priceHistory(itemId, days),
        itemsApi.priceInsights(itemId),
      ]);
      if (current !== request) return;
      history = historyRes.data;
      insights = insightsRes.data.partners;
    } catch {
      if (current !== request) return;
      error = 'Не вдалося завантажити історію цін';
    }
    loading = false;
  }

  async function loadRrpHistory() {
    try {
      rrpHistory = (await itemsApi.rrpHistory(itemId)).data;
    } catch {
      rrpHistory = [];
    }
  }

  function choose(period: number) {
    days = period;
    load();
  }

  onMount(load);

  $effect(() => {
    void rrpPrice;
    untrack(loadRrpHistory);
  });

  let rrpChanges = $derived(recordedRrpChanges(rrpHistory));
  let gridCols = $derived(insights.length === 1 ? 'grid-cols-1' : insights.length === 2 ? 'grid-cols-2' : 'grid-cols-2 lg:grid-cols-3');
</script>

<div class="mb-6 bg-slate-900 rounded-lg border border-slate-700 p-4">
  <div class="flex items-center justify-between mb-3">
    <h2 class="text-base font-semibold text-slate-100">Динаміка цін</h2>
    <div class="flex items-center gap-2">
      {#each PERIODS as period (period)}
        <button
          onclick={() => choose(period)}
          class="px-2.5 py-1 rounded text-xs font-medium transition-colors
            {days === period ? 'bg-violet-600 text-white' : 'text-slate-400 hover:bg-slate-700'}"
        >{period === 365 ? '1р' : `${period}д`}</button>
      {/each}
    </div>
  </div>
  {#if loading}
    <div class="flex items-center justify-center h-[340px] text-slate-500 text-sm">Завантаження...</div>
  {:else if error}
    <div class="flex flex-col items-center justify-center gap-2 h-[340px] text-sm">
      <span class="text-red-400">{error}</span>
      <button onclick={load} class="px-3 py-1 rounded-sm text-xs bg-slate-700 hover:bg-slate-600 text-slate-200">Спробувати ще</button>
    </div>
  {:else}
    <PriceHistoryChart data={history} {rrpHistory} />
  {/if}

  {#if rrpChanges.length > 0}
    <p class="mt-2 text-xs text-slate-400" data-testid="rrp-changes">
      Зміни РРЦ:
      {#each rrpChanges as change, i (change.valid_from)}
        {#if i > 0}<span class="text-slate-600"> · </span>{/if}
        <span class="whitespace-nowrap">{formatDateTime(change.valid_from, DATE_ONLY)} → <span class="text-slate-200">{formatPrice(change.rrp_price)}</span></span>
      {/each}
    </p>
  {/if}

  {#if insights.length > 0}
    <div class="mt-4 grid gap-3 {gridCols}">
      {#each insights as insight (insight.partner_id)}
        <div class="bg-slate-800 rounded-lg border border-slate-700 p-3 space-y-2">
          <p class="text-xs font-semibold text-slate-300 truncate">{insight.partner_name}</p>
          <div class="flex items-baseline gap-2">
            <span class="text-lg font-bold {insight.below_avg_90d ? 'text-emerald-400' : 'text-slate-100'}">
              {formatPrice(insight.current_price)}
            </span>
            {#if insight.below_avg_90d}
              <span class="text-[10px] font-bold px-1.5 py-0.5 rounded-sm bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">НИЖЧЕ СЕРЕДНЬОЇ</span>
            {/if}
          </div>
          <div class="flex gap-4 text-xs text-slate-400">
            <span>Min 30д: <span class="text-slate-200">{formatPrice(insight.min_30d)}</span></span>
            <span>Avg 90д: <span class="text-slate-200">{formatPrice(insight.avg_90d)}</span></span>
          </div>
        </div>
      {/each}
    </div>
  {/if}
</div>
