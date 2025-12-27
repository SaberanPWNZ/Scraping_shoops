<script lang="ts">
  import { authStore } from '$lib/stores/auth';
  import { itemsStore } from '$lib/stores/items';
  import { onMount } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';

  onMount(() => {
    // Load items on mount
    if ($authStore.user) {
      itemsStore.loadItems(0, 20);
    }
  });
</script>

<svelte:head>
  <title>Dashboard - Scraping Shops</title>
</svelte:head>

<div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <h1 class="text-3xl font-bold text-gray-900 mb-8">Dashboard</h1>

  {#if !$authStore.user}
    <Card>
      <div class="text-center py-12">
        <h2 class="text-2xl font-semibold mb-4">Welcome to Scraping Shops</h2>
        <p class="text-gray-600 mb-6">Please log in to access your dashboard</p>
        <a
          href="/login"
          class="inline-block px-6 py-3 bg-primary-600 hover:bg-primary-700 text-white rounded-lg transition-colors"
        >
          Go to Login
        </a>
      </div>
    </Card>
  {:else}
    <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
      <Card title="Total Items">
        <div class="text-3xl font-bold text-primary-600">
          {$itemsStore.items.length}
        </div>
        <p class="text-gray-600 mt-2">Products tracked</p>
      </Card>

      <Card title="Active Partners">
        <div class="text-3xl font-bold text-primary-600">0</div>
        <p class="text-gray-600 mt-2">Stores monitored</p>
      </Card>

      <Card title="Price Alerts">
        <div class="text-3xl font-bold text-primary-600">0</div>
        <p class="text-gray-600 mt-2">Active alerts</p>
      </Card>
    </div>

    <Card title="Recent Items">
      {#if $itemsStore.loading}
        <p class="text-gray-600">Loading items...</p>
      {:else if $itemsStore.items.length === 0}
        <p class="text-gray-600">No items found</p>
      {:else}
        <div class="space-y-4">
          {#each $itemsStore.items.slice(0, 5) as item}
            <div class="flex justify-between items-center py-3 border-b last:border-b-0">
              <div>
                <h3 class="font-medium">{item.name}</h3>
                <p class="text-sm text-gray-600">{item.article || 'N/A'}</p>
              </div>
              <div class="text-right">
                {#if item.rrp_price}
                  <p class="font-semibold">{item.rrp_price} UAH</p>
                {/if}
              </div>
            </div>
          {/each}
        </div>
        <div class="mt-4 text-center">
          <a href="/items" class="text-primary-600 hover:text-primary-700 font-medium">
            View all items →
          </a>
        </div>
      {/if}
    </Card>
  {/if}
</div>
