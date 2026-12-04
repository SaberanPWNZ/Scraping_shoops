import { writable } from 'svelte/store';
import { apiErrorMessage } from '#lib/api/client.ts';
import { itemsApi, type Item } from '#lib/api/items.ts';

interface ItemsState {
    items: Item[];
    loading: boolean;
    error: string | null;
}

function createItemsStore() {
    const { subscribe, set, update } = writable<ItemsState>({
        items: [],
        loading: false,
        error: null
    });

    return {
        subscribe,
        async loadItems(skip = 0, limit = 100) {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                const response = await itemsApi.list(skip, limit);
                update(s => ({
                    ...s,
                    items: response.data,
                    loading: false
                }));
            } catch (error) {
                update(s => ({
                    ...s,
                    loading: false,
                    error: apiErrorMessage(error, 'Failed to load items')
                }));
            }
        },
        async loadAll(pageSize: number) {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                const items: Item[] = [];
                for (let skip = 0; ; skip += pageSize) {
                    const { data } = await itemsApi.list(skip, pageSize);
                    items.push(...data);
                    if (data.length < pageSize) break;
                }
                update(s => ({ ...s, items, loading: false }));
            } catch (error) {
                update(s => ({
                    ...s,
                    loading: false,
                    error: apiErrorMessage(error, 'Failed to load items')
                }));
            }
        },
        async searchItems(query: string, limit = 20) {
            update(s => ({ ...s, loading: true, error: null }));
            try {
                const response = await itemsApi.search(query, limit);
                update(s => ({
                    ...s,
                    items: response.data,
                    loading: false
                }));
            } catch (error) {
                update(s => ({
                    ...s,
                    loading: false,
                    error: apiErrorMessage(error, 'Search failed')
                }));
            }
        },
        reset() {
            set({ items: [], loading: false, error: null });
        }
    };
}

export const itemsStore = createItemsStore();
