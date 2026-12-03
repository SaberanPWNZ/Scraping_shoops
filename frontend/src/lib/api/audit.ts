import { api } from './client';
import type { Schemas } from './types';

export type AuditLogEntry = Schemas['AuditLogOut'];

export type AuditLogList = Schemas['Page_AuditLogOut_'];

export interface AuditLogFilters {
    user_id?: number;
    action?: string;
    resource_type?: string;
    from?: string;
    to?: string;
    q?: string;
    skip?: number;
    limit?: number;
}

export const auditApi = {
    list: (params: AuditLogFilters = {}) =>
        api.get<AuditLogList>('/admin/audit-logs', { params }),
};
