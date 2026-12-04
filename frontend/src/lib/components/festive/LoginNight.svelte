<script lang="ts">
  import { stars } from '#lib/festive.ts';

  const uid = $props.id();
  const W = 1440;
  const H = 900;
  const SKY = stars(90, W, 560);
  const FIRS = [
    { x: 150, y: 690, s: 1.1 },
    { x: 215, y: 705, s: 0.8 },
    { x: 1080, y: 672, s: 1.25 },
    { x: 1150, y: 690, s: 0.9 },
    { x: 1215, y: 700, s: 0.7 },
    { x: 1330, y: 660, s: 1 },
  ];
</script>

<div class="night" aria-hidden="true" data-testid="login-night">
  <div class="aurora"></div>
  <svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMax slice">
    <defs>
      <radialGradient id="{uid}-halo">
        <stop offset="0.45" stop-color="#fef9c3" stop-opacity="0.35" />
        <stop offset="1" stop-color="#fef9c3" stop-opacity="0" />
      </radialGradient>
      <radialGradient id="{uid}-moon" cx="0.4" cy="0.35" r="0.75">
        <stop offset="0" stop-color="#fffbeb" />
        <stop offset="0.7" stop-color="#fde68a" />
        <stop offset="1" stop-color="#facc15" />
      </radialGradient>
      <mask id="{uid}-crescent">
        <rect width={W} height={H} fill="white" />
        <circle cx="958" cy="196" r="100" fill="black" />
      </mask>
      <linearGradient id="{uid}-far" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#c7d2fe" />
        <stop offset="1" stop-color="#6366f1" stop-opacity="0.5" />
      </linearGradient>
      <linearGradient id="{uid}-near" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#f8fafc" />
        <stop offset="1" stop-color="#cbd5e1" />
      </linearGradient>
      <filter id="{uid}-glow" x="-50%" y="-50%" width="200%" height="200%">
        <feGaussianBlur stdDeviation="6" result="blur" />
        <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
      </filter>
    </defs>

    <g class="stars">
      {#each SKY as star, i (i)}
        <circle
          cx={star.x}
          cy={star.y}
          r={star.r}
          style="animation-delay: {star.delay}s; animation-duration: {star.duration}s"
        />
      {/each}
    </g>

    <path class="shooting" pathLength="1" d="M280 90 Q420 130 560 220" />

    <g class="moon">
      <circle cx="915" cy="225" r="190" fill="url(#{uid}-halo)" />
      <g mask="url(#{uid}-crescent)" filter="url(#{uid}-glow)">
        <circle cx="915" cy="225" r="105" fill="url(#{uid}-moon)" />
        <circle cx="872" cy="200" r="13" fill="#eab308" opacity="0.25" />
        <circle cx="850" cy="258" r="8" fill="#eab308" opacity="0.2" />
        <circle cx="892" cy="295" r="6" fill="#eab308" opacity="0.2" />
      </g>
    </g>

    <g class="sleigh">
      <path
        d="M0 18 Q4 26 16 26 L44 26 Q50 26 52 20 M8 18 L40 18 L44 8 L34 8 L30 14 L12 14 Z M24 10 Q26 2 32 4 Q30 8 28 12 M52 20 L92 12 M64 16 Q66 8 74 8 L80 4 L82 8 L86 6 L84 12 Q80 14 74 14 L72 20 M70 20 L68 26 M78 14 L80 22 M92 12 Q94 4 102 4 L108 0 L110 4 L114 2 L112 8 Q108 10 102 10 L100 16 M98 14 L96 20 M106 10 L108 18"
        fill="#0b1026"
        stroke="#0b1026"
        stroke-width="2.5"
        stroke-linejoin="round"
      />
    </g>

    <path
      d="M0 640 Q180 560 380 610 Q560 655 720 600 Q900 540 1100 600 Q1280 650 1440 590 L1440 900 L0 900 Z"
      fill="url(#{uid}-far)"
      opacity="0.35"
    />

    {#each FIRS as fir, i (i)}
      <g transform="translate({fir.x} {fir.y}) scale({fir.s})">
        <path d="M0 -90 L-26 -40 L-14 -40 L-34 0 L34 0 L14 -40 L26 -40 Z" fill="#0f2a3d" />
        <path d="M0 -90 L-12 -66 L12 -66 Z M-22 -40 L22 -40 L18 -34 L-18 -34 Z" fill="#f1f5f9" opacity="0.85" />
        <rect x="-4" y="0" width="8" height="12" fill="#1e293b" />
      </g>
    {/each}

    <g transform="translate(1000 640)">
      <path d="M-34 0 L0 -34 L34 0 Z" fill="#f1f5f9" />
      <rect x="-28" y="0" width="56" height="40" fill="#1e1b4b" />
      <rect class="window" x="-10" y="12" width="20" height="16" rx="2" fill="#fbbf24" filter="url(#{uid}-glow)" />
      <rect x="12" y="-26" width="8" height="16" fill="#1e1b4b" />
      <circle class="smoke" cx="16" cy="-34" r="5" fill="#cbd5e1" />
      <circle class="smoke" cx="16" cy="-34" r="5" fill="#cbd5e1" style="animation-delay: -1.5s" />
    </g>

    <path
      d="M0 760 Q240 690 520 730 Q760 765 980 720 Q1220 675 1440 735 L1440 900 L0 900 Z"
      fill="url(#{uid}-near)"
    />
    <path d="M0 830 Q360 780 760 815 Q1120 845 1440 800 L1440 900 L0 900 Z" fill="#e0f2fe" />
  </svg>
</div>

<style>
  @property --sweep {
    syntax: '<angle>';
    inherits: false;
    initial-value: 0deg;
  }

  .night {
    position: absolute;
    inset: 0;
    overflow: hidden;
    pointer-events: none;
    background: linear-gradient(to bottom, #050816 0%, #0b1026 55%, #1e1b4b 100%);
    animation: dusk 1.2s ease-out both;
  }
  svg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
  .aurora {
    position: absolute;
    inset: -20% -10% 45%;
    background: conic-gradient(
      from var(--sweep) at 50% 120%,
      transparent 0deg,
      color-mix(in oklab, #22d3ee 40%, transparent) 40deg,
      color-mix(in oklab, #a78bfa 45%, transparent) 90deg,
      color-mix(in oklab, #34d399 35%, transparent) 140deg,
      transparent 200deg
    );
    filter: blur(60px);
    opacity: 0.55;
    animation: sweep 18s ease-in-out infinite alternate;
  }
  .stars circle {
    fill: #e0f2fe;
    animation: twinkle 4s ease-in-out infinite;
  }
  .moon {
    animation: moonrise 1.6s 0.2s cubic-bezier(0.2, 0.8, 0.2, 1) both;
  }
  .shooting {
    fill: none;
    stroke: #f8fafc;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-dasharray: 0.18 1;
    stroke-dashoffset: 0.18;
    filter: drop-shadow(0 0 4px #bae6fd);
    animation: shoot 9s 2s ease-in infinite;
  }
  .sleigh {
    offset-path: path('M-160 420 C 500 260, 1100 200, 1600 140');
    filter: drop-shadow(0 0 3px rgb(253 230 138 / 0.7));
    offset-rotate: auto;
    offset-distance: 0%;
    animation: ride 16s 1s linear infinite;
  }
  .window {
    animation: flicker 3s ease-in-out infinite;
  }
  .smoke {
    opacity: 0;
    transform-box: fill-box;
    transform-origin: center;
    animation: smoke 3s ease-out infinite;
  }

  @keyframes dusk {
    from {
      opacity: 0;
    }
  }
  @keyframes sweep {
    to {
      --sweep: 70deg;
    }
  }
  @keyframes twinkle {
    50% {
      opacity: 0.25;
    }
  }
  @keyframes moonrise {
    from {
      opacity: 0;
      translate: 0 120px;
    }
  }
  @keyframes shoot {
    0%,
    80% {
      stroke-dashoffset: 0.18;
      opacity: 0;
    }
    82% {
      opacity: 1;
    }
    100% {
      stroke-dashoffset: -1;
      opacity: 0;
    }
  }
  @keyframes ride {
    0%,
    35% {
      offset-distance: 0%;
    }
    100% {
      offset-distance: 100%;
    }
  }
  @keyframes flicker {
    50% {
      opacity: 0.7;
    }
  }
  @keyframes smoke {
    0% {
      opacity: 0.6;
      translate: 0 0;
      scale: 0.6;
    }
    100% {
      opacity: 0;
      translate: 14px -40px;
      scale: 2.2;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .night,
    .aurora,
    .stars circle,
    .moon,
    .window {
      animation: none;
    }
    .shooting,
    .sleigh,
    .smoke {
      display: none;
    }
  }
</style>
