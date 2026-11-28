<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { tasksStore } from '$lib/stores/tasks';
  import { onMount, onDestroy } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import { POLL_INTERVAL_MS } from '$lib/config';

  let expandedId: number | null = null;
  let progressInterval: ReturnType<typeof setInterval> | null = null;

  onMount(async () => {
    await tasksStore.load();
    await tasksStore.loadProgress();
    if ($tasksStore.scrapeProgress?.active) {
      startPolling();
    }
  });

  onDestroy(() => {
    stopPolling();
  });

  function startPolling() {
    stopPolling();
    progressInterval = setInterval(async () => {
      await tasksStore.loadProgress();
      const p = $tasksStore.scrapeProgress;
      if (p && (!p.active || (p.total > 0 && p.done >= p.total))) {
        stopPolling();
        tasksStore.load();
      }
    }, POLL_INTERVAL_MS);
  }

  function stopPolling() {
    if (progressInterval) {
      clearInterval(progressInterval);
      progressInterval = null;
    }
  }

  async function handleImport() {
    try {
      await tasksStore.importSheets();
    } catch (e) {
      alert(apiErrorMessage(e, 'Не вдалось імпортувати дані'));
    }
  }

  async function handleScrapeAll() {
    await tasksStore.scrapeAll();
    startPolling();
  }

  async function handleDelete(id: number) {
    if (!confirm('Видалити це завдання?')) return;
    await tasksStore.deleteTask(id);
  }

  function toggleExpand(id: number) {
    expandedId = expandedId === id ? null : id;
  }

  function statusStyle(status: string): { label: string; badge: string; ring: string } {
    switch (status) {
      case 'completed': return { label: 'Завершено', badge: 'bg-emerald-900/60 text-emerald-300', ring: 'ring-2 ring-emerald-500' };
      case 'running':   return { label: 'Виконується', badge: 'bg-blue-900/60 text-blue-300',  ring: 'ring-2 ring-blue-400' };
      case 'failed':    return { label: 'Помилка',    badge: 'bg-red-900/60 text-red-300',    ring: 'ring-2 ring-red-400' };
      default:          return { label: 'Очікує',   badge: 'bg-yellow-900/60 text-yellow-300', ring: 'ring-2 ring-yellow-400' };
    }
  }

  function formatDate(dt: string | null): string {
    if (!dt) return '—';
    return new Date(dt).toLocaleString('uk-UA');
  }

  function timeAgo(dt: string | null): string {
    if (!dt) return '—';
    const diff = Date.now() - new Date(dt).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return 'щойно';
    if (mins < 60) return `${mins} хв тому`;
    const hours = Math.floor(mins / 60);
    if (hours < 24) return `${hours} год тому`;
    const days = Math.floor(hours / 24);
    return `${days} дн тому`;
  }
</script>

<svelte:head>
  <title>Завдання - PricePulse</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-3 lg:px-5 py-8">
  <h1 class="text-2xl font-bold text-slate-100 mb-6">Завдання</h1>

  {#if $tasksStore.schedule}
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
      <div class="bg-slate-900 rounded-lg border border-slate-700 p-4">
        <p class="text-xs text-slate-500 uppercase tracking-wider mb-1">Beat</p>
        {#if $tasksStore.schedule.beat_active}
          <p class="text-lg font-bold text-emerald-400">Активний</p>
        {:else}
          <p class="text-lg font-bold text-yellow-400">Зайнятий</p>
        {/if}
      </div>
      <div class="bg-slate-900 rounded-lg border border-slate-700 p-4">
        <p class="text-xs text-slate-500 uppercase tracking-wider mb-1">Активних посилань</p>
        <p class="text-lg font-bold text-slate-100">{$tasksStore.schedule.total_links}</p>
      </div>
      <div class="bg-slate-900 rounded-lg border border-slate-700 p-4">
        <p class="text-xs text-slate-500 uppercase tracking-wider mb-1">Остання перевірка</p>
        <p class="text-lg font-bold text-slate-100">{timeAgo($tasksStore.schedule.last_price_check)}</p>
        <p class="text-xs text-slate-500 mt-0.5">{formatDate($tasksStore.schedule.last_price_check)}</p>
      </div>
      <div class="bg-slate-900 rounded-lg border border-slate-700 p-4">
        <p class="text-xs text-slate-500 uppercase tracking-wider mb-1">Найстаріша перевірка</p>
        <p class="text-lg font-bold text-slate-100">{timeAgo($tasksStore.schedule.oldest_price_check)}</p>
        <p class="text-xs text-slate-500 mt-0.5">{formatDate($tasksStore.schedule.oldest_price_check)}</p>
        {#if $tasksStore.schedule.oldest_link}
          {@const ol = $tasksStore.schedule.oldest_link}
          <div class="mt-2 pt-2 border-t border-slate-700">
            <p class="text-xs text-slate-300 truncate">{ol.item_name}</p>
            <p class="text-xs text-slate-500 truncate">{ol.partner_name}</p>
            {#if ol.url}
              <a href={ol.url} target="_blank" rel="noopener noreferrer" class="text-xs text-violet-400 hover:text-violet-300 truncate block mt-0.5">
                Відкрити →
              </a>
            {/if}
          </div>
        {/if}
      </div>
    </div>

    <Card title="Розклад автозадач">
      <div class="overflow-x-auto -mx-6 px-6">
        <table class="w-full text-sm">
          <thead>
            <tr class="text-left text-slate-500 text-xs uppercase tracking-wider">
              <th class="pb-2 pr-4">Назва</th>
              <th class="pb-2 pr-4">Задача</th>
              <th class="pb-2">Розклад</th>
            </tr>
          </thead>
          <tbody class="text-slate-300">
            {#each $tasksStore.schedule.schedules as s (s.name)}
              <tr class="border-t border-slate-800">
                <td class="py-2 pr-4 font-medium">{s.name}</td>
                <td class="py-2 pr-4 font-mono text-xs text-slate-500">{s.task}</td>
                <td class="py-2">{s.schedule}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </Card>

    <div class="mb-8"></div>
  {/if}

  <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
    <Card title="Google Sheets">
      <p class="text-sm text-slate-400 mb-4">
        Імпортувати товари з Google Sheets, налаштованих у змінних оточення.
      </p>
      <Button on:click={handleImport} disabled={$tasksStore.importing} fullWidth>
        {$tasksStore.importing ? 'Імпортується...' : 'Імпортувати з Sheets'}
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
        Запустити парсинг усіх відстежуваних URL для оновлення цін.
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
          {@const s = statusStyle(task.status)}
          {@const isOpen = expandedId === task.id}
          <div class="rounded-lg border border-slate-700 overflow-hidden {s.ring}">
            <div class="flex items-center gap-4 px-4 py-3 bg-slate-900">
              <div class="flex-1 min-w-0">
                <p class="font-medium text-slate-100 text-sm truncate">{task.name}</p>
                <p class="text-xs text-slate-500 mt-0.5">{formatDate(task.created_at)} → {formatDate(task.completed_at)}</p>
                {#if task.error_message}
                  <p class="text-xs text-red-400 mt-0.5 truncate">{task.error_message}</p>
                {/if}
              </div>
              <span class="shrink-0 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium {s.badge}">
                {s.label}
              </span>
              <span class="shrink-0 text-sm font-semibold text-slate-300 w-10 text-right">{task.items_found}</span>
              {#if task.details_json}
                <button
                  on:click={() => toggleExpand(task.id)}
                  class="shrink-0 text-xs text-slate-500 hover:text-slate-300 transition-colors"
                  title="Деталі"
                >
                  {isOpen ? '▲' : '▼'}
                </button>
              {:else}
                <span class="w-4"></span>
              {/if}
              <button
                on:click={() => handleDelete(task.id)}
                class="shrink-0 text-xs text-red-400 hover:text-red-600"
              >
                ✕
              </button>
            </div>

            {#if isOpen && task.details_json}
              <div class="border-t border-slate-700 bg-slate-800 px-4 py-3 grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                <div>
                  <p class="font-semibold text-emerald-400 mb-1">Створено ({task.details_json.items_created.length})</p>
                  <div class="space-y-0.5 max-h-48 overflow-y-auto">
                    {#each task.details_json.items_created as it, i (i)}
                      <p class="font-mono text-slate-400">{it.article} <span class="text-slate-500">{it.name}</span></p>
                    {:else}
                      <p class="text-slate-500 italic">Немає</p>
                    {/each}
                  </div>
                </div>
                <div>
                  <p class="font-semibold text-blue-400 mb-1">Оновлено ({task.details_json.items_updated.length})</p>
                  <div class="space-y-0.5 max-h-48 overflow-y-auto">
                    {#each task.details_json.items_updated as it, i (i)}
                      <p class="font-mono text-slate-400">{it.article} <span class="text-slate-500">{it.name}</span></p>
                    {:else}
                      <p class="text-slate-500 italic">Немає</p>
                    {/each}
                  </div>
                </div>
                <div>
                  <p class="font-semibold text-red-400 mb-1">Помилки ({task.details_json.errors.length})</p>
                  <div class="space-y-0.5 max-h-48 overflow-y-auto">
                    {#each task.details_json.errors as err, i (i)}
                      <p class="text-red-400">{err}</p>
                    {:else}
                      <p class="text-slate-500 italic">Немає</p>
                    {/each}
                  </div>
                </div>
              </div>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  </Card>
</div>
