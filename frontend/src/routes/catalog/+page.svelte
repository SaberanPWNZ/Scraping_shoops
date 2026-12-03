<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { catalogApi, type CatalogSource } from '#lib/api/catalog.ts';
  import SourceCard from '#lib/components/catalog/SourceCard.svelte';
  import SourceEditor from '#lib/components/catalog/SourceEditor.svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import { isStaff } from '#lib/stores/currentUser.ts';

  let sources = $state<CatalogSource[]>([]);
  let loading = $state(true);
  let error = $state('');
  let editing = $state<CatalogSource | 'new' | null>(null);

  async function load() {
    error = '';
    try {
      sources = (await catalogApi.sources()).data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити джерела');
    }
    loading = false;
  }

  async function saved() {
    editing = null;
    await load();
  }

  onMount(load);
</script>

<svelte:head>
  <title>Каталог - PricePulse</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8 space-y-6">
  <div class="flex flex-wrap items-end justify-between gap-3">
    <div>
      <h1 class="text-3xl font-bold text-slate-100">Каталог</h1>
      <p class="text-sm text-slate-400 mt-1">Звідки імпортуються товари, РРЦ і партнерські ціни. Google-таблиці оновлюються кожні 10 хвилин, файли — коли ви завантажуєте новий прайс.</p>
    </div>
    {#if $isStaff && editing === null}
      <button onclick={() => (editing = 'new')} class="px-4 py-2 rounded-md text-sm font-medium bg-violet-600 hover:bg-violet-700 text-white">+ Додати джерело</button>
    {/if}
  </div>

  {#if editing !== null && $isStaff}
    {#key editing}
      <SourceEditor source={editing === 'new' ? null : editing} onSaved={saved} onCancel={() => (editing = null)} />
    {/key}
  {/if}

  {#if loading}
    <Card><p class="text-center text-slate-400 py-8">Завантаження...</p></Card>
  {:else if error}
    <Card><p class="text-center text-red-400 py-8">{error}</p></Card>
  {:else if sources.length === 0}
    <Card><p class="text-center text-slate-400 py-8">Джерел ще немає. Додайте Google-таблицю або файл прайсу.</p></Card>
  {:else}
    <div class="space-y-3">
      {#each sources as source (source.id)}
        <SourceCard {source} canEdit={$isStaff} onEdit={(s) => (editing = s)} onChanged={load} />
      {/each}
    </div>
  {/if}
</div>
