import { api } from './client';

export interface WebhookOut {
    id: number;
    url: string;
    is_active: boolean;
    on_price_change: boolean;
    on_availability_change: boolean;
    created_at: string;
}

export interface WebhookCreate {
    url: string;
    secret?: string;
    on_price_change?: boolean;
    on_availability_change?: boolean;
}

export interface WebhookUpdate {
    url?: string;
    secret?: string;
    is_active?: boolean;
    on_price_change?: boolean;
    on_availability_change?: boolean;
}

export const webhooksApi = {
    list: () => api.get<WebhookOut[]>('/webhooks/'),
    create: (data: WebhookCreate) => api.post<WebhookOut>('/webhooks/', data),
    update: (id: number, data: WebhookUpdate) => api.put<WebhookOut>(`/webhooks/${id}`, data),
    delete: (id: number) => api.delete(`/webhooks/${id}`),
};
