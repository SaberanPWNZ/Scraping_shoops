import { describe, expect, it } from 'vitest';
import type { PartnerPrice } from '#lib/api/items.ts';
import { allLinksAttempted, attemptedSince, pendingLinkIds } from './scrapeTracking';

function price(link_id: number, last_attempt_at: string | null, last_checked: string | null = null): PartnerPrice {
    return {
        link_id,
        partner_id: link_id,
        partner_name: 'Shop',
        partner_slug: 'shop',
        price: 100,
        is_available: true,
        partner_url: 'https://shop.ua/p',
        partner_article: null,
        last_checked,
        health: null,
        last_attempt_at,
        last_success_at: null,
        last_error: null,
        consecutive_failures: 0,
    };
}

const started = new Date('2026-12-02T10:00:00Z');
const done = price(1, '2026-12-02T10:00:05Z');
const waiting = price(2, '2026-12-02T09:00:00Z');
const checkedOnly = price(3, null, '2026-12-02T10:01:00Z');

describe('attemptedSince', () => {
    it('uses the last attempt, else the last check', () => {
        expect(attemptedSince(done, started)).toBe(true);
        expect(attemptedSince(waiting, started)).toBe(false);
        expect(attemptedSince(checkedOnly, started)).toBe(true);
        expect(attemptedSince(price(4, null), started)).toBe(false);
    });
});

describe('allLinksAttempted', () => {
    it('is false until every link was tried after the start', () => {
        expect(allLinksAttempted([done, checkedOnly], started)).toBe(true);
        expect(allLinksAttempted([done, waiting], started)).toBe(false);
        expect(allLinksAttempted([done], null)).toBe(false);
    });
});

describe('pendingLinkIds', () => {
    it('lists links not tried yet, nothing before a start', () => {
        expect([...pendingLinkIds([done, waiting, checkedOnly], started)]).toEqual([2]);
        expect(pendingLinkIds([waiting], null).size).toBe(0);
    });
});
