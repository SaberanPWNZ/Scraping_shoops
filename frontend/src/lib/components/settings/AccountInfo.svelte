<script lang="ts">
  import type { UserProfile } from '#lib/api/users.ts';
  import Card from '#lib/components/ui/Card.svelte';
  import { roleLabel } from '#lib/users.ts';

  interface Props {
    user: UserProfile;
  }

  let { user }: Props = $props();
</script>

<Card title="Інформація">
  <div class="space-y-2 text-sm text-slate-400">
    <div class="flex justify-between">
      <span>Зареєстровано:</span>
      <span class="text-slate-200">{new Date(user.created_at).toLocaleDateString('uk-UA')}</span>
    </div>
    {#if user.last_login}
      <div class="flex justify-between">
        <span>Останній вхід:</span>
        <span class="text-slate-200">{new Date(user.last_login).toLocaleString('uk-UA')}</span>
      </div>
    {/if}
    <div class="flex justify-between">
      <span>Роль:</span>
      <span class="text-slate-200">{roleLabel(user)}</span>
    </div>
  </div>
</Card>
