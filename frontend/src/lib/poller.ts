import { writable, type Readable } from 'svelte/store';

export interface Poller {
    active: Readable<boolean>;
    start: () => void;
    stop: () => void;
}

// tick returns true when there is nothing left to wait for.
export function createPoller(tick: () => Promise<boolean | void>, intervalMs: number, maxAttempts: number): Poller {
    const active = writable(false);
    let timer: ReturnType<typeof setInterval> | null = null;
    let attempts = 0;

    function stop() {
        if (timer) clearInterval(timer);
        timer = null;
        attempts = 0;
        active.set(false);
    }

    function start() {
        stop();
        active.set(true);
        timer = setInterval(async () => {
            attempts++;
            const done = await tick();
            if (done || attempts >= maxAttempts) stop();
        }, intervalMs);
    }

    return { active: { subscribe: active.subscribe }, start, stop };
}
