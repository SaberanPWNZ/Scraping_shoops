<script lang="ts">
  import type { Snippet } from 'svelte';

  interface Props {
    checked: boolean;
    onchange: (checked: boolean) => void;
    disabled?: boolean;
    children: Snippet;
    hint?: string;
  }

  let { checked, onchange, disabled = false, children, hint = '' }: Props = $props();
</script>

<button
  type="button"
  role="switch"
  aria-checked={checked}
  {disabled}
  onclick={() => onchange(!checked)}
  class="w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg text-left text-sm font-medium text-slate-300 hover:text-white hover:bg-white/5 transition-colors disabled:opacity-40 disabled:pointer-events-none"
>
  <span class="flex flex-col gap-0.5">
    <span class="flex items-center gap-2">{@render children()}</span>
    {#if hint}<span class="text-xs font-normal text-slate-500">{hint}</span>{/if}
  </span>
  <span class="relative shrink-0 w-9 h-5 rounded-full transition-colors {checked ? 'bg-violet-600' : 'bg-slate-700'}">
    <span class="absolute top-0.5 left-0.5 w-4 h-4 rounded-full bg-white transition-transform {checked ? 'translate-x-4' : ''}"></span>
  </span>
</button>
