<script lang="ts">
    import type { AuditFilterForm } from '#lib/audit.ts';

  interface Props {
    form: AuditFilterForm;
    onApply: () => void;
    onReset: () => void;
  }

  let { form = $bindable(), onApply, onReset }: Props = $props();

  const FIELD = 'bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/50';
</script>

<form
  onsubmit={(e) => { e.preventDefault(); onApply(); }}
  class="bg-white/[0.04] border border-white/[0.07] rounded-xl p-4 mb-6 grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-3"
>
  <input bind:value={form.userId} type="number" placeholder="User ID" aria-label="User ID" class={FIELD} />
  <input bind:value={form.action} type="text" placeholder="Дія (item.create)" aria-label="Дія" class={FIELD} />
  <input bind:value={form.resource} type="text" placeholder="Ресурс (items)" aria-label="Ресурс" class={FIELD} />
  <input bind:value={form.query} type="text" placeholder="Пошук (path/email)" aria-label="Пошук" class={FIELD} />
  <input bind:value={form.from} type="datetime-local" aria-label="Від" class={FIELD} />
  <input bind:value={form.to} type="datetime-local" aria-label="До" class={FIELD} />
  <div class="md:col-span-3 lg:col-span-6 flex gap-2 justify-end">
    <button type="button" onclick={onReset} class="px-4 py-1.5 text-xs font-medium text-slate-400 hover:text-white border border-white/10 hover:border-white/20 rounded-lg transition">Скинути</button>
    <button type="submit" class="px-4 py-1.5 text-xs font-bold text-white bg-violet-600 hover:bg-violet-500 rounded-lg transition">Застосувати</button>
  </div>
</form>
