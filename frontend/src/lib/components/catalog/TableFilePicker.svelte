<script lang="ts">
  import { TABLE_FILE_ACCEPT } from '#lib/catalog.ts';

  interface Props {
    file: File | null;
    editing: boolean;
    savedFileName: string | null;
    sheets: string[];
    sheetName: string;
    loading: boolean;
    onPick: (file: File) => void;
    onSheetChange: () => void;
  }

  let { file, editing, savedFileName, sheets, sheetName = $bindable(), loading, onPick, onSheetChange }: Props = $props();

  function pick(event: Event) {
    const picked = (event.currentTarget as HTMLInputElement).files?.[0];
    if (picked) onPick(picked);
  }
</script>

<div class="flex flex-wrap items-center gap-3">
  <label class="shrink-0 px-3 py-2 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-200 cursor-pointer">
    {loading ? 'Читання...' : file ? 'Інший файл' : 'Обрати файл'}
    <input type="file" accept={TABLE_FILE_ACCEPT} onchange={pick} class="sr-only" data-testid="source-file" />
  </label>
  <span class="text-sm text-slate-400 truncate">{file?.name ?? savedFileName ?? 'Файл не обрано'}</span>
  {#if sheets.length > 1}
    <label class="text-sm text-slate-400 flex items-center gap-2">
      Аркуш
      <select bind:value={sheetName} onchange={onSheetChange} class="border border-slate-700 rounded-md px-2 py-1.5 bg-slate-800 text-slate-200">
        {#each sheets as sheet (sheet)}
          <option value={sheet}>{sheet}</option>
        {/each}
      </select>
    </label>
  {/if}
</div>
<p class="text-xs text-slate-500">
  {editing && !file
    ? 'Оберіть свіжий файл прайсу, щоб побачити колонки й змінити зіставлення.'
    : 'Файл не зберігається на сервері: імпортуються лише товари. Новий прайс завантажуйте кнопкою «Завантажити прайс» на картці джерела.'}
</p>
