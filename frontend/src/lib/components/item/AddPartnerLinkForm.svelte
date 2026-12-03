<script lang="ts">
  import { untrack } from 'svelte';
  import { apiErrorMessage } from '#lib/api/client.ts';
  import { itemsApi } from '#lib/api/items.ts';
  import { partnersApi, type Partner, type PartnerResolve } from '#lib/api/partners.ts';
  import Button from '#lib/components/ui/Button.svelte';
  import Card from '#lib/components/ui/Card.svelte';
  import Input from '#lib/components/ui/Input.svelte';
  import { SEARCH_DEBOUNCE_MS } from '#lib/config.ts';
  import { linkHint } from '#lib/partnerDomains.ts';
  import { onDestroy } from 'svelte';

  interface Props {
    itemId: number;
    partners: Partner[];
    onAdded: () => Promise<void>;
  }

  let { itemId, partners = $bindable(), onAdded }: Props = $props();

  let partnerId = $state<number | ''>('');
  let url = $state('');
  let article = $state('');
  let saving = $state(false);
  let error = $state('');

  let creatingPartner = $state(false);
  let partnerName = $state('');
  let partnerSite = $state('');
  let partnerSaving = $state(false);
  let partnerError = $state('');

  let resolved = $state<PartnerResolve | null>(null);
  let resolveTimer: ReturnType<typeof setTimeout> | undefined;
  let resolveSeq = 0;


  function scheduleResolve(target: string) {
    clearTimeout(resolveTimer);
    const seq = ++resolveSeq;
    if (!target) {
      resolved = null;
      return;
    }
    resolveTimer = setTimeout(async () => {
      try {
        const res = await partnersApi.resolve(target);
        if (seq !== resolveSeq) return;
        resolved = res.data;
        if (partnerId === '' && res.data.partner) partnerId = res.data.partner.id;
      } catch {
        if (seq === resolveSeq) resolved = null;
      }
    }, SEARCH_DEBOUNCE_MS);
  }

  onDestroy(() => clearTimeout(resolveTimer));

  async function addLink() {
    if (!partnerId || !validUrl) return;
    saving = true;
    error = '';
    try {
      await itemsApi.addLink(Number(partnerId), {
        item_id: itemId,
        partner_url: url.trim(),
        partner_article: article.trim() || undefined,
      });
      partnerId = '';
      url = '';
      article = '';
      await onAdded();
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось додати посилання');
    }
    saving = false;
  }

  function closeNewPartner() {
    creatingPartner = false;
    partnerName = '';
    partnerSite = '';
  }

  async function createPartner() {
    if (!partnerName.trim()) return;
    partnerSaving = true;
    partnerError = '';
    try {
      const res = await partnersApi.create({
        name: partnerName.trim(),
        web_site: partnerSite.trim() || undefined,
      });
      partners = [...partners, res.data].sort((a, b) => a.name.localeCompare(b.name));
      partnerId = res.data.id;
      closeNewPartner();
    } catch (e) {
      partnerError = apiErrorMessage(e, 'Не вдалось створити партнера');
    }
    partnerSaving = false;
  }
  let validUrl = $derived(/^https?:\/\/.+/.test(url.trim()));
  $effect(() => {
    const target = validUrl ? url.trim() : '';
    untrack(() => scheduleResolve(target));
  });
  let hint = $derived(linkHint(resolved, partnerId));
</script>

<Card title="Додати посилання партнера">
  <div class="space-y-3">
    <div class="flex gap-2">
      <select
        bind:value={partnerId}
        class="flex-1 border border-slate-700 rounded-md px-3 py-2 text-sm bg-slate-800 text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-violet-500"
      >
        <option value="">Оберіть партнера...</option>
        {#each partners as partner (partner.id)}
          <option value={partner.id}>{partner.name}</option>
        {/each}
      </select>
      <button
        type="button"
        onclick={() => { creatingPartner = !creatingPartner; partnerError = ''; }}
        class="shrink-0 px-3 py-2 rounded-md text-sm font-medium border border-slate-700 text-slate-400 hover:bg-slate-800 transition-colors"
        title="Створити нового партнера"
      >+ Новий</button>
    </div>

    {#if creatingPartner}
      <div class="bg-slate-800 rounded-lg p-3 space-y-2 border border-slate-700">
        <Input bind:value={partnerName} placeholder="Назва партнера *" />
        <Input bind:value={partnerSite} placeholder="Сайт (напр. https://ktc.ua)" />
        {#if partnerError}
          <p class="text-xs text-red-400">{partnerError}</p>
        {/if}
        <div class="flex gap-2">
          <Button onclick={createPartner} disabled={partnerSaving || !partnerName.trim()} fullWidth>
            {partnerSaving ? 'Створення...' : 'Створити та обрати'}
          </Button>
          <button type="button" onclick={closeNewPartner} class="px-3 py-2 rounded-md text-sm text-slate-500 hover:text-slate-300">
            Скасувати
          </button>
        </div>
      </div>
    {/if}

    <Input bind:value={url} placeholder="URL товару на сайті партнера *" />
    <Input bind:value={article} placeholder="Артикул партнера (необов'язково)" />
    {#if url.trim() && !validUrl}
      <p class="text-sm text-slate-500">URL має починатися з http:// або https://</p>
    {/if}
    {#if hint?.kind === 'mismatch'}
      <div class="flex items-center justify-between gap-2 text-sm text-amber-300 bg-amber-900/20 border border-amber-800/50 rounded-md px-3 py-2" data-testid="link-hint">
        <span>Це посилання магазину {hint.owner.name}</span>
        <button type="button" class="shrink-0 underline hover:text-amber-200" onclick={() => hint?.kind === 'mismatch' && (partnerId = hint.owner.id)}>
          Обрати {hint.owner.name}
        </button>
      </div>
    {:else if hint?.kind === 'unknown'}
      <p class="text-sm text-slate-400" data-testid="link-hint">
        Домен {hint.domain} ще не прив'язаний до магазину. Його приймуть, якщо він містить назву обраного магазину.
      </p>
    {/if}
    {#if error}
      <p class="text-sm text-red-400">{error}</p>
    {/if}
    <Button onclick={addLink} disabled={saving || !partnerId || !validUrl} fullWidth>
      {saving ? 'Зберігається...' : 'Додати посилання'}
    </Button>
  </div>
</Card>
