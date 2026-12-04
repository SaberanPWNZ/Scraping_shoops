<script lang="ts">
  interface Props {
    url: string;
    loading: boolean;
    disabled: boolean;
    onLoad: () => void;
  }

  let { url = $bindable(), loading, disabled, onLoad }: Props = $props();
</script>

<form class="flex gap-2" onsubmit={(e) => { e.preventDefault(); onLoad(); }}>
  <input
    bind:value={url}
    placeholder="Посилання на Google-таблицю (вкладку)"
    class="flex-1 min-w-0 border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-violet-500"
  />
  <button type="submit" disabled={!url.trim() || disabled} class="shrink-0 px-3 py-2 rounded-md text-sm font-medium bg-slate-700 hover:bg-slate-600 text-slate-200 disabled:opacity-50">
    {loading ? 'Завантаження...' : 'Завантажити'}
  </button>
</form>
<p class="text-xs text-slate-500">Таблиця має бути доступна за посиланням. Відкрийте потрібну вкладку і скопіюйте адресу з браузера: у ній є номер вкладки (gid).</p>
