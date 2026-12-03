import { describe, expect, it } from 'vitest';
import { blockState, expiresAt } from './ipBlocks';

const NOW = Date.parse('2026-12-03T10:00:00Z');

describe('IP block duration', () => {
    it('has no expiry when permanent', () => {
        expect(expiresAt('permanent', NOW)).toBeUndefined();
    });

    it('adds the chosen hours', () => {
        expect(expiresAt('24', NOW)).toBe('2026-12-04T10:00:00.000Z');
        expect(expiresAt('168', NOW)).toBe('2026-12-10T10:00:00.000Z');
    });

    it('tells permanent, expired and active blocks apart', () => {
        expect(blockState(null, NOW)).toBe('permanent');
        expect(blockState('2026-12-03T09:59:59Z', NOW)).toBe('expired');
        expect(blockState('2026-12-03T10:00:01Z', NOW)).toBe('active');
    });
});
