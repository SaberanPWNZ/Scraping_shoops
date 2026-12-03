import { describe, expect, it } from 'vitest';
import { taskStatus } from './tasks';

describe('taskStatus', () => {
    it('labels known statuses in Ukrainian', () => {
        expect(taskStatus('completed').label).toBe('Завершено');
        expect(taskStatus('reset').label).toBe('Скинуто');
        expect(taskStatus('skipped').label).toBe('Пропущено');
    });

    it('does not paint notes of skipped or reset tasks as errors', () => {
        expect(taskStatus('failed').note).toBe('text-red-400');
        expect(taskStatus('skipped').note).not.toBe('text-red-400');
        expect(taskStatus('reset').note).not.toBe('text-red-400');
    });

    it('shows an unknown status as is with a neutral badge', () => {
        const view = taskStatus('SUCCESS');
        expect(view.label).toBe('SUCCESS');
        expect(view.badge).toContain('slate');
    });
});
