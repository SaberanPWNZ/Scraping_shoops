<script lang="ts">
	interface Props {
		height?: string;
		width?: string;
		rounded?: string;
	}

	let { height = 'h-4', width = 'w-full', rounded = 'rounded-md' }: Props = $props();
</script>

<div
	class="animate-shimmer {height} {width} {rounded}"
	style="background: linear-gradient(90deg, rgba(255,255,255,0.04) 25%, rgba(255,255,255,0.08) 50%, rgba(255,255,255,0.04) 75%); background-size: 400% auto;"
></div>
