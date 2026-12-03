import type { AuditLogFilters } from '#lib/api/audit.ts';

export interface AuditFilterForm {
    userId: string;
    action: string;
    resource: string;
    query: string;
    from: string;
    to: string;
}

export const EMPTY_AUDIT_FILTERS: AuditFilterForm = { userId: '', action: '', resource: '', query: '', from: '', to: '' };

export function auditQuery(form: AuditFilterForm, skip: number, limit: number): AuditLogFilters {
    const params: AuditLogFilters = { skip, limit };
    const userId = Number(form.userId);
    if (form.userId.trim() && Number.isInteger(userId)) params.user_id = userId;
    if (form.action.trim()) params.action = form.action.trim();
    if (form.resource.trim()) params.resource_type = form.resource.trim();
    if (form.query.trim()) params.q = form.query.trim();
    if (form.from) params.from = new Date(form.from).toISOString();
    if (form.to) params.to = new Date(form.to).toISOString();
    return params;
}

export function statusClass(code: number | null): string {
    if (code === null) return 'text-slate-400 bg-slate-500/10 border-slate-500/20';
    if (code >= 500) return 'text-red-400 bg-red-500/10 border-red-500/20';
    if (code >= 400) return 'text-amber-400 bg-amber-500/10 border-amber-500/20';
    if (code >= 300) return 'text-sky-400 bg-sky-500/10 border-sky-500/20';
    return 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20';
}

export function methodClass(method: string): string {
    switch (method) {
        case 'POST':
            return 'text-emerald-300 bg-emerald-500/10 border-emerald-500/25';
        case 'PUT':
        case 'PATCH':
            return 'text-amber-300 bg-amber-500/10 border-amber-500/25';
        case 'DELETE':
            return 'text-red-300 bg-red-500/10 border-red-500/25';
        default:
            return 'text-slate-300 bg-white/5 border-white/10';
    }
}
