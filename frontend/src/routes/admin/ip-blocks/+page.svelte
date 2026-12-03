<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { ipBlocksApi, type BlockedIP, type BlockedIPCreate } from '#lib/api/ipBlocks.ts';
  import { requireAdmin } from '#lib/guards.ts';
  import IpBlockForm from '#lib/components/ipBlocks/IpBlockForm.svelte';
  import IpBlocksTable from '#lib/components/ipBlocks/IpBlocksTable.svelte';
  import OffsetPager from '#lib/components/ui/OffsetPager.svelte';

  const LIMIT = 50;

  let entries = $state<BlockedIP[]>([]);
  let total = $state(0);
  let skip = $state(0);
  let loading = $state(false);
  let submitting = $state(false);
  let error = $state('');

  async function load() {
    loading = true;
    error = '';
    try {
      const res = await ipBlocksApi.list({ skip, limit: LIMIT });
      entries = res.data.items;
      total = res.data.total;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити список');
    } finally {
      loading = false;
    }
  }

  function goTo(next: number) {
    skip = next;
    load();
  }

  async function block(entry: BlockedIPCreate): Promise<boolean> {
    submitting = true;
    error = '';
    try {
      await ipBlocksApi.create(entry);
      goTo(0);
      return true;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось заблокувати IP');
      return false;
    } finally {
      submitting = false;
    }
  }

  async function unblock(ip: string) {
    if (!confirm(`Розблокувати ${ip}?`)) return;
    try {
      await ipBlocksApi.remove(ip);
      await load();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось розблокувати IP');
    }
  }

  onMount(async () => {
    if (await requireAdmin()) await load();
  });
</script>

<svelte:head>
  <title>Заблоковані IP — PricePulse</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-3 lg:px-5 py-8">
  <div class="flex items-center justify-between mb-7">
    <div>
      <h1 class="text-2xl font-bold text-slate-100">Заблоковані IP</h1>
      <p class="text-sm text-slate-500 mt-1">Ручне блокування IP-адрес на рівні API</p>
    </div>
    <span class="text-xs text-slate-500">Всього: <span class="font-bold text-slate-200">{total}</span></span>
  </div>

  <IpBlockForm {submitting} onSubmit={block} />

  {#if error}
    <div class="bg-red-500/10 border border-red-500/25 text-red-300 rounded-lg px-4 py-3 mb-4 text-sm">{error}</div>
  {/if}

  <IpBlocksTable {entries} {loading} onUnblock={unblock} />
  <OffsetPager {skip} limit={LIMIT} {total} shown={entries.length} onChange={goTo} />
</div>
