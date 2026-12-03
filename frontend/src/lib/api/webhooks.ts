import { api } from './client';
import type { Schemas } from './types';

export type WebhookOut = Schemas['WebhookOut'];

export type WebhookCreate = Schemas['WebhookCreate'];

export type WebhookUpdate = Schemas['WebhookUpdate'];

export const webhooksApi = {
    list: () => api.get<WebhookOut[]>('/webhooks/'),
    create: (data: WebhookCreate) => api.post<WebhookOut>('/webhooks/', data),
    update: (id: number, data: WebhookUpdate) => api.put<WebhookOut>(`/webhooks/${id}`, data),
    delete: (id: number) => api.delete(`/webhooks/${id}`),
};
