<script lang="ts">
  import { itemsStore } from '$lib/stores/items';
  import { onMount } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Input from '$lib/components/ui/Input.svelte';

  let searchQuery = '';
  let searchTimeout: NodeJS.Timeout;

  onMount(() => {
    itemsStore.loadItems(0, 100);
  });

  function handleSearch() {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => {
      if (searchQuery.length >= 2) {
        itemsStore.searchItems(searchQuery, 50);
      } else {
        itemsStore.loadItems(0, 100);
      }
    }, 300);
  }
</script>

<svelte:head>
  <title>Items - Scraping Shops</title>
</svelte:head>

<div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <div class="flex justify-between items-center mb-8">
    <h1 class="text-3xl font-bold text-gray-900">Items</h1>
  </div>

  <div class="mb-6">
    <Input
      type="text"
      bind:value={searchQuery}
      placeholder="Search items..."
      on:input={handleSearch}
    />
  </div>

  {#if $itemsStore.loading}
    <Card>
      <p class="text-center text-gray-600 py-8">Loading items...</p>
    </Card>
  {:else if $itemsStore.error}
    <Card>
      <p class="text-center text-red-600 py-8">{$itemsStore.error}</p>
    </Card>
  {:else if $itemsStore.items.length === 0}
    <Card>
      <p class="text-center text-gray-600 py-8">No items found</p>
    </Card>
  {:else}
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {#each $itemsStore.items as item}
        <Card>
          <a href="/items/{item.id}" class="block hover:opacity-75 transition-opacity">
            {#if item.image_url}
              <img
                src={item.image_url}
                alt={item.name}
                class="w-full h-48 object-cover rounded-lg mb-4"
              />
            {/if}
            <h3 class="font-semibold text-lg mb-2">{item.name}</h3>
            <p class="text-sm text-gray-600 mb-2">
              Article: {item.article || 'N/A'}
            </p>
            {#if item.rrp_price}
              <p class="text-xl font-bold text-primary-600">
                {item.rrp_price} UAH
              </p>
            {/if}
          </a>
        </Card>
      {/each}
    </div>
  {/if}
</div>
