import { describe, expect, it } from 'vitest';
import type { Subscription } from '#lib/api/subscriptions.ts';
import { findSubscription, subscriptionMode, subscriptionTitle } from './subscriptions';

function sub(id: number, target: { item?: [number, string]; partner?: [number, string] }, onlyRrp = false): Subscription {
    return {
        id,
        item_id: target.item?.[0] ?? null,
        item_name: target.item?.[1] ?? null,
        partner_id: target.partner?.[0] ?? null,
        partner_name: target.partner?.[1] ?? null,
        partner_slug: target.partner ? target.partner[1].toLowerCase() : null,
        only_rrp: onlyRrp,
        created_at: '2026-12-05T10:00:00Z',
    };
}

const LIST = [sub(1, { item: [7, 'Wacom'] }), sub(2, { partner: [7, 'Rozetka'] }, true)];

describe('subscriptions', () => {
    it('tells item and partner subscriptions with the same id apart', () => {
        expect(findSubscription(LIST, { itemId: 7 })?.id).toBe(1);
        expect(findSubscription(LIST, { partnerId: 7 })?.id).toBe(2);
        expect(findSubscription(LIST, { itemId: 8 })).toBeNull();
    });

    it('maps a subscription to its mode and title', () => {
        expect(LIST.map(subscriptionMode)).toEqual(['all', 'rrp']);
        expect(subscriptionMode(null)).toBe('off');
        expect(LIST.map(subscriptionTitle)).toEqual(['Wacom', 'Rozetka']);
    });
});
