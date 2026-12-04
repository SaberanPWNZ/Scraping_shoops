import type { PriceHistoryPoint, RrpChange } from '#lib/api/items.ts';

export interface ChartPoint {
	x: number;
	y: number;
	available: boolean;
	extended?: boolean;
}

export interface PartnerSeries {
	partnerId: number;
	name: string;
	points: ChartPoint[];
}

export function partnerSeries(history: PriceHistoryPoint[], now: number): PartnerSeries[] {
	const byPartner = new Map<number, PartnerSeries>();
	const sorted = [...history].sort((a, b) => Date.parse(a.recorded_at) - Date.parse(b.recorded_at));
	for (const point of sorted) {
		let series = byPartner.get(point.partner_id);
		if (!series) {
			series = { partnerId: point.partner_id, name: point.partner_name, points: [] };
			byPartner.set(point.partner_id, series);
		}
		series.points.push({ x: Date.parse(point.recorded_at), y: point.price, available: point.is_available });
	}
	for (const series of byPartner.values()) {
		const last = series.points[series.points.length - 1];
		if (last.x < now) series.points.push({ ...last, x: now, extended: true });
	}
	return [...byPartner.values()].sort((a, b) => a.name.localeCompare(b.name, 'uk'));
}

export function timeBounds(series: PartnerSeries[]): [number, number] | null {
	const xs = series.flatMap((s) => s.points.map((p) => p.x));
	return xs.length ? [Math.min(...xs), Math.max(...xs)] : null;
}

export function pointIndexAt(points: ChartPoint[], x: number): number {
	let found = -1;
	for (let i = 0; i < points.length && points[i].x <= x; i++) found = i;
	return found;
}

export function rrpSeries(changes: RrpChange[], [from, to]: [number, number]): ChartPoint[] {
	const steps = changes
		.map((c) => ({ x: Date.parse(c.valid_from), y: c.rrp_price ?? NaN }))
		.sort((a, b) => a.x - b.x);
	let opening = NaN;
	const points: ChartPoint[] = [];
	for (const step of steps) {
		if (step.x <= from) opening = step.y;
		else if (step.x < to) points.push({ ...step, available: true });
	}
	const closing = points.length ? points[points.length - 1].y : opening;
	if (Number.isNaN(opening) && points.every((p) => Number.isNaN(p.y))) return [];
	return [
		{ x: from, y: opening, available: true, extended: true },
		...points,
		{ x: to, y: closing, available: true, extended: true }
	];
}

export function recordedRrpChanges(changes: RrpChange[]): RrpChange[] {
	return changes.filter((c) => Date.parse(c.valid_from) > 0).reverse();
}
