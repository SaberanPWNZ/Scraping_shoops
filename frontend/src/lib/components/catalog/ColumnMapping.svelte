<script lang="ts">
  import type { CatalogField } from '#lib/api/catalog.ts';
  import type { ColumnOption } from '#lib/catalog.ts';

  interface Props {
    fields: CatalogField[];
    options: ColumnOption[];
    mapping: Record<string, string>;
    missingRequired: string[];
  }

  let { fields, options, mapping = $bindable(), missingRequired }: Props = $props();
</script>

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
