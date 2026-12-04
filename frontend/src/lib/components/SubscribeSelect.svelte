<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { subscriptionsApi, type Subscription } from '#lib/api/subscriptions.ts';
  import {
    SUBSCRIPTION_MODES,
    findSubscription,
    subscriptionMode,
    type SubscriptionMode,
    type SubscriptionTarget,
  } from '#lib/subscriptions.ts';

  let { itemId, partnerId }: SubscriptionTarget = $props();

  let subscription = $state<Subscription | null>(null);
  let saving = $state(false);
  let error = $state('');

  onMount(async () => {
    try {
      subscription = findSubscription((await subscriptionsApi.list()).data, { itemId, partnerId });
    } catch {}
  });

  async function change(event: Event) {
    const mode = (event.currentTarget as HTMLSelectElement).value as SubscriptionMode;
    saving = true;
    error = '';
    try {
      if (mode === 'off') {
        if (subscription) await subscriptionsApi.delete(subscription.id);
        subscription = null;
      } else {
        const body = itemId !== undefined ? { item_id: itemId } : { partner_id: partnerId };
        subscription = (await subscriptionsApi.subscribe({ ...body, only_rrp: mode === 'rrp' })).data;
      }
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось змінити підписку');
    }
    saving = false;
  }
</script>

<label class="inline-flex items-center gap-2 text-xs text-slate-400" title="Особисті сповіщення в Telegram">
  <span>🔔</span>
  <select
    value={subscriptionMode(subscription)}
    onchange={change}
    disabled={saving}
    aria-label="Сповіщення в Telegram"
    class="bg-slate-800 border border-slate-700 rounded-sm px-2 py-1 text-xs text-slate-200"
  >
    {#each SUBSCRIPTION_MODES as mode (mode.value)}
      <option value={mode.value}>{mode.label}</option>
    {/each}
  </select>
  {#if error}<span class="text-red-400">{error}</span>{/if}
</label>
