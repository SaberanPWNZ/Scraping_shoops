<script lang="ts">
  import '../app.css';
  import { page, navigating } from '$app/state';
  import { goto } from '$app/navigation';
  import { browser } from '$app/env';
  import { isAuthenticated } from '#lib/stores/auth.ts';
  import Header from '#lib/components/layout/Header.svelte';
  import Footer from '#lib/components/layout/Footer.svelte';
  import FestiveScene from '#lib/components/festive/FestiveScene.svelte';
  import { festiveOn } from '#lib/stores/festive.ts';
  import type { Snippet } from 'svelte';

  interface Props {
    children?: Snippet;
  }

  let { children }: Props = $props();

  let isPublicPage = $derived(page.url.pathname === '/login' || page.url.pathname === '/register');

  $effect(() => {
    if (browser && !$isAuthenticated && !isPublicPage) goto('/login');
  });
</script>

{#if navigating.to}
  <div class="fixed top-0 left-0 right-0 z-100 h-[2px] overflow-hidden">
    <div class="h-full bg-linear-to-r from-violet-600 via-violet-400 to-violet-600 animate-progress-indeterminate" style="width: 60%;"></div>
  </div>
{/if}

{#if $festiveOn}
  <FestiveScene />
{/if}

{#if isPublicPage}
  {@render children?.()}
{:else if $isAuthenticated}
  <div class="min-h-screen flex flex-col">
    <Header />
    <main class="flex-1 min-h-[80vh]">
      {@render children?.()}
    </main>
    <Footer />
  </div>
{/if}
