<script lang="ts">
  import { onMount } from 'svelte';
  import { confetti, newYearGreeting } from '#lib/festive.ts';
  import { ringBells } from '#lib/stores/festive.ts';
  import FrostGrandfather from './FrostGrandfather.svelte';

  interface Props {
    ondone: () => void;
  }

  let { ondone }: Props = $props();

  const WELCOME_MS = 2400;
  const SACK_OPENS_MS = 700;
  const uid = $props.id();
  const greeting = newYearGreeting(new Date());
  const pieces = confetti(28, 2026).map((piece, i) => ({ ...piece, kind: i % 4 }));
  let leaving = $state(false);
  let finished = false;

  function finish() {
    if (finished) return;
    finished = true;
    leaving = true;
    setTimeout(ondone, 250);
  }

  onMount(() => {
    const timer = setTimeout(finish, WELCOME_MS);
    const bells = setTimeout(ringBells, SACK_OPENS_MS);
    return () => {
      clearTimeout(timer);
      clearTimeout(bells);
    };
  });
</script>

<div
  class="welcome"
  class:leaving
  role="button"
  tabindex="0"
  aria-label="Пропустити привітання"
  onclick={finish}
  onkeydown={(e) => (e.key === 'Enter' || e.key === ' ' || e.key === 'Escape') && finish()}
  data-testid="festive-welcome"
>
  <div class="scene">
    <div class="frost"><FrostGrandfather /></div>

    <div class="sack-wrap">
      <div class="rays" aria-hidden="true"></div>
      <svg viewBox="0 0 320 320" class="sack" aria-hidden="true">
        <defs>
          <radialGradient id="{uid}-cloth" cx="0.35" cy="0.3" r="0.85">
            <stop offset="0" stop-color="#e3b17a" />
            <stop offset="0.55" stop-color="#a16207" />
            <stop offset="1" stop-color="#5b2e0b" />
          </radialGradient>
          <radialGradient id="{uid}-light">
            <stop offset="0" stop-color="#fffbeb" />
            <stop offset="0.5" stop-color="#fde68a" stop-opacity="0.8" />
            <stop offset="1" stop-color="#facc15" stop-opacity="0" />
          </radialGradient>
        </defs>
        <ellipse cx="160" cy="300" rx="110" ry="12" fill="#020617" opacity="0.5" />
        <path
          d="M110 128 Q60 170 66 236 Q74 300 160 302 Q246 300 254 236 Q260 170 210 128 Z"
          fill="url(#{uid}-cloth)"
        />
        <path d="M100 200 Q120 260 170 280 M220 170 Q236 220 214 268" stroke="#5b2e0b" stroke-width="3" fill="none" opacity="0.45" />
        <ellipse class="glow" cx="160" cy="112" rx="70" ry="34" fill="url(#{uid}-light)" />
        <path class="neck" fill="#8a4b0f" />
        <ellipse class="mouth" cx="160" cy="104" rx="46" ry="10" fill="#2a1405" />
        <g class="rope">
          <path d="M120 128 Q160 140 200 128" stroke="#fde047" stroke-width="6" fill="none" stroke-linecap="round" />
          <path class="loop" pathLength="1" d="M160 134 Q130 150 138 166 Q150 176 160 134" stroke="#fde047" stroke-width="5" fill="none" />
          <path class="loop" pathLength="1" d="M160 134 Q190 150 182 166 Q170 176 160 134" stroke="#fde047" stroke-width="5" fill="none" />
        </g>
      </svg>

      <div class="burst" aria-hidden="true">
        {#each pieces as piece, i (i)}
          <span
            class="piece kind-{piece.kind}"
            style="--x: {piece.x * 1.6}px; --y: {piece.y * 1.7}px; --spin: {piece.spin}deg; --delay: {900 + piece.delay * 0.8}ms; --color: {piece.color}"
          >
            {#if piece.kind === 0}
              <svg viewBox="0 0 24 24" width="26" height="26"
                ><rect x="3" y="9" width="18" height="12" rx="2" fill={piece.color} /><rect x="1" y="6" width="22" height="5" rx="1.5" fill={piece.color} opacity="0.8" /><rect x="10.5" y="6" width="3" height="15" fill="#fde047" /><path d="M12 6 Q7 0 6 5 Q8 7 12 6 Q17 0 18 5 Q16 7 12 6" fill="#fde047" /></svg
              >
            {:else if piece.kind === 1}
              <svg viewBox="0 0 24 24" width="20" height="20"><path d="M12 1 L15 9 L23 9 L16.5 14 L19 22 L12 17 L5 22 L7.5 14 L1 9 L9 9 Z" fill="#fde047" /></svg>
            {:else if piece.kind === 2}
              <span class="flake">❄</span>
            {:else}
              <span class="paper"></span>
            {/if}
          </span>
        {/each}
      </div>
    </div>
  </div>

  <div class="greeting">
    <h2>З поверненням!</h2>
    <p>{greeting}</p>
  </div>
</div>

<style>
  .welcome {
    position: fixed;
    inset: 0;
    z-index: 100;
    display: grid;
    place-content: center;
    justify-items: center;
    gap: 1rem;
    background:
      radial-gradient(60% 50% at 50% 45%, rgb(124 58 237 / 0.35), transparent 70%),
      radial-gradient(40% 40% at 70% 20%, rgb(34 211 238 / 0.18), transparent 70%),
      rgb(5 8 22 / 0.92);
    backdrop-filter: blur(10px);
    cursor: pointer;
    animation: enter 0.3s ease-out both;
    transition:
      opacity 0.25s ease-in,
      scale 0.25s ease-in;
  }
  .welcome.leaving {
    opacity: 0;
    scale: 1.04;
  }
  .scene {
    display: flex;
    align-items: flex-end;
    gap: 0.5rem;
  }
  .frost {
    width: 150px;
    height: 213px;
    animation: rise 0.6s 0.1s cubic-bezier(0.34, 1.56, 0.64, 1) both;
  }
  .frost :global(.bubble) {
    display: none;
  }
  .sack-wrap {
    position: relative;
    width: min(320px, 60vw);
    aspect-ratio: 1;
  }
  .sack {
    position: relative;
    width: 100%;
    height: 100%;
    overflow: visible;
    transform-origin: 50% 95%;
    animation:
      rise 0.6s 0.15s cubic-bezier(0.34, 1.56, 0.64, 1) both,
      jolt 0.5s 0.75s ease-in-out both;
  }
  .rays {
    position: absolute;
    left: 50%;
    top: 33%;
    width: 520px;
    height: 520px;
    translate: -50% -50%;
    border-radius: 50%;
    background: repeating-conic-gradient(from 0deg, rgb(253 230 138 / 0.35) 0deg 8deg, transparent 8deg 24deg);
    mask-image: radial-gradient(circle, black 10%, transparent 65%);
    -webkit-mask-image: radial-gradient(circle, black 10%, transparent 65%);
    scale: 0;
    animation:
      rays-in 0.7s 0.85s cubic-bezier(0.2, 0.8, 0.2, 1) forwards,
      rays-spin 8s 0.85s linear infinite;
  }
  .neck {
    d: path('M118 112 Q160 100 202 112 L208 130 Q160 142 112 130 Z');
    animation: open 0.45s 0.7s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
  }
  .mouth {
    transform-box: fill-box;
    transform-origin: center;
    scale: 0.2 0.2;
    animation: mouth 0.45s 0.7s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
  }
  .glow {
    opacity: 0;
    transform-box: fill-box;
    transform-origin: center;
    animation: glow 1.2s 0.8s ease-out forwards;
  }
  .rope {
    animation: rope-drop 0.4s 0.65s ease-in forwards;
  }
  .loop {
    stroke-dasharray: 1;
    stroke-dashoffset: 0;
    animation: untie 0.35s 0.35s ease-in forwards;
  }

  .burst {
    position: absolute;
    left: 50%;
    top: 32%;
  }
  .piece {
    position: absolute;
    left: -12px;
    top: -12px;
    opacity: 0;
    animation: fly 1.3s var(--delay) cubic-bezier(0.15, 0.75, 0.35, 1) both;
  }
  .flake {
    color: #e0f2fe;
    font-size: 20px;
    text-shadow: 0 0 10px #7dd3fc;
  }
  .paper {
    display: block;
    width: 8px;
    height: 13px;
    border-radius: 2px;
    background: var(--color);
  }

  .greeting {
    text-align: center;
    animation: rise 0.6s 1.05s cubic-bezier(0.34, 1.56, 0.64, 1) both;
  }
  .greeting h2 {
    font-size: clamp(1.8rem, 5vw, 2.6rem);
    font-weight: 900;
    background: linear-gradient(90deg, #f8fafc, #fde68a, #a7f3d0, #c4b5fd, #f8fafc);
    background-size: 300% 100%;
    background-clip: text;
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: shimmer 3s linear infinite;
  }
  .greeting p {
    margin-top: 0.25rem;
    color: #fde68a;
    font-weight: 600;
  }

  @keyframes enter {
    from {
      opacity: 0;
    }
  }
  @keyframes rise {
    from {
      opacity: 0;
      translate: 0 40px;
      scale: 0.9;
    }
  }
  @keyframes jolt {
    30% {
      scale: 1.06 0.92;
    }
    60% {
      scale: 0.96 1.06;
    }
  }
  @keyframes untie {
    to {
      stroke-dashoffset: 1;
    }
  }
  @keyframes rope-drop {
    to {
      opacity: 0;
      translate: 0 40px;
      rotate: 12deg;
    }
  }
  @keyframes open {
    to {
      d: path('M100 104 Q160 74 220 104 L210 130 Q160 142 110 130 Z');
    }
  }
  @keyframes mouth {
    to {
      scale: 1.25 1.6;
    }
  }
  @keyframes glow {
    40% {
      opacity: 1;
      scale: 1.6;
    }
    to {
      opacity: 0.8;
      scale: 1.3;
    }
  }
  @keyframes rays-in {
    to {
      scale: 1;
    }
  }
  @keyframes rays-spin {
    to {
      rotate: 360deg;
    }
  }
  @keyframes fly {
    0% {
      opacity: 0;
      translate: 0 0;
      scale: 0.2;
      rotate: 0deg;
    }
    12% {
      opacity: 1;
    }
    70% {
      opacity: 1;
    }
    100% {
      opacity: 0;
      translate: var(--x) var(--y);
      scale: 1.1;
      rotate: var(--spin);
    }
  }
  @keyframes shimmer {
    to {
      background-position: 300% 0;
    }
  }

  @media (max-width: 640px) {
    .frost {
      width: 90px;
      height: 128px;
    }
  }
</style>
