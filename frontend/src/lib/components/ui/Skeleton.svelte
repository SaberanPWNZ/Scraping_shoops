<script lang="ts">
	export let height: string = 'h-4';
	export let width: string = 'w-full';
	export let rounded: string = 'rounded-md';
</script>

<div
	class="animate-shimmer {height} {width} {rounded}"
	style="background: linear-gradient(90deg, rgba(255,255,255,0.04) 25%, rgba(255,255,255,0.08) 50%, rgba(255,255,255,0.04) 75%); background-size: 400% auto;"
></div>
