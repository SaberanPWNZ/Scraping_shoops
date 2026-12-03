<script lang="ts">
  import { SvelteSet } from 'svelte/reactivity';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { onMount } from 'svelte';
  import { requireAdmin } from '#lib/guards.ts';
  import { usersApi, type UserProfile } from '#lib/api/users.ts';
  import { displayName } from '#lib/users.ts';
  import PendingUserCard from '#lib/components/users/PendingUserCard.svelte';
  import UsersTable from '#lib/components/users/UsersTable.svelte';
  import Tabs from '#lib/components/ui/Tabs.svelte';

  let pending = $state<UserProfile[]>([]);
  let allUsers = $state<UserProfile[]>([]);
  let activeTab = $state('pending');
  let loading = $state(true);
  let error = $state('');
  const actionInProgress = new SvelteSet<number>();

  onMount(async () => {
    if (await requireAdmin()) await loadAll();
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
    actionInProgress.add(id);
    try {
      await action();
    } catch (e) {
      alert(apiErrorMessage(e, failure));
    } finally {
      actionInProgress.delete(id);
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

  <Tabs
    tabs={[
      { id: 'pending', label: 'Очікують підтвердження', badge: pending.length },
      { id: 'all', label: 'Всі користувачі' },
    ]}
    bind:active={activeTab}
  />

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
