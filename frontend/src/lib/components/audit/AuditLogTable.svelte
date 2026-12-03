<script lang="ts">
  import { SvelteSet } from 'svelte/reactivity';
  import type { AuditLogEntry } from '#lib/api/audit.ts';
  import { methodClass, statusClass } from '#lib/audit.ts';
  import { formatDateTime, SHORT_DATE_LONG_TIME } from '#lib/format.ts';

  interface Props {
    entries: AuditLogEntry[];
    loading: boolean;
  }

  let { entries, loading }: Props = $props();

  const expanded = new SvelteSet<number>();

  function toggle(id: number) {
    if (!expanded.delete(id)) expanded.add(id);
  }

  const BADGE = 'inline-flex px-2 py-0.5 rounded text-[11px] font-bold border';
  const LABEL = 'text-slate-500 text-[10px] uppercase tracking-wider font-bold';
</script>

<div class="bg-white/[0.03] border border-white/[0.07] rounded-xl overflow-hidden">
  <div class="overflow-x-auto">
    <table class="w-full text-sm">
      <thead class="bg-white/[0.04] border-b border-white/[0.06]">
        <tr class="text-left text-[11px] font-bold uppercase tracking-wider text-slate-500">
          <th class="px-4 py-3">Час</th>
          <th class="px-4 py-3">Користувач</th>
          <th class="px-4 py-3">Метод</th>
          <th class="px-4 py-3">Дія</th>
          <th class="px-4 py-3">Шлях</th>
          <th class="px-4 py-3">Статус</th>
          <th class="px-4 py-3">IP</th>
          <th class="px-4 py-3"></th>
        </tr>
      </thead>
      <tbody>
        {#if loading}
          <tr><td colspan="8" class="px-4 py-12 text-center text-slate-500">Завантаження…</td></tr>
        {:else if entries.length === 0}
          <tr><td colspan="8" class="px-4 py-12 text-center text-slate-500">Записів немає</td></tr>
        {:else}
          {#each entries as e (e.id)}
            <tr class="border-b border-white/[0.04] hover:bg-white/[0.02] transition">
              <td class="px-4 py-3 text-slate-400 whitespace-nowrap">{formatDateTime(e.created_at, SHORT_DATE_LONG_TIME)}</td>
              <td class="px-4 py-3 text-slate-200">
                {#if e.user_email}
                  <div class="font-medium">{e.user_email}</div>
                  <div class="text-[11px] text-slate-500">ID {e.user_id}</div>
                {:else}
                  <span class="text-slate-600">—</span>
                {/if}
              </td>
              <td class="px-4 py-3"><span class="{BADGE} {methodClass(e.method)}">{e.method}</span></td>
              <td class="px-4 py-3 text-slate-300 font-mono text-[12px]">{e.action ?? '—'}</td>
              <td class="px-4 py-3 text-slate-400 font-mono text-[12px] max-w-xs truncate" title={e.path}>{e.path}</td>
              <td class="px-4 py-3"><span class="{BADGE} {statusClass(e.status_code)}">{e.status_code ?? '—'}</span></td>
              <td class="px-4 py-3 text-slate-500 font-mono text-[12px]">{e.ip_address || '—'}</td>
              <td class="px-4 py-3">
                <button onclick={() => toggle(e.id)} class="text-violet-400 hover:text-violet-300 text-[11px] font-medium">
                  {expanded.has(e.id) ? 'Сховати' : 'Деталі'}
                </button>
              </td>
            </tr>
            {#if expanded.has(e.id)}
              <tr class="bg-black/30">
                <td colspan="8" class="px-6 py-4">
                  <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-[12px]">
                    <div>
                      <div class="{LABEL} mb-1">Payload</div>
                      <pre class="bg-black/40 border border-white/5 rounded-lg p-3 text-slate-300 overflow-auto max-h-72">{e.payload ? JSON.stringify(e.payload, null, 2) : '—'}</pre>
                    </div>
                    <div class="space-y-2">
                      <div><span class={LABEL}>Query:</span> <span class="text-slate-300 font-mono">{e.query || '—'}</span></div>
                      <div><span class={LABEL}>Resource:</span> <span class="text-slate-300 font-mono">{e.resource_type || '—'}{e.resource_id ? ` #${e.resource_id}` : ''}</span></div>
                      <div><span class={LABEL}>User-Agent:</span> <span class="text-slate-400 break-all">{e.user_agent || '—'}</span></div>
                    </div>
                  </div>
                </td>
              </tr>
            {/if}
          {/each}
        {/if}
      </tbody>
    </table>
  </div>
</div>
