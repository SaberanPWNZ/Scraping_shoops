<script lang="ts">
  import { formatDateTime } from '#lib/format.ts';
  import type { LinkHealth } from '#lib/api/partners.ts';

  interface Props {
    health?: LinkHealth | null;
    lastError?: string | null;
    lastSuccessAt?: string | null;
    lastAttemptAt?: string | null;
    consecutiveFailures?: number;
    compact?: boolean;
  }

  let {
    health = null,
    lastError = null,
    lastSuccessAt = null,
    lastAttemptAt = null,
    consecutiveFailures = 0,
    compact = false
  }: Props = $props();

  const STYLES: Record<LinkHealth, { label: string; dot: string; badge: string }> = {
    ok: { label: 'Працює', dot: 'bg-emerald-400', badge: 'bg-emerald-900/40 text-emerald-300 border-emerald-500/30' },
    warning: { label: 'Збій', dot: 'bg-yellow-400', badge: 'bg-yellow-900/30 text-yellow-300 border-yellow-500/30' },
    stale: { label: 'Застаріла', dot: 'bg-orange-400', badge: 'bg-orange-900/30 text-orange-300 border-orange-500/30' },
    failing: { label: 'Не оновлюється', dot: 'bg-red-500', badge: 'bg-red-900/40 text-red-300 border-red-500/30' },
    pending: { label: 'Очікує', dot: 'bg-slate-500', badge: 'bg-slate-800 text-slate-400 border-slate-600' },
  };

  let style = $derived(health ? STYLES[health] : null);
  let tooltip = $derived([
    `Останнє успішне оновлення: ${formatDateTime(lastSuccessAt)}`,
    `Остання спроба: ${formatDateTime(lastAttemptAt)}`,
    consecutiveFailures > 0 ? `Невдач поспіль: ${consecutiveFailures}` : null,
    lastError ? `Помилка: ${lastError}` : null,
  ]
    .filter(Boolean)
    .join('\n'));
</script>

{#if style}
  {#if compact}
    <span class="inline-block w-2 h-2 rounded-full {style.dot}" title={`${style.label}\n${tooltip}`}></span>
  {:else}
    <span
      class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-sm border text-[11px] font-medium whitespace-nowrap {style.badge}"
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
