import { describe, expect, it } from 'vitest';
import type { DumpingRow } from '#lib/api/items.ts';
import { DEFAULT_DUMPING_SORT, filterDumping, nextSort, sortDumping, sortIcon, violatorsByPartner, type DumpingFilters } from './dumping';

function row(overrides: Partial<DumpingRow>): DumpingRow {
    return {
        item_id: 1,
        article: 'CTL-4100',
        name: 'Wacom Intuos S',
        brand: 'Wacom',
        rrp_price: 3999,
        wholesale_price: 3000,
        partner_price: 3500,
        diff: -499,
        below_wholesale: false,
        is_available: true,
        partner_id: 1,
        partner_name: 'Rozetka',
        ...overrides,
    };
}

const rows = [
    row({ item_id: 1, partner_name: 'Rozetka', diff: -499, article: 'CTL-4100', brand: 'Wacom' }),
    row({ item_id: 2, partner_name: 'Moyo', diff: -1200, article: null, name: 'XP-Pen Deco 01', brand: null }),
    row({ item_id: 3, partner_name: 'Rozetka', diff: -50, article: 'DTC133', name: 'Wacom One 13', brand: 'Wacom' }),
];
const ids = (list: DumpingRow[]) => list.map((r) => r.item_id);
const none: DumpingFilters = { partner: '', brand: '', query: '' };

describe('filterDumping', () => {
    it('keeps everything without filters', () => {
        expect(ids(filterDumping(rows, none))).toEqual([1, 2, 3]);
    });

    it('combines partner and brand', () => {
        expect(ids(filterDumping(rows, { ...none, partner: 'Rozetka', brand: 'Wacom' }))).toEqual([1, 3]);
    });

    it('searches name and article ignoring case and spaces around', () => {
        expect(ids(filterDumping(rows, { ...none, query: '  dtc ' }))).toEqual([3]);
        expect(ids(filterDumping(rows, { ...none, query: 'deco' }))).toEqual([2]);
    });
});

describe('sortDumping', () => {
    it('puts the deepest undercut first by default', () => {
        expect(ids(sortDumping(rows, DEFAULT_DUMPING_SORT))).toEqual([2, 1, 3]);
    });

    it('sorts text with missing values first when ascending', () => {
        expect(ids(sortDumping(rows, { field: 'article', dir: 'asc' }))).toEqual([2, 1, 3]);
        expect(ids(sortDumping(rows, { field: 'partner_name', dir: 'desc' }))).toEqual([1, 3, 2]);
    });

    it('does not mutate the input', () => {
        sortDumping(rows, { field: 'diff', dir: 'desc' });
        expect(ids(rows)).toEqual([1, 2, 3]);
    });
});

describe('nextSort and sortIcon', () => {
    it('flips direction on the same column and starts ascending on a new one', () => {
        const flipped = nextSort(DEFAULT_DUMPING_SORT, 'diff');
        expect(flipped).toEqual({ field: 'diff', dir: 'desc' });
        expect(nextSort(flipped, 'brand')).toEqual({ field: 'brand', dir: 'asc' });
    });

    it('marks only the active column', () => {
        expect(sortIcon(DEFAULT_DUMPING_SORT, 'diff')).toBe('↑');
        expect(sortIcon({ field: 'diff', dir: 'desc' }, 'diff')).toBe('↓');
        expect(sortIcon(DEFAULT_DUMPING_SORT, 'name')).toBe('↕');
    });
});

describe('violatorsByPartner', () => {
    it('groups by partner, most items first, keeping the deepest drop below RRP', () => {
        const result = violatorsByPartner([
            ...rows,
            row({ item_id: 4, partner_name: 'Moyo', partner_price: 3200, rrp_price: 4000 }),
            row({ item_id: 5, partner_name: 'Citrus', partner_price: 3880, rrp_price: 4000 }),
        ]);
        expect(result.map((v) => [v.partner, v.items, Math.round(v.worstPct)])).toEqual([
            ['Moyo', 2, -20],
            ['Rozetka', 2, -12],
            ['Citrus', 1, -3],
        ]);
    });

    it('returns nothing for an empty report', () => {
        expect(violatorsByPartner([])).toEqual([]);
    });
});
