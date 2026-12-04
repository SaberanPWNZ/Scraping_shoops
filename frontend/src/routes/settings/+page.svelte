<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { usersApi, type UserProfile } from '#lib/api/users.ts';
  import AccountInfo from '#lib/components/settings/AccountInfo.svelte';
  import FestiveCard from '#lib/components/settings/FestiveCard.svelte';
  import ProfileForm from '#lib/components/settings/ProfileForm.svelte';
  import SubscriptionsCard from '#lib/components/settings/SubscriptionsCard.svelte';
  import WebhooksCard from '#lib/components/settings/WebhooksCard.svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import { festiveSeason } from '#lib/stores/festive.ts';

  let user = $state<UserProfile | null>(null);
  let loading = $state(true);
  let error = $state('');

  onMount(async () => {
    try {
      user = (await usersApi.me()).data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити профіль');
    }
    loading = false;
  });
</script>

<svelte:head>
  <title>Налаштування - PricePulse</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8 max-w-2xl mx-auto space-y-6">
  <h1 class="text-2xl font-bold text-slate-100">Налаштування</h1>

  {#if loading}
    <Card>
      <p class="text-center text-slate-400 py-8">Завантаження...</p>
    </Card>
  {:else if !user}
    <Card>
      <p class="text-center text-red-400 py-8">{error}</p>
    </Card>
  {:else}
    <ProfileForm bind:user />
    <AccountInfo {user} />
    <SubscriptionsCard hasTelegram={!!user.telegram_id} />
    <WebhooksCard />
    {#if festiveSeason}
      <FestiveCard />
    {/if}
  {/if}
</div>
