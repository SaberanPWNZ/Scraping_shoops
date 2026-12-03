<script lang="ts">
  import type { PartnerItem } from '#lib/api/partners.ts';
  import LinkHealthBadge from '#lib/components/LinkHealthBadge.svelte';
  import { priceVsRrpClass } from '#lib/format.ts';

  interface Props {
    items: PartnerItem[];
    polling?: boolean;
  }

  let { items, polling = false }: Props = $props();

  function priceIcon(price: number | null, rrp: number | null): string {
    if (price === null || rrp === null) return '';
    if (price < rrp) return '🛑';
    if (price > rrp) return '⚠️';
    return '✅';
  }
</script>

<div class="overflow-x-auto">
  <table class="w-full text-sm">
    <thead>
      <tr class="border-b border-slate-700 text-left text-slate-400">
        <th class="pb-3 font-medium">Артикул</th>
        <th class="pb-3 font-medium">Товар</th>
        <th class="pb-3 font-medium text-right">Ціна партнера</th>
        <th class="pb-3 font-medium text-right">РРЦ</th>
        <th class="pb-3 font-medium">Наявність</th>
        <th class="pb-3 font-medium">Парсинг</th>
        <th class="pb-3 font-medium"></th>
      </tr>
    </thead>
    <tbody>
      {#each items as item (item.id)}
        <tr class="border-b border-slate-800 last:border-0 {polling ? 'animate-pulse' : ''}">
          <td class="py-3">
            <a href={item.partner_url} target="_blank" rel="noopener noreferrer" class="font-mono text-sm text-violet-400 hover:underline">
              {item.article || '—'}
            </a>
          </td>
          <td class="py-3">
            {#if item.item_id}
              <a href="/items/{item.item_id}" class="text-violet-400 hover:underline font-medium">
                {item.item_name}
              </a>
            {:else}
              <span class="text-slate-500">Не прив'язано</span>
            {/if}
          </td>
          <td class="py-3 text-right font-medium {priceVsRrpClass(item.price, item.item_rrp_price)}">
            {item.price !== null ? `${item.price.toLocaleString('uk-UA')} ₴` : '—'}
            {priceIcon(item.price, item.item_rrp_price)}
          </td>
          <td class="py-3 text-right text-slate-400">
            {item.item_rrp_price !== null ? `${item.item_rrp_price.toLocaleString('uk-UA')} ₴` : '—'}
          </td>
          <td class="py-3">
            {#if item.availability}
              <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium
                {item.availability === 'in_stock' ? 'bg-emerald-900/60 text-emerald-300' : 'bg-slate-700 text-slate-400'}">
                {item.availability === 'in_stock' ? 'Є в наявності' : 'Немає'}
              </span>
            {/if}
          </td>
          <td class="py-3">
            <LinkHealthBadge
              health={item.health}
              lastError={item.last_error}
              lastSuccessAt={item.last_success_at}
              lastAttemptAt={item.last_attempt_at}
              consecutiveFailures={item.consecutive_failures}
            />
          </td>
          <td class="py-3 text-right">
            {#if item.item_id}
              <a href="/items/{item.item_id}" class="text-xs text-slate-400 hover:text-violet-400">Відкрити →</a>
            {/if}
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
