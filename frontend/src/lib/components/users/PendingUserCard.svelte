<script lang="ts">
  import type { UserProfile } from '#lib/api/users.ts';
  import { formatDateTime, DATE_ONLY } from '#lib/format.ts';
  import { displayName, initial } from '#lib/users.ts';

  interface Props {
    u: UserProfile;
    busy?: boolean;
    onApprove: () => void;
    onReject: () => void;
  }

  let {
    u,
    busy = false,
    onApprove,
    onReject
  }: Props = $props();
</script>

<div class="bg-slate-900/60 border border-slate-700/50 rounded-xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
  <div class="flex-1 min-w-0">
    <div class="flex items-center gap-3 mb-1.5 flex-wrap">
      <div class="w-9 h-9 rounded-full bg-gradient-to-br from-slate-700 to-slate-800 border border-slate-600 flex items-center justify-center text-sm font-bold text-slate-300 shrink-0">
        {initial(u)}
      </div>
      <div>
        <p class="font-semibold text-slate-100">{displayName(u)}</p>
        <p class="text-sm text-slate-500">{u.email}</p>
      </div>
    </div>
    <div class="flex items-center gap-4 flex-wrap text-xs text-slate-500 ml-12">
      {#if u.user_phone}<span>{u.user_phone}</span>{/if}
      <span>Зареєстровано: {formatDateTime(u.created_at, DATE_ONLY)}</span>
    </div>
  </div>
  <div class="flex items-center gap-2 shrink-0">
    <button
      onclick={onApprove}
      disabled={busy}
      class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold bg-emerald-600/20 border border-emerald-500/40 text-emerald-300 hover:bg-emerald-600/35 hover:border-emerald-500/60 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
    >
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><polyline points="20 6 9 17 4 12"/></svg>
      Підтвердити
    </button>
    <button
      onclick={onReject}
      disabled={busy}
      class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold bg-red-600/15 border border-red-500/30 text-red-400 hover:bg-red-600/25 hover:border-red-500/50 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
    >
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
      Відхилити
    </button>
  </div>
</div>
