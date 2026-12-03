<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { partnersApi, type ScrapeSample } from '#lib/api/partners.ts';
  import { downloadBlob } from '#lib/download.ts';
  import { formatSize, timeAgo } from '#lib/format.ts';

  let samples = $state<ScrapeSample[]>([]);
  let error = $state('');

  onMount(async () => {
    try {
      samples = (await partnersApi.scrapeSamples()).data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити приклади сторінок');
    }
  });

  async function download(sample: ScrapeSample) {
    error = '';
    try {
      const res = await partnersApi.downloadScrapeSample(sample.id);
      downloadBlob(res.data, `${sample.partner_slug}-${sample.id}.html`);
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити сторінку');
    }
  }
</script>

{#if samples.length || error}
  <div class="mb-6 bg-white/[0.03] border border-amber-500/20 rounded-xl p-4" data-testid="scrape-samples">
    <h2 class="text-sm font-semibold text-slate-200">Сторінки, які не вдалося розібрати</h2>
    <p class="text-xs text-slate-500 mt-1">Останні приклади по кожному магазину. Відкрийте файл, щоб побачити, як змінилась верстка.</p>
    {#if error}
      <p class="mt-2 text-sm text-red-400">{error}</p>
    {/if}
    <ul class="mt-3 divide-y divide-white/[0.05]">
      {#each samples as sample (sample.id)}
        <li class="py-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
          <a href="/partners/{sample.partner_slug}" class="font-medium text-slate-200 hover:text-violet-400">{sample.partner_name}</a>
          <span class="text-slate-400 flex-1 min-w-0 truncate" title={sample.url}>{sample.reason}</span>
          <span class="text-xs text-slate-500 whitespace-nowrap">{timeAgo(sample.created_at)} · {formatSize(sample.page_size)}</span>
          <a href={sample.url} target="_blank" rel="noopener noreferrer" class="text-xs text-slate-500 hover:text-violet-400">Сторінка →</a>
          <button onclick={() => download(sample)} class="text-xs font-medium text-violet-400 hover:text-violet-300">Завантажити HTML</button>
        </li>
      {/each}
    </ul>
  </div>
{/if}
