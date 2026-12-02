import { describe, expect, it } from 'vitest';
import { sheetUrl } from './catalog';

describe('sheetUrl', () => {
    it('opens the tab when a gid is known', () => {
        expect(sheetUrl({ sheet_id: 'abc123', gid: '42' })).toBe('https://docs.google.com/spreadsheets/d/abc123/edit#gid=42');
    });

    it('opens the first tab otherwise', () => {
        expect(sheetUrl({ sheet_id: 'abc123', gid: '' })).toBe('https://docs.google.com/spreadsheets/d/abc123/edit');
    });
});
