import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest';
import { get } from 'svelte/store';
import { SCRAPE_POLL_INTERVAL_MS } from '#lib/config.ts';
import { createScrapeAll, resumableAttempts } from './scrapeAll';

const NOW = 1_000_000;

describe('resumableAttempts', () => {
    it('resumes counting the polls already made', () => {
        expect(resumableAttempts({ startedAt: NOW - 12_000, queued: 5 }, NOW, 5000, 60)).toBe(2);
    });

    it('gives up when nothing was saved or the run is too old', () => {
        expect(resumableAttempts(null, NOW, 5000, 60)).toBeNull();
        expect(resumableAttempts({ startedAt: NOW - 300_000, queued: 5 }, NOW, 5000, 60)).toBeNull();
        expect(resumableAttempts({ startedAt: NOW + 1, queued: 5 }, NOW, 5000, 60)).toBeNull();
    });
});

const api = vi.hoisted(() => ({
    scrapeAll: vi.fn(),
    scrapeBulk: vi.fn(),
    getScrapeProgress: vi.fn(),
    streamEvents: vi.fn(),
}));

vi.mock('#lib/api/client.ts', () => ({ apiErrorMessage: (_: unknown, fallback: string) => fallback }));
vi.mock('#lib/api/items.ts', () => ({ itemsApi: { scrapeAll: api.scrapeAll, scrapeBulk: api.scrapeBulk } }));
vi.mock('#lib/api/tasks.ts', () => ({ tasksApi: { getScrapeProgress: api.getScrapeProgress } }));
vi.mock('#lib/api/eventStream.ts', () => ({ streamEvents: api.streamEvents }));

describe('createScrapeAll', () => {
    let reload: Mock<() => Promise<unknown>>;

    beforeEach(() => {
        vi.useFakeTimers();
        vi.stubGlobal('localStorage', new MemoryStorage());
        Object.values(api).forEach((fn) => fn.mockReset());
        api.scrapeAll.mockResolvedValue({ data: { queued: 4, run_id: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa' } });
        api.scrapeBulk.mockResolvedValue({ data: { queued: 2, run_id: 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb' } });
        reload = vi.fn<() => Promise<unknown>>().mockResolvedValue(undefined);
    });

    afterEach(() => {
        vi.useRealTimers();
        vi.unstubAllGlobals();
    });

    it('updates the counter from polling once the stream is gone and stops when the run completes', async () => {
        api.streamEvents.mockRejectedValue(new Error('closed'));
        api.getScrapeProgress
            .mockResolvedValueOnce({ data: { total: 4, done: 1, active: false } })
            .mockResolvedValue({ data: { total: 4, done: 4, active: false } });
        const scrape = createScrapeAll(reload);

        await scrape.toggleAll();
        await vi.advanceTimersByTimeAsync(SCRAPE_POLL_INTERVAL_MS);
        expect(get(scrape.state)).toMatchObject({ queued: 4, done: 1 });
        expect(get(scrape.active)).toBe(true);
        expect(api.getScrapeProgress).toHaveBeenCalledWith('aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa');

        await vi.advanceTimersByTimeAsync(SCRAPE_POLL_INTERVAL_MS);
        expect(get(scrape.active)).toBe(false);
        const reloads = reload.mock.calls.length;
        await vi.advanceTimersByTimeAsync(SCRAPE_POLL_INTERVAL_MS * 3);
        expect(reload.mock.calls.length).toBe(reloads);
        scrape.destroy();
    });

    it('relies on the stream while it is open', async () => {
        let push: (data: string) => void = () => {};
        api.streamEvents.mockImplementation((_url, { onData }) => {
            push = onData;
            return new Promise(() => {});
        });
        const scrape = createScrapeAll(reload);

        await scrape.toggleAll();
        push('{"total": 4, "done": 3}');
        await vi.advanceTimersByTimeAsync(SCRAPE_POLL_INTERVAL_MS);

        expect(get(scrape.state)).toMatchObject({ queued: 4, done: 3 });
        expect(api.getScrapeProgress).not.toHaveBeenCalled();
        scrape.destroy();
    });

    it('follows progress for selected items and after a page reload', async () => {
        api.streamEvents.mockReturnValue(new Promise(() => {}));
        const first = createScrapeAll(reload);
        expect(await first.scrapeSelected([1, 2])).toBe(true);
        expect(api.streamEvents).toHaveBeenCalledTimes(1);
        expect(api.streamEvents.mock.calls[0][0]).toMatch(/\/items\/scrape-progress\?run_id=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb$/);

        const afterReload = createScrapeAll(reload);
        afterReload.resume();
        expect(get(afterReload.active)).toBe(true);
        expect(get(afterReload.state).queued).toBe(2);
        expect(api.streamEvents).toHaveBeenCalledTimes(2);
        expect(api.streamEvents.mock.calls[1][0]).toContain('run_id=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb');
        first.destroy();
        afterReload.destroy();
    });
});

class MemoryStorage {
    private items = new Map<string, string>();
    getItem = (key: string) => this.items.get(key) ?? null;
    setItem = (key: string, value: string) => void this.items.set(key, value);
    removeItem = (key: string) => void this.items.delete(key);
}
