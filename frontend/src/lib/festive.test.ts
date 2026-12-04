import { describe, expect, it } from 'vitest';
import { festiveAvailable, isNewYearSeason, newYearGreeting, parseFestiveMode, snowflakes } from './festive';

const at = (iso: string) => new Date(`${iso}T12:00:00`);

describe('festive theme', () => {
	it('runs from the first of December to the old New Year', () => {
		expect(['2026-11-30', '2026-12-01', '2027-01-14', '2027-01-15'].map((d) => isNewYearSeason(at(d)))).toEqual([
			false,
			true,
			true,
			false,
		]);
	});

	it('can be forced on or off whatever the date', () => {
		expect(parseFestiveMode(' ON ')).toBe('on');
		expect(parseFestiveMode('nonsense')).toBe('auto');
		expect(parseFestiveMode(undefined)).toBe('auto');
		expect(festiveAvailable('on', at('2026-07-01'))).toBe(true);
		expect(festiveAvailable('off', at('2026-12-31'))).toBe(false);
		expect(festiveAvailable('auto', at('2026-12-31'))).toBe(true);
	});

	it('counts the days to the New Year and greets after it', () => {
		expect(newYearGreeting(at('2026-12-04'))).toBe('До Нового року 28 днів!');
		expect(newYearGreeting(at('2026-12-29'))).toBe('До Нового року 3 дні!');
		expect(newYearGreeting(at('2026-12-10'))).toBe('До Нового року 22 дні!');
		expect(newYearGreeting(at('2026-12-31'))).toBe('Завтра Новий рік!');
		expect(newYearGreeting(at('2027-01-02'))).toBe('З Новим 2027 роком!');
	});

	it('scatters the same snowflakes on every render', () => {
		const flakes = snowflakes(40);
		expect(flakes).toEqual(snowflakes(40));
		expect(new Set(flakes.map((f) => f.left)).size).toBeGreaterThan(30);
		expect(flakes.every((f) => f.left >= 0 && f.left <= 100 && f.delay <= 0)).toBe(true);
	});
});
