import { describe, expect, it } from 'vitest';
import { confetti, festiveAvailable, pluralUk, isNewYearSeason, newYearGreeting, parseFestiveMode, snowflakes, stars, spillKeyframes, spillPlan, trailPath } from './festive';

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

describe('sack spill', () => {
	it('staggers gifts and alternates their spin', () => {
		const [first, second] = [spillPlan(0), spillPlan(1)];
		expect(second.delay).toBeGreaterThan(first.delay);
		expect(Math.sign(first.spin)).toBe(-Math.sign(second.spin));
	});

	it('flies from the sack mouth over an arc and lands with a squash', () => {
		const frames = spillKeyframes({ x: -300, y: -40 }, { delay: 0, peak: 50, spin: 200 });
		const ys = frames.map((f) => Number(String(f.translate).split('px ')[1].replace('px', '')));
		expect(frames[0]).toMatchObject({ offset: 0, translate: '-300px -40px', opacity: 0 });
		expect(Math.min(...ys)).toBeLessThan(-40);
		expect(frames.at(-2)).toMatchObject({ offset: 0.9, scale: '1.12 0.86' });
		expect(frames.at(-1)).toMatchObject({ offset: 1, translate: '0px 0px', rotate: '0deg', scale: '1' });
		expect(frames.every((f, i) => i === 0 || (f.offset as number) >= (frames[i - 1].offset as number))).toBe(true);
	});

	it('draws the trail as one quadratic curve above both ends', () => {
		expect(trailPath({ x: 100, y: 80 }, { x: 400, y: 120 }, 60)).toBe('M100 80 Q250 20 400 120');
	});
});

describe('pluralUk', () => {
	it('picks the Ukrainian form for the number', () => {
		const forms: [string, string, string] = ['товар', 'товари', 'товарів'];
		expect([1, 2, 5, 11, 12, 21, 22, 25, 111].map((n) => pluralUk(n, forms))).toEqual([
			'товар', 'товари', 'товарів', 'товарів', 'товарів', 'товар', 'товари', 'товарів', 'товарів',
		]);
	});
});

describe('confetti', () => {
	it('bursts upwards deterministically', () => {
		const pieces = confetti(30);
		expect(pieces).toEqual(confetti(30));
		expect(pieces.filter((p) => p.y < 0).length).toBeGreaterThan(24);
		expect(new Set(pieces.map((p) => p.color)).size).toBeGreaterThan(5);
	});
});

describe('stars', () => {
	it('fills the sky deterministically, denser near the top', () => {
		const sky = stars(200, 1440, 560);
		expect(sky).toEqual(stars(200, 1440, 560));
		expect(sky.every((s) => s.x >= 0 && s.x <= 1440 && s.y >= 0 && s.y <= 560)).toBe(true);
		expect(sky.filter((s) => s.y < 280).length).toBeGreaterThan(sky.filter((s) => s.y >= 280).length);
	});
});
