import { api } from './client';
import type { Schemas } from './types';

export type Item = Schemas['ItemListOut'];

export type PartnerPrice = Schemas['PartnerPriceOut'];

export type ItemDetail = Schemas['ItemDetailOut'];

export type PriceHistoryPoint = Schemas['PriceHistoryPointOut'];

export type RrpChange = Schemas['RrpChangeOut'];

export type PartnerInsight = Schemas['PartnerInsight'];

export type PriceInsights = Schemas['PriceInsightsOut'];

export type DumpingRow = Schemas['DumpingRowOut'];

export type QueuedRun = Schemas['QueuedRunOut'];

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
        api.post<QueuedRun>('/items/scrape-all'),
    scrapeBulk: (itemIds: number[]) =>
        api.post<QueuedRun>('/items/scrape-bulk', { item_ids: itemIds }),
    deviceTypes: () =>
        api.get<string[]>('/items/device-types'),
    priceHistory: (itemId: number, days = 90) =>
        api.get<PriceHistoryPoint[]>(`/items/${itemId}/price-history?days=${days}`),
    rrpHistory: (itemId: number) =>
        api.get<RrpChange[]>(`/items/${itemId}/rrp-history`),
    priceInsights: (itemId: number) =>
        api.get<PriceInsights>(`/items/${itemId}/price-insights`),
    dumpingReport: () =>
        api.get<DumpingRow[]>('/items/dumping-report'),
    dumpingCsv: () =>
        api.get<Blob>('/items/dumping-csv', { responseType: 'blob' }),
};
