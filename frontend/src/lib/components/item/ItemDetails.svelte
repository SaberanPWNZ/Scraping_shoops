<script lang="ts">
  import type { ItemDetail } from '#lib/api/items.ts';
  import { formatDateTime, formatPrice } from '#lib/format.ts';
  import DeviceTypeEditor from './DeviceTypeEditor.svelte';

  interface Props {
    item: ItemDetail;
    deviceTypes: string[];
    canEdit: boolean;
    onError: (message: string) => void;
  }

  let {
    item = $bindable(),
    deviceTypes = $bindable(),
    canEdit,
    onError
  }: Props = $props();

  let fields = $derived([
    { label: 'Артикул', value: item.article, mono: true },
    { label: 'Бренд', value: item.brand },
    { label: 'Категорія', value: item.category },
    { label: 'EAN', value: item.ean, mono: true },
    { label: 'Гарантія', value: item.warranty },
  ].filter((field) => field.value));
  let margin =
    $derived(item.rrp_price && item.wholesale_price ? item.rrp_price - item.wholesale_price : null);
</script>

{#if item.missing_from_source_at}
  <p class="mb-4 text-sm text-amber-300 bg-amber-900/20 border border-amber-800/50 rounded-md px-3 py-2" data-testid="missing-badge">
    Немає в прайсі з {formatDateTime(item.missing_from_source_at)}: товар зник із таблиці каталогу
  </p>
{/if}

<div class="grid grid-cols-2 gap-4 text-sm">
  {#each fields as field (field.label)}
    <div>
      <span class="text-slate-400">{field.label}:</span>
      <span class="font-medium ml-2 {field.mono ? 'font-mono' : ''}">{field.value}</span>
    </div>
  {/each}
  {#if item.rrp_price}
    <div>
      <span class="text-slate-400">РРЦ:</span>
      <span class="text-xl font-bold text-violet-400 ml-2">{formatPrice(item.rrp_price)}</span>
    </div>
  {/if}
  {#if item.wholesale_price}
    <div data-testid="wholesale">
      <span class="text-slate-400">Партнерська ціна:</span>
      <span class="text-xl font-bold text-slate-200 ml-2">{formatPrice(item.wholesale_price)}</span>
      {#if margin !== null && item.rrp_price}
        <span class="block text-xs text-slate-500 mt-0.5">
          Маржа дилера: {formatPrice(margin)} ({Math.round((margin / item.rrp_price) * 100)}%)
        </span>
      {/if}
    </div>
  {/if}
  <div class="col-span-2">
    <DeviceTypeEditor itemId={item.id} bind:value={item.device_type} bind:deviceTypes readonly={!canEdit} {onError} />
  </div>
</div>

{#if item.description}
  <p class="mt-4 text-sm text-slate-400">{item.description}</p>
{/if}
