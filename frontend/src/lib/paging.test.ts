import { describe, expect, it } from 'vitest';
import { hasNext, hasPrev, nextSkip, prevSkip } from './paging';

describe('offset paging', () => {
    it('moves by one page and stops at the edges', () => {
        const first = { skip: 0, limit: 50, total: 120 };
        expect(hasPrev(first)).toBe(false);
        expect(hasNext(first)).toBe(true);
        expect(nextSkip(first)).toBe(50);
        expect(prevSkip(first)).toBe(0);

        const last = { skip: 100, limit: 50, total: 120 };
        expect(hasNext(last)).toBe(false);
        expect(nextSkip(last)).toBe(100);
        expect(prevSkip(last)).toBe(50);
    });

    it('has no next page when everything fits', () => {
        expect(hasNext({ skip: 0, limit: 50, total: 50 })).toBe(false);
        expect(hasNext({ skip: 0, limit: 50, total: 0 })).toBe(false);
    });
});
