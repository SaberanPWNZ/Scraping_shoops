import { api } from './client';

export interface Partner {
    id: number;
    name: string;
    slug: string;
    web_site: string | null;
    is_active: boolean;
    logo_url: string | null;
}

export interface PartnerItem {
    id: number;
    article: string | null;
    partner_url: string;
    price: number | null;
    availability: string | null;
    item_id: number;
    item_name: string;
    item_rrp_price: number | null;
    health: LinkHealth | null;
    last_attempt_at: string | null;
    last_success_at: string | null;
    last_error: string | null;
    consecutive_failures: number;
}

export type LinkHealth = 'ok' | 'warning' | 'stale' | 'failing' | 'pending';

export interface LinkProblem {
    link_id: number;
    item_id: number;
    item_name: string;
    partner_id: number;
    partner_name: string;
    partner_slug: string;
    partner_url: string;
    health: LinkHealth;
    last_attempt_at: string | null;
    last_success_at: string | null;
    last_error: string | null;
    consecutive_failures: number;
}

export interface PartnerDetail extends Partner {
    items: PartnerItem[];
}

export interface LinkOut {
    id: number;
    item_id: number;
    partner_id: number;
    partner_url: string;
    partner_article: string | null;
    is_active: boolean;
}

export interface PartnerDomain {
    id: number;
    partner_id: number;
    domain: string;
}

export interface PartnerResolve {
    domain: string;
    partner: Partner | null;
}

export interface ScrapeSample {
    id: number;
    partner_id: number;
    partner_name: string;
    partner_slug: string;
    url: string;
    reason: string;
    page_size: number;
    created_at: string;
}

export interface DumpingItem {
    item_id: number;
    article: string | null;
    name: string;
    price: number;
    rrp: number;
    deviation_pct: number;
    wholesale: number | null;
    below_wholesale: boolean;
    url: string;
}

export interface WeekStat {
    week_start: string;
    observed: number;
    below_rrp: number;
}

export interface PartnerReport {
    partner_id: number;
    name: string;
    slug: string;
    generated_at: string;
    links: number;
    in_stock: number;
    out_of_stock: number;
    no_price: number;
    with_rrp: number;
    below_rrp: number;
    at_rrp: number;
    above_rrp: number;
    below_wholesale: number;
    failing_links: number;
    avg_deviation_pct: number | null;
    dumping: DumpingItem[];
    weeks: WeekStat[];
}

export const partnersApi = {
    list: () => api.get<Partner[]>('/partners/'),
    get: (slug: string) => api.get<PartnerDetail>(`/partners/${slug}`),
    create: (data: { name: string; web_site?: string }) =>
        api.post<Partner>('/partners/', data),
    update: (id: number, data: { name?: string; web_site?: string; is_active?: boolean; logo_url?: string | null }) =>
        api.put<Partner>(`/partners/${id}`, data),
    delete: (id: number) => api.delete(`/partners/${id}`),
    addLink: (partnerId: number, data: { item_id: number; partner_url: string; partner_article?: string }) =>
        api.post<LinkOut>(`/partners/${partnerId}/links`, data),
    deleteLink: (linkId: number) => api.delete(`/partners/links/${linkId}`),
    problemLinks: () => api.get<LinkProblem[]>('/partners/links/problems'),
    scrapeSamples: () => api.get<ScrapeSample[]>('/partners/scrape-samples'),
    downloadScrapeSample: (id: number) =>
        api.get<Blob>(`/partners/scrape-samples/${id}/download`, { responseType: 'blob' }),
    scrapePartner: (partnerId: number) => api.post<{ queued: number }>(`/partners/${partnerId}/scrape`),
    resolve: (url: string) => api.get<PartnerResolve>('/partners/resolve', { params: { url } }),
    domains: (partnerId: number) => api.get<PartnerDomain[]>(`/partners/${partnerId}/domains`),
    addDomain: (partnerId: number, domain: string) =>
        api.post<PartnerDomain>(`/partners/${partnerId}/domains`, { domain }),
    deleteDomain: (partnerId: number, domainId: number) =>
        api.delete(`/partners/${partnerId}/domains/${domainId}`),
    exportCsv: (slug: string) => api.get<Blob>(`/partners/${slug}/csv`, { responseType: 'blob' }),
    report: (slug: string, weeks: number) =>
        api.get<PartnerReport>(`/partners/${encodeURIComponent(slug)}/report`, { params: { weeks } }),
    reportXlsx: (slug: string, weeks: number) =>
        api.get<Blob>(`/partners/${encodeURIComponent(slug)}/report/xlsx`, { params: { weeks }, responseType: 'blob' }),
};
