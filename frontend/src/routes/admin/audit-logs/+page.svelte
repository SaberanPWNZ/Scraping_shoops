<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { auditApi, type AuditLogEntry } from '#lib/api/audit.ts';
  import { EMPTY_AUDIT_FILTERS, auditQuery } from '#lib/audit.ts';
  import { requireAdmin } from '#lib/guards.ts';
  import AuditFilters from '#lib/components/audit/AuditFilters.svelte';
  import AuditLogTable from '#lib/components/audit/AuditLogTable.svelte';
  import OffsetPager from '#lib/components/ui/OffsetPager.svelte';

  const LIMIT = 50;

  let entries = $state<AuditLogEntry[]>([]);
  let total = $state(0);
  let skip = $state(0);
  let loading = $state(false);
  let error = $state('');
  let form = $state({ ...EMPTY_AUDIT_FILTERS });

  async function load() {
    loading = true;
    error = '';
    try {
      const res = await auditApi.list(auditQuery(form, skip, LIMIT));
      entries = res.data.items;
      total = res.data.total;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити журнал');
    } finally {
      loading = false;
    }
  }

  function goTo(next: number) {
    skip = next;
    load();
  }

  function reset() {
    form = { ...EMPTY_AUDIT_FILTERS };
    goTo(0);
  }

  onMount(async () => {
    if (await requireAdmin()) await load();
  });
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

  <AuditFilters bind:form onApply={() => goTo(0)} onReset={reset} />

  {#if error}
    <div class="bg-red-500/10 border border-red-500/25 text-red-300 rounded-lg px-4 py-3 mb-4 text-sm">{error}</div>
  {/if}

  <AuditLogTable {entries} {loading} />
  <OffsetPager {skip} limit={LIMIT} {total} shown={entries.length} onChange={goTo} />
</div>
