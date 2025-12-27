<script lang="ts">
  import { authStore } from '$lib/stores/auth';
  import { goto } from '$app/navigation';
  import Input from '$lib/components/ui/Input.svelte';
  import Button from '$lib/components/ui/Button.svelte';
  import Card from '$lib/components/ui/Card.svelte';

  let email = '';
  let password = '';
  let loading = false;

  async function handleLogin() {
    loading = true;
    const success = await authStore.login(email, password);
    loading = false;

    if (success) {
      goto('/');
    }
  }
</script>

<svelte:head>
  <title>Login - Scraping Shops</title>
</svelte:head>

<div class="min-h-screen flex items-center justify-center bg-gray-50 py-12 px-4 sm:px-6 lg:px-8">
  <div class="max-w-md w-full">
    <div class="text-center mb-8">
      <h2 class="text-3xl font-bold text-gray-900">Sign in to your account</h2>
      <p class="mt-2 text-gray-600">
        Or
        <a href="/register" class="text-primary-600 hover:text-primary-700 font-medium">
          create a new account
        </a>
      </p>
    </div>

    <Card>
      <form on:submit|preventDefault={handleLogin} class="space-y-6">
        <Input
          type="email"
          label="Email address"
          bind:value={email}
          placeholder="you@example.com"
          required
        />

        <Input
          type="password"
          label="Password"
          bind:value={password}
          placeholder="••••••••"
          required
        />

        {#if $authStore.error}
          <div class="p-3 bg-red-50 border border-red-200 rounded-lg">
            <p class="text-sm text-red-600">{$authStore.error}</p>
          </div>
        {/if}

        <Button type="submit" variant="primary" fullWidth disabled={loading || !email || !password}>
          {loading ? 'Signing in...' : 'Sign in'}
        </Button>
      </form>
    </Card>
  </div>
</div>
