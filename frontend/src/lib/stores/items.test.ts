import { beforeEach, describe, expect, it, vi } from 'vitest';
import { get } from 'svelte/store';
import { itemsStore } from './items';

const list = vi.hoisted(() => vi.fn());

vi.mock('#lib/api/client.ts', () => ({ apiErrorMessage: (_: unknown, fallback: string) => fallback }));
vi.mock('#lib/api/items.ts', () => ({ itemsApi: { list } }));

const page = (from: number, count: number) => ({
    data: Array.from({ length: count }, (_, i) => ({ id: from + i })),
});

describe('itemsStore.loadAll', () => {
    beforeEach(() => {
        list.mockReset();
        itemsStore.reset();
    });

    it('keeps fetching pages until a short one arrives', async () => {
        list.mockResolvedValueOnce(page(0, 2)).mockResolvedValueOnce(page(2, 2)).mockResolvedValueOnce(page(4, 1));

        await itemsStore.loadAll(2);

        expect(list.mock.calls).toEqual([[0, 2], [2, 2], [4, 2]]);
        expect(get(itemsStore).items.map((i) => i.id)).toEqual([0, 1, 2, 3, 4]);
        expect(get(itemsStore).loading).toBe(false);
    });

    it('asks once more after an exactly full last page', async () => {
        list.mockResolvedValueOnce(page(0, 2)).mockResolvedValueOnce(page(2, 0));

        await itemsStore.loadAll(2);

        expect(list).toHaveBeenCalledTimes(2);
        expect(get(itemsStore).items).toHaveLength(2);
    });

    it('reports a failed page instead of showing a partial list', async () => {
        list.mockResolvedValueOnce(page(0, 2)).mockRejectedValueOnce(new Error('500'));

        await itemsStore.loadAll(2);

        expect(get(itemsStore)).toMatchObject({ items: [], loading: false, error: 'Failed to load items' });
    });
});
