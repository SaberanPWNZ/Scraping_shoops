import { apiErrorMessage } from '#lib/api/client.ts';
import { writable, derived } from 'svelte/store';
import { browser } from '$app/env';
import { authApi, type RegisterPayload } from '#lib/api/auth.ts';
import { tokens } from '#lib/api/session.ts';

interface AuthState {
    token: string | null;
    loading: boolean;
    error: string | null;
}

function createAuthStore() {
    const { subscribe, set, update } = writable<AuthState>({
        token: browser ? tokens.access() : null,
        loading: false,
        error: null,
    });

    return {
        subscribe,
        async login(username: string, password: string) {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                const res = await authApi.login(username, password);
                const token = res.data.access_token;
                if (browser) tokens.save(res.data);
                set({ token, loading: false, error: null });
                try {
                    const { currentUser } = await import('#lib/stores/currentUser.ts');
                    await currentUser.load();
                } catch {}
                return true;
            } catch (e) {
                const error = apiErrorMessage(e, 'Невірний email або пароль');
                update(s => ({ ...s, loading: false, error }));
                return false;
            }
        },
        logout() {
            if (browser) tokens.clear();
            set({ token: null, loading: false, error: null });
        },
        async register(data: RegisterPayload): Promise<{ ok: boolean; error?: string }> {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                await authApi.register(data);
                update(s => ({ ...s, loading: false }));
                return { ok: true };
            } catch (e) {
                const msg = apiErrorMessage(e, 'Помилка реєстрації');
                update(s => ({ ...s, loading: false, error: msg }));
                return { ok: false, error: msg };
            }
        },
    };
}

export const authStore = createAuthStore();
export const isAuthenticated = derived(authStore, $a => !!$a.token);
