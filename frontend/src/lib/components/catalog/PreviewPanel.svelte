<script lang="ts">
  import type { CatalogPreview } from '#lib/api/catalog.ts';
  import OutcomeSummary from './OutcomeSummary.svelte';

  interface Props {
    preview: CatalogPreview;
  }

  let { preview }: Props = $props();

  function price(value: string | null): string {
    return value === null ? '—' : Number(value).toLocaleString('uk-UA');
  }
</script>

<div class="space-y-3" data-testid="preview">
  <p class="text-sm text-slate-400">
    Заголовки в рядку {preview.header_line}. Так виглядатиме імпорт (нічого не збережено):
  </p>
  <OutcomeSummary outcome={preview.outcome} />
  <div class="overflow-x-auto border border-slate-800 rounded-md">
    <table class="min-w-full text-xs">
      <thead class="bg-slate-800/60 text-slate-400 uppercase tracking-wider">
        <tr>
          <th class="px-2 py-1.5 text-left">Рядок</th>
          <th class="px-2 py-1.5 text-left">Артикул</th>
          <th class="px-2 py-1.5 text-left">Назва</th>
          <th class="px-2 py-1.5 text-left">Категорія</th>
          <th class="px-2 py-1.5 text-left">Наявність</th>
          <th class="px-2 py-1.5 text-right">РРЦ</th>
          <th class="px-2 py-1.5 text-right">Партнерська</th>
        </tr>
      </thead>
      <tbody>
        {#each preview.rows as row (row.line)}
          <tr class="border-t border-slate-800 text-slate-300">
            <td class="px-2 py-1 text-slate-500">{row.line}</td>
            <td class="px-2 py-1 font-mono">{row.article}</td>
            <td class="px-2 py-1">{row.name}</td>
            <td class="px-2 py-1 text-slate-400">{row.category ?? '—'}</td>
            <td class="px-2 py-1 text-slate-400">{row.availability ?? '—'}</td>
            <td class="px-2 py-1 text-right font-mono">{price(row.rrp_price)}</td>
            <td class="px-2 py-1 text-right font-mono">{price(row.wholesale_price)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
</div>
