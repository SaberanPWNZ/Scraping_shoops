import type { UserProfile } from '$lib/api/users';

export function displayName(u: UserProfile): string {
    const parts = [u.first_name, u.last_name].filter(Boolean);
    return parts.length ? parts.join(' ') : '—';
}

export function initial(u: UserProfile): string {
    return (u.first_name ?? u.email)[0].toUpperCase();
}
