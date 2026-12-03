<script lang="ts">
  import { tasksStore } from '#lib/stores/tasks.ts';
  import Card from '#lib/components/ui/Card.svelte';
  import Skeleton from '#lib/components/ui/Skeleton.svelte';
</script>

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
