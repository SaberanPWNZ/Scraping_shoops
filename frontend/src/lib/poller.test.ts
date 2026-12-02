import { get } from 'svelte/store';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createPoller } from './poller';

describe('createPoller', () => {
    beforeEach(() => {
        vi.useFakeTimers();
    });

    afterEach(() => {
        vi.useRealTimers();
    });

    it('stops when the tick reports it is done', async () => {
        const tick = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
        const poller = createPoller(tick, 1000, 10);

        poller.start();
        expect(get(poller.active)).toBe(true);
        await vi.advanceTimersByTimeAsync(5000);

        expect(tick).toHaveBeenCalledTimes(2);
        expect(get(poller.active)).toBe(false);
    });

    it('gives up after the attempt limit, counting attempts already made', async () => {
        const tick = vi.fn().mockResolvedValue(false);
        const poller = createPoller(tick, 1000, 3);

        poller.start(1);
        await vi.advanceTimersByTimeAsync(10000);

        expect(tick).toHaveBeenCalledTimes(2);
        expect(get(poller.active)).toBe(false);
    });

    it('restarting replaces the running timer', async () => {
        const tick = vi.fn().mockResolvedValue(false);
        const poller = createPoller(tick, 1000, 100);

        poller.start();
        poller.start();
        await vi.advanceTimersByTimeAsync(3000);
        poller.stop();

        expect(tick).toHaveBeenCalledTimes(3);
        expect(get(poller.active)).toBe(false);
    });
});
