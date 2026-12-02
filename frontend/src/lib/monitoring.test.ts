import { describe, expect, it } from 'vitest';
import type { ErrorEvent } from '@sentry/svelte';
import { initMonitoring, scrubBreadcrumb, scrubEvent, stripQuery } from './monitoring';

describe('monitoring', () => {
	it('stays off without a DSN', async () => {
		expect(await initMonitoring('', 'production')).toBe(false);
		expect(await initMonitoring(undefined, undefined)).toBe(false);
	});

	it('strips query strings and fragments', () => {
		expect(stripQuery('https://a.ua/x?token=1#f')).toBe('https://a.ua/x');
		expect(stripQuery('/api/v1/items/5')).toBe('/api/v1/items/5');
	});

	it('removes user data, cookies, bodies and auth headers from events', () => {
		const event = scrubEvent({
			type: undefined,
			user: { email: 'a@b.ua' },
			request: {
				url: 'https://pp.ua/settings?token=abc',
				cookies: { session: 's' },
				data: '{"password":"x"}',
				query_string: 'token=abc',
				headers: { Authorization: 'Bearer t', 'User-Agent': 'UA' }
			}
		} as ErrorEvent);
		expect(event.user).toBeUndefined();
		expect(event.request).toEqual({
			url: 'https://pp.ua/settings',
			headers: { 'User-Agent': 'UA' }
		});
	});

	it('strips query strings from navigation and request breadcrumbs', () => {
		const crumb = scrubBreadcrumb({
			category: 'xhr',
			data: {
				url: '/api/v1/auth?code=1',
				from: '/a?x=1',
				to: '/b#c',
				status_code: 200
			}
		});
		expect(crumb.data).toEqual({
			url: '/api/v1/auth',
			from: '/a',
			to: '/b',
			status_code: 200
		});
	});
});
