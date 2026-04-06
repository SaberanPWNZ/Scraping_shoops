<script lang="ts">
  import '../app.css';
  import { page } from '$app/stores';
  import { goto } from '$app/navigation';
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

{#if isLoginPage}
  <slot />
{:else if $isAuthenticated}
  <div class="min-h-screen flex flex-col">
    <Header />
    <main class="flex-1">
      <slot />
    </main>
    <Footer />
  </div>
{/if}
