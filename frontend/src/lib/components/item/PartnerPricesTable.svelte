<script lang="ts">
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { itemsApi, type ItemDetail, type PartnerPrice } from '#lib/api/items.ts';
  import type { Partner } from '#lib/api/partners.ts';
  import LinkHealthBadge from '#lib/components/LinkHealthBadge.svelte';
  import { formatDateTime, formatPrice, priceVsRrpClass } from '#lib/format.ts';

  interface Props {
    item: ItemDetail;
    partners: Partner[];
    staleLinkIds: Set<number | null>;
    canEdit: boolean;
    onChange: () => void;
    onChanged: () => Promise<void>;
    onError: (message: string) => void;
  }

  let {
    item,
    partners,
    staleLinkIds,
    canEdit,
    onChange,
    onChanged,
    onError
  }: Props = $props();

  const INPUT_CLASS =
    'w-full px-2 py-1 rounded-sm border border-slate-600 text-xs text-slate-200 bg-slate-800 focus:outline-hidden focus:ring-1 focus:ring-violet-500';

  let editingLinkId = $state<number | null>(null);
  let editUrl = $state('');
  let editArticle = $state('');
  let saving = $state(false);

  let bestPrice = $derived(Math.min(
    ...item.partner_prices.filter((pp) => pp.price !== null && pp.price > 0).map((pp) => pp.price!)
  ));
  let logos = $derived(new Map(partners.map((p) => [p.id, p.logo_url])));

  function startEdit(pp: PartnerPrice) {
    if (!pp.link_id) return;
    editingLinkId = pp.link_id;
    editUrl = pp.partner_url || '';
    editArticle = pp.partner_article || '';
  }

  function cancelEdit() {
    editingLinkId = null;
    editUrl = '';
    editArticle = '';
  }

  async function saveEdit() {
    if (!editingLinkId || !editUrl.trim()) return;
    saving = true;
    try {
      await itemsApi.updateLink(editingLinkId, {
        partner_url: editUrl.trim(),
        partner_article: editArticle.trim(),
      });
      editingLinkId = null;
      await onChanged();
    } catch (e) {
      onError(apiErrorMessage(e, 'Не вдалось оновити посилання'));
    }
    saving = false;
  }

  async function remove(question: string, request: () => Promise<unknown>, failure: string) {
    if (!confirm(question)) return;
    onChange();
    try {
      await request();
      await onChanged();
    } catch (e) {
      onError(apiErrorMessage(e, failure));
    }
  }

  const deleteLink = (linkId: number) =>
    remove('Видалити це посилання?', () => itemsApi.deleteLink(linkId), 'Не вдалось видалити посилання');

  const deletePrice = (partnerId: number) =>
    remove(
      'Видалити ціну цього партнера?',
      () => itemsApi.deletePrice(item.id, partnerId),
      'Не вдалось видалити ціну'
    );
</script>

<div class="bg-slate-900 rounded-lg border border-slate-700 overflow-hidden">
  <table class="w-full text-sm">
    <thead class="bg-slate-800">
      <tr class="border-b border-slate-700 text-left text-slate-400">
        <th class="px-4 py-3 font-medium">Партнер</th>
        <th class="px-4 py-3 font-medium">Артикул</th>
        <th class="px-4 py-3 font-medium text-right">Ціна</th>
        <th class="px-4 py-3 font-medium text-right">Різниця РРЦ</th>
        <th class="px-4 py-3 font-medium">Наявність</th>
        <th class="px-4 py-3 font-medium">Оновлено</th>
        <th class="px-4 py-3 font-medium">Посилання</th>
        <th class="px-4 py-3 font-medium"></th>
      </tr>
    </thead>
    <tbody class="divide-y divide-slate-800">
      {#each item.partner_prices as pp (pp.link_id ?? pp.partner_id)}
        {@const logo = logos.get(pp.partner_id)}
        {@const diff = pp.price && item.rrp_price ? pp.price - item.rrp_price : null}
        {@const diffClass = diff === null ? '' : priceVsRrpClass(pp.price, item.rrp_price)}
        {@const stale = staleLinkIds.has(pp.link_id)}
        {@const isEditing = editingLinkId !== null && editingLinkId === pp.link_id}
        {@const isBest = pp.price !== null && pp.price > 0 && pp.price === bestPrice}
        <tr class="hover:bg-slate-800 transition-colors {stale ? 'animate-pulse bg-violet-900/10' : ''} {isBest ? 'bg-emerald-900/10' : ''}">
          <td class="px-4 py-3">
            <a href="/partners/{pp.partner_slug}" class="flex items-center gap-2 font-medium text-violet-400 hover:underline">
              {#if logo}
                <img src={logo} alt="" class="w-4 h-4 rounded-xs object-contain" />
              {/if}
              {pp.partner_name}
            </a>
          </td>
          <td class="px-4 py-3 font-mono text-sm text-slate-400">
            {#if isEditing}
              <input type="text" bind:value={editArticle} class={INPUT_CLASS} />
            {:else}
              {pp.partner_article || '—'}
            {/if}
          </td>
          <td class="px-4 py-3 text-right font-semibold {diffClass || 'text-green-600'}">
            {#if pp.price !== null}
              <span class="inline-flex items-center gap-1">
                {formatPrice(pp.price)}
                {#if isBest}
                  <span class="inline-flex items-center px-1.5 py-0.5 rounded-sm text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">MIN</span>
                {/if}
              </span>
            {:else}
              —
            {/if}
          </td>
          <td class="px-4 py-3 text-right text-sm">
            {#if diff !== null}
              <span class={diffClass}>{diff > 0 ? '+' : ''}{formatPrice(diff)}</span>
            {:else}
              —
            {/if}
          </td>
          <td class="px-4 py-3">
            <span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium
              {pp.is_available ? 'bg-emerald-900/60 text-emerald-300' : 'bg-red-900/40 text-red-400'}">
              {pp.is_available ? 'В наявності' : 'Немає'}
            </span>
          </td>
          <td class="px-4 py-3 text-xs text-slate-400">
            <div class="flex flex-col items-start gap-1">
              <span>{formatDateTime(pp.last_checked)}</span>
              {#if pp.link_id && pp.health && pp.health !== 'ok'}
                <LinkHealthBadge
                  health={pp.health}
                  lastError={pp.last_error}
                  lastSuccessAt={pp.last_success_at}
                  lastAttemptAt={pp.last_attempt_at}
                  consecutiveFailures={pp.consecutive_failures}
                />
              {/if}
            </div>
          </td>
          <td class="px-4 py-3">
            {#if isEditing}
              <input type="text" bind:value={editUrl} class={INPUT_CLASS} />
            {:else if pp.partner_url}
              <a href={pp.partner_url} target="_blank" rel="noopener noreferrer" class="text-xs text-slate-500 hover:text-violet-400 truncate block max-w-[200px]" title={pp.partner_url}>
                Відкрити →
              </a>
            {/if}
          </td>
          <td class="px-4 py-3 text-right">
            {#if canEdit && pp.link_id}
              {@const linkId = pp.link_id}
              {#if isEditing}
                <div class="flex items-center gap-1 justify-end">
                  <button onclick={saveEdit} disabled={saving || !editUrl.trim()} class="text-xs text-emerald-400 hover:text-emerald-300 disabled:opacity-50">
                    {saving ? '...' : '✓'}
                  </button>
                  <button onclick={cancelEdit} class="text-xs text-slate-500 hover:text-slate-300">✕</button>
                </div>
              {:else}
                <div class="flex items-center gap-2 justify-end">
                  <button onclick={() => startEdit(pp)} class="text-xs text-slate-500 hover:text-violet-400" title="Редагувати">✎</button>
                  <button onclick={() => deleteLink(linkId)} class="text-xs text-red-400 hover:text-red-600" title="Видалити">✕</button>
                </div>
              {/if}
            {:else if canEdit}
              <button onclick={() => deletePrice(pp.partner_id)} class="text-xs text-red-400 hover:text-red-600" title="Видалити ціну">✕</button>
            {/if}
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
