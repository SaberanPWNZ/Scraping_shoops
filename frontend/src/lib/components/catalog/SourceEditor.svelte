<script lang="ts">
  import { onMount } from 'svelte';
  import { apiErrorMessage } from '$lib/api/client';
  import {
    catalogApi,
    sheetUrl,
    type CatalogField,
    type CatalogPreview,
    type CatalogSource,
    type CatalogSourceDraft,
    type Inspection,
  } from '$lib/api/catalog';
  import { cleanMapping, columnOptions, matchOption, type ColumnOption } from '$lib/catalog';
  import PreviewPanel from './PreviewPanel.svelte';

  export let source: CatalogSource | null;
  export let onSaved: () => Promise<void>;
  export let onCancel: () => void;

  let url = source ? sheetUrl(source) : '';
  let name = source?.name ?? '';
  let brand = source?.brand ?? '';
  let sectionsAsCategory = source?.sections_as_category ?? true;
  let isActive = source?.is_active ?? true;

  let inspection: Inspection | null = null;
  let fields: CatalogField[] = [];
  let headerLine = 1;
  let options: ColumnOption[] = [];
  let mapping: Record<string, string> = {};
  let preview: CatalogPreview | null = null;
  let busy = '';
  let error = '';

  $: headers = inspection?.rows[headerLine - 1] ?? [];
  $: options = columnOptions(headers);
  $: missingRequired = fields.filter((f) => f.required && !mapping[f.key]).map((f) => f.label);

  onMount(() => {
    if (source) loadSheet();
  });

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

  function loadSheet() {
    return run('load', async () => {
      const res = await catalogApi.inspect(url.trim(), source?.gid ?? '');
      inspection = res.data;
      fields = res.data.fields;
      headerLine = res.data.header_line ?? 1;
      const wanted = source?.column_map ?? res.data.column_map;
      const available = columnOptions(res.data.rows[headerLine - 1] ?? []);
      mapping = Object.fromEntries(fields.map((f) => [f.key, matchOption(available, wanted[f.key])]));
      preview = null;
    }, 'Не вдалось завантажити таблицю');
  }

  function draft(): CatalogSourceDraft {
    return {
      sheet_id: inspection?.sheet_id ?? url.trim(),
      gid: inspection?.gid ?? '',
      sheet_name: source?.sheet_name ?? '',
      brand: brand.trim() || null,
      column_map: cleanMapping(mapping),
      sections_as_category: sectionsAsCategory,
    };
  }

  function showPreview() {
    return run('preview', async () => {
      preview = (await catalogApi.preview(draft(), source?.id)).data;
    }, 'Не вдалось побудувати попередній перегляд');
  }

  function save() {
    return run('save', async () => {
      const data = { ...draft(), name: name.trim(), is_active: isActive };
      if (source) await catalogApi.update(source.id, data);
      else await catalogApi.create(data);
      await onSaved();
    }, 'Не вдалось зберегти');
  }
</script>

<div class="bg-slate-900 border border-violet-800/50 rounded-lg p-5 space-y-4" data-testid="source-editor">
  <h2 class="text-base font-semibold text-slate-100">{source ? `Налаштування: ${source.name}` : 'Нове джерело'}</h2>

  <form class="flex gap-2" on:submit|preventDefault={loadSheet}>
    <input
      bind:value={url}
      placeholder="Посилання на Google-таблицю (вкладку)"
      class="flex-1 min-w-0 border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-none focus:ring-2 focus:ring-violet-500"
    />
    <button type="submit" disabled={!url.trim() || busy !== ''} class="shrink-0 px-3 py-2 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-200 disabled:opacity-50">
      {busy === 'load' ? 'Завантаження...' : 'Завантажити'}
    </button>
  </form>
  <p class="text-xs text-slate-500">Таблиця має бути доступна за посиланням. Відкрийте потрібну вкладку і скопіюйте адресу з браузера: у ній є номер вкладки (gid).</p>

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
        <label class="flex items-center gap-2"><input type="checkbox" bind:checked={isActive} /> Імпортувати автоматично</label>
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
      on:click={showPreview}
      disabled={!inspection || missingRequired.length > 0 || busy !== ''}
      class="px-4 py-2 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-200 disabled:opacity-50"
    >{busy === 'preview' ? 'Перевірка...' : 'Переглянути'}</button>
    <button
      on:click={save}
      disabled={!inspection || missingRequired.length > 0 || !name.trim() || busy !== ''}
      class="px-4 py-2 rounded-md text-sm font-medium bg-violet-600 hover:bg-violet-700 text-white disabled:opacity-50"
    >{busy === 'save' ? 'Збереження...' : 'Зберегти'}</button>
    <button on:click={onCancel} class="px-4 py-2 rounded-md text-sm text-slate-400 hover:text-slate-200">Скасувати</button>
  </div>

  {#if preview}
    <PreviewPanel {preview} />
  {/if}
</div>
