<script lang="ts">
  import { authStore, isAuthenticated } from '#lib/stores/auth.ts';
  import { currentUser, isAdmin, isStaff } from '#lib/stores/currentUser.ts';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { onMount } from 'svelte';
  import { linkProblems, failingLinkCount } from '#lib/stores/linkProblems.ts';
  import { festiveHidden, festiveOn, festiveSeason } from '#lib/stores/festive.ts';
  import Garland from '#lib/components/festive/Garland.svelte';
  import SantaHat from '#lib/components/festive/SantaHat.svelte';

  const LINK_PROBLEMS_REFRESH_MS = 5 * 60 * 1000;

  let scrolled = $state(false);
  let mobileOpen = $state(false);

  onMount(() => {
    const handleScroll = () => { scrolled = window.scrollY > 20; };
    window.addEventListener('scroll', handleScroll, { passive: true });
    if ($isAuthenticated) {
      currentUser.load();
      linkProblems.load();
    }
    const problemsTimer = setInterval(() => {
      if ($isAuthenticated) linkProblems.load();
    }, LINK_PROBLEMS_REFRESH_MS);
    return () => {
      window.removeEventListener('scroll', handleScroll);
      clearInterval(problemsTimer);
    };
  });

  let currentPath = $derived(page.url.pathname);

  $effect(() => {
    void currentPath;
    mobileOpen = false;
  });

  function handleLogout() {
    authStore.logout();
    currentUser.clear();
    linkProblems.clear();
    goto('/login');
  }

  function isActive(path: string, current: string) {
    return current === path || current.startsWith(path + '/');
  }

  const baseNavLinks = [
    { href: '/items', label: 'Товари' },
    { href: '/partners', label: 'Партнери' },
    { href: '/dumping', label: 'Демпінг' },
    { href: '/tasks', label: 'Завдання' },
    { href: '/settings', label: 'Налаштування' },
  ];

  let staffNavLinks = $derived($isStaff
    ? [...baseNavLinks.slice(0, 2), { href: '/catalog', label: 'Каталог' }, ...baseNavLinks.slice(2)]
    : baseNavLinks);

  let navLinks = $derived($isAdmin
    ? [...staffNavLinks, { href: '/users', label: 'Користувачі' }, { href: '/admin/audit-logs', label: 'Журнал дій' }, { href: '/admin/ip-blocks', label: 'Заблоковані IP' }]
    : staffNavLinks);
</script>

<header
    class="sticky top-0 z-50 transition-all duration-300"
    style="backdrop-filter: blur(24px); -webkit-backdrop-filter: blur(24px); background: {scrolled ? 'rgba(10,10,15,0.92)' : 'rgba(10,10,15,0.6)'}; border-bottom: 1px solid {scrolled ? 'rgba(124,58,237,0.25)' : 'rgba(255,255,255,0.05)'};  box-shadow: {scrolled ? '0 1px 0 rgba(124,58,237,0.15), 0 8px 32px rgba(0,0,0,0.5)' : 'none'};"
>
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex justify-between items-center h-[60px]">

            <a href="/" class="flex items-center gap-3 group">
                <div class="relative flex items-center justify-center w-9 h-9 rounded-xl bg-linear-to-br from-violet-500 to-violet-800 transition-all duration-300 group-hover:scale-105" style="box-shadow: 0 0 16px rgba(124,58,237,0.5);">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M2 12h3.5l2-5.5 3.5 11 2.5-8.5 2 5.5 1.5-2.5H22" />
                    </svg>
                    {#if $festiveOn}<SantaHat />{/if}
                </div>
                <div class="flex flex-col leading-none">
                    <span class="text-[15px] font-black tracking-tight text-white">Price<span style="background: linear-gradient(90deg,#a78bfa,#7c3aed); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">Pulse</span></span>
                    <span class="text-[9px] font-semibold tracking-[0.18em] text-slate-600 uppercase mt-0.5">Моніторинг цін</span>
                </div>
            </a>

            <nav class="hidden md:flex items-center">
                <div class="flex items-center gap-0.5 bg-white/4 border border-white/[0.07] rounded-xl px-1 py-1 mr-3">
                    {#each navLinks as link (link.href)}
                        <a
                            href={link.href}
                            class="relative px-3 py-1.5 text-sm whitespace-nowrap rounded-lg transition-all duration-200 font-medium {isActive(link.href, currentPath) ? 'text-white' : 'text-slate-500 hover:text-slate-200'}"
                        >
                            {#if isActive(link.href, currentPath)}
                                <span class="absolute inset-0 rounded-lg" style="background: linear-gradient(135deg, rgba(124,58,237,0.4), rgba(109,40,217,0.25)); border: 1px solid rgba(124,58,237,0.35);"></span>
                            {/if}
                            <span class="relative">{link.label}</span>
                        </a>
                    {/each}
                </div>

                {#if $failingLinkCount > 0}
                    <a
                        href="/link-health"
                        title="Прив'язки, що не оновлюються"
                        class="flex items-center gap-1.5 px-2.5 py-1.5 mr-2 text-xs font-bold text-red-300 bg-red-500/10 border border-red-500/30 hover:bg-red-500/20 rounded-lg transition-colors"
                    >
                        <span class="w-1.5 h-1.5 rounded-full bg-red-500 animate-pulse"></span>
                        {$failingLinkCount}
                    </a>
                {/if}

                {#if festiveSeason}
                    <button
                        onclick={() => festiveHidden.update((hidden) => !hidden)}
                        title={$festiveOn ? 'Вимкнути новорічну тему' : 'Увімкнути новорічну тему'}
                        aria-label={$festiveOn ? 'Вимкнути новорічну тему' : 'Увімкнути новорічну тему'}
                        aria-pressed={$festiveOn}
                        class="flex items-center justify-center w-8 h-8 mr-2 rounded-lg text-base transition-all duration-200 hover:bg-white/10 {$festiveOn ? '' : 'grayscale opacity-50'}"
                    >🎄</button>
                {/if}

                <button
                    onclick={handleLogout}
                    class="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-500 hover:text-red-400 border border-transparent hover:border-red-500/20 hover:bg-red-500/8 rounded-lg transition-all duration-200"
                >
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>
                        <polyline points="16,17 21,12 16,7"/>
                        <line x1="21" y1="12" x2="9" y2="12"/>
                    </svg>
                    Вийти
                </button>
            </nav>

            <button
                onclick={() => mobileOpen = !mobileOpen}
                class="md:hidden flex items-center justify-center w-9 h-9 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition-colors"
                aria-label="Меню"
            >
                {#if mobileOpen}
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
                        <line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" />
                    </svg>
                {:else}
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
                        <line x1="3" y1="6" x2="21" y2="6" /><line x1="3" y1="12" x2="21" y2="12" /><line x1="3" y1="18" x2="21" y2="18" />
                    </svg>
                {/if}
            </button>
        </div>
    </div>

    {#if mobileOpen}
        <div class="md:hidden border-t border-white/[0.07] px-4 pb-4 pt-2 space-y-1" style="background: rgba(10,10,15,0.95);">
            {#each navLinks as link (link.href)}
                <a
                    href={link.href}
                    class="block px-3 py-2.5 rounded-lg text-sm font-medium transition-colors
                        {isActive(link.href, currentPath) ? 'text-white bg-violet-600/20 border border-violet-500/30' : 'text-slate-400 hover:text-white hover:bg-white/5'}"
                >{link.label}</a>
            {/each}
            {#if $failingLinkCount > 0}
                <a
                    href="/link-health"
                    class="flex items-center gap-2 px-3 py-2.5 rounded-lg text-sm font-medium text-red-300 bg-red-500/10 border border-red-500/30"
                >
                    <span class="w-1.5 h-1.5 rounded-full bg-red-500"></span>
                    Не оновлюються: {$failingLinkCount}
                </a>
            {/if}
            {#if festiveSeason}
                <button
                    role="switch"
                    aria-checked={$festiveOn}
                    onclick={() => festiveHidden.update((hidden) => !hidden)}
                    class="w-full flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg text-sm font-medium text-slate-400 hover:text-white hover:bg-white/5 transition-colors"
                >
                    <span class="flex items-center gap-2"><span class={$festiveOn ? '' : 'grayscale opacity-50'}>🎄</span>Новорічна тема</span>
                    <span class="relative w-9 h-5 rounded-full transition-colors {$festiveOn ? 'bg-violet-600' : 'bg-slate-700'}">
                        <span class="absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white transition-transform {$festiveOn ? 'translate-x-4' : ''}"></span>
                    </span>
                </button>
            {/if}
            <button
                onclick={handleLogout}
                class="w-full text-left flex items-center gap-2 px-3 py-2.5 rounded-lg text-sm font-medium text-slate-500 hover:text-red-400 hover:bg-red-500/10 transition-colors"
            >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>
                    <polyline points="16,17 21,12 16,7"/>
                    <line x1="21" y1="12" x2="9" y2="12"/>
                </svg>
                Вийти
            </button>
        </div>
    {/if}
    {#if $festiveOn}<Garland />{/if}
</header>
