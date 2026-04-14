<script lang="ts">
  import '../app.css';
  import { page, navigating } from '$app/stores';
  import { goto } from '$app/navigation';
  import { fly } from 'svelte/transition';
  import { onMount } from 'svelte';
  import { browser } from '$app/environment';
  import { isAuthenticated } from '$lib/stores/auth';
  import Header from '$lib/components/layout/Header.svelte';
  import Footer from '$lib/components/layout/Footer.svelte';

  $: isLoginPage = $page.url.pathname === '/login';

  onMount(() => {
    if (browser && !$isAuthenticated && !isLoginPage) {
      goto('/login');
    }
  });

  $: if (browser && !$isAuthenticated && !isLoginPage) {
    goto('/login');
  }
</script>

{#if $navigating}
  <div class="fixed top-0 left-0 right-0 z-[100] h-[2px] overflow-hidden">
    <div class="h-full bg-gradient-to-r from-violet-600 via-violet-400 to-violet-600 animate-progress-indeterminate" style="width: 60%;"></div>
  </div>
{/if}

{#if isLoginPage}
  <slot />
{:else if $isAuthenticated}
  <div class="min-h-screen flex flex-col">
    <Header />
    <main class="flex-1">
      {#key $page.url.pathname}
        <div in:fly={{ y: 20, duration: 280, opacity: 0 }}>
          <slot />
        </div>
      {/key}
    </main>
    <Footer />
  </div>
{/if}
