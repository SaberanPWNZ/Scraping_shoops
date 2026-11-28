<script lang="ts">
  import { itemsStore } from '$lib/stores/items';
  import { partnersStore } from '$lib/stores/partners';
  import { tasksStore } from '$lib/stores/tasks';
  import { onMount } from 'svelte';
  import { tweened } from 'svelte/motion';
  import { cubicOut } from 'svelte/easing';
  import Card from '$lib/components/ui/Card.svelte';
  import Skeleton from '$lib/components/ui/Skeleton.svelte';
  import PartnerCarousel from '$lib/components/PartnerCarousel.svelte';
  import { scrollReveal } from '$lib/actions/animate';
  import { api } from '$lib/api/client';

  const itemCount = tweened(0, { duration: 1200, easing: cubicOut });
  const partnerCount = tweened(0, { duration: 1200, easing: cubicOut });
  const taskCount = tweened(0, { duration: 1200, easing: cubicOut });
  const linkCount = tweened(0, { duration: 1200, easing: cubicOut });
  const dumpingCount = tweened(0, { duration: 1200, easing: cubicOut });

  interface Health {
    api: boolean;
    database: boolean;
    redis: boolean;
    celery: boolean;
    healthy: boolean;
  }

  interface Stats {
    total_items: number;
    active_partners: number;
    completed_tasks: number;
    total_links: number;
    available_items: number;
    dumping_count: number;
  }

  let health: Health | null = null;
  let stats: Stats | null = null;
  let statsLoading = true;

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
    }, 30000);

    return () => clearInterval(interval);
  });

  async function loadHealth() {
    try {
      const res = await api.get<Health>('/health');
      health = res.data;
    } catch {
      health = { api: false, database: false, redis: false, celery: false, healthy: false };
    }
  }

  async function loadStats() {
    statsLoading = true;
    try {
      const res = await api.get<Stats>('/stats');
      stats = res.data;
      itemCount.set(stats.total_items);
      partnerCount.set(stats.active_partners);
      taskCount.set(stats.completed_tasks);
      linkCount.set(stats.total_links);
      dumpingCount.set(stats.dumping_count);
    } catch {
      stats = null;
    } finally {
      statsLoading = false;
    }
  }

  const serviceLabels: Record<string, string> = {
    api: 'API',
    database: 'Database',
    redis: 'Redis',
    celery: 'Celery',
  };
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
      <a href="/items" class="group block col-span-1">
        <div class="glass-card rounded-xl p-5 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer h-full">
          <p class="text-xs font-semibold tracking-[0.13em] uppercase text-slate-500 mb-3">Товарів</p>
          <div class="h-10 flex items-center">
            {#if statsLoading}
              <Skeleton height="h-10" width="w-20" />
            {:else}
              <div class="text-4xl font-black text-white tabular-nums">{Math.round($itemCount)}</div>
            {/if}
          </div>
          <p class="text-xs text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
        </div>
      </a>

      <a href="/partners" class="group block col-span-1">
        <div class="glass-card rounded-xl p-5 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer h-full">
          <p class="text-xs font-semibold tracking-[0.13em] uppercase text-slate-500 mb-3">Партнери</p>
          <div class="h-10 flex items-center">
            {#if statsLoading}
              <Skeleton height="h-10" width="w-20" />
            {:else}
              <div class="text-4xl font-black text-white tabular-nums">{Math.round($partnerCount)}</div>
            {/if}
          </div>
          <p class="text-xs text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
        </div>
      </a>

      <a href="/items?filter=available" class="group block col-span-1">
        <div class="glass-card rounded-xl p-5 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer h-full">
          <p class="text-xs font-semibold tracking-[0.13em] uppercase text-slate-500 mb-3">В наявності</p>
          <div class="h-10 flex items-center">
            {#if statsLoading}
              <Skeleton height="h-10" width="w-20" />
            {:else}
              <div class="text-4xl font-black text-emerald-400 tabular-nums">{stats?.available_items ?? 0}</div>
            {/if}
          </div>
          <p class="text-xs text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
        </div>
      </a>

      <a href="/tasks" class="group block col-span-1">
        <div class="glass-card rounded-xl p-5 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer h-full">
          <p class="text-xs font-semibold tracking-[0.13em] uppercase text-slate-500 mb-3">Завдань виконано</p>
          <div class="h-10 flex items-center">
            {#if statsLoading}
              <Skeleton height="h-10" width="w-20" />
            {:else}
              <div class="text-4xl font-black text-white tabular-nums">{Math.round($taskCount)}</div>
            {/if}
          </div>
          <p class="text-xs text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
        </div>
      </a>

      <a href="/dumping" class="group block col-span-1">
        <div class="glass-card rounded-xl p-5 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer h-full">
          <p class="text-xs font-semibold tracking-[0.13em] uppercase text-slate-500 mb-3">Демпінг</p>
          <div class="h-10 flex items-center">
            {#if statsLoading}
              <Skeleton height="h-10" width="w-20" />
            {:else}
              <div class="text-4xl font-black tabular-nums {($dumpingCount > 0) ? 'text-red-400' : 'text-emerald-400'}">{Math.round($dumpingCount)}</div>
            {/if}
          </div>
          <p class="text-xs text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
        </div>
      </a>
    </div>

    <div class="min-h-[44px] flex items-center justify-center gap-4 mb-14 flex-wrap">
      {#if health}
        {#each ['api', 'database', 'redis', 'celery'] as key (key)}
          {@const ok = key === 'api' ? health.api : key === 'database' ? health.database : key === 'redis' ? health.redis : health.celery}
          {@const label = serviceLabels[key]}
          <div class="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/[0.03] border border-white/[0.06]">
            <span class="w-2 h-2 rounded-full {ok ? 'bg-emerald-400' : 'bg-red-400'}" style="{ok ? 'box-shadow: 0 0 6px rgba(52,211,153,0.5)' : 'box-shadow: 0 0 6px rgba(248,113,113,0.5)'}"></span>
            <span class="text-xs font-medium {ok ? 'text-slate-400' : 'text-red-400'}">{label}</span>
          </div>
        {/each}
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
        <Card title="Останні товари">
          {#if $itemsStore.loading}
            <div class="space-y-3">
              {#each Array(5) as _, i (i)}
                <Skeleton height="h-10" />
              {/each}
            </div>
          {:else if $itemsStore.items.length === 0}
            <p class="text-slate-500 text-sm py-4 text-center">Товарів не знайдено</p>
          {:else}
            <div class="space-y-1">
              {#each $itemsStore.items.slice(0, 5) as item (item.id)}
                <a href="/items/{item.id}" class="flex justify-between items-center py-2.5 px-2 -mx-2 rounded-lg hover:bg-white/5 transition-colors group">
                  <div>
                    <h3 class="font-medium text-sm text-slate-200 group-hover:text-white transition-colors">{item.name}</h3>
                    <p class="text-xs text-slate-500 mt-0.5">{item.article || '—'}</p>
                  </div>
                  {#if item.rrp_price}
                    <p class="font-semibold text-sm text-violet-300">{item.rrp_price} ₴</p>
                  {/if}
                </a>
              {/each}
            </div>
            <div class="mt-4 pt-4 border-t border-white/5">
              <a href="/items" class="text-violet-400 hover:text-violet-300 font-medium text-sm transition-colors">Всі товари →</a>
            </div>
          {/if}
        </Card>
      </div>

      <div use:scrollReveal={{ delay: 80 }}>
        <Card title="Останні завдання">
          {#if $tasksStore.loading}
            <div class="space-y-3">
              {#each Array(5) as _, i (i)}
                <Skeleton height="h-10" />
              {/each}
            </div>
          {:else if $tasksStore.tasks.length === 0}
            <p class="text-slate-500 text-sm py-4 text-center">Завдань немає</p>
          {:else}
            <div class="space-y-1">
              {#each $tasksStore.tasks.slice(0, 5) as task (task.id)}
                <div class="flex justify-between items-center py-2.5 px-2 -mx-2 rounded-lg hover:bg-white/5 transition-colors">
                  <div>
                    <p class="text-sm text-slate-200 font-medium">{task.name ?? 'Завдання'}</p>
                    <p class="text-xs text-slate-500 mt-0.5">{new Date(task.created_at).toLocaleDateString('uk-UA')}</p>
                  </div>
                  <span class="text-xs px-2 py-0.5 rounded-full font-medium {task.status === 'SUCCESS' ? 'bg-emerald-500/10 text-emerald-400' : task.status === 'FAILURE' ? 'bg-red-500/10 text-red-400' : 'bg-violet-500/10 text-violet-400'}">
                    {task.status}
                  </span>
                </div>
              {/each}
            </div>
            <div class="mt-4 pt-4 border-t border-white/5">
              <a href="/tasks" class="text-violet-400 hover:text-violet-300 font-medium text-sm transition-colors">Всі завдання →</a>
            </div>
          {/if}
        </Card>
      </div>
    </div>
  </div>
</div>
