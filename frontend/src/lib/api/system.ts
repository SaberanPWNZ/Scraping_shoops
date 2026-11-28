import { api } from './client';

export interface Health {
    api: boolean;
    database: boolean;
    redis: boolean;
    celery: boolean;
    healthy: boolean;
}

export interface Stats {
    total_items: number;
    active_partners: number;
    completed_tasks: number;
    total_links: number;
    available_items: number;
    dumping_count: number;
}

export const systemApi = {
    health: () => api.get<Health>('/health'),
    stats: () => api.get<Stats>('/stats'),
};
