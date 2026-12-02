import { describe, expect, it } from 'vitest';
import { cleanMapping, columnLetter, columnOptions, columnRef, isTableFile, matchOption, normalizeHeader } from './catalog';

describe('columnLetter', () => {
    it.each([
        [0, 'A'],
        [25, 'Z'],
        [26, 'AA'],
        [51, 'AZ'],
        [701, 'ZZ'],
        [702, 'AAA'],
    ])('%i -> %s', (index, letter) => {
        expect(columnLetter(index)).toBe(letter);
    });
});

describe('normalizeHeader', () => {
    it('trims, collapses spaces and lowercases', () => {
        expect(normalizeHeader('  Оптова   Ціна ')).toBe('оптова ціна');
    });
});

describe('columnRef', () => {
    const headers = ['Артикул', '', 'Ціна', 'ціна ', 'Назва '];

    it('uses the trimmed header when it is unique', () => {
        expect(columnRef(headers, 0)).toBe('Артикул');
        expect(columnRef(headers, 4)).toBe('Назва');
    });

    it('falls back to the letter for empty or repeated headers', () => {
        expect(columnRef(headers, 1)).toBe('#B');
        expect(columnRef(headers, 2)).toBe('#C');
        expect(columnRef(headers, 3)).toBe('#D');
    });
});

describe('columnOptions', () => {
    it('labels every column with its letter', () => {
        expect(columnOptions(['Артикул', ' '])).toEqual([
            { ref: 'Артикул', label: 'A: Артикул' },
            { ref: '#B', label: 'B: (без назви)' },
        ]);
    });
});

describe('matchOption', () => {
    const options = columnOptions(['Артикул', 'Оптова ціна', '']);

    it('keeps an exact ref', () => {
        expect(matchOption(options, '#C')).toBe('#C');
    });

    it('matches a header that differs only in case and spacing', () => {
        expect(matchOption(options, ' оптова  ЦІНА')).toBe('Оптова ціна');
    });

    it('returns empty for unknown or missing refs', () => {
        expect(matchOption(options, 'РРЦ')).toBe('');
        expect(matchOption(options, undefined)).toBe('');
        expect(matchOption(options, '')).toBe('');
    });
});

describe('cleanMapping', () => {
    it('drops fields without a column', () => {
        expect(cleanMapping({ article: 'Артикул', name: '#B', ean: '' })).toEqual({ article: 'Артикул', name: '#B' });
    });
});

describe('isTableFile', () => {
    it.each([
        ['прайс.xlsx', true],
        ['PRICE.CSV', true],
        ['price.xlsm', true],
        ['price.xls', false],
        ['price.pdf', false],
        ['xlsx', false],
    ])('%s -> %s', (name, ok) => {
        expect(isTableFile(name)).toBe(ok);
    });
});
