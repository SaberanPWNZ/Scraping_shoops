<script lang="ts">
  import { onMount, tick } from 'svelte';
  import type { PartnerViolators } from '#lib/dumping.ts';
  import { SPILL_MS, spillKeyframes, spillPlan, trailPath, type Point } from '#lib/festive.ts';

  interface Props {
    violators: PartnerViolators[];
    active: string;
    onpick: (partner: string) => void;
  }

  let { violators, active, onpick }: Props = $props();

  const MAX_GIFTS = 14;
  const PUFFS = [
    { x: 8, y: -14 },
    { x: 16, y: -4 },
    { x: 12, y: 10 },
    { x: 4, y: -22 },
    { x: 20, y: 6 },
  ];

  let stage = $state<HTMLElement>();
  let mouth = $state<SVGCircleElement>();
  let gifts = $state<HTMLButtonElement[]>([]);
  let trails = $state<{ d: string; delay: number }[]>([]);
  let box = $state({ width: 0, height: 0 });
  let run = $state(0);
  let pouring = $state(false);

  let shown = $derived(violators.slice(0, MAX_GIFTS));
  let hidden = $derived(violators.length - shown.length);
  let positions = $derived(violators.reduce((sum, v) => sum + v.items, 0));

  function centre(el: Element, origin: DOMRect): Point {
    const rect = el.getBoundingClientRect();
    return { x: rect.left + rect.width / 2 - origin.left, y: rect.top + rect.height / 2 - origin.top };
  }

  function tone(pct: number): string {
    if (pct <= -15) return 'deep';
    if (pct <= -5) return 'mid';
    return 'light';
  }

  async function pour() {
    await tick();
    if (!stage || !mouth || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const targets = gifts.filter(Boolean);
    targets.forEach((gift) => gift.getAnimations().forEach((a) => a.cancel()));
    const origin = stage.getBoundingClientRect();
    const from = centre(mouth, origin);
    const flights = targets.map((gift, i) => ({ gift, to: centre(gift, origin), plan: spillPlan(i) }));

    box = { width: origin.width, height: origin.height };
    trails = flights.map(({ to, plan }) => ({ d: trailPath(from, to, plan.peak), delay: plan.delay }));
    run += 1;
    pouring = true;

    const landed = flights.map(
      ({ gift, to, plan }) =>
        gift.animate(spillKeyframes({ x: from.x - to.x, y: from.y - to.y }, plan), {
          duration: SPILL_MS,
          delay: plan.delay,
          easing: 'cubic-bezier(0.3, 0.8, 0.45, 1)',
          fill: 'backwards',
        }).finished
    );
    await Promise.allSettled(landed);
    pouring = false;
  }

  onMount(() => {
    pour();
  });
</script>

<section class="sack-stage" bind:this={stage} data-testid="violator-sack" aria-label="Порушники РРЦ">
  <div class="aurora" aria-hidden="true"></div>

  <button
    type="button"
    class="santa"
    class:pouring
    onclick={pour}
    title="Висипати ще раз"
    aria-label="Висипати порушників ще раз"
  >
    <svg viewBox="0 0 220 220" aria-hidden="true">
      <defs>
        <linearGradient id="sack-coat" x1="0" x2="1">
          <stop offset="0" stop-color="#991b1b" />
          <stop offset="0.55" stop-color="#dc2626" />
          <stop offset="1" stop-color="#b91c1c" />
        </linearGradient>
        <radialGradient id="sack-cloth" cx="0.35" cy="0.35" r="0.8">
          <stop offset="0" stop-color="#d4a373" />
          <stop offset="0.6" stop-color="#a16207" />
          <stop offset="1" stop-color="#713f12" />
        </radialGradient>
        <radialGradient id="sack-glow">
          <stop offset="0" stop-color="#fef08a" stop-opacity="0.95" />
          <stop offset="1" stop-color="#facc15" stop-opacity="0" />
        </radialGradient>
        <filter id="sack-goo">
          <feGaussianBlur in="SourceGraphic" stdDeviation="3" result="blur" />
          <feColorMatrix in="blur" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 18 -8" />
        </filter>
        <filter id="sack-shadow" x="-20%" y="-20%" width="140%" height="160%">
          <feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#020617" flood-opacity="0.55" />
        </filter>
      </defs>

      <ellipse cx="92" cy="212" rx="62" ry="6" fill="#020617" opacity="0.45" />

      <g filter="url(#sack-shadow)">
        <g class="body">
          <path d="M44 210 L62 118 Q84 104 106 118 L126 210 Z" fill="url(#sack-coat)" />
          <path d="M42 200 Q85 210 128 200 L130 212 Q85 222 40 212 Z" fill="#f8fafc" />
          <rect x="80" y="126" width="10" height="80" fill="#f8fafc" />
          <path d="M58 158 Q85 166 112 158 L113 166 Q85 174 57 166 Z" fill="#facc15" />

          <circle cx="84" cy="84" r="19" fill="#fcd9b6" />
          <circle cx="73" cy="90" r="4.5" fill="#fb7185" opacity="0.45" />
          <circle cx="96" cy="90" r="4.5" fill="#fb7185" opacity="0.45" />
          <g class="eyes">
            <path d="M75 81 Q78 78 81 81" stroke="#1e293b" stroke-width="2" fill="none" stroke-linecap="round" />
            <path d="M88 81 Q91 78 94 81" stroke="#1e293b" stroke-width="2" fill="none" stroke-linecap="round" />
          </g>
          <path d="M64 88 Q60 132 84 162 Q108 132 104 88 Q96 100 84 99 Q72 100 64 88 Z" fill="#f8fafc" />
          <ellipse cx="77" cy="95" rx="8" ry="4" fill="#f8fafc" transform="rotate(-12 77 95)" />
          <ellipse cx="91" cy="95" rx="8" ry="4" fill="#f8fafc" transform="rotate(12 91 95)" />
          <circle cx="84" cy="91" r="4" fill="#f87171" />
          <path d="M62 74 Q64 42 84 40 Q104 42 106 74 Z" fill="url(#sack-coat)" />
          <rect x="60" y="67" width="48" height="12" rx="6" fill="#f8fafc" />
          <circle cx="84" cy="50" r="2.2" fill="#bae6fd" />
        </g>

        <g class="sack">
          <path class="arm" d="M66 124 Q74 150 104 150" stroke="#b91c1c" stroke-width="13" stroke-linecap="round" fill="none" />
          <path
            d="M96 160 Q78 120 112 92 Q146 66 184 62 L196 88 Q176 100 162 126 Q146 158 120 166 Q102 170 96 160 Z"
            fill="url(#sack-cloth)"
          />
          <path d="M116 152 Q130 120 168 96" stroke="#713f12" stroke-width="2" fill="none" opacity="0.5" />
          <ellipse cx="190" cy="75" rx="7" ry="14" fill="#422006" transform="rotate(-20 190 75)" />
          <path d="M178 62 Q184 78 188 92" stroke="#fde047" stroke-width="3" fill="none" stroke-linecap="round" />
          <circle class="mouth-glow" cx="192" cy="74" r="20" fill="url(#sack-glow)" />
          <circle bind:this={mouth} cx="194" cy="74" r="1" fill="none" />
          <path class="arm" d="M100 122 Q132 116 156 104" stroke="#b91c1c" stroke-width="13" stroke-linecap="round" fill="none" />
          <circle cx="104" cy="150" r="7" fill="#7f1d1d" />
          <circle cx="158" cy="103" r="7" fill="#7f1d1d" />

          <g class="puffs" filter="url(#sack-goo)">
            {#each PUFFS as puff, i (i)}
              <circle
                class="puff"
                cx="194"
                cy="74"
                r={4 + (i % 3)}
                fill="#f1f5f9"
                style="--dx: {puff.x}px; --dy: {puff.y}px; --delay: {i * 90}ms"
              />
            {/each}
          </g>
        </g>
      </g>
    </svg>
  </button>

  <div class="pile">
    <header>
      <h2>Дід Мороз висипав порушників РРЦ</h2>
      <p>
        Магазинів: <b>{violators.length}</b> · позицій нижче РРЦ: <b>{positions}</b>. Клікніть подарунок, щоб
        відфільтрувати таблицю.
      </p>
    </header>

    <div class="gifts">
      {#each shown as violator, i (violator.partner)}
        <button
          type="button"
          bind:this={gifts[i]}
          class="gift {tone(violator.worstPct)}"
          class:active={active === violator.partner}
          aria-pressed={active === violator.partner}
          onclick={() => onpick(violator.partner)}
          data-testid="violator-gift"
        >
          <span class="ribbon" aria-hidden="true"></span>
          <span class="name">{violator.partner}</span>
          <span class="count">{violator.items}</span>
          <span class="pct">−{Math.abs(Math.round(violator.worstPct))}%</span>
        </button>
      {/each}
      {#if hidden > 0}
        <span class="more">і ще {hidden}</span>
      {/if}
    </div>
  </div>

  {#key run}
    {#if trails.length}
      <svg class="trails" viewBox="0 0 {box.width} {box.height}" aria-hidden="true">
        <defs>
          <linearGradient id="trail-ink" x1="0" x2="1">
            <stop offset="0" stop-color="#fde68a" stop-opacity="0" />
            <stop offset="0.6" stop-color="#fde68a" />
            <stop offset="1" stop-color="#ffffff" />
          </linearGradient>
          <filter id="trail-glow" x="-10%" y="-50%" width="120%" height="200%">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        {#each trails as trail, i (i)}
          <path
            class="trail"
            d={trail.d}
            pathLength="1"
            stroke="url(#trail-ink)"
            filter="url(#trail-glow)"
            style="--delay: {trail.delay}ms; --flight: {SPILL_MS * 0.82}ms"
          />
        {/each}
      </svg>
    {/if}
  {/key}
</section>

<style>
  @property --aurora-turn {
    syntax: '<angle>';
    inherits: false;
    initial-value: 0deg;
  }

  .sack-stage {
    position: relative;
    isolation: isolate;
    display: grid;
    grid-template-columns: clamp(120px, 22vw, 200px) 1fr;
    align-items: end;
    gap: 1rem;
    min-height: 220px;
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

  .santa {
    align-self: end;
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
  .santa svg {
    display: block;
    width: 100%;
    height: auto;
    overflow: visible;
  }
  .body {
    transform-origin: 85px 210px;
    animation: breathe 4s ease-in-out infinite;
  }
  .eyes {
    transform-box: fill-box;
    transform-origin: center;
    animation: blink 5s infinite;
  }
  .sack {
    transform-box: view-box;
    transform-origin: 100px 150px;
    transition: rotate 0.5s cubic-bezier(0.34, 1.56, 0.64, 1);
  }
  .pouring .sack {
    rotate: 14deg;
    animation: shake 0.28s ease-in-out infinite;
  }
  .mouth-glow {
    opacity: 0;
    transform-box: fill-box;
    transform-origin: center;
    transition: opacity 0.4s;
  }
  .pouring .mouth-glow {
    opacity: 1;
    animation: glow 0.9s ease-in-out infinite alternate;
  }
  .puff {
    opacity: 0;
  }
  .pouring .puff {
    animation: puff 0.9s var(--delay) ease-out infinite;
  }

  .pile {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 0.75rem;
    min-width: 0;
    height: 100%;
  }
  .pile h2 {
    font-size: 1.05rem;
    font-weight: 700;
    color: #f8fafc;
    text-wrap: balance;
  }
  .pile p {
    font-size: 0.8rem;
    color: #94a3b8;
    text-wrap: pretty;
  }
  .pile b {
    color: #fde68a;
  }
  .gifts {
    display: flex;
    flex-wrap: wrap-reverse;
    align-content: flex-start;
    gap: 0.5rem;
  }

  .gift {
    --gift: #dc2626;
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.4rem 0.65rem 0.4rem 0.9rem;
    border-radius: 0.6rem;
    border: 1px solid color-mix(in oklab, var(--gift) 60%, white 10%);
    background: linear-gradient(135deg, color-mix(in oklab, var(--gift) 85%, white 15%), color-mix(in oklab, var(--gift) 70%, black 30%));
    box-shadow:
      0 8px 18px -8px color-mix(in oklab, var(--gift) 80%, black),
      inset 0 1px 0 rgb(255 255 255 / 0.25);
    color: #fff;
    font-size: 0.8rem;
    font-weight: 600;
    cursor: pointer;
    transition:
      translate 0.25s cubic-bezier(0.34, 1.56, 0.64, 1),
      box-shadow 0.25s;
  }
  .gift:hover,
  .gift:focus-visible {
    translate: 0 -3px;
    box-shadow:
      0 14px 24px -10px color-mix(in oklab, var(--gift) 90%, black),
      inset 0 1px 0 rgb(255 255 255 / 0.3);
    outline: none;
  }
  .gift.active {
    outline: 2px solid #fde68a;
    outline-offset: 2px;
  }
  .gift.mid {
    --gift: #ea580c;
  }
  .gift.light {
    --gift: #ca8a04;
  }
  .ribbon {
    position: absolute;
    inset-block: 0;
    left: 0.35rem;
    width: 0.2rem;
    border-radius: 999px;
    background: linear-gradient(#fef9c3, #facc15);
  }
  .name {
    max-width: 14rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .count {
    min-width: 1.4rem;
    padding: 0 0.35rem;
    border-radius: 999px;
    background: rgb(255 255 255 / 0.9);
    color: var(--gift);
    font-size: 0.7rem;
    text-align: center;
  }
  .pct {
    font-size: 0.7rem;
    font-variant-numeric: tabular-nums;
    opacity: 0.85;
  }
  .more {
    align-self: center;
    font-size: 0.75rem;
    color: #94a3b8;
  }

  .trails {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    overflow: visible;
    pointer-events: none;
  }
  .trail {
    fill: none;
    stroke-width: 3;
    stroke-linecap: round;
    stroke-dasharray: 0.22 1.3;
    stroke-dashoffset: 0.22;
    animation: comet var(--flight) var(--delay) cubic-bezier(0.3, 0.8, 0.45, 1) both;
  }

  @keyframes aurora {
    to {
      --aurora-turn: 360deg;
    }
  }
  @keyframes breathe {
    50% {
      scale: 1 1.015;
    }
  }
  @keyframes blink {
    0%,
    94%,
    100% {
      scale: 1 1;
    }
    97% {
      scale: 1 0.1;
    }
  }
  @keyframes shake {
    50% {
      translate: 1.5px -1px;
    }
  }
  @keyframes glow {
    from {
      scale: 0.8;
    }
    to {
      scale: 1.25;
    }
  }
  @keyframes puff {
    0% {
      opacity: 0.9;
      translate: 0 0;
      scale: 0.4;
    }
    100% {
      opacity: 0;
      translate: var(--dx) var(--dy);
      scale: 1.4;
    }
  }
  @keyframes comet {
    0% {
      stroke-dashoffset: 0.22;
      opacity: 1;
    }
    85% {
      opacity: 1;
    }
    100% {
      stroke-dashoffset: -1;
      opacity: 0;
    }
  }

  @media (max-width: 640px) {
    .sack-stage {
      grid-template-columns: 1fr;
      min-height: 0;
      padding: 0.75rem;
    }
    .santa {
      position: absolute;
      top: 0.5rem;
      right: 0.5rem;
      z-index: 1;
      width: 84px;
      scale: -1 1;
    }
    .pile header {
      padding-right: 88px;
      min-height: 84px;
    }
    .gift {
      padding-block: 0.3rem;
      font-size: 0.75rem;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .aurora,
    .body,
    .eyes,
    .pouring .sack,
    .pouring .mouth-glow,
    .pouring .puff,
    .trail {
      animation: none;
    }
    .trail {
      display: none;
    }
  }
</style>
