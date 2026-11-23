<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { isAdmin, currentUser } from '$lib/stores/currentUser';
  import { usersApi, type UserProfile } from '$lib/api/users';

  let pending: UserProfile[] = [];
  let allUsers: UserProfile[] = [];
  let activeTab: 'pending' | 'all' = 'pending';
  let loading = true;
  let error = '';
  let actionInProgress = new Set<number>();

  onMount(async () => {
    await currentUser.load();
    if (!$isAdmin) {
      goto('/');
      return;
    }
    await loadAll();
  });

  async function loadAll() {
    loading = true;
    error = '';
    try {
      const [pendingRes, allRes] = await Promise.all([
        usersApi.listPending(),
        usersApi.list(),
      ]);
      pending = pendingRes.data;
      allUsers = allRes.data;
    } catch (e: any) {
      error = e.response?.data?.detail || 'Не вдалось завантажити користувачів';
    } finally {
      loading = false;
    }
  }

  async function handleApprove(id: number) {
    actionInProgress = new Set([...actionInProgress, id]);
    try {
      await usersApi.approve(id);
      await loadAll();
    } catch (e: any) {
      alert(e.response?.data?.detail || 'Помилка підтвердження');
    } finally {
      actionInProgress.delete(id);
      actionInProgress = new Set(actionInProgress);
    }
  }

  async function handleReject(id: number) {
    if (!confirm('Відхилити та видалити цього користувача?')) return;
    actionInProgress = new Set([...actionInProgress, id]);
    try {
      await usersApi.reject(id);
      await loadAll();
    } catch (e: any) {
      alert(e.response?.data?.detail || 'Помилка відхилення');
    } finally {
      actionInProgress.delete(id);
      actionInProgress = new Set(actionInProgress);
    }
  }

  async function handleToggleStaff(u: UserProfile) {
    const next = !u.is_staff;
    const question = next
      ? `Надати ${displayName(u)} права персоналу? Він зможе змінювати партнерів, товари та прив'язки.`
      : `Забрати в ${displayName(u)} права персоналу?`;
    if (!confirm(question)) return;
    actionInProgress = new Set([...actionInProgress, u.id]);
    try {
      const res = await usersApi.setStaff(u.id, next);
      allUsers = allUsers.map(x => (x.id === u.id ? res.data : x));
    } catch (e: any) {
      alert(e.response?.data?.detail || 'Не вдалося змінити роль');
    } finally {
      actionInProgress.delete(u.id);
      actionInProgress = new Set(actionInProgress);
    }
  }

  async function handleDelete(id: number) {
    if (!confirm('Видалити цього користувача?')) return;
    actionInProgress = new Set([...actionInProgress, id]);
    try {
      await usersApi.deleteUser(id);
      await loadAll();
    } catch (e: any) {
      alert(e.response?.data?.detail || 'Помилка видалення');
    } finally {
      actionInProgress.delete(id);
      actionInProgress = new Set(actionInProgress);
    }
  }

  function formatDate(dt: string): string {
    return new Date(dt).toLocaleDateString('uk-UA', { day: '2-digit', month: '2-digit', year: 'numeric' });
  }

  function displayName(u: UserProfile): string {
    const parts = [u.first_name, u.last_name].filter(Boolean);
    return parts.length ? parts.join(' ') : '—';
  }
</script>

<svelte:head>
  <title>Користувачі — PricePulse</title>
</svelte:head>

<div class="max-w-5xl mx-auto px-3 lg:px-5 py-8">
  <div class="flex items-center justify-between mb-7">
    <div>
      <h1 class="text-2xl font-bold text-slate-100">Користувачі</h1>
      <p class="text-sm text-slate-500 mt-1">Управління доступом до системи</p>
    </div>
    {#if pending.length > 0}
      <span class="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold bg-amber-500/15 text-amber-300 border border-amber-500/25">
        <span class="w-2 h-2 rounded-full bg-amber-400 animate-pulse"></span>
        {pending.length} очікують
      </span>
    {/if}
  </div>

  <div class="flex gap-1 bg-white/[0.04] border border-white/[0.07] rounded-xl px-1 py-1 w-fit mb-7">
    <button
      on:click={() => activeTab = 'pending'}
      class="relative px-5 py-1.5 text-sm rounded-lg font-medium transition-all duration-200 {activeTab === 'pending' ? 'text-white' : 'text-slate-500 hover:text-slate-200'}"
    >
      {#if activeTab === 'pending'}
        <span class="absolute inset-0 rounded-lg" style="background: linear-gradient(135deg, rgba(124,58,237,0.4), rgba(109,40,217,0.25)); border: 1px solid rgba(124,58,237,0.35);"></span>
      {/if}
      <span class="relative">
        Очікують підтвердження
        {#if pending.length > 0}
          <span class="ml-1.5 inline-flex items-center justify-center w-5 h-5 rounded-full bg-amber-500 text-[10px] font-bold text-black">{pending.length}</span>
        {/if}
      </span>
    </button>
    <button
      on:click={() => activeTab = 'all'}
      class="relative px-5 py-1.5 text-sm rounded-lg font-medium transition-all duration-200 {activeTab === 'all' ? 'text-white' : 'text-slate-500 hover:text-slate-200'}"
    >
      {#if activeTab === 'all'}
        <span class="absolute inset-0 rounded-lg" style="background: linear-gradient(135deg, rgba(124,58,237,0.4), rgba(109,40,217,0.25)); border: 1px solid rgba(124,58,237,0.35);"></span>
      {/if}
      <span class="relative">Всі користувачі</span>
    </button>
  </div>

  {#if loading}
    <div class="flex items-center justify-center py-20">
      <div class="w-8 h-8 border-2 border-violet-500 border-t-transparent rounded-full animate-spin"></div>
    </div>
  {:else if error}
    <div class="bg-red-900/30 border border-red-500/30 text-red-300 rounded-lg px-4 py-3 text-sm">{error}</div>
  {:else if activeTab === 'pending'}
    {#if pending.length === 0}
      <div class="text-center py-20">
        <div class="text-4xl mb-3">✅</div>
        <p class="text-lg text-slate-400">Немає запитів на підтвердження</p>
        <p class="text-sm text-slate-600 mt-1">Всі реєстрації оброблено</p>
      </div>
    {:else}
      <div class="space-y-3">
        {#each pending as u (u.id)}
          <div class="bg-slate-900/60 border border-slate-700/50 rounded-xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-3 mb-1.5 flex-wrap">
                <div class="w-9 h-9 rounded-full bg-gradient-to-br from-slate-700 to-slate-800 border border-slate-600 flex items-center justify-center text-sm font-bold text-slate-300 shrink-0">
                  {(u.first_name ?? u.email)[0].toUpperCase()}
                </div>
                <div>
                  <p class="font-semibold text-slate-100">{displayName(u)}</p>
                  <p class="text-sm text-slate-500">{u.email}</p>
                </div>
              </div>
              <div class="flex items-center gap-4 flex-wrap text-xs text-slate-500 ml-12">
                {#if u.user_phone}<span>{u.user_phone}</span>{/if}
                <span>Зареєстровано: {formatDate(u.created_at)}</span>
              </div>
            </div>
            <div class="flex items-center gap-2 shrink-0">
              <button
                on:click={() => handleApprove(u.id)}
                disabled={actionInProgress.has(u.id)}
                class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold bg-emerald-600/20 border border-emerald-500/40 text-emerald-300 hover:bg-emerald-600/35 hover:border-emerald-500/60 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><polyline points="20 6 9 17 4 12"/></svg>
                Підтвердити
              </button>
              <button
                on:click={() => handleReject(u.id)}
                disabled={actionInProgress.has(u.id)}
                class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold bg-red-600/15 border border-red-500/30 text-red-400 hover:bg-red-600/25 hover:border-red-500/50 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                Відхилити
              </button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  {:else}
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
          {#each allUsers as u (u.id)}
            <tr class="border-t border-slate-800/50 hover:bg-slate-800/30 transition-colors">
              <td class="px-4 py-3">
                <div class="flex items-center gap-2.5">
                  <div class="w-7 h-7 rounded-full bg-gradient-to-br from-slate-700 to-slate-800 border border-slate-600 flex items-center justify-center text-xs font-bold text-slate-300 shrink-0">
                    {(u.first_name ?? u.email)[0].toUpperCase()}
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
                    on:click={() => handleToggleStaff(u)}
                    disabled={actionInProgress.has(u.id)}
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
              <td class="px-4 py-3 text-slate-500 text-xs">{formatDate(u.created_at)}</td>
              <td class="px-4 py-3 text-right">
                {#if !u.is_superuser}
                  <button
                    on:click={() => handleDelete(u.id)}
                    disabled={actionInProgress.has(u.id)}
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
      {#if allUsers.length === 0}
        <p class="text-center text-slate-500 py-10 text-sm">Немає користувачів</p>
      {/if}
    </div>
  {/if}
</div>
