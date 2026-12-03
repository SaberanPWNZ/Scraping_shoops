import { apiErrorMessage } from '#lib/api/client.ts';
import { writable } from 'svelte/store';
import { partnersApi, type Partner, type PartnerDetail } from '#lib/api/partners.ts';

interface PartnersState {
    partners: Partner[];
    current: PartnerDetail | null;
    loading: boolean;
    error: string | null;
}

function createPartnersStore() {
    const { subscribe, update } = writable<PartnersState>({
        partners: [],
        current: null,
        loading: false,
        error: null,
    });

    return {
        subscribe,
        async load() {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                const res = await partnersApi.list();
                update(s => ({ ...s, partners: res.data, loading: false }));
            } catch (e) {
                update(s => ({
                    ...s,
                    loading: false,
                    error: apiErrorMessage(e, 'Не вдалося завантажити партнерів'),
                }));
            }
        },
        async loadPartner(slug: string) {
            update(s => ({ ...s, loading: true, error: null, current: null }));
            try {
                const res = await partnersApi.get(slug);
                update(s => ({ ...s, current: res.data, loading: false }));
            } catch (e) {
                update(s => ({
                    ...s,
                    loading: false,
                    error: apiErrorMessage(e, 'Не вдалося завантажити партнера'),
                }));
            }
        },
        async loadPartnerSilent(slug: string) {
            try {
                const res = await partnersApi.get(slug);
                update(s => ({ ...s, current: res.data }));
            } catch {}
        },
        async create(data: { name: string; web_site?: string }) {
            const res = await partnersApi.create(data);
            update(s => ({ ...s, partners: [...s.partners, res.data].sort((a, b) => a.name.localeCompare(b.name)) }));
            return res.data;
        },
        async update(id: number, data: { name?: string; web_site?: string; is_active?: boolean; logo_url?: string }) {
            const res = await partnersApi.update(id, data);
            update(s => ({
                ...s,
                partners: s.partners.map(p => (p.id === id ? res.data : p)),
                current: s.current?.id === id ? { ...s.current, ...res.data } : s.current,
            }));
            return res.data;
        },
        async delete(id: number) {
            await partnersApi.delete(id);
            update(s => ({ ...s, partners: s.partners.filter(p => p.id !== id) }));
        },
    };
}

export const partnersStore = createPartnersStore();
