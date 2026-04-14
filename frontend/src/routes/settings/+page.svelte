<script lang="ts">
  import { onMount } from 'svelte';
  import { usersApi, type UserProfile, type UserUpdate } from '$lib/api/users';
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

  onMount(async () => {
    try {
      const res = await usersApi.me();
      user = res.data;
      email = user.email;
      username = user.username ?? '';
      firstName = user.first_name ?? '';
      lastName = user.last_name ?? '';
      phone = user.user_phone ?? '';
      telegramId = user.telegram_id ?? '';
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось завантажити профіль';
    }
    loading = false;
  });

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
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось зберегти зміни';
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
  {/if}
</div>
