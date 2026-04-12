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
      formError = e.response?.data?.detail || 'Не вдалося створити партнера';
    }
    saving = false;
  }

  async function handleDelete(id: number, name: string) {
    if (!confirm(`Видалити партнера "${name}"?`)) return;
    try {
      await partnersStore.delete(id);
    } catch {}
  }
</script>

<svelte:head>
  <title>Партнери - PricePulse</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-3 lg:px-5 py-8">
  <div class="flex items-center justify-between mb-8">
    <h1 class="text-3xl font-bold text-slate-100">Партнери</h1>
    <Button on:click={() => { showForm = !showForm; formError = ''; }}>
      {showForm ? 'Скасувати' : '+ Додати партнера'}
    </Button>
  </div>

  {#if showForm}
    <Card title="Новий партнер">
      <div class="space-y-3">
        <Input bind:value={newName} placeholder="Назва партнера *" />
        <Input bind:value={newWebSite} placeholder="Веб-сайт (необов'язково)" />
        {#if formError}
          <p class="text-sm text-red-400">{formError}</p>
        {/if}
        <Button on:click={handleCreate} disabled={saving || !newName.trim()} fullWidth>
          {saving ? 'Збереження...' : 'Створити'}
        </Button>
      </div>
    </Card>
  {/if}

  {#if $partnersStore.loading}
    <Card>
      <p class="text-center text-slate-400 py-8">Завантаження партнерів...</p>
    </Card>
  {:else if $partnersStore.error}
    <Card>
      <p class="text-center text-red-400 py-8">{$partnersStore.error}</p>
    </Card>
  {:else if $partnersStore.partners.length === 0}
    <Card>
      <p class="text-center text-slate-400 py-8">Немає партнерів</p>
    </Card>
  {:else}
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
      {#each $partnersStore.partners as partner (partner.id)}
        <div class="bg-slate-900 rounded-lg border border-slate-700 p-6 hover:border-slate-600 transition-all">
          <div class="flex items-start justify-between">
            <a href="/partners/{partner.slug}" class="flex-1 min-w-0">
              <div class="flex items-center gap-3">
                {#if partner.logo_url}
                  <img src={partner.logo_url} alt={partner.name} class="w-8 h-8 rounded object-contain flex-shrink-0 bg-slate-800" />
                {:else}
                  <div class="w-8 h-8 rounded bg-slate-700 flex items-center justify-center flex-shrink-0 text-slate-400 text-xs font-bold">
                    {partner.name.charAt(0).toUpperCase()}
                  </div>
                {/if}
                <h3 class="text-lg font-semibold text-slate-100 hover:text-violet-400 truncate">{partner.name}</h3>
              </div>
              {#if partner.web_site}
                <p class="text-sm text-gray-400 mt-1 truncate">{partner.web_site}</p>
              {/if}
            </a>
            <button
              on:click={() => handleDelete(partner.id, partner.name)}
              class="ml-2 text-slate-500 hover:text-red-400 transition-colors flex-shrink-0"
              title="Видалити"
            >
              ✕
            </button>
          </div>
          <div class="mt-4">
            <span
              class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium {partner.is_active ? 'bg-emerald-900/60 text-emerald-300' : 'bg-slate-800 text-slate-500'}"
            >
              {partner.is_active ? 'Активний' : 'Неактивний'}
            </span>
          </div>
        </div>
      {/each}
    </div>
  {/if}
</div>
