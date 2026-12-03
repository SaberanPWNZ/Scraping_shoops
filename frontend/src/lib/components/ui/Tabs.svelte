<script lang="ts">
  interface Props {
    tabs: { id: string; label: string; badge?: number }[];
    active: string;
  }

  let { tabs, active = $bindable() }: Props = $props();
</script>

<div role="tablist" class="flex gap-1 bg-white/[0.04] border border-white/[0.07] rounded-xl px-1 py-1 w-fit mb-7">
  {#each tabs as tab (tab.id)}
    <button
      role="tab"
      aria-selected={active === tab.id}
      onclick={() => (active = tab.id)}
      class="relative px-5 py-1.5 text-sm rounded-lg font-medium transition-all duration-200 {active === tab.id ? 'text-white' : 'text-slate-500 hover:text-slate-200'}"
    >
      {#if active === tab.id}
        <span class="absolute inset-0 rounded-lg" style="background: linear-gradient(135deg, rgba(124,58,237,0.4), rgba(109,40,217,0.25)); border: 1px solid rgba(124,58,237,0.35);"></span>
      {/if}
      <span class="relative">
        {tab.label}
        {#if tab.badge}
          <span class="ml-1.5 inline-flex items-center justify-center w-5 h-5 rounded-full bg-amber-500 text-[10px] font-bold text-black">{tab.badge}</span>
        {/if}
      </span>
    </button>
  {/each}
</div>
