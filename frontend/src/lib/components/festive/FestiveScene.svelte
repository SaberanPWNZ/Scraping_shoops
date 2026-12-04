<script lang="ts">
  import ChristmasTree from './ChristmasTree.svelte';
  import FrostGrandfather from './FrostGrandfather.svelte';
  import Snowfall from './Snowfall.svelte';
</script>

<Snowfall />
<div class="hidden lg:block fixed bottom-0 left-2 z-40 w-[150px] h-[213px] pointer-events-none" data-testid="festive-frost">
  <FrostGrandfather />
</div>
<div class="hidden lg:block fixed bottom-0 right-2 z-40 w-[150px] h-[203px] pointer-events-none" data-testid="festive-tree">
  <ChristmasTree />
</div>
