<script lang="ts">
    import type { Snippet } from 'svelte';
    import type { MouseEventHandler } from 'svelte/elements';

    interface Props {
        type?: 'button' | 'submit' | 'reset';
        variant?: 'primary' | 'secondary' | 'danger';
        size?: 'sm' | 'md' | 'lg';
        fullWidth?: boolean;
        disabled?: boolean;
        onclick?: MouseEventHandler<HTMLButtonElement>;
        children?: Snippet;
    }

    let { type = 'button', variant = 'primary', size = 'md', fullWidth = false, disabled = false, onclick, children }: Props =
        $props();

    const variants = {
        primary: 'bg-gradient-to-r from-violet-600 to-violet-500 hover:from-violet-500 hover:to-violet-400 text-white shadow-glow-sm hover:shadow-glow',
        secondary: 'bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 text-slate-200',
        danger: 'bg-red-700/80 hover:bg-red-600 border border-red-600/40 text-white'
    };

    const sizes = {
        sm: 'px-3 py-1.5 text-xs rounded-lg',
        md: 'px-4 py-2 text-sm rounded-lg',
        lg: 'px-6 py-2.5 text-sm rounded-xl'
    };
</script>

<button
    {type}
    {disabled}
    {onclick}
    class="font-medium transition-all duration-200 active:scale-95 disabled:opacity-40 disabled:cursor-not-allowed disabled:shadow-none {sizes[size]} {variants[variant]} {fullWidth ? 'w-full' : ''}"
>
    {@render children?.()}
</button>
