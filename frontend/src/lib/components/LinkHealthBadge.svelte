<script lang="ts">
  import type { LinkHealth } from '$lib/api/partners';

  export let health: LinkHealth | null = null;
  export let lastError: string | null = null;
  export let lastSuccessAt: string | null = null;
  export let lastAttemptAt: string | null = null;
  export let consecutiveFailures = 0;
  export let compact = false;

  const STYLES: Record<LinkHealth, { label: string; dot: string; badge: string }> = {
    ok: { label: 'Працює', dot: 'bg-emerald-400', badge: 'bg-emerald-900/40 text-emerald-300 border-emerald-500/30' },
    warning: { label: 'Збій', dot: 'bg-yellow-400', badge: 'bg-yellow-900/30 text-yellow-300 border-yellow-500/30' },
    stale: { label: 'Застаріла', dot: 'bg-orange-400', badge: 'bg-orange-900/30 text-orange-300 border-orange-500/30' },
    failing: { label: 'Не оновлюється', dot: 'bg-red-500', badge: 'bg-red-900/40 text-red-300 border-red-500/30' },
    pending: { label: 'Очікує', dot: 'bg-slate-500', badge: 'bg-slate-800 text-slate-400 border-slate-600' },
  };

  function fmt(value: string | null): string {
    return value ? new Date(value).toLocaleString('uk-UA') : '—';
  }

  $: style = health ? STYLES[health] : null;
  $: tooltip = [
    `Останнє успішне оновлення: ${fmt(lastSuccessAt)}`,
    `Остання спроба: ${fmt(lastAttemptAt)}`,
    consecutiveFailures > 0 ? `Невдач поспіль: ${consecutiveFailures}` : null,
    lastError ? `Помилка: ${lastError}` : null,
  ]
    .filter(Boolean)
    .join('\n');
</script>

{#if style}
  {#if compact}
    <span class="inline-block w-2 h-2 rounded-full {style.dot}" title={`${style.label}\n${tooltip}`}></span>
  {:else}
    <span
      class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded border text-[11px] font-medium whitespace-nowrap {style.badge}"
      title={tooltip}
    >
      <span class="w-1.5 h-1.5 rounded-full {style.dot}"></span>
      {style.label}
      {#if consecutiveFailures > 1}
        <span class="opacity-70">×{consecutiveFailures}</span>
      {/if}
    </span>
  {/if}
{/if}
