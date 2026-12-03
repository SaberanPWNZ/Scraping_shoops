<script lang="ts">
  import type { Task } from '#lib/api/tasks.ts';
  import { formatDateTime } from '#lib/format.ts';
  import { taskStatus } from '#lib/tasks.ts';

  interface Props {
    task: Task;
    open?: boolean;
    onToggle: () => void;
    onDelete: () => void;
  }

  let {
    task,
    open = false,
    onToggle,
    onDelete
  }: Props = $props();

  let s = $derived(taskStatus(task.status));
</script>

<div class="rounded-lg border border-slate-700 overflow-hidden {s.ring}">
  <div class="flex items-center gap-4 px-4 py-3 bg-slate-900">
    <div class="flex-1 min-w-0">
      <p class="font-medium text-slate-100 text-sm truncate">{task.name}</p>
      <p class="text-xs text-slate-500 mt-0.5">{formatDateTime(task.created_at)} → {formatDateTime(task.completed_at)}</p>
      {#if task.error_message}
        <p class="text-xs mt-0.5 truncate {s.note}">{task.error_message}</p>
      {/if}
    </div>
    <span class="shrink-0 inline-flex items-center px-2 py-0.5 rounded-sm text-xs font-medium {s.badge}">
      {s.label}
    </span>
    <span class="shrink-0 text-sm font-semibold text-slate-300 w-10 text-right">{task.items_found}</span>
    {#if task.details_json}
      <button
        onclick={onToggle}
        class="shrink-0 text-xs text-slate-500 hover:text-slate-300 transition-colors"
        title="Деталі"
      >
        {open ? '▲' : '▼'}
      </button>
    {:else}
      <span class="w-4"></span>
    {/if}
    <button
      onclick={onDelete}
      class="shrink-0 text-xs text-red-400 hover:text-red-600"
    >
      ✕
    </button>
  </div>

  {#if open && task.details_json}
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
