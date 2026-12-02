export const TABLE_FILE_ACCEPT = '.xlsx,.xlsm,.csv';

export interface ColumnOption {
    ref: string;
    label: string;
}

export function normalizeHeader(text: string): string {
    return (text ?? '').trim().replace(/\s+/g, ' ').toLowerCase();
}

export function columnLetter(index: number): string {
    let letters = '';
    let n = index + 1;
    while (n > 0) {
        const rest = (n - 1) % 26;
        letters = String.fromCharCode(65 + rest) + letters;
        n = Math.floor((n - 1) / 26);
    }
    return letters;
}

export function columnRef(headers: string[], index: number): string {
    const name = normalizeHeader(headers[index] ?? '');
    const unique = name && headers.filter((h) => normalizeHeader(h) === name).length === 1;
    return unique ? headers[index].trim() : `#${columnLetter(index)}`;
}

export function columnOptions(headers: string[]): ColumnOption[] {
    return headers.map((header, index) => ({
        ref: columnRef(headers, index),
        label: `${columnLetter(index)}: ${header.trim() || '(без назви)'}`,
    }));
}

export function matchOption(options: ColumnOption[], ref: string | undefined): string {
    if (!ref) return '';
    const exact = options.find((o) => o.ref === ref);
    if (exact) return exact.ref;
    const wanted = normalizeHeader(ref);
    return options.find((o) => normalizeHeader(o.ref) === wanted)?.ref ?? '';
}

export function cleanMapping(mapping: Record<string, string>): Record<string, string> {
    return Object.fromEntries(Object.entries(mapping).filter(([, ref]) => ref));
}

export function isTableFile(name: string): boolean {
    const extension = name.slice(name.lastIndexOf('.')).toLowerCase();
    return name.includes('.') && TABLE_FILE_ACCEPT.split(',').includes(extension);
}
