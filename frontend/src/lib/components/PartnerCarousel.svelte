<script lang="ts">
	interface Partner {
		id: number;
		slug: string;
		name: string;
		logo_url?: string | null;
		_key?: string;
	}

	interface Props {
		partners?: Partner[];
		speed?: number;
	}

	let { partners = [], speed = 28 }: Props = $props();

	let doubled = $derived([...partners.map((p, i) => ({ ...p, _key: `a-${i}` })), ...partners.map((p, i) => ({ ...p, _key: `b-${i}` }))]);
</script>

{#if partners.length > 0}
	<div class="relative w-full overflow-hidden">
		<div
			class="absolute left-0 top-0 bottom-0 w-24 z-10 pointer-events-none"
			style="background: linear-gradient(to right, #0a0a0f, transparent);"
		></div>
		<div
			class="absolute right-0 top-0 bottom-0 w-24 z-10 pointer-events-none"
			style="background: linear-gradient(to left, #0a0a0f, transparent);"
		></div>

		<div class="carousel-track" style="--speed: {speed}s; --count: {partners.length};">
			{#each doubled as partner (partner._key)}
				<a
					href="/partners/{partner.slug}"
					class="carousel-item group"
				>
					{#if partner.logo_url}
						<img
							src={partner.logo_url}
							alt={partner.name}
							width="120"
							height="28"
							class="h-7 w-auto max-w-[120px] object-contain opacity-50 group-hover:opacity-100 transition-all duration-300 filter grayscale group-hover:grayscale-0"
						/>
					{:else}
						<span class="text-sm font-bold text-slate-500 group-hover:text-violet-300 transition-colors duration-300 whitespace-nowrap tracking-wide uppercase">
							{partner.name}
						</span>
					{/if}
				</a>
			{/each}
		</div>
	</div>
{/if}

<style>
	.carousel-track {
		display: flex;
		align-items: center;
		gap: 0;
		width: max-content;
		animation: marquee var(--speed, 30s) linear infinite;
	}

	.carousel-track:hover {
		animation-play-state: paused;
	}

	.carousel-item {
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 0 2.5rem;
		height: 56px;
		border-right: 1px solid rgba(255, 255, 255, 0.05);
		flex-shrink: 0;
		transition: background 0.2s ease;
	}

	.carousel-item:hover {
		background: rgba(124, 58, 237, 0.08);
	}

	@keyframes marquee {
		0% {
			transform: translateX(0);
		}
		100% {
			transform: translateX(-50%);
		}
	}
</style>
