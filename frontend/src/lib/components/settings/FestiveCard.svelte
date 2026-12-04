<script lang="ts">
  import { festiveHidden, festiveOn, festiveSound, ringBells } from '#lib/stores/festive.ts';
  import Card from '#lib/components/ui/Card.svelte';
  import Switch from '#lib/components/ui/Switch.svelte';

  function toggleSound(on: boolean) {
    festiveSound.set(on);
    if (on) ringBells();
  }
</script>

<Card title="Новорічна тема">
  <div class="-mx-3 space-y-1" data-testid="festive-settings">
    <Switch checked={$festiveOn} onchange={(on) => festiveHidden.set(!on)} hint="Сніг, ялинка, гірлянда й Дід Мороз з мішком">
      <span class={$festiveOn ? '' : 'grayscale opacity-50'}>🎄</span>Прикраси
    </Switch>
    <Switch
      checked={$festiveSound}
      disabled={!$festiveOn}
      onchange={toggleSound}
      hint="Дзвіночки, коли Дід Мороз відкриває мішок"
    >
      <span class={$festiveSound ? '' : 'grayscale opacity-50'}>🔔</span>Звук
    </Switch>
  </div>
</Card>
