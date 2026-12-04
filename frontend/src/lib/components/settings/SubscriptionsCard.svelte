<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { subscriptionsApi, type Subscription } from '#lib/api/subscriptions.ts';
  import Card from '#lib/components/ui/Card.svelte';
  import { subscriptionTitle } from '#lib/subscriptions.ts';

  interface Props {
    hasTelegram: boolean;
  }

  let { hasTelegram }: Props = $props();

  let subscriptions = $state<Subscription[]>([]);
  let error = $state('');

  onMount(async () => {
    try {
      subscriptions = (await subscriptionsApi.list()).data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити підписки');
    }
  });

  async function setOnlyRrp(subscription: Subscription, onlyRrp: boolean) {
    error = '';
    try {
      const res = await subscriptionsApi.subscribe({
        item_id: subscription.item_id,
        partner_id: subscription.partner_id,
        only_rrp: onlyRrp,
      });
      subscriptions = subscriptions.map((s) => (s.id === subscription.id ? res.data : s));
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось змінити підписку');
    }
  }

  async function remove(id: number) {
    error = '';
    try {
      await subscriptionsApi.delete(id);
      subscriptions = subscriptions.filter((s) => s.id !== id);
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось видалити підписку');
    }
  }
</script>

<Card title="Підписки на сповіщення">
  <div class="space-y-3">
    {#if !hasTelegram}
      <p class="text-sm text-amber-400">
        Вкажіть Telegram ID у профілі й надішліть боту будь-яке повідомлення, інакше сповіщення не прийдуть.
      </p>
    {/if}
    {#if error}
      <p class="text-sm text-red-400">{error}</p>
    {/if}
    {#if subscriptions.length === 0}
      <p class="text-sm text-slate-500">
        Підписок немає. Стежити за товаром чи партнером можна на їхніх сторінках (🔔).
      </p>
    {:else}
      <div class="space-y-2" data-testid="subscriptions">
        {#each subscriptions as subscription (subscription.id)}
          <div class="flex items-center justify-between gap-3 rounded-lg bg-slate-800/60 px-4 py-3">
            <div class="min-w-0">
              <a
                href={subscription.item_id ? `/items/${subscription.item_id}` : `/partners/${subscription.partner_slug}`}
                class="text-sm text-slate-200 hover:text-violet-400 truncate block"
              >{subscriptionTitle(subscription)}</a>
              <span class="text-xs text-slate-500">{subscription.item_id ? 'товар' : 'партнер'}</span>
            </div>
            <div class="flex items-center gap-3 shrink-0">
              <label class="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={subscription.only_rrp}
                  onchange={(e) => setOnlyRrp(subscription, e.currentTarget.checked)}
                  class="accent-emerald-500"
                />
                Лише РРЦ
              </label>
              <button
                onclick={() => remove(subscription.id)}
                class="text-red-400 hover:text-red-300 text-sm"
                aria-label="Відписатися від {subscriptionTitle(subscription)}"
              >✕</button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </div>
</Card>
