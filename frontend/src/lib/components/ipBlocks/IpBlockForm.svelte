<script lang="ts">
    import type { BlockedIPCreate } from '#lib/api/ipBlocks.ts';
  import { BLOCK_DURATIONS, expiresAt, type BlockDuration } from '#lib/ipBlocks.ts';

  interface Props {
    submitting: boolean;
    onSubmit: (block: BlockedIPCreate) => Promise<boolean>;
  }

  let { submitting, onSubmit }: Props = $props();

  let ip = $state('');
  let reason = $state('');
  let duration = $state<BlockDuration>('permanent');

  async function submit() {
    if (!ip.trim()) return;
    const saved = await onSubmit({ ip_address: ip.trim(), reason: reason.trim() || undefined, expires_at: expiresAt(duration) });
    if (saved) {
      ip = '';
      reason = '';
      duration = 'permanent';
    }
  }

  const FIELD = 'bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-violet-500/50';
</script>

<form onsubmit={(e) => { e.preventDefault(); submit(); }} class="bg-white/[0.04] border border-white/[0.07] rounded-xl p-4 mb-6 grid grid-cols-1 md:grid-cols-4 gap-3">
  <input bind:value={ip} type="text" placeholder="IP-адреса (напр. 93.72.10.5)" aria-label="IP-адреса" class={FIELD} />
  <input bind:value={reason} type="text" placeholder="Причина (необов'язково)" aria-label="Причина" class={FIELD} />
  <select bind:value={duration} aria-label="Строк" class={FIELD}>
    {#each BLOCK_DURATIONS as option (option.value)}
      <option value={option.value}>{option.label}</option>
    {/each}
  </select>
  <button type="submit" disabled={submitting || !ip.trim()} class="px-4 py-2 text-sm font-bold text-white bg-violet-600 hover:bg-violet-500 disabled:opacity-40 disabled:cursor-not-allowed rounded-lg transition">
    {submitting ? 'Блокування…' : 'Заблокувати'}
  </button>
</form>
