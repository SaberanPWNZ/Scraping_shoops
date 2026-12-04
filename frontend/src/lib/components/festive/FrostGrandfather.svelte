<script lang="ts">
  import { newYearGreeting } from '#lib/festive.ts';

  const greeting = newYearGreeting(new Date());
  const uid = $props.id();
</script>

<div class="frost" aria-hidden="true">
  <div class="bubble">{greeting}</div>
  <svg viewBox="0 0 190 270" class="figure">
    <defs>
      <linearGradient id="{uid}-festive-coat" x1="0" x2="1">
        <stop offset="0" stop-color="#991b1b" />
        <stop offset="0.5" stop-color="#dc2626" />
        <stop offset="1" stop-color="#b91c1c" />
      </linearGradient>
      <radialGradient id="{uid}-festive-crystal">
        <stop offset="0" stop-color="#e0f2fe" />
        <stop offset="1" stop-color="#38bdf8" stop-opacity="0" />
      </radialGradient>
    </defs>

    <g class="sack">
      <path d="M132 214 Q122 254 146 258 L176 258 Q192 252 180 214 Q170 196 156 200 Q140 196 132 214 Z" fill="#a16207" />
      <path d="M144 204 Q156 212 168 204" stroke="#fde047" stroke-width="3" fill="none" />
      <rect x="150" y="186" width="14" height="16" rx="2" fill="#7c3aed" />
      <rect x="155" y="186" width="4" height="16" fill="#fde047" />
    </g>

    <g class="staff">
      <line x1="38" y1="96" x2="38" y2="262" stroke="#cbd5e1" stroke-width="4" stroke-linecap="round" />
      <circle class="crystal-glow" cx="38" cy="88" r="18" fill="url(#{uid}-festive-crystal)" />
      <g class="crystal">
        <path d="M38 76 L38 100 M27.6 82 L48.4 94 M27.6 94 L48.4 82" stroke="#e0f2fe" stroke-width="2.5" stroke-linecap="round" />
        <circle cx="38" cy="88" r="3.5" fill="#bae6fd" />
      </g>
    </g>

    <g class="body">
      <path d="M68 112 Q96 100 124 112 L152 252 Q96 262 40 252 Z" fill="url(#{uid}-festive-coat)" />
      <path d="M40 244 Q96 254 152 244 L154 258 Q96 268 38 258 Z" fill="#f8fafc" />
      <rect x="90" y="150" width="12" height="100" fill="#f8fafc" />
      <path d="M62 150 Q96 158 130 150 L131 158 Q96 166 61 158 Z" fill="#facc15" />

      <path d="M70 116 Q50 140 42 166" stroke="#b91c1c" stroke-width="16" stroke-linecap="round" fill="none" />
      <ellipse cx="42" cy="166" rx="9" ry="6" fill="#f8fafc" />
      <circle cx="39" cy="172" r="7" fill="#7f1d1d" />

      <circle cx="96" cy="80" r="21" fill="#fcd9b6" />
      <circle cx="84" cy="86" r="5" fill="#fb7185" opacity="0.45" />
      <circle cx="108" cy="86" r="5" fill="#fb7185" opacity="0.45" />
      <g class="eyes">
        <path d="M86 77 Q89 74 92 77" stroke="#1e293b" stroke-width="2" fill="none" stroke-linecap="round" />
        <path d="M100 77 Q103 74 106 77" stroke="#1e293b" stroke-width="2" fill="none" stroke-linecap="round" />
      </g>
      <path d="M84 70 Q89 67 93 70 M99 70 Q103 67 108 70" stroke="#f8fafc" stroke-width="3" fill="none" stroke-linecap="round" />

      <path d="M74 84 Q70 136 96 172 Q122 136 118 84 Q108 98 96 96 Q84 98 74 84 Z" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1" />
      <path d="M86 120 Q90 140 96 160 M106 120 Q102 140 96 160 M96 104 L96 150" stroke="#e2e8f0" stroke-width="1.5" fill="none" />
      <ellipse cx="88" cy="92" rx="9" ry="4.5" fill="#f8fafc" transform="rotate(-12 88 92)" />
      <ellipse cx="104" cy="92" rx="9" ry="4.5" fill="#f8fafc" transform="rotate(12 104 92)" />
      <circle cx="96" cy="87" r="4.5" fill="#f87171" />

      <path d="M72 70 Q74 36 96 34 Q118 36 120 70 Z" fill="url(#{uid}-festive-coat)" />
      <rect x="70" y="62" width="52" height="13" rx="6.5" fill="#f8fafc" />
      <circle cx="80" cy="50" r="2" fill="#bae6fd" />
      <circle cx="96" cy="44" r="2.4" fill="#bae6fd" />
      <circle cx="112" cy="50" r="2" fill="#bae6fd" />
    </g>

    <g class="wave">
      <path d="M122 116 Q142 104 152 78" stroke="#b91c1c" stroke-width="16" stroke-linecap="round" fill="none" />
      <ellipse cx="152" cy="80" rx="9" ry="6" fill="#f8fafc" transform="rotate(-70 152 80)" />
      <circle cx="155" cy="70" r="7.5" fill="#7f1d1d" />
      <path d="M150 64 Q148 58 152 60" stroke="#7f1d1d" stroke-width="4" stroke-linecap="round" fill="none" />
    </g>
  </svg>
</div>

<style>
  .frost {
    position: relative;
    width: 100%;
    height: 100%;
  }
  .figure {
    width: 100%;
    height: 100%;
    overflow: visible;
  }
  .bubble {
    position: absolute;
    left: 58%;
    top: -18%;
    white-space: nowrap;
    padding: 6px 10px;
    border-radius: 12px;
    background: #f8fafc;
    color: #b91c1c;
    font-size: 12px;
    font-weight: 700;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    animation: talk 12s ease-in-out infinite;
  }
  .bubble::after {
    content: '';
    position: absolute;
    left: 14px;
    bottom: -6px;
    border: 6px solid transparent;
    border-top-color: #f8fafc;
    border-bottom: 0;
  }
  .body {
    transform-origin: 96px 258px;
    animation: breathe 4s ease-in-out infinite;
  }
  .wave {
    transform-origin: 122px 116px;
    animation: wave 2.4s ease-in-out infinite;
  }
  .crystal {
    transform-origin: 38px 88px;
    animation: spin 6s linear infinite;
  }
  .crystal-glow {
    transform-origin: 38px 88px;
    animation: pulse 2s ease-in-out infinite;
  }
  .eyes {
    transform-origin: 96px 76px;
    animation: blink 5s infinite;
  }
  .sack {
    transform-origin: 156px 258px;
    animation: wiggle 7s ease-in-out infinite;
  }
  @keyframes talk {
    0%,
    100% {
      opacity: 0;
      transform: translateY(6px) scale(0.9);
    }
    8%,
    55% {
      opacity: 1;
      transform: translateY(0) scale(1);
    }
    63% {
      opacity: 0;
      transform: translateY(-4px) scale(0.95);
    }
  }
  @keyframes breathe {
    0%,
    100% {
      transform: scaleY(1);
    }
    50% {
      transform: scaleY(1.015);
    }
  }
  @keyframes wave {
    0%,
    100% {
      transform: rotate(0deg);
    }
    25% {
      transform: rotate(-14deg);
    }
    75% {
      transform: rotate(10deg);
    }
  }
  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }
  @keyframes pulse {
    0%,
    100% {
      opacity: 0.5;
      transform: scale(0.8);
    }
    50% {
      opacity: 1;
      transform: scale(1.3);
    }
  }
  @keyframes blink {
    0%,
    94%,
    100% {
      transform: scaleY(1);
    }
    97% {
      transform: scaleY(0.1);
    }
  }
  @keyframes wiggle {
    0%,
    85%,
    100% {
      transform: rotate(0deg);
    }
    89% {
      transform: rotate(-4deg);
    }
    93% {
      transform: rotate(4deg);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .bubble {
      animation: none;
    }
    .body,
    .wave,
    .crystal,
    .crystal-glow,
    .eyes,
    .sack {
      animation: none;
    }
  }
</style>
