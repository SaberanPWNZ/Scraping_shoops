import { describe, expect, it } from 'vitest';
import { EMPTY_AUDIT_FILTERS, auditQuery, methodClass, statusClass } from './audit';

describe('auditQuery', () => {
    it('sends only filled filters, trimmed', () => {
        expect(auditQuery(EMPTY_AUDIT_FILTERS, 0, 50)).toEqual({ skip: 0, limit: 50 });
        expect(
            auditQuery({ ...EMPTY_AUDIT_FILTERS, userId: ' 7 ', action: ' item.create ', query: 'a@b.ua' }, 50, 50)
        ).toEqual({ skip: 50, limit: 50, user_id: 7, action: 'item.create', q: 'a@b.ua' });
    });

    it('ignores a user id that is not a whole number', () => {
        expect(auditQuery({ ...EMPTY_AUDIT_FILTERS, userId: '1.5' }, 0, 50).user_id).toBeUndefined();
    });

    it('converts local date-time inputs to ISO', () => {
        const params = auditQuery({ ...EMPTY_AUDIT_FILTERS, from: '2026-12-01T10:00' }, 0, 50);
        expect(params.from).toBe(new Date('2026-12-01T10:00').toISOString());
    });
});

describe('badge classes', () => {
    it('colours status codes by class', () => {
        expect(statusClass(null)).toContain('slate');
        expect(statusClass(201)).toContain('emerald');
        expect(statusClass(302)).toContain('sky');
        expect(statusClass(404)).toContain('amber');
        expect(statusClass(500)).toContain('red');
    });

    it('colours methods by effect', () => {
        expect(methodClass('DELETE')).toContain('red');
        expect(methodClass('PATCH')).toBe(methodClass('PUT'));
        expect(methodClass('GET')).toContain('slate');
    });
});
