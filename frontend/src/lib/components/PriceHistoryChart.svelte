<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { Chart, registerables } from 'chart.js';
  import type { PriceHistoryPoint } from '$lib/api/items';

  Chart.register(...registerables);

  export let data: PriceHistoryPoint[] = [];
  export let rrpPrice: number | null = null;

  let canvas: HTMLCanvasElement;
  let chart: Chart | null = null;

  const COLORS = [
    '#8b5cf6', '#06b6d4', '#f59e0b', '#ef4444', '#10b981',
    '#ec4899', '#6366f1', '#14b8a6', '#f97316', '#84cc16',
  ];

  $: if (chart && data) buildChart();

  function groupByPartner(points: PriceHistoryPoint[]) {
    const groups = new Map<number, { name: string; points: PriceHistoryPoint[] }>();
    for (const p of points) {
      if (!groups.has(p.partner_id)) {
        groups.set(p.partner_id, { name: p.partner_name, points: [] });
      }
      groups.get(p.partner_id)!.points.push(p);
    }
    return groups;
  }

  function buildChart() {
    if (!canvas || data.length === 0) return;

    const groups = groupByPartner(data);
    let colorIdx = 0;

    const datasets = [...groups.entries()].map(([, group]) => {
      const color = COLORS[colorIdx++ % COLORS.length];
      return {
        label: group.name,
        data: group.points.map(p => ({ x: new Date(p.recorded_at).getTime(), y: p.price })),
        borderColor: color,
        backgroundColor: color + '20',
        borderWidth: 2,
        pointRadius: 3,
        pointHoverRadius: 5,
        tension: 0.3,
        fill: false,
      };
    });

    if (rrpPrice) {
      const allTimes = data.map(p => new Date(p.recorded_at).getTime());
      const min = Math.min(...allTimes);
      const max = Math.max(...allTimes);
      datasets.push({
        label: 'РРЦ',
        data: [{ x: min, y: rrpPrice }, { x: max, y: rrpPrice }],
        borderColor: '#475569',
        backgroundColor: 'transparent',
        borderWidth: 2,
        pointRadius: 0,
        pointHoverRadius: 0,
        tension: 0,
        fill: false,
        // @ts-expect-error chart.js typings omit borderDash on line datasets
        borderDash: [6, 4],
      });
    }

    if (chart) {
      chart.data.datasets = datasets;
      chart.update('none');
      return;
    }

    chart = new Chart(canvas, {
      type: 'line',
      data: { datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: {
            labels: { color: '#94a3b8', font: { size: 12 }, usePointStyle: true, pointStyle: 'circle' },
          },
          tooltip: {
            backgroundColor: '#1e293b',
            titleColor: '#e2e8f0',
            bodyColor: '#cbd5e1',
            borderColor: '#334155',
            borderWidth: 1,
            callbacks: {
              title(items) {
                if (!items.length) return '';
                return new Date(items[0].parsed.x ?? 0).toLocaleDateString('uk-UA', {
                  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
                });
              },
              label(ctx) {
                return `${ctx.dataset.label}: ${(ctx.parsed.y ?? 0).toLocaleString('uk-UA')} ₴`;
              },
            },
          },
        },
        scales: {
          x: {
            type: 'linear',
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

  onMount(() => {
    if (data.length > 0) buildChart();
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
