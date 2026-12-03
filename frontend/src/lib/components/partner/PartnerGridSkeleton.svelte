<script lang="ts">
  import Skeleton from '#lib/components/ui/Skeleton.svelte';

  interface Props {
    count?: number;
  }

  let { count = 6 }: Props = $props();
</script>

<div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
  {#each Array(count) as _, i (i)}
    <div class="glass-card rounded-xl p-6">
      <div class="flex items-center gap-3 mb-4">
        <Skeleton height="h-9" width="w-9" rounded="rounded-lg" />
        <Skeleton height="h-5" width="w-32" />
      </div>
      <Skeleton height="h-3" width="w-24" />
    </div>
  {/each}
</div>
