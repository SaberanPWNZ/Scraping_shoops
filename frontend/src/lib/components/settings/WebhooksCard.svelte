<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { webhooksApi, type WebhookOut } from '#lib/api/webhooks.ts';
  import Button from '#lib/components/ui/Button.svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import Input from '#lib/components/ui/Input.svelte';

  let webhooks = $state<WebhookOut[]>([]);
  let url = $state('');
  let secret = $state('');
  let onPriceChange = $state(true);
  let onAvailabilityChange = $state(true);
  let saving = $state(false);
  let error = $state('');

  onMount(async () => {
    try {
      webhooks = (await webhooksApi.list()).data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити webhooks');
    }
  });

  async function add() {
    if (!url.trim()) return;
    saving = true;
    error = '';
    try {
      const res = await webhooksApi.create({
        url: url.trim(),
        secret: secret.trim() || undefined,
        on_price_change: onPriceChange,
        on_availability_change: onAvailabilityChange,
      });
      webhooks = [res.data, ...webhooks];
      url = '';
      secret = '';
      onPriceChange = true;
      onAvailabilityChange = true;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось додати webhook');
    }
    saving = false;
  }

  async function toggle(webhook: WebhookOut) {
    error = '';
    try {
      const res = await webhooksApi.update(webhook.id, { is_active: !webhook.is_active });
      webhooks = webhooks.map((w) => (w.id === webhook.id ? res.data : w));
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось змінити webhook');
    }
  }

  async function remove(id: number) {
    error = '';
    try {
      await webhooksApi.delete(id);
      webhooks = webhooks.filter((w) => w.id !== id);
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось видалити webhook');
    }
  }
</script>

<Card title="Webhooks">
  <div class="space-y-4">
    <div class="space-y-3">
      <Input label="URL" bind:value={url} placeholder="https://example.com/webhook" />
      <Input label="Secret (необов'язково)" bind:value={secret} placeholder="HMAC secret" />
      <div class="flex items-center gap-6 text-sm text-slate-300">
        <label class="flex items-center gap-2 cursor-pointer">
          <input type="checkbox" bind:checked={onPriceChange} class="accent-emerald-500" />
          Зміна ціни
        </label>
        <label class="flex items-center gap-2 cursor-pointer">
          <input type="checkbox" bind:checked={onAvailabilityChange} class="accent-emerald-500" />
          Зміна наявності
        </label>
      </div>
      {#if error}
        <p class="text-sm text-red-400">{error}</p>
      {/if}
      <Button onclick={add} disabled={saving || !url.trim()}>
        {saving ? 'Додавання...' : 'Додати webhook'}
      </Button>
    </div>

    {#if webhooks.length > 0}
      <div class="border-t border-slate-700 pt-4 space-y-3" data-testid="webhooks">
        {#each webhooks as webhook (webhook.id)}
          <div class="flex items-center justify-between gap-3 rounded-lg bg-slate-800/60 px-4 py-3">
            <div class="min-w-0 flex-1">
              <p class="text-sm text-slate-200 truncate">{webhook.url}</p>
              <div class="flex gap-3 mt-1 text-xs text-slate-400">
                {#if webhook.on_price_change}<span class="text-emerald-400">💰 ціна</span>{/if}
                {#if webhook.on_availability_change}<span class="text-blue-400">📦 наявність</span>{/if}
              </div>
            </div>
            <div class="flex items-center gap-2 shrink-0">
              <button
                onclick={() => toggle(webhook)}
                class="text-xs px-2 py-1 rounded-sm {webhook.is_active ? 'bg-emerald-600/20 text-emerald-400' : 'bg-slate-700 text-slate-500'}"
              >
                {webhook.is_active ? 'Активний' : 'Вимкнений'}
              </button>
              <button onclick={() => remove(webhook.id)} class="text-red-400 hover:text-red-300 text-sm" aria-label="Видалити webhook {webhook.url}">✕</button>
            </div>
          </div>
        {/each}
      </div>
    {:else}
      <p class="text-sm text-slate-500 pt-2">Немає налаштованих webhooks</p>
    {/if}
  </div>
</Card>
