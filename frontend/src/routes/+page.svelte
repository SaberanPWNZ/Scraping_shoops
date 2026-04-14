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

  interface Health {
    api: boolean;
    database: boolean;
    redis: boolean;
    celery: boolean;
    healthy: boolean;
  }

  let health: Health | null = null;

  onMount(async () => {
    await Promise.all([
      itemsStore.loadItems(0, 20),
      partnersStore.load(),
      tasksStore.load(),
      loadHealth(),
    ]);
  });

  async function loadHealth() {
    try {
      const res = await api.get<Health>('/health');
      health = res.data;
    } catch {
      health = { api: false, database: false, redis: false, celery: false, healthy: false };
    }
  }

  $: if ($itemsStore.items.length) itemCount.set($itemsStore.items.length);
  $: if ($partnersStore.partners.length) partnerCount.set($partnersStore.partners.length);
  $: if ($tasksStore.tasks.length) taskCount.set($tasksStore.tasks.length);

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

    <div class="grid grid-cols-1 md:grid-cols-3 gap-5 mb-14">
      <a href="/items" class="group block">
        <div class="glass-card rounded-xl p-6 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer">
          <p class="text-xs font-semibold tracking-[0.15em] uppercase text-slate-500 mb-3">Товарів у каталозі</p>
          {#if $itemsStore.loading}
            <Skeleton height="h-10" width="w-24" />
          {:else}
            <div class="text-5xl font-black text-white tabular-nums">{Math.round($itemCount)}</div>
          {/if}
          <p class="text-sm text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
        </div>
      </a>

      <a href="/partners" class="group block">
        <div class="glass-card rounded-xl p-6 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer">
          <p class="text-xs font-semibold tracking-[0.15em] uppercase text-slate-500 mb-3">Активні партнери</p>
          {#if $partnersStore.loading}
            <Skeleton height="h-10" width="w-24" />
          {:else}
            <div class="text-5xl font-black text-white tabular-nums">{Math.round($partnerCount)}</div>
          {/if}
          <p class="text-sm text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
        </div>
      </a>

      <a href="/tasks" class="group block">
        <div class="glass-card rounded-xl p-6 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer">
          <p class="text-xs font-semibold tracking-[0.15em] uppercase text-slate-500 mb-3">Виконано завдань</p>
          {#if $tasksStore.loading}
            <Skeleton height="h-10" width="w-24" />
          {:else}
            <div class="text-5xl font-black text-white tabular-nums">{Math.round($taskCount)}</div>
          {/if}
          <p class="text-sm text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
        </div>
      </a>
    </div>

    {#if health}
      <div class="flex items-center justify-center gap-4 mb-14 flex-wrap">
        {#each ['api', 'database', 'redis', 'celery'] as key}
          {@const ok = key === 'api' ? health.api : key === 'database' ? health.database : key === 'redis' ? health.redis : health.celery}
          {@const label = serviceLabels[key]}
          <div class="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/[0.03] border border-white/[0.06]">
            <span class="w-2 h-2 rounded-full {ok ? 'bg-emerald-400' : 'bg-red-400'}" style="{ok ? 'box-shadow: 0 0 6px rgba(52,211,153,0.5)' : 'box-shadow: 0 0 6px rgba(248,113,113,0.5)'}"></span>
            <span class="text-xs font-medium {ok ? 'text-slate-400' : 'text-red-400'}">{label}</span>
          </div>
        {/each}
      </div>
    {/if}

    {#if $partnersStore.partners.length > 0}
      <div class="mb-14 -mx-4 sm:-mx-6 lg:-mx-8" use:scrollReveal>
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
      <div class="mb-14">
        <Skeleton height="h-14" rounded="rounded-none" />
      </div>
    {/if}

    <div class="grid grid-cols-1 lg:grid-cols-2 gap-5">
      <div use:scrollReveal={{ delay: 0 }}>
        <Card title="Останні товари">
          {#if $itemsStore.loading}
            <div class="space-y-3">
              {#each Array(5) as _}
                <Skeleton height="h-10" />
              {/each}
            </div>
          {:else if $itemsStore.items.length === 0}
            <p class="text-slate-500 text-sm py-4 text-center">Товарів не знайдено</p>
          {:else}
            <div class="space-y-1">
              {#each $itemsStore.items.slice(0, 5) as item}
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
              {#each Array(5) as _}
                <Skeleton height="h-10" />
              {/each}
            </div>
          {:else if $tasksStore.tasks.length === 0}
            <p class="text-slate-500 text-sm py-4 text-center">Завдань немає</p>
          {:else}
            <div class="space-y-1">
              {#each $tasksStore.tasks.slice(0, 5) as task}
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
