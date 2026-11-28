<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { isAdmin, currentUser } from '$lib/stores/currentUser';
  import { auditApi, type AuditLogEntry, type AuditLogFilters } from '$lib/api/audit';

  let entries: AuditLogEntry[] = [];
  let total = 0;
  let loading = false;
  let error = '';
  let expanded = new Set<number>();

  let filters: AuditLogFilters = { skip: 0, limit: 50 };
  let userIdInput = '';
  let actionInput = '';
  let resourceInput = '';
  let qInput = '';
  let dateFromInput = '';
  let dateToInput = '';

  onMount(async () => {
    await currentUser.load();
    if (!$isAdmin) {
      goto('/');
      return;
    }
    await load();
  });

  async function load() {
    loading = true;
    error = '';
    try {
      const params: AuditLogFilters = {
        skip: filters.skip,
        limit: filters.limit,
      };
      if (userIdInput) params.user_id = Number(userIdInput);
      if (actionInput) params.action = actionInput;
      if (resourceInput) params.resource_type = resourceInput;
      if (qInput) params.q = qInput;
      if (dateFromInput) params.from = new Date(dateFromInput).toISOString();
      if (dateToInput) params.to = new Date(dateToInput).toISOString();
      const res = await auditApi.list(params);
      entries = res.data.items;
      total = res.data.total;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити журнал');
    } finally {
      loading = false;
    }
  }

  function applyFilters() {
    filters.skip = 0;
    load();
  }

  function resetFilters() {
    userIdInput = '';
    actionInput = '';
    resourceInput = '';
    qInput = '';
    dateFromInput = '';
    dateToInput = '';
    filters = { skip: 0, limit: 50 };
    load();
  }

  function nextPage() {
    if ((filters.skip ?? 0) + (filters.limit ?? 50) < total) {
      filters.skip = (filters.skip ?? 0) + (filters.limit ?? 50);
      load();
    }
  }

  function prevPage() {
    if ((filters.skip ?? 0) > 0) {
      filters.skip = Math.max(0, (filters.skip ?? 0) - (filters.limit ?? 50));
      load();
    }
  }

  function toggleExpand(id: number) {
    if (expanded.has(id)) expanded.delete(id);
    else expanded.add(id);
    expanded = new Set(expanded);
  }

  function formatDate(dt: string | null): string {
    if (!dt) return '—';
    return new Date(dt).toLocaleString('uk-UA', { dateStyle: 'short', timeStyle: 'medium' });
  }

  function statusColor(code: number): string {
    if (code >= 500) return 'text-red-400 bg-red-500/10 border-red-500/20';
    if (code >= 400) return 'text-amber-400 bg-amber-500/10 border-amber-500/20';
    if (code >= 300) return 'text-sky-400 bg-sky-500/10 border-sky-500/20';
    return 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20';
  }

  function methodColor(method: string): string {
    switch (method) {
      case 'POST': return 'text-emerald-300 bg-emerald-500/10 border-emerald-500/25';
      case 'PUT':
      case 'PATCH': return 'text-amber-300 bg-amber-500/10 border-amber-500/25';
      case 'DELETE': return 'text-red-300 bg-red-500/10 border-red-500/25';
      default: return 'text-slate-300 bg-white/5 border-white/10';
    }
  }
</script>

<svelte:head>
  <title>Журнал дій — PricePulse</title>
</svelte:head>

<div class="max-w-7xl mx-auto px-3 lg:px-5 py-8">
  <div class="flex items-center justify-between mb-7">
    <div>
      <h1 class="text-2xl font-bold text-slate-100">Журнал дій</h1>
      <p class="text-sm text-slate-500 mt-1">Аудит дій користувачів в інтерфейсі</p>
    </div>
    <span class="text-xs text-slate-500">Всього: <span class="font-bold text-slate-200">{total}</span></span>
  </div>

  <div class="bg-white/[0.04] border border-white/[0.07] rounded-xl p-4 mb-6 grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-3">
    <input bind:value={userIdInput} type="number" placeholder="User ID" class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/50" />
    <input bind:value={actionInput} type="text" placeholder="Дія (item.create)" class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/50" />
    <input bind:value={resourceInput} type="text" placeholder="Ресурс (items)" class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/50" />
    <input bind:value={qInput} type="text" placeholder="Пошук (path/email)" class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/50" />
    <input bind:value={dateFromInput} type="datetime-local" class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500/50" />
    <input bind:value={dateToInput} type="datetime-local" class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500/50" />
    <div class="md:col-span-3 lg:col-span-6 flex gap-2 justify-end">
      <button on:click={resetFilters} class="px-4 py-1.5 text-xs font-medium text-slate-400 hover:text-white border border-white/10 hover:border-white/20 rounded-lg transition">Скинути</button>
      <button on:click={applyFilters} class="px-4 py-1.5 text-xs font-bold text-white bg-violet-600 hover:bg-violet-500 rounded-lg transition">Застосувати</button>
    </div>
  </div>

  {#if error}
    <div class="bg-red-500/10 border border-red-500/25 text-red-300 rounded-lg px-4 py-3 mb-4 text-sm">{error}</div>
  {/if}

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
                <td class="px-4 py-3 text-slate-400 whitespace-nowrap">{formatDate(e.created_at)}</td>
                <td class="px-4 py-3 text-slate-200">
                  {#if e.user_email}
                    <div class="font-medium">{e.user_email}</div>
                    <div class="text-[11px] text-slate-500">ID {e.user_id}</div>
                  {:else}
                    <span class="text-slate-600">—</span>
                  {/if}
                </td>
                <td class="px-4 py-3"><span class="inline-flex px-2 py-0.5 rounded text-[11px] font-bold border {methodColor(e.method)}">{e.method}</span></td>
                <td class="px-4 py-3 text-slate-300 font-mono text-[12px]">{e.action}</td>
                <td class="px-4 py-3 text-slate-400 font-mono text-[12px] max-w-xs truncate" title={e.path}>{e.path}</td>
                <td class="px-4 py-3"><span class="inline-flex px-2 py-0.5 rounded text-[11px] font-bold border {statusColor(e.status_code)}">{e.status_code}</span></td>
                <td class="px-4 py-3 text-slate-500 font-mono text-[12px]">{e.ip_address || '—'}</td>
                <td class="px-4 py-3">
                  <button on:click={() => toggleExpand(e.id)} class="text-violet-400 hover:text-violet-300 text-[11px] font-medium">
                    {expanded.has(e.id) ? 'Сховати' : 'Деталі'}
                  </button>
                </td>
              </tr>
              {#if expanded.has(e.id)}
                <tr class="bg-black/30">
                  <td colspan="8" class="px-6 py-4">
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-[12px]">
                      <div>
                        <div class="text-slate-500 mb-1 font-bold uppercase tracking-wider text-[10px]">Payload</div>
                        <pre class="bg-black/40 border border-white/5 rounded-lg p-3 text-slate-300 overflow-auto max-h-72">{e.payload ? JSON.stringify(e.payload, null, 2) : '—'}</pre>
                      </div>
                      <div class="space-y-2">
                        <div><span class="text-slate-500 text-[10px] uppercase tracking-wider font-bold">Query:</span> <span class="text-slate-300 font-mono">{e.query || '—'}</span></div>
                        <div><span class="text-slate-500 text-[10px] uppercase tracking-wider font-bold">Resource:</span> <span class="text-slate-300 font-mono">{e.resource_type || '—'}{e.resource_id ? ` #${e.resource_id}` : ''}</span></div>
                        <div><span class="text-slate-500 text-[10px] uppercase tracking-wider font-bold">User-Agent:</span> <span class="text-slate-400 break-all">{e.user_agent || '—'}</span></div>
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

  <div class="flex items-center justify-between mt-4 text-xs text-slate-500">
    <span>Показано {entries.length} з {total}</span>
    <div class="flex gap-2">
      <button on:click={prevPage} disabled={(filters.skip ?? 0) === 0} class="px-3 py-1.5 border border-white/10 rounded-lg text-slate-300 hover:bg-white/5 disabled:opacity-30 disabled:cursor-not-allowed transition">← Назад</button>
      <button on:click={nextPage} disabled={(filters.skip ?? 0) + (filters.limit ?? 50) >= total} class="px-3 py-1.5 border border-white/10 rounded-lg text-slate-300 hover:bg-white/5 disabled:opacity-30 disabled:cursor-not-allowed transition">Далі →</button>
    </div>
  </div>
</div>
