<script lang="ts">
  interface Props {
    polling: boolean;
    disabled: boolean;
    onClick: () => void;
  }

  let { polling, disabled, onClick }: Props = $props();
</script>

<div class="flex items-center gap-3">
  {#if polling}
    <span class="text-xs text-violet-400 flex items-center gap-1">
      <span class="inline-block w-1.5 h-1.5 rounded-full bg-violet-400 animate-ping"></span>
      Оновлення...
    </span>
  {/if}
  <button
    onclick={onClick}
    disabled={!polling && disabled}
    class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-slate-700 hover:bg-slate-600
      {polling ? 'text-violet-300' : 'text-slate-300'} disabled:opacity-40 transition-colors"
  >
    <svg class="w-3.5 h-3.5 {polling ? 'animate-spin' : ''}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
    </svg>
    {polling ? 'Зупинити' : 'Оновити ціни'}
  </button>
</div>
