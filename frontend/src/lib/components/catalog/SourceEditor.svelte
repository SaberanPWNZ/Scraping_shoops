<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import {
    catalogApi,
    sheetUrl,
    type CatalogField,
    type CatalogPreview,
    type CatalogSource,
    type CatalogSourceDraft,
    type Inspection,
    type SourceKind,
  } from '#lib/api/catalog.ts';
  import { TABLE_FILE_ACCEPT, cleanMapping, columnOptions, isTableFile, matchOption, type ColumnOption } from '#lib/catalog.ts';
  import PreviewPanel from './PreviewPanel.svelte';

  interface Props {
    source: CatalogSource | null;
    onSaved: () => Promise<void>;
    onCancel: () => void;
  }

  let { source, onSaved, onCancel }: Props = $props();

  const initial = untrack(() => source);
  let kind = $state<SourceKind>(initial?.kind ?? 'google_sheet');
  let url = $state(initial && initial.kind === 'google_sheet' ? sheetUrl(initial) : '');
  let file = $state<File | null>(null);
  let sheetName = $state(initial?.sheet_name ?? '');
  let name = $state(initial?.name ?? '');
  let brand = $state(initial?.brand ?? '');
  let sectionsAsCategory = $state(initial?.sections_as_category ?? true);
  let isActive = $state(initial?.is_active ?? true);

  let inspection = $state<Inspection | null>(null);
  let fields = $state<CatalogField[]>([]);
  let headerLine = $state(1);
  let mapping = $state<Record<string, string>>({});
  let preview = $state<CatalogPreview | null>(null);
  let busy = $state('');
  let error = $state('');

  let isFile = $derived(kind === 'file');
  let headers = $derived(inspection?.rows[headerLine - 1] ?? []);
  let options: ColumnOption[] = $derived(columnOptions(headers));
  let missingRequired = $derived(fields.filter((f) => f.required && !mapping[f.key]).map((f) => f.label));
  let ready = $derived(inspection !== null && missingRequired.length === 0 && busy === '');

  onMount(() => {
    if (source && !isFile) loadSheet();
  });

  function switchKind(next: SourceKind) {
    if (next === kind) return;
    kind = next;
    inspection = null;
    preview = null;
    error = '';
  }

  async function run(label: string, action: () => Promise<void>, failure: string) {
    busy = label;
    error = '';
    try {
      await action();
    } catch (e) {
      error = apiErrorMessage(e, failure);
    }
    busy = '';
  }

  function applyInspection(result: Inspection) {
    inspection = result;
    fields = result.fields;
    headerLine = result.header_line ?? 1;
    const wanted = source?.column_map ?? result.column_map;
    const available = columnOptions(result.rows[headerLine - 1] ?? []);
    mapping = Object.fromEntries(fields.map((f) => [f.key, matchOption(available, wanted[f.key])]));
    preview = null;
  }

  function loadSheet() {
    return run('load', async () => {
      applyInspection((await catalogApi.inspect(url.trim(), source?.gid ?? '')).data);
    }, 'Не вдалось завантажити таблицю');
  }

  function loadFile() {
    if (!file) return;
    const chosen = file;
    return run('load', async () => {
      const result = (await catalogApi.inspectFile(chosen, sheetName)).data;
      sheetName = result.sheet_name;
      applyInspection(result);
    }, 'Не вдалось прочитати файл');
  }

  function pickFile(event: Event) {
    const picked = (event.currentTarget as HTMLInputElement).files?.[0] ?? null;
    if (!picked) return;
    if (!isTableFile(picked.name)) {
      error = 'Оберіть файл .xlsx або .csv';
      return;
    }
    file = picked;
    if (!source) sheetName = '';
    loadFile();
  }

  function draft(): CatalogSourceDraft {
    return {
      kind,
      sheet_id: isFile ? '' : inspection?.sheet_id ?? url.trim(),
      gid: isFile ? '' : inspection?.gid ?? '',
      sheet_name: isFile ? sheetName : source?.sheet_name ?? '',
      brand: brand.trim() || null,
      column_map: cleanMapping(mapping),
      sections_as_category: sectionsAsCategory,
    };
  }

  function showPreview() {
    return run('preview', async () => {
      preview = (isFile && file
        ? await catalogApi.previewFile(file, draft(), source?.id)
        : await catalogApi.preview(draft(), source?.id)
      ).data;
    }, 'Не вдалось побудувати попередній перегляд');
  }

  function save(andImport = false) {
    return run(andImport ? 'import' : 'save', async () => {
      const data = { ...draft(), name: name.trim(), is_active: isFile ? true : isActive };
      const saved = source ? (await catalogApi.update(source.id, data)).data : (await catalogApi.create(data)).data;
      if (andImport && file) await catalogApi.uploadFile(saved.id, file);
      await onSaved();
    }, andImport ? 'Не вдалось зберегти й імпортувати' : 'Не вдалось зберегти');
  }
</script>

<div class="bg-slate-900 border border-violet-800/50 rounded-lg p-5 space-y-4" data-testid="source-editor">
  <h2 class="text-base font-semibold text-slate-100">{source ? `Налаштування: ${source.name}` : 'Нове джерело'}</h2>

  {#if !source}
    <div class="inline-flex rounded-md border border-slate-700 p-0.5 text-sm" role="group" aria-label="Тип джерела">
      <button
        type="button"
        onclick={() => switchKind('google_sheet')}
        aria-pressed={!isFile}
        class="px-3 py-1.5 rounded-sm {isFile ? 'text-slate-400 hover:text-slate-200' : 'bg-slate-700 text-slate-100'}"
      >Google-таблиця</button>
      <button
        type="button"
        onclick={() => switchKind('file')}
        aria-pressed={isFile}
        class="px-3 py-1.5 rounded-sm {isFile ? 'bg-slate-700 text-slate-100' : 'text-slate-400 hover:text-slate-200'}"
      >Файл XLSX / CSV</button>
    </div>
  {/if}

  {#if isFile}
    <div class="flex flex-wrap items-center gap-3">
      <label class="shrink-0 px-3 py-2 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-200 cursor-pointer">
        {busy === 'load' ? 'Читання...' : file ? 'Інший файл' : 'Обрати файл'}
        <input type="file" accept={TABLE_FILE_ACCEPT} onchange={pickFile} class="sr-only" data-testid="source-file" />
      </label>
      <span class="text-sm text-slate-400 truncate">{file?.name ?? source?.file_name ?? 'Файл не обрано'}</span>
      {#if inspection && inspection.sheets.length > 1}
        <label class="text-sm text-slate-400 flex items-center gap-2">
          Аркуш
          <select bind:value={sheetName} onchange={loadFile} class="border border-slate-700 rounded-md px-2 py-1.5 bg-slate-800 text-slate-200">
            {#each inspection.sheets as sheet (sheet)}
              <option value={sheet}>{sheet}</option>
            {/each}
          </select>
        </label>
      {/if}
    </div>
    <p class="text-xs text-slate-500">
      {source && !file
        ? 'Оберіть свіжий файл прайсу, щоб побачити колонки й змінити зіставлення.'
        : 'Файл не зберігається на сервері: імпортуються лише товари. Новий прайс завантажуйте кнопкою «Завантажити прайс» на картці джерела.'}
    </p>
  {:else}
    <form class="flex gap-2" onsubmit={(e) => { e.preventDefault(); loadSheet(); }}>
      <input
        bind:value={url}
        placeholder="Посилання на Google-таблицю (вкладку)"
        class="flex-1 min-w-0 border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-violet-500"
      />
      <button type="submit" disabled={!url.trim() || busy !== ''} class="shrink-0 px-3 py-2 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-200 disabled:opacity-50">
        {busy === 'load' ? 'Завантаження...' : 'Завантажити'}
      </button>
    </form>
    <p class="text-xs text-slate-500">Таблиця має бути доступна за посиланням. Відкрийте потрібну вкладку і скопіюйте адресу з браузера: у ній є номер вкладки (gid).</p>
  {/if}

  {#if inspection}
    <div class="overflow-x-auto border border-slate-800 rounded-md max-h-64">
      <table class="min-w-full text-xs">
        <tbody>
          {#each inspection.rows as row, i (i)}
            <tr class="border-t border-slate-800 {i + 1 === headerLine ? 'bg-violet-900/40 text-violet-200 font-semibold' : 'text-slate-400'}">
              <td class="px-2 py-1 text-slate-600 select-none">{i + 1}</td>
              {#each row.slice(0, 12) as cell, j (j)}
                <td class="px-2 py-1 whitespace-nowrap max-w-[16rem] truncate">{cell}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
      <label class="text-sm text-slate-400">
        Рядок заголовків
        <select bind:value={headerLine} class="mt-1 w-full border border-slate-700 rounded-md px-2 py-1.5 bg-slate-800 text-slate-200">
          {#each inspection.rows as _, i (i)}
            <option value={i + 1}>{i + 1}</option>
          {/each}
        </select>
      </label>
      <label class="text-sm text-slate-400">
        Назва джерела *
        <input bind:value={name} placeholder="Напр. WACOM" class="mt-1 w-full border border-slate-700 rounded-md px-2 py-1.5 bg-slate-800 text-slate-200" />
      </label>
      <label class="text-sm text-slate-400">
        Бренд товарів (якщо немає колонки «Бренд»)
        <input bind:value={brand} placeholder="Напр. Wacom" class="mt-1 w-full border border-slate-700 rounded-md px-2 py-1.5 bg-slate-800 text-slate-200" />
      </label>
      <div class="flex flex-col justify-end gap-1 text-sm text-slate-300">
        <label class="flex items-center gap-2"><input type="checkbox" bind:checked={sectionsAsCategory} /> Рядки-розділи як категорія</label>
        {#if !isFile}
          <label class="flex items-center gap-2"><input type="checkbox" bind:checked={isActive} /> Імпортувати автоматично</label>
        {/if}
      </div>
    </div>

    <div>
      <h3 class="text-sm font-semibold text-slate-300 mb-2">Колонки</h3>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2" data-testid="mapping">
        {#each fields as field (field.key)}
          <label class="text-xs text-slate-400">
            {field.label}{field.required ? ' *' : ''}
            <select
              bind:value={mapping[field.key]}
              data-field={field.key}
              class="mt-1 w-full border rounded-md px-2 py-1.5 bg-slate-800 text-slate-200 text-sm {field.required && !mapping[field.key] ? 'border-amber-600' : 'border-slate-700'}"
            >
              <option value="">— не імпортувати —</option>
              {#each options as option (option.ref)}
                <option value={option.ref}>{option.label}</option>
              {/each}
            </select>
          </label>
        {/each}
      </div>
      {#if missingRequired.length}
        <p class="mt-2 text-xs text-amber-300">Оберіть колонку: {missingRequired.join(', ')}</p>
      {/if}
    </div>
  {/if}

  {#if error}
    <p class="text-sm text-red-400">{error}</p>
  {/if}

  <div class="flex flex-wrap gap-2">
    <button
      onclick={showPreview}
      disabled={!ready}
      class="px-4 py-2 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-200 disabled:opacity-50"
    >{busy === 'preview' ? 'Перевірка...' : 'Переглянути'}</button>
    {#if isFile && file}
      <button
        onclick={() => save(true)}
        disabled={!ready || !name.trim()}
        class="px-4 py-2 rounded-md text-sm font-medium bg-violet-600 hover:bg-violet-700 text-white disabled:opacity-50"
      >{busy === 'import' ? 'Імпорт...' : 'Зберегти й імпортувати'}</button>
    {/if}
    <button
      onclick={() => save()}
      disabled={!ready || !name.trim()}
      class="px-4 py-2 rounded-md text-sm font-medium {isFile && file ? 'bg-slate-700 hover:bg-slate-600 text-slate-200' : 'bg-violet-600 hover:bg-violet-700 text-white'} disabled:opacity-50"
    >{busy === 'save' ? 'Збереження...' : 'Зберегти'}</button>
    <button onclick={onCancel} class="px-4 py-2 rounded-md text-sm text-slate-400 hover:text-slate-200">Скасувати</button>
  </div>

  {#if preview}
    <PreviewPanel {preview} />
  {/if}
</div>
