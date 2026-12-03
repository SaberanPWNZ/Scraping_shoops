<script lang="ts">
    import { apiErrorMessage } from '#lib/api/client.ts';
  import Button from '#lib/components/ui/Button.svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import Input from '#lib/components/ui/Input.svelte';

  interface Props {
    onCreate: (data: { name: string; web_site?: string }) => Promise<unknown>;
    onCreated: () => void;
  }

  let { onCreate, onCreated }: Props = $props();

  let name = $state('');
  let webSite = $state('');
  let saving = $state(false);
  let error = $state('');

  async function create() {
    if (!name.trim()) return;
    saving = true;
    error = '';
    try {
      await onCreate({ name: name.trim(), web_site: webSite.trim() || undefined });
      onCreated();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалося створити партнера');
    } finally {
      saving = false;
    }
  }
</script>

<Card title="Новий партнер">
  <form onsubmit={(e) => { e.preventDefault(); create(); }} class="space-y-3">
    <Input bind:value={name} placeholder="Назва партнера *" />
    <Input bind:value={webSite} placeholder="Веб-сайт (необов'язково)" />
    {#if error}
      <p class="text-sm text-red-400">{error}</p>
    {/if}
    <Button type="submit" disabled={saving || !name.trim()} fullWidth>
      {saving ? 'Збереження...' : 'Створити'}
    </Button>
  </form>
</Card>
