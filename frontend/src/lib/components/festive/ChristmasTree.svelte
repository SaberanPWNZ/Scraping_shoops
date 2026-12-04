<script lang="ts">
  const BAUBLES = [
    { x: 92, y: 62, color: '#f43f5e' },
    { x: 112, y: 92, color: '#38bdf8' },
    { x: 80, y: 104, color: '#facc15' },
    { x: 70, y: 140, color: '#c084fc' },
    { x: 104, y: 134, color: '#f43f5e' },
    { x: 130, y: 150, color: '#facc15' },
    { x: 56, y: 186, color: '#38bdf8' },
    { x: 92, y: 178, color: '#4ade80' },
    { x: 124, y: 196, color: '#c084fc' },
    { x: 150, y: 206, color: '#f43f5e' },
  ];
  const LIGHTS = [
    ...Array.from({ length: 6 }, (_, i) => ({ x: 76 + i * 9, y: 84 + i * 5 })),
    ...Array.from({ length: 9 }, (_, i) => ({ x: 52 + i * 11, y: 118 + i * 6 })),
    ...Array.from({ length: 11 }, (_, i) => ({ x: 36 + i * 12, y: 160 + i * 6 })),
  ];
  const LIGHT_COLORS = ['#fde047', '#fb7185', '#67e8f9', '#86efac'];
</script>

<svg class="tree" viewBox="0 0 200 270" aria-hidden="true">
  <defs>
    <linearGradient id="festive-needles" x1="0" x2="1">
      <stop offset="0" stop-color="#14532d" />
      <stop offset="0.55" stop-color="#15803d" />
      <stop offset="1" stop-color="#166534" />
    </linearGradient>
    <radialGradient id="festive-star-glow">
      <stop offset="0" stop-color="#fef08a" stop-opacity="0.9" />
      <stop offset="1" stop-color="#fef08a" stop-opacity="0" />
    </radialGradient>
  </defs>

  <rect x="88" y="226" width="24" height="26" rx="3" fill="#78350f" />

  <g class="sway">
    <path d="M100 96 L178 232 Q100 244 22 232 Z" fill="url(#festive-needles)" />
    <path d="M22 232 Q40 224 58 233 Q78 224 100 234 Q122 224 142 233 Q160 224 178 232 Q100 246 22 232 Z" fill="#f1f5f9" opacity="0.9" />
    <path d="M100 58 L162 172 Q100 182 38 172 Z" fill="url(#festive-needles)" />
    <path d="M38 172 Q54 165 70 173 Q86 165 100 174 Q116 165 132 173 Q148 165 162 172 Q100 184 38 172 Z" fill="#f1f5f9" opacity="0.9" />
    <path d="M100 26 L144 116 Q100 124 56 116 Z" fill="url(#festive-needles)" />
    <path d="M56 116 Q70 110 84 117 Q100 110 116 117 Q130 110 144 116 Q100 126 56 116 Z" fill="#f1f5f9" opacity="0.9" />

    {#each LIGHTS as light, i (i)}
      <circle
        class="light"
        cx={light.x}
        cy={light.y}
        r="2.2"
        fill={LIGHT_COLORS[i % LIGHT_COLORS.length]}
        style:animation-delay="{(i % 6) * 0.25}s"
      />
    {/each}

    {#each BAUBLES as bauble, i (i)}
      <g class="bauble" style:animation-delay="{i * 0.37}s" style:transform-origin="{bauble.x}px {bauble.y - 6}px">
        <line x1={bauble.x} y1={bauble.y - 9} x2={bauble.x} y2={bauble.y - 5} stroke="#cbd5e1" stroke-width="1" />
        <circle cx={bauble.x} cy={bauble.y} r="5.5" fill={bauble.color} />
        <circle cx={bauble.x - 1.8} cy={bauble.y - 1.8} r="1.6" fill="#fff" opacity="0.7" />
      </g>
    {/each}

    <circle class="star-glow" cx="100" cy="22" r="20" fill="url(#festive-star-glow)" />
    <polygon
      class="star"
      points="100,6 104.7,17.5 117,18 107.5,25.8 110.6,38 100,31 89.4,38 92.5,25.8 83,18 95.3,17.5"
      fill="#facc15"
      stroke="#fde68a"
      stroke-width="1"
    />
  </g>

  <g class="gift" style:animation-delay="0s">
    <rect x="40" y="232" width="34" height="26" rx="2" fill="#dc2626" />
    <rect x="54" y="232" width="6" height="26" fill="#fde047" />
    <rect x="40" y="241" width="34" height="5" fill="#fde047" />
    <path d="M57 232 Q47 220 51 230 M57 232 Q67 220 63 230" stroke="#fde047" stroke-width="3" fill="none" />
  </g>
  <g class="gift" style:animation-delay="0.6s">
    <rect x="126" y="238" width="30" height="20" rx="2" fill="#7c3aed" />
    <rect x="138" y="238" width="6" height="20" fill="#e2e8f0" />
    <path d="M141 238 Q132 228 135 236 M141 238 Q150 228 147 236" stroke="#e2e8f0" stroke-width="3" fill="none" />
  </g>
</svg>

<style>
  .tree {
    width: 100%;
    height: 100%;
    overflow: visible;
  }
  .sway {
    transform-origin: 100px 240px;
    animation: sway 6s ease-in-out infinite;
  }
  .light {
    animation: twinkle 1.5s ease-in-out infinite;
  }
  .bauble {
    animation: swing 3s ease-in-out infinite;
  }
  .star {
    transform-origin: 100px 22px;
    animation: star-spin 8s ease-in-out infinite;
  }
  .star-glow {
    transform-origin: 100px 22px;
    animation: glow 2s ease-in-out infinite;
  }
  .gift {
    transform-box: fill-box;
    transform-origin: bottom;
    animation: hop 4s ease-in-out infinite;
  }
  @keyframes sway {
    0%,
    100% {
      transform: rotate(-1.2deg);
    }
    50% {
      transform: rotate(1.2deg);
    }
  }
  @keyframes twinkle {
    0%,
    100% {
      opacity: 1;
    }
    50% {
      opacity: 0.2;
    }
  }
  @keyframes swing {
    0%,
    100% {
      transform: rotate(-8deg);
    }
    50% {
      transform: rotate(8deg);
    }
  }
  @keyframes star-spin {
    0%,
    70%,
    100% {
      transform: rotate(0deg) scale(1);
    }
    85% {
      transform: rotate(72deg) scale(1.2);
    }
  }
  @keyframes glow {
    0%,
    100% {
      transform: scale(0.8);
      opacity: 0.6;
    }
    50% {
      transform: scale(1.25);
      opacity: 1;
    }
  }
  @keyframes hop {
    0%,
    88%,
    100% {
      transform: translateY(0);
    }
    92% {
      transform: translateY(-6px) scaleY(1.04);
    }
    96% {
      transform: translateY(0) scaleY(0.96);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .sway,
    .light,
    .bauble,
    .star,
    .star-glow,
    .gift {
      animation: none;
    }
  }
</style>
