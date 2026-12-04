import { describe, expect, it } from 'vitest';
import { breachDuration, breachShare, deviationClass, formatDeviation, periodLabel } from './partnerReport';

describe('partnerReport helpers', () => {
	it('formats deviation with a sign', () => {
		expect(formatDeviation(-12.5)).toBe('−12,5%');
		expect(formatDeviation(5)).toBe('+5%');
		expect(formatDeviation(0)).toBe('0%');
		expect(formatDeviation(null)).toBe('—');
	});

	it('colors prices below RRP red and above amber', () => {
		expect(deviationClass(-1)).toBe('text-red-400');
		expect(deviationClass(3)).toBe('text-amber-300');
		expect(deviationClass(null)).toBe('text-slate-200');
	});

	it('computes the share of items below RRP in a week', () => {
		expect(breachShare({ week_start: '2026-11-30', observed: 8, below_rrp: 2 })).toBe(25);
		expect(breachShare({ week_start: '2026-11-30', observed: 0, below_rrp: 0 })).toBeNull();
	});

	it('labels periods', () => {
		expect(periodLabel(12)).toBe('12т');
		expect(periodLabel(52)).toBe('1р');
	});

	it('shows a breach length in hours, then in days, counting open ones up to the report time', () => {
		const start = '2026-12-01T00:00:00Z';
		expect(breachDuration(start, '2026-12-01T00:20:00Z', start)).toBe('< 1 год');
		expect(breachDuration(start, '2026-12-02T05:00:00Z', start)).toBe('29 год');
		expect(breachDuration(start, null, '2026-12-04T12:00:00Z')).toBe('4 дн');
	});
});
