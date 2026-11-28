<script lang="ts">
  import { apiErrorMessage } from '$lib/api/client';
  import { itemsApi } from '$lib/api/items';

  export let itemId: number;
  export let value: string | null;
  export let deviceTypes: string[];
  export let readonly = false;
  export let onError: (message: string) => void;

  let selected = value ?? '';
  let newType = '';
  let addingNew = false;
  let saving = false;
  let saved = false;

  async function save() {
    const next = addingNew ? newType.trim() : selected;
    saving = true;
    saved = false;
    try {
      await itemsApi.update(itemId, { device_type: next || null });
      value = next || null;
      selected = next;
      if (next && addingNew && !deviceTypes.includes(next)) {
        deviceTypes = [...deviceTypes, next].sort();
      }
      addingNew = false;
      newType = '';
      saved = true;
      setTimeout(() => (saved = false), 2000);
    } catch (e) {
      onError(apiErrorMessage(e, 'Не вдалось зберегти тип пристрою'));
    }
    saving = false;
  }

  function cancelNew() {
    addingNew = false;
    newType = '';
  }

  $: saveClass = saved ? 'bg-emerald-900/60 text-emerald-300' : 'bg-violet-600 hover:bg-violet-700 text-white';
</script>

<span class="text-slate-400 block mb-1">Тип пристрою:</span>
{#if readonly}
  <span class="text-slate-200">{value || '—'}</span>
{:else if addingNew}
  <div class="flex items-center gap-2">
    <input
      type="text"
      bind:value={newType}
      placeholder="Введіть новий тип..."
      class="flex-1 px-2 py-1 rounded border border-slate-700 text-sm text-slate-200 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
    />
    <button
      on:click={save}
      disabled={saving || !newType.trim()}
      class="px-3 py-1 rounded text-xs font-medium {saveClass} disabled:opacity-50 transition-colors"
    >
      {saving ? '...' : 'Зберегти'}
    </button>
    <button
      on:click={cancelNew}
      class="px-3 py-1 rounded text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 transition-colors"
    >
      Скасувати
    </button>
  </div>
{:else}
  <div class="flex items-center gap-2">
    <select
      bind:value={selected}
      class="flex-1 px-2 py-1 rounded border border-slate-700 text-sm text-slate-200 bg-slate-800 focus:outline-none focus:ring-1 focus:ring-violet-500"
    >
      <option value="">— не вказано —</option>
      {#each deviceTypes as type (type)}
        <option value={type}>{type}</option>
      {/each}
    </select>
    <button
      on:click={save}
      disabled={saving}
      class="px-3 py-1 rounded text-xs font-medium {saveClass} disabled:opacity-50 transition-colors"
    >
      {saving ? '...' : saved ? '✓ Збережено' : 'Зберегти'}
    </button>
    <button
      on:click={() => (addingNew = true)}
      class="px-3 py-1 rounded text-xs font-medium border border-slate-700 text-slate-400 hover:bg-slate-800 transition-colors"
    >
      + Новий
    </button>
  </div>
{/if}
