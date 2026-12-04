import type { DumpingRow } from '#lib/api/items.ts';

export type DumpingSortField = 'partner_name' | 'article' | 'name' | 'brand' | 'partner_price' | 'rrp_price' | 'diff';

export interface DumpingSort {
    field: DumpingSortField;
    dir: 'asc' | 'desc';
}

export interface DumpingFilters {
    partner: string;
    brand: string;
    query: string;
}

export const DEFAULT_DUMPING_SORT: DumpingSort = { field: 'diff', dir: 'asc' };

export function filterDumping(rows: DumpingRow[], filters: DumpingFilters): DumpingRow[] {
    const query = filters.query.trim().toLowerCase();
    return rows.filter(
        (row) =>
            (!filters.partner || row.partner_name === filters.partner) &&
            (!filters.brand || row.brand === filters.brand) &&
            (!query || row.name.toLowerCase().includes(query) || (row.article ?? '').toLowerCase().includes(query))
    );
}

export function sortDumping(rows: DumpingRow[], sort: DumpingSort): DumpingRow[] {
    const sign = sort.dir === 'asc' ? 1 : -1;
    return [...rows].sort((a, b) => {
        let av = a[sort.field];
        let bv = b[sort.field];
        if (av === null || av === undefined) av = typeof bv === 'number' ? -Infinity : '';
        if (bv === null || bv === undefined) bv = typeof av === 'number' ? -Infinity : '';
        if (typeof av === 'string' && typeof bv === 'string') return sign * av.localeCompare(bv);
        return sign * ((av as number) - (bv as number));
    });
}

export function nextSort(sort: DumpingSort, field: DumpingSortField): DumpingSort {
    if (sort.field !== field) return { field, dir: 'asc' };
    return { field, dir: sort.dir === 'asc' ? 'desc' : 'asc' };
}

export function sortIcon(sort: DumpingSort, field: DumpingSortField): string {
    if (sort.field !== field) return '↕';
    return sort.dir === 'asc' ? '↑' : '↓';
}

export interface PartnerViolators {
    partner: string;
    items: number;
    worstPct: number;
}

export function violatorsByPartner(rows: DumpingRow[]): PartnerViolators[] {
    const byPartner = new Map<string, PartnerViolators>();
    for (const row of rows) {
        const pct = row.rrp_price ? ((row.partner_price - row.rrp_price) / row.rrp_price) * 100 : 0;
        const entry = byPartner.get(row.partner_name) ?? { partner: row.partner_name, items: 0, worstPct: 0 };
        entry.items += 1;
        entry.worstPct = Math.min(entry.worstPct, pct);
        byPartner.set(row.partner_name, entry);
    }
    return [...byPartner.values()].sort(
        (a, b) => b.items - a.items || a.worstPct - b.worstPct || a.partner.localeCompare(b.partner)
    );
}
