<script lang="ts">
  import { goto } from '$app/navigation';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { itemsApi } from '#lib/api/items.ts';

  interface Props {
    itemId: number;
    onError: (message: string) => void;
  }

  let { itemId, onError }: Props = $props();

  let deleting = $state(false);

  async function remove() {
    if (!confirm('Видалити цей товар? Всі посилання та ціни також будуть видалені.')) return;
    deleting = true;
    try {
      await itemsApi.delete(itemId);
      goto('/items');
    } catch (e) {
      onError(apiErrorMessage(e, 'Не вдалось видалити товар'));
      deleting = false;
    }
  }
</script>

<button
  onclick={remove}
  disabled={deleting}
  class="shrink-0 px-3 py-1.5 rounded-md text-xs font-medium bg-red-900/40 text-red-400 hover:bg-red-900/60 border border-red-800 transition-colors disabled:opacity-50"
>
  {deleting ? 'Видалення...' : 'Видалити товар'}
</button>
