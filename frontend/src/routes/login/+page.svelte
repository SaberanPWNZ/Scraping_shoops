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
  <title>Login - Scraping Shops</title>
</svelte:head>

<div class="min-h-screen flex items-center justify-center bg-gray-50 px-4">
  <div class="w-full max-w-sm">
    <div class="text-center mb-8">
      <h1 class="text-3xl font-bold text-primary-600">Scraping Shops</h1>
      <p class="text-gray-500 mt-2 text-sm">Sign in to your account</p>
    </div>

    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-8">
      <form on:submit={handleSubmit} class="space-y-4">
        <Input
          bind:value={username}
          placeholder="Email"
          type="email"
          disabled={$authStore.loading}
        />
        <Input
          bind:value={password}
          placeholder="Password"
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
          {$authStore.loading ? 'Signing in...' : 'Sign in'}
        </Button>
      </form>
    </div>
  </div>
</div>
