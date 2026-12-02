import { afterEach, describe, expect, it, vi } from 'vitest';
import { formatAmount, formatDateTime, formatPrice, formatSize, priceVsRrpClass, timeAgo } from './format';

describe('formatPrice', () => {
    it('shows a dash for missing prices', () => {
        expect(formatPrice(null)).toBe('—');
        expect(formatPrice(undefined)).toBe('—');
    });

    it('keeps zero and adds the currency', () => {
        expect(formatPrice(0)).toBe('0 ₴');
        expect(formatPrice(12999)).toMatch(/^12\s999 ₴$/);
    });
});

describe('formatDateTime', () => {
    it('shows a dash for missing dates', () => {
        expect(formatDateTime(null)).toBe('—');
        expect(formatDateTime('')).toBe('—');
    });
});

describe('priceVsRrpClass', () => {
    it.each([
        [900, 1000, 'text-red-600'],
        [1100, 1000, 'text-yellow-600'],
        [1000, 1000, 'text-green-600'],
        [null, 1000, ''],
        [1000, null, ''],
    ])('%s vs %s', (price, rrp, cls) => {
        expect(priceVsRrpClass(price, rrp)).toBe(cls);
    });
});

describe('timeAgo', () => {
    afterEach(() => {
        vi.useRealTimers();
    });

    it.each([
        ['2026-12-02T11:59:40Z', 'щойно'],
        ['2026-12-02T11:15:00Z', '45 хв тому'],
        ['2026-12-02T07:00:00Z', '5 год тому'],
        ['2026-11-29T12:00:00Z', '3 дн тому'],
    ])('%s -> %s', (value, text) => {
        vi.useFakeTimers();
        vi.setSystemTime(new Date('2026-12-02T12:00:00Z'));
        expect(timeAgo(value)).toBe(text);
    });

    it('shows a dash for missing dates', () => {
        expect(timeAgo(null)).toBe('—');
    });
});

describe('formatSize', () => {
    it.each([
        [512, '512 Б'],
        [2048, '2 КБ'],
        [1536 * 1024, '1.5 МБ'],
    ])('%i -> %s', (bytes, text) => {
        expect(formatSize(bytes)).toBe(text);
    });
});

describe('formatAmount', () => {
    it('always shows two decimals', () => {
        expect(formatAmount(null)).toBe('—');
        expect(formatAmount(-499)).toMatch(/^-499,00$/);
        expect(formatAmount(12999.5)).toMatch(/^12\s999,50$/);
    });
});
