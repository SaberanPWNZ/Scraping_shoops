<script lang="ts">
  import { tasksStore } from '$lib/stores/tasks';
  import { onMount } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Button from '$lib/components/ui/Button.svelte';

  let expandedId: number | null = null;

  onMount(() => {
    tasksStore.load();
  });

  async function handleImport() {
    try {
      await tasksStore.importSheets();
    } catch {}
  }

  async function handleScrapeAll() {
    await tasksStore.scrapeAll();
  }

  async function handleDelete(id: number) {
    if (!confirm('Delete this task?')) return;
    await tasksStore.deleteTask(id);
  }

  function toggleExpand(id: number) {
    expandedId = expandedId === id ? null : id;
  }

  function statusStyle(status: string): { label: string; badge: string; ring: string } {
    switch (status) {
      case 'completed': return { label: 'Completed', badge: 'bg-green-100 text-green-800', ring: 'ring-2 ring-green-500' };
      case 'running':   return { label: 'Running',   badge: 'bg-blue-100 text-blue-800',  ring: 'ring-2 ring-blue-400' };
      case 'failed':    return { label: 'Failed',    badge: 'bg-red-100 text-red-800',    ring: 'ring-2 ring-red-400' };
      default:          return { label: 'Pending',   badge: 'bg-yellow-100 text-yellow-800', ring: 'ring-2 ring-yellow-400' };
    }
  }

  function formatDate(dt: string | null): string {
    if (!dt) return '—';
    return new Date(dt).toLocaleString('uk-UA');
  }
</script>

<svelte:head>
  <title>Tasks - Scraping Shops</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <h1 class="text-2xl font-bold text-gray-900 mb-6">Tasks</h1>

  <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
    <Card title="Google Sheets">
      <p class="text-sm text-gray-600 mb-4">
        Import items from Google Sheets configured in environment variables.
      </p>
      <Button on:click={handleImport} disabled={$tasksStore.importing} fullWidth>
        {$tasksStore.importing ? 'Importing...' : 'Import from Sheets'}
      </Button>
      {#if $tasksStore.importResult}
        <div class="mt-3 text-sm text-green-700 bg-green-50 rounded p-3">
          Created: {$tasksStore.importResult.created} &nbsp;·&nbsp;
          Updated: {$tasksStore.importResult.updated} &nbsp;·&nbsp;
          Skipped: {$tasksStore.importResult.skipped}
        </div>
      {/if}
    </Card>

    <Card title="Scraping">
      <p class="text-sm text-gray-600 mb-4">
        Re-scrape all tracked URLs with confirmed links to update prices.
      </p>
      <Button on:click={handleScrapeAll} variant="secondary" fullWidth>
        Scrape All Tracked URLs
      </Button>
    </Card>
  </div>

  {#if $tasksStore.error}
    <div class="mb-6 bg-red-50 border border-red-200 rounded-lg p-4">
      <p class="text-red-700">{$tasksStore.error}</p>
    </div>
  {/if}

  <Card title="Task History">
    {#if $tasksStore.loading && $tasksStore.tasks.length === 0}
      <p class="text-center text-gray-500 py-8">Loading tasks...</p>
    {:else if $tasksStore.tasks.length === 0}
      <p class="text-center text-gray-500 py-8">No tasks yet</p>
    {:else}
      <div class="space-y-2">
        {#each $tasksStore.tasks as task (task.id)}
          {@const s = statusStyle(task.status)}
          {@const isOpen = expandedId === task.id}
          <div class="rounded-lg border border-gray-200 overflow-hidden {s.ring}">
            <div class="flex items-center gap-4 px-4 py-3 bg-white">
              <div class="flex-1 min-w-0">
                <p class="font-medium text-gray-900 text-sm truncate">{task.name}</p>
                <p class="text-xs text-gray-400 mt-0.5">{formatDate(task.created_at)} → {formatDate(task.completed_at)}</p>
              </div>
              <span class="shrink-0 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium {s.badge}">
                {s.label}
              </span>
              <span class="shrink-0 text-sm font-semibold text-gray-700 w-10 text-right">{task.items_found}</span>
              {#if task.details_json}
                <button
                  on:click={() => toggleExpand(task.id)}
                  class="shrink-0 text-xs text-gray-400 hover:text-gray-700 transition-colors"
                  title="Show details"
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
                Delete
              </button>
            </div>

            {#if isOpen && task.details_json}
              <div class="border-t border-gray-100 bg-gray-50 px-4 py-3 grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                <div>
                  <p class="font-semibold text-green-700 mb-1">Created ({task.details_json.items_created.length})</p>
                  <div class="space-y-0.5 max-h-48 overflow-y-auto">
                    {#each task.details_json.items_created as it}
                      <p class="font-mono text-gray-600">{it.article} <span class="text-gray-400">{it.name}</span></p>
                    {:else}
                      <p class="text-gray-400 italic">None</p>
                    {/each}
                  </div>
                </div>
                <div>
                  <p class="font-semibold text-blue-700 mb-1">Updated ({task.details_json.items_updated.length})</p>
                  <div class="space-y-0.5 max-h-48 overflow-y-auto">
                    {#each task.details_json.items_updated as it}
                      <p class="font-mono text-gray-600">{it.article} <span class="text-gray-400">{it.name}</span></p>
                    {:else}
                      <p class="text-gray-400 italic">None</p>
                    {/each}
                  </div>
                </div>
                <div>
                  <p class="font-semibold text-red-700 mb-1">Errors ({task.details_json.errors.length})</p>
                  <div class="space-y-0.5 max-h-48 overflow-y-auto">
                    {#each task.details_json.errors as err}
                      <p class="text-red-500">{err}</p>
                    {:else}
                      <p class="text-gray-400 italic">None</p>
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
