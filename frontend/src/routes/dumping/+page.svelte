<script lang="ts">
  import { downloadBlob } from '$lib/download';
  import { apiErrorMessage } from '$lib/api/client';
  import { onMount } from 'svelte';
  import { itemsApi, type DumpingRow } from '$lib/api/items';

  let rows: DumpingRow[] = [];
  let loading = true;
  let error = '';

  let filterPartner = '';
  let filterBrand = '';
  let searchQuery = '';

  type SortField = 'partner_name' | 'article' | 'name' | 'brand' | 'partner_price' | 'rrp_price' | 'diff';
  type SortDir = 'asc' | 'desc';
  let sortField: SortField = 'diff';
  let sortDir: SortDir = 'asc';

  $: partners = [...new Set(rows.map(r => r.partner_name))].sort();
  $: brands = [...new Set(rows.map(r => r.brand).filter(Boolean) as string[])].sort();

  $: filteredRows = (() => {
    let result = [...rows];
    if (filterPartner) result = result.filter(r => r.partner_name === filterPartner);
    if (filterBrand) result = result.filter(r => r.brand === filterBrand);
    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase();
      result = result.filter(r =>
        (r.name ?? '').toLowerCase().includes(q) ||
        (r.article ?? '').toLowerCase().includes(q)
      );
    }
    result.sort((a, b) => {
      let av: string | number | null = a[sortField];
      let bv: string | number | null = b[sortField];
      if (av === null || av === undefined) av = typeof bv === 'number' ? -Infinity : '';
      if (bv === null || bv === undefined) bv = typeof av === 'number' ? -Infinity : '';
      if (typeof av === 'string' && typeof bv === 'string') {
        return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
      }
      return sortDir === 'asc' ? (av as number) - (bv as number) : (bv as number) - (av as number);
    });
    return result;
  })();

  function toggleSort(field: SortField) {
    if (sortField === field) {
      sortDir = sortDir === 'asc' ? 'desc' : 'asc';
    } else {
      sortField = field;
      sortDir = 'asc';
    }
  }

  function sortIcon(field: SortField): string {
    if (sortField !== field) return '↕';
    return sortDir === 'asc' ? '↑' : '↓';
  }

  async function loadReport() {
    loading = true;
    error = '';
    try {
      const res = await itemsApi.dumpingReport();
      rows = res.data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити звіт');
    } finally {
      loading = false;
    }
  }

  async function handleDownloadCsv() {
    try {
      const res = await itemsApi.dumpingCsv();
      const blob = new Blob([res.data], { type: 'text/csv;charset=utf-8;' });
      downloadBlob(blob, `dumping_${new Date().toISOString().slice(0, 10)}.csv`);
    } catch {
      alert('Не вдалось завантажити CSV');
    }
  }

  function formatPrice(val: number | null): string {
    if (val === null || val === undefined) return '—';
    return val.toLocaleString('uk-UA', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  onMount(loadReport);
</script>

<svelte:head>
  <title>Демпінг — PricePulse</title>
</svelte:head>

<div class="max-w-7xl mx-auto px-3 lg:px-5 py-8">
  <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 mb-6">
    <div>
      <h1 class="text-2xl font-bold text-slate-100">Демпінг</h1>
      <p class="text-sm text-slate-500 mt-1">
        Товари, де ціна партнера нижче РРЦ
        {#if !loading}
          <span class="text-violet-400 font-semibold">({filteredRows.length})</span>
        {/if}
      </p>
    </div>

    <button
      on:click={handleDownloadCsv}
      disabled={loading || rows.length === 0}
      class="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all
        {rows.length === 0 ? 'bg-slate-800 text-slate-600 cursor-not-allowed' : 'bg-violet-600 hover:bg-violet-500 text-white'}"
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
        <polyline points="7 10 12 15 17 10"/>
        <line x1="12" y1="15" x2="12" y2="3"/>
      </svg>
      Завантажити CSV
    </button>
  </div>

  <div class="flex flex-wrap gap-3 mb-5">
    <select
      bind:value={filterPartner}
      class="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-300 focus:outline-none focus:border-violet-500"
    >
      <option value="">Всі партнери</option>
      {#each partners as p (p)}
        <option value={p}>{p}</option>
      {/each}
    </select>

    <select
      bind:value={filterBrand}
      class="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-300 focus:outline-none focus:border-violet-500"
    >
      <option value="">Всі бренди</option>
      {#each brands as b (b)}
        <option value={b}>{b}</option>
      {/each}
    </select>

    <input
      type="text"
      bind:value={searchQuery}
      placeholder="Пошук за назвою / артикулом..."
      class="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-300 placeholder-slate-600 focus:outline-none focus:border-violet-500 w-64"
    />
  </div>

  {#if loading}
    <div class="flex items-center justify-center py-20">
      <div class="w-8 h-8 border-2 border-violet-500 border-t-transparent rounded-full animate-spin"></div>
    </div>
  {:else if error}
    <div class="bg-red-900/30 border border-red-500/30 text-red-300 rounded-lg px-4 py-3 text-sm">{error}</div>
  {:else if rows.length === 0}
    <div class="text-center py-20">
      <div class="text-4xl mb-3">✅</div>
      <p class="text-lg text-slate-400">Демпінгу не виявлено</p>
      <p class="text-sm text-slate-600 mt-1">Всі ціни партнерів відповідають РРЦ</p>
    </div>
  {:else}
    <div class="overflow-x-auto rounded-xl border border-slate-700/50">
      <table class="w-full text-sm">
        <thead>
          <tr class="bg-slate-900/80 text-slate-400 text-xs uppercase tracking-wider">
            <th class="px-4 py-3 text-left cursor-pointer hover:text-slate-200 select-none" on:click={() => toggleSort('partner_name')}>
              Партнер {sortIcon('partner_name')}
            </th>
            <th class="px-4 py-3 text-left cursor-pointer hover:text-slate-200 select-none" on:click={() => toggleSort('article')}>
              Артикул {sortIcon('article')}
            </th>
            <th class="px-4 py-3 text-left cursor-pointer hover:text-slate-200 select-none" on:click={() => toggleSort('name')}>
              Назва {sortIcon('name')}
            </th>
            <th class="px-4 py-3 text-left cursor-pointer hover:text-slate-200 select-none" on:click={() => toggleSort('brand')}>
              Бренд {sortIcon('brand')}
            </th>
            <th class="px-4 py-3 text-right cursor-pointer hover:text-slate-200 select-none" on:click={() => toggleSort('partner_price')}>
              Ціна партнера {sortIcon('partner_price')}
            </th>
            <th class="px-4 py-3 text-right cursor-pointer hover:text-slate-200 select-none" on:click={() => toggleSort('rrp_price')}>
              РРЦ {sortIcon('rrp_price')}
            </th>
            <th class="px-4 py-3 text-right cursor-pointer hover:text-slate-200 select-none" on:click={() => toggleSort('diff')}>
              Різниця {sortIcon('diff')}
            </th>
            <th class="px-4 py-3 text-center">Наявність</th>
          </tr>
        </thead>
        <tbody>
          {#each filteredRows as row (row.item_id + '-' + row.partner_id)}
            <tr class="border-t border-slate-800/50 hover:bg-slate-800/40 transition-colors">
              <td class="px-4 py-3 text-slate-300 font-medium">{row.partner_name}</td>
              <td class="px-4 py-3 text-slate-400 font-mono text-xs">{row.article ?? '—'}</td>
              <td class="px-4 py-3">
                <a href="/items/{row.item_id}" class="text-violet-400 hover:text-violet-300 hover:underline transition-colors">
                  {row.name}
                </a>
              </td>
              <td class="px-4 py-3 text-slate-400">{row.brand ?? '—'}</td>
              <td class="px-4 py-3 text-right font-mono text-slate-200">
                {formatPrice(row.partner_price)}
                {#if row.below_wholesale}
                  <span class="block text-[10px] font-sans font-semibold text-red-300" title="Ціна нижча за оптову {formatPrice(row.wholesale_price)}">⛔ нижче опту</span>
                {/if}
              </td>
              <td class="px-4 py-3 text-right font-mono text-slate-400">{formatPrice(row.rrp_price)}</td>
              <td class="px-4 py-3 text-right font-mono font-bold text-red-400">
                {formatPrice(row.diff)}
              </td>
              <td class="px-4 py-3 text-center">
                {#if row.is_available}
                  <span class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-900/60 text-emerald-300">Так</span>
                {:else}
                  <span class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-slate-800 text-slate-500">Ні</span>
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>

    {#if filteredRows.length === 0 && rows.length > 0}
      <p class="text-center text-slate-500 py-10">Нічого не знайдено за вибраними фільтрами</p>
    {/if}
  {/if}
</div>
