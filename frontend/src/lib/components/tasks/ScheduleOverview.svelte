<script lang="ts">
  import type { Schedule } from '#lib/api/tasks.ts';
  import Card from '#lib/components/ui/Card.svelte';
  import { formatDateTime, timeAgo } from '#lib/format.ts';

  interface Props {
    schedule: Schedule;
  }

  let { schedule }: Props = $props();
</script>

<div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
  <div class="bg-slate-900 rounded-lg border border-slate-700 p-4">
    <p class="text-xs text-slate-500 uppercase tracking-wider mb-1">Beat</p>
    {#if schedule.beat_active}
      <p class="text-lg font-bold text-emerald-400">Активний</p>
    {:else}
      <p class="text-lg font-bold text-yellow-400">Зайнятий</p>
    {/if}
    {#if schedule.refresh_skips > 0}
      <p class="text-xs text-yellow-400 mt-0.5" title="Планове оновлення не стартувало, бо попереднє ще не завершилось">
        Пропущено оновлень поспіль: {schedule.refresh_skips}
      </p>
    {/if}
  </div>
  <div class="bg-slate-900 rounded-lg border border-slate-700 p-4">
    <p class="text-xs text-slate-500 uppercase tracking-wider mb-1">Активних посилань</p>
    <p class="text-lg font-bold text-slate-100">{schedule.total_links}</p>
  </div>
  <div class="bg-slate-900 rounded-lg border border-slate-700 p-4">
    <p class="text-xs text-slate-500 uppercase tracking-wider mb-1">Остання перевірка</p>
    <p class="text-lg font-bold text-slate-100">{timeAgo(schedule.last_price_check)}</p>
    <p class="text-xs text-slate-500 mt-0.5">{formatDateTime(schedule.last_price_check)}</p>
  </div>
  <div class="bg-slate-900 rounded-lg border border-slate-700 p-4">
    <p class="text-xs text-slate-500 uppercase tracking-wider mb-1">Найстаріша перевірка</p>
    <p class="text-lg font-bold text-slate-100">{timeAgo(schedule.oldest_price_check)}</p>
    <p class="text-xs text-slate-500 mt-0.5">{formatDateTime(schedule.oldest_price_check)}</p>
    {#if schedule.oldest_link}
      {@const ol = schedule.oldest_link}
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
        {#each schedule.schedules as s (s.name)}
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
