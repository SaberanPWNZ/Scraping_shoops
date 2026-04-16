import { api } from './client';

export interface ProductDataOut {
    id: number;
    title: string;
    price: number | null;
    rrp_price: number | null;
    article: string | null;
    ean: string | null;
    availability: string | null;
    image_url: string | null;
    scraped_at: string;
}

export interface LinkedItemOut {
    id: number;
    name: string;
    article: string | null;
}

export interface TrackedURL {
    id: number;
    url: string;
    partner: string;
    is_processed: boolean;
    scraped_data: ProductDataOut | null;
    linked_item: LinkedItemOut | null;
    created_at: string;
}

export const trackingApi = {
    list: () => api.get<TrackedURL[]>('/tracking/urls'),
    add: (url: string) => api.post<TrackedURL>('/tracking/urls', { url }),
    remove: (id: number) => api.delete(`/tracking/urls/${id}`),
    link: (id: number, itemId: number) =>
        api.post<TrackedURL>(`/tracking/urls/${id}/link`, { item_id: itemId }),
    unlink: (id: number) => api.delete<TrackedURL>(`/tracking/urls/${id}/link`),
    refresh: (id: number) => api.post<TrackedURL>(`/tracking/urls/${id}/refresh`),
};
