import { seeded } from '#lib/festive.ts';

export interface BellNote {
	at: number;
	freq: number;
	gain: number;
	decay: number;
}

export const BELL_PARTIALS: [ratio: number, gain: number, decay: number][] = [
	[1, 1, 1],
	[2.01, 0.55, 0.7],
	[2.76, 0.4, 0.5],
	[4.07, 0.25, 0.35],
	[5.43, 0.12, 0.25],
];

const CHIME = [1318.5, 1568, 1975.5, 2637];
const JINGLES = 9;
const DEFAULT_VOLUME = 0.25;

export function parseVolume(value: string | undefined): number {
	const volume = Number.parseFloat(value ?? '');
	return Number.isFinite(volume) ? Math.min(1, Math.max(0, volume)) : DEFAULT_VOLUME;
}

export function chime(seed = 2027): BellNote[] {
	const random = seeded(seed);
	const melody = CHIME.map((freq, i) => ({ at: 0.09 * i, freq, gain: 0.5, decay: 1.4 - i * 0.15 }));
	const jingle = Array.from({ length: JINGLES }, (_, i) => ({
		at: 0.05 + i * 0.07 + random() * 0.03,
		freq: 3200 + random() * 2400,
		gain: 0.12 + random() * 0.08,
		decay: 0.18 + random() * 0.12,
	}));
	return [...melody, ...jingle].sort((a, b) => a.at - b.at);
}

let context: AudioContext | null = null;

function audio(): AudioContext | null {
	if (typeof AudioContext === 'undefined') return null;
	if (typeof navigator !== 'undefined' && navigator.userActivation && !navigator.userActivation.hasBeenActive) return null;
	context ??= new AudioContext();
	return context;
}

export function playBells(volume = DEFAULT_VOLUME, notes = chime()): void {
	const ctx = audio();
	if (!ctx || volume <= 0) return;
	void ctx.resume();
	const master = ctx.createGain();
	master.gain.value = volume;
	master.connect(ctx.destination);
	const start = ctx.currentTime + 0.02;

	for (const note of notes) {
		for (const [ratio, gain, decay] of BELL_PARTIALS) {
			const at = start + note.at;
			const length = note.decay * decay;
			const osc = ctx.createOscillator();
			const env = ctx.createGain();
			osc.type = 'sine';
			osc.frequency.value = note.freq * ratio;
			env.gain.setValueAtTime(0, at);
			env.gain.linearRampToValueAtTime(note.gain * gain, at + 0.004);
			env.gain.exponentialRampToValueAtTime(0.0001, at + length);
			osc.connect(env).connect(master);
			osc.start(at);
			osc.stop(at + length + 0.05);
		}
	}
}
