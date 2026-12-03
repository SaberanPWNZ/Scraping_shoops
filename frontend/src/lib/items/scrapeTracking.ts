import type { PartnerPrice } from '#lib/api/items.ts';

export function attemptedSince(price: PartnerPrice, since: Date): boolean {
    const at = price.last_attempt_at ?? price.last_checked;
    return !!at && new Date(at) >= since;
}

export function allLinksAttempted(prices: PartnerPrice[], since: Date | null): boolean {
    return !!since && prices.every((price) => attemptedSince(price, since));
}

export function pendingLinkIds(prices: PartnerPrice[], since: Date | null): Set<number | null> {
    if (!since) return new Set();
    return new Set(prices.filter((price) => !attemptedSince(price, since)).map((price) => price.link_id));
}
