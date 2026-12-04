<svg class="hat" viewBox="0 0 40 32" aria-hidden="true">
  <path d="M6 24 Q10 6 24 4 Q34 4 36 16 Q30 10 26 14 L30 24 Z" fill="#dc2626" />
  <rect x="3" y="21" width="30" height="8" rx="4" fill="#f8fafc" />
  <circle cx="36" cy="17" r="4" fill="#f8fafc" />
</svg>

<style>
  .hat {
    position: absolute;
    top: -13px;
    left: -9px;
    width: 30px;
    height: 24px;
    transform: rotate(-24deg);
    transform-origin: bottom center;
    animation: tilt 3s ease-in-out infinite;
    pointer-events: none;
    filter: drop-shadow(0 2px 2px rgba(0, 0, 0, 0.4));
  }
  @keyframes tilt {
    0%,
    100% {
      transform: rotate(-24deg);
    }
    50% {
      transform: rotate(-16deg);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .hat {
      animation: none;
    }
  }
</style>
