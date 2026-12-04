import { derived, writable } from 'svelte/store';
import { PUBLIC_FESTIVE_THEME } from '$app/env/public';
import { festiveAvailable, parseFestiveMode } from '#lib/festive.ts';

const HIDDEN_KEY = 'festiveHidden';

function storage(): Storage | null {
    return typeof localStorage === 'undefined' ? null : localStorage;
}

export const festiveSeason = festiveAvailable(parseFestiveMode(PUBLIC_FESTIVE_THEME), new Date());

export const festiveHidden = writable(storage()?.getItem(HIDDEN_KEY) === '1');

festiveHidden.subscribe((hidden) => {
    const store = storage();
    if (!store) return;
    if (hidden) store.setItem(HIDDEN_KEY, '1');
    else store.removeItem(HIDDEN_KEY);
});

export const festiveOn = derived(festiveHidden, (hidden) => festiveSeason && !hidden);
