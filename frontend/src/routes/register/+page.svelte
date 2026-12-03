<script lang="ts">
  import { authStore } from '#lib/stores/auth.ts';
  import { fly } from 'svelte/transition';
  import Input from '#lib/components/ui/Input.svelte';
  import Button from '#lib/components/ui/Button.svelte';

  let email = $state('');
  let password = $state('');
  let confirmPassword = $state('');
  let firstName = $state('');
  let lastName = $state('');
  let phone = $state('');

  let submitted = $state(false);
  let serverError = $state('');

  let validEmail = $derived(/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email));
  let passwordStrong = $derived(password.length >= 8 && /[A-Za-z]/.test(password) && /[0-9]/.test(password));
  let passwordMatch = $derived(password === confirmPassword && confirmPassword.length > 0);
  let canSubmit = $derived(validEmail && passwordStrong && passwordMatch && !$authStore.loading);

  async function handleSubmit(e: SubmitEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    serverError = '';
    const result = await authStore.register({
      email,
      password,
      first_name: firstName.trim() || undefined,
      last_name: lastName.trim() || undefined,
      user_phone: phone.trim() || undefined,
    });
    if (result.ok) {
      submitted = true;
    } else {
      serverError = result.error ?? 'Помилка реєстрації';
    }
  }
</script>

<svelte:head>
  <title>Реєстрація - PricePulse</title>
</svelte:head>

<div class="min-h-screen flex items-center justify-center px-4 py-10 relative overflow-hidden" style="background: #0a0a0f;">
  <div class="absolute inset-0 pointer-events-none" aria-hidden="true">
    <div class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] rounded-full opacity-[0.06]" style="background: radial-gradient(circle, #7c3aed 0%, transparent 65%);"></div>
    <div class="absolute bottom-0 right-0 w-[400px] h-[400px] rounded-full opacity-[0.04]" style="background: radial-gradient(circle, #a78bfa 0%, transparent 65%);"></div>
  </div>

  <div class="w-full max-w-sm relative z-10" in:fly={{ y: 30, duration: 500, opacity: 0 }}>
    <div class="text-center mb-8">
      <a href="/" aria-label="На головну" class="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-gradient-to-br from-violet-500 to-violet-700 shadow-glow mb-5">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <path d="M2 12h3.5l2-5.5 3.5 11 2.5-8.5 2 5.5 1.5-2.5H22" />
        </svg>
      </a>
      <h1 class="text-4xl font-black tracking-tight text-white">Price<span class="text-violet-400">Pulse</span></h1>
      <p class="text-slate-500 mt-2 text-sm">Створіть акаунт</p>
    </div>

    {#if submitted}
      <div in:fly={{ y: 20, duration: 400 }} class="glass-card rounded-2xl p-8 text-center">
        <div class="w-14 h-14 rounded-full bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center mx-auto mb-5">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#34d399" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="20 6 9 17 4 12" />
          </svg>
        </div>
        <h2 class="text-xl font-bold text-white mb-2">Реєстрація успішна</h2>
        <p class="text-slate-400 text-sm leading-relaxed mb-6">Ваш запит надіслано. Після підтвердження адміністратором ви зможете увійти.</p>
        <a href="/login" class="block w-full py-2.5 rounded-xl text-sm font-semibold text-center bg-violet-600 hover:bg-violet-500 text-white transition-colors">
          Перейти до входу
        </a>
      </div>
    {:else}
      <div class="glass-card rounded-2xl p-8">
        <form onsubmit={handleSubmit} class="space-y-4">
          <Input bind:value={email} placeholder="Електронна пошта *" type="email" disabled={$authStore.loading} />

          <div class="grid grid-cols-2 gap-3">
            <Input bind:value={firstName} placeholder="Ім'я" disabled={$authStore.loading} />
            <Input bind:value={lastName} placeholder="Прізвище" disabled={$authStore.loading} />
          </div>

          <Input bind:value={phone} placeholder="Телефон" disabled={$authStore.loading} />

          <Input bind:value={password} placeholder="Пароль * (мін. 8 симв.)" type="password" disabled={$authStore.loading} />
          <Input bind:value={confirmPassword} placeholder="Повторіть пароль *" type="password" disabled={$authStore.loading} />

          {#if password && !passwordStrong}
            <p class="text-xs text-amber-400">Пароль має містити щонайменше 8 символів, букву та цифру</p>
          {:else if confirmPassword && !passwordMatch}
            <p class="text-xs text-red-400">Паролі не збігаються</p>
          {/if}

          {#if serverError}
            <p class="text-sm text-red-400 text-center">{serverError}</p>
          {/if}

          <div class="pt-1">
            <Button type="submit" disabled={!canSubmit} fullWidth size="lg">
              {$authStore.loading ? 'Реєстрація...' : 'Зареєструватись'}
            </Button>
          </div>
        </form>
      </div>

      <p class="text-center text-sm text-slate-500 mt-6">
        Вже маєте акаунт?
        <a href="/login" class="text-violet-400 hover:text-violet-300 font-medium transition-colors">Увійти</a>
      </p>
    {/if}
  </div>
</div>
