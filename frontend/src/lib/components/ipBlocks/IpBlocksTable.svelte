<script lang="ts">
  import type { BlockedIP } from '#lib/api/ipBlocks.ts';
  import { formatDateTime, SHORT_DATE_LONG_TIME } from '#lib/format.ts';
  import { blockState } from '#lib/ipBlocks.ts';

  interface Props {
    entries: BlockedIP[];
    loading: boolean;
    onUnblock: (ip: string) => void;
  }

  let { entries, loading, onUnblock }: Props = $props();

  const BADGE = 'inline-flex px-2 py-0.5 rounded text-[11px] font-bold border';
</script>

<div class="bg-white/[0.03] border border-white/[0.07] rounded-xl overflow-hidden">
  <div class="overflow-x-auto">
    <table class="w-full text-sm">
      <thead class="bg-white/[0.04] border-b border-white/[0.06]">
        <tr class="text-left text-[11px] font-bold uppercase tracking-wider text-slate-500">
          <th class="px-4 py-3">IP</th>
          <th class="px-4 py-3">Причина</th>
          <th class="px-4 py-3">Заблоковано</th>
          <th class="px-4 py-3">Діє до</th>
          <th class="px-4 py-3"></th>
        </tr>
      </thead>
      <tbody>
        {#if loading}
          <tr><td colspan="5" class="px-4 py-12 text-center text-slate-500">Завантаження…</td></tr>
        {:else if entries.length === 0}
          <tr><td colspan="5" class="px-4 py-12 text-center text-slate-500">Заблокованих IP немає</td></tr>
        {:else}
          {#each entries as e (e.id)}
            {@const state = blockState(e.expires_at)}
            <tr class="border-b border-white/[0.04] hover:bg-white/[0.02] transition">
              <td class="px-4 py-3 text-slate-200 font-mono">{e.ip_address}</td>
              <td class="px-4 py-3 text-slate-400">{e.reason || '—'}</td>
              <td class="px-4 py-3 text-slate-400 whitespace-nowrap">{formatDateTime(e.created_at, SHORT_DATE_LONG_TIME)}</td>
              <td class="px-4 py-3 whitespace-nowrap">
                {#if state === 'permanent'}
                  <span class="{BADGE} text-red-300 bg-red-500/10 border-red-500/25">Назавжди</span>
                {:else if state === 'expired'}
                  <span class="{BADGE} text-slate-500 bg-white/5 border-white/10">Сплив</span>
                {:else}
                  <span class="text-slate-400">{formatDateTime(e.expires_at, SHORT_DATE_LONG_TIME)}</span>
                {/if}
              </td>
              <td class="px-4 py-3 text-right">
                <button onclick={() => onUnblock(e.ip_address)} class="text-red-400 hover:text-red-300 text-[11px] font-medium">Розблокувати</button>
              </td>
            </tr>
          {/each}
        {/if}
      </tbody>
    </table>
  </div>
</div>
