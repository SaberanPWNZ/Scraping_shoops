export const SHORT_DATE_TIME: Intl.DateTimeFormatOptions = { dateStyle: 'short', timeStyle: 'short' };
export const SHORT_DATE_LONG_TIME: Intl.DateTimeFormatOptions = { dateStyle: 'short', timeStyle: 'medium' };
export const DATE_ONLY: Intl.DateTimeFormatOptions = { day: '2-digit', month: '2-digit', year: 'numeric' };

export function formatDateTime(value: string | null | undefined, options?: Intl.DateTimeFormatOptions): string {
    return value ? new Date(value).toLocaleString('uk-UA', options) : '—';
}

export function formatPrice(value: number | null | undefined): string {
    return value === null || value === undefined ? '—' : `${value.toLocaleString('uk-UA')} ₴`;
}

export function formatAmount(value: number | null | undefined): string {
    if (value === null || value === undefined) return '—';
    return value.toLocaleString('uk-UA', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function priceVsRrpClass(price: number | null, rrp: number | null): string {
    if (price === null || rrp === null) return '';
    if (price < rrp) return 'text-red-600';
    if (price > rrp) return 'text-yellow-600';
    return 'text-green-600';
}

export function timeAgo(value: string | null): string {
    if (!value) return '—';
    const mins = Math.floor((Date.now() - new Date(value).getTime()) / 60000);
    if (mins < 1) return 'щойно';
    if (mins < 60) return `${mins} хв тому`;
    const hours = Math.floor(mins / 60);
    if (hours < 24) return `${hours} год тому`;
    return `${Math.floor(hours / 24)} дн тому`;
}

export function formatSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} Б`;
    if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} КБ`;
    return `${(bytes / 1024 / 1024).toFixed(1)} МБ`;
}
