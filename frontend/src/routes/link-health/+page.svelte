<script lang="ts">
  import { SvelteSet } from 'svelte/reactivity';
  import { formatDateTime, SHORT_DATE_TIME } from '#lib/format.ts';
  import { onMount } from 'svelte';
  import { itemsApi } from '#lib/api/items.ts';
  import type { LinkHealth } from '#lib/api/partners.ts';
  import { linkProblems } from '#lib/stores/linkProblems.ts';
  import LinkHealthBadge from '#lib/components/LinkHealthBadge.svelte';
  import ScrapeSamples from '#lib/components/linkHealth/ScrapeSamples.svelte';
  import { isStaff } from '#lib/stores/currentUser.ts';

  let loading = $state(true);
  let filter = $state<LinkHealth | 'all'>('all');
  const queued = new SvelteSet<number>();

  const FILTERS: { value: LinkHealth | 'all'; label: string }[] = [
    { value: 'all', label: 'Усі' },
    { value: 'failing', label: 'Не оновлюються' },
    { value: 'stale', label: 'Застарілі' },
    { value: 'warning', label: 'Разовий збій' },
  ];

  onMount(async () => {
    await linkProblems.load();
    loading = false;
  });

  let visible = $derived(filter === 'all' ? $linkProblems : $linkProblems.filter(l => l.health === filter));
  let counts = $derived($linkProblems.reduce<Record<string, number>>((acc, l) => {
    acc[l.health] = (acc[l.health] ?? 0) + 1;
    return acc;
  }, {}));

  async function rescrape(itemId: number, linkId: number) {
    queued.add(linkId);
    try {
      await itemsApi.scrapeLinks(itemId);
    } catch {
      queued.delete(linkId);
    }
  }

</script>

<svelte:head>
  <title>Стан парсингу — PricePulse</title>
</svelte:head>

<div class="max-w-7xl mx-auto px-3 lg:px-5 py-8">
  <div class="flex items-center justify-between mb-7">
    <div>
      <h1 class="text-2xl font-bold text-slate-100">Стан парсингу</h1>
      <p class="text-sm text-slate-500 mt-1">Прив'язки, ціни яких не вдалося оновити або давно не оновлювались</p>
    </div>
    <button
      onclick={() => linkProblems.load()}
      class="px-3 py-1.5 text-xs font-medium text-slate-300 border border-white/10 hover:border-violet-500/40 rounded-lg transition"
    >
      Оновити список
    </button>
  </div>

  {#if $isStaff}
    <ScrapeSamples />
  {/if}

  <div class="flex flex-wrap gap-2 mb-4">
    {#each FILTERS as f (f.value)}
      <button
        onclick={() => (filter = f.value)}
        class="px-3 py-1.5 text-xs font-medium rounded-lg border transition
          {filter === f.value ? 'text-white bg-violet-600/30 border-violet-500/40' : 'text-slate-400 border-white/10 hover:text-slate-200'}"
      >
        {f.label}
        <span class="ml-1 opacity-60">{f.value === 'all' ? $linkProblems.length : counts[f.value] ?? 0}</span>
      </button>
    {/each}
  </div>

  <div class="bg-white/[0.03] border border-white/[0.07] rounded-xl overflow-hidden">
    <div class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead class="bg-white/[0.04] border-b border-white/[0.06]">
          <tr class="text-left text-[11px] font-bold uppercase tracking-wider text-slate-500">
            <th class="px-4 py-3">Стан</th>
            <th class="px-4 py-3">Товар</th>
            <th class="px-4 py-3">Партнер</th>
            <th class="px-4 py-3">Помилка</th>
            <th class="px-4 py-3">Останній успіх</th>
            <th class="px-4 py-3">Остання спроба</th>
            <th class="px-4 py-3"></th>
          </tr>
        </thead>
        <tbody class="divide-y divide-white/[0.04]">
          {#if loading}
            <tr><td colspan="7" class="px-4 py-12 text-center text-slate-500">Завантаження…</td></tr>
          {:else if visible.length === 0}
            <tr><td colspan="7" class="px-4 py-12 text-center text-slate-500">Проблемних прив'язок немає 🎉</td></tr>
          {:else}
            {#each visible as l (l.link_id)}
              <tr class="hover:bg-white/[0.02]">
                <td class="px-4 py-3">
                  <LinkHealthBadge
                    health={l.health}
                    lastError={l.last_error}
                    lastSuccessAt={l.last_success_at}
                    lastAttemptAt={l.last_attempt_at}
                    consecutiveFailures={l.consecutive_failures}
                  />
                </td>
                <td class="px-4 py-3">
                  <a href="/items/{l.item_id}" class="text-violet-400 hover:underline font-medium">{l.item_name}</a>
                </td>
                <td class="px-4 py-3">
                  <a href="/partners/{l.partner_slug}" class="text-slate-300 hover:text-violet-400">{l.partner_name}</a>
                </td>
                <td class="px-4 py-3 text-slate-400 max-w-[320px]">
                  <span class="line-clamp-2" title={l.last_error ?? ''}>{l.last_error || '—'}</span>
                </td>
                <td class="px-4 py-3 text-slate-400 whitespace-nowrap">{formatDateTime(l.last_success_at, SHORT_DATE_TIME)}</td>
                <td class="px-4 py-3 text-slate-400 whitespace-nowrap">{formatDateTime(l.last_attempt_at, SHORT_DATE_TIME)}</td>
                <td class="px-4 py-3 text-right whitespace-nowrap">
                  <a href={l.partner_url} target="_blank" rel="noopener noreferrer" class="text-xs text-slate-500 hover:text-violet-400 mr-3">Сторінка →</a>
                  <button
                    onclick={() => rescrape(l.item_id, l.link_id)}
                    disabled={queued.has(l.link_id)}
                    class="text-xs font-medium text-violet-400 hover:text-violet-300 disabled:text-slate-600 disabled:cursor-default"
                  >
                    {queued.has(l.link_id) ? 'У черзі' : 'Перевірити знову'}
                  </button>
                </td>
              </tr>
            {/each}
          {/if}
        </tbody>
      </table>
    </div>
  </div>
</div>
