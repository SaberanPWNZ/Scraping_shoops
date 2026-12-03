import { describe, expect, it } from 'vitest';
import { defaultView, parseView } from './viewState';

describe('parseView', () => {
    it('falls back to defaults for missing or broken data', () => {
        expect(parseView(null)).toEqual(defaultView());
        expect(parseView('{oops')).toEqual(defaultView());
        expect(parseView('42')).toEqual(defaultView());
    });

    it('hands out a fresh default each time', () => {
        const view = parseView(null);
        view.filters.brand = 'Wacom';
        expect(parseView(null).filters.brand).toBe('');
    });

    it('restores a saved view, including the older currentPage key', () => {
        const raw = JSON.stringify({
            query: 'wacom',
            filters: { brand: 'Wacom', availability: 'available' },
            sortField: 'rrp_price',
            sortDir: 'desc',
            currentPage: 3,
        });
        expect(parseView(raw)).toEqual({
            query: 'wacom',
            filters: { brand: 'Wacom', deviceType: '', availability: 'available' },
            sortField: 'rrp_price',
            sortDir: 'desc',
            page: 3,
        });
    });

    it('drops values the page cannot show', () => {
        const raw = JSON.stringify({ sortField: 'price; drop', sortDir: 'up', page: -2, filters: { availability: 'maybe' } });
        const view = parseView(raw);
        expect(view.sortField).toBe('name');
        expect(view.sortDir).toBe('asc');
        expect(view.page).toBe(1);
        expect(view.filters.availability).toBe('all');
    });
});
