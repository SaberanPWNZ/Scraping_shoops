import { api } from './client';

export interface BlockedIP {
    id: number;
    ip_address: string;
    reason: string | null;
    blocked_by_id: number | null;
    expires_at: string | null;
    created_at: string | null;
}

export interface BlockedIPList {
    total: number;
    skip: number;
    limit: number;
    items: BlockedIP[];
}

export interface BlockedIPCreate {
    ip_address: string;
    reason?: string;
    expires_at?: string;
}

export const ipBlocksApi = {
    list: (params: { skip?: number; limit?: number } = {}) =>
        api.get<BlockedIPList>('/admin/ip-blocks', { params }),
    create: (data: BlockedIPCreate) => api.post<BlockedIP>('/admin/ip-blocks', data),
    remove: (ip: string) => api.delete(`/admin/ip-blocks/${encodeURIComponent(ip)}`),
};
