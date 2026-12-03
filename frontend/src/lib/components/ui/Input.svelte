<script lang="ts">
    import type { FormEventHandler } from 'svelte/elements';

    interface Props {
        type?: 'text' | 'email' | 'password' | 'number';
        value?: string;
        placeholder?: string;
        name?: string;
        id?: string;
        label?: string;
        disabled?: boolean;
        required?: boolean;
        oninput?: FormEventHandler<HTMLInputElement>;
        onchange?: FormEventHandler<HTMLInputElement>;
    }

    let {
        type = 'text',
        value = $bindable(''),
        placeholder = '',
        name = '',
        id = '',
        label = '',
        disabled = false,
        required = false,
        oninput,
        onchange
    }: Props = $props();

    const cls = "w-full px-4 py-2.5 border border-white/10 rounded-xl bg-white/5 text-slate-100 placeholder:text-slate-600 focus:ring-2 focus:ring-violet-500/60 focus:border-violet-500/60 outline-hidden transition-all duration-200 disabled:opacity-40 disabled:cursor-not-allowed hover:border-white/20";
</script>

{#snippet field()}
    <input {type} {name} id={id || name} {placeholder} {disabled} {required} bind:value {oninput} {onchange} class={cls} />
{/snippet}

{#if label}
    <div>
        <label for={id || name} class="block text-xs font-semibold tracking-wide text-slate-400 mb-1.5 uppercase">{label}</label>
        {@render field()}
    </div>
{:else}
    {@render field()}
{/if}
