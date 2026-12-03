import type { Item } from '#lib/api/items.ts';

export type SortField = 'name' | 'article' | 'brand' | 'rrp_price';
export type SortDir = 'asc' | 'desc';
export type Availability = 'all' | 'available' | 'unavailable';

export interface ItemFilters {
    brand: string;
    deviceType: string;
    availability: Availability;
}

export function sheetSaysInStock(item: Item): boolean {
    return (item.status ?? '').toLowerCase().includes('наявн');
}

function isAvailable(item: Item): boolean {
    return sheetSaysInStock(item) || item.any_available === true;
}

export function filterItems(items: Item[], filters: ItemFilters): Item[] {
    return items.filter(
        (item) =>
            (filters.availability === 'all' || isAvailable(item) === (filters.availability === 'available')) &&
            (!filters.brand || item.brand === filters.brand) &&
            (!filters.deviceType || item.device_type === filters.deviceType)
    );
}

export function sortItems(items: Item[], field: SortField, dir: SortDir): Item[] {
    const missing = field === 'rrp_price' ? -Infinity : '';
    const sign = dir === 'asc' ? 1 : -1;
    return [...items].sort((a, b) => {
        const av = a[field] ?? missing;
        const bv = b[field] ?? missing;
        if (typeof av === 'string' && typeof bv === 'string') return sign * av.localeCompare(bv);
        return sign * ((av as number) - (bv as number));
    });
}

export function uniqueSorted(values: (string | null | undefined)[]): string[] {
    return [...new Set(values.filter(Boolean) as string[])].sort();
}

export function itemsCsv(items: Item[]): string {
    const header = ['Артикул', 'Назва', 'Бренд', 'Тип', 'EAN', 'РРЦ', 'Статус', 'Посилань'];
    const rows = items.map((i) => [
        i.article ?? '',
        i.name,
        i.brand ?? '',
        i.device_type ?? '',
        i.ean ?? '',
        i.rrp_price ?? '',
        i.status ?? '',
        i.partner_link_count,
    ]);
    return [header, ...rows].map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(',')).join('\n');
}
