import { describe, expect, it } from 'vitest';
import type { Partner } from '#lib/api/partners.ts';
import { linkHint } from './partnerDomains';

const rozetka: Partner = { id: 1, name: 'Rozetka', slug: 'rozetka', web_site: null, is_active: true, logo_url: null };

describe('linkHint', () => {
    it('stays silent until there is a domain and a chosen partner', () => {
        expect(linkHint(null, 1)).toBeNull();
        expect(linkHint({ domain: '', partner: null }, 1)).toBeNull();
        expect(linkHint({ domain: 'rozetka.com.ua', partner: rozetka }, '')).toBeNull();
    });

    it('is silent when the domain belongs to the chosen partner', () => {
        expect(linkHint({ domain: 'rozetka.com.ua', partner: rozetka }, 1)).toBeNull();
    });

    it('points to the owner when another partner is chosen', () => {
        expect(linkHint({ domain: 'rozetka.com.ua', partner: rozetka }, 2)).toEqual({ kind: 'mismatch', owner: rozetka });
    });

    it('reports a domain no partner owns', () => {
        expect(linkHint({ domain: 'nowhere.ua', partner: null }, 2)).toEqual({ kind: 'unknown', domain: 'nowhere.ua' });
    });
});
