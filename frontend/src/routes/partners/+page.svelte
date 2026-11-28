<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { partnersStore } from '$lib/stores/partners';
  import { isStaff } from '$lib/stores/currentUser';
  import { onMount } from 'svelte';
  import { fly, slide } from 'svelte/transition';
  import Card from '$lib/components/ui/Card.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Skeleton from '$lib/components/ui/Skeleton.svelte';
  import PartnerCarousel from '$lib/components/PartnerCarousel.svelte';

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
    } catch (e) {
      formError = apiErrorMessage(e, 'Не вдалося створити партнера');
    }
    saving = false;
  }

  async function handleDelete(id: number, name: string) {
    if (!confirm(`Видалити партнера "${name}"?`)) return;
    try {
      await partnersStore.delete(id);
    } catch (e) {
      alert(apiErrorMessage(e, 'Не вдалось видалити партнера'));
    }
  }
</script>

<svelte:head>
  <title>Партнери - PricePulse</title>
</svelte:head>

<div class="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
  <div class="flex items-center justify-between mb-10">
    <div>
      <p class="text-xs font-semibold tracking-[0.2em] uppercase text-violet-400 mb-2">Каталог</p>
      <h1 class="text-4xl font-black text-white">Партнери</h1>
    </div>
    {#if $isStaff}
      <Button on:click={() => { showForm = !showForm; formError = ''; }}>
        {showForm ? 'Скасувати' : '+ Додати'}
      </Button>
    {/if}
  </div>

  {#if $partnersStore.partners.length > 0}
    <div class="-mx-4 sm:-mx-6 lg:-mx-8 mb-10 border-y border-white/5">
      <PartnerCarousel partners={$partnersStore.partners} speed={20} />
    </div>
  {/if}

  {#if showForm && $isStaff}
    <div transition:slide={{ duration: 250 }} class="mb-8">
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
    </div>
  {/if}

  {#if $partnersStore.loading}
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
      {#each Array(6) as _, i (i)}
        <div class="glass-card rounded-xl p-6">
          <div class="flex items-center gap-3 mb-4">
            <Skeleton height="h-9" width="w-9" rounded="rounded-lg" />
            <Skeleton height="h-5" width="w-32" />
          </div>
          <Skeleton height="h-3" width="w-24" />
        </div>
      {/each}
    </div>
  {:else if $partnersStore.error}
    <div class="glass-card rounded-xl p-8 text-center">
      <p class="text-red-400">{$partnersStore.error}</p>
    </div>
  {:else if $partnersStore.partners.length === 0}
    <div class="glass-card rounded-xl p-16 text-center">
      <p class="text-slate-500">Немає партнерів</p>
    </div>
  {:else}
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
      {#each $partnersStore.partners as partner, i (partner.id)}
        <div
          in:fly={{ y: 30, duration: 350, delay: i * 55, opacity: 0 }}
          class="glass-card rounded-xl p-6 flex flex-col gap-4 transition-all duration-300 hover:-translate-y-1 hover:shadow-glow group"
        >
          <div class="flex items-start justify-between">
            <a href="/partners/{partner.slug}" class="flex-1 min-w-0">
              <div class="flex items-center gap-3">
                {#if partner.logo_url}
                  <img src={partner.logo_url} alt={partner.name} class="w-9 h-9 rounded-lg object-contain flex-shrink-0 bg-white/5 p-1" />
                {:else}
                  <div class="w-9 h-9 rounded-lg bg-gradient-to-br from-violet-700 to-violet-900 flex items-center justify-center flex-shrink-0 text-violet-200 text-sm font-bold">
                    {partner.name.charAt(0).toUpperCase()}
                  </div>
                {/if}
                <h3 class="text-base font-semibold text-slate-100 group-hover:text-white truncate transition-colors">{partner.name}</h3>
              </div>
              {#if partner.web_site}
                <p class="text-xs text-slate-500 mt-2 truncate pl-12">{partner.web_site}</p>
              {/if}
            </a>
            {#if $isStaff}
            <button
              on:click={() => handleDelete(partner.id, partner.name)}
              class="ml-2 w-7 h-7 flex items-center justify-center text-slate-600 hover:text-red-400 hover:bg-red-400/10 rounded-lg transition-all flex-shrink-0 opacity-0 group-hover:opacity-100"
              title="Видалити"
            >
              ✕
            </button>
            {/if}
          </div>
          <div>
            <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium {partner.is_active ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-white/5 text-slate-500 border border-white/8'}">
              <span class="w-1.5 h-1.5 rounded-full {partner.is_active ? 'bg-emerald-400' : 'bg-slate-600'}"></span>
              {partner.is_active ? 'Активний' : 'Неактивний'}
            </span>
          </div>
        </div>
      {/each}
    </div>
  {/if}
</div>
