import { api } from './client';
import type { LinkHealth } from './partners';

export interface Item {
    id: number;
    name: string;
    description: string | null;
    original_url: string | null;
    image_url: string | null;
    category: string | null;
    brand: string | null;
    model: string | null;
    article: string | null;
    rrp_price: number | null;
    wholesale_price: number | null;
    missing_from_source_at: string | null;
    status: string | null;
    ean: string | null;
    warranty: string | null;
    any_available: boolean | null;
    partner_link_count: number;
    device_type: string | null;
}

export interface PartnerPrice {
    link_id: number | null;
    partner_id: number;
    partner_name: string;
    partner_slug: string;
    price: number | null;
    is_available: boolean;
    partner_url: string | null;
    partner_article: string | null;
    last_checked: string | null;
    health: LinkHealth | null;
    last_attempt_at: string | null;
    last_success_at: string | null;
    last_error: string | null;
    consecutive_failures: number;
}

export interface ItemDetail extends Item {
    partner_prices: PartnerPrice[];
}

export interface PriceHistoryPoint {
    partner_id: number;
    partner_name: string;
    price: number;
    is_available: boolean;
    recorded_at: string;
}

export interface PartnerInsight {
    partner_id: number;
    partner_name: string;
    min_30d: number | null;
    avg_90d: number | null;
    current_price: number | null;
    below_avg_90d: boolean;
}

export interface PriceInsights {
    partners: PartnerInsight[];
}

export interface DumpingRow {
    item_id: number;
    article: string | null;
    name: string;
    brand: string | null;
    rrp_price: number;
    wholesale_price: number | null;
    partner_price: number;
    diff: number;
    below_wholesale: boolean;
    is_available: boolean;
    partner_id: number;
    partner_name: string;
}

export const itemsApi = {
    list: (skip = 0, limit = 100) =>
        api.get<Item[]>(`/items/?skip=${skip}&limit=${limit}`),
    search: (name: string, limit = 20) =>
        api.get<Item[]>(`/items/search?name=${encodeURIComponent(name)}&limit=${limit}`),
    get: (id: number) =>
        api.get<ItemDetail>(`/items/${id}`),
    create: (data: Partial<Item>) =>
        api.post<Item>('/items/', data),
    update: (id: number, data: Partial<Item>) =>
        api.put<Item>(`/items/${id}`, data),
    delete: (id: number) =>
        api.delete(`/items/${id}`),
    addLink: (partnerId: number, data: { item_id: number; partner_url: string; partner_article?: string }) =>
        api.post(`/partners/${partnerId}/links`, data),
    deleteLink: (linkId: number) =>
        api.delete(`/partners/links/${linkId}`),
    deletePrice: (itemId: number, partnerId: number) =>
        api.delete(`/items/${itemId}/prices/${partnerId}`),
    updateLink: (linkId: number, data: { partner_url?: string; partner_article?: string }) =>
        api.put(`/partners/links/${linkId}`, data),
    scrapeLinks: (itemId: number) =>
        api.post<{ queued: number }>(`/items/${itemId}/scrape`),
    scrapeAll: () =>
        api.post<{ queued: number }>('/items/scrape-all'),
    scrapeBulk: (itemIds: number[]) =>
        api.post<{ queued: number }>('/items/scrape-bulk', { item_ids: itemIds }),
    deviceTypes: () =>
        api.get<string[]>('/items/device-types'),
    priceHistory: (itemId: number, days = 90) =>
        api.get<PriceHistoryPoint[]>(`/items/${itemId}/price-history?days=${days}`),
    priceInsights: (itemId: number) =>
        api.get<PriceInsights>(`/items/${itemId}/price-insights`),
    dumpingReport: () =>
        api.get<DumpingRow[]>('/items/dumping-report'),
    dumpingCsv: () =>
        api.get<Blob>('/items/dumping-csv', { responseType: 'blob' }),
};
