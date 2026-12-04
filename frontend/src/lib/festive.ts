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

function daysWord(days: number): string {
	const last = days % 10;
	const lastTwo = days % 100;
	if (last === 1 && lastTwo !== 11) return 'день';
	if (last >= 2 && last <= 4 && (lastTwo < 12 || lastTwo > 14)) return 'дні';
	return 'днів';
}

export function newYearGreeting(now: Date): string {
	const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
	if (now.getMonth() !== 11) return `З Новим ${now.getFullYear()} роком!`;
	const newYear = new Date(now.getFullYear() + 1, 0, 1);
	const days = Math.round((newYear.getTime() - today.getTime()) / 86_400_000);
	return days === 1 ? 'Завтра Новий рік!' : `До Нового року ${days} ${daysWord(days)}!`;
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

export function snowflakes(count: number, seed = 2027): Snowflake[] {
	let state = seed;
	const random = () => {
		state = (state * 1_103_515_245 + 12_345) % 2_147_483_648;
		return state / 2_147_483_648;
	};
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
