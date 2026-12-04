<script lang="ts">
  import { onMount } from 'svelte';
  import { partnersApi, type PartnerReport } from '#lib/api/partners.ts';
  import Card from '#lib/components/ui/Card.svelte';
  import HappyFrost from '#lib/components/festive/HappyFrost.svelte';
  import ViolatorSack from '#lib/components/festive/ViolatorSack.svelte';
  import { pluralUk, type SackGift } from '#lib/festive.ts';
  import { festiveOn } from '#lib/stores/festive.ts';
  import RrpViolationsTable from '#lib/components/partner/RrpViolationsTable.svelte';
  import WeeklyBreachesChart from '#lib/components/partner/WeeklyBreachesChart.svelte';
  import { downloadBlob } from '#lib/download.ts';
  import { formatPrice } from '#lib/format.ts';
  import {
    DUMPING_PREVIEW,
    REPORT_PERIODS,
    breachesByItem,
    deviationClass,
    formatDeviation,
    periodLabel,
  } from '#lib/partnerReport.ts';

  interface Props {
    slug: string;
  }

  let { slug }: Props = $props();

  let weeks = $state(12);
  let report = $state<PartnerReport | null>(null);
  let loading = $state(false);
  let error = $state('');
  let exporting = $state(false);
  let showAll = $state(false);
  let request = 0;

  async function load() {
    const current = ++request;
    loading = true;
    error = '';
    try {
      const res = await partnersApi.report(slug, weeks);
      if (current !== request) return;
      report = res.data;
    } catch {
      if (current !== request) return;
      error = 'Не вдалося побудувати звіт';
    }
    loading = false;
  }

  function choose(period: number) {
    weeks = period;
    load();
  }

  async function exportXlsx() {
    exporting = true;
    try {
      const res = await partnersApi.reportXlsx(slug, weeks);
      downloadBlob(res.data, `${slug}_report_${new Date().toISOString().slice(0, 10)}.xlsx`);
    } catch {
      error = 'Не вдалося завантажити XLSX';
    }
    exporting = false;
  }

  onMount(load);

  let gifts = $derived<SackGift[]>(
    breachesByItem(report?.violations ?? []).map((item) => ({
      key: String(item.itemId),
      label: item.name,
      count: item.breaches,
      caption: pluralUk(item.breaches, ['порушення', 'порушення', 'порушень']),
      href: `/items/${item.itemId}`,
    }))
  );
  let period = $derived(weeks === 52 ? 'рік' : `${weeks} ${pluralUk(weeks, ['тиждень', 'тижні', 'тижнів'])}`);

  let rows = $derived(report ? (showAll ? report.dumping : report.dumping.slice(0, DUMPING_PREVIEW)) : []);
</script>

<Card>
  <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
    <h3 class="text-base font-semibold text-slate-200 tracking-wide">Звіт по партнеру</h3>
    <div class="flex items-center gap-2">
      {#each REPORT_PERIODS as period (period)}
        <button
          onclick={() => choose(period)}
          class="px-2.5 py-1 rounded text-xs font-medium transition-colors
            {weeks === period ? 'bg-violet-600 text-white' : 'text-slate-400 hover:bg-slate-700'}"
        >{periodLabel(period)}</button>
      {/each}
      <button
        onclick={exportXlsx}
        disabled={!report || exporting}
        class="ml-2 px-3 py-1 rounded-md text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 disabled:opacity-40"
      >{exporting ? 'Готую…' : 'XLSX'}</button>
    </div>
  </div>

  {#if error}
    <p class="text-sm text-red-400 mb-3">{error}</p>
  {/if}

  {#if loading && !report}
    <p class="text-center text-slate-400 py-8">Завантаження...</p>
  {:else if report}
    <div class="grid grid-cols-2 lg:grid-cols-5 gap-3 mb-5 {loading ? 'opacity-60' : ''}" data-testid="report-summary">
      <div class="bg-slate-800 rounded-lg border border-slate-700 p-3">
        <p class="text-xs text-slate-400">Нижче РРЦ</p>
        <p class="text-xl font-bold {report.below_rrp ? 'text-red-400' : 'text-slate-100'}">{report.below_rrp}</p>
        <p class="text-xs text-slate-500">з {report.with_rrp} товарів з РРЦ</p>
      </div>
      <div class="bg-slate-800 rounded-lg border border-slate-700 p-3">
        <p class="text-xs text-slate-400">Середнє відхилення</p>
        <p class="text-xl font-bold {deviationClass(report.avg_deviation_pct)}">{formatDeviation(report.avg_deviation_pct)}</p>
        <p class="text-xs text-slate-500">від РРЦ, товари в наявності</p>
      </div>
      <div class="bg-slate-800 rounded-lg border border-slate-700 p-3">
        <p class="text-xs text-slate-400">Нижче партнерської ціни</p>
        <p class="text-xl font-bold {report.below_wholesale ? 'text-red-400' : 'text-slate-100'}">{report.below_wholesale}</p>
        <p class="text-xs text-slate-500">ціна нижча за партнерську</p>
      </div>
      <div class="bg-slate-800 rounded-lg border border-slate-700 p-3">
        <p class="text-xs text-slate-400">В наявності</p>
        <p class="text-xl font-bold text-slate-100">{report.in_stock}</p>
        <p class="text-xs text-slate-500">немає: {report.out_of_stock}, без ціни: {report.no_price}</p>
      </div>
      <div class="bg-slate-800 rounded-lg border border-slate-700 p-3">
        <p class="text-xs text-slate-400">Не оновлюються</p>
        <p class="text-xl font-bold {report.failing_links ? 'text-amber-300' : 'text-slate-100'}">{report.failing_links}</p>
        <p class="text-xs text-slate-500">з {report.links} прив'язок</p>
      </div>
    </div>

    <h4 class="text-sm font-semibold text-slate-300 mb-2">Товари нижче РРЦ по тижнях</h4>
    <WeeklyBreachesChart weeks={report.weeks} />
    <p class="mt-1 mb-5 text-xs text-slate-500">Порівнюється з РРЦ, що діяла на момент перевірки ціни.</p>

    <h4 class="text-sm font-semibold text-slate-300 mb-2">Найбільший демпінг зараз ({report.dumping.length})</h4>
    {#if report.dumping.length === 0}
      <p class="text-sm text-slate-400 py-4">Усі товари в наявності продаються не нижче РРЦ.</p>
    {:else}
      <div class="overflow-x-auto">
        <table class="w-full text-sm" data-testid="report-dumping">
          <thead>
            <tr class="text-left text-xs text-slate-400 border-b border-slate-700">
              <th class="py-2 pr-3 font-medium">Товар</th>
              <th class="py-2 pr-3 font-medium">Артикул</th>
              <th class="py-2 pr-3 font-medium text-right">Ціна</th>
              <th class="py-2 pr-3 font-medium text-right">РРЦ</th>
              <th class="py-2 pr-3 font-medium text-right">Відхилення</th>
              <th class="py-2 font-medium text-right">Партнерська</th>
            </tr>
          </thead>
          <tbody>
            {#each rows as row (row.item_id)}
              <tr class="border-b border-slate-800">
                <td class="py-2 pr-3"><a href="/items/{row.item_id}" class="text-slate-200 hover:text-violet-400">{row.name}</a></td>
                <td class="py-2 pr-3 text-slate-400">{row.article ?? '—'}</td>
                <td class="py-2 pr-3 text-right"><a href={row.url} target="_blank" rel="noopener noreferrer" class="text-slate-200 hover:text-violet-400">{formatPrice(row.price)}</a></td>
                <td class="py-2 pr-3 text-right text-slate-400">{formatPrice(row.rrp)}</td>
                <td class="py-2 pr-3 text-right font-medium {deviationClass(row.deviation_pct)}">{formatDeviation(row.deviation_pct)}</td>
                <td class="py-2 text-right {row.below_wholesale ? 'text-red-400 font-medium' : 'text-slate-400'}">
                  {row.wholesale === null ? '—' : formatPrice(row.wholesale)}{row.below_wholesale ? ' ⛔' : ''}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      {#if report.dumping.length > DUMPING_PREVIEW}
        <button onclick={() => (showAll = !showAll)} class="mt-3 text-xs text-violet-400 hover:underline">
          {showAll ? 'Згорнути' : `Показати всі ${report.dumping.length}`}
        </button>
      {/if}
    {/if}

    <div class="mt-6">
      {#if $festiveOn && gifts.length > 0}
        <ViolatorSack
          {gifts}
          title="Дід Мороз висипав порушення за {period}"
          stats={[
            { label: 'Товарів з порушеннями', value: gifts.length },
            { label: 'порушень', value: report.violations.length },
          ]}
          hint="Клікніть подарунок, щоб відкрити товар."
        />
      {:else if $festiveOn}
        <HappyFrost
          title="Порушень немає — Дід Мороз задоволений!"
          text="За {period} ціна не опускалася нижче РРЦ. Гарних свят!"
        />
      {/if}
      <RrpViolationsTable {slug} violations={report.violations} generatedAt={report.generated_at} />
    </div>
  {/if}
</Card>
