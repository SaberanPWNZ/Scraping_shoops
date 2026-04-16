<script lang="ts">
    export let type: 'text' | 'email' | 'password' | 'number' = 'text';
    export let value: string = '';
    export let placeholder: string = '';
    export let name: string = '';
    export let id: string = '';
    export let label: string = '';
    export let disabled: boolean = false;
    export let required: boolean = false;

    const cls = "w-full px-4 py-2.5 border border-white/10 rounded-xl bg-white/5 text-slate-100 placeholder:text-slate-600 focus:ring-2 focus:ring-violet-500/60 focus:border-violet-500/60 outline-none transition-all duration-200 disabled:opacity-40 disabled:cursor-not-allowed hover:border-white/20";
</script>

{#if label}
    <label for={id || name} class="block text-xs font-semibold tracking-wide text-slate-400 mb-1.5 uppercase">{label}</label>
{/if}

{#if type === 'email'}
    <input type="email" {name} id={id || name} {placeholder} {disabled} {required} bind:value on:input on:change class={cls} />
{:else if type === 'password'}
    <input type="password" {name} id={id || name} {placeholder} {disabled} {required} bind:value on:input on:change class={cls} />
{:else if type === 'number'}
    <input type="number" {name} id={id || name} {placeholder} {disabled} {required} bind:value on:input on:change class={cls} />
{:else}
    <input type="text" {name} id={id || name} {placeholder} {disabled} {required} bind:value on:input on:change class={cls} />
{/if}
