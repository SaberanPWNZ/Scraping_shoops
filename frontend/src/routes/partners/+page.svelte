<script lang="ts">
  import { partnersStore } from '$lib/stores/partners';
  import { onMount } from 'svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import Input from '$lib/components/ui/Input.svelte';

  let showForm = false;
  let newName = '';
  let newWebSite = '';
  let saving = false;
  let formError = '';

  onMount(() => {
    partnersStore.load();
  });

  async function handleCreate() {
    if (!newName.trim()) return;
    saving = true;
    formError = '';
    try {
      await partnersStore.create({ name: newName.trim(), web_site: newWebSite.trim() || undefined });
      newName = '';
      newWebSite = '';
      showForm = false;
    } catch (e: any) {
      formError = e.response?.data?.detail || 'Failed to create partner';
    }
    saving = false;
  }

  async function handleDelete(id: number, name: string) {
    if (!confirm(`Delete partner "${name}"?`)) return;
    try {
      await partnersStore.delete(id);
    } catch {}
  }
</script>

<svelte:head>
  <title>Partners - Scraping Shops</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
  <div class="flex items-center justify-between mb-8">
    <h1 class="text-3xl font-bold text-gray-900">Partners</h1>
    <Button on:click={() => { showForm = !showForm; formError = ''; }}>
      {showForm ? 'Cancel' : '+ Add Partner'}
    </Button>
  </div>

  {#if showForm}
    <Card title="New Partner">
      <div class="space-y-3">
        <Input bind:value={newName} placeholder="Partner name *" />
        <Input bind:value={newWebSite} placeholder="Website URL (optional)" />
        {#if formError}
          <p class="text-sm text-red-600">{formError}</p>
        {/if}
        <Button on:click={handleCreate} disabled={saving || !newName.trim()} fullWidth>
          {saving ? 'Saving...' : 'Create'}
        </Button>
      </div>
    </Card>
  {/if}

  {#if $partnersStore.loading}
    <Card>
      <p class="text-center text-gray-500 py-8">Loading partners...</p>
    </Card>
  {:else if $partnersStore.error}
    <Card>
      <p class="text-center text-red-500 py-8">{$partnersStore.error}</p>
    </Card>
  {:else if $partnersStore.partners.length === 0}
    <Card>
      <p class="text-center text-gray-500 py-8">No partners found</p>
    </Card>
  {:else}
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
      {#each $partnersStore.partners as partner (partner.id)}
        <div class="bg-white rounded-lg shadow-sm border border-gray-200 p-6 hover:shadow-md transition-all">
          <div class="flex items-start justify-between">
            <a href="/partners/{partner.slug}" class="flex-1 min-w-0">
              <h3 class="text-lg font-semibold text-gray-900 hover:text-primary-600">{partner.name}</h3>
              {#if partner.web_site}
                <p class="text-sm text-gray-400 mt-1 truncate">{partner.web_site}</p>
              {/if}
            </a>
            <button
              on:click={() => handleDelete(partner.id, partner.name)}
              class="ml-2 text-gray-300 hover:text-red-500 transition-colors flex-shrink-0"
              title="Delete"
            >
              ✕
            </button>
          </div>
          <div class="mt-4">
            <span
              class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium {partner.is_active ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-500'}"
            >
              {partner.is_active ? 'Active' : 'Inactive'}
            </span>
          </div>
        </div>
      {/each}
    </div>
  {/if}
</div>
