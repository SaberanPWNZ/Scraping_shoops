import { api } from './client';
import type { Schemas } from './types';

export type Partner = Schemas['PartnerOut'];

export type PartnerItem = Schemas['PartnerItemOut'];

export type LinkHealth = Schemas['LinkProblemOut']['health'];

export type LinkProblem = Schemas['LinkProblemOut'];

export type PartnerDetail = Schemas['PartnerDetailOut'];

export type LinkOut = Schemas['LinkOut'];

export type PartnerDomain = Schemas['PartnerDomainOut'];

export type PartnerResolve = Schemas['PartnerResolveOut'];

export type ScrapeSample = Schemas['ScrapeSampleOut'];

export type DumpingItem = Schemas['DumpingItemOut'];

export type WeekStat = Schemas['WeekStatOut'];

export type PartnerReport = Schemas['PartnerReportOut'];

export type RrpViolation = Schemas['RrpViolationOut'];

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
    downloadEvidence: (id: number) =>
        api.get<Blob>(`/partners/evidence/${id}/download`, { responseType: 'blob' }),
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
