import { afterEach, describe, expect, it, vi } from 'vitest';
import { BELL_PARTIALS, chime, parseVolume, playBells } from './bells';

describe('parseVolume', () => {
	it.each([
		[undefined, 0.25],
		['', 0.25],
		['loud', 0.25],
		['0.6', 0.6],
		['0', 0],
		['3', 1],
		['-1', 0],
	])('%s → %s', (value, expected) => {
		expect(parseVolume(value)).toBe(expected);
	});
});

describe('chime', () => {
	it('rings a rising melody with sleigh bells, in time order', () => {
		const notes = chime();
		expect(notes).toEqual(chime());
		expect(notes.map((n) => n.at)).toEqual([...notes.map((n) => n.at)].sort((a, b) => a - b));
		const melody = notes.filter((n) => n.freq < 3000).map((n) => n.freq);
		expect(melody).toEqual([...melody].sort((a, b) => a - b));
		expect(notes.filter((n) => n.freq >= 3000)).toHaveLength(9);
		expect(Math.max(...notes.map((n) => n.at + n.decay))).toBeLessThan(2);
	});
});

describe('playBells', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('stays silent until the user has interacted with the page', () => {
		const ctor = vi.fn();
		vi.stubGlobal('AudioContext', ctor);
		vi.stubGlobal('navigator', { userActivation: { hasBeenActive: false } });
		playBells();
		expect(ctor).not.toHaveBeenCalled();
	});

	it('strikes every partial of every note once the user has clicked', () => {
		const param = () => ({ value: 0, setValueAtTime: vi.fn(), linearRampToValueAtTime: vi.fn(), exponentialRampToValueAtTime: vi.fn() });
		const node = () => ({ gain: param(), frequency: param(), type: '', connect: vi.fn((next) => next), start: vi.fn(), stop: vi.fn() });
		const oscillators: ReturnType<typeof node>[] = [];
		class FakeContext {
			currentTime = 0;
			destination = {};
			resume = vi.fn(async () => {});
			createGain = vi.fn(node);
			createOscillator = vi.fn(() => {
				const osc = node();
				oscillators.push(osc);
				return osc;
			});
		}
		vi.stubGlobal('AudioContext', FakeContext);
		vi.stubGlobal('navigator', { userActivation: { hasBeenActive: true } });

		playBells(0);
		expect(oscillators).toHaveLength(0);
		playBells(0.5);
		expect(oscillators).toHaveLength(chime().length * BELL_PARTIALS.length);
		expect(oscillators.every((o) => o.start.mock.calls.length === 1 && o.stop.mock.calls.length === 1)).toBe(true);
	});
});
