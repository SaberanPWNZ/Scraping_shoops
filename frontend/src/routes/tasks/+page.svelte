<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { tasksStore } from '$lib/stores/tasks';
  import { onMount, onDestroy } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import ScheduleOverview from '$lib/components/tasks/ScheduleOverview.svelte';
  import TaskHistoryItem from '$lib/components/tasks/TaskHistoryItem.svelte';
  import { POLL_INTERVAL_MS } from '$lib/config';
  import { createPoller } from '$lib/poller';

  let expandedId: number | null = null;
  const poller = createPoller(
    async () => {
      await tasksStore.loadProgress();
      const p = $tasksStore.scrapeProgress;
      const finished = !!p && (!p.active || (p.total > 0 && p.done >= p.total));
      if (finished) tasksStore.load();
      return finished;
    },
    POLL_INTERVAL_MS,
    Infinity
  );

  onMount(async () => {
    await tasksStore.load();
    await tasksStore.loadProgress();
    if ($tasksStore.scrapeProgress?.active) {
      poller.start();
    }
  });

  onDestroy(poller.stop);

  async function handleImport() {
    try {
      await tasksStore.importSheets();
    } catch (e) {
      alert(apiErrorMessage(e, 'Не вдалось імпортувати дані'));
    }
  }

  async function handleScrapeAll() {
    await tasksStore.scrapeAll();
    poller.start();
  }

  async function handleDelete(id: number) {
    if (!confirm('Видалити це завдання?')) return;
    await tasksStore.deleteTask(id);
  }

  function toggleExpand(id: number) {
    expandedId = expandedId === id ? null : id;
  }
</script>

<svelte:head>
  <title>Завдання - PricePulse</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-3 lg:px-5 py-8">
  <h1 class="text-2xl font-bold text-slate-100 mb-6">Завдання</h1>

  {#if $tasksStore.schedule}
    <ScheduleOverview schedule={$tasksStore.schedule} />

    <div class="mb-8"></div>
  {/if}

  <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
    <Card title="Каталог">
      <p class="text-sm text-slate-400 mb-4">
        Імпортувати товари з усіх активних джерел каталогу.
        <a href="/catalog" class="text-violet-400 hover:underline">Налаштувати джерела →</a>
      </p>
      <Button on:click={handleImport} disabled={$tasksStore.importing} fullWidth>
        {$tasksStore.importing ? 'Імпортується...' : 'Імпортувати каталог'}
      </Button>
      {#if $tasksStore.importResult}
        <div class="mt-3 text-sm text-emerald-300 bg-emerald-900/40 rounded p-3">
          Створено: {$tasksStore.importResult.created} &nbsp;·&nbsp;
          Оновлено: {$tasksStore.importResult.updated} &nbsp;·&nbsp;
          Пропущено: {$tasksStore.importResult.skipped}
        </div>
      {/if}
    </Card>

    <Card title="Парсинг">
      <p class="text-sm text-slate-400 mb-4">
        Запустити парсинг усіх активних посилань магазинів для оновлення цін.
      </p>
      {#if $tasksStore.scrapeProgress?.active && $tasksStore.scrapeProgress.total > 0}
        {@const pr = $tasksStore.scrapeProgress}
        {@const pct = Math.min(Math.round((pr.done / pr.total) * 100), 100)}
        <div class="mb-4">
          <div class="flex justify-between text-xs text-slate-400 mb-1">
            <span>{pr.done} / {pr.total}</span>
            <span>{pct}%</span>
          </div>
          <div class="w-full bg-slate-700 rounded-full h-2.5 overflow-hidden">
            <div
              class="bg-violet-500 h-2.5 rounded-full transition-all duration-500"
              style="width: {pct}%"
            ></div>
          </div>
        </div>
      {/if}
      <Button on:click={handleScrapeAll} variant="secondary" fullWidth disabled={$tasksStore.scrapeProgress?.active}>
        {$tasksStore.scrapeProgress?.active ? 'Оновлення...' : 'Оновити всі ціни'}
      </Button>
    </Card>
  </div>

  {#if $tasksStore.error}
    <div class="mb-6 bg-red-900/40 border border-red-800 rounded-lg p-4">
      <p class="text-red-300">{$tasksStore.error}</p>
    </div>
  {/if}

  <Card title="Історія завдань">
    {#if $tasksStore.loading && $tasksStore.tasks.length === 0}
      <p class="text-center text-slate-400 py-8">Завантаження...</p>
    {:else if $tasksStore.tasks.length === 0}
      <p class="text-center text-slate-400 py-8">Ще немає завдань</p>
    {:else}
      <div class="space-y-2">
        {#each $tasksStore.tasks as task (task.id)}
          <TaskHistoryItem
            {task}
            open={expandedId === task.id}
            onToggle={() => toggleExpand(task.id)}
            onDelete={() => handleDelete(task.id)}
          />
        {/each}
      </div>
    {/if}
  </Card>
</div>
