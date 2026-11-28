import { apiErrorMessage } from '$lib/api/client';
import { writable } from 'svelte/store';
import { trackingApi, type TrackedURL } from '$lib/api/tracking';

interface TrackingState {
    urls: TrackedURL[];
    loading: boolean;
    error: string | null;
}

function createTrackingStore() {
    const { subscribe, update } = writable<TrackingState>({
        urls: [],
        loading: false,
        error: null,
    });

    return {
        subscribe,
        async load() {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                const res = await trackingApi.list();
                update(s => ({ ...s, urls: res.data, loading: false }));
            } catch (e) {
                update(s => ({
                    ...s,
                    loading: false,
                    error: apiErrorMessage(e, 'Failed to load tracked URLs'),
                }));
            }
        },
        async addUrl(url: string) {
            const res = await trackingApi.add(url);
            update(s => ({ ...s, urls: [res.data, ...s.urls] }));
        },
        async removeUrl(id: number) {
            await trackingApi.remove(id);
            update(s => ({ ...s, urls: s.urls.filter(u => u.id !== id) }));
        },
        async linkToItem(id: number, itemId: number) {
            const res = await trackingApi.link(id, itemId);
            update(s => ({ ...s, urls: s.urls.map(u => (u.id === id ? res.data : u)) }));
        },
        async unlinkFromItem(id: number) {
            const res = await trackingApi.unlink(id);
            update(s => ({ ...s, urls: s.urls.map(u => (u.id === id ? res.data : u)) }));
        },
        async refreshUrl(id: number) {
            const res = await trackingApi.refresh(id);
            update(s => ({ ...s, urls: s.urls.map(u => (u.id === id ? res.data : u)) }));
        },
    };
}

export const trackingStore = createTrackingStore();
