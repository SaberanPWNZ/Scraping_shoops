import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { REVOKE_DELAY_MS, downloadBlob } from './download';

describe('downloadBlob', () => {
	const events: string[] = [];
	const link = {
		href: '',
		download: '',
		click: () => events.push(`click ${link.href} as ${link.download}`),
		remove: () => events.push('remove')
	};

	beforeEach(() => {
		events.length = 0;
		vi.useFakeTimers();
		vi.stubGlobal('document', {
			createElement: () => link,
			body: { append: () => events.push('append') }
		});
		vi.stubGlobal('URL', {
			createObjectURL: () => 'blob:report',
			revokeObjectURL: (url: string) => events.push(`revoke ${url}`)
		});
	});

	afterEach(() => {
		vi.useRealTimers();
		vi.unstubAllGlobals();
	});

	it('keeps the blob URL alive until the browser has fetched the file', () => {
		downloadBlob(new Blob(['x']), 'report.xlsx');

		expect(events).toEqual(['append', 'click blob:report as report.xlsx', 'remove']);

		vi.advanceTimersByTime(REVOKE_DELAY_MS - 1);
		expect(events).not.toContain('revoke blob:report');

		vi.advanceTimersByTime(1);
		expect(events.at(-1)).toBe('revoke blob:report');
	});
});
