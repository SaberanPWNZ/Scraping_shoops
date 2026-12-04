<script lang="ts">
  import { goto } from '$app/navigation';
  import { authStore } from '#lib/stores/auth.ts';
  import { fly } from 'svelte/transition';
  import Input from '#lib/components/ui/Input.svelte';
  import Button from '#lib/components/ui/Button.svelte';
  import WelcomeSack from '#lib/components/festive/WelcomeSack.svelte';
  import LoginNight from '#lib/components/festive/LoginNight.svelte';
  import SantaHat from '#lib/components/festive/SantaHat.svelte';
  import { festiveOn } from '#lib/stores/festive.ts';

  let username = $state('');
  let password = $state('');
  let shaking = $state(false);
  let welcome = $state(false);

  let validEmail = $derived(/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(username));
  let canSubmit = $derived(validEmail && password.length >= 1 && !$authStore.loading);

  async function handleSubmit(e: SubmitEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    const ok = await authStore.login(username, password);
    if (ok && $festiveOn && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      welcome = true;
    } else if (ok) {
      goto('/');
    } else {
      shaking = true;
      setTimeout(() => { shaking = false; }, 500);
    }
  }
</script>

<svelte:head>
  <title>Вхід - PricePulse</title>
</svelte:head>

<div class="min-h-screen flex items-center justify-center px-4 relative overflow-hidden" style="background: #0a0a0f;">
  {#if $festiveOn}
    <LoginNight />
  {:else}
    <div class="absolute inset-0 pointer-events-none" aria-hidden="true">
      <div class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] rounded-full opacity-[0.06]" style="background: radial-gradient(circle, #7c3aed 0%, transparent 65%);"></div>
      <div class="absolute bottom-0 right-0 w-[400px] h-[400px] rounded-full opacity-[0.04]" style="background: radial-gradient(circle, #a78bfa 0%, transparent 65%);"></div>
    </div>
  {/if}

  <div class="w-full max-w-sm relative z-10" in:fly={{ y: 30, duration: 500, opacity: 0 }}>
    <div class="text-center mb-10">
      <div class="relative inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-linear-to-br from-violet-500 to-violet-700 shadow-glow mb-5">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M2 12h3.5l2-5.5 3.5 11 2.5-8.5 2 5.5 1.5-2.5H22" />
        </svg>
        {#if $festiveOn}<SantaHat />{/if}
      </div>
      <h1 class="text-4xl font-black tracking-tight text-white">Price<span class="text-violet-400">Pulse</span></h1>
      <p class="text-slate-500 mt-2 text-sm">Введіть дані для входу</p>
    </div>

    <div class="glass-card rounded-2xl p-8 {shaking ? 'animate-shake' : ''}" class:festive-card={$festiveOn}>
      <form onsubmit={handleSubmit} class="space-y-4">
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

        {#if $authStore.error === 'pending_approval'}
          <p class="text-sm text-amber-400 text-center">Ваш акаунт очікує підтвердження адміністратора</p>
        {:else if $authStore.error}
          <p class="text-sm text-red-400 text-center">{$authStore.error}</p>
        {:else if username && !validEmail}
          <p class="text-sm text-slate-500 text-center">Введіть коректну електронну пошту</p>
        {/if}

        <div class="pt-1">
          <Button
            type="submit"
            disabled={!canSubmit}
            fullWidth
            size="lg"
          >
            {$authStore.loading ? 'Вхід...' : 'Увійти'}
          </Button>
        </div>
      </form>
    </div>

    <p class="text-center text-sm text-slate-500 mt-6">
      Немає акаунту?
      <a href="/register" class="text-violet-400 hover:text-violet-300 font-medium transition-colors">Зареєструватись</a>
    </p>
  </div>
</div>

{#if welcome}
  <WelcomeSack ondone={() => goto('/')} />
{/if}

<style>
  .festive-card {
    background: rgb(8 10 28 / 0.62);
  }
</style>
