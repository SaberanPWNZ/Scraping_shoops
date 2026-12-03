<script lang="ts">
  import type { UserProfile } from '#lib/api/users.ts';
  import { formatDateTime, DATE_ONLY } from '#lib/format.ts';
  import { displayName, initial } from '#lib/users.ts';

  interface Props {
    users: UserProfile[];
    busy: Set<number>;
    onToggleStaff: (u: UserProfile) => void;
    onDelete: (id: number) => void;
  }

  let {
    users,
    busy,
    onToggleStaff,
    onDelete
  }: Props = $props();
</script>

<div class="overflow-x-auto rounded-xl border border-slate-700/50">
  <table class="w-full text-sm">
    <thead>
      <tr class="bg-slate-900/80 text-slate-400 text-xs uppercase tracking-wider">
        <th class="px-4 py-3 text-left">Користувач</th>
        <th class="px-4 py-3 text-left">Email</th>
        <th class="px-4 py-3 text-left">Телефон</th>
        <th class="px-4 py-3 text-center">Роль</th>
        <th class="px-4 py-3 text-center">Статус</th>
        <th class="px-4 py-3 text-left">Дата</th>
        <th class="px-4 py-3"></th>
      </tr>
    </thead>
    <tbody>
      {#each users as u (u.id)}
        <tr class="border-t border-slate-800/50 hover:bg-slate-800/30 transition-colors">
          <td class="px-4 py-3">
            <div class="flex items-center gap-2.5">
              <div class="w-7 h-7 rounded-full bg-gradient-to-br from-slate-700 to-slate-800 border border-slate-600 flex items-center justify-center text-xs font-bold text-slate-300 shrink-0">
                {initial(u)}
              </div>
              <span class="font-medium text-slate-200">{displayName(u)}</span>
            </div>
          </td>
          <td class="px-4 py-3 text-slate-400">{u.email}</td>
          <td class="px-4 py-3 text-slate-500">{u.user_phone ?? '—'}</td>
          <td class="px-4 py-3 text-center">
            {#if u.is_superuser}
              <span class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-violet-900/60 text-violet-300">Адмін</span>
            {:else}
              <button
                onclick={() => onToggleStaff(u)}
                disabled={busy.has(u.id)}
                title={u.is_staff ? 'Забрати права персоналу' : 'Надати права персоналу'}
                class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold border transition-colors disabled:opacity-40
                  {u.is_staff
                    ? 'bg-blue-900/60 text-blue-300 border-blue-700/50 hover:bg-blue-900'
                    : 'bg-slate-800 text-slate-400 border-slate-700 hover:text-blue-300 hover:border-blue-700/50'}"
              >
                {u.is_staff ? 'Персонал' : 'Користувач'}
                <span class="opacity-60">⇄</span>
              </button>
            {/if}
          </td>
          <td class="px-4 py-3 text-center">
            {#if u.is_active && u.is_approved}
              <span class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-900/60 text-emerald-300">Активний</span>
            {:else if !u.is_approved}
              <span class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-900/60 text-amber-300">Очікує</span>
            {:else}
              <span class="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold bg-slate-800 text-slate-500">Неактивний</span>
            {/if}
          </td>
          <td class="px-4 py-3 text-slate-500 text-xs">{formatDateTime(u.created_at, DATE_ONLY)}</td>
          <td class="px-4 py-3 text-right">
            {#if !u.is_superuser}
              <button
                onclick={() => onDelete(u.id)}
                disabled={busy.has(u.id)}
                class="p-1.5 rounded-lg text-slate-600 hover:text-red-400 hover:bg-red-500/10 transition-colors disabled:opacity-40"
                title="Видалити"
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
                  <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/>
                </svg>
              </button>
            {/if}
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
  {#if users.length === 0}
    <p class="text-center text-slate-500 py-10 text-sm">Немає користувачів</p>
  {/if}
</div>
