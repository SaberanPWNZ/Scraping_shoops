export const SHORT_DATE_TIME: Intl.DateTimeFormatOptions = { dateStyle: 'short', timeStyle: 'short' };
export const SHORT_DATE_LONG_TIME: Intl.DateTimeFormatOptions = { dateStyle: 'short', timeStyle: 'medium' };
export const DATE_ONLY: Intl.DateTimeFormatOptions = { day: '2-digit', month: '2-digit', year: 'numeric' };

export function formatDateTime(value: string | null | undefined, options?: Intl.DateTimeFormatOptions): string {
    return value ? new Date(value).toLocaleString('uk-UA', options) : '—';
}

export function formatPrice(value: number | null | undefined): string {
    return value === null || value === undefined ? '—' : `${value.toLocaleString('uk-UA')} ₴`;
}

export function priceVsRrpClass(price: number | null, rrp: number | null): string {
    if (price === null || rrp === null) return '';
    if (price < rrp) return 'text-red-600';
    if (price > rrp) return 'text-yellow-600';
    return 'text-green-600';
}
