<script lang="ts">
  import type { Partner } from '#lib/api/partners.ts';

  interface Props {
    partner: Partner;
    canDelete: boolean;
    onDelete: (partner: Partner) => void;
  }

  let { partner, canDelete, onDelete }: Props = $props();
</script>

<div class="glass-card rounded-xl p-6 flex flex-col gap-4 transition-all duration-300 hover:-translate-y-1 hover:shadow-glow group">
  <div class="flex items-start justify-between">
    <a href="/partners/{partner.slug}" class="flex-1 min-w-0">
      <div class="flex items-center gap-3">
        {#if partner.logo_url}
          <img src={partner.logo_url} alt={partner.name} class="w-9 h-9 rounded-lg object-contain flex-shrink-0 bg-white/5 p-1" />
        {:else}
          <div class="w-9 h-9 rounded-lg bg-gradient-to-br from-violet-700 to-violet-900 flex items-center justify-center flex-shrink-0 text-violet-200 text-sm font-bold">
            {partner.name.charAt(0).toUpperCase()}
          </div>
        {/if}
        <h3 class="text-base font-semibold text-slate-100 group-hover:text-white truncate transition-colors">{partner.name}</h3>
      </div>
      {#if partner.web_site}
        <p class="text-xs text-slate-500 mt-2 truncate pl-12">{partner.web_site}</p>
      {/if}
    </a>
    {#if canDelete}
      <button
        onclick={() => onDelete(partner)}
        class="ml-2 w-7 h-7 flex items-center justify-center text-slate-600 hover:text-red-400 hover:bg-red-400/10 rounded-lg transition-all flex-shrink-0 opacity-0 group-hover:opacity-100 focus:opacity-100"
        title="Видалити"
        aria-label="Видалити партнера {partner.name}"
      >
        ✕
      </button>
    {/if}
  </div>
  <div>
    <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium {partner.is_active ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-white/5 text-slate-500 border border-white/8'}">
      <span class="w-1.5 h-1.5 rounded-full {partner.is_active ? 'bg-emerald-400' : 'bg-slate-600'}"></span>
      {partner.is_active ? 'Активний' : 'Неактивний'}
    </span>
  </div>
</div>
