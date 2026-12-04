<script lang="ts">
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { partnersApi, type Partner } from '#lib/api/partners.ts';
  import Button from '#lib/components/ui/Button.svelte';
  import Input from '#lib/components/ui/Input.svelte';

  interface Props {
    onCreated: (partner: Partner) => void;
    onCancel: () => void;
  }

  let { onCreated, onCancel }: Props = $props();

  let name = $state('');
  let site = $state('');
  let saving = $state(false);
  let error = $state('');

  async function create() {
    if (!name.trim()) return;
    saving = true;
    error = '';
    try {
      const res = await partnersApi.create({
        name: name.trim(),
        web_site: site.trim() || undefined,
      });
      onCreated(res.data);
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось створити партнера');
    }
    saving = false;
  }
</script>

<div class="bg-slate-800 rounded-lg p-3 space-y-2 border border-slate-700">
  <Input bind:value={name} placeholder="Назва партнера *" />
  <Input bind:value={site} placeholder="Сайт (напр. https://ktc.ua)" />
  {#if error}
    <p class="text-xs text-red-400">{error}</p>
  {/if}
  <div class="flex gap-2">
    <Button onclick={create} disabled={saving || !name.trim()} fullWidth>
      {saving ? 'Створення...' : 'Створити та обрати'}
    </Button>
    <button type="button" onclick={onCancel} class="px-3 py-2 rounded-md text-sm text-slate-500 hover:text-slate-300">
      Скасувати
    </button>
  </div>
</div>
