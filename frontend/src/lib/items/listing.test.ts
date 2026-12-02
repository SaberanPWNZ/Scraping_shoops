import { describe, expect, it } from 'vitest';
import type { Item } from '$lib/api/items';
import { filterItems, itemsCsv, sheetSaysInStock, sortItems, uniqueSorted, type ItemFilters } from './listing';

function item(overrides: Partial<Item>): Item {
    return {
        id: 1,
        name: 'Item',
        description: null,
        original_url: null,
        image_url: null,
        category: null,
        brand: null,
        model: null,
        article: null,
        rrp_price: null,
        wholesale_price: null,
        missing_from_source_at: null,
        status: null,
        ean: null,
        warranty: null,
        any_available: null,
        partner_link_count: 0,
        device_type: null,
        ...overrides,
    };
}

const all: ItemFilters = { brand: '', deviceType: '', availability: 'all' };

describe('sheetSaysInStock', () => {
    it('reads the price-list status', () => {
        expect(sheetSaysInStock(item({ status: 'В наявності' }))).toBe(true);
        expect(sheetSaysInStock(item({ status: 'Очікується' }))).toBe(false);
        expect(sheetSaysInStock(item({ status: null }))).toBe(false);
    });
});

describe('filterItems', () => {
    const items = [
        item({ id: 1, brand: 'Wacom', device_type: 'tablet', status: 'В наявності' }),
        item({ id: 2, brand: 'Wacom', device_type: 'pen', any_available: true }),
        item({ id: 3, brand: 'XP-Pen', device_type: 'tablet' }),
    ];
    const ids = (list: Item[]) => list.map((i) => i.id);

    it('keeps everything without filters', () => {
        expect(ids(filterItems(items, all))).toEqual([1, 2, 3]);
    });

    it('treats sheet status or any shop as available', () => {
        expect(ids(filterItems(items, { ...all, availability: 'available' }))).toEqual([1, 2]);
        expect(ids(filterItems(items, { ...all, availability: 'unavailable' }))).toEqual([3]);
    });

    it('combines brand and device type', () => {
        expect(ids(filterItems(items, { ...all, brand: 'Wacom', deviceType: 'tablet' }))).toEqual([1]);
    });
});

describe('sortItems', () => {
    const items = [
        item({ id: 1, name: 'Б', rrp_price: 300 }),
        item({ id: 2, name: 'А', rrp_price: null }),
        item({ id: 3, name: 'В', rrp_price: 100 }),
    ];
    const ids = (list: Item[]) => list.map((i) => i.id);

    it('puts items without a price first when ascending', () => {
        expect(ids(sortItems(items, 'rrp_price', 'asc'))).toEqual([2, 3, 1]);
        expect(ids(sortItems(items, 'rrp_price', 'desc'))).toEqual([1, 3, 2]);
    });

    it('sorts text with the locale', () => {
        expect(ids(sortItems(items, 'name', 'asc'))).toEqual([2, 1, 3]);
    });

    it('does not mutate the input', () => {
        sortItems(items, 'name', 'asc');
        expect(ids(items)).toEqual([1, 2, 3]);
    });
});

describe('uniqueSorted', () => {
    it('drops empties and duplicates', () => {
        expect(uniqueSorted(['XP-Pen', null, 'Wacom', '', 'XP-Pen', undefined])).toEqual(['Wacom', 'XP-Pen']);
    });
});

describe('itemsCsv', () => {
    it('quotes every cell and escapes quotes', () => {
        const csv = itemsCsv([item({ article: 'CTL-4100', name: 'Intuos "S"', rrp_price: 3999, partner_link_count: 2 })]);
        const [header, row] = csv.split('\n');
        expect(header).toBe('"Артикул","Назва","Бренд","Тип","EAN","РРЦ","Статус","Посилань"');
        expect(row).toBe('"CTL-4100","Intuos ""S""","","","","3999","","2"');
    });
});
