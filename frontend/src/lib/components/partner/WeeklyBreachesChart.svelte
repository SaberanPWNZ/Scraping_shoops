<script lang="ts">
  import { onDestroy, untrack } from 'svelte';
  import { Chart, registerables } from 'chart.js';
  import type { WeekStat } from '#lib/api/partners.ts';
  import { breachShare, weekLabel } from '#lib/partnerReport.ts';

  Chart.register(...registerables);

  interface Props {
    weeks?: WeekStat[];
  }

  let { weeks = [] }: Props = $props();

  let canvas = $state<HTMLCanvasElement | undefined>();
  let chart: Chart<'bar'> | null = null;


  function render() {
    if (!canvas) return;
    const labels = weeks.map((w) => weekLabel(w.week_start));
    const datasets = [
      {
        label: 'Нижче РРЦ',
        data: weeks.map((w) => w.below_rrp),
        backgroundColor: '#ef4444',
        stack: 'items',
      },
      {
        label: 'Решта в наявності',
        data: weeks.map((w) => Math.max(w.observed - w.below_rrp, 0)),
        backgroundColor: '#334155',
        stack: 'items',
      },
    ];
    if (chart) {
      chart.data.labels = labels;
      chart.data.datasets = datasets;
      chart.update('none');
      return;
    }
    chart = new Chart(canvas, {
      type: 'bar',
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: '#94a3b8', font: { size: 12 }, usePointStyle: true, pointStyle: 'rect' } },
          tooltip: {
            backgroundColor: '#1e293b',
            titleColor: '#e2e8f0',
            bodyColor: '#cbd5e1',
            borderColor: '#334155',
            borderWidth: 1,
            callbacks: {
              title: (items) => (items.length ? `Тиждень з ${items[0].label}` : ''),
              footer(items) {
                const share = items.length ? breachShare(weeks[items[0].dataIndex]) : null;
                return share === null ? '' : `Нижче РРЦ: ${share}% товарів`;
              },
            },
          },
        },
        scales: {
          x: { stacked: true, ticks: { color: '#64748b' }, grid: { display: false } },
          y: { stacked: true, beginAtZero: true, ticks: { color: '#64748b', precision: 0 }, grid: { color: '#1e293b' } },
        },
      },
    });
  }

  $effect(() => {
    void [canvas, weeks];
    untrack(render);
  });

  onDestroy(() => {
    chart?.destroy();
    chart = null;
  });
</script>

<div class="w-full" style="height: 220px;">
  <canvas bind:this={canvas} aria-label="Товари партнера нижче РРЦ по тижнях"></canvas>
</div>
