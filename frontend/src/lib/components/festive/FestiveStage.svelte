<script lang="ts">
  import type { Snippet } from 'svelte';

  interface Props {
    label: string;
    testid: string;
    stage?: HTMLElement;
    children: Snippet;
  }

  let { label, testid, stage = $bindable(), children }: Props = $props();
</script>

<section class="festive-stage" bind:this={stage} data-testid={testid} aria-label={label}>
  <div class="aurora" aria-hidden="true"></div>
  {@render children()}
</section>

<style>
  @property --aurora-turn {
    syntax: '<angle>';
    inherits: false;
    initial-value: 0deg;
  }

  .festive-stage {
    position: relative;
    isolation: isolate;
    margin-bottom: 1.5rem;
    padding: 1rem 1.25rem 0.75rem;
    overflow: hidden;
    border-radius: 1rem;
    border: 1px solid color-mix(in oklab, #a78bfa 25%, transparent);
    background: linear-gradient(160deg, #0b1026 0%, #111a3a 55%, #1e1b4b 100%);
  }
  .aurora {
    position: absolute;
    inset: -40%;
    z-index: -1;
    background: conic-gradient(
      from var(--aurora-turn),
      transparent 0deg,
      color-mix(in oklab, #22d3ee 30%, transparent) 60deg,
      transparent 120deg,
      color-mix(in oklab, #a78bfa 35%, transparent) 200deg,
      transparent 260deg,
      color-mix(in oklab, #34d399 25%, transparent) 320deg,
      transparent 360deg
    );
    filter: blur(48px);
    opacity: 0.55;
    animation: aurora 18s linear infinite;
  }
  @keyframes aurora {
    to {
      --aurora-turn: 360deg;
    }
  }
  @media (max-width: 640px) {
    .festive-stage {
      padding: 0.75rem;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .aurora {
      animation: none;
    }
  }
</style>
