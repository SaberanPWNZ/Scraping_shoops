import type { Partner, PartnerResolve } from '#lib/api/partners.ts';

export type LinkHint =
    | { kind: 'mismatch'; owner: Partner }
    | { kind: 'unknown'; domain: string }
    | null;

export function linkHint(resolved: PartnerResolve | null, partnerId: number | ''): LinkHint {
    if (!resolved?.domain || partnerId === '') return null;
    if (!resolved.partner) return { kind: 'unknown', domain: resolved.domain };
    if (resolved.partner.id !== partnerId) return { kind: 'mismatch', owner: resolved.partner };
    return null;
}
