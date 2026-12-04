import { derived, writable, type Writable } from 'svelte/store';
import { PUBLIC_FESTIVE_SOUND_VOLUME, PUBLIC_FESTIVE_THEME } from '$app/env/public';
import { festiveAvailable, parseFestiveMode } from '#lib/festive.ts';
import { parseVolume, playBells } from '#lib/bells.ts';

function storage(): Storage | null {
    return typeof localStorage === 'undefined' ? null : localStorage;
}

function persistedFlag(key: string): Writable<boolean> {
    const flag = writable(storage()?.getItem(key) === '1');
    flag.subscribe((value) => {
        const store = storage();
        if (!store) return;
        if (value) store.setItem(key, '1');
        else store.removeItem(key);
    });
    return flag;
}

export const festiveSeason = festiveAvailable(parseFestiveMode(PUBLIC_FESTIVE_THEME), new Date());

export const festiveHidden = persistedFlag('festiveHidden');

export const festiveOn = derived(festiveHidden, (hidden) => festiveSeason && !hidden);

export const festiveSound = persistedFlag('festiveSound');

export const festiveVolume = parseVolume(PUBLIC_FESTIVE_SOUND_VOLUME);

let soundOn = false;
derived([festiveOn, festiveSound], ([on, sound]) => on && sound).subscribe((value) => (soundOn = value));

export function ringBells(): void {
    if (soundOn) playBells(festiveVolume);
}
