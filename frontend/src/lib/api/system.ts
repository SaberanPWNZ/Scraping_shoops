import { api } from './client';
import type { Schemas } from './types';

export type Health = Schemas['HealthOut'];

export type Stats = Schemas['StatsOut'];

export const systemApi = {
    health: () => api.get<Health>('/health'),
    stats: () => api.get<Stats>('/stats'),
};
