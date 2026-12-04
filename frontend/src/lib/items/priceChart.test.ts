import { describe, expect, it } from 'vitest';
import type { PriceHistoryPoint } from '#lib/api/items.ts';
import { partnerSeries, pointIndexAt, recordedRrpChanges, rrpSeries, timeBounds } from './priceChart';

const NOW = Date.parse('2026-12-02T12:00:00Z');

function point(partner: [number, string], price: number, at: string, available = true): PriceHistoryPoint {
	return { partner_id: partner[0], partner_name: partner[1], price, is_available: available, recorded_at: at };
}

const ROZETKA: [number, string] = [2, 'Rozetka'];
const FOXTROT: [number, string] = [3, 'Foxtrot'];

describe('partnerSeries', () => {
	it('groups points by partner in time order and sorts partners by name', () => {
		const series = partnerSeries(
			[
				point(ROZETKA, 95, '2026-11-20T00:00:00Z'),
				point(FOXTROT, 130, '2026-11-25T00:00:00Z'),
				point(ROZETKA, 110, '2026-11-01T00:00:00Z')
			],
			NOW
		);
		expect(series.map((s) => s.name)).toEqual(['Foxtrot', 'Rozetka']);
		expect(series[1].points.map((p) => p.y)).toEqual([110, 95, 95]);
	});

	it('extends the last known price to now and keeps its availability', () => {
		const [series] = partnerSeries([point(ROZETKA, 95, '2026-11-20T00:00:00Z', false)], NOW);
		expect(series.points[1]).toEqual({ x: NOW, y: 95, available: false, extended: true });
	});

	it('does not extend a point recorded right now', () => {
		const [series] = partnerSeries([point(ROZETKA, 95, '2026-12-02T12:00:00Z')], NOW);
		expect(series.points).toHaveLength(1);
	});

	it('returns time bounds across all partners', () => {
		const series = partnerSeries([point(ROZETKA, 95, '2026-11-20T00:00:00Z')], NOW);
		expect(timeBounds(series)).toEqual([Date.parse('2026-11-20T00:00:00Z'), NOW]);
		expect(timeBounds([])).toBeNull();
	});
});

describe('pointIndexAt', () => {
	const points = [
		{ x: 10, y: 1, available: true },
		{ x: 20, y: 2, available: true },
		{ x: 30, y: 3, available: true }
	];

	it('returns the price in force at a moment', () => {
		expect(pointIndexAt(points, 25)).toBe(1);
		expect(pointIndexAt(points, 30)).toBe(2);
		expect(pointIndexAt(points, 99)).toBe(2);
	});

	it('returns -1 before the first point', () => {
		expect(pointIndexAt(points, 5)).toBe(-1);
	});
});

describe('rrpSeries', () => {
	const FROM = Date.parse('2026-11-01T00:00:00Z');
	const TO = Date.parse('2026-12-01T00:00:00Z');
	const change = (at: string, rrp: number | null) => ({ valid_from: at, rrp_price: rrp });

	it('starts with the RRP in force and steps at each change inside the period', () => {
		const points = rrpSeries(
			[change('2026-11-15T00:00:00Z', 120), change('1970-01-01T00:00:00Z', 100), change('2026-12-10T00:00:00Z', 90)],
			[FROM, TO]
		);
		expect(points.map((p) => [p.x, p.y])).toEqual([
			[FROM, 100],
			[Date.parse('2026-11-15T00:00:00Z'), 120],
			[TO, 120]
		]);
	});

	it('leaves a gap while there was no RRP', () => {
		const points = rrpSeries([change('2026-11-10T00:00:00Z', 100)], [FROM, TO]);
		expect(Number.isNaN(points[0].y)).toBe(true);
		expect(points.at(-1)?.y).toBe(100);
	});

	it('draws nothing for an item that never had an RRP', () => {
		expect(rrpSeries([], [FROM, TO])).toEqual([]);
		expect(rrpSeries([change('1970-01-01T00:00:00Z', null)], [FROM, TO])).toEqual([]);
	});
});

describe('recordedRrpChanges', () => {
	it('lists real changes newest first and skips the RRP known from before tracking', () => {
		const changes = recordedRrpChanges([
			{ valid_from: '1970-01-01T00:00:00Z', rrp_price: 100 },
			{ valid_from: '2026-11-15T00:00:00Z', rrp_price: 120 },
			{ valid_from: '2026-11-20T00:00:00Z', rrp_price: null }
		]);
		expect(changes.map((c) => c.rrp_price)).toEqual([null, 120]);
	});
});
