export type FestiveMode = 'auto' | 'on' | 'off';

const SEASON_START = { month: 11, day: 1 };
const SEASON_END = { month: 0, day: 14 };

export function parseFestiveMode(value: string | undefined): FestiveMode {
	const mode = value?.trim().toLowerCase();
	return mode === 'on' || mode === 'off' ? mode : 'auto';
}

export function isNewYearSeason(now: Date): boolean {
	const month = now.getMonth();
	const day = now.getDate();
	if (month === SEASON_START.month) return day >= SEASON_START.day;
	if (month === SEASON_END.month) return day <= SEASON_END.day;
	return false;
}

export function festiveAvailable(mode: FestiveMode, now: Date): boolean {
	return mode === 'on' || (mode === 'auto' && isNewYearSeason(now));
}

export function pluralUk(count: number, forms: [string, string, string]): string {
	const last = count % 10;
	const lastTwo = count % 100;
	if (last === 1 && lastTwo !== 11) return forms[0];
	if (last >= 2 && last <= 4 && (lastTwo < 12 || lastTwo > 14)) return forms[1];
	return forms[2];
}

export function newYearGreeting(now: Date): string {
	const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
	if (now.getMonth() !== 11) return `З Новим ${now.getFullYear()} роком!`;
	const newYear = new Date(now.getFullYear() + 1, 0, 1);
	const days = Math.round((newYear.getTime() - today.getTime()) / 86_400_000);
	return days === 1 ? 'Завтра Новий рік!' : `До Нового року ${days} ${pluralUk(days, ['день', 'дні', 'днів'])}!`;
}

export interface Snowflake {
	left: number;
	size: number;
	duration: number;
	delay: number;
	sway: number;
	opacity: number;
	glyph: string;
}

const GLYPHS = ['❄', '❅', '❆', '•'];

export function seeded(seed: number): () => number {
	let state = seed;
	return () => {
		state = (state * 1_103_515_245 + 12_345) % 2_147_483_648;
		return state / 2_147_483_648;
	};
}

export function snowflakes(count: number, seed = 2027): Snowflake[] {
	const random = seeded(seed);
	return Array.from({ length: count }, () => ({
		left: Math.round(random() * 1000) / 10,
		size: Math.round(8 + random() * 16),
		duration: Math.round((9 + random() * 14) * 10) / 10,
		delay: -Math.round(random() * 200) / 10,
		sway: Math.round(10 + random() * 40),
		opacity: Math.round((0.35 + random() * 0.6) * 100) / 100,
		glyph: GLYPHS[Math.floor(random() * GLYPHS.length)],
	}));
}

export interface Point {
	x: number;
	y: number;
}

export interface SpillPlan {
	delay: number;
	peak: number;
	spin: number;
}

export const SPILL_MS = 1100;
const SPILL_STAGGER_MS = 140;
const FLIGHT_END = 0.82;

const round = (value: number) => Math.round(value * 100) / 100;

export function spillPlan(index: number): SpillPlan {
	const direction = index % 2 === 0 ? -1 : 1;
	return {
		delay: index * SPILL_STAGGER_MS,
		peak: 40 + ((index * 37) % 50),
		spin: direction * (180 + ((index * 47) % 180)),
	};
}

export function spillControl(from: Point, peak: number): Point {
	return { x: from.x / 2, y: Math.min(from.y, 0) - peak };
}

export function spillKeyframes(from: Point, plan: SpillPlan, steps = 12): Keyframe[] {
	const control = spillControl(from, plan.peak);
	const flight = Array.from({ length: steps + 1 }, (_, i) => {
		const t = i / steps;
		const u = 1 - t;
		const x = u * u * from.x + 2 * u * t * control.x;
		const y = u * u * from.y + 2 * u * t * control.y;
		return {
			offset: round(t * FLIGHT_END),
			translate: `${round(x)}px ${round(y)}px`,
			rotate: `${round(plan.spin * u)}deg`,
			scale: `${round(0.35 + 0.65 * t)}`,
			opacity: i === 0 ? 0 : 1,
		};
	});
	return [
		...flight,
		{ offset: 0.9, translate: '0px 0px', rotate: '0deg', scale: '1.12 0.86', opacity: 1 },
		{ offset: 1, translate: '0px 0px', rotate: '0deg', scale: '1', opacity: 1 },
	];
}

export function trailPath(from: Point, to: Point, peak: number): string {
	const control = { x: (from.x + to.x) / 2, y: Math.min(from.y, to.y) - peak };
	const points = [from, control, to].map((p) => `${round(p.x)} ${round(p.y)}`);
	return `M${points[0]} Q${points[1]} ${points[2]}`;
}

export interface ConfettiPiece {
	x: number;
	y: number;
	spin: number;
	delay: number;
	color: string;
	round: boolean;
}

const CONFETTI_COLORS = ['#f87171', '#fbbf24', '#34d399', '#60a5fa', '#c084fc', '#f472b6', '#f8fafc'];

export function confetti(count: number, seed = 2027): ConfettiPiece[] {
	const random = seeded(seed);
	return Array.from({ length: count }, (_, i) => {
		const angle = -Math.PI / 2 + (random() - 0.5) * Math.PI * 1.1;
		const distance = 70 + random() * 110;
		return {
			x: round(Math.cos(angle) * distance),
			y: round(Math.sin(angle) * distance),
			spin: Math.round((random() - 0.5) * 1440),
			delay: Math.round(random() * 600),
			color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
			round: random() > 0.6,
		};
	});
}

export interface SackGift {
	key: string;
	label: string;
	count: number;
	caption: string;
	href?: string;
}

export function giftTone(count: number): 'deep' | 'mid' | 'light' {
	if (count >= 4) return 'deep';
	if (count >= 2) return 'mid';
	return 'light';
}

export interface Star {
	x: number;
	y: number;
	r: number;
	delay: number;
	duration: number;
}

export function stars(count: number, width: number, height: number, seed = 2027): Star[] {
	const random = seeded(seed);
	return Array.from({ length: count }, () => ({
		x: Math.round(random() * width),
		y: Math.round(random() ** 1.6 * height),
		r: Math.round((0.6 + random() * 1.6) * 10) / 10,
		delay: -Math.round(random() * 60) / 10,
		duration: Math.round((2.5 + random() * 4) * 10) / 10,
	}));
}
