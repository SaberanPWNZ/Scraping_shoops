import { writable, derived } from 'svelte/store';
import { browser } from '$app/environment';
import { authApi, type RegisterPayload } from '$lib/api/auth';

interface AuthState {
    token: string | null;
    loading: boolean;
    error: string | null;
}

function createAuthStore() {
    const { subscribe, set, update } = writable<AuthState>({
        token: browser ? localStorage.getItem('token') : null,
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
                if (browser) localStorage.setItem('token', token);
                set({ token, loading: false, error: null });
                try {
                    const { currentUser } = await import('$lib/stores/currentUser');
                    await currentUser.load();
                } catch {}
                return true;
            } catch (e: any) {
                const detail = e.response?.data?.detail;
                const error = detail === 'pending_approval'
                    ? 'pending_approval'
                    : detail || 'Невірний email або пароль';
                update(s => ({ ...s, loading: false, error }));
                return false;
            }
        },
        logout() {
            if (browser) localStorage.removeItem('token');
            set({ token: null, loading: false, error: null });
        },
        async register(data: RegisterPayload): Promise<{ ok: boolean; error?: string }> {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                await authApi.register(data);
                update(s => ({ ...s, loading: false }));
                return { ok: true };
            } catch (e: any) {
                const msg = e.response?.data?.detail || 'Помилка реєстрації';
                update(s => ({ ...s, loading: false, error: msg }));
                return { ok: false, error: msg };
            }
        },
    };
}

export const authStore = createAuthStore();
export const isAuthenticated = derived(authStore, $a => !!$a.token);
