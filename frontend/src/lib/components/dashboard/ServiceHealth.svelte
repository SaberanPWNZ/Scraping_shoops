<script lang="ts">
  import type { Health } from '#lib/api/system.ts';

  interface Props {
    health: Health;
  }

  let { health }: Props = $props();

  const SERVICES: { key: keyof Omit<Health, 'healthy'>; label: string }[] = [
    { key: 'api', label: 'API' },
    { key: 'database', label: 'Database' },
    { key: 'redis', label: 'Redis' },
    { key: 'celery', label: 'Celery' },
  ];
</script>

{#each SERVICES as { key, label } (key)}
  {@const ok = health[key]}
  <div class="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/[0.03] border border-white/[0.06]">
    <span class="w-2 h-2 rounded-full {ok ? 'bg-emerald-400' : 'bg-red-400'}" style="{ok ? 'box-shadow: 0 0 6px rgba(52,211,153,0.5)' : 'box-shadow: 0 0 6px rgba(248,113,113,0.5)'}"></span>
    <span class="text-xs font-medium {ok ? 'text-slate-400' : 'text-red-400'}">{label}</span>
  </div>
{/each}
