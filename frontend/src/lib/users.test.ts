import { describe, expect, it } from 'vitest';
import type { UserProfile } from '#lib/api/users.ts';
import { displayName, initial, roleLabel } from './users';

function user(overrides: Partial<UserProfile>): UserProfile {
    return {
        id: 1,
        email: 'manager@example.com',
        username: null,
        first_name: null,
        last_name: null,
        user_phone: null,
        telegram_id: null,
        is_active: true,
        is_approved: true,
        is_staff: false,
        is_superuser: false,
        created_at: '2026-01-01T00:00:00Z',
        ...overrides,
    } as UserProfile;
}

describe('displayName', () => {
    it('joins the available name parts', () => {
        expect(displayName(user({ first_name: 'Олена', last_name: 'Коваль' }))).toBe('Олена Коваль');
        expect(displayName(user({ last_name: 'Коваль' }))).toBe('Коваль');
        expect(displayName(user({}))).toBe('—');
    });
});

describe('initial', () => {
    it('uses the first name, else the email', () => {
        expect(initial(user({ first_name: 'олена' }))).toBe('О');
        expect(initial(user({}))).toBe('M');
    });
});

describe('roleLabel', () => {
    it('names the highest role', () => {
        expect(roleLabel(user({ is_superuser: true, is_staff: true }))).toBe('Адміністратор');
        expect(roleLabel(user({ is_staff: true }))).toBe('Персонал');
        expect(roleLabel(user({}))).toBe('Користувач');
    });
});
