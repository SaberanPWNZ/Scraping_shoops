<script lang="ts">
  const BULBS = 36;
  const COLORS = ['#f43f5e', '#facc15', '#22d3ee', '#4ade80', '#c084fc'];
</script>

<div class="garland" aria-hidden="true">
  <svg class="wire" preserveAspectRatio="none" viewBox="0 0 360 14">
    <path
      d="M0 2 {Array.from({ length: BULBS / 2 }, (_, i) => `Q${i * 20 + 10} 14 ${i * 20 + 20} 2`).join(' ')}"
      fill="none"
      stroke="#334155"
      stroke-width="1.2"
      vector-effect="non-scaling-stroke"
    />
  </svg>
  {#each Array.from({ length: BULBS }, (_, i) => i) as i (i)}
    <span
      class="bulb"
      style:left="{((i + 0.5) / BULBS) * 100}%"
      style:top="{i % 2 === 0 ? 7 : 4}px"
      style:--bulb={COLORS[i % COLORS.length]}
      style:animation-delay="{(i % COLORS.length) * 0.3}s"
    ></span>
  {/each}
</div>

<style>
  .garland {
    position: absolute;
    left: 0;
    right: 0;
    bottom: -14px;
    height: 20px;
    pointer-events: none;
  }
  .wire {
    position: absolute;
    inset: 0 0 6px 0;
    width: 100%;
    height: 14px;
  }
  .bulb {
    position: absolute;
    width: 7px;
    height: 10px;
    margin-left: -3.5px;
    border-radius: 50% 50% 50% 50% / 40% 40% 60% 60%;
    background: var(--bulb);
    box-shadow: 0 0 8px 2px var(--bulb);
    animation: blink 1.5s ease-in-out infinite;
  }
  .bulb::before {
    content: '';
    position: absolute;
    top: -3px;
    left: 1.5px;
    width: 4px;
    height: 3px;
    border-radius: 1px;
    background: #475569;
  }
  @keyframes blink {
    0%,
    100% {
      opacity: 1;
      box-shadow: 0 0 10px 3px var(--bulb);
    }
    50% {
      opacity: 0.35;
      box-shadow: 0 0 2px 0 var(--bulb);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .bulb {
      animation: none;
    }
  }
</style>
