<script lang="ts">
  import { confetti } from '#lib/festive.ts';
  import FestiveStage from './FestiveStage.svelte';
  import FrostGrandfather from './FrostGrandfather.svelte';

  interface Props {
    title: string;
    text: string;
  }

  let { title, text }: Props = $props();

  const pieces = confetti(36);
  const SWIRL = 10;
  let burst = $state(0);
</script>

<FestiveStage label={title} testid="happy-frost">
  <div class="layout">
    <button
      type="button"
      class="santa"
      onclick={() => (burst += 1)}
      title="Ще конфеті"
      aria-label="Ще конфеті"
    >
      <span class="orbit" aria-hidden="true">
        <span class="swirl">
          {#each Array.from({ length: SWIRL }, (_, i) => i) as i (i)}
            <span class="flake" style="--i: {i}; --n: {SWIRL}">{i % 2 ? '❄' : '❅'}</span>
          {/each}
        </span>
      </span>
      <span class="figure">
        <FrostGrandfather />
      </span>
    </button>

    <div class="message">
      <h2>{title}</h2>
      <p>{text}</p>
    </div>
  </div>

  <div class="popper" aria-hidden="true">
    <svg viewBox="0 0 40 40">
      <path d="M6 36 L20 8 L32 22 Z" fill="#c084fc" />
      <path d="M11 26 L25 14 M8 32 L29 18" stroke="#fde68a" stroke-width="2.5" stroke-linecap="round" />
    </svg>
    {#key burst}
      {#each pieces as piece, i (i)}
        <span
          class="piece"
          class:round={piece.round}
          style="--x: {piece.x}px; --y: {piece.y}px; --spin: {piece.spin}deg; --delay: {piece.delay}ms; --color: {piece.color}"
        ><span class="paper"></span></span>
      {/each}
    {/key}
  </div>
</FestiveStage>

<style>
  @property --orbit {
    syntax: '<angle>';
    inherits: true;
    initial-value: 0deg;
  }

  .layout {
    display: grid;
    grid-template-columns: clamp(110px, 16vw, 150px) 1fr;
    align-items: center;
    gap: 1.5rem;
    min-height: 190px;
  }
  .santa {
    position: relative;
    align-self: end;
    height: 180px;
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
  }
  .santa:focus-visible {
    outline: 2px solid #a78bfa;
    outline-offset: 4px;
    border-radius: 0.75rem;
  }
  .figure {
    position: absolute;
    inset: 22px 0 0;
    z-index: 2;
  }
  .orbit {
    position: absolute;
    left: 50%;
    top: 60%;
    width: 0;
    height: 0;
  }
  .swirl {
    position: absolute;
    inset: 0;
    animation: swirl 9s linear infinite;
  }
  .flake {
    --a: calc(var(--orbit) + var(--i) * 360deg / var(--n));
    position: absolute;
    left: -6px;
    top: -8px;
    color: #e0f2fe;
    font-size: 14px;
    text-shadow: 0 0 8px #7dd3fc;
    translate: calc(cos(var(--a)) * 78px) calc(sin(var(--a)) * 20px);
    scale: calc(0.8 + sin(var(--a)) * 0.35);
    opacity: calc(0.65 + sin(var(--a)) * 0.35);
    z-index: calc(1 + round(sin(var(--a)) + 1));
  }
  .message h2 {
    font-size: 1.15rem;
    font-weight: 800;
    color: #f8fafc;
    text-wrap: balance;
    background: linear-gradient(90deg, #f8fafc, #fde68a, #a7f3d0, #f8fafc);
    background-size: 300% 100%;
    background-clip: text;
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: shimmer 6s linear infinite;
  }
  .message p {
    margin-top: 0.35rem;
    font-size: 0.85rem;
    color: #94a3b8;
    text-wrap: pretty;
  }

  .popper {
    position: absolute;
    right: 12%;
    bottom: 6px;
    width: 34px;
    height: 34px;
    rotate: 20deg;
  }
  .popper svg {
    width: 100%;
    height: 100%;
  }
  .piece {
    position: absolute;
    left: 20px;
    top: 8px;
    opacity: 0;
    rotate: -20deg;
    animation: confetti 2.8s var(--delay) cubic-bezier(0.2, 0.7, 0.4, 1) infinite;
  }
  .paper {
    display: block;
    width: 7px;
    height: 11px;
    border-radius: 1.5px;
    background: var(--color);
    animation: flutter 0.45s ease-in-out infinite alternate;
  }
  .round .paper {
    width: 7px;
    height: 7px;
    border-radius: 50%;
  }

  @keyframes swirl {
    to {
      --orbit: 360deg;
    }
  }
  @keyframes shimmer {
    to {
      background-position: 300% 0;
    }
  }
  @keyframes confetti {
    0% {
      opacity: 0;
      translate: 0 0;
      scale: 0.3;
    }
    6% {
      opacity: 1;
    }
    45% {
      translate: var(--x) var(--y);
      scale: 1;
    }
    85% {
      opacity: 1;
    }
    100% {
      opacity: 0;
      translate: calc(var(--x) * 1.2) calc(var(--y) + 150px);
      transform: rotate(var(--spin));
    }
  }
  @keyframes flutter {
    to {
      transform: rotateX(75deg) rotateY(25deg);
    }
  }

  @media (max-width: 640px) {
    .layout {
      grid-template-columns: 96px 1fr;
      gap: 0.75rem;
      min-height: 150px;
    }
    .santa {
      height: 140px;
    }
    .orbit,
    .figure :global(.bubble) {
      display: none;
    }
    .popper {
      right: 8%;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .swirl,
    .message h2,
    .paper {
      animation: none;
    }
    .piece {
      display: none;
    }
  }
</style>
