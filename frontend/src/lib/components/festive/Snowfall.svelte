<script lang="ts">
  import { snowflakes } from '#lib/festive.ts';

  const FLAKES = snowflakes(48);
</script>

<div class="snowfall" aria-hidden="true">
  {#each FLAKES as flake, i (i)}
    <span
      class="flake"
      style:left="{flake.left}%"
      style:font-size="{flake.size}px"
      style:opacity={flake.opacity}
      style:animation-duration="{flake.duration}s"
      style:animation-delay="{flake.delay}s"
    >
      <span class="sway" style:--sway="{flake.sway}px" style:animation-duration="{flake.duration / 3}s">{flake.glyph}</span>
    </span>
  {/each}
</div>

<style>
  .snowfall {
    position: fixed;
    inset: 0;
    z-index: 60;
    pointer-events: none;
    overflow: hidden;
  }
  .flake {
    position: absolute;
    top: -5vh;
    color: #e0f2fe;
    text-shadow: 0 0 6px rgba(186, 230, 253, 0.8);
    animation-name: fall;
    animation-timing-function: linear;
    animation-iteration-count: infinite;
    will-change: transform;
  }
  .sway {
    display: inline-block;
    animation-name: sway;
    animation-timing-function: ease-in-out;
    animation-iteration-count: infinite;
    animation-direction: alternate;
  }
  @keyframes fall {
    to {
      transform: translateY(110vh) rotate(360deg);
    }
  }
  @keyframes sway {
    from {
      transform: translateX(calc(var(--sway) * -1));
    }
    to {
      transform: translateX(var(--sway));
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .snowfall {
      display: none;
    }
  }
</style>
