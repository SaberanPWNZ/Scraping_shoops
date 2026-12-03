<script lang="ts">
  import { hasNext, hasPrev, nextSkip, prevSkip } from '#lib/paging.ts';

  interface Props {
    skip: number;
    limit: number;
    total: number;
    shown: number;
    onChange: (skip: number) => void;
  }

  let {
    skip,
    limit,
    total,
    shown,
    onChange
  }: Props = $props();

  let page = $derived({ skip, limit, total });
  const NAV_CLASS = 'px-3 py-1.5 border border-white/10 rounded-lg text-slate-300 hover:bg-white/5 disabled:opacity-30 disabled:cursor-not-allowed transition';
</script>

<div class="flex items-center justify-between mt-4 text-xs text-slate-500">
  <span>Показано {shown} з {total}</span>
  <div class="flex gap-2">
    <button onclick={() => onChange(prevSkip(page))} disabled={!hasPrev(page)} class={NAV_CLASS}>← Назад</button>
    <button onclick={() => onChange(nextSkip(page))} disabled={!hasNext(page)} class={NAV_CLASS}>Далі →</button>
  </div>
</div>
