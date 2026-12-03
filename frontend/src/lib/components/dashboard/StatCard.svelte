<script lang="ts">
  import Skeleton from '#lib/components/ui/Skeleton.svelte';

  interface Props {
    href: string;
    label: string;
    value: number;
    loading?: boolean;
    valueClass?: string;
  }

  let {
    href,
    label,
    value,
    loading = false,
    valueClass = 'text-white'
  }: Props = $props();
</script>

<a {href} class="group block col-span-1">
  <div class="glass-card rounded-xl p-5 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-glow cursor-pointer h-full">
    <p class="text-xs font-semibold tracking-[0.13em] uppercase text-slate-500 mb-3">{label}</p>
    <div class="h-10 flex items-center">
      {#if loading}
        <Skeleton height="h-10" width="w-20" />
      {:else}
        <div class="text-4xl font-black tabular-nums {valueClass}">{value}</div>
      {/if}
    </div>
    <p class="text-xs text-violet-400 mt-3 font-medium group-hover:text-violet-300 transition-colors">Переглянути →</p>
  </div>
</a>
