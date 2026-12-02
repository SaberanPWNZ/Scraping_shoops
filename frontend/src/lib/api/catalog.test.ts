import { describe, expect, it } from 'vitest';
import { sheetUrl, uploadForm } from './catalog';

describe('sheetUrl', () => {
    it('opens the tab when a gid is known', () => {
        expect(sheetUrl({ sheet_id: 'abc123', gid: '42' })).toBe('https://docs.google.com/spreadsheets/d/abc123/edit#gid=42');
    });

    it('opens the first tab otherwise', () => {
        expect(sheetUrl({ sheet_id: 'abc123', gid: '' })).toBe('https://docs.google.com/spreadsheets/d/abc123/edit');
    });
});

describe('uploadForm', () => {
    it('sends the file with its name and extra fields', () => {
        const form = uploadForm(new Blob(['a;b']), { sheet_name: 'Wacom' }, 'прайс.csv');
        expect((form.get('file') as File).name).toBe('прайс.csv');
        expect(form.get('sheet_name')).toBe('Wacom');
    });
});
