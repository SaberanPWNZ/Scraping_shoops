<script lang="ts">
  import type { ItemDetail } from '$lib/api/items';
  import { formatPrice } from '$lib/format';
  import DeviceTypeEditor from './DeviceTypeEditor.svelte';

  export let item: ItemDetail;
  export let deviceTypes: string[];
  export let canEdit: boolean;
  export let onError: (message: string) => void;

  $: fields = [
    { label: 'Артикул', value: item.article, mono: true },
    { label: 'Бренд', value: item.brand },
    { label: 'Категорія', value: item.category },
    { label: 'EAN', value: item.ean, mono: true },
    { label: 'Гарантія', value: item.warranty },
  ].filter((field) => field.value);
</script>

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
  <div class="col-span-2">
    <DeviceTypeEditor itemId={item.id} bind:value={item.device_type} bind:deviceTypes readonly={!canEdit} {onError} />
  </div>
</div>

{#if item.description}
  <p class="mt-4 text-sm text-slate-400">{item.description}</p>
{/if}
