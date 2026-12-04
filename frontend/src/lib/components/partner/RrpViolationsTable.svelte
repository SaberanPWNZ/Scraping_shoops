<script lang="ts">
  import type { RrpViolation } from '#lib/api/partners.ts';
  import { SHORT_DATE_TIME, formatDateTime, formatPrice } from '#lib/format.ts';
  import { VIOLATIONS_PREVIEW, breachDuration, deviationClass, formatDeviation } from '#lib/partnerReport.ts';

  interface Props {
    violations: RrpViolation[];
    generatedAt: string;
  }

  let { violations, generatedAt }: Props = $props();

  let showAll = $state(false);
  let ongoing = $derived(violations.filter((v) => v.ended_at === null).length);
  let rows = $derived(showAll ? violations : violations.slice(0, VIOLATIONS_PREVIEW));
</script>

<h4 class="text-sm font-semibold text-slate-300 mb-2">
  Історія порушень РРЦ ({violations.length}{ongoing ? `, тривають: ${ongoing}` : ''})
</h4>
{#if violations.length === 0}
  <p class="text-sm text-slate-400 py-4">За період ціна не опускалася нижче РРЦ.</p>
{:else}
  <div class="overflow-x-auto">
    <table class="w-full text-sm" data-testid="report-violations">
      <thead>
        <tr class="text-left text-xs text-slate-400 border-b border-slate-700">
          <th class="py-2 pr-3 font-medium">Товар</th>
          <th class="py-2 pr-3 font-medium">Початок</th>
          <th class="py-2 pr-3 font-medium">Кінець</th>
          <th class="py-2 pr-3 font-medium text-right">Тривалість</th>
          <th class="py-2 pr-3 font-medium text-right">Мін. ціна</th>
          <th class="py-2 pr-3 font-medium text-right">РРЦ</th>
          <th class="py-2 font-medium text-right">Відхилення</th>
        </tr>
      </thead>
      <tbody>
        {#each rows as row (`${row.item_id}-${row.started_at}`)}
          <tr class="border-b border-slate-800">
            <td class="py-2 pr-3">
              <a href="/items/{row.item_id}" class="text-slate-200 hover:text-violet-400">{row.name}</a>
              {#if row.article}<span class="ml-1 text-xs text-slate-500">{row.article}</span>{/if}
            </td>
            <td class="py-2 pr-3 text-slate-400 whitespace-nowrap">{formatDateTime(row.started_at, SHORT_DATE_TIME)}</td>
            <td class="py-2 pr-3 whitespace-nowrap {row.ended_at ? 'text-slate-400' : 'text-red-400 font-medium'}">
              {row.ended_at ? formatDateTime(row.ended_at, SHORT_DATE_TIME) : 'триває'}
            </td>
            <td class="py-2 pr-3 text-right text-slate-300">{breachDuration(row.started_at, row.ended_at, generatedAt)}</td>
            <td class="py-2 pr-3 text-right text-slate-200">{formatPrice(row.min_price)}</td>
            <td class="py-2 pr-3 text-right text-slate-400">{formatPrice(row.rrp)}</td>
            <td class="py-2 text-right font-medium {deviationClass(row.max_deviation_pct)}">{formatDeviation(row.max_deviation_pct)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
  {#if violations.length > VIOLATIONS_PREVIEW}
    <button onclick={() => (showAll = !showAll)} class="mt-3 text-xs text-violet-400 hover:underline">
      {showAll ? 'Згорнути' : `Показати всі ${violations.length}`}
    </button>
  {/if}
{/if}
