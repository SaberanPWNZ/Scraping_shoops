<script lang="ts">
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { catalogApi, sheetUrl, type CatalogSource } from '#lib/api/catalog.ts';
  import { TABLE_FILE_ACCEPT } from '#lib/catalog.ts';
  import { timeAgo } from '#lib/format.ts';
  import OutcomeSummary from './OutcomeSummary.svelte';

  interface Props {
    source: CatalogSource;
    canEdit: boolean;
    onEdit: (source: CatalogSource) => void;
    onChanged: () => Promise<void>;
  }

  let {
    source,
    canEdit,
    onEdit,
    onChanged
  }: Props = $props();

  let importing = $state(false);
  let error = $state('');

  async function importNow() {
    importing = true;
    error = '';
    try {
      await catalogApi.importNow(source.id);
      await onChanged();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось імпортувати');
    }
    importing = false;
  }

  async function upload(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    importing = true;
    error = '';
    try {
      await catalogApi.uploadFile(source.id, file);
      await onChanged();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось імпортувати файл');
    }
    importing = false;
  }

  async function remove() {
    if (!confirm(`Видалити джерело «${source.name}»? Товари залишаться, але більше не оновлюватимуться з цієї таблиці.`)) return;
    try {
      await catalogApi.remove(source.id);
      await onChanged();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось видалити');
    }
  }
</script>

<div class="bg-slate-900 border border-slate-700/70 rounded-lg p-4" data-testid="source-card">
  <div class="flex flex-wrap items-start justify-between gap-3">
    <div class="min-w-0">
      <div class="flex items-center gap-2">
        <h3 class="text-base font-semibold text-slate-100">{source.name}</h3>
        {#if !source.is_active}
          <span class="px-2 py-0.5 rounded-full text-xs bg-slate-700 text-slate-400">Вимкнено</span>
        {/if}
      </div>
      <p class="text-xs text-slate-500 mt-1">
        Бренд: {source.brand ?? '—'} ·
        {#if source.kind === 'file'}
          <span>Файл: {source.file_name ?? 'ще не завантажено'}</span>
        {:else}
          <a href={sheetUrl(source)} target="_blank" rel="noopener noreferrer" class="text-violet-400 hover:underline">Google-таблиця</a>
        {/if}
        · {source.last_import_at ? `імпорт ${timeAgo(source.last_import_at)}` : 'ще не імпортувалось'}
      </p>
    </div>
    {#if canEdit}
      <div class="flex gap-2 shrink-0">
        {#if source.kind === 'file'}
          <label class="px-3 py-1.5 rounded-md text-xs font-medium bg-violet-600 hover:bg-violet-700 text-white {importing ? 'opacity-50 pointer-events-none' : 'cursor-pointer'}">
            {importing ? 'Імпорт...' : 'Завантажити прайс'}
            <input type="file" accept={TABLE_FILE_ACCEPT} onchange={upload} disabled={importing} class="sr-only" data-testid="upload-price" />
          </label>
        {:else}
          <button onclick={importNow} disabled={importing} class="px-3 py-1.5 rounded-md text-xs font-medium bg-violet-600 hover:bg-violet-700 text-white disabled:opacity-50">
            {importing ? 'Імпорт...' : 'Імпортувати'}
          </button>
        {/if}
        <button onclick={() => onEdit(source)} class="px-3 py-1.5 rounded-md text-xs font-medium bg-slate-700 hover:bg-slate-600 text-slate-300">Налаштувати</button>
        <button onclick={remove} class="px-3 py-1.5 rounded-md text-xs font-medium text-slate-500 hover:text-red-400" aria-label="Видалити джерело {source.name}">Видалити</button>
      </div>
    {/if}
  </div>
  {#if source.last_result}
    <div class="mt-3">
      <OutcomeSummary outcome={source.last_result} />
    </div>
  {/if}
  {#if error}
    <p class="mt-2 text-sm text-red-400">{error}</p>
  {/if}
</div>
