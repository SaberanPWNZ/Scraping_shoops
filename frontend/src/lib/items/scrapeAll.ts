import { get, writable } from 'svelte/store';
import { apiErrorMessage } from '#lib/api/client.ts';
import { itemsApi, type QueuedRun } from '#lib/api/items.ts';
import { tasksApi } from '#lib/api/tasks.ts';
import { SCRAPE_POLL_INTERVAL_MS, SCRAPE_POLL_MAX_ATTEMPTS } from '#lib/config.ts';
import { createPoller } from '#lib/poller.ts';
import { tokens } from '#lib/api/session.ts';
import { streamEvents } from '#lib/api/eventStream.ts';

const STORAGE_KEY = 'scrapeAllState';

export interface ScrapeProgressState {
    queued: number;
    done: number;
    error: string;
}

export interface SavedScrape {
    startedAt: number;
    queued: number;
    runId?: string;
}

export function resumableAttempts(
    saved: SavedScrape | null,
    now: number,
    intervalMs = SCRAPE_POLL_INTERVAL_MS,
    maxAttempts = SCRAPE_POLL_MAX_ATTEMPTS
): number | null {
    if (!saved || typeof saved.startedAt !== 'number') return null;
    const elapsed = now - saved.startedAt;
    if (elapsed < 0 || elapsed >= maxAttempts * intervalMs) return null;
    return Math.floor(elapsed / intervalMs);
}

function readSaved(): SavedScrape | null {
    try {
        return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null');
    } catch {
        return null;
    }
}

function writeSaved(value: SavedScrape | null) {
    try {
        if (value) localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
        else localStorage.removeItem(STORAGE_KEY);
    } catch {}
}

function progressUrl(runId: string | null): string {
    const url = `${import.meta.env.VITE_API_URL || '/api/v1'}/items/scrape-progress`;
    return runId ? `${url}?run_id=${encodeURIComponent(runId)}` : url;
}

export function createScrapeAll(reload: () => Promise<unknown>) {
    const state = writable<ScrapeProgressState>({ queued: 0, done: 0, error: '' });
    let stream: AbortController | null = null;
    let runId: string | null = null;

    function applyProgress(total: number, done: number): boolean {
        if (total <= 0) return false;
        state.update((s) => ({ ...s, queued: total, done }));
        return done >= total;
    }

    async function syncProgress(): Promise<boolean> {
        if (!runId) return false;
        try {
            const { total, done } = (await tasksApi.getScrapeProgress(runId)).data;
            return applyProgress(total, done);
        } catch {
            return false;
        }
    }

    const poller = createPoller(
        async () => {
            const finished = !stream && (await syncProgress());
            await reload();
            return finished;
        },
        SCRAPE_POLL_INTERVAL_MS,
        SCRAPE_POLL_MAX_ATTEMPTS
    );

    function closeProgress() {
        stream?.abort();
        stream = null;
        runId = null;
        state.update((s) => ({ ...s, done: 0 }));
        writeSaved(null);
    }

    let wasActive = false;
    const unsubscribe = poller.active.subscribe((active) => {
        if (wasActive && !active) closeProgress();
        wasActive = active;
    });

    function followProgress() {
        stream?.abort();
        const controller = (stream = new AbortController());
        streamEvents(progressUrl(runId), {
            token: tokens.access(),
            signal: controller.signal,
            onData: async (data) => {
                try {
                    const { total, done } = JSON.parse(data);
                    if (applyProgress(total, done)) {
                        await reload();
                        poller.stop();
                    }
                } catch {}
            },
        })
            .catch(() => {})
            .finally(() => {
                if (stream === controller) stream = null;
            });
    }

    async function queue(request: () => Promise<{ data: QueuedRun }>, failure: string): Promise<number> {
        try {
            const { queued, run_id } = (await request()).data;
            state.set({ queued, done: 0, error: '' });
            if (queued > 0) {
                poller.start();
                runId = run_id;
                writeSaved({ startedAt: Date.now(), queued, runId: run_id });
                followProgress();
            }
            return queued;
        } catch (e) {
            state.update((s) => ({ ...s, error: apiErrorMessage(e, failure) }));
            return 0;
        }
    }

    return {
        state: { subscribe: state.subscribe },
        active: poller.active,
        async toggleAll() {
            if (get(poller.active)) {
                poller.stop();
                return;
            }
            await queue(itemsApi.scrapeAll, 'Не вдалось запустити оновлення цін');
        },
        async scrapeSelected(ids: number[]): Promise<boolean> {
            if (ids.length === 0 || get(poller.active)) return false;
            return (await queue(() => itemsApi.scrapeBulk(ids), 'Не вдалось запустити оновлення')) > 0;
        },
        resume() {
            const saved = readSaved();
            const attempts = resumableAttempts(saved, Date.now());
            if (attempts === null || !saved) {
                writeSaved(null);
                return;
            }
            state.update((s) => ({ ...s, queued: saved.queued }));
            poller.start(attempts);
            runId = saved.runId ?? null;
            followProgress();
        },
        destroy() {
            poller.stop();
            unsubscribe();
        },
    };
}
