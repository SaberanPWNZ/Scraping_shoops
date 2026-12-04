import type { Subscription } from '#lib/api/subscriptions.ts';

export type SubscriptionMode = 'off' | 'all' | 'rrp';

export const SUBSCRIPTION_MODES: { value: SubscriptionMode; label: string }[] = [
    { value: 'off', label: 'Не стежити' },
    { value: 'all', label: 'Усі зміни' },
    { value: 'rrp', label: 'Лише перетин РРЦ' },
];

export interface SubscriptionTarget {
    itemId?: number;
    partnerId?: number;
}

export function findSubscription(list: Subscription[], target: SubscriptionTarget): Subscription | null {
    return (
        list.find((s) =>
            target.itemId !== undefined ? s.item_id === target.itemId : s.partner_id === target.partnerId
        ) ?? null
    );
}

export function subscriptionMode(subscription: Subscription | null): SubscriptionMode {
    if (!subscription) return 'off';
    return subscription.only_rrp ? 'rrp' : 'all';
}

export function subscriptionTitle(subscription: Subscription): string {
    return subscription.item_name ?? subscription.partner_name ?? '';
}
