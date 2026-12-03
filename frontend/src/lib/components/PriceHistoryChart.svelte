<script lang="ts">
  import { onDestroy, untrack } from 'svelte';
  import { Chart, registerables, type ChartDataset, type ScriptableLineSegmentContext } from 'chart.js';
  import type { PriceHistoryPoint } from '#lib/api/items.ts';
  import { partnerSeries, timeBounds, type ChartPoint } from '#lib/items/priceChart.ts';
  import { RRP_LABEL, hoveredAt } from '#lib/items/priceInForceMode.ts';

  Chart.register(...registerables);

  interface Props {
    data?: PriceHistoryPoint[];
    rrpPrice?: number | null;
  }

  let { data = [], rrpPrice = null }: Props = $props();

  let canvas = $state<HTMLCanvasElement | undefined>();
  let chart: Chart<'line', ChartPoint[]> | null = null;
  let bounds: [number, number] | null = null;

  const COLORS = [
    '#8b5cf6', '#06b6d4', '#f59e0b', '#ef4444', '#10b981',
    '#ec4899', '#6366f1', '#14b8a6', '#f97316', '#84cc16',
  ];
  const OUT_OF_STOCK_DASH = [3, 4];


  function outOfStock(points: ChartPoint[]) {
    return (ctx: ScriptableLineSegmentContext) =>
      points[ctx.p0DataIndex]?.available === false ? OUT_OF_STOCK_DASH : undefined;
  }

  function datasets(): ChartDataset<'line', ChartPoint[]>[] {
    const series = partnerSeries(data, Date.now());
    const result: ChartDataset<'line', ChartPoint[]>[] = series.map((s, i) => {
      const color = COLORS[i % COLORS.length];
      return {
        label: s.name,
        data: s.points,
        borderColor: color,
        backgroundColor: color,
        borderWidth: 2,
        stepped: 'before',
        pointRadius: (ctx) => ((ctx.raw as ChartPoint | undefined)?.extended ? 0 : 3),
        pointHoverRadius: 5,
        pointBackgroundColor: (ctx) => ((ctx.raw as ChartPoint | undefined)?.available === false ? 'transparent' : color),
        segment: { borderDash: outOfStock(s.points) },
        fill: false,
      };
    });

    bounds = timeBounds(series);
    if (rrpPrice && bounds) {
      result.push({
        label: RRP_LABEL,
        data: [
          { x: bounds[0], y: rrpPrice, available: true, extended: true },
          { x: bounds[1], y: rrpPrice, available: true, extended: true },
        ],
        borderColor: '#475569',
        backgroundColor: '#475569',
        borderWidth: 2,
        borderDash: [6, 4],
        pointRadius: 0,
        pointHoverRadius: 0,
        fill: false,
      });
    }
    return result;
  }

  function buildChart() {
    if (!canvas || data.length === 0) return;
    if (chart && chart.canvas !== canvas) {
      chart.destroy();
      chart = null;
    }

    if (chart) {
      chart.data.datasets = datasets();
      chart.options.scales!.x!.min = bounds?.[0];
      chart.options.scales!.x!.max = bounds?.[1];
      chart.update('none');
      return;
    }

    const initial = datasets();

    chart = new Chart<'line', ChartPoint[]>(canvas, {
      type: 'line',
      data: { datasets: initial },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'priceInForce', intersect: false },
        plugins: {
          legend: {
            labels: { color: '#94a3b8', font: { size: 12 }, usePointStyle: true, pointStyle: 'circle' },
          },
          tooltip: {
            position: 'cursor',
            backgroundColor: '#1e293b',
            titleColor: '#e2e8f0',
            bodyColor: '#cbd5e1',
            borderColor: '#334155',
            borderWidth: 1,
            filter: (item) => item.dataset.label !== RRP_LABEL,
            callbacks: {
              title(items) {
                if (!items.length) return '';
                const at = hoveredAt.get(items[0].chart) ?? (items[0].raw as ChartPoint).x;
                return new Date(at).toLocaleDateString('uk-UA', {
                  day: 'numeric', month: 'short', year: 'numeric',
                });
              },
              label(ctx) {
                const point = ctx.raw as ChartPoint;
                const stock = point.available ? '' : ' (немає в наявності)';
                return `${ctx.dataset.label}: ${point.y.toLocaleString('uk-UA')} ₴${stock}`;
              },
            },
          },
        },
        scales: {
          x: {
            type: 'linear',
            min: bounds?.[0],
            max: bounds?.[1],
            ticks: {
              color: '#64748b',
              callback(value) {
                return new Date(value as number).toLocaleDateString('uk-UA', { day: 'numeric', month: 'short' });
              },
              maxTicksLimit: 10,
            },
            grid: { color: '#1e293b' },
          },
          y: {
            ticks: {
              color: '#64748b',
              callback(value) {
                return `${Number(value).toLocaleString('uk-UA')} ₴`;
              },
            },
            grid: { color: '#1e293b' },
          },
        },
      },
    });
  }

  $effect(() => {
    void [canvas, data, rrpPrice];
    untrack(buildChart);
  });

  onDestroy(() => {
    chart?.destroy();
    chart = null;
  });
</script>

<div class="w-full" style="height: 340px;">
  {#if data.length === 0}
    <div class="flex items-center justify-center h-full text-slate-500 text-sm">
      Немає даних історії цін
    </div>
  {:else}
    <canvas bind:this={canvas}></canvas>
  {/if}
</div>
{#if data.length > 0}
  <p class="mt-2 text-xs text-slate-500">Пунктир — товару не було в наявності. Лінія тягнеться до поточного моменту за останньою відомою ціною.</p>
{/if}
