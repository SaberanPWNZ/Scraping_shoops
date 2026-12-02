import { AxiosError, type AxiosResponse } from 'axios';
import { describe, expect, it } from 'vitest';
import { apiErrorMessage } from './client';

function failed(data: unknown): AxiosError {
    return new AxiosError('Request failed', 'ERR_BAD_REQUEST', undefined, undefined, { status: 422, data } as AxiosResponse);
}

describe('apiErrorMessage', () => {
    it('shows the backend detail', () => {
        expect(apiErrorMessage(failed({ detail: 'Домен належить іншому магазину' }), 'fallback')).toBe(
            'Домен належить іншому магазину'
        );
    });

    it('falls back for validation lists, empty details and non-API errors', () => {
        expect(apiErrorMessage(failed({ detail: [{ msg: 'x' }] }), 'fallback')).toBe('fallback');
        expect(apiErrorMessage(failed({ detail: '' }), 'fallback')).toBe('fallback');
        expect(apiErrorMessage(new Error('boom'), 'fallback')).toBe('fallback');
    });
});
