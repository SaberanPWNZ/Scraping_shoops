<script lang="ts">
  import { untrack } from 'svelte';

  import { apiErrorMessage } from '#lib/api/client.ts';
  import { partnersApi, type PartnerDomain } from '#lib/api/partners.ts';
  import Card from '#lib/components/ui/Card.svelte';

  interface Props {
    partnerId: number;
    canEdit: boolean;
  }

  let { partnerId, canEdit }: Props = $props();

  let domains = $state<PartnerDomain[]>([]);
  let loading = $state(true);
  let newDomain = $state('');
  let saving = $state(false);
  let error = $state('');


  async function load(id: number) {
    loading = true;
    error = '';
    try {
      domains = (await partnersApi.domains(id)).data;
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось завантажити домени');
    }
    loading = false;
  }

  async function add() {
    if (!newDomain.trim()) return;
    saving = true;
    error = '';
    try {
      const res = await partnersApi.addDomain(partnerId, newDomain.trim());
      domains = [...domains, res.data].sort((a, b) => a.domain.localeCompare(b.domain));
      newDomain = '';
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось додати домен');
    }
    saving = false;
  }

  async function remove(domain: PartnerDomain) {
    if (!confirm(`Видалити домен ${domain.domain}? Нові посилання з нього не прийматимуться.`)) return;
    error = '';
    try {
      await partnersApi.deleteDomain(partnerId, domain.id);
      domains = domains.filter((d) => d.id !== domain.id);
    } catch (e) {
      error = apiErrorMessage(e, 'Не вдалось видалити домен');
    }
  }
  $effect(() => {
    const id = partnerId;
    untrack(() => load(id));
  });
</script>

<Card title="Домени">
  <p class="text-xs text-slate-500 mb-3">
    Посилання приймаються лише з цих доменів або з домену, що містить назву магазину. Такий домен додається сюди автоматично.
  </p>
  {#if loading}
    <p class="text-sm text-slate-500">Завантаження...</p>
  {:else}
    <div class="flex flex-wrap gap-2" data-testid="partner-domains">
      {#each domains as domain (domain.id)}
        <span class="inline-flex items-center gap-1.5 pl-2.5 pr-1.5 py-1 rounded-md bg-slate-800 border border-slate-700 text-sm text-slate-200">
          {domain.domain}
          {#if canEdit}
            <button
              type="button"
              onclick={() => remove(domain)}
              class="w-5 h-5 rounded-sm text-slate-500 hover:text-red-400 hover:bg-slate-700"
              title="Видалити домен"
              aria-label="Видалити домен {domain.domain}"
            >×</button>
          {/if}
        </span>
      {:else}
        <span class="text-sm text-slate-500">Доменів ще немає</span>
      {/each}
    </div>
  {/if}
  {#if canEdit}
    <form class="flex gap-2 mt-3" onsubmit={(e) => { e.preventDefault(); add(); }}>
      <input
        bind:value={newDomain}
        placeholder="example.com.ua"
        class="flex-1 min-w-0 border border-slate-700 rounded-md px-3 py-1.5 text-sm bg-slate-800 text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-violet-500"
      />
      <button
        type="submit"
        disabled={saving || !newDomain.trim()}
        class="shrink-0 px-3 py-1.5 rounded-md text-sm font-medium bg-violet-600 text-white hover:bg-violet-700 disabled:opacity-50"
      >{saving ? 'Додаємо...' : 'Додати'}</button>
    </form>
  {/if}
  {#if error}
    <p class="text-xs text-red-400 mt-2">{error}</p>
  {/if}
</Card>
