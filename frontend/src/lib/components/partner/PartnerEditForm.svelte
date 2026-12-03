<script lang="ts">
  import { untrack } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import type { Partner } from '#lib/api/partners.ts';
  import { partnersStore } from '#lib/stores/partners.ts';

  interface Props {
    partner: Partner;
    onSaved: (slug: string) => void;
    onCancel: () => void;
  }

  let { partner, onSaved, onCancel }: Props = $props();

  const initial = untrack(() => partner);
  let editName = $state(initial.name);
  let editWebSite = $state(initial.web_site ?? '');
  let editLogoUrl = $state(initial.logo_url ?? '');
  let editActive = $state(initial.is_active);
  let saving = $state(false);
  let editError = $state('');

  function slugify(name: string): string {
    return name.trim().toLowerCase().replace(/[^\w\s-]/g, '').replace(/[\s_-]+/g, '-');
  }

  async function handleSave() {
    if (!editName.trim()) return;
    saving = true;
    editError = '';
    try {
      await partnersStore.update(partner.id, {
        name: editName.trim(),
        web_site: editWebSite.trim() || undefined,
        logo_url: editLogoUrl.trim() || undefined,
        is_active: editActive,
      });
      onSaved(slugify(editName));
    } catch (e) {
      editError = apiErrorMessage(e, 'Failed to save');
    }
    saving = false;
  }
</script>

<div class="mb-6 bg-slate-900 border border-slate-700 rounded-lg p-5">
  <h2 class="text-base font-semibold text-slate-100 mb-4">Редагувати партнера</h2>
  <div class="space-y-3">
    <div>
      <label for="editName" class="block text-xs font-medium text-slate-400 mb-1">Назва</label>
      <input
        id="editName"
        bind:value={editName}
        class="w-full border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-violet-500 focus:border-transparent"
        placeholder="Назва партнера"
      />
    </div>
    <div>
      <label for="editWebSite" class="block text-xs font-medium text-slate-400 mb-1">Веб-сайт</label>
      <input
        id="editWebSite"
        bind:value={editWebSite}
        class="w-full border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-violet-500 focus:border-transparent"
        placeholder="https://example.com"
      />
    </div>
    <div>
      <label for="editLogoUrl" class="block text-xs font-medium text-slate-400 mb-1">URL логотипу</label>
      <input
        id="editLogoUrl"
        bind:value={editLogoUrl}
        class="w-full border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-violet-500 focus:border-transparent"
        placeholder="https://example.com/logo.png"
      />
    </div>
    <div class="flex items-center gap-2">
      <input type="checkbox" id="editActive" bind:checked={editActive} class="rounded-sm border-slate-600 text-violet-500" />
      <label for="editActive" class="text-sm text-slate-300">Активний</label>
    </div>
    {#if editError}
      <p class="text-xs text-red-600">{editError}</p>
    {/if}
    <div class="flex gap-2 pt-1">
      <button
        onclick={handleSave}
        disabled={saving || !editName.trim()}
        class="px-4 py-2 rounded-md text-sm font-medium bg-violet-600 text-white hover:bg-violet-700 disabled:opacity-50 transition-colors"
      >
        {saving ? 'Збереження...' : 'Зберегти'}
      </button>
      <button
        onclick={onCancel}
        class="px-4 py-2 rounded-md text-sm font-medium bg-slate-700 text-slate-300 hover:bg-slate-600 transition-colors"
      >
        Скасувати
      </button>
    </div>
  </div>
</div>
