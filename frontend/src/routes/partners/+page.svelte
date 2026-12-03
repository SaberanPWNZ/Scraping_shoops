<script lang="ts">
  import { onMount } from 'svelte';
  import { fly, slide } from 'svelte/transition';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import type { Partner } from '#lib/api/partners.ts';
  import PartnerCarousel from '#lib/components/PartnerCarousel.svelte';
  import NewPartnerForm from '#lib/components/partner/NewPartnerForm.svelte';
  import PartnerCard from '#lib/components/partner/PartnerCard.svelte';
  import PartnerGridSkeleton from '#lib/components/partner/PartnerGridSkeleton.svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import { isStaff } from '#lib/stores/currentUser.ts';
  import { partnersStore } from '#lib/stores/partners.ts';

  let showForm = $state(false);

  async function remove(partner: Partner) {
    if (!confirm(`Видалити партнера "${partner.name}"?`)) return;
    try {
      await partnersStore.delete(partner.id);
    } catch (e) {
      alert(apiErrorMessage(e, 'Не вдалось видалити партнера'));
    }
  }

  onMount(() => partnersStore.load());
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
      <Button onclick={() => (showForm = !showForm)}>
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
      <NewPartnerForm onCreate={partnersStore.create} onCreated={() => (showForm = false)} />
    </div>
  {/if}

  {#if $partnersStore.loading}
    <PartnerGridSkeleton />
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
        <div in:fly={{ y: 30, duration: 350, delay: i * 55, opacity: 0 }}>
          <PartnerCard {partner} canDelete={$isStaff} onDelete={remove} />
        </div>
      {/each}
    </div>
  {/if}
</div>
