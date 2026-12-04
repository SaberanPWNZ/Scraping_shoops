import type { RrpViolation, WeekStat } from '#lib/api/partners.ts';

export const REPORT_PERIODS = [4, 12, 26, 52];
export const DUMPING_PREVIEW = 10;
export const VIOLATIONS_PREVIEW = 10;

const HOUR_MS = 3_600_000;

export function formatDeviation(pct: number | null | undefined): string {
	if (pct === null || pct === undefined) return '—';
	if (pct === 0) return '0%';
	const sign = pct > 0 ? '+' : '−';
	return `${sign}${Math.abs(pct).toLocaleString('uk-UA', { maximumFractionDigits: 1 })}%`;
}

export function deviationClass(pct: number | null | undefined): string {
	if (pct === null || pct === undefined || pct === 0) return 'text-slate-200';
	return pct < 0 ? 'text-red-400' : 'text-amber-300';
}

export function weekLabel(isoDate: string): string {
	return new Date(`${isoDate}T00:00:00`).toLocaleDateString('uk-UA', { day: 'numeric', month: 'short' });
}

export function breachShare(week: WeekStat): number | null {
	return week.observed ? Math.round((week.below_rrp / week.observed) * 100) : null;
}

export function periodLabel(weeks: number): string {
	return weeks === 52 ? '1р' : `${weeks}т`;
}

export function breachDuration(startedAt: string, endedAt: string | null, now: string): string {
	const hours = (Date.parse(endedAt ?? now) - Date.parse(startedAt)) / HOUR_MS;
	if (hours < 1) return '< 1 год';
	if (hours < 48) return `${Math.round(hours)} год`;
	return `${Math.round(hours / 24)} дн`;
}

export interface ItemBreaches {
	itemId: number;
	name: string;
	breaches: number;
}

export function breachesByItem(violations: RrpViolation[]): ItemBreaches[] {
	const byItem = new Map<number, ItemBreaches>();
	for (const violation of violations) {
		const entry = byItem.get(violation.item_id) ?? { itemId: violation.item_id, name: violation.name, breaches: 0 };
		entry.breaches += 1;
		byItem.set(violation.item_id, entry);
	}
	return [...byItem.values()].sort((a, b) => b.breaches - a.breaches || a.name.localeCompare(b.name));
}
