import { writable, derived } from 'svelte/store';
import { usersApi, type UserProfile } from '$lib/api/users';

const _currentUser = writable<UserProfile | null>(null);

export const currentUser = {
    subscribe: _currentUser.subscribe,
    async load() {
        try {
            const res = await usersApi.me();
            _currentUser.set(res.data);
        } catch {
            _currentUser.set(null);
        }
    },
    clear() {
        _currentUser.set(null);
    },
};

export const isAdmin = derived(_currentUser, ($u) => !!$u?.is_superuser);
