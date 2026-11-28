<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { onMount } from 'svelte';
  import { usersApi, type UserProfile, type UserUpdate } from '$lib/api/users';
  import { webhooksApi, type WebhookOut } from '$lib/api/webhooks';
  import Card from '$lib/components/ui/Card.svelte';
  import Input from '$lib/components/ui/Input.svelte';
  import Button from '$lib/components/ui/Button.svelte';

  let user: UserProfile | null = null;
  let loading = true;
  let saving = false;
  let saved = false;
  let error = '';

  let email = '';
  let username = '';
  let firstName = '';
  let lastName = '';
  let phone = '';
  let telegramId = '';

  let webhooks: WebhookOut[] = [];
  let webhookUrl = '';
  let webhookSecret = '';
  let webhookPriceChange = true;
  let webhookAvailChange = true;
  let webhookSaving = false;
  let webhookError = '';

  onMount(async () => {
    try {
      const [userRes, whRes] = await Promise.all([usersApi.me(), webhooksApi.list()]);
      user = userRes.data;
      webhooks = whRes.data;
      email = user.email;
      username = user.username ?? '';
      firstName = user.first_name ?? '';
      lastName = user.last_name ?? '';
      phone = user.user_phone ?? '';
      telegramId = user.telegram_id ?? '';
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити профіль');
    }
    loading = false;
  });

  async function addWebhook() {
    if (!webhookUrl.trim()) return;
    webhookSaving = true;
    webhookError = '';
    try {
      const res = await webhooksApi.create({
        url: webhookUrl.trim(),
        secret: webhookSecret.trim() || undefined,
        on_price_change: webhookPriceChange,
        on_availability_change: webhookAvailChange,
      });
      webhooks = [res.data, ...webhooks];
      webhookUrl = '';
      webhookSecret = '';
      webhookPriceChange = true;
      webhookAvailChange = true;
    } catch (e) {
      webhookError = apiErrorMessage(e, 'Не вдалось додати webhook');
    }
    webhookSaving = false;
  }

  async function toggleWebhook(wh: WebhookOut) {
    try {
      const res = await webhooksApi.update(wh.id, { is_active: !wh.is_active });
      webhooks = webhooks.map(w => w.id === wh.id ? res.data : w);
    } catch {}
  }

  async function deleteWebhook(id: number) {
    try {
      await webhooksApi.delete(id);
      webhooks = webhooks.filter(w => w.id !== id);
    } catch {}
  }

  async function handleSave() {
    saving = true;
    saved = false;
    error = '';
    const data: UserUpdate = {
      email: email.trim(),
      username: username.trim() || undefined,
      first_name: firstName.trim() || undefined,
      last_name: lastName.trim() || undefined,
      user_phone: phone.trim() || undefined,
      telegram_id: telegramId.trim() || undefined,
    };
    try {
      const res = await usersApi.updateMe(data);
      user = res.data;
      saved = true;
      setTimeout(() => saved = false, 3000);
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось зберегти зміни');
    }
    saving = false;
  }
</script>

<svelte:head>
  <title>Налаштування - PricePulse</title>
</svelte:head>

<div class="px-3 lg:px-5 py-8 max-w-2xl mx-auto">
  <h1 class="text-2xl font-bold text-slate-100 mb-6">Налаштування</h1>

  {#if loading}
    <Card>
      <p class="text-center text-slate-400 py-8">Завантаження...</p>
    </Card>
  {:else if !user}
    <Card>
      <p class="text-center text-red-400 py-8">{error}</p>
    </Card>
  {:else}
    <Card title="Профіль">
      <div class="space-y-4">
        <Input label="Email" type="email" bind:value={email} required />
        <div class="grid grid-cols-2 gap-4">
          <Input label="Ім'я" bind:value={firstName} placeholder="Ім'я" />
          <Input label="Прізвище" bind:value={lastName} placeholder="Прізвище" />
        </div>
        <Input label="Username" bind:value={username} placeholder="Username" />
        <Input label="Телефон" bind:value={phone} placeholder="+380..." />
        <Input label="Telegram ID" bind:value={telegramId} placeholder="Telegram ID для сповіщень" />

        {#if error}
          <p class="text-sm text-red-400">{error}</p>
        {/if}

        <div class="flex items-center gap-3 pt-2">
          <Button on:click={handleSave} disabled={saving || !email.trim()}>
            {saving ? 'Збереження...' : saved ? '✓ Збережено' : 'Зберегти'}
          </Button>
          {#if saved}
            <span class="text-sm text-emerald-400">Зміни збережено</span>
          {/if}
        </div>
      </div>
    </Card>

    <div class="mt-6">
      <Card title="Інформація">
        <div class="space-y-2 text-sm text-slate-400">
          <div class="flex justify-between">
            <span>Зареєстровано:</span>
            <span class="text-slate-200">{new Date(user.created_at).toLocaleDateString('uk-UA')}</span>
          </div>
          {#if user.last_login}
            <div class="flex justify-between">
              <span>Останній вхід:</span>
              <span class="text-slate-200">{new Date(user.last_login).toLocaleString('uk-UA')}</span>
            </div>
          {/if}
          <div class="flex justify-between">
            <span>Роль:</span>
            <span class="text-slate-200">{user.is_superuser ? 'Адміністратор' : user.is_staff ? 'Персонал' : 'Користувач'}</span>
          </div>
        </div>
      </Card>
    </div>
    <div class="mt-6">
      <Card title="Webhooks">
        <div class="space-y-4">
          <div class="space-y-3">
            <Input label="URL" bind:value={webhookUrl} placeholder="https://example.com/webhook" />
            <Input label="Secret (необов'язково)" bind:value={webhookSecret} placeholder="HMAC secret" />
            <div class="flex items-center gap-6 text-sm text-slate-300">
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" bind:checked={webhookPriceChange} class="accent-emerald-500" />
                Зміна ціни
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" bind:checked={webhookAvailChange} class="accent-emerald-500" />
                Зміна наявності
              </label>
            </div>
            {#if webhookError}
              <p class="text-sm text-red-400">{webhookError}</p>
            {/if}
            <Button on:click={addWebhook} disabled={webhookSaving || !webhookUrl.trim()}>
              {webhookSaving ? 'Додавання...' : 'Додати webhook'}
            </Button>
          </div>

          {#if webhooks.length > 0}
            <div class="border-t border-slate-700 pt-4 space-y-3">
              {#each webhooks as wh (wh.id)}
                <div class="flex items-center justify-between gap-3 rounded-lg bg-slate-800/60 px-4 py-3">
                  <div class="min-w-0 flex-1">
                    <p class="text-sm text-slate-200 truncate">{wh.url}</p>
                    <div class="flex gap-3 mt-1 text-xs text-slate-400">
                      {#if wh.on_price_change}<span class="text-emerald-400">💰 ціна</span>{/if}
                      {#if wh.on_availability_change}<span class="text-blue-400">📦 наявність</span>{/if}
                    </div>
                  </div>
                  <div class="flex items-center gap-2 shrink-0">
                    <button
                      on:click={() => toggleWebhook(wh)}
                      class="text-xs px-2 py-1 rounded {wh.is_active ? 'bg-emerald-600/20 text-emerald-400' : 'bg-slate-700 text-slate-500'}"
                    >
                      {wh.is_active ? 'Активний' : 'Вимкнений'}
                    </button>
                    <button on:click={() => deleteWebhook(wh.id)} class="text-red-400 hover:text-red-300 text-sm">✕</button>
                  </div>
                </div>
              {/each}
            </div>
          {:else}
            <p class="text-sm text-slate-500 pt-2">Немає налаштованих webhooks</p>
          {/if}
        </div>
      </Card>
    </div>
  {/if}
</div>
