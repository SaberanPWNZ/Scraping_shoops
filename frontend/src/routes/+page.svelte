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
  <title>Dashboard - Scraping Shops</title>
</svelte:head>

<div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <h1 class="text-3xl font-bold text-gray-900 mb-8">Dashboard</h1>

  <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
    <a href="/items" class="block">
      <Card title="Total Items">
        <div class="text-3xl font-bold text-primary-600">
          {$itemsStore.items.length}
        </div>
        <p class="text-gray-600 mt-2">Products in catalog</p>
      </Card>
    </a>

    <a href="/partners" class="block">
      <Card title="Active Partners">
        <div class="text-3xl font-bold text-primary-600">
          {$partnersStore.partners.length}
        </div>
        <p class="text-gray-600 mt-2">Stores monitored</p>
      </Card>
    </a>

    <a href="/tasks" class="block">
      <Card title="Recent Tasks">
        <div class="text-3xl font-bold text-primary-600">
          {$tasksStore.tasks.length}
        </div>
        <p class="text-gray-600 mt-2">Task executions</p>
      </Card>
    </a>
  </div>

  <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
    <Card title="Recent Items">
      {#if $itemsStore.loading}
        <p class="text-gray-600">Loading items...</p>
      {:else if $itemsStore.items.length === 0}
        <p class="text-gray-600">No items found</p>
      {:else}
        <div class="space-y-3">
          {#each $itemsStore.items.slice(0, 5) as item}
            <a href="/items/{item.id}" class="flex justify-between items-center py-2 border-b last:border-b-0 hover:bg-gray-50 -mx-2 px-2 rounded transition-colors">
              <div>
                <h3 class="font-medium text-sm">{item.name}</h3>
                <p class="text-xs text-gray-500">{item.article || 'N/A'}</p>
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
          <a href="/items" class="text-primary-600 hover:text-primary-700 font-medium text-sm">
            View all items →
          </a>
        </div>
      {/if}
    </Card>

    <Card title="Partners">
      {#if $partnersStore.loading}
        <p class="text-gray-600">Loading partners...</p>
      {:else if $partnersStore.partners.length === 0}
        <p class="text-gray-600">No partners yet</p>
      {:else}
        <div class="space-y-2">
          {#each $partnersStore.partners.slice(0, 8) as partner}
            <a href="/partners/{partner.slug}" class="flex justify-between items-center py-2 border-b last:border-b-0 hover:bg-gray-50 -mx-2 px-2 rounded transition-colors">
              <span class="font-medium text-sm">{partner.name}</span>
              <span class="text-xs text-gray-400">{partner.web_site || ''}</span>
            </a>
          {/each}
        </div>
        <div class="mt-4 text-center">
          <a href="/partners" class="text-primary-600 hover:text-primary-700 font-medium text-sm">
            View all partners →
          </a>
        </div>
      {/if}
    </Card>
  </div>
</div>
