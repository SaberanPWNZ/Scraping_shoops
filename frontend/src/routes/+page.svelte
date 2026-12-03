<script lang="ts">
  import { itemsStore } from '#lib/stores/items.ts';
  import { partnersStore } from '#lib/stores/partners.ts';
  import { tasksStore } from '#lib/stores/tasks.ts';
  import { onMount } from 'svelte';
  import { tweened } from 'svelte/motion';
  import { cubicOut } from 'svelte/easing';
  import Skeleton from '#lib/components/ui/Skeleton.svelte';
  import PartnerCarousel from '#lib/components/PartnerCarousel.svelte';
  import StatCard from '#lib/components/dashboard/StatCard.svelte';
  import ServiceHealth from '#lib/components/dashboard/ServiceHealth.svelte';
  import RecentItemsCard from '#lib/components/dashboard/RecentItemsCard.svelte';
  import RecentTasksCard from '#lib/components/dashboard/RecentTasksCard.svelte';
  import { scrollReveal } from '#lib/actions/animate.ts';
  import { systemApi, type Health, type Stats } from '#lib/api/system.ts';
  import { DASHBOARD_REFRESH_MS } from '#lib/config.ts';

  const counter = () => tweened(0, { duration: 1200, easing: cubicOut });
  const itemCount = counter();
  const partnerCount = counter();
  const taskCount = counter();
  const dumpingCount = counter();

  let health = $state<Health | null>(null);
  let stats = $state<Stats | null>(null);
  let statsLoading = $state(true);

  onMount(() => {
    Promise.all([
      itemsStore.loadItems(0, 5),
      partnersStore.load(),
      tasksStore.load(),
      loadHealth(),
      loadStats(),
    ]);

    const interval = setInterval(() => {
      loadHealth();
      loadStats();
    }, DASHBOARD_REFRESH_MS);

    return () => clearInterval(interval);
  });

  async function loadHealth() {
    try {
      health = (await systemApi.health()).data;
    } catch {
      health = { api: false, database: false, redis: false, celery: false, healthy: false };
    }
  }

  async function loadStats() {
    statsLoading = true;
    try {
      stats = (await systemApi.stats()).data;
      itemCount.set(stats.total_items);
      partnerCount.set(stats.active_partners);
      taskCount.set(stats.completed_tasks);
      dumpingCount.set(stats.dumping_count);
    } catch {
      stats = null;
    } finally {
      statsLoading = false;
    }
  }
</script>

<svelte:head>
  <title>Головна - PricePulse</title>
</svelte:head>

<div class="relative overflow-hidden">
  <div class="absolute inset-0 pointer-events-none" aria-hidden="true">
    <div class="absolute -top-40 -left-40 w-[600px] h-[600px] rounded-full opacity-[0.08]" style="background: radial-gradient(circle, #7c3aed 0%, transparent 70%); animation: gradient-shift 8s ease infinite; background-size: 200% 200%;"></div>
    <div class="absolute top-20 right-0 w-[400px] h-[400px] rounded-full opacity-[0.05]" style="background: radial-gradient(circle, #a78bfa 0%, transparent 70%);"></div>
  </div>

  <div class="relative max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 pt-16 pb-12">
    <div class="text-center mb-14">
      <p class="text-xs font-semibold tracking-[0.2em] uppercase text-violet-400 mb-4">Моніторинг цін</p>
      <h1 class="text-5xl sm:text-6xl font-black tracking-tight leading-[1.05] mb-5">
        <span class="gradient-text">Price</span><span class="text-white">Pulse</span>
      </h1>
      <p class="text-slate-400 text-lg max-w-md mx-auto">Автоматичне відстеження цін на товари у партнерських магазинах</p>
    </div>

    <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4 mb-14">
      <StatCard href="/items" label="Товарів" value={Math.round($itemCount)} loading={statsLoading} />
      <StatCard href="/partners" label="Партнери" value={Math.round($partnerCount)} loading={statsLoading} />
      <StatCard href="/items?filter=available" label="В наявності" value={stats?.available_items ?? 0} loading={statsLoading} valueClass="text-emerald-400" />
      <StatCard href="/tasks" label="Завдань виконано" value={Math.round($taskCount)} loading={statsLoading} />
      <StatCard
        href="/dumping"
        label="Демпінг"
        value={Math.round($dumpingCount)}
        loading={statsLoading}
        valueClass={$dumpingCount > 0 ? 'text-red-400' : 'text-emerald-400'}
      />
    </div>

    <div class="min-h-[44px] flex items-center justify-center gap-4 mb-14 flex-wrap">
      {#if health}
        <ServiceHealth {health} />
      {/if}
    </div>

    <div class="mb-14 -mx-4 sm:-mx-6 lg:-mx-8 min-h-[98px]">
      {#if $partnersStore.partners.length > 0}
        <div use:scrollReveal>
          <div class="flex items-center gap-4 px-4 sm:px-6 lg:px-8 mb-5">
            <p class="text-xs font-semibold tracking-[0.18em] uppercase text-slate-500">Партнери</p>
            <div class="flex-1 h-px bg-white/5"></div>
            <a href="/partners" class="text-xs text-violet-400 hover:text-violet-300 transition-colors font-medium">Всі →</a>
          </div>
          <div class="border-y border-white/5">
            <PartnerCarousel partners={$partnersStore.partners} />
          </div>
        </div>
      {:else if $partnersStore.loading}
        <Skeleton height="h-14" rounded="rounded-none" />
      {/if}
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-5">
      <div use:scrollReveal={{ delay: 0 }}>
        <RecentItemsCard />
      </div>

      <div use:scrollReveal={{ delay: 80 }}>
        <RecentTasksCard />
      </div>
    </div>
  </div>
</div>
