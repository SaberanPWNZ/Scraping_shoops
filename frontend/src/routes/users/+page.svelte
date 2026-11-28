<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { isAdmin, currentUser } from '$lib/stores/currentUser';
  import { usersApi, type UserProfile } from '$lib/api/users';
  import { displayName } from '$lib/users';
  import PendingUserCard from '$lib/components/users/PendingUserCard.svelte';
  import UsersTable from '$lib/components/users/UsersTable.svelte';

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
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити користувачів');
    } finally {
      loading = false;
    }
  }

  async function withBusy(id: number, action: () => Promise<void>, failure: string) {
    actionInProgress = new Set([...actionInProgress, id]);
    try {
      await action();
    } catch (e) {
      alert(apiErrorMessage(e, failure));
    } finally {
      actionInProgress.delete(id);
      actionInProgress = new Set(actionInProgress);
    }
  }

  function handleApprove(id: number) {
    return withBusy(id, async () => {
      await usersApi.approve(id);
      await loadAll();
    }, 'Помилка підтвердження');
  }

  function handleReject(id: number) {
    if (!confirm('Відхилити та видалити цього користувача?')) return;
    return withBusy(id, async () => {
      await usersApi.reject(id);
      await loadAll();
    }, 'Помилка відхилення');
  }

  function handleToggleStaff(u: UserProfile) {
    const next = !u.is_staff;
    const question = next
      ? `Надати ${displayName(u)} права персоналу? Він зможе змінювати партнерів, товари та прив'язки.`
      : `Забрати в ${displayName(u)} права персоналу?`;
    if (!confirm(question)) return;
    return withBusy(u.id, async () => {
      const res = await usersApi.setStaff(u.id, next);
      allUsers = allUsers.map(x => (x.id === u.id ? res.data : x));
    }, 'Не вдалося змінити роль');
  }

  function handleDelete(id: number) {
    if (!confirm('Видалити цього користувача?')) return;
    return withBusy(id, async () => {
      await usersApi.deleteUser(id);
      await loadAll();
    }, 'Помилка видалення');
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
          <PendingUserCard
            {u}
            busy={actionInProgress.has(u.id)}
            onApprove={() => handleApprove(u.id)}
            onReject={() => handleReject(u.id)}
          />
        {/each}
      </div>
    {/if}
  {:else}
    <UsersTable
      users={allUsers}
      busy={actionInProgress}
      onToggleStaff={handleToggleStaff}
      onDelete={handleDelete}
    />
  {/if}
</div>
