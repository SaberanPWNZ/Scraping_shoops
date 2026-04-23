import { api } from './client';

export interface AuditLogEntry {
    id: number;
    user_id: number | null;
    user_email: string | null;
    method: string;
    path: string;
    status_code: number;
    action: string;
    resource_type: string | null;
    resource_id: number | null;
    payload: unknown;
    query: string | null;
    ip_address: string | null;
    user_agent: string | null;
    created_at: string | null;
}

export interface AuditLogList {
    total: number;
    skip: number;
    limit: number;
    items: AuditLogEntry[];
}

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
