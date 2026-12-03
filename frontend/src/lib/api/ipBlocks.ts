import { api } from './client';
import type { Schemas } from './types';

export type BlockedIP = Schemas['BlockedIPOut'];

export type BlockedIPList = Schemas['Page_BlockedIPOut_'];

export type BlockedIPCreate = Schemas['BlockedIPCreate'];

export const ipBlocksApi = {
    list: (params: { skip?: number; limit?: number } = {}) =>
        api.get<BlockedIPList>('/admin/ip-blocks', { params }),
    create: (data: BlockedIPCreate) => api.post<BlockedIP>('/admin/ip-blocks', data),
    remove: (ip: string) => api.delete(`/admin/ip-blocks/${encodeURIComponent(ip)}`),
};
