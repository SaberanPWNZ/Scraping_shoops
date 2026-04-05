<script lang="ts">
  import { trackingStore } from '$lib/stores/tracking';
  import { itemsStore } from '$lib/stores/items';
  import { onMount } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import type { TrackedURL } from '$lib/api/tracking';

  let newUrl = '';
  let addError = '';
  let adding = false;

  let showLinkModal = false;
  let linkingEntry: TrackedURL | null = null;
  let itemSearch = '';
  let itemSearchTimeout: ReturnType<typeof setTimeout>;

  onMount(() => {
    trackingStore.load();
  });

  async function handleAddUrl() {
    if (!newUrl.trim()) return;
    adding = true;
    addError = '';
    try {
      await trackingStore.addUrl(newUrl.trim());
      newUrl = '';
    } catch (e: any) {
      addError = e.response?.data?.detail || 'Failed to add URL';
    } finally {
      adding = false;
    }
  }

  function openLinkModal(entry: TrackedURL) {
    linkingEntry = entry;
    showLinkModal = true;
    itemsStore.loadItems(0, 100);
  }

  function closeLinkModal() {
    showLinkModal = false;
    linkingEntry = null;
    itemSearch = '';
  }

  function handleItemSearch() {
    clearTimeout(itemSearchTimeout);
    itemSearchTimeout = setTimeout(() => {
      if (itemSearch.length >= 2) {
        itemsStore.searchItems(itemSearch, 20);
      } else {
        itemsStore.loadItems(0, 100);
      }
    }, 300);
  }

  async function handleLinkItem(itemId: number) {
    if (!linkingEntry) return;
    try {
      await trackingStore.linkToItem(linkingEntry.id, itemId);
      closeLinkModal();
    } catch (e: any) {
      addError = e.response?.data?.detail || 'Failed to link item';
    }
  }

  async function handleUnlink(urlId: number) {
    await trackingStore.unlinkFromItem(urlId);
  }

  async function handleDelete(urlId: number) {
    if (!confirm('Remove this tracked URL?')) return;
    await trackingStore.removeUrl(urlId);
  }

  async function handleRefresh(urlId: number) {
    await trackingStore.refreshUrl(urlId);
  }

  function availabilityBadge(avail: string | null): { text: string; cls: string } {
    if (avail === 'in_stock') return { text: 'In Stock', cls: 'bg-green-100 text-green-800' };
    if (avail === 'out_of_stock') return { text: 'Out of Stock', cls: 'bg-red-100 text-red-800' };
    if (avail === 'preorder') return { text: 'Preorder', cls: 'bg-yellow-100 text-yellow-800' };
    return { text: 'Unknown', cls: 'bg-gray-100 text-gray-500' };
  }
</script>

<svelte:head>
  <title>Price Tracking</title>
</svelte:head>

<div class="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <h1 class="text-3xl font-bold text-gray-900 mb-8">Price Tracking</h1>

  <Card>
    <form on:submit|preventDefault={handleAddUrl} class="flex gap-3">
      <input
        type="url"
        bind:value={newUrl}
        placeholder="Paste a product URL to track prices..."
        class="flex-1 rounded-lg border border-gray-300 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
        required
      />
      <Button type="submit" disabled={adding}>
        {adding ? 'Adding...' : 'Track'}
      </Button>
    </form>
    {#if addError}
      <p class="mt-2 text-sm text-red-600">{addError}</p>
    {/if}
  </Card>

  <div class="mt-8 space-y-4">
    {#if $trackingStore.loading}
      <Card>
        <p class="text-center text-gray-500 py-8">Loading...</p>
      </Card>
    {:else if $trackingStore.error}
      <Card>
        <p class="text-center text-red-500 py-8">{$trackingStore.error}</p>
      </Card>
    {:else if $trackingStore.urls.length === 0}
      <Card>
        <p class="text-center text-gray-500 py-8">
          No URLs tracked yet. Paste a product URL above to start monitoring prices.
        </p>
      </Card>
    {:else}
      {#each $trackingStore.urls as entry (entry.id)}
        <Card>
          <div class="flex gap-4">
            <div class="w-20 h-20 rounded-lg bg-gray-50 flex-shrink-0 overflow-hidden flex items-center justify-center">
              {#if entry.scraped_data?.image_url}
                <img
                  src={entry.scraped_data.image_url}
                  alt=""
                  class="w-full h-full object-contain"
                />
              {:else}
                <span class="text-gray-300 text-xs text-center px-1">No image</span>
              {/if}
            </div>

            <div class="flex-1 min-w-0">
              <div class="flex items-start justify-between gap-4">
                <div class="min-w-0 flex-1">
                  {#if entry.scraped_data}
                    <h3 class="font-semibold text-gray-900 leading-snug">
                      {entry.scraped_data.title}
                    </h3>
                    {#if entry.scraped_data.article}
                      <p class="text-xs text-gray-400 mt-0.5">SKU: {entry.scraped_data.article}</p>
                    {/if}
                  {:else if entry.is_processed}
                    <h3 class="font-semibold text-gray-400">Scraping failed</h3>
                  {:else}
                    <h3 class="font-semibold text-gray-400 animate-pulse">Scraping...</h3>
                  {/if}

                  <div class="flex items-center gap-2 mt-2 flex-wrap">
                    <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-800 capitalize">
                      {entry.partner}
                    </span>
                    {#if entry.scraped_data?.availability}
                      {@const badge = availabilityBadge(entry.scraped_data.availability)}
                      <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium {badge.cls}">
                        {badge.text}
                      </span>
                    {/if}
                  </div>

                  {#if entry.linked_item}
                    <p class="mt-2 text-sm text-gray-600">
                      Linked to:
                      <span class="font-medium text-gray-900">{entry.linked_item.name}</span>
                      <button
                        on:click={() => handleUnlink(entry.id)}
                        class="ml-2 text-xs text-red-400 hover:text-red-600 underline"
                      >
                        unlink
                      </button>
                    </p>
                  {:else if entry.is_processed && entry.scraped_data}
                    <button
                      on:click={() => openLinkModal(entry)}
                      class="mt-2 text-sm font-medium text-primary-600 hover:text-primary-800"
                    >
                      + Link to catalog item
                    </button>
                  {/if}
                </div>

                <div class="text-right flex-shrink-0">
                  {#if entry.scraped_data?.price}
                    <p class="text-xl font-bold text-gray-900">
                      {entry.scraped_data.price.toLocaleString('uk-UA')} ₴
                    </p>
                  {/if}
                  {#if entry.scraped_data?.rrp_price && entry.scraped_data.rrp_price !== entry.scraped_data.price}
                    <p class="text-sm text-gray-400 line-through">
                      {entry.scraped_data.rrp_price.toLocaleString('uk-UA')} ₴
                    </p>
                  {/if}
                </div>
              </div>

              <div class="flex items-center gap-3 mt-3 pt-3 border-t border-gray-100">
                <a
                  href={entry.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="text-xs text-gray-400 hover:text-gray-600 truncate max-w-xs"
                >
                  {entry.url}
                </a>
                <div class="flex items-center gap-3 ml-auto flex-shrink-0">
                  <button
                    on:click={() => handleRefresh(entry.id)}
                    class="text-xs text-gray-500 hover:text-primary-600 transition-colors"
                  >
                    Refresh
                  </button>
                  <button
                    on:click={() => handleDelete(entry.id)}
                    class="text-xs text-red-400 hover:text-red-600 transition-colors"
                  >
                    Remove
                  </button>
                </div>
              </div>
            </div>
          </div>
        </Card>
      {/each}
    {/if}
  </div>
</div>

{#if showLinkModal}
  <div
    class="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4"
    on:click|self={closeLinkModal}
    role="dialog"
    aria-modal="true"
  >
    <div class="bg-white rounded-xl shadow-xl w-full max-w-lg">
      <div class="p-6">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-lg font-semibold text-gray-900">Link to catalog item</h2>
          <button
            on:click={closeLinkModal}
            class="text-gray-400 hover:text-gray-600 text-2xl leading-none"
          >
            &times;
          </button>
        </div>

        {#if linkingEntry?.scraped_data}
          <div class="bg-gray-50 rounded-lg p-3 mb-4">
            <p class="font-medium text-sm text-gray-900">{linkingEntry.scraped_data.title}</p>
            {#if linkingEntry.scraped_data.price}
              <p class="text-sm text-gray-600 mt-1">
                {linkingEntry.scraped_data.price.toLocaleString('uk-UA')} ₴
              </p>
            {/if}
          </div>
        {/if}

        <Input
          type="text"
          bind:value={itemSearch}
          placeholder="Search catalog items..."
          on:input={handleItemSearch}
        />

        <div class="mt-3 max-h-64 overflow-y-auto space-y-1">
          {#if $itemsStore.loading}
            <p class="text-sm text-gray-500 text-center py-4">Loading items...</p>
          {:else if $itemsStore.items.length === 0}
            <p class="text-sm text-gray-500 text-center py-4">No items found</p>
          {:else}
            {#each $itemsStore.items as catalogItem}
              <button
                on:click={() => handleLinkItem(catalogItem.id)}
                class="w-full text-left px-3 py-2.5 rounded-lg hover:bg-primary-50 transition-colors"
              >
                <p class="text-sm font-medium text-gray-900">{catalogItem.name}</p>
                {#if catalogItem.article}
                  <p class="text-xs text-gray-500">{catalogItem.article}</p>
                {/if}
              </button>
            {/each}
          {/if}
        </div>
      </div>
    </div>
  </div>
{/if}
