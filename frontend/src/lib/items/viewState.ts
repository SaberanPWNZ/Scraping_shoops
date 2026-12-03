import type { Availability, ItemFilters, SortDir, SortField } from './listing';

export interface ItemsView {
    query: string;
    filters: ItemFilters;
    sortField: SortField;
    sortDir: SortDir;
    page: number;
}

export function defaultView(): ItemsView {
    return {
        query: '',
        filters: { brand: '', deviceType: '', availability: 'all' },
        sortField: 'name',
        sortDir: 'asc',
        page: 1,
    };
}

const SORT_FIELDS: SortField[] = ['name', 'article', 'brand', 'rrp_price'];
const AVAILABILITY: Availability[] = ['all', 'available', 'unavailable'];

function pick<T>(value: unknown, allowed: readonly T[], fallback: T): T {
    return allowed.includes(value as T) ? (value as T) : fallback;
}

function text(value: unknown, fallback: string): string {
    return typeof value === 'string' ? value : fallback;
}

export function parseView(raw: string | null): ItemsView {
    const fallback = defaultView();
    let saved: Record<string, unknown>;
    try {
        saved = JSON.parse(raw ?? 'null');
    } catch {
        return fallback;
    }
    if (!saved || typeof saved !== 'object') return fallback;
    const filters = (saved.filters ?? {}) as Record<string, unknown>;
    const page = Number(saved.page ?? saved.currentPage);
    return {
        query: text(saved.query, fallback.query),
        filters: {
            brand: text(filters.brand, ''),
            deviceType: text(filters.deviceType, ''),
            availability: pick(filters.availability, AVAILABILITY, 'all'),
        },
        sortField: pick(saved.sortField, SORT_FIELDS, fallback.sortField),
        sortDir: pick(saved.sortDir, ['asc', 'desc'] as const, fallback.sortDir),
        page: Number.isInteger(page) && page > 0 ? page : 1,
    };
}
