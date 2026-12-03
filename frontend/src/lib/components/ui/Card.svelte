<script lang="ts">
    interface Props {
        title?: string;
        hoverable?: boolean;
        children?: import('svelte').Snippet;
    }

    let { title = '', hoverable = false, children }: Props = $props();
</script>

<div class="glass-card rounded-xl p-6 transition-all duration-300 {hoverable ? 'cursor-pointer hover:-translate-y-1' : ''}">
    {#if title}
        <h3 class="text-base font-semibold text-slate-200 mb-4 tracking-wide">{title}</h3>
    {/if}
    {@render children?.()}
</div>
