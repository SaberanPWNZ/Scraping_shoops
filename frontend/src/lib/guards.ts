import { goto } from '$app/navigation';
import { get } from 'svelte/store';
import { currentUser, isAdmin } from '#lib/stores/currentUser.ts';

export async function requireAdmin(): Promise<boolean> {
    await currentUser.load();
    if (get(isAdmin)) return true;
    await goto('/');
    return false;
}
