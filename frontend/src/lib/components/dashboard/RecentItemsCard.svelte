<script lang="ts">
  import { itemsStore } from '#lib/stores/items.ts';
  import Card from '#lib/components/ui/Card.svelte';
  import Skeleton from '#lib/components/ui/Skeleton.svelte';
</script>

<Card title="Останні товари">
  {#if $itemsStore.loading}
    <div class="space-y-3">
      {#each Array(5) as _, i (i)}
        <Skeleton height="h-10" />
      {/each}
    </div>
  {:else if $itemsStore.items.length === 0}
    <p class="text-slate-500 text-sm py-4 text-center">Товарів не знайдено</p>
  {:else}
    <div class="space-y-1">
      {#each $itemsStore.items.slice(0, 5) as item (item.id)}
        <a href="/items/{item.id}" class="flex justify-between items-center py-2.5 px-2 -mx-2 rounded-lg hover:bg-white/5 transition-colors group">
          <div>
            <h3 class="font-medium text-sm text-slate-200 group-hover:text-white transition-colors">{item.name}</h3>
            <p class="text-xs text-slate-500 mt-0.5">{item.article || '—'}</p>
          </div>
          {#if item.rrp_price}
            <p class="font-semibold text-sm text-violet-300">{item.rrp_price} ₴</p>
          {/if}
        </a>
      {/each}
    </div>
    <div class="mt-4 pt-4 border-t border-white/5">
      <a href="/items" class="text-violet-400 hover:text-violet-300 font-medium text-sm transition-colors">Всі товари →</a>
    </div>
  {/if}
</Card>
