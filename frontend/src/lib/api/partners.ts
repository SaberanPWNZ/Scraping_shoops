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
    scrapePartner: (partnerId: number) => api.post<{ queued: number }>(`/partners/${partnerId}/scrape`),
    exportCsv: (slug: string) => api.get<Blob>(`/partners/${slug}/csv`, { responseType: 'blob' }),
};
