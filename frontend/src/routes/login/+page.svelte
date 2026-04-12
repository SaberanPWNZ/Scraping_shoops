<script lang="ts">
  import { goto } from '$app/navigation';
  import { authStore } from '$lib/stores/auth';
  import Input from '$lib/components/ui/Input.svelte';
  import Button from '$lib/components/ui/Button.svelte';

  let username = '';
  let password = '';

  async function handleSubmit(e: SubmitEvent) {
    e.preventDefault();
    const ok = await authStore.login(username, password);
    if (ok) goto('/');
  }
</script>

<svelte:head>
  <title>Вхід - PricePulse</title>
</svelte:head>

<div class="min-h-screen flex items-center justify-center bg-slate-950 px-4">
  <div class="w-full max-w-sm">
    <div class="text-center mb-8">
      <div class="inline-flex items-center gap-2.5 mb-3">
        <div class="flex items-center justify-center w-10 h-10 rounded-xl bg-violet-600">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="M2 12h3.5l2-5.5 3.5 11 2.5-8.5 2 5.5 1.5-2.5H22" />
          </svg>
        </div>
        <h1 class="text-3xl font-bold tracking-tight text-white">Price<span class="text-violet-400">Pulse</span></h1>
      </div>
      <p class="text-slate-400 mt-2 text-sm">Введіть дані для входу</p>
    </div>

    <div class="bg-slate-900 rounded-xl border border-slate-700 p-8">
      <form on:submit={handleSubmit} class="space-y-4">
        <Input
          bind:value={username}
          placeholder="Електронна пошта"
          type="email"
          disabled={$authStore.loading}
        />
        <Input
          bind:value={password}
          placeholder="Пароль"
          type="password"
          disabled={$authStore.loading}
        />

        {#if $authStore.error}
          <p class="text-sm text-red-600">{$authStore.error}</p>
        {/if}

        <Button
          type="submit"
          disabled={$authStore.loading || !username || !password}
          fullWidth
        >
          {$authStore.loading ? 'Вхід...' : 'Увійти'}
        </Button>
      </form>
    </div>
  </div>
</div>
