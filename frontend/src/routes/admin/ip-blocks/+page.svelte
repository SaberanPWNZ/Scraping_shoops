<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { isAdmin, currentUser } from '$lib/stores/currentUser';
  import { ipBlocksApi, type BlockedIP } from '$lib/api/ipBlocks';

  let entries: BlockedIP[] = [];
  let total = 0;
  let skip = 0;
  const limit = 50;
  let loading = false;
  let error = '';
  let submitting = false;

  let ipInput = '';
  let reasonInput = '';
  let durationInput = 'permanent';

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
      const res = await ipBlocksApi.list({ skip, limit });
      entries = res.data.items;
      total = res.data.total;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити список');
    } finally {
      loading = false;
    }
  }

  function durationToExpiresAt(): string | undefined {
    if (durationInput === 'permanent') return undefined;
    const hours = Number(durationInput);
    return new Date(Date.now() + hours * 3600_000).toISOString();
  }

  async function addBlock() {
    if (!ipInput.trim()) return;
    submitting = true;
    error = '';
    try {
      await ipBlocksApi.create({
        ip_address: ipInput.trim(),
        reason: reasonInput.trim() || undefined,
        expires_at: durationToExpiresAt(),
      });
      ipInput = '';
      reasonInput = '';
      durationInput = 'permanent';
      skip = 0;
      await load();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось заблокувати IP');
    } finally {
      submitting = false;
    }
  }

  async function removeBlock(ip: string) {
    if (!confirm(`Розблокувати ${ip}?`)) return;
    try {
      await ipBlocksApi.remove(ip);
      await load();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось розблокувати IP');
    }
  }

  function nextPage() {
    if (skip + limit < total) {
      skip += limit;
      load();
    }
  }

  function prevPage() {
    if (skip > 0) {
      skip = Math.max(0, skip - limit);
      load();
    }
  }

  function formatDate(dt: string | null): string {
    if (!dt) return '—';
    return new Date(dt).toLocaleString('uk-UA', { dateStyle: 'short', timeStyle: 'medium' });
  }

  function isExpired(dt: string | null): boolean {
    return !!dt && new Date(dt).getTime() < Date.now();
  }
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

  <div class="bg-white/[0.04] border border-white/[0.07] rounded-xl p-4 mb-6 grid grid-cols-1 md:grid-cols-4 gap-3">
    <input bind:value={ipInput} type="text" placeholder="IP-адреса (напр. 93.72.10.5)" class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/50" />
    <input bind:value={reasonInput} type="text" placeholder="Причина (необов'язково)" class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/50" />
    <select bind:value={durationInput} class="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:border-violet-500/50">
      <option value="permanent">Назавжди</option>
      <option value="1">1 година</option>
      <option value="24">24 години</option>
      <option value="168">7 днів</option>
    </select>
    <button on:click={addBlock} disabled={submitting || !ipInput.trim()} class="px-4 py-2 text-sm font-bold text-white bg-violet-600 hover:bg-violet-500 disabled:opacity-40 disabled:cursor-not-allowed rounded-lg transition">
      {submitting ? 'Блокування…' : 'Заблокувати'}
    </button>
  </div>

  {#if error}
    <div class="bg-red-500/10 border border-red-500/25 text-red-300 rounded-lg px-4 py-3 mb-4 text-sm">{error}</div>
  {/if}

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
              <tr class="border-b border-white/[0.04] hover:bg-white/[0.02] transition">
                <td class="px-4 py-3 text-slate-200 font-mono">{e.ip_address}</td>
                <td class="px-4 py-3 text-slate-400">{e.reason || '—'}</td>
                <td class="px-4 py-3 text-slate-400 whitespace-nowrap">{formatDate(e.created_at)}</td>
                <td class="px-4 py-3 whitespace-nowrap">
                  {#if !e.expires_at}
                    <span class="inline-flex px-2 py-0.5 rounded text-[11px] font-bold border text-red-300 bg-red-500/10 border-red-500/25">Назавжди</span>
                  {:else if isExpired(e.expires_at)}
                    <span class="inline-flex px-2 py-0.5 rounded text-[11px] font-bold border text-slate-500 bg-white/5 border-white/10">Сплив</span>
                  {:else}
                    <span class="text-slate-400">{formatDate(e.expires_at)}</span>
                  {/if}
                </td>
                <td class="px-4 py-3 text-right">
                  <button on:click={() => removeBlock(e.ip_address)} class="text-red-400 hover:text-red-300 text-[11px] font-medium">
                    Розблокувати
                  </button>
                </td>
              </tr>
            {/each}
          {/if}
        </tbody>
      </table>
    </div>
  </div>

  <div class="flex items-center justify-between mt-4 text-xs text-slate-500">
    <span>Показано {entries.length} з {total}</span>
    <div class="flex gap-2">
      <button on:click={prevPage} disabled={skip === 0} class="px-3 py-1.5 border border-white/10 rounded-lg text-slate-300 hover:bg-white/5 disabled:opacity-30 disabled:cursor-not-allowed transition">← Назад</button>
      <button on:click={nextPage} disabled={skip + limit >= total} class="px-3 py-1.5 border border-white/10 rounded-lg text-slate-300 hover:bg-white/5 disabled:opacity-30 disabled:cursor-not-allowed transition">Далі →</button>
    </div>
  </div>
</div>
