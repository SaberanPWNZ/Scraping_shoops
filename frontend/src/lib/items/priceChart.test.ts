import { describe, expect, it } from 'vitest';
import type { PriceHistoryPoint } from '#lib/api/items.ts';
import { partnerSeries, pointIndexAt, timeBounds } from './priceChart';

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
