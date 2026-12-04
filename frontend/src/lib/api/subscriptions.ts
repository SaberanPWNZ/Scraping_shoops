import { api } from './client';
import type { Schemas } from './types';

export type Subscription = Schemas['SubscriptionOut'];

export type SubscriptionIn = Schemas['SubscriptionIn'];

export const subscriptionsApi = {
    list: () => api.get<Subscription[]>('/subscriptions/'),
    subscribe: (data: SubscriptionIn) => api.put<Subscription>('/subscriptions/', data),
    delete: (id: number) => api.delete(`/subscriptions/${id}`),
};
