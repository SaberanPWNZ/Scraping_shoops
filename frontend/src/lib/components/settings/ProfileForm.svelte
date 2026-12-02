<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { usersApi, type UserProfile, type UserUpdate } from '$lib/api/users';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';
  import Input from '$lib/components/ui/Input.svelte';

  export let user: UserProfile;

  let email = user.email;
  let username = user.username ?? '';
  let firstName = user.first_name ?? '';
  let lastName = user.last_name ?? '';
  let phone = user.user_phone ?? '';
  let telegramId = user.telegram_id ?? '';
  let saving = false;
  let saved = false;
  let error = '';

  async function save() {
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
      user = (await usersApi.updateMe(data)).data;
      saved = true;
      setTimeout(() => (saved = false), 3000);
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось зберегти зміни');
    }
    saving = false;
  }
</script>

<Card title="Профіль">
  <div class="space-y-4">
    <div><Input id="profile-email" label="Email" type="email" bind:value={email} required /></div>
    <div class="grid grid-cols-2 gap-4">
      <div><Input id="profile-first-name" label="Ім'я" bind:value={firstName} placeholder="Ім'я" /></div>
      <div><Input id="profile-last-name" label="Прізвище" bind:value={lastName} placeholder="Прізвище" /></div>
    </div>
    <div><Input id="profile-username" label="Username" bind:value={username} placeholder="Username" /></div>
    <div><Input id="profile-phone" label="Телефон" bind:value={phone} placeholder="+380..." /></div>
    <div><Input id="profile-telegram" label="Telegram ID" bind:value={telegramId} placeholder="Telegram ID для сповіщень" /></div>

    {#if error}
      <p class="text-sm text-red-400">{error}</p>
    {/if}

    <div class="flex items-center gap-3 pt-2">
      <Button on:click={save} disabled={saving || !email.trim()}>
        {saving ? 'Збереження...' : saved ? '✓ Збережено' : 'Зберегти'}
      </Button>
      {#if saved}
        <span class="text-sm text-emerald-400">Зміни збережено</span>
      {/if}
    </div>
  </div>
</Card>
