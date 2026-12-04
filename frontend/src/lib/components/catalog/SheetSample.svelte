<script lang="ts">
  interface Props {
    rows: string[][];
    headerLine: number;
  }

  let { rows, headerLine }: Props = $props();

  const MAX_COLUMNS = 12;
</script>

<div class="overflow-x-auto border border-slate-800 rounded-md max-h-64">
  <table class="min-w-full text-xs">
    <tbody>
      {#each rows as row, i (i)}
        <tr class="border-t border-slate-800 {i + 1 === headerLine ? 'bg-violet-900/40 text-violet-200 font-semibold' : 'text-slate-400'}">
          <td class="px-2 py-1 text-slate-600 select-none">{i + 1}</td>
          {#each row.slice(0, MAX_COLUMNS) as cell, j (j)}
            <td class="px-2 py-1 whitespace-nowrap max-w-[16rem] truncate">{cell}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  </table>
</div>
