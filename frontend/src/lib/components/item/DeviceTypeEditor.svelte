<script lang="ts">
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { itemsApi } from '#lib/api/items.ts';

  interface Props {
    itemId: number;
    value: string | null;
    deviceTypes: string[];
    readonly?: boolean;
    onError: (message: string) => void;
  }

  let {
    itemId,
    value = $bindable(),
    deviceTypes = $bindable(),
    readonly = false,
    onError
  }: Props = $props();

  let selected = $state(value ?? '');
  let newType = $state('');
  let addingNew = $state(false);
  let saving = $state(false);
  let saved = $state(false);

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

  let saveClass = $derived(saved ? 'bg-emerald-900/60 text-emerald-300' : 'bg-violet-600 hover:bg-violet-700 text-white');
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
      class="flex-1 px-2 py-1 rounded-sm border border-slate-700 text-sm text-slate-200 bg-slate-800 focus:outline-hidden focus:ring-1 focus:ring-violet-500"
    />
    <button
      onclick={save}
      disabled={saving || !newType.trim()}
      class="px-3 py-1 rounded-sm text-xs font-medium {saveClass} disabled:opacity-50 transition-colors"
    >
      {saving ? '...' : 'Зберегти'}
    </button>
    <button
      onclick={cancelNew}
      class="px-3 py-1 rounded-sm text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300 transition-colors"
    >
      Скасувати
    </button>
  </div>
{:else}
  <div class="flex items-center gap-2">
    <select
      bind:value={selected}
      class="flex-1 px-2 py-1 rounded-sm border border-slate-700 text-sm text-slate-200 bg-slate-800 focus:outline-hidden focus:ring-1 focus:ring-violet-500"
    >
      <option value="">— не вказано —</option>
      {#each deviceTypes as type (type)}
        <option value={type}>{type}</option>
      {/each}
    </select>
    <button
      onclick={save}
      disabled={saving}
      class="px-3 py-1 rounded-sm text-xs font-medium {saveClass} disabled:opacity-50 transition-colors"
    >
      {saving ? '...' : saved ? '✓ Збережено' : 'Зберегти'}
    </button>
    <button
      onclick={() => (addingNew = true)}
      class="px-3 py-1 rounded-sm text-xs font-medium border border-slate-700 text-slate-400 hover:bg-slate-800 transition-colors"
    >
      + Новий
    </button>
  </div>
{/if}
