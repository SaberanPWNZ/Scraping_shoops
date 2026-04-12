<script lang="ts">
  import { itemsStore } from '$lib/stores/items';
  import { partnersStore } from '$lib/stores/partners';
  import { tasksStore } from '$lib/stores/tasks';
  import { onMount } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';

  onMount(() => {
    itemsStore.loadItems(0, 20);
    partnersStore.load();
    tasksStore.load();
  });
</script>

<svelte:head>
  <title>Головна - Scraping Shops</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8">
  <h1 class="text-3xl font-bold text-slate-100 mb-8">Головна</h1>

  <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
    <a href="/items" class="block">
      <Card title="Всього товарів">
        <div class="text-3xl font-bold text-primary-600">
          {$itemsStore.items.length}
        </div>
        <p class="text-slate-300 mt-2">Товарів у каталозі</p>
      </Card>
    </a>

    <a href="/partners" class="block">
      <Card title="Активні партнери">
        <div class="text-3xl font-bold text-primary-600">
          {$partnersStore.partners.length}
        </div>
        <p class="text-slate-300 mt-2">Магазинів моніториться</p>
      </Card>
    </a>

    <a href="/tasks" class="block">
      <Card title="Останні завдання">
        <div class="text-3xl font-bold text-primary-600">
          {$tasksStore.tasks.length}
        </div>
        <p class="text-slate-300 mt-2">Виконано завдань</p>
      </Card>
    </a>
  </div>

  <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
    <Card title="Останні товари">
      {#if $itemsStore.loading}
        <p class="text-slate-400">Завантаження товарів...</p>
      {:else if $itemsStore.items.length === 0}
        <p class="text-slate-400">Товарів не знайдено</p>
      {:else}
        <div class="space-y-3">
          {#each $itemsStore.items.slice(0, 5) as item}
            <a href="/items/{item.id}" class="flex justify-between items-center py-2 border-b last:border-b-0 hover:bg-slate-800 -mx-2 px-2 rounded transition-colors">
              <div>
                <h3 class="font-medium text-sm">{item.name}</h3>
                <p class="text-xs text-slate-400">{item.article || 'N/A'}</p>
              </div>
              <div class="text-right">
                {#if item.rrp_price}
                  <p class="font-semibold text-sm">{item.rrp_price} ₴</p>
                {/if}
              </div>
            </a>
          {/each}
        </div>
        <div class="mt-4 text-center">
          <a href="/items" class="text-violet-400 hover:text-violet-300 font-medium text-sm">
            Всі товари →
          </a>
        </div>
      {/if}
    </Card>

    <Card title="Партнери">
      {#if $partnersStore.loading}
        <p class="text-slate-400">Завантаження партнерів...</p>
      {:else if $partnersStore.partners.length === 0}
        <p class="text-slate-400">Партнерів немає</p>
      {:else}
        <div class="space-y-2">
          {#each $partnersStore.partners.slice(0, 8) as partner}
            <a href="/partners/{partner.slug}" class="flex justify-between items-center py-2 border-b last:border-b-0 hover:bg-slate-800 -mx-2 px-2 rounded transition-colors">
              <span class="font-medium text-sm">{partner.name}</span>
              <span class="text-xs text-slate-500">{partner.web_site || ''}</span>
            </a>
          {/each}
        </div>
        <div class="mt-4 text-center">
          <a href="/partners" class="text-violet-400 hover:text-violet-300 font-medium text-sm">
            Всі партнери →
          </a>
        </div>
      {/if}
    </Card>
  </div>
</div>
